# Pushgateway for Short-Lived Jobs and Cleaning Up Completed Groups

## 1. Lesson Objectives and Problem Statement

Prometheus normally **actively scrapes** HTTP `/metrics` endpoints of applications or exporters on a schedule. This model fits long-lived services: when an instance disappears, Prometheus stops receiving new samples from it; when a scrape fails, `up` alerts you to the issue.

A short-lived batch task behaves differently. For example, an invoice reconciliation job runs for 4 seconds each night while Prometheus scrapes every 30 seconds. The job can start and finish between two scrapes, so its run telemetry is never collected. **Pushgateway** is an intermediary cache where jobs push results to an endpoint that stays alive long enough for Prometheus to scrape.

The hardest part is data lifecycle: **Pushgateway does not automatically forget metrics when a job finishes**, nor does it expire groups when no new push arrives. While an old group remains, Prometheus keeps scraping it as current data even though its values reflect an earlier run. Therefore, job owners must decide **which groups stay to represent the latest outcome, and which groups must be deleted once no longer valid**.

This lesson belongs to the **Exporter** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, building on time-series metrics collection, scraping, discovery, relabeling, PromQL, label design, recording/alerting rules, TSDB, Grafana, and cardinality/performance management.

After this lesson, you will be able to:

1. Explain accurately where Pushgateway fits in Prometheus architecture and when to use it.
2. Design bounded, stable **grouping keys** suited to service-level batch jobs.
3. Distinguish `PUT`, `POST`, and `DELETE`, along with the consequences of replacing or leaving stale metrics behind.
4. Push batch results via simple HTTP requests and configure Prometheus scraping with `honor_labels: true`.
5. Use `push_time_seconds`, run status, and `absent()` to detect missed schedules, failed runs, or missing telemetry.
6. Establish cleanup rules when jobs are retired without deleting too early or losing observability.
7. Recognize when to choose Node Exporter's textfile collector, direct scraping, or other alternatives.

## 2. What Pushgateway Is and Is Not

Pushgateway is a **scrapeable metrics cache** sitting between batch jobs and Prometheus:

~~~mermaid
flowchart LR
    A["Short-lived batch job<br/>runs then exits"] -->|"HTTP PUT/POST<br/>push metrics"| B["Pushgateway<br/>holds metric groups"]
    P["Prometheus Server/Agent"] -->|"HTTP GET /metrics<br/>periodic scrape"| B
    P --> Q["TSDB or remote_write<br/>depending on mode"]
    Q --> G["PromQL / Grafana / Alerts<br/>at query-capable tier"]
    C["Job owner / orchestrator"] -->|"DELETE retired groups"| B
~~~

- **The job** emits a snapshot of its run outcome or measurements.
- **Pushgateway** accepts and retains metric groups; it typically listens on port `9091` and exposes metrics via `/metrics`.
- **Prometheus** still pulls/scrapes from Pushgateway; Pushgateway does not push data into TSDB on Prometheus's behalf.
- **PromQL, recording rules, and alerting rules** read data ingested by Prometheus Server or a central query tier. Pushgateway does not evaluate PromQL.

**Pushgateway is not** a general push-based collector for long-lived services, not an event store, not a long-term time-series database, and **does not sum counters across pushes**. Each push replaces snapshots per API rules; it does not carry "increment counter by 1" semantics like an event aggregator.

### 2.1. Why Limit Its Use Cases?

When many producers push through a single Pushgateway, it becomes a shared dependency: gateway outages or overload affect multiple jobs at once. More importantly, `up{job="pushgateway"} == 1` only proves **Prometheus scraped Pushgateway**, not that every batch job succeeded.

A job that stops running while its stale metrics stay in the gateway will **not automatically produce `up=0` for that job**. You must track last successful push time, expected schedule, and business status.

### 2.2. Alternatives to Consider

| Situation | Usually appropriate option | Why |
| --- | --- | --- |
| Long-lived service able to expose a metrics endpoint | Prometheus scrapes app or exporter directly | Provides per-target `up` and accurate instance lifecycle series |
| **Service-level** batch job running too briefly to scrape; need latest run outcome | **Pushgateway** with stable grouping key | Retains snapshot after process exits so Prometheus can scrape it |
| Cron job **tied to one machine** (disk cleanup, node package updates) | Node Exporter **textfile collector** | Data tracks the host's lifecycle and node target |
| Only blocked from scraping by firewall/NAT | Move Prometheus into the same network zone or use a pull proxy | Do not turn every app into a pusher just to bypass network routing |
| Need per-run logs, audit trail, or transaction lists | Logs, database, event store, or traces | Pushgateway holds measurement snapshots, not full event histories |
| Need to export metrics from Prometheus to central storage | Prometheus `remote_write` | Different pipeline from pushing into Pushgateway |

