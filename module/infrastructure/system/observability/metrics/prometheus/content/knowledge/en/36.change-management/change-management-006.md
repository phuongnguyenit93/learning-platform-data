# Version Upgrades and Reconciling PromQL, Format, and Feature Flag Changes

**Scenario:** A Prometheus 2.x system scrapes reliably, HTTP error-rate dashboards are stable, and alerting rules are well tested. Operations swaps the image to Prometheus 3.x. Several recording rules begin returning fewer samples, an older exporter flips to `up=0` due to a missing HTTP `Content-Type`, rules matching bucket `le="1"` stop receiving data, and a previously working PromQL function is now experimental. Checking only that the process is `ready` and `promtool check config` passes could trick the team into thinking the upgrade succeeded—while **data semantics and alerts silently changed**.

This lesson belongs to the **Change Management** chapter of `OBSERVABILITY_METRICS_PROMETHEUS`: operating Prometheus from time-series collection, scraping/discovery/relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, remote storage, and performance/cardinality. Its direct focus is **version upgrades and reconciling PromQL, format, and feature flag changes**. `SPECIAL_NOTE` adds no extra constraints.

**Operational Mindset:** An upgrade is not just swapping a binary or image. A new release alters the **contract across producer → scrape/ingest → TSDB → PromQL → recording/alerting rules → API/remote backend → Grafana/Alertmanager**. Consider an upgrade successful only when **syntax, data, semantics, labels, performance, and alert delivery** all meet defined criteria.

> **Version Scope:** Examples specifically compare **Prometheus 2.55 → 3.x** because the official migration guide documents major breaking changes across that boundary. Certain features explicitly cite **3.8**, **3.9**, or other releases. Do not assume all 3.x releases share identical flags, defaults, and storage formats; consult docs for your exact **target tag/binary**. Configurations marked "example" were not executed on production.

## 1. Learning Objectives

After this lesson, you can:

1. Build a **current version → target version** matrix and inventory consumers dependent on Prometheus.
2. Read release notes, migration guides, deprecations, and feature flags instead of looking only at version numbers.
3. Identify PromQL changes around **regexes, lookback/range boundaries, function names, and query flag gating**.
4. Compare changes in **scrape exposition protocol, Content-Type, native/classic histograms, and UTF-8 names**.
5. Reconcile **default flags, removed/renamed flags, YAML config, and process environments**.
6. Distinguish **reloadable config** from **startup flags** requiring process restarts.
7. Test recording/alerting rules, `for` alerts, and labels using `promtool` from the **target binary**.
8. Design canary/shadow queries comparing old/new versions at **identical timestamps and data**.
9. Understand **TSDB/WAL forward/backward compatibility** risks and establish an executable rollback path.
10. Upgrade HA replicas sequentially without losing all alert evaluation/notification at once.
11. Verify remote write/read, OTLP, native histograms, and backend protocol compatibility.
12. Build gates, runbooks, and evidence logs to approve or roll back upgrades.

## 2. Dependency Map for a Prometheus Upgrade

```mermaid
flowchart LR
    SDK["Client libraries / exporters"] --> SCRAPE["Scrape + SD + relabeling"]
    SCRAPE --> TSDB["WAL / Head / TSDB blocks"]
    TSDB --> Q["PromQL engine + HTTP API"]
    Q --> RULES["Recording + Alerting rules"]
    RULES --> AM["Alertmanager + receivers"]
    Q --> G["Grafana / dashboards"]
    TSDB --> RW["Remote write backend"]
    RW --> GLOBAL["Global query / ruler"]
    SDK --> OTLP["OTLP receiver (if used)"]
    OTLP --> TSDB
```

Every arrow is a **contract** that can shift post-upgrade:

| Layer | Contract to Preserve | Example Drift |
|---|---|---|
| Exporter | Format/`Content-Type`/metric name | Legacy exporter returns HTTP 200 yet scrape fails |
| SD/relabel | Target labelset and regex | Regex changes newline matching |
| TSDB | WAL/block format and retention | Older binary cannot read new data |
| PromQL | Selector/function/type semantics | Left-open range drops boundary sample |
| Rules | Output labels, eval timing, health | Alert pending resets / goes no-data |
| HTTP API | Query results/errors/warnings | Client fails to parse histogram response |
| Remote backend | Protobuf format, metadata, dedup | Sender logs errors or drops data |
| Grafana | Query/legend, no-data settings | Panel stays green falsely because No Data coerces to 0 |
| Alertmanager | API v2, routes/receivers | Prometheus fails sending to legacy Alertmanager |

## 3. Defining a Verifiable Change

```text
CHANGE_ID: PROM-UPGRADE-2026-EXAMPLE
SOURCE_VERSION: v2.55.x        (example)
TARGET_VERSION: v3.x.y         (replace with approved tag)
DEPLOYMENT_MODE: Server / Agent
DEPLOYMENT_PLATFORM: systemd / container / Kubernetes
TSDB_STORAGE: persistent volume / ephemeral
PROMQL_CONSUMERS: Grafana, recording rules, alerting rules, API clients
INTEGRATIONS: Alertmanager, remote-write/read, OTLP, federation
FEATURE_FLAGS: old and target exact lists
SUCCESS_BUDGET: scrape coverage, rule failures, data freshness, query parity
ROLLBACK_TARGET: version capable of reading actual TSDB/WAL
OWNER: Observability Team
```

Never write vague goals like "upgrade Prometheus to latest": version tags must be **immutable** for reproducibility and rollback. Pin image digests too if supply-chain policy requires; never use `latest` for critical deployments.

### 3.1. Three Categories of Differences

1. **Breaking:** config invalid, scrape fails, query parse error, or TSDB cannot downgrade.
2. **Behavioral:** query still executes yet outputs differ due to range boundaries/normalization, alert delays, or dedup.
3. **Operational:** performance, resource defaults, log format, lifecycle, HTTP flags, remote queues.

The second group is often the most treacherous because health checks stay **green**; golden queries and output comparisons are essential.

## 4. Establishing a Pre-Change Baseline

From the **current live Prometheus**, capture:

```bash
prometheus --version
promtool --version
prometheus --help
```

Also archive **live startup args**, effective config, rule inventory, target counts, and TSDB/remote state. YAML files in Git may differ from runtime config (rendered ConfigMaps, Helm values, mounted secrets, failed API reloads).

### 4.1. Build and Configuration APIs

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/buildinfo'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/flags'
```

**Execute only against authorized endpoints.** The config API may expose internal addresses and sensitive fields; redact before pasting into tickets. `flags` reports live runtime flags; `config` reports loaded configuration, not replacing disk audits.

### 4.2. Rule and Target Inventory Snapshots

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Record expected `job,instance`, target state, rule `file/group`, recording metric names, alert labels, and Alertmanager endpoints. Never count only `up==1`, as a target **dropped from discovery** loses its `up` series.

### 4.3. Performance and Data Freshness Baselines

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
increase(prometheus_rule_evaluation_failures_total[30m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[30m])
```

```promql
time() - timestamp(up{job="prometheus"})
```

**Never compare an off-peak instant number** against peak-hour targets: capture a representative load window and note seasonality/traffic patterns.

## 5. Locking Authoritative Sources for the Upgrade

Order of precedence for verifying compatibility:

1. **Release notes for the exact target tag** and all intermediate tags.
2. **Migration guides** for relevant major/minor boundaries.
3. **Configuration reference** and **feature flags** for the exact tag.
4. **Versioned PromQL docs**/API stability docs and unit tests.
5. **Client/receiver compatibility docs** (Alertmanager, Thanos, Cortex, Mimir, VictoriaMetrics, Grafana/OTel) for systems actually in use.
6. Tests and logs in your own staging/canary.

**Never read a `latest` page and project it backward onto an older version.** On Prometheus docs, `latest` reflects the current contract, whereas 2.x may lack fields or carry different defaults.

### 5.1. Change Matrix to Prepare

| Change | Affected Versions | Impacted Query/Config | Owner | Test | Risk |
|---|---|---|---|---|---|
| Left-open range | 2.x→3.x | `rate`/`count_over_time`, subqueries | SLO | Golden queries | High |
| Regex newline | 2.x→3.x | Label matchers, relabel | Platform | Selector tests | Medium |
| Content-Type header | 2.x→3.x | Legacy exporter scrapes | Service | HTTP scrape | High |
| `le`/`quantile` normalize | 2.x→3.x | Histogram alerts | Observability | Query parity | High |
| TSDB downgrade floor | 2.x→3.x | Persistent data | SRE | Rollback drill | Critical |
| Native histogram controls | 3.8/3.9 | Scrape/remote write | Observability | Type tests | High |
| Experimental PromQL function | Tag-dependent | Rule parse/runtime | Query owner | Binary-specific tests | High |

Assign risk by **production impact**, not just changelog "breaking" labels. A log-format change can blind incident triage if parsers depend on old keys; an `le` change can silence latency alerts.

## 6. PromQL Range Selector Boundary Changes in 3.x

In Prometheus 3, **range selectors and lookback use left-open, right-closed bounds**: `metric[5m]` at timestamp `T` selects samples in **(T−5m, T]**. Prior to Prometheus 3, samples sitting right on the left boundary could be included, especially when scrape, query step, and window aligned.

Example samples:

```text
t=0m  0
t=1m  60
t=2m  120
t=3m  180
t=4m  240
t=5m  300
```

At T=5m:

```promql
count_over_time(demo_requests_total[5m])
```

- With v3's left-open boundary, the result is **5 samples** (t=1,2,3,4,5).
- In some v2 left-closed boundary cases, **6 samples** could appear when t=0 sat on the boundary.
- With `[6m]` at T=5m, all six samples fall inside the window, though exact evaluation times must be tested.

### 6.1. Subtle Subquery Pitfall

```promql
rate(
  (sum by (job) (some_gauge))[1m:1m]
)
```

This illustrates **query shape on a short window**, not a proper rate formula for Gauges. With 1m subquery resolution and a 1m range, v3 may yield only **one** point due to left-open bounds; since `rate` needs at least two samples, it **returns empty**. In v2 with identical alignment, two points could occur.

When a business need legitimately requires rate-of-change on an aggregated Counter-semantic series, **pick a window holding at least two points** under real cadence (e.g., `[2m:1m]` holds two aligned points). Never apply a blanket "change every `[1m]` to `[2m]`" rule without reviewing meaning and coverage.

### 6.2. New Testing Rules

- Add tests with samples **sitting exactly on the left boundary**.
- Add off-boundary tests (e.g., evaluation timestamps between scrapes).
- Test one sample, two samples, and missing samples.
- For `rate`/`increase`, test Counter resets/extrapolation, not just sample counts.
- For `for` alerts, confirm expressions do not turn empty post-upgrade.

**Risk:** a recording rule turns empty, silently blinding downstream alerts despite valid syntax.

## 7. PromQL: Regex Dot Can Match Newlines Post-Upgrade

In Prometheus 3, regex label matchers using `.` also match newline characters. For example, `.*` previously did not match newline-containing values in v2 under older Go RE2 semantics, whereas v3 can match them.

```promql
http_requests_total{route=~"foo.*bar"}
```

When a label value contains `foo` + newline + `bar`, v3 may select that series. If business logic must **exclude newlines**, write:

```promql
http_requests_total{route=~"foo[^\\n]*bar"}
```

Here `[^\\n]` expresses "excluding newline" with PromQL string escaping; verify with real label values and proper escaping. Never rewrite every `.` blindly without checking matcher intent.

### 7.1. Impact on Relabeling

Beyond PromQL: regexes in `relabel_configs` or `metric_relabel_configs` undergo the same matching shift. An exporter label containing a newline can suddenly match `keep`/`drop`, altering which targets or series are retained.

### 7.2. Regex Matchers Are Anchored

Prometheus regex matchers and relabeling are typically **fully anchored** in context. `job=~"api"` does not act as a substring contains match; never blindly pad with `.*`, as `.*` matches empty values and can inflate cardinality.

