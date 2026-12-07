# Validating Configuration, Testing Rules, and Rolling Out Sequentially with Verification

A team edits **metric_relabel_configs** to reduce cardinality. YAML validation passes, Prometheus reloads successfully, and every target stays **UP**. However, a `keep` expression inadvertently dropped the HTTP latency histogram required by an SLO alert. Another team changes **for: 5m** to **for: 30s**, causing constant alert noise even though the PromQL parses cleanly. If all Prometheus replicas are updated simultaneously, no healthy canary remains for comparison before deciding whether to roll back.

Three independent questions must be answered:

1. **Are the config/rules syntactically and structurally valid?**
2. **Given defined samples and evaluation times, do recording/alerting rules behave as intended?**
3. **In the live environment, was the new revision actually loaded, and does it preserve target coverage, data completeness, rule health, and the delivery path?**

This lesson belongs to the **Change Management** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module, supporting Prometheus operations from time series, scraping, discovery/relabeling, and PromQL to recording/alerting rules, TSDB, Grafana integration, performance, and cardinality. The direct topic is **validating configuration, testing rules, and rolling out sequentially with verification**.

**Learning Outcomes**

- Distinguish changes applicable via YAML reload from those requiring restarts, command-line flag updates, Kubernetes manifests, or controller reconciliation.
- Use **promtool check config**, **check rules**, **test rules**, and inspect service discovery within proper scope.
- Write unit tests using **input_series**, **eval_time**, **exp_alerts**, and **exp_samples**, including **for** duration boundaries.
- Design baselines and invariants for target count, scrape success, required metrics, cardinality, alerting, and remote write.
- Roll out via **staging → canary → gated waves**, defining GO/NO-GO criteria and rollback plans prior to deployment.
- Verify the active running revision using read-only APIs, reload self-metrics, Targets, Rules, and PromQL instead of trusting deployment notifications alone.
- Complete an auditable change record, lab exercises, and post-change verification checklist.

## 1. Why Does Change Management Directly Affect Telemetry?

### 1.1. A Small Change Can Impact the Entire System

| Change | Common Mistake | Consequence |
|---|---|---|
| Discovery or relabel_configs | `keep` regex drops wrong namespaces | Targets disappear, `up` series can go stale |
| Scrape interval, timeout, limits | Quotas set too low | Scrapes fail or slow down |
| Metric relabeling | Drops latency/SLI metrics | `up=1` yet dashboards/alerts lose data |
| Metric labels | Drops `instance`/`replica` label | Merges series or double-counts |
| Recording rules | Renames record or aggregation labels | Downstream selectors stop matching |
| Alerting rules | Changes `for`, threshold, or severity | Fires at wrong time or routes to wrong on-call |
| Remote write | Removes external HA identity | Receiver conflicts, queue backlogs |
| TSDB, process flags | Assumes everything just needs YAML reload | Change has no effect or requires restart |

Risk depends on **blast radius and semantics**, not Git diff length. Changing one character from **>** to **>=** can shift when an alert matches; dropping one label can merge thousands of series.

### 1.2. Three Layers of Evidence

~~~mermaid
flowchart TD
  PR["PR: proposed change"] --> Static["Static check: config + syntax + lint"]
  Static --> Unit["Deterministic unit tests for rules"]
  Unit --> Stage["Staging then one canary"]
  Stage --> Runtime["Loaded config + targets + rules + data verification"]
  Runtime --> Gate{"Guardrails pass?"}
  Gate -->|Yes| Next["Next rollout wave"]
  Gate -->|No| Back["Stop / rollback"]
~~~

- **Static PASS** only verifies syntax, file references, and offline-checkable conditions.
- **Behavior PASS** proves rules produce expected outputs for tester-defined synthetic data and timelines.
- **Runtime PASS** confirms Prometheus actually loaded the intended revision, targets and metrics are intact, rules evaluate cleanly, and the alert pipeline is undegraded.

No single layer fully replaces the other two.

### 1.3. Not Every Change Can Be Reloaded

Prometheus receives configuration from **command-line flags**, **prometheus.yml**, referenced rule files, web configuration, and sometimes **Prometheus Operator/Helm/GitOps**. YAML can reload via SIGHUP or the HTTP lifecycle endpoint, whereas flags governing process behavior, listeners, or storage typically require a rolling restart.

Newer Prometheus releases may move certain settings from flags into YAML. Always check the exact **server version** and **effective configuration layer**; never assume reload can update any flag.

### 1.4. Safety Boundaries

Never experiment by dropping production targets, deleting TSDB, or triggering live production pages without authorization. Commands in this lesson are **lab/CI examples**, not commands executed against any real system. Production execution requires owner approval, a rollback path, and an appropriate observation window.

### 1.5. Rollback Does Not Restore Historical Data

If metric_relabel drops samples for 10 minutes, reverting config only lets future scrapes resume collecting them; uningested samples **do not reappear**. If labels changed, pre- and post-cutover series remain distinct series. Document exact impact windows and rollback limitations.

## 2. Locking Scope, Baseline, and Acceptance Criteria

### 2.1. Minimal Change Record

~~~text
Change ID / Git commit / owner / approver:
Prometheus version and target environment:
Affected replicas, shards, namespaces, tenants:
Changed config/rule files or CRDs:
Problem and intended benefits:
Expected targets and required metric contract:
Baseline queries and time range:
Canary and rollout wave order:
Abort thresholds and rollback artifact:
Maintenance window and communication:
~~~

This template is an operational record, not a Prometheus configuration schema.

### 2.2. Quantitative Baselines, Not Just Green Screenshots

Suppose job `checkout` has exactly three static targets:

| Invariant | Pre-Change Value (Hypothetical) | How to Measure |
|---|---:|---|
| Expected targets | 3 | IaC or owner-managed inventory |
| Observed up series | 3 | `count(up{job="checkout"})` |
| Healthy targets | 3 | `sum(up{job="checkout"})` |
| Scrape duration p95 | 0.3 s | `scrape_duration_seconds` over range |
| Post-relabel samples | ~1,200/target | `scrape_samples_post_metric_relabeling` |
| Required SLO metric families | 12 | Instrumentation contract |
| Rule eval failures | 0/15m | Prometheus self-metrics |
| Remote-write backlog | Normal | Sender and receiver health |

These numbers **are not defaults or production targets**. A low-traffic snapshot is inadequate as a baseline for autoscaled systems or daily traffic peaks.

### 2.3. Distinguishing Observed Targets from Expected Targets

~~~promql
count(up{job="checkout"})
~~~

counts only **observed `up` series**, including `up=0`. If a target is dropped from discovery, `up` may disappear rather than turn 0. For a static job expecting three targets, a guardrail is:

~~~promql
(count(up{job="checkout"}) or vector(0)) < 3
~~~

With Kubernetes autoscaling, expected counts must come from desired workload/endpoint inventories and policy, never a hardcoded 3.

### 2.4. Required Metrics Must Be Checked Separately from `up`

An exporter with **up=1** can still fail to expose business metrics or have them dropped by metric relabeling. Define required metrics:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_request_duration_seconds_count{job="checkout"}
~~~

Classic histograms may require bucket series; native histograms have different representations and names. These names are examples—substitute your real metric contract and account for event-driven metrics not yet initialized.

### 2.5. Label and Cardinality Contracts

~~~text
Required stable identity:
  job, instance, service, environment, cluster (as applicable)
Aggregation:
  route, method, response_code
Avoid unbounded labels:
  request_id, user_id, raw dynamic paths
Remote HA identities if needed:
  cluster, replica
~~~

Never cut cardinality by dropping the sole label distinguishing two independent Counters. Likewise, never attach random IDs on every scrape that spawn new series. Choose **source-stable labels** and compare query outputs and series counts before/after.

### 2.6. Explicit GO and NO-GO Criteria

Example canary with `scrape_interval=30s`, `evaluation_interval=1m`:

~~~text
GO:
  new revision confirmed loaded
  all expected checkout targets active
  required SLO metrics queryable
  scrape success and duration within baseline tolerance
  recording outputs and rule errors in range
  remote write and notification path healthy
  alert routing/template checked in safe staging route

NO-GO:
  failed reload, missing critical target or metric
  unexpected rule failure
  rejected samples spike or TSDB memory/series explosion
  remote receiver backlog grows without recovery
  critical alert unexpectedly missing or paging wrong team
~~~

Never hardcode one fixed observation window for all jobs. With 5-minute scrapes or **for:30m** alerts, the canary window must span enough **scrape/evaluation cycles** plus boundary unit tests. Base observation windows on real detection horizons and rollout timelines.

### 2.7. Three Revisions to Reconcile

1. **Approved Git commit/tag**.
2. **Rendered configuration artifact** (Helm/Operator/templates can transform the Git source).
3. **Loaded config/rules inside each Prometheus instance**.

Never stop checking just because CI says "deployed": Pod mounts may be stale, reloads may fail, controllers may lag reconciliation, or one replica may still run an old revision.

### 2.8. Defining Wave Scope

A shared scrape job across two HA replicas can canary on replica A if backend/alert dedup is clear. With sharded Prometheus, each shard scrapes a distinct target subset, so pick a representative canary without sacrificing a shard's unique coverage.

A good canary is **low-risk, independently monitored, data-representative, and accurately comparable**.

## 3. Pre-Deploy Configuration Checks

### 3.1. Use the Matching `promtool` Version

~~~bash
promtool --version
promtool check config prometheus.yml
~~~

**promtool check config** validates Prometheus config syntax and readable referenced files. Use a `promtool` version matching the target server, since a new key in a newer Prometheus release fails as an unknown field on an older server.

Record not just PASS, but **tool version, commit SHA, and rendered config path** for reproducibility.

### 3.2. Do Not Confuse `--syntax-only` with Full Validation

~~~bash
promtool check config --syntax-only prometheus.yml
~~~

Per documentation, **--syntax-only** skips validating referenced files and their contents. It can PASS even when a **rule_files** path is not properly mounted. Production release gates must run **full check config**, not syntax-only.

### 3.3. Linting Duplicate Rules and Policies

