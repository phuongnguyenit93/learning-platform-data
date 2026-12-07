# Reading Targets, Service Discovery, Rules, and Alerts via Prometheus HTTP API

## 1. Operational problem: why doesn't Grafana show new metrics?

A team just rolled out three additional replicas for the `checkout` service. Kubernetes confirms the Pods are Running, yet the Grafana dashboard is still missing some series. In Prometheus, one target shows “Down,” and another is completely absent from the active scrape list. Meanwhile, the `CheckoutTargetDown` alert is not firing even though operators see the incident.

To investigate, **four distinct questions** must be answered:

1. **Targets:** Which addresses is Prometheus scraping, and did the latest scrape succeed?
2. **Service discovery:** Which targets were discovered, and did `relabel_configs` drop them or alter their labels?
3. **Rules:** Did Prometheus load the recording/alerting rules properly, and are rule groups evaluating successfully?
4. **Alerts:** Has the alert rule's condition created an alert instance in `pending` or `firing` state?

Prometheus provides an HTTP API for reading operational state. Knowing how to use it quickly isolates issues across **discovery → relabeling → scraping → TSDB → rule evaluation → alerting**, instead of staring at the `up` graph and guessing.

This lesson belongs to the **HTTP API** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module on operating Prometheus from scraping, discovery, relabeling, PromQL, labels, recording/alerting rules, TSDB, and Grafana to performance/cardinality. Its focus is **reading operational state**, not writing/deleting metrics or calling configuration-mutating admin APIs.

### Learning objectives

After this lesson, you can:

- Query `/api/v1/targets`, `/api/v1/rules`, `/api/v1/alerts`, and read the returned JSON.
- Distinguish `activeTargets` from `droppedTargets`, `discoveredLabels` from `labels`, and `health` from `up`.
- Diagnose targets lost in service discovery, dropped by relabeling, and failing scrapes.
- Use `state`, `scrapePool`, and rule filters effectively to avoid fetching unnecessary data.
- Read rule groups, recording/alerting types, `health`, `query`, `duration`, and nested alert instances.
- Distinguish `pending` and `firing` alerts, `inactive` rules, and notification delivery to Alertmanager.
- Cross-check with `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `/api/v1/alertmanagers`, and metric queries.
- Write read checks using `curl`, `jq`, and the Python standard library with proper HTTP/JSON error handling.
- Build a lab verifying an active target Down, a discovered target dropped, and an alert firing.
- Apply security controls, restrict read permissions, avoid exposing internal addresses, and avoid confusing status APIs with admin APIs.

## 2. Data flow map and where each API observes

```mermaid
flowchart LR
    SD["Service discovery<br/>static/file/Kubernetes/Consul"] --> TL["Discovered targets<br/>discoveredLabels"]
    TL --> RL["Target relabeling<br/>keep/drop/replace"]
    RL -->|"Keep"| AT["Active scrape targets<br/>health/lastScrape"]
    RL -->|"Drop"| DT["Dropped targets"]
    AT --> SC["Scrape + ingest"]
    SC --> TS["TSDB + PromQL"]
    TS --> RG["Recording & alerting rules"]
    RG --> AL["Pending / Firing alerts"]
    AL --> AM["Alertmanager routes/notifications"]

    TAPI["GET /api/v1/targets"] -.-> AT
    TAPI -.-> DT
    RAPI["GET /api/v1/rules"] -.-> RG
    AAPI["GET /api/v1/alerts"] -.-> AL
```

The same incident manifests differently at each layer:

| Symptom | API to check first | Key details |
| --- | --- | --- |
| Target exists in system but scrapes time out | `/api/v1/targets?state=active` | `health="down"`, `lastError`, `scrapeUrl` |
| Target dropped by relabel config | `/api/v1/targets?state=dropped` | `discoveredLabels`, `scrapePool` |
| Target missing from both active and dropped | `/api/v1/targets` + config/discovery source | May never have been discovered or dropped list was capped |
| Metric missing even though target is up | Targets + `/api/v1/targets/metadata` + `/api/v1/query` | Check exporter, metric relabeling, metric name |
| New rule file not showing up | `/api/v1/rules` + `/api/v1/status/config` | Was the rule loaded, did reload succeed? |
| Alert expression true but no page | `/api/v1/rules?type=alert`, `/api/v1/alerts` | `pending` not past `for`, or no alert instance yet |
| Prometheus firing yet no notification | `/api/v1/alertmanagers` + Alertmanager itself | Distinguish alert creation from delivery |

**No single API proves the whole pipeline is healthy.** Link evidence along the exact path of the data.

## 3. API address, prerequisites, and access boundaries

Prometheus's main stable HTTP API lives under:

```text
http://127.0.0.1:9090/api/v1
```

`127.0.0.1:9090` is an **example address when connecting from the same host or network namespace running Prometheus**. In Docker or Kubernetes, `localhost` on your client machine is not the Prometheus Pod's localhost. Replace it with your actual authorized URL.

Before using it, verify:

- Prometheus server version, build/revision, and which endpoints the proxy permits.
- Proxy path prefix if Prometheus sits behind a reverse proxy subpath.
- Network/TLS/authentication policies; avoid bypassing approved channels to reach production services directly.
- Whether **Prometheus server** itself runs rules and alerting, or an agent/query frontend with a different feature set.
- Whether HA uses one or multiple Prometheus replicas; each server holds independent scrape/rule state.
- When comparing API output with Grafana, whether both query the same server/cluster/datasource.

### 3.1. Check the server first

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready
```

These are **management health/readiness** endpoints, not `/api/v1` JSON:

- `/-/healthy` checks whether the Prometheus process still responds over HTTP.
- `/-/ready` returns HTTP success when Prometheus is ready to serve queries.
- Neither **proves** all scrape targets are up, rules are evaluating properly, or notifications were sent.

Next, check the JSON API:

```bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
```

This returns build/version details showing which version is running. Before using new flags or experimental endpoints, check the docs **for that exact Prometheus version**.

### 3.2. Prometheus HTTP API is not Alertmanager's API

Distinguish clearly:

| Server | Example endpoint | Role |
| --- | --- | --- |
| Prometheus (typically 9090) | `GET /api/v1/targets` | Read scrape target list |
| Prometheus | `GET /api/v1/rules` | Read loaded recording/alerting rules |
| Prometheus | `GET /api/v1/alerts` | Read active alert instances in Prometheus |
| Prometheus | `GET /api/v1/alertmanagers` | View Alertmanager endpoints discovered by Prometheus |
| Alertmanager (typically 9093) | `GET /api/v2/alerts` | View alerts managed by Alertmanager |
| Alertmanager | `GET /api/v2/status` | Alertmanager status information |

The Alertmanager endpoints are only **for extended cross-referencing**. `/api/v1/alerts` on Prometheus is **not** Alertmanager's `/api/v2/alerts`. Legacy Alertmanager API v1 has been removed in modern releases; do not copy outdated `POST /api/v1/alerts` examples from old docs.

## 4. Common JSON pattern and understanding HTTP status

Typical success:

```json
{
  "status": "success",
  "data": {
    "activeTargets": [],
    "droppedTargets": []
  }
}
```

Typical API error (illustrative content):

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "invalid parameter"
}
```

### 4.1. Envelope fields

| Field | Meaning |
| --- | --- |
| `status` | `"success"` or `"error"` for the API request |
| `data` | Success payload; sometimes includes supplemental info on errors |
| `errorType` | Error category when `status="error"` |
| `error` | Error message when `status="error"` |
| `warnings` | Warnings that did not necessarily fail the request |
| `infos` | Supplemental info/annotations that may be useful |

**`status="success"` only says the API request succeeded, not that targets are up.** A successful JSON response can still contain `health="down"`, a rule with `health="err"`, or firing alerts.

### 4.2. HTTP status codes

| HTTP status | Typical meaning |
| --- | --- |
| `2xx` | API processed successfully |
| `400` | Missing or invalid parameter |
| `422` | Query expression cannot be executed (applies to query endpoints) |
| `503` | Query timeout or abort |
| `401/403` | Likely from reverse proxy/auth gateway, not PromQL logic |
| `404` | Wrong URL/path, endpoint unavailable in that version, or bad proxy route |
| Other `5xx` | Server/proxy error; inspect logs and service status |

Check **both HTTP status and JSON `status`**, rather than just checking for a non-empty response body. With `curl`, use `-f` or `--fail-with-body` if supported by your curl version; `curl -s` alone can look normal despite HTTP 500.

### 4.3. Readable hands-on commands

If `jq` is available:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
  jq '.data.activeTargets'
```

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Use `curl.exe` or native PowerShell:

```powershell
$response = Invoke-RestMethod -Uri 'http://127.0.0.1:9090/api/v1/targets?state=active'
$response.data.activeTargets | Select-Object scrapePool, health, lastError
```

These are **read-only** query examples. Do not run them at high request rates or tight polling intervals against production without assessing load.

## 5. Reading all targets via GET /api/v1/targets

Main endpoint:

```http
GET /api/v1/targets
```

Command:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
```

**Abbreviated** example response (values and timestamps are illustrative only):

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.12:9100",
          "__metrics_path__": "/metrics",
          "__scheme__": "http",
          "job": "node"
        },
        "labels": {
          "job": "node",
          "instance": "node-a"
        },
        "scrapePool": "node",
        "scrapeUrl": "http://10.0.0.12:9100/metrics",
        "lastError": "",
        "lastScrape": "2026-12-06T02:00:00Z",
        "lastScrapeDuration": 0.08,
        "health": "up",
        "scrapeInterval": "15s",
        "scrapeTimeout": "10s"
      }
    ],
    "droppedTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.13:9100",
          "job": "node",
          "environment": "staging"
        },
        "scrapePool": "node"
      }
    ]
  }
}
```

The payload may include additional fields (e.g., `globalUrl`) or vary by Prometheus version. **Do not hardcode clients to match every sample field strictly**; check for presence and use only the fields needed.

### 5.1. What does activeTargets mean?

`activeTargets` are targets **retained after target relabeling and present in the current scrape pool**.

“Active” describes being **scheduled for scraping**, not healthy status. `activeTargets` can contain:

```json
{
  "health": "down",
  "lastError": "Get \"http://10.0.0.12:9100/metrics\": context deadline exceeded"
}
```

This is an active target whose scrape failed. To know whether it is healthy, inspect `health`, `lastError`, and `lastScrape`.

### 5.2. What does droppedTargets mean?

`droppedTargets` are targets **discovered yet removed during target relabeling**. They are not scraped under that job, so they have no last scrape health like active targets.

**Dropped does not mean down.** A dropped endpoint may be running fine yet excluded from the job by `relabel_configs` policy, for example due to `environment="staging"`.

### 5.3. The dropped list can be incomplete

When `keep_dropped_targets` limits how many dropped targets are retained in memory, the API returns only the retained subset. Therefore:

- Not seeing an address in `droppedTargets` **does not prove** that address was never discovered.
- If service discovery never emitted the address, it will not appear in the dropped list either.
- The number of dropped targets returned by the API does not necessarily equal the historical total dropped over time.

`keep_dropped_targets` defaults to 0 meaning **unlimited**, though production configs often set a cap to bound memory. Check your actual config before inferring completeness.

## 6. Filtering targets: state and scrapePool

### 6.1. state=active

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

The response still contains both `activeTargets` and `droppedTargets` keys; the filtered-out section may be an empty array. Do not assume the `droppedTargets` key disappears completely.

### 6.2. state=dropped

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped'
```

Useful when suspecting `keep`/`drop`/`replace` in `relabel_configs` is mistakenly removing targets.

### 6.3. state=any

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Similarly retrieves both active and dropped according to docs for your version. If a client needs wide version compatibility, prefer calling the default endpoint and inspecting the returned keys.

### 6.4. Filtering by scrape pool

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  --data-urlencode 'scrapePool=node'
```

`scrapePool` usually corresponds to `job_name` in scrape config. Do not confuse it with a `job` label modified by relabeling: the scrape pool config name and final labels do not always match.

### 6.5. No general PromQL-like label selector filter for targets

`/api/v1/targets` supports documented filters such as `state` and `scrapePool`. To filter by `labels.namespace="commerce"`, typically fetch the response and filter client-side:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
  jq '.data.activeTargets[]
      | select(.labels.namespace == "commerce")
      | {scrapePool, health, labels, lastError}'
```

**Note:** `jq` is client-side JSON filtering syntax, not a query filter executed by Prometheus.

## 7. Decoding fields in activeTargets

| Field | How to read | Notes |
| --- | --- | --- |
| `discoveredLabels` | Label set received from discovery prior to target relabeling | Often includes internal labels `__address__`, `__meta_*` |
| `labels` | Final labels after target relabeling | `job`/`instance` may have changed; internal labels are usually gone |
| `scrapePool` | Scrape group tied to config | Identifies which job config to inspect |
| `scrapeUrl` | Actual endpoint Prometheus scrapes | Verify scheme/host/port/path |
| `globalUrl` | External reference URL when provided | Do not use as proof of actual scrape target; use `scrapeUrl` |
| `lastError` | Error from latest scrape if any | Empty string usually means error-free scrape |
| `lastScrape` | Timestamp of latest scrape | RFC3339 timestamp |
| `lastScrapeDuration` | Duration of latest scrape | Unit is **seconds** |
| `health` | `up`, `down`, or other state depending on version | Not equivalent to full service health |
| `scrapeInterval` | Effective scrape interval when provided by API/version | May override global |
| `scrapeTimeout` | Effective scrape timeout when provided by API/version | Must stay consistent with interval |

### 7.1. Discovered labels and final labels are not the same

Example:

```text
discoveredLabels:
  __address__="10.0.1.20:9100"
  __meta_kubernetes_namespace="commerce"
  __meta_kubernetes_pod_name="checkout-abc"
  job="kubernetes-pods"

labels:
  job="checkout"
  instance="checkout-abc"
  namespace="commerce"
