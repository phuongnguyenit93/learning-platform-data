# Checking Rules with `promtool` and Verifying Outputs on Sample Data

A recording rule can be **syntactically valid in YAML and PromQL yet numerically wrong**. For example, a rule computing an HTTP 5xx ratio from a Counter is validly defined and Prometheus loads the file successfully, yet results for a service lacking a 5xx series vanish from the dashboard. Another case: a rule applies `sum` before `rate`, masking per-instance resets; or a rule accidentally merges `production` and `staging` by dropping the `environment` label.

To keep such bugs out of operations, two testing layers are needed:

1. **Structural and syntax checking:** `promtool check rules` catches invalid rule files without starting Prometheus.
2. **Behavioral checking with known-answer data:** `promtool test rules` executes rules over **synthetic time series** and compares actual results against **expected values, labels, and timestamps**.

After those two offline testing layers, you still need **verification when real Prometheus loads and evaluates the rule**, comparing the newly recorded metric's output against the raw expression and monitoring evaluation errors/latency/cost. All three steps complement one another; none fully replaces the others.

This lesson belongs to the **Recording Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, tied to operating Prometheus across time-series collection, scraping, service discovery, relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality management.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `promtool check rules`, `promtool check config`, and `promtool test rules` by inputs and detectable error classes.
2. Write properly structured `groups → name → interval → rules → record/expr` recording rule files.
3. Build unit test files using `rule_files`, `evaluation_interval`, `tests`, `input_series`, `interval`, `promql_expr_test`, and `exp_samples`.
4. Read synthetic data notation like `0+60x8`, `1x4`, `_`, and `stale`, and predict sample counts and timestamps.
5. Accurately verify **rates, label aggregations, error ratios, and conditional zero-fallbacks** against hand-calculated data.
6. Test edge cases: too few samples for `rate`, no 5xx series, zero traffic, missing instance, Counter reset, or staleness.
7. Catch label bugs, unit mix-ups, forgetting `rate` before `sum`, and confusing empty vectors with 0.
8. Design safe CI and rollout workflows; post-reload, check `/api/v1/rules`, query live outputs, and monitor rule engine self-metrics.
9. Understand unit test limitations: synthetic inputs do not verify production scraping/discovery/remote write/retention.

## 2. Three Verification Layers for a Recording Rule

| Layer | Tool | Guarantees | Does not guarantee |
|---|---|---|---|
| **Static validation** | `promtool check rules rules.yml` | Valid YAML, rule structure, and PromQL syntax per promtool version | Business correctness, source data existence, non-colliding labels |
| **Behavioral unit test** | `promtool test rules tests.yml` | Rule produces **expected labels and values** on defined input series | Real instrumentation accuracy, scrape health, or unseen live labels |
| **Runtime/integration validation** | Prometheus `/api/v1/rules`, `/api/v1/query`, rule engine metrics | Rules loaded and evaluated, series written to TSDB, live performance | Edge cases that have not happened in live traffic yet |

**Guiding rule:** "`check` PASS" proves Prometheus can **parse** the rules file; "`test` PASS" proves PromQL behaves **correctly on tested fixtures**; "runtime PASS" proves the environment **loaded and ran** the rule. Operational confidence requires all three, plus metric definition and SLO reviews.

```mermaid
flowchart TD
    A["Edit recording rules"] --> B["promtool check rules"]
    B -->|Fail| FIX["Fix YAML / PromQL / labels"]
    FIX --> B
    B -->|Pass| C["promtool test rules with fixtures"]
    C -->|Fail| FIX2["Inspect expected vs actual<br/>fix rule or test"]
    FIX2 --> C
    C -->|Pass| D["Review changes and deploy"]
    D --> E["Controlled Prometheus reload"]
    E --> F["/api/v1/rules and series in TSDB"]
    F --> G["Compare source query<br/>+ rule evaluation health"]
```

## 3. Preparing the Environment and `promtool` Version

`promtool` ships alongside Prometheus. To avoid parser/evaluator mismatches between tests and deployment, use **`promtool` matching the target Prometheus Server version**, especially when expressions use native histograms, feature flags, or newer PromQL functions.

```bash
promtool --version
promtool check rules --help
promtool test rules --help
```

If running inside a container with Prometheus/promtool, mount rule files and fixtures into that environment; **do not assume** every runtime image includes a shell or identical paths. On Windows, invoke `promtool.exe`; Unix shell examples below only illustrate usage.

### 3.1. Three Files with Distinct Roles

A typical lab structure:

```text
prometheus-lab/
├── prometheus.yml        # Server config, with rule_files pointing to rules.yml
├── rules.yml             # Recording/alerting rules run by Prometheus
└── rules.test.yml        # Synthetic inputs and expected outputs for promtool
```

**These are illustrative filenames in the lesson.** The lesson guides how to create and test them in your own lab or repo; they are not files created beside this documentation.

| File | Passed to which command? | Loaded into Prometheus Server? |
|---|---|---|
| `prometheus.yml` | `promtool check config prometheus.yml` | **Yes**, as main configuration |
| `rules.yml` | `promtool check rules rules.yml` | **Yes**, if listed in Server `rule_files` |
| `rules.test.yml` | `promtool test rules rules.test.yml` | **No**; this is a unit test fixture |

Never put `tests`/`input_series` inside `rules.yml` expecting Prometheus to load it: recording rule files use a different schema than unit test files. Conversely, `promtool test rules` takes the **test filename**, from which it locates rule files listed in the test's `rule_files`.

## 4. Primary Example Set: Three HTTP Traffic Recording Rules

To build a self-contained hand-calculable example, assume Counter metric:

```text
http_requests_total{job="api",instance="a",code="200"}
http_requests_total{job="api",instance="a",code="500"}
http_requests_total{job="api",instance="b",code="200"}
```

Each series counts requests for an instance and HTTP status. Real labels might be `status`, `status_code`, `uri`, or `outcome` depending on framework; **examples here use `code` consistently throughout**. Synthetic test fixtures require no live exporter.

Goals of the three rules:

1. `job:http_requests:rate5m` — total requests/s for `job="api"`.
2. `job:http_5xx:rate5m` — HTTP 5xx/s for the job.
3. `job:http_5xx:ratio5m` — 5xx ratio when total requests/s is positive. When **there is no 5xx series yet a valid denominator exists**, assume the app emits 5xx Counters only after errors occur and allow **falling back numerator to 0**.

### 4.1. Complete Contents of `rules.yml`

```yaml
groups:
  - name: api-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: job:http_5xx:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{
                job="api",
                code=~"5.."
              }[5m]
            )
          )

      - record: job:http_5xx:ratio5m
        expr: |
          (
            (
              job:http_5xx:rate5m
              or on (job)
              (0 * job:http_requests:rate5m)
            )
            /
            on (job)
            job:http_requests:rate5m
          )
          and on (job)
          (job:http_requests:rate5m > 0)
```

**Step-by-step meaning:**

- `rate(counter[5m])` computes growth rate of **each Counter series first**, handling per-instance/status resets.
- `sum by(job)` sums rates by job, dropping `instance` and `code`; output has units of requests/s.
- `code=~"5.."` selects 3-character HTTP 5xx status values starting with 5 (e.g., 500, 502, 503). Adjust if your exporter emits non-3-character status strings.
- `or on(job)(0 * requests_rate)` creates a **zero carrying the denominator's `job` label** when 5xx series are completely absent, yet **does not** conjure a job out of thin air when the denominator itself is absent.
- `and on(job)(requests_rate > 0)` suppresses ratio results when there are no requests (denominator = 0); avoids treating `0/0` as 0%.
- All three rules belong to **the same group**, evaluated **sequentially in order of appearance** at the same evaluation timestamp. The third rule can consume outputs from the first two rules **within the same group evaluation cycle**.

**Crucial note on instrumentation contracts:** zero-fallback in this lesson is valid only when **absence of 5xx series** strictly means zero errors *and* the denominator accurately covers all requests. If 5xx metrics could disappear due to scrape failures, metric relabeling, or broken instrumentation, zero-fallback hides observability outages. In production, pair this with dedicated `up`/target inventory alerts.

### 4.2. `prometheus.yml` Referencing the Rules

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - rules.yml

scrape_configs:
  - job_name: api
    static_configs:
      - targets:
          - api-a:8080
          - api-b:8080
```

This is only a lab config example; in real environments, configure appropriate targets, paths, authentication, TLS, and discovery. If `http_requests_total` lacks `job="api"` as written in the rule, `promtool check rules` **still PASSES**, yet runtime outputs stay empty. Static checks therefore cannot replace verifying live labels/targets.

## 5. Structural Checking with `promtool check rules`

In the directory containing `rules.yml`, run:

```bash
promtool check rules rules.yml
```

If the rule file is valid, the command returns **exit code 0** and a success message (e.g., how many rules were parsed); output details depend on version. This quickly catches:

- Invalid YAML indentation or malformed `groups/rules` structure.
- Missing `record`/`expr`, invalid rule names, unsupported fields.
- PromQL syntax errors such as mismatched parentheses or invalid range selectors.
- Certain duplicate-rule lint checks depending on version and flags.

On promtool versions supporting these flags:

```bash
promtool check rules --lint=all --lint-fatal rules.yml
```

`--lint-fatal` causes lint warnings to fail CI jobs. Check `promtool check rules --help` on your pipeline version; do not assume newer flags exist on older Prometheus releases.

### 5.1. With Multiple Rule Files

```bash
promtool check rules rules-api.yml rules-platform.yml
```

`promtool check rules` checks **the specified rule files**, without reading `prometheus.yml` or scrape configurations. To validate **the full Prometheus configuration along with referenced rule files**, run:

```bash
promtool check config prometheus.yml
```

`check config` validates rule files referenced by the config plus all other config sections. Even so, it does not connect to exporters to verify `http_requests_total` exists or has matching labels. Never skip `test rules` and runtime checks.

### 5.2. Passing Syntax Checks Does Not Guarantee Correct Math

For example, this file is still syntactically valid:

```yaml
groups:
  - name: wrong-business-logic
    rules:
      - record: job:http_5xx:ratio5m
        expr: |
          avg by (job) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
```

Yet it returns the **average of error requests/s across series**, not the **error ratio over total requests**. The checker cannot infer business intent from the name `ratio5m`; only **tests with expected answers** catch this class of errors.

## 6. Structure of `promtool test rules`

A unit test file usually contains:

```yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: a-test-case
    interval: 1m
    input_series:
      - series: 'metric{label="value"}'
        values: '1+1x6'
    promql_expr_test:
      - expr: metric
        eval_time: 5m
        exp_samples:
          - labels: 'metric{label="value"}'
            value: 6
