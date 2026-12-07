# Integrating Checks into CI and Preserving Evidence for Configuration Changes

## 1. Why Prometheus Configurations Must Go Through CI

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, a tiny edit inside `scrape_configs`, discovery/relabeling, PromQL, recording/alerting rules, remote write, or retention can drop thousands of series, spike cardinality, trigger false alerts, or blind the entire observability stack. Syntactically valid YAML **never guarantees** behaviorally safe configuration.

For example, suppose an operations team changes:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: "payments"
```

to:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: "payment"
```

Prometheus accepts both snippets cleanly, yet if workloads carry `app=payments`, the updated rule silently drops every target for that service. `promtool check config` **cannot guess** the intended application name inside your cluster. Therefore CI needs layered validation, while **evidence** must tie strictly to the exact commit, tool versions, rendered manifests, test outputs, and reviewer approvals.

### Learning Objectives

After completing this lesson, you will be able to:

1. Design CI pipelines covering Prometheus, Alertmanager, Helm/Operator, and Grafana configuration changes.
2. Validate config files, rules, and web configs with matching tool binary versions.
3. Author unit tests for recording/alerting rules via `promtool test rules`.
4. Test behavioral semantics: `for` durations, missing series, Counter resets, histograms, relabeling, and cardinality.
5. Distinguish offline checks, staging integration tests, and post-deploy verification.
6. Preserve reproducible evidence artifacts: commit SHAs, image digests, test logs, manifests, and approvals.
7. Enforce quality gates, controlled rollouts, canaries, rollbacks, and audit trails.

> **Scope:** Filenames, namespaces, services, and paths in this lesson are **illustrative**, not commands meant for production execution. Modify only authorized, owned configuration sources. Nothing here requires opening the Admin API or injecting synthetic test data into live systems. `promtool` flag names can vary across releases; always check `promtool --version` and `promtool help ...`.

## 2. Testing and Evidence Flow from Pull Request to Rollout

```mermaid
flowchart TD
  A["PR: configs/rules/dashboards"] --> B["Static: schema, YAML, promtool"]
  B --> C["Semantic: rule unit tests, policy"]
  C --> D["Render Helm/Operator + diff"]
  D --> E["Staging: scrape, PromQL, alerts"]
  E --> F{"Meets change criteria?"}
  F -->|No| X["Reject / fix / re-verify"]
  F -->|Yes| G["Approval + immutable evidence"]
  G --> H["Progressive rollout"]
  H --> I["Post-deploy verification"]
  I --> J{"SLOs & data contract met?"}
  J -->|Yes| K["Close change + archive evidence"]
  J -->|No| L["Rollback/mitigate + incident log"]
```

**CI guards pre-deploy; staging and post-deploy verification provide operational proof.** A green “check passed” log only shows that a validator accepted static inputs in the test runner—not that live systems handle networks, RBAC, TSDB quotas, and real traffic properly.

## 3. Change Scope: Which Files Affect Which Layers?

| Type | Example Source | Minimum Validator | Extra Behavior to Verify |
| --- | --- | --- | --- |
| Prometheus server config | `prometheus.yml` | `promtool check config` | Scrape/SD, remote write, Alertmanager targets |
| Rule groups | `rules/*.yml` | `promtool check rules` | PromQL unit tests, `for`/labels, missing series |
| Prometheus web config | `web.yml` | `promtool check web-config` | TLS, certificates, auth behavior |
| Alertmanager | `alertmanager.yml` | `amtool check-config` | Routing, matchers, silences, delivery |
| Helm values | `values.yaml` | YAML/schema, `helm lint`, `helm template` | Generated configs, CRs, Pod args |
| Prometheus Operator | `Prometheus`, `ServiceMonitor`, `PrometheusRule` | Kubernetes/OpenAPI/CRD validation | Selectors, namespaces, generated rules/config |
| Kubernetes policy | `NetworkPolicy`, RBAC | Schema/admission | Positive/negative connectivity checks |
| Grafana dashboard | JSON / provisioning | JSON/schema/provisioning checks | Panel PromQL, variable labels, datasources, No Data |
| Recording contract | Metric names, labels, units | Unit/golden assertions | Cardinality, query parity, downstream consumers |

Never assume a single `promtool check config` validates Alertmanager, Grafana, Operator CRDs, or behavioral rule semantics.

## 4. Three-Layer Testing: Syntax, Semantics, and Integration

| Layer | Question Answered | Examples Caught |
| --- | --- | --- |
| **Syntax/schema** | Does the parser accept the file? | Bad YAML indentation, unknown fields, PromQL syntax errors |
| **Offline semantics** | Do sample inputs yield intended outputs/states? | Wrong `for` duration, dropped grouping label |
| **Integration/staging** | Do real targets, data, and security settings align? | Mismatched PodMonitor selector, TLS 403, NetworkPolicy drop |

### An Example Passing Both First Layers Yet Failing in Staging

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.apps.svc:9464"]
```

Parsers confirm clean syntax, and rule unit tests simulate synthetic `up`. Yet if the actual application listens on port `8080`, staging immediately reports `up=0`. That is why **synthetic inputs never replace connectivity and target inventory verification**.

## 5. Quality Gate Policy Before Approving a PR

Recommended gates:

1. **G0 — Scope:** PR edits only owned config sources; cites an issue/change ID and owner.
2. **G1 — Format/schema:** valid YAML/JSON, zero leaked secrets, fields match target version.
3. **G2 — Promtool:** `check config`, `check rules`, and `check web-config` on applicable files.
4. **G3 — Unit:** `test rules` covering normal, outage, recovery, and missing-series cases.
5. **G4 — Render/diff:** Helm/Operator outputs rendered and diffed using pinned versions.
6. **G5 — Behavioral contracts:** target counts, labels, series cardinality, alert routing, metric migrations.
7. **G6 — Staging:** smoke checks, canaries, and monitoring golden signals.
8. **G7 — Approval:** owning team approves explicitly based on recorded evidence.
9. **G8 — Post-deploy:** observed live behavior and SLOs pass, alongside verified rollback readiness.

**Not every PR requires hours-long load benchmarks.** Scope intensity proportionally to risk, yet *baseline gates* must never be waived merely because a change looks like “just a YAML tweak.”

## 6. Defining Real Evidence Beyond Green Pipeline Screenshots

Strong evidence answers:

- **Input:** commit SHA, PR number, base SHA, exact diff, and source of truth.
- **Toolchain:** exact Prometheus/promtool/Alertmanager/Helm versions, image digests, chart/CRD versions.
- **Command:** exact validator invoked, flags, and working directory.
- **Output:** stdout/stderr, exit codes, test counts, warnings, and JUnit XML if available.
- **Scope:** which files, targets, metrics, and rules were tested vs. untested.
- **Runtime:** staging revision, `/targets`/`/rules` captures, query samples, timings, and SLIs.
- **Decision:** reviewer identity, approvals, waivers, or rollback triggers.
- **Integrity:** artifact checksums, immutable storage/retention, and release linkage.

A “CI ✅” screenshot means nothing if deployment pulls a different Prometheus image, overwrites artifacts, or deploys outside the tested commit.

## 7. Reference Layout: Git Sources vs. Immutable Outputs

```text
repo/
  prometheus.yml
  rules/
    availability.rules.yml
    recording.rules.yml
  tests/
    availability.test.yml
    recording.test.yml
  alertmanager/
    alertmanager.yml
  web/
    web.yml
  helm/
    values.yaml
  dashboards/
    platform-health.json
  ci/
    quality-gates.sh

CI artifacts (do not commit generated secret-bearing output):
  reports/
    validators.json
    unit-tests.xml
    rendered-manifests.redacted.yaml
    diff-summary.txt
    evidence-manifest.json
    hashes.sha256
```

This is a **reference layout**, not a requirement to create every file during this module. In large mono-repos, use change-impact detection to run targeted checks, while shared changes (Prometheus versions, Helm charts, CRDs) must trigger full validation.

## 8. Pin Tool Versions: Passing on One Release Never Carries Over Automatically

Prometheus and `promtool` continuously evolve OTLP support, native histograms, PromQL functions, and linting; Alertmanager updates matcher parsers; Operator/Helm update CRD schemas.

### Rules

1. Test with **`promtool` matching the deployed Prometheus server version**.
2. Across multi-version fleets, test against an explicit **version matrix** with clear owners.
3. Reference container images by **pinned tags and immutable digests**—never floating `latest` inside release gates.
4. Record exact `promtool --version`, `amtool --version`, and image digests in evidence.
5. Never fix a newer field rejected by an older server by turning off validation.

### Example Evidence Metadata

```text
Prometheus target version: 3.x.y (PINNED)
Promtool version:          3.x.y (matching target)
Alertmanager version:      0.x.y (PINNED)
Helm chart version:        x.y.z
Prometheus Operator CRD:   compatible version
Git commit:                <full-commit-sha>
Build/run id:              <ci-run-id>
UTC evaluated at:          <timestamp>
```

Never leave placeholders posing as real versions. Substitute verified versions and digests when implementing real production workflows.

## 9. Distinguishing `check config` from `check rules`

```bash
# Validates Prometheus config and accessible referenced files.
promtool check config prometheus.yml

# Validates individual rule files independently.
promtool check rules rules/availability.rules.yml
promtool check rules rules/recording.rules.yml
```

`promtool check config` validates YAML config and resolves accessible `rule_files` relative to working directory/paths. **Never assume** it validated an unreferenced file or one omitted from the checked-in tree. Enumerate and check rule files explicitly where needed.

### Reviewer Questions

- Does `prometheus.yml` point to the exact deployed `rule_files`?
- Do globs still match after Helm/ConfigMap rendering?
- Did `check config` resolve CI paths instead of container mount paths?
- Which rules come from Operator `PrometheusRule` CRs rather than static local files?
- Do checked files match actually deployed artifacts rather than stale copies?

## 10. Why `--syntax-only` Cannot Replace Full Validation

On supporting `promtool` versions:

```bash
promtool check config --syntax-only prometheus.yml
```

`--syntax-only` helps when unprivileged PR runners lack mounted TLS certs, secret files, or referenced rule mounts and only need grammar/schema checks. However, it **skips file/reference checks**; treating it as complete validation allows missing files, broken paths, or broken rule files into production.

### Two-Tier Gates

- **PR fast lane:** `--syntax-only` when unprivileged runners genuinely lack secrets.
- **Protected pre-deploy rendered lane:** full `promtool check config` with environment-accurate file layouts and securely scoped credentials.

**Never inject production secrets into untrusted PR jobs** just to satisfy full checks; rely on staging/dummy credentials, read-only mounts, or protected environments.

## 11. Linting: Treat Warnings Under Explicit Policy

Current `promtool` releases support `--lint` and `--lint-fatal` on `check config` and `check rules`:

```bash
promtool check rules --lint=all --lint-fatal rules/availability.rules.yml
promtool check config --lint=duplicate-rules --lint-fatal prometheus.yml
```

Verify exact supported flags (`--lint=all`, `duplicate-rules`, or `none`) via `promtool check rules --help`.

### Solid Lint Policy

- Parser/schema errors: **hard fail**.
- Duplicate recording/alerting rules (when detected): **hard fail**.
- Metric naming lint violations: **fail or require time-bounded documented exception**.
- Unrelated advisory warnings with documented exceptions: **reviewer sign-off**.
- Never set `--lint=none` globally to sweep issues under the rug; document any narrow suppression.

## 12. Validate Web Configs and Alertmanager Separately

```bash
# Prometheus TLS / basic auth web config:
promtool check web-config web/web.yml

