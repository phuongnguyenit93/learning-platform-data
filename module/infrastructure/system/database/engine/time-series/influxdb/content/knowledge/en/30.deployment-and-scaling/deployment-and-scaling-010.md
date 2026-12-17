# Evaluating Cloud Regions, Quotas, Storage, Query, and Data Transfer Costs

> **Chapter:** Deployment and Scaling  
> **Scope:** InfluxDB Cloud (TSM, v2 platform), InfluxDB Cloud Serverless (v3 engine), InfluxDB 3 Cloud, InfluxDB Cloud Dedicated, and self-managed InfluxDB OSS/Enterprise options. This lesson guides evaluating deployment regions, data residency, latency, quotas, retention, storage, queries, data transfer, and total workload cost. Regions, pricing, and service limits may change; quantitative figures below are a snapshot of official documentation as of 2026-12-07, not a price or SLA commitment.

## 1. Evaluation Objectives

When selecting an InfluxDB Cloud service, five groups of questions must be answered together:

1. **Where:** which region is close to writers and readers, satisfies data residency requirements, and supports the right cloud provider and private connectivity?
2. **Which limits:** do ingest/read quotas, query limits, cardinality, bucket/database counts, table/column counts, request sizes, and retention support peak load and growth?
3. **How much storage:** how do ingest volume, retention duration, compression, compaction, backups, and expiration translate into billable storage?
4. **What queries cost:** how do operation counts, result width, dashboard panels, task schedules, concurrency, and query windows impact cost and limits?
5. **How much data transfer:** what costs or latency arise from InfluxDB data out, cross-region traffic, NAT/PrivateLink, client egress, and replication/backup flows?

Never pick a Cloud tier solely by price per GB. A region near writers may be far from dashboards; wide-column/high-row queries can inflate data out; and aggressive dashboard refresh rates can multiply query operation counts many times over.

## 2. Distinguishing Cloud Products Before Comparing

The name InfluxDB Cloud spans different generations and service tiers. Regions, quotas, query languages, APIs, and billing models cannot be taken from one product and applied to another.

### 2.1. Product Identification Table

| Product | Platform | Deployment Characteristics | What to Evaluate |
|---|---|---|---|
| InfluxDB Cloud (TSM) | TSM engine, InfluxDB 2.x compatible | Multi-tenant hosted service, organizations/buckets, Flux and v2 APIs | Series cardinality, 5-minute quotas, Data In/Out, query counts, retention, and legacy regions |
| InfluxDB Cloud Serverless | InfluxDB 3 engine | Hosted serverless, SQL and InfluxQL; Flux is not officially supported/recommended | Available regions, Data In/Read quotas, partition/file limits, table/column limits, and pricing vectors |
| InfluxDB 3 Cloud | InfluxDB 3 engine | Fully managed, single-tenant service; instance runs in one provider and region; object storage in same region | Regions, availability zones, PrivateLink, customer-managed keys, and quotes per region/provider |
| InfluxDB Cloud Dedicated | InfluxDB 3 engine | Hosted cluster dedicated to a single tenant | Cluster size, ingest/query capacity, HA, regions, contracts, and quotes |
| Self-managed InfluxDB OSS / Enterprise | Depends on v1/v2/v3 generation | Organization owns compute, storage, networking, backups, HA, and operations | Total cost of infra + labor + support + DR; scaling capability and operational risk |

### 2.2. How to Identify the Exact Cloud Engine

Do not rely solely on hostnames or organization names. Open the Overview / version information page in the Admin UI to confirm the exact product/engine:

- If it shows **InfluxDB Cloud powered by TSM / Storage Engine Version 2**, use Cloud TSM documentation.
- If it shows **InfluxDB Cloud Serverless** or Cloud backed by InfluxDB 3, use Serverless documentation.
- If the instance displays Regions, Availability Zones, and InfluxDB 3 Cloud details, use the corresponding Cloud v3 docs.
- If the Admin UI manages a dedicated cluster, cluster ID, and single-tenant account, consult Cloud Dedicated documentation.

InfluxData maintains separate doc sets for Cloud TSM, Cloud Serverless, Cloud 3, and Cloud Dedicated. Before estimating costs, record the exact product name, engine, plan, and cluster URL. Never apply TSM quotas to v3.

### 2.3. Query Language Differences

| Product | Primary Query Languages | Migration Notes |
|---|---|---|
| Cloud TSM / InfluxDB 2.x | Flux; some compatibility APIs/queries by version | Flux tasks/dashboards are dependencies that must be inventoried |
| Cloud Serverless / InfluxDB 3 Cloud | SQL and InfluxQL | Flux is not officially supported or optimized for InfluxDB 3 |
| Cloud Dedicated | SQL and InfluxQL over Flight+gRPC; InfluxQL via HTTP compatibility API | Flux unsupported; v2-compatible write API does not imply full v2 query/task parity |
| OSS v1/v2 | InfluxQL or Flux per generation/config | Inventory active clients, queries, tasks, and APIs before migrating to Cloud |

A workload may succeed on write compatibility APIs while its queries or tasks fail. A PoC must validate writes, queries, retention, alerts/tasks, dashboards, and exports.

## 3. Choosing a Region: Latency, Data Residency, and Availability

### 3.1. Selection Criteria

Evaluate in order:

1. **Data residency / sovereignty:** are telemetry, metadata, backups, logs, and control-plane data legally permitted in that country/region?
2. **Write sources:** where are Telegraf agents, gateways, and applications located; can data be aggregated at the edge?
3. **Query consumers:** where do dashboards, alert evaluators, API consumers, and analysts run?
4. **Network latency:** RTT, packet loss, throughput, TLS handshakes, retries, and persistent connection behavior.
5. **Provider/networking:** AWS, Azure, or GCP; VPC/VNet, PrivateLink, NAT, peering, and corporate policies.
6. **Availability zones:** does the instance span one or multiple AZs; at which layer are failure domains and failover committed?
7. **Pricing and limits:** region/provider pricing, plan quotas, support tier, and contract terms.