```

This is a **syntax skeleton** to see the fields; the next section tests the three HTTP rules from Section 4.

| Field | Belongs to? | Meaning |
|---|---|---|
| `rule_files` | Root of test file | List of **rules files** to load, typically resolved relative to the test file directory |
| `evaluation_interval` | Root of test file | Rule evaluation cadence in the test, usually defaulting to 1 minute |
| `tests[]` | Root of test file | Independent test groups/scenarios, each with isolated fixtures |
| `name` | Each test group | Scenario name for locating failures, not the rule group name |
| `interval` | Test group | Spacing between simulated **input samples** |
| `input_series[]` | Test group | Individual input series with labels and sample values |
| `promql_expr_test[]` | Test group | PromQL expressions to verify at specified timestamps |
| `expr` | Each test expression | Can be a **recorded metric name** created by a rule, or any PromQL expression |
| `eval_time` | Each test expression | Elapsed time from the scenario's start, e.g., `6m` |
| `exp_samples[]` | Each test expression | **Complete list** of expected samples including labels and values |

`promql_expr_test` is not limited to recording rules: you can also test raw expressions like `sum(rate(...))` for comparison. However, when testing rule outputs, set `expr` to **the `record`ed metric name** so you verify both the output name/labels and the value produced by the rule.

## 7. `values:` Sample Syntax

Promtool provides compact shorthand to define data across time steps:

| Value string | Expanded sequence | Meaning |
|---|---|---|
| `'0 10 20 30'` | 0, 10, 20, 30 | Four consecutive sample values |
| `'0+60x5'` | 0, 60, 120, 180, 240, 300 | **6 samples**: one initial value plus **5 steps adding 60** |
| `'1x4'` | 1, 1, 1, 1, 1 | Shorthand for `1+0x4` |
| `'100-10x3'` | 100, 90, 80, 70 | Three steps subtracting 10 |
| `'0+120x8'` | 0, 120, …, 960 | **9 samples**, handy for building Counters |
| `'1 _ _ stale'` | 1, missing, missing, stale | `_` is a **missing sample**, `stale` is a stale marker |
| `'1 _x3 stale'` | 1, three gaps, stale | Compact notation for missing samples |

**Important:** `0+60x5` is not 5 samples; it produces **6 samples** at minutes 0, 1, 2, 3, 4, 5 if `interval: 1m` and start=0. Miscounting samples often causes you to test `rate(...[5m])` before enough data exists.

### 7.1. Input `interval` Differing from `evaluation_interval`

With:

```yaml
evaluation_interval: 1m
tests:
  - interval: 30s
    input_series:
      - series: 'demo_counter{job="api"}'
        values: '0+30x10'
```

- Input samples appear at 0s, 30s, 60s, ... 300s.
- Rules evaluate on `evaluation_interval: 1m` (unless the rule group specifies its own `interval`).
- `eval_time: 5m` is the **output assertion time** inside the scenario, not "wait 5 real minutes".

Tests run in **simulated time**. You never wait in wall-clock time for 5, 10, or 60 minutes; simply supply enough samples in the fixture.

### 7.2. `_` Does Not Equal 0; `stale` Is Not an Empty String

```yaml
- series: 'up{job="api",instance="a"}'
  values: '1 1 _ _ stale _'
```

- `0` is a **present sample** whose value is zero.
- `_` represents an input timestamp with **no sample**.
- `stale` marks the timestamp where the series is no longer current.

When testing `rate` on a Counter with gaps, never assume the value becomes 0 due to missing samples. A window with 0 or 1 Counter sample cannot yield a valid rate; a span with 2 samples still involves extrapolation and reset handling.

## 8. Complete Unit Test File: `rules.test.yml`

Below is a **reference fixture** for the three rules of `rules.yml` in Section 4. Series use only `job`, `instance`, and `code` to clearly isolate label aggregation.

```yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: with-5xx-errors
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0+60x8'
      - series: 'http_requests_total{job="api",instance="a",code="500"}'
        values: '0+60x8'
      - series: 'http_requests_total{job="api",instance="b",code="200"}'
        values: '0+120x8'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 4
      - expr: job:http_5xx:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_5xx:rate5m{job="api"}'
            value: 1
      - expr: job:http_5xx:ratio5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_5xx:ratio5m{job="api"}'
            value: 0.25

  - name: no-5xx-series
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0+120x8'
      - series: 'http_requests_total{job="api",instance="b",code="200"}'
        values: '0+60x8'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 3
      - expr: job:http_5xx:rate5m
        eval_time: 6m
        exp_samples: []
      - expr: job:http_5xx:ratio5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_5xx:ratio5m{job="api"}'
            value: 0

  - name: no-traffic
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0+0x8'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 0
      - expr: job:http_5xx:ratio5m
        eval_time: 6m
        exp_samples: []
```

After creating `rules.yml` and `rules.test.yml` **in the same directory** inside your lab, run:

```bash
promtool check rules rules.yml
promtool test rules rules.test.yml
```

**Expected:** checker and test command finish successfully on a compatible Prometheus version. This lesson only provides instructions for you to run in your own lab; while authoring this documentation, no `promtool` commands were executed on behalf of the learner.

### 8.1. Why Is `value: 4` Correct?

Inputs for the first scenario:

| Series | Increase per 1 minute | Steady `rate(...[5m])` | Notes |
|---|---:|---:|---|
| instance a, code 200 | +60 | 60/60 = **1 request/s** | Counter grows steadily |
| instance a, code 500 | +60 | 60/60 = **1 request/s** | One 5xx branch |
| instance b, code 200 | +120 | 120/60 = **2 requests/s** | Counter grows steadily |
| **Total job api** | **+240/minute** | **4 requests/s** | Sum of per-series rates |

At `eval_time: 6m`, input samples span multiple minutes. `rate` over steadily increasing series produces the exact rates above; `sum by(job)` yields **4**. Do not take `240` and call it requests/s — 240 is **requests per minute**, which must be divided by 60 seconds.

### 8.2. Why Does the Ratio Equal 0.25?

In the same scenario:

\[
\text{5xx rate} = 1\ \text{request/s}
\]

\[
\text{total rate} = 1 + 1 + 2 = 4\ \text{requests/s}
\]

\[
\text{5xx ratio} = \frac{1}{4}=0.25=25\%
\]

The rule writes the ratio **0.25** (without multiplying by 100). Grafana can format a 0–1 fraction as **25%**; do not multiply by 100 in the rule and format as a fraction a second time.

### 8.3. Why Must the No-5xx Scenario Have Two Different Results?

The second scenario intentionally **provides no `code="5xx"` series at all**:

- `job:http_requests:rate5m` still has data, equal to **3 requests/s**.
- `job:http_5xx:rate5m` is an **empty vector**, not a series equal to 0.
- The ratio rule uses `or on(job)(0*requests_rate)` to synthesize zero **for the exact labelset of jobs having a denominator**, yielding ratio = **0**.

**Test both:** if you only test ratio = 0 without testing that the error-rate rule produces an empty vector, you may miss badly designed inputs or a rule that prematurely zero-fills.

### 8.4. Why Must the No-Traffic Scenario Not Record 0%?

The third scenario emits a Counter whose value **never increases**, so request rate = **0**. Numerator has no 5xx series. Fallback produces a 0 numerator; dividing `0/0` produces `NaN` before `requests_rate > 0` filters out the result. The final ratio rule **emits no elements**.

This enforces the policy "**no traffic ⇒ ratio undefined/N/A**", instead of misleadingly reporting 0%. If business needs require reporting a different value for zero traffic, define and test it explicitly while maintaining scrape-loss alerts.

## 9. Reading Results and Debugging Failing Tests

`promtool test rules` compares **actual** sample sets against `exp_samples`. On failure, output typically points to the test, expression, and expected/actual diff. Inspect three layers:

1. **Metric name:** does `job:http_requests:rate5m` match `record`? Do not confuse names from `prometheus.yml`.
2. **Labels:** did `instance`/`code` leak into output? Did you accidentally use `sum without(code)` and keep `instance`, contrary to the intended `sum by(job)`?
3. **Values and timestamps:** did `rate` have at least two samples, does the query use the right window, did a Counter reset, and are units requests/s vs. requests/minute?

Suppose you intentionally break the first test:

```yaml
- expr: job:http_requests:rate5m
  eval_time: 6m
  exp_samples:
    - labels: 'job:http_requests:rate5m{job="api"}'
      value: 5 # Intentionally wrong; actual result from fixture is 4.