### 7.3. Investigation Query

```promql
count by (job, namespace) (
  http_requests_total{route=~".*"}
)
```

Avoid running broad regexes across an entire huge TSDB. Scope by `job`/`cluster`, compare matched series counts between old/new versions on **identical data**, and check for actual newline-containing labels. This is a behavioral shift that produces no query execution error.

## 8. PromQL: `holt_winters` Renamed and Moved Behind Experimental

A transition noted in the v3 guide:

```promql
# Old style in v2.x:
holt_winters(node_memory_MemAvailable_bytes[2h], 0.1, 0.3)
```

```promql
# In v3 supporting the experimental function:
double_exponential_smoothing(
  node_memory_MemAvailable_bytes[2h],
  0.1,
  0.3
)
```

The new function sits behind `--enable-feature=promql-experimental-functions`. Therefore, **renaming the function without enabling the flag** breaks queries/rules; enabling the flag without updating the old name also fails.

### 8.1. Consequence for Recording Rules

A rule using an experimental function can fail `promtool check rules` on the new binary if **the CLI tool also lacks the matching feature flag**; meanwhile Prometheus runtime may differ if flags diverge. Validate using the **same tag and feature assumptions** and run real expression tests.

### 8.2. Avoid Experimental Functions in Critical Alerts Without Stability Review

Experimental functions may change name/syntax/semantics or be removed later. When adopting them, pin versions, establish **golden data fixtures** proving outputs, and record owners, risks, and alternatives. Never treat `--enable-feature=...` as an API stability promise.

### 8.3. Never Guess the Full Experimental Function List

Flag and function lists evolve per release. Check `prometheus --help`, `promtool --help`, and target-tag docs. If the target release promoted a function to stable or renamed it, update your matrix rather than treating v3.0 guidance as permanent truth.

## 9. PromQL: Metric Name Removal Changes and New Flags

Certain releases provide `--enable-feature=promql-delayed-name-removal`. When enabled, PromQL delays dropping `__name__` until the end of evaluation in certain functions/operators instead of dropping it early. This reduces `vector cannot contain metrics with the same labelset` errors and allows metric-name manipulation in certain expressions.

```promql
rate({job="api",__name__=~".*_total"}[5m])
```

This selects multiple metric names in one selector; **do not assume** output labelsets and collision behavior stay identical across flags. Distinct raw Counters sharing identical regular labels can collide in the result labelset if names are stripped too early.

### 9.1. When Manipulating `__name__`, Test on Both Engines

Tests must record:

- Input metric names (multiple metrics sharing regular labels).
- Full expression.
- Outputs/labelsets under old vs. new flags.
- Any collisions, empty vectors, or errors.
- Whether consumers require the metric name in output or a recording rule assigns a new name.

**Never flip the flag just to silence one dashboard error** without checking all other recording rules. It can alter semantics for queries relying on `__name__` grouping or label manipulation.

## 10. UTF-8 Metric and Label Names: 3.x Expands Support

Prometheus 3 supports UTF-8 characters in metric and label names. Previously, the "legacy" character set consisted mainly of ASCII letters, digits, underscores, and colons in metric names. This affects:

- Exporter exposition format / content negotiation.
- Ingestion-time metric name validation.
- PromQL parser/selectors.
- Remote Write receivers and downstream query backends.
- OTel resource attribute mappings.

### 10.1. Querying Metrics with Dots or UTF-8 Characters

```promql
{"http.server.request.duration"}
```

Or via `__name__` selector:

```promql
{__name__="http.server.request.duration"}
```

Label names incompatible with unquoted legacy syntax may require quotes inside extended selector braces:

```promql
{"http.server.request.duration", "service.name"="checkout"}
```

**Avoid copying into production rules before verifying your tag's parser/features.** Some releases offer a feature flag for unquoted UTF-8 names; quoted brace syntax is designed for interoperability and reduced ambiguity.

### 10.2. Keep Legacy Validation If Ecosystem Lags

```yaml
global:
  metric_name_validation_scheme: legacy
```

The v3 guide documents setting validation schemes to enforce legacy metric/label naming, with per-scrape overrides where supported. However, **validation ≠ translation**: rejecting a new name does not automatically translate it into a compliant old name.

### 10.3. Upgrading to 3.x Does Not Automatically Rename Existing Metrics

Actual names still depend on client libraries, exporter escaping/`Accept` negotiation, OTLP translation strategies, metric relabeling, and downstream systems. An exporter emitting `http_requests_total` continues emitting that legacy name. Compare **series counts per metric name** rather than assuming the whole fleet flipped to UTF-8.

## 11. UTF-8 Content Negotiation and Avoiding Double Naming

In newer ecosystems, scrapers can send `Accept` headers with `escaping=allow-utf-8` to request native UTF-8 names. Without that negotiation, exporters may emit underscore-escaped or alternate forms.

Suppose a producer originates:

```text
http.server.request.duration
```

If one backend ingests `http_server_request_duration` while a newer backend ingests `http.server.request.duration`, they become **two distinct time series names**, not a random query glitch. Define a canonical naming policy for multi-cluster setups and migration windows.

### 11.1. Comparing Before and After Mappings

| Input Name | Hypothetical Legacy Translation | UTF-8 / No-Translation |
|---|---|---|
| `http.server.requests` | `http_server_requests` | `http.server.requests` |
| `service.name` label | `service_name` | `service.name` |
| `my_metric_total` | `my_metric_total` | `my_metric_total` |

**These variants are illustrative possibilities**, not claims that every exporter/OTel SDK uses identical translation schemes. Negotiation parameters such as `underscores`, `dots`, or `values` behave differently; inspect actual exporter responses.

### 11.2. Avoid Automatically Creating Two Recording Names for One Event

If both legacy and UTF-8 names coexist during transition, never sum the same logical event twice inside one SLO denominator. Create **distinctly named** shadow queries/recording outputs for comparison before cutting over consumers. Document clearly which one is authoritative for alerting.

## 12. UTF-8 Parser Flags Differ from Ingest Validation

A feature flag such as `--enable-feature=promql-unquoted-utf8-names` in supporting releases permits certain unquoted UTF-8/dotted names in queries:

```promql
http.server.requests{service.name="api"}
```

However:

- Ingestion validation scheme controls which names are accepted at ingest.
- Exposition negotiation controls which encoding producers send.
- PromQL parsing flags control **query syntax**.
- Remote storage/query engines must support full names end-to-end.

Never equate "Prometheus ingested UTF-8" with "all legacy Grafana/PromQL expressions still work." During canary, check client queries, recording expressions, labels, and dashboard aliases.

## 13. Stricter Scrape `Content-Type` Enforcement in Prometheus 3

A major breaking change: Prometheus v3 requires scrape responses to carry a valid, recognized `Content-Type` header matching the exposition protocol. Prometheus v2 had implicit fallbacks to Prometheus text exposition when headers were missing or unrecognized; v3 can **fail the scrape** even when HTTP returns 200.

### 13.1. Check Endpoints Pre-Upgrade

```bash
curl --silent --show-error --head \
  'http://exporter-lab:9100/metrics'
```

Because some exporters **do not support HTTP HEAD**, GET with response headers (without leaking secrets) is safer:

```bash
curl --silent --show-error --include \
  'http://exporter-lab:9100/metrics'
```

Supported `Content-Type` values listed in the migration guide include supported Prometheus text protocol versions, OpenMetrics text, and protobuf MetricFamily. Check exact names and versions in the **migration guide** rather than guessing "text/plain is enough" when versions/formats mismatch.

### 13.2. Prioritized Remediation

1. **Fix the exporter** to return the exact `Content-Type` matching its emitted payload.
2. Upgrade the client library/exporter if outdated instead of rewriting payload headers in a proxy.
3. If the exporter truly cannot be patched yet, set `fallback_scrape_protocol` on the scrape job **when supported by the target release**, specifying the payload's true protocol.

Example **only when the endpoint actually serves Prometheus text 0.0.4** without the header:

```yaml
scrape_configs:
  - job_name: legacy-exporter
    static_configs:
      - targets: ["legacy-exporter:9100"]
    fallback_scrape_protocol: PrometheusText0.0.4
```

**Never apply a fallback to an endpoint emitting OpenMetrics or protobuf without inspecting the payload.** Fallbacks are temporary compatibility bridges; they do not repair malformed samples or cardinality/metric name errors.

### 13.3. Related Symptoms with Distinct Root Causes

| Symptom | Likely Cause | Where to Inspect |
|---|---|---|
| HTTP 200 yet `up=0` | Missing/unrecognized `Content-Type` | Scrape logs / Targets page |
| HTTP 200 and `up=1`, yet metrics missing | Metric relabeling/format/labels | `/metrics` and raw queries |
| HTTP 401/403 | Auth/TLS/proxy | Scrape config/credentials |
| HTTP 404 | Wrong `metrics_path` | Target URL |
| `sample_limit` exceeded | Ingestion cap reached | Scrape logs/metrics |

If a 2.x→3.x upgrade turns many exporters `up=0` simultaneously, check `Content-Type` **early** instead of just bumping `scrape_timeout`.

## 14. `le` and `quantile` Labels Normalized at Ingestion

In Prometheus 3, classic histogram `le` values and summary `quantile` values are normalized into canonical float representations at ingestion. For example:

```text
Before (protocol-dependent): le="1"
After v3:                    le="1.0"
```

This is a **label value change**, so **series identity changes**. Queries pinning the old string can return empty:

```promql
# May stop matching v3 series:
http_request_duration_seconds_bucket{le="1"}
```

Updated query:

```promql
http_request_duration_seconds_bucket{le="1.0"}
```

### 14.1. Standard `histogram_quantile` Usually Avoids Pinning `le="1"`

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This uses **all buckets** and groups by `le`; if bucket schemas align, it tolerates string reformatting of `le` far better than single-bucket selectors. Still, across windows **spanning the migration timestamp**, old and new `le` series may coexist/shift labelsets, so test against historical data.

### 14.2. Places to Audit for Regex/Exact Matching

- Alerting rules pinning `le="1"` or `quantile="0.5"`.
- Dashboard variable filters and panel queries.
- Recording rule outputs grouped by `le`.
- Unit tests asserting expected labels `le="1"`.
- Remote backends/analytics expecting stable series identities.

**Never quick-fix with `le=~"1.*"`**, which matches `1.0`, `10`, and `1.5`. Match only exact boundaries per your data contract.

### 14.3. Metric Relabeling to Retain Old Formatting Is Conditional

The migration guide notes `metric_relabel_configs` techniques to preserve legacy formatting, yet this requires checking exact regex/capture groups and histogram cardinality impact. Prefer **migrating consumers to the normalized format** where possible; retain legacy formatting only for metrics strictly requiring bridge compatibility with testing.

## 15. Default Target Address/Port Changes in v3

Several v2 flags governing automatic addition of default scheme scrape ports were folded into v3 behavior. V3 **no longer automatically appends default ports** to target labels/addresses when the configured URL omits a port.

### 15.1. Why Graphs Suddenly Split Series

Pre-upgrade:

```text
up{job="web",instance="example.internal:443"} 1
```

Post-upgrade may emit:

```text
up{job="web",instance="example.internal"} 1
```

If target configs/discovery omit explicit ports, the `instance` label changes, creating a new series and breaking rules pinned to the old `instance`. This is an **identity change**, not necessarily a target outage.

### 15.2. Prevention

Declare explicit ports whenever endpoint/protocol stability matters (e.g., `example.internal:443`), or normalize target labels deliberately. Never use relabel regexes to strip all ports if two instances on different ports would collide onto the same labelset.

### 15.3. Check SD on Dynamic Workloads

With Kubernetes SD, port/endpoint metadata can shift across Service/Pod rollouts. Compare `/api/v1/targets`, `instance` labels, post-relabel `__address__`, and raw `up`; `promtool check config` cannot verify runtime target inventories.