Never pick a region simply because it is close to the database administrator. For telemetry, continuous writes from thousands of agents usually outweigh a handful of daily admin queries; for real-time dashboards, query paths to users matter too.

### 3.2. InfluxDB 3 Cloud Regions

InfluxDB 3 Cloud documentation currently lists the regions below. Availability evolves over time; re-verify on the Supported regions page and with InfluxData representatives before signing contracts.

| Geographic Area | AWS | Azure |
|---|---|---|
| North America | `us-east-1` Virginia; `us-east-2` Ohio; `us-west-2` Oregon; `ca-central-1` Montreal | `eastus` Virginia; `westus2` Washington; `canadacentral` Toronto |
| Europe | `eu-central-1` Frankfurt; `eu-north-1` Stockholm; `eu-west-1` Ireland; `eu-west-2` London; `eu-west-3` Paris | `germanywestcentral` Frankfurt; `swedencentral` Gävle; `westeurope` Netherlands; `uksouth` London; `francecentral` Paris |
| Asia-Pacific | `ap-northeast-1` Tokyo; `ap-northeast-2` Seoul; `ap-south-1` Mumbai; `ap-southeast-1` Singapore; `ap-southeast-2` Sydney | Not listed on the current published APAC list |

Each InfluxDB 3 Cloud instance runs in one cloud provider and one region. Object storage resides in the same region as the instance; data is stored in AWS S3 or Azure Blob Storage within InfluxData's cloud account. PrivateLink and customer-managed encryption keys may be available depending on provider and contract terms.

### 3.3. InfluxDB Cloud Serverless Regions

At the time of reference, the Cloud Serverless regions page lists only:

| Provider | Region | Cluster URL Prefix |
|---|---|---|
| AWS | US East | `us-east-1-1.aws.cloud2.influxdata.com` (Virginia, USA) |
| AWS | EU Frankfurt | `eu-central-1-1.aws.cloud2.influxdata.com` (Frankfurt, Germany) |

Documentation notes InfluxData is rolling out the v3 engine to additional providers/regions. Never assume Cloud Serverless offers Singapore or other regions just because InfluxDB 3 Cloud lists them. For APAC applications, measure RTT and throughput from source regions to the actual Serverless endpoint, then compare against Cloud 3, Cloud Dedicated, or self-managed options.

### 3.4. InfluxDB Cloud TSM Regions

The Cloud TSM page currently lists these endpoint groups:

| Provider | Region / Cluster URL Prefix |
|---|---|
| AWS | Oregon (`us-west-2-1`, `us-west-2-2`), Virginia (`us-east-1-1`), Frankfurt (`eu-central-1-1`) |
| GCP | Iowa (`us-central1-1`) |
| Azure | Amsterdam (`westeurope-1`), Virginia (`eastus-1`) |

Strings like `us-west-2-1` and `us-west-2-2` are cluster endpoint prefixes inside the Oregon region, not two different AWS regions. One region may host multiple clusters, each with its own URL. Always use your organization's exact URL; never guess hostnames or hard-code IP addresses, as backing IPs can change.

### 3.5. Cloud Dedicated Regions

Cloud Dedicated is a hosted cluster reserved for a single tenant. Migration docs currently list AWS US East (Virginia) and EU Frankfurt; security docs list AWS as supported while noting Azure/GCP as coming. Region/provider availability depends on contracts and roadmaps. Confirm live region availability with InfluxData Sales/Support before a PoC. Never apply Cloud 3 Cloud or Serverless region lists to Dedicated.

### 3.6. Regions and Availability Zones

A region is a geographic area; an Availability Zone (AZ) is an isolated failure domain inside a region. For InfluxDB 3 Cloud:

- Single-zone instances run components within one AZ; if that AZ fails, the instance becomes unavailable without cross-AZ failover.
- Multi-zone instances distribute components across multiple AZs, improving resilience to single-AZ outages.
- AWS/Azure SLAs cover underlying cloud infrastructure; they are not automatically InfluxDB Cloud's SLA.

Check Availability Zones in Instance Overview. If that field displays a dash, the instance is not pinned to specific AZs in the UI representation. For Dedicated, review its durability architecture and contract terms; never infer HA guarantees purely from the word "Dedicated."

### 3.7. Data Residency Is More Than Ingest Location

Before approving a region, obtain written vendor confirmation covering:

- Where do primary data, object storage, catalogs/metadata, and backups reside?
- Does cross-AZ replication remain within the same region?
- In which regions can support diagnostics, telemetry, audit logs, and control-plane metadata be processed?
- Is there cross-region disaster recovery or support access from other countries?
- How are data deletion/retention, backup expiration, and legal holds enforced?
- Which plans include DPAs, subprocessor lists, encryption, customer-managed keys, and private connectivity?

An instance's region alone does not prove all metadata, support diagnostics, or backup copies stay within that legal boundary. Include these questions in security and legal reviews.

InfluxDB 3 Cloud region docs currently note that new trial signups use AWS object storage in the United States. Never treat trial defaults as proof of production data residency; verify object-store placement for your exact account/plan before loading sensitive data.

### 3.8. Measuring Actual Latency

Measure from at least three vantage points: ingest sources, query consumers, and operator/admin networks. Always target official endpoints without pinning IPs:

~~~bash
curl -sS -o /dev/null \
  -w "code=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n" \
  https://<instance-host>/ping
