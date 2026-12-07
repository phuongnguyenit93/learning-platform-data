# Testing `remote_write` or Agent Mode Under Controlled Outages

## 1. Hands-On Project: Interrupted Delivery Pipeline While Scraping Continues

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we operate Prometheus end to end across scraping, service discovery, relabeling, PromQL, rules, TSDB internals, Grafana, and performance/cardinality tuning. This **Comprehensive Hands-On Project** turns those concepts into a repeatable experiment: **collect metrics on a sender, stream via `remote_write` to a receiver, intentionally stop the receiver briefly, restore connectivity, and verify whether buffered samples backfilled completely**.

Consider an edge cluster Checkout deployment running a local Prometheus instance. Operators need answers to:

- When the central metrics receiver drops for 45–60 seconds, does the edge Prometheus keep scraping applications?
- Where do unsent samples live — purely in RAM, or replayed from the WAL?
- How do `prometheus_remote_storage_samples_pending`, retry counters, and highest-sent timestamps behave?
- Once the receiver returns, how do you prove **samples with timestamps inside the outage window** arrived rather than merely seeing fresh post-recovery samples?
- How do prolonged outages, full disks, wrong credentials, or protocol mismatches differ from brief transport drops?
- How does **Agent mode** differ from regular server `remote_write`, particularly without local PromQL, querying, or recording rules?

This lab operates under **strict safety bounds**. Never stop production Prometheus, disrupt live cluster networks, or delete live WALs/PVCs. Stateful commands below apply strictly to an isolated **Docker Compose lab project** built for this exercise.

### 1.1. Two Practice Tracks

| Track | Sender | Receiver | Key Distinction |
| --- | --- | --- | --- |
| **Track A — Server `remote_write`** | Standard Prometheus server with local TSDB and PromQL | Prometheus server with Remote Write receiver enabled | Compare sender local series directly against receiver remote series |
| **Track B — Agent mode** | Prometheus running `--agent`, scraping and forwarding via Agent WAL without local PromQL | Same lab receiver using separate sender volume | Evaluate forwarding durability when local PromQL querying is unavailable |

**Run Track A or Track B one at a time, never simultaneously** in this lab. Both forward to the same receiver service under distinct source labels; concurrent runs skew comparisons and consume extra host resources.

### 1.2. Learning Outcomes

After completing this lab, learners will be able to:

1. Trace the pipeline `scrape → WAL → remote_write queue/shards → HTTP receiver → central TSDB → PromQL`.
2. Deploy an **isolated** sender/receiver pair touching zero corporate backends.
3. Configure `remote_write.url`, queue names, bounded queue limits, and `external_labels` identifying sources.
4. Use the Targets API/`up` to separate **scrape success** from **remote-write success**.
5. Measure states before, during, and after outage, logging exact UTC timestamps rather than relying on one chart screenshot.
6. Inject outages **strictly on the receiver** without wiping volumes, keeping the sender uninterrupted.
7. Analyze retryable 5xx/network errors, non-retryable 4xx, 429 rate limits, and WAL/queue saturation.
8. Verify backfill via raw timestamp queries covering the **exact outage window**, never trusting a single post-recovery sample.
9. Run Agent mode (`--agent` / `--storage.agent.path`) and navigate its lack of local queries/rules.
10. Execute safe cleanup/rollback and write evidence-backed `PASS`/`FAIL`/`NOT TESTED` reports without claiming unverified zero-loss SLAs.

### 1.3. Lab Boundaries

- Examples use Prometheus **v3.10.0** as an illustrative reference release, not a universal latest or production mandate. Always verify approved image tags, digests, and policies before running.
- Host ports `19091` (server sender), `19092` (receiver), and `19095` (agent) bind strictly to `127.0.0.1`. Never open lab receivers to `0.0.0.0` or public ingress.
- The primary outage runs **45–60 seconds**, well inside documented WAL retention limits. Never leave receivers down for hours trying to force sample drops.
- This lesson **neither executes Docker nor touches live clusters or workspace files**. Snippets are provided for learners to assemble inside a private sandbox; execute against real binaries before reporting `PASS`.
- Prometheus's built-in flag-enabled Remote Write receiver is an **educational/PoC tool**, not a drop-in production replacement for dedicated large-scale, HA, multi-tenant remote storage backends.

## 2. Testing Architecture and Fault Boundary

```mermaid
flowchart LR
    E["Exporter or /metrics<br/>lab sender self-scrape"] -->|Periodic HTTP GET| S["Sender scrape manager"]
    S --> W["Local server TSDB/WAL<br/>or Agent WAL"]
    W --> Q["remote_write<br/>queue/shards"]
    Q -->|HTTP POST /api/v1/write| R["Receiver<br/>Prometheus TSDB"]
    R --> P["PromQL / query_range<br/>verify timestamps"]
    X["Controlled outage<br/>stop receiver 45-60s"] -.->|blocks only here| R
```

Three **independent state layers** operate simultaneously:

1. **Scrape state:** is the sender still scraping targets and appending samples locally/to WAL?
2. **Remote write state:** is the queue reading WAL, sending/retrying HTTP batches, and how much backlog waits?
3. **Receiver/query state:** is the receiver accepting writes and storing timestamps covering the outage?

`up=1` on the sender **never proves** the receiver got samples. Conversely, a restarted receiver still returns older historical queries even while incoming remote writes remain backlogged.

### 2.1. Safe vs Unsafe Fault Injections

| Action | Effect | Appropriate in Lab? |
| --- | --- | --- |
| `docker compose stop receiver` | Cuts transport while preserving sender and volumes | **Yes — primary experiment** |
| Stop sender | Halts scraping and forwarding altogether | **No** for main test |
| Delete sender WAL volume | Destroys retry buffer and loses data | **No** |
| Delete receiver volume | Erases historical proof | **No** |
| Point `remote_write.url` to prod | Leaks test telemetry outside sandbox | **No** |
| Unbounded load spike | Saturates host resources | **No** |
| Controlled staging auth/URL edit | Tests 401/403/429 handling | Optional advanced staging test |

### 2.2. Why Self-Scrape Serves as the Data Source

To avoid building a custom exporter, the sender scrapes its own `/metrics` endpoint:

```yaml
scrape_configs:
  - job_name: sender-self
    static_configs:
      - targets: ['127.0.0.1:9090']
```

Inside the **sender container**, `127.0.0.1:9090` targets the sender Prometheus process itself — **neither the host nor the receiver**. Because the sender keeps running during receiver outages, `up{job="sender-self"}` and self-metrics stay continuously generated, cleanly isolating transport recovery (unlike placing an exporter inside the receiver container).

Under Agent mode, self-scrape must target the **Agent's actual listen port** (e.g., `127.0.0.1:9095` when `--web.listen-address=:9095` is set). Leaving `9090` causes `up=0` and muddies remote-write testing with self-scrape failure.

### 2.3. Expected Behavior Across the Three Phases

| Phase | Sender Self-Scrape | Sender Remote Write | Receiver Query |
| --- | --- | --- | --- |
| **Baseline** | `up=1`, steady samples | Succeeds cleanly, low lag | New samples visible |
| **Receiver stopped** | Stays `up=1` if sender healthy | Retries/backlog grow, lag rises | Query endpoint unreachable |
| **Receiver restarted** | Stays `up=1` | Backfills from WAL, lag drains | Outage timestamps appear in raw range vectors |

These are **hypotheses to verify**, not pre-measured results. Actual queue drain timings depend on shards, throughput, WAL age, container startup, and Prometheus version.

## 3. Understanding `remote_write`, WAL, and Agent Mode Before Running

### 3.1. `remote_write` Does Not Replace Scraping

Prometheus still **pulls** from targets via scrapes, then **pushes** buffered batches outbound via Remote Write. Central receivers never scrape targets for the sender unless separately configured.

```text
Exporter --GET--> Sender --WAL/queue/HTTP POST--> Remote receiver
```

Never confuse `remote_write` with `remote_read`, OpenTelemetry OTLP, or Pushgateway — each differs in protocol, temporality, auth, and operational purpose.

### 3.2. Remote Write Queues Read from the WAL

Each configured remote endpoint runs a queue manager reading WAL segments across dynamic shards. Parameters like `capacity`, `max_shards`, `max_samples_per_send`, and `batch_send_deadline` govern memory buffers and parallelism. When queues fill, WAL reading pauses without storing every backlogged sample inside in-memory `samples_pending`. **Never read `samples_pending == 0` as proof zero WAL backlog exists.**

Monitor actual lag via successful send timestamps vs `time()`, retry counters, WAL watcher lag, and receiver queries.

### 3.3. Short Outages Do Not Guarantee Zero Data Loss Everywhere

Successful backfill requires:

- Sender keeps scraping and appending to WAL cleanly.
- WAL keeps adequate disk headroom without truncating unsent segments.
- Queue is permitted to retry the encountered error (network/5xx vs non-retryable 4xx).
- Receiver agrees on **protocol**, tenancy, labels, and timestamps.
- `write_relabel_configs` does not drop needed metrics.
- `sample_age_limit` does not discard aging samples prematurely.
- Receiver/backend accepts older backfilled timestamps without out-of-order rejection.

Keeping the outage under 45s in a clean lab gives high replay reliability, **not a mathematical guarantee for arbitrary production topologies**.

### 3.4. Server `remote_write` vs Agent Mode

| Feature | Prometheus Server + `remote_write` | Prometheus Agent Mode |
| --- | --- | --- |
| Scrape / SD / Relabeling | Yes | Yes |
| Local PromQL Query API | **Yes** | **No** |
| Local recording/alerting rules | **Yes** | **No** |
| Local storage | Queryable TSDB + WAL | Ephemeral forwarding Agent WAL; zero queryable TSDB |
| Remote write | Yes | Primary purpose |
| Inspecting samples during outage | Query local sender directly | Check sender `/metrics` & Targets, then receiver post-recovery |
| Disconnected WAL retention | Governed by TSDB compaction/truncation | Governed by Agent min/max retention flags |
| Best suited for | Edge querying/rules + optional forwarding | Lightweight scrape & forward to central store |

Agent mode is **not Alertmanager or an external exporter** — it is a flag on Prometheus itself (`--agent` in Prometheus 3.x; legacy 2.x guides used `--enable-feature=agent`).

### 3.5. WAL Retention Bounds — Always Verify Your Version

Classic `remote_write` tuning warns of replay loss during multi-hour receiver outages (historically citing **~2 hours** in server mode). Never assume identical limits across releases:

- Prometheus Agent mode provides `--storage.agent.retention.min-time` (default `5m`) and `--storage.agent.retention.max-time` (default `4h` per recent CLI docs).
- Legacy Agent docs still reference a "two-hour buffer"; verify actual **running binary flags and truncation mechanics** before capacity planning.
- A 15-day or 30-day local TSDB block retention **does not mean `remote_write` replays 15 days of backlog**.
- `sample_age_limit` can discard aged samples earlier even while WAL retains them.

To keep data safe, keep our lab outage **under 1 minute** rather than trying to exhaust retention.

## 4. Preparing the Isolated Lab Environment

### 4.1. Prerequisites

- Authorized lab machine running Docker Engine and Compose v2.
- Permission to run local containers without production credentials or kubeconfigs.
- Headroom for two Prometheus containers and a few minutes of self-scrape WAL using isolated named volumes.
- `curl` and `jq` (on Windows PowerShell, use `curl.exe` and standalone `jq` or adjust scripts for `Invoke-RestMethod`).
- Free loopback ports `19091`, `19092`, and `19095`.
- Approved Prometheus container image access (override tag in your sandbox if mirroring internally).
- Unique Compose project name `prom-rw009` (if already in use on your host, pick another name and **never** stop/down unrelated projects).

### 4.2. Creating Your Lab Directory

In an authorized temporary workspace:

```text
prom-rw009/
├── compose.yml
├── receiver.yml
├── sender.yml
└── agent.yml
```

Create these files yourself inside a private folder; all commands assume your shell is inside that folder. **Never** run inside production TSDB/PVC paths, reuse live `storage.tsdb.path`/`storage.agent.path` folders, or paste real remote tokens.

### 4.3. Running Across Windows, macOS, and Linux

Docker Compose commands behave identically across all three platforms:

```bash
docker compose version
docker version
docker compose -p prom-rw009 config
```

Keep zero secrets in these files. On Windows PowerShell, swap `curl` for `curl.exe` to avoid PowerShell's `Invoke-WebRequest` alias.

### 4.4. Why Never Induce Outages on Production Kubernetes?

Stopping a shared receiver disrupts every writer across teams, creating replay floods, quota exhaustion, and unrecoverable data loss alongside network-policy side effects. This isolated loopback Compose sandbox proves the mechanics with zero blast radius.

## 5. Complete Configuration Files for All Three Container Options

One `compose.yml` defines the shared `receiver` plus **two profiles** selecting either server `sender` **or** `agent`, each backed by its own WAL/TSDB volume so neither mode opens the other's storage.

### 5.1. `compose.yml` — Receiver, Server Sender, Agent Sender

```yaml
services:
  receiver:
    image: prom/prometheus:v3.10.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=:9090
      - --web.enable-remote-write-receiver
    ports:
      - "127.0.0.1:19092:9090"
    volumes:
      - ./receiver.yml:/etc/prometheus/prometheus.yml:ro
      - receiver_data:/prometheus
    restart: "no"

  sender:
    profiles: ["server"]
    image: prom/prometheus:v3.10.0
    depends_on:
      - receiver
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=:9090
    ports:
      - "127.0.0.1:19091:9090"
    volumes:
      - ./sender.yml:/etc/prometheus/prometheus.yml:ro
      - sender_data:/prometheus
    restart: "no"

  agent:
    profiles: ["agent"]
    image: prom/prometheus:v3.10.0
    depends_on:
      - receiver
    command:
      - --agent
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.agent.path=/prometheus
      - --web.listen-address=:9095
    ports:
      - "127.0.0.1:19095:9095"
    volumes:
      - ./agent.yml:/etc/prometheus/prometheus.yml:ro
      - agent_data:/prometheus
    restart: "no"

volumes:
  receiver_data:
  sender_data:
  agent_data:
```

**Configuration details:**

- `19092` is the **host-facing query API** for the receiver; inside Compose networking, `sender` and `agent` connect to `receiver:9090`, never `127.0.0.1:19092`.
- `19091` exposes the server sender's query API; internal self-scraping still calls `127.0.0.1:9090`.
- `19095` exposes Targets and `/metrics` for the Agent (which serves no PromQL API).
- `--web.enable-remote-write-receiver` runs **only on `receiver`**, never `sender`.
- `restart: "no"` prevents Docker from auto-restarting `receiver` during your controlled outage test.
- Named volumes retain WAL/TSDB across `stop`/`start`; use `down -v` **strictly on confirmed sandbox cleanup** (Section 16).
- **Never point a server TSDB volume to Agent WAL or vice versa** simply by switching flags.
- `depends_on` orders startup without awaiting write readiness; retry handles initial startup races, and baseline checks verify steady streaming before fault injection.

### 5.2. `receiver.yml` — Receiver Without Local Scrapes

```yaml
global:
  scrape_interval: 30s

scrape_configs: []
```

The receiver **never scrapes the sender directly**, preventing duplicate series and ensuring every `lab="rw009"` series arrived via `remote_write`. While Prometheus's built-in receiver works cleanly for demos, production deployments requiring large-scale ingest, HA, and multi-tenancy typically use dedicated remote storage systems.

### 5.3. `sender.yml` — Local Server + `remote_write`

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  evaluation_interval: 30s
  external_labels:
    lab: rw009
    source_mode: server

scrape_configs:
  - job_name: sender-self
    metrics_path: /metrics
    static_configs:
      - targets:
          - 127.0.0.1:9090
        labels:
          component: lab-sender

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 5s
    queue_config:
      min_shards: 1
      max_shards: 2
      capacity: 2000
      max_samples_per_send: 200
      batch_send_deadline: 2s
      min_backoff: 1s
      max_backoff: 5s
```

**Design rationale:**

- 10s scrape cadence yields 4–6 samples inside a ~45s outage for clear inspection.
- 5s scrape timeout safely sits below the 10s interval.
- `external_labels` attach `lab` and `source_mode` on remote writes (**not** automatically injected into local sender queries — account for this when matching series).
- Short `remote_timeout` and bounded backoff make retry mechanics visible inside a sub-minute lab; never copy blindly as production tuning.
- `capacity: 2000` sizes **in-memory slots per shard**, while WAL backs durable recovery.
- `protobuf_message: prometheus.WriteRequest` selects Remote Write 1.x matching the receiver's default rather than unverified v2 settings.

### 5.4. `agent.yml` — Agent Scrape and `remote_write`

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  external_labels:
    lab: rw009
    source_mode: agent

scrape_configs:
  - job_name: agent-self
    metrics_path: /metrics
    static_configs:
      - targets:
          - 127.0.0.1:9095
        labels:
          component: lab-agent

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 5s
    queue_config:
      min_shards: 1
      max_shards: 2
      capacity: 2000
      max_samples_per_send: 200
      batch_send_deadline: 2s
      min_backoff: 1s
      max_backoff: 5s
```

Key differences:

- `job_name: agent-self`, `source_mode: agent`, and port `9095` separate Agent metrics cleanly from Track A.
- Agent carries **no `rule_files`, recording/alerting rules, or local PromQL engine**.
- Mounting `agent_data` to `/prometheus` inside the Agent container keeps storage completely separate from `sender_data`.
- Verify Agent data continuity **on the receiver**.

### 5.5. Why Omit `write_relabel_configs` in the Base Lab?

Filtering outbound series:

```yaml
write_relabel_configs:
  - source_labels: [__name__]
    regex: 'up|prometheus_build_info'
    action: keep
```

drops all non-matching series (including diagnostic metrics), risking confusion between intentional drops and lost samples. Note also `write_relabel_configs` evaluates **after `external_labels`**.

### 5.6. Source Labels and Preventing Series Collisions

Suppose two Agent replicas both emit:

```text
up{job="agent-self",instance="127.0.0.1:9095",lab="rw009",source_mode="agent"}
```

Two distinct senders writing identical labelsets to one receiver create duplicate/out-of-order conflicts unless distinct `cluster`/`replica` external labels identify each process. This lab runs **one** active sender per pass to stay collision-free.

## 6. Preflight: Validating Compose/Config and Sandbox Isolation

### 6.1. Verifying Image Versions and Rendered Config

Inside `prom-rw009/`:

```bash
docker compose version
docker compose -p prom-rw009 config
docker image inspect prom/prometheus:v3.10.0
```

Pin matching Prometheus versions for both sender and receiver; never paste Prometheus 2.x flags blindly into 3.x configs.

### 6.2. Static Config Validation with `promtool`

Validate each profile via ephemeral containers without launching daemons:

```bash
docker compose -p prom-rw009 --profile server run --rm --no-deps \
  --entrypoint /bin/promtool sender \
  check config /etc/prometheus/prometheus.yml
```

```bash
docker compose -p prom-rw009 run --rm --no-deps \
  --entrypoint /bin/promtool receiver \
  check config /etc/prometheus/prometheus.yml
```

```bash
docker compose -p prom-rw009 --profile agent run --rm --no-deps \
  --entrypoint /bin/promtool agent \
  check config /etc/prometheus/prometheus.yml
```

**Gate:** exit code 0 for every config. Resolve any `queue_config`, URL, timeout, or YAML errors before starting.

### 6.3. Verifying Network and Port Namespace

Confirm before starting:

```text
Project:       prom-rw009
Host port A:   127.0.0.1:19091 → sender :9090
Host port B:   127.0.0.1:19092 → receiver :9090
Host port C:   127.0.0.1:19095 → agent :9095
Container DNS: receiver:9090
Storage:       receiver_data, sender_data, agent_data (project-isolated)
Credentials:   NONE
External API:  NONE
```

Abort and choose a fresh project name if `docker compose -p prom-rw009 ps -a` shows containers belonging to another workload.

### 6.4. Recording Consistent UTC Timestamps

Log every milestone in **UTC RFC3339**:

Bash:

```bash
date -u +'%Y-%m-%dT%H:%M:%SZ'
```

PowerShell:

```powershell
(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
```

Log **T0** (baseline), **T1** (receiver stopped), **T2** (receiver restarted & ready), and **T3** (backfill drained). Verify host clock/NTP accuracy beforehand.

## 7. Track A — Starting Server Sender and Capturing Baseline

### 7.1. Starting the Server Profile

```bash
docker compose -p prom-rw009 --profile server up -d
docker compose -p prom-rw009 --profile server ps
```

Confirm strictly `receiver` and `sender` are running (`agent` stays stopped).

### 7.2. Checking Readiness Endpoints

Host checks:

```bash
curl -fsS http://127.0.0.1:19091/-/ready
curl -fsS http://127.0.0.1:19092/-/ready
```

PowerShell:

```powershell
curl.exe -fsS http://127.0.0.1:19091/-/ready
curl.exe -fsS http://127.0.0.1:19092/-/ready
```

Readiness does **not prove** `remote_write` works yet — verify actual streaming next.

### 7.3. Checking Local Sender Self-Scrape

```bash
curl -fsSG 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}' \
  | jq '.data.result[] | {metric, value}'
```

Expected:

```json
{
  "metric": {
    "__name__": "up",
    "component": "lab-sender",
    "instance": "127.0.0.1:9090",
    "job": "sender-self"
  },
  "value": [1760000000.0, "1"]
}
```

**Timestamps are illustrative.** Local scraping must show `up=1` before testing outages.

### 7.4. Confirming Samples Arrived at Receiver

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",lab="rw009",source_mode="server"}' \
  | jq '.data.result[] | {metric, value}'
```

Notice `lab="rw009"` and `source_mode="server"` added by `external_labels`. If local `up=1` exists while receiver returns empty, check:

1. Receiver Ready and `--web.enable-remote-write-receiver` active?
2. `remote_write.url` uses `http://receiver:9090/api/v1/write` inside Docker network?
3. Message type `prometheus.WriteRequest` accepted?
4. Any HTTP 4xx, auth, or drop errors?
5. Waited long enough for one scrape + batch send?
6. Did `write_relabel_configs` or `external_labels` rewrite series unexpectedly?

Never trigger the outage until baseline streaming to `receiver` is confirmed.

### 7.5. Checking Queue Self-Metrics on Sender

Run individually:

```promql
prometheus_remote_storage_samples_pending
```

```promql
prometheus_remote_storage_samples_retried_total
```

```promql
prometheus_remote_storage_samples_failed_total
```

```promql
prometheus_remote_storage_samples_dropped_total
```

```promql
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Inspect actual label names first on `/metrics`:

```bash
curl -fsS 'http://127.0.0.1:19091/metrics' \
  | grep '^prometheus_remote_storage_'
```

On PowerShell, use `curl.exe ... | Select-String 'prometheus_remote_storage_'`.

### 7.6. Queue Metrics Reference

| Metric | Type | Usage |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge | Samples waiting in shard memory queues |
| `prometheus_remote_storage_samples_retried_total` | Counter | Samples encountering retryable errors; expected to rise during outage |
| `prometheus_remote_storage_samples_failed_total` | Counter | Unrecoverable failed samples; should **not** climb in brief transport outage |
| `prometheus_remote_storage_samples_dropped_total` | Counter + reason labels | Samples dropped due to policy/age/missing ref; inspect reason |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Timestamp of newest sample sent cleanly |
| `prometheus_remote_storage_samples_total` | Counter | Successfully transmitted samples |
| `prometheus_remote_storage_shards` | Gauge | Active shard workers |

**Key trap:** `samples_pending` reflects in-memory queues only, **excluding stalled WAL backlog** once shards hit `capacity`. Flat `pending` can mean full queues rather than zero backlog.

### 7.7. Measuring Backlog Lag in Seconds

Once the timestamp gauge exceeds 0:

```promql
(
  time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
)
and
(
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
)
```

Baseline reads ~2–10s (depending on batch/scrape timing), climbs when the receiver stops, and drains back toward baseline post-recovery. Filtering `> 0` avoids reading uninitialized Unix epoch timestamps as huge lags. With multiple destinations, filter by `remote_name`/`url`.

### 7.8. Baseline Snapshot Record

```text
T0 UTC:
Sender health / up:
Receiver health / baseline series:
Scrape interval / timeout:
Remote queue samples_pending:
Remote queue highest_sent_timestamp:
Retry counter:
Failed counter:
Dropped counter + reason:
Sender process/WAL storage status:
Receiver query newest sample timestamp:
```

Proceed only once sender scraping, receiver ingestion, nonzero `highest_sent_timestamp`, and clean logs are confirmed.

## 8. Controlled Outage: Stop Receiver Only, Keep Sender Running

### 8.1. Confirm Target Project and Log T1

```bash
docker compose -p prom-rw009 --profile server ps
```

Verify you are stopping only `prom-rw009`'s lab `receiver` and log **T1 UTC**.

### 8.2. Stop Receiver Cleanly

```bash
docker compose -p prom-rw009 stop receiver
```

This stops `receiver` while leaving `sender`, receiver TSDB volume, and sender WAL untouched, breaking HTTP POSTs to `receiver:9090`. Record **T1** once the container reaches `Exited`/stopped state.

### 8.3. Time-Box the Outage Strictly

Bash:

```bash
sleep 45
```

PowerShell:

```powershell
Start-Sleep -Seconds 45
```

Keep the start command ready so you never walk away leaving an unmonitored outage running.

### 8.4. Observe Sender During Outage

Confirm sender readiness and local self-scrape:

```bash
curl -fsS http://127.0.0.1:19091/-/ready
curl -fsSG 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}' \
  | jq '.data.result[] | .value'
```

`up=1` continues updating locally. Meanwhile, retries climb, `highest_sent_timestamp_seconds` stalls (raising time lag), and `pending` grows up to queue capacity.

### 8.5. Check Sender Error Logs as Supporting Evidence

```bash
docker compose -p prom-rw009 --profile server logs \
  --tail=60 sender
```

Expect messages akin to:

```text
connection refused / dial tcp receiver:9090
send samples failed; retrying
remote storage queue backing off
```

Exact wording varies by version; logs alone never prove zero sample loss — verify WAL continuity and receiver timestamps next.

### 8.6. Why Receiver Queries Stay Unreachable During Outage

Querying `127.0.0.1:19092` fails while stopped; this indicates an unavailable query endpoint, **not** lost samples. Server senders still serve local PromQL; Agents expose only `/metrics` and `/api/v1/targets` until the receiver returns.

### 8.7. Emergency Abort Conditions

Restore `receiver` immediately if:

- Sender loses Ready or drops `up=0` unexpectedly.
- Host disk nears capacity or Docker hits CPU/RAM pressure.
- Any non-lab workload shows impact.
- Outage nears the 60s limit.
- Non-retryable failures/drops spike unusually.
- Any doubt arises over container ownership.

## 9. Restoring Receiver and Verifying Timestamp Backfill

### 9.1. Log T2 and Restart Receiver

After ~45 seconds:

```bash
docker compose -p prom-rw009 start receiver
docker compose -p prom-rw009 --profile server ps
curl -fsS http://127.0.0.1:19092/-/ready
```

Log **T2 UTC** once `/-/ready` returns 200. Never restart or recreate `sender` or its volume here.

### 9.2. Watching Queue Recovery on Sender

Re-evaluate:

```promql
prometheus_remote_storage_samples_pending
prometheus_remote_storage_samples_total
prometheus_remote_storage_samples_retried_total
prometheus_remote_storage_samples_failed_total
prometheus_remote_storage_samples_dropped_total
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Expected trends:

- `samples_total` resumes climbing.
- `highest_sent_timestamp_seconds` advances toward live time and lag drains back toward baseline.
- `pending` drains (possibly non-linearly across shards).
- `retried_total` stays permanently elevated above baseline (Counters do not reset to 0 automatically).
- `failed_total` and `dropped_total` stay flat; any rise warrants investigation before claiming `PASS`.

If receiver is Ready while lag stays stuck, inspect HTTP 4xx/429 responses, receiver limits, DNS, `sample_age_limit`, WAL retention, and host CPU/disk — never multiply `max_shards` blindly against an overloaded receiver.

### 9.3. Separating Fresh Samples from Backfilled Outage Samples

Querying:

```promql
up{job="sender-self",lab="rw009",source_mode="server"}
```

after recovery returns `1` via current lookback — proving **nothing about missing timestamps during T1–T2**. To prove historical continuity across a 45s outage under 10s scraping, verify every intermediate timestamp inside `[T1, T2)` actually arrived in receiver storage.

### 9.4. Querying Raw Sample Timestamps via Range Vectors

The decisive check on receiver port `19092`:

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",lab="rw009",source_mode="server"}[15m]' \
  | jq '.data.result[] | {metric, samples: .values}'
```

Evaluating `metric[15m]` via **instant query** returns the exact stored **raw timestamps and values** (`matrix` vector), avoiding `query_range` lookback interpolation that repeats old values across missing steps.

Print UTC ISO timestamps with `jq`:

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",lab="rw009",source_mode="server"}[15m]' \
  | jq -r '.data.result[].values[] |
      [(.[0] | todateiso8601), .[1]] | @tsv'
```

Ensure `[15m]` (or an explicit `time=...` query timestamp) covers `T1–T2`.

### 9.5. Reconciling Exact Timestamps Over `[T1, T2)`

Filter raw receiver timestamps inside `T1 <= sample_timestamp < T2` and compare directly against sender's local TSDB:

```bash
curl -fsSG 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}[15m]' \
  | jq '.data.result[] | {metric, samples: .values}'
```

Ignore `lab` and `source_mode` (present only remotely) and match on `job`, `instance`, `component`, and exact sample timestamps. If sender stored outage timestamps that remain missing on receiver after draining, data continuity **failed** — inspect WAL/queue logs, write relabeling, and receiver errors rather than calling `up=1` a pass.

### 9.6. Scrape Phase Offset and Precision

10s scrapes follow scheduler offsets (e.g., `12:00:03.5`, `12:00:13.5`, ...), not rounded `:00` boundaries. Compare receiver timestamps against **actual timestamps scraped by the sender**, never idealized clock ticks.

### 9.7. Logging T3 When Catch-Up Completes

Log **T3** strictly once:

- Queue highest-sent lag returns near baseline.
- Retries stop rising continuously.
- Receiver holds all sender timestamps across `T1–T2` plus fresh samples after `T2`.
- Sender local history remained gap-free.
- Zero unexpected non-retryable failures/drops occurred.

`T3 − T2` measures actual **recovery/backfill duration**.

### 9.8. Documenting Incomplete Replay Honestly

Example failure record:

```text
T1–T2 outage: 45s
Sender samples during outage: 5
Receiver samples with same timestamps after recovery: 3
Observed unmatched timestamps: 2
RESULT: FAIL — data continuity not demonstrated
```

Never fudge gaps or claim Prometheus guarantees infinite zero-loss buffering regardless of config.

## 10. Three-Phase Verification Report

### 10.1. Evidence Matrix

| Evidence | Baseline `T0` | Outage `T1–T2` | Recovery `T3` |
| --- | --- | --- | --- |
| Sender Ready | PASS/FAIL | PASS/FAIL | PASS/FAIL |
| Sender self-scrape `up` | 1 | 1 | 1 |
| Receiver Ready | PASS | **FAIL (expected)** | PASS |
| Receiver newest timestamp | Fresh | Unreachable | Caught up |
| Pending queue | Record value | Track trend | Drained |
| Highest sent timestamp | Advancing | Stalled | Advancing |
| Retry counter | Baseline | Delta usually > 0 | Flat |
| Non-retryable failures | Baseline | Flat expected | Flat |
| Dropped samples | Baseline | Flat expected | Flat |
| Raw samples `T1–T2` | N/A | Present on sender | Matched on receiver? |
| Availability / health | Healthy | Receiver unreachable | Recovered |

Exact values vary by release and cadence; **pass hinges on consistent trends plus verified raw sample timestamps**.

### 10.2. Three-Layer Conclusion Criteria

Pass requires proving all three:

1. **Scrape continuity:** sender kept scraping cleanly throughout outage (`up=1` local raw samples).
2. **Transmission recovery:** queue drained lag post-restart with zero unexpected permanent drops.
3. **Historical continuity:** receiver stored **raw outage timestamps inside `T1–T2`**, verified timestamp-for-timestamp rather than by a single post-recovery sample.

### 10.3. Explicit Experiment Limitations

- **No HA tested:** single receiver only.
- **No multi-tenancy:** unauthenticated single-tenant lab.
- **No real WAN chaos:** container stop models refused TCP rather than latency spikes/packet loss.
- **No sender crash/power loss:** sender WAL never underwent crash recovery.
- **No WAL retention exhaustion:** outage stayed short intentionally.
- **No distributed backend consensus:** standalone Prometheus receiver.
- **No injected 429/400/5xx payloads:** analyzed conceptually only.

### 10.4. Valid Completion Record Template

```text
STATUS: PASS / FAIL / INCONCLUSIVE
MODE: SERVER_REMOTE_WRITE
SOURCE_SCRAPE: sender-self / 10s
REMOTE: receiver:9090/api/v1/write
T0 UTC:
T1 UTC:
T2 UTC:
T3 UTC:
OUTAGE_DURATION_SECONDS:
SENDER_SAMPLES_T1_T2:
RECEIVER_MATCHED_SAMPLES_T1_T2:
UNMATCHED_SAMPLE_TIMESTAMPS:
REMOTE_FAILED_SAMPLES_DELTA:
REMOTE_DROPPED_SAMPLES_DELTA:
REMOTE_RETRIED_SAMPLES_DELTA:
RECOVERY_LAG_SECONDS:
EVIDENCE_QUERIES_AND_LOGS:
LIMITATIONS:
```

Populate strictly with real observed data or `NOT TESTED`.

## 11. Track B — Repeating the Outage Test with Prometheus Agent

Agent mode **replaces the server sender** when edges only need to scrape and forward without running local PromQL or rules, shifting querying and alerting to central backends.

### 11.1. Switching Modes Safely Without Sharing Volumes

After finishing Track A and saving evidence, bring down the `server` profile **without** `-v`:

```bash
docker compose -p prom-rw009 --profile server down
docker compose -p prom-rw009 --profile server ps -a
```

Then launch the `agent` profile:

```bash
docker compose -p prom-rw009 --profile agent up -d
docker compose -p prom-rw009 --profile agent ps
```

Receiver keeps Track A data while Agent emits `source_mode="agent"` and `job="agent-self"`, keeping queries strictly scoped.

### 11.2. Checking Agent Readiness and Targets

```bash
curl -fsS http://127.0.0.1:19095/-/ready
curl -fsSG 'http://127.0.0.1:19095/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] |
      {scrapePool, scrapeUrl, health, lastError, lastScrape}'
```

Never query `http://127.0.0.1:19095/api/v1/query?query=up` — **Agent mode omits local query APIs by design**. Check Targets API for scraping, `/metrics` for queues, and `receiver` for ingested samples.

### 11.3. Confirming Agent Series Reach Receiver

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="agent-self",lab="rw009",source_mode="agent"}' \
  | jq '.data.result[] | {metric, value}'
```

Confirm value `1` arrives cleanly before inducing the outage.

### 11.4. Monitoring Queues on Agent `/metrics`

```bash
curl -fsS http://127.0.0.1:19095/metrics \
  | grep '^prometheus_remote_storage_'
```

Inspect `samples_pending`, `samples_total`, `samples_retried_total`, `samples_failed_total`, `samples_dropped_total`, and `queue_highest_sent_timestamp_seconds`, alongside version-specific WAL metrics. Always distinguish `Agent WAL` from a queryable TSDB.

### 11.5. Repeating the 45-Second Outage

```bash
docker compose -p prom-rw009 stop receiver
sleep 45
docker compose -p prom-rw009 start receiver
curl -fsS http://127.0.0.1:19092/-/ready
```

Verify Agent `/api/v1/targets` stays healthy (`up`) during outage while queue retries/lag rise, then inspect receiver replay post-recovery.

### 11.6. Auditing Agent Raw Samples on Receiver

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="agent-self",lab="rw009",source_mode="agent"}[15m]' \
  | jq '.data.result[] | {metric, samples: .values}'
```

Cross-check receiver timestamps against **expected scrape ticks and Agent Targets/logs**. Without a local TSDB query mirror, strict 1:1 local vs remote timestamp proofs require an independent local control exporter/recorder in your sandbox.

### 11.7. Agent WAL Retention as an Operational Boundary

Inspect exact CLI flags for your Prometheus version:

```bash
docker compose -p prom-rw009 --profile agent run --rm --no-deps \
  --entrypoint /bin/prometheus agent --help
```

Check `--storage.agent.retention.min-time` (default 5m) and `--storage.agent.retention.max-time` (default 4h in recent builds, vs older 2h prose). Disk pressure, truncation, or `sample_age_limit` overrides any generic assumption.

### 11.8. When to Choose Agent vs Server Mode

| Requirement | Server `remote_write` | Agent |
| --- | --- | --- |
| Edge PromQL querying | Yes | No |
| Edge alerting during WAN disconnect | Possible via local rules | Requires separate external monitoring |
| Pure scrape & forward to central backend | Supported (heavier) | Ideal fit |
| Pre-forwarding cardinality reduction via recording rules | Yes | No rule engine |
| Disconnected WAL buffer | Yes (TSDB WAL lifecycle) | Yes (Agent WAL lifecycle) |
| Direct raw sample debugging on sender | Query local TSDB | Inspect receiver / Targets / logs |

Agent is not automatically cheap under massive cardinality or shard counts — measure CPU, RAM, disk, and network.

## 12. Classifying Remote Write Failures: Retryable vs Permanent

### 12.1. Real-World Failure Matrix

| Symptom | Root Category | Action |
| --- | --- | --- |
| DNS `no such host` | Unresolved receiver host | Fix Docker/cluster DNS or hostname |
| TCP `connection refused` | Receiver down or wrong port | Check receiver Ready & `url` port |
| TCP timeout | Firewall / NetworkPolicy / unreachable | Test network path from sender |
| HTTP 500/502/503 | Receiver/proxy server failure | Allow backoff/retry; inspect receiver |
| HTTP 429 | Receiver rate limiting | Check `retry_on_http_429` & `Retry-After` |
| HTTP 400 | Bad labels, timestamps, schema, tenant | **Do not** expect retries to fix; fix payload/config |
| HTTP 401 | Missing/bad auth credentials | Fix token/secret mount |
| HTTP 403 | Forbidden ACL/tenant | Fix RBAC / identity / permissions |
| HTTP 404 | Wrong path | Use Remote Write path, not `/metrics` |
| HTTP 415 | Protobuf/Content-Type mismatch | Align v1 vs v2 message & receiver support |
| HTTP 2xx yet zero series | Write relabeling, wrong selector, or v2 drift | Inspect labels, headers, receiver config |
| Samples too old | Exceeded WAL / `sample_age_limit` | Re-size recovery & retention policies |
| Duplicate / out-of-order | Multiple writers sharing labelsets | Fix unique `cluster`/`replica` labels |
| Sender disk full | WAL cannot append safely | Free disk headroom, shed load, recover receiver |
| Lingering lag post-recovery | Slow receiver ingest or narrow queue | Measure receiver ingest vs shards/WAL |

Never reflexively raise `max_shards` on `401`/`403`/`400` errors — extra shards just spam doomed requests.

### 12.2. Retry Semantics Under Remote Write

- **HTTP 5xx:** retryable with exponential backoff.
- **HTTP 429:** optional retry — note `queue_config.retry_on_http_429` defaults to **`false`** in documented releases; never assume automatic retry.
- **HTTP 400/401/403/404:** generally non-retryable without fixing config, credentials, or data.
- **HTTP 415:** content negotiation / v1–v2 protocol mismatch requiring config fixes.
- **Timeouts / TCP resets:** retryable, making receiver idempotency/duplicate handling critical.

Stopping the lab `receiver` tests **transport outage retries**, not HTTP 429 rate-limit backoff or HTTP 400 validation drops.

### 12.3. Why HTTP 400 Signals Data/Contract Mismatches

Receivers return 400 when encountering invalid label characters, out-of-order/too-old timestamps, duplicate differing values at identical timestamps, unsupported histogram/v2 payloads, or schema violations. Increasing queue memory merely delays data drops — inspect redacted response/receiver logs and fix the source.

### 12.4. Why Blindly Retrying HTTP 429 Can Worsen Outages

Overloaded receivers emit 429 to shed load. Unbounded parallel retries across hundreds of senders trigger retry storms that keep receivers pinned. Measure quotas, `Retry-After`, WAL age, and source sample volume before touching `retry_on_http_429`.

### 12.5. Auth, TLS, and Proxies in Production

While the lab uses plain HTTP on an isolated loopback network, production endpoints require TLS and credentials:

```yaml
remote_write:
  - name: central-secure
    url: https://metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-token
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.crt
    remote_timeout: 30s
```

Keep real tokens out of Markdown, Git, shell histories, and tickets. Validate certificates strictly rather than flipping `insecure_skip_verify: true`. Check proxy TLS termination, body-size limits, idle timeouts, and provider-specific write paths.

### 12.6. Remote Write v1 vs v2

Two protobuf messages appear in configs:

```yaml
protobuf_message: prometheus.WriteRequest
```

and:

```yaml
protobuf_message: io.prometheus.write.v2.Request
```

Remote Write 2.0 adds metadata, created timestamps, native histogram support, and write-count headers (remaining experimental into 2026). **Never switch to v2 without verifying receiver negotiation and response behavior** — keep this lab consistently on v1.

### 12.7. Two Ways “2xx Succeeds” Yet Receiver Queries Stay Empty

**Cause 1 — `write_relabel_configs` drops everything:**

```yaml
write_relabel_configs:
  - source_labels: [job]
    regex: '^other-job$'
    action: keep
```

Target `job="sender-self"` drops cleanly before sending.

**Cause 2 — Query selector mismatches `external_labels`:** querying `source_mode="agent"` while Track A wrote `source_mode="server"` returns empty despite complete data in TSDB.

### 12.8. When Receiver Recovers Yet Sender Lag Stays High

If receiver ingest throttles below `scrape + catchup` rate, evaluate incoming ingest rate, successful send rate, errors/retries, queue lag age, receiver latency, and host CPU/disk/network together before tuning shards.

## 13. Sizing Backlogs, Memory, Disk, and Recovery Time

### 13.1. Estimating Unsent Samples

Let `R` = average sender append rate (samples/s) and `D` = outage duration (s):

```text
B ≈ R × D
```

At `600 samples/s` over `45s`:

```text
B ≈ 600 × 45 = 27,000 samples
```

This rough estimate excludes exemplars, metadata, retries, drops, and rate fluctuations.

### 13.2. Why `2 × 2,000` Queue Memory Cannot Hold Every Sample

With:

```yaml
queue_config:
  max_shards: 2
  capacity: 2000
  max_samples_per_send: 200
```

maximum in-memory slots total roughly `2 × (2000 + 200) = 4,400` sample slots — far below 27,000 samples. The remaining 22,600 samples stay durable inside the **WAL**, explaining why `samples_pending` flattens near capacity while timestamp lag keeps rising. Never equate `slots × 16 bytes` directly with actual process RAM usage.

### 13.3. Replay Throughput Must Exceed Ingest Rate

During backfill (`R_in` = new samples/s, `R_out` = successful send rate/s, `B` = backlog at recovery), when `R_out > R_in`:

```text
Ideal catch-up time ≈ B / (R_out - R_in)
```

For `B = 72,000`, `R_in = 1,200/s`, `R_out = 3,000/s`:

```text
Net drain = 1,800 samples/s
Estimated catch-up = 72,000 / 1,800 = 40s
```

If `R_out <= R_in`, queues **never drain** regardless of queue RAM — raise receiver capacity or shed source volume.

### 13.4. Formula Limitations

Dynamic shard scaling, TLS/DNS overhead, batch compression, backoff timers, receiver rate limits, WAL reader overhead, and disk I/O vary continuously; always measure real **T2 → T3** empirically.

### 13.5. Measuring WAL and Disk Growth Directly

Avoid relying on fixed `bytes_per_sample` constants. Measure lab volume usage pre-outage, during outage, and post-recovery alongside `R × D`. **Never inspect/modify active binary WAL files manually or wipe running WAL folders**; under disk pressure, restore receivers and shed load safely.

### 13.6. Multiple Remote Destinations

Each named `remote_write` target maintains independent queues, shards, and auth; monitor metrics per `remote_name`/`url` rather than summing `samples_pending` across destinations.

## 14. Monitoring Pipeline Reliability with PromQL and Alerts

### 14.1. Three Layers to Observe

1. **Source scraping:** `up{job="sender-self"}` on server sender or Agent Targets.
2. **Forwarding health:** highest-sent timestamp lag, pending, retries, permanent errors/drops.
3. **Destination storage:** raw outage timestamps `T1–T2` plus fresh post-`T2` samples on receiver.

Never rely solely on alerts evaluated inside the receiver itself, which go blind whenever the receiver goes down.

### 14.2. Lag and Counter Queries

On the server sender:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
increase(prometheus_remote_storage_samples_retried_total[5m])
increase(prometheus_remote_storage_samples_failed_total[5m])
increase(prometheus_remote_storage_samples_dropped_total[5m])
```

Verify exact label keys on `/metrics` when scoping multi-destination setups.

### 14.3. Suggested Server-Mode Alert Rule

**Standalone Prometheus server rule fragment — do not add to `agent.yml`:**

```yaml
groups:
  - name: remote-write-health
    interval: 30s
    rules:
      - alert: PrometheusRemoteWriteLagging
        expr: |
          (
            time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 120
          and
          (
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
          )
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write queue lagging for {{ $labels.instance }}'
          description: 'Inspect sender WAL, retries, remote receiver and raw sample timestamps.'
```

`120s` / `2m` are **illustrative** (a 45s outage stays silent here). Pair with dead-man/heartbeat and independent sender-health alerts, running external alerts for Agent setups that lack rule engines.

### 14.4. Why Evaluating Pipeline Alerts Inside the Target Backend Fails

When the receiver drops, Agent queue metrics cannot reach it to fire alerts there. Production observability adds an independent monitoring plane scraping senders/Agents directly, external synthetic receiver probes, out-of-band host disk alerts, or a secondary backup receiver. **Never expect a broken remote-write pipe to deliver its own outage alert.**

### 14.5. Never Coerce No Data to Zero

`prometheus_remote_storage_samples_pending or vector(0)` injects unlabeled zeros when the sender dies or self-scraping stops, faking `pending=0`. Keep missing telemetry distinct from empty queues.

### 14.6. Transport 2xx Does Not Guarantee Data Fidelity

`remote_write` can succeed HTTP 2xx while `write_relabel_configs` drops business metrics, selectors mismatch `external_labels`, or protocol versions drop histograms. Always verify raw names, labels, timestamps, and downstream SLOs on the receiver.

## 15. Security, Isolation, and Resource Management

### 15.1. Never Expose Remote Write Receivers Publicly

`--web.enable-remote-write-receiver` accepts arbitrary pushed time series; public access enables data poisoning, high-cardinality TSDB DoS, or PII injection. Protect outside local labs via strict network policies, TLS, authentication, and per-tenant limits.

### 15.2. Keep Secrets Out of Markdown, Git, and Tickets

Mount bearer tokens via protected container files (`credentials_file`), never embedding real tokens in YAML, Git, URLs, logs, or disabling TLS (`insecure_skip_verify: true`) during troubleshooting.

### 15.3. Protect Remote Storage from High-Cardinality Leaks

Never stream `user_id`, `request_id`, `order_id`, `email`, raw URLs with tokens, or `session_id` outbound — remote retention amplifies both storage cost and privacy exposure.

### 15.4. Disk Headroom as a Safety Control

Full disks halt WAL appends cleanly and drop samples; never wipe active WAL volumes or increase retention without free disk headroom.

### 15.5. Queue Tuning Tradeoffs

| Parameter Raised | Potential Benefit | Operational Risk |
| --- | --- | --- |
| `capacity` | Smooths brief latency spikes | Raises per-shard RAM |
| `max_shards` | Higher parallel send throughput | Multiplies CPU/RAM and hammers weak receivers |
| `max_samples_per_send` | Lower per-request overhead | Larger payloads risk timeouts |
| `batch_send_deadline` | Tunes batching cadence | Extra small HTTP calls or added lag |
| `max_backoff` | Prevents retry storms | Slows post-recovery catch-up |
| Shorter `scrape_interval` | Finer sample granularity | Increases exporter/WAL/network load |
| Write relabel filters | Cuts outbound ingest cost | Risk of dropping needed SLO metrics |

### 15.6. Actions Requiring Explicit Approval

Never perform without separate authorization:

- Streaming lab/internal metrics to external backends.
- Enabling write receivers on shared Prometheus servers.
- Changing production auth, TLS, or tenancy policies.
- Inducing network partitions in production Kubernetes.
- Cranking retries/shards into overloaded receivers.
- Deleting WAL/TSDB/PVCs or backfilling real business data.
- Extending outages to WAL retention limits.

## 16. Clean Teardown and Safe Rollback with Volumes

### 16.1. Restore Receiver Before Tearing Down

If `receiver` is still stopped, start it and verify catch-up before cleanup:

```bash
docker compose -p prom-rw009 start receiver
```

Save only redacted outputs and UTC timelines.

### 16.2. Stop Lab Containers While Retaining Volumes

Track A:

```bash
docker compose -p prom-rw009 --profile server down
```

Track B:

```bash
docker compose -p prom-rw009 --profile agent down
```

Omitting `-v` preserves named volumes for follow-up inspection (note restarting an uncleaned WAL resumes pending sends).

### 16.3. Full Sandbox Reset (Only After Confirming Project Ownership)

**Destructive cleanup commands for this lab only:**

```bash
docker compose -p prom-rw009 --profile server down -v
```

or for Agent:

```bash
docker compose -p prom-rw009 --profile agent down -v
```

Only add `-v` after confirming `prom-rw009` owns zero non-lab data and all needed evidence is saved. Never run `docker volume prune` or `docker system prune` carelessly.

### 16.4. Never “Roll Back” Failed Replay by Deleting the WAL

Wiping sender WAL erases buffered samples and forensic evidence. Safely roll back by restoring receivers/configs, preserving volumes, reading logs and dropped/failed deltas, and cleaning up strictly after root-cause resolution.

### 16.5. Out-of-Scope Incident Escalation

| Issue | Priority Response |
| --- | --- |
| Lab containers spike CPU/RAM | Restore receiver, reduce load, stop sandbox sender after evidence |
| Host disk nearly full | Restore receiver, capture concise logs, alert host owner (do not delete active WAL) |
| Port `19092` collision | Halt setup; pick verified free loopback port |
| Project name collides | Never `stop`/`down`; choose a fresh project name |
| Production URL/token leaked | Halt lab immediately; escalate per secret/security incident policy |
| Receiver misses outage samples | Log `FAIL`/`INCONCLUSIVE`, preserve logs/metrics, debug queue/relabel/range |

## 17. Investigation Runbook for Unexpected Lab Behavior

### 17.1. Decision Tree

```mermaid
flowchart TD
    A["Lab result unexpected"] --> B{"Sender/Agent self-scrape UP?"}
    B -->|No| C["Fix local exporter port, path,<br/>container health & scrape config"]
    B -->|Yes| D{"Receiver Ready?"}
    D -->|No| E["Start receiver, inspect logs,<br/>container network & disk"]
    D -->|Yes| F{"Remote samples on receiver?"}
    F -->|No| G["Check remote URL/protobuf/auth/HTTP,<br/>write relabel & external labels"]
    F -->|Yes| H{"Raw timestamps T1-T2 complete?"}
    H -->|No| I["Check sender WAL/drops/age,<br/>receiver rejects & query window"]
    H -->|Yes| J{"Lag & retries recovered?"}
    J -->|No| K["Check receiver throughput/shards/backoff,<br/>disk/CPU & WAL reader lag"]
    J -->|Yes| L["PASS within lab scope<br/>log evidence & cleanup"]
```

### 17.2. When Sender Reads `up=0` After Stopping Receiver

Sender self-scrapes `127.0.0.1:9090` inside its own container independently of `receiver`. If `up=0`, check whether you stopped the wrong container, ran `down` instead of `stop receiver`, broke self-scrape ports (`9095` vs `9090` on Agent), or hit container OOM/disk full. Remember: unscraped samples cannot be replayed by `remote_write`.

### 17.3. When Receiver Has No Series Despite No Queue Errors

Check `source_mode` (`server` vs `agent`), same Compose network/project, internal target `receiver:9090` vs host port, overly narrow `write_relabel_configs`, conflicting `external_labels`, or protobuf v1/v2 mismatches. Never assume HTTP 2xx implies matching data without querying the receiver.

### 17.4. When `samples_pending = 0` Yet Lag Is High

Never read `pending=0` as an empty WAL — check queue existence post-reload, WAL watcher progress, blocked queue capacity, halted scraping, or uninitialized timestamp gauges via `samples_total`, `highest_sent_timestamp`, and receiver raw queries. Record absent metrics as `NOT OBSERVED` rather than `0`.

### 17.5. When Retry Counters Do Not Rise During a 45s Outage

Batches may not have flushed yet, metric names may vary slightly, or non-retryable errors halted queue retries. Check logs and `highest_sent_timestamp` alongside receiver status.

### 17.6. Gaps on Both Receiver and Local Sender

Indicates a **scrape failure**, not remote-write loss — cross-check `up{job="sender-self"}[15m]` locally on the sender first.

### 17.7. Sender Holds Outage Samples Missing from Receiver

Investigate WAL truncation/disk pressure, receiver validation rejections, `sample_age_limit` drops, write relabeling, incomplete queue draining, or query window mismatches — mark `FAIL`/`INCONCLUSIVE` honestly without erasing WAL evidence.

### 17.8. Continuous 429/5xx Errors Post-Restart

Receiver ingest is saturated; inspect CPU/disk and receiver logs rather than multiplying `max_shards` aggressively.

## 18. 15-Step Learner Lab Verification Checklist

Follow Steps 1–15 for **Track A**, then repeat Step 14 for **Agent mode** per Section 11.

### 18.1. Step 1 — Verify Sandbox

Record project name, Docker version, pinned image tag/digest, loopback ports, volume ownership, 45–60s outage cap, and operator owner.

### 18.2. Step 2 — Validate Compose Configuration

Run `docker compose -p prom-rw009 config`; confirm loopback-only port binds (`19091`/`19092`), stopped Agent profile, and zero production URLs/secrets.

### 18.3. Step 3 — Static Validation with `promtool`

Run `promtool check config` via ephemeral containers on `sender.yml`, `receiver.yml` (and `agent.yml` if running Track B).

### 18.4. Step 4 — Start Server Profile

```bash
docker compose -p prom-rw009 --profile server up -d
docker compose -p prom-rw009 --profile server ps
```

Confirm Agent is not running simultaneously.

### 18.5. Step 5 — Confirm Baseline Sender Scraping

Verify `up{job="sender-self"} = 1` on port `19091` and clean `/api/v1/targets`.

### 18.6. Step 6 — Confirm Baseline Receiver Ingestion

Verify `up{job="sender-self",lab="rw009",source_mode="server"}` on port `19092` alongside `/-/ready`.

### 18.7. Step 7 — Log Baseline Queue State

Record `samples_pending`, `samples_total`, `samples_retried_total`, `samples_failed_total`, `samples_dropped_total`, and `highest_sent_timestamp` (noting missing series rather than filling `0`).

### 18.8. Step 8 — Log T1 and Stop Only Receiver

```bash
docker compose -p prom-rw009 stop receiver
```

Record **T1 UTC** and verify `sender` stays Up.

### 18.9. Step 9 — Observe Sender During ~45s Outage

Confirm `sender` readiness, `up=1`, rising lag/retries, and logs without touching configs or WALs.

### 18.10. Step 10 — Start Receiver and Log T2

```bash
docker compose -p prom-rw009 start receiver
```

Record **T2 UTC** once `19092/-/ready` succeeds.

### 18.11. Step 11 — Watch Queue Recovery

Track `samples_total`, `highest_sent_timestamp`, `samples_pending`, and retry/failed/dropped deltas until draining completes.

### 18.12. Step 12 — Reconcile Raw Timestamps Across `T1–T2`

Compare raw matrix vectors:

```promql
up{job="sender-self",lab="rw009",source_mode="server"}[15m]
```

on receiver vs:

```promql
up{job="sender-self"}[15m]
```

on sender strictly across `T1 <= t < T2`. This is the core acceptance gate.

### 18.13. Step 13 — Log T3 and Final Verdict

Record **T3** once lag stabilizes near baseline, all outage timestamps match on receiver, and zero permanent errors occurred; mark `INCONCLUSIVE` if evidence gaps remain.

### 18.14. Step 14 — Repeat with Agent Profile (If Included)

Run `down` (no `-v`) on `server` profile, start `agent` profile, monitor port `19095` Targets/`/metrics` and receiver `source_mode="agent"` series without calling unsupported local PromQL on the Agent.

### 18.15. Step 15 — Controlled Cleanup

Restart `receiver` if stopped, save redacted evidence, run `down`, and apply `down -v` **strictly when intentionally wiping your verified isolated sandbox**.

### 18.16. Lab Completion Form

```text
PROJECT: prom-rw009
LAB: HANDS-ON-PROJECT-009
MODE: SERVER / AGENT
PROMETHEUS_VERSION:
IMAGE_DIGEST:
OWNER:
APPROVED_OUTAGE_MAX_SECONDS: 60
ACTUAL_OUTAGE_SECONDS:
T0_UTC:
T1_UTC:
T2_UTC:
T3_UTC:
SOURCE_SCRAPE_HEALTH:
RECEIVER_READY_BEFORE_AFTER:
PENDING_BASELINE_OUTAGE_RECOVERY:
RETRY_DELTA:
FAILED_DELTA:
DROPPED_DELTA_AND_REASON:
HIGHEST_SENT_TIMESTAMP_TREND:
SENDER_RAW_TIMESTAMPS_T1_T2:
RECEIVER_RAW_TIMESTAMPS_T1_T2:
MISSING_TIMESTAMP_LIST:
RECOVERY_DELAY_SECONDS:
LIMITATIONS:

COMPOSE_PREFLIGHT: PASS/FAIL/NOT TESTED
CONFIG_VALIDATION: PASS/FAIL/NOT TESTED
SCRAPE_CONTINUITY: PASS/FAIL/NOT TESTED
RETRY_OBSERVATION: PASS/FAIL/NOT TESTED
RECEIVER_RESTART: PASS/FAIL/NOT TESTED
RAW_SAMPLE_REPLAY: PASS/FAIL/NOT TESTED
NON_RETRYABLE_LOSS_CHECK: PASS/FAIL/NOT TESTED
AGENT_VARIANT: PASS/FAIL/N/A/NOT TESTED
SECURITY_AND_ISOLATION: PASS/FAIL/NOT TESTED
CLEANUP: PASS/FAIL/NOT TESTED
FINAL_RESULT: PASS/FAIL/INCONCLUSIVE
```

Never populate real forms with placeholder timestamps; authoring this documentation does not execute the lab.

## 19. Case Studies: Six Test Outcomes and How to Interpret Them

### 19.1. Case A — Receiver Stopped 45s, Server Sender Keeps Scraping

**Scenario:** `up=1` continuously on sender, `failed_total` flat, `retried_total` rises, highest-sent timestamp pauses during outage, receiver restarts at `T2`, lag drains by `T3`, and all `T1–T2` timestamps match on receiver.

**Verdict:** **PASS for short transport outages in lab scope** — does not certify multi-hour outages, full disks, or distributed backends.

### 19.2. Case B — Agent Scrapes Cleanly While Local PromQL Returns Error

**Scenario:** Agent `/-/ready` returns 200, Targets healthy, queue metrics populate, `/api/v1/query` unsupported, while receiver queries return Agent series cleanly.

**Verdict:** Expected **by Agent design**, not data loss. Monitor via receiver, Targets API, and external planes.

### 19.3. Case C — Sender Receives HTTP 401 from Bad Token

**Scenario:** `up=1`, receiver reachable, POST returns HTTP 401, `samples_failed_total` rises, receiver lacks new series.

**Verdict:** **Non-retryable auth failure** — fix credentials/RBAC rather than restarting senders or adding shards.

### 19.4. Case D — Sustained HTTP 429 Under Quota Throttle

**Scenario:** Sender ingests `2,000/s`, receiver accepts `1,000/s`, repeated 429s, backlog grows indefinitely.

**Verdict:** When `R_out < R_in`, queue memory cannot solve saturation; adjust quotas, capacity, batching, or approved sample budgets.

### 19.5. Case E — Low `samples_pending` Yet Missing Receiver Timestamps

**Scenario:** `pending` near zero, sender captured 5 samples during outage, receiver holds only 3, `dropped_total` increased.

**Verdict:** **FAIL on data continuity** — low in-memory pending masks WAL drops (`sample_age_limit`, relabel drops, backend rejections).

### 19.6. Case F — Receiver Restarted After Agent Volume Was Deleted

**Scenario:** Someone accidentally ran `docker compose down -v` mid-outage, wiping Agent WAL.

**Verdict:** **Destructive operational data loss** during cleanup, not a `remote_write` failure.

### 19.7. Comparison of All Six Cases

| Case | Source Scrape | Core Issue | Proper Verdict |
| --- | --- | --- | --- |
| A | UP | Brief transport drop + retry | **PASS** when all `T1–T2` timestamps match |
| B | UP | Agent lacks local query | Expected behavior; query receiver |
| C | UP | Non-retryable 401 auth | **FAIL** until credentials fixed & re-verified |
| D | UP | Receiver quota/429 overload | Growing backlog until capacity/load balanced |
| E | UP | Low pending yet dropped timestamps | **FAIL** on data continuity |
| F | Interrupted by `down -v` | WAL volume destroyed | Cleanup procedure data loss |

## 20. Applied Exercises with Answers

### Exercise 1 — Why `remote_write` Is Not Scraping

Sender has `remote_write` pointing to receiver. Who issues GET vs POST?

**Answer:** Sender Prometheus **GETs** `/metrics` from targets, appends samples, and **POSTs** protobuf batches to the receiver. Receivers never need to scrape edge targets directly.

### Exercise 2 — Does `up=1` on Sender Guarantee Receiver Has Data?

**Answer:** No — `up=1` confirms only local scrape success, while receiver outages, HTTP 401s, `write_relabel_configs`, or queue backlogs can block delivery.

### Exercise 3 — Why Self-Scrape Inside the Sender Container?

**Answer:** So sample generation continues undisturbed when stopping `receiver`; placing the exporter inside `receiver` would halt metric creation alongside transport, invalidating replay testing.

### Exercise 4 — Inside Sender Container, Is `127.0.0.1:19092` the Receiver?

**Answer:** No — `127.0.0.1` resolves inside the sender's container namespace, while `19092` binds to the host. Sender must target `http://receiver:9090/api/v1/write` over Compose DNS.

### Exercise 5 — Role of `--web.enable-remote-write-receiver`

**Answer:** Enables Prometheus's HTTP Remote Write ingest endpoint (`/api/v1/write`). Never expose publicly without network/TLS/auth controls; senders do not set this flag.

### Exercise 6 — Choosing Server vs Agent

You need local recording and alerting rules at the edge during WAN disconnects. Which mode?

**Answer:** Server mode (`remote_write`) or a separate alerting plane — Agent mode lacks local PromQL and rule evaluation engines.

### Exercise 7 — Agent Lacks Local PromQL — Is That a Bug?

**Answer:** No — Agents hold ephemeral forwarding WALs without queryable TSDBs. Check Targets and Agent `/metrics`, and query data on the receiver.

### Exercise 8 — Why Isolate Sender and Agent Storage Volumes?

**Answer:** Server TSDBs and Agent WALs follow separate formats and lifecycles; sharing volumes risks corruption, locking, or contaminated replay tests.

### Exercise 9 — Sender Shows `up=0` During Receiver Stop

**Answer:** Fault escaped isolation — check whether sender was stopped accidentally, self-scrape hit the wrong port (`9095` vs `9090`), or container OOM/disk full occurred before analyzing `remote_write`.

### Exercise 10 — Four Required Timestamps

**Answer:** **T0** baseline; **T1** receiver stopped; **T2** receiver restarted/Ready; **T3** lag drained and outage timestamps verified on receiver. Never equate `T2` with `T3`.

### Exercise 11 — Does `samples_pending = 0` Mean Empty WAL Backlog?

**Answer:** No — `pending` counts in-memory queue slots only; stalled WAL readers or uninitialized queues read 0 despite WAL backlogs. Verify `highest_sent_timestamp`, retries, and receiver raw timestamps.

### Exercise 12 — Do Retry Counters Return to 0 After Recovery?

**Answer:** No — `prometheus_remote_storage_samples_retried_total` is cumulative and resets only on restart. Measure `increase`/deltas across windows.

### Exercise 13 — `failed_total` vs `retried_total`

**Answer:** `retried` counts retryable transport/5xx errors; `failed` counts non-recoverable rejections (4xx/schema/auth). Short TCP outages raise `retried` without raising `failed`.

### Exercise 14 — Does HTTP 401 Retry Like HTTP 503?

**Answer:** No — 401 is a permanent auth failure requiring credential fixes, whereas 503 retries with backoff.

### Exercise 15 — Does HTTP 429 Always Retry?

**Answer:** No — `queue_config.retry_on_http_429` defaults to **`false`**; enabling unbounded retries against rate-limited backends can worsen saturation.

### Exercise 16 — HTTP 415 After Switching to Remote Write v2

Sender switches to `io.prometheus.write.v2.Request` against a v1 receiver. Next step?

**Answer:** Protocol mismatch — revert sender to v1 or enable/verify v2 receiver support and response semantics rather than raising `max_shards`.

### Exercise 17 — Calculating Outage Backlog

600 samples/s appended over a 45s outage = expected unsent samples?

**Answer:** `600 × 45 = 27,000 samples` (count estimate only, not RAM/disk bytes).

### Exercise 18 — Calculating Queue Slots

`max_shards=2`, `capacity=2000`, `max_samples_per_send=200`. Rough memory slot count?

**Answer:** `2 × (2000 + 200) = 4,400` sample slots (distinct from WAL capacity or exact byte RAM).

### Exercise 19 — Calculating Catch-Up Duration

Backlog 72,000 samples, ingest `1,200/s`, receiver drains `3,000/s`. Ideal catch-up time?

**Answer:** Net drain = `3000 − 1200 = 1800 samples/s`; `72,000 / 1,800 = 40s` idealized (measure live `T2 → T3`).

### Exercise 20 — Unsustainable Ingest Rate

Receiver caps at `900 samples/s` while sender emits `1,100 samples/s`. Outcome?

**Answer:** Backlog grows by ~200 samples/s continuously; extra queue RAM never fixes insufficient receiver capacity.

### Exercise 21 — Why `query_range` Can Create a False Impression of Zero Loss

**Answer:** `query_range` steps repeat lookback values across gaps, hiding dropped scrapes. Instant range-vector queries (`up{...}[15m]`) return raw stored `(timestamp, value)` pairs directly.

### Exercise 22 — Instant Query Returns `up=1` Post-Restart

**Answer:** Insufficient alone — only proves fresh data arrived, not that `T1–T2` timestamps backfilled. Inspect raw range-vector timestamps.

### Exercise 23 — Reconciling Divergent Sender and Receiver Labelsets

Sender has `up{job="sender-self",instance="127.0.0.1:9090"}` while receiver adds `lab="rw009",source_mode="server"`. Bug?

**Answer:** Normal `external_labels` enrichment; align matching by `job`/`instance`/timestamp while recognizing remote labels.

### Exercise 24 — Current `[15m]` Window Misses an Hour-Old Outage

**Answer:** Do not report data loss yet — pass an explicit historical `time=` parameter (or widened controlled window) covering the outage bounds.

### Exercise 25 — When to Mark `INCONCLUSIVE`

Agent lacks local query logs and exact `T1`/`T2` scrape timestamps are unknown while receiver shows some samples. Verdict?

**Answer:** **`INCONCLUSIVE`** — explain missing sender ground truth rather than declaring zero loss.

### Exercise 26 — Why `down -v` Before Auditing Replay Fails

**Answer:** Destroys WALs and TSDB volumes before backfill verification can prove continuity.

### Exercise 27 — Multi-Hour Retention Stress Testing

Should this lab leave receivers stopped for hours to test WAL exhaustion?

**Answer:** No — keep lab outages at 45–60s to avoid disk pressure and destructive data loss; analyze long retention limits theoretically against flags.

### Exercise 28 — Is Agent Max WAL Retention Always 2 Hours?

**Answer:** No — recent CLI docs list `--storage.agent.retention.max-time=4h` vs legacy 2h summaries; always verify flags on your exact binary.

### Exercise 29 — Tracing Where Receiver Series Came From

Receiver sets `scrape_configs: []` yet holds `up{job="sender-self",lab="rw009"}`. Source?

**Answer:** Ingested via `remote_write` from sender carrying its `external_labels`.

### Exercise 30 — Better Signals Than `samples_pending` Alone

Pending stays 0 while lag climbs. What else checks WAL backlog?

**Answer:** Combine `time() - highest_sent_timestamp_seconds`, retry/failed/dropped counters, scrape health, WAL watcher metrics, and raw receiver timestamps.

### Exercise 31 — Blind Spot of Alerting Inside the Disconnected Backend

Agent ships queue metrics strictly to the receiver that goes down. Why is alerting blind?

**Answer:** Disconnected senders cannot deliver outage metrics to the dead backend hosting the alerts — require out-of-band/independent monitoring planes.

### Exercise 32 — Impact of `sample_age_limit`

Setting `sample_age_limit: 30s` drops samples during a 45s outage despite intact WAL segments. Calibrate carefully against desired replay windows.

### Exercise 33 — Does `remote_write` Backfill 15-Day TSDB History After a 5h Outage?

**Answer:** **No.** `remote_write` replays from the **WAL**, governed by WAL compaction/truncation and age limits rather than full 15-day block retention.

### Exercise 34 — Unverified `protobuf_message` Upgrade

Switching solely on the sender to `io.prometheus.write.v2.Request` risks HTTP 415/drops until receiver support and 2.0 response handling are tested together.

### Exercise 35 — Standard Outage Report Contents

Include owner, binary versions, isolated ports/volumes, baseline state, `T1–T2` duration, scrape continuity, queue deltas, highest-sent lag, sender vs receiver timestamp parity over `T1–T2`, `T3` catch-up, cleanup confirmation, limitations, and honest `PASS`/`FAIL`/`INCONCLUSIVE` status — zero production secrets/URLs.

## 21. Go/No-Go Checklists and Hands-On Acceptance Criteria

| Item | Verification Question | Expected Evidence |
| --- | --- | --- |
| Lab isolated? | Separate Docker project? | Project name, containers, owner |
| Zero prod targets? | Remote URL strictly sandbox `receiver:9090`? | Rendered config |
| Loopback binds only? | Ports strictly `127.0.0.1`? | Docker port map |
| Pinned versions? | Reproducible image tags/digests? | `docker image inspect` |
| Matching protocol? | V1 messages accepted by receiver? | Config + baseline samples |
| Write receiver active? | `--web.enable-remote-write-receiver` enabled? | Command / runtime API |
| Separate volumes? | Receiver, server, and Agent storage isolated? | Compose config |
| Zero secret leaks? | No real tokens in files/logs? | Security audit |
| Valid Compose syntax? | `docker compose config` passes? | Exit 0 |
| Valid Prometheus YAML? | `promtool check config` passes? | Exit 0 |
| Sender Ready? | `19091/-/ready` returns 200? | HTTP probe |
| Active scrape? | `up{job="sender-self"} = 1`? | Local query |
| Pre-outage receiver Ready? | `19092/-/ready` returns 200? | HTTP probe |
| Baseline remote data? | Series carry `lab`/`source_mode`? | Receiver query |
| `T0` logged? | Pre-outage UTC timestamp? | Log record |
| Queue metrics inspected? | Pending/retry/failed/dropped/highest-sent? | Sender `/metrics` |
| Exact names verified? | Checked live labels/names per release? | `/metrics` excerpt |
| `T1` logged? | Receiver stopped while sender runs? | `ps` + UTC |
| Outage bounded? | Within approved 45–60s cap? | `T1–T2` delta |
| Continuous scraping? | Local sender raw samples inside outage? | Range vector |
| Retries/backlog visible? | Expected log/metric increases? | Queue metrics |
| Pending interpreted safely? | Never equated `pending=0` with empty WAL? | Analysis notes |
| `T2` logged? | Receiver restarted & Ready? | `ps` + probe |
| Sender uninterrupted? | Zero sender/WAL restarts mid-test? | Container status |
| Replay verified? | `samples_total`/timestamps drain back? | Queue & query |
| Zero unexpected failures? | `failed_total` flat? | Counter delta |
| Zero unexpected drops? | `dropped_total` flat / explained? | Counter + reasons |
| Window covers `T1–T2`? | Query bounds include outage? | Selector / time param |
| Raw timestamps matched? | Sender vs receiver exact timestamps? | Raw matrix dump |
| No `query_range` illusion? | Verified raw points, not steps alone? | Matrix output |
| Recovery complete? | `T3` logged when lag drains? | Time series |
| Agent separated? | Never ran server + Agent simultaneously? | Profile / `ps` |
| No Agent local query? | Used Targets/`/metrics` + receiver query? | Query logs |
| Separate Agent WAL? | `agent_data` isolated from `sender_data`? | Compose config |
| Retention limits noted? | CLI min/max flags recorded? | Binary `--help` |
| Security boundaries held? | Loopback/no unsecured public endpoints? | Config audit |
| Bounded capacity? | Queues, shards, disk, RAM bounded? | Resource check |
| Failure taxonomy clear? | Separated network/5xx vs 401/400/429? | Runbook notes |
| Clear rollback owner? | Authorized operator assigned? | Report metadata |
| Safe teardown? | `down -v` only on verified sandbox? | Exit status |
| Honest limitations? | No broad prod HA claims from 2-container lab? | Report section |
| Honest final status? | Unrun steps marked `NOT TESTED`? | Completion form |

### 21.1. Track A Pass Criteria

1. **Preflight:** valid configs, Ready sender/receiver, verified remote baseline.
2. **Isolation:** short receiver stop while sender keeps running and scraping locally.
3. **Recovery:** queue retries/recovers cleanly with zero unexpected permanent drops.
4. **Raw replay:** every sample generated on sender across `T1–T2` verified present on receiver by raw timestamp and identity.
5. **Safety:** bounded duration, isolated project, zero credential leaks, intact volumes.
6. **Handoff:** complete `T0–T3`, queries/logs, limitations, and cleanup plan.

Missing criterion 4 bars reporting `PASS` on backfill regardless of container status.

### 21.2. Track B Pass Criteria

1. Agent Targets/`/metrics` verify active scraping and remote queue state.
2. Receiver ingests `job="agent-self",source_mode="agent"` pre-outage.
3. Agent keeps scraping cleanly while receiver stops.
4. Receiver stores raw timestamps spanning the outage post-recovery.
5. Agent WAL and retention remain intact without unexpected drops.
6. Report discloses lack of local Agent PromQL and limits claims to verifiable facts.

### 21.3. Final Decision Logic

```text
If preflight FAIL           => NO-GO, do not induce outage
If isolation FAIL           => FAIL, do not interpret remote replay
If scrape source FAIL       => FAIL/INCONCLUSIVE for remote-only outage
If receiver recovery FAIL   => restore receiver first, keep evidence
If raw replay incomplete    => FAIL or INCONCLUSIVE, investigate
If metrics absent           => NOT TESTED until source verified
If all critical checks PASS => PASS within short-outage lab scope
```

Passing this lab never certifies a **zero-data-loss production SLA** across real HA clusters, quotas, auth, and multi-hour WAN partitions.

## 22. Summary and Official References

### 22.1. Six Key Lessons

1. **Scraping and `remote_write` are independent.** Senders can read `up=1` while receivers are dead; `up` alone never confirms backend delivery.
2. **In-memory queues ≠ WAL backlog.** `pending = 0` or flat can still hide full WAL backlogs; track `highest_sent_timestamp_seconds` and raw receiver samples.
3. **Retries heal transient errors only.** Network/5xx recover automatically, whereas 401/403/400 and 429 obey distinct semantics that adding shards cannot fix.
4. **Short outages do not automatically imply zero loss everywhere.** WAL retention, disk headroom, `sample_age_limit`, relabeling, receiver limits, and protocols govern real survival.
5. **Agent mode omits local PromQL/rules.** Deploy Agents purely for scrape-and-forward paired with central/external monitoring.
6. **Prove backfill using raw sample timestamps.** A single post-recovery sample proves nothing about missing minutes inside `T1–T2`.

### 22.2. Summary Diagram

```text
                    PROMETHEUS REMOTE WRITE LAB

     self /metrics
           |
       HTTP scrape
           |
    SERVER TSDB / AGENT WAL
           |
      remote_write queue
         |        |
       WAL       retry/backoff
         |        |
         +-- HTTP POST --> Receiver /api/v1/write
                             |
                             v
                        Receiver TSDB
                             |
                             v
                     raw sample timestamps
                         T1 ---- T2
                             |
                           PASS?
```

### 22.3. Official References

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): Agent purpose, disabled local query/rules, Agent WAL, and forwarding.
- [Prometheus — Prometheus CLI](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, Agent retention bounds, and receiver flags.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `queue_config`, auth/TLS, write relabeling, timeouts, protobuf messages.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): WAL readers, shard/queue sizing, backlogs, memory, retries, and loss limits.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL/receiver storage and retention.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): message formats, HTTP status codes, retries/backoff, and ordering.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): v2 protobuf schema, response headers, partial writes, interoperability.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, raw sample semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, targets/status/config, `query_range` vs instant.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up` and target health metrics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): evaluation, `for`, and missing-series behavior.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): trust boundaries, open endpoints, and data exposure risks.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): config/rule checks, rule tests, binary validation.
- [Prometheus — Migration guide (3.x)](https://prometheus.io/docs/prometheus/3.10/migration/): `--agent` and `--web.enable-remote-write-receiver` replacing older flags.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): isolating server vs Agent profiles.
- [Docker Docs — Compose lifecycle](https://docs.docker.com/reference/cli/docker/compose/down/): `down` vs `down --volumes` impact.
- [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): querying receiver backends and visualizing series.

### 22.4. Academic Completion Criteria

Learners master this project when they can independently:

- Explain the boundaries between scraping, WAL, shard queues, and receiver TSDB.
- Stand up both Compose profiles using isolated host/container ports and volumes.
- Run a time-boxed **receiver-only** outage, restore it, and log `T1`/`T2`/`T3`.
- Prove uninterrupted local sender scraping alongside queue retries and lag metrics.
- Verify raw range-vector timestamps matching the outage interval on the receiver.
- Estimate backlogs and catch-up times while separating memory queues from WAL state.
- Classify retry behavior across 5xx, 429, 401/403, 400, and protocol mismatches.
- Account for Agent mode's lack of local queries/rules via external monitoring planes.
- Clean up sandboxes safely without touching unrelated data or containers.
- Report `PASS`/`FAIL`/`INCONCLUSIVE` accurately without unverified zero-loss promises.

**Conclusion:** Controlled outage testing proves value only when **scraping keeps running, blast radius stays isolated, and verification compares raw sample timestamps**. Both `remote_write` and Agent mode buffer and backfill short disconnects effectively — yet exact guarantees depend on observed **configuration, version, and WAL retention bounds**, never on blind assumptions.
