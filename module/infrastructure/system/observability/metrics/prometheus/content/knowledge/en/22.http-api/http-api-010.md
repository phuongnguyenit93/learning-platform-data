# Admin API for Snapshots or Data Deletion: Enable Conditions, Scope, and Consequences

Prometheus stores metrics used for incident investigation, Grafana dashboards, and alerting rules. Disk usage is nearing capacity; a teammate suggests “just calling the API to delete old metrics fast.” Another wants to back up data for a host migration using the snapshot API. Both operations live inside the **TSDB Admin API**, yet carry vastly different risks and outcomes: **snapshot creates a backup copy of data**, whereas **delete_series marks selected samples deleted from queryable datasets**, risking loss of vital monitoring history.

This lesson belongs to the **HTTP API** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It links the metric lifecycle (scrape → TSDB → PromQL → recording/alerting rules → Grafana) with data-administration operations. The goal is not to encourage running deletion APIs in production; the goal is **understanding opt-in conditions, permissions, operational scope, pre/post checks, consequences and recovery limits**, and knowing when safer operational alternatives apply.

> **Risk classification:** all POST/PUT commands to <code>/api/v1/admin/tsdb/*</code> in this lesson are **examples for isolated lab machines only**. They **must not be run against live systems** from this document. In production, confirm exact instance, backup, change approver, concrete labels/time range, downstream impact, and recovery plan before executing any potentially data-losing operation.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish read-only HTTP APIs from data-mutating TSDB Admin APIs.
2. Name the exact flag <code>--web.enable-admin-api</code>, its default state, and how it differs from <code>--web.enable-lifecycle</code>.
3. Read the <code>snapshot</code>, <code>delete_series</code>, and <code>clean_tombstones</code> endpoints, methods, parameters, and responses.
4. Explain <code>skip_head</code> and the difference between compacted TSDB blocks and data still in head/WAL.
5. Design a verified backup workflow: create snapshot → inspect directory → copy off-host → test restore.
6. Predict deletion scope using <code>match[]</code>, <code>start</code>, <code>end</code>; understand the consequence of omitting time bounds.
7. Separate logical tombstone deletion from physical disk cleanup via <code>clean_tombstones</code>/compaction.
8. Understand why local Prometheus deletion **does not automatically delete** copies in remote storage, replicas, snapshots, and backups.
9. Explain why a series can still appear in metadata even after its samples are marked deleted.
10. Verify impacts on Grafana, recording/alerting rules, PromQL queries, cardinality, and audit logs.
11. Use read-only APIs to investigate a change **before** authorizing any write action.
12. Build a runbook with least-privilege admin access, monitoring, verification, rollback, and alternatives.

## 2. Scope: local TSDB of a single Prometheus server

Prometheus maintains its own TSDB storing time series by **metric name + label set**, with each series holding timestamped samples:

~~~text
http_requests_total{
  service="checkout",
  environment="prod",
  job="checkout-api",
  instance="pod-a"
}

2026-12-01T12:00:00Z  1000
2026-12-01T12:00:15Z  1017
2026-12-01T12:00:30Z  1031
~~~

That is a Counter **comprising cumulative snapshots** across scrapes. Deleting samples in an interval breaks the basis for computing <code>rate()</code>, <code>increase()</code>, error-rate alerts, and historical graphs. Deleting even a few samples can introduce **data gaps** right in the middle of calculation windows.

Local TSDB comprises two regions to distinguish:

| Component | Function | Impact on snapshot/deletion |
|---|---|---|
| **Head** | Recent data being ingested, mostly in memory and head chunks | Can be included in snapshots; <code>skip_head=true</code> intentionally omits it |
| **WAL** | Write-ahead log helping TSDB recover head data on restart | Never treat ad-hoc file copying on a live server as a consistent backup |
| **Persistent blocks** | Disk blocks containing index/chunks/metadata | Snapshots back up blocks; tombstones mark samples inside blocks deleted |
| **Tombstones** | Records of logically deleted sample intervals | Queries hide those samples, yet physical bytes aren't necessarily reclaimed |
| **Compaction/cleanup** | Merges blocks, strips deleted data, enforces retention | Disk/I/O overhead spikes while running |

**The scope is strictly the TSDB of the Prometheus instance receiving the request**, not automatically the entire monitoring fleet across HA replicas, Thanos/Mimir/Cortex/VictoriaMetrics, remote write/read, Grafana caches, or offsite snapshots.

## 3. API classification table to avoid calling the wrong endpoint

| API group | Example endpoint | Typical method | Mutates TSDB? |
|---|---|---|---|
| Sample queries | <code>/api/v1/query</code>, <code>/api/v1/query_range</code> | GET/POST depending on endpoint | No |
| Series/label discovery | <code>/api/v1/series</code>, <code>/api/v1/labels</code>, <code>/api/v1/label/.../values</code> | GET (some support POST) | No |
| TSDB status | <code>/api/v1/status/tsdb</code> | GET | No |
| Snapshot | <code>/api/v1/admin/tsdb/snapshot</code> | **POST/PUT** | **Yes: creates on-disk snapshot** |
| Delete by selector/range | <code>/api/v1/admin/tsdb/delete_series</code> | **POST/PUT** | **Yes: marks data deleted** |
| Clean tombstones | <code>/api/v1/admin/tsdb/clean_tombstones</code> | **POST/PUT** | **Yes: rewrites/deletes disk data** |
| Reload config | <code>/-/reload</code> | POST/PUT | Reloads active config/rules, **not delete_series** |

Key distinction: **<code>/api/v1/series</code> only lists series metadata; it is not a series deletion API**. Nor should you send HTTP <code>DELETE</code> to <code>/api/v1/series</code> in modern Prometheus APIs. Always follow the methods and endpoints **documented for your running version**.

## 4. Enable condition: <code>--web.enable-admin-api</code>

The TSDB Admin API is **disabled by default**. To invoke snapshot/delete/clean over HTTP, Prometheus must be launched with:

~~~text
--web.enable-admin-api
~~~

This is a **Prometheus process command-line flag**, not a <code>scrape_config</code> or <code>global:</code> key in <code>prometheus.yml</code>. Depending on deployment, it is configured in systemd units, container args, or compatible Deployment/Prometheus Operator manifests.

Comparison:

| Flag | Default | What it unlocks |
|---|---|---|
| <code>--web.enable-admin-api</code> | **false** | Enables TSDB Admin APIs: snapshot, delete_series, clean_tombstones |
| <code>--web.enable-lifecycle</code> | **false** | Enables management endpoints <code>/-/reload</code> and <code>/-/quit</code> |

**Enabling lifecycle does not enable the admin API**, and vice versa. Admin endpoints have no built-in second confirmation prompt once enabled; HTTP access must be gated by auth, authorization, and network boundaries.

### Verifying active flags

On a Prometheus instance where you have read access, inspect **active flags**:

~~~bash
# Read-only; returns currently active command-line flags.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Look for keys <code>web.enable-admin-api</code> and <code>web.enable-lifecycle</code>. Exact JSON representation depends on server version. Status reflects **the server answering that URL**; behind proxies or HA replicas, never assume all instances match.

In production, **never enable the flag just to “test if the API works.”** Enabling it opens a data-mutating surface requiring approved change control, network protection, and proxy/gateway auditing.

## 5. Secure access model

Prometheus HTTP endpoints expose infrastructure topology and impact availability; Prometheus security docs **advise against exposing APIs directly to the public Internet**.

Protective layers should include:

1. **Network isolation:** allow admin API access only from management networks or controlled bastions; never expose management ports on public load balancers.
2. **Authentication and authorization:** reverse proxies/API gateways or version-supported HTTP TLS/auth; restrict mutating POST/PUT calls strictly to authorized personnel.
3. **TLS:** encrypt payloads/queries/credentials in transit; verify certificates rather than disabling TLS validation for convenience.
4. **Action-level permissions on gateways:** dashboard viewers must never automatically inherit TSDB deletion rights.
5. **Change approval:** record instance, namespace/cluster, selector, time bounds, reason, owner, and ticket/incident before executing.
6. **Audit trail:** log who/what executed the action, timestamp, method, path, response, and approved scope—excluding secret tokens.
7. **Impact bounds:** verify backup bucket/disk permissions, free space, rate limits, and network capacity.
8. **Privilege separation:** never assume GET access justifies POST/PUT deletion rights.

In deployments where all Prometheus traffic flows through one reverse proxy lacking per-endpoint/method authorization, **enabling the admin API lets every HTTP caller mutate TSDB data**. Address that gap before enabling the flag in shared environments.

## 6. Safety decision flow

~~~mermaid
flowchart TD
    A["TSDB data management need"] --> B{"Backup or delete?"}
    B -->|Backup| C["Assess snapshot<br/>head, disk, scope"]
    B -->|Delete| D["Confirm rationale<br/>series + time range"]
    C --> E["Approval & permissions<br/>admin API in trusted network only"]
    D --> F["Preview with GET APIs<br/>and save evidence"]
    F --> G["Restorable backup/snapshot<br/>and rollback plan"]
    G --> E
    E --> H{"Isolated lab or approved change?"}
    H -->|No| I["Stop: continue read-only investigation"]
    H -->|Yes| J["Call exact POST/PUT API<br/>monitor response"]
    J --> K["Readback via query/API/disk<br/>check downstream"]
    K --> L["Confirm & close change<br/>or controlled restore"]
~~~

**Stop at reading and preparation** if you don't know how many series a selector matches, lack restore capability, lack free space for snapshots, don't understand remote/HA topology, or lack approval to delete.

## 7. Snapshot API: function and response

Endpoint:

~~~http
POST /api/v1/admin/tsdb/snapshot
PUT /api/v1/admin/tsdb/snapshot
~~~

**Illustrative example on an isolated lab with admin API enabled**:

~~~bash
# MUTATING: run ONLY in authorized LAB; NEVER in production.
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Successful response looks like:

~~~json
{
  "status": "success",
  "data": {
    "name": "20261206T030000Z-EXAMPLE"
  }
}
~~~

<code>EXAMPLE</code> is illustrative; Prometheus generates the actual suffix. The returned string is **the snapshot directory name**, not metrics embedded in the HTTP response. The snapshot resides at:

~~~text
<storage.tsdb.path>/snapshots/<data.name>
~~~

If the server runs with <code>--storage.tsdb.path=/prometheus</code>, an example path inside the container is:

~~~text
/prometheus/snapshots/<data.name>
~~~

Key facts:

- The API **creates the snapshot server-side**; running curl on a laptop does not download block files to the laptop.
- Snapshots cover **local TSDB data at snapshot time**; you cannot pass <code>match[]</code> to snapshot only one service like `delete_series`.
- JSON success **does not prove** data is safely backed up off the disk/node.
- Verify the directory contains valid data, permissions allow copying, free space suffices, and restore procedures have been tested.
- Snapshots need their own retention and access controls; leaving them sitting inside the data directory consumes disk and worsens disk-full incidents.

## 8. <code>skip_head</code>: one small param that can drop recent data

The Snapshot API supports query parameter:

~~~http
POST /api/v1/admin/tsdb/snapshot?skip_head=true
~~~

Meaning:

- **Omitted or <code>skip_head=false</code>:** includes current head data per Prometheus's snapshot mechanism.
- **<code>skip_head=true</code>:** skips data **sitting only in the head and not yet compacted into persistent blocks**; the snapshot can therefore **omit recent data**.

Example:

~~~bash
# MUTATING: illustrative when intentionally accepting omitted head data.
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
~~~

<code>skip_head=true</code> can make sense when backing up stable on-disk blocks to reduce head-processing cost while **accepting a gap for recent data**. It is **unsuitable** when your Recovery Point Objective (RPO) is near real-time and cannot lose the last few hours of metrics.

Head window duration varies with compaction schedule, version, and workload; never promise `skip_head` “loses at most 5 minutes.” Inspect block min/max timestamps in the snapshot and verify against RPO requirements.

### Snapshot vs. direct directory copy

Copying <code>/prometheus/data</code> arbitrarily while TSDB is actively writing can produce inconsistent file states. Storage docs recommend **snapshots** for backups. When copying backup files, avoid grabbing live mutating WAL/head directories and treating them as a consistent snapshot.

A backup is only valuable when **readable, off-host/independent of the failing node, and tested for restore**. Having <code>data.name</code> without copying or testing restore does not satisfy recovery requirements.

## 9. Snapshot consequences: never assume “backup done”

| Risk | Mechanism | Control |
|---|---|---|
| Disk full | Snapshots create/link files inside data dir, increasing storage footprint | Budget free space and monitor disk before/after |
| Shared failure domain | Snapshot sits on the same PV/host | Copy to independent storage, verify checksums/objects |
| Missing recent data | Using <code>skip_head=true</code> | Align with RPO and inspect block coverage |
| Metadata exposure | Labels may hold topology or sensitive values | Restrict access, encrypt, enforce retention |
| Performance disruption | Snapshot/copy consumes I/O and bandwidth | Schedule off-peak, throttle copy concurrency, monitor |
| Assuming remote data is backed up | Snapshot only covers local TSDB of this instance | Maintain separate DR strategy for remote store/HA |
| Unverified restore | Checking HTTP 200 alone | Periodically test restores into isolated sandboxes |
| Stale snapshots left behind | Missing lifecycle cleanup | Delete old snapshots safely once off-node backup is verified |

**Snapshots do not pause scraping**, nor do they freeze Prometheus, Grafana, Alertmanager, and ConfigMaps together as one atomic image. Full DR also requires backing up Prometheus configs, rule files, alert routing, dashboard definitions, and secrets per proper governance policies.

## 10. Checklist for restoring from a snapshot

When restoring, follow a controlled runbook instead of copy-pasting commands onto a live instance:

1. **Identify source:** snapshot ID, off-node backup location, creation date, Prometheus version, min/max timestamps, and retention.
2. **Identify target:** an **isolated** Prometheus, stopped or unstarted, using a **fresh empty TSDB path**.
3. **Protect live data:** never overwrite a live production TSDB directly.
4. **Stage blocks:** copy snapshot block directories per storage format docs, fixing ownership/permissions and **never mixing overlapping blocks arbitrarily**.
5. **Avoid mismatched head/WAL:** never assume live WAL from another point in time can be grafted onto snapshot blocks safely.
6. **Start target:** launch a compatible version, check logs for TSDB/compaction errors, and wait for readiness.
7. **Cross-check:** query key metrics/time ranges against expected baselines—especially recording rule samples, buckets, `job/instance/service` labels, and known traffic windows.
8. **Verify RPO/RTO:** does data cover up to the committed point, and did recovery finish within SLA?
9. **Rehearse failover:** if shifting Grafana/alerts to the restored target, plan DNS/datasource/Alertmanager changes to avoid duplicate paging.
10. **Document change log:** outcome, caveats, missing intervals, and reversion steps.

This lesson **avoids prescribing raw delete/copy commands onto live production TSDB**, as block layout and timing must always be verified for each specific environment.

## 11. Delete Series API: does not delete metrics at the exporter

Endpoint:

~~~http
POST /api/v1/admin/tsdb/delete_series
PUT /api/v1/admin/tsdb/delete_series
~~~

It **marks samples of series matching a selector within a specified time range as deleted from local TSDB queries**. It does not edit instrumentation code, remove <code>Meter</code>s in Spring Boot, alter scrape/discovery configs, or stop a target from emitting the same metric name again.

### Parameters

| Parameter | Required? | Meaning | Risk |
|---|---|---|---|
| <code>match[]</code> | **Yes, at least one** | PromQL series selector identifying target series | Broad selector hits thousands/millions of series |
| <code>start</code> | No | Deletion start timestamp, RFC3339 or Unix timestamp | Omitting starts from the earliest stored timestamp |
| <code>end</code> | No | Deletion end timestamp, RFC3339 or Unix timestamp | Omitting extends to the latest stored timestamp |

**Danger:** omitting both <code>start</code> and <code>end</code> can delete **the entire sample history of matched series** in local TSDB. Narrowing the selector alone is unsafe if historical data needs preserving.

Operational policy should **always require both `start` and `end`** for bounded deletions; full-history deletion requires explicit separate change approval, never accidental parameter omission.

### Scope comparison examples

| Selector/time range | Potential impact |
|---|---|
| <code>match[]=http_requests_total</code> without start/end | **All labels** of the metric across **all stored time** |
| <code>match[]={__name__="http_requests_total",job="api"}</code> | All series of that metric for job `api`—still very broad |
| <code>match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}</code> | Only labelsets matching all three; still needs `start/end` |
| <code>start=2026-12-01T10:00:00Z</code> + <code>end=2026-12-01T10:05:00Z</code> | Only the specified time window of matched series |

<code>match[]</code> is a **series selector**, not a filename. Writing <code>{job="api"}</code> matches **every metric of that job**, not just one metric; include <code>__name__</code> to constrain to a specific metric name.

### Repeated <code>match[]</code>

The API accepts multiple <code>match[]</code> arguments. Each selects series matching that selector (union); **never assume** sending two selectors applies “AND between both conditions” to narrow scope. To require a labelset to satisfy both `job` and `instance` simultaneously, put them **in the same selector**:

~~~promql
{__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}
~~~

This is crucial in automation. Extra `match[]` selectors **broaden** blast radius rather than acting like chained filters.

## 12. Read-only example to preview before deleting

The first step must always be **read-only** previewing and evidence capture. On a hypothetical Prometheus with job <code>admin-api-lab</code>, run:

~~~bash
# READ-ONLY: list labelsets matching the selector.
# -g disables curl URL globbing, helpful when parameter names contain [].
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
~~~

Verify <code>data</code> returns the expected **labelsets**, e.g.:

~~~json
{
  "status": "success",
  "data": [
    {
      "__name__": "lab_requests_total",
      "job": "admin-api-lab",
      "instance": "sandbox-a"
    }
  ]
}
~~~

This is **illustrative JSON**, not output from a live run. Metadata endpoints show matching series identities, **not a guarantee samples exist strictly inside that range**, especially after deletions. Therefore also query actual samples:

~~~bash
# READ-ONLY: inspect raw Counter at a timestamp inside the target window.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'time=2026-12-01T10:03:00Z'
~~~

Or use <code>/api/v1/query_range</code> with <code>start/end/step</code> to inspect samples across multiple timestamps; save the input baseline as evidence for readback. **Do not treat metadata previews as an exact dry-run guaranteeing exact deleted sample counts**—the admin endpoint has no built-in dry-run mode.

## 13. Lab-only Delete Series example with prior confirmation

Only after having real lab data, a separate snapshot backup, a selector matching strictly the intended series, and approved scope, an illustrative command is:

~~~bash
# MUTATING / DANGEROUS: ISOLATED LAB ONLY. NEVER run in production.
# --get puts parameters in query string, -X POST keeps HTTP method POST.
# Send ONE request only; -w prints HTTP status of this single call.
curl -g -sS -o /dev/null -w '%{http_code}\n' -X POST --get \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z' \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series'
~~~

Per documented Prometheus API behavior, success returns HTTP **<code>204 No Content</code>** (empty body). Hence the example uses <code>-w</code> to print the status code of **that single request**. Afterward, use only GET APIs for readback; never re-send DELETE/POST just to see the status code again. Never use <code>curl -I</code> (HEAD) to verify deletion.

### Never omit time bounds when copy-pasting

~~~text
DANGEROUS:
POST /api/v1/admin/tsdb/delete_series?match[]=http_requests_total

Safer in scope (still MUTATING):
POST /api/v1/admin/tsdb/delete_series
  match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}
  start=<verified RFC3339>
  end=<verified RFC3339>
~~~

Even with an exact selector and narrow window, the operation **destroys queryability of the marked samples**; there is no built-in instant undo button.

## 14. Selective deletion does not stop ongoing scraping

A classic operational mistake:

1. An ops team deletes history of <code>http_requests_total{job="api"}</code> from TSDB.
2. The exporter continues exposing <code>http_requests_total</code> on <code>/metrics</code> every 15 seconds.
3. Prometheus keeps scraping and writing **new samples** after the deleted interval.
4. Grafana shows the metric again minutes later, leading the operator to think `delete_series` “didn't work.”

**`delete_series` acts on already-stored data**, not as a filter against future ingestion. To stop ingesting a metric or cut cardinality, update instrumentation, <code>metric_relabel_configs</code>, scrape targets, or pipeline cleanly, and let retention/compaction expire old data per policy.

When wrong or sensitive labels were accidentally ingested:

- Stop further ingestion at the source/pipeline first.
- Inventory data across local, remote, backups, snapshots, and replicas.
- Delete per security/compliance procedures; never declare “deleted everywhere” after one local API call.

## 15. Tombstones: why `204` doesn't mean disk space was freed

When <code>delete_series</code> runs, Prometheus writes **tombstones** marking sample intervals as deleted. The query engine excludes them from results, yet underlying chunk files may still hold the original bytes on disk until compaction or explicit cleanup runs.

~~~text
Before delete_series:
TSDB block → chunks hold [t1, t2, t3, t4, t5]
PromQL query → sees valid samples in window

After delete_series over [t2, t4]:
TSDB block + tombstones mark samples in [t2, t4] excluded
PromQL query → omits deleted samples
Disk → bytes don't necessarily drop immediately

After compaction or clean_tombstones:
Affected blocks/chunks are rewritten per TSDB mechanics
Disk → space may be reclaimed depending on size and conditions
~~~

This yields three key facts:

| Effect | After <code>delete_series</code> | After cleanup/compaction |
|---|---|---|
| Queryability of selected samples | **Excluded** from query datasets | Remains excluded |
| Disk bytes held by old chunks | **May still remain** | May be reclaimed |
| Series label metadata | **May still appear** | Not guaranteed to vanish immediately per API contract |
| Copies in remote storage/backups | Untouched by local API | Still untouched by local cleanup |
| Future samples from scrapes | Still ingested normally | Still ingested normally |

If you urgently need free disk space right now, <code>delete_series</code> **is not an instant disk-free button**. Check retention, ingest rate, WAL/head size, compaction, and disk headroom first.

## 16. Clean Tombstones API: separate physical cleanup step

Endpoint:

~~~http
POST /api/v1/admin/tsdb/clean_tombstones
PUT /api/v1/admin/tsdb/clean_tombstones
~~~

This operation takes no <code>match[]</code> or time range; it triggers processing of deleted-marked data and tombstone cleanup on local TSDB. On success, it returns HTTP **204 No Content**.

**LAB-ONLY** example after an approved <code>delete_series</code> call:

~~~bash
# MUTATING / DANGEROUS: isolated lab only, after backup and verifying disk headroom.
curl -sS -o /dev/null -w '%{http_code}\n' -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
~~~

**Never call it reflexively just because delete returned 204.** Often you can let scheduled compaction clean tombstones naturally and avoid I/O spikes. Before running manual cleanup, check:

- Volume of deleted data and number of affected blocks.
- Whether free disk space suffices to rewrite/compact blocks.
- Whether CPU, I/O, and live queries can tolerate resource contention.
- Whether the underlying storage (local SSD, PVC, container) handles Prometheus file rewrites properly.
- Whether backups, compaction, or remote shippers run concurrently.
- Whether rollback and recovery steps are documented if cleanup fails mid-way.

<code>clean_tombstones</code> is not a cheap “run repeatedly to speed up cleanup” trick; if no tombstones exist, it brings no meaningful benefit.

## 17. Metadata still appears after deletion: separating index from samples

Prometheus API docs explicitly note: deleting samples via <code>delete_series</code> **does not necessarily prevent series metadata from appearing in metadata queries**, even after cleaning tombstones.

Example:

~~~bash
# READ-ONLY: check labelsets by selector and time range.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
~~~

If metadata still returns the metric name after deletion, **do not conclude deletion failed from this alone**. Instead:

1. Capture a snapshot/readback of **raw sample queries** prior to the change.
2. Query raw samples inside **the exact deleted time range** after the change.
3. Query a range **outside the deletion scope** to verify preserved data remains intact.
4. Check TSDB/logs/compaction to see physical cleanup progress.
5. Check separate replicas/remote endpoints if dashboards query multiple sources.

### Do not use a current-time query to prove history was deleted

~~~promql
lab_requests_total{job="admin-api-lab"}
~~~

An instant query at current time may still return the series if the exporter scraped again; it **does not check** the historical range you deleted. Use `query_range` with explicit <code>start/end</code> and inspect samples/timestamps rather than relying on Grafana autocomplete entries.

## 18. Readback via `query_range`: verify both deleted and retained windows

Suppose the approved window was 10:00–10:05 UTC on Dec 1, 2026:

~~~bash
# READ-ONLY: inspect data inside the processed window.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z' \
  --data-urlencode 'step=15s'

# READ-ONLY: verify out-of-scope window, e.g., 10:10–10:15 UTC.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:10:00Z' \
  --data-urlencode 'end=2026-12-01T10:15:00Z' \
  --data-urlencode 'step=15s'
~~~

**Note on instant selectors in `query_range`:** at each evaluation timestamp, an instant selector can pick the latest sample **within lookback**. Thus if you deleted samples only over a narrow window, `query_range` may still show an older value carried forward from before the gap at some steps. That does not prove original samples inside the window survived.

For accurate verification, combine:

- `query_range` to check graph values and returned timestamps.
- A PromQL range selector `lab_requests_total{...}[5m]` via instant query at a chosen timestamp to inspect **raw samples inside the window**, avoiding lookback-reused values.
- Comparison against pre-change baseline data and checks at both boundaries.
- Ensuring `query_range` `step` is fine enough relative to scrape interval.

In Grafana, remember panels involve step/lookback behavior; visual gaps and raw sample presence do not always align 1-to-1.

## 19. Consequences for Counters, histograms, and PromQL

Deleting Counter samples impacts:

~~~promql
rate(http_requests_total[5m])
increase(http_requests_total[1h])
resets(http_requests_total[1h])
~~~

Depending on remaining samples, `rate` can turn empty when fewer than **two samples** remain, or compute over sparser points. Prometheus detects Counter resets from **surviving selected samples** and cannot reconstruct deleted changes.

For classic histograms:

~~~text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.3",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_count{...}
http_request_duration_seconds_sum{...}
~~~

Deleting only <code>_bucket</code> series over an interval while keeping <code>_count</code>/<code>_sum</code> breaks or empties <code>histogram_quantile()</code> while mean (`sum/count`) still shows numbers. Conversely, deleting <code>_count</code> while keeping buckets skews latency SLO ratios because numerator and denominator no longer share coverage.

### Example impact on alerts

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.8
~~~

If bucket data disappears, the expression may **return no elements**; Pending alerts can reset, and Firing alerts can resolve or enter `keep_firing_for`. That **does not mean latency actually recovered**. Post-deletion, monitor scrape health/rule evaluation and note telemetry unavailability in incident timelines.

## 20. Consequences for recording rules and alerting rules

Recording rules periodically precompute raw metrics:

~~~yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
~~~

This creates:

~~~promql
service:http_requests:rate5m
~~~

as a distinct recorded series in TSDB. Deleting historical **raw** <code>http_requests_total</code> **does not automatically hunt down and delete previously recorded samples derived from it**; recorded samples are independent stored data. The reverse also holds: deleting recorded series leaves raw Counters intact.

Consequences:

- Dashboards querying raw metrics go blank while dashboards reading recorded series still show numbers.
- Deleting samples inside the current window can cause the next recording rule evaluation to emit partial/empty results, leaving a gap.
- Rules and alerts querying recorded metrics may still read old values via lookback until stale/expired.
- Alertmanager does not automatically know “delete_series ran, send maintenance notice”; plan communication/silences separately if telemetry gaps are expected.
- Deleting metrics never fixes a buggy recording rule; fix the rule expression/labels/name instead while preserving raw analytical data.

## 21. Consequences for Grafana: missing data is not a healthy system

Suppose a dashboard panel runs:

~~~promql
sum by (service) (rate(http_requests_total{job="api"}[5m]))
~~~

After deleting samples in that window, the panel can flip to **No data**, rather than <code>0 req/s</code>. Never configure “No data” to show green or zero by default and assume the API has zero errors.

Check:

1. Which Prometheus instance does the Grafana datasource point to? Is there an HA query proxy/Thanos?
2. Does the panel read raw metrics or independently stored recording series?
3. Do the time picker, `query_range` step, PromQL lookback, and range selectors overlap the deleted interval?
4. Could remote-read backfill data from another store?
5. How are Grafana alerting rules configured for `No data`/`Error`?

**When telemetry vanishes due to admin actions**, on-call notes must separate **data unavailable** from **service healthy**. Never infer zero user impact from a blank panel.

## 22. Remote write, remote read, HA, and copies

In real architectures:

~~~mermaid
flowchart LR
    APP["Exporters / targets"] --> A["Prometheus replica A<br/>local TSDB A"]
    APP --> B["Prometheus replica B<br/>local TSDB B"]
    A --> R["Remote write / long-term store"]
    B --> R
    A --> SA["Snapshot A"]
    B --> SB["Snapshot B"]
    R --> Q["Grafana / query proxy"]
    A --> Q
    B --> Q
~~~

Sending <code>POST /api/v1/admin/tsdb/delete_series</code> to replica A modifies only the local TSDB serving that endpoint. It **does not automatically propagate deletion** to replica B or remote backends, nor does it invalidate previously taken snapshots.

| Storage location | Deleted by API on replica A? | What to check |
|---|---|---|
| Local TSDB A | Yes, within selector/time range | Readback sample queries and tombstones |
| Local TSDB B | **Not automatically** | Separate procedure if truly required |
| Remote write backend | **Not automatically** | Backend's own deletion/retention APIs; compliance policy |
| Remote read endpoint | Not directly | Queries can re-surface data “deleted” on A |
| Object storage/Thanos blocks | Not directly | Dedicated block management and retention workflows |
| Snapshots/backups A/B | Not directly | Storage, access control, backup expiry schedules |
| Grafana cache/query layer | Not directly | Cache TTLs, refresh, downstream access |

Hence “API returned 204” never equals “every copy of this data was permanently erased.” For sensitive data leaks or legal erasure mandates, coordinate across **the entire data lineage** per applicable compliance standards; the local API alone does not fulfill that.

## 23. Snapshotting and deleting together: order determines recoverability

A deletion plan often requires a **verified snapshot** first because:

- A mistyped selector can mark critical history deleted.
- Once `clean_tombstones` or compaction purges physical bytes, recovery requires a backup covering that span.
- A backup sitting on the same nearly-full disk offers zero protection against node/PV failure.
- Creating a snapshot **after deletion** creates a consistent TSDB view that already excludes the deleted samples.

Recommended sequence when a backup is needed for rollback:

~~~text
1. Document scope + approval
2. READ-ONLY preview of labelsets and raw samples
3. Create appropriate snapshot (including head if required)
4. Copy snapshot off-node, verify restore
5. Confirm sufficient disk headroom and maintenance window
6. Execute delete_series ONCE with approved selector+start+end
7. Readback deleted span + out-of-scope spans
8. Run clean_tombstones ONLY if justified and disk headroom permits
9. Check Grafana/recording/alerting/remote copies
10. Update audit/change record; roll back if needed
~~~

**Never treat a snapshot as a “license to delete carelessly.”** Restoring a large TSDB can require downtime, fresh filesystems, and routing updates—not a one-click undo for a few samples.

## 24. Appropriate use cases vs. better alternatives

| Need | Better tool/approach | Why |
|---|---|---|
| Back up local TSDB for node migration | Snapshot + off-node copy + restore test | Avoids inconsistent live-file copies |
| Check whether a metric exists | <code>GET /api/v1/series</code>, queries, Targets API | Admin API not needed |
| Erase a test slice ingested by mistake | `delete_series` **on lab/approved target**, tight selector + time range | Intended use case of admin API |
| Wipe production data because disk is full | Check retention/ingest/cardinality and capacity first | Deletion doesn't reclaim disk immediately; high risk of history loss |
| Reduce future series count | Fix instrumentation, labels, scrapes, or metric relabeling | Delete only touches stored samples |
| Retain fewer days of metrics | Retention time/size per version & policy | Rule-based cleanup, not manual surgery |
| Purge sensitive metrics everywhere | End-to-end data governance workflow | Local delete misses remote/backups/HA |
| Fix a panel failing due to bad PromQL | Fix PromQL, labels, types, or recording rule | Deleting history doesn't fix logic |
| Filter out a metric in a chart | PromQL selector/aggregation | No data deletion needed |
| Stop collecting from a target | Update service discovery/scrape config | No need to touch historical TSDB |
| Reset a Counter back to 0 | Fix instrumentation or restart app per runbook | Delete does not reset live exporter Counters |

**Without a clear reason to erase history**, the safer choice is keeping data under approved retention and fixing ingestion at the source.

## 25. Lab A — Inspecting APIs and scope using GET only

Lab A **requires neither enabling the admin API nor modifying any data**.

### Prerequisites

- A Prometheus instance you are authorized to query at <code>http://127.0.0.1:9090</code> or an org-provided URL.
- Read permission for status/series/TSDB metrics; no delete rights required.
- At least a few active time series, e.g., <code>up</code> from self-scraping.
- Never send authenticated requests to untrusted hosts.

### Step 1 — Readiness

~~~bash
# READ-ONLY: check if server is ready to serve queries.
curl -fsS 'http://127.0.0.1:9090/-/ready'
~~~

If readiness fails, troubleshoot server/network first—never try admin APIs as a “fix.”

### Step 2 — Check version and flags

~~~bash
# READ-ONLY:
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Note **Prometheus version**, <code>storage.tsdb.path</code>, and <code>web.enable-admin-api</code> status. Read permissions suffice here; Lab A still works even when the admin flag is false.

### Step 3 — TSDB stats

~~~bash
# READ-ONLY: TSDB and series cardinality statistics.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'
~~~

Fields like head series count, top label/value pairs, and series counts reveal whether cardinality is an issue. This is a **statistics** API, not a deletion API.

### Step 4 — Preview a selector

~~~bash
# READ-ONLY: view labelsets of metric `up` for a known job.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}'

# READ-ONLY: check current `up` values.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

If your real job isn't named <code>prometheus</code>, adjust the selector per <code>/api/v1/targets</code>. Never target <code>match[]=up</code> for actual deletion, as <code>up</code> is critical for scrape monitoring.

### Step 5 — Build a decision table

| Evidence | Record |
|---|---|
| Build/version | Server version responding |
| Admin API flag | Enabled or not; approved by governance? |
| TSDB path | Path inside process/container |
| Selected series | How many labelsets matched; right job/instance? |
| Time bounds | Two verified RFC3339 UTC timestamps |
| Expected impact | Which dashboards/alerts/recordings/remote copies use the series |

**Lab A PASS output:** you document server state and selector scope **without calling a single TSDB-mutating endpoint**.

## 26. Lab B — Snapshot drill in an isolated sandbox

**Never run this lab on a production Prometheus serving live users.** Provision a dedicated test environment with a PV/TSDB path holding no critical data, ample free disk space, and post-lab cleanup per policy.

### Step 1 — Prepare the sandbox

Ensure sandbox Prometheus **starts with** <code>--web.enable-admin-api</code>, bound only to loopback/internal network behind access controls, never public internet. Without an authorized sandbox, **stop at Lab A**; never enable the flag on production.

**Conceptual CLI example** (not a complete launch command, lacking environment-specific config/data paths):

~~~text
prometheus --config.file=<LAB_CONFIG_PATH> \
           --storage.tsdb.path=<EMPTY_LAB_DATA_DIR> \
           --web.listen-address=127.0.0.1:9090 \
           --web.enable-admin-api
~~~

Note that Kubernetes Operator-managed setups configure CLI flags via CRD/Helm values for that version; never patch a running container ad-hoc expecting persistence.

### Step 2 — Record baseline inputs

- Verify at least one sample via <code>GET /api/v1/query</code>.
- Verify <code>GET /api/v1/status/flags</code> confirms the admin API flag is enabled.
- Check free space on the data volume.
- Identify a backup destination **in a separate failure domain** from the sandbox.
- Disable/protect automatic lab data deletion until snapshot/restore testing finishes.

### Step 3 — Call snapshot **once**

~~~bash
# MUTATING: isolated sandbox only, after checking permissions and disk space.
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Read <code>data.name</code> and locate:

~~~text
<storage.tsdb.path>/snapshots/<data.name>
~~~

If using <code>skip_head=true</code>, explicitly note **accepted loss of head-only samples** in the backup.

### Step 4 — Create an off-sandbox backup copy

Follow infrastructure-appropriate copy/checksum/permission practices. **Never cut corners by only noting the snapshot path on the same volume**. Use checksums/file inventories and block timestamp ranges to verify complete transfer.

### Step 5 — Test restoring into another TSDB

Launch a second test Prometheus on an **empty new data path**; restore snapshot blocks per runbook and compatible version, then query sample data. Never overwrite a running Prometheus; never graft live WAL/head files arbitrarily.

### Step 6 — Evaluate

~~~text
PASS if:
  - Snapshot API returned success and valid directory name.
  - Snapshot contains valid files/blocks.
  - Backup copy resides on independent storage.
  - Restore on second sandbox boots and queries expected data.
  - Time coverage meets chosen RPO.

FAIL if:
  - HTTP 200 only, yet snapshot directory missing.
  - Unable to copy off-node or restore.
  - Recent data unexpectedly missing due to misusing skip_head.
  - Disk nearly full or overly permissive access controls.
~~~

**Lab B conclusion:** snapshotting only **produces backup-ready files**, not a complete verified backup system by itself.

## 27. Lab C — Time-bounded `delete_series` drill

**Mandatory prerequisite:** use a dedicated authorized Prometheus sandbox with *synthetic* data, e.g., metric <code>lab_requests_total</code> with <code>job="admin-api-lab"</code>, <code>instance="sandbox-a"</code>, having samples before, during, and after the target deletion window.

### Illustrative dataset

~~~text
{__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}

10:00:00Z  10
10:01:00Z  20
10:02:00Z  30
10:03:00Z  40
10:04:00Z  50
10:05:00Z  60
10:06:00Z  70
10:07:00Z  80
10:08:00Z  90
~~~

This data does **not** exist in Prometheus by default: a lab exporter/fixture must generate the series at test timestamps. Choose the deletion interval so **at least one segment before and one after** remain to verify deletion didn't spill out of bounds.

### Step 1 — Capture baseline (READ-ONLY)

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:08:00Z' \
  --data-urlencode 'step=60s'
~~~

Save the baseline JSON. Next preview <code>/api/v1/series</code> with **the exact same selector and time range**. Never use a current-time query to guess historical samples.

### Step 2 — Snapshot + verified rollback capability

Follow Lab B with approval; ensure the snapshot is copied elsewhere and restores cleanly on a sandbox. **If you cannot restore, do not proceed to Step 3.**

### Step 3 — Send one tightly scoped deletion request

Suppose the approved window is 10:02–10:04 UTC:

~~~bash
# MUTATING / DANGEROUS: ISOLATED SANDBOX ONLY, never prod.
# Send once, printing HTTP status to avoid accidental repeat calls.
curl -g -sS -o /dev/null -w '%{http_code}\n' -X POST --get \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:02:00Z' \
  --data-urlencode 'end=2026-12-01T10:04:00Z' \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series'
~~~

Expect HTTP **204**. On any other code, inspect error messages and server config. Never blindly retry in automation before confirming initial request state and valid scope.

### Step 4 — Readback (GET only)

- Query actual samples in 10:02–10:04 and compare against baseline.
- Query 10:00–10:01 and 10:06–10:08 to confirm out-of-scope data survived.
- Observe instant selector lookback behavior across the gap.
- Confirm new scrapes written after 10:08 still appear.
- Compare series metadata against raw sample queries without confusing index/metadata with chunks.

### Step 5 — Clean tombstones (OPTIONAL, not default)

Only if investigating disk usage/cleanup in the lab with adequate headroom and approval, send **once**:

~~~bash
# MUTATING / DANGEROUS: sandbox only, NEVER run out of curiosity in prod.
curl -sS -o /dev/null -w '%{http_code}\n' -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
~~~

Compare before/after **actual TSDB file bytes** in the sandbox, remembering byte reduction won't strictly equal `samples × bytes` due to compaction, index, WAL, and chunk compression.

### Step 6 — Restore and document

Restore from backup into **another** sandbox and verify pre-deletion 10:02–10:04 values. This drills backup/restore, **not an API undo**. Keep evidence of every step to understand recovery limits.

## 28. Comparison table of the three main endpoints

| Property | Snapshot | Delete Series | Clean Tombstones |
|---|---|---|---|
| Endpoint suffix | <code>/snapshot</code> | <code>/delete_series</code> | <code>/clean_tombstones</code> |
| HTTP method | POST/PUT | POST/PUT | POST/PUT |
| Requires admin flag | Yes | Yes | Yes |
| Parameters | Optional <code>skip_head</code> | Required <code>match[]</code>; optional <code>start/end</code> though **mandatory in SOP** | No body/params |
| Scope | Whole selected local TSDB data | Samples of matched series in time range | Deleted-marked data/tombstones needing cleanup |
| Success response | JSON <code>status=success</code>, <code>data.name</code> | **204**, empty body | **204**, empty body |
| Disk | Needs extra space for snapshot/backup | No immediate reclamation guarantee | Needs temp disk/I/O and reclaims space where applicable |
| Query impact | Does not delete live samples | Samples hidden from local TSDB queries | Preserves deletion and physically purges where applicable |
| Remote/HA | Does not auto-back up | Does not auto-delete | Does not auto-clean |
| Reversibility | Snapshot serves as restore source via runbook | No direct undo | Relies on external backup/restore |
| Primary risk | Backup not copied offsite, omitted head, disk full | Wrong selector/time range, lost history | I/O/disk pressure and irreversible physical purge |

**Never overlook “which instance actually received this request?”** Especially behind DNS/load balancers fronting two replicas, an admin call may hit only one replica. Target explicitly identified management instances and check routing rather than firing mutating requests at a shared address.

## 29. Common HTTP codes and errors

| Observation | Likely interpretation | Action |
|---|---|---|
| Snapshot returns JSON <code>status="success"</code> with <code>data.name</code> | Server created snapshot per API contract | Verify server path and restore before assuming safe backup |
| Delete/clean returns <code>204</code> | Request succeeded, **no body** | Readback via GET, check disk/metadata per goal |
| <code>404</code> or endpoint not found | Flag disabled, wrong proxy/prefix, or unsupported version | Check status flags, proxy, server version; don't toggle on prod |
| <code>405 Method Not Allowed</code> | Sent GET/DELETE/HEAD to POST/PUT-only endpoint | Stop; verify method in docs, don't probe prod blindly |
| <code>400 Bad Request</code> | Invalid selector/time format or missing <code>match[]</code> | Check URL encoding, RFC3339 UTC, labels, and bounds |
| <code>401/403</code> (at proxy/gateway) | Unauthorized access | Request proper access; never bypass proxy |
| <code>5xx</code> | Server/proxy/TSDB error | Check logs and status before retrying; don't spam snapshots/deletes |
| Request timeout, unknown server completion | Outcome **unknown** | Inspect snapshot directory or readback samples; never blindly retry mutations |
| <code>curl</code> prints nothing | 204 success **or** transport error with silent flags | Print HTTP status/logs safely, check exit code and readback |
| GET metadata still shows series post-delete | Metadata not guaranteed to vanish | Compare raw samples in time range against baseline |
| Disk didn't shrink post-delete | Tombstones awaiting compaction/clean | Measure disk/retention/compaction; don't delete broader ranges |

Exact HTTP codes may vary across Prometheus releases, reverse proxies, and API gateways. Never evaluate outcome from a single number alone; always inspect **request context + response + post-operation data**.

### Why <code>curl --fail</code> isn't enough for safety

<code>curl -f</code> exits non-zero on many HTTP 4xx/5xx responses, yet cannot tell you what happened if the connection dropped after the server already executed the mutation (e.g., snapshot created on disk before client timed out reading the directory name). For mutating endpoints, automation must **check server state before retrying** to avoid duplicate snapshots, disk pressure, or mismatched deletion windows.

## 30. What fields does a safe change request require?

A change form should be concrete enough for approvers and executors to know **the exact scope**. Any standard ticket template works if it covers:

~~~text
CHANGE TYPE:          SNAPSHOT / DELETE_SERIES / CLEAN_TOMBSTONES
ENVIRONMENT:          lab / staging / production
PROMETHEUS IDENTITY:  cluster, namespace, pod/host, internal URL
PROMETHEUS VERSION:   ...
TSDB DATA PATH:       ...
REQUESTER / APPROVER: authorized system owner
BUSINESS REASON:      why needed, alternatives considered
WINDOW:               maintenance window, blast-radius cap
MATCH SELECTOR:       verbatim previewed selector (if delete)
START / END:          RFC3339 UTC, both mandatory in bounded-delete SOP
PREVIEW EVIDENCE:     matched labelsets, sample ranges, baseline JSON
BACKUP:               snapshot ID, off-node location, restore test
DATA LINEAGE:         local A/B, remote backend, backups, Grafana
RISK ASSESSMENT:      disk headroom, query impact, recording/alerting
EXECUTION PLAN:       method/path/query, single approved call
READBACK:             deleted samples gone, out-of-scope samples intact
CLEANUP:              whether/why to clean tombstones
ROLLBACK:             restore to sandbox/alternate target, RPO/RTO
AUDIT:                executor, timestamp, response, conclusion
~~~

Apply **four-eyes review**: the person authoring the selector and the person approving scope should be independent on important production actions. When purging sensitive data, integrate security/compliance procedures and inventory all off-Prometheus copies.

## 31. Case study — “Disk 95%, should we delete series right away?”

A local Prometheus holds 15 days of metrics at 95% disk usage. On-call spots new app metrics carrying a `request_id` label exploding cardinality. Initial proposal:

~~~text
POST /api/v1/admin/tsdb/delete_series?match[]={job="api"}
~~~

This is **an unsafe choice** because:

1. Selector <code>{job="api"}</code> matches **all metrics of the job**, including <code>up</code> (if matching), HTTP request counters, histograms, and vital metrics.
2. Omitting `start/end` targets **the entire history** of all matched series.
3. Logical deletion **does not guarantee immediate disk reclamation**, and running `clean_tombstones` demands extra I/O and free space.
4. Scraping continues; the dynamic `request_id` label will immediately generate new series again.
5. Dashboards and alerts go blind right while investigating the disk incident.

### Analyzing root cause before deleting

~~~bash
# READ-ONLY: current cardinality stats.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'

# READ-ONLY: inspect values of the suspected high-cardinality label.
curl -fsS 'http://127.0.0.1:9090/api/v1/label/request_id/values'
~~~

Also check TSDB head series, ingestion rate, WAL/head disk usage, active series, and per-job metrics. <code>/api/v1/status/tsdb</code> is only one snapshot; pair it with filesystem/disk metrics and compaction logs.

### Ordered remediation plan

1. **Stop emitting new dynamic labels** at instrumentation or via controlled metric relabeling (without dropping essential metrics).
2. Assess capacity, time/size retention, and whether expanding the PV stabilizes the node.
3. Verify backup paths, retention policies, and recoverability.
4. If deleting history of **a specific series subset** is required for compliance/emergencies, craft an exact selector with <code>__name__</code>/<code>job</code>/<code>label</code> and preview via GET.
5. Only after review and approval run `delete_series` within the approved bounds—never a job-wide selector.
6. Evaluate cleanup only with sufficient disk headroom and monitoring.
7. Check upstream remote storage/HA and document the missing-data interval.

**Lesson:** The TSDB Admin API is a surgical tool for existing stored data, not a cardinality management policy. Series explosions must be fixed at the source or pipeline.

## 32. Self-assessment exercises with answers

**1. Which flag enables HTTP snapshots and series deletion?**

**Answer:** <code>--web.enable-admin-api</code>; disabled by default.

**2. Does <code>--web.enable-lifecycle</code> automatically enable the TSDB Admin API?**

**Answer:** No. That flag controls <code>/-/reload</code> and <code>/-/quit</code>, separate from the admin API.

**3. Can <code>GET /api/v1/series</code> delete samples?**

**Answer:** No; it returns metadata of matching series for inspection.

**4. Snapshot API returned <code>data.name</code>. Does the machine running curl have the backup now?**

**Answer:** No. The snapshot is created inside **the Prometheus server's** data directory; copy it to independent storage and test restore.

**5. What is the consequence of setting <code>skip_head=true</code>?**

**Answer:** It skips data sitting only in the uncompacted head, potentially losing recent coverage.

**6. Is omitting both <code>start</code> and <code>end</code> in `delete_series` safe?**

**Answer:** Very dangerous: it applies across all stored history for the matched series.

**7. Does sending two <code>match[]</code> params AND both conditions?**

**Answer:** Never assume so. Place conditions that must hold simultaneously inside **the same series selector**.

**8. Does selector <code>{job="api"}</code> match only HTTP request metrics?**

**Answer:** No. It matches every metric carrying that job label; constrain with <code>__name__</code> when targeting one metric.

**9. What status code does successful `delete_series` normally return?**

**Answer:** HTTP **204 No Content** with an empty body.

**10. Does successful snapshot return 204 and empty body like `delete_series`?**

**Answer:** No. Snapshot returns JSON <code>status=success</code> and <code>data.name</code> naming the directory.

**11. Why doesn't disk usage drop immediately after `delete_series`?**

**Answer:** Tombstones mark samples logically deleted; physical chunk data can remain until compaction/cleanup.

**12. Does `clean_tombstones` accept <code>match[]</code>/<code>start</code>/<code>end</code>?**

**Answer:** No. It is a standalone endpoint taking no body/params to purge deleted-marked data in local TSDB.

**13. Can `clean_tombstones` be run anytime because it's always lightweight?**

**Answer:** No. It can require heavy I/O and temporary disk space; verify resource headroom first.

**14. Post-delete, <code>/api/v1/series</code> still returns metadata. Does that prove deletion failed?**

**Answer:** Not necessarily; metadata may remain per API contract. Verify raw samples within the time range against baseline.

**15. Does deleting a Counter window affect <code>rate()</code>/<code>increase()</code>?**

**Answer:** Yes. Missing samples can empty `rate`, alter values, or leave too few samples for accurate calculation.

**16. Does deleting locally on replica A delete from replica B and remote storage?**

**Answer:** Not automatically. Those systems require their own deletion/retention workflows.

**17. Does deleting <code>http_requests_total</code> stop the exporter from exposing it?**

**Answer:** No; fix instrumentation/scrape pipeline to stop new data.

**18. Can metric metadata act as a dry-run guaranteeing exact N samples will be deleted?**

**Answer:** No. Metadata previews only labelsets; check raw samples, selector/time scope, and backups.

**19. A Grafana panel shows the metric again after deleting historical data. Is the API broken?**

**Answer:** Not necessarily. The exporter may have scraped fresh samples, or remote read, another replica, or instant selector lookback surfaced values.

**20. If sensitive data must be purged everywhere, is local `delete_series` enough?**

**Answer:** No. Address remote copies, HA replicas, snapshots, backups, caches/metadata, and data governance processes.

**21. Does a snapshot stored on the same volume as TSDB without a restore test meet DR needs?**

**Answer:** Usually no. Volume failure loses both live data and snapshot; maintain an independent verified copy.

**22. When a mutation times out, should you retry immediately?**

**Answer:** No. Outcome is uncertain; inspect server state/readback before re-issuing.

**23. To reduce cardinality permanently, should you schedule hourly `delete_series` calls?**

**Answer:** No. Fix dynamic labels, instrumentation, metric relabeling, and retention at source/pipeline.

**24. Can deleting <code>_bucket</code> history while keeping <code>_count</code> corrupt p95?**

**Answer:** Yes. <code>histogram_quantile()</code> relies on bucket coverage, so inconsistent deletion distorts estimated distributions.

**25. Why can recorded metrics still survive after raw metrics were deleted?**

**Answer:** Recording rules wrote results to **independent** series, with no cascading delete from raw Counters.

## 33. Checklist before, during, and after a TSDB Admin API operation

| Stage | Check | Pass criterion |
|---|---|---|
| **Before** | Exact instance, cluster, namespace, and internal URL? | Verified inventory, not a random load balancer hop |
| Before | Know Prometheus version, <code>storage.tsdb.path</code>, and admin flag? | Verified via flags/version/status APIs |
| Before | API protected by proper network/TLS/auth? | Not public; only admin roles may mutate |
| Before | Does goal truly need snapshot/delete vs. lower-risk option? | Rationale and alternatives approved |
| Before | Captured baseline metrics/labels inside and outside scope? | Read-only query/series evidence saved |
| Before | For delete: single selector holds all simultaneous conditions? | Not misusing multiple <code>match[]</code> as AND |
| Before | For delete: explicit <code>start</code> and <code>end</code>? | Exact RFC3339 UTC/Unix timestamps, finite bounds |
| Before | For snapshot: chosen <code>skip_head</code> aligned with RPO? | Clear whether head-only samples are backed up |
| Before | Accounted for remote write/read, HA replicas, backups, object storage? | Mapped data lineage and per-store scope |
| Before | Enough disk/I/O headroom for snapshot/cleanup? | Confirmed with operational metrics |
| Before | Backup copied independently and restore-tested? | Verified evidence, not just HTTP 200 |
| Before | Approved under change management? | Assigned owner/approver, window, and rollback |
| **During** | Called approved endpoint/method strictly once? | Logged request/response; no blind retries |
| During | Checked HTTP status, errors, and timeouts? | Never assume empty body alone means success |
| During | Monitored I/O/disk/query latency/TSDB compaction? | No out-of-scope outage triggered |
| **After** | Snapshot directory valid and copied off-node? | Restore test and RPO/RTO met |
| After | Deleted raw samples gone in time range? | Readback matches baseline expectation |
| After | Out-of-scope samples intact? | Read-only verification before/after window |
| After | Remaining metadata not misinterpreted? | Distinguished metadata from raw samples |
| After | Grafana/alerting/recording unaffected unexpectedly? | Reviewed datasources, No data, and SLOs |
| After | Remote/HA/backups handled? | Never claim system-wide deletion from local 204 |
| After | Explicit decision on cleaning tombstones vs. waiting for compaction? | Documented rationale, I/O, and disk headroom |
| After | Change record completed? | Recorded outcomes, exceptions, and accountable owner |

### Three stop conditions for any deletion

**Stop immediately** if (1) the selector is too broad or unpreviewed, (2) backup/restore assurance is missing, or (3) dependent datasources/replicas/remote copies are unknown. Never let “it's just one curl command” override any of these three gates.

## 34. Official documentation and scope

Read documentation matching **your deployed Prometheus version**, as flags, auxiliary APIs, and storage behaviors evolve:

- [Prometheus — HTTP API, TSDB Admin APIs](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-admin-apis): <code>--web.enable-admin-api</code>, <code>snapshot</code>, <code>delete_series</code>, <code>clean_tombstones</code>, params, and responses.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): <code>--web.enable-admin-api</code>, <code>--web.enable-lifecycle</code>, <code>--storage.tsdb.path</code>, and runtime options.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB blocks, head, WAL, tombstones, compaction, retention, snapshots/backups, and filesystem warnings.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): why Prometheus endpoints must stay private and risks of mutating APIs.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): securing connections and authenticating HTTP endpoints per version.
- [Prometheus — HTTP API, status](https://prometheus.io/docs/prometheus/latest/querying/api/#status): inspecting flags, TSDB stats, build info, and read-only endpoints.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, lookback, and staleness when raw samples vanish.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, histogram functions, and impact of missing samples.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): distinguishing reload/lifecycle from TSDB Admin APIs.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): architecture of data shipped to remote storage and operational considerations.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): preventing high cardinality through upfront label design.

In this lesson, all example timestamps, metric names, snapshot names, and topologies are **learning models**. No HTTP requests were executed against a real Prometheus, no production configs were changed, and no data was deleted.

## 35. Conclusion

The TSDB Admin API is **an interface capable of mutating Prometheus's local data**, **disabled by default**, and enabled only for legitimate operational needs with proper admin privileges and HTTP protections. <code>snapshot</code> writes a backup directory under the data directory, with <code>skip_head</code> optionally omitting recent data. It is not yet a restorable backup until copied to independent storage and restore-tested.

<code>delete_series</code> marks samples of matching labelsets within <code>start</code>/<code>end</code> deleted; omitting time bounds risks erasing **the entire history** of matched series. A <code>204</code> response indicates API-level success, **not immediate disk space reclamation**; <code>clean_tombstones</code> is a separate physical cleanup step carrying I/O costs and risks. Metadata may persist, raw metrics may resume scraping, and remote stores/HA/backups are not deleted automatically.

Always proceed from **goal → read-only preview → scope confirmation → backup/restore → auth/approval → controlled mutation → sample readback → downstream checks**. For routine cardinality or retention tuning, prioritize fixing instrumentation, labels, and storage policies rather than deleting history manually. This ensures Prometheus, TSDB, Grafana, and recording/alerting rules continue providing trustworthy evidence during incidents.