~~~bash
promtool check config --lint=duplicate-rules --lint-fatal prometheus.yml
~~~

In current `promtool`, **--lint-fatal** turns lint errors into non-zero exits. **--lint=all** enables additional lint rules depending on version; check the help output of your pinned binary.

Do not confuse duplicate-rule linting with testing whether **two recording rules in separate files** emit identical labelsets at runtime. Ownership/output contracts and unit tests are still required.

### 3.4. Validate Rendered Rules Individually

~~~bash
promtool check rules alerts.yml recording.yml
~~~

This checks YAML/PromQL syntax of rule files. If editing:

~~~yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 3m
~~~

`check rules` does not verify **pending at t3, firing at t4** when a target goes down at t1. Behavioral tests are required.

### 3.5. Checking Service Discovery and Target Relabeling

~~~bash
promtool check service-discovery prometheus.yml checkout
~~~

Per current `promtool`, this runs discovery for scrape job **checkout** and prints results including relabeling. Useful when changing `keep`/`drop` regexes, `source_labels`, `target_label`, or `labelmap`.

**Limitation:** running outside the cluster may lack network credentials/API access, so output may differ from the Prometheus Pod. It also does not verify `metric_relabel_configs` keeping business metrics, since metric relabeling runs post-scrape rather than during target discovery.

### 3.6. Web Config Is a Separate File Type

When using TLS/auth web configuration:

~~~bash
promtool check web-config web.yml
~~~

Validate this file separately. Never print passwords/tokens in CI logs or commit secrets to Git; supply masked mounts/secret references per approved platform mechanisms.

### 3.7. Prometheus Operator / Helm Case

A **ServiceMonitor**, **PodMonitor**, or **PrometheusRule** is a Kubernetes custom resource; it is **not identical** to native **scrape_configs** or **groups** syntax in `prometheus.yml`. Never pass raw CRDs into `promtool check config` as if they were native configs.

Proper workflow:

1. Validate Helm charts/Kubernetes CRD schemas in CI.
2. Verify Prometheus Operator selectors match the intended objects and namespaces.
3. Validate the **controller-rendered** config/rule files Prometheus will actually load.
4. Post-rollout, verify active Targets, Rules API, and self-metrics per Prometheus pod.

Exact Helm/`kubectl` commands are cluster-dependent and were not executed in this lesson.

### 3.8. Separating Syntax, Reference, and Runtime Errors

| Situation | Offline Check | Needs Runtime Verification |
|---|---|---|
| Bad YAML indentation or key | Catchable | No |
| Missing rule file path | Full check can catch | Verify actual mounted path |
| Query parser error | `check rules` | No if parser matches server version |
| Kubernetes job label selector mismatch | Not guaranteed | Service Discovery/Targets |
| Metric relabel drops SLO histogram | Syntax still PASSES | Required metric query |
| Alert severity change misroutes | Syntax still PASSES | Alert unit tests and safe route test |
| Config uses feature unsupported by older server | Tool-version dependent | Server version/loaded config |
| `sample_limit` too low for prod load | Syntax still PASSES | Scrape behavior and sample counts |

### 3.9. Do Not Use `--ignore-unknown-fields` to Mask Errors

Some `promtool` commands accept **--ignore-unknown-fields** for special workflows carrying extra schema metadata. However, Prometheus normally validates config strictly; in production CI, this flag can hide typos or version drift. Default to strict validation.

### 3.10. Checking Permissions and Referenced Files

Service discovery files, CA certificates, bearer tokens, web config, and rule paths must be **readable** by the Prometheus process/container at runtime. Passing checks on a laptop with admin rights does not prove Pod mounts/permissions are right. Runtime verification must inspect config load logs and resulting Targets/Rules.

## 4. Testing Rules with Input Series and Evaluation Times

### 4.1. Purpose of `promtool test rules`

~~~bash
promtool test rules checkout_test.yml
~~~

**promtool test rules** evaluates recording and alerting rules against synthetic time series and compares expected outputs. It needs no running Prometheus server, executes no HTTP scrapes, and sends no alerts to Alertmanager.

In CI, tests must fail if changes cause:

- Early/late firing relative to **for**.
- Failure to resolve after recovery.
- Changed recording metric names or aggregation labels.
- Missing samples mistaken for 0.
- Unexpected annotations or `severity`/`team` labels.

### 4.2. Complete Illustrative Rule File

Name the file **checkout_rules.yml** in your lab directory:

~~~yaml
groups:
  - name: checkout-rules
    interval: 1m
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: 'Exporter {{ $labels.instance }} cannot be scraped'

      - record: job:http_requests_total:sum
        expr: |
          sum by (job) (
            http_requests_total{job="checkout"}
          )
~~~

The alert models a target continuously failing scrapes. The recording rule sums Counters across instances into a metric carrying **job**. This is an ideal fixture for testing label contracts, though production throughput should compute **rate per Counter before summing**.

### 4.3. Standalone Test File

Place **checkout_test.yml** in the same directory, or adjust `rule_files` to match actual layout:

~~~yaml
rule_files:
  - checkout_rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-down-boundary-and-recording-output
    interval: 1m

    input_series:
      - series: 'up{job="checkout",instance="checkout-a:9100"}'
        values: '1 0x4 1x4'
      - series: 'http_requests_total{job="checkout",instance="a"}'
        values: '0+120x10'
      - series: 'http_requests_total{job="checkout",instance="b"}'
        values: '0+60x10'

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-a:9100
              severity: warning
              team: platform
            exp_annotations:
              summary: "Exporter checkout-a:9100 cannot be scraped"

      - eval_time: 6m
        alertname: CheckoutTargetDown
        exp_alerts: []

    promql_expr_test:
      - expr: 'job:http_requests_total:sum'
        eval_time: 3m
        exp_samples:
          - labels: 'job:http_requests_total:sum{job="checkout"}'
            value: 540

      - expr: 'job:http_requests_total:sum'
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests_total:sum{job="checkout"}'
            value: 1080
~~~

These are **two illustrative YAML snippets**, not files created on disk; the test commands are guidance for authorized labs/CI. Claim PASS only after actually running against the real files and matching `promtool` version.

### 4.4. Decoding the Alert Timeline

**values: '1 0x4 1x4'** expands to:

| t | `up` | `up==0` Condition | Alert with `for:3m` |
|---|---:|---|---|
| 0m | 1 | false | inactive |
| 1m | 0 | first true | pending |
| 2m | 0 | true | pending |
| 3m | 0 | true | pending |
| 4m | 0 | true for 3m | firing |
| 5m | 0 | true | firing |
| 6m | 1 | false | resolved |
| 7–10m | 1 | false | inactive |

**0x4** yields **five** samples of value 0, not four. With a 1m evaluation interval, the alert enters pending at t1m and reaches `for=3m` at t4m.

**alert_rule_test** asserts only **firing** alerts, so **exp_alerts: [] at t3m** does not mean no pending alert exists.

### 4.5. Decoding Expected Recording Output

Counter A increases by 120/min; B increases by 60/min. At 3m:

~~~text
A = 360
B = 180
sum by (job) = 540
~~~

At 6m:

~~~text
A = 720
B = 360
sum by (job) = 1080
~~~

The output metric name must be **job:http_requests_total:sum**, with only **job="checkout"** remaining. Changing the expression to `sum by(job,instance)` will FAIL because multiple per-instance series are returned.

### 4.6. Negative Test Cases to Add

- **`up` always 1:** never fires.
- **Transient `up=0` recovering before `for`:** never fires.
- **`up` vanishes:** `up==0` does not catch `absent`; use separate `absent`/expected inventory rules.
- **Flapping:** pending duration resets whenever the condition becomes false.
- **Alert `severity`/`team` changed:** expected labels change, requiring routing review.
- **Counter reset:** recording rates must apply `rate` per series before summing.
- **Missing samples in range:** `rate` may return empty, not 0.
- **Rule B reads Rule A output:** verify group evaluation order and cadence.

### 4.7. Fuzzy Comparison Does Not Replace Accurate Expectations

**fuzzy_compare: true** relaxes only tiny mantissa-bit float differences. It does not forgive 1% errors, wrong labels, or firing at the wrong minute. Leave it false by default and enable only for proven floating-precision issues.

### 4.8. Running the Suite and Inspecting Failures

~~~bash
promtool --version
promtool check rules checkout_rules.yml
promtool test rules checkout_test.yml
~~~

To debug a specific test group:

~~~bash
promtool test rules --run='checkout-down-.*' checkout_test.yml
~~~

Current `promtool` supports **--run**, **--debug**, and **--diff** (`--diff` is marked experimental). After debugging a subset, CI must still run the **entire suite**.

### 4.9. Why Unit Tests Do Not Guarantee Production

Input series are author-constructed; `promtool` **does not verify** that Kubernetes `ServiceMonitor` discovered the right targets, exporters emit the expected labelsets, or Alertmanager delivers notifications. Thus, passing `test rules` is necessary for **rule semantics**, not full acceptance of a Prometheus deployment.

## 5. Testing Relabeling, Metrics Contracts, and Cardinality

### 5.1. Two Relabel Stages with Distinct Scopes

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: 'observability|payments'
    action: keep
~~~

This rule filters **targets** pre-scrape. Altering the regex can drop entire target sets from the job, making **`up` series vanish** rather than turn `up=0`.

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'http_.*|process_.*'
    action: keep
~~~

This rule filters **exporter samples** post-scrape. Targets may remain `up=1` while non-matching metrics are dropped; autogenerated scrape metrics like `up` are not dropped by metric relabeling.

### 5.2. Evaluation Pattern Before Editing Regexes

Suppose baseline has three targets:

~~~text
namespace=payments, pod=checkout-a
namespace=payments, pod=checkout-b
namespace=observability, pod=node-metrics
~~~

Narrowing target `keep` from **payments|observability** to **payments** drops expected observed targets to two. This may be intended if ownership split, or **telemetry coverage loss** if node metrics are still mandatory.

Audit tables must record expected changes per namespace/role instead of assuming "target count must never decrease" for intentional scope changes.

