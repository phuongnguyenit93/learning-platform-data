# Checking Configuration and Rule Files with promtool

## 1. Why Check Before Prometheus Loads Configuration?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we build a monitoring chain from metrics, scraping, service discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, and cardinality/performance tuning. All of these components depend on two critical declaration layers:

- **Prometheus server configuration**, typically `prometheus.yml`: scrape/evaluation intervals, `scrape_configs`, `rule_files`, Alertmanager, remote write, supported TSDB-related settings, etc.
- **Rule files**, typically with the `.rules.yml` extension: groups of recording rules and alerting rules, PromQL expressions, `for`, labels, annotations, etc.

Even a single mistake can render the observability system non-functional. For example:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 45s
```

The YAML looks valid, yet **a scrape timeout longer than the scrape interval** is an invalid configuration. Or an expression:

```promql
rate(http_requests_total[5m)
```

has a mismatched bracket. If pushed straight into a rule file, Prometheus may reject loading the rules during check/reload, delaying incident detection.

**`promtool`** is the command-line tool bundled with the Prometheus project. It helps validate configuration, rule files, and write unit tests for recording/alerting logic **before configuration is loaded into a running server**. It is a preventive step in CI/CD and GitOps workflows, not a replacement for full integration/production testing.

> **Principle:** `promtool check config` returning success means the configuration passed the checks performed by that version of `promtool`; it **does not mean** targets are scrapable, PromQL has the right data, alerts have reached Alertmanager, or dashboards work as expected.

### 1.1. Learning Objectives

After this lesson in the **Testing** chapter, learners can:

1. Distinguish `promtool check config`, `promtool check rules`, `promtool test rules`, and several related check commands.
2. Understand how server config YAML structure differs from rule files and test fixtures.
3. Verify syntax/field schemas, the PromQL parser, referenced files, and duplicate rules within tool-supported limits.
4. Use `--syntax-only` intentionally without substituting its result for checking referenced documents.
5. Enable explicit linting and treat warnings as part of CI, including the meaning of `--lint-fatal`.
6. Write `promtool test rules` fixtures verifying recording rules, alert `for`, labels/annotations, non-firing conditions, missing/stale samples, and counter resets.
7. Distinguish **YAML**, **PromQL**, **business rule**, **runtime data**, and **alert delivery channel** errors.
8. Organize pre-merge/pre-reload validation workflows for plain Prometheus, Helm/GitOps, and Prometheus Operator.
9. Diagnose path, glob, version, Secret/CA read permission, loaded rule status, and target discovery errors.
10. Complete a safe lab with evidence and a production checklist.

**Scope of application:** examples use a Prometheus version with the `promtool` commands described in the official documentation. Flags may change by version; check `promtool --version` and `promtool check ... --help` in your own environment. The YAML files presented below are **illustrative fixtures**, not newly created files outside this Markdown article.

## 2. Placing `promtool` in the Right Spot in the Testing Workflow

### 2.1. There Is No Single "Check" Step Proving All Monitoring Works

```mermaid
flowchart TD
    SRC["Git: prometheus.yml<br/>rules.yml / tests.yml"] --> SCHEMA["promtool check config<br/>parser/schema/references"]
    SRC --> RULES["promtool check rules<br/>rule YAML + PromQL parser"]
    SRC --> TESTS["promtool test rules<br/>fixture + expected values/alerts"]
    SCHEMA --> GATE["CI gate / review"]
    RULES --> GATE
    TESTS --> GATE
    GATE --> DEP["Deploy/reload by owner"]
    DEP --> RUN["Prometheus runtime<br/>/status/config, /rules, /targets"]
    RUN --> Q["PromQL data / Grafana<br/>Alertmanager delivery"]
```

| Testing layer | Target | Tool | Needs running server? |
| --- | --- | --- | --- |
| Server configuration | Valid schema, supported references/limits | `promtool check config` | No |
| Rule files | Valid YAML, parseable expressions, lint | `promtool check rules` | No |
| Recording/alert logic | Correct output on simulated data | `promtool test rules` | No |
| Web TLS/auth config | Validate separate web-config file | `promtool check web-config` | No |
| Exporter exposition | Lint text metrics payload | `promtool check metrics` | No Prometheus server needed; needs metrics content |
| Discovery | Discovered targets and relabeling | `promtool check service-discovery` | May require SD/cluster API access |
| Prometheus runtime | Loaded config/rules, targets, and errors | HTTP API, metrics, logs | **Yes** |
| Notification path | Alert firing, routing/silence/receiver | Alertmanager/notification tests | **Yes** |

### 2.2. Three Easily Confused YAML Types

**Prometheus server config:**

```yaml
global:
  scrape_interval: 30s
rule_files:
  - rules/checkout.rules.yml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['checkout.internal.example.org:8080']
```

**Prometheus rule file:**

```yaml
groups:
  - name: checkout-health
    rules:
      - alert: CheckoutDown
        expr: up{job="checkout"} == 0
        for: 2m
```

**promtool unit-test fixture:**

```yaml
rule_files:
  - ../rules/checkout.rules.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-1"}'
        values: '1 1 0 0 0'
    alert_rule_test:
      - eval_time: 4m
        alertname: CheckoutDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-1
```

All three blocks share keywords like `rule_files`, yet **their positions cannot be swapped**:

- `promtool check config` reads the **server** file.
- `promtool check rules` reads the **groups/rules** file.
- `promtool test rules` reads the **test fixture**, which internally references rule files.

The illustrative fixture above does not check the annotations/labels of the actual rule and only has 5 samples; later sections provide a complete test suite.

### 2.3. Assurance Boundaries

**Can be caught early:** invalid YAML, wrong or version-unsupported keys, invalid `scrape_timeout`, referenced paths missing in the check environment, PromQL parser errors, duplicate rules per lint, and rule outputs not matching fixtures.

**Cannot be proven by check commands alone:** which targets Kubernetes discovery will see, whether runtime credentials/TLS are valid, whether exporters emit the right metric names/labels, whether heavy queries exceed max samples, whether recording rules have enough data in production, whether Grafana uses the right datasource, or whether Alertmanager delivers notifications to the on-call engineer.

### 2.4. When Must Checks Be Re-Run?

- When changing `scrape_configs`, service discovery, or relabeling.
- When adding/modifying `rule_files` or `PrometheusRule`.
- When changing metric names/labels of an exporter or instrumentation library, because even if a rule parses, it may become empty.
- When upgrading Prometheus/Operator versions, especially with new fields, feature flags, or PromQL functions.
- When changing Helm values, GitOps templates, Secrets/CA paths, or mounted rule paths.
- Before reloading production and during rollback.

## 3. Preparing the Right Version of `promtool`

### 3.1. Installing and Identifying the Binary

`promtool` is distributed in the Prometheus binaries bundle. In official Prometheus container images, the binary is usually included; on a workstation/CI runner, you need an executable matching your platform and architecture.

```bash
promtool --version
promtool --help
promtool check --help
promtool check config --help
promtool check rules --help
promtool test rules --help
```

These commands read tool metadata and do not contact a server. Check the running Prometheus server version via manifest/binary or:

```http
GET /api/v1/status/buildinfo
```

**Recommendation:** use `promtool` with the same version—or a verified compatible version—as the Prometheus binary that will load the configuration. A newer binary may accept syntax unsupported by an older server; conversely, an older binary may reject a new field valid on a newer server.

### 3.2. Use a Separate Test Location, Never Run a Second Prometheus on an Existing Data Path

The three commands `check config`/`check rules`/`test rules` operate on files/fixtures and **do not require launching a second Prometheus TSDB server**. Never point a lab Prometheus process at the same `--storage.tsdb.path` as a production process to "test config"; there is a risk of lock contention and data corruption.

### 3.3. Principle of Working on the Actual Rendered Configuration

In CI/CD:

1. Take the exact configuration source destined for runtime.
2. Render templates and required referenced files into an **authorized** temporary check directory.
3. Use paths and a working directory matching runtime.
4. Run `promtool` on the **post-render output**, not just Helm values files or YAML templates containing placeholders.
5. Never push real Secrets into CI logs; use appropriate test credentials/CA fixtures.
6. Check the exit code, not just grep for `SUCCESS` in output.

**In this lesson**, sample files are presented in code blocks within the Markdown itself; there is no claim that they were created in a workspace or executed by `promtool`.

## 4. Organizing a Sample Configuration Set for Checking

Suppose a monitoring project has this logical structure:

```text
monitoring/
├── prometheus.yml
├── rules/
│   └── checkout.rules.yml
└── tests/
    └── checkout.test.yml
```

These paths are **illustrative for the lesson**; in a real project, organize files per GitOps/Helm conventions and consult your Prometheus version's path resolution rules.

### 4.1. File `prometheus.yml`

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 1m

rule_files:
  - rules/checkout.rules.yml

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout.internal.example.org:8080
        labels:
          environment: lab
```

Command:

```bash
cd monitoring
promtool check config prometheus.yml
```

Host `checkout.internal.example.org:8080` is a placeholder. `promtool check config` **does not need to connect** to that host to verify syntax and schema; to verify actual scraping, you need runtime/network/Targets API.

### 4.2. File `rules/checkout.rules.yml`

```yaml
groups:
  - name: checkout-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up{job="checkout"})

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: 'Checkout target {{ $labels.instance }} cannot be scraped'
```

Command:

```bash
cd monitoring
promtool check rules rules/checkout.rules.yml
```

Here `record` calculates the total number of targets with `up=1` in the job; `alert` detects **targets still discovered whose scrape failed**, without automatically detecting a target removed entirely from discovery. The test will verify the `for: 2m` threshold.

### 4.3. File `tests/checkout.test.yml` Will Be Covered in Detail

```bash
cd monitoring
promtool test rules tests/checkout.test.yml
```

This command **does not execute a real scrape** against the placeholder hostname. It uses hypothetical samples in the fixture to evaluate the rule/PromQL expression and compare against expected values.

### 4.4. Avoiding Path Confusion When Changing Working Directory

With `rule_files: [rules/checkout.rules.yml]`, relative paths are resolved according to loader/runtime rules. Safe design is to use a **consistent working directory** between CI and runtime, verify globs/paths in the deployed environment, or use absolute paths corresponding to container mounts where appropriate.

Do not assume "file exists on laptop" means "file is mounted at `/etc/prometheus` in the Pod." Nor should you treat a check run from a different directory reporting a missing file as proof that the YAML file itself is wrong.

## 5. Checking Server Configuration with `promtool check config`

### 5.1. Basic Syntax

```bash
promtool check config prometheus.yml
```

You can pass multiple files:

```bash
promtool check config prometheus-a.yml prometheus-b.yml
```

Typical output in a lab (illustrative, not captured execution output):

```text
Checking prometheus.yml
  SUCCESS: 1 rule files found
 SUCCESS: prometheus.yml is valid prometheus config file syntax
```

Exact wording varies by version, number of rule files, and lint policy. What is reliable in scripts is the **process exit code**, combined with stdout/stderr for debugging.

### 5.2. What Layers Are Actually Checked

Under normal execution, `check config` checks things such as:

- YAML structure of the Prometheus server config and attributes accepted by the current schema.
- Field values, durations, and Prometheus config validation; e.g., `scrape_timeout` not exceeding `scrape_interval`.
- Scrape job structure, relabeling regexes/flags depending on schema.
- Files referenced by the configuration, within this command's scope and supported references: rule files, files/certs verified by version/option, etc.
- Rules pointed to by `rule_files`, including PromQL parsing and duplicate rule lint if enabled.

It **does not** scrape each target, log in to Alertmanager to test sending messages, verify whether `job_name` currently exists in Kubernetes, or prove PromQL returns valid data at runtime.

### 5.3. Misconfigured Timeout Error

Broken file:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 20s
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['checkout.internal.example.org:8080']
```

Because `20s > 15s`, the config is invalid. A similar error occurs if the global default differs from the job-level setting:

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: checkout
    scrape_interval: 10s
    scrape_timeout: 20s
    static_configs:
      - targets: ['checkout.internal.example.org:8080']
```

You cannot simply glance at the 30-second global interval and assume a 20-second job-level timeout is valid; **you must calculate against the effective interval/timeout of each job**.

**Fix:** set `scrape_timeout` less than or equal to the corresponding interval with enough headroom for the exporter to respond, e.g., `scrape_interval: 30s`, `scrape_timeout: 10s`. This is a sample policy, not a mandatory threshold for every exporter.

### 5.4. `--syntax-only` Only Checks Config Syntax/Schema

```bash
promtool check config --syntax-only prometheus.yml
```

This option skips **checking referenced files and their contents**, which can be helpful when CI has not mounted required rule files/credentials yet. However, it is a **weaker level of verification**.

Example:

```yaml
rule_files:
  - rules/checkout.rules.yml
```

If the rules file on disk **does not exist**, `--syntax-only` may still report the server config valid because it does not inspect the referenced rule file. In that case, you must **not** merge/deploy and claim rules were verified. You must run a full check in an environment where the actual files are present.

Workflow:

```bash
# Early check of server config when referenced files are not mounted yet.
promtool check config --syntax-only prometheus.yml

# After rendering and supplying referenced files:
promtool check config prometheus.yml
```

**Do not** use `--syntax-only` as a permanent workaround to ignore missing rules/CA files.

### 5.5. Which Errors Require Looking Beyond Configuration?

| Situation | Can `check config` detect it? | What else is needed |
| --- | --- | --- |
| Wrong YAML indentation | Yes | Fix configuration file |
| Unknown field in config | Usually yes | Compare version/schema and place field properly |
| `scrape_timeout > scrape_interval` | Yes | Compare effective values per scrape job |
| Referenced rule file missing | Full check can detect | Check globs/paths/mounts |
| PromQL in rule fails to parse | Full check can detect | `check rules` and fix expression |
| Target HTTP `/metrics` returns 404 | **No** | Targets API, exporter/network |
| ServiceMonitor excluded by Prometheus CR selector | **No** on Helm source files | Inspect generated config/Operator runtime |
| Query `rate(metric[5m])` empty because metric absent | **No** | Query runtime data / test fixtures |
| Alert `for: 5m` not firing after 2 minutes | Not a syntax error | Unit test `for` and runtime `/rules` |
| Notification does not reach on-call | **No** | Alertmanager routing/receiver delivery |

### 5.6. Checking Agent Mode Properly

Prometheus Agent mode focuses on ingestion/remote write and does not provide the full rule/query/TSDB capabilities of a server. For an Agent-dedicated config file, `promtool check config --agent` verifies Agent constraints:

```bash
promtool check config --agent agent.yml
```

For example, a file containing `rule_files` valid for a Prometheus server may be **invalid in Agent mode**. Do not run `--agent` on a normal server config file or treat Agent as a full Prometheus server capable of evaluating alerting rules.

## 6. Checking Rule Files Separately with `promtool check rules`

### 6.1. Syntax

```bash
promtool check rules rules/checkout.rules.yml
```

Checking multiple files:

```bash
promtool check rules rules/checkout.rules.yml rules/platform.rules.yml
```

Prometheus documentation states: valid files are parsed and checked with return code `0`; on syntax/invalid argument errors, the command typically returns `1`. If `--lint-fatal` is enabled, lint errors return code `3`, distinct from syntax errors.

### 6.2. Invalid YAML Error

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutDown
        expr: up{job="checkout"} == 0
        labels:
        severity: page
```

The YAML above **may still parse**, yet `severity` is placed at the wrong indentation level relative to `labels` inside the rule item, leading to a schema error/unknown field (depending on parser). A true YAML syntax error:

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutDown
        expr: 'up{job="checkout"} == 0
```

has an unclosed single-quoted string. Distinguish **unreadable by the YAML parser** from readable YAML with **wrong field structure**.

### 6.3. PromQL Expression Error

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutHigh5xx
        expr: sum(rate(http_requests_total{code=~"5.."}[5m])
```

The expression is missing a closing `)`; `check rules` can catch the parser error **before pushing to the server**.

Fixed version:

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutHigh5xx
        expr: |
          sum(
            rate(http_requests_total{code=~"5.."}[5m])
          ) > 5
```

However, the fixed expression only parses **syntactically**; whether the 5 requests/s threshold matches the real SLO and whether the `code` label exists are business questions.

### 6.4. Type Error in PromQL

```promql
rate(http_requests_total)
```

`rate()` requires a **range vector**, not an instant vector. The function call syntax looks "fine," yet PromQL type checking reports an invalid input type. Proper form for a cumulative Counter:

```promql
rate(http_requests_total[5m])
```

However, if `http_requests_total` is actually a Gauge or unconverted OTLP Delta data, `check rules` cannot infer that it is the **wrong metric type** from the runtime exporter. You must test metric semantics and calculate against fixtures/production.

### 6.5. Valid Recording Rule and Alerting Rule

```yaml
groups:
  - name: checkout
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
      - alert: CheckoutHighErrorRate
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout",code=~"5.."}[5m])
          ) > 5
        for: 10m
        labels:
          severity: warning
```

This rule set is **conceptually/syntactically valid** when names/labels and the exporter align. It does not yet address the case where an exporter never emits `code=5xx` when there are no errors, whether threshold 5 is too sensitive or insensitive, or the sample count needed for `rate()`; those questions require unit tests and runtime verification.

### 6.6. An Alert Rule Is Not an Alert Notification

`check rules` can validate `alert`, `expr`, `for`, labels, and template syntax at the parser level. It **does not know** whether the Alertmanager receiver is operational or whether Slack/PagerDuty/email credentials are valid. Even when `promtool test rules` confirms an alert fires, sending the notification is a separate step in Alertmanager.

## 7. Linting Rules and Config: From Warnings to CI Blocking Conditions

### 7.1. Linting Runs According to Version and Flags

In current Prometheus releases:

```bash
promtool check rules --lint=all rules/checkout.rules.yml
promtool check config --lint=all prometheus.yml
```

Lint options:

| Command | `--lint` options per current docs |
| --- | --- |
| `check rules` | `all`, `duplicate-rules`, `none` |
| `check config` | `all`, `duplicate-rules`, `too-long-scrape-interval`, `none` |

The current default is typically `duplicate-rules`. `--lint=none` disables linting but **does not disable syntax/schema validation**.

### 7.2. Duplicate Recording Rules Can Cause Noise

Example:

```yaml
groups:
  - name: duplicate-recordings
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
      - record: job:up:sum
        expr: count by (job) (up)
```

Two recording rules with the same name and labels can write to the same output series; even when both expressions parse, the results can conflict. `--lint=duplicate-rules` helps warn/detect this case within the scope of the rule sets inspected by the tool.

**Limitation:** duplicate-rules lint is not proof that no metric output collision exists across two Prometheus instances, two rule groups deployed via different releases, or a remote write backend. You must review recording rule names and labels across the entire topology.

### 7.3. `too-long-scrape-interval` Relates to Lookback

The `too-long-scrape-interval` lint option in `check config` helps detect a scrape interval that is long relative to the query lookback delta, causing data to easily be treated as stale/no-data under instant vector semantics.

```bash
promtool check config --lint=too-long-scrape-interval prometheus.yml
```

In current versions, `check` has `--query.lookback-delta` (default `5m`) to configure the lookback window used for the corresponding check. Runtime configuration may differ from the default; verify against runtime.

Do not rely on `too-long-scrape-interval` as a definitive test for all missing-data scenarios. Lookback is also affected by timestamps/staleness markers, evaluation interval, query offset, scrape failures, and SD churn.

### 7.4. `--lint-fatal` and Exit Codes

```bash
promtool check rules --lint=all --lint-fatal rules/checkout.rules.yml
promtool check config --lint=all --lint-fatal prometheus.yml
```

Current CLI documentation:

- `0`: checks succeeded, no blocking errors per flags.
- `1`: syntax/schema/file/argument check error, depending on command.
- `3`: lint error when `--lint-fatal` is requested.

Do not conflate `1` and `3` as "PromQL syntax error": a rule that parses cleanly can still be flagged by lint as a duplicate.

In a pipeline, **any non-zero exit code must fail the validation stage**. You can classify codes to provide accurate remediation hints to the PR author.

### 7.5. `--ignore-unknown-fields` Is Not Meant to Validate Production Configs

```bash
promtool check rules --ignore-unknown-fields rules/checkout.rules.yml
```

This flag only ignores unknown fields in rule files for special cases, such as files carrying non-standard metadata. CLI docs note that **Prometheus server performs strict validation**, so passing a file with unknown fields straight to the server can cause Prometheus to reject it.

**Do not** use this flag to "bypass" a PrometheusRule/Helm template containing a wrong field and deploy it directly. Separate build metadata into another file or strip unknown fields before loading.

### 7.6. Linting Is a Review Standard, Not a Unit Test Replacement

Lint detects a class of structural/duplicate-rule or unreasonable-interval bugs; it **does not** verify:

- Whether an alert with `for: 2m` fires at the right point.
- Whether counter resets are handled properly by `rate()`.
- Whether query vector matching has the right cardinality on real data.
- Whether recording rule names/labels match the dashboard contract.
- Whether alert thresholds match the SLO and avoid firing on zero traffic.

Those conditions require `promtool test rules`, reference data environments, and domain review.

## 8. Writing Real Unit Tests for Recording and Alerting Rules

`promtool test rules` evaluates rule files using **time-series data supplied by the fixture author**. It does not pull data from production TSDB or run scrapes. This enables deterministic reproduction of scenarios like "target DOWN for 1 minute," "DOWN for a full 2 minutes," and "target returns UP."

### 8.1. Distinguishing Three Path Types in the Example

Assume the three logical files from Section 4:

```text
monitoring/
  prometheus.yml
  rules/checkout.rules.yml
  tests/checkout.test.yml
```

In `prometheus.yml`:

```yaml
rule_files:
  - rules/checkout.rules.yml
```

In **`tests/checkout.test.yml`**:

```yaml
rule_files:
  - ../rules/checkout.rules.yml
```

Important rule: **`rule_files` in a unit-test fixture is resolved relative to the directory containing the test file** in current promtool versions, so a fixture inside `tests/` references sibling rules via `../rules/…`. Meanwhile, in Prometheus server config, rule paths are resolved relative to the **directory of the config file** per the current loader.

Command:

```bash
cd monitoring
promtool test rules tests/checkout.test.yml
```

Do not copy `rule_files: [rules/checkout.rules.yml]` from Prometheus server config into a test fixture inside `tests/` without adjusting the path. A wrong path causes the unit test not to find the rules even though the rules themselves are valid.

### 8.2. Rule File from Section 4

To be self-contained, here is the full content of `rules/checkout.rules.yml`:

```yaml
groups:
  - name: checkout-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up{job="checkout"})

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: 'Checkout target {{ $labels.instance }} cannot be scraped'
```

Because `up` is a gauge (0 when scrape fails, 1 when it succeeds) for targets Prometheus discovers, 0/1 values can be used for testing. **Note:** when a target is removed from discovery, `up` may disappear instead of becoming 0; test that scenario separately.

### 8.3. Complete Fixture for `tests/checkout.test.yml`

```yaml
rule_files:
  - ../rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-target-down-transition
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-1"}'
        values: '1 1 0 0 0 0 1 1'
      - series: 'up{job="checkout",instance="checkout-2"}'
        values: '1x7'

    promql_expr_test:
      - expr: 'job:up:sum{job="checkout"}'
        eval_time: 0m
        exp_samples:
          - labels: 'job:up:sum{job="checkout"}'
            value: 2

      - expr: 'job:up:sum{job="checkout"}'
        eval_time: 3m
        exp_samples:
          - labels: 'job:up:sum{job="checkout"}'
            value: 1

      - expr: 'job:up:sum{job="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job:up:sum{job="checkout"}'
            value: 2

    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-1
              severity: page
              team: checkout
            exp_annotations:
              summary: 'Checkout target checkout-1 cannot be scraped'

      - eval_time: 6m
        alertname: CheckoutTargetDown
        exp_alerts: []
```

Run:

```bash
promtool check rules rules/checkout.rules.yml
promtool test rules tests/checkout.test.yml
```

This is a **fixture authored to run under official semantics**, but in this lesson it has **not actually been executed** with the promtool binary. When applying it, use the exact version you plan to deploy and adjust tests if semantics/versions differ. Do not mark "Executed PASS" based solely on Markdown text.

### 8.4. Hand-Calculating the Timeline: Why Is It Not Firing at 3 Minutes?

At `interval: 1m`, the two series:

| Eval time | `checkout-1 up` | `checkout-2 up` | Recording `job:up:sum` | Alert checkout-1 |
| --- | ---: | ---: | ---: | --- |
| `0m` | 1 | 1 | 2 | Inactive |
| `1m` | 1 | 1 | 2 | Inactive |
| `2m` | 0 | 1 | 1 | **Pending starts** |
| `3m` | 0 | 1 | 1 | Pending, only 1 minute |
| `4m` | 0 | 1 | 1 | **Firing**, full 2 minutes |
| `5m` | 0 | 1 | 1 | Firing |
| `6m` | 1 | 1 | 2 | Inactive |
| `7m` | 1 | 1 | 2 | Inactive |

The alert has `for: 2m`, so at `2m` the expression first becomes true and the alert starts pending; at `4m` it reaches the wait duration and transitions to firing. **`promtool alert_rule_test` compares the list of firing alerts**, not listing pending alerts in `exp_alerts`.

At `eval_time: 3m`, `exp_alerts: []` is an **intentional negative test**, not "forgot to declare expected."

### 8.5. What the Fixture Verifies

1. `record: job:up:sum` creates a new series labeled `job="checkout"` with values 2→1→2.
2. Target checkout-2 stays UP; the alert fires only for `checkout-1`.
3. `for: 2m` does not fire prematurely.
4. When the target recovers at 6m, the alert clears (because the example does not use `keep_firing_for`).
5. Labels `severity/team` are added to the alert.
6. Annotation template uses `$labels.instance` and renders accurately.

**Does not verify:** whether Prometheus is scraping the real hostname, whether the alert will be delivered to Alertmanager, or whether the production threshold is optimal. Those steps are integration/operational tests.

### 8.6. A Test Fixture Can Contain Multiple Test Groups

The `tests:` field is a list. You can separate:

- A group for "all targets UP."
- A group for "one target DOWN long enough for `for`."
- A group for "target DOWN shorter than `for`."
- A group for "target disappeared/stale."
- A group for "counter reset."

Isolating scenarios keeps reports readable and avoids hard-to-understand hundred-line fixtures. Use the test group's `name` to run selectively with `--run` when supported by your version.

## 9. Understanding Fixture `values` Syntax: Samples Are Not Pulled from Live TSDB

### 9.1. Four Simple Forms

| `values` | Meaning at `interval: 1m` |
| --- | --- |
| `'1 2 3'` | Samples 1, 2, 3 at 0m, 1m, 2m |
| `'1x3'` | Four samples 1, 1, 1, 1 |
| `'0+10x3'` | 0, 10, 20, 30 |
| `'30-5x3'` | 30, 25, 20, 15 |

Key point: `a+bxn` generates **n+1** values, not n values. When test authors assume `'1x3'` means three samples, expected timestamps can shift by one step.

### 9.2. Missing Samples and Staleness Markers

Prometheus documentation supports:

```text
_       : missing sample
stale   : staleness marker
_x3     : three consecutive missing samples
```

Example:

```yaml
input_series:
  - series: 'up{job="checkout",instance="checkout-3"}'
    values: '1 0 stale _ 1'
```

Read at 1-minute intervals:

| Time | Sample | Meaning |
| --- | --- | --- |
| 0m | 1 | Target UP |
| 1m | 0 | Target scrape failed |
| 2m | `stale` | Series marked stale |
| 3m | `_` | No sample |
| 4m | 1 | New sample appears |

With alert `up == 0 for 2m`, a single `0` at 1m is **not enough** for the alert to fire at 3m if the series became stale and the expression no longer returns an element on subsequent evaluations. This is a common conceptual error when authoring alerts: "no metric" is not the same as "metric equals 0."

### 9.3. `stale` Is Not a Sample with Value 0

Do not test a disappearing target by setting `up=0` forever if Kubernetes service discovery actually removes the target; when a target is no longer scraped, the series can go stale, and `up == 0` stops matching.

Add tests for **missing data**:

```promql
absent(up{job="checkout"})
```

However, `absent(...)` only detects when **the entire set of series matching the selector is absent** within that scope; it does not automatically detect target A disappearing while target B in the same job remains. To check missing *per instance*, you need an inventory/expected-targets source and matching comparison logic.

### 9.4. Start Timestamp and Time Functions

By default, test evaluation starts at epoch `1970-01-01T00:00:00Z` (timestamp 0). Expressions using `time()`, `day_of_week()`, or time-based templates can produce surprising results if authors assume the test runs "today."

Unit testing docs support:

```yaml
tests:
  - name: checkout-calendar-boundary
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout"}'
        values: '1x5'
    promql_expr_test:
      - expr: 'up{job="checkout"}'
        eval_time: 0m
        exp_samples:
          - labels: 'up{job="checkout"}'
            value: 1
```

This snippet illustrates `start_timestamp` syntax with a simple vector assertion. If using `time()` at `eval_time: 0m`, the expected timestamp value is the Unix timestamp corresponding to `2026-01-01T00:00:00Z` (`1767225600` seconds), **not the time CI happens to run**. For scalar expressions, expected sample comparison must match your version's schema/output; to start, use the alert/record fixture from Section 8.

### 9.5. Floating-Point Comparison and `fuzzy_compare`

In a fixture you can declare:

```yaml
fuzzy_compare: true
```

This option ignores tiny differences in the last bits of the floating-point mantissa per Prometheus documentation. It does **not** allow large errors like p95 off by 100ms or error ratio off by 5%. Enable it only when machine-precision differences in an expression are well understood; avoid loose assertions.

### 9.6. Simulating Counter Resets and Rate

With a Counter:

```text
time:      0m  1m  2m  3m  4m  5m
counter:    0  60 120   0  60 120
```

The drop 120→0 is a reset from a process restart, not negative traffic. `rate(counter[5m])` is designed to adjust for counter resets, though the exact value at each evaluation time depends on the range selector window, sample count, timestamp spacing, and extrapolation.

**Do not** blindly write expected `1` for every point and assume the test is right. Create a fixture with a consistent interval, pick an evaluation time with enough samples, run `promtool test rules`, and calculate per Prometheus semantics; also test a reset right at the window edge.

### 9.7. Simulated Data Does Not Replace Exporter Semantics

`promtool` unit tests can construct decreasing Counters, non-monotonic Histogram buckets, or labels that would never exist in reality. A "PASS" because the fixture supplied samples tailored to the expression does not prove the real exporter emits valid data.

Therefore, after offline testing, verify metric types, names, labels, sample continuity, and scrape health at runtime—especially when migrating instrumentation from OpenTelemetry to Prometheus or switching between classic and native histograms.

## 10. Advanced Unit Tests: Labels, Annotations, Zero Traffic, and Evaluation Order

### 10.1. Do Not Only Test "Whether the Alert Fires"

A real alert has three parts:

1. **Expression** selecting the right series and threshold.
2. **State transition** via `for`/`keep_firing_for`.
3. **Labels and annotations** used for routing/grouping in Alertmanager and helping on-call responders act.

Example:

```yaml
- alert: CheckoutDown
  expr: up{job="checkout"} == 0
  for: 5m
  labels:
    severity: page
    team: checkout
  annotations:
    summary: 'Instance {{ $labels.instance }} DOWN'
```

A test containing only:

```yaml
- eval_time: 10m
  alertname: CheckoutDown
  exp_alerts:
    - exp_labels:
        instance: checkout-1
```

**may fail** because expected labels are missing `job`, `severity`, and `team`; expected content must reflect the **full set of labels and annotations matched by the unit test framework**. Avoid crafting tests just to pass by omitting every critical detail.

### 10.2. Negative Case: Threshold Not Exceeded

Rule:

```yaml
groups:
  - name: checkout-errors
    rules:
      - alert: CheckoutHighErrors
        expr: checkout_errors_total > 10
        labels:
          severity: warning
```

Fixture:

```yaml
rule_files:
  - ../rules/checkout-errors.rules.yml
tests:
  - name: below-threshold-does-not-fire
    input_series:
      - series: 'checkout_errors_total{job="checkout"}'
        values: '9 10'
    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutHighErrors
        exp_alerts: []
```

Reason: `9` and `10` are not greater than 10; the `> 10` operator is **strict greater-than**, not `>=`. However, this example comparing an **absolute value** of `checkout_errors_total` (Counter) is unsuitable for rate alerts in many production cases; it only illustrates boundary comparison. A real error alert usually uses `rate()/increase()` with an adequate sample window.

### 10.3. Rate-Based Alerts Must Test the Denominator and Empty Traffic

Suppose an error ratio is:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
> 0.05
```

Cases requiring separate fixtures:

- Traffic present, error ratio under 5% → does not fire.
- Traffic present, error ratio over 5% for `for` duration → fires.
- No error series yet because the exporter has not created a 5xx Counter → numerator may be **absent**, not 0 by default.
- No traffic / denominator equals 0 → may not yield a finite ratio; avoid artificially firing a "0% error" alert.
- One service with multiple instances/status labels → aggregate at the right grain; avoid vector matching errors.
- Counter reset/restart → test rate semantics and data freshness.

With sample values `0 60 120 ...` per minute, do not assume the rate for every window without checking extrapolation rules. Unit tests are where **expectations are nailed down with concrete samples**.

### 10.4. Rule Dependencies Across Groups

Example rules file containing:

```yaml
groups:
  - name: checkout-base
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up{job="checkout"})

  - name: checkout-derived
    interval: 1m
    rules:
      - alert: CheckoutCapacityReduced
        expr: job:up:sum{job="checkout"} < 2
        for: 2m