## 16. Alertmanager API v1 Is No Longer Supported in Prometheus 3

The v3 migration guide states Prometheus no longer supports Alertmanager **v1 API**; Alertmanager must support **v2 API**.

Example target configuration:

```yaml
alerting:
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager.internal:9093
```

### 16.1. Changing YAML to `v2` Is Not Enough

- Confirm the target Alertmanager binary/version supports API v2.
- Check networking/TLS/auth/`route_prefix`/reverse proxies.
- Test a sandbox alert from Prometheus through Alertmanager to a receiver.
- Inspect `/api/v1/alertmanagers` on Prometheus for discovered Alertmanagers.
- Monitor failed/dropped/retried notifications on both Prometheus and Alertmanager.

A rule can be `firing` in Prometheus while notifications never arrive if Alertmanager API compatibility fails. **Rule engine health and alert delivery are two independent layers.**

### 16.2. HA and Deduplication

While rolling-upgrading two Prometheus replicas, both instances may briefly evaluate rules under slightly differing semantics. Alertmanager deduplicates when alert labels/identities match; if external labels or `alert_relabel_configs` shift, **two distinct alert instances** can cause duplicate pages. Audit `cluster,alertname,service,severity` and replica label policies.

## 17. v2 Flags Replaced by Built-In Behavior or New Flags in v3

Changes explicitly documented in the migration guide include:

| Legacy Flag / Feature | Meaning in v3 | Action |
|---|---|---|
| `promql-at-modifier` | Built-in behavior | Remove old flag from `--enable-feature` |
| `promql-negative-offset` | Built-in behavior | Re-verify tests using negative offsets |
| `new-service-discovery-manager` | Built-in behavior | Verify target inventory |
| `expand-external-labels` | Built-in behavior | Check env vars when expanding labels |
| `no-default-scrape-port` | Built-in behavior | Check `instance`/address labels |
| `agent` feature | Agent mode uses `--agent` | Update startup args per binary |
| `remote-write-receiver` feature | Uses `--web.enable-remote-write-receiver` | Update startup args and auth/security |
| `auto-gomemlimit` | v3 applies automatic memory-limit behavior | Check quotas/container limits |
| `auto-gomaxprocs` | v3 applies automatic CPU quota behavior | Compare CPU/tuning vs. baseline |

Depending on release, an old flag may emit a deprecation warning or become a **no-op** rather than failing startup. **Never treat an "ignored" warning as evidence the feature is active.**

### 17.1. External Labels Using Environment Variables

Example configuration:

```yaml
global:
  external_labels:
    cluster: "prod-eu"
    replica: "a"
```

If actual config references env vars, v3 behavior expands label values from the **process runtime environment**, where missing vars render empty and `$` follows specific escaping rules. Verify resolved labels at remote write/Alertmanager before rollout; never print secrets to logs to debug interpolation.

### 17.2. Preserve HA Identity

Two Prometheus replicas sending remote write need consistent `external_labels` matching backend HA dedup. If env expansion turns `replica` empty on one node, the global backend suffers duplicates, out-of-order errors, or double counting. Cross-check runtime env, flags, config, and remote backend contracts on every replica.

## 18. CPU/Memory Defaults Are Also Operational Changes

Prometheus v3 adjusts `GOMEMLIMIT` and `GOMAXPROCS` behaviors using container memory/CPU quotas (per migration guide). This can alter CPU usage, GC frequency, and query latency upon upgrade—especially if the process previously ignored container limits.

### 18.1. Verification Queries

```promql
process_resident_memory_bytes
```

```promql
rate(process_cpu_seconds_total[5m])
```

```promql
go_memstats_heap_alloc_bytes
```

Also watch CPU throttling, `OOMKilled`, TSDB head series, and rule evaluation duration using exact metrics from your running version. Some Go runtime metrics rename/deprecate across Go/Prometheus exporter releases, so dashboards should verify metric availability.

### 18.2. Do Not Immediately Disable Defaults to "Match v2"

If GC load shifts, compare resource limits, memory pressure, traffic, query concurrency, and `GOGC`/`GOMEMLIMIT`. Override defaults only with flags/env **supported by the target binary**, backed by benchmarks and rollback. Blindly raising CPU concurrency can worsen TSDB/query contention.

## 19. Log Format and Log-Dependent Analytics Pipelines

Prometheus 3 switches logging to `log/slog`, altering log entry formats and field names compared to v2 releases.

Consequences:

- Grok/parser rules matching `caller=` or `ts=` may stop matching.
- Log severity strings may follow new conventions.
- Dashboards tracking "scrape failure count from logs" may drop to 0 **because the parser broke**, not because errors vanished.
- Security/audit queries may silently miss events.

### 19.1. Test the Canary Log Pipeline

Route canary logs through your ingestion pipeline, trigger a controlled config validation error in staging, and verify parsers extract `time`/`level`/`source`/`msg` and alert logs. Never swap production log parsers before accounting for mixed old/new versions during rolling upgrades.

### 19.2. Decouple Structured Logs from Raw Text Matching

Prefer version-aware field mappings and stable error classifications at the dashboard layer rather than hardcoding raw log lines. Retain raw logs long enough for investigation if parsers lag.

## 20. Native Histograms: Feature Flags Can Become No-Ops

Native histograms were experimentally gated in v2 under `--enable-feature=native-histograms`. Per official documentation:

- Starting in **Prometheus 3.8**, native histograms are stable, yet **scraping native histograms must be enabled** via `scrape_native_histograms`.
- In 3.8, the old flag still defaulted `scrape_native_histograms` to true in certain compatibility cases.
- Starting in **3.9**, `--enable-feature=native-histograms` becomes a **no-op**; scraping native histograms requires explicit configuration.

Thus, keeping the old CLI flag without startup errors **does not prove** native samples are still ingested.

### 20.1. Explicit Configuration Example in Supporting Releases

```yaml
global:
  scrape_interval: 15s
  scrape_native_histograms: false

scrape_configs:
  - job_name: native-hist-canary
    scrape_native_histograms: true
    static_configs:
      - targets: ["histogram-canary:8080"]
```

This enables **native histograms only for the canary job**, not globally. Expand only after verifying receiver/query backend compatibility; check `global` and `scrape_config` fields for your exact target version.

### 20.2. Classic vs. Native Series Inventories Differ

Classic histograms emit `_bucket{le=...}`, `_sum`, and `_count`; native histograms store distributions in a single sample per series. Depending on `scrape_native_histograms` and `always_scrape_classic_histograms`, series counts and metric names shift, impacting `_bucket`-based dashboards.

```promql
# Classic:
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Native (when native histogram samples exist):
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Never swap expressions mechanically:** verify sample types, bucket bounds/schemas, units, reset semantics, API warnings, and quantile outputs on calculable test data.

### 20.3. Check Remote Write Too

If native histograms ingest locally while the remote backend rejects or drops them, Grafana querying the remote backend shows No Data even while local queries work. Inspect `send_native_histograms` (or protobuf v2 behavior), receiver capabilities, and dropped/retried sample counts.

### 20.4. Do Not Pass v3.8 Configs to Older Binaries

`promtool check config` on an older binary rejects `scrape_native_histograms` if unsupported. Version config files or template per deployment; never force older parsers to ignore unknown fields in production just to "share one YAML."

## 21. Sample Type Changes Affect PromQL Math

A native histogram is not a standard float Counter:

- `rate`/`increase` handle Counter native histograms under supported syntax.
- A range mixing float and native histogram samples can cause functions to **drop elements** with warnings.
- Certain binary operators between floats and native histograms are invalid.
- Incompatible bucket schemas can produce unexpected aggregation results.

### 21.1. Histogram Golden Queries

```promql
count({__name__="http_request_duration_seconds_bucket"})
```

```promql
count({__name__="http_request_duration_seconds"})
```

```promql
histogram_quantile(
  0.9,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[10m])
  )
)
```

```promql
histogram_quantile(
  0.9,
  sum by (cluster, service) (
    rate(http_request_duration_seconds[10m])
  )
)
```

Pick queries that actually **exist** in your deployment; the two `count` queries count **series names** only, without proving native vs. float sample types. Cross-check JSON metadata APIs, `HELP`/`TYPE`, warnings, and exporter sources.

### 21.2. Never Compare p95 with Zero Tolerance

Classic and native histograms use different bucket models, so quantile estimates differ even at identical real latency. Standardize **seconds units**, input distributions, and SLO-justified tolerances rather than requiring "PASS only if float bits match identically."

### 21.3. Notes When Changing Remote Backend Storage

Remote Write 1.0 and 2.0 carry metadata and native histograms differently; a receiver may lack Native Histogram or new-schema support. Verify the full pipeline before enabling native scrapes, especially when long-term storage is the sole source of historical reporting.

## 22. Remote Write 1.0 and 2.0 Do Not Use the Same Payload

Prometheus supports legacy protobuf message `prometheus.WriteRequest` (Remote Write 1.0) and `io.prometheus.write.v2.Request` (Remote Write 2.0, version-dependent). v2 improves efficiency and carries metadata, start timestamps, and native histograms under a distinct contract.

### 22.1. Intentional Example Configuration

```yaml
remote_write:
  - url: https://metrics-receiver.example.invalid/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
    # Other settings omitted for lab focus.
```

**Do not deploy this before verifying the receiver.** The example URL points nowhere real, and `protobuf_message` may not exist in older binaries. Many backends accept only `prometheus.WriteRequest` or require a separate API endpoint.

### 22.2. Compatibility Matrix

| Sender | Receiver | Conclusion |
|---|---|---|
| RW1 payload | RW1 only | Works if auth/schema match |
| RW2 payload | Supports RW2 | Test metadata, exemplars/native histograms |
| RW2 payload | RW1 only | Request rejected / data dropped |
| RW1 payload | Supports both | May still miss RW2 metadata/features |

Look beyond HTTP 200: check **ingested series/sample counts** and real queries on the receiver. Receivers can return partial success or handle payloads unexpectedly; inspect spec-defined response headers/metrics and producer queue metrics.

### 22.3. Roll Out Remote Protocols Independently

Never simultaneously change Prometheus major version, remote protobuf message, authentication, and the entire receiver cluster. Each independent change needs:

- Target receiver version/capabilities.
- Sender queue/retries/dropped-samples baseline.
- Single canary sender (avoid double-sending if backend lacks dedup).
- Backend sample freshness and metadata readback.
- Rollback protobuf setting if the receiver proves incompatible.

## 23. Remote Write 2.0: Check Partial Responses

In Remote Write, an HTTP response is not strictly "all-or-nothing" functionally; receiver behavior can report counts of written samples alongside schema/error details, and implementations may support subsets.

### 23.1. Operational Checks

```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_failed_samples_total[5m])
```

```promql
rate(prometheus_remote_storage_dropped_samples_total[5m])
```

```promql
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Names/labels may vary by version.** Verify actual `HELP`/`TYPE` and queue labels (`remote_name`/`url`), never treating an absent metric family as zero. Receivers also need independent monitoring for ingested/dropped/out-of-order samples.

### 23.2. Never Blindly Increase Retry Budgets

If a receiver rejects an RW2 payload as unsupported, increasing `queue_config.max_shards` or retries will not make the payload valid; it only inflates memory/WAL backlogs. Distinguish **permanent protocol incompatibility** from **transient 429/5xx** per target-version retry policy.

## 24. OTLP Receiver: Ingestion Path and Translation Strategy

Prometheus can accept OTLP metrics (version/flag dependent), e.g., at `/api/v1/otlp/v1/metrics` when enabled. However, **metric name translation**, resource attribute promotion, and temporality can change across releases.

### 24.1. Source Mapping Check Example

```text
OTLP source:
  metric = http.server.request.duration
  resource = service.name=checkout, k8s.namespace.name=shop

Prometheus query:
  may be http_server_request_duration_seconds_*
  or UTF-8/OTel name depending on translation strategy
```