# Alertmanager routing, receivers, and matchers:
amtool check-config alertmanager/alertmanager.yml
```

### Alertmanager Matcher Compatibility Caveat

Alertmanager supports classic, fallback, and strict UTF-8 matcher parsers. `amtool check-config` may print **UTF-8 matcher warnings** while still returning exit 0 on older parser defaults; check stderr and run strict-mode validation **where supported** ahead of enabling strict matcher modes live.

**Never equate `amtool check-config` with notification delivery testing.** Cleanly parsed routes never prove webhook/SMTP credentials work or on-call responders receive pages.

## 13. PromQL/Rule Unit Tests Matter Far More Than Parsing

Example rule:

```promql
rate(http_requests_total{job="checkout",code=~"5.."}[5m])
/
rate(http_requests_total{job="checkout"}[5m])
```

Parsing passes cleanly, yet semantics fail when:

- Both denominator and numerator carry `code`, making vector matching break or drop zero-error ratios.
- Missing series leave alerts silently un-fired during outages.
- Counter resets, scrape gaps, or overly short ranges skew `rate`.
- Intermittent drops reset `for: 5m` mid-incident.
- Labels/annotations omit owner, cluster, or intended severity.

**Unit tests must assert concrete outputs under realistic fault patterns**, prioritizing known false-negative and false-positive failure modes rather than chasing raw test counts.

## 14. Complete Example: Rule File Designed for Testing

Suppose `rules/availability.rules.yml` contains:

```yaml
groups:
  - name: checkout-availability
    interval: 1m
    rules:
      - record: job:up:ratio
        expr: avg by (job) (up{job="checkout"})

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: 'Checkout {{ $labels.instance }} down'
```

**Contract:**

1. When all `up` samples equal 1, the recording rule outputs ratio `1` for `checkout`.
2. When a target goes down, the ratio across **currently present targets** drops accordingly.
3. The alert fires strictly after the condition holds continuously for `for: 2m`.
4. Recovery before reaching `for` prevents firing.
5. Disappearing from service discovery evades `up == 0`, requiring a **separate missing-target alert** backed by expected inventory.

`job:up:ratio` is illustrative; production services require consistent recording rule naming, ownership, and stable labels.

## 15. Complete Unit Test for `for`, Recovery, and Recording Rules

`tests/availability.test.yml`:

```yaml
rule_files:
  - ../rules/availability.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-target-down-and-recovers
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-a:8080"}'
        # 0m=1, 1m=1, 2m=0, 3m=0, 4m=0, 5m=1, 6m=1
        values: '1 1 0 0 0 1 1'

    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-a:8080
              severity: page
              team: checkout
            exp_annotations:
              summary: "Checkout checkout-a:8080 down"

      - eval_time: 5m
        alertname: CheckoutTargetDown
        exp_alerts: []

    promql_expr_test:
      - eval_time: 0m
        expr: job:up:ratio
        exp_samples:
          - labels: 'job:up:ratio{job="checkout"}'
            value: 1

      - eval_time: 4m
        expr: job:up:ratio
        exp_samples:
          - labels: 'job:up:ratio{job="checkout"}'
            value: 0
```

Run from repository root:

```bash
promtool check rules rules/availability.rules.yml
promtool test rules tests/availability.test.yml
```

### Reading the Timeline

| Minute | Input `up` | Expected Alert State |
| --- | ---: | --- |
| 0 | 1 | Inactive |
| 1 | 1 | Inactive |
| 2 | 0 | Pending begins |
| 3 | 0 | Pending (< 2m still) |
| 4 | 0 | Firing |
| 5 | 1 | Resolved / not firing |
| 6 | 1 | Inactive |

In unit tests, `exp_alerts: []` asserts solely **zero firing alerts** at that evaluation time without separating pending from inactive. Confirm pending states via staging Prometheus `/api/v1/alerts` checks where required.

Official reference: [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/).

## 16. Test Files Feed `promtool test rules`, Not `check rules`

Distinguish schemas cleanly:

```text
rules/availability.rules.yml
  groups:
    - name: ...
      rules:
        ...

tests/availability.test.yml
  rule_files:
    - ../rules/availability.rules.yml
  evaluation_interval: 1m
  tests:
    - input_series: ...
      alert_rule_test: ...
      promql_expr_test: ...
```

**Common pitfall:** running `promtool check rules tests/availability.test.yml` or `promtool test rules rules/availability.rules.yml`. Both files have distinct **schemas and roles**. Resolve `rule_files` paths relative to the **test file path**, matching CI working directories cleanly with local runs.

## 17. `input_series` Fixtures: Shorthand, Resets, Missing, and Stale

`promtool` fixtures support shorthand notation:

```yaml
input_series:
  - series: 'up{job="a",instance="x"}'
    values: '1+0x3 0 0 1'

  - series: 'http_requests_total{job="a"}'
    values: '0+10x4 5 15'

  - series: 'app_queue_depth{job="a"}'
    values: '3 _ _ stale 2 1'
```

Meaning:

- `1+0x3` = four consecutive values of 1.
- `0+10x4` = `0 10 20 30 40`, followed by `5` representing a **Counter reset**.
- `_` = missing sample at that slot.
- `stale` = explicit staleness marker, distinct from numeric 0.

Recent versions also support native histogram fixture syntax—confirm exact syntax support against your pinned Prometheus/`promtool` binary.

### Common Trap

`_` is never 0, and Counter resets are normal on process restarts. Test **resets, scrape gaps, and missing series** rather than testing monotonic sequences alone.

## 18. Testing `start_timestamp` and Time Functions

By default, unit tests start at **Unix epoch 0**, with `eval_time` acting as relative offset. `time()` follows this simulated clock. Rules checking Unix timestamps should pin `start_timestamp`:

```yaml
rule_files:
  - ../rules/availability.rules.yml
evaluation_interval: 1m
tests:
  - name: deterministic-clock
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-a:8080"}'
        values: '1 1 1'
    promql_expr_test:
      - expr: vector(time())
        eval_time: 0m
        exp_samples:
          - labels: "{}"
            value: 1767225600
```

Verify your `promtool` version supports `start_timestamp`. Comparing real Unix timestamps against epoch 0 skews age checks by decades.

### Note on Scalar Labels

Because `time()` returns a **scalar**, wrapping it in `vector(time())` produces an **instant vector with an empty `{}` labelset** for `promql_expr_test` (never invent `job`/`instance` labels on scalar outputs). If using older binaries lacking `start_timestamp`, adapt fixtures or upgrade the test runner per roadmap.

## 19. Testing Multiple Rule Groups, Dependencies, and Evaluation Order

Recording rules in group A often feed alerting rules in group B. Sharing evaluation timestamps makes **evaluation order** significant:

```yaml
rule_files:
  - ../rules/recording.rules.yml
  - ../rules/alerts.rules.yml
evaluation_interval: 1m
group_eval_order:
  - record-service-rate
  - alert-service-slo
tests:
  - name: rule-groups-same-timestamp
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout"}'
        values: '0+10x10'
    promql_expr_test:
      - expr: 'sum(rate(http_requests_total{job="checkout"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: "{}"
            value: 0.16666666666666666
```

**This schematic omits actual definition files**—add corresponding rule files and metric assertions in practice. Use `fuzzy_compare: true` cautiously for tiny floating-point noise without masking significant logic errors, focusing primarily on **group dependencies and evaluation order**.

## 20. Negative Tests Belong in CI

Go beyond “everything healthy” fixtures:

| Scenario | Input | Expected Contract |
| --- | --- | --- |
| Normal | Steady Counter growth | Recording rates/ratios accurate |
| Target down | `up` drops 1→0 | Alert transitions pending → firing at `for` |
| Quick recovery | Condition clears before `for` | Alert does not fire |
| Target lost from SD | `up` goes stale/missing | Separate expected-target alert catches it |
| Counter reset | Sudden drop to low value | `rate/increase` handle reset smoothly |
| Zero traffic | Counter present yet flat | Numeric 0 valid, not No Data |
| Missing numerator | Error counter absent | Avoid false “0% errors” while requests run |
| Missing denominator | Total counter absent | Never divide by zero or report healthy |
| Label churn | `instance`/`pod` changes | Queries preserve service identity cleanly |
| Histogram buckets | Valid classic/native shapes | Quantile queries never mix representations |
| Cardinality spike | New high-cardinality label | Budget/lint gate catches violation |
| Rule template | Missing/changed label | Annotations/routing stay intact |

**Negative tests carry maximum value when linked directly to past incidents** and change IDs.

## 21. Common Broken Alert: `absent` Misses Partial Fleet Loss

Alert:

```promql
absent(up{job="checkout"})
```

fires only when **zero matching series remain**. It **fails to catch one lost instance** while peers remain UP.

To test real coverage in CI, supply an **independent inventory fixture**:

```promql
monitoring_expected_target{job="checkout"}
  unless on (job, instance)
up{job="checkout"}
```

This holds when expected and observed inventories share stable label contracts. Include a CI fixture with **one target missing and one target down**, asserting distinct alerts for each failure mode.

## 22. PromQL Semantic Correctness Before Optimization

Bugs `promtool check rules` **never flags as syntax errors**:

- `sum(rate(requests_total[5m]))` dropping `tenant` before multi-tenant alerting.
- `rate(metric[1m])` under 60s scrapes holding only 1–2 samples and going empty.
- `avg(p95_latency)` miscomputing fleet quantiles instead of pooling buckets/native histograms.
- `group_left` joins multiplying series or failing many-to-many under real duplicates.
- `or vector(0)` converting missing telemetry into fake zero.
- Overly broad `label_replace` regexes corrupting join keys.
- Recording rules overwriting raw metric names or colliding on labelsets.

**Semantic quality gates** combine unit fixtures, naming/label linters, and staging queries on representative series rather than stopping at HTTP 200.

## 23. Testing Alert Annotations and Labels as API Contracts

Firing alerts pass `alertname`, `severity`, `team`, `cluster`, `service`, and annotations into Alertmanager:

```yaml
labels:
  severity: page
  team: checkout