```

Labels like `__meta_kubernetes_*` normally exist only during discovery/relabeling and do not automatically become time-series labels. `relabel_configs` can copy `__meta_kubernetes_namespace` to `namespace`. The Targets API lets you inspect **before and after** that pipeline.

### 7.2. Recent successful scrape does not mean expected metrics were ingested

`health="up"` and `lastError=""` prove the scrape endpoint succeeded under scrape rules, yet:

- The exporter might not expose the HTTP metric you need.
- `metric_relabel_configs` might drop the metric post-scrape.
- The metric might not have created any series yet if a route has had zero traffic.
- The labelset may have been rewritten or mismatch the Grafana query.
- A recording rule might not be loaded even though raw metrics exist.

Always cross-check with `/api/v1/query`, `/api/v1/targets/metadata`, and raw exposition when needed.

### 7.3. Target `health` is not the `up` metric at an arbitrary timestamp

PromQL:

```promql
up{job="node"}
```

is a time series in TSDB reflecting scrape outcomes. The API target `health` reflects the target's current state held by the scrape manager.

Both usually align, but can diverge temporarily due to **query timestamp, staleness/lookback, in-flight scrapes, relabeling, and newly added/removed targets**. Do not compare an API snapshot against a range query 10 minutes apart and conclude a contradiction.

## 8. Four types of “missing target” to distinguish

| Situation | Active | Dropped | Current `up` | Investigation path |
| --- | --- | --- | --- | --- |
| Scraping cleanly | Yes, `health=up` | No | Usually 1 | Check metric/labels if Grafana is empty |
| Scraping failing | Yes, `health=down` | No | Usually 0 | `lastError`, endpoint, auth, TLS, timeout |
| Dropped by target relabel | No | Yes if retained | No series from that job | `discoveredLabels`, relabel rules |
| Never discovered | No | No | No series from that target | SD source, selectors, RBAC, namespace, config |

### 8.1. Target active yet down

Example `lastError`:

```text
Get "http://10.0.1.20:9100/metrics": dial tcp 10.0.1.20:9100: connect: connection refused
```

This is a connection error to the exporter/port. Investigate:

1. Does `scrapeUrl` have the right host/port/path?
2. Is the endpoint listening on a network interface reachable from Prometheus?
3. Do firewalls/NetworkPolicies/Service endpoints allow traffic?
4. Is the exporter restarting or OOMing?
5. Did TLS/auth/HTTP redirects change?

Do not tweak `relabel_configs` when the target is already active and failing with connection refused, unless relabeling itself produced the wrong `__address__` or `__scheme__`.

### 8.2. Target dropped

Has `discoveredLabels` but is not scraped. Look for:

- Which label triggered a `keep`/`drop` filter?
- Were `namespace`/`service`/`pod` renamed?
- Did a `regex` unexpectedly fail/succeed on a full-string match?
- Did `source_labels` reference a label not yet created by an earlier step?
- Were updated relabel rules actually reloaded?

### 8.3. Target never discovered

Absent from both lists: check the SD source (`file_sd_configs`, `kubernetes_sd_configs`, Consul, or HTTP SD). On Kubernetes, check RBAC, selectors, namespace, pod state, API errors, and SD config **outside the Targets API**.

Do not assume “every missing target was dropped by relabeling,” because an undiscovered target never enters relabeling.

### 8.4. DroppedTargets capped by limit

If a job discovers hundreds of thousands of endpoints, `keep_dropped_targets` may retain only a subset of dropped entries to prevent memory spikes. The API count is only what is retained; to debug missing targets, combine SD source/config inspection or the relabel visualizer UI if supported.

## 9. Service discovery is an input source, not a synonym for /api/v1/targets

In Prometheus, **service discovery (SD)** can source target lists from:

- `static_configs`.
- `file_sd_configs`.
- `kubernetes_sd_configs`.
- `consul_sd_configs`.
- `http_sd_configs`.
- Other integrations by version.

`/api/v1/targets` provides an **overview of target state known to Prometheus at that moment**. It does not necessarily explain why an SD source **never** discovered an object.

### 9.1. Do not confuse three APIs/URLs

| Address | What is it? |
| --- | --- |
| Prometheus `/api/v1/targets` | JSON read API for active/dropped scrape targets |
| Prometheus web UI `/service-discovery` | UI page displaying discovery/relabeling on supporting versions |
| Endpoint pointed to by `http_sd_configs.url` | A **separate** service returning target group JSON for Prometheus to discover |

Do not assume a stable `GET /api/v1/service-discovery` JSON API endpoint exists. Stick to official Prometheus endpoints and check your version.

### 9.2. HTTP SD and Prometheus HTTP API serve opposite directions

`http_sd_configs` makes **Prometheus actively call** a URL to pull target groups:

```json
[
  {
    "targets": ["10.0.1.10:9100", "10.0.1.11:9100"],
    "labels": {
      "environment": "lab"
    }
  }
]
```

Whereas `GET /api/v1/targets` is **an operator/client calling Prometheus** to inspect discovered and relabeled targets.

If an HTTP SD service returns 200 with a payload missing an address, Prometheus will not have that target. The Targets API cannot invent addresses omitted by the SD source.

## 10. Viewing target relabeling step by step on supporting Prometheus versions

Newer Prometheus versions visualize relabeling in the Service Discovery UI. The HTTP API docs also describe an **experimental** endpoint:

```http
GET /api/v1/targets/relabel_steps
```

Main parameters:

- `scrapePool`: scrape pool name.
- `labels`: **JSON object** of discovered labels prior to applying target relabeling.

Example:

```bash
curl -G -fsS \
  'http://127.0.0.1:9090/api/v1/targets/relabel_steps' \
  --data-urlencode 'scrapePool=node' \
  --data-urlencode 'labels={"__address__":"127.0.0.1:9100","job":"node"}'
```

When supported by endpoint/version, the response can contain a `steps` list showing each rule, resulting labels, and whether the target was kept or dropped.

**Mandatory note:** This is an experimental API meant for Prometheus's internal UI; endpoint names, params, and JSON fields may change or be removed. Do not build brittle production automation on this endpoint without pinning versions and testing compatibility.

### 10.1. When to use it?

- `__address__` was accidentally rewritten to a non-listening port.
- A `keep` rule is dropping a new Pod.
- A `labeldrop`/`labelmap` creates an unexpected label set.
- A pipeline has many relabel steps, making final values hard to trace mentally.

If the experimental endpoint is unavailable, use your version's UI, compare `discoveredLabels`/`labels`, or inspect relabel rules directly from authorized effective config.

### 10.2. Target relabeling vs. metric relabeling

- **`relabel_configs`:** runs **before scraping**, can drop targets or rewrite target addresses/labels.
- **`metric_relabel_configs`:** runs **after scraping**, can drop or modify samples/metric labels, but dropping a metric does not remove the target from `activeTargets`.

Target `health=up` while PromQL misses a metric is a classic reason to check **metric relabeling**, not just `droppedTargets`.

## 11. Metadata endpoint: checking what metrics an exporter provides

If a target is active/up yet `http_requests_total` is empty in PromQL, metadata can verify the exporter's metric names, types, and descriptions.

```http
GET /api/v1/targets/metadata
```

Example:

```bash
curl -G -fsS \
  'http://127.0.0.1:9090/api/v1/targets/metadata' \
  --data-urlencode 'match_target={job="prometheus"}' \
  --data-urlencode 'metric=go_goroutines' \
  --data-urlencode 'limit=2'
```

Abbreviated example response:

```json
{
  "status": "success",
  "data": [
    {
      "target": {
        "job": "prometheus",
        "instance": "127.0.0.1:9090"
      },
      "type": "gauge",
      "help": "Number of goroutines that currently exist.",
      "unit": ""
    }
  ]
}
```

### 11.1. Meaning of match_target

`match_target` is a **target label selector**, not a PromQL expression evaluating metric values.

- `metric=go_goroutines` selects metadata for that metric name.
- `match_target={job="prometheus"}` selects targets whose labels match.
- `limit=2` caps the number of targets selected.

### 11.2. Metadata does not prove current samples exist in TSDB

Metadata reflects metric descriptions collected from exporters. It does not guarantee a time series currently has samples in your query range or was not dropped by `metric_relabel_configs` before storage.

Use:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=go_goroutines{job="prometheus"}'
```

### 11.3. Limits by ingestion source

Official docs note that `/api/v1/targets/metadata` reflects metadata **scraped directly from targets**. Metadata for metrics ingested purely via **remote write or OTLP** is not returned as target-scraped metadata by this endpoint.

Do not conclude a metric does not exist if the data actually arrives via another ingestion path.

### 11.4. /api/v1/metadata vs. /targets/metadata

`GET /api/v1/metadata` returns metadata keyed by **metric name**, without per-target mapping like `/targets/metadata`. Use `/targets/metadata` to pinpoint which exporter exposes what; use `/metadata` for general HELP/TYPE lookups.

Both have experimental/version-sensitive aspects; do not lock clients onto every field without checking your build.

## 12. Reading loaded rules via GET /api/v1/rules

Endpoint:

```http
GET /api/v1/rules
```

Command:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Purpose: retrieve **rule groups** and **recording/alerting rules currently loaded by Prometheus**, along with health/last evaluation/alerts when provided by your version.

Abbreviated example response **for learning the structure**:

```json
{
  "status": "success",
  "data": {
    "groups": [
      {
        "name": "checkout-availability",
        "file": "rules/checkout.rules.yml",
        "interval": 30,
        "limit": 0,
        "rules": [
          {
            "name": "job:targets_up:sum",
            "type": "recording",
            "query": "sum by(job) (up{job=\"checkout\"})",
            "health": "ok"
          },
          {
            "name": "CheckoutTargetDown",
            "type": "alerting",
            "query": "up{job=\"checkout\"} == 0",
            "duration": 60,
            "labels": {
              "severity": "warning",
              "team": "payments"
            },
            "annotations": {
              "summary": "Checkout scrape failed"
            },
            "health": "ok",
            "alerts": [
              {
                "labels": {
                  "alertname": "CheckoutTargetDown",
                  "instance": "10.0.1.20:8080",
                  "job": "checkout"
                },
                "state": "firing",
                "value": "0",
                "activeAt": "2026-12-06T02:00:00Z"
              }
            ]
          }
        ]
      }
    ]
  }
}
```

