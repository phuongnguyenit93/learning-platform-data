# Edge Collection and Data Replication by Product Capabilities

> **Chapter:** Deployment and Scaling. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how to collect telemetry at plants, gateways, branch sites, or edge devices; buffer data locally when links drop; and forward data to central systems according to the actual capabilities of each InfluxDB generation. Emphasis is placed on distinguishing Telegraf store-and-forward, InfluxDB OSS 2.x replication streams, InfluxDB Enterprise 1.x clustering, and InfluxDB 3 Enterprise Edge Data Replication (EDR).

There is no single replication mechanism shared across all InfluxDB versions. A configuration valid for InfluxDB OSS 2.x may not exist in InfluxDB 3 Core; InfluxDB 3 Enterprise EDR is also not the same as v2 replication streams. Before designing a topology, identify the exact product, edition, storage engine, version, and destination.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of an edge collector, edge database, regional relay, and central database.
2. Decide which data to collect, filter, aggregate, and store at the edge.
3. Configure Telegraf to collect metrics and write to a local InfluxDB instance.
4. Distinguish in-memory buffers, disk-backed buffers, dual-write, and database replication.
5. Size buffer capacity from ingest rate and outage duration.
6. Implement Edge Data Replication (EDR) using InfluxDB OSS 2.x replication streams.
7. Understand v2 replication stream limitations: write-only replication, finite queues, and no delete/restore sync.
8. Distinguish InfluxDB Enterprise 1.x replication factors and hinted handoff from cross-site replication.
9. Use Telegraf 1.38+ to write to InfluxDB 3 Core/Enterprise.
10. Understand InfluxDB 3 Enterprise EDR 1.0.0: topology, delivery guarantees, WAL retention, historic fill, and monitoring.
11. Recognize unsupported scenarios, especially InfluxDB 3 Core and differing Cloud offerings.
12. Design security, capacity, rollouts, recovery, and acceptance criteria for replication.

## 2. Edge Deployment Models

### 2.1. What Is the Edge?

The edge is the location closest to data sources: industrial machines, sensors, PLCs, gateways, branch servers, telecom stations, or IoT devices. An edge deployment may comprise:

- **Data sources:** PLCs, sensors, applications, operating systems, network gear.
- **Collector:** Telegraf or another agent gathering data from sources.
- **Local processing:** filtering, renaming, normalizing tags, aggregating, or dropping noisy metrics.
- **Local store:** InfluxDB running at the edge when local queries and independent retention are required.
- **Forwarder/replicator:** transferring data to regional or central tiers.
- **Central platform:** long-term retention, multi-site analytics, dashboards, alerts, and reporting.

Some systems only need Telegraf writing straight to the cloud. Others need a local database because WAN links are unstable, factory applications must still query during outages, or data policies mandate local site retention.

### 2.2. Typical Architecture

~~~mermaid
flowchart LR
    A["Sensor / PLC / Host"] --> B["Telegraf at edge"]
    B --> C["Filter / normalize / aggregate"]
    C --> D["Local InfluxDB"]
    D --> E["Buffer / Replication agent"]
    E --> F["Regional relay"]
    F --> G["Central InfluxDB"]
    G --> H["Dashboard / Alert / Analytics"]
~~~

Not every product requires all tiers. With a few sites and low traffic, the edge can send directly to central. With hundreds of sites, regional relays consolidate connections, reduce WAN streams, and partition operational blast radii.

### 2.3. Distinguishing Data Transfer Mechanisms

| Mechanism | Component Holding Pending Data | Scope | Characteristics |
| --- | --- | --- | --- |
| Telegraf memory buffer | Agent RAM | Per output | Retries on failure; buffer lost if process stops or buffer fills |
| Telegraf disk buffer | On-disk agent WAL | Per output | Recovers pending batches after restart; requires disk space monitoring |
| Telegraf dual-write | Independent buffer per output | Multiple targets | Same metrics sent to multiple targets; target states can diverge |
| InfluxDB v2 replication stream | Replication service queue | Local bucket to remote bucket | Replicates write operations; finite queue |
| InfluxDB Enterprise v1 clustering | Shard replicas and hinted handoff | Data nodes within one cluster | Intra-cluster HA/scale-out; not edge-to-cloud replication |
| InfluxDB 3 Enterprise EDR | WAL, snapshots, compacted files, and state journal | Edge, regional, central | At-least-once, eventual consistency, supports historic/gap fill |

Telegraf buffers are agent output queues; they do not replace backups or database replication. v2 replication streams and v3 EDR read data already ingested into InfluxDB storage and maintain dedicated state and recovery mechanisms.

## 3. Deciding What Data to Keep at the Edge

### 3.1. Classifying by Purpose

| Data Group | Examples | Common Policy |
| --- | --- | --- |
| Raw high-resolution | Per-second temperatures, vibration waveforms, power readings | Short-term local retention; replicate selectively or on schedule |
| Operational metrics | CPU, memory, disk, process health | Keep locally for operations; replicate to regional/central |
| Events/alarms | Machine state changes, fault codes, safety events | Prioritize reliability and ordering; do not downsample carelessly |
| Aggregated metrics | Per-minute mean/min/max, hourly event counts | Used for long-term dashboards and bandwidth savings |
| Debug/diagnostic | Detailed logs, traces, large payloads | Keep locally short-term or route through dedicated systems |

Do not assume all raw data must cross the WAN. You can retain raw data at the edge, populate an aggregated bucket/table, and replicate downsampled data. However, if forensics or recomputation may be needed, define how long raw data stays local and how to access it when needed.

### 3.2. Preserving Time Semantics

Timestamps must reflect measurement/event time under your chosen convention. Synchronize gateway clocks via NTP or another reliable time source. Never overwrite timestamps with central arrival time just for sorting convenience; preserve event time and track ingest delay separately if needed.

### 3.3. Controlled Tag Design

Use stable tags such as site, plant, line, device_id, sensor_type, and region. Avoid request_id, random UUIDs, dynamic URLs, or dynamic payloads as tags. High cardinality inflates index/query overhead in TSM and complicates schemas in other engines.

Standardize tag and field names across every edge site. If site A sends `device` while site B sends `sensor_id`, central dashboards will need custom workarounds and break easily during aggregations.

### 3.4. Filtering and Aggregating at the Edge