annotations:
  summary: "Checkout {{ $labels.instance }} down"
  runbook_url: "https://runbooks.example.invalid/checkout-down"
```

### Mandatory Checks on Alert Edits

1. Firing at exact expected `for` timestamp.
2. `exp_labels` asserts every **required routing label**.
3. `exp_annotations` stays populated without secrets or PII.
4. `runbook_url` stays valid and owned.
5. Matching Alertmanager receiver route tested in staging.
6. No accidental promotion of `severity=warning` to `page` fleet-wide.

**Asserting routing labels in `exp_labels`** breaks CI immediately whenever edits silently break Alertmanager routing despite valid YAML.

## 24. Why Unit Tests Cannot Prove Notification Delivery

`promtool test rules` simulates series and evaluations without running Alertmanager or sending webhooks/SMTP/PagerDuty payloads.

Real pipelines connect:

```text
Unit tests:
  Rule expression -> firing labels/annotations

Staging:
  Prometheus -> Alertmanager routing/inhibit/silence
  -> test notification receiver (authorized) -> ACK
```

Never test canaries against live on-call outside scheduled game days. Keep test routes strictly segregated to prevent CI re-runs from triggering page storms.

## 25. Exporting JUnit Reports and Structured Evidence

Current `promtool` supports JUnit XML reports:

```bash
mkdir -p reports

# On versions supporting --junit under "promtool test".
promtool test --junit=reports/rules-junit.xml \
  rules tests/availability.test.yml
```

Check flag placement via `promtool test --help` on your binary. Ensure container volume permissions allow writing to `reports/` and upload XML artifacts even when tests exit nonzero.

### Structured Evidence Archive

| Artifact | Purpose |
| --- | --- |
| `rules-junit.xml` | Test suite/case outcomes (passed/failed/skipped) |
| `promtool-check-rules.log` | Syntax/lint results and warnings |
| `promtool-version.txt` | Exact validator binary version |
| `test-input-hashes.sha256` | Checksums of validated fixtures and rule files |
| `pr-diff-summary.txt` | Scope of change impact |
| `ci-run-metadata.json` | Commit, CI run, and approval links |

**Never treat missing JUnit output as a pass.** Gates must verify zero exit codes, positive discovered test counts, and artifact existence—failing as `INCOMPLETE` if skipped.

## 26. Sample CI Workflow: GitHub Actions Rule Checks and Evidence Archival

Illustrative workflow matching the **layout in Section 7**. Production workflows must pin action commit SHAs and container image digests after security review; `v3.7.0` below is an **example version**, neither claiming latest nor pre-approved status.

```yaml
# .github/workflows/prometheus-validate.yml
name: Validate Prometheus rules
on:
  pull_request:
    paths:
      - "prometheus.yml"
      - "rules/**"
      - "tests/**"
      - ".github/workflows/prometheus-validate.yml"

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      PROM_IMAGE: "prom/prometheus:v3.7.0"
    steps:
      - uses: actions/checkout@v4

      - name: Record validator version
        run: |
          mkdir -p reports
          docker run --rm --entrypoint /bin/promtool \
            "$PROM_IMAGE" --version > reports/promtool-version.txt

      - name: Check Prometheus config syntax
        run: |
          set -euo pipefail
          docker run --rm \
            -v "$PWD:/src:ro" -w /src \
            --entrypoint /bin/promtool "$PROM_IMAGE" \
            check config --syntax-only prometheus.yml \
            > reports/check-config-syntax.log 2>&1

      - name: Check Prometheus rules
        run: |
          set -euo pipefail
          docker run --rm \
            -v "$PWD:/src:ro" -w /src \
            --entrypoint /bin/promtool "$PROM_IMAGE" \
            check rules --lint=duplicate-rules --lint-fatal \
            rules/availability.rules.yml \
            > reports/check-rules.log 2>&1

      - name: Test rule behavior
        run: |
          set -euo pipefail
          docker run --rm \
            -v "$PWD:/src:ro" \
            -v "$PWD/reports:/reports:rw" \
            -w /src --entrypoint /bin/promtool \
            "$PROM_IMAGE" \
            test --junit=/reports/rules-junit.xml \
            rules tests/availability.test.yml \
            > reports/test-rules.log 2>&1

      - name: Store review evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: prometheus-checks
          path: reports/
          if-no-files-found: error
          retention-days: 30
```

### Key Caveats

- Reference blueprint only; pin `PROM_IMAGE` to your **verified target server digest**.
- Production pipelines should pin `actions/checkout` and `upload-artifact` by **immutable commit SHA**, not mutable major tags.
- Mounting `/src:ro` keeps checks read-only, while `/reports:rw` captures logs/JUnit.
- Redirecting command outputs plus `if: always()` ensures logs upload even on failed steps.
- This single job validates syntax (`--syntax-only`) and one unit-test file—expand to cover referenced files, web configs, Alertmanager, Helm, and staging before using as a full release gate.
- Container entrypoint paths vary (`/bin/promtool` vs. `promtool`); verify your pinned image.

### Keep Production Secrets Out of Untrusted PR Workflows

Fork PRs and untrusted runs must execute in low-privilege sandboxes with zero production kubeconfigs, remote-write tokens, or signing keys. Jobs requiring staging credentials or provenance signing must run strictly **post-review on trusted branches** behind protected environments.

## 27. Fail-Fast, Fail-Safe, and Preserving Failure Evidence

Strong pipelines accomplish two goals simultaneously:

1. **Block deployment** whenever a validator exits nonzero.
2. **Preserve failure logs** so reviewers pinpoint whether input, version skew, runner setup, or infrastructure broke.

### Shell Pattern per Gate

```bash
mkdir -p reports
set +e
promtool check rules rules/availability.rules.yml \
  > reports/check-rules.log 2>&1
code=$?
set -e
printf '%s\n' "$code" > reports/check-rules.exitcode
exit "$code"
```

Always upload artifacts while recording unambiguous status:

- `FAIL`: validator ran and failed checks.
- `ERROR`: runner/toolchain/network broke before running validation.
- `NOT_RUN`: step skipped by path filters or upstream dependencies.
- `PASS`: validator ran cleanly over intended inputs with exit code 0.

Never record `PASS` for skipped steps—that creates **false-green** signals and invalidates audit logs.

## 28. Targeted Testing vs. Full-Suite Runs

| Change | Minimum Validation Scope | Reason |
| --- | --- | --- |
| Single alert rule | Rule file + tests + downstream route labels | Behavior and routing contract |
| Single recording rule | Rule + dependent alerts/dashboards | Downstream semantic safety |
| `scrape_configs` / relabeling | Full config + SD/target contracts + staging | May drop or expose extra targets |
| `external_labels` | All rules, remote write, HA, dashboards | Changes global series identity |
| Prometheus upgrade | **All configs/rules/tests** via version matrix | Parser, flags, native histograms |
| Operator / Helm chart upgrade | Render full manifests/CRs + behavioral tests | Generated resources change silently |
| Alertmanager routes/templates | Full config + routing checks + canary delivery | Misrouting risk |
| Remote write / OTLP | Sender config + staging receiver + capacity tests | Data fidelity and resource quotas |
| Grafana datasources / variables | Dashboard schema + staging API queries | Silent No Data or cross-tenant leaks |

**Include workflow definitions, validator scripts, and tool pins in CI `paths:` filters.** Editing test scripts without triggering CI lets weakened quality gates slip through unreviewed.

## 29. Testing Helm Charts: Validate Inputs and Rendered Output

Valid Helm templates can render unexpected ConfigMaps or Prometheus CRs.

```bash
# Illustrative commands against a pinned, checked-out chart version.
helm lint ./helm-chart -f helm/values.yaml
helm template prometheus-lab ./helm-chart \
  --namespace monitoring-lab \
  -f helm/values.yaml \
  > rendered-manifests.yaml
```

### Post-Render CI Checks

1. Parse every rendered YAML document.
2. Validate Kubernetes kinds and fields against target cluster OpenAPI schemas.
3. Inspect rendered `ConfigMap.data["prometheus.yml"]` or Prometheus CR `spec`.
4. Extract rendered configs and rule groups into an isolated staging directory and run matching `promtool` validators.
5. Diff selectors, ports, retention, rule paths, container args, RBAC, PVCs, and NetworkPolicies semantically.
6. Run golden manifest/snapshot checks where unintended resource mutations carry high risk.
7. Archive **redacted** rendered manifests—never dump raw Kubernetes Secrets onto public PRs.

**`helm lint` and `helm template` never talk to a Kubernetes API** and cannot catch CRD admission or reconciliation bugs. Validate CRDs server-side on a matching Operator staging cluster.

## 30. Operator: Raw `PrometheusRule` Differs from Native Rule YAML

Prometheus Operator defines CRs like:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-alerts
  namespace: monitoring
spec:
  groups:
    - name: checkout
      rules:
        - alert: CheckoutDown
          expr: up{job="checkout"} == 0
          for: 2m
          labels:
            severity: page
```

Because this is a Kubernetes CR rather than native rule YAML, `promtool check rules` rejects the wrapper directly. CI must:

1. Validate CR schema against matching Operator CRD definitions.
2. Extract `spec.groups` into a temporary file rooted at `groups: ...` inside a CI scratch directory and run `promtool check rules` / `test rules`.
3. Confirm `Prometheus.spec.ruleSelector` and `ruleNamespaceSelector` actually select the CR.
4. In staging, poll `/api/v1/rules` after Operator reconciliation to verify Prometheus loaded it live.

**This document does not ask you to create temporary files inside this content module**; treat this as standard CI design for configuration repositories.

## 31. Helm/Operator: Valid Selector Syntax May Still Match Nothing

A `ServiceMonitor` can pass Kubernetes admission cleanly yet be ignored by Prometheus if any link breaks:

```text
Prometheus.spec.serviceMonitorSelector
Prometheus.spec.serviceMonitorNamespaceSelector
ServiceMonitor.spec.selector
ServiceMonitor.spec.namespaceSelector
Service metadata labels
Service port name
Endpoint scheme/TLS/credentials
```