### 5.3. Mandatory Source-Identity Label Checks

Risky configuration:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'instance|pod'
~~~

If `instance`/`pod` distinguishes two independent sources, dropping it merges samples sharing metric name and remaining labels. Consequences include duplicate timestamps, out-of-order errors, or silent interleaving. CI must compare **before/after labelsets across at least two sources**, not just regex syntax.

### 5.4. Sample Counts Do Not Equal Business Correctness

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

These gauges show pre/post filtering counts per scrape, not whether SLO metrics remain intact. A filter dropping samples from 2000 to 1200 may be intentional—or it may have wiped out the entire latency histogram. Check **required metrics by name/labels** against each job's baseline.

### 5.5. Assessing Load Capacity Post-Change

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Rising duration, growing TSDB head series, or scrape timeouts post-rollout can stem from added exporters/labels/cardinality. Do not treat head series count as samples/scrape; they measure different quantities.

### 5.6. Remote Write Has Its Own Gate

If changing **write_relabel_configs**, **external_labels**, or remote_write endpoints, local Prometheus may query cleanly while the receiver drops samples or suffers HA collisions. Post-change checks must cover sender queues/lag/retries, receiver errors, data in the right tenant, and dedup behavior.

Never cite **up=1** or local PromQL PASS as proof that remote storage received complete data.

### 5.7. Label-Change Acceptance Table

| Before/After | What to Compare | Failure Condition |
|---|---|---|
| Target relabel | Discovered → active URLs/labels | Missing expected targets |
| Metric relabel | Required metric names/labels | Missing required SLI/SLO metrics |
| Labels | Final unique series identity | Two independent streams collapse into one |
| Dashboards | Query selectors and units | Empty, double-counted, wrong labels |
| Alerting | Same expected firing/routing | Alerts missing or paging wrong owner |
| Storage | Head series, resources | Cardinality spike exceeding budget |
| Remote write | Replica/cluster identity and lag | Backend rejects/double-counts |

## 6. Progressive Rollout via Canary and Promotion Gates

### 6.1. What Is a Canary?

A canary is not merely deploying to "one Pod first." It is **introducing the new revision to a small, comparable, stoppable scope** while other Prometheus instances continue running the known-good revision.

~~~mermaid
flowchart TD
  Change["Reviewed change R2"] --> Stage["Staging"]
  Stage --> Canary["Canary instance / representative cohort"]
  Canary --> Gate{"GO / NO-GO?"}
  Gate -->|GO| Next["Next HA replica or shard"]
  Gate -->|NO-GO| Roll["Rollback canary to R1"]
  Next --> Final["Whole-fleet verification"]
~~~

Do not force this pattern blindly onto every topology. If a shard is the **sole collector** for a set of targets, use shadow monitoring or sufficiently representative staging so coverage is not lost if the canary fails.

### 6.2. Sample Wave Table

| Wave | Scope | Entry Criteria | Exit Criteria |
|---|---|---|---|
| 0 | Git/CI | Change record and reviewed revision | Full static + unit tests PASS |
| 1 | Staging | Rendered artifact valid | Discovery/scrape/rules/notifications PASS |
| 2 | Canary | Rollback and external monitor ready | Loaded config and guardrails PASS |
| 3 | 1 HA replica / 1 cohort | Canary PASS | R1/R2 baseline comparison, critical coverage PASS |
| 4 | Remaining replicas/shards | No abort triggers | All instances on same revision |
| 5 | Post-change review | No pending waves | Long-window evidence and closure |

A **cohort** is an owner-defined unit of change (server, shard, job, or target group), not a fixed Prometheus configuration term.

### 6.3. Observation Windows Must Follow Cadence

Suppose `scrape_interval=30s`, `evaluation_interval=1m`, alert `for=5m`. Canary observation must span enough time for:

- Multiple scrapes of critical targets.
- Multiple rule group evaluation cycles.
- Post-metric-relabel data appearing with expected labels.
- Alert behavior verification via unit tests and safe test routes.
- Remote-write queues (if present) catching up post-change.

Do not pick **10 minutes** as a universal default for every workload. A 5-minute scrape job or `for:30m` alert has a different detection horizon; size windows by **cycles, latency, and observability**.

### 6.4. Choosing a Representative Canary

An exporter emitting 100 samples does not reflect the risk of one emitting 50,000 samples with histogram buckets. Canaries may need:

- One target from each modified service discovery role.
- One high-cardinality or slow-scraping target.
- One rule group with recording→alert dependencies.
- An auth/TLS target when changing auth/TLS configs.
- A remote-write/HA source when modifying external labels.

Exercise high-risk cases in staging before enabling in production.

### 6.5. Two HA Replicas Running Different Revisions Carry Specific Risks

When A runs R2 and B runs R1:

- Differing `severity`/`team` alert labels can disrupt Alertmanager grouping/dedup.
- Remote backends may receive two distinct metric identities if relabel/external labels changed.
- Recording outputs may diverge for the same service, affecting query-time HA dedup.
- Restarting a replica may require WAL replay and readiness before advancing to the next wave.

Never treat "one replica is still up" as sufficient. Verify the **mixed-revision state** is tolerated by backends and alerting pipelines.

### 6.6. Safe Canarying of Alert Changes

Never generate unapproved test pages to production on-call. Use a staging Alertmanager, a test receiver, or a synthetic canary alert over a controlled route. Never mute all production alerts to test a small change, as that blinds unrelated incidents.

### 6.7. GO, HOLD, and NO-GO

~~~text
GO:
  revision R2 confirmed loaded
  expected targets active and critical scrapes healthy
  required SLO metrics still queryable
  rule evaluation and output healthy
  remote write, if affected, delivering correctly
  safe alert routing test passed

HOLD:
  missing evidence, short observation window,
  unknown revision or temporary datasource access problem

NO-GO:
  failed reload, unexpected missing target/metric,
  rule evaluation failure, wrong alert route,
  rejected samples or head-series explosion,
  remote queue growing without recovery
~~~

HOLD does not mean PASS. On NO-GO, halt remaining waves, preserve evidence, and execute the rollback runbook.

### 6.8. Reload vs. Rolling Restart

**Reload** applies YAML/rule files inside a running process. **Rolling restart** replaces processes/Pods, typically needed for binary upgrades, startup flags, listeners, or non-reloadable settings.

For rolling restarts, confirm at least one monitoring path stays active, startup/WAL replay finishes, readiness succeeds, and target/rule coverage on the new replica recovers before restarting the next replica.

## 7. Reloading Config and Proving Which Revision Is Loaded

### 7.1. Official Reload Mechanisms

Prometheus reloads configuration and referenced rules on **SIGHUP**:

~~~bash
# Linux lab example only, using known process ID
kill -s SIGHUP <PID>
~~~

Or HTTP POST **/-/reload** when **--web.enable-lifecycle** is enabled:

~~~bash
# Call only with authorization on lab Prometheus
curl -X POST 'http://127.0.0.1:9090/-/reload'
~~~

HTTP lifecycle is **disabled by default**. Never expose the endpoint publicly or confuse it with `/-/quit`. These commands are illustrative only and **were not run on production while authoring this lesson**.

### 7.2. Failed Reloads Do Not Apply the New Configuration

Prometheus documentation notes that if a new config is invalid, changes are not applied. Never assume Git R2 is running merely because:

- The file is mounted in the Pod.
- The deployment tool reported success.
- One replica reloaded while others did not.
- An HTTP request was sent without checking response/metrics.
- Alertmanager remains connected and legacy dashboards show data.

Check **reload state, timestamp, loaded config, and runtime outputs** for each instance.

### 7.3. Self-Metrics of the Latest Reload

~~~promql
prometheus_config_last_reload_successful
~~~

Gauge `1` indicates the latest config reload succeeded; `0` means it failed. It does not prove R2 is loaded without inspecting the config.

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

This gauge records the **most recent successful reload** timestamp, not every attempt. A failed reload leaves the prior success timestamp intact while `successful` flips to `0`.

### 7.4. Combined Interpretation Table

| Successful | Timestamp | Conclusion |
|---|---|---|
| 1 | Increased during wave | Recent reload succeeded; still verify revision |
| 0 | Unchanged | Latest reload failed; NO-GO |
| 1 | From yesterday | Prior success only; does not prove R2 loaded |
| Empty metric | No evidence | Check self-scrape/server/independent monitor |

### 7.5. Loaded Config API

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
~~~

Per the Prometheus HTTP API, the response contains **data.yaml**—the currently loaded config without YAML comments. Compare modified fields against the approved **rendered artifact** R2. Avoid publishing raw responses externally, as they expose internal topology, labels, and sensitive config details.

### 7.6. Flags and Runtime Info

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/flags'
curl -fsS 'http://prometheus-lab:9090/api/v1/status/runtimeinfo'
~~~

The Flags API verifies new CLI settings post-restart. Runtimeinfo provides startup/reload fields that can vary by version; corroborate with logs and self-metrics.

### 7.7. Health and Readiness Have Narrow Meaning

~~~bash
curl -fsS 'http://prometheus-lab:9090/-/healthy'
curl -fsS 'http://prometheus-lab:9090/-/ready'
~~~

Per the Management API, `healthy` and `ready` report process health and readiness to serve queries/traffic. A READY server **does not prove** target discovery, metric completeness, or alerting pipelines are sound.

### 7.8. Auto-Reload and Sidecar Reloaders

Recent Prometheus versions include **--config.auto-reload** and interval flags. Kubernetes deployments also use config-reloader sidecars or Operator reconciliation. Before rollout, know what triggers reload so all replicas do not reload simultaneously **before the canary gate**.

A solid plan specifies **who/what** triggers reload, on **which instance**, after **which artifact revision** mounts, and who can halt waves.

### 7.9. Rules Are Reloaded Too

Reloading Prometheus config also reloads referenced rule files. Rule edits must therefore verify **/api/v1/rules**, rule evaluation metrics, and expected outputs post-reload. A successful reload does not guarantee rule expressions receive expected inputs.

### 7.10. Per-Replica Evidence Record