Examples:
- Drop unnecessary debug metrics.
- Normalize tag names and units.
- Aggregate vibration into periodic min/max/RMS if business logic permits.
- Keep raw alarms/events at full resolution.
- Use separate buckets/tables for raw vs. downsampled data to apply distinct retention and replication scopes.

Never aggregate before confirming business requirements. A one-minute mean cannot replace a maximum if detecting one-second spikes is required.

## 4. Collecting at the Edge with Telegraf

### 4.1. Telegraf Pipeline

Telegraf is a plugin-driven agent with inputs, processors, aggregators, and outputs:

1. Input plugins collect metrics from CPU, disk, services, databases, MQTT, SNMP, or other sources.
2. Processors normalize, rename tags, filter, or transform metrics.
3. Aggregators compute windowed statistics.
4. Outputs write metrics to InfluxDB or message queues.

Each output maintains its own buffer. Telegraf flushes batches upon reaching metric_batch_size or flush_interval. When an output cannot connect, batches are retained for retry. If the buffer fills, older metrics may be dropped to make room for new data. <https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/>

### 4.2. Configuring Telegraf to Write to Edge InfluxDB OSS 2.x

Example collecting CPU and memory into local bucket edge_raw:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 5000
  metric_buffer_limit = 100000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
  buffer_disk_sync = true

[global_tags]
  site = "plant-01"
  environment = "production"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v2]]
  alias = "edge-local"
  urls = ["http://127.0.0.1:8086"]
  token = "$EDGE_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "edge_raw"
~~~

Notes:
- buffer_strategy = disk uses a disk-backed buffer for outputs; the directory must be writable and adequately sized.
- buffer_disk_sync = true prioritizes durability over write throughput. Disabling sync risks losing the newest buffered entries on power loss.
- Disk buffers do not enforce an automatic safe quota; monitor filesystem usage and apply OS-level capacity limits.
- metric_buffer_limit and metric_batch_size must be tuned for traffic and output behavior; setting them too high raises RAM usage and latency.
- Supply tokens from a secret store or protected environment variables; never commit real tokens into config files.

### 4.3. Configuring Telegraf to Write Directly to InfluxDB 3 Core

Telegraf 1.38.0 and newer include the influxdb_v3 output plugin using InfluxDB 3 Core's native write API:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3-edge:8181"]
  token = "$INFLUXDB3_TOKEN"
  database = "telemetry"
~~~

If Telegraf cannot yet be upgraded to 1.38, versions from 1.9.2 onward can use InfluxDB 3 Core's v1/v2 compatibility APIs per documentation. Select the output plugin matching your target API and version. <https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/>

### 4.4. Telegraf Dual-Write to Local and Central

Multiple outputs can be configured to receive the same metrics:

~~~toml
[[outputs.influxdb_v2]]
  alias = "local"
  urls = ["http://127.0.0.1:8086"]
  token = "$LOCAL_TOKEN"
  organization = "plant-ops"
  bucket = "edge_raw"

[[outputs.influxdb_v2]]
  alias = "central"
  urls = ["https://influx-central.example.net"]
  token = "$CENTRAL_TOKEN"
  organization = "global-ops"
  bucket = "plant_ingest"
~~~

Each output receives metrics independently per filters and maintains its own buffer. If central disconnects, local can still succeed; if local fails, central can still continue. Therefore, the two targets can temporarily diverge. Dual-write does not automatically backfill historical data after prolonged outages, nor does it replicate deletes or restores across databases. <https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/>

Use dual-write when simple fan-out suffices and operating two independent streams is acceptable. If you need replay/backfill, per-bucket backlog tracking, or guaranteed continuity across long outages, choose replication streams, EDR, or a durable message broker.

## 5. Sizing Buffers and Bandwidth

### 5.1. Basic Buffer Capacity

Estimate the data volume that must be buffered during an outage:

\[
BufferBytes = IngestBytesPerSecond \times OutageSeconds
\]

Add headroom for bursts, metadata, retries, and measurement variance:

\[
ProvisionedBuffer \ge BufferBytes \times SafetyFactor
\]

Example:
- Average edge ingest is 250 KB/s.
- WAN can disconnect for up to 6 hours.
- Safety factor is 1.3.

\[
250 \times 21{,}600 = 5{,}400{,}000\ KB
\]

That equals roughly 5.4 GB of raw data (decimal). With a 1.3 safety factor, provision at least ~7.02 GB for the buffer, excluding logs, OS files, and free space needed for system health.

Measure in actual serialized/compressed bytes where applicable; never assume a fixed bytes-per-point figure from points/s without benchmarking.

### 5.2. Calculating Catch-Up After Network Recovery

Suppose:
- Source continues ingesting at 250 KB/s.
- Replication link sustains 600 KB/s.
- Accumulated backlog is 5.4 GB.

Net throughput available to drain the backlog:

\[
CatchupRate = LinkRate - CurrentIngestRate
\]

\[
600 - 250 = 350\ KB/s
\]

Approximate drain time:

\[
DrainTime = \frac{5{,}400{,}000\ KB}{350\ KB/s}
\approx 15{,}429\ s \approx 4.29\text{ hours}
\]

If link throughput does not exceed the ongoing ingest rate, the backlog will never drain. You must increase bandwidth, reduce replicated volume, aggregate at the edge, or establish controlled catch-up windows.

### 5.3. Distinguishing Three Capacity Limits

- **Telegraf disk buffer:** pending metrics in the agent output; monitor filesystem free space. The current disk strategy does not automatically enforce a directory quota.
- **InfluxDB OSS v2 replication queue:** bounded by maxQueueSizeBytes and maxAgeSeconds; this is the replication service queue, not bucket retention.
- **InfluxDB 3 Enterprise EDR:** relies on WAL retention, snapshots, and compacted files; size WAL retention for outage windows alongside object-store capacity.

Never add or substitute these limits for one another. They operate at different layers and behave differently when full.

## 6. InfluxDB 1.x: OSS and Enterprise

### 6.1. InfluxDB 1 OSS at the Edge

InfluxDB 1 OSS can run at the edge to store local metrics and accept writes from Telegraf via outputs.influxdb. OSS 1.x does not provide bucket-level replication streams equivalent to InfluxDB OSS 2.x EDR. Moving data to central commonly uses:
- Telegraf outputs sending directly to central.
- A message broker or intermediate pipeline.
- Controlled export/backup and import workflows.
- An application reading local data and forwarding it to the target.