### Quality Gates for `ServiceMonitor` Changes

| Gate | Required Evidence |
| --- | --- |
| Valid CR schema | Admission / schema output |
| Prometheus picks monitor | Selector match + reconciliation check |
| Monitor picks Service | Matching labels, namespaces, port names |
| Target visible in Prometheus | `/api/v1/targets` / service discovery |
| Clean scraping | `up=1` and increasing sample counts |
| Metric family present | PromQL queries find expected series |
| Cardinality within budget | TSDB head series / delta checks |

“CR created successfully” alone **never qualifies as verification**.

## 32. Kubernetes Validation: Offline vs. Server-Side

```bash
# Client-side only: persists nothing.
kubectl apply --dry-run=client -f rendered-manifests.yaml

# Server-side: requires matching staging cluster and scoped RBAC.
kubectl apply --dry-run=server -f rendered-manifests.yaml
```

**Server dry-run does not simulate controller reconciliation, Pod scheduling, CSI provisioning, or live networking.** Since Prometheus Operator reconciles CRs asynchronously after admission, staging CI still must verify Pod args, loaded configs/rules, and discovered targets.

### Why Never Run Server Dry-Run Against Production?

It requires production API credentials, risks leaking rendered secrets/manifests into CI logs, and enforces different admission contexts. Test against version-matched staging clusters, keeping production verification strictly read-only under change controls.

## 33. Grafana Dashboards: Schema Passes Yet Panels Show No Data

Valid dashboard JSON alone fails to prove:

- The referenced datasource UID exists and grants access.
- `cluster`/`job`/`namespace` template variables match live labels.
- `$__rate_interval` aligns properly with real scrape intervals.
- PromQL queries return expected non-stale series.
- `No Data` stays visibly distinct rather than coerced to healthy green.
- Tenant/auth scoping never leaks cross-tenant series.

### Two-Step Dashboard Validation

1. **Static:** JSON schema, panel ID/UID uniqueness, secret scan, variable/datasource lint.
2. **Integration:** provision to staging Grafana, inspect datasource reachability, run expanded panel/variable queries via API, and capture optional staging screenshots.

Screenshots are strictly **supplementary**. Unstamped screenshots lacking datasource UIDs and UTC run timestamps can hide stale historical charts.

## 34. Testing Relabeling: Snapshot Targets Before and After

`promtool check config` verifies relabel syntax without predicting whether live Pods get accidentally dropped. In authorized environments, `promtool check service-discovery` executes SD + relabeling for a specific job:

```bash
# Where tool/version supports it, use staging credentials only.
promtool check service-discovery \
  --timeout=30s \
  prometheus.yml checkout
```

**Note:** this hits live SD APIs using network/credentials rather than staying offline—keep production credentials away from untrusted PRs. Where offline SD checks aren't available, run diffs of active/dropped targets from a read-only staging Prometheus API.

### Golden Target Inventory

```text
Expected:
  cluster=lab-a, job=checkout, target=checkout-1:9464
  cluster=lab-a, job=checkout, target=checkout-2:9464

Actual after proposed relabel:
  cluster=lab-a, job=checkout, target=checkout-1:9464

Result:
  FAIL: checkout-2 is missing
```

**Build golden inventories from an independent source of truth**, never snapshot broken output as the new baseline unreviewed.

## 35. Editing `external_labels` Shifts Remote Write and HA Semantics

Example:

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: "0"
```

Mutating `cluster` or `replica` ripples across Remote Write dedup, Alertmanager grouping, Federation, and global dashboards. CI must verify:

1. Diff pre/post-render external labels.
2. Confirm HA replicas retain **distinct replica labels** per contract.
3. Confirm global queries dedup cleanly without double counting.
4. Confirm Alertmanager routing/grouping labels stay intact.
5. Plan series identity transitions and dashboard selectors cleanly.

**Never use `sum(up)` across HA replicas as unique target inventory** without dedup. CI must test label identity contracts, not syntax alone.

## 36. Testing Capacity and Cardinality with Explicit Denominators

Adding a `user_id` label onto HTTP request counters can blow past memory limits even when every rule passes unit tests cleanly.

### Risk Calculation

```text
Baseline:
  20 services × 10 routes × 5 status codes = 1,000 series (assumed)

Adding dynamic user_id with 10,000 distinct values:
  1,000 × 10,000 = 10,000,000 theoretical combinations
```

Not all cross-products materialize simultaneously, so this serves as an **illustrative upper bound**. CI should:

- Lint instrumentation and OTel attribute-promotion configs for unbounded labels.
- Compare sample series counts across synthetic fixtures.
- Run bounded canary traffic measuring `prometheus_tsdb_head_series`, series creation rates, RAM, and samples/s.
- Fail PRs exceeding **pre-defined capacity budgets** rather than eyeballing numbers.
- Mandate performance reviews for new metric families, added histogram buckets, or wide recording outputs.

**CI cannot deduce production cardinality from YAML alone**; combine representative staging traffic with historical baselines.

## 37. Test Payloads May Contain Secrets — Never Expose Them in Artifacts

Configs and manifests frequently carry:

- Bearer tokens and Basic Auth passwords.
- TLS private keys and CA bundles.
- Remote Write URLs with query tokens.
- Kubernetes Secrets and sensitive annotations.
- Metric labels containing PII or Alertmanager webhook URLs.

### Safeguards

1. Keep PR fixtures **100% synthetic**—never copy production PII series.
2. Inject CI credentials from secret managers without logging values.
3. **Redact secrets** from rendered manifests ahead of artifact upload.
4. Never pass `curl -v` or echo `Authorization` headers into public logs.
5. Lock artifact access to scoped repos/teams with policy-aligned retention.
6. Replace secret blocks with `REDACTED` plus a non-reversible hash where provenance requires identity checks—never upload plaintext secrets to verify hashes.

**Reproducibility never requires leaking secrets.** Archive versions, secret reference names, and hashes while keeping secret values strictly inside vaults.

## 38. Policy-as-Code Gates for High-Risk Configuration Changes

Beyond technical linters, enforce governance triggers:

| Change | Mandatory Extra Gate |
| --- | --- |
| Enable `--web.enable-admin-api` | Security review + explicit production change ticket |
| Enable `--web.enable-remote-write-receiver` | Ingest auth, quotas, and cardinality assessment |
| Enable OTLP receiver | Network/auth audit + metric translation/cardinality tests |
| Set `honor_labels: true` | Source trust + label-collision review |
| Raise `sample_limit` / `body_size_limit` | Written capacity justification |
| Lower `retention.time` / `retention.size` | Data-retention / RPO sign-off |
| Edit TLS / auth / `NetworkPolicy` | Positive + negative connectivity tests |
| Delete alerts or recording rules | Owner sign-off + dependent dashboard audit |
| Edit Alertmanager receivers | Destination validation + notification canary |

Never auto-approve “small diffs” unconditionally—a single line can expose an admin endpoint or drop every target.

## 39. Risk Classification to Scope Required Testing

| Level | Examples | Minimum Checks | Approver |
| --- | --- | --- | --- |
| **Low** | Comments, descriptions with zero runtime change | Diff, lint, affected unit tests | Owner |
| **Medium** | New rule or target with clear owner | Full static + unit + targeted staging | Rule / platform owner |
| **High** | Shared job relabeling, SLO alerts, `external_labels` | Full gates + impact inventory + canary | Platform + service/SLO owners |
| **Critical** | Remote Write endpoints, retention, admin/TLS/auth, major upgrade | Full gates + DR/rollback/security review | Change authority per policy |

**Illustrative risk tiers only.** Tailor boundaries to your SLAs rather than counting lines modified—one deleted receiver or tweaked `namespaceSelector` can silence fleet-wide alerts in a single line.

## 40. Pull Request Template: Required Evidence Ahead of Review

```markdown
## Change summary
- Change ID:
- Business/operational reason:
- Owner and reviewer:
- Affected environments/clusters:
- Expected metrics/targets/rules/alerts changed:

## Risk and compatibility
- Prometheus version / promtool version:
- Operator/Helm/CRD version:
- Expected label/cardinality/retention impact:
- Dependencies (Grafana, Alertmanager, Remote Write):
- Security/secret handling:

## Evidence
- CI run and commit SHA:
- Check config/rules/test rules JUnit links:
- Rendered manifest diff:
- Staging target/rule/query verification:
- Negative scenarios tested:

## Deployment
- Canary blast radius and stop conditions:
- Success SLI thresholds and observation window:
- Rollback to reviewed revision:
- Post-deploy checks:
```

All linked evidence must match the **exact commit SHA being merged**. Pushes after approval must re-run CI and invalidate stale approvals per branch protection; never reuse green logs from an earlier commit.

## 41. Standardized Evidence Manifest: Verifying Input → Tool → Output

Example `evidence-manifest.json` generated programmatically by CI:

```json
{
  "schema_version": "1.0",
  "change_id": "CHG-EXAMPLE-101",
  "repository": "example/observability-config",
  "commit_sha": "<full-commit-sha>",
  "base_sha": "<full-base-sha>",
  "ci_run_id": "<immutable-ci-run-id>",
  "evaluated_at_utc": "2026-12-06T00:00:00Z",
  "toolchain": {
    "promtool_version": "<verified-version>",
    "prometheus_image_digest": "sha256:<verified-digest>",
    "alertmanager_version": "<verified-version>",
    "helm_version": "<verified-version>",
    "chart_version": "<verified-version>"
  },
  "inputs": [
    {
      "path": "rules/availability.rules.yml",
      "sha256": "<verified-hash>"
    },
    {
      "path": "tests/availability.test.yml",
      "sha256": "<verified-hash>"
    }
  ],
  "checks": [
    {
      "id": "promtool-test-rules",
      "status": "PASS",
      "exit_code": 0,
      "log": "reports/test-rules.log",
      "junit": "reports/rules-junit.xml"
    }
  ],
  "environment": "ci-sandbox",
  "approval_ref": "<protected-approval-record>",
  "notes": "Illustrative data; replace all placeholders in real CI."
}
```

**Never trust manually typed “verified” statements.** Have the CI runner emit the manifest directly from Git state, image digests, exit codes, and real hashes. Track artifacts by content hash, never filenames alone.

## 42. Artifact Hashing and Reproducibility Principles

On a Linux CI runner:

```bash
mkdir -p reports

# Input hashes covering exact validated files.
sha256sum prometheus.yml \
  rules/availability.rules.yml \
  tests/availability.test.yml \
  > reports/inputs.sha256