Never claim one naming pattern is universal. When changing `otlp.translation_strategy`, verify actual label names, unit suffixes, metric types, and recording rules/alerts.

### 24.2. Delta vs. Cumulative Temporality

PromQL `rate` and `increase` for Counters expect **cumulative** samples. If a receiver stores **delta** samples without converting to cumulative, existing `rate(counter[5m])` expressions misbehave. Some releases provide experimental flags for delta→cumulative conversion or native delta ingestion.

Distinguish:

1. Cumulative OTLP metrics handled compatibly with Prometheus Counters.
2. Delta OTLP converted to cumulative in a stateful receiver.
3. Delta samples stored under native delta semantics behind an experimental feature.

Never enable mutually exclusive delta conversion and native delta flags simultaneously if docs forbid it. With in-memory conversion state, receiver restarts can trigger synthetic Counter resets; test across restarts.

### 24.3. Verify Counts with Known Input Events

Send a known total count of events in lab, checking receiver output, Counter reset behavior, labels, start timestamps, and remote-write readback. Never stop at OTLP HTTP 200; ingestion succeeds even when a **changed translated name** leaves legacy SLO queries empty.

## 25. Inventory Experimental Features per Version

Feature flags can alter:

| Category | Example Flags | Risk |
|---|---|---|
| Experimental PromQL | `promql-experimental-functions` | Function names/semantics shift |
| Metric query syntax | `promql-unquoted-utf8-names` | Parser/query portability |
| Metric name removal | `promql-delayed-name-removal` | Result labelset collisions/behavior |
| Native histograms (by release) | `native-histograms` and `scrape_native_histograms` | Flag becomes no-op, samples skipped |
| Start timestamps | `st-storage`, `use-start-timestamps` | WAL/TSDB compatibility, rate semantics |
| OTLP delta | `otlp-deltatocumulative`, `otlp-native-delta-ingestion` | Temporality and state resets |
| Binary fill modifiers | `promql-binop-fill-modifiers` | No Data filled, semantics shift |

**Never treat this table as exhaustive or enabled by default.** Verify exact flag names, first-supported versions, maturity (experimental/stable/deprecated/no-op), defaults, and conflicts in docs for your exact tag.

### 25.1. Checking Actual Startup Args

```bash
prometheus --version
prometheus --help
```

If an experimental flag does not appear in the target binary's `--help`, do not use it. If present yet turned no-op, check **actual behavioral metrics**; log warnings and feature docs dictate whether to drop the flag.

### 25.2. Run Golden Tests Both Enabled and Disabled

If a function/query requires a feature flag, maintain at least two tests: a negative case with the flag off (confirming rejection if documented) and a positive case with it on (verifying output). Never toggle flags in production solely from parser passes without output comparison.

### 25.3. Storage Flags Cannot Roll Back Like PromQL Flags

Features like `st-storage` in current docs introduce specialized WAL records/chunk encodings carrying version-read floors. Flags affecting **on-disk data** cannot be toggled off arbitrarily for a binary downgrade.

## 26. Storage Compatibility: Rollback Is Not Always Just Swapping the Old Binary

An upgrade can change TSDB index, chunk, WAL, or metadata formats. From the **Prometheus 3.0** migration guide:

- TSDB changes landed in **Prometheus 2.55** in preparation for v3.
- TSDB data written by Prometheus v3 **can be read only by v2.55 or newer** under this compatibility contract; never assume v2.54 or older can safely open it.
- Storage features introduced **after v3.0** can write WAL records/chunk formats with **higher version floors**, so "v2.55 reads v3.0 data" **is not guaranteed** for every v3.x release and every feature.

### 26.1. Rollback Risk Example

```text
Before:
  prometheus-2.54 → PV/data
Upgrade:
  prometheus-3.10 → same PV/data
Broken rollback:
  prometheus-2.54 → same PV/data
```

If the older binary cannot read the TSDB format, startup fails or data corrupts. **Never delete WAL/blocks to force startup** without a clear data-recovery decision, as monitoring history is destroyed.

### 26.2. The v2.55 Intermediate Milestone

For v2→v3 migrations, one pattern upgrades to **v2.55** first, stabilizes, then moves to v3. This establishes the migration guide's TSDB rollback floor, yet **never replaces snapshots or guarantees compatibility with newer experimental storage flags**.

### 26.3. Check WAL-Affecting Features

For instance, `st-storage` introduces a new `SamplesV2` WAL record replayed only by Prometheus **3.11 or newer**. If enabled and written to WAL, rolling back to 3.10 or v2.55 may fail WAL replay. **Verify exact release notes and storage docs for your running version** before locking a rollback target.

### 26.4. Rollback Decision Matrix

| Direction | Minimum Requirement |
|---|---|
| v3.x → earlier v3.x | No WAL/chunk/flags unsupported by earlier release |
| v3.0 → v2.55 | Verify TSDB format per migration guide, check configs/flags |
| v3.x → v2.54 or older | **Never assume safe** with v3 TSDB; restore a compatible pre-upgrade backup |
| New version → pre-upgrade snapshot | Restore **verified, protected** snapshot, accepting post-snapshot data gap |
| New version → fresh TSDB + remote backend | Accept local history loss and rule/alert impact; obtain approval |

A **viable rollback** must be **rehearsed on the target binary and a copy of real data** in staging. A paper plan never tested against TSDB startup is insufficient.

## 27. Snapshots and Backups Before Upgrading

### 27.1. Data and Config to Protect

1. Runtime Prometheus config (secrets redacted when shared).
2. Recording/alerting rule files by Git commit/tag.
3. Startup flags, environment variables, image digests, resource limits.
4. TSDB blocks and WAL/head via a supported backup method.
5. Remote write credentials/configs, backend tenancy mappings.
6. Alertmanager config/silences and HA labels if modified.
7. Golden query snapshots, target inventories, and labels.

### 27.2. TSDB Snapshot API

Prometheus exposes the TSDB snapshot API when the **admin API is enabled**:

```bash
curl --fail --silent --show-error --request POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
```

This is an **authorized lab/on-prem example**—never expose the admin API publicly. `--web.enable-admin-api` is highly privileged; guard it with firewalls, auth, reverse proxies, and change control. Snapshotting creates directories/metadata per API; **securely copy off to independent storage** and test restore rather than treating the same PV as a backup.

### 27.3. Never Copy Files Arbitrarily While Writing

Copying a live TSDB directory while WAL/chunks update risks an inconsistent backup. Use the TSDB snapshot API, storage-consistent snapshots, or clean shutdown per SOP. Distinguish block snapshots from WAL/head when designing RPO; document recovery gaps if recent samples are excluded.

### 27.4. Must You Restore the Entire TSDB to Roll Back?

Depends on strategy. With a reliable long-term backend and tolerance for local history gaps, a fresh TSDB may work—yet lookback-dependent recording rules, `for` states, and query history suffer. When zero history loss is required, prepare a rehearsed restore and verify binary/format compatibility.

## 28. HA Upgrade Plan: Per Replica Without Double-Alerting

Two Prometheus Server replicas A/B scrape identical workloads for redundancy:

```text
                 ┌── Prometheus A (old)
Exporters ───────┤
                 └── Prometheus B (old)
                        │
                   Alertmanager
```

Recommended sequence:

1. Confirm **A/B healthy**, identical rule inventories, and aligned external labels/Alertmanager routing.
2. Upgrade **A** to target version; keep **B on old** as baseline and backup alert evaluator.
3. Compare metric data, PromQL outputs, rules, target inventories, and remote write **A vs. B**.
4. Wait across a representative load window; resolve discrepancies or roll back A on failure.
5. Upgrade **B** only after A clears all gates.
6. Compare A/B on identical tag/flags/config, checking HA dedup and alert delivery.

### 28.1. Why Not Upgrade Both Simultaneously?

If v3 hits a breaking scrape protocol or broken rules, upgrading both together drops **both replicas** at once. Rolling reduces blast radius, though old and new versions can still emit slightly different data during transition.

### 28.2. Do Not Demand Bitwise Equality Against the Un-Upgraded Replica

A and B scrape on independent schedules with jitter, resets/timestamps, and WAL lag, so raw samples are not bitwise identical. Compare **semantic invariants**: target coverage, contract labelsets, rates/ratios within tolerance, recording outputs, and alert scenarios. For pure algorithmic parity, run **identical fixtures** through old/new PromQL engines.

### 28.3. HA Alerts Under Divergent Semantics

A rule may stay pending on A (new) while firing on B (old) due to range boundary shifts; do not immediately blame "broken HA dedup." Inspect expressions, data coverage, and per-instance outputs. Alertmanager deduplicates on alert identity labels; differing external labels can trigger duplicate pages.

### 28.4. Avoiding Double Remote Write

If both A and B write to a remote backend, verify **HA dedup** is configured. Changing `replica` labels or remote-write sender versions can make the backend treat them as distinct series. Never "dedup" via `sum without(replica)`, which **doubles the numbers**.

## 29. Canary, Shadow, and Golden Queries

Deploy an isolated canary Prometheus or upgrade one HA replica, then verify:

| Item | Old Baseline | New Candidate | Comparison Method |
|---|---|---|---|
| Build/version/flags | Snapshot | Target | Exact diff |
| Active/`up` targets | Count + identities | Count + identities | Label set diff |
| Scrape failures | Rate/instances | Rate/instances | Delta/threshold |
| Total Head series | By load hour | By load hour | Cardinality envelope |
| Rule health | OK/ERR | OK/ERR | Per-rule diff |
| Firing alerts set | Alert labels | Alert labels | Symmetric difference |
| 5xx error ratio | Golden query | Same query | Numeric tolerance |
| Histogram p95 | Query + schema | Query + schema | Units/tolerance |
| `count_over_time` boundary | Golden aligned | New engine | Expected version shift |
| Remote write lag | Queue timestamps | Queue timestamps | Freshness budget |

### 29.1. Golden Queries Must Have Clear Purpose

Avoid 100 random queries. Pick a representative suite:

- Reset-safe Counter rates per service.
- Error ratios with matched numerator/denominator scopes.
- p95 on classic `_bucket` and native histograms if used.
- `absent`/stale/missing-sample behavior.
- Regex label selectors and SD relabeling impacts.
- `count_over_time`/subqueries on exact time boundaries.
- Critical alerts and recording outputs serving on-call.

### 29.2. Evaluating at Identical Timestamps

```bash
curl --fail --silent --show-error --get \
  'http://old-prometheus:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total[5m]))' \
  --data-urlencode 'time=1765000000'

curl --fail --silent --show-error --get \
  'http://new-prometheus:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total[5m]))' \
  --data-urlencode 'time=1765000000'
```

Timestamp here is **illustrative**; replace with a time where both have data. **Never expose lab endpoints to the Internet**; enforce auth/TLS/internal networking without leaking credentials.

### 29.3. Choosing the Right Comparator per Query Type

| Type | Comparator |
|---|---|
| Boolean/empty | Exact presence/absence |
| Labelset | Set equality on identities, independent of JSON array order |
| Counter rate | Relative/absolute tolerance accounting for traffic and scrape offsets |
| Error ratio | Fraction ± epsilon justified by SLO |
| Histogram quantile | Tolerance based on bucket resolution |
| Rule state | Pending/firing/labels within grace window |
| Cardinality | Absolute count + gained/lost label groups |

**Never compare results by raw JSON array order**; the PromQL API does not guarantee deterministic series ordering. Key samples by canonical labels before comparing.

## 30. Shadow Testing Must Never Trigger Real Alerts

If a canary Prometheus shares production alerting rules and points to production Alertmanager, it can generate **duplicate notifications** or fire early/differently. In shadow environments:

- Run alert rules routed to a sandbox Alertmanager or null receiver.
- Or disable alert delivery on the canary per valid config while inspecting local `/api/v1/alerts`.
- Never tweak alert labels just to test and forget to revert, as query/routing behavior diverges from production.
- For `remote_write`, target a canary backend/tenant or HA-dedup plan; never double-ingest into a production tenant.
- Set an owner and expiry for the shadow environment to bound costs.

### 30.1. Canary Must Not Quietly Become Source of Truth

Shadowing exists for comparison. Never point production SLA Grafana or alerting to a canary before approval. When canary rules differ, distinguish baseline data errors from approved semantic shifts.

## 31. Preflight Binary/Config/Rules in the Target Environment

`promtool` should match the **exact target Prometheus binary version** (or a tag verified equivalent for all features under test).

```bash
promtool --version
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/recording.yml
promtool check rules /etc/prometheus/rules/alerting.yml
```

When config references `rule_files`, `promtool check config` typically validates them too depending on options/version. Confirm external files actually exist at the target container's mount paths, not just on a CI worker.

### 31.1. Unknown Fields Should Fail Appropriately

A config with `scrape_native_histograms` is rejected by older parsers lacking that field. Never pass `--ignore-unknown-fields` in validation and assume Prometheus runtime ignores it too; production validates strictly and refuses to load.

### 31.2. Feature-Gated PromQL in `promtool`

If rules use experimental functions, pass matching feature flags to `promtool` and test with identical runtime assumptions. Passing on a flagged CLI tool while the server lacks the flag is **insufficient**.

### 31.3. Checking Target Relabeling Separately

`promtool check service-discovery /etc/prometheus/prometheus.yml <job>` (if supported by target binary) inspects job SD/relabeling. It does not fully replace runtime testing with credentials/tokens/Kubernetes API access, yet catches regex/port changes early.

## 32. Dedicated Unit Test for v3 PromQL Boundaries

Golden fixture:

```yaml
# /lab/boundary-v3.test.yml
rule_files: []

evaluation_interval: 1m
tests:
  - name: v3-range-excludes-left-boundary
    interval: 1m
    input_series:
      - series: 'demo_requests_total{job="canary"}'
        values: '0+60x6'

    promql_expr_test:
      - expr: 'count_over_time(demo_requests_total{job="canary"}[5m])'
        eval_time: 5m
        exp_samples:
          - labels: '{job="canary"}'
            value: 5

      - expr: 'count_over_time(demo_requests_total{job="canary"}[6m])'
        eval_time: 5m
        exp_samples:
          - labels: '{job="canary"}'
            value: 6
```

`0+60x6` generates samples at minutes 0,1,2,3,4,5,6. At T=5m, under v3 PromQL `[5m]` covers `(0m,5m]` (five samples), while `[6m]` covers `(-1m,5m]` (six samples).

### 32.1. Run on the Target Binary

```bash
promtool --version
promtool test rules /lab/boundary-v3.test.yml
```

This fixture **intentionally locks v3 semantics**. If run against a v2 binary with different left-boundary behavior and it fails, treat that as diagnostic migration evidence, **not a `promtool` bug**. Keep separate baseline expectations per engine version under test.

### 32.2. Do Not Use `count_over_time` to Measure Requests

`count_over_time` counts **samples** in the range, not business events. For Counters, use `rate` or `increase`. Boundary sample-count tests verify **selector semantics**, not full SLO ratio correctness.

## 33. Unit Testing Ratios Across Upgrades, Not Just Syntax

Counter-rate rule:

```yaml
# /lab/slo.rules.yml
groups:
  - name: request-slo
    interval: 1m
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )
```

Test with two Pods at different traffic volumes:

```yaml
# /lab/slo.test.yml
rule_files:
  - /lab/slo.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: weighted-error-ratio
    interval: 1m
    input_series:
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"}'
        values: '0+81x8'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="500"}'
        values: '0+9x8'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="200"}'
        values: '0+5x8'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="500"}'
        values: '0+5x8'

    promql_expr_test:
      - expr: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
        eval_time: 7m
        exp_samples:
          - labels: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
            value: 0.14
```

Expected 0.14 because `(9 + 5) / (81 + 9 + 5 + 5) = 14/100`. The two Pods have 10% and 50% error rates, so `avg(pod ratio)=30%` is **wrong** for request-weighted SLOs. An upgrade keeping valid syntax while altering metric labels/types or matching can make queries return empty or skew ratios.

### 33.1. Run Logic on Both Binaries

```bash
promtool check rules /lab/slo.rules.yml
promtool test rules /lab/slo.test.yml
```

Log the exact binary version per run. If tests pass on v3 yet fail on v2, trace whether it stems from function/feature support or range boundaries—never alter expected values to "make both green" without explaining the delta.

### 33.2. Add Edge Cases

- Independent per-Pod Counter resets.
- Only total Counter exists, zero 5xx Counter.
- One Pod missing samples or stale.
- Numerator/denominator equals 0.
- Two environments sharing `service` name across distinct `cluster`s.
- HTTP bucket metric changing `le` formatting.
- One-to-one matching dropping `namespace` after aggregation.

**Regression tests verifying complete output labels** prevent syntactically valid queries from merging production and staging into broken SLOs.

## 34. Syntax, Semantics, and Performance Are Three Independent Gates

| Gate | Tool | Proves | Does Not Prove |
|---|---|---|---|
| Config syntax | `promtool check config` | Config valid for binary | Business queries are right |
| Rule syntax | `promtool check rules` | Rule file/expr parses | Live metrics have data |
| Unit semantics | `promtool test rules` | Output matches synthetic fixtures | End-to-end scrape/TSDB/Alertmanager |
| Integration | Canary exporter/server | Real ingest/query pipeline | Peak fleet-wide performance |
| Performance | Baseline vs. candidate | Resources/duration under test load | All production failure modes |
| Alert delivery | Sandbox Alertmanager | Notification path intact | All downstream prod integrations |

### 34.1. One Timestamp Is Not Enough

`rate` queries can match at T yet diverge at T+1m when samples sit near boundaries; `for:5m` alerts need verification across the full pending→firing timeline. Pick multiple points: pre-boundary, at boundary, post-boundary, Counter resets, and stale samples.

### 34.2. Testing Labels Matters as Much as Values

```text
Expected:
  {cluster="prod",namespace="shop",service="checkout"} 0.14

Regression:
  {service="checkout"} 0.14
```

Identical numeric values with lost `cluster,namespace` labels remain a regression: in production this merges namespaces/tenants and pages the wrong team. Assert complete labelsets, not just scalar numbers.

## 35. Lab A — Checking Legacy Exporter `Content-Type`

**Goal:** reproduce and fix a scrape failure on an endpoint omitting `Content-Type`.

### 35.1. Setup

In a sandbox, configure a lab exporter serving valid Prometheus text payload while intentionally omitting HTTP `Content-Type`. Configure v3 canary:

```yaml
scrape_configs:
  - job_name: exporter-no-content-type
    scrape_interval: 15s
    static_configs:
      - targets:
          - legacy-exporter-lab:9100
```

### 35.2. Observe

```promql
up{job="exporter-no-content-type"}
```

If v3 canary shows `up=0` and logs report missing/unrecognized `Content-Type`, inspect response headers and true payload protocol. Do not overlook 401/404/timeouts, which have distinct root causes.

### 35.3. Remediation

Prefer fixing the exporter to return the right `Content-Type` for its payload (e.g., Prometheus text 0.0.4) and verify `up=1`. If `fallback_scrape_protocol` is unavoidable, declare the exact payload protocol with an owner and removal deadline.

### 35.4. Acceptance

- Canary target scrapes successfully.
- Metric names/labels/samples accurate and queryable.
- Zero scrape parser/`Content-Type` errors remain.
- Within sample/body limits.
- Workaround not applied broadly across all exporters for one broken endpoint.

## 36. Lab B — Normalized `le` Labels and Latency Alerts

Suppose pre-upgrade query:

```promql
http_request_duration_seconds_bucket{le="1"}
```

Post-v3 ingestion, runtime may store:

```promql
http_request_duration_seconds_bucket{le="1.0"}
```

### 36.1. Verification Steps

1. Run identical exporter/traffic fixtures against old and new versions.
2. Query exact matchers and list actual `le` values.
3. Compare `histogram_quantile` results across the full bucket set.
4. Search alerting/recording/dashboard selectors pinning `le="1"`.
5. Update selectors to normalized representations; test windows spanning cutover.
6. Document series identity shifts and alert `for` impacts.

### 36.2. Avoid Quick-Fix Regexes

`le=~"1.*"` matches `10` or `1.5`. Use only exact matchers with the right value or full `histogram_quantile` aggregation preserving `le`. A dashboard escaping No Data by picking the wrong bucket is dangerous.

## 37. Lab C — Native Histogram Feature Flag No-Op

**Goal:** prove native samples actually ingest rather than trusting clean startup with the old flag.

1. Canary exporter emits native histograms and (if used) classic buckets.
2. Record Prometheus version, flags, `scrape_native_histograms`, and `scrape_protocols`.
3. Inspect actual sample types and query native `histogram_quantile`.
4. In a 3.9+ canary **in lab only**, test running with the old flag alone without the YAML field to observe the no-op behavior.
5. Add `scrape_native_histograms: true` and verify fresh ingestion.
6. Verify `remote_write` receivers and global queries see native data.

**Acceptance:** Native histograms have expected sample types/labels, valid p95/p99 queries, zero abnormal warnings, readable backend data, and resource usage within budget. Never rely on raw metric count alone to infer sample type.

## 38. Lab D — Comparing PromQL Engines on Identical Fixtures

Two test passes:

1. `promtool test rules` old/new on **identical synthetic input** to isolate PromQL semantic diffs.
2. Real old/new Prometheus servers scraping the lab exporter to verify ingest/protocol/relabeling, tolerating explainable timestamp jitter.

Test suite:

```text
CASE 1: count_over_time on left boundary.
CASE 2: rate across Counter reset.
CASE 3: regex matcher with newline label.
CASE 4: histogram le="1" and le="1.0".
CASE 5: absent/stale when target disappears.
CASE 6: double_exponential_smoothing with flag enabled/disabled.
CASE 7: vector matching with environment/namespace.
```

### 38.1. Diff Report Template

```text
QUERY_ID: q-boundary-5m
OLD_VERSION: 2.55.x
NEW_VERSION: 3.x.y
EVAL_TIME: t=300s from fixture start
OLD_OBSERVED: 6 samples (aligned boundary behavior)
NEW_OBSERVED: 5 samples
CLASSIFICATION: EXPECTED_BUT_NEEDS_RULE_REVIEW
ACTION: audit recording/alert rules using short ranges
```

Never assume v2 always returns 6 regardless of time alignment; this fixture was intentionally aligned to the boundary.


## 39. Lab E — Rehearsing Rollback on a TSDB Copy

**Goal:** verify whether the rollback binary can actually read **data written by the new version** without risking production data.

### 39.1. Procedure

1. Take a consistent TSDB snapshot from staging/lab and store it separately from the persistent volume.
2. Record source binary version, feature flags, and snapshot timestamp.
3. Start the target binary against a **copy** of the data—never let two processes write to the same directory.
4. Let the target binary ingest some samples/chunks/WAL in lab.
5. Take a consistent copy of the newly written data.
6. Start the rollback binary against the **new copy**, never production data.
7. Inspect startup logs, sample history, storage integrity, query API, and WAL replay status.

### 39.2. Test Matrix

| Case | Conclusion |
|---|---|
| v2.55 snapshot → v3 target | Verify target reads and starts |
| v3.0 TSDB → v2.55 | Succeeds only if features/formats remain compatible |
| v3.x TSDB → v2.54 | Unsafe by default per migration guide |
| v3.11 with `st-storage` → v3.10 | Risk of `SamplesV2` WAL record failing replay |
| Restore pre-upgrade snapshot | Must accept RPO gap |

### 39.3. Passing Criteria