**This sample is not output from a real server.** Properties such as `evaluationTime`, `lastEvaluation`, `lastError`, or `groupNextToken` may appear depending on version and state.

### 12.1. Reading a rule group

| Field | Meaning |
| --- | --- |
| `data.groups` | List of currently loaded groups |
| `name` | Group name from rule file |
| `file` | Rule file path loaded by server |
| `interval` | Group evaluation interval; in the sample API, **in seconds** |
| `limit` | Output series/alerts limit if configured |
| `rules` | Recording/alerting rules in the group |
| `lastEvaluation` | Timestamp of latest evaluation if provided by endpoint/version |
| `evaluationTime` | Evaluation duration if provided |

An empty group after filtering does not necessarily mean an error; the endpoint may omit a group if no rules match the filter.

### 12.2. Reading a rule

| Field | Meaning |
| --- | --- |
| `name` | Recording name or alert name |
| `type` | `recording` or `alerting` in response |
| `query` | Loaded PromQL expression |
| `health` | Rule evaluation status, typically `ok`/`err`/`unknown` by version |
| `lastError` | Recent evaluation error when present |
| `labels` | Labels configured on the alert/rule, not necessarily all post-template labels |
| `annotations` | Display metadata for alerting rules |
| `duration` | `for` duration on alerting rules, in seconds in sample API |
| `alerts` | Active alert instances of the alerting rule, when included |

**`health="ok"` does not mean the rule returns a non-empty result or that users have no issues.** It means the rule recorded no evaluation error as represented by the API/version. A completely valid expression can return an empty vector.

## 13. Filtering rules to reduce cost and focus investigation

### 13.1. Alerting rules only

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

### 13.2. Recording rules only

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/rules?type=record'
```

**Important difference:** the URL filter uses `type=alert` or `type=record`, while the JSON output may use `"type":"alerting"` and `"type":"recording"`. Do not confuse the filter parameter values with the display field values.

### 13.3. Selecting by group or rule name

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'rule_group[]=checkout-availability'
```

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'rule_name[]=CheckoutTargetDown'
```

Parameter names containing `[]` should use `--data-urlencode` to avoid URL-encoding mistakes or shell globbing.

### 13.4. Selecting by file

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'file[]=rules/checkout.rules.yml'
```

The `file[]` value must match the path recorded by the server. Some systems use absolute paths or different prefixes, so inspect `data.groups[].file` first.

### 13.5. Fetching rules only, excluding nested alert instances

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'type=alert' \
  --data-urlencode 'exclude_alerts=true'
```

Useful when inventorying rule definitions without downloading thousands of nested alert instances. **If using `exclude_alerts=true`, never conclude no alerts are firing merely because the `alerts` field is missing.**

### 13.6. Filtering by configured labels

On versions supporting `match[]`:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'match[]={severity="critical"}'
```

Note that `match[]` applies to **labels configured in the rule definition**, not necessarily labels after template expansion. An alert whose `severity` is templated dynamically or derived from the expression might not match the filter as you expect.

### 13.7. Pagination when many groups exist

Newer API versions support `group_limit` and `group_next_token`:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'group_limit=100'
```

If the response includes `data.groupNextToken` (or field location per version docs), the client passes that token on the next call using `group_next_token` together with `group_limit`.

If rules are reloaded/modified while you paginate, **pages are not guaranteed to represent an atomic snapshot**. Use version/config hash/observation timestamp when automation needs strict reconciliation, and handle HTTP 400 if a token expires.

## 14. Loaded rule file differs from the file just edited on disk

Scenario: a developer edits `checkout.rules.yml` in Git, yet the API still returns the old expression.

Possible causes:

- Prometheus has not reloaded configuration or rule files yet.
- The file mounted into the container is not the edited file.
- `rule_files` does not match the new path.
- Reload failed due to YAML/PromQL syntax errors, so the server kept running the previous valid configuration.
- You are calling the wrong Prometheus replica/environment.
- Rules are generated by an operator/Helm, and the resource has not reconciled yet.

### 14.1. Cross-checking effective config

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

The response contains `data.yaml`, which is the loaded Prometheus configuration dumped as YAML (typically stripped of comments). Check `rule_files`, `scrape_configs`, and effective settings.

Do not assume `/api/v1/status/config` returns the full contents of external rule YAML files; to inspect actual rule definitions, read `/api/v1/rules`.

### 14.2. Checking runtime info about the last reload

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
```

Version-dependent fields can include `reloadConfigSuccess`, `lastConfigTime`, and `serverTime`. Combine with Prometheus logs and self-metrics to investigate reloads.

### 14.3. Validating before reloading

```bash
promtool check config ./prometheus.yml
promtool check rules ./rules/checkout.rules.yml
```

These commands are for learners to run in a lab or CI. **Reading status via the API does not require calling reload**. `/-/reload` is a mutating admin/lifecycle endpoint used only with proper authorization and workflow; do not put it into read-only inspection scripts.

## 15. Reading alert instances via GET /api/v1/alerts

Endpoint:

```http
GET /api/v1/alerts
```

Command:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Example JSON:

```json
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "CheckoutTargetDown",
          "job": "checkout",
          "instance": "10.0.1.20:8080",
          "severity": "warning",
          "team": "payments"
        },
        "annotations": {
          "summary": "Checkout scrape failed",
          "runbook_url": "https://runbooks.example.com/payments/scrape-failed"
        },
        "state": "firing",
        "activeAt": "2026-12-06T02:00:00Z",
        "value": "0"
      }
    ]
  }
}
```

`/api/v1/alerts` returns only **active alerts inside Prometheus**, typically `pending` or `firing`. It **does not list every inactive rule**. To confirm a rule exists even when not triggered, use `/api/v1/rules?type=alert`.

### 15.1. Distinguishing pending and firing

- **Pending:** the expression returned a matching element, but the alert has not yet satisfied `for`.
- **Firing:** the condition satisfied `for` (or the rule has no `for`) and is active per evaluation.
- **Inactive:** the rule has no active alert instances, so it does not normally appear in `/api/v1/alerts`.

A rule with `for: 5m` whose expression has been true for 2 minutes will be `pending`, not `firing`. Do not trigger pagers merely because `pending` appears if policy only pages on `firing`.

### 15.2. `activeAt` is not notification delivery time

`activeAt` reflects when the alert first became active in Prometheus semantics, **not** when Alertmanager sent a notification or an on-call engineer acknowledged it.

Between pending/firing and notification stand several stages:

```text
Expression true
  → pending for `for` duration
  → firing in Prometheus
  → Prometheus dispatches alerts to Alertmanager
  → Alertmanager grouping/routing/silencing/inhibition
  → receiver dispatch
  → notification reaches on-call
```

Therefore, Prometheus firing without a page **does not automatically prove** the Prometheus HTTP API is broken.

### 15.3. `value` is a JSON string, not a JSON number

In the API sample, `"value":"0"` is a **string**. PromQL sample values may be serialized as strings such as `"1e+00"` or `"0.083"`.

Clients must parse it numerically when doing arithmetic, while handling `NaN`/`Inf` or special float values if returned. Do not treat `value=0` on an `up == 0` alert as “zero-severity alert”: a PromQL comparison without `bool` keeps the original `0` value of `up` in the result element while the comparison condition is true.

### 15.4. Labels are identity, annotations are context

`labels` usually hold `alertname`, `service`, `instance`, `team`, `severity`. `annotations` hold `summary`, `description`, `runbook_url`.

Do not put dynamic timestamps, raw URLs, or request IDs into alert labels: they mint new alert instances and break Alertmanager grouping/deduplication. Put current values in annotations via proper templates instead.

## 16. How do the Rules API and Alerts API differ?

| Question | `/api/v1/rules` | `/api/v1/alerts` |
| --- | --- | --- |
| Is the rule loaded? | **Yes** | Not enough info |
| Are recording rules listed? | **Yes** | No |
| Query/labels in alert definition? | **Yes** | Only metadata of active alert instances |
| Rule evaluation health? | **Yes**, via version-supported fields | Not the primary source |
| Which alert instances are pending/firing? | Can be nested in alerting rules | **Directly** |
| Lists inactive alert rules? | Yes if loaded | No |
| Shows whether receiver sent a page? | No | No |
| Shows group interval/file? | **Yes** | No |

