import unittest
from pathlib import Path
from main import load,assess,ratio
BASE=Path(__file__).resolve().parents[1]
class RiskTests(unittest.TestCase):
    def setUp(self):self.rows=load(BASE/'data/demo.csv')
    def test_demo_pauses(self):
        r=assess(self.rows,'2025-03-26')[-1];self.assertEqual(r['gate'],'PAUSE');self.assertGreaterEqual(r['risk_count'],2)
    def test_missing_is_unknown(self):
        rows=[dict(r) for r in self.rows];r=next(r for r in rows if r['date']=='2025-03-26')
        for k in ('limit_up','limit_down','failed_limit_up','prior_limit_up','prior_limit_up_advanced','prior_limit_up_avg_return_pct','heaven_to_earth'):r[k]=None
        r.update(advancing=3000,declining=1000,unchanged=100,turnover=2000)
        out=assess(rows,'2025-03-26')[-1];self.assertEqual(out['gate'],'UNKNOWN');self.assertIsNone(out['R2'])
    def test_no_future_leak(self):
        self.assertEqual(assess(self.rows,'2025-03-26'),assess([r for r in self.rows if r['date']<='2025-03-26'],'2025-03-26'))
    def test_zero_denominator(self):self.assertIsNone(ratio(0,0));self.assertIsNone(ratio(None,10))
    def test_thresholds(self):
        base=dict(date='2025-01-02',advancing=1000,declining=1000,unchanged=0,turnover=100,limit_up=65,limit_down=29,failed_limit_up=35,prior_limit_up=100,prior_limit_up_advanced=20,prior_limit_up_avg_return_pct=0,heaven_to_earth=0)
        end=dict(base,date='2025-01-03',turnover=85)
        r=assess([base,end],'2025-01-03')[-1]
        self.assertEqual(r['gate'],'BELOW_THRESHOLD');self.assertEqual(r['risk_count'],0)
        end['limit_down']=30;end['failed_limit_up']=36
        self.assertEqual(assess([base,end],'2025-01-03')[-1]['gate'],'PAUSE')
    def test_missing_asof(self):
        with self.assertRaises(ValueError):assess(self.rows,'2024-01-01')
    def test_empty_prior_cohort_leaves_both_rules_unknown(self):
        rows = [dict(row) for row in self.rows]
        row = next(row for row in rows if row["date"] == "2025-03-26")
        row.update(prior_limit_up=0, prior_limit_up_advanced=0,
                   prior_limit_up_avg_return_pct=-9.0)
        result = assess(rows, "2025-03-26")[-1]
        self.assertIsNone(result["R3"])
        self.assertIsNone(result["R4"])

    def test_two_confirmed_rules_can_pause_with_missing_inputs(self):
        rows = [dict(row) for row in self.rows]
        row = next(row for row in rows if row["date"] == "2025-03-26")
        row.update(limit_down=30, heaven_to_earth=1,
                   failed_limit_up=None, prior_limit_up=None)
        result = assess(rows, "2025-03-26")[-1]
        self.assertGreaterEqual(result["unknown_count"], 2)
        self.assertEqual(result["gate"], "PAUSE")


if __name__ == "__main__":
    unittest.main()