# Output hashes computed post-redaction.
sha256sum reports/check-rules.log \
  reports/test-rules.log \
  reports/rules-junit.xml \
  > reports/outputs.sha256
```

### Verification

```bash
sha256sum -c reports/inputs.sha256
sha256sum -c reports/outputs.sha256
```

**Precondition:** files actually exist. If a failing test skipped writing `rules-junit.xml`, record it as missing (`ERROR`) rather than generating dummy empty files to satisfy hashing. Where threat models require tamper-evident provenance, store manifests/hashes in **immutable artifact stores or sign attestations**—co-located `.sha256` files alongside outputs can both be altered by anyone with write access.

### Reproducibility Proof

From commit SHA + pinned image digests + exact commands + synthetic fixtures, an independent reviewer can replay offline checks and obtain identical passes. Live staging metrics/timings must also record **environment snapshots and observation windows** instead of expecting bit-identical time-series timestamps.

## 43. Artifact Retention, Access Control, and Data Classification

| Artifact | Sensitivity | Example Retention | Access Scope |
| --- | --- | --- | --- |
| Synthetic unit-test JUnit | Low | 90 days | Developers / reviewers |
| Promtool logs | Medium if paths/labels exposed | 30–90 days | Repo team |
| Redacted rendered manifests | May reveal topology | Per change policy | SRE / Change approvers |
| Staging target/scrape snapshots | May expose internal IPs/names | Per audit policy | Platform team |
| Runtime query samples | May carry tenant labels / PII | Minimize strictly | Authorized owners |
| Credentials / private keys | **Never store in CI artifacts** | N/A | Secret manager |
| Approved change record | Audit evidence | Per legal/compliance policy | Change / audit roles |

**Retention windows are illustrative.** Follow corporate legal, compliance, and security policies, and never upload tokens or raw Kubernetes Secrets to public PRs.

## 44. Approval Integrity: Preventing TOCTOU Drift

**Time-of-check vs. time-of-use (TOCTOU):** testing commit A and subsequently deploying commit B or an updated chart/image invalidates A's evidence.

### Control Points

1. Bind PR approvals strictly to exact **head commit SHA**.
2. Execute CI on that immutable source SHA rather than mutable `main`.
3. Pin Helm chart dependencies; deploy images by digest, not floating tags.
4. Hash rendered manifests before approval.
5. Deployment controllers pull exact approved digests/revisions.
6. Post-deploy checks log observed runtime revision/digest for reconciliation.
7. Any hash/version drift blocks promotion until a new change record passes checks.

### Drift Example

```text
10:00  CI tests commit A → PASS
10:05  Chart dependency updates upstream in registry
10:10  Release pipeline deploys "latest chart"

Conclusion: 10:00 CI PASS DOES NOT prove the 10:10 runtime manifest.
```

Pin every transitive dependency and deploy only the **exact tested artifact**—or trigger full re-rendering and re-testing whenever dependencies change.

## 45. When Environment Drift Invalidates Staging Evidence

Staging vs. production divergences include:

- Prometheus 2.x vs. 3.x or mismatched feature flags.
- Divergent Operator CRD or Helm chart versions.
- Differing Kubernetes APIs, CNIs, CSI storage classes, and RBAC.
- Differing target labels and namespaces.
- Differing scrape intervals, retentions, relabel rules, and remote endpoints.
- Differing HA topology, egress proxies, auth, and quotas.

**Staging PASS proves behavior only against the staging baseline**, not automatically across every production quirk. Pair evidence with an **environment compatibility matrix** and risk review wherever modified components differ across environments.

## 46. Staging Smoke Test Checklist (Read-Only by Default)

Post-deploy in **authorized staging**:

```bash
# Readiness check against lab/staging endpoint.
curl -fsS http://127.0.0.1:9090/-/ready

# Instant query 1: verify Query API responds.
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=vector(1)'

# Instant query 2: check known target/job.
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="checkout"}'
```

### Evidence to Capture

1. HTTP status and JSON `status`/`error`/`warnings`.
2. Discovered, active, and dropped counts from `/api/v1/targets`.
3. Loaded groups, `lastEvaluation`, and health from `/api/v1/rules`.
4. Config reload status and loaded revision/digest.
5. Real canary metric samples and labels.
6. Alertmanager readiness/config and synthetic route test if alerting changed.
7. TSDB head series, append rate, and WAL/PVC headroom.
8. Live Grafana panel data freshness with zero unexpected No Data.

**HTTP 200 never guarantees `status=success` returned data.** Queries returning `result: []` are syntactically valid yet missing expected series—assert exact expected identities, values, and freshness.

## 47. Capturing API Responses Without Leaking Secrets

```bash
# Staging check example; never pass -v or dump auth headers.
curl -fsSG "http://127.0.0.1:9090/api/v1/query" \
  --data-urlencode 'query=up{job="checkout"}' \
  > reports/staging-up-response.json

# Example jq gate where available:
jq -e '
  .status == "success"
  and (.data.resultType == "vector")
  and (.data.result | length) > 0
' reports/staging-up-response.json
```

### Cautions

- **Redact sensitive labels or target URLs** prior to uploading responses.
- Assert **expected replica counts**, not merely `length > 0` when multiple targets matter.
- Check sample timestamps for freshness so stale lookback values don't spoof PASS.
- Avoid dumping raw `/api/v1/status/config` publicly since it leaks target endpoints and topology.
- Keep bearer tokens out of query URLs and shell traces; rely on secret-backed curl configs or HTTP clients.

## 48. Verifying Exact Target Inventory in Staging

Strong smoke checks reconcile discovered counts and identities against desired state:

```text
Expected post-change:
  checkout pods: 6
  node exporters: 4
  new payments probe: 1

Actual active targets:
  checkout pods: 6
  node exporters: 4
  new payments probe: 1

Scraping:
  up=1 for all critical targets (post warm-up)
```

**Numbers are illustrative.** Pull expected inventory from deployment APIs or an independent source of truth rather than copying from possibly truncated scrape results.

### Negative Check

Test a deliberately mismatched port name or namespace label on a lab `ServiceMonitor` to verify detection of dropped targets—a **safe staging negative test**, never breaking production workloads.

## 49. Canary Rollouts with Pre-Defined Stop Conditions

Configurations passing every offline test can still break on live traffic. Canary changes on:

- An isolated Prometheus replica with **separate storage/labels**, or an appropriately scoped test instance.
- A single namespace/cluster supporting independent rollback.
- A scoped recording/alerting group feeding a test notification route.

### Example Stop Conditions

| Trigger | Why Halt Rollout? |
| --- | --- |
| Critical target inventory drops outside maintenance | SD / relabeling regression |
| `up=0` spikes correlated with change | Scrape connectivity / auth regression |
| Active series climb past budget | Unbounded cardinality / OOM risk |
| Rule evaluation failures or missed iterations climb | Broken / overly expensive PromQL |
| Remote queue lag exceeds SLO | Receiver outage / backpressure |
| Canary synthetic alert route misses ACK | Broken notification pipeline |
| Query p95 or 5xx exceeds guardrail | Query performance regression |

**Lock thresholds and observation windows before deploying.** Never adjust thresholds upward after seeing a spike just to declare PASS.

## 50. Post-Deploy Verification Is a Mandatory Separate Gate

After an approved production rollout completes, verify:

1. Runtime version and loaded config hash match the approved artifacts.
2. `prometheus_config_last_reload_successful` (or restart/reconcile indicators) succeeded.
3. Active/discovered targets match expected fleet inventory.
4. `up` and target metric families show fresh timestamps.
5. Rule group failures, last durations, and evaluation intervals look healthy.
6. Alertmanager routing works cleanly if alert labels changed.
7. Query error rates, p95 latencies, and Grafana panels display expected live samples.
8. TSDB head series, creation rates, RAM, and PVC usage stay inside budget.
9. Remote Write / OTLP queues and receiver queryability stay healthy where used.
10. Record timestamps and per-check PASS/FAIL into the change ticket.

**Never close a change just because Helm/ArgoCD reported deployment complete.** Running Pods and `/-/ready` 200 never guarantee intact metrics or alert delivery.

## 51. Rollback Must Be Tested Ahead of Deployment

A change supports clean rollback only when:

- **Pre-change pinned revisions and artifacts** sit safely archived.
- Rollback executes through GitOps/Helm/Operator **sources of truth**, never live-patching generated StatefulSets.
- Rollback triggers tie to concrete SLOs, critical target counts, alerts, and freshness checks.
- Decision authority and execution owners are clearly assigned.
- Procedures exist for **data or schema edits that cannot revert via image/tag rollbacks alone**.
- Staging validated rollback cleanly for all high/critical risk edits.

### Rollback Reality Table

| Change | Fast Config Rollback? | Caveat |
| --- | --- | --- |
| Scrape / relabel YAML | Usually reversible to old config | Gaps missed during outage never auto-backfill |
| Recording rule name | Usually reversible if compatible | Old/new series coexist across retention |
| Alertmanager route | Restore old config cleanly | Already-sent notices and active silences carry state |
| External labels | Revert labels cleanly | Series identities and remote dedup split across the window |
| Prometheus major upgrade | **Do not assume** image downgrade alone works | Check TSDB/WAL format compatibility and backups |
| Lowering retention | Deleted blocks never return on config revert | Requires backups or long-term backends |
| PVC / storage migration | Not reversible by default | Snapshot, consistency, and failure-domain planning needed |
| TLS / secret rotation | May require coordinated client updates | Never re-deploy compromised old secrets |

**Configuration rollback is not data rollback.** Change records must specify RPO/RTO expectations and document any unrecoverable intervals.

## 52. Proving Rollback in Staging

For high-risk changes, run an end-to-end staging drill:

1. Deploy pinned baseline revision A to staging.
2. Snapshot target inventory, rule outputs, query freshness, and labels.
3. Deploy proposed revision B.
4. Verify intended new behavior.
5. Induce a controlled fault **solely in staging** (e.g., bad relabel regex dropping a mock target).
6. Roll back to pinned artifact A.
7. Confirm target, rule, and query contracts return cleanly to baseline.
8. Record transition duration, data gap width, and Alertmanager/remote impacts.
9. Archive before/after hashes, logs, and reviewer sign-off.

### Sufficient Rollback Evidence

```text
Baseline version: A@sha256:...
Canary version:   B@sha256:...
Rollback version: A@sha256:...

PASS:
  - critical target count restored
  - up and recording output available
  - alert route receiver healthy
  - no unexpected config/label drift