~~~text
Prometheus instance:
Current Git/rendered revision:
Reload mechanism / attempt:
prometheus_config_last_reload_successful:
Successful reload timestamp:
Loaded config relevant fields:
Startup flags correct:
Health and readiness:
Active target count vs expected:
Rule group health/evaluation:
GO / HOLD / NO-GO:
~~~

Never mark the whole cluster PASS while one replica/shard still runs an older revision.

## 8. Runtime Verification: Targets, Rules, PromQL, and Remote Storage

### 8.1. Checking the Targets API

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/targets?state=any'
~~~

Per the Prometheus HTTP API, `activeTargets`/`droppedTargets` expose **labels**, **discoveredLabels**, **scrapeUrl**, **health**, **lastError**, **lastScrape**, and **lastScrapeDuration**. Compare target inventories and labels before/after rather than trusting a green UI summary.

### 8.2. Counting Observed Targets

~~~promql
count by (job) (up)
~~~

~~~promql
sum by (job) (up)
~~~

~~~promql
up{job="checkout"} == 0
~~~

**count(up)** counts observed targets including `up=0`. **sum(up)** counts targets with `up=1` among present series. If a target is dropped from discovery, its `up` series can **vanish** without turning `up=0`, making an expected inventory mandatory.

### 8.3. Checking Duration and Sample Counts

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Compare against baseline per target, matching time windows and load. A sample drop from an intentional filter is acceptable only if **required metrics remain present**. Durations approaching timeout or sample counts hitting limits are NO-GO if collection degrades.

### 8.4. Rules and Alerts APIs

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/rules'
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
~~~

The Rules API verifies loaded rule groups, expressions/labels, and evaluation status. The Alerts API lists active alerts. Field names may vary by version; never treat an empty response as proof of alert logic when no firing input occurred.

### 8.5. Monitoring Failures and Missed Evaluations

~~~promql
increase(
  prometheus_rule_evaluation_failures_total[10m]
)
~~~

~~~promql
increase(
  prometheus_rule_group_iterations_missed_total[10m]
)
~~~

These are Prometheus self-metrics. Evaluation failures or skipped iterations during canary signal overly expensive rules, missing data, or execution errors. Read them on the **Prometheus self-scrape target** and note version-specific rule group labels.

### 8.6. Rule Duration vs. Interval

~~~promql
prometheus_rule_group_duration_seconds
~~~

This metric is typically a summary family with quantiles/sum/count rather than a single scalar gauge. Check the server's actual output type/labels and compare its distribution against the loaded group interval. Excessive evaluation durations cause missed iterations and gaps in recorded series.

### 8.7. Recording Output and Alert Presence

~~~promql
job:http_requests_total:sum{job="checkout"}
~~~

This is the output of the example rule in Section 4. If empty post-reload, check input metrics, rule name, labels, group evaluation, and query timestamp. **Empty differs from 0**; never append `or vector(0)` to make dashboards look healthy while data is missing.

### 8.8. Series API for Final Series Labels

~~~bash
curl -fsSG 'http://prometheus-lab:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}'
~~~

This API reveals active labelsets to verify `job`/`instance`/`cluster`/`replica`/`environment` post-relabeling. If two distinct exporters collapse onto one series identity, the API shows only one labelset; compare Targets and raw `/metrics` to distinguish writers.

### 8.9. Checking Alertmanager and Routing

A firing rule in Prometheus does not prove Alertmanager receives and delivers notifications. Changes to **severity**, **team**, **owner**, **annotations**, or Alertmanager discovery must be tested via staging or an approved test channel. Verify grouping, inhibition, silences, receiver policies, and delivery without paging production on-call unnecessarily.

### 8.10. Remote Write Requires Dedicated Post-Deploy Verification

For changes to `write_relabel`, `external_labels`, remote endpoints, or queues:

- Check sender pending/retried/dropped samples using version-accurate metric names.
- Check receiver errors, HA dedup, and freshness in the right tenant.
- Query a **required metric** on both the long-term backend and local Prometheus.
- Confirm `cluster`/`replica` labels are neither lost nor colliding across independent sources.

Local `up=1` and passing local recording rule queries **do not guarantee** the remote backend stored complete samples.

### 8.11. Same Measurement, Same Comparison Conditions

~~~text
Before:
  revision R1, instance A, interval T0..T1, load/context
After:
  revision R2, instance A, interval T2..T3, load/context
Control:
  reference replica B / staging baseline when available
Expression:
  exact PromQL, labels, step, source datasource
~~~

If traffic doubles during rollout, metrics/sample counts legitimately shift. Record workload level, autoscaling, deploy events, and seasonality rather than calling every difference a regression.

### 8.12. HOLD When State Cannot Be Proven

If dashboards show **No data**, the Prometheus API is unreachable, or the active revision cannot be determined, that is **missing evidence**, not PASS. Never advance waves while unsure which config the canary loaded.

## 9. Guardrails and Detecting Regressions During Rollout

### 9.1. Guardrails by Category

| Category | Primary Check | Bad Outcome Requiring Stop |
|---|---|---|
| Reload | `last_reload_successful` and loaded config | Failed or wrong revision |
| Target coverage | Expected vs. active targets, `up` | Unplanned missing targets |
| Scrape quality | `up`, duration, sample count | Failed scrapes or abnormal responses |
| Data completeness | Required metrics/labels | Missing critical SLO series |
| TSDB capacity | Head series, CPU/memory | Cardinality spike / budget exceeded |
| Rule manager | Evaluation failures, missed iterations | Failing/missed critical groups |
| Alerting | Firing/labels/route | Wrong paging, dropped alerts |
| Remote write | Queue/receiver/freshness | Sustained backlog/rejections |
| HA | Replica identity/dedup | Double counting or collisions |

### 9.2. Config Reload Guardrail

~~~promql
prometheus_config_last_reload_successful == 0
~~~

This alert only works while **Prometheus is alive and self-scraping**. If the process crashes completely, internal rules stop running; external monitoring is essential.

### 9.3. Target Failure Guardrail

~~~promql
up{job="checkout"} == 0
~~~

If the job vanishes completely, that query turns empty. Add:

~~~promql
absent(up{job="checkout"})
~~~

to detect losing the entire job, or compare expected target counts against an inventory. Never confuse a failed target with a dropped target.

### 9.4. Required Data Guardrail

~~~promql
absent(http_requests_total{job="checkout"})
~~~

This catches only when the entire selector has zero series. If one of three expected instances disappears, it will not fire. For per-instance mandatory metrics, use inventory-aware checks.

### 9.5. Rule Failure Guardrail

~~~promql
increase(prometheus_rule_evaluation_failures_total[5m]) > 0
~~~

Useful for alerting on rule manager errors, yet **does not** replace output verification. A rule evaluating cleanly to an empty vector can still be a regression.

### 9.6. Missed Iterations Guardrail

~~~promql
increase(prometheus_rule_group_iterations_missed_total[5m]) > 0
~~~

If expensive queries make a rule group skip evaluation cycles, recording rules develop gaps without syntax errors. Inspect query cost, series cardinality, group interval, and CPU before raising limits.

### 9.7. TSDB Series Growth Guardrail

~~~promql
prometheus_tsdb_head_series
~~~

Compare before/after on the same Prometheus instance—e.g., a canary climbing from 500,000 to 850,000 head series after adding dynamic labels. A 70% jump is not automatically wrong for every change, yet demands justification against budgets. Never infer full storage bytes from series count alone; factor in sample rates, histograms, and retention.

### 9.8. Scrape Latency Guardrail

~~~promql
max_over_time(
  scrape_duration_seconds{job="checkout"}[10m]
)
~~~

The 10-minute maximum catches outliers. To compare against timeout, use `scrape_timeout_seconds` if `extra_scrape_metrics` is enabled on that version/job; otherwise read timeout from loaded config and set thresholds accordingly.

### 9.9. Guardrails for Sensitive Alert Rules

Modifying alert `expr`/`for` requires testing:

- Healthy state does not fire.
- First true evaluation does not fire early if `for > 0`.
- Fires right at the boundary.
- Resolves cleanly on false condition or labelset absence per semantics.
- Annotations and `severity`/`team` match on-call contracts.
- Rule edits do not create duplicate alert identities.

Never rely solely on production alert counts, since a quiet hour may lack true inputs; synthetic unit tests and staging routes are mandatory.

### 9.10. System-Wide Invariants

Beyond metric-specific gates, enforce:

~~~text
No shard has unknown revision
No critical job has unexpected target loss
No SLO input metric silently disappears
No unexpected new alert routing path
No unexplained HA duplicate stream
No sustained remote write backpressure
No canary without independent monitor/rollback
~~~

If an invariant is hard to automate, record an owner for **manual acceptance**, evidence, and expiry—never skip it silently.

### 9.11. Do Not Cosmetically Mask Missing Data with `or vector(0)`

In PromQL, an **empty vector** differs from a sample of value 0. Adding `or vector(0)` to critical metrics turns outages into flat zeros on dashboards. Design separate **absence** alerts, especially for configs that may alter metric names or labels.

### 9.12. Recording Detection and Decision Timestamps

~~~text
Wave start UTC:
Earliest expected scrape after change:
Rule evaluation cadence:
Last successful reload:
Available query window:
Guardrail breach first seen:
Decision time:
GO / HOLD / NO-GO + owner:
~~~

After each wave passes, archive evidence **before** opening the next wave; otherwise post-incident attribution across cohorts is nearly impossible.

## 10. CI/CD Gates for Config and Rule Changes

### 10.1. Logical CI Pipeline Order

~~~mermaid
flowchart LR
  Git["Git PR"] --> Render["Render / schema validation"]
  Render --> Check["promtool check config and rules"]
  Check --> Test["promtool test rules"]
  Test --> Review["Owner/security/on-call review"]
  Review --> Stage["Staging integration"]
  Stage --> Approve["Approve canary release"]
~~~

Never skip unit tests just because `check config` is green. Never deploy from unrendered source templates instead of the final rendered artifact.

### 10.2. Illustrative Lab Directory Structure