Example Telegraf output for InfluxDB 1.x:

~~~toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "telemetry"
  retention_policy = "autogen"
  timeout = "5s"
~~~

To write locally and centrally, declare two output blocks with distinct URLs/databases. Each output has its own buffer/retry; that is agent dual-write, not replication managed by InfluxDB 1 OSS.

If the WAN drops, Telegraf holds pending batches in its buffer per config; this is not database-level replication and does not automatically replay history already inside the local database.

### 6.2. InfluxDB Enterprise 1.x: Cluster Replication

An InfluxDB Enterprise 1.x cluster consists of:
- Meta nodes maintaining metadata and Raft quorum.
- Data nodes storing and replicating shards per replication factor.
- Hinted handoff holding temporary on-disk writes when a replica data node is unavailable.
- Anti-entropy checking/repairing certain consistency gaps as configured.

Replication factor specifies shard copies inside the same cluster. It improves fault tolerance and distributes queries/writes within the cluster; it does not mean an edge database at site A automatically replicates over WAN to an independent cluster at site B. <https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/>

### 6.3. Hinted Handoff and Write Consistency

In Enterprise 1.x, hinted handoff is a durable disk-based queue for replicas temporarily unable to accept writes. When the node returns, the queue drains and resends data. Consistency levels (any, one, quorum, all) define when writes return success; in some cases clients receive errors yet writes still persist once hinted handoff drains.

Therefore:
- Replication factor and write consistency are separate settings.
- Hinted handoff is not a backup.
- Queues have size and age caps; monitor and size them carefully.
- Recovering nodes face write bursts while draining backlogs.
- This is an intra-cluster mechanism, not a substitute for edge-to-central replication.

### 6.4. Multi-Site Independent InfluxDB 1.x Instances

If each plant runs an independent InfluxDB 1 OSS/Enterprise instance, treat each site as a producer. Use Telegraf, Kapacitor/custom services, or a message broker to forward data centrally. Define explicit rules for ownership, replay, deduplication, schema compatibility, and retention. Never configure cluster RF expecting it to act as cross-cluster geo-replication.

## 7. InfluxDB OSS 2.x: Edge Data Replication via Replication Streams

### 7.1. How It Works

InfluxDB OSS 2.x provides Edge Data Replication (EDR) through remote connections and replication streams:
1. Edge OSS creates a remote connection containing the target URL, organization, and a token with write access to the target bucket.
2. Edge OSS creates a replication stream from a local bucket to a remote bucket.
3. As the local bucket receives writes, the replication service forwards them to the remote.
4. CLI/API endpoints expose queue size, max queue size, and status codes.

Targets can be InfluxDB Cloud powered by TSM, InfluxDB OSS, or InfluxDB Enterprise v1 per v2 EDR docs. Do not conflate this feature with EDR 1.0.0 in InfluxDB 3 Enterprise. <https://docs.influxdata.com/influxdb/v2/write-data/replication/>

### 7.2. Creating a Remote Connection

Example run on edge InfluxDB OSS 2.x:

~~~bash
influx remote create \
  --name factory-cloud \
  --remote-url https://us-west-2-1.aws.cloud2.influxdata.com \
  --remote-api-token "$REMOTE_WRITE_TOKEN" \
  --remote-org-id "$REMOTE_ORG_ID"
~~~

The remote token must have write permission on the target bucket. Store tokens in a secret manager or protected environment variables; never save real tokens in shell history, committed scripts, or operational docs.

Listing remotes:

~~~bash
influx remote list
~~~

### 7.3. Creating a Replication Stream

~~~bash
influx replication create \
  --name plant-01-to-central \
  --remote-id "$REMOTE_ID" \
  --local-bucket-id "$LOCAL_BUCKET_ID" \
  --remote-bucket plant-01-raw
~~~

Once created, the replication stream forwards new writes from the selected local bucket to the remote bucket. Checking status:

~~~bash
influx replication list
~~~

You can inspect current queue size, maximum queue size, and latest status code. Additionally, the InfluxDB OSS `/metrics` endpoint exposes replication service metrics, including total queued points and write error details. <https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/>

### 7.4. Key Limitations of v2 EDR

v2 replication streams replicate write operations only:
- Writes are replicated.
- Deletes are not replicated.
- Restores are not replicated.
- Metadata changes or other administrative actions do not sync automatically like a full-instance mirror.

If you delete a time range at the source, do not assume the remote bucket deletes it too. If you restore the source bucket, do not assume the remote reverts to match. Maintain separate sync/cleanup procedures if cross-site consistency is required.

### 7.5. Finite Queues

Replication stream API parameters include:
- maxAgeSeconds: maximum age of queued data; documented default is 604800 seconds (7 days).
- maxQueueSizeBytes: maximum queue size; default is 67,108,860 bytes (~64 MiB).
- dropNonRetryableData: governs handling of data encountering non-retryable errors.

This bounds the replication stream queue, not bucket retention. At high ingest rates, 64 MiB may cover only a few minutes of outage. Size the queue from bytes/second and expected outages, raise limits where supported by your version, and monitor live queue depth.

Large write requests are split into batches up to roughly 500 kB, typically 250–500 lines of line protocol. One request may have some batches succeed and others fail; inspect stream status and metrics rather than relying solely on the initial HTTP response. <https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/>

### 7.6. No Automatic Backfill Prior to Stream Creation

Replication streams focus on incoming writes to a bucket. To send older historical data already in the local bucket, run a separate backfill workflow, such as:
- Time-range export/import.
- Using a Flux task to populate a downsampled bucket and replicating that bucket.
- Using a validated data-copy utility.

When replicating downsampled data, use a dedicated bucket and attach the stream only to the processed bucket. This reduces WAN traffic, provided raw data stays local long enough for backfills or investigations. <https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/>

### 7.7. Cloud Service Scope

v2 EDR documentation sits under InfluxDB Cloud powered by TSM. Cloud TSM can act as a target receiving data from OSS, though remotes/streams are not configured from the Cloud TSM side. Never extrapolate this guidance to InfluxDB Cloud Serverless or InfluxDB 3 services; those are different products and storage engines.