~~~

Run repeatedly across peak and off-peak hours; record p50/p95/p99, packet loss, throughput, TLS handshake times, and query round-trips. `/ping` tests reachability and handshakes only—it does not measure write throughput or actual query latency. Follow up with representative payload and query workload tests.

## 4. Evaluating Quotas and Service Limits

Quotas may apply per organization, account, cluster, or plan. Distinguish:

- **Service quotas:** limits adjustable by plan or contract.
- **Global hard limits:** platform limits that do not increase automatically simply by upgrading plans.
- **Storage/schema limits:** table/column/bucket structural caps.
- **Per-query limits:** execution time, partition/file counts, or response sizes.
- **Concurrency/capacity:** concurrent workloads a cluster or tier sustains.

### 4.1. InfluxDB Cloud TSM: Common Plan Quotas

Current Cloud TSM docs publish the following organization-level quotas:

| Limit | Free Plan | Usage-Based Plan |
|---|---|---|
| Data In | 5 MB / 5 minutes | 300 MB / 5 minutes |
| Read payload | 300 MB / 5 minutes | 3 GB / 5 minutes |
| Series cardinality | 10,000 series | 1 million series |
| Buckets | 2 buckets (excluding `_monitoring`, `_tasks`) | Unlimited per plan quota |
| Dashboards | 5 | Unlimited per plan quota |
| Tasks | 5 | Unlimited per plan quota |
| Checks | 2 | Unlimited per plan quota |
| Notification rules | 2 | Unlimited per plan quota |
| Retention | 30 days | UI allows unlimited or up to 1 year; CLI allows custom retention per docs/plan |

These are Cloud TSM service quotas, not Cloud Serverless. Values may be adjusted per account; monitor Usage / Limit Events in your real organization.

Published Cloud TSM global limits include:

- HTTP write batch max 50 MB; max 250 MB decompressed.
- Max query processing time: 90 seconds.
- Total query execution time: 1,500 seconds per 30-second window.
- Max task processing time: 150 seconds; total task time: 1,500 seconds per 30-second window.
- Max delete request rate: 300 requests per 5 minutes.

### 4.2. InfluxDB Cloud Serverless: v3 Quotas and Limits

Current Serverless docs publish:

| Limit | Free Plan | Usage-Based Plan |
|---|---|---|
| Data In | 5 MB / 5 minutes | 300 MB / 5 minutes |
| Read payload | 300 MB / 5 minutes | 3 GB / 5 minutes |
| Partitions per query | 500 | 2,000 |
| Parquet files per query | 1,000 | 10,000 |
| Buckets | 2 (excluding `_monitoring`, `_tasks`) | Unlimited per plan quota |
| Retention | 30 days | UI allows unlimited or up to 1 year; CLI allows custom retention per docs/plan |
| Tables per database | 500 | 500 |
| Columns per table | 200 | 200 |

The storage-level limits of 500 tables/database and 200 columns/table apply to both Free and Usage-Based plans; upgrading plans does not raise schema limits automatically. Contact InfluxData if your schema requires more tables or columns.

Cloud Serverless global limits:

| Type | Published Limit |
|---|---|
| HTTP write batch | 50 MB per request |
| Decompressed write batch | 250 MB |
| Distinct partitions written per bucket | 5,000 distinct partitions / 15 minutes |
| Query processing time | 90 seconds |
| Total query time | 1,500 seconds / 30 seconds |
| Task processing time | 150 seconds |
| Total task time | 1,500 seconds / 30 seconds |

Cloud Serverless partitions data by day in its limits documentation. Long historical queries can exceed partition or Parquet-file limits even when each day holds little data.

### 4.3. Error Signals When Hitting Quotas

| Code / Signal | Common Meaning | Remediation |
|---|---|---|
| HTTP 413 | Write batch too large | Shrink batch size, check decompressed size, and retry safely |
| HTTP 429 + `Retry-After` | Exceeded write/read rate quota or delete limit | Honor `Retry-After`, throttle rate, use jitter/backoff, and inspect Usage/Limit Events |
| gRPC `ResourceExhausted` | Query exceeded partition or Parquet file limits | Narrow time range, chunk queries into windows, and reduce scanned files/partitions |
| `limited_write` | 5-minute Data In exceeded plan quota | Check bursts/backfills, normalized line protocol bytes, and output concurrency |
| `limited_query` | 5-minute Read payload exceeded plan quota | Trim response bytes, query count, or refresh frequency |
| `limited_query_time` | Aggregate query execution time exceeded limit | Optimize queries, lower concurrency, or split workloads |
| Table/column limit error | Schema exceeded 500 tables/database or 200 columns/table on Serverless | Audit measurement/table and field/tag schema before resuming ingest |

Never retry HTTP 429 in a tight loop. Honor `Retry-After`, apply exponential backoff with jitter, cap retries, and buffer upstream to prevent retry storms.

### 4.4. Cloud Dedicated and InfluxDB 3 Cloud

Do not apply Free/Usage-Based Serverless tables to Cloud Dedicated or InfluxDB 3 Cloud. Dedicated tiers are provisioned per cluster/account; capacity, node topology, concurrency, storage, support, and commercial limits must be confirmed in your proposal/contract. For InfluxDB 3 Cloud, region/provider pricing and limits vary; retrieve actual limits from the Admin UI, contract, or InfluxData.

Ask the vendor to specify:

- Ingest capacity in points/second, bytes/second, and burst durations.
- Query concurrency, query timeouts, and memory/resource policies.
- Storage quotas, retention, backups, and compaction policies.
- API batch sizes, rate limits, and retry semantics.
- Read replica/HA behavior, maintenance windows, and failover expectations.
- Overage policies, alert thresholds, and capacity expansion procedures.