~~~text
monitoring-change/
  prometheus.yml
  rules/
    checkout_rules.yml
    infrastructure_alerts.yml
  tests/
    checkout_test.yml
    infrastructure_test.yml
~~~

This is an illustrative learner layout, not files modified in this authoring task. Subsequent commands only work once learners create these files in their own environment.

### 10.3. Minimal Shell Pipeline Example

~~~bash
#!/usr/bin/env bash
set -euo pipefail

promtool --version

# Full configuration/ref checks; do not rely solely on --syntax-only
promtool check config --lint=duplicate-rules --lint-fatal prometheus.yml

# Rule file syntax and lint
promtool check rules --lint=duplicate-rules --lint-fatal \
  rules/checkout_rules.yml rules/infrastructure_alerts.yml

# Deterministic behavior tests
promtool test rules tests/checkout_test.yml
promtool test rules tests/infrastructure_test.yml
~~~

**Bash** here illustrates a Linux CI runner with `promtool` installed and was not run against production. Adjust syntax for PowerShell/Windows runners.

### 10.4. Generating JUnit Reports

Per current `promtool` docs, the parent **test** command supports **--junit**:

~~~bash
promtool test --junit=promtool-results.xml rules tests/checkout_test.yml
~~~

The XML file is created **only when the command actually runs**, not by writing this Markdown file. Verify CLI flags on your `promtool` version, as options can change.

### 10.5. Enforcing Exit Codes and Avoiding "Lint-Warning PASS"

A validation job passes when:

- Any syntax/rule test failure returns non-zero and blocks merging.
- Material lint policies use **--lint-fatal** with owner approval.
- Failing tests are never suppressed with `|| true`.
- Expected labels/values are never blindly overwritten to match actuals without review.
- CI logs preserve command, version, commit, and test group names.

A lint warning may exit 0 without `--lint-fatal`; understand your policy and never call a build "lint clean" when warnings occurred.

### 10.6. Tie Rule Test Coverage to Change Type

| Change | Priority Unit Tests |
|---|---|
| Alert expr/threshold | Below/at/above threshold |
| Alert `for` | First true, before boundary, at boundary, recovery |
| Alert `severity`/`team` | Full `exp_labels` and annotations |
| Recording expr | Exact output labels/values + empty case |
| Recording rate | Counter resets and range sample sufficiency |
| Alert reading recording metric | Group evaluation order/dependency |
| Label/metric rename | Selector compatibility and expected outputs |
| Classic/native histogram migration | Sample types and function expectations |

An alert with **for:3m** is not adequately tested by checking firing at 30 minutes; test immediately before and right at the `for` boundary.

### 10.7. CI Must Also Enforce Non-`promtool` Invariants

**promtool test rules** does not simulate Kubernetes discovery or live exporter scrapes. Add checks for config PRs:

- Render Helm/Operator manifests and validate CRDs with matching tooling.
- Validate metadata labels/namespace selectors.
- Verify expected target coverage and relabel transformations against fixtures.
- Confirm required metrics are not dropped by `metric_relabel_configs`.
- Check `external_labels`/`write_relabel` effects on HA backends.
- Estimate added samples/sec and TSDB head series budgets.

No single `promtool` command covers all of these checks.

### 10.8. Testing Before and After Prometheus Upgrades

Pin **promtool version** to runtime. Before upgrading, run the suite on the new binary while comparing PromQL features, native histogram behavior, YAML schema, and flags. A PASS on an older tool does not prove a newer server interprets fields identically, and vice versa.

### 10.9. Prevent CI from Mutating Production Accidentally

PR-stage CI should:

- Read only sources/fixtures inside the build workspace.
- Hold no unnecessary production write credentials.
- Never invoke `SIGHUP` or `POST /-/reload` during validation.
- Never call admin TSDB APIs.
- Never print secret configs into public diffs/artifacts.
- Never send synthetic bad samples to production remote-write endpoints.

Deployment requires approval and a separate controlled-privilege stage.

### 10.10. Release Audit Trail

~~~text
Repository commit:
Rendered config checksum:
Rules bundle checksum:
Promtool version:
Check config output:
Check rules output:
Unit tests and cases:
Approvals:
Target environment and change ticket:
Canary rollout start UTC:
Canary GO/HOLD/NO-GO:
Remaining waves completion:
Post-deploy verification links:
Rollback artifact and contingency:
~~~

Checksums help prove artifact identity; the loaded config API strips comments/reformats YAML, so compare parsed semantics rather than relying solely on byte-for-byte raw YAML equality.

## 11. Rollback Matched to Change Type

### 11.1. General Rules

Prepare rollback **before** deployment, not hastily after canary metrics vanish. Prepare a **known-good config/rules artifact**, deploy permissions, reload/restart mechanism, independent monitoring, and recovery verification criteria.

~~~text
Rollback ID:
Known-good revision R1:
Current revision R2:
Affected instances/waves:
Trigger/decision maker:
Steps and ownership:
Evidence before/after:
Residual data gaps:
Dependencies to notify:
~~~

### 11.2. Rolling Back YAML Config / Rule Files

On authorized systems:

1. Halt remaining undeployed waves.
2. Select the verified known-good rendered artifact R1, never an untested file.
3. Validate with **promtool check config/check rules** and relevant rule tests.
4. Deliver the artifact back to target instances via GitOps/controller.
5. Trigger reload via the approved workflow.
6. Verify **last reload successful/timestamp**, loaded config, and targets/rules.
7. Maintain canary monitoring until core metrics stabilize.

If reloading R2 failed and Prometheus kept R1 active, avoid blind retries; verify runtime state and fix the broken artifact.

### 11.3. Rollbacks Requiring Restarts

When reverting non-reloadable flags, binaries, container images, or storage settings:

- Pick the known-good image/flags.
- Verify volume/TSDB compatibility and retention impact.
- Restart replicas sequentially per the HA plan.
- Wait for startup/WAL replay and readiness.
- Verify loaded flags/config, rules, and targets.
- Advance to the next replica only after confirming uninterrupted monitoring coverage.

Never roll back Prometheus binaries across incompatible TSDB formats without checking version-specific docs.

### 11.4. Label and Relabel Rollbacks Leave Historical Artifacts

Changing **instance** or metric names creates **new series identities** after cutover. Reverting config switches identity back again: samples already ingested under the new labels are not renamed, nor are dropped samples backfilled.

Check dashboards/rules querying across the transition window. Annotate the cutover timestamp and verify recording rules do not **double-count old and new series** inside range windows.

### 11.5. When a New Alert Rule Pages Erroneously

For bad alert severity/`for`:

1. Protect on-call first: coordinate with owners/incident commander to route notifications properly.
2. Assess blind-spot risk before silencing; avoid broad unscoped silences.
3. Roll back or fix the rule via an approved change.
4. Verify unit test boundaries/labels/annotations.
5. Reload and inspect Rules API/alert state.
6. Confirm Alertmanager notification delivery post-rollback.

Never assume firing alerts clear instantly on reload, because **for**, **keep_firing_for**, rule state, and Alertmanager grouping/silences carry their own timing semantics.

### 11.6. When Metric Relabeling Drops Data

Rolling back the filter lets **future scrapes** capture required metrics again. Samples dropped during R2 stay missing; any backfill/replay from an alternate historical source requires separate engineering and approval. Never inject raw historical data into live production TSDB without checking duplicate/out-of-order/bound rules.

### 11.7. When Canary Causes Cardinality Growth

Instead of merely raising TSDB memory limits, audit new labels for unbounded values, sample/series budgets, and source instrumentation. Rolling back a cardinality-exploding label lets head series decline via staleness/GC/retention, **not** necessarily dropping instantaneously at reload time.

Observe multiple cycles post-rollback and confirm memory/disk stability before resuming waves.

### 11.8. When Remote Write Drops Data

Never assume a local rollback automatically fixes the receiver. For backend HA collisions or dropped labels in `write_relabel`, check sender queues/receiver state, drain backlogs, and query the right tenant. Flipping label mappings while queues hold pending samples can split series across labelsets; sequence the plan explicitly.

### 11.9. Never Roll Back Blindly to a Broken Old Config

If R1 had a security flaw or identity collision and R2 failed for a separate reason, `git revert` to R1 is unsafe. You may need an approved **R1-hotfix** preserving both metric correctness and security. Rollback restores **known-good behavior**, not necessarily exact prior bytes.

### 11.10. Rollback Acceptance

~~~text
All affected instances loaded safe revision:
Target inventory and health restored:
Required business metrics present:
Recording outputs and alerts correct:
No unexpected notification routing:
TSDB/cardinality and queue trends acceptable:
Data gaps and cutover timestamps documented:
Incident/change owner confirmed:
Decision: RESOLVED / DEGRADED / MONITORING:
~~~

Never close an incident merely because the rollback command exited 0. Prove recovery with the same rigor as a promotion gate.

## 12. Runbook When a Deployment Wave Fails

### 12.1. Classify Symptoms

| Symptom | Priority Investigation Path | Do Not Jump to Conclusions |
|---|---|---|
| Reload `successful=0` | Syntax, referenced files, permissions, version | R2 is active |
| Reload `successful=1` yet change unseen | Loaded config, wrong pod, auto-reload timing | Git R2 is loaded |
| Targets drop after target relabel | Regex, SD selectors, Kubernetes roles | Exporter is broken |
| `up=1` yet HTTP metrics vanish | Metric relabel, metric name/labels | Service has zero traffic |
| Scrape duration and samples jump | Cardinality, payload, exporter cost | Just increase timeout |
| Recording output empty | Rule loading, absent input, PromQL labels | True value must be 0 |
| Alert fires early | `for`, `expr`, evaluation interval | Alertmanager is broken |
| Alert fails to notify | Rule firing, routing, silences | PromQL must be wrong |
| TSDB head series surge | Dynamic labels, duplicate targets | Every increase is a bug |
| Local data fine, remote missing | Queue, receiver, write relabel, HA | Scraping must be broken |
| A loaded R2, B still R1 | Revision skew, reloader/controller | Cluster deploy finished |

### 12.2. Step 1 — Halt Rollout and Record Evidence