```

Groups can be evaluated concurrently by Prometheus runtime; **do not assume** the derived group always sees the recording rule computed on the same evaluation tick. When deterministic results are required, design clear dependencies/intervals and consider placing dependent rules in the same group if appropriate.

In `promtool test rules`, there is:

```yaml
group_eval_order:
  - checkout-base
  - checkout-derived
```

to enforce **the order of listed groups in unit tests** at the same evaluation time. Per documentation, only the order of groups in the list is guaranteed—it does not mean a production Prometheus runtime automatically executes all groups identically to the fixture. In production deployments, avoid accidentally creating cross-group dependencies without equivalent guarantees.

### 10.5. `evaluation_interval` Differs from Input Sample `interval`

In a test file:

```yaml
evaluation_interval: 1m
tests:
  - name: interval-example
    interval: 30s
    input_series:
      - series: 'up{job="checkout"}'
        values: '1 1 0 0 0 0 0 0 1'
```

`evaluation_interval` controls the default rule evaluation period (unless overridden by group interval). `tests[].interval` controls the time spacing **between input samples**. They are not the same field. Confusing the two intervals can shift alert pending/firing timestamps or cause `rate` to need more samples than expected.

### 10.6. Testing Multiple Route, Namespace, and Cluster Labels

When source metrics have:

```text
up{cluster="east",namespace="checkout",job="checkout",instance="a"}
up{cluster="west",namespace="checkout",job="checkout",instance="a"}
```

do not write a recording rule `sum by(job)(up)` and call the result "UP targets in cluster east"; it merges both clusters. Tests containing series with **the same instance/job across different clusters** expose missing grouping keys. When separation is needed, fix it:

```promql
sum by (cluster, namespace, job) (
  up{job="checkout"}
)
```

The same applies to alert routing: the `cluster` label usually must be preserved in output so two incidents in different clusters are not accidentally grouped together. `check rules` does not catch this kind of business error; unit tests and reviewers catch it.

### 10.7. `keep_firing_for` Needs Its Own Test

When an alert rule has:

```yaml
for: 5m
keep_firing_for: 2m
```

the alert can keep firing for the configured duration after the expression stops matching, preventing flapping. The fixture in Section 8 **does not have `keep_firing_for`**, so the alert stops at 6m. Do not reuse old expectations if you add keep-firing; test the moment the expression stops matching, the grace period, and the moment the alert returns to inactive.

## 11. What Can Cause `check rules` to PASS While Alerts Still Fail?

### 11.1. Metric Selector Does Not Match Runtime Labels

Rule:

```promql
rate(http_requests_total{job="checkout",code=~"5.."}[5m])
```

Yet the real exporter emits:

```text
http_server_requests_total{job="shop/checkout",http_response_status_code="503"}
```

The expression parses completely cleanly yet **selects zero series**, so no alert fires. You must compare the label contract against instrumentation/OTel/Collector/Prometheus scrape labels and run runtime queries.

### 11.2. Unit and Threshold Errors

Rule:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_milliseconds_bucket[5m])
  )
) > 0.5
```