**Rule for picking Pushgateway:** reserve it for **service-level batch jobs**, such as nightly service-wide reconciliation that is not tied to one fixed host or process instance.

## 3. How Long Does Data Persist? Who Is Responsible for Deleting It?

Suppose `nightly_reconciliation` runs daily. At 02:00 on Monday, the job pushes:

~~~text
batch_last_run_success{job="nightly_reconciliation",environment="prod"} 1
~~~

If the job skips Tuesday, Pushgateway **continues serving that value of 1**. Prometheus keeps ingesting samples on every scrape. A dashboard showing only `batch_last_run_success == 1` falsely implies today's run succeeded.

To detect missed runs, store the **timestamp of the last run/push** as a separate Gauge or use the auto-generated `push_time_seconds`. This separates **when the sample was scraped** from **when the batch event actually occurred**.

Pushgateway intentionally **has no automatic TTL to expire groups**. The operating organization must manage lifecycle explicitly:

- **Keep the group stable** while an active batch job continues running on schedule: each run replaces the snapshot via `PUT`, letting you check both outcome and freshness.
- **Delete the group** when the job is permanently retired, renamed, loses its owner, is redesigned, or a grouping key is no longer used.
- **If forced to create per-execution groups**, you must manage exact group cleanup and deletion timing yourself. That is usually a poor design because it inflates cardinality and risks deleting metrics before Prometheus scrapes them.

Organizationally, the **batch job owner** defines the grouping key, updates run status, publishes the expected schedule, and decides when a group retires. **Pushgateway operators** provide deletion/inventory tooling, monitor overdue groups, and assist with garbage collection. Never expect Prometheus to deduce "Pod was deleted, so delete metrics"—the gateway has no awareness of upstream Pod state.

## 4. Grouping Key: The Identity of a Metric Group

Pushgateway organizes metrics by **grouping key** in the HTTP URL path:

~~~text
/metrics/job/<JOB_NAME>{/<LABEL_NAME>/<LABEL_VALUE>}
~~~

`job` is mandatory. Additional stable labels can distinguish environments or business units:

~~~text
/metrics/job/nightly_reconciliation
/metrics/job/nightly_reconciliation/environment/prod
/metrics/job/nightly_reconciliation/environment/staging
/metrics/job/nightly_reconciliation/environment/prod/region/vn
~~~

These URLs represent **distinct groups**. A path containing `/environment/prod` does not match a group at `/job/nightly_reconciliation` alone, even though both share `job`.

| Rule | Recommended example | Why |
| --- | --- | --- |
| `job` represents the batch function | `nightly_reconciliation` | Keeps identity stable across runs |
| Add grouping labels only when genuinely distinct | `environment=prod`, `region=vn` if schedules differ | Lets you track separate schedules |
| Avoid tying to ephemeral Pods or nodes | No `pod_uid`, `hostname`, random `instance` | Prevents orphaned groups after rollouts |
| Avoid grouping per execution | No `run_id=2026-12-06-0200` by default | Each run creates a new group requiring cleanup |
| Avoid sensitive data | No tokens, emails, order IDs, or secret-bearing URLs | Labels leak via UI, API, logs, TSDB, and remote storage |

**Grouping keys in the URL take precedence** if the pushed metric body sets a label with the same name. For instance, `/environment/prod` in the URL enforces `environment="prod"` for that group.

Labels in grouping keys must have **valid names and proper encoding**. Values containing `/` or empty values require special encoding (`@base64` suffix on the label name and base64url encoding for the value). In manual scripts, pick short, stable job/label values without slashes; client libraries handle encoding automatically.

### 4.1. Pushgateway `job` vs. Prometheus Scrape Job

These are two separate concepts:

- `job="nightly_reconciliation"` in the **grouping key** identifies the batch job that pushed metrics.
- `job_name: pushgateway` in **scrape config** identifies the Pushgateway target Prometheus scrapes.

Without resolving label collisions, Prometheus overwrites `job="pushgateway"` on samples and renames the gateway's label to `exported_job`. Therefore, Pushgateway scrape configs need `honor_labels: true` to preserve the batch job's real `job` label.

## 5. Minimal Practice: From Job to Prometheus

Suppose a service-level batch job runs nightly and needs to report:

- Whether the last run succeeded or failed.
- Completion time of the last run.
- Duration of the most recent run.
- Records processed in that run.

All four fit **Gauges** capturing a snapshot of the most recent run. Do not default to Counters expecting Pushgateway to accumulate totals across independent executions.

### 5.1. Starting Pushgateway in a Lab Environment

If a Pushgateway already exists in your environment, use the provided internal endpoint. Locally, you can run:

~~~bash
docker run --rm --name prometheus-pushgateway \
  -p 127.0.0.1:9091:9091 \
  prom/pushgateway