Pause promotion to subsequent waves and record change ID, UTC timestamp, Prometheus instance, commit/config revision, error class, and owner. Keep a reference R1 replica/cohort intact for comparison if feasible—never blindly roll back the whole fleet on an isolated canary failure.

### 12.3. Step 2 — Check Versions and Loaded Artifacts

- Which `promtool` version ran in CI?
- Which Prometheus version runs on the failing server?
- What are the actual rendered files and mount paths?
- Does the loaded config API reflect R1 or R2?
- Are startup flags and controller/sidecar reload statuses synchronized?

YAML valid on a newer tool may contain fields rejected by an older binary.

### 12.4. Step 3 — Read Reload State

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

If `successful=0`, the new config was not applied. If `successful=1` with an old timestamp, query the config API to check whether R2 is loaded—the reload may have hit another instance.

### 12.5. Step 4 — Distinguish Target Loss from Failed Scrapes

~~~promql
up{job="checkout"} == 0
~~~

finds only present targets with `up=0`. Targets dropped in discovery lose their `up` series. Cross-check expected inventory and Targets API, plus:

~~~promql
absent(up{job="checkout"})
~~~

to detect losing the entire job. To catch losing one of several instances, compare expected sets/counts rather than job-wide `absent`.

### 12.6. Step 5 — Check Mandatory SLI Data

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_request_duration_seconds_count{job="checkout"}
~~~

If `up=1` yet metrics are dropped, check **metric_relabel_configs** and raw `/metrics`. If only one instance/route is missing, compare exact expected dimensions rather than passing because another series with the same name exists.

### 12.7. Step 6 — Check for New Overload

Compare before/after: scrape duration, post-relabel samples, TSDB head series, process CPU/RAM, rule group duration, and remote write queue. If high-cardinality exporters caused the spike, fix labels/source instrumentation within budget instead of simply raising quotas.

### 12.8. Step 7 — Verify Loaded Rules

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/rules'
~~~

If a rule is missing, inspect `rule_files`, mounted rules, controller selectors, and reload status. If present with empty output, inspect input samples, labels, and evaluation errors/missed iterations.

### 12.9. Step 8 — Separate Prometheus Alerts from Alertmanager Delivery

An alert can fire in Prometheus yet stay silent due to routing labels, inhibition, silences, Alertmanager network issues, or receiver errors. Inspect Rules/Alerts APIs and authorized test receivers; never mute all of production Alertmanager to test one rule.

### 12.10. Step 9 — Inspect the Remote Backend When Relevant

If local data is accurate yet Grafana/backends lack data, inspect remote write sender/receiver/tenant, `cluster`/`replica` labels, and HA dedup. Do not blame scraping when local exporters are UP.

### 12.11. Step 10 — Make an Explicit Decision

- **GO:** all relevant guardrails PASS across sufficient observation cycles.
- **HOLD:** missing evidence, insufficient window, or transient API unavailability.
- **NO-GO/ROLLBACK:** missing required metrics/targets, severe rule failures, misrouted paging, broken remote ingestion, or over-budget cardinality.

The owner records the decision and UTC timestamp so the next operator does not mistake HOLD for GO.

### 12.12. Step 11 — Re-Verify After Fix/Rollback

~~~text
Correct revision loaded per affected instance:
Expected targets active and scraping:
Required business metrics with correct labels:
Rule group health and recorded output:
Alert routing and delivery appropriate:
TSDB resource usage within budget:
Remote backlog/receiver status if relevant:
Known historical data gaps documented:
~~~

### 12.13. Step 12 — Write the Post-Incident Conclusion

~~~text
Problem and first bad timestamp:
Affected waves, replicas and metrics:
Change revision and config diff:
Root cause at exact layer:
Before/after evidence:
Action and rollback/fix:
Residual data/alert gaps:
New automated regression guard:
Owner, follow-up due date:
~~~

A conclusion saying "increased timeout" is inadequate if the root cause was exporter cardinality growth or dropped metrics in relabeling.

### 12.14. Never Use Destructive APIs as a Quick Fix

Deleting TSDB/WAL, calling `delete_series`, `clean_tombstones`, or editing blocks does not fix a config still dropping metrics/targets. Any data-mutating operation belongs to its own governed procedure, never a routine config rollback step.

## 13. Case Studies: One Workflow, Multiple Failure Layers

### 13.1. Case A — Target Relabel Drops a Namespace

**Context:** A Kubernetes job scrapes targets across namespaces **payments** and **observability**, total expected=120.

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: 'payments|observability'
    action: keep
~~~

A change narrows the regex to **payments**, assuming another job scrapes `observability`. `promtool check config` PASSES because syntax is valid.

Post-canary:

~~~text
Expected target coverage: 120
Observed target count: 88
up==0 returned: almost none
Dropped/disappeared target count: 32
~~~

**Cause:** 32 targets were dropped at **target discovery/relabeling**, so they never produce `up=0`. **Fix:** NO-GO, reconcile target owner/inventory, restore regex, or confirm the other job truly covers those targets.

**Gate that caught it:** expected inventory + Targets API; a dashboard showing only `up` of the remaining 88 targets would appear green.

### 13.2. Case B — Metric Relabel Drops the Latency Histogram

**Context:** Job `checkout` exposes an HTTP Counter and classic latency histogram for SLO alerts.

A change attempts to cut sample volume:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'http_requests_total|process_.*'
    action: keep
~~~

Syntax is valid, `up=1`, scrape duration normal. Yet **http_request_duration_seconds_bucket**, **_count**, and **_sum** fail to match and are dropped.

~~~text
Before filter: 2,000 samples/scrape
After filter: 1,100 samples/scrape
HTTP latency recording metric: empty
up: 1
~~~

**Gate:** required metrics queries and downstream recording rules. **Fix:** restore needed metrics or run a synchronized, tested instrumentation/rule migration. Lowering sample counts is not a success if it blinds SLO observability.

### 13.3. Case C — Alert `for` Changes While `check rules` Still Passes

Alert **CheckoutTargetDown** previously had **for:5m**, then a commit shrinks it to **for:30s** to speed detection. PromQL stays valid, yet transient single-scrape failures can now page depending on interval/cadence.

Verify:

- Healthy state never fires.
- First failed scrape does not breach `for`.
- Fires precisely at the boundary.
- Recovery clears firing as expected.
- Severity/team annotations and routing stay intentional.

**Note:** setting `for: 30s` does not guarantee 30-second outage detection if `scrape_interval=60s` and `evaluation_interval=1m`. Factor in scheduling cadence.

### 13.4. Case D — Newer `promtool`, Older Server

CI uses a `promtool` version supporting a new field; the canary Prometheus server runs an older binary.

~~~text
CI check config: PASS
Canary reload successful: 0
Last successful reload timestamp: previous release
Loaded configuration: R1
Target graph: looks normal
~~~

A healthy graph **only shows R1 is still running**, not that R2 deployed. **Fix:** enforce version parity, inspect logs/loaded config, and schedule a separate binary upgrade if needed. Never advance waves because "all targets are still UP."

### 13.5. Case E — HA External Labels Changed Asynchronously

Two Prometheus HA replicas scrape the same exporters; A changes its `replica` label while B lags or **write_relabel_configs** drops `replica`. The remote backend sees colliding streams or double-counts two distinct streams.

Local Prometheus keeps `up=1` and healthy rule evaluations. **Mandatory gates** are the remote-write receiver, sender queue, backend HA dedup, and per-tenant query results.

**Fix:** distinct `replica` identities, cluster label contract, and backend-aligned dedup settings. Never drop `replica` for "simplicity" unless the backend uses a dedicated ingest-time HA tracker.

### 13.6. Case F — Cardinality Bloat After Instrumentation Change

An exporter switches `route` labels from normalized **/orders/{id}** to raw paths **/orders/123456**, creating vast distinct label values.

~~~text
Before: 500,000 TSDB head series
After 10 minutes: 850,000 head series
New scrape duration and query time: growing
Config/rule syntax: PASS
~~~

While head series growth is not automatically an error in every case, this signals **likely budget breach** requiring label inspection. **Fix:** roll back instrumentation/fix label schema; never merely raise memory/scrape limits when unbounded labels are the root cause.

### 13.7. Case G — Revision Mounted, Not Yet Reloaded

Kubernetes Secret/ConfigMap volume holds the newly rendered revision and the pipeline reports deploy success, yet the config-reloader sidecar never sent SIGHUP/HTTP reload to the right process.

~~~text
File on disk: R2
prometheus_config_last_reload_successful: 1
last_success_timestamp: from yesterday
/api/v1/status/config: still R1
~~~

**Conclusion:** `successful=1` only proves the prior reload succeeded. **Fix:** investigate reloader/auto-reload, trigger the approved reload mechanism, and verify loaded config before GO.

### 13.8. Case Study Matrix

| Case | Offline Config Check | Unit Rule Test | Mandatory Runtime Gate |
|---|---|---|---|
| A target keep regex | PASS | Can test separate SD fixtures | Expected target count/SD |
| B metric keep filter | PASS | Can test required downstream rules | Metric completeness |
| C `for` duration | PASS | **Essential** boundary tests | Safe firing/routing |
| D binary/schema mismatch | Version mismatch | Does not solve compatibility | Reload state/loaded revision |
| E HA external labels | PASS | Partial label contract test | Backend receiver/dedup |
| F dynamic cardinality | PASS | Partial static fixtures | TSDB series, scrape latency |
| G config unloaded | PASS | PASS on source rules | Loaded config and reload timestamp |

### 13.9. Key Takeaway

**No single command proves a rollout is safe.** One team may only edit rules and need deep unit tests; another modifies target discovery and needs inventory verification; another touches HA remote write and needs receiver checks. Choose **gates matching the affected layers**, while always keeping validation, canarying, loaded revision verification, and rollback readiness.


## 14. Lab: Verifying Changes with Deterministic Data and Timestamps

### 14.1. Lab Conditions

Lab data is **hypothetical** and hand-calculable. Never trigger reloads or test alerts on production without authorization. To test `promtool`, learners create **checkout_rules.yml** and **checkout_test.yml** from Section 4 and run them with the matching binary version.