```

When a test FAILS expecting 5 vs. actual 4, **do not "fix" it by multiplying the rule by `* 1.25`**. First calculate by hand, check fixture samples, check `rate → sum` order, dropped labels, and the definition of request rate.

### 9.1. Labels Are Part of the Answer

Suppose expected is:

```text
job:http_requests:rate5m{job="api"} 4
```

Yet the actual rule returns:

```text
job:http_requests:rate5m{job="api",instance="a"} 2
job:http_requests:rate5m{job="api",instance="b"} 2
```

They sum to 4, yet **the rule fails requirements**: the user wanted one series **per job**, not two series **per instance**. Unit tests must assert **full labels and series counts**, not merely a single total number.

### 9.2. What Does `exp_samples: []` Mean?

```yaml
- expr: job:http_5xx:ratio5m
  eval_time: 6m
  exp_samples: []
```

This asserts **zero samples exist in the result at evaluation time**, unlike:

```yaml
- expr: job:http_5xx:ratio5m
  eval_time: 6m
  exp_samples:
    - labels: 'job:http_5xx:ratio5m{job="api"}'
      value: 0
```

An alert or rule can radically change meaning when a developer swaps an empty vector for zero just so "dashboards have no gaps".

## 10. `eval_time` and the `rate` Window

Sample sequence `0+60x8` at `interval: 1m` produces samples:

```text
T (min)    Counter (branch growing 60/min)
 0         0
 1         60
 2         120
 3         180
 4         240
 5         300
 6         360
 7         420
 8         480
```

`rate(counter[5m])` at `6m` inspects samples in **(1m,6m]**: left boundary open, right closed. For a uniformly growing sequence, `rate` still equals 1/s regardless of whether exact sample count in the interval differs from a naive "6 samples" count.

**Common traps:**

- `eval_time: 0m`: only one sample exists at t=0, so `rate(...[5m])` lacks two samples. Rule output may be **empty**, even though the raw Counter exists.
- `eval_time: 1m`: two samples may exist to compute a rate, yet short-history extrapolation behavior must be understood; key tests should pick timestamps after sufficient history builds up.
- `eval_time: 6m`: enough history exists for steady rates; easy to compare against hand calculations.
- `eval_time` is not real-world wall-clock time; `promtool` builds test data at simulated test timestamps.

### 10.1. Testing with a Custom Start Timestamp

Per recent Prometheus docs, each test group can specify `start_timestamp` (Unix timestamp or RFC3339). Example:

```yaml
tests:
  - name: test-with-start-timestamp
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'demo_gauge{job="api"}'
        values: '1 2 3 4'
    promql_expr_test:
      - expr: demo_gauge
        eval_time: 2m
        exp_samples:
          - labels: 'demo_gauge{job="api"}'
            value: 3
```

When `start_timestamp` is set, both samples and `time()` anchor at that timestamp; `eval_time` **remains a relative offset** from that start. This field may not exist on very old promtool versions; check version docs if the parser reports an unknown field.

## 11. Testing Counter Resets Without Inverting Order

Counters commonly reset to 0 after an app restarts. Prometheus `rate` detects resets **per individual series**; summing raw Counters before calling `rate` allows another instance's growth to mask a reset.

**Right pattern:**

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Semantically error-prone pattern (a case that can be syntactically valid via subquery):**

```promql
rate(
  (
    sum by (job) (http_requests_total{job="api"})
  )[5m:1m]
)
```

You can extend fixtures with a sudden Counter drop:

```yaml
tests:
  - name: counter-reset
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0 60 120 180 0 60 120 180 240'
      - series: 'http_requests_total{job="api",instance="b",code="200"}'
        values: '0+60x8'
    # Write promql_expr_test and exp_samples after computing per-series rate,
    # accounting for reset/extrapolation at the chosen eval_time.
```

**Be careful with expected values:** a counter dropping to 0 at one scrape does not imply exactly 60 requests occurred right before reset; requests right prior to restart may have gone **unobserved**. Because `rate` computes over stored samples plus extrapolation, compute expectations from the fixture and algorithm rather than forcing a "desired business throughput" that the data does not express.

Add dedicated tests for:

- Counter dropping due to reset on one instance.
- Counter continuing to rise on another instance.
- A missing sample at `_`.
- Different `code` labels initializing at different times.

Those cases test `rate → sum` order far more rigorously than steady linear growth.

## 12. Missing Data and Staleness: Testing to Prevent "False Green"

A rule file passing on continuous data may misbehave when an exporter disappears. Promtool supports missing and stale samples:

```yaml
tests:
  - name: target-stale
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0 60 120 stale _ _ _ _ _ _ _'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 10m
        exp_samples: []
      - expr: job:http_5xx:ratio5m
        eval_time: 10m
        exp_samples: []