## 8. InfluxDB 3 Core: Edge Collection and Replication Limits

### 8.1. Writing Data with Telegraf

InfluxDB 3 Core supports Telegraf. For the native influxdb_v3 output plugin, use Telegraf 1.38 or newer. Older Telegraf versions can use compatibility APIs where supported by version and config. <https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/>

### 8.2. No InfluxDB 3 Enterprise EDR in Core

EDR 1.0.0 is a commercial feature of InfluxDB 3 Enterprise, unavailable with InfluxDB 3 Core as either source or destination. Core is also not a supported destination for InfluxDB 3 Enterprise EDR. Never copy influxdb3-edr configurations from Enterprise onto Core.

When deploying Core at the edge, options include:
- Telegraf dual-write to local and remote Core, accepting two independent outputs.
- Telegraf disk buffers to hold pending outputs when WAN connectivity drops.
- A persistent message broker in between if long backlogs, replay, and consumer control are needed.
- Batch export/import or custom pipelines for history.

These are external ingest/forwarding architectures outside Core; they do not create native database replication between two Core instances.

### 8.3. Checks Before Choosing Core at the Edge

- Longest expected WAN outage duration.
- Local disk space for Telegraf buffers or brokers.
- Whether local queries are required during network outages.
- Whether full historical backfill is needed after recovery.
- How queues, retries, dropped metrics, and late-arriving data are monitored.
- How deletes, corrections, and replays are handled.
- Which data is permitted to leave the site.

If the requirement is durable replication between InfluxDB 3 instances over flaky links, evaluate InfluxDB 3 Enterprise EDR rather than treating Core + Telegraf dual-write as equivalent.

## 9. InfluxDB 3 Enterprise: Edge Data Replication (EDR) 1.0.0

### 9.1. Product and Architecture

EDR 1.0.0 runs as a standalone agent alongside InfluxDB 3 Enterprise. The agent reads the upgraded storage engine's object store and pushes data to a destination EDR agent. The InfluxDB server binary itself is unmodified.

Prerequisites:
- InfluxDB 3 Enterprise running the upgraded storage engine on all participating nodes.
- New 3.11+ clusters use the upgraded storage engine by default per current docs; older clusters must follow the upgrade guide.
- Install the influxdb3-edr binary on source and destination nodes.
- Separate token stores for auth tokens and write tokens.
- Sufficient WAL retention for expected outage durations.

EDR is a commercial feature of InfluxDB 3 Enterprise. It is absent in InfluxDB 3 Core and does not use the legacy Parquet-based storage engine. <https://docs.influxdata.com/influxdb3/enterprise/edr/> <https://docs.influxdata.com/influxdb3/enterprise/edr/reference/limitations/>

### 9.2. Supported Destinations

Per current EDR 1.0.0 documentation:
- Source is always InfluxDB 3 Enterprise.
- Destination can be InfluxDB 3 Enterprise.
- Destination can be InfluxDB 3 Cloud.
- Destination can be AWS Timestream for InfluxDB 3.

Unsupported destinations include InfluxDB 3 Core, InfluxDB Cloud Serverless, InfluxDB Cloud Dedicated, and InfluxDB Clustered. Never assume from the shared InfluxDB 3 name that all editions can participate in EDR. <https://docs.influxdata.com/influxdb3/enterprise/edr/>

### 9.3. Delivery Guarantees and Topology

EDR provides:
- At-least-once delivery.
- Eventual consistency at the destination.
- WAL-file ordering preserved per ingest node; the default pipeline processes sequentially.
- Active push from source to destination.
- Default wire format is line protocol over HTTP; agent-to-agent supports zstd-compressed PT binary, documented as roughly 2.5x smaller.
- Tree topologies: edge → regional relay → central hub.

EDR is not synchronous replication, a conflict-resolution system, a backup tool, or a transformation layer. It transfers data within configured database/table scopes; destination data experiences lag and may see duplicates due to at-least-once semantics. <https://docs.influxdata.com/influxdb3/enterprise/edr/>

### 9.4. Edge → Regional → Central Topology

~~~mermaid
flowchart TB
    E1["Enterprise Edge 01"] --> R["Enterprise Regional"]
    E2["Enterprise Edge 02"] --> R
    E3["Enterprise Edge 03"] --> R
    R --> C["Enterprise Central"]
    C --> A["Central Analytics"]
~~~

A node with downstreams is an upstream/source; a node with upstreams is a downstream/sink; a node with both is a regional relay. Each hop maintains independent scopes, credentials, schedules, and health. Docs recommend keeping practical topologies to 2–3 tiers even though the model imposes no architectural depth limit.

### 9.5. Token Store

Tokens are stored as individual files in a token store; YAML configs reference filenames rather than embedding raw secrets.

Example creating a token store:

~~~bash
mkdir -p /etc/edr/secrets

openssl rand -hex 32 > /etc/edr/secrets/edge-auth-token

cp /path/to/regional-write-token \
  /etc/edr/secrets/regional-write-token
~~~

auth_token lets the destination authenticate the upstream. write_token is used by the destination agent to write into local InfluxDB. Scope write tokens to specific databases/tables and protect token stores with strict file permissions, a secret manager, or environment-appropriate controls.

### 9.6. Edge Source Configuration

Example `/etc/edr/edge-config.yaml`:

~~~yaml
name: "plant-01-edge"

downstream:
  name: "regional-01"
  address: "http://regional-edr.internal:9090"
  auth_token: "edge-auth-token"
  scope:
    type: databases
    names: [telemetry]
  historic_fill:
    mode: none
  comms:
    interval_secs: 10
    degraded_after: 3
    unhealthy_after: 6
  retry:
    initial_backoff_secs: 1
    max_backoff_secs: 30
    multiplier: 2
~~~

historic_fill is required in every downstream entry. mode: none replicates only new writes after agent startup without backfilling pre-existing data. The full or since modes handle history, but require the workload to satisfy idempotent-write conditions per configuration docs.

### 9.7. Regional Receiver Configuration

Example `/etc/edr/regional-config.yaml`:

~~~yaml
name: "regional-01"

upstreams:
  - name: "plant-01-edge"
    auth_token: "edge-auth-token"
    write_token: "regional-write-token"