~~~text
HA instances: prometheus-a / prometheus-b
Known-good revision: R1
Candidate revision: R2
Job checkout: 3 expected static targets
Scrape interval: 30s
Rule evaluation interval: 1m
CheckoutTargetDown: for=3m
Canary instance: prometheus-a before prometheus-b
Required metrics: http_requests_total, HTTP latency histogram
~~~

### 14.2. Exercise 1 — Reload or Restart?

**Prompt:** A PR edits only **metric_relabel_configs**. Should you reload or restart?

**Answer:** Usually YAML reload suffices. Still verify loaded config, required metrics, and runtime outcomes; reload success does not guarantee valid SLO telemetry.

### 14.3. Exercise 2 — Changing a Startup Flag

**Prompt:** A startup flag changed, SIGHUP was sent, yet `status/flags` did not change.

**Answer:** Check whether that option supports reload or requires a **rolling restart**. Never treat SIGHUP as a mechanism for updating startup flags.

### 14.4. Exercise 3 — `check config` PASS

**Prompt:** **promtool check config** PASSES. Does that prove Kubernetes discovery found all targets?

**Answer:** Not yet. Verify SD/relabeling in an environment with cluster credentials and reconcile **Targets API against expected inventory**.

### 14.5. Exercise 4 — `--syntax-only`

**Prompt:** A referenced rule file is missing, yet `check config --syntax-only` PASSES.

**Answer:** `--syntax-only` skips validating referenced files. Release gates must run full checks and verify mounted files and Rules API post-deploy.

### 14.6. Exercise 5 — Lint Warning

**Prompt:** A lint warning printed with exit code 0; CI reported "lint clean."

**Answer:** Incorrect. Capture warnings, define policy, and pass **--lint-fatal** when warnings must block merges/deploys.

### 14.7. Exercise 6 — Expanding `input_series`

**Prompt:** `values='1 0x4 1x4'`, interval 1m—how many samples?

**Answer:** 11 samples: t0=1; t1..5=0; t6..10=1. `x4` means four repetitions **after the initial sample**, not four samples total.

### 14.8. Exercise 7 — Alert `for` Boundary

**Prompt:** `up=0` from t1m through t5m, `for=3m`, evaluated every minute. When does it fire?

**Answer:** **t4m**; pending starting t1m, not yet firing at t3m, and resolved at t6m when `up=1` (assuming no `keep_firing_for`).

### 14.9. Exercise 8 — Recording Sum at t3m

**Prompt:** Counter A grows 120/min, Counter B grows 60/min, both starting at 0. Total at t3m?

**Answer:** 360 + 180 = **540**. With `sum by(job)`, the output labelset keeps `job` and drops `instance`.

### 14.10. Exercise 9 — Recording Sum at t6m

**Prompt:** What is the sum of the two Counters in Exercise 8 at t6m?

**Answer:** 720 + 360 = **1080**. Changing the rule to `sum by(job,instance)` will FAIL a unit test expecting one output series due to altered labels.

### 14.11. Exercise 10 — Observed vs. Expected

**Prompt:** Three targets are expected; only two `up` series remain and both are `up=1`. What is the observed healthy ratio?

**Answer:** **100% of observed (2/2)**, yet coverage is only **66.7% (2/3)**. NO-GO if dropping the third target was unapproved.

### 14.12. Exercise 11 — Target Relabel Drop

**Prompt:** Active targets fell from 120 to 88 after editing a `keep` regex, yet `up==0` is nearly empty.

**Answer:** 32 targets were likely dropped pre-scrape, so they never generate `up=0`. Check Service Discovery/Targets and expected inventory.

### 14.13. Exercise 12 — Metric Filtering Ratio

**Prompt:** Scraped samples = 2000, post metric relabel = 1100. Percentage filtered?

**Answer:** `(2000 − 1100) / 2000 =` **45%**. Check required metric names and labels before GO.

### 14.14. Exercise 13 — Scrape UP While SLO Is Blind

**Prompt:** `up=1`, yet the HTTP latency histogram turned empty after new `metric_relabel_configs`.

**Answer:** NO-GO if the histogram feeds an SLO. Inspect raw `/metrics`, `keep`/`drop` regexes, post-relabel counts, and recording rule inputs.

### 14.15. Exercise 14 — Reload Failed

**Prompt:** File on disk is R2, `successful=0`, dashboards look normal.

**Answer:** R2 was likely **not loaded**; the server still runs R1. Halt waves, inspect logs/version, and check `status/config`.

### 14.16. Exercise 15 — `successful=1` with Stale Timestamp

**Prompt:** `successful=1`, last success timestamp is yesterday, `status/config` still shows R1.

**Answer:** No proof R2 is active. Set **HOLD**, investigate controller/reloader, and GO only after verifying the loaded revision.

### 14.17. Exercise 16 — Readiness 200

**Prompt:** `/-/ready` returns 200 after restarting Prometheus A. Can we immediately restart B?

**Answer:** Insufficient. Readiness indicates the server can serve queries, not that targets, SLO metrics, rules, and HA/remote backends are healthy.

### 14.18. Exercise 17 — Observation Window Too Short

**Prompt:** Scrape interval = 5m; canary was watched for 1 minute with no errors seen.

**Answer:** **HOLD**, as no new scrapes occurred. Size observation by cycle count and detection horizon, not a fixed short timer.

### 14.19. Exercise 18 — Alert `for` Longer Than Canary Window

**Prompt:** Alert `for=30m`, canary observed for 10m with no boundary unit test.

**Answer:** Cannot prove the alert fires properly at minute 30; add deterministic rule tests and appropriate runtime monitoring.

### 14.20. Exercise 19 — Head Series Growth

**Prompt:** TSDB head series rose from 500,000 to 850,000. What is the percentage increase?

**Answer:** `(850,000 − 500,000) / 500,000 =` **70%**. Identify new labels/target growth and check against budgets; never GO on an unexplained guardrail breach.

### 14.21. Exercise 20 — Estimating Ingest Rate

**Prompt:** 100 targets, 2000 post-relabel samples/scrape, interval = 20s.

**Answer:** `100 × 2000 / 20 =` **10,000 samples/s** assuming all scrapes succeed. Not equivalent to app requests/s or TSDB disk bytes.

### 14.22. Exercise 21 — Lengthening Scrape Interval

**Prompt:** Changed 15s → 60s with unchanged samples per scrape. How does daily volume change?

**Answer:** Theoretically drops **4×**, though resolution, detection delay, sample counts inside `rate` windows, and alert cadence also shift and must be checked.

### 14.23. Exercise 22 — Missed Evaluations

**Prompt:** `increase(prometheus_rule_group_iterations_missed_total[10m])` climbs post-deploy.

**Answer:** Rule groups missed evaluation cycles; investigate duration, query cardinality, CPU, and impact on recording/alert outputs—potentially NO-GO.

### 14.24. Exercise 23 — Rule Has Zero Errors Yet Empty Output

**Prompt:** Evaluation failure counter is 0, yet a mandatory recording metric has no series.

**Answer:** Expressions can evaluate cleanly to empty due to missing inputs/labels. Verify exact outputs, required metric contracts, and loaded rules.

### 14.25. Exercise 24 — Severity Changed

**Prompt:** Severity changed from `warning` to `critical`, yet tests check only the PromQL `expr`.

**Answer:** Add expected labels/annotations and test Alertmanager routing via a safe staging/canary receiver.

### 14.26. Exercise 25 — Mixed HA Revisions

**Prompt:** A runs R2, B runs R1, and alert output labels differ. What is the risk?

**Answer:** Alertmanager grouping/dedup may diverge, causing duplicate notifications or misrouting. Test mixed-revision behavior before Wave B.

### 14.27. Exercise 26 — Remote Write Missing Data

**Prompt:** Local Prometheus `up=1`, recording queries complete, yet remote backend lacks metrics.

**Answer:** Inspect sender queue/receiver, `write_relabel`, tenant, external HA labels, and dedup. Local success does not prove remote delivery.

### 14.28. Exercise 27 — Rate Doubled After Changing `replica` Label

**Prompt:** Remote Grafana shows request rate 2× while real traffic is flat.

**Answer:** Queries may be summing two un-deduplicated HA replicas. Check raw series labels and backend HA policy before blaming app traffic.

### 14.29. Exercise 28 — Rollback Does Not Resurrect Dropped Data

**Prompt:** The latency histogram was dropped for 12 minutes. After rollback, are the 12 lost minutes recovered?

**Answer:** No. Uningested data does not reappear; document the data gap and evaluate an approved backfill path only if another source retains history.

### 14.30. Exercise 29 — Rollback Changes Labelset

**Prompt:** R2 changed `instance` labels for 5 minutes before rolling back to R1. Why do range queries show two series groups?

**Answer:** The new labelset created a distinct series identity, leaving old and new samples in separate time windows. Annotate the cutover and check query aggregation/dedup.

### 14.31. Exercise 30 — Missing Loaded Config Evidence

**Prompt:** `status/config` API times out while `/-/healthy` returns 200. Can we auto-GO?

**Answer:** **HOLD**. Healthy 200 does not prove R2 loaded or target/rule/data contracts hold.

### 14.32. Exercise 31 — Prometheus Operator CRD

**Prompt:** Passing `ServiceMonitor` YAML directly to `promtool check config` errors out.

**Answer:** `ServiceMonitor` is a Kubernetes CRD, not native `prometheus.yml`. Validate CRD schemas, then inspect rendered Prometheus config and Targets post-reconciliation.

### 14.33. Exercise 32 — No Release Owner

**Prompt:** CI passes, canary metrics are incomplete, and the owner went off-shift; the pipeline wants to advance the wave.

**Answer:** Hold at **HOLD** until an authorized decision-maker and complete evidence exist. Never let pipelines treat absence of errors as GO.

### 14.34. Exercise 33 — CI vs. Runtime Version Skew

**Prompt:** Newer `promtool` accepts a field, yet the older Prometheus server fails reload.

**Answer:** Establish version parity or upgrade the server binary, inspect loaded config, and roll back. Never blindly delete unknown keys.