NOTE:
  - 3-minute sample gap cannot be reconstructed from rollback alone
```

Never submit a screenshot saying “Pod Running” post-rollback; prove **data contracts**, rule evaluations, and alert routes actually recovered.

## 53. Linking CI Evidence to GitOps and Live Runtime

Audit chain:

```mermaid
flowchart LR
    G["Git commit SHA"] --> C["CI run + gates"]
    C --> A["Artifact hashes + reports"]
    A --> P["Approval record"]
    P --> D["Deployment revision"]
    D --> V["Observed runtime digest"]
    V --> S["Post-deploy SLO proof"]
```

### Eliminating Three Audit Gaps

1. **Untracked manual hotfixes:** runtime config changed outside Git. Reconcile back into source-of-truth with full review records.
2. **Unpinned chart dependencies:** CI renders differ from live clusters. Pin exact chart/dependency versions and digests.
3. **Overwritten `latest` paths:** uploading artifacts to `reports/latest/` erases history. Key every artifact archive by run ID + commit SHA + immutable links.

A release is verified strictly when **observed live revision equals the approved CI artifact** and post-deploy SLIs pass over the observation window.

## 54. Runbook A — `promtool check config` Fails in CI

**Symptom:** CI reports YAML parse errors, unknown fields, or unreadable `rule_files`.

### Steps

1. Record validator command, exact version, exit code, and input SHA.
2. On YAML parse errors: check indentation, quoting, and duplicate keys.
3. On unknown fields: compare Prometheus **target version** vs. config schema (e.g., 3.x fields run on a 2.x binary).
4. On file-not-found: verify `rule_files`, relative paths, mount paths, and CI working directory.
5. If PR runners lack TLS/auth mounts: run `--syntax-only` on unprivileged PR checks while keeping full checks mandatory in protected pre-deploy stages.
6. Never drop `--lint` checks or delete rule references just to turn CI green.
7. Fix source files, re-run against the updated SHA, and archive new logs.

**Hold deployment** until runtime-accurate config passes full validation with a version-matched binary.

## 55. Runbook B — `promtool test rules` Fails After `check rules` Passes

**Symptom:** PromQL syntax passes, yet expected alerts or sample assertions miss.

### Steps

1. Diff expected vs. actual output; verify test name, `eval_time`, and `interval`.
2. Confirm rule group `interval` / `evaluation_interval` aligns with fixtures.
3. Trace `for`: check when pending starts, when firing occurs, and whether false ticks reset it.
4. Inspect labels and annotations (`job`, `instance`, `severity`, `team`).
5. Inspect `input_series` `values`, `_` (missing), `stale`, and Counter resets.
6. Ensure `rate/increase` cases carry sufficient samples and valid Counter behavior.
7. For experimental functions behind feature flags, verify flags on **both validator and live servers**.
8. Never adjust expected assertions blindly to match broken actual outputs without checking the **business contract**.

**A failing test proves CI is catching bugs.** Update expectations only when intended behavior legitimately changes with owner approval.

## 56. Runbook C — Helm Renders Cleanly Yet Operator Ignores Rules

**Symptom:** `PrometheusRule` CR deploys cleanly, yet `/api/v1/rules` omits the group.

### Checks

1. Inspect `Prometheus.spec.ruleSelector` and `ruleNamespaceSelector`.
2. Check whether the CR's `metadata.labels` and namespace match those selectors.
3. Check Operator logs for reconciliation errors.
4. Inspect generated rulefiles for invalid expressions or group collisions.
5. Verify Prometheus loaded config and reload status post-reconcile.
6. Confirm multiple Prometheus CRs aren't splitting rules unexpectedly.
7. Confirm CI validated CR selectors alongside native extracted rule YAML.

### Fix

Fix the source-of-truth CR labels/selectors and add a staging gate asserting **the group appears in `/api/v1/rules`**, beyond `kubectl apply --dry-run=server`.

## 57. Runbook D — Target Disappears After Approved Relabeling Change

**Symptom:** Prometheus stays Ready, `promtool check config` passes, Grafana `up` ratios stay green, yet a service loses all metrics.

### Investigation

1. Diff expected fleet inventory against active/discovered targets.
2. Inspect Dropped Targets and pre-relabel labels via UI/API.
3. Inspect `action: keep/drop`, regexes, `source_labels`, and target label names.
4. Check `ServiceMonitor`/`PodMonitor` selectors and Service port names.
5. Check Kubernetes API RBAC / network SD if drops happen broadly.
6. Query expected business metric families and timestamps, not `up==0` alone.
7. If critical coverage drops, halt rollout and trigger defined rollback.
8. Add regression fixtures / golden target snapshots to block recurrence.

**Trap:** never compute `% up` solely over remaining active targets and report 100%; always pull expected denominators from an independent inventory.

## 58. Runbook E — Pipeline Green Yet Alerts Page the Wrong Team

**Symptom:** Rules fire accurately, yet Alertmanager routes notifications to the wrong team or suppresses them via unexpected silences/inhibitions.

### Checks

1. Verify unit-test `exp_labels` assert `team`, `severity`, and `cluster`.
2. Verify templated annotations resolve updated labels properly.
3. Check `amtool check-config` output for matcher / UTF-8 warnings.
4. Audit routing matcher trees, `continue`, grouping, and inhibition rules.
5. Test sending a synthetic canary alert to the staging receiver.
6. Confirm Alertmanager HA replicas share identical configs and healthy gossip state.
7. Check whether changed `external_labels` broke route matchers.
8. Update automated tests and evidence records—never tweak live routes ad-hoc without audit trails.

**Static CI validates parsers cleanly; delivery canaries verify actual team routing.**

## 59. Runbook F — Missing CI Artifacts or JUnit Reports

**Symptom:** CI shows green “success,” yet reviewers find no `rules-junit.xml`, check logs, or manifest hashes.

### Checks

1. Did path filters skip the test step silently?
2. Did `promtool test --junit` place flags in the right positional order for your version?
3. Was the mounted reports directory writable inside Docker?
4. Does artifact upload run with `if: always()`?
5. Did retention expire or permissions block artifact downloads?
6. Did the runner exit 0 cleanly despite discovering zero test cases?
7. Did metadata record commit SHA and image digests accurately?
8. Did parallel jobs overwrite a shared mutable `latest` artifact key?

### Policy

When required JUnit/evidence artifacts vanish, **never accept a green build badge**. Mark `EVIDENCE_INCOMPLETE` and re-run from the exact commit SHA with pinned dependencies.

## 60. Runbook G — Active Series Spike and Query Slowdown Post-Deploy

**Symptom:** YAML/rule tests pass, yet canary rollout multiplies `prometheus_tsdb_head_series` severalfold.

### Checks

1. Compare `prometheus_tsdb_head_series` and series-creation rates before vs. after.
2. Inspect recent relabeling, `external_labels`, app instrumentation, and OTLP resource attributes.
3. Query TSDB cardinality status against **authorized staging or production APIs**.
4. Compare samples/s, RAM/CPU, WAL/disk, and query latency.
5. Audit recording-rule output cardinality if thresholds/groupings shifted.
6. Check ingestion quotas, remote-write backlogs, and memory limits.
7. Compare against pre-change **cardinality budgets**.
8. On stop-condition breach, roll back immediately and optimize metric/label design before retrying.

**Never expand RAM/PVCs as your reflex fix** when dynamic labels like `request_id` caused the explosion—that only buys minutes before another crash.

## 61. Runbook H — Validator Version Mismatch Breaks Reproducibility

**Symptom:** Tests pass locally, CI fails on unknown fields or experimental functions, and staging behaves differently still.

### Diagnosis

1. Print `promtool --version` across local, CI, and staging.
2. Compare container image digests rather than tag names alone.
3. Compare Helm chart, Operator CRD, and Alertmanager versions.
4. Compare enabled feature flags (experimental PromQL, native histograms, OTLP).
5. Compare parser strictness (unknown fields, UTF-8 names, matcher parsers).
6. Check relative rule/test paths and working directories.
7. Check `evaluation_interval`, `start_timestamp`, timezones, and environment variables.
8. Re-run using the **exact immutable CI toolchain** and open compatibility issues where tool versions diverge.

### What Not to Do

Never bump CI arbitrarily to a newer `promtool` version just to pass checks while production stays on an older server. Upgrading tools requires its own **change request** auditing full compatibility.

## 62. Lab A — Establishing a Baseline CI Flow for Rules and Configs

**Objective:** produce three reproducible pieces of evidence: config parse check, rule file check, and unit tests.

### Inputs (Inside an Isolated Learner Sandbox)

```text
prometheus.yml
rules/availability.rules.yml
tests/availability.test.yml
```

Use the rule and test fixtures from Sections 14–15, ensuring `prometheus.yml` references the rule file in `rule_files`.

### Commands

```bash
promtool --version
promtool check config prometheus.yml
promtool check rules rules/availability.rules.yml
promtool test rules tests/availability.test.yml
```

### Acceptance Criteria

- Exact binary version recorded.
- All three validations exit 0.
- Test assertions at minutes 3, 4, and 5 verify pending/firing/recovery cleanly.
- Synthetic fixture inputs hashed cleanly.
- Re-running CI on the same commit/version yields identical outcomes.

**Do not execute this lab inside this documentation module repo**; create a dedicated learner test repository.

## 63. Lab B — Mutation Test: Tweaking `for` to Prove CI Catches Regressions

**Objective:** verify CI detects behavioral regressions rather than passively printing green logs.

### Baseline

```yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 2m
```

### Sandbox-Only Mutation

```yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 1m
```

Given `up=0` starting at 2m:

| Eval Time | Baseline `for: 2m` | Mutation `for: 1m` |
| --- | --- | --- |
| 2m | Pending | Pending |
| 3m | Pending | **Firing** |
| 4m | Firing | Firing |

The `exp_alerts: []` assertion at 3m must **fail** when the mutation triggers early firing. Revert to baseline and verify tests pass cleanly again.

### Key Takeaway

A suite asserting firing at 4m **without a non-firing check at 3m** fails to catch this mutation. Quality gates need both **positive and negative boundary assertions** around `for`.

## 64. Lab C — Verifying Zero vs. Missing vs. Stale

Suppose a health rule queries `up`.

### Input Series

```yaml
input_series:
  - series: 'up{job="checkout",instance="checkout-a"}'
    values: '1 0 0 1 _ stale'
```

States:

- `1`: target scraped cleanly.
- `0`: target exists, scrape failed.
- `_`: missing sample at that slot.
- `stale`: explicit staleness marker, never equivalent to numeric 0.

### Exercise

Design two distinct alerts:

1. Target down when `up == 0` holds across `for`.
2. Target missing when `monitoring_expected_target unless on(...) up` returns dropped targets.

### Solution

`up == 0` **cannot** catch series vanishing from instant vectors. Missing-target alerts need an **independently tracked inventory**, asserting absence alerts on empty sources rather than coercing missing values to zero.

### Acceptance Criteria

CI ensures missing telemetry **never reads as healthy**, while avoiding noisy paging on sub-threshold transient gaps.

## 65. Lab D — Validating Helm Rendering and Operator CRD Compatibility

**Objective:** ensure chart upgrades emit only expected scrape jobs/rules without exposing unwanted ports.

### Step 1 — Render (Sandbox/Staging Chart)

```bash
helm lint ./helm-chart -f helm/values.yaml
helm template prometheus-lab ./helm-chart \
  -n monitoring-lab \
  -f helm/values.yaml \
  > rendered-manifests.yaml
```

### Step 2 — Diff & Review

Compare before vs. after across:

- `Prometheus.spec.replicas`, `externalLabels`, and `retention`.
- `ServiceMonitor`/`PodMonitor` namespace and label selectors.
- `PrometheusRule.spec.groups`, label/annotation ownership.
- Container `args`, volume mounts, PVCs, and `SecurityContext`.
- `NetworkPolicy` allowed paths, public Services, and Ingress ports.

### Step 3 — Server Validation

Against a staging cluster with matching CRDs:

```bash
kubectl apply --dry-run=server -f rendered-manifests.yaml
```

### Acceptance Criteria

If a chart upgrade alters `ServiceMonitor` `metadata.labels` so Prometheus stops selecting it, CI/staging must catch the mismatch—**`helm lint` passing alone is insufficient**.

## 66. Lab E — Tracing Alert Routing from Unit Labels to Test Receivers

**Objective:** prove `severity` or `team` edits never silently misroute pages.

### Inputs

```text
Rule:
  alertname=CheckoutTargetDown
  severity=page
  team=checkout

Alertmanager route:
  team=checkout, severity=page
  receiver=checkout-test-webhook (staging)
```

### Verification

1. `promtool test rules` asserts exact `exp_labels` and `exp_annotations`.
2. `amtool check-config` validates routing syntax and UTF-8 warnings.
3. Evaluate the routing tree against contract fixtures.
4. In authorized staging, trigger a synthetic canary alert toward the **test receiver**, never live on-call.
5. Capture receiver ACKs, latency, and any silence/suppression results.

### Mutation

Renaming `team=checkout` to `team=platform` must fail unit tests on `exp_labels`; even if unit tests are updated intentionally, staging routing must still verify delivery to the newly intended receiver.

## 67. Lab F — Evidence Manifests and Artifact Integrity

**Objective:** prove CI PASS applies to an exact commit SHA with un-tampered outputs.

### Steps

1. Record `git rev-parse HEAD` in build metadata (lab repo only).
2. Record `promtool --version` and container image digest.
3. Hash validated rule and test input files.
4. Run validators and unit tests; capture JUnit/logs.
5. Hash generated artifacts **post-redaction**.
6. Emit `evidence-manifest.json` linking run ID, exit codes, and UTC timestamp.
7. Upload archives scoped by run ID / commit SHA.
8. Reviewer downloads artifacts, verifies SHA-256 hashes, and reconciles against the commit.

### Negative Check

On an **isolated local copy**, alter one byte of an output artifact and confirm `sha256sum -c` flags the mismatch. Never tamper with live audit artifacts used for real approvals.

### Key Principle

Storing `.sha256` files alongside editable artifacts allows anyone with write rights to rewrite both. Security-critical releases need **immutable stores, cryptographic signatures, or attestations** backed by access audits.

## 68. Lab G — Canary Stop Conditions and Post-Deploy Evidence

**Objective:** verify adding a new scrape job neither drops existing coverage nor breaches TSDB budgets.

### Hypothetical Scenario

```text
Baseline:
  checkout expected targets = 6
  checkout actual targets = 6
  active series = 400,000
  rule failures/15m = 0

Proposed:
  add one approved exporter job = +1 target
  expected active series growth <= 5,000