~~~

This binds loopback on the host for testing without persistence. Production deployments require pinned versions, access controls, TLS, resource limits, backup/recovery plans, and operational guardrails.

Test the endpoint:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:9091/-/healthy
curl --fail --silent --show-error http://127.0.0.1:9091/metrics
~~~

The second command shows gateway self-monitoring metrics plus any pushed groups.

### 5.2. Pushing a Snapshot with HTTP PUT

The following example shows **illustrative output of a finished run**, not business execution code:

~~~bash
completed_at=$(date +%s)

cat <<EOF | curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: text/plain; version=0.0.4' \
  --data-binary @- \
  http://127.0.0.1:9091/metrics/job/nightly_reconciliation/environment/prod
# HELP batch_last_run_success Whether the most recent batch run succeeded (1=yes, 0=no).
# TYPE batch_last_run_success gauge
batch_last_run_success 1
# HELP batch_last_run_timestamp_seconds Unix completion time of the most recent batch run.
# TYPE batch_last_run_timestamp_seconds gauge
batch_last_run_timestamp_seconds $completed_at
# HELP batch_last_run_duration_seconds Duration of the most recent batch run in seconds.
# TYPE batch_last_run_duration_seconds gauge
batch_last_run_duration_seconds 4.2
# HELP batch_last_run_processed_records Number of records processed in the most recent run.
# TYPE batch_last_run_processed_records gauge
batch_last_run_processed_records 18750
EOF
~~~

**Execution notes:**

- The example uses Bash/Unix shell syntax; on Windows PowerShell use an equivalent body and HTTP request method.
- Each line in Prometheus text exposition format ends with LF; preserve line endings when constructing payloads manually.
- Never attach a Prometheus timestamp after a sample value (e.g., `metric 1 1760000000000`): Pushgateway **rejects pushes containing sample timestamps**. To record business timing, emit that timestamp **as a Gauge value**, like `batch_last_run_timestamp_seconds`.
- `--request PUT` with `--data-binary @-` sends **the entire snapshot** for that group. Every subsequent PUT must include all metrics you want to keep in that group.
- Check `curl`'s exit status inside the batch pipeline. If pushing fails, log/alert and handle retries or compensation. Never equate business job success with telemetry push success.

### 5.3. Prometheus Scraping Pushgateway

In Prometheus Server's config file:

~~~yaml
scrape_configs:
  - job_name: pushgateway
    honor_labels: true
    scrape_interval: 15s
    static_configs:
      - targets: ["pushgateway.monitoring.svc:9091"]
~~~

`pushgateway.monitoring.svc:9091` illustrates a Kubernetes Service. If Prometheus runs on the same host as a loopback-published container, replace it with an address reachable from the Prometheus process; `localhost` inside another container **does not** automatically reach the Pushgateway container.

After reloading a valid configuration, verify:

~~~promql
# Check Pushgateway scrape health.
up{job="pushgateway"}

# Batch job snapshot held by Pushgateway.
batch_last_run_success{job="nightly_reconciliation",environment="prod"}

# Last run completion time emitted by the batch job itself.
batch_last_run_timestamp_seconds{job="nightly_reconciliation",environment="prod"}
~~~

With `honor_labels: true`, pushed metrics retain `job="nightly_reconciliation"`. When no `instance` label is pushed by the job, Pushgateway sets `instance=""` so Prometheus does not attach the gateway's address to every batch metric. By contrast, `up{job="pushgateway"}` is generated by Prometheus for the scrape target and keeps the gateway's identity.

## 6. How PUT, POST, and DELETE Differ

Pushgateway's HTTP API uses standard methods, yet calling POST **does not** mean "add new increments to a counter."

| Operation | Scope of impact | Do older metrics in the same group remain? | Use case |
| --- | --- | --- | --- |
| `PUT /metrics/job/...` | Replaces **all metrics in the group** with the new body | Only metrics in the new body remain; others in the group are removed | Updating a complete batch outcome snapshot |
| `POST /metrics/job/...` | Replaces **metric families with matching names** in the group | Metric families with other names remain | Intentional partial updates, requiring stale-metric management |
| `DELETE /metrics/job/...` | Deletes the **entire group matching the exact grouping key** | No; other groups stay untouched | Job/group retired or cleaning up orphaned groups |
| `PUT` with empty body | Clears metrics in the group while updating push metadata | Differs from DELETE regarding `push_time_seconds` | Do not use to simulate full cleanup |
| `POST` with empty body | Keeps old metric families, updating only push timestamp | Yes | Does not prove the business batch actually ran |

For example, group `{job="nightly_reconciliation",environment="prod"}` initially holds `batch_last_run_success`, `batch_last_run_duration_seconds`, and `batch_last_run_processed_records`.