- Rollback binary opens the TSDB/WAL copy cleanly.
- Zero unexpected corruption or missing chunks.
- Evidence of successful queries before and after upgrade timestamps.
- RPO/RTO and potential data-loss windows quantified.
- No unapproved deletion of WAL/blocks required.

**Never perform destructive production rollbacks** just to test compatibility. If the older binary cannot read new data, restore the pre-upgrade snapshot via an approved recovery plan.


## 40. Lab F — Verifying Remote Write Protocol and OTLP Translation

**Goal:** separate "binary version upgraded" from "data traverses the full remote storage/OTLP path."

### 40.1. Remote Write

1. Use a canary metric with unique identifying labels and synthetic traffic.
2. Record source sample counts, pending/failed/dropped queues, and receiver counts.
3. Test Remote Write 1.0, checking queries and metadata readback on the backend.
4. If the backend advertises v2 support, switch **only the canary sender** to `io.prometheus.write.v2.Request`.
5. Check response codes, accepted samples/metadata, queue lag, and sample timestamps.
6. Test native histograms if both sender and receiver support them; otherwise stay on the older protocol and document why.

### 40.2. OTLP

```text
Input: resource service.name=checkout, metric http.server.requests
Output: canonical metric name/labels per translation policy
Checks: cumulative/delta temporality, units, resource attributes
```

A receiver without OTLP enabled returns HTTP 404; successful ingestion with a changed translated metric name can still leave legacy PromQL consumers empty. Test both HTTP ingress **and** query outputs.

### 40.3. Avoid Double Ingestion

A canary sender writing identical logical samples into a production tenant can cause duplicate/out-of-order errors unless the backend deduplicates HA. Use a canary tenant/endpoint or distinct labels/metric names; never assume the receiver automatically picks the right copy.

## 41. Kubernetes / Prometheus Operator Upgrade Workflow

A StatefulSet deployment with two Prometheus replicas, persistent volumes, and Operator/Helm must account for CRD reconciliation too.

### 41.1. Pre-Rollout

```bash
kubectl -n monitoring get statefulset
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
```

These commands are for **inventory** in an authorized environment and make no cluster changes.

- Pin image tags/digests and architecture.
- Verify Operator/Helm/CRD compatibility with new fields.
- Verify snapshot/rollback floors and persistent-volume capacity.
- Ensure Pod readiness/liveness grace periods allow for WAL replay.
- Ensure resource requests/limits and storage I/O have headroom.
- Verify rule ConfigMaps/Secrets mount properly.
- Ensure HA update policy upgrades one replica at a time, never draining both together.
- Verify external labels and Alertmanager routing do not shift unintentionally.

### 41.2. After Canary Replica

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring logs prometheus-canary-0 --tail=100
```

Pod name is **hypothetical**; use your actual Pod name. Check build info, loaded config, WAL replay, target inventory, rule health, alert delivery, remote queues, and data freshness. `Pod Running`/`Ready` does not prove recording rules evaluate cleanly.

### 41.3. Never Share One Data Directory

Never start old and new Prometheus processes writing to the **same local TSDB data directory**. It is not a shared multi-writer database. Canaries use their own PV or snapshot copy, and HA replicas need properly isolated local storage.

### 41.4. Keep GitOps Configuration Consistent

When Operator reconciles automatically, manual `Pod`/`StatefulSet` edits are overwritten. Roll back through the chart/CR/version-controlled source of truth rather than expecting `kubectl edit` to survive reconciliation.

## 42. Direct systemd or Container Upgrade Workflow

For systemd:

```bash
systemctl status prometheus
prometheus --version
prometheus --help
```

### 42.1. Preflight

1. Record current `ExecStart`, flags, environment, and service user.
2. Check filesystem permissions on config, secrets, and data directory.
3. Pin new/old binaries and checksums; never overwrite binaries without a backup.
4. Run target-version `promtool check config` and `check rules`.
5. Snapshot TSDB and test restore on a copy.
6. Update a non-critical canary/node first.

### 42.2. Post-Restart

Check `/-/ready`, build info, config reload status, TSDB replay logs, and HTTP query API. Inspect rule evaluation/missed/failed metrics, target inventory, and Alertmanager connections.

### 42.3. Container Quotas

In containers, `GOMEMLIMIT`/`GOMAXPROCS` respond to CPU/memory limits. Compare baseline process RSS/GC, query latency, `prometheus_tsdb_head_series`, CPU throttling, and OOMs. Never "fix" a regression by bumping query concurrency before gathering evidence.

## 43. Go/No-Go Gates Agreed Before the Change Window

| Gate | Evidence | Conclusion |
|---|---|---|
| Startup | Candidate runs, zero unknown flags | No-Go if failed |
| Config/rules | `promtool check` and runtime health PASS | No-Go if failed |
| Scrape | Expected targets present, `up` and labels right | No-Go if critical targets lost |
| PromQL | Golden labels/values within tolerance | No-Go if SLO wrong |
| Alertmanager | Sandbox test alert via API v2 | No-Go if notification path broken |
| Remote write | Queue pending/failed/dropped in budget | No-Go if data lost |
| TSDB | Snapshot + rollback rehearsal | No-Go without recovery path |
| Resource | CPU/RSS/series within envelope | Hold rollout if exceeded |
| Histogram | Classic/native types and p95 accurate | No-Go if latency SLO lost |
| Security | Auth/TLS/admin endpoints not misexposed | No-Go on security regression |

**Thresholds are organizational decisions**, not Prometheus defaults. Brief rate noise from scrape jitter may be tolerable, whereas **losing tenant labels** or broken Alertmanager integration is unacceptable.

### 43.1. Stop Rule

If a critical gate fails, **stop before the next replica** while preserving at least one healthy evaluator/data path. Never override a PromQL gate just because "the Pod is ready."

### 43.2. Observation Window

Observe across multiple scrape/evaluation cycles, a representative load period, and remote-write flush windows. An alert with `for:10m` cannot be accepted from a 2-minute test.

## 44. Classifying Old/New Discrepancies

| Class | Example | Action |
|---|---|---|
| EXPECTED | `count_over_time` shifts on aligned left boundary | Review consumers, accept if valid |
| EXPECTED_WITH_MIGRATION | `le="1"` → `le="1.0"` | Update queries/alerts/tests |
| REGRESSION | Critical exporter `up=0` | Fix header/protocol or fallback |
| CONFIG_MISMATCH | Only canary enabled `scrape_native_histograms` | Align per policy |
| INGESTION_DIFF | RW2 payload rejected by receiver | Roll back protobuf / upgrade receiver |
| UNKNOWN | Unexplained SLO ratio shift | Hold rollout and investigate |
| OUT_OF_SCOPE | Grafana legend/colors differ while values match | Track separately after verification |

**Never mark a discrepancy `EXPECTED` just because release notes mention something similar.** Confirm on actual test fixtures/series and secure business sign-off.


## 45. Runbook A — Prometheus Fails to Start Post-Upgrade

**Symptoms:** process crash-loops, `/-/ready` fails, logs cite unknown flags, unknown config fields, or TSDB open errors.

### 45.1. Priority Checks

1. Do the binary version and architecture match the deployment manifest?
2. Do startup args contain removed/renamed flags from the prior version?
3. Do ConfigMaps/Secrets/mount paths exist in the canary?
4. Does target-version `promtool check config` reject unsupported fields?
5. Does the rule parser encounter feature-gated PromQL functions?
6. Can the service user read configs and write the PV?
7. Is the TSDB/WAL format compatible with the target binary?
8. Do resource limits trigger OOM during WAL replay?

### 45.2. Safe Inventory Commands

```bash
prometheus --version
prometheus --help
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/recording.yml
```

File paths are examples. In Kubernetes, failures often stem from Operator/Helm-rendered manifests rather than raw Git YAML; inspect **effective configuration** and live env.

### 45.3. Remediation by Error Class

| Error | Fix |
|---|---|
| Unknown CLI flag | Consult migration flags, update startup args |
| Unknown YAML field | Match config version, split config by release |
| Unknown PromQL function | Rename and align feature flags to target binary |
| Permission denied | Check service UID, FS permissions, SELinux/AppArmor |
| WAL/chunk incompatible | Execute rollback/restore plan; never wipe data carelessly |
| Memory/OOM at startup | Check quotas/`GOMEMLIMIT`, replay time, and TSDB size |
| Port already in use | Check duplicate process/Service config; never share PVs |

### 45.4. Closing the Incident

Prometheus starts and goes ready, TSDB replay succeeds, configs/rules load, and target inventories plus golden queries pass. **Never treat a running process as complete** while rules evaluate with errors.

## 46. Runbook B — Mass `up=0` Post-Upgrade

**Symptoms:** exporters still return HTTP 200 to `curl`, yet Prometheus 3 fails scrapes.

### 46.1. Diagnostic Tree

```text
Target still in service discovery?
  ├── No → relabeling/SD/port/label contract
  └── Yes
      ├── HTTP 401/403 → auth/TLS/proxy
      ├── HTTP 404 → metrics_path / route_prefix
      ├── HTTP 200 + scrape failed →
      │      check Content-Type, exposition payload/parser
      └── Timeout/size limit → scrape_timeout/body/sample limits
```

### 46.2. Inspect Headers

```bash
curl --silent --show-error --include \
  'http://legacy-exporter-lab:9100/metrics'