```

### Canary Assertions

1. Expected targets post-deploy = 7; actual discovered = 7.
2. All 7 critical targets show `up=1` post warm-up.
3. `prometheus_tsdb_head_series` climbs by ≤ **5,000 beyond baseline noise**.
4. Zero abnormal jumps in rule evaluation failures or remote queue lag.
5. Panels for the new metric family display fresh samples and accurate labels.
6. Zero unintended Services/Ingresses exposed externally.

If active series jump by 100,000, **halt rollout immediately** and audit label cardinality—never raise the `5,000` budget to `100,000` post-hoc!

## 69. Lab H — Simulating Rollback and Closing the Change Record

**Strictly for staging/sandbox environments.**

### Preparation

Pin two revisions: A (baseline) and B (proposed change). Snapshot A's target inventory, rule outputs, canary series, and deployment digest.

### Execution

1. Deploy A; verify probes/queries/alerts and log timestamps.
2. Deploy B; verify expected edits.
3. Induce an authorized lab fault (e.g., relabel regex dropping a mock target).
4. Trigger rollback back to A.
5. Verify observed runtime digest and target inventory.
6. Log detection lag, rollback decision time, execution time, and recovery timeline.
7. Archive before/after evidence, PR links, and reviewer approvals.

### Expected Outcome

Rollback passes once **runtime contracts** return to baseline—explicitly noting any sample gap that occurred during failed scrapes. Never claim “everything reverted cleanly” solely because a ConfigMap or Helm release number rolled back to A.

## 70. Self-Assessment Exercises (30 Questions with Answers)

### Exercise 1 — Does Passing YAML Parsing Prove Relabeling Is Right?

**Answer:** No. Parsers cannot verify intended target inventories. Validate SD/relabeling outputs and active vs. expected targets in staging.

### Exercise 2 — How Does `promtool check rules` Differ from `promtool test rules`?

**Answer:** `check rules` validates rule file/PromQL syntax and optional lints; `test rules` replays synthetic time series against rules to verify expected alerts and sample outputs.

### Exercise 3 — Why Avoid Running One `promtool latest` Binary Across Every Fleet?

**Answer:** Parsers, feature flags, and schemas change across Prometheus versions. Passing on a newer `promtool` never proves an older production server accepts the config.

### Exercise 4 — Can Config Passing `promtool check config --syntax-only` Deploy Straight Away?

**Answer:** No. Syntax-only skips file references and referenced rule content; run full validation and staging checks before deploying.

### Exercise 5 — Which Command Executes `tests/availability.test.yml`?

**Answer:** `promtool test rules tests/availability.test.yml`, never `promtool check rules tests/availability.test.yml`.

### Exercise 6 — `for: 2m`, Matches Starting at 2m (1m Eval). Firing at 3m?

**Answer:** No—at 3m only 1 minute has elapsed. Continuous matching at 4m satisfies 2m and triggers firing.

### Exercise 7 — Alert Recovers at 5m; What to Assert?

**Answer:** Assert `exp_alerts: []` at `eval_time: 5m`; broken state resets fail this assertion immediately.

### Exercise 8 — Does `exp_alerts: []` Test Pending or Inactive?

**Answer:** It asserts only **zero firing alerts** in that evaluation output—without separating pending from inactive.

### Exercise 9 — How Many Samples Does `1+0x3` Create?

**Answer:** Four samples: `1 1 1 1`.

### Exercise 10 — Are `_`, `stale`, and `0` Equivalent?

**Answer:** No. They denote a missing sample slot, an explicit staleness marker, and a valid numeric zero respectively.

### Exercise 11 — Where Does `time()` Start by Default in Unit Tests?

**Answer:** Unix epoch 0, with `eval_time` as offset. Set `start_timestamp` explicitly for deterministic calendar/UTC testing.

### Exercise 12 — How Does `promql_expr_test` Guard Recording Rules?

**Answer:** Queries the raw expression or recording metric name and asserts exact expected labels and values at an `eval_time` across normal, zero, reset, and missing inputs.

### Exercise 13 — Does `absent(up{job="checkout"})` Catch `checkout-2` Vanishing While `checkout-1` Lives?

**Answer:** No. Use an independent expected inventory diff or target-specific checks per known instance.

### Exercise 14 — Does `ALERTS` Firing in Unit Tests Prove Slack Delivery?

**Answer:** No. Alertmanager routing/inhibition tests plus a staging synthetic receiver ACK are required.

### Exercise 15 — Does `amtool check-config` Prove Real Paging Works?

**Answer:** No. It validates config/matcher syntax (including strict UTF-8 warnings), never live end-to-end delivery.

### Exercise 16 — `helm lint` Passes Yet Targets Disappear; Why?

**Answer:** Generated `ServiceMonitor` selectors, namespaces, Service port names, TLS/RBAC, or relabel rules didn't align—inspect rendered manifests and staging Targets.

### Exercise 17 — Can Kubernetes `PrometheusRule` CRs Pass Directly into `promtool check rules`?

**Answer:** No. CRs wrap rules under `apiVersion/kind/metadata/spec.groups`, whereas native Prometheus expects top-level `groups:`. Extract `spec.groups` and check CRD schemas separately.

### Exercise 18 — Does `kubectl apply --dry-run=server` Guarantee Operator Loaded the Rules?

**Answer:** No. It validates admission only, without waiting for reconciliation or querying `/api/v1/rules`.

### Exercise 19 — Adding a Dynamic `request_id` Label: Are Syntax/Rule Tests Enough?

**Answer:** No. You need cardinality/performance gates on representative workloads and label-contract reviews.

### Exercise 20 — Does `up=1` Prove Business SLI Metrics Exist?

**Answer:** No. Targets returning HTTP 200 can omit renamed or dropped metrics—query target business series explicitly.

### Exercise 21 — Why Not Archive Only Green CI Screenshots?

**Answer:** Screenshots lack verified input SHAs, validator versions, exact commands, test coverage, rendered artifacts, and runtime revision linkage.

### Exercise 22 — Which Fields Belong in an Evidence Manifest?

**Answer:** Commit/base SHAs, CI run ID, UTC timestamp, tool versions/digests, input hashes, check statuses/exit codes/logs, scope, and approval references.

### Exercise 23 — Does a Co-Located SHA256 File Prevent All Tampering?

**Answer:** No. Anyone with write access to that storage path can edit both the artifact and checksum—security-critical workflows need immutable storage, signatures, or attestations.

### Exercise 24 — Should Path-Skipped Jobs Report `PASS`?

**Answer:** No. Report `NOT_RUN` or `SKIPPED`; unexecuted required tests never count as passed.

### Exercise 25 — Commit A Passed CI; Deploy Commit B?

**Answer:** Never approve B using A's evidence. Re-run CI on B or deploy strictly the tested artifact from A.

### Exercise 26 — Why Keep Secrets Out of Reproducibility Archives?

**Answer:** Logging secrets creates breach risk; archive secret names/references and cryptographic hashes while keeping actual values in vaults.

### Exercise 27 — Remote Write Sender Succeeds; How to Prove Backend Health?

**Answer:** Query synthetic canary series from the **remote receiver** to measure query visibility lag, queue depth, and labels rather than trusting sender counters alone.

### Exercise 28 — Does Config Rollback Recover Samples Lost During Failed Scrapes?

**Answer:** No. Reverting configs never backfills missed scrape slots; log the data gap/RPO explicitly and rely on separate backup/backfill processes if any exist.

### Exercise 29 — PR Edits `external_labels` Without Changing Rules; Shrink Test Scope?

**Answer:** Never shrink blindly. Global label changes affect HA dedup, Remote Write, Alertmanager routing, Federation, and dashboards—run broad integration tests.

### Exercise 30 — When Is a Change Ready to Close?

**Answer:** All applicable gates passed on the **exact SHA/artifact**, valid approvals exist, canary/post-deploy SLIs held cleanly, live runtime revisions match, data/alerts verified, and immutable reviewable evidence is archived with zero open blockers.

## 71. CI Acceptance and Change Evidence Checklist

### Scoping the Change

1. PR references a change ID, issue, owner, and operational goal?
2. All affected Prometheus, Alertmanager, Grafana, and Operator components identified?
3. Impacted clusters, namespaces, and tenants listed?
4. Risk tier (`low`/`medium`/`high`/`critical`) classified per policy?
5. Baseline revision recorded with verified rollback target?
6. Contracts defined for target counts, recording metrics, alert routes, and labels?
7. Cardinality, performance, and freshness thresholds locked **before rollout**?
8. Impacts to `scrape_interval`, `evaluation_interval`, or retention documented?
9. Rendered diffs inspected beyond source files (Helm/Operator outputs)?
10. Dependent alert, SLI, and dashboard owners reviewed the change?

### Pinning Toolchains and Compatibility

11. `promtool --version` archived in build artifacts?
12. `promtool` binary aligned cleanly with target Prometheus server version?
13. Multi-cluster fleets tested via explicit compatibility matrix?
14. Prometheus/Alertmanager images and Helm dependencies pinned by tag/digest?
15. No floating `latest` tags slipped in between CI and deployment?
16. Version-specific feature flags (experimental PromQL, OTLP, native histograms) verified?
17. Prometheus Operator CRDs and server versions verified compatible?
18. CI actions pinned and audited for supply-chain provenance?
19. Untrusted PR runners isolated cleanly from privileged network/credentials?
20. Offline unit tests reproducible identically from pinned tools/inputs?

### Running Validators

21. `promtool check config` validated actual target config files?
22. If `--syntax-only` ran early, did a protected stage enforce full validation?
23. Every rule file validated cleanly without glob/path misses?
24. `promtool check rules` ran with policy-compliant lint flags?
25. Lint warnings tracked cleanly (failed or formally waived) rather than ignored?
26. `promtool test rules` ran with accurately resolved `rule_files` paths?
27. `promtool check web-config` ran when TLS/auth changed?
28. `amtool check-config` ran when Alertmanager configs changed?
29. Checked matcher/UTF-8 compatibility warnings cleanly?
30. Validated exporter/SDK/Collector configs separately for ingestion edits?
31. Ran JSON/YAML schema linters on Grafana, provisioning, and Kubernetes resources?
32. Verified all expected inputs/artifacts exist and **none were skipped quietly**?

### Unit Tests and Behavioral Coverage

33. Recording rules assert expected labels and values?
34. Alert rules assert both firing and pre-`for` non-firing ticks?
35. Recovery transitions clear firing cleanly on schedule?
36. Fixtures include zero, missing, and stale cases per contract?
37. Counter resets and scrape gaps verified on critical rate queries?
38. Ratio queries tested against zero division and missing denominators?
39. Target absence checked via independent inventory where required?
40. Alert `exp_labels` guard critical routing labels (`severity`/`team`/`cluster`)?
41. Alert `exp_annotations` verify non-secret runbook links and context?
42. Group evaluation order and interval dependencies tested cleanly?
43. Recording rule metric names and labelsets avoid collisions with raw inputs?
44. Unit tests named clearly with owners and links to incident/failure modes?
45. Verified test suite catches deliberate regressions (mutation test)?
46. Suite exited 0 **and** ran expected test case count?

### Rendered Manifests and Staging

47. `helm lint` and `helm template` ran on pinned chart versions?
48. Rendered YAML, ConfigMaps, and Prometheus CRs inspected and validated?
49. Extracted `PrometheusRule.spec.groups` verified via `promtool`?
50. `ServiceMonitor`/`PodMonitor` selectors matched against target labels and ports?
51. RBAC, NetworkPolicies, TLS, and secret references audited?
52. Kubernetes server dry-run (where used) targeted matching staging CRDs?
53. Staging Operator reconciled expected rules, configs, and flags cleanly?
54. Prometheus `/-/ready` and `/api/v1/query` smoke checks passed?
55. `/api/v1/targets` matched expected counts rather than active-only percentages?
56. `up=1` and fresh business metric family samples confirmed?
57. `/api/v1/rules` shows healthy rule groups and populated outputs?
58. Alertmanager routing and synthetic receiver ACKs verified where impacted?
59. Modified Grafana variables/panels verified against live queries without No Data?
60. Remote Write / OTLP sender progress and receiver visibility confirmed if used?
61. Cardinality, TSDB, CPU/RAM, WAL, and PVC footprints within budget?
62. Zero secrets or sensitive labels leaked into public CI/staging artifacts?

### Evidence Integrity, Approvals, and Rollout

63. Evidence manifest links commit SHA, base SHA, CI run ID, and UTC timestamp?
64. Exact tool versions **and** image digests logged?
65. Failed runs preserve stdout/stderr logs, exit codes, and JUnit XML?
66. Missing artifacts marked `EVIDENCE_INCOMPLETE` rather than passing?
67. Input and redacted-output SHA-256 hashes generated and verified?
68. Secrets and PII scrubbed from manifests, labels, and logs prior to upload?
69. Artifact storage restricts access and retains logs per security policy?
70. Sensitive artifacts kept off public URLs and mutable `latest` paths?
71. Approvals bound strictly to tested commit SHA and artifacts?
72. Post-approval edits to commits/charts/images invalidate approvals and re-trigger CI?
73. Deployed revisions/digests **match** CI-tested artifacts?
74. High-risk changes specify bounded canary scope and concrete stop conditions?
75. Rollback pins baseline revision A without relying on floating tags?
76. Change ticket distinguishes config rollback from unrecoverable data loss?
77. Post-deploy evidence confirms live config/reloads, targets, and rules?
78. Telemetry, alert delivery, and sample freshness continue meeting SLOs post-deploy?
79. Any failed/waived gate documents owner, reason, expiry, and compensating controls?
80. Change closes only once **exact artifact, passed checks, owner approvals, and live runtime proof** align cleanly?

## 72. Summary: What CI Proves and What Evidence Protects Decisions

Bringing Prometheus configuration into CI shifts operations from “expert engineers editing YAML carefully” to “**tested infrastructure-as-code backed by contracts, provenance, and safe rollback**.”

### Five Enduring Principles

1. **Validate inputs with matched versions:** run `promtool check config`, `check rules`, `check web-config`, `amtool check-config`, and Helm/Operator schema checks using binaries matching runtime servers.
2. **Test behavior against synthetic fault fixtures:** `promtool test rules` must exercise healthy traffic, faults, recoveries, missing/stale slots, Counter resets, and exact alert labels/annotations—parsing alone never suffices.
3. **Validate rendered artifacts, not just source values:** Helm and Operator transformations produce complex runtime configs; apply validations and selector checks to **actual rendered manifests**.
4. **Bind evidence to immutable identities:** commit SHAs, image digests, test logs, JUnit reports, exit codes, hashes, UTC timestamps, approvals, and live deployed revisions. Never carry green logs forward across edits.
5. **Prove staging and post-deploy outcomes:** validate expected targets, metric families, rule health, Alertmanager delivery, remote visibility, TSDB budgets, Grafana queries, and SLOs—always pairing rollouts with clear stop conditions, rollbacks, and honest gap logs.

### Complete Change-Verification Pipeline

```text
Change request + ownership
  -> PR + scoped diff + risk classification
  -> Syntax/schema/lint checks
  -> PromQL/rule unit tests
  -> Rendered Helm/Operator verification
  -> Staging integration + canary
  -> Approved SHA/image digest + evidence manifest
  -> Progressive deployment
  -> Post-deploy SLO/data validation
  -> Close with audit trail OR rollback with incident follow-up
```

**Definition of Done:** a change isn't done merely because deployment succeeded—it is done when evidence proves **valid configs, accurate rule semantics, exact target discovery, healthy metrics/alerts, bounded resource usage, verified execution against the exact shipped artifact, and tamper-evident audit archives**.

### Official References

- [Prometheus — Promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Unit testing for rules: `input_series`, `alert_rule_test`, `promql_expr_test`](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules and check rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules and `for` semantics](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Configuration reference: scrape, remote write, and relabel](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — HTTP API for targets, rules, config, TSDB status](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Management API healthy and ready](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus — HTTP client config for `promtool`](https://prometheus.io/docs/prometheus/latest/configuration/promtool/)
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/)
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Storage and TSDB](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — OpenTelemetry backend and OTLP receiver](https://prometheus.io/docs/guides/opentelemetry/)
- [Alertmanager — Configuration and matcher validation](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus Operator — API reference for Prometheus, PrometheusRule, ServiceMonitor](https://prometheus-operator.dev/docs/api-reference/api/)
- [Helm — `helm lint`](https://helm.sh/docs/helm/helm_lint/)
- [Helm — `helm template`](https://helm.sh/docs/helm/helm_template/)
- [Kubernetes — Declarative object management, dry-run, and validation](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/)
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Grafana — Provisioning dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [GitHub Actions — Store workflow data as artifacts](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts)
- [SLSA — Provenance and supply-chain integrity](https://slsa.dev/spec/v1.0/provenance)