If you later `POST` only `batch_last_run_success`, the other metric families retain **values from the previous run**. Dashboards could display the new status alongside the old duration. For consistent per-execution snapshots, **`PUT` is usually easier to govern**.

If multiple processes push **concurrently to the same group**, later requests overwrite earlier ones. Coordinate so a single owner writes each group at a time, or split stable groups along truly independent units.

### 6.1. Testing Updates with PUT

Suppose the next run fails. Replace the whole snapshot, for example:

~~~bash
cat <<'EOF' | curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: text/plain; version=0.0.4' \
  --data-binary @- \
  http://127.0.0.1:9091/metrics/job/nightly_reconciliation/environment/prod
# TYPE batch_last_run_success gauge
batch_last_run_success 0
# TYPE batch_last_run_duration_seconds gauge
batch_last_run_duration_seconds 8.1
# TYPE batch_last_run_processed_records gauge
batch_last_run_processed_records 0
EOF
~~~

**Note:** this snippet intentionally omits `batch_last_run_timestamp_seconds` to demonstrate PUT semantics—that metric **vanishes from the group**. In real pipelines, always send **all four metrics**, including the new completion timestamp, if dashboards/alerts rely on them.

### 6.2. Deleting the Exact Group

If `nightly_reconciliation` is permanently retired and results no longer need to be exposed, delete the group:

~~~bash
curl --fail --silent --show-error \
  --request DELETE \
  http://127.0.0.1:9091/metrics/job/nightly_reconciliation/environment/prod
~~~

Never omit `/environment/prod` expecting it to delete labeled groups:

~~~text
DELETE /metrics/job/nightly_reconciliation
~~~

That URL deletes only the group with grouping key `{job="nightly_reconciliation"}`, **not** `{job="nightly_reconciliation",environment="prod"}`.

Per the API, a successful DELETE returns HTTP **202 Accepted** because deletion is queued asynchronously. **Read the group back** via UI/API or `/metrics` afterward; 202 alone does not prove data has vanished from downstream systems.

### 6.3. Why Not Use a Gateway-Wide Wipe API?

Pushgateway has an Admin API that can wipe all groups, though it must be explicitly enabled and affects **every group**. Never use it to clean up a single finished job. Delete the exact grouping key with `DELETE` and restrict API access by role.

## 7. Choosing Lifecycle Strategies by Batch Type

A frequent misconception is: "The batch job finished, should we DELETE immediately?" The answer depends on **data meaning and group lifecycle**.

### 7.1. Active Periodic Jobs: Retain the Latest Outcome

For a nightly job:

~~~text
Day 1  02:00  success=1, timestamp=T1  ── PUT same group
Day 2  02:00  success=1, timestamp=T2  ── PUT same group
Day 3  02:00  job did not run          ── no new PUT
Day 4  02:00  success=0, timestamp=T4  ── PUT same group
~~~

The group must stay on Day 3 so Prometheus can read `push_time_seconds` or `batch_last_run_timestamp_seconds` and detect the **missed schedule**. Deleting right after every successful run risks Prometheus missing the scrape—and eliminates visibility into the most recent run.

**Recommended design:** use a stable grouping key `job + environment`; on every completion (success or failure), `PUT` the new outcome; retain the group for as long as the job remains an active operational responsibility.

### 7.2. One-Off Jobs Retired Forever

A one-time migration job has no ongoing monitoring value once done. If using Pushgateway, establish:

1. **Observation window:** wait until Prometheus has scraped it, or keep state visible for a few hours?
2. **Completion proof:** job confirmed complete, result recorded in audit logs, and no PromQL consumers/alerts still depend on the group?
3. **Authorized cleaner:** which owner or automation invokes `DELETE` with the exact key?
4. **Cleanup verification:** gateway endpoint no longer lists the group; dashboards/alerts updated or retired.

Never push and `DELETE` within milliseconds just to "stay tidy": Prometheus will likely miss the scrape window, so telemetry **never reaches TSDB**.

### 7.3. Jobs with Concurrent Shards

If one logical job runs multiple independent shards, shards must not overwrite a single grouping key. Use a **bounded, stable** `shard` label, such as `shard="00"`, `shard="01"`, when per-shard monitoring is required. Avoid using execution UUIDs in grouping keys without a strict lifecycle cleanup mechanism.

When shard counts shrink, **delete the groups of removed shards**. Otherwise leftover `shard="old"` series remain active, inflating record sums or observed shard counts.

### 7.4. Cleanup When Renaming Jobs or Environments

Renaming `nightly_reconciliation` to `billing_reconciliation` causes the new pipeline to push to a new group. **The old group remains** because Pushgateway has no concept of replacement. Rollouts must include:

- Identifying old and new grouping keys.
- Confirming dashboards, alerts, and recording rules migrated to the new identity.
- Calling `DELETE` on the old group once consumers no longer need it.
- Verifying no leftover old cron/Pod keeps pushing and recreating the old group.