```

By `10m`, no raw Counter samples remain inside the trailing 5-minute window for `rate`, yielding no recording output. In production, missing samples must pair with alerts on `up` and target inventory.

**Never claim "once `stale` hits, every `rate[5m]` immediately turns empty"**: range selectors may still read pre-stale samples inside the window; output depends on timing, sample count, and staleness handling. Testing at `10m` deliberately picks a point far enough out for emptiness to be clear.

### 12.1. When Both Numerator and Denominator Are Absent

With `E or on(job) (0*R)`, fallback can only synthesize zero if `R` **has a series**. If `R` is also absent, the ratio rule emits nothing too. Do not use:

```promql
# Can create a zero WITHOUT the job label.
job:http_5xx:ratio5m or vector(0)
```

to hide missing data. `vector(0)` does not synthesize a zero series for each disappeared job/instance; it can render an "unlabeled blank job" on dashboards looking like valid data.

## 13. Minimum Test Suite for a Critical Recording Rule

| Test case | Sample data | Expected outcome |
|---|---|---|
| Baseline data | Two instances with steadily growing counters | Rule returns expected rate, labels, ratio |
| No 5xx series | Denominator present, numerator absent | Raw error rate empty; ratio zero **if metric contract allows** |
| Zero traffic | Counter present yet flat | Request rate 0; ratio empty/N/A |
| No inputs | `input_series: []` or unmatched selector | Recording result empty |
| Target stale | Counter vanishes and window drains | Rate/ratio empty; verify coverage alerts separately |
| Counter reset | One instance resets, another rises | `rate` per Counter before `sum`; no reset inflation |
| Missing sample | `_` gap mid-series | Rate handles gap from real samples without filling 0 |
| Extra/changed labels | Add `route`/`code`/`environment` | `by(...)` yields exact labelset without mixing envs |
| Multiple jobs | `job=api` and `job=worker` | Rule filters cleanly without mixing series |
| Denominator violation | Denominator 0, numerator positive | Never emits fake 0%; define no-traffic policy |
| Different sample types | Native histogram, if rule handles histograms | Compatible version and functions, expected type/value |
| Cadence mismatch | 15s input vs. 1m evaluation | Window span and sample count understood |

**Priority rule:** test more than "happy-path values". Cases for missing data, wrong labels, and resets catch far worse production bugs than adding extra tests on uniformly increasing Counters.

## 14. Never Ignore Label and Data-Type Semantics

### 14.1. Merging Environments Can Still PASS on Simple Fixtures

If a system has `environment="production"` and `"staging"`, rule:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**merges both environments** unless the selector filters a specific environment. With a fixture containing only production, unit tests PASS while the rule remains broken on multi-environment clusters.

Two fixes depending on goal:

```promql
# Record production only.
sum by (job) (
  rate(http_requests_total{job="api",environment="production"}[5m])
)
```

```promql
# Keep separate series per environment.
sum by (job, environment) (
  rate(http_requests_total{job="api"}[5m])
)
```

When editing a rule, **update test fixtures too** so at least two environments are present; otherwise tests still fail to prove the rule separates groups.

### 14.2. Recording Rule Metric Name and Resulting Labels

Example:

```yaml
- record: job:http_requests:rate5m
  expr: sum by (job) (rate(http_requests_total[5m]))
  labels:
    owner: platform
```

Results are stored as `job:http_requests:rate5m` with `owner="platform"` added/overwritten. Tests must expect that label:

```yaml
exp_samples:
  - labels: 'job:http_requests:rate5m{job="api",owner="platform"}'
    value: 4
```

If group and rule `labels` define the same key, the **rule-level label** overrides it in output. Avoid overriding labels like `job`/`instance` unless deliberately intended; it risks collisions or losing source identity.

### 14.3. Classic vs. Native Histograms Require Different Tests

A rule computing p95 from a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

must have fixtures for every `_bucket{le="..."}`, where classic buckets are **cumulative across thresholds** and `+Inf` holds total observations. Tests should assert both bucket labels and estimated p95 rather than averaging replica p95s.

For native histogram samples, promtool supports **native histogram notation** in `values` on corresponding versions; never use classic float fixtures and claim the native histogram branch is tested. For schema/bucket conversions, consult **version-specific docs** and add matching tests when actually using that sample type.

## 15. Group Order, Rule Dependencies, and `group_eval_order`

Within a **rule group**, Prometheus evaluates rules sequentially in order of appearance at the same evaluation timestamp. That is why the three rules in Section 4 sit together in `api-rates`, with request/error rates **before** ratio.

**If split across multiple rule groups:**

```yaml
groups:
  - name: api-base
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

  - name: api-derived
    interval: 1m
    rules:
      - record: job:http_requests:rate5m:scaled
        expr: job:http_requests:rate5m * 100
```

Never rely on **the order of two groups** to ensure a dependent rule sees fresh same-cycle results in production: groups have independent schedules and may run concurrently. Test fixtures may declare:

```yaml
group_eval_order:
  - api-base
  - api-derived
```

This field only defines **evaluation order of listed groups within the unit test** at the same timestamp. It **does not turn production runtime into a synchronous cross-group pipeline**. For tight dependencies, keep related rules in the same group, or tolerate and test the lag explicitly.

### 15.1. `interval` and `query_offset`

A group can set:

```yaml
groups:
  - name: api-rates
    interval: 1m
    query_offset: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
```

`query_offset` shifts group evaluation to an **earlier** timestamp to wait for scrape/remote-storage samples; support and defaults vary by version. Changing offset shifts which samples exist at the evaluation timestamp; fixtures and expected times must reflect that. Never treat offset as a general cure for broken exporters.

## 16. Floating-Point Comparison and `fuzzy_compare`

`rate`/`histogram_quantile` involve floating-point math, interpolation, and extrapolation. Hand-computed `0.1` might not match the machine result bit-for-bit in the mantissa.

Test files can set:

```yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
tests:
  # ...