If the metric measures **milliseconds**, threshold `0.5` means **half a millisecond**, not 500ms or 0.5 seconds. The rule still parses cleanly; the error is in the unit/threshold contract. Unit tests must include buckets/samples at realistic boundary values, and reviewers must verify units.

### 11.3. Missing Data Differs from `up=0`

When a ServiceMonitor is excluded by a selector, the target disappears from discovery and the `up{job="checkout"}` series may become stale/absent. Alert `up == 0` will stop matching that target. A query `absent(up{job="checkout"})` helps detect when **the entire job has no series**, though it will not detect a single missing instance if other targets in the job remain.

In CI, create a fixture for **discovery-missing** and at runtime monitor target counts/expected inventory.

### 11.4. Rules Exist but Were Not Loaded

A `checkout.rules.yml` file passes `promtool check rules`, yet that file:

- Is not referenced by `rule_files`.
- Does not match the glob in config.
- Is not mounted into the container.
- Is excluded by Prometheus Operator `ruleSelector/ruleNamespaceSelector`.
- Was updated in Git but not yet synced/reconciled/reloaded.

In that case, **no corresponding rule exists** at runtime. Check `/api/v1/rules` and `prometheus_config_last_reload_successful`.

### 11.5. Rule Loads but Evaluation Fails