## 8. Metrics for Tracking Freshness and Failures

Pushgateway automatically generates gauges per group:

| Metric | Meaning | Note |
| --- | --- | --- |
| `push_time_seconds` | Unix timestamp of the last successful `PUT`/`POST` | Generated by gateway; **not** an event timestamp inside payload |
| `push_failure_time_seconds` | Unix timestamp of the last failed `PUT`/`POST` associated with the group | Payloads so malformed that group cannot be parsed will not update this |
| `batch_last_run_success` | Batch-defined Gauge, 1/0 for business outcome | Not computed automatically by gateway |
| `batch_last_run_timestamp_seconds` | Batch-defined Gauge for completion time | Helpful if delay exists between completion and push |
| `up{job="pushgateway"}` | Prometheus gateway scrape status | Does not represent individual batch job success |

### 8.1. Push Freshness

~~~promql
time() - push_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
}
~~~

`time()` is the Unix timestamp at PromQL evaluation time. This difference yields **seconds elapsed since the last successful push**, not since the last scrape.

For a job required daily with at most 3 hours slack past its 24-hour cycle:

~~~promql
(
  time() - push_time_seconds{
    job="nightly_reconciliation",
    environment="prod"
  }
) > 27 * 3600
~~~

The 27-hour threshold is illustrative. If the scheduler runs only on weekdays, checking "every 27 hours" fires false alerts over weekends. Model expected schedules accurately rather than treating a fixed age threshold as a calendar.

### 8.2. Distinguishing Missing Groups from Stale Groups

If a group was deleted or never pushed, the age query above returns **no series** rather than an infinite number. Check absence separately:

~~~promql
absent(push_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
})
~~~

`absent()` fires when no matching series exists, which **also triggers before the very first run**. During new rollouts, decide clearly when the group becomes expected.

### 8.3. Detecting Failed Runs

~~~promql
batch_last_run_success{
  job="nightly_reconciliation",
  environment="prod"
} == 0
~~~

If a job crashes before pushing its failure state, this metric may stay stuck at its prior `1`. Therefore monitor **both pushed status and push freshness**, plus group existence.

### 8.4. Detecting Failed Pushes

~~~promql
push_failure_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
}
>
push_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
}
~~~

This detects cases where the gateway recorded a failed push more recently than the last successful push. Rejected pushes whose bodies cannot be mapped to a group do not update per-group `push_failure_time_seconds`; also monitor gateway HTTP metrics and logs, e.g.:

~~~promql
sum(
  rate(pushgateway_http_requests_total{
    handler="push",
    code="400"
  }[5m])
)
~~~

Verify self-monitoring metric/label names against your running Pushgateway version. In addition to gateway metrics, batch scripts should log and surface errors whenever HTTP pushes fail.

## 9. Practical Alerting Rules for Scheduled Jobs

Suppose `nightly_reconciliation` must report within 27 hours. Example rule set:

~~~yaml
groups:
  - name: nightly-reconciliation
    interval: 1m
    rules:
      - alert: ReconciliationLastRunFailed
        expr: |
          batch_last_run_success{
            job="nightly_reconciliation",
            environment="prod"
          } == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Latest reconciliation run failed"

      - alert: ReconciliationNotPushedRecently
        expr: |
          time() - push_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          } > 27 * 3600
        for: 15m
        labels:
          severity: page
        annotations:
          summary: "No fresh reconciliation result pushed in over 27 hours"

      - alert: ReconciliationMetricsMissing
        expr: |
          absent(push_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          })
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Reconciliation metric group missing from Pushgateway"

      - alert: ReconciliationPushFailed
        expr: |
          push_failure_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          }
          >
          push_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          }
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Latest reconciliation metrics push failed"
~~~

Thresholds, severities, holiday exceptions, and `for` windows must be tuned to real schedules, expected run frequency, business SLOs, and on-call policies. Creating alerts before a job's first run can fire `ReconciliationMetricsMissing`; when retiring a job permanently, **remove or update expectation rules** alongside `DELETE`.

Also alert when Pushgateway itself fails to scrape:

~~~promql
up{job="pushgateway"} == 0
~~~

If Pushgateway disappears entirely from service discovery, add target-count or missing-target checks; `up==0` alone does not cover every scenario.

## 10. Cleaning Up Groups Properly and Verifying

### 10.1. Controlled Cleanup Workflow

Cleaning up a group is more than issuing `DELETE`. This workflow avoids accidental deletions or broken dashboards:

1. **Inventory:** record job name, exact grouping key, owner, schedule, pusher location, and all metric consumers (Prometheus, remote storage, Grafana, alerts).
2. **Confirm cleanup reason:** job permanently retired, shard removed, job/environment renamed, or leftover test group.
3. **Stop recreation sources:** disable old crons/workflows or update jobs still pushing under the old key.
4. **Migrate or remove consumers:** update recording rules, dashboards, alerts, and runbooks referencing the old group.
5. **`DELETE` the exact grouping key** via API; record HTTP response and logs.
6. **Readback:** inspect Pushgateway's UI or API, then watch subsequent scrapes to confirm the group disappears from exposition.
7. **Post-check:** verify no false missing-metric alerts fire and no stray old job recreates the group.

### 10.2. Inventory and Verification Example

Use Pushgateway's read-only API:

~~~bash
# Fetch active groups and metadata (JSON).
curl --fail --silent --show-error \
  http://127.0.0.1:9091/api/v1/metrics
~~~

In the JSON response, check for the group with `job="nightly_reconciliation"` and `environment="prod"`. Never conclude a group does not exist just because an instant PromQL query returns empty (Prometheus may not have scraped yet, selectors may mismatch, or remote backends may lag).

After `DELETE`, repeat the `GET`:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9091/api/v1/metrics
~~~

If the group vanished from Pushgateway while Prometheus still returns **historical** data, that is normal: deleting from the gateway **does not delete past samples from TSDB**; historical data stays until retention/compaction removes it. After subsequent scrapes omit the group, instant queries stop returning active series per Prometheus staleness rules, while range queries still show historical points.

### 10.3. If a Group Reappears After DELETE

Usually an old cron, stale instance, retry queue, or automation is still pushing to the same grouping key. Track down the active pusher and disable it at the scheduler/deployment level; a single `DELETE` cannot block future `PUT`/`POST` calls from recreating the group.

If multiple owners push to one group, resolve ownership before deleting; otherwise the group will keep getting overwritten or recreated.

### 10.4. Bulk Orphan Cleanup

You can build an admin tool that reads `GET /api/v1/metrics`, compares against an active job/scheduler registry, lists retired groups, and calls `DELETE`. Such tooling requires:

- **A source of truth** on owners and expected schedules, since a group idle for days may belong to a monthly job.
- A **dry-run / review** mode showing which groups would be deleted and why.
- Exclusion rules for one-off/test groups whose results are still needed.
- Least-privilege credentials and audit logs recording deleted grouping keys.
- Post-DELETE verification, bounded retries, and alerts if groups reappear.

Never invent a blanket "delete everything older than 24 hours" rule—Pushgateway omits a TTL specifically to avoid wiping groups with longer or irregular schedules.

## 11. Specific Risks: Cardinality, Data Integrity, and Performance

### 11.1. Putting `run_id` in Grouping Keys Causes Series Explosions

Suppose a job runs every 5 minutes (288 times/day) and each run pushes 20 series to a group keyed by `run_id`. Without cleanup:

~~~text
288 runs/day × 20 series = 5,760 new series per day
30 days ≈ 172,800 series solely from retained run groups
~~~

This illustrative calculation assumes one unique group per run and zero deletions; gateway metadata like `push_time_seconds` raises the count further.

Even with Prometheus retention enabled, Pushgateway keeps exposing old groups on every scrape, inflating active series, network traffic, and TSDB/remote-write cost. **TSDB retention does not fix stale groups still living in Pushgateway.**

### 11.2. Resetting Counters and Why Gauges Fit Last Runs

If every job execution starts a fresh process, an internal counter like `records_processed_total` starts back at 0 each run. When pushed repeatedly into a fixed group, Prometheus observes values like 100 → 300 → 80 → 120. Functions like `rate()` treat drops as counter resets, yet this is not a continuous monotonic counter, making throughput rates misleading.

For **most recent run results**, a Gauge `batch_last_run_processed_records` is far clearer. If you need cumulative totals across executions, aggregate in an appropriate store rather than expecting Pushgateway to sum increments.

### 11.3. Never Push Sample Timestamps Directly

Pushgateway rejects samples carrying explicit timestamps. Forcing event time as sample timestamp breaks the scrape model: TSDB sample timestamps reflect **when the gateway was scraped**, while business event time lives in a **Gauge value**. This also explains why charts appear "flat" for hours after a job exits—the gateway keeps exposing the same snapshot.

### 11.4. Pushed Data Is Not Guaranteed Durable Storage

Pushgateway can be configured with file persistence, yet by default a restarted Pushgateway loses in-memory state. Even with persistence enabled, it is not a transactional audit store. Important batch outcomes belong in durable business databases; Pushgateway provides **observability signals** about those outcomes.

In Kubernetes, manage persistent volumes and Pod restarts/reschedules according to your state-retention requirements; otherwise gateway restarts can trigger `absent()` alerts before the job's next scheduled run.

### 11.5. Metric Family Consistency Checks