```

Per Prometheus docs, `fuzzy_compare` only **very slightly relaxes** float comparisons (essentially ignoring tiny differences in the last mantissa bits). It **does not** tolerate expecting 0.20 when actual is 0.25, nor large threshold drift or label mismatches.

**Prefer designing fixtures with cleanly representable outputs**, like 4 req/s and 0.25 ratio in this lesson, so tests keep the default `fuzzy_compare: false` and remain easy to debug. Enable fuzzy only for harmless rounding noise, and document why.

## 17. Distinguishing Unit Tests from Deployment Validation

### 17.1. What Unit Tests **Cannot** Check

Even when every scenario in `rules.test.yml` PASSES, production can still fail because:

- `/metrics` is not scraped properly due to wrong `metrics_path`, TLS/auth, target discovery, or relabeling.
- Exporter renamed `status` to `code`, breaking rule selectors.
- Counters reset/churn far more frequently than demo fixtures.
- Prometheus failed to load the file due to bad `rule_files` path, permissions, or failed reload.
- Rule evaluations time out or miss ticks due to large cardinality or slow TSDB.
- Alerting/recording outputs have not accumulated enough samples after a fresh deploy.
- Downstream Grafana or `remote_write` cannot read series due to differing labels/retention.
- Another rule collides on metric name/labelset, causing write conflicts.

Therefore treat `promtool test rules` strictly as **behavioral proof against modeled inputs**, not an end-to-end certificate for the entire pipeline.

### 17.2. Pre-Reload Checks

```bash
promtool check config prometheus.yml
promtool check rules rules.yml
promtool test rules rules.test.yml
```

The last command runs on synthetic fixtures, not production TSDB. Running all three before reload is a **safety checklist**, not a replacement for code review and canary validation.

## 18. Reloading Prometheus and Verifying Loaded Rules

Prometheus reloads config/rules via **SIGHUP** or the HTTP lifecycle API if enabled. Never expose the lifecycle endpoint publicly, as anyone with access could trigger config reloads.

HTTP example when Prometheus launched with `--web.enable-lifecycle`:

```bash
curl --fail --silent --show-error \
  -X POST \
  http://127.0.0.1:9090/-/reload
```

If HTTP lifecycle is disabled, use the platform's admin mechanism (e.g., sending SIGHUP to the process) or Operator/orchestrator reload flow. **Never assume** POST reload works in every cluster.

Verify loaded rules:

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules?type=record'
```

`/api/v1/rules` returns loaded rule groups and rules. Filtering `type=record` focuses on recording rules; exact fields/flags vary slightly by version. Look for group `api-rates` and record names `job:http_requests:rate5m`, `job:http_5xx:rate5m`, `job:http_5xx:ratio5m`.

**Do not just check HTTP 200:** the API can return 200 while a rule shows `health=err`, yields zero series, or has not evaluated yet. Inspect logs and `state`/`lastError` fields when present.

### 18.1. Query Newly Written Metrics

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=job:http_requests:rate5m{job="api"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=job:http_5xx:ratio5m{job="api"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Check `data.result[].metric` (labels), `data.result[].value` (timestamp + float string), and `warnings`/`infos` if returned. If the metric does not appear, check:

1. Is the rule loaded?
2. Has the group completed at least one evaluation cycle?
3. Do input Counters/`rate` have enough samples?
4. Does `job="api"` match actual data?
5. Did the rule return an empty vector due to missing numerator/denominator or zero traffic?
6. Were there evaluation errors, limit breaches, or duplicate labelsets?

### 18.2. Comparing Raw PromQL Against Recording Result at **the Same Timestamp**

Rules evaluate on the group's cadence (e.g., every 1 minute), whereas a Grafana instant query evaluates at the timestamp chosen by the panel/refresh. If timestamps differ, outputs diverge even when the rule is completely accurate.

For a fair comparison, pick a timestamp `T` where the rule has evaluated, and compare:

```promql
job:http_requests:rate5m{job="api"}
```

against:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

at **the same `T`** on the same Prometheus source. For time ranges, compare once the rule has built history (a recording metric cannot have samples before its first run unless pre-existing data existed).

**With `query_offset` or rule dependencies**, querying raw at `T` may not examine the same "data time" as the rule; adjust comparison for offset and cadence. Production also introduces scrape jitter, staleness, remote storage lag, and Counter resets.

## 19. Self-Monitoring the Rule Engine

Prometheus exposes rule-evaluation metrics; names vary slightly across versions, so verify against `/metrics` on your Prometheus Server. Common names:

```promql
# Number of failed rule evaluations over a 5-minute window.
increase(prometheus_rule_evaluation_failures_total[5m])
```

```promql
# Rule group evaluations skipped due to slow evaluation.
increase(prometheus_rule_group_iterations_missed_total[5m])
```

```promql
# Duration of the most recent rule group evaluation, if exposed.
prometheus_rule_group_last_duration_seconds
```

**Do not confuse:** a rule evaluation with `health=ok` yet **empty output** when input data is absent can still be normal PromQL behavior; evaluation failure metrics do not necessarily increment when a selector matches nothing. Monitor **output series counts**, expected inventory, and source data quality as well.

### 19.1. Slow Rule Groups Create Gaps

If evaluating a group takes longer than its interval, Prometheus may **skip the next cycle**, leaving gaps in recorded series. `prometheus_rule_group_iterations_missed_total` helps catch this. When it happens:

- Narrow selectors and trim unneeded cardinality.
- Split heavy rules by purpose with sensible cadences/intervals.
- Reduce subquery range/resolution if ultra-fine detail is unneeded.
- Layer recording rules thoughtfully while watching cross-group dependencies.
- Check query limits, TSDB I/O, memory, and CPU.

**Never simply increase rule group interval** to cut execution frequency if SLOs/alerting require fast reaction. Balance compute cost against data freshness.

### 19.2. Rule Output Cardinality

A recording rule writes **one new series per labelset** returned by its expression. If `expr` keeps `pod`, `instance`, `route`, or `user_id`, output series counts climb fast, appending samples into TSDB on every evaluation.

Example:

```promql
# Group precisely by job; drop pod/route if unneeded.
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

With `sum by(job,route,instance)`, output can jump to thousands of series instead of one. Tests must assert **output labels** alongside series counts; both CI and runtime monitoring should watch storage impact.

## 20. Checking in CI/CD

A minimal pipeline:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run inside the lab directory containing rules.yml and rules.test.yml.
promtool --version
promtool check rules rules.yml
promtool test rules rules.test.yml

# If full prometheus.yml and referenced files are present:
promtool check config prometheus.yml
```

`set -e` stops the pipeline on any nonzero exit; `-u` catches unset shell variables, and `pipefail` prevents masking command failures inside pipelines. In GitHub Actions/GitLab CI/Jenkins, use a Prometheus/promtool image or binary **pinned to your deployed version**, rather than pulling an uncontrolled `latest` tag.

### 20.1. JUnit Output and Filtering Tests

Supported promtool versions can emit unit test results in JUnit XML for CI reporting:

```bash
promtool test --junit ./promtool-junit.xml rules rules.test.yml
```

`--junit` is a flag on `promtool test` (placed before subcommand `rules`); check `promtool test --help` on your installed binary.

To run only test groups matching a regex:

```bash
promtool test rules --run 'with-5xx-errors' rules.test.yml
```

`--run` is documented in current CLI docs; older promtool versions may not support it. Run the full suite on main CI pipelines rather than filtered subsets used during local debugging.

### 20.2. Review Both Fixtures and Expected Answers

A test can "PASS" simply because the author edited **expected** values to match a broken rule instead of catching the bug. For rule PRs, reviewers should verify:

- Which business question does the fixture represent?
- Were expected values derived from an **independent formula** or copied from current output?
- Are units, time windows, and labelsets checked?
- Are missing series, zero traffic, and resets/staleness covered?
- Does adding a label create new series or affect multiple dashboards?
- Does the rule edit alter SLO/alert semantics or retention?

**Prioritize behavioral review**, not just reading YAML diffs.

## 21. Limitations and Version Traps

### 21.1. Unit Test Results Depend on PromQL Version

Prometheus evolves features and sample types across releases, particularly native histograms and experimental functions. Running `promtool` from a different version than the Server can cause:

- `check rules` accepting or rejecting differing syntax.
- `test rules` lacking support for a new sample type/function or requiring feature flags.
- Slight differences in histogram/annotation interpolation.
- Newer YAML fields flagged as unknown fields on older versions.

**Mitigation:** pin `promtool` to match production, consult docs for that exact release, and upgrade together. For experimental features, confirm both **check** and **test** support them, as parser checks and evaluation engines can occasionally lag each other.

### 21.2. Tests Do Not Directly Measure Scraping or Remote Write

`input_series` simulates **samples already inside the query store**, not service discovery → relabeling → scraping → TSDB. To validate labels post-discovery/relabeling, run a separate integration test with a real target/fixture exporter. To verify `remote_write`, inspect remote backend sync, ingestion limits, and labels kept by `write_relabel_configs`.

### 21.3. Rule Group `limit` and Runtime Errors

A rule group can use `limit` to cap output series. When an expression returns more series than the limit, Prometheus can mark an evaluation error and **drop the desired outputs**. That will not surface in small unit tests with a handful of series. Measure cardinality in canary and watch rule evaluation failures rather than trusting `sum` syntax alone.

## 22. Troubleshooting Table

| Symptom | Likely cause | How to inspect |
|---|---|---|
| `promtool check rules` FAILS | Invalid YAML/PromQL, bad rule name, unknown field | Check line number, indentation, parser message |
| `promtool check rules` PASSES yet `test rules` FAILS | Wrong logic/labels/values/expected time | Calculate by hand; compare input/expected/actual |
| `rule_files` cannot find `rules.yml` | Wrong relative path | Place test next to rules or fix path relative to test file |
| Expected 5 samples yet `0+60x5` gives 6 | Misunderstood `xN` expansion | List timestamps 0..N explicitly by hand |
| Rate at 0m is empty | Fewer than two Counter samples | Pick `eval_time` once data accumulates |
| Result is 4 instead of 240 | `rate` unit is requests/s, not /min | Divide Counter delta by seconds |
| Ratio 0% in test yet empty in prod | Prod numerator/denominator differ from fixture | Inspect real live labels and series |
| Ratio empty during no traffic | `and` intentionally filters denominator = 0 | Often right N/A policy; verify requirement |
| Labels differ from expected | Wrong `by`/`without`, rule label override | Compare full labelsets, not just numeric values |
| Two test groups interfere | Misunderstood test isolation or stale rule state | Separate scenarios and declare per-test inputs |
| Rule PASSES tests yet no series at runtime | Not reloaded, no scrape, missing raw data, eval error | `/api/v1/rules`, `up`, source query |
| Runtime series has gaps | Missed evaluations, slow runs, restarts, staleness | Rule-group metrics, logs, query windows |
| Rule query differs from direct expression | Different evaluation timestamps, offset, shifting raw data | Align T, cadence, offset |
| Histogram test FAILS | Fixture type/schema differs from Prometheus version | Check native/classic samples and version docs |
| Lint warning does not fail CI | Lint fatal flag unset or CI misconfigured | Pass appropriate flags and check exit code |
| Rule fails with real series volume | Cardinality/query limits exceeded | Trim labels, optimize query, measure RAM/CPU |
| `promtool test rules` PASSES yet 5xx SLO is wrong | Live 5xx label differs from fixture or wrong SLI spec | Check instrumentation, statuses, denominator, SLO |

## 23. Hands-On Exercise 1 — Run the Standard Test Suite

In a lab folder, create the exact `rules.yml` from Section 4 and `rules.test.yml` from Section 8. Then run:

```bash
promtool --version
promtool check rules rules.yml
promtool test rules rules.test.yml
```

**Report requirements:**

1. Capture/note exit statuses and output messages of each command.
2. Hand-calculate throughput: instance a code 200 = 1 req/s, a code 500 = 1 req/s, b code 200 = 2 req/s.
3. State expected values for all three recording rules at 6m: **4 req/s**, **1 error/s**, **0.25**.
4. Explain why the no-5xx test produces an **empty** error-rate rule yet ratio **0**.
5. Explain why the no-traffic test produces request rate **0** yet **empty** ratio.
6. Verify output metric names/labels match `exp_samples` exactly.

**Pass criteria:** you do not merely report "3 tests PASS" — you can independently explain every value, label, and the meaning of empty vectors.

## 24. Hands-On Exercise 2 — Inject Intentional Bugs and Fix Them

### Part A: Wrong Grouping Label

Replace:

```promql
sum by (job) (rate(http_requests_total{job="api"}[5m]))
```

with:

```promql
sum by (job, instance) (rate(http_requests_total{job="api"}[5m]))
```

**Prediction:** `promtool check rules` still PASSES, yet the test expecting **one `job="api"` series of value 4** will FAIL because the rule emits per-instance series. Fix by restoring `sum by(job)` if the true SLI is job-wide; or if per-instance is the new requirement, update **rule name, expected labels, dashboards, and tests** to match the new spec.

### Part B: Wrong Unit

Change `rate` to `increase`:

```promql
sum by (job) (increase(http_requests_total{job="api"}[5m]))
```

**Prediction:** syntactically valid, yet the result has units of **requests over the window** (extrapolated), no longer requests/s. Keeping metric name `:rate5m` and expected `4` will fail the test. Never "fix" it by bumping the expected number to a huge value while keeping `rate5m`; the name must match the unit and meaning.

### Part C: Remove Zero-Fallback

Change the ratio rule to:

```promql
job:http_5xx:rate5m
/
on (job)
job:http_requests:rate5m
```

**Prediction:** the 5xx scenario still outputs `0.25`, yet the no-5xx-series scenario **no longer returns ratio 0**; tests FAIL. Discuss when zero-fallback is safe vs. when it hides instrumentation failures.

### Part D: Drop Positive-Denominator Guard

Keep the fallback yet remove `and on(job)(requests_rate > 0)`. In the zero-traffic scenario, ratio may evaluate to **`NaN`** from `0/0`, failing the empty expectation. Discuss why dashboards should display **N/A / no traffic** rather than 0% errors.

## 25. Hands-On Exercise 3 — Add Missing Data and Counter Reset Cases

1. Add a test group whose `values` include `_` and `stale`. Choose `eval_time` far enough out that the rate window drains; assert `exp_samples: []`.
2. Add a Counter reset on instance a. Hand-calculate expected rates over each segment, then write `promql_expr_test` for single-instance `rate` and job aggregation.
3. Add a series with `environment="staging"`. If the rule is production-only, add the label selector and update expectations accordingly.
4. Add a metric with `job="worker"`; verify the `job="api"` rule excludes worker series.
5. If your app needs metrics by `route`, rewrite the rule with `sum by(job,route)` and build fixtures with two routes; recompute output series count.
6. Set `evaluation_interval` in the fixture to 30s while group interval is 1m, then explain why you cannot assume every `eval_time` coincides with a rule evaluation.

**Deliverables:** test case YAML, expected sample labels/values, hand calculations (including anything undefined due to resets or gaps), and an explanation of which mistaken assumptions each test prevents.

## 26. CI and Production Rollout Checklist

| Check | Passing when |
|---|---|
| Rule ownership | Clear owner, group name, and SLI/SLO objective |
| Version | `promtool` matches Prometheus Server; feature flags compatible |
| YAML/PromQL | `promtool check rules` exits 0 |
| Config integration | `promtool check config` verifies Server config and `rule_files` |
| Logic | `promtool test rules` asserts values, labels, and empty cases |
| Coverage | Includes traffic, no-5xx, no-traffic, resets, missing/stale, multi-label |
| Units | Counters use `rate`/`increase` properly; 0–1 ratio vs. % consistent |
| Labels | `job`/`environment`/`instance` kept/dropped per spec |
| Dependencies | Dependent rules share a group or have explicit lag handling |
| Missing data | Does not turn every empty vector into zero; scrape alerts exist |
| Cardinality | Output series count fits TSDB budget |
| CI | Nonzero exit fails pipeline; broken tests never bypassed |
| Reload | Authorized reload/canary workflow; lifecycle never public |
| Runtime API | `/api/v1/rules?type=record` shows rule loaded and healthy |
| Runtime query | Recording series appear with expected labels/values |
| Time alignment | Raw expression and recording result compared at matching timestamp/offset |
| Performance | Rule evaluation failures/missed iterations monitored |
| Regression | Label/window/metric-name edits always accompanied by tests and review |
| Rollback | Prior rules revision and config recovery procedure ready |

## 27. Official Reference Documentation

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group/rule structure, `record`/`expr`, `interval`, `labels`, `limit`, and reloading configuration.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): schema for `rule_files`/`input_series`/`promql_expr_test`/`exp_samples`, `a+bxN` syntax, `_`, and `stale`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `check config`, `test rules`, `--run`, JUnit, and lint flags by version.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `evaluation_interval`, and reload.
- [Prometheus — HTTP API: Rules](https://prometheus.io/docs/prometheus/latest/querying/api/#rules): `/api/v1/rules`, filtering recording rules, and inspecting health.
- [Prometheus — HTTP API: Instant queries](https://prometheus.io/docs/prometheus/latest/querying/api/#instant-queries): `/api/v1/query`, timestamps, labels, and sample values.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, staleness, and time-based evaluation.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, extrapolation, and Counter resets.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on`, `or`, `and`, and vector matching.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): naming conventions, aggregation, dimensions, and readability.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reload, readiness, and lifecycle.

**Remember:** `promtool check rules` validates **syntax**, `promtool test rules` validates **behavior against sample data with expected outputs**, while runtime verification proves **Prometheus loaded and evaluated the rule against live data**. A trustworthy recording rule needs testing across values, labels, timestamps, and **missing-data** states. Both offline testing and production verification must preserve business semantics, not merely pass syntax checks.