```

If `Content-Type` is missing/unrecognized by v3, **prioritize upgrading/fixing the exporter** to return proper headers. Use `fallback_scrape_protocol` matching the actual payload temporarily where supported; never relax validation fleet-wide.

### 46.3. Regexes and Address Labels

Check `relabel_configs` `.*` regexes against newlines, and default scrape port changes altering `instance` labels. If old `up` series vanish while a new `up=1` target appears, it may be a **series identity change** rather than an outage.

### 46.4. Closing the Incident

All expected targets appear in active inventory, `up` is healthy, real ingested metrics carry expected labels, zero scrape parser errors remain, and rule outputs stay fresh. Add HTTP header checks to exporter tests.

## 47. Runbook C — PromQL Queries Shift Results or Return No Data

**Symptoms:** recording rules/API queries return different results or empty vectors on the new version despite valid syntax.

### 47.1. Run Same Input at Same Timestamp

- Query old and new at the identical timestamp, query, and selectors.
- Use `promtool` fixtures when isolating scrape timing jitter.
- Compare full labelsets, not just scalar values.
- Inspect API `warnings`/`infos` and rule health.

### 47.2. Check Breaking Changes in Order

1. Did left-open/right-closed bounds drop a boundary sample?
2. Is the range window too short so `rate` sees only one sample?
3. Did regex dot matching newlines shift the selected population?
4. Was `holt_winters` renamed or feature-gated?
5. Did `__name__` removal/experimental flags alter labelsets?
6. Did `le`/`quantile` normalization break old exact matchers?
7. Did UTF-8 naming/OTLP translation rename metrics/labels?
8. Missing/stale/No Data sources or mismatched vector labels?
9. Float vs. native histogram sample type changes?
10. Counter resets or HA replica duplication causing numeric bias?

### 47.3. Range Bug Example

```promql
count_over_time(demo_requests_total[5m])
```

If aligned synthetic samples returned 6 in v2 and now return 5 in v3, that is the documented boundary shift. If downstream `rate((...)[1m:1m])` turns empty, check sample counts and widen the window **aligned with business cadence** rather than blindly changing all ranges.

### 47.4. Gated Function Error

If a rule uses `double_exponential_smoothing` without `promql-experimental-functions` enabled on the target release, update flags with approval/rollback or switch to a stable alternative. Never enable a flag for one panel without testing all dependent rules.

### 47.5. Closure Criteria

All old/new diffs are classified as expected or regressions; golden queries on synthetic data are fully explained; rules/alerts emit valid labels, values, and detection latency; zero unresolved API errors remain.

## 48. Runbook D — Wrong Latency Histogram or Metric Names Post-Upgrade

**Symptoms:** p95 dashboards show No Data, `le="1"` stops matching, native histograms vanish, or queries emit warnings.

### 48.1. Sequence

1. Check exporter output format and sample type.
2. List actual `le`/`quantile` values on the target Prometheus.
3. Update exact matchers to normalized forms.
4. For classic histograms, keep `le` inside `sum by(...)` before `histogram_quantile`.
5. For native histograms, verify `scrape_native_histograms`, scrape protocols, and remote-write settings.
6. For mixed samples, check warnings/annotations and schema compatibility.
7. Check UTF-8 names/label translations, especially with OTLP.
8. Compare latency values, units, and synthetic percentile baselines.

### 48.2. Never Average Pod p95s

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This is the classic formula; averaging per-Pod p95 values does not yield the fleet p95. For native metrics, pass histogram samples directly without artificially adding `le`.

### 48.3. Closure Criteria

p95/p99 outputs use valid sample types without missing buckets or labels, values fall within agreed tolerances, remote backends query cleanly, and latency alerts fire accurately on test cases.

## 49. Runbook E — Remote Write / OTLP Failing or Lagging

**Symptoms:** local queries have data while the global backend does not, sender queues grow, or OTLP ingestion renames metrics.

### 49.1. Diagnosis

1. Identify RW1 vs. RW2 protocol, protobuf message, and receiver capabilities.
2. Inspect HTTP response codes and backend accepted/rejected sample metrics.
3. Compare sender `samples_pending`, failures/dropped, and highest sent timestamp.
4. Verify credentials, TLS, tenant headers, and URL paths.
5. Check out-of-order/duplicate series caused by HA external labels.
6. For native histograms, check sample types and receiver support.
7. For OTLP, check translation strategy, cumulative/delta temporality, and resource label promotion.
8. Query local and remote at the same timestamp after accounting for ingestion lag.

### 49.2. Remediation

- Receiver lacks RW2 support → roll back `protobuf_message` on canary or upgrade receiver.
- Translation renamed metrics → update canonical mappings and consumers without double counting.
- Remote backlog → distinguish retryable vs. permanent failures, check capacity and WAL rather than just adding shards.
- HA duplicate ingestion → fix dedup/`replica` labels, never `sum without(replica)`.
- Temporality mismatch → fix OTLP conversion/feature policy and test counter resets.

### 49.3. Closure Criteria

Queues/backlogs recover within budget, receivers ingest expected sample counts, local/remote data align on timestamps and labels, recording/alerts query the right datasources, and zero unexplained dropped samples remain.


## 50. Runbook F — Cannot Downgrade Because of TSDB or WAL

**Symptoms:** rollback to the old binary fails to start against data written by the new binary; logs report incompatible record/chunk formats.

### 50.1. Stop Data-Destructive Actions

- **Never delete WAL, chunks, or blocks** just to make the process start.
- Never mount the same data directory into old and new processes simultaneously.
- Never write data using a test binary without an isolated copy.
- Never switch `storage.tsdb.path` to an empty directory and claim "rollback succeeded" when historical retention is still required.

### 50.2. Investigation

1. Record old/new/rollback binary versions and enabled storage features.
2. Check release notes/migration guides for **both** upgrade and downgrade paths.
3. Identify the on-disk format from logs/diagnostics.
4. If `st-storage` or experimental chunk encodings were enabled, check the exact version-read floor.
5. Confirm the pre-upgrade snapshot is intact and restore rehearsal PASSED.
6. Options: upgrade the rollback target to a compatible version, restore the pre-upgrade snapshot, or start a fresh TSDB with explicit history-loss approval.
7. Assess data gaps, alert `for` states, and recording outputs post-recovery.

### 50.3. Do Not Confuse Query Bugs with TSDB Corruption

If Prometheus starts and queries historical data while one metric is absent, suspect source/labels/query migration. **Never restore TSDB** when the actual bug is normalized `le` or `Content-Type` scrape failure; an unnecessary restore discards samples collected since the snapshot.

### 50.4. Closure Criteria

Rollback target is verified reading TSDB/WAL, data integrity tests PASS, history and RPO/RTO are documented, rule engine/targets/Alertmanager work again, and corrective actions prevent future upgrades into un-downgradeable storage features.

## 51. Runbook G — Alerts Dropped or Duplicated After Rolling Upgrade

**Symptoms:** one replica shows firing alerts while on-call receives nothing, two replicas send duplicate pages, or alerts lose routing labels post-upgrade.

### 51.1. Check Layer by Layer

1. Does each Prometheus replica hold expected rule groups and `/api/v1/alerts`?
2. Did rule health show ERR or missed iterations during the upgrade window?
3. Did range boundaries, `le`, or UTF-8 labels alter old vs. new query expressions?
4. Do Alertmanager targets connect over **API v2**?
5. Do alerting `external_labels` and `alert_relabel_configs` yield identical logical alert identities across HA replicas?
6. Are Alertmanager silences/inhibitions/grouping/receiver routes delaying or suppressing alerts?
7. Do notification backends return 429/500/auth errors?
8. Are service labels/team ownership intact?

### 51.2. Distinguish Two Types of Duplicates

- **Duplicate evaluation:** two Prometheus HA replicas evaluate the same rule. This is intentional HA; Alertmanager deduplicates properly if logical identities match.
- **Duplicate alert identity:** differing labels from `replica`, env expansion, or rule labels cause Alertmanager to see two distinct alerts and page twice.

### 51.3. Safe Notification Test

In canary, test against a sandbox Alertmanager/webhook—never page production receivers. Transition a test alert `pending→firing→resolved` and measure detection/notification latency. Never equate `firing` in Prometheus with PagerDuty delivery.

### 51.4. Closure Criteria

Golden alert scenarios match approved old/new semantics, zero duplicate paging occurs, Alertmanager API v2 is reachable, and receivers get all events. Document labels and routing policies enforced on each replica.

## 52. Common Misconceptions in Prometheus Upgrades

| Misconception | Reality |
|---|---|
| "Image swapped and Pod Ready means upgrade done." | Must still verify ingest, PromQL, rules, TSDB, remote, and alert delivery |
| "Major upgrades only add features without changing PromQL semantics." | Range boundaries, regexes, and functions can change |
| "`count_over_time` must return the exact same sample count as v2." | v3's left-open boundary can alter counts |
| "A `[1m:1m]` subquery range always has two points." | v3 may yield only one point when aligned |
| "Regex `.*` behaves identically to before." | Dot matches newlines post-migration |
| "`holt_winters` just needs a spelling update." | The replacement function may require an experimental flag |
| "An experimental flag promises API stability." | Functions/semantics can change or be removed |
| "Enabling UTF-8 automatically renames all metrics." | Depends on producers, negotiation, and translation |
| "If UTF-8 ingests, unquoted PromQL parses it too." | Query parsers/feature flags follow their own contract |
| "Dotted metric names must convert to underscores." | Quoted selectors/`__name__` work when supported by the engine |
| "HTTP 200 from an exporter proves scrape success." | v3 enforces `Content-Type` strictly |
| "`fallback_scrape_protocol` fixes any broken exporter." | Only supplies missing protocol for matching payloads; never fixes auth/malformed metrics |
| "`le="1"` always matches the 1-second bucket." | v3 normalized label may be `le="1.0"` |
| "`le=~"1.*"` is a harmless workaround." | Matches unintended buckets like `10` or `1.5` |
| "Keeping the old native-histogram flag keeps native scrapes on." | No-op from 3.9 onward; check `scrape_native_histograms` |
| "Native histograms always match classic p95 bit-for-bit." | Bucket schemes and estimators differ |
| "RW2 is just RW1 with a new name." | Protobuf messages and metadata semantics differ |
| "Switching sender to RW2 works automatically with old receivers." | Must verify receiver capabilities |
| "Local `up=1` means the remote backend has data." | Remote queues/receivers are independent and can lag/drop |
| "Successful OTLP ingestion means metric names stayed the same." | Translation/resource promotion can rename metrics |
| "`rate` on Delta OTLP always works." | Counter `rate` assumes cumulative semantics by default |
| "Keeping old flags without warnings means behavior is still active." | Flags may be deprecated, no-op, or baked in |
| "Startup flags reload like YAML." | Many flags are read only at process start |
| "PromQL flags do not affect labels." | Delayed name removal alters outputs and collisions |
| "Prometheus v3 TSDB opens cleanly on any v2 binary." | Migration guide sets v2.55 floor for v3.0 TSDB |
| "The v2.55 floor holds for all future storage features." | Experimental WAL/chunk formats introduce higher floors |
| "A snapshot on the same PV is a backup." | Requires off-volume copy and independent restore test |
| "Deleting WAL makes downgrades safe." | Destroys recent data and violates recovery contracts |
| "HA means upgrading A and B together is safe." | A config/protocol bug can blind both evaluators/ingestors |
| "Two Prometheuses scraping the same target have identical raw points." | Schedules/jitter differ; compare with fixtures and tolerances |
| "`sum without(replica)` performs HA dedup." | It sums duplicate series, double-counting data |
| "Golden queries only need scalar value checks." | Labels, No Data, and scope define correctness too |
| "`promtool check rules` proves Alertmanager delivery." | No; requires sandbox integration testing |
| "A documented behavioral diff automatically means GO." | Requires business sign-off and consumer updates |
| "Rollback is just reverting the image tag." | TSDB/WAL/config/feature incompatibilities can block startup |
| "Query API HTTP 200 means series exist." | Response may be `result:[]` or carry wrong labels |
| "No Data should be coerced to 0 to keep panels green." | Masks real data loss post-upgrade |
| "Old log parsers automatically understand `slog`." | Log formats and field names change |
| "Raising concurrency fixes any performance regression." | Can worsen CPU/memory/TSDB contention |
| "No data loss if the receiver returned HTTP 200." | Verify accepted samples, readback, and backlog evidence |


## 53. Self-Check Questions and Short Answers

1. **Is upgrading Prometheus just swapping the container image?** No; reconcile configs, queries, rules, storage, exporters, and integrations.
2. **Which sources take priority for identifying breaking changes?** Migration guides and release notes **for the exact target tag**, followed by tests.
3. **Why record exact source and target versions?** To reproduce behavior, verify compatibility, and plan rollbacks.
4. **Is a clean query parse enough for acceptance?** No; semantics, labels, and values may still be wrong.
5. **What bounds do Prometheus v3 range selectors use?** Left-open, right-closed.
6. **With samples every 1m from t=0..5m, how many samples does `count_over_time(x[5m])` return at 5m in v3?** Five.
7. **Why can `rate` on a `[1m:1m]` subquery return empty in v3?** It may contain only one sample.
8. **Should every `[1m]` window be blindly changed to `[2m]`?** No; size windows to actual cadence and business semantics.
9. **How does regex dot differ in PromQL v3?** It can match newlines.
10. **Do regex changes affect relabeling?** Yes; audit `keep`/`drop` rules.
11. **What replaced `holt_winters` in the v3 migration?** `double_exponential_smoothing`.
12. **Does that function require a feature gate in the referenced release?** Yes, `promql-experimental-functions`.
13. **Can experimental functions be treated as stable APIs?** No.
14. **What does v3 support UTF-8 for?** Metric and label names, subject to producer/consumer support.
15. **How do you query a dotted metric name?** Using quoted selector syntax like `{"http.server.requests"}`.
16. **Is there a separate flag for unquoted UTF-8 names?** Yes in supporting releases; check flag documentation.
17. **What does `metric_name_validation_scheme: legacy` do?** Enforces legacy metric/label name validation.
18. **Does the validation scheme translate names automatically?** No.
19. **Which layer does `escaping=allow-utf-8` belong to?** Scrape content negotiation with exporters.
20. **Does upgrading to v3 automatically rename metrics on all exporters?** No.
21. **Why might an exporter return HTTP 200 yet show `up=0` after v3?** Missing or unrecognized `Content-Type`.
22. **What is the preferred fix for missing `Content-Type`?** Fix/upgrade the exporter to send headers and payloads matching the protocol.
23. **How should `fallback_scrape_protocol` be used?** Set strictly to the actual payload protocol, temporarily, with an owner.
24. **Which histogram label does v3 normalize?** `le` (and Summary `quantile`).
25. **Can `le="1"` and `le="1.0"` be two distinct series identities?** Yes.
26. **Why avoid `le=~"1.*"`?** It can accidentally match unrelated buckets.
27. **Which Alertmanager API does Prometheus 3 support?** v2.
28. **Is changing `api_version` in YAML enough?** No; receiver binary, network, and routing must be tested.
29. **Does `--enable-feature=native-histograms` in v3.9+ still turn on native scraping?** No; the flag is a no-op.
30. **What is the explicit config to scrape native histograms in supporting releases?** `scrape_native_histograms: true`.
31. **Which label must be preserved when aggregating classic histogram p95?** `le`.
32. **Do native histogram queries always equal classic p95?** No; schemas and estimators differ.
33. **Do Remote Write 1.0 and 2.0 use the same protobuf message?** No.
34. **What is the RW2 message name?** `io.prometheus.write.v2.Request`.
35. **What happens if a sender switches to RW2 while the receiver only understands RW1?** Requests can be rejected / data lost.
36. **What is needed beyond HTTP status to verify remote write success?** Accepted samples, queue lag, and readback.
37. **Do OTLP delta and cumulative share identical `rate` semantics?** No; a temporality policy is needed.
38. **How can `st-storage` impact rollback?** Writes WAL/chunk encodings requiring a newer reader version.
39. **What is the Prometheus v3.0 TSDB downgrade floor cited in the guide?** v2.55 or newer.
40. **Does the v2.55 floor guarantee readability for all future v3.x experimental WALs?** No.
41. **Why is a snapshot on the same PV insufficient?** Not isolated and restore-tested.
42. **Is rollback just changing the binary tag?** No; data/config/WAL compatibility must hold.
43. **Can two Prometheus writers run concurrently on one TSDB directory?** No.
44. **Why roll HA replicas sequentially?** Keeps the legacy evaluator intact if the canary regresses.
45. **Must raw samples between old and new match bitwise?** No, scrape timings differ; compare with fixtures and tolerances.
46. **What must a golden query comparator check?** Presence, labelsets, values, types, warnings, and timestamps.
47. **Does `promtool check rules` prove business SLO accuracy?** No; unit fixtures and integration are needed.
48. **Does `promtool test rules` test Alertmanager delivery?** No.
49. **If a Pod is Ready yet a critical rule query lost labels, can you GO?** No if the gate requires those labels.
50. **What three things are needed before marking an upgrade successful?** Semantic parity/approved changes, healthy data/alert pipelines, and verified rollback/recovery.

### 53.1. Scenario Self-Check

Given a 2.55→3.9 deployment with three signals:

```text
A. up{job="legacy-exporter"} flipped 1→0; curl returns HTTP 200 without Content-Type.
B. http_latency_bucket{le="1"} returns empty; {le="1.0"} has data.
C. --enable-feature=native-histograms is still in args, yet remote queries lost native data.
```

**Answers:**

- A: fix exporter `Content-Type` or apply temporary protocol-accurate fallback; do not increase timeouts before reading scrape errors.
- B: normalize `le` selectors/tests and audit bucket series identity across cutover.
- C: from 3.9 onward the flag is a no-op; verify `scrape_native_histograms`, `remote_write` config, and receiver support rather than assuming startup success kept it active.

In all three cases, **syntax and readiness can be completely green** while SLO/alert data is broken.


## 54. Production Acceptance Checklist Before Closing the Change

| Item | PASS Criterion |
|---|---|
| Change ticket | Exact source/target tags, change owner, and approvals complete |
| Release notes | All breaking/deprecated/experimental changes across intermediate versions reviewed |
| Migration guide | PromQL, `Content-Type`, UTF-8, TSDB, and flags explicitly scoped |
| Image/binary | Pinned tag or digest, checksum, architecture |
| Runtime flags | Old/new inventory and all unknown/deprecated/no-op flags accounted for |
| Startup env | `external_labels` expansion and CPU/memory env vars checked |
| Mode | Server/Agent and remote receiver flags match the binary |
| Security | Auth/TLS/receiver/admin APIs not unintentionally exposed |
| YAML config | Target-version `promtool check config` PASSES |
| Rule files | `promtool check rules` PASSES |
| Golden rules | `promtool test rules` PASSES on matching engine/flags |
| Rule inventory | All groups/files present with zero health errors |
| Target inventory | All expected jobs/instances present |
| Scrape headers | Exporters return protocol-accurate `Content-Type` |
| Scrape fallback | Scoped only to legacy endpoints with a removal deadline |
| Relabeling | Newline regexes, ports, and target labels properly scoped |
| PromQL regexes | Selectors neither expand nor shrink intended populations |
| Range boundaries | Left-boundary, subquery, and `rate` fixtures tested |
| Experimental funcs | `double_exponential_smoothing` and similar functions properly gated |
| Metric names | UTF-8/legacy/OTLP translations consistent |
| Output labels | `environment,cluster,namespace,service,tenant` match contracts |
| `le`/`quantile` | Normalized values and updated queries/tests |
| Histograms | Classic/native sample types, bucket schemas, and units accurate |
| Native scrape | `scrape_native_histograms` matches target release |
| Remote hist | Sender/receiver native histogram support read back |
| Remote Write | RW1/RW2 protobuf message supported by receiver |
| Remote queue | Pending/failed/dropped within budget, sample freshness intact |
| OTLP | Receiver flags, temporality, and resource promotion verified |
| TSDB | WAL/chunk format and version-read floor documented |
| Snapshot | Consistent snapshot stored on independent storage |
| Restore rehearsal | Data opened by rollback target tested in staging |
| HA rollout | Upgraded per replica without losing all evaluators |
| Alertmanager | API v2, endpoints, auth/TLS, routes verified |
| Alert delivery | Canary alert `firing→resolved` received in sandbox |
| HA dedup | Zero duplicate alerts or remote-write samples |
| Recording output | Values, labels, and timestamps within SLA |
| No Data policy | Absent never coerced arbitrarily to zero |
| Grafana | Dashboard queries/legends/units do not hide regressions |
| Query API | Old/new compared at same timestamps, labels, and warnings |
| Query budget | CPU/RSS/Head series/evaluation duration within envelope |
| Log pipeline | Updated parser handles `slog` format properly |
| Rollout gate | Go/No-Go applied at every stage |
| Rollback gate | Explicit triggers/owner ready for immediate rollback |
| RPO/RTO | Acceptable data loss and recovery windows documented |
| Evidence | Query IDs, test results, release notes links, timestamps archived |
| Post-change | Monitored across multiple eval windows and a representative load period |

### 54.1. Verification Report Template

```text
CHANGE_ID: PROM-UPGRADE-EXAMPLE
SERVICE: OBSERVABILITY_METRICS_PROMETHEUS
OWNER: Observability/SRE