downstream:
  name: "central-01"
  address: "http://central-edr.internal:9090"
  auth_token: "regional-auth-token"
  scope:
    type: databases
    names: [telemetry]
  historic_fill:
    mode: none
  comms:
    interval_secs: 10
  retry:
    initial_backoff_secs: 1
    max_backoff_secs: 30
    multiplier: 2
~~~

Regional nodes add upstream entries and tokens to verify each edge. When forwarding to central, they use a separate downstream entry. The upstream name in the destination config must match the source's name.

### 9.8. Running the Agent

Example starting the edge agent:

~~~bash
influxdb3-edr \
  --config /etc/edr/edge-config.yaml \
  --data-dir /var/lib/influxdb3 \
  --token-store /etc/edr/secrets \
  --listen 0.0.0.0:9090 \
  --state-location /var/lib/edr/state \
  --poll-interval-ms 1000
~~~

At the destination, point data-dir to the target InfluxDB instance's object store and configure the appropriate write endpoint, e.g.:

~~~bash
EDR_WRITE_ENDPOINT="http://127.0.0.1:8181" \
influxdb3-edr \
  --config /etc/edr/regional-config.yaml \
  --data-dir /var/lib/influxdb3 \
  --token-store /etc/edr/secrets \
  --listen 0.0.0.0:9190 \
  --state-location /var/lib/edr/state
~~~

Each agent must have its own data-dir, listen address, and state-location. Never share a state location across agents or distinct instances. Follow the installation and service manager guide for your deployed EDR release. <https://docs.influxdata.com/influxdb3/enterprise/edr/get-started/>

### 9.9. Historic Fill: none, full, and since

- none: replicates live writes after agent startup only.
- full: backfills all historical data in scope prior to/concurrently with live replication.
- since: backfills data with data timestamps from the chosen cutoff onward.

Two timestamps in EDR are distinct:
- **Data timestamp:** when the event occurred; can be backdated or future-dated.
- **Ingest time:** when InfluxDB received the write; monotonically increases within a node.

Historic fill filters by data timestamp, whereas live replication boundaries operate in WAL-ID/ingest-time space. Therefore, never use event time to guess exact WAL cursor positions.

full and since require idempotent_writes: true. Enable this only for append-only workloads where no producer ever rewrites the same series key + timestamp with differing field values. If workloads perform corrections/upserts, keep the defaults (idempotent_writes: false, concurrent_sends: 1, historic_fill: none) to preserve strict ordering. <https://docs.influxdata.com/influxdb3/enterprise/edr/reference/config-file/>

### 9.10. Overwrites, Ordering, and Idempotency

InfluxDB resolves identical point keys via last-write-wins when writes arrive in order. Enabling concurrent sends or inappropriate historic fills can allow an older write to arrive after a newer write and overwrite the newer value. This can yield matching row counts but wrong destination values.

Rules:
- With overwrites/corrections: keep concurrent_sends: 1 and do not declare writes idempotent.
- Append-only: confirm idempotent_writes: true before considering concurrent_sends > 1, historic fills, or priorities.
- Each series (database, table, tag set) should belong to a single authoritative upstream when multiple sources feed a downstream; ownership is not automatically enforced across all topologies.
- Never rely on EDR for conflict resolution between two independent writers.

### 9.11. WAL Retention and Outage Duration

EDR reads the WAL for live replication. If data ages past WAL retention, the agent falls back to historic/gap fill from compacted files. While still a recovery path, it is slower and can transfer more bytes than exact WAL reads.

EDR 1.0.0 docs note the default wal-snapshots-to-keep is 5, roughly 1–2 minutes of retention—far too short for WAN edges. Size WAL retention beyond your longest expected outage plus a safety margin.

Reference table assuming ~10–20 second snapshot intervals:

| wal-snapshots-to-keep | Approximate Retention |
| ---: | --- |
| 5 (default) | 1–2 minutes |
| 100 | 17–33 minutes |
| 1,000 | 3–6 hours |
| 10,000 | 28–56 hours |
| 100,000 | 12–23 days |

For example, a source ingesting 1 MB/s needs roughly 86 GB of WAL for 24-hour retention. This is an approximate sizing calculation; measure your actual workload, object store, snapshot intervals, and nodes. <https://docs.influxdata.com/influxdb3/enterprise/edr/size-wal-retention/>

Never shrink WAL retention simply because current backlogs look small. Base retention on longest outage, detection time, network repair time, agent restart time, and operational margin.

## 10. Monitoring Replication and Detecting Backlogs

### 10.1. Telegraf

Monitor:
- Agent heartbeat.
- Output buffer occupancy and disk usage.
- Write errors, retries, and flush durations.
- Dropped metrics.
- Gap between event time and ingest time.

When Telegraf uses disk buffers, monitor the buffer directory and free filesystem space. Disk-backed buffers survive restarts, yet a full filesystem can disrupt both the agent and the host OS.

### 10.2. InfluxDB OSS 2.x Replication Streams

Monitor:
- influx replication list.
- Queue size and max queue size.
- Latest status code.
- InfluxDB OSS `/metrics`.
- `/api/v2/write` errors, queued requests, and queued point counts.

Steadily rising queues indicate link throughput lags ingest or remote writes are failing. When queues hit max size/age, review queue caps and drop/retry policies; never assume backlogs buffer indefinitely.

### 10.3. InfluxDB 3 Enterprise EDR

Each agent exposes an embedded UI at `/ui` on its observability listener (loopback `127.0.0.1:9091` by default). Key endpoints:

| Endpoint | Purpose |
| --- | --- |
| GET /metrics | Prometheus metrics |
| GET /edr/v1/metrics_json | Queues, lag, retries, gaps, and cursors |
| GET /edr/v1/status | Channel/connection status |
| GET /edr/v1/node_info | Node identity and health |
| GET /edr/v1/events | SSE state changes |
| GET /health | Liveness |

Key metrics to watch:
- pending_bytes: data waiting to send.
- in_flight_sends: batches currently in transit.
- priority_queue_depth: queue depth per tier.
- consecutive_send_failures: consecutive failure count.
- gaps_pending: data intervals needing gap fill.
- historic_fill_active: backfill state.
- cursor_wal_id: WAL cursor position.
- edr_owed_work: pending work owed to destination; 0 at observation time means no work pending right then, though new writes can create backlog immediately afterward.

On schema conflicts or authentication failures, EDR can halt replication rather than skipping the failing batch and forwarding later data. This keeps the downstream stale-but-consistent instead of silently missing data. Fix the schema or token so the agent resumes automatically; never leave error-skipping enabled permanently. <https://docs.influxdata.com/influxdb3/enterprise/edr/monitor/>

## 11. Security and Network Connectivity

### 11.1. Tokens and Permissions

- Issue separate tokens per edge or upstream.
- Grant write permissions strictly to required target databases/buckets.
- Separate agent-to-agent auth tokens from application query tokens.
- Store tokens in secret stores/token stores; never commit them to Git.
- Maintain rotation and revocation procedures when devices are lost or replaced.

### 11.2. TLS and Firewalls

- Use HTTPS/TLS over public or untrusted networks.
- Verify CAs/certificates and hostnames; never disable TLS verification as a permanent workaround.
- Open replication ports strictly between communicating nodes.
- EDR separates its replication listener from its observability listener; observability binds loopback by default and should only be exposed under strict controls.
- Restrict UI/metrics access via network policies, firewalls, or reverse proxies.

### 11.3. Sensitive Data Handling

Not all metrics are benign. Tags can carry hostnames, IPs, tenants, or location identifiers. Define what data may leave the site and enforce allowlisted replication scopes. In InfluxDB 3 EDR, `scope.type: databases` or `scope.type: tables` limits exported data; for compliance requirements, use fail-closed allowlists rather than replicating the whole instance and excluding a few databases.

## 12. Choosing Architecture by Version

| Product | Edge Collection | Suitable Replication / Forwarding | What Must Not Be Assumed |
| --- | --- | --- | --- |
| InfluxDB 1 OSS | Telegraf outputs.influxdb; local DB | Telegraf, broker, or external pipeline | No native bucket-level EDR |
| InfluxDB 1 Enterprise | Telegraf to cluster | RF + Hinted Handoff intra-cluster; external pipeline cross-site | RF is not geo-replication |
| InfluxDB OSS 2.x | Telegraf to local bucket | influx remote + influx replication to OSS/Cloud TSM/Enterprise v1 | Replicates writes only; finite queue; no delete/restore sync |
| InfluxDB 3 Core | Telegraf outputs.influxdb_v3 (>=1.38) | Dual-write, disk buffers, brokers, or custom pipelines | Core cannot be an EDR source or destination |
| InfluxDB 3 Enterprise | Telegraf to local Enterprise | EDR 1.0.0 sidecar, tree topology | Requires upgraded storage engine; not a backup or synchronous replication |

### 12.1. Quick Selection Guide

- Need a lightweight collector sending directly to one target: Telegraf output.
- Need resilience across short outages: Telegraf memory/disk buffer sized to outage duration.
- Need local queries and bucket write replication from OSS 2.x: InfluxDB OSS 2 EDR.
- Need intra-cluster HA/scale-out in InfluxDB 1 Enterprise: RF and hinted handoff.
- Need durable edge-to-regional-to-central on InfluxDB 3 Enterprise over flaky WAN: EDR 1.0.0.
- Need InfluxDB 3 Core at the edge: design Telegraf/broker/dual-write; do not use Enterprise EDR.
- Need to sync deletes, schema changes, or corrections across independent systems: build dedicated workflows; never assume write replication syncs full lifecycles.

## 13. Safe Rollout and Cutover

### 13.1. Preparation

1. Lock down product/edition/version and storage engines across all nodes.
2. Define data sources and replication scopes.
3. Set RPO, outage windows, max backlogs, and retention.
4. Standardize measurements/tables, tags, fields, and timestamps.
5. Provision tokens and network policies.
6. Size disk buffers, replication queues, or WAL retention.
7. Build dashboards tracking lag, queues, errors, and drops.
8. Define how pre-existing data will be backfilled before streams start.

### 13.2. Single-Site Pilot

- Start with one non-critical edge site.
- Write a metric carrying clear site/device tags.
- Simulate a controlled brief network outage.
- Keep writing at the edge.
- Restore connectivity and watch the backlog drain.
- Compare point counts, time ranges, and aggregates between edge and central.
- Check for duplicates, ordering, and late-arriving data.
- Confirm alerts fire on rising queues or halted replication.

### 13.3. Scaling the Fleet

After the pilot:
- Group rollouts by region or site.
- Cap how many agents/streams launch per wave.
- Check WAN bandwidth and central write capacity.
- Introduce regional relays when direct connections grow too numerous.
- Use configuration management to distribute versioned Telegraf/EDR configs.
- Keep config rollback possible without wiping pending state or buffers.

Never upgrade or reconnect an entire fleet of edge agents simultaneously without modeling the resulting catch-up burst on central.

## 14. Lab: Edge Collection and Replication with InfluxDB OSS 2.x

### 14.1. Objective

Simulate a site featuring:
- Telegraf collecting CPU and memory.
- Local InfluxDB OSS 2.x receiving metrics into bucket `edge_raw`.
- A replication stream forwarding writes to remote bucket `plant_01`.
- A brief WAN outage followed by recovery.
- Inspecting queues and data at the target.

### 14.2. Create Local and Remote Buckets

Create bucket `edge_raw` on local OSS 2.x and bucket `plant_01` on remote. Record:
- Local organization ID.
- Local bucket ID.
- Remote organization ID.
- Remote bucket name or ID.
- Local token for replication administration.
- Remote token with write permission on the target bucket.

### 14.3. Configure Telegraf

Use the example in Section 4.2, replacing site with a lab identifier. Confirm Telegraf writes locally before creating replication. Query a 5-minute window to see metrics.

### 14.4. Create Remote and Stream

~~~bash
influx remote create \
  --name lab-central \
  --remote-url "$REMOTE_URL" \
  --remote-api-token "$REMOTE_WRITE_TOKEN" \
  --remote-org-id "$REMOTE_ORG_ID"

influx remote list

influx replication create \
  --name lab-edge-to-central \
  --remote-id "$REMOTE_ID" \
  --local-bucket-id "$LOCAL_BUCKET_ID" \
  --remote-bucket plant_01

influx replication list
~~~

Wait for valid status and queue drain. Query the remote bucket to confirm data arrival.

### 14.5. Simulate Outage

1. Briefly block outbound connections from edge to remote.
2. Keep Telegraf writing into the local bucket.
3. Observe the replication queue growing.
4. Re-open connectivity.
5. Watch the queue drain and check status codes.
6. Compare counts across time ranges between local and remote.
7. Check `/metrics` and record catch-up duration.

Do not extend the outage past your lab's queue capacity without sizing. This lab does not imply infinite queues or replication of deletes/restores.

### 14.6. Acceptance Criteria

- [ ] Telegraf writes locally without error.
- [ ] Remote connection uses a write-scoped token.
- [ ] Replication stream targets the exact local and remote buckets.
- [ ] Queue grows during WAN outage.
- [ ] Queue shrinks after WAN recovery.
- [ ] New data appears at the remote.
- [ ] Counts/time ranges/measurements/tags match over the test window.
- [ ] No prolonged write errors or unexplained queue drops.

## 15. Lab: EDR 1.0.0 on InfluxDB 3 Enterprise

### 15.1. Objective

Use two InfluxDB 3 Enterprise instances on the upgraded storage engine:
- Instance A as edge/source.
- Instance B as regional/destination.
- Each instance has its own data directory and port.
- Each side runs an influxdb3-edr agent with its own state location.

### 15.2. Live-Only Configuration

Create token stores per Section 9.5. Configure source with `historic_fill.mode: none`, and destination with an upstream entry containing auth_token and write_token. Start both agents and write a point to source. Query destination to confirm the point arrives.

### 15.3. Outage Recovery Test

1. Stop the destination agent.
2. Continue writing points to source.
3. Restart the destination agent.
4. Monitor pending_bytes, edr_owed_work, health, and lag.
5. Wait for the backlog to drain.
6. Query destination and compare against source.

EDR provides at-least-once delivery; verify data by series key/timestamp and field values, not merely total row counts.

### 15.4. Backfill

When historical data is needed, test `historic_fill: full` in an append-only lab only after confirming no writer updates historical points. Set `idempotent_writes: true` strictly according to workload guarantees. Never enable concurrent sends or priorities on workloads with unproven overwrite safety.

## 16. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Telegraf loses metrics on restart | In-memory buffer only | Switch to disk strategy and monitor buffer directory |
| Edge disk fills up | Disk buffer has no built-in quota | Size buffer, add filesystem quotas/alerts, and set drop policies |
| Data local, missing at central | Misconfigured output/remote/stream or insufficient token | Inspect outputs, remote connections, and statuses |
| Dual-write diverges across targets | Two outputs have independent buffers and retries | Compare by cutoff, audit each target, and run backfills |
| OSS 2 queue grows endlessly | Link throughput lags ingest or remote failing | Check queue, network, remote status, and scale capacity |
| OSS 2 deleted data stays at remote | Deletes are not replicated | Run separate delete/cleanup procedures |
| OSS 2 missing prior history | Streams forward incoming writes only | Run separate backfill/export-import |
| OSS 1 lacks EDR commands | Feature does not exist in OSS 1 | Use Telegraf/brokers or evaluate a supported edition |
| Enterprise 1 hinted handoff grows | Replica data node unreachable | Recover node, watch queue age/size and drain headroom |
| EDR 3 agent fails to start | Legacy engine, missing historic_fill, bad token store | Verify upgraded storage engine, config schema, and token files |
| EDR 3 does not send old data | historic_fill.mode: none | Configure backfill matching workload and idempotency |
| EDR 3 replication halts | Schema conflict, auth failure, or rejected batch | Fix schema/token/compatibility; do not skip failing batches |
| EDR 3 backlog won't drain | Slow WAL/history fill, insufficient link bandwidth | Increase throughput, check priorities, WAL retention, and backlog |
| EDR 3 overwrites wrong values | Concurrency/historic fill enabled on mutable workload | Revert to strict ordering; verify idempotency |
| Remote queries show data missing tags/fields | Schema mismatch or filtered scope | Compare schemas, replication scopes, and sample points |
| Core rejects EDR config | Core supports neither EDR source nor destination | Use Telegraf/broker/dual-write or Enterprise EDR |

## 17. Production Deployment Checklist

### Product and Topology

- [ ] Identified exact InfluxDB version, edition, and storage engine.
- [ ] Distinguished InfluxDB 2 EDR from InfluxDB 3 Enterprise EDR.
- [ ] InfluxDB 3 Core is not used as an EDR source or destination.
- [ ] Defined local, regional, and central roles.
- [ ] Clear ownership assigned per series/database/table.

### Collection and Data Model

- [ ] Telegraf inputs/outputs verified for installed versions.
- [ ] Timestamps and clock synchronization verified.
- [ ] Tag/field/schema naming standardized across sites.
- [ ] Raw, aggregated, and event streams classified.
- [ ] Data required for forensics or compliance is preserved.

### Buffers and Capacity

- [ ] Calculated ingest bytes/s and outage windows.
- [ ] Provisioned buffers with a safety factor.
- [ ] Disk buffers have free-space alerts and quotas.
- [ ] v2 replication queues have suitable max age/max size.
- [ ] v3 EDR WAL retention exceeds longest outage plus margin.
- [ ] Link capacity exceeds ingest rate so backlogs can drain.
- [ ] Central tier has write headroom for catch-up bursts.

### Reliability and Recovery

- [ ] Historical backfill procedures exist.
- [ ] v2 EDR write-only behavior understood.
- [ ] v3 EDR at-least-once and ordering guarantees understood.
- [ ] Idempotent writes enabled only for append-only workloads.
- [ ] Tested network outages, agent restarts, and backlog catch-up.
- [ ] Tested schema conflicts, auth failures, and endpoint outages.
- [ ] Replication is not treated as a backup.

### Security and Operations

- [ ] Unique tokens per site/upstream/destination.
- [ ] Secrets protected with rotation procedures.
- [ ] TLS and firewalls restrict ports strictly to required traffic.
- [ ] EDR observability listener secured.
- [ ] Dashboards monitor lag, queues, retries, dropped metrics, and halt states.
- [ ] Runbooks exist for backlogs, full queues, schema mismatches, and expired credentials.
- [ ] Rollout/rollback plans and version pinning in place.

## 18. Self-Check Exercises

### Exercise 1 — Telegraf Buffer