The gateway merges metrics from many groups onto one `/metrics` endpoint. Metrics sharing a name must agree on type and avoid duplicate `(name, labelset)` series. Pushgateway can reject pushes with HTTP 400 when payloads conflict or collide with internal metrics.

Never disable consistency checks just for throughput without evaluating consequences: inconsistent payloads can cause **Prometheus scrapes to fail**, breaking visibility across all jobs on that gateway. On errors, check HTTP responses, gateway logs, and conflicting groups; fix the producer or cleanly delete the offending group.

## 12. Security and Authorization

Pushgateway exposes HTTP endpoints for both writes and deletes, meaning untrusted client access risks **overwriting or wiping another team's metrics**.

- Restrict push endpoints strictly to authorized batch jobs using NetworkPolicies, firewalls, or private networks.
- Configure TLS and HTTP auth appropriately. Pushgateway supports `--web.config.file` in compatible releases; secure both scrape and write/delete paths.
- Never expose Admin APIs or management endpoints publicly without clear operational need.
- Never embed tokens, passwords, emails, or sensitive identifiers in grouping-key URLs or metric labels.
- Never treat self-declared `job` or `environment` labels from pushers as authorization; Pushgateway does not isolate teams by label values.
- Bound group/series counts through design and monitoring to prevent runaway dynamic labels or push floods.

Keep **Prometheus's scrape credentials** separate from **batch jobs' push/DELETE credentials**. Behind a reverse proxy, you can restrict HTTP methods and paths per client role.

## 13. Incidents and Troubleshooting Matrix

| Symptom | Common causes | Remediation |
| --- | --- | --- |
| `up{job="pushgateway"}=1` yet batch missed schedule | Gateway healthy, old group still holds stale data | Alert on `time()-push_time_seconds` or business timestamp |
| `batch_last_run_success=1` stays green for days without runs | Reading stale snapshot as fresh outcome | Display age and check expected schedule |
| Job succeeded yet metrics are missing | Push failed, wrong group URL, Prometheus hasn't scraped, or wrong `honor_labels` | Check HTTP push status, gateway UI/API, scrape target, actual labels |
| Push returns HTTP 400 | Malformed format, sample timestamp attached, type conflict, or duplicate series | Inspect response body, logs, metric families, and newlines |
| `batch_last_run_duration_seconds` stuck at old value after POST | POST replaces only metric families with matching names | Use PUT for full snapshots or explicitly push every family |
| Group deleted yet historical queries still show numbers | TSDB still holds historical samples | Test instant queries after fresh scrapes vs. range queries |
| DELETE returns 202 yet group still appears briefly | Deletion is queued and takes time to process | Re-check API/UI shortly; investigate errors if it persists |
| Deleted group reappears | Old cron/job still pushing | Disable the old pusher and confirm ownership |
| Every run creates a new group | `run_id`, `pod_uid`, or dynamic label in grouping key | Use stable keys; inventory and clean up old groups |
| `job` label renamed to `exported_job` | Missing `honor_labels: true` on gateway scrape | Fix scrape config, reload, and verify PromQL selectors |
| `instance` shows gateway hostname | Scrape target labels overwrote batch labels | Enable `honor_labels: true`; omit `instance` on service-level jobs |
| `up=0` while `push_time_seconds` in gateway UI stays fresh | Prometheus → gateway scrape issue separate from push path | Inspect target URL, DNS, TLS, network, auth, and logs |
| Pushgateway restart wipes all groups | Persistence unconfigured or volume lost | Assess persistence requirements, configure storage, and plan recovery |
| One job's push breaks scrapes for the entire gateway | Inconsistent metric families, disabled checks, or corrupt payload | Identify conflicting group, fix producer, delete broken group |
| `absent()` alert fires right after retiring a job | Alert rule still expects the group to exist | Remove/update alert simultaneously with retirement and cleanup |

Diagnose from outside in: **scheduler/batch outcome → HTTP push status → Pushgateway UI/API → Prometheus Targets → ingested metric labels → PromQL/dashboards/rules**. This sequence cleanly separates stale data from real incidents.

## 14. End-to-End Practice Lab

Assume your system runs reconciliation every 24 hours and you own the job.

**Step 1 — Design the grouping key.** Choose `{job="nightly_reconciliation",environment="prod"}`. Explain why `run_id`, Pod name, and hostname are excluded.

**Step 2 — Push a simulated successful snapshot.** Use `PUT` from Section 5 with success status, timestamp, duration, and processed records. Verify via `GET /api/v1/metrics`.

**Step 3 — Configure scraping.** Add the Pushgateway scrape job with `honor_labels: true`, run `promtool check config`, and reload via your operational process. Inspect `up{job="pushgateway"}` and job metrics.