### 14.35. Exercise 34 — Known-Good Is Not Always R1

**Prompt:** R2 causes remote backlogs, while prior R1 had an HA label collision bug. Should you blindly revert to R1?

**Answer:** No. Deploy an approved known-good hotfix resolving backlogs without reintroducing the identity collision, gated through approval and canary like a new change.

### 14.36. Practice Report Template

~~~text
Module: OBSERVABILITY_METRICS_PROMETHEUS
Topic: Validating Configuration, Testing Rules, and Rolling Out Sequentially with Verification

Change:
  Change ID and revision:
  Owner and approval:
  Affected config/rules/flags/CRDs:
  Prometheus/promtool version:
  Expected target and SLI contract:

Validation:
  Check config:
  Check rules:
  Test rules:
  Rendered artifact identity:

Rollout:
  Staging result:
  Canary instance and UTC timestamp:
  Loaded config and reload success:
  Expected vs observed targets:
  Required metrics and rule outputs:
  HA, Alertmanager and remote write evidence:
  Wave GO / HOLD / NO-GO decisions:

Rollback:
  Safe known-good revision:
  Trigger and owner:
  Recovery evidence:
  Historical gaps:
  Final PASS / HOLD / FAIL / NOT RUN:
~~~

Hand-calculated outcomes **do not mean `promtool` or deployment tests actually ran**. Without an authorized runner/staging cluster, record **NOT RUN**—never fabricate exit codes or PASS states.

## 15. Acceptance Checklists, Templates, and References

### 15.1. Pre-PR Checklist

- [ ] Change owner, reviewer, approver, and rollback owner assigned?
- [ ] Change classified: scrape/discovery/relabel/rule/TSDB/remote/flags/Operator?
- [ ] Prometheus server, `promtool`, and backend versions known where applicable?
- [ ] Rendered artifact and Git revision/commit clearly identified?
- [ ] Expected target inventory sourced reliably, beyond `count(up)`?
- [ ] Required SLI/SLO metric families and labels listed?
- [ ] Impacts on label identity, HA dedup, and cardinality projected?
- [ ] Baseline window, workload context, and pre-change metrics captured?
- [ ] Scope boundaries across HA replicas/shards/tenants defined?
- [ ] Quantitative GO/HOLD/NO-GO criteria and rollback artifact prepared?

### 15.2. CI and Offline Testing Checklist

- [ ] **promtool --version** logged in CI output?
- [ ] **promtool check config** executed as full check, not only `--syntax-only`?
- [ ] **promtool check rules** run on rendered/deployed rules?
- [ ] Lint warnings handled per policy, using `--lint-fatal` where appropriate?
- [ ] **promtool test rules** tests alert boundaries, recovery, and recording values/labels?
- [ ] `for=3m` (or other `for` durations) tested before, at, and after the boundary?
- [ ] Empty vector and missing metric cases tested where relevant?
- [ ] Rule dependencies on recording outputs tested for group order and cadence?
- [ ] For `ServiceMonitor`/`PrometheusRule` CRDs, Kubernetes schemas and rendered configs validated?
- [ ] Relabel before/after compared across at least two representative sources?
- [ ] Impact on histogram buckets, cardinality, and `sample_limit` evaluated?
- [ ] `--ignore-unknown-fields` avoided so typos are not masked?
- [ ] All validation failures block merge/approval?
- [ ] No unnecessary production write credentials in the PR validation stage?

### 15.3. Wave-by-Wave Rollout Checklist

- [ ] Staging PASSED before production canary?
- [ ] Canary has representative data and independent monitoring?
- [ ] Remaining HA replicas/shards maintain topology-appropriate coverage?
- [ ] Mixed-revision HA behavior tested if A runs R2 and B runs R1?
- [ ] Restart-required changes distinguished from YAML reloads?
- [ ] Reload triggers controlled without auto-reload/sidecar races?
- [ ] `prometheus_config_last_reload_successful` and last success timestamp verified?
- [ ] Loaded config API matches the intended revision?
- [ ] `ready`/`healthy` treated as process signals, not runtime acceptance?
- [ ] Active Targets/SD match expected inventory and target labels?
- [ ] Required business metrics queryable with accurate labelsets?
- [ ] Scrape durations, post-relabel sample counts, and `sample_limit` within bounds?
- [ ] Rule groups loaded cleanly with no new evaluation failures/missed iterations?
- [ ] Alert labels/severity/annotations and delivery path match policy?
- [ ] Remote write backend/tenant/HA dedup checked if affected?
- [ ] TSDB head series, CPU/RAM, and query load within budget?
- [ ] Observation window spans sufficient scrape/rule/evaluation/queue cycles?
- [ ] Each wave has an explicit GO/HOLD/NO-GO decision and evidence?

### 15.4. Rollback and Post-Change Checklist

- [ ] Known-good artifact or safe hotfix ready?
- [ ] Rollback decision owner and communication channel assigned?
- [ ] For YAML/rule rollbacks, reload/loaded config verified afterward?
- [ ] For flag/binary rollbacks, rolling restart and TSDB compatibility plan ready?
- [ ] Target inventory, required metrics, and rule outputs re-verified post-rollback?
- [ ] Historical missing samples from metric relabel drops documented?
- [ ] If labels changed, range queries across cutover and HA dedup checked?
- [ ] Remote queues/receiver errors/backlogs monitored until returning to baseline?
- [ ] TSDB/WAL untouched and admin delete APIs avoided as "quick fixes"?
- [ ] Sufficient post-rollout observation window kept to catch delayed regressions?
- [ ] Change record stores revision, timestamps, approvals, evidence, and residual risks?
- [ ] Post-incident lessons add new tests/invariants to CI?

### 15.5. Gate Evidence Table

| Gate | Storable Evidence | If Missing |
|---|---|---|
| Source revision | Commit/tag + artifact checksum | HOLD |
| Static correctness | `promtool` outputs and version | NO-GO |
| Rule behavior | Test groups/expected-vs-actual | NO-GO if critical rule |
| Config applied | `status/config` + reload self-metrics | HOLD/NO-GO |
| Target coverage | Inventory vs. Targets API | NO-GO if critical missing |
| Metric completeness | Required PromQL selectors | NO-GO if missing SLO input |
| Rule manager | Rules API + failure/missed metrics | HOLD/NO-GO |
| HA/remote storage | Backend queries/queues/dedup | NO-GO when impacted |
| Notifications | Safe route and receiver validation | HOLD/NO-GO when alerting affected |
| Rollback readiness | Known-good artifact and rollout rights | NO-GO before starting |
| Final acceptance | Owner + UTC timestamp and evidence links | Incomplete |

### 15.6. Decision Principle

**Local technical PASS** means configs/commands/tests yielded expected results in the scoped environment. **Production GO** is valid only when live runtime evidence meets guardrails and an authorized owner signs off. **HOLD** is the right decision whenever an essential check cannot be verified, even with clean error logs.

Never turn checklist checkboxes into fake results without executing the corresponding measurements.

### 15.7. Official Prometheus References

1. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML settings, reloads, referenced rule files, and scrape/relabel semantics.
2. [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `check service-discovery`, `--syntax-only`, `--lint-fatal`, `test rules`, `test --junit`.
3. [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `input_series`, `values` notation, `eval_time`, `alert_rule_test`, `promql_expr_test`, and `group_eval_order`.
4. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `rule_groups`, group intervals, recording outputs, missed evaluations, and `query_offset`.
5. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, `keep_firing_for`, labels, and annotations.
6. [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, SIGHUP, and gated `/-/reload`.
7. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `status/config`, `status/flags`, `runtimeinfo`, `targets`, `rules`, `alerts`, `series`, and query endpoints.
8. [Prometheus — Prometheus CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--config.file`, `--config.auto-reload`, `--web.enable-lifecycle`, immutable/process settings, and feature flags.
9. [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): scrape configs, recording rules, and reload workflows.
10. [Prometheus — Relabeling configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): internal labels, keep/drop, `labeldrop`, metric relabeling, and write relabeling.
11. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, labels, selectors, staleness, and lookback.
12. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `rate`, `increase`, `resets`, and time-series functions.
13. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparisons, vector matching, aggregations, set operators.
14. [Prometheus — Metric naming best practices](https://prometheus.io/docs/practices/naming/): recording metric naming, cardinality, and label dimensions.
15. [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): alert ownership, severity, notifications, and metamonitoring.
16. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue backpressure, WAL, remote receivers, and sizing.
17. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB and retention/remote storage concepts.
18. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): version-specific flags requiring pre-rollout compatibility checks.

### 15.8. Deployment Tooling References

19. [Prometheus Operator — Introduction](https://prometheus-operator.dev/docs/getting-started/introduction/): `Prometheus`/`PrometheusRule`/`ServiceMonitor`/`PodMonitor` CRDs and controllers.
20. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): debugging selectors, config generation, and target discovery.
21. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout strategies, availability, and rollout status in Kubernetes.
22. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource/query validation when verifying dashboards post-deploy.
23. [Grafana — Alerting documentation](https://grafana.com/docs/grafana/latest/alerting/): when using Grafana-managed alerting alongside or instead of Prometheus rules, a separate validation path is needed.

**Version Note:** CLI flags, `promtool` options, metric names, and HTTP API fields can vary across Prometheus versions. Links tagged **latest** describe the current release; when operating an older version, consult documentation matching that exact version, running binary, and Prometheus Operator/Helm controller. Never treat command snippets in this lesson as evidence of execution in your workspace or production.

**Conclusion:** A trustworthy Prometheus change workflow is **version-matched config validation → behavioral tests for recording/alerting rules → verification of labels/targets and required metrics → sequential canary rollout with guardrails → confirmation of actual loaded revision → runtime data and alert delivery comparison → evidence-backed GO, HOLD, or rollback**. Valid YAML does not prove metrics are unfiltered, a reload success does not prove rule outputs are sound, and a green dashboard does not prove zero target loss. Only with explicit data contracts, time-pinned testing, accountable approvers, and wave-by-wave verification can a change be considered **deployed with verification**.