How do a Telegraf disk buffer and InfluxDB replication differ?

**Answer:** A Telegraf disk buffer holds unsent metrics at the agent output; InfluxDB replication forwards writes already persisted in a bucket/database to a target using product-native features.

### Exercise 2 — Dual-Write

Why can two Telegraf outputs diverge during a WAN outage?

**Answer:** Each output has its own buffer and retry loop. The local output can keep succeeding while the remote output queues or drops metrics.

### Exercise 3 — InfluxDB 1 Enterprise

Is Enterprise 1.x replication factor geo-replication across two separate clusters?

**Answer:** No. RF replicates shards across data nodes within the same cluster; hinted handoff handles intra-cluster node outages.

### Exercise 4 — InfluxDB 2 EDR

Do v2 replication streams replicate delete operations?

**Answer:** No. Only write operations replicate; deletes and restores do not sync automatically.

### Exercise 5 — Queue Age

How long is the default `maxAgeSeconds` of 604800 seconds?

**Answer:** 7 days. This is the queue age limit, not bucket retention.

### Exercise 6 — InfluxDB 3 Core

Can InfluxDB 3 Core act as a source or destination for EDR 1.0.0?

**Answer:** No. EDR 1.0.0 requires an InfluxDB 3 Enterprise source, and Core is not on the supported destination list.

### Exercise 7 — Telegraf v3 Output

What is the minimum Telegraf version required for `outputs.influxdb_v3` per Core documentation?

**Answer:** Telegraf 1.38 or newer.

### Exercise 8 — EDR Delivery

Does InfluxDB 3 Enterprise EDR provide at-most-once or at-least-once delivery?

**Answer:** At-least-once. Therefore, account for potential redeliveries and choose ordering rules matching your workload.

### Exercise 9 — Historic Fill

Why does `historic_fill: full` require `idempotent_writes: true`?

**Answer:** Backfills can resend points overlapping with live replication. You must guarantee that identical series keys/timestamps are never rewritten with differing field values that would change results under out-of-order arrival.

### Exercise 10 — WAL Retention

If an edge ingests 1 MB/s and needs roughly 24 hours of WAL retention, what is the reference capacity?

**Answer:** Roughly 86 GB, before safety margins and overhead.

### Exercise 11 — Catch-Up

A link transmits 500 KB/s while the source keeps ingesting 500 KB/s. Will the backlog shrink?

**Answer:** No. Net throughput is 0; link bandwidth must exceed ingest rate or replicated volume must be reduced.

### Exercise 12 — EDR Halt

When EDR 3 halts on a schema conflict, should you skip the bad batch to keep sending newer batches?

**Answer:** No. Fix the schema downstream so the agent resumes in order; skipping batches leaves silent data gaps while appearing operational.

## 19. Key Takeaways

- Edge collection gathers near sources; replication moves data between storage instances; Telegraf buffers are output queues.
- Telegraf disk buffers survive restarts for pending metrics, but require disk monitoring and are not backups.
- Telegraf dual-write uses separate buffers per output; two targets can temporarily diverge.
- InfluxDB 1 Enterprise RF/hinted handoff serve intra-cluster replication, not edge-to-cloud replication.
- InfluxDB OSS 2.x offers per-bucket replication streams that replicate writes only with bounded queues.
- InfluxDB 3 Core supports native Telegraf output from Telegraf 1.38+, but does not participate in InfluxDB 3 Enterprise EDR.
- InfluxDB 3 Enterprise EDR is a sidecar agent offering at-least-once, eventual consistency, and edge-regional-central topologies.
- EDR 3 requires the upgraded storage engine, adequate WAL retention, and supported source/destination editions.
- Historic fills, concurrent sends, and priorities should only be enabled when workloads satisfy idempotent-write assumptions.
- Replication does not replace backups, nor does it automatically handle conflicts, deletes, or transformations.
- Always size queues/WALs for outage windows and link throughput, then rehearse outages and catch-up before production.

## Official References

1. [Telegraf — The data pipeline, buffering and delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/)
2. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/)
3. [Telegraf — Agent settings, buffer strategy and disk buffer](https://docs.influxdata.com/telegraf/v1/configuration/agent/)
4. [InfluxDB 3 Core — Use Telegraf to write data; influxdb_v3 requires Telegraf 1.38+](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/)
5. [InfluxDB OSS v2 — Edge Data Replication](https://docs.influxdata.com/influxdb/v2/write-data/replication/)
6. [InfluxDB Cloud TSM — Replicate data from InfluxDB OSS; CLI/API and queue limits](https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/)
7. [InfluxDB Enterprise v1 — Clustering, replication factor, consistency and hinted handoff](https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/)
8. [InfluxDB 3 Enterprise — Edge Data Replication overview and supported products](https://docs.influxdata.com/influxdb3/enterprise/edr/)
9. [InfluxDB 3 Enterprise — Get started with EDR](https://docs.influxdata.com/influxdb3/enterprise/edr/get-started/)
10. [InfluxDB 3 Enterprise — Replicate to InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/edr/replicate/to-enterprise/)
11. [InfluxDB 3 Enterprise — EDR architecture](https://docs.influxdata.com/influxdb3/enterprise/edr/reference/architecture/)
12. [InfluxDB 3 Enterprise — EDR configuration file reference and idempotency requirements](https://docs.influxdata.com/influxdb3/enterprise/edr/reference/config-file/)
13. [InfluxDB 3 Enterprise — Size WAL retention](https://docs.influxdata.com/influxdb3/enterprise/edr/size-wal-retention/)
14. [InfluxDB 3 Enterprise — Monitor EDR and diagnose halted replication](https://docs.influxdata.com/influxdb3/enterprise/edr/monitor/)
15. [InfluxDB 3 Enterprise — EDR limitations](https://docs.influxdata.com/influxdb3/enterprise/edr/reference/limitations/)

*Product names and replication capabilities in this lesson reflect the corresponding product/version documentation at the time of authoring. v2 EDR (InfluxDB OSS 2.x replication streams) and InfluxDB 3 Enterprise EDR 1.0.0 are two distinct mechanisms. Queue limits, WAL retention, supported destinations, and storage engine requirements may change across releases; always verify release notes and docs for the exact version being deployed. This lesson has not yet undergone STEP 6 NEW specialist Content QA.*