Runtime queries can fail due to:

- One-to-many / many-to-many vector matching on real labels that differ from fixtures.
- Query hitting `--query.max-samples` or query cost/time limits.
- Insufficient memory, timeouts, or slow TSDB/disk.
- Mixed native histogram and float samples in unsupported functions.
- Missing data or ingest lag in a remote backend.

`promtool check rules` is **static validation** and does not replace monitoring `prometheus_rule_evaluation_failures_total` or `prometheus_rule_group_iterations_missed_total`.

### 11.6. Alert Fires but Notification Fails to Deliver

Even when `promtool test rules` proves an alert fires with the right labels/annotations, it does not test:

- Alertmanager endpoint discovery/TLS/auth.
- Routing, grouping, inhibition, silences, and receivers.
- Slack/PagerDuty/email/webhook tokens/credentials and network reachability.
- Notification policies by severity/team.

You need an **alert delivery integration test** in an authorized environment rather than treating simulated tests as proof that a production pager will ring.

### 11.7. Syntactically Valid Rule with Unsuitable Performance

```promql
sum by (pod, route, status) (
  rate(http_requests_total[30d])
)
```

may parse cleanly yet be expensive when querying millions of series across 30 days of data. `promtool check rules` does not benchmark query cost against production TSDB; measure scope, selectors, runtime query duration, samples loaded, resource requests/limits, and recording rules.

## 12. Related Check Commands — Using Each for Its Intended Purpose

### 12.1. `promtool check web-config`

Prometheus can use a `web.yml` file for TLS/auth. Validate it separately:

```bash
promtool check web-config web.yml
```

Conceptual example structure:

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
```

The content must match the schema and the referenced files must exist/be valid in the test environment. `check config` only checks the server config passed to it; do not assume it has verified every standalone TLS/web-auth file.

Never use real production certificates/private keys in unauthorized CI environments. Substitute appropriate test certs/secrets under policy, and verify mounts/rotation at runtime.

### 12.2. `promtool check metrics`

The input is **Prometheus/OpenMetrics exposition text** on stdin, not `prometheus.yml` and not `groups:` rule YAML.

```bash
cat sample.prom | promtool check metrics
```

If an authorized lab exporter endpoint is available:

```bash
curl -fsS 'http://127.0.0.1:9100/metrics' \
  | promtool check metrics --extended
```

Current flags like `--extended` add cardinality-related analysis and `--lint=none` disables metric linting per policy. When piping in shell, enable `set -o pipefail` (where Bash supports it) so a failing `curl` followed by a zero exit at the end of the pipe is not treated as a successful check.

**Difference:** `check metrics` checks **exporter exposition**, not PromQL rule expressions. For native histograms/other protocols, use compatible tools and content negotiation.

### 12.3. `promtool check service-discovery`

```bash
promtool check service-discovery --timeout=30s prometheus.yml checkout
```

This command runs discovery for the job named `checkout` and reports targets/labels/relabeling per config. It is **not a purely offline syntax check**: a Kubernetes/EC2/Consul service-discovery plugin can call APIs and require network/credentials. Avoid running it against unauthorized production clouds, since it may access live resources.

It complements `check config` when testing target relabeling; it still **does not guarantee HTTP 200 on exporter endpoints or valid metrics**.

### 12.4. `promtool check healthy` and `check ready`

```bash
promtool check healthy --url=http://127.0.0.1:9090
promtool check ready --url=http://127.0.0.1:9090
```

These are **HTTP requests to a running server** (health/readiness), not file validation. If the server requires TLS/auth, use promtool's HTTP client config:

```bash
promtool check ready \
  --url=https://prometheus.internal.example.org \
  --http.config.file=client-http.yml
```

Do not put real tokens on the command line or in logs; use a properly permissioned client config file. Passing `healthy/ready` **does not prove** rule groups are healthy or Checkout targets are UP.

### 12.5. `promtool query instant/range` Is a Runtime Data Smoke Test

```bash
promtool query instant \
  http://127.0.0.1:9090 \
  'up{job="checkout"}'
```

```bash
promtool query instant \
  http://127.0.0.1:9090 \
  'job:up:sum{job="checkout"}'
```

These commands **call the Prometheus API** and require read access; keep scope narrow on production. They do not replace fixture unit tests because outputs depend on data at the instant checked.

### 12.6. Do Not Run Write-Capable Commands When Only Asked to Validate

`promtool` also includes commands like `push metrics`, `tsdb create-blocks-from rules`, or `tsdb bench write`. These are **not** default steps for "check config/rules," and they can write data or generate load. Never run them to prove validation passed, especially against unauthorized live TSDBs or remote backends.

## 13. Using Prometheus Operator, Helm, and Kubernetes

### 13.1. PrometheusRule CR Is Not a Standalone Rule File

In Kubernetes, a `PrometheusRule` typically looks like:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  groups:
    - name: checkout-health
      rules:
        - alert: CheckoutTargetDown
          expr: up{job="checkout"} == 0
          for: 2m
          labels:
            severity: page
```

**Do not run:**

```bash
promtool check rules prometheusrule-cr.yml
```

and expect it to understand the entire Kubernetes manifest. `promtool check rules` expects root `groups:`, whereas a CR puts `groups` **under `spec`** alongside outer metadata and API version. You must:

1. Validate the Kubernetes CRD/schema separately.
2. Extract or render `spec.groups` into a **standalone rules file**.
3. Run `promtool check rules` on the extracted rules file.
4. Run `promtool test rules` using a fixture with matching test cases.
5. After deployment, verify the Operator **selected** the PrometheusRule CR and runtime Prometheus **loaded** the rules.

### 13.2. Example Converting a CR to a Rules File for Checking (Lab)

On an authorized JSON/YAML manifest, use a tool like `yq` or `jq` to extract the content:

```bash
# Example with existing resources on a lab cluster.
# JSON output carries the same fields under spec; jq keeps the groups list.
kubectl -n apps get prometheusrule checkout-rules -o json \
  | jq '{groups: .spec.groups}' \
  > checkout.rules.json

# Prometheus YAML parser can read valid JSON because JSON is a subset of YAML.
promtool check rules checkout.rules.json
```

**This is an illustrative command outside the lesson workspace**, not executed in this task. If CI has no cluster access, render Helm/GitOps manifests and extract `.spec.groups` from **build artifacts** instead of querying live CRs. Do not include `metadata` or `apiVersion` in the rule file since that is a different schema.

### 13.3. `Prometheus` CR Selects Rules via Selectors

Example:

```yaml
spec:
  ruleSelector:
    matchLabels:
      monitoring-team: platform
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled
```

Notes:

- `ruleSelector` selects **metadata.labels of the PrometheusRule object**.
- `ruleNamespaceSelector` selects **metadata.labels of the namespace containing the PrometheusRule object**.
- If either does not match, the file/CR may be valid yet Prometheus **ignores the rule**.
- Prometheus Operator is also bounded by the controller's namespace watch scope/RBAC.

This is not an error `promtool check rules` on standalone groups can detect. You must verify CR selectors, namespace labels, Operator events/logs, generated config, and `/api/v1/rules`.

### 13.4. Helm Values Differ from Prometheus Server Config

A Helm values fragment:

```yaml
prometheus:
  prometheusSpec:
    ruleSelector:
      matchLabels:
        release: monitoring-stack
```

is not a valid `prometheus.yml` file for `promtool check config`. `prometheus.prometheusSpec.ruleSelector` belongs to the chart's schema, which upon rendering produces custom resources processed by the Operator.

Proper pipeline:

```text
Helm values / GitOps templates
       ↓ render
Prometheus/PrometheusRule/ServiceMonitor CRs
       ↓ API/CRD validation + select
Operator reconciliation
       ↓ generated config/rule files
Prometheus runtime
       ↓ query + rule health
```

**Do not conclude** "Helm lint PASS" means "PromQL rule logic PASS," nor say "promtool check rules PASS" means "PrometheusRule has been selected."

### 13.5. Remember Three Post-Rollout Verification Layers

| Layer | Check |
| --- | --- |
| **Git/Helm source** | Do values and rendered CRs have the right labels, namespace, and groups? |
| **Operator/Kubernetes** | Do Prometheus CR selectors match? Did Operator reconcile? Were StatefulSet/Secrets updated? |
| **Prometheus runtime** | `/api/v1/status/config`, `/api/v1/rules`, `prometheus_config_last_reload_successful`, targets/data? |

A CR saved in the Kubernetes API is **insufficient evidence** that the rule is actively firing.

## 14. CI/CD Design: Fail Fast, Fail Clearly, Never Deploy Untested Config

### 14.1. Recommended Check Pipeline

```mermaid
flowchart TD
    PR["Pull request / changed config"] --> RENDER["Render templates + linked files"]
    RENDER --> CONF["promtool check config<br/>--lint=all --lint-fatal"]
    RENDER --> RULES["promtool check rules<br/>--lint=all --lint-fatal"]
    RULES --> UNIT["promtool test rules<br/>synthetic fixtures"]
    CONF --> GATE{"All checks PASS?"}
    UNIT --> GATE
    GATE -->|No| FIX["Block merge/deploy<br/>error report + owner"]
    GATE -->|Yes| REVIEW["Review labels, thresholds,<br/>cardinality, permissions"]
    REVIEW --> DEP["Deploy/reload via owner"]
    DEP --> VERIFY["Check live rules, targets,<br/>evaluation failures, alert delivery"]
```

### 14.2. Sample Bash Stage

Example **illustrative script only**, assuming the 3 fixture files from Sections 4/8 exist under `monitoring/`:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd monitoring

# Pin promtool to match the target server version.
promtool --version

# Check rule file directly, making lint a blocking condition.
promtool check rules \
  --lint=all \
  --lint-fatal \
  rules/checkout.rules.yml

# Check server config AND referenced rule_files.
promtool check config \
  --lint=all \
  --lint-fatal \
  prometheus.yml

