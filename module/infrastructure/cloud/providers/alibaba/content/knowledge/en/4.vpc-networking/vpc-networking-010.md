# VPC Flow Logs and Connection Flow Analysis

In Alibaba Cloud, an application running on **Elastic Compute Service (ECS)** can encounter connection failures to a database, downstream service, the Internet, or a data center system. When calls time out, simply inspecting VPC settings, route tables, and security groups is often not enough to tell **whether traffic actually reached the target host's network, whether it was allowed or rejected, and when it occurred**. **VPC Flow Log** captures metadata of network traffic entering and leaving **Elastic Network Interfaces (ENIs)**, enabling flow analysis by IP, port, protocol, traffic direction, and network policy action.

This lesson belongs to the **VPC Networking Fundamentals** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners are building and operating applications on Alibaba Cloud—from accounts/RAM, VPC/ECS/OSS, and databases to containers, serverless, monitoring, and cost control. The running exercise investigates a backend ECS unable to connect to an internal service. Along the way, learners design an appropriate capture scope, deliver logs to **Simple Log Service (SLS)**, read records, and test network hypotheses with evidence.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Explain that VPC Flow Log operates at the ENI level and **differs from packet capture, application logs, Access Logs, ActionTrail, and CloudMonitor**.
2. Choose collection scopes at the **ENI, vSwitch, or VPC** level, aggregation intervals, traffic types, and SLS destinations.
3. Read the fields of a flow record: **5-tuple**, `direction`, `action`, `packets`, `bytes`, `start/end`, `log-status`, and `tcp-flags`.
4. Write SLS queries to find rejected flows, source IPs, destination ports, and high-traffic connections.
5. Use flow logs alongside route tables, security groups, network ACLs, NAT, DNS, and application logs to investigate timeouts.
6. Recognize limits regarding **latency, aggregation, unrecorded traffic, completeness, and cost**, and design appropriate security/retention controls.

## 2. Observing the VPC Network from the Right Point

### 2.1. ENI Is the Anchor of Flow Logs

In Alibaba Cloud, a VPC is a region-isolated logical network. **vSwitches** partition the VPC into zone-bound subnets; **ENIs** attach compute resources to the network. An ECS may have one or more ENIs, each with its own private addresses and network settings.

**VPC Flow Log records metadata of traffic entering and leaving ENIs** within the configured scope. It does not generate one record per packet; instead, the system **aggregates packets belonging to the same flow** within a collection window (*aggregation/capture window*).

A single business API call can generate multiple network-layer flows: DNS queries, TCP/TLS handshakes, service calls, database queries, replies, retries, and calls to services outside the VPC. Therefore, **one flow log record** cannot be treated as equivalent to **one HTTP request**.

~~~mermaid
flowchart LR
    U["Client / External system"] --> GW["Internet / VPN / CEN / NAT"]
    subgraph VPC["VPC: 10.20.0.0/16"]
      direction LR
      VS["vSwitch: 10.20.1.0/24"]
      ENI["ECS ENI"]
      APP["ECS Application"]
      DB["Data service / another backend"]
      VS --> ENI --> APP --> DB
    end
    GW --> VS
    ENI -. "flow metadata: 5-tuple, action, bytes..." .-> FLOW["VPC Flow Log"]
    FLOW --> SLS["SLS Project / Logstore"]
    SLS --> Q["Queries, dashboards, alerts"]
~~~

*Conceptual diagram:* actual paths depend on routes, NAT, EIPs, load balancers, and service types. A single ENI flow log does not automatically draw the full network topology; cross-reference resource IDs and network configs to determine paths.

### 2.2. ENI, vSwitch, and VPC Scopes

| Selected Resource Type | Collection Scope | Pros | Notes |
|---|---|---|---|
| **ENI** | Traffic into/out of one specific ENI | Focuses investigation on one ECS/service; limits log volume | May miss other ENIs and newly created workloads |
| **vSwitch** | ENIs in the selected vSwitch, including future ENIs | Observes a subnet / workload group | Verify the vSwitch belongs to the right zone and VPC |
| **VPC** | All ENIs in the VPC, including future ENIs | Full view of interactions inside the VPC | High record volume; requires filtering and cost estimation |

For example, an ECS times out calling another backend over private IP. First fetch the **source ECS's ENI ID and destination ENI/address**, and pick the ENI scope to investigate; if the issue involves multiple hosts in a vSwitch or the culprit host is unknown, widen the scope.

**Do not confuse resource type with traffic type.** Capturing the whole VPC while choosing **Rejected** only still will not show `ACCEPT` flows. Conversely, capturing both `Accepted` and `Rejected` on one ENI still observes only traffic touching that ENI.

## 3. What Does Flow Log Record, and What Does It Miss?

Each record represents one **5-tuple network flow** within a capture window, tied to an ENI. The five standard flow components are:

| Component | Log Field | Example |
|---|---|---|
| Source IP | `srcaddr` | `10.20.1.12` |
| Source port | `srcport` | `53420` |
| Destination IP | `dstaddr` | `10.20.2.25` |
| Destination port | `dstport` | `5432` |
| IP protocol | `protocol` | `6` = TCP; `17` = UDP; `1` = ICMP |

Accompanying fields provide flow context:

| Field | Interpretation During Analysis |
|---|---|
| `eni-id` | ENI whose traffic is logged; maps to ECS/container networking when present |
| `vm-id` | ECS instance attached to the ENI, if applicable |
| `vpc-id`, `vswitch-id` | VPC/vSwitch containing the ENI |
| `account-id` | Account owning the resource |
| `region` | Region of the log source when included in the capture format |
| `direction` | `in`: traffic entering the ENI; `out`: traffic leaving the ENI |
| `action` | `ACCEPT`: permitted by security groups/network ACLs; `REJECT`: denied by those mechanisms |
| `packets`, `bytes` | Total packets and bytes aggregated in the flow |
| `start`, `end` | Unix timestamps for the start and end of the flow/capture window |
| `tcp-flags` | Bitwise OR aggregate of supported TCP flags |
| `log-status` | `OK`, `NODATA`, or `SKIPDATA` |
| `traffic_path` | Scenario/traffic path identifier code if recorded |

**Important:** `action: ACCEPT` does not prove the application established a TCP connection or received HTTP 200. It only states that the recorded traffic **passed security group/network ACL checks in the observed context**. The connection can still fail due to no listening service, missing return routes, DNS, MTU, TLS, OS firewalls, app errors, or timeouts.

Likewise, `action: REJECT` does not tell you **exactly which security group rule or network ACL rule** blocked it. To find the exact cause, inspect the policies/rules active at the time of the event along with configuration history if available.

### 3.1. Aggregation Interval

Alibaba Cloud supports configurable aggregation windows of **1, 5, or 10 minutes**; **10 minutes is the default** per VPC Flow Log documentation updated October 26, 2026. A single one-hour connection may produce roughly 60 records with a 1-minute window or roughly 6 records with a 10-minute window, assuming flow and capture remain unchanged.

| Aggregation Window | Best Suited For | Trade-off |
|---|---|---|
| **1 minute** | Investigating brief incidents, viewing granular trends | Generates more records, raising log volume and cost |
| **5 minutes** | Balanced operational monitoring | Moderate granularity and volume |
| **10 minutes** | Long-term tracking, steady traffic | Harder to pinpoint short spikes; slower feedback |

`start` is typically when the first packet is seen in the window; `end` is the window end for long-lived connections or when a short connection ends. **Do not use `end-start` of a record to deduce exact HTTP request processing latency.**

**Delivery latency:** beyond the aggregation window, there is processing and delivery time into SLS. For a newly created ENI, initial collection can experience delay (docs note typically under 10 minutes). Therefore, an empty search result immediately after a test does not prove zero traffic occurred.

### 3.2. Metadata, Not Payload

Flow logs **do not contain HTTP request/response bodies, SQL queries, TLS certificates, or packet payloads**. Nor are they full packet captures showing every TCP handshake step. To inspect application payloads, use application/gateway logs; to analyze packets, use packet capture tools or **Traffic Mirroring** if allowed in your environment.

Flow logs do not capture multicast traffic under current limits. Certain paths or resource types also have capture restrictions; for example, docs note lack of capture support for traffic from an **Internet-facing Classic Load Balancer (CLB) to the Internet**. Check support by resource, region, and path when designing observability.

## 4. Reading Flow Log Records

### 4.1. Example of Permitted Traffic

A client at `10.20.1.12` calls PostgreSQL at `10.20.2.25:5432` over TCP. The *abbreviated illustrative* flow log below is recorded at the database host's ENI (hypothetical IDs):

~~~json
{
  "account-id": "1234567890123456",
  "vpc-id": "vpc-example",
  "vswitch-id": "vsw-db-example",
  "eni-id": "eni-db-example",
  "vm-id": "i-db-example",
  "srcaddr": "10.20.1.12",
  "srcport": "53420",
  "dstaddr": "10.20.2.25",
  "dstport": "5432",
  "protocol": "6",
  "direction": "in",
  "action": "ACCEPT",
  "packets": "18",
  "bytes": "10364",
  "start": "1700000000",
  "end": "1700000060",
  "log-status": "OK"
}
~~~

Read this record in sequence: **which ENI**, **inbound or outbound**, **who called whom**, **which port/protocol**, **was it allowed**, **how many packets/bytes**, and **during which window**. If the app still times out, the data above does not yet prove an SQL issue; compare the return direction and database logs.

### 4.2. Example of Rejected Traffic

Suppose client `10.20.1.12` calls database `10.20.2.25:5432`, yet security group/network ACL rules disallow it. Abbreviated record:

~~~json
{
  "eni-id": "eni-db-example",
  "srcaddr": "10.20.1.12",
  "srcport": "53420",
  "dstaddr": "10.20.2.25",
  "dstport": "5432",
  "protocol": "6",
  "direction": "in",
  "action": "REJECT",
  "packets": "3",
  "bytes": "180",
  "log-status": "OK"
}
~~~

This is **evidence of traffic rejection** at the observed ENI. To fix it, inspect layer by layer: security group rules bound to the target ENI/host, network ACLs bound to the vSwitch, post-NAT source IP if applicable, routes, and application requirements. Never open port `5432` to the entire Internet just to make a command succeed.

### 4.3. Recording Statuses to Distinguish

| `log-status` | Meaning | Accurate Interpretation |
|---|---|---|
| **OK** | Flow record captured normally | Safe to analyze `action`, 5-tuple, bytes/packets per present fields |
| **NODATA** | No traffic traversed the ENI in the capture window | Could be idle environment or no traffic sent; does not automatically imply a firewall block |
| **SKIPDATA** | Some records were skipped | Counts may be incomplete, especially under high traffic; do not treat as exact totals |

Inapplicable fields may hold `-`. Always filter `log-status:OK` and validate data types before summing bytes/packets; otherwise aggregations can be skewed or fail type casting.

### 4.4. Direction Does Not Mean Application Client/Server Role

- `in` means packets **entered the logged ENI**.
- `out` means packets **left the logged ENI**.

A client → server request may appear as **`out` on the client ENI** and **`in` on the server ENI**, with the reply reversing directions. Record counts do not necessarily match 1:1 due to capture scope, aggregation, NAT translation, skipped logs, and platform behavior.

### 4.5. TCP Flags Are Aggregated Data

`tcp-flags` can combine bits for SYN (`2`), FIN (`1`), RST (`4`), SYN-ACK (`18`), and other supported log flags. Within a window, values are **OR'd** across multiple packets. For example, seeing `18` does not mean there was *only* a single SYN-ACK packet; it can be an aggregated bitwise result. Never use flow logs in place of packet capture when packet ordering or detailed TCP handshake analysis is required.

## 5. Creating a VPC Flow Log and Delivering to SLS

### 5.1. Preparing Resources and Access Permissions

Before enabling capture:

1. Identify **account**, **region**, and target VPC/vSwitch/ENI; record exact resource IDs.
2. Decide the goal: active incident investigation vs. long-term monitoring. Derive scope, traffic type, and aggregation interval from that goal.
3. Verify costs, VPC/SLS admin permissions, retention, and organizational approval steps.
4. **Activate VPC Flow Log** if not yet activated. On first use, you may need to click **Activate Now**.
5. Click **Authorize Now** to let VPC write logs to SLS; Alibaba Cloud uses the default RAM role **`AliyunVPCLogArchiveRole`** and policy **`AliyunVPCLogArchiveRolePolicy`**.
6. Activate **Simple Log Service**, and prepare an SLS Project and Logstore in the matching environment/region.

The role allowing **VPC to deliver logs to SLS** is distinct from roles used by ECS/ACK applications. Grant operators only necessary permissions to create, view, or manage flow logs; avoid high-privilege accounts for routine log reading.

### 5.2. Configuring in the Console

Under **VPC Console → Flow Logs / Flow Log → Create a flow log** (menu labels may vary), configure:

| Field | Lab Example | Rationale |
|---|---|---|
| Region | Singapore (`ap-southeast-1`) if resources reside there | Matches the ENI/VPC region |
| Resource Type | `ENI` | Focuses on one failing host |
| Resource Instance | `eni-db-example` | Binds log to target ENI |
| Data Transfer Type | **All Traffic** | Captures both `ACCEPT` and `REJECT` |
| IP Version | **IPv4** or **Dual-stack** if supported in region | Matches investigated traffic |
| Sampling/Aggregation interval | **1 minute** during active investigation | Easier to isolate brief error windows |
| Sampling/Traffic Path | **All Scenarios** or verified path | Avoids missing packets before knowing exact path |
| Flow Log Record Format | Default or Custom with all key fields | Avoids missing critical fields |
| Delivery | **Simple Log Service → Project/Logstore** | Enables search, aggregation, dashboards |
| Retention | Per policy and lab budget | Prevents unbounded storage or premature deletion |

In **Custom Format**, at minimum keep `eni-id`, `vpc-id`, `vswitch-id`, `srcaddr`, `srcport`, `dstaddr`, `dstport`, `protocol`, `direction`, `action`, `packets`, `bytes`, `start`, `end`, and `log-status`. When editing custom formats, re-select **every** field you want to keep; switching format modes can overwrite existing field selections.

**Traffic path** filters (NAT gateway, VPN gateway, Transit Router, gateway endpoint, IPv4 gateway, Express Connect, etc.) scope capture to specific scenarios and reduce volume. **Use path filters only after confirming the investigated traffic traverses that exact path.** Filtering paths prematurely easily causes false conclusions that no packets exist.

Some regions support **IPv4 + IPv6 dual-stack**, though not every region shares identical features. Check the support matrix at practice time.

### 5.3. Destination and Data Lifecycle

**Simple Log Service (SLS)** ingests records, organizes them under **Project → Logstore**, indexes fields, and runs queries. When creating a flow log, the Console may offer **Enable Log Analysis Report** for built-in dashboards/reports, though that option can provision additional SLS resources/indexes and incur charges.

Flow Log Center offers views such as Overview, Policy Statistics, ENI Traffic, Inter-ECS Traffic, and custom queries. You can enable **inter-domain analysis** to inspect traffic between CIDRs, though the system may create billable data transformation jobs. Forwarding data to **NIS Traffic Analyzer** depends on timing, region, and feature status.

**Lifecycle note:** **Stopping** or **Deleting** a flow log stops generating new records, yet data already stored in SLS continues accruing storage/index charges until retention expires or you explicitly manage the Logstore. Never assume "zero ongoing cost" solely because the Flow Log config was deleted.

## 6. Querying and Analyzing Flow Logs in SLS

Navigate to VPC Flow Log and click the **Logstore** link to open the SLS console. Select an appropriate time range and inspect **Raw Logs** before writing queries. Confirm real records contain the fields/indexes your query references. Sample queries below assume default VPC Flow Log field names and SLS indexing on those fields; adjust if using a **Custom Format** or custom indexes.

### 6.1. Finding Rejected Connections to the PostgreSQL Port

**Objective:** identify sources attempting to connect to `10.20.2.25:5432` when the app reports timeouts.

~~~sql
dstaddr:10.20.2.25 AND dstport:5432 AND action:REJECT
~~~

This is an **SLS search query**, returning matching records within the selected time range. If nothing returns, try dropping `action:REJECT` to check whether `ACCEPT` traffic appears; then verify Logstore, ENI, region, time range, and delivery latency.

### 6.2. Counting Accepted vs. Rejected Records by Source IP

~~~sql
dstaddr:10.20.2.25 AND dstport:5432
| SELECT srcaddr,
         sum(CASE WHEN action = 'ACCEPT' THEN 1 ELSE 0 END) AS accept_records,
         sum(CASE WHEN action = 'REJECT' THEN 1 ELSE 0 END) AS reject_records
  FROM log
  GROUP BY srcaddr
  ORDER BY reject_records DESC
  LIMIT 50
~~~

**`accept_records`/`reject_records` count *flow records*, not individual packets, distinct TCP connections, or HTTP requests.** With a 1-minute window, a long-lived connection produces more records than the same connection with a 10-minute window.

### 6.3. Finding Destination IPs Receiving the Most Bytes

~~~sql
action:ACCEPT AND log-status:OK
| SELECT dstaddr,
         sum(try_cast(bytes AS bigint)) AS bytes_observed
  FROM log
  GROUP BY dstaddr
  ORDER BY bytes_observed DESC
  LIMIT 20
~~~

Use `try_cast(bytes AS bigint)` because many log fields are stored as strings; `-` or malformed values must be handled safely. Results reflect only **bytes within captured flow records**, not necessarily actual bandwidth or Internet billing volume: data may be skipped, multiple ENIs can observe the same flow, and billing varies by path and resource type.

### 6.4. Analyzing Traffic on One ENI

To filter by a hyphenated field such as `eni-id`, use field search syntax when indexed:

~~~sql
"eni-id":eni-db-example AND action:REJECT
~~~

In the SQL stage, hyphenated field names must be enclosed in double quotes per SQL syntax:

~~~sql
*
| SELECT "eni-id" AS eni,
         action,
         count(*) AS records
  FROM log
  GROUP BY "eni-id", action
  ORDER BY records DESC
  LIMIT 50
~~~

To pinpoint **when** traffic spiked abnormally, combine grouped queries with time-range filters, Logstore histograms, or SLS time functions. Distinguish record Unix epoch `start`/`end` from the SLS-assigned event timestamp `__time__`; they can differ due to aggregation and delivery lag.

### 6.5. Checking for Missing Data

~~~sql
log-status:SKIPDATA
~~~

If `SKIPDATA` appears, note that logs are incomplete, especially under heavy workloads. If `NODATA` appears in the investigated window, check whether traffic was actually sent to the ENI, whether scope/path/type filters match, and whether enough time elapsed for log delivery.

**Operational tip:** inspect a raw record in Raw Logs first, note exact field/index names, and only then run aggregate queries. When a query returns empty or throws a syntax error, test `*` first to separate **missing data** from **syntax/index errors**.

## 7. Workflow to Diagnose Timeouts with Flow Logs

### 7.1. Scenario: App ECS Cannot Reach Database ECS

Assumptions:

- `web-ecs`: `10.20.1.12` in vSwitch `10.20.1.0/24`, Singapore region.
- `db-ecs`: `10.20.2.25` in vSwitch `10.20.2.0/24`, same VPC.
- Database service expected to listen on TCP port `5432`.
- Application logs `connection timeout` connecting to `10.20.2.25:5432`.

**Step 1 — Gather input details.** Record VPC ID, both vSwitches, source/destination ENI IDs, security groups, network ACLs, route tables, and incident time in UTC. Verify both IPs belong to the expected networks and the app actually targets the right IP/port.

**Step 2 — Enable flow log at the right scope.** If VPC flow logs already exist, use existing data. If creating a new one, target the destination ENI or both ENIs via appropriate scope, select **All Traffic**, 1-minute aggregation during investigation, and deliver to a Logstore with bounded retention.

**Step 3 — Generate safe test traffic.** On `web-ecs`, run when authorized from the lab host:

~~~bash
# On Linux with bash; tests TCP handshake to a lab-managed endpoint
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/10.20.2.25/5432'
echo $?
~~~

This command only attempts a TCP handshake without querying data or altering security groups. If bash or `/dev/tcp` is unavailable, use `nc -vz` if pre-installed. Never open production ports, generate heavy load, or alter rules just for an exercise.

**Step 4 — Wait for the log window and query.** Set a time range covering the test timestamp (plus aggregation/delivery lag) and query `srcaddr`, `dstaddr`, `dstport`, `action`, and `direction`. Record the actual attached ENI.

**Step 5 — Interpret results by branch:**

| Observed Result | Strengthened Hypothesis | Next Verification Step |
|---|---|---|
| `REJECT` on target ENI, `direction=in` | Traffic blocked by security group/network ACL at target scope | Check inbound rules, network ACLs, actual source IP, and change history |
| `ACCEPT` on target ENI, yet TCP still times out | Traffic passed network policy; fault likely elsewhere | Check listening service, OS firewall, return route, reply flow, and DB logs |
| `out ACCEPT` on source yet no target record | Possible wrong path, log scope, data gap, or route | Check destination/NAT/route/VPC, time window, Logstore, `SKIPDATA` |
| No flow records visible | Insufficient evidence to conclude | Check activation, exact ENI/region, traffic type, path filter, lag, `NODATA` |
| `SKIPDATA` in error window | Logs insufficient for exact counts/bytes | Supplement with metrics, app logs, and path checks |
| `ACCEPT` both ways, app reports error | Network flow likely permitted; need more context | Check TLS, DNS, DB auth, pools, client/server timeouts |

**Step 6 — Prove root cause and remediate.** If a security group caused it, identify the **exact legitimate source** (permitted CIDR or security group), open only the needed port, and set a review expiration. Run the exact same connectivity test before and after, confirm `REJECT` → `ACCEPT`, and verify the app connects successfully. Flow logs alone are not enough to declare an app issue resolved.

### 7.2. Question: "If No REJECT Appears, Is Policy Definitely Fine?"

No. Absence of `REJECT` records does not prove every packet was allowed. Requests may never have left the client, DNS may have returned the wrong IP, capture may have selected `Accepted traffic` only, scope may exclude the target ENI, aggregation may not have flushed yet, the path may be unsupported, or records may have been dropped as `SKIPDATA`.

Conversely, seeing `REJECT` does not automatically match the user-reported timeout; it could be background noise, port scans, or unrelated health checks. Always correlate **timestamp, IP, port, protocol, ENI, and application context**.

## 8. Analyzing Common Network Paths

### 8.1. ECS → Internet via SNAT

An ECS app in a private subnet needs to call a public API. If the VPC uses **NAT Gateway + SNAT**, source IPs are translated going out to the Internet. Flow logs on the ECS ENI show the private `10.x.x.x` address as source; at downstream points, the source IP becomes the NAT EIP/public IP. When analyzing addresses, always clarify **whether the observation point is before or after NAT translation**.

Inspection order: ECS ENI flow log → route table and Next Hop → SNAT/NAT Gateway settings → NAT/link metrics → remote API results. `ACCEPT` on the ECS ENI does not prove NAT works or that the Internet partner replied.

### 8.2. Internet Client → Load Balancer → ECS

An app behind ALB/CLB/NLB may involve different source/destination IPs depending on listener type, backend protocol, and forwarding mode. **ECS ENI flow logs reflect traffic from the ENI's viewpoint**, and do not necessarily contain the original Internet client IP across all load balancer types.

To investigate HTTP 502, TLS failures, or URL issues, combine **load balancer access logs**, health checks, ECS ENI Flow Logs, and application logs. Flow logs can prove backends suffered `REJECT`, but cannot show exact HTTP response codes once network policy permits traffic.

### 8.3. ECS → ApsaraDB RDS or Managed Services

For managed databases, target addresses are DNS endpoints and service-managed network paths. Do not assume you have permission to attach Flow Logs directly to internal ENIs owned by RDS. Start from the **client ECS ENI**, cross-checking resolved DNS IPs, RDS VPC whitelist/security groups, ports, and database connection logs.

Meanwhile, an app `AccessDenied` error against OSS can be a **RAM/bucket policy** error, not a network block. If Flow Logs show `ACCEPT` to the OSS endpoint yet the API returns 403, investigate IAM permissions and the OSS request ID.

### 8.4. ACK Pod → VPC Network

With **Container Service for Kubernetes (ACK)**, how Pods use networking depends on the CNI/plugin and IP/ENI allocation mode. A Pod with a VPC IP or Pod ENI may map to an observable ENI; overlay/NAT modes may cause logs to show the node IP instead of the Pod IP. Always verify the **ACK network mode and actual ENIs** instead of assuming `srcaddr` in Flow Logs equals Pod IP.

When diagnosing Pod timeouts, combine Pod name/namespace, node, CNI, CoreDNS, NetworkPolicy, security groups, ingress/egress logs, and relevant ENI Flow Logs. Clarify whether traffic exits from a node, a Pod ENI, or a NAT gateway before drawing conclusions.

### 8.5. Other VPCs, On-Premises, VPN, and CEN

Traffic over VPC Peering, Cloud Enterprise Network (CEN), Transit Router, VPN Gateway, VBR, or Express Connect crosses multiple hops. ENI Flow Logs see **only traffic at the ENI point**, with `traffic_path` (when present) offering path hints. Final conclusions require checking route tables on both ends, CIDR overlaps, on-prem ACLs/firewalls, and network device telemetry.

For cross-region issues, inspect **the exact region of each ENI**; do not search one region's Logstore and conclude "no connection exists anywhere."

## 9. Flow Log, ActionTrail, CloudMonitor, and Traffic Mirroring

To investigate efficiently, pick the right tool:

| Tool | Answers Well | Cannot Answer Alone |
|---|---|---|
| **VPC Flow Log** | IP/port/protocol, ENI, direction, ACCEPT/REJECT, windowed bytes/packets | HTTP/SQL payloads, exact denying rule, per-packet ordering |
| **ActionTrail** | Who created/modified/deleted VPC, SG, route, or Flow Log configs and when | Individual data flows traversing an ENI |
| **CloudMonitor** | Bandwidth, packet rates, errors, latency metrics for supported resources | Per-5-tuple flows and allow/deny policy verdicts |
| **SLS access/application logs** | HTTP status, endpoints, user context, stack traces, handler latency | Traffic dropped before reaching the application |
| **Traffic Mirroring / packet capture** | Actual packet bytes for protocol analysis and deep debugging | Long-term history if capture was not enabled beforehand |
| **NIS Traffic Analyzer** | Flow/path analysis per supported features | Complete substitute for route/policy configs or app logs |

For example, when errors start right after a security group edit: **ActionTrail** identifies who called the rule-change API; **Flow Log** shows when `REJECT` spiked; **CloudMonitor** and app logs show service impact. Correlating signals by **UTC time, region, and resource ID** matters far more than staring at one dashboard in isolation.

## 10. Alerting and Long-Term Flow Log Operations

In production, Flow Logs help spot rising connection failures, workloads contacting unfamiliar targets, or sudden egress spikes. A minimal dashboard should track:

- Total `ACCEPT` and `REJECT` counts over time for critical ENIs.
- Top source IPs/ports of `REJECT` and unusual destination IPs.
- Total `bytes` by ENI/VPC/destination, noting **these are recorded bytes**.
- `SKIPDATA`/`NODATA` ratios and event-to-ingest lag.
- Flow Log status (**Running/Stopped**), Logstore retention, and daily GB volume.

### 10.1. Alerts Need Context

For example, "many `REJECT`s on port 22 within 5 minutes" does not automatically signify a breach; it may simply be routine Internet scans properly blocked as expected. Alerts become actionable when filtered by **critical ENI + unexpected source + baseline deviation + incident timeframe**.

When alerting on missing log data, distinguish **zero traffic** (potentially legitimate) from **zero records due to stopped collection or delivery failure**. Monitor the collection pipeline itself, not just the `action` field.

### 10.2. Protecting Network Audit Data

Even without payloads, flow logs expose internal IPs, service topologies, admin ports, system interactions, and access patterns. Design controls:

1. Separate RAM roles for log writers and SLS analysts; do not grant Logstore deletion rights to all operators.
2. Organize SLS Projects/Logstores by environment; if centralizing logs, clearly tag account/region/source.
3. Set retention per audit, privacy, and budget policies; control raw log exports.
4. Never expose Logstores, query URLs/credentials, or dashboards containing internal IPs publicly.
5. Track edits to Flow Log settings and SLS permissions via administrative audit mechanisms.

## 11. Controlling Costs by Actual Log Volume

Per Alibaba Cloud billing docs, **VPC Flow Log incurs log-generation fees by volume**, alongside **SLS ingestion/storage/indexing fees** and **NIS Traffic Analyzer** if used. As of billing documentation reviewed in 2026, pricing lists a **free tier of 5 GB/month per account per region** for the log generation component; free quotas and unit prices can change, so verify directly when starting a lab or production deployment.

**Basic estimate** (illustrative, not an invoice):

\[
\text{Monthly log volume} \approx
\text{GB of logs/day} \times \text{active days}
\]

If testing produces **0.8 GB of flow records/day** over 30 days, monthly volume is roughly **24 GB/month**. Final billing also depends on current regional rates, free quotas, SLS pricing models, retention, and query volume. Do not confuse **GB of flow logs** with **GB of application traffic**: summed values in the `bytes` field and stored log record size are two different quantities.

Well-grounded cost-reduction levers:

| Adjustment | Impact | Applicability Condition |
|---|---|---|
| Choose ENI or vSwitch instead of entire VPC | Fewer flows logged | Already know target scope to observe |
| Capture `Rejected` only when auditing blocks | Excludes `ACCEPT` flows | Do not need throughput or permitted-flow analysis |
| Raise aggregation interval from 1 to 5/10 min | Fewer records for long-lived connections | Lower time granularity is acceptable |
| Use Custom Format with only needed fields | Smaller record size | Do not drop fields needed for investigation |
| Restrict to verified traffic paths | Cuts logs outside target path | Know exact network topology |
| Trim unnecessary SLS retention/indexes | Lowers storage and related fees | Still meets audit and query needs |
| Stop or delete flow logs after lab | Stops generating new records | Still manage costs of existing SLS data |

**Never optimize cost by disabling all Flow Logs on critical systems without alternative observability.** The goal is picking the right data, timeframe, and detail level for operations.

## 12. Hands-On Lab: From `REJECT` to a Policy Hypothesis

**Context:** a backend on ECS `10.20.1.12` cannot reach lab service `10.20.2.25:5432`. The team needs to prove whether the network outage stems from allow/deny controls.

**Prerequisites:** existing lab resources in the right account/region with permission to view VPC Flow Logs/SLS. If creating Flow Logs or incurring charges is not permitted, complete the **mock JSON analysis and query writing** without enabling cloud capture.

### Part A — Define Scope

Record `VPC ID`, both `vSwitch ID`s, both `ENI ID`s, security groups, network ACLs, and incident timestamp. Choose the target ENI to observe traffic hitting port 5432. Confirm the exact destination IP before opening SLS.

### Part B — Collect or Use Existing Data

If a Logstore already exists: open it, check `eni-id`, `dstport`, and retention, and set the time range around the fault. If none exists and lab creation is approved: create an ENI Flow Log with **All Traffic**, **1-minute** aggregation, deliver to SLS with bounded retention; do not spin up extra application resources.

Trigger an **authorized lab test connection** as in Section 7, then wait for aggregation/delivery. Do not use missing immediate results to claim zero traffic exists.

### Part C — Analyze Three Sample Records

Assume these abbreviated records are returned:

~~~json
[
  {
    "eni-id": "eni-db-example",
    "srcaddr": "10.20.1.12",
    "dstaddr": "10.20.2.25",
    "dstport": "5432",
    "protocol": "6",
    "direction": "in",
    "action": "REJECT",
    "packets": "3",
    "bytes": "180",
    "log-status": "OK"
  },
  {
    "eni-id": "eni-db-example",
    "srcaddr": "10.20.1.18",
    "dstaddr": "10.20.2.25",
    "dstport": "5432",
    "protocol": "6",
    "direction": "in",
    "action": "ACCEPT",
    "packets": "12",
    "bytes": "1290",
    "log-status": "OK"
  },
  {
    "eni-id": "eni-db-example",
    "srcaddr": "-",
    "dstaddr": "-",
    "dstport": "-",
    "direction": "-",
    "action": "-",
    "log-status": "SKIPDATA"
  }
]
~~~

Answer:

1. Which record proves traffic from `10.20.1.12` was denied?
2. Can we conclude `10.20.1.18` completed a successful application connection? Why or why not?
3. When `SKIPDATA` is present, how reliable are total packet/byte counts?
4. To identify which exact rule blocked `10.20.1.12`, which resources/configurations must be inspected?
5. If rejected records appear only around 10:20 UTC+7, how must you check log `start/end` timestamps and the SLS time range?