### 16.1. Combining them in practice

If an alert is missing, ask in order:

1. Does `/api/v1/rules?type=alert` list that rule?
2. Does the rule have `health="ok"`? Is the query expression valid?
3. Does `/api/v1/alerts` show a `pending` or `firing` instance?
4. If not, does the instant expression return any series?
5. If `firing`, does `/api/v1/alertmanagers` show an active Alertmanager endpoint?
6. Did Alertmanager API/UI/receiver see and dispatch the notification?

Never start by tweaking receiver configs before verifying the rule is even loaded.

### 16.2. The API does not provide full alert history

`/api/v1/alerts` is a **snapshot of currently active state**, not a complete event log of every historical firing/resolved event.

Prometheus maintains synthetic `ALERTS{alertname="...",alertstate="pending|firing"}` time series while alerts are active, queryable over time in TSDB. However, that history depends on retention, staleness, ingest quality, and labels; it does not replace an incident/notification system's audit log.

## 17. Reading Alertmanager targets used by Prometheus

Endpoint:

```http
GET /api/v1/alertmanagers
```

Example:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alertmanagers'
```

Example response:

```json
{
  "status": "success",
  "data": {
    "activeAlertmanagers": [
      {
        "url": "http://alertmanager:9093/api/v2/alerts"
      }
    ],
    "droppedAlertmanagers": []
  }
}
```

Some older docs/versions show legacy v1 endpoint URLs in payloads; use **the URL actually returned by your server**, rather than assuming the alert-push protocol/version purely from doc samples.

### 17.1. An active Alertmanager does not guarantee notification delivery

Having an entry in `activeAlertmanagers` means Prometheus has an alert-receiving endpoint after discovery/relabeling; it **does not prove**:

- The endpoint is reachable.
- Alert push requests succeed.
- Alertmanager routing selects the expected receiver.
- Receiver credentials are valid.
- Notifications reached pager/chat.
- The alert wasn't silenced or inhibited.

To verify delivery, inspect Alertmanager's API/UI, logs, and notification metrics, outside the basic scope of Prometheus HTTP API.

### 17.2. Do not confuse dropped Alertmanagers with dropped scrape targets

Both APIs use `active`/`dropped`, but for different objects:

- `/api/v1/targets`: scrape targets.
- `/api/v1/alertmanagers`: Alertmanager endpoints Prometheus discovered for alert delivery.

Do not merge both lists into one inventory.

## 18. Cross-checking with PromQL: metric presence and scrape status

API target snapshots are very useful, while PromQL reveals the **timeline** and impact on TSDB.

### 18.1. Current `up` status

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}'
```

The query response has its own format, typically:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "10.0.1.20:8080"
        },
        "value": [1796522400, "0"]
      }
    ]
  }
}
```

Timestamp and numbers are illustrative. Cross-check the labelset and query time against the Targets API snapshot.

### 18.2. Scrape failures in a window

```promql
sum by(job, instance) (
  increase(up{job="checkout"}[15m] == bool 0)
)
```

**Do not use the expression above as a standard failure counter.** `up` is a 0/1 gauge, whereas `increase()` is designed for counters; applying it to a boolean gauge yields meaningless results. Instead, use an appropriate gauge/range-vector query:

```promql
count_over_time(up{job="checkout"}[15m])
-
sum_over_time(up{job="checkout"}[15m])
```

For 0/1 samples present in the window, this difference counts `up=0` samples. It **does not** count scrapes missed after a target leaves discovery, nor is it outage seconds. If scrape interval changes or samples are missing, interpret carefully.

### 18.3. Ratio of `up` samples equal to 1

```promql
avg_over_time(up{job="checkout"}[30m])
```

A value of 0.95 means roughly 95% of present `up` samples in the window equal 1. This is **the scrape success ratio among present samples**, not a user-facing service availability SLO.

### 18.4. Target missing from discovery

```promql
absent(up{job="checkout"})
```

`absent` returns an element when **no series at all** match the selector at evaluation time. It does not automatically catch **a single missing instance** while other instances in the same job remain.

To detect “one of three replicas disappeared,” you need an expected inventory source (Kubernetes/CMDB/other metrics), matching identity comparison, and knowledge of target lifecycle.

## 19. Hands-on lab: one target Up, one target Down, and one target Dropped

This lab describes files/commands **learners can run in their own isolated environment**. Do not create those lab files in this repository or run workloads outside the assigned task scope.

Observation goals:

- Prometheus scrapes itself: target `health=up`.
- An address with no exporter: target `health=down`.
- Another address dropped by `relabel_configs`: appears in `droppedTargets` if retained.
- An alert based on `up==0` transitioning from `pending` to `firing`.
- `/api/v1/rules` and `/api/v1/alerts` cross-checked directly.

### 19.1. `prometheus.yml` config for the lab

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

rule_files:
  - "lab.rules.yml"

scrape_configs:
  - job_name: prometheus-lab
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: api-lab
    file_sd_configs:
      - files: ["lab-targets.json"]
        refresh_interval: 30s

    relabel_configs:
      - source_labels: [__address__]
        regex: ".*:9918"
        action: drop

    keep_dropped_targets: 10
```

In the lab, `127.0.0.1:9917` is kept for scraping and will normally be Down when no exporter is listening; `127.0.0.1:9918` is dropped by the regex rule. Both are dummy ports and **not** recommended in real environments.

**Note:** `keep_dropped_targets` is a scrape-config option on supporting versions. On very old versions, check docs/schema and adjust before loading.

### 19.2. Create `lab-targets.json` for file-based SD

```json
[
  {
    "targets": [
      "127.0.0.1:9917",
      "127.0.0.1:9918"
    ],
    "labels": {
      "environment": "lab",
      "service": "example-api"
    }
  }
]
```

With file SD, Prometheus updates targets when file contents change without requiring a full config reload for every target group change.

### 19.3. Create `lab.rules.yml`

```yaml
groups:
  - name: api-lab-rules
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: |
          sum by(job) (
            up{job="api-lab"}
          )

      - alert: ApiLabTargetDown
        expr: |
          up{job="api-lab"} == 0
        for: 1m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "API lab exporter {{ $labels.instance }} is down"
          description: "Scrape fails for at least 1 minute"
          runbook_url: "https://runbooks.example.com/lab/scrape-down"
```

`job:targets_up:sum` records total `up` targets. When one active target is down, it records 0. If all active targets vanish from discovery, `sum by(job)` on an empty vector **produces no series**, rather than automatically emitting 0.

### 19.4. Validate configuration

```bash
promtool check config ./prometheus.yml
promtool check rules ./lab.rules.yml
```

Then start a lab Prometheus appropriately for your machine/container:

```bash
prometheus --config.file=./prometheus.yml
```

Ensure port `9090` is free and choose an isolated TSDB directory. Never accidentally launch a lab server pointing at a production TSDB data directory.

### 19.5. Step A — Inspect active/dropped

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any' |
  jq '.data | {
    active: [.activeTargets[] | {scrapePool, labels, health, lastError}],
    dropped: [.droppedTargets[] | {scrapePool, discoveredLabels}]
  }'
```

Expected:

- `prometheus-lab`: self-scrape target normally `up`.
- `api-lab`, address `9917`: active target with `health=down`.
- `api-lab`, address `9918`: in `droppedTargets` due to drop regex.
- No `up` series for `9918` under job `api-lab`.

If `9917` happens to have a service listening, that target may respond differently. Check ports beforehand or pick a lab endpoint confirmed to have no exporter.

### 19.6. Step B — Filter a scrape pool

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'scrapePool=api-lab' \
  --data-urlencode 'state=active' |
  jq '.data.activeTargets[] | {labels, health, lastError, lastScrape}'
```

Note:

- What is `health`?
- Does `lastError` report connection refused or timeout?
- How recent is `lastScrape`?
- Does `scrapeUrl` point to port 9917?

### 19.7. Step C — Inspect rules

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'rule_group[]=api-lab-rules' |
  jq '.data.groups[] | {name, interval,
      rules: [.rules[] | {name, type, health, query, alerts}]}'
```

Expect the group to have **one recording rule** and **one alerting rule**.

If JSON omits the group, check:

- `rule_files` in effective config.
- Whether the rule file is mounted/readable at the right path.
- Whether `promtool check rules` PASSes.
- Whether reload succeeded.
- Whether the client is calling the right lab server.

### 19.8. Step D — Watch alert go pending then firing

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts' |
  jq '.data.alerts[]
    | {state, labels, activeAt, value, annotations}'
```

With `for: 1m` and a 30s evaluation interval, once `up==0` first evaluates, the alert normally goes `pending` before `firing`. Wait for enough evaluation cycles to observe both.

An `alerts: []` response right after startup **does not prove the rule is broken**: the target may not have scraped yet, the rule may not have evaluated yet, or `for` has not elapsed.

### 19.9. Step E — Diagnose target loss caused by relabeling

Change the drop rule from `9918` to `9917` in the lab config, validate/reload per authorized workflow. Afterward, `9917` is no longer active; `up{job="api-lab"}` for that address no longer has live series either.

With no active down targets left, `ApiLabTargetDown` can return to `inactive` after state cleanup. It **no longer detects** that relabeling just dropped a target intended to be scraped.

This is a critical lesson: **“no target-down alert” does not mean all expected targets are up**. Monitor inventory/SD coverage separately.

### 19.10. Step F — Clean up

Stop the lab server, restore configs, and confirm no lab port 9917/9918 targets exist in production. Clean up only inside the permitted lab folder; never delete TSDB or config from a live running Prometheus.

## 20. Writing a status reader script with Python standard library

This snippet illustrates a **read-only status checker**, requiring no HTTP libraries outside Python's standard library.

It will:

1. Fetch targets, rules, and alerts.
2. Check HTTP/JSON status.
3. Print active/dropped/Down target counts.
4. Print rule group count and rules reporting health error.
5. Count pending and firing alerts.
6. Avoid dumping sensitive labels or internal URLs to stdout by default.

Save in a practice folder as `prometheus_status.py`:

```python
#!/usr/bin/env python3
import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

def get_api(base, path, timeout):
    url = base.rstrip("/") + path
    request = Request(
        url,
        headers={"Accept": "application/json"}
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status < 200 or response.status >= 300:
                raise RuntimeError(f"HTTP status {response.status}")
            payload = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f"Cannot read {path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"{path}: response is not JSON object")
    if payload.get("status") != "success":
        raise RuntimeError(
            f"{path}: {payload.get('errorType')}: {payload.get('error')}"
        )
    return payload.get("data") or {}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:9090",
        help="Prometheus base URL (prefer secured endpoint)"
    )
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()

    try:
        targets = get_api(args.url, "/api/v1/targets?state=any", args.timeout)
        rules = get_api(args.url, "/api/v1/rules", args.timeout)
        alerts = get_api(args.url, "/api/v1/alerts", args.timeout)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    active = targets.get("activeTargets") or []
    dropped = targets.get("droppedTargets") or []
    down = [t for t in active if t.get("health") == "down"]
    groups = rules.get("groups") or []

    all_rules = [
        rule
        for group in groups
        for rule in (group.get("rules") or [])
    ]
    unhealthy_rules = [
        rule for rule in all_rules
        if rule.get("health") == "err"
    ]

    active_alerts = alerts.get("alerts") or []
    pending = [a for a in active_alerts if a.get("state") == "pending"]
    firing = [a for a in active_alerts if a.get("state") == "firing"]

    print(f"targets_active={len(active)}")
    print(f"targets_dropped_retained={len(dropped)}")
    print(f"targets_down={len(down)}")
    print(f"rule_groups={len(groups)}")
    print(f"rules_loaded={len(all_rules)}")
    print(f"rules_health_err={len(unhealthy_rules)}")
    print(f"alerts_pending={len(pending)}")
    print(f"alerts_firing={len(firing)}")

    if down:
        print("down targets (scrapePool/job/instance):")
        for target in down:
            labels = target.get("labels") or {}
            print(
                f"  {target.get('scrapePool', '?')}"
                f" / {labels.get('job', '?')}"
                f" / {labels.get('instance', '?')}"
            )

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

Run:

```bash
python3 prometheus_status.py --url http://127.0.0.1:9090
```

**Script limitations:**

- This is a **triage example**, not a complete monitoring system.
- `targets_dropped_retained` counts currently retained dropped targets, **not** every target ever dropped.
- `health=unknown` or missing fields are not counted as Down; check per version.
- `rules_health_err` only counts rules with `health == "err"`; other API/version states may exist.
- The script does not count targets missing from expected SD inventory.
- It captures a single snapshot and does not verify alert notification delivery.
- If `/rules` pagination is needed for huge rule sets, fetch all pages.
- URLs with TLS/internal auth need proper credential handling; never embed passwords in code or print tokens to logs.

## 21. Comparing multiple Prometheus replicas in HA architectures

An HA deployment commonly runs Prometheus A and Prometheus B scraping the same targets, each independently:

- Running service discovery.
- Relabeling targets.
- Scraping and writing local TSDB.
- Evaluating recording/alerting rules.
- Sending alerts to Alertmanager, which deduplicates them.

Thus:

```text
Prometheus A: active target node-x = down
Prometheus B: active target node-x = up
```

can indicate a **network/access asymmetry** between replicas, rather than `node-x` being globally down everywhere.

### 21.1. HA comparison steps

1. Call `/api/v1/status/buildinfo` on both A and B.
2. Call `/api/v1/targets?state=active` on each server.
3. Compare `scrapePool,labels,health,lastError,lastScrape` for the same target identity.
4. Compare `/api/v1/rules` and `/api/v1/alerts` close together in time.
5. Check external labels `replica`/`cluster` in config and HA Alertmanager policies.
6. If one server has different rules loaded, investigate config reload/reconciliation.
7. If notifications duplicate, check grouping/deduplication and external labels before altering alert expressions arbitrarily.

**Do not query a deduplicating query frontend and assume it shows each Prometheus server's scrape manager state.** Call each server's API directly when diagnosing source behavior.

## 22. Security and safe operation of the HTTP API

Although most endpoints in this lesson are read-only, responses can still reveal:

- Internal IP addresses/ports.
- Pod names, namespaces, cluster names.
- Service names and topology.
- PromQL rule expressions and alert thresholds.
- Discovered labels containing infrastructure metadata.
- Runbook/dashboard URLs and operator team names.

### 22.1. Never expose Prometheus API publicly

Recommendations:

- Use network isolation, firewalls, VPNs, or internal ingress.
- Enable TLS/authentication or place behind an authenticating/authorizing reverse proxy.
- Grant only necessary read access to automation.
- Bound polling rate and response size; avoid 1-second loops fetching all rules/dropped targets.
- Do not paste raw JSON containing sensitive metadata into public issues/logs.
- Verify CSP/proxy configs and audit logs per organizational policy.

### 22.2. Distinguishing read APIs from admin/lifecycle APIs

| API | Mutating? | Scope |
| --- | --- | --- |
| `GET /api/v1/targets` | No | Read scrape/SD status |
| `GET /api/v1/rules` | No | Read loaded rules |
| `GET /api/v1/alerts` | No | Read active alerts |
| `GET /api/v1/status/config` | No | Read effective config |
| `POST/PUT /-/reload` | **Yes** | Reload config/rules when lifecycle API is enabled |
| `POST/PUT /-/quit` | **Yes** | Request server shutdown when enabled |
| TSDB admin API | **Potentially** | Data-mutating operations requiring separate restriction |

This lesson uses **read operations only**. Never test admin endpoints on production just to “check if the API works.”

### 22.3. Avoid passing tokens in URL query strings

When auth is needed, use HTTP headers or proxy auth mechanisms; never embed API tokens in `?token=...`, as URLs appear in logs, shell history, screenshots, and monitoring. When using `curl` with credentials, consider `--config`/env vars/secret stores per policy to avoid leaks in shell history or process lists.

## 23. Query cost and polling limits

Targets/Rules/Alerts status calls are usually cheaper than heavy PromQL queries, yet not free:

- `/targets` returns all active/dropped target info, potentially tens of thousands of entries.
- `/rules` can carry huge group definitions and nested alert instances.
- `/alerts` can spike during alert storms.
- `/targets/metadata` can be huge if unfiltered.
- `/targets/relabel_steps` is an experimental API not intended for high-frequency large-scale polling.

### 23.1. Load-reduction practices

- Filter with `state=active` and `scrapePool=...` when only one job is needed.
- Filter with `type=alert`, `rule_group[]=...`, or `exclude_alerts=true` when checking rules inventory.
- Filter metadata with `metric=...` and `match_target=...`.
- Use caching/polling intervals aligned with scrape/rule evaluation cadences.
- Avoid scripts fetching all rules across dozens of servers every few seconds.
- When paginating rules, read all pages and detect inconsistencies caused by reloads.

### 23.2. Do not treat polling APIs as historical logs

API snapshots show current state. To know how often a target went down over 24 hours or when an alert fired historically, use:

- PromQL/range queries and retention for corresponding metrics.
- Synthetic `ALERTS` time series.
- Prometheus self-metrics.
- Notification/incident history in Alertmanager or on-call tools.
- Logs/audit records per policy.

Avoid storing every raw JSON response indefinitely without a retention plan; doing so creates redundant sensitive operational data.

## 24. Common mistakes when reading status

| Symptom | Misconception or cause | Proper check |
| --- | --- | --- |
| `status="success"` yet target still fails scrapes | API request success is not target up | `health,lastError,lastScrape` |
| Target in `active` yet reports Down | Active only means scheduled for scraping | Endpoint/network/TLS/timeout |
| Target absent from `active` assumed Down | Might be dropped or never discovered | Dropped list, SD source |
| Dropped target treated as broken exporter | `drop` is a relabeling decision | `discoveredLabels` and relabel rules |
| Dropped list empty so assumed nothing dropped | Capped by `keep_dropped_targets` or never discovered | Effective config and SD source |
| `/targets` shows `up` yet HTTP metric empty | Metric not exported or dropped by metric relabel | `/targets/metadata`, exposition, PromQL |
| Seeing `rules: []` after filtering | Name/type/file filter mismatch | Remove filters and inspect full groups |
| `type=alerting` returns unexpected output | Query filter uses `type=alert` | Use documented filter values |
| Rule in `/rules` yet no alert in `/alerts` | Rule inactive or not past `for` | Rule query, pending/firing states |
| Alert firing in Prometheus yet no page | Issue in Alertmanager/receiver | `/alertmanagers` + Alertmanager API |
| `lastError=""` yet PromQL lacks metric | Successful scrape doesn't guarantee every metric | Metadata, metric relabeling |
| `up==0` does not alert on vanished target | Target left discovery → no series left | Expected inventory and `absent` logic |
| `/rules` `health="ok"` yet query empty | Valid query can match zero series | Test expression directly |
| API fields change after upgrade | Version-sensitive endpoint/fields | Build info, API docs, tolerant parser |
| Python script says `Down=0` while a target is `unknown` | Script only filtered `health=down` | Track `unknown`/missing separately |
| Target scrape differs between HA replicas | Network/config asymmetry | Query each server directly |
| Assuming `activeAt` is page send time | It is when alert became active | Cross-check Alertmanager receiver |
| API 200 yet `data` lacks expected shape | Filter/permission/proxy/API change | Check JSON schema/version |
| Using metadata to prove remote-write series don't exist | Metadata API covers target-scraped metrics only | Query data and check ingest path |
| Treating `/service-discovery` UI as stable API | Web UI page, not a guaranteed v1 API | Use `/targets`; test experimental carefully |
| Polling full Prometheus fleet every 1s | Heavy API/JSON load, memory/network spike | Scoped polling, cache, and rate limits |

## 25. Investigation runbook: “Pods exist yet metrics are missing”

Illustrative scenario: Kubernetes shows `checkout` has three Ready Pods, yet Grafana displays only two `instance`s.

### Step 1 — Identify the right Prometheus server

Fetch `buildinfo`, `runtimeinfo`, and URL. Confirm the Grafana datasource points to the right system/tenant/cluster; if HA, inspect both replicas.

### Step 2 — Count `activeTargets` in the scrape pool

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  --data-urlencode 'scrapePool=checkout-api' |
  jq '.data.activeTargets
      | map({labels, health, lastError, scrapeUrl})'
```

Classify:

- All three present? If one is `health=down`, debug scraping.
- Only two? Go to Step 3.
- None? Check scrape config and SD source.

### Step 3 — Check `droppedTargets`

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=dropped' \
  --data-urlencode 'scrapePool=checkout-api' |
  jq '.data.droppedTargets | map({scrapePool, discoveredLabels})'
```

If the third Pod appears here, inspect target relabeling. If absent, do not conclude yet: it may not have been discovered or the dropped list may be capped.

### Step 4 — Compare `discoveredLabels` and post-relabel labels

On an active target, compare `discoveredLabels.__address__` with `labels.instance`. Inspect namespace/pod/service selectors and `__meta_*` in discovery.

If all Pods are discovered yet one Pod is dropped, use the relabel visualizer UI or experimental API on supporting versions to pinpoint which rule drops it.

### Step 5 — Check `scrapeUrl` and `lastError`

If a target is active/down, classify the error:

- Connection refused: exporter/port/listener.
- Timeout: network/latency, scrape timeout, stalled exporter.
- 401/403: auth/authorization.
- TLS/certificate: trust/SNI/scheme.
- 404: wrong metrics path.
- Parse error/sample limit: invalid exporter payload or exceeded limit.

### Step 6 — Verify the actual metric

If `health` is `up` for all three:

```promql
up{job="checkout-api"}
```

```promql
count by(instance) (
  http_requests_total{job="checkout-api"}
)
```

`http_requests_total` is illustrative; verify the real exporter metric name and metric relabeling.

### Step 7 — Check rules if dashboard uses a recording metric

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'type=record' |
  jq '.data.groups[].rules[] | {name, health, query}'
```

If the recording rule runs `sum by(job)`, it **intentionally drops `instance`**. You cannot expect Grafana to split three instances from an already aggregated metric. If the rule query errored or hasn't reloaded, check `health/lastError`.

### Step 8 — Check alerts without treating them as the sole signal

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts' |
  jq '.data.alerts[] | {labels, state, activeAt}'
```

If no alerts exist, the rule may not be loaded, may be pending, inactive, or may not cover targets missing from discovery. Never use “no firing alert” to prove the metrics pipeline is complete.

### Step 9 — Verify recovery

After fixing SD/relabeling/scraping:

- `/targets` shows all expected targets active and `health=up`.
- PromQL `up` and app metrics emit expected labels/values.
- Rule groups report no errors and recording series appear.
- Alerts match real state; no alert masking.
- Dashboards/SLIs return to the expected replica count.

## 26. Quick decision table for on-call

| First question | API/signal | Next step |
| --- | --- | --- |
| Is Prometheus alive? | `/-/healthy`, `/-/ready` | Check network/server if failing |
| Did it load the right config? | `/api/v1/status/config` | Verify `rule_files/scrape_configs` |
| Did it discover targets? | `/api/v1/targets?state=any` | Inspect active/dropped/SD source |
| Was target dropped by relabeling? | `droppedTargets.discoveredLabels` | Check relabel rules/visualizer |
| Are scrapes of the target failing? | `activeTargets.health/lastError` | Network/auth/TLS/path/timeout |
| Are metrics being ingested? | `/api/v1/query?query=up...` | Query metric, check metric relabeling |
| Does the rule exist? | `/api/v1/rules` | Check loaded name/file/group |
| Is the rule evaluating cleanly? | `rules[].health/lastError` | Self-metrics, rule expression |
| Is an alert pending/firing? | `/api/v1/alerts` | Read `activeAt/labels` |
| Does Prometheus have Alertmanager endpoints? | `/api/v1/alertmanagers` | Check Alertmanager connectivity |
| Did on-call receive the notification? | Alertmanager/receiver API, logs | Routes/silences/inhibition/integration |

## 27. Self-check exercises

**Q1.** A target is in `activeTargets` with `health="down"`. Is it “active”?

*Answer:* Yes. Active means it is scheduled for scraping; Down means the most recent scrape failed.

**Q2.** A target is in `droppedTargets`. Can you conclude the exporter is dead?

*Answer:* No. The target was excluded by target relabeling; it is not scraped by that job.

**Q3.** At which stage do `discoveredLabels` and `labels` differ?

*Answer:* `discoveredLabels` are labels from SD before target relabeling; `labels` are labels after relabeling on an active target.

**Q4.** A Pod is missing from both `active` and `dropped`. Can you conclude the Pod does not exist in Kubernetes?

*Answer:* No. SD may not have discovered the Pod due to selectors/RBAC/config, or the dropped list may be capped; check an independent inventory source.

**Q5.** Which request fetches alerting rules only?

*Answer:* `GET /api/v1/rules?type=alert`. JSON output uses `type="alerting"`.

**Q6.** `/api/v1/alerts` shows no alert instance. Must the rule have been deleted?

*Answer:* No. The rule may be inactive, pending without matching series yet, or not loaded. Check `/api/v1/rules`.

**Q7.** What does `state="pending"` mean on an alert?

*Answer:* The condition is true, but the `for` duration has not yet been met; it is not firing in Prometheus yet.

**Q8.** Does a firing alert mean the receiver got paged?

*Answer:* No. Verify Prometheus→Alertmanager delivery, routing, silences/inhibition, and receiver.

**Q9.** Why doesn't `/api/v1/targets/metadata` show metrics ingested via remote write?

*Answer:* The endpoint reflects metadata from targets scraped directly; it is not guaranteed for remote write/OTLP data.

**Q10.** Does `state=dropped` return every target ever dropped?

*Answer:* No. It reflects currently retained dropped targets in discovery state, capped by `keep_dropped_targets`, not a historical log.

**Q11.** Do `health=up` and `status=success` in the same response mean the same thing?

*Answer:* No. `status` is API request success; `health` is scrape target status.

**Q12.** Is `increase(up[15m])` appropriate for counting scrape failures?

*Answer:* No. `up` is a gauge; use `count_over_time(up[15m]) - sum_over_time(up[15m])` to count 0-valued samples in the window while series are present.

**Q13.** A rule output is missing `instance`. Can you recover `instance` via `/api/v1/alerts`?

*Answer:* Unlikely. If the recording expression ran `sum by(job)` and aggregated away `instance`, it is no longer in the output; fix the recording rule or query raw metrics.

**Q14.** Which API shows relabeling step by step? Is it stable?

*Answer:* `/api/v1/targets/relabel_steps` on supporting versions, explicitly marked experimental and subject to change or removal.

**Q15.** Why don't you need `/-/reload` to inspect status?

*Answer:* The `GET` endpoints in this lesson are read-only. Reload is an admin action modifying config/rules, requiring authorization and change control.

**Q16.** Two Prometheus HA replicas report different health for the same target. Conclusion?

*Answer:* Network/config/discovery phase may differ. Query each replica directly and compare `scrapeUrl`, `labels`, `lastError`, `lastScrape`, and build/config.

**Q17.** `rule_group[]=checkout` returns no groups even though the server has rules. Why?

*Answer:* Group name mismatch, bad client URL encoding, rule failed to load, or filter/version difference. Check unfiltered `/api/v1/rules` and buildinfo.

**Q18.** In JSON, what type is `"value":"1e+00"`?

*Answer:* A string representing the sample number; clients must parse it for math.

## 28. Acceptance checklist for a Prometheus status-reading tool

- [ ] Targets the right Prometheus server/version, not confused with Alertmanager or a query frontend.
- [ ] Every HTTP request has a sensible timeout and validates both HTTP status and JSON `status`.
- [ ] Parser tolerates missing optional fields, `warnings`/`infos`, and differing version schemas.
- [ ] Reads `activeTargets` and `droppedTargets` as two distinct status categories.
- [ ] Uses `health` and `lastError` to verify scrapes, not `active` alone.
- [ ] Distinguishes `discoveredLabels`/`labels` and target relabeling vs. metric relabeling.
- [ ] Treats dropped target counts as “retained,” not complete history.
- [ ] Filters by `scrapePool`/`state` when only one job is needed; avoids overly frequent full fetches.
- [ ] Cross-checks `/rules` for loaded definitions and `/alerts` for pending/firing instances.
- [ ] Passes `type=alert|record` properly on API requests.
- [ ] Does not treat API rule `health="ok"` as proof of non-empty samples or delivered alerts.
- [ ] Verifies `/alertmanagers` and Alertmanager receivers when end-to-end paging is required.
- [ ] Checks discovery source/inventory for targets absent from both active and dropped lists.
- [ ] Inspects metadata/labels/metric relabeling when scrapes succeed yet metrics are empty.
- [ ] Distinguishes Prometheus replicas in HA setups.
- [ ] Protects URLs/credentials and never publishes raw JSON containing sensitive topology/metadata.
- [ ] Status script is strictly read-only—never triggers reload/quit/series deletion.
- [ ] Tested against a healthy target, a Down target, a Dropped target, and a pending/firing alert.
- [ ] Includes a runbook for empty results, HTTP errors, and incompatible API versions.

## 29. Summary

- **`GET /api/v1/targets`** is the starting point for inspecting scrape/discovery: `activeTargets` are scheduled for scraping, `droppedTargets` were excluded by target relabeling. **Active does not mean Up; Dropped does not mean Down.**
- **`discoveredLabels`** describes labels prior to target relabeling; **`labels`** describes the post-relabeling label set. Comparing both clarifies why addresses and `job/instance` changed.
- **`health`, `lastError`, `lastScrape`, and `scrapeUrl`** help distinguish timeouts, port issues, TLS/auth errors, wrong metrics paths, and stale targets.
- **Target absence from both lists** is inconclusive alone; inspect the SD source, selectors/RBAC, and `keep_dropped_targets` limits.
- **`GET /api/v1/rules`** returns loaded rule groups and recording/alerting rules. Request filters use `type=record|alert`; JSON fields usually use `recording|alerting`.
- **`GET /api/v1/alerts`** returns active alert instances (`pending`/`firing`), **not** inactive rules. Firing in Prometheus does not prove Alertmanager/receiver delivery succeeded.
- **Service discovery UI** and the experimental `/api/v1/targets/relabel_steps` API assist relabel analysis, though you must check server version and avoid treating experimental APIs as stable contracts.
- **`/api/v1/targets/metadata`** helps only with metadata scraped directly from targets; use `/api/v1/query` to verify TSDB samples.
- Use **`/api/v1/status/config`, `/runtimeinfo`, `/buildinfo`, and `/api/v1/alertmanagers`** to cross-check config, reloads, version, and alert delivery targets.
- For accurate diagnosis, chain evidence along **SD → relabel → scrape → TSDB → rules → alerts → Alertmanager**. Keep status-reading scripts safe, bounded by timeouts, and rate-limited.

### Official references

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): response envelope, targets, rules, alerts, target metadata, alertmanagers, status.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, SD, `relabel_configs`, `keep_dropped_targets`, `rule_files`.
- [Prometheus — Service discovery: target relabeling visualizer](https://prometheus.io/blog/2025/12/02/visualizing-target-relabeling-rules-in-the-prometheus-ui/): UI for visualizing relabel rules in supporting releases.
- [Prometheus — File-based service discovery](https://prometheus.io/docs/guides/file-sd/): file SD model and target group updates.
- [Prometheus — Writing HTTP service discovery](https://prometheus.io/docs/prometheus/latest/http_sd/): SD source JSON payload and how Prometheus polls that endpoint.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, sample timestamps, lookback, staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `count_over_time`, `sum_over_time`, `absent`, `rate`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group evaluation and rule output.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, pending/firing, `ALERTS` time series.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, and distinguishing read vs. lifecycle endpoints.
- [Prometheus Alertmanager — API v2](https://prometheus.io/docs/alerting/latest/alerts_api/): Alertmanager's own API and version notes.