VERSIONS
  Source: 2.55.x
  Target: 3.x.y
  Rollback tested: <actual tested tag>
  Promtool used: <actual tag>
  Feature flags old/new: <diff>

CRITICAL GATES
  Binary/startup: PASS / FAIL / NOT_RUN
  Config and rules: PASS / FAIL / NOT_RUN
  Scrape coverage: PASS / FAIL / NOT_RUN
  PromQL golden queries: PASS / FAIL / NOT_RUN
  Labels/UTF-8: PASS / FAIL / NOT_RUN
  Histogram le/native: PASS / FAIL / NOT_RUN
  Alertmanager API v2: PASS / FAIL / NOT_RUN
  Remote Write/OTLP: PASS / FAIL / NOT_APPLICABLE
  TSDB snapshot restore: PASS / FAIL / NOT_RUN
  Rollback data compatibility: PASS / FAIL / NOT_RUN
  HA/alert dedup: PASS / FAIL / NOT_APPLICABLE
  Resources/cardinality: PASS / FAIL / NOT_RUN
  Grafana/integrations: PASS / FAIL / NOT_RUN

RESULT
  Overall: GO / HOLD / ROLLBACK / INCOMPLETE
  Expected differences: <with evidence and approval>
  Unexpected differences: <query, labels, timestamp, logs>
  RPO/RTO: <confirmed>
  Follow-ups: <owner and deadline>
  Evidence links: <redacted internal location>
```

**Never mark PASS for tests that did not run.** This lesson provides procedures and sample configs/queries; writing Markdown **does not mean Prometheus was upgraded or commands ran against real systems**.

### 54.2. Change Notification Rules

A completion notice must specify:

1. Old/new versions and exact scope of upgraded clusters/replicas.
2. Approved differences such as range boundaries, names, and labels.
3. Status of targets, rule/alert health, remote queues, and TSDB backups.
4. Golden queries and measurement timestamps; known bugs and owned workarounds.
5. Viable rollback version and any data at risk if restore is needed.

Never send "version upgrade succeeded" while key dashboards show No Data or Alertmanager v2 remains unverified.

## 55. Official References

These links are primary sources for building upgrade change plans. **Consult docs for your exact deployed version/tag**, since `latest` reflects flags and defaults from newer releases.

- [Prometheus — 3.0 migration guide](https://prometheus.io/docs/prometheus/latest/migration/): 2.x → 3.x changes across flags, PromQL range boundaries/regexes/functions, scrape `Content-Type`, `le`/`quantile`, UTF-8, and TSDB downgrade floor.
- [Prometheus — Versioned v3.10 migration guide](https://prometheus.io/docs/prometheus/3.10/migration/): example of checking tag-pinned docs rather than assuming identical defaults across releases.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): experimental/stable/no-op flags, `promql-experimental-functions`, start timestamps, UTF-8 names, OTLP temporality, delayed name removal.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_native_histograms`, `fallback_scrape_protocol`, `metric_name_validation_scheme`, `remote_write.protobuf_message`, `otlp.translation_strategy`.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): startup flags, storage, API, lifecycle, and receiver options.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `test rules`, and `check service-discovery`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): synthetic input series, `promql_expr_test`, `alert_rule_test`, and `fuzzy_compare`.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, staleness, lookback, and subqueries.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `count_over_time`, histogram functions, and experimental functions.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): label matching, `on`/`ignoring`, aggregations, and output labelset semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, buildinfo, config/flags, rules, and warnings.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): feature history (3.8 stable/3.9 flag no-op), scrape/remote settings, and schema constraints.
- [Prometheus — UTF-8 guidance](https://prometheus.io/docs/guides/utf8/): exposition negotiation, escaping, validation, and quoted metric syntax.
- [Prometheus — OpenTelemetry guide](https://prometheus.io/docs/guides/opentelemetry/): OTLP receiver, resource attribute translation, and metric naming/temporality.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL/blocks and remote storage interfaces.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): message format, metadata/start timestamps, receiver interoperability, and response semantics.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): alert routing, grouping, dedup, and integration.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): securing management/admin APIs, endpoints, and operational environments.

**Key Takeaway:** A Prometheus upgrade is complete only when you prove **(1) data scrapes/ingests with accurate formats and labels; (2) PromQL and rules produce accurate results across boundary cases, Counter resets, and histograms; (3) flags/features/configs actually take effect in the target binary; (4) alert/remote/Grafana consumers work cleanly; and (5) TSDB/WAL has a rehearsed rollback path**. Changes such as left-open range selectors, newline-matching regexes, `le` normalization, mandatory `Content-Type`, no-op native histogram flags, and WAL format shifts show how a "ready" release can still **skew metric semantics or drop data**. Rely on exact release notes, hand-calculable fixtures, per-replica canaries, Go/No-Go gates, and recoverable snapshots to keep upgrades from turning into observability outages.