## 5. Estimating Workloads Before Choosing a Plan

### 5.1. Gather Model Inputs

Never size from device count alone. Collect at minimum:

| Group | Metrics to Measure |
|---|---|
| Ingest | Source count, points/second, bytes/point, batch size, bursts, retries/backfills |
| Schema | Measurement/table count, tag keys, field keys, tag value counts, series cardinality |
| Retention | Raw retention, aggregate retention, historical imports, deletion policies |
| Query | Query operations/second, dashboard panels, refresh intervals, time ranges, concurrency |
| Response | Rows/query, columns/row, bytes/query, daily/monthly data out |
| Processing | Task/check/notification counts, schedules, task runtimes, retries |
| Availability | RTO, RPO, multi-AZ, backup/restore, maintenance windows |
| Network | Source regions, consumer regions, private paths, NAT/egress, cross-region flows |
| Growth | Growth in devices, points/second, schema cardinality, and query consumers |

Pull figures from production telemetry or a representative PoC. Where measurements are missing, state assumptions and uncertainty bands clearly rather than plugging in an arbitrary "standard" number.

### 5.2. Calculating Data In

Let:

- `N`: number of write sources.
- `f`: points per second per source.
- `b`: average normalized line protocol bytes per point.
- `T`: active seconds in the period.

Estimated ingested bytes:

\[
B_{in}=N \times f \times b \times T
\]

Convert to MB/GB matching your plan's billing units. Calculate separately for:

- Average rate.
- Peak rate within 5-minute windows.
- Reconnect/backfill bursts.
- Potential duplicate writes from retries.

Five-minute Cloud quotas can trip even when monthly averages look low. Larger batches lower per-request overhead while staying beneath global request caps; overly large batches raise latency, memory usage, and 413 risk.

### 5.3. Estimating Cardinality and Schema

In TSM, a series is defined by measurement plus tag value set. Cardinality rises when tag keys hold highly variable values or combine across many keys. For example, `device_id`, `request_id`, or `session_id` can generate millions of series if placed in tags.

To estimate:

1. Count distinct values per tag key.
2. Measure actual tag combinations observed rather than simply multiplying distinct counts if tags correlate.
3. Count series per measurement/database.
4. Track daily growth and spikes when onboarding sources.
5. Check whether each tag is actually filtered/grouped frequently enough to justify being a tag.

In InfluxDB 3, columnar storage handles cardinality differently than TSM and docs describe near-limitless/infinite series cardinality; that does not mean schema is unbounded. Serverless still caps table and column counts, and queries still face partition/file and resource limits.

### 5.4. Estimating Storage

Do not equate Data In with billable storage footprint. Storage depends on:

- Retention duration.
- Field, tag, and timestamp counts plus data distribution.
- Compression/encoding and data types.
- Duplicate writes, backfills, and data churn.
- Compaction, Parquet file layouts, and metadata.
- Backups/replication per product architecture.

In TSM, track actual storage via the Usage page and bucket retention. In InfluxDB 3, measure object/Parquet footprints or Cloud usage metrics. Run a PoC to determine real compression ratios; never assume every workload compresses identically.

### 5.5. Estimating Query Operations

Multi-panel dashboards generate multiple query operations. For instance:

\[
Q_{day}=D \times P \times \frac{86,400}{R}
\]

Where:

- `D`: concurrently open/refreshing dashboards.
- `P`: panels issuing queries per dashboard.
- `R`: refresh interval in seconds.

Add API clients, tasks, alert evaluations, notifications, Data Explorer, and ad-hoc analyst queries per your product's pricing definition. Verify exactly what counts as an operation; never assume one UI refresh equals a single query.

### 5.6. Estimating Data Out

\[
B_{out/day}=Q_{day}\times \overline{responseBytes}
\]

Measure real response sizes from representative queries. A query returning 20 columns and hundreds of thousands of rows can consume more data out than hundreds of queries returning a few rows. Narrowing projections, time ranges, row counts, and refresh rates cuts both query and data-out costs.

## 6. Understanding Pricing Vectors and Total Cost

### 6.1. Four Pricing Vectors of Cloud TSM and Cloud Serverless

Usage-Based plans for Cloud TSM and Cloud Serverless bill across four primary usage vectors:

| Pricing Vector | Unit | Description |
|---|---|---|
| Data In | MB | Normalized line protocol data written to the service |
| Query count | Operations | Each query operation counted per product definition |
| Storage | GB-hour | Stored data volume over the billing period |
| Data Out | GB | Total data returned by the service to satisfy queries; data transfer from InfluxDB to clients |

In Cloud TSM, billable operations can include queries, tasks, alerts, notifications, and Data Explorer; multi-cell dashboards can trigger multiple operations. In Cloud Serverless, every query operation—including external client queries—counts under the pricing vector. Documentation states failed operations do not count toward query count; still monitor errors because client retries raise load.

Annual plans may offer discounts over usage-based rates while measuring the same pricing vectors. Actual unit prices depend on product, region, provider, plan, and contract.

### 6.2. Cloud 3 and Cloud Dedicated

InfluxDB 3 Cloud docs note pricing varies by region and cloud provider and instruct contacting InfluxData for quotes. Cloud Dedicated is a single-tenant cluster; never apply Serverless or Cloud TSM unit rates to estimate Dedicated pricing.

Product naming note: InfluxDB 3 Cloud docs describe a fully managed, single-tenant service, while Cloud Dedicated maintains its own documentation and cluster administration workflows. During procurement, track the exact SKU, Admin UI, and quote being offered; never merge the two product names under one rate card.