### Part D — Document Investigation Results

| Item | Value Filled from Lab |
|---|---|
| Account / Region | … |
| VPC / vSwitch / ENI ID | … |
| IP pair and port | `10.20.1.12 → 10.20.2.25:5432` |
| Protocol | `6` / TCP |
| Time range, timezone | … |
| `action` / `direction` | … |
| `log-status` | … |
| Cross-checked policy configurations | … |
| Hypothesis and supporting evidence | … |
| Verifiable conclusion | … |

**Completion criteria:** learner clearly explains that VPC Flow Logs provide **evidence of traffic within the capture scope**; interprets `ACCEPT`/`REJECT` within their exact bounds, writes a valid SLS query, formulates a network-policy hypothesis, and specifies the next verification step.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "One flow record equals one TCP connection." | One flow can emit multiple records across windows; records aggregate 5-tuple traffic. |
| "`ACCEPT` means the HTTP API succeeded." | `ACCEPT` only shows network policy allowed traffic at the observation point. |
| "`REJECT` identifies the exact blocking security group rule." | You must inspect security groups, network ACLs, and configs active at the event time. |
| "No records means zero packets." | Check scope, time range, latency, path filters, status, and support limits. |
| "`NODATA` and `SKIPDATA` mean the same thing." | `NODATA` means no traffic observed in the window; `SKIPDATA` means records were dropped. |
| "`bytes` in Flow Logs equals the Internet traffic bill." | Aggregated bytes in flow records are not identical to billable transfer volume. |
| "Flow Logs store SQL/HTTP payloads for debugging." | Flow logs contain network metadata; use access/app logs or packet tools for higher layers. |
| "Enabling VPC-wide Flow Logs is free because VPC is virtual." | Log generation and SLS storage/analysis incur fees; estimate volume and manage retention. |
| "`direction: out` always means going to the Internet." | `out` simply means leaving the ENI; destinations may be inside the same VPC or elsewhere. |

## 14. Self-Check Questions

1. Distinguish a **5-tuple flow** from an HTTP request and a packet capture.
2. If investigating only one ECS, why can choosing ENI scope be more sensible than VPC scope?
3. What does a record with `action=ACCEPT`, `direction=in` on a database ENI tell us? What does it **not** prove?
4. Why should SLS searches start by verifying the exact Logstore, ENI, and time range before drawing conclusions?
5. How does `SKIPDATA` affect bandwidth/byte statistics?
6. When choosing 1 minute instead of 10 minutes, how do granularity and cost change for long-lived connections?
7. In a setup with a NAT Gateway, why does the source IP in an ENI log not necessarily match the public IP a partner sees?
8. When an ACK Pod times out, why must you determine the CNI mode and Pod–ENI mapping before analyzing VPC Flow Logs?
9. When an OSS API call returns 403 after network connectivity is permitted, which auth/permission layers must be checked?
10. Why does stopping a Flow Log not immediately eliminate charges for data already stored in SLS?

## 15. References and Connection to Next Sections

**Official Alibaba Cloud documentation:**

- [Virtual Private Cloud – VPC flow log](https://www.alibabacloud.com/help/en/vpc/vpc-flow-logs): ENI/vSwitch/VPC capture architecture, creating flow logs, 1/5/10-minute intervals, fields, `ACCEPT`/`REJECT`, SLS, limits, and query examples.
- [Simple Log Service – VPC flow log fields](https://www.alibabacloud.com/help/en/sls/vpc): field reference, `NODATA`/`SKIPDATA`, `tcp-flags`, and timestamp semantics.
- [ECS – Log and analyze VPC traffic](https://www.alibabacloud.com/help/en/ecs/user-guide/log-and-analyze-vpc-traffic): workflow to observe network traffic from ECS.
- [VPC billing](https://www.alibabacloud.com/help/en/vpc/vpc-product-billing): log generation fee components, SLS, and traffic-processing options.
- [VPC monitoring and logging](https://www.alibabacloud.com/help/en/vpc/monitoring-and-logging): comparing Flow Log, ActionTrail, Cloud Config, CloudMonitor, and Traffic Mirroring.

In Alibaba Cloud application architectures, **VPC Flow Log** provides visibility into network-layer flows, complementing **route tables, security groups, and network ACLs**. When scaling across **ECS, OSS, RDS, ACK, serverless, NAT, CEN, and monitoring**, maintain the workflow: **identify observation point → select capture scope → inspect raw records → correlate multiple evidence layers → adjust configs safely → re-measure outcomes and cost**.

All JSON samples, IPs, ENIs, and resource names in this lesson are illustrative data. Product documentation may change by time, region, and resource type; before production deployment, verify features, limits, quotas, pricing, and permissions in the Alibaba Cloud Console and current documentation.
