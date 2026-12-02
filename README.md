# Market Pulse · A 股市场情绪监控

把涨跌家数、成交额变化、连板率、炸板率和极端事件汇总成盘后风险看板。每条规则都保留独立状态，方便追溯触发原因及缺失字段。

An offline market breadth and risk dashboard inspired by operational monitoring. Seven transparent rules preserve unknown states and produce an auditable HTML report and CSV.

![合成市场快照与风险看板](docs/preview.png)

## 快速开始 · Quick start

需要 Python 3.10 或更高版本。程序只用标准库。

```sh
python3 main.py --demo --as-of 2025-03-26
python3 -m unittest discover -s tests -v
```

浏览器打开 `output/index.html`，或通过 `output/risk.csv` 查看每个交易日的指标、风险规则和观察状态。仓库附有[预生成的合成报告](demo/index.html)和[结果 CSV](demo/risk.csv)，可克隆后离线打开。

```mermaid
flowchart LR
    A["盘后市场快照"] --> B["同口径校验"]
    B --> C["情绪指标与七项风险规则"]
    C --> D["状态、证据与趋势报告"]
```

## 风险规则

| 规则 | 触发条件 |
|---|---|
| R1 | 跌停家数 ≥ 30 |
| R2 | 炸板家数 ÷（炸板家数 + 收盘涨停家数）> 35% |
| R3 | 昨日涨停样本的当日平均涨跌幅 < 0% |
| R4 | 昨日涨停样本中今日再次收盘涨停的比例 < 20% |
| R5 | 天地板事件数 > 0 |
| R6 | 成交额较上一有效日下降超过 15% |
| R7 | 下跌家数占比 ≥ 80%，原型阈值 |

已确认至少两项触发时为 `PAUSE`。少于两项且有未知证据时为 `UNKNOWN`。七项均有证据且少于两项触发时为 `BELOW_THRESHOLD`。分母为零时比例未知，明确为空的昨日涨停样本也没有可用平均涨跌幅。首行缺少上个有效日的成交额，所以 R6 未知。

## 自备数据

```sh
python3 main.py --csv private-data/market.csv --as-of 2025-03-26 --out output
```

必填列为 `date,advancing,declining,unchanged,turnover`。可选列包括 `limit_up,limit_down,failed_limit_up,prior_limit_up,prior_limit_up_advanced,prior_limit_up_avg_return_pct,heaven_to_earth`，可缺列或留空。日期使用 `YYYY-MM-DD`，每个有效日一行。家数为非负整数，成交额为正数且单位一致，收益百分数用百分点表示。炸板按当日触及涨停但收盘未涨停的去重标的计数。昨日样本及今日连板沿用同一市场范围，天地板按数据商的统一事件口径统计。

## Docker

```sh
docker build -t ashare-market-pulse:demo .
container=$(docker create --network none ashare-market-pulse:demo --demo --as-of 2025-03-26)
docker start -a "$container"
mkdir -p output
docker cp "$container:/app/output/." output/
docker rm "$container"
```

## 范围与维护

`main.py` 执行快照校验、指标计算和风险判定，`reporting.py` 导出 HTML 和 CSV。`tests/` 覆盖阈值、缺值与研究日截断。GitHub Actions 运行三版本 Python 测试、合成演示及容器检查。原型只有盘后快照，盘中事件来自输入。后续可完善带时间戳的事件来源和分市场基线，再接入授权数据。

监控思路来自仓库所有者的研究，原型由 AI 辅助实现。随附 CSV 与报告全部采用合成数据。参见[数据政策](DATA_POLICY.md)、[版本记录](CHANGELOG.md)和 [MIT 许可证](LICENSE)。