For Cloud 3 / Dedicated, request itemized quotes separating:

- Cluster/service tier fees and provisioned capacity.
- Ingest throughput, query capacity/concurrency, and HA level.
- Storage, retention, backups, and replication.
- Data transfer/egress and private connectivity if applicable.
- Support tier, SLAs, overage rules, and scaling fees.
- Region/provider-specific fees or terms.

### 6.3. Cost Estimation Formula

For usage-vector-billed services, model total monthly cost as:

\[
C_{month} =
V_{in}P_{in}+
Q P_q+
H_{storage}P_s+
V_{out}P_{out}+
C_{network}+C_{optional}
\]

Where:

- `V_in`: monthly Data In, in MB or billing units.
- `Q`: billable query operations.
- `H_storage`: total monthly storage GB-hours.
- `V_out`: total GB of query response data returned to clients.
- `P_in`, `P_q`, `P_s`, `P_out`: corresponding unit prices from your rate card/contract.
- `C_network`: cloud-provider or internal network costs incurred by your workload, if applicable.
- `C_optional`: support, private connectivity, add-ons, or other service fees.

Never plug guessed numbers in as official InfluxData rates. Without a quote, keep unit prices symbolic to compare scenarios; use real volumes from PoCs and Usage pages.

### 6.4. Distinguishing Data In from Data Out

**Data In** is the normalized line protocol size prior to ingestion—not necessarily compressed file sizes or raw wire bytes. Never use gzipped request sizes for Data In if pricing docs define it on normalized uncompressed line protocol.

**Data Out** is total response bytes returned to clients. It spikes sharply when:

- Dashboards return more rows or fields than required.
- Queries lack time predicates or use overly broad ranges.
- Many dashboards/clients refresh simultaneously.
- Applications export raw samples instead of per-minute/per-hour aggregates.
- Alerts/tasks pull large datasets or run too frequently.

### 6.5. Storage GB-Hours and Retention

When storage grows linearly, GB-hours accumulate over time; do not simply multiply month-end volume by the unit rate if billed per GB-hour. Estimate via the time integral of stored volume or inspect actual usage graphs.

Retention expiration does not always free physical storage immediately:

- Cloud TSM runs hourly retention enforcement marking expired points (tombstones); data disappears from query results yet can remain on disk until the next compaction.
- InfluxDB 3 Core enforces retention at query time; expired points become unqueryable yet remain in storage until retention/garbage collection cleans them up.
- Cloud Serverless filters expired points out at query time. Current docs note Parquet files containing only expired data are retained for at least 100 days for disaster recovery before permanent deletion.
- Cloud Dedicated also enforces retention at query time and periodically deletes Parquet files containing only expired data; verify exact cluster/contract policies.

Consequently, lowering retention may not immediately drop storage graphs. While expired files await cleanup, billed storage may not decrease right away. Cross-check Usage graphs, compaction/GC cycles, and billing periods before assuming retention is broken.

## 7. Worked Sizing Example

This example shows how to translate business requirements into Data In, quota windows, query counts, and Data Out. Numbers are hypothetical for calculation practice, not InfluxData benchmarks or pricing.

### 7.1. Workload Assumptions

A telemetry system has:

- 20,000 devices.
- Each device writes 1 point every 10 seconds.
- Each point averages 120 bytes of normalized line protocol.
- 30 days raw retention.
- 40 concurrently active dashboards.
- Each dashboard has 6 query panels refreshing every 30 seconds.
- Each panel averages 200 KB per response.

### 7.2. Calculate Data In

Points per second:

\[
20,000 \times \frac{1}{10}=2,000\text{ points/s}
\]

Bytes per second:

\[
2,000 \times 120=240,000\text{ bytes/s}
\]

Approximate Data In:

| Interval | Uncompressed Data In |
|---|---:|
| 5 minutes | 72 MB |
| 1 hour | 864 MB |
| 1 day | 20,736 MB ≈ 20.7 GB |
| 30 days | 622,080 MB ≈ 622 GB |

At steady state, 72 MB/5 min exceeds the Free Plan 5 MB/5 min quota while staying below the Usage-Based 300 MB/5 min quota for Cloud TSM/Serverless. However, reconnects or backfills can pack hours of data into short windows; measure peaks rather than averages alone.

30 days yields roughly 622 GB of line protocol input under these assumptions. This is not the final billable storage footprint: measure compression, metadata, compaction, and retention footprints on the actual engine.

### 7.3. Calculate Query Operations and Data Out

Each refresh generates:

\[
40\text{ dashboards} \times 6\text{ panels}=240\text{ query operations}
\]

Refreshes per day:

\[
\frac{86,400}{30}=2,880
\]

Daily query operations:

\[
240 \times 2,880=691,200
\]

Daily Data Out:

\[
691,200 \times 200\text{ KB} \approx 138.2\text{ GB}
\]

If evenly distributed, average Data Out is roughly 480 MB per 5 minutes. That exceeds the Free Plan 300 MB/5 min read quota while sitting below the Usage-Based 3 GB/5 min quota. Synchronized refreshes can produce much higher spikes; measure peaks against real quota windows.

### 7.4. Check Query Partitions

If a query scans three years of daily partitions, it may touch roughly 1,095 partitions before actual pruning/filtering. That exceeds Free Serverless's 500 partitions/query limit while sitting below Usage-Based's 2,000; Parquet file count can still act as a separate limit.

### 7.5. Cost-Reduction Levers in This Example

- Increase refresh interval from 30s to 60s if dashboard SLAs permit: cuts query counts and Data Out nearly in half.
- Query 1-minute aggregates for long-term dashboards; reserve raw data for short windows.
- Project only needed columns/fields instead of pulling full schemas per panel.
- Share caches or query results in the dashboard/API tier where appropriate.
- Separate real-time operational dashboards from historical reporting.
- Restrict default time ranges and require users to expand windows intentionally.

Never reduce sampling rates or retention automatically if doing so loses data needed for investigations, audits, or business compliance.

## 8. Optimizing Storage, Query, and Data Transfer Costs

### 8.1. Optimizing Storage

1. Align raw retention with investigative needs and SLAs; create downsampled/aggregated tiers for long-term history.
2. Avoid storing duplicate raw copies across multiple buckets/databases without clear justification.
3. Curb schema churn and unused fields/tags.
4. Measure compression on representative data; track raw input separately from physical storage.
5. Account for backups, replicas, and cross-region copies separately from primary storage.
6. Monitor daily storage growth, not just current usage totals.

In InfluxDB 3, Parquet is the engine's persistence format and compaction merges/optimizes files. Many small files, poor partition layouts, or wide query ranges increase scanned file counts and processing costs.

### 8.2. Optimizing Query Count

- Do not refresh dashboards faster than viewer SLAs require.
- Consolidate duplicate panel queries; share aggregates or query results where supported.
- Check how many operations each UI cell/panel actually fires.
- Schedule tasks/checks according to required data freshness.
- Avoid scheduling heavy historical tasks during peak ingest windows.
- Track query counts by dashboard, API client, user, and time of day.

### 8.3. Optimizing Query Bytes

- Use explicit time predicates so partition pruning works.
- Select exact columns; avoid `SELECT *` in dashboards.
- Aggregate/downsample server-side when only trends or percentiles are needed.
- Use `LIMIT` and pagination for drill-down views.
- Never return raw samples when the UI displays only windowed min/avg/max.
- Benchmark queries at production-like time ranges and cardinality.

### 8.4. Optimizing Data In and Write Batches

- Batch writes sensibly to cut HTTP overhead while staying below request caps.
- Reuse connections/clients and retry using backoff with jitter.
- Avoid sending redundant tag keys/fields unnecessarily.
- Match timestamp precision to source accuracy; do not send nanoseconds if sources only measure seconds.
- Avoid replaying backlogs from all edge agents simultaneously.
- Instrument bytes written, points written, HTTP statuses, retries, queues, and drops.

### 8.5. Optimizing Data Transfer

- Place query consumers and dashboards near the database region if SLAs allow.
- Evaluate private connectivity/peering where appropriate, factoring in endpoint, data-processing, and operational fees.
- Avoid exporting full history across WAN; aggregate in-database or batch transfers.
- Compress payloads where supported by APIs/clients and distinguish wire bytes from billing-defined Data In/Data Out.
- Use regional collectors/edge buffers to batch before sending to Cloud.
- Avoid having multiple dashboards/services repeatedly pull identical datasets.

## 9. Evaluating Data Transfer and Network Costs

### 9.1. Flows to Map

| Flow | Examples | Cost / Latency Components |
|---|---|---|
| Source → InfluxDB | Telegraf, sensor gateways, app writes | Internet/VPN/private link, NAT, TLS, retries, Data In quota |
| InfluxDB → Query client | Dashboards, APIs, notebooks, exports | Data Out pricing vector, client egress/ingress, response latency |
| Region A → Region B | Apps, ETL, data warehouses, DR | Cross-region transfer, network egress, RTT |
| Cloud → Object storage | InfluxDB 3 persistence/compaction | Provider-managed path; verify product and contract |
| Cloud → Backup/analytics | Customer-run exports or backups | Data Out, provider egress, target storage, ETL compute |
| Telegraf → proxy → Cloud | Egress via NAT/proxy | NAT gateway, proxy capacity, TLS inspection, network hops |

### 9.2. Distinguishing InfluxData Data Out from Cloud-Provider Egress

InfluxDB's Data Out pricing vector measures bytes returned from queries. Cloud providers may bill additional network charges on customer workloads, such as:

- NAT gateway hourly and per-GB processing charges.
- Internet egress from customer VPCs/VNets or compute workloads.
- Cross-region transfers to apps, ETL, backups, or warehouses.
- PrivateLink/Private Endpoint hourly and data-processing fees.
- VPN, interconnect, peering, or firewall appliance throughput.

Do not assume InfluxDB Data Out covers all AWS/Azure network bills—nor double-count the same bytes if your provider contract covers a segment. Clarify who bills each leg and measure flows accurately.

### 9.3. The Closest Region Is Not Always the Cheapest

A region near writers can carry higher provider/plan rates while most queries run from another region. Compare at least:

- Ingest bytes and write request rates.
- Returned query bytes by consumer region.
- Query counts and refresh intervals.
- Bidirectional cross-region traffic.
- Private connectivity/NAT fees.
- p95/p99 latency and data residency rules.

Optimize total cost across the entire data flow rather than geography alone.

## 10. Comparing Cloud, Dedicated, and Self-Managed

### 10.1. Selection Matrix by Requirement

| Primary Requirement | Evaluation Path | What Must Be Verified |
|---|---|---|
| Small, variable workload needing quick start | Cloud Serverless | Regions, 5-minute quotas, partition/file limits, query language |
| Need v3 engine and published APAC region | InfluxDB 3 Cloud | Specific region, AZs, provider, quote, private connectivity |
| Large, steady workload needing dedicated cluster | Cloud Dedicated | Cluster sizing, ingest/query nodes, HA, region, SLA, contract |
| Existing v2 Flux, tasks, and dashboards | Cloud TSM | Current compatibility, cardinality, legacy regions, migration plan |
| Need full infrastructure/data placement control | Self-managed InfluxDB Enterprise or OSS | Compute/storage/network TCO, HA, backups, patching, on-call, DR |

This is a screening matrix, not an automated decision rule. Shortlist two or three candidates and benchmark the same PoC workload on each.

### 10.2. Cloud Serverless Trade-offs

Advantages:

- Zero management of nodes, cluster topology, compaction, or storage infra.
- Usage-based pricing fits experiments or workloads lacking baselines.
- InfluxDB 3 supports SQL and InfluxQL; series cardinality is not bounded like TSM.

Items to verify:

- Current region list is narrower than InfluxDB 3 Cloud; unsuitable if residency/latency misses targets.
- Five-minute quotas and partition/file limits can constrain bursts/backfills or long historical scans.
- Serverless still enforces 500 tables/database and 200 columns/table.
- Flux is not officially supported/recommended on v3; Flux queries/tasks must be rewritten.

### 10.3. InfluxDB 3 Cloud Trade-offs

Each instance runs in one provider and region, with object storage in that same region. The published region list is broader than Serverless, including Singapore on AWS. Instances can deploy single-zone or multi-zone depending on configuration.

Verify:

- Pricing by region/provider and plan.
- Single-zone vs. multi-zone and AZ failure behavior.
- Availability of PrivateLink and customer-managed keys for your region/contract.
- Storage, retention, backup, and SLA terms in your quote.
- API/query compatibility and instance-specific limits.

### 10.4. Cloud Dedicated Trade-offs

Cloud Dedicated provides a single-tenant InfluxDB 3 cluster. It uses dedicated cluster topology and management—not simply a Serverless org with raised quotas. InfluxDB 3 Dedicated provides multi-AZ storage durability/replication within the region and automated backups per product docs.

Verify in return:

- Minimum cluster size and node capacities.
- How ingest and query nodes scale as load grows.
- HA/failover and maintenance behavior.
- Actual provisioned regions and cross-region DR procedures.
- Fixed commitments, storage, transfer, support, and overage fees.

Never assume "Dedicated" implies cross-region failover. Multi-AZ replication within one region does not replace cross-region DR.

### 10.5. Self-Managed: Compare Using TCO

For self-managed OSS/Enterprise, include all costs:

- Compute/VM/Kubernetes nodes, memory, CPU, and autoscaling.
- Block/object storage, IOPS/throughput, snapshots, and backups.
- Network egress, load balancers, NAT, peering, and cross-region replication.
- HA, replicas, monitoring, alerting, patching, upgrades, and security.
- Engineering hours for on-call, capacity planning, incident response, and DR drills.
- Enterprise licensing/support contracts if used.

Never compare a Cloud invoice solely against raw self-hosted VM prices. Factor in engineering time and downtime/data-loss risk.

## 11. PoC Process and Quantitative Evaluation

### 11.1. Lock Acceptance Criteria Before Provisioning

Document acceptance criteria by category:

| Category | Example Criteria |
|---|---|
| Region | Approved provider/region, residency cleared, RTT p95 below threshold |
| Ingest | Sustained points/s, peak bytes/5 min, zero drops during test |
| Query | p95/p99 for dashboards, last-value, aggregates, and historical scans |
| Scale | Concurrent clients, bursts, reconnects, and backfills |
| Storage | Compression/footprint, retention, compaction, and growth |
| Cost | Data In, query count, storage GB-hours, Data Out, network egress |
| Reliability | AZ/failover behavior, RTO/RPO, backup/restore, support response |
| Compatibility | Write APIs, query languages, client libraries, tasks, alerts, dashboards |

### 11.2. PoC Data Must Be Representative

Do not just send a tiny sample line protocol snippet. Prepare:

- Data matching production tag/field key counts and tag value distributions.
- Near-production cardinality, including high-distinct-count tags.
- Realistic timestamps, out-of-order arrivals, duplicates/retries, and historical backfills if applicable.
- Agent fleet batch sizes, compression, and write intervals.
- Representative query mix: last-value, time-window aggregates, group-by tags, dashboard panels, and historical ranges.
- Realistic response sizes; track row counts, columns, and bytes.

Anonymize sensitive values while preserving statistical distributions so benchmark findings stay valid.

### 11.3. Test Scenarios

1. **Baseline:** write steadily at average rate for at least one representative cycle.
2. **Peak:** ramp up to projected peak points/s and bytes/5 min.
3. **Reconnect:** drop network cleanly, restore, and measure backlog/retries.
4. **Backfill:** send historical batches within limits; watch 429/413/partition caps.
5. **Query concurrency:** run concurrent dashboards/API clients on matching refresh schedules.
6. **Historical scan:** execute long-range queries and verify partition/file limits, query duration, and Data Out.
7. **Retention:** observe query visibility and physical storage after data expires.
8. **Network:** measure RTT, throughput, packet loss, DNS/TLS, and egress from source/query regions.
9. **Failure:** where plans/contracts allow, verify AZ/node failover, RTO/RPO, and data continuity.
10. **Cost review:** pull Usage pages, billing exports, or vendor reports and reconcile against your model.

Never run destructive tests on live production. Failure injection belongs strictly in PoC/staging with approved scope, timing, and rollback.

### 11.4. Recording Results

For every test, capture:

- Region/provider/product/plan/cluster ID.
- UTC timestamps, version/engine, and configuration.
- Input points/s, normalized bytes, batch size, and error rates.
- Query operation counts, concurrency, p50/p95/p99, rows, and response bytes.
- Storage usage over time and retention settings.
- Network bytes/RTT/egress across every leg.
- Limit Events, HTTP 413/429, gRPC ResourceExhausted, and Retry-After headers.
- Actual billed cost or corresponding quote for the workload.

Compare identical workloads, durations, and acceptance criteria. Never compare a Free Serverless instance against a production Dedicated cluster on raw dollar price alone when capacity and usage differ.

## 12. Cloud Approval and Cost Operations Checklist

### 12.1. Before Signing Contracts

- [ ] Identified exact product: Cloud TSM, Cloud Serverless, InfluxDB 3 Cloud, or Cloud Dedicated.
- [ ] Confirmed engine/version, query language, and API compatibility.
- [ ] Confirmed region/provider in writing; verified data residency compliance.
- [ ] Confirmed single-zone vs. multi-zone, replication, backups, and DR.
- [ ] Obtained rate cards per region/provider and usage vector or cluster tier.
- [ ] Confirmed service quotas, global hard limits, overage behavior, and quota increase paths.
- [ ] Confirmed retention, physical deletion timing, backup expiry, and storage measurement.
- [ ] Confirmed Data Out, network egress, PrivateLink/NAT, and cross-region fees.
- [ ] Confirmed SLAs, support tiers, maintenance windows, and incident escalation.
- [ ] Executed a PoC using representative data, query mix, and peak load.

### 12.2. Post-Production Operations

- [ ] Configured budget/usage alerts for Data In, query count, storage, and Data Out.
- [ ] Monitored Limit Events, HTTP 413/429, Retry-After, and query ResourceExhausted errors.
- [ ] Tracked bytes/5 minutes rather than daily/monthly averages alone.
- [ ] Tracked storage growth, retention enforcement, compaction, and backups.
- [ ] Tracked query counts per dashboard/panel/client and refresh interval.
- [ ] Tracked Data Out per consumer, region, and response size.
- [ ] Tracked cross-region transfers, NAT/PrivateLink, and provider egress.
- [ ] Set early alerts before quotas or budgets saturate.
- [ ] Audited invoices/Usage periodically against PoC forecasts.
- [ ] Re-evaluated regions and capacity as data sources or users grow.

## 13. Questions to Send InfluxData Sales/Support

When requesting quotes or architectural validation, send a summary containing:

1. Desired product/engine and region/provider.
2. Average and peak points/s; normalized line protocol bytes/5 minutes and batch size.
3. Cardinality/table/column profile and schema growth.
4. Raw/aggregate retention, projected storage volume, and historical backfills.
5. Query count/second, concurrency, time ranges, and response bytes/query.
6. Daily/monthly Data Out and consumer regions.
7. Multi-AZ, RTO/RPO, backup, restore, and cross-region DR requirements.
8. PrivateLink, customer-managed keys, encryption, DPA, and residency requirements.
9. Quotas, hard limits, overage rules, burst policies, and SLAs.
10. Itemized pricing separating storage, ingest, queries, data out, cluster capacity, support, and networking.

Ask the vendor to distinguish adjustable quotas from global hard limits and clarify overage behavior. Archive quotes alongside assumptions; update the model before expanding capacity whenever workloads change.

## 14. Official References

1. [InfluxDB 3 Cloud supported regions](https://docs.influxdata.com/influxdb3/cloud/reference/regions/).
2. [InfluxDB 3 Cloud supported providers, object storage and pricing](https://docs.influxdata.com/influxdb3/cloud/reference/cloud-providers/).
3. [InfluxDB 3 Cloud availability zones](https://docs.influxdata.com/influxdb3/cloud/admin/availability-zones/).
4. [InfluxDB Cloud Serverless regions](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/regions/).
5. [InfluxDB Cloud TSM regions](https://docs.influxdata.com/influxdb/cloud/reference/regions/).
6. [InfluxDB Cloud TSM pricing plans](https://docs.influxdata.com/influxdb/cloud/account-management/pricing-plans/).
7. [InfluxDB Cloud TSM limits and adjustable quotas](https://docs.influxdata.com/influxdb/cloud/account-management/limits/).
8. [InfluxDB Cloud TSM data usage](https://docs.influxdata.com/influxdb/cloud/account-management/data-usage/).
9. [InfluxDB Cloud Serverless pricing plans](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/pricing-plans/).
10. [InfluxDB Cloud Serverless limits and adjustable quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
11. [InfluxDB Cloud Serverless data usage](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/data-usage/).
12. [InfluxDB Cloud Serverless query data](https://docs.influxdata.com/influxdb3/cloud-serverless/get-started/query/).
13. [InfluxDB Cloud Serverless retention](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/internals/data-retention/).
14. [InfluxDB 3 Core retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
15. [InfluxDB Cloud Dedicated overview](https://docs.influxdata.com/influxdb3/cloud-dedicated/).
16. [InfluxDB Cloud Dedicated internals and durability](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/).
17. [InfluxDB Cloud Dedicated security and cloud infrastructure](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/security/).
18. [InfluxDB Cloud Dedicated migration and region availability](https://docs.influxdata.com/influxdb3/cloud-dedicated/guides/migrate-data/).
19. [InfluxDB 3 Enterprise object storage requirements](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/).
20. [InfluxDB 3 Enterprise clustering and scaling](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/).
21. [InfluxDB 3 Enterprise configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/).
22. [InfluxDB Cloud TSM data retention](https://docs.influxdata.com/influxdb/cloud/reference/internals/data-retention/).
23. [InfluxDB Cloud Dedicated security and supported providers](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/security/).

**Closing principle:** Approve a Cloud option only after verifying the exact engine, region, quotas, and pricing model; measuring Data In, storage GB-hours, query operations, Data Out, and network transfers with a representative workload; and confirming suitable retention, HA, backup, and DR designs. Published region lists, pricing, and limits must always be re-verified against current documentation and quotes before signing or scaling production.