# Test rule logic against samples supplied by the fixture.
promtool test rules tests/checkout.test.yml
```

The commands do not reload or deploy servers; they only verify the provided artifacts. `set -euo pipefail` stops the pipeline whenever any step returns non-zero, including steps inside pipes. If the script runs from a different directory, adjust `cd` to match the CI layout.

### 14.3. Why Is This Ordering Useful?

1. **Render/collect files first**: missing files/paths will not be masked by unrendered template sources.
2. **Check rules**: reports errors against the exact rules file with specific messages for the author.
3. **Check config**: verifies server config and reference links once files are present.
4. **Test rules**: verifies business logic, sample sufficiency, and expected outputs.
5. **Review & deploy**: do not let "validation green" auto-approve every critical alert.
6. **Verify runtime**: confirm data/notifications actually work.

### 14.4. Pin Binary Versions and Verify Download Sources

CI should use:

- An approved `promtool` version, preferably matching the target Prometheus.
- Binaries/images from trusted sources with digest/checksum/signature policies.
- Matching Linux/Windows/macOS architecture, avoiding conflicting binaries in PATH.
- Never auto-downloading "latest" on every run because schema/lint behavior can change across builds.
- When upgrading versions, review changelogs/feature flags and re-run the fixture suite, especially for new PromQL functions or UTF-8 names.

A rule using experimental PromQL features may parse on `promtool` with `--enable-feature=...` while **the target server does not enable the same feature**. "Works on the author's machine" is not enough.

### 14.5. Managing Paths, Globs, and File Coverage

Example `prometheus.yml`:

```yaml
rule_files:
  - rules/*.yml
```

Cases to guard against:

- **Empty glob** or pattern failing to match rendered artifacts.
- New file at `rules/checkout.yaml` not matching `rules/*.yml`.
- A file renamed/moved without updating `rule_files`.
- A rules file shipped in another release outside the set CI checks.
- Test fixtures still pointing to an old path.

Validating syntax of the files you pass in does not prove **every intended rule** was checked. Build an inventory of expected rules/files and compare rendered manifests, configured `rule_files`, and actual runtime `/rules`.

### 14.6. GitHub Actions/GitLab CI Is Only the Orchestration Layer

A CI job can run the Bash commands above inside a version-pinned container. There is no need to grant kubeconfig or production access to the **static rule check/unit test** stage. When checking ServiceMonitor/PrometheusRule CRDs, use schema-validation tools and an isolated staging cluster with appropriate read-only permissions.

**Separate permissions clearly:** the lint/unit-test stage has no secrets/production deploy credentials; the deploy stage only runs after merge/approval per organization policy.

### 14.7. Machine-Readable Reports and Blocking Errors

In current `promtool` versions, `promtool test` has a `--junit` option to write unit test results to JUnit XML, convenient for CI reporting. Check `promtool test --help` to confirm flag placement and version support.

Do not grep for `"SUCCESS"` as a pass condition; exit codes are far more reliable. With `--lint-fatal`, code `3` is a pipeline failure even if file syntax is valid.

### 14.8. Use Mutation Testing to Evaluate Test Suite Strength

A learning technique **on a copy of the fixture**:

- Change `for: 2m` to `for: 1m`.
- Change `sum by(job)` to `sum by(instance)`.
- Change `expr: up == 0` to `expr: up != 0`.
- Remove the `severity` label or edit the summary template.

If `test rules` still passes after you intentionally introduce a clear business discrepancy, the test suite is **missing assertions**. This is a technique for testing fixture quality, not advice to edit production rules for testing.

## 15. Safe Reload and Runtime Verification After Checks

### 15.1. Valid Syntax Does Not Apply Itself

Prometheus can reload config/rules via supported mechanisms, such as sending `SIGHUP` to the process or requesting:

```http
POST /-/reload
```

This HTTP endpoint is only available when the server starts with `--web.enable-lifecycle`; never expose it publicly for convenience since it is a **state-mutating** path.

With Prometheus Operator, a controller/reloader sidecar typically manages config generation and reload. **Do not manually reload in production** when the workflow belongs to GitOps/Operator, avoiding races with reconciliation and privilege bypasses.

### 15.2. What Does Reloading an Invalid Config Mean?

Prometheus documentation states: if the new configuration is not well-formed, changes **are not applied**. Therefore, a changed file on disk/Git does not prove runtime has changed.

After rollout, verify:

```http
GET /api/v1/status/config
GET /api/v1/rules
GET /api/v1/targets
GET /api/v1/alerts
```

And Prometheus internal metrics such as:

```promql
prometheus_config_last_reload_successful
```

```promql
prometheus_config_last_reload_success_timestamp_seconds
```

A successful reload still **does not prove** metrics are ingesting properly: the exporter may be DOWN, a ServiceMonitor selector may not match the job, or query schemas may have changed.

### 15.3. Post-Deploy Rule Evaluation Health

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

These are two engine signals for evaluation failures and missed rule-group iterations. Metric names/labels must be verified for your version and self-monitoring scrape config; if the vector is empty because Prometheus itself is not scraped, do not assume 0 errors.

### 15.4. Alertmanager Is a Separate Acceptance Step

Once `/api/v1/rules` shows the alert rule loaded and `/api/v1/alerts` shows firing:

- Check whether Alertmanager targets are reachable.
- Verify `severity/team/cluster` labels used in routing/grouping.
- Check silences, inhibitions, grouping delays, and receivers.
- Run a test notification in staging per approved procedures.

A unit-test fixture can prove annotations **render as expected**, but it cannot prove the Slack/email/PagerDuty receiver got the notification.

### 15.5. Checklist of Three PASS Types

| Status | What evidence exists? | What does it not mean yet? |
| --- | --- | --- |
| `STATIC_PASS` | `check config/rules` succeeded | Does not confirm live data/alerts |
| `UNIT_PASS` | `test rules` matches samples/expected alerts | Does not confirm runtime exporter uses same schema |
| `RUNTIME_PASS` | Rules loaded/healthy, targets and queries have data | Not yet enough to prove notification delivery |

Only consider **end-to-end monitoring complete** when Alertmanager paths and dashboard/SLO verification are also confirmed.

## 16. Layered Runbook: Reading promtool Errors and Finding the Root Cause

A check suite can fail at multiple layers: binary/schema version mismatch, YAML indentation, broken reference path, PromQL parser, duplicate rules lint, missing fixture samples, or runtime failing to load rules. Troubleshoot in order from **input files → command → expression → expected results → runtime**, rather than editing everything at random.

```mermaid
flowchart TD
    A["PR/config/rules test FAILED"] --> B{"promtool --version matches<br/>target server?"}
    B -->|No| V["Pin tool version<br/>and check CLI flags/schema"]
    B -->|Yes| C{"check config PASS?"}
    C -->|No| D["YAML/schema, timeouts,<br/>rule_files, relative paths"]
    C -->|Yes| E{"check rules PASS?"}
    E -->|No| F["groups/rules shape,<br/>PromQL parse/type, duplicate lint"]
    E -->|Yes| G{"test rules PASS?"}
    G -->|No| H["Fixture sample times,<br/>for/pending, labels, expected"]
    G -->|Yes| I["Deploy/reload after approval"]
    I --> J{"Runtime rules/targets<br/>data/alerts right?"}
    J -->|No| K["Operator selectors/reload,<br/>metric labels, PromQL, Alertmanager"]
    J -->|Yes| L["Evidence/approval:<br/>monitoring tested"]
```

### 16.1. Error: Config File Valid but Rule Path Does Not Exist

**Symptom:** `promtool check config prometheus.yml` cannot find `rules/checkout.rules.yml`.

**Diagnosis:**

1. Read the exact config file passed to the command.
2. Compare the `rule_files` pattern against rendered file paths.
3. Verify the config file directory and path resolution rules.
4. If running inside Docker/Kubernetes, verify volume mounts inside the **container** filesystem, not just on your laptop.
5. Avoid using `--syntax-only` to "fix" a missing-file failure: it merely skips checking the dependency.

### 16.2. Error: Unknown Field or Unsupported Feature

**Symptom:** a new Prometheus field is rejected by an older `promtool`.

**Diagnosis:**

- Compare `promtool --version` against the target Prometheus version.
- Check whether the key belongs in server config or if a Helm/Operator CR field was accidentally copied into the server file.
- Check feature flags and version-gated options (native histograms, experimental PromQL functions).
- Never use `--ignore-unknown-fields` as a blanket way to ignore unknown fields in production config.

**Rule:** upgrading binaries/features must be reviewed by the operator/platform owner; do not silently rewrite schemas just to make CI green.

### 16.3. Error: YAML Parse Error Even Though Expression Looks Right

Example:

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutDown
        expr: up{job="checkout"} == 0
        annotations:
          summary: "Host {{ $labels.instance }} down
```

The YAML string is missing a closing quote. The command can fail **before the PromQL parser** is even invoked. Close the quotes or use single quotes / block scalar `|`:

```yaml
annotations:
  summary: 'Host {{ $labels.instance }} down'
```

Do not misattribute a parser error on the last line as "wrong alertname" when the root cause is an unclosed string.

### 16.4. Error: PromQL Function Called with Invalid Input Type

```promql
rate(http_requests_total)
```

Must be a range vector:

```promql
rate(http_requests_total[5m])
```

Another type-check error:

```promql
sum_over_time(rate(http_requests_total[5m]))
```

because `sum_over_time` requires a range vector while `rate(...)` returns an instant vector. To aggregate further over time, a subquery with resolution may be needed:

```promql
sum_over_time(
  rate(http_requests_total[5m])[1h:1m]
)
```

However, subqueries can be very expensive, so semantics and cost must be evaluated. **The goal here is distinguishing parser/type errors, not recommending nested subqueries for every alert.**

### 16.5. Lint Error Duplicate Rule While Syntax Is Valid

Read:

```text
lint: duplicate rule ...
```

Audit recording rules sharing the same name and effective labels. Even with different expressions, output series can collide. **Do not simply append arbitrary suffixes** if dashboards/remote write rely on the old recording rule name; a migration contract and owner are required.

### 16.6. Unit Test Error: Expected Alert Firing Earlier

An alert:

```yaml
expr: up{job="checkout"} == 0
for: 2m
```

Input starts `up=0` at 2m. If `exp_alerts` expects the alert at 3m, the unit test is **right** to fail: the alert has only been pending for 1 minute. Map out the evaluation timeline explicitly rather than shortening `for` just to make the test green when the real SLO requires 2 full minutes.

### 16.7. Unit Test Error: Labels/Annotations Differ from Expected

If the rule adds:

```yaml
labels:
  severity: page
  team: checkout
```

but `exp_labels` only has `job/instance`, a mismatch will be reported. Check:

- How are labels from source samples preserved/propagated through query operators?
- Which labels are overridden/added by the rule?
- Is `alertname` checked in its own field?
- Does the label referenced by `$labels.instance` in the template exist?

Do not delete `severity/team` from the alert just to pass the test if Alertmanager needs them for routing.

### 16.8. Unit Test Error: Expected Recording Rule Is Empty

Fixture declares:

```yaml
series: 'up{job="checkout-api"}'
```

but expr:

```promql
sum by (job) (up{job="checkout"})
```

does not match. Fix the **test input or production contract** to match the real label rather than blaming promtool for an empty query.

### 16.9. Post-Deploy Error: `/rules` Does Not Show Rule Even Though Unit Tests PASS

This is usually a **deployment/selection issue**:

- Prometheus server's `rule_files` does not match the file.
- Files are not mounted properly.
- GitOps/Helm has not synced yet.
- Operator `ruleSelector/ruleNamespaceSelector` did not select the CR.
- Config reloader has not reloaded or rejected the config.

Check `/api/v1/status/config`, `/api/v1/rules`, Operator logs, and internal reload metrics. Do not write extra dummy unit tests for a rule that **has not been deployed**.

### 16.10. Runtime Error: Rule Health BAD While Static/Unit Tests PASS

Causes can include data cardinality exceeding fixtures, duplicate matching keys, TSDB timeouts, NaN/mixed histogram samples, or quotas. Inspect:

```http
GET /api/v1/rules
```

and:

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Narrow query scope, inspect real metric schemas/labels, and verify alert dependencies. Static validation does not replace capacity testing.

### 16.11. Runtime Error: Test Alert Firing, Notification Not Arriving

Inspect Alertmanager target config, routing/inhibition/silences, receiver credentials, networking, and delivery logs separately. Do not modify a correct PromQL rule to compensate for an Alertmanager routing error.

### 16.12. Quick Triage Matrix

| Symptom | Where it happens | Investigate first | What not to do |
| --- | --- | --- | --- |
| YAML parse error | Static | Quotes, indentation, list/map | Blindly add `--ignore-unknown-fields` |
| Unknown config field | Schema/version | Binary version, field location | Disable strict validation |
| Missing rule file | Path/mount | Config dir, globs, CI artifacts | Treat `--syntax-only` as final PASS |
| Invalid PromQL call | Parser/type | Range/instant types, parentheses | Arbitrarily rename metrics |
| Duplicate recording rule | Lint | Name + effective labels | Accept it just because YAML is valid |
| Alert fires at wrong time | Unit | `for`, evaluation interval, sample timeline | Guess expected times |
| Annotation mismatch | Unit | Label contract, templates | Delete routing labels |
| Test fixture has no data | Unit | Input series labels, values, times | Fabricate zero series to hide missing data |
| Rule CR not selected | Operator | Rule selectors, namespace labels | Patch StatefulSet directly |
| Rule runtime eval fail | Engine | Real labels/cardinality, limits, TSDB | Just re-run syntax checks |
| Target DOWN | Data plane | Targets API, exporter, TLS/timeout | Treat rule lint as scrape check |
| Alert fires without notify | Alertmanager | Route, silence, receiver, network | Treat promtool unit test as paging test |

## 17. Case Study: "Promtool Green Yet Checkout Has No Alerts"

### 17.1. Background

A Checkout team migrates to Prometheus Operator. The merge request includes:

```text
Updated Helm values
New PrometheusRule CR checkout-rules
ServiceMonitor checkout-api
PromQL alert CheckoutDown (for: 2m)
promtool unit test passing on laptop
```

After rollout, Grafana shows the Checkout target DOWN, yet there is no CheckoutDown alert in Alertmanager.

### 17.2. Milestone A — Standalone Check Rules PASS

Checkout rule group:

```yaml
groups:
  - name: checkout-health
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
```

`promtool check rules` PASSes because the YAML/PromQL file is valid. `promtool test rules` PASSes because the fixture provides `job="checkout"` and `up=0` long enough.

**Conclusion:** logic matching the **fixture** is fine, but config/CR selectors and real job labels have not been checked.

### 17.3. Milestone B — PrometheusRule CR Was Not Selected

Prometheus CR:

```yaml
spec:
  ruleSelector:
    matchLabels:
      monitoring-team: platform
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled
```

PrometheusRule CR:

```yaml
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    monitoring-team: checkout
```

Because object label `monitoring-team=checkout` does not match `platform`, the Operator **does not select the rule**. Furthermore, namespace `apps` also needs label `observability=enabled` per the CR selector.

**Verification:** compare CR and namespace labels, inspect generated config/rule files, and check `/api/v1/rules`. If the rule does not exist at runtime, Alertmanager can never receive this alert even if fixture logic PASSes.

### 17.4. Milestone C — Once the Rule Is Selected, the Expression Remains Empty

After fixing selectors per policy, the rule appears in `/api/v1/rules` yet never enters pending. Querying:

```promql
up{job="checkout"}
```

returns empty, whereas:

```promql
up{job="shop/checkout-api"}
```

returns the instances. The reason is that the OpenTelemetry/ServiceMonitor pipeline normalized the job identity to `shop/checkout-api`, different from the fixture's `checkout`. This is a **label contract mismatch** undetectable by `check rules`.

**Proper fix:** align the label contract, maintain test fixtures reflecting production, and review rule PromQL updates—never arbitrarily alter scrape labels if multiple dashboards depend on them.

### 17.5. Milestone D — Alert Firing Yet Alertmanager Still Does Not Notify

After fixing selectors, expression, and waiting `for: 2m`, `/api/v1/alerts` shows the alert firing. However, the Alertmanager route only matches `team="platform"`, while the alert lacks a `team` label or has `team="checkout"`.

**Resolution:** review Alertmanager routing/labels and test the receiver in staging; do not tweak `for` thresholds or change `rate()` when the rule logic is already right.

### 17.6. Case Study Summary

| Layer | Evidence | Status |
| --- | --- | --- |
| Static rule YAML/PromQL | `promtool check rules` | PASS |
| Fixture logic | `promtool test rules` | PASS |
| Kubernetes object selection | Operator selector/namespace match | Initially FAIL |
| Runtime PromQL label contract | `up{job="checkout"}` | Initially FAIL |
| Rule loaded/firing | `/api/v1/rules`, `/alerts` | PASS after fix |
| Delivery | Alertmanager route/receiver | FAIL until fixed |

This is a **simulated scenario chain**; there is no claim it was run on a real cluster. Lesson: a strong test strategy requires **multiple layers with evidence for each layer**, never letting a single green `promtool` run stand in for end-to-end monitoring verification.

## 18. Controlled Lab: From Three YAML Files to a Test Report

**Objective:** learners independently organize a fixture set of `prometheus.yml`, `rules/checkout.rules.yml`, and `tests/checkout.test.yml` from Sections 4 and 8; use `promtool` to validate offline in an **authorized lab workspace**. Runtime commands are only executed against a Prometheus staging instance with read access granted. In writing this document, **no extra files are created on the user's machine and no test commands are executed**.

### 18.1. Prerequisites and Safety Principles

Assume availability of:

```text
promtool binary in PATH
Known target Prometheus version
Separate lab directory monitoring/
  prometheus.yml
  rules/checkout.rules.yml
  tests/checkout.test.yml
Do not point to Prometheus production TSDB path
Do not use real credentials/Secrets in fixtures
No deploy permissions required to run static/unit tests
```

If no binary or file-creation permission exists in the lab, complete the exercise by **text analysis** and record `NOT TESTED` for runtime rather than fabricating a PASS.

### 18.2. Step 1 — Record Version and Verify CLI

```bash
promtool --version
promtool check config --help
promtool check rules --help
promtool test rules --help
```

Record the version/architecture. If an older version lacks a newer flag, do not gut the test by removing important semantics: obtain an approved version compatible with the server.

### 18.3. Step 2 — Create/Verify Config File in Lab

Copy **Section 4.1** into `monitoring/prometheus.yml` in the lab environment, never into a production path. Verify:

- Valid `global.scrape_interval`, `scrape_timeout`, `evaluation_interval`.
- `rule_files: [rules/checkout.rules.yml]`.
- One `scrape_configs` job named `checkout`.
- Placeholder target contains no internal tokens/secrets.

No running Prometheus process is needed for this step.

### 18.4. Step 3 — Create/Verify Rule File

Copy **Section 8.2** into `monitoring/rules/checkout.rules.yml`. Check:

```text
groups: checkout-health
group interval: 1m
record: job:up:sum
alert: CheckoutTargetDown
expr: up{job="checkout"} == 0
for: 2m
labels: severity=page, team=checkout
annotation: summary contains template $labels.instance
```

Confirm the rule file has root `groups` and no Kubernetes `apiVersion/kind/metadata/spec`.

### 18.5. Step 4 — Create/Verify Fixture

Copy **Section 8.3** into `monitoring/tests/checkout.test.yml`:

```yaml
rule_files:
  - ../rules/checkout.rules.yml
```

Verify `input_series` for both instances and expected `promql_expr_test/alert_rule_test`. Do not change the path to `rules/checkout.rules.yml` when the fixture lives inside `tests/`.

### 18.6. Step 5 — Check Server Configuration

```bash
cd monitoring
promtool check config prometheus.yml
```

Criteria: exit code 0 and no missing referenced rule files errors. If it fails, fix the file/schema/path; do not add `--syntax-only` and treat it as a final PASS.

### 18.7. Step 6 — Check Rule File

```bash
promtool check rules rules/checkout.rules.yml
```

Criteria: exit code 0. Compare output rule count against expected **1 recording + 1 alert = 2 rules** in the main fixture set.

### 18.8. Step 7 — Enable Lint as a Gate

```bash
promtool check config --lint=all --lint-fatal prometheus.yml
promtool check rules --lint=all --lint-fatal rules/checkout.rules.yml
```

Criteria: both return code 0. If a warning/lint fatal error occurs, diagnose the duplicate rule or interval issue instead of disabling lint in production.

### 18.9. Step 8 — Unit Test

```bash
promtool test rules tests/checkout.test.yml
```

Criteria:

- Recording rule outputs 2 at 0m, 1 at 3m, 2 at 6m.
- Alert is not firing at 3m.
- Alert fires at 4m with the exact `job/instance/severity/team` and summary.
- Alert is not firing at 6m.

If results differ, read stdout/stderr, recalculate the timeline/fixture, and check version. Never blindly update expected to match actual, as that can hide logic bugs.

### 18.10. Step 9 — Negative Case Check on a Fixture Copy

**Only in a lab copy**, change `for: 2m` to `for: 1m`, then re-run unit tests with expected values unchanged.

Expectation: the test suite must detect the difference (alert fires earlier). Then restore the rule to `2m` and confirm PASS. This is an **intentional mutation test**; never edit live rules or disable production alerts.

If the test suite does not fail, re-evaluate coverage: is there an assertion for non-firing before `for`?

### 18.11. Step 10 — Paper Check for Missing/Stale

Fixture:

```yaml
input_series:
  - series: 'up{job="checkout",instance="checkout-1"}'
    values: '1 0 stale _ 1'
```

With `for: 2m`, predict whether it fires at 3m. **Answer:** no, because the series does not continuously return `up=0` for 2 minutes; the stale marker and missing slot stop the expression from matching.

If the lab has the binary, add this case as a separate test group before expanding rules.

### 18.12. Step 11 — Parse Error Check on a Copy

In a **separate copy** of the lab rule file, change the expression to:

```promql
rate(http_requests_total[5m)
```

Run `promtool check rules` on the copy and verify the expected **non-zero exit code**. Restore the lab file after checking. Never commit this broken file to a production branch or edit a file others rely on.

### 18.13. Step 12 — Verify Referenced File vs Syntax-Only Difference

In a **copy of the lab config**, point `rule_files` to a nonexistent filename. Compare:

```bash
promtool check config --syntax-only prometheus-copy.yml
promtool check config prometheus-copy.yml
```

Expectation: syntax-only may pass by skipping referenced content checks, whereas full validation catches the missing file. **Do not** delete a real file or edit production config to test this case.

### 18.14. Step 13 — Check Readiness and Runtime If Staging Is Available

If an authorized read-only staging endpoint exists:

```bash
promtool check ready --url=http://127.0.0.1:9090
promtool query instant http://127.0.0.1:9090 'up{job="checkout"}'
promtool query instant http://127.0.0.1:9090 'job:up:sum{job="checkout"}'
```

Readiness and PromQL data depend on runtime. If no staging exists, record **NOT TESTED** for this step; do not probe placeholder hostnames on corporate networks outside scope.

### 18.15. Step 14 — Check Rule Load and Errors

On staging Prometheus:

```http
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/status/config
```

PromQL:

```promql
prometheus_config_last_reload_successful
```

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

If unit tests PASS yet runtime rules are missing, follow the selectors/mount/reload runbook. Do not conclude Alertmanager received notifications just because `/rules` lists the group.

### 18.16. Step 15 — Record Acceptance Report

| Check | Evidence to save | Status |
| --- | --- | --- |
| Matching tool version | `promtool --version`, server version | PASS/FAIL/NOT TESTED |
| Config syntax/schema | `check config` exit code | PASS/FAIL |
| Referenced rules present | Full check, file inventory | PASS/FAIL |
| Rule parser | `check rules` exit code | PASS/FAIL |
| Strict lint | `--lint=all --lint-fatal` | PASS/FAIL |
| Recording value | Fixture 0m/3m/6m | PASS/FAIL |
| Alert `for` timeline | Fixture 3m/4m/6m | PASS/FAIL |
| Alert labels/annotations | `exp_labels/exp_annotations` | PASS/FAIL |
| Negative/mutation coverage | Did editing `for` fail the test? | PASS/FAIL/NOT TESTED |
| YAML parse negative | Was broken expression copy rejected? | PASS/FAIL/NOT TESTED |
| Missing referenced file | Full check differs from syntax-only | PASS/FAIL/NOT TESTED |
| Runtime config/rule load | HTTP APIs, reload metrics | PASS/FAIL/NOT TESTED |
| Real target data present | `up` and expected metric labels | PASS/FAIL/NOT TESTED |
| Alert delivery | Alertmanager staging receiver | PASS/FAIL/NOT TESTED |
| Review/rollback owner | PR, test logs, approval | PASS/FAIL/NOT TESTED |

**Never mark PASS for unexecuted commands or unverified clusters.** Examples in this lesson are learning guides, not automated experimental outputs by the author.

## 19. Diagnosing Errors via Two Contrast Cases

### 19.1. Case A — promtool check config Cannot Find Rules

The Platform team has:

```text
monitoring/
  prometheus.yml
  rules/checkout.rules.yml
  tests/checkout.test.yml
```

In `prometheus.yml`:

```yaml
rule_files:
  - rules/checkout.rules.yml
```

The author moves `prometheus.yml` into a `configs/` folder while leaving `rule_files` unchanged. The resolved path becomes:

```text
monitoring/configs/rules/checkout.rules.yml
```

while the actual file remains at:

```text
monitoring/rules/checkout.rules.yml
```

**Symptom:** `promtool check config configs/prometheus.yml` fails because it cannot find the rules file. `--syntax-only` passes yet **does not fix the problem**.

**Solution:** update `rule_files: ["../rules/checkout.rules.yml"]` if policy allows, or move/mount rules to the path the real config will use. Then run full checks and unit tests.

### 19.2. Case B — check rules PASSes Yet Alert `for` Never Fires

Alert:

```yaml
- alert: CheckoutDown
  expr: up{job="checkout"} == 0
  for: 5m
```

Input:

```text
t=0m: up=1
t=1m: up=0
t=2m: up=0
t=3m: up=0
t=4m: up=0
t=5m: up=1
```

**Result:** while the expression matches from t=1m to t=4m, only 3 minutes elapsed; at t=5m the target is UP so the alert never fires after 5 full minutes. `check rules` reports no errors because this logic is completely syntactically valid.

If the service owner expects an alert within 3 minutes, review the SLO and `for` — do not edit the fixture to fake an alert firing. If the service owner wants anti-flapping, `keep_firing_for` can be added and tested separately. **The distinction between testing syntax and testing behavior is the core of this lesson**.

### 19.3. Takeaways

Case A is a **packaging/path/deployment error**; Case B is an **expectation or business-logic error**. Both can happen even when YAML files look valid. Therefore CI must combine full `check config`, `check rules`, `test rules`, semantic review, and post-deploy verification.

## 20. Practice Exercises with Answers

### Exercise 1 — Matching Commands to Three YAML Types

There are three files: `prometheus.yml`, `rules/checkout.rules.yml`, `tests/checkout.test.yml`. Which commands correspond to each?

**Answer:**

```bash
promtool check config prometheus.yml
promtool check rules rules/checkout.rules.yml
promtool test rules tests/checkout.test.yml
```

Do not swap the three file types because their root schemas differ.

### Exercise 2 — Why Should `promtool check config` Run Before Reload?

Someone edits `prometheus.yml` directly and sends `POST /-/reload`.

**Answer:** Run `promtool check config` beforehand because YAML, schema, timeout, and referenced rule errors can prevent the reload from applying. After reload, still verify `prometheus_config_last_reload_successful` and `/api/v1/status/config`; a passing check command **does not reload** Prometheus by itself.

### Exercise 3 — Scrape Timeout 20s with Interval 15s

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 20s
```

**Answer:** Invalid configuration because timeout exceeds interval. `promtool check config` can detect this. Fix timeout ≤ 15s with headroom for the exporter.

### Exercise 4 — Global Interval 30s, Per-Job Interval 10s

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: checkout
    scrape_interval: 10s
    scrape_timeout: 20s
    static_configs:
      - targets: ['checkout:8080']
```

**Answer:** Still invalid on job `checkout` because its effective interval is only **10s**. Do not evaluate against the 30s global interval.

### Exercise 5 — Why Is `--syntax-only` Passing Not Enough?

`prometheus.yml` references a nonexistent `rules/missing.rules.yml`.

**Answer:** `--syntax-only` skips checking referenced contents/files, so it can pass. Full `promtool check config prometheus.yml` checks those links. Never use syntax-only as the sole deployment gate.

### Exercise 6 — Does `check rules` Need a Running Prometheus Server?

**Answer:** No. It checks YAML/PromQL files offline using `promtool`'s parser. It does not scrape targets, contact Alertmanager, or need production TSDB.

### Exercise 7 — PromQL `rate(http_requests_total)`

An alert rule contains this expression. What is the error?

**Answer:** `rate()` requires a range vector, while `http_requests_total` is an instant vector. Fix to `rate(http_requests_total[5m])` if the real metric is a cumulative Counter. `check rules` catches the type error, though it cannot tell if the exporter is emitting a misnamed Gauge.

### Exercise 8 — Duplicate Rules Where Both PromQLs Are Valid

Two rules share record name `job:up:sum`, one using `sum(up)` and one using `count(up)`.

**Answer:** Risk of duplicate output name/labels and series collision. `promtool check rules --lint=duplicate-rules` or `--lint=all` detects this within the checked file/rule set. Fix naming/ownership or emitting conditions rather than just disabling lint.

### Exercise 9 — What Does `--lint-fatal` Do?

A file parses cleanly yet lint reports a duplicate rule.

**Answer:** With `--lint-fatal`, a lint error causes exit code `3` per current CLI docs. CI should treat any non-zero exit as failure, even when not YAML/parser exit code 1.

### Exercise 10 — Does `--lint=none` Disable Syntax Validation?

**Answer:** No. It disables rule/scrape config linting (depending on command), while still validating core syntax/schema. Do not use it to fix a PromQL expression missing a parenthesis.

### Exercise 11 — Test Fixture Using Wrong Path

Layout:

```text
monitoring/rules/checkout.rules.yml
monitoring/tests/checkout.test.yml
```

Fixture contains `rule_files: [rules/checkout.rules.yml]`.

**Answer:** Inside `tests/checkout.test.yml`, the relative path should be `../rules/checkout.rules.yml` per current unit-test loader rules. Using the server config path can fail with missing rule file.

### Exercise 12 — How Many Samples Is `'1x7'`?

**Answer:** Eight samples all equal to 1. The `axn` rule produces the initial sample plus n repeated samples. At 1m interval, this covers 0m through 7m.

### Exercise 13 — What Values Are in `'0+10x3'`?

**Answer:** `0, 10, 20, 30` — four samples. `n=3` is the **number of added increments**, not the total sample count.

### Exercise 14 — Alert `for: 2m` Starts Pending at Minute 2

Input `up=0` continuously at 2m, 3m, 4m, 5m. At which minute does the alert first fire (assuming 1m evaluation and no lag)?

**Answer:** **4m**, because t=2m is first true, t=3m is 1 minute pending, and t=4m reaches 2 full minutes.

### Exercise 15 — Why Does the Test at 3m Have `exp_alerts: []`?

Someone sees `up=0` and assumes it must fire immediately.

**Answer:** `for: 2m` requires the condition to persist for that duration. At 3m in the Section 8 fixture it has only been pending for 1 minute, so the **firing** alerts list at 3m is empty. This is a valid negative test, not a missing expectation.

### Exercise 16 — What Should Recording Rule Output Be at Minute 3?

Two instances:

```text
t=3m: up{instance="checkout-1"} = 0
t=3m: up{instance="checkout-2"} = 1
```

Rule:

```promql
sum by (job) (up{job="checkout"})
```

**Answer:** `job:up:sum{job="checkout"} = 1` at 3m. Output drops the `instance` label because `sum by(job)` keeps only `job`.

### Exercise 17 — Expected Test Missing `severity`

Alert rule adds `severity: page` and `team: checkout`; test `exp_labels` only lists `job/instance`.

**Answer:** The test can fail due to expected alert label mismatch. Add `severity` and `team`, and verify labels coming from the expression source. Do not remove routing labels just to make the test pass.

### Exercise 18 — Annotation Template Uses an Absent Label

Rule uses:

```yaml
annotations:
  summary: 'Pod {{ $labels.pod }} down'
```

Expression keeps only `job/instance`.

**Answer:** The template may render an unexpected/empty label value or broken message. `check rules` may still parse it. Add `exp_annotations` unit tests and update the template to a guaranteed label such as `$labels.instance` if appropriate.

### Exercise 19 — Does a Stale Series Equal `up=0`?

Input:

```text
1 0 stale _ 1
```

**Answer:** No. `stale` is a staleness marker and `_` is a missing sample, distinct from numeric 0. An `up == 0 for 2m` alert will not fire when the condition fails to continuously return a series across the wait period.

### Exercise 20 — Does `absent(up{job="checkout"})` Detect Losing One Specific Pod?

Job Checkout has 5 instances, and one disappears from discovery.

**Answer:** Not automatically. `absent(...)` primarily detects when the **entire set** of series matching the selector is absent, so if other instances remain it will not alert for the single missing Pod. Expected per-target checks require an inventory/desired series or a specifically designed rule.

### Exercise 21 — How Does `start_timestamp` Affect `time()`?

A fixture omits `start_timestamp`, yet the author expects `time()` to return the Unix timestamp when the test executes.

**Answer:** By default, fixtures start at timestamp 0 (epoch 1970), and `eval_time` is relative to that base. If testing calendar logic, declare an explicit `start_timestamp` (Unix or RFC3339) rather than relying on the CI runner's clock.

### Exercise 22 — Two Dependent Rule Groups

Group B reads a recording rule created by Group A. Unit tests pass intermittently due to evaluation order.

**Answer:** In test fixtures, declare `group_eval_order: [checkout-base, checkout-derived]` to enforce order at the same timestamp. Production does not guarantee the same cross-group dependency order by default; consider placing dependent rules in the same group or designing tested offsets/cadences.

### Exercise 23 — Should `fuzzy_compare: true` Be Enabled for Every Rule?

**Answer:** No. It only relaxes tiny differences in the last bits of floating-point mantissa; never use it to hide wrong thresholds/units or large discrepancies in p95/error ratios. Enable only when the expression's rounding behavior is understood.

### Exercise 24 — Can a `PrometheusRule` CR Be Passed Directly to `check rules`?

YAML has root `apiVersion/kind/metadata/spec.groups`.

**Answer:** No. `check rules` expects standalone `groups:`. Extract/render `.spec.groups` into a root `groups` file and check it, while validating CRD/Operator selection separately.

### Exercise 25 — Helm Values Pass Yet Runtime Rule Is Missing

Rendered chart produces a PrometheusRule with label `release: platform`, while the Prometheus CR requires `release: observability`.

**Answer:** Selectors do not match; unit tests/`check rules` can still PASS because their logic is independent. Fix the label/selector per policy and verify object/namespace labels, generated config, and `/api/v1/rules`; do not waste time editing the PromQL expression.

### Exercise 26 — What File Does `promtool check metrics` Need?

You have `metrics.prom` containing `# HELP`, `# TYPE`, and sample lines.

**Answer:**

```bash
cat metrics.prom | promtool check metrics
```

This command lints **exporter exposition**, not `prometheus.yml` or `checkout.rules.yml`. You can add `--extended` for cardinality-related analysis when supported by your version.

### Exercise 27 — Is `check service-discovery` as Safe as Offline `check rules`?

The job uses Kubernetes service discovery and credentials to call the API server.

**Answer:** Not entirely. `check service-discovery` can contact SD/cloud APIs, requiring valid network/credentials and must only run in authorized environments. It does not replace HTTP scrape health or data correctness.

### Exercise 28 — Why Is `check web-config` a Separate Command?

Prometheus uses `--web.config.file=web.yml` with TLS certificate/key references.

**Answer:** `promtool check web-config web.yml` validates the web TLS/auth file against its own schema. `check config prometheus.yml` only validates the server config passed to it, not web-config or cert mounts. Runtime auth/TLS testing is still needed post-deploy.

### Exercise 29 — Does Readiness Check Prove Rules Are Healthy?

`promtool check ready --url=http://prometheus:9090` PASSes.

**Answer:** No. Readiness indicates the server/endpoint is ready to serve per its probe; it does not verify rule expressions, target health, or Alertmanager receivers. Check `/api/v1/rules`, rule evaluation errors, Targets API, and notification path tests.

### Exercise 30 — What Evidence Is Required for a PR Deploying a Critical Alert?

The PR changes Prometheus server config and a critical alerting rule.

**Answer:** At minimum:

1. `promtool` version matching the target server.
2. Rendered config and all referenced files present; full `check config` PASS.
3. `check rules --lint=all --lint-fatal` PASS; no unintended duplicate rules/unknown fields.
4. `test rules` PASS covering positive, negative, `for` boundary, labels/annotations, and missing data.
5. Review of units/labels, cardinality/query cost, ownership, and rollback.
6. If using Operator/Helm, validate CRDs/selectors/mounts and generated config.
7. Post-deploy, verify reload success, loaded rules/targets/PromQL data, and evaluation failures/missed iterations.
8. Alertmanager routing/receiver integration test when required.

**Never replace** this evidence with a single "YAML validated" comment or a green Grafana screenshot.

## 21. Production Checklist: What File to Check, When, and Who Owns It?

| Item | Acceptance question | Expected evidence |
| --- | --- | --- |
| **Config source clear?** | Which Git/Helm/Operator/manifest is the source-of-truth? | PR/commit and rendered artifacts |
| **Versions match?** | Is promtool compatible with the server loading the config? | `promtool --version`, server/Operator versions |
| Trusted binary? | Is the tool/image pinned by version/checksum? | Artifact policy/supply-chain evidence |
| Clear layout? | Where are config, rules, and tests located? | Tree paths/documentation |
| Server YAML valid? | Does it parse under the target Prometheus schema? | `promtool check config` exit 0 |
| Full validation? | Not relying solely on `--syntax-only`? | Full check logs/exit code |
| Referenced rule files present? | Do globs and relative paths match? | Rule file inventory and full check |
| Scrape timeout valid? | Does effective timeout not exceed interval? | Schema/config check |
| Job name/path/labels right? | Are `job_name`, `metrics_path`, relabeling intentional? | Config review/target discovery test |
| Unknown fields? | Any fields unsupported by server version? | Strict check, no blanket ignore |
| Rule YAML schema valid? | Is root `groups` structured properly? | `promtool check rules` |
| Rule names valid? | Are recording/alert names and group names proper? | Check rules, naming review |
| PromQL parse/type valid? | Does `rate()` take range vector, valid joins? | Check rules |
| Duplicate rules? | Any duplicate recording name/label set? | `--lint=all --lint-fatal` |
| Long scrape interval? | Does it exceed lookback profile? | Appropriate config lint |
| Lint fatal as gate? | Does non-zero exit fail CI? | CI exit code 0/1/3 |
| Out-of-schema metadata separated? | Avoiding `--ignore-unknown-fields`? | Strict schema and file separation |
| Unit tests have fixtures? | Testing `input_series` and expected? | `promtool test rules` PASS |
| Test `for`/state transitions? | Covering pending→firing→recovery cases? | Timeline table and assertions |
| Test false positives? | Normal non-firing case included? | `exp_alerts: []` |
| Test missing/stale? | Target/metric loss distinct from 0? | `_`/`stale` test groups |
| Test counter resets? | `rate/increase` checked with resets? | Controlled counter fixture |
| Histogram semantics? | Units/buckets/names/labels right? | Fixture with expected p95/ratios |
| Recording rule output? | Labels/value/aggregation match scope? | `promql_expr_test` |
| Alert labels? | Severity/team/cluster/instance right? | `exp_labels` |
| Annotation templates? | Summary/description render properly? | `exp_annotations` |
| Rule group priority? | Any cross-group dependencies? | Group eval review and test ordering |
| Consistent fixture timing? | `evaluation_interval`, `interval`, `start_timestamp` right? | Timestamp/timeline notes |
| No careless precision bypass? | Is `fuzzy_compare` justified? | Float tolerance review |
| Suite catches mutations? | Does editing `for`/labels fail tests? | Sandbox mutation test evidence |
| CI lacks production creds? | Static tests run without deploy secrets? | CI service account permissions |
| Full test file coverage? | Do new rules have corresponding fixtures? | File inventory/test matrix |
| Helm values rendered? | Not checking raw values as Prometheus config? | Rendered manifests |
| PrometheusRule CR checked separately? | CRD/schema, `spec.groups` extracted properly? | Validation artifact + rule check |
| Operator selectors reviewed? | Do `ruleSelector/ruleNamespaceSelector` match? | CR labels/ns labels |
| Generated/runtime config right? | Did Operator pick up rules and jobs? | `/api/v1/status/config`, `/rules` |
| Reload succeeded? | Did new config take effect? | `prometheus_config_last_reload_successful` |
| Rule evaluation healthy? | No evaluation failures/missed iterations? | Engine metrics |
| Target/metric data present? | Real exporter emits expected labels/metric types? | `/targets`/PromQL/API |
| Query cost considered? | Is rule too heavy or creating duplicate series? | Query stats/TSDB workload review |
| Cardinality controlled? | Recording outputs avoid dynamic labels? | Series count/index review |
| Alertmanager endpoint healthy? | Does Prometheus deliver alerts cleanly? | Alertmanager config/targets |
| Delivery tested? | Did alert reach the right receiver/team? | Staging notification evidence |
| Rollback procedure? | Who restores config/rules on failure? | Versioned release/owner |
| No manual live edits? | Changes flow via GitOps/source-of-truth? | Change management evidence |
| Categorized results? | Static/Unit/Runtime/Delivery each checked? | Test report |
| Unrun items marked? | No fake PASS? | `NOT TESTED` or blocker |

### 21.1. Practical Command Matrix

| You want to know… | Appropriate command | What it does not guarantee |
| --- | --- | --- |
| Is server config file valid? | `promtool check config prometheus.yml` | Does not test real target scraping |
| Quick initial config parse only? | `promtool check config --syntax-only prometheus.yml` | Does not check referenced file contents |
| Does rule YAML/PromQL parse? | `promtool check rules rules.yml` | Does not confirm business correctness |
| Does rule have duplicate lint? | `promtool check rules --lint=all --lint-fatal rules.yml` | Does not rule out every runtime collision |
| Does alert fire on exact timeline? | `promtool test rules fixture.yml` | Does not test Alertmanager delivery |
| Is web TLS/auth file valid? | `promtool check web-config web.yml` | Does not prove runtime ingress policy |
| Does exporter text format have issues? | `cat metrics.prom \| promtool check metrics` | Does not prove full PromQL logic |
| How does discovery/relabel resolve targets? | `promtool check service-discovery config.yml job` | May call network/API; doesn't test exporter metrics |
| Is Prometheus healthy/ready? | `promtool check healthy/ready --url=...` | Does not prove rule health |
| What runtime metrics exist now? | `promtool query instant ...` | Depends on runtime data and read permissions |
| Are rules loaded? | HTTP `/api/v1/rules` | Does not prove alert delivery |
| Did configuration reload? | HTTP `/api/v1/status/config` + reload metric | Does not prove targets are UP |

### 21.2. Categorizing Results Before Approval

A technical report can use:

```text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
CHAPTER: Testing
LESSON: Checking Configuration and Rule Files with promtool

PROMTOOL_VERSION: <approved version>
PROMETHEUS_TARGET_VERSION: <target version>
CONFIG_CHECK: PASS / FAIL / NOT TESTED
RULES_CHECK: PASS / FAIL / NOT TESTED
LINT_FATAL: PASS / FAIL / NOT TESTED
RULE_UNIT_TEST: PASS / FAIL / NOT TESTED
RENDERED_ARTIFACTS_CHECK: PASS / FAIL / NOT TESTED
OPERATOR_SELECTOR_CHECK: PASS / FAIL / N/A / NOT TESTED
RUNTIME_LOAD_CHECK: PASS / FAIL / NOT TESTED
TARGET_DATA_CHECK: PASS / FAIL / NOT TESTED
RULE_EVALUATION_HEALTH: PASS / FAIL / NOT TESTED
ALERT_DELIVERY_CHECK: PASS / FAIL / NOT TESTED

EVIDENCE: <CI logs, fixture paths, API readouts, timestamps>
OWNER: <service/platform owner>
REVIEWER: <reviewer>
ROLLBACK: <approved procedure>
```

A passing unit test on fixtures with `RUNTIME_LOAD_CHECK=NOT TESTED` is not an unconditional failure of the lesson; it is an **evidence boundary that must be stated clearly** prior to a production release.

## 22. Summary and References

### 22.1. Standard Lifecycle of a Rule Change

```text
Change prometheus.yml / rules
               |
               v
       Render + inventory
               |
               v
    promtool check config
               |
               v
    promtool check rules
       lint --lint-fatal
               |
               v
     promtool test rules
       expected values/alerts
               |
               v
    Review + change approval
               |
               v
       Deploy/reconcile
               |
               v
    Prometheus /config /rules
        /targets /alerts
               |
               v
  Grafana/SLO + Alertmanager
     delivery verification
```

### 22.2. Six Things to Remember

1. **Pick the right file type and command.** `check config` is for Prometheus server config; `check rules` is for standalone `groups:` rules; `test rules` is for fixtures with `input_series` and expected values/alerts. `PrometheusRule` CRs and Helm values need proper rendering/extraction.
2. **Do not treat `--syntax-only` as complete verification.** Full config checks cover referenced files/rules; paths, globs, and volume mounts must be verified.
3. **Lint complements static validation.** `--lint=all --lint-fatal` helps CI reject duplicate rules or questionable config per version, yet does not prove expressions make business sense.
4. **Logic is only proven with reference data.** Unit tests need samples, evaluation intervals, `for` timelines, expected labels/annotations, non-firing cases, stale/missing data, and counter resets when applicable.
5. **A rule stored in Git is not guaranteed to be loaded by Prometheus.** With Operator/Helm, verify selectors, namespaces, generated config, reload status, rule health, and target data at runtime.
6. **Alert firing does not equal notification reaching on-call.** Alertmanager routing/receivers, auth/TLS/networking, and operational policies require separate testing.

### 22.3. Lesson Completion Criteria

You truly master `promtool` when you can:

- Explain why a server config file containing an invalid timeout is blocked before deployment.
- Distinguish `check config --syntax-only` from a full check when a rule file is missing.
- Catch PromQL parse/type errors even when YAML is completely valid.
- Write a fixture counting UP targets and proving an alert fires at the exact `for` mark.
- Design negative tests for missing/stale data and unmet thresholds.
- Explain why an applied `PrometheusRule` CR may not appear in runtime rules.
- Build a CI gate using exit codes, fatal lint, and a pinned `promtool` version.
- List which runtime and Alertmanager evidence still must be collected after unit tests.

### Official References

- [Prometheus — promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): syntax for `check config`, `check rules`, `test rules`, lint flags, exit status, metric/service discovery/health checks.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML server config, `global`, `scrape_configs`, `rule_files`, relabeling, reload semantics, and schema.
- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): groups, recording rules, alerting rules, interval/labels, syntax checking, and evaluation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations, and alert states.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `input_series`, `values`, `_`/`stale`, `eval_time`, `exp_alerts`, `exp_samples`, `start_timestamp`, and `group_eval_order`.
- [Prometheus — HTTP configuration for promtool](https://prometheus.io/docs/prometheus/latest/configuration/promtool/): `--http.config.file`, TLS/auth when commands contact a Prometheus server.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness, and types.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate/increase/absent/histogram_quantile` and data correctness.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching, and output label semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): status config, rules, alerts, targets, and query APIs for runtime verification.
- [Prometheus — Web configuration and TLS/auth](https://prometheus.io/docs/prometheus/latest/configuration/https/): configuring auth/TLS and protecting web endpoints.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): trust boundaries for configs, query APIs, and admin/lifecycle endpoints.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus/PrometheusRule CRD schemas, rule selectors, and generated config ownership.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): monitor/rule selection, generated config, reconciliation, and debugging practices.
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/): distinguishing CRDs/CRs from native application config files.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): connecting Grafana queries to runtime Prometheus and verifying dashboards.