**Step 4 — Simulate a business failure.** `PUT` a fresh snapshot with `batch_last_run_success=0`, updating every metric for the run. Check whether `ReconciliationLastRunFailed` enters firing state after `for`.

**Step 5 — Simulate a missed schedule.** Stop pushing; watch `time()-push_time_seconds` grow over time. Test with a short lab threshold to observe the age alert without altering production thresholds prematurely.

**Step 6 — Verify cleanup.** Assume the job retires permanently. Update/remove expected dashboards and alerts, stop the scheduler, `DELETE` the exact group, and read back the gateway API. Confirm the group is gone and does not reappear.

**Step 7 — Observe historical data.** Query a window covering scrapes before `DELETE`. Explain why old data persists in TSDB even though Pushgateway deleted the group.

**Step 8 — Evaluate an anti-pattern.** Temporarily push with a fresh `run_id` label on each lab run, then explain group growth and series cardinality impact. Clean up every test group using each group's exact grouping key.

### Quick Check Questions

**1.** A 5-second job runs nightly while Prometheus scrapes every minute. Must you use Pushgateway?

*Hint:* Not strictly. For a service-level job that cannot stay up long enough to scrape, Pushgateway fits well; alternatives include the textfile collector for host-tied jobs, or logs/events depending on requirements.

**2.** Why should you avoid calling `DELETE` right after every periodic run finishes?

*Hint:* Prometheus might miss the scrape window; you lose visibility into the latest outcome and lose last-push timestamps for detecting missed schedules.

**3.** How do `PUT` and `POST` differ for metrics omitted from the new body?

*Hint:* `PUT` replaces the whole group and drops omitted metric families. `POST` preserves other metric families.

**4.** Does `DELETE /metrics/job/example` automatically delete `/metrics/job/example/environment/prod`?

*Hint:* No. They are distinct grouping keys and must be deleted at their exact URLs.

**5.** `up=1` yet `push_time_seconds` is 72 hours old. What can you infer?

*Hint:* Prometheus scrapes Pushgateway fine, yet the job has not pushed successfully in 72 hours. Either the job stopped running, pushes are failing, or its schedule is longer than 72 hours; check the schedule.

**6.** Why should `batch_run_finish_timestamp_seconds` be a Gauge holding Unix epoch seconds rather than a client-side sample timestamp?

*Hint:* Pushgateway rejects sample-attached timestamps; Prometheus sets sample timestamps to scrape time.

**7.** Should `run_id` go into the grouping key to track every execution?

*Hint:* Usually no. Pushgateway is not an event store; per-execution groups leave orphaned data and blow up cardinality. Use logs or databases for per-run history.

## 15. Deployment Checklist

- [ ] Batch job is genuinely short-lived, cannot be scraped reliably, and is service-level.
- [ ] Evaluated direct scraping, Node Exporter textfile collector, or logs/events as alternatives.
- [ ] Grouping key is bounded, stable, and clearly owned.
- [ ] No `run_id`, Pod UID, dynamic host, or sensitive data in grouping keys.
- [ ] Using `PUT` to replace full outcome snapshots with complete status and run timestamps.
- [ ] Clients check HTTP push responses, log/retry properly, and never silently ignore errors.
- [ ] Prometheus scrapes Pushgateway with `honor_labels: true`.
- [ ] Alerts distinguish gateway `up` from business `batch_last_run_success`.
- [ ] Alerts cover failures, overdue pushes, and missing metrics/groups.
- [ ] Groups remain active throughout the lifecycle of expected periodic jobs.
- [ ] Process exists to `DELETE` exact grouping keys when jobs, shards, or environments retire permanently.
- [ ] Post-`DELETE` checks confirm removal in Pushgateway UI/API and verify old pushers do not recreate groups.
- [ ] Policies govern historical TSDB data and dashboards/rules after group cleanup.
- [ ] Push/delete authorization, TLS/auth, networking, and Pushgateway resources are locked down.
- [ ] Monitoring tracks group/series counts, HTTP errors, scrape health, and gateway load.
- [ ] Governance/audit records exist for critical data cleanup operations.

**Takeaway:** Pushgateway makes short-lived batch outcomes scrapeable by Prometheus **after a job exits**, yet it **never knows on its own when data stops being valid**. Keep a stable group when you need visibility into latest outcomes and push freshness; delete the exact group once a job retires or an identity stops being used. In both phases, label design, push error checking, missed-schedule detection, and group cleanup remain the responsibility of the job and monitoring owners.

## References

- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/)
- [Prometheus — Pushing metrics](https://prometheus.io/docs/instrumenting/pushing/)
- [Prometheus Pushgateway — README and HTTP API](https://github.com/prometheus/pushgateway)
- [Prometheus — Configuration, scraping, and honor_labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus Node Exporter — Textfile collector](https://github.com/prometheus/node_exporter#textfile-collector)