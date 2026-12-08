# Global Traffic Manager and Health-Based DNS Routing on Alibaba Cloud

An e-commerce application running reliably in Singapore can lose availability if the entire cluster in that region fails. The operations team has prepared a matching cluster in Tokyo, yet how do users accessing **the same domain name** automatically get routed to where the service is still alive? Alibaba Cloud **Global Traffic Manager (GTM)** solves the **DNS-level destination selection** piece through routing policies, health checks, and failover when an endpoint or service cluster fails.

This lesson belongs to the **DNS and Load Balancing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module aims to deploy and operate applications on Alibaba Cloud built on accounts/RAM, VPC, ECS, OSS, databases, containers, serverless, and events. GTM is one component of **multi-region availability** design, alongside ALB/SLB, monitoring, security, data replication, and cost control.

Content focuses on **Global Traffic Manager 3.0 (GTM 3.0)**. Older documentation still describes GTM 2.0 or legacy generations using terms like **access policy**, **primary/failover address pool set**, and different UI screens; do not apply GTM 2.0 configuration sequences verbatim to GTM 3.0. In live deployments, verify your GTM edition, DNS edition, supported regions, and account billing policies.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how GTM differs from **standard DNS**, **ALB/SLB**, and **CDN**, and recognize the limits of DNS-based failover.
2. Describe the relationship **Access Domain → Address Pool → Address (endpoint) → Health Check Template**.
3. Choose **Sequential (Primary/Secondary)**, **Ratio (weighted)**, **Round Robin**, or **Nearest Source** policies.
4. Design health checks reflecting **business serving readiness** rather than merely checking if a host or port is alive.
5. Estimate switchover times factoring in **probe intervals**, **failure thresholds**, **TTL**, and recursive resolver caches.
6. Configure, test, monitor, and plan rollbacks for a **Singapore primary, Tokyo standby** model.
7. Estimate cost components across DNS queries, health probes, access domains, alerts, and downstream application resources.

## 2. Which Layer Does GTM Operate At?

**GTM 3.0 is a system that decides DNS resolution results.** When a recursive DNS resolver queries an application's address, GTM evaluates routing policies and endpoint health status, then returns matching addresses. **Clients connect directly to the received endpoint**, without proxying HTTP/TCP traffic through GTM servers. Therefore GTM is **not a reverse proxy, does not terminate TLS, does not enforce WAF, and does not provide session stickiness**.

~~~mermaid
sequenceDiagram
    autonumber
    actor Client as User
    participant Resolver as Recursive DNS
    participant Auth as Authoritative DNS
    participant GTM as GTM 3.0
    participant SG as Singapore ALB/App
    participant JP as Tokyo ALB/App
    Client->>Resolver: A api.example.com?
    Resolver->>Auth: Query api.example.com
    Auth-->>Resolver: CNAME gtm.example.com
    Resolver->>GTM: A gtm.example.com?
    Note over GTM: Policy + health check status
    GTM-->>Resolver: A 203.0.113.10 (SG healthy)
    Resolver-->>Client: 203.0.113.10 (cached per TTL)
    Client->>SG: Direct HTTPS over Internet
    Note over GTM: Singapore fails; selects Tokyo
    Client->>Resolver: Re-query after cache/TTL expires
    Resolver->>GTM: A gtm.example.com?
    GTM-->>Resolver: A 198.51.100.20
    Resolver-->>Client: 198.51.100.20
    Client->>JP: New HTTPS connection to Tokyo
~~~

The IPs **203.0.113.10** and **198.51.100.20** are documentation example addresses (RFC 5737), not reachable public IPs. In real architectures, endpoints are public ingress/LB addresses or prepared service domains.

### GTM Compared with Other Load Balancing Layers

| Component | Decision scope | Health check | Data path | Best suited for |
| --- | --- | --- | --- | --- |
| **Standard Alibaba Cloud DNS** | A/AAAA/CNAME records per DNS policy | No built-in GTM failover unless enabled | Client → resolved IP | Static domain mapping |
| **GTM 3.0** | **Across regions, data centers, ISPs, or address pools** | Ping, TCP, HTTP, HTTPS per template | Client → endpoint; GTM returns DNS only | Global routing, automated failover on outage |
| **ALB (Application Load Balancer)** | Distributes HTTP/HTTPS to backends per L7 rules | Checks backends | Client → ALB → backend | Host/path routing, TLS termination, intra-region balancing |
| **NLB/CLB** | Distributes connections or traffic per LB type | Checks backends per product | Client → LB → backend | Stable ingress ports for workloads |
| **CDN / WAF** | Edge caching or request filtering | Per product policies | Client → edge/security → origin | Content acceleration and web protection |

A common combination: **GTM selects the region** → **regional ALB** → ECS/ACK/application → database. If ALB distributes to healthy backends while a regional dependency like RDS is down, GTM's health checks must also detect failures **at the regional application level**.

## 3. GTM 3.0 Configuration Model

| Object | Function | Example for an orders application |
| --- | --- | --- |
| **Access Domain** | GTM-managed domain, record type, and TTL; links pools | `gtm.example.com`, record `A`, assumed 60-second TTL |
| **Business Domain** | Domain name users actually visit | `api.example.com` CNAME'd to `gtm.example.com` |
| **Address Pool** | Group of related endpoints by region/ISP/role | `orders-sg`, `orders-jp` |
| **Address / Endpoint** | Actual service ingress IP/domain | Assumed public IPs `203.0.113.10`, `198.51.100.20` |
| **Health Check Template** | Probe template (connection or HTTP(S)), interval, and failure thresholds | HTTPS port 443, path `/readyz` |
| **Inter-pool Load Balancing Policy** | Selects which pool answers the DNS query | Sequential: SG sequence 1; JP sequence 2 |
| **Inter-address Load Balancing Policy** | Selects healthy addresses inside a pool | Round Robin or Sequential by capacity |
| **Query Source / DNS line** | Routes by query source, country/region, or ISP | Asia users → SG if configured; default line as fallback |
| **Alerts / Traffic Analysis** | Alerts on endpoint/pool faults, DNS query analytics | Email/SMS, DNS log analysis |

**One Access Domain can use multiple Address Pools, and one Address Pool can be shared across multiple Access Domains.** An Address can also appear in multiple pools. Thus **Disable Globally / Delete Globally** on an address or pool can impact multiple apps; when modifying a single domain only, prefer **unbinding** the relationship and auditing shared objects first.

### Record Type Constraints

In GTM 3.0, the **Access Domain record type** dictates valid pool types:

| Access Domain record type | Allowed Address Pools |
| --- | --- |
| **A** | IPv4 or Domain Name |
| **AAAA** | IPv6 or Domain Name |
| **CNAME** | Domain Name |

Examples in this lesson pick **Access Domain A** and **IPv4 pools** to illustrate behavior clearly. If an ingress provides a **dynamic-IP domain name** (such as an LB domain), evaluate **Domain Name** pools matching the record type and health check rules; never copy observed DNS IPs manually into config when underlying platform IPs can change.

**Do not confuse two different CNAMEs:** `api.example.com CNAME gtm.example.com` steers user queries into GTM; meanwhile, the **Access Domain's record type** governs whether GTM answers with A/AAAA or CNAME. At a single DNS owner name, a **CNAME cannot normally coexist with A/AAAA**; never deploy production changes by leaving both enabled simultaneously.

## 4. Health-Based Routing: Three Levels of Health

GTM 3.0 evaluates health across three tiers:

1. **Health Check Template** probes an Address/Endpoint via ping, TCP, HTTP, or HTTPS with configured interval, timeout, consecutive failure threshold, and probe locations.
2. **Address Health** is derived from one or more templates using rules such as **at least one template healthy** or **all templates healthy**.
3. **Address Pool Health** depends on the ratio/count of healthy addresses in the pool; the Access Domain uses pool status to decide whether to return DNS answers or fail over pools.

~~~mermaid
flowchart TD
  Check["HTTP(S) / TCP / Ping Health probes"] --> EP["Endpoint health: Normal / Warning / Abnormal"]
  EP --> POOL["Pool health: enough available endpoints?"]
  POOL -->|Yes| ROUTE["Apply inter-pool and inter-address policies"]
  POOL -->|No| ALT["Select usable backup pool"]
  ROUTE --> DNS["DNS returns matching addresses"]
  ALT --> DNS
  DNS --> Client["Resolver cache → Client connects"]
~~~

### 4.1 Picking the Right Probe Protocol

| Probe | Detects | Can miss |
| --- | --- | --- |
| **ICMP Ping** | IP reachability and basic network metrics | App dead while host stays alive; ICMP may be blocked |
| **TCP** | Whether TCP connects to the port | Backend returning 500, broken DB, or unready app |
| **HTTP** | HTTP result, path, and response | TLS/certificates if live app uses HTTPS |
| **HTTPS** | TLS handshake and HTTP status over HTTPS | Business faults unreflected by the health endpoint |

For web APIs, use **HTTPS** on the **real serving port** and a dedicated path like `/readyz`, with matching **Host header** and **SNI**. In GTM 3.0, HTTP(S) templates can classify failures by **status code ≥ 400**, **≥ 500** (documented default), or **response body matching**; thus an app consistently returning **HTTP 401/403** to probes will be scored differently depending on settings.

Example team-defined readiness contract:

~~~http
GET /readyz HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: text/plain

ready
~~~

Never pass tokens/secrets via query strings just to let probes authenticate. Public health endpoints should emit minimal data while checking dependencies **essential for the region to serve requests**. If all regions share a single underlying service, checking that shared dependency in health probes can knock **both pools offline simultaneously**; evaluate data architecture and overall failover design first.

### 4.2 Probe Intervals and Failure Thresholds

Example lab configuration **supported on GTM 3.0 Standard**:

~~~yaml
# Pseudo-configuration for explanation, NOT an official GTM OpenAPI/Terraform schema.
probe:
  protocol: HTTPS
  port: 443
  host: api.example.com
  path: /readyz
  interval_seconds: 60
  timeout_seconds: 5
  consecutive_failure_threshold: 3
  probe_locations:
    - Singapore
    - Japan
    - Germany
~~~

Per GTM 3.0 docs, standard probe intervals are **1 minute**, while **15 seconds** is exclusive to **Ultimate Edition**; timeout options include 2, 3, 5, or 10 seconds; consecutive failure thresholds can be 1, 2, or 3. These values alone do not guarantee an SLO, as outcomes also depend on the failing probe-node ratio and health aggregation rules.

Estimating endpoint failure detection time:

~~~text
Approximate detection time
  ≈ Wait until first probe after failure
    + (failure_threshold - 1) × probe_interval
    + timeout / status evaluation time

Example at 60s interval, 3 consecutive failures:
  If failure hits right before a probe: ~120s + evaluation time
  If failure hits right after a probe:  ~180s + evaluation time
~~~

**This is an estimation model, not a guaranteed Alibaba Cloud timing SLA**; real execution involves multiple probe nodes, failure-percentage rules, internal synchronization, DNS caching, and client behavior. A 1-failure threshold switches fast yet risks **false positives** on brief Internet blips; a 3-failure threshold dampens flapping while delaying failover.

### 4.3 Matching Pool Conditions to Capacity

Suppose the Singapore pool has two independent ingresses:

| SG-1 address | SG-2 | Pool condition | Result |
| --- | --- | --- | --- |
| Healthy | Healthy | At least **1** healthy address | Pool healthy |
| Failed | Healthy | At least **1** healthy address | Pool still returns SG-2 |
| Failed | Healthy | **All** addresses must be healthy | Pool marked abnormal; GTM may fail over the whole pool |
| Failed | Failed | Any minimum healthy address rule | Pool unavailable |

If a single surviving server **cannot carry full load**, "at least one healthy address" can overload that last server. Conversely, "all must be healthy" can force regional failover even while most capacity remains intact. Pick thresholds aligned with actual **capacity reserves** and ingress limits.

### 4.4 Automatic and Manual Failover

**Automatic Failover** is the default per endpoint: GTM drops failed addresses from new DNS responses and restores them once probes recover. **Manual Switchover** lets operators force an endpoint to **Normal** or **Abnormal**; forcing manual **Normal** keeps an endpoint in DNS even if probes fail, so use it intentionally for controlled maintenance/testing only.

**Easy-to-miss detail:** per GTM 3.0 docs, an endpoint **without a Health Check Template is treated as Normal**. Creating pools and enabling GTM while forgetting to attach templates yields **zero probe-based fault isolation**. Disabling an endpoint or domain may also **not stop health check tasks or probe billing**.

## 5. DNS Routing Policies

GTM 3.0 supports **two levels** of routing: selecting the **Address Pool** first, then selecting an **Address** inside the pool. Appropriate policies apply at each level.

| Policy | Selection method | Best suited for | Important caveat |
| --- | --- | --- | --- |
| **Sequential (Primary/Secondary)** | Picks pool/address by priority order; smaller number = higher priority | Singapore primary, Tokyo standby | Choose **preemptive** or **non-preemptive** upon primary recovery |
| **Ratio (weighted)** | Splits **DNS queries** by weights 1–100 | Active-active, canarying new deployments | **Does not guarantee** actual HTTP request percentages match weights |
| **Round Robin** | Rotates answer order | Pools of equal capacity | Resolvers/clients may pick IPs from returned lists independently |
| **Nearest Source** | Picks by location or ISP of DNS query source | Multi-region latency reduction | Source is the recursive DNS or EDNS Client Subnet if sent |

### 5.1 Primary/Standby and Recovery Policy

~~~text
Pool Singapore: Sequence 1
Pool Tokyo:     Sequence 2
Policy:         Sequential
~~~

- When Singapore is healthy, GTM answers new queries with Singapore addresses.
- When Singapore becomes unavailable, GTM switches to Tokyo addresses.
- **Preemptive Mode:** once Singapore recovers, GTM immediately returns to serving Singapore per policy.
- **Non-Preemptive Mode:** after failing over to Tokyo, GTM stays on Tokyo even if Singapore recovers, until an explicit switchback occurs per policy controls.

For stateful write systems and **active/standby DR**, consider **non-preemptive** to avoid failing back before databases/replication catch up. For stateless workloads or regional cost optimization, preemptive can work well once safe failback has been tested.

### 5.2 What Does Weighted 80/20 Mean Precisely?

~~~text
Pool Singapore: weight = 80
Pool Tokyo:     weight = 20

Expected split at queries hitting GTM: roughly 80 : 20.
~~~

One recursive resolver serving thousands of users may query GTM **once per TTL** and serve that cached answer to everyone. Thus an 80/20 split in DNS queries **does not** equate to 80/20 **users, sessions, or bytes transferred**. Canary rollouts must measure **real requests at ALB/applications** and adjust weights in gradual steps.

### 5.3 Nearest Source and Default Line

GTM estimates query origin from the **resolver's IP**; if the resolver passes **EDNS Client Subnet (ECS)**, client subnet info improves accuracy. That is **ECS in DNS**, unrelated to **Elastic Compute Service** despite sharing the acronym.

Always configure a **default line/pool** for sources not matching regional/ISP rules. Without a matching line or default line in certain setups, GTM may return **NXRRSET** (no record of requested type), leaving clients without an address. **Nearest Source is not a live RTT measurement system to every end user**, so measure actual latency before committing.

### 5.4 What Happens If Every Pool Fails?

This is a key GTM 3.0 behavior: per **Access Domain** docs, if every pool turns **Abnormal**, GTM applies **underlying/fallback resolution** to still try returning an address—for instance, picking from the **non-empty pool with the lowest sequence number** and cycling addresses. That **does not mean the endpoint is healthy**.

Never design an application assuming **all pools red → DNS stops returning IPs**. Prepare a **maintenance page**, graceful degradation, and proper data backups alongside urgent alerts when all pools turn unhealthy.

## 6. Reference Design: Orders API Singapore → Tokyo

Suppose we have an `orders-api` application:

- **Singapore (Primary):** VPC + ECS/ACK + public ALB or ingress with stable IPs/domains; handles normal traffic.
- **Tokyo (Standby):** VPC + ECS/ACK + matching ingress; capable of serving failover load.
- **Data:** RDS/PolarDB/Redis/OSS or storage must have an **independent** replication/recovery plan. GTM **does not replicate databases or objects**.
- **DNS:** users hit `api.example.com`; DNS CNAME points to `gtm.example.com`.
- **GTM 3.0:** two pools `orders-sg` (priority 1) and `orders-jp` (priority 2), with HTTPS health checks.

~~~mermaid
flowchart TD
  U["Users / Mobile App"] --> DNS["Recursive DNS"]
  DNS --> GTM["GTM 3.0: api → gtm"]
  GTM -->|"Sequential priority 1"| SG["SG Ingress / ALB"]
  GTM -.->|"Failover priority 2"| JP["Tokyo Ingress / ALB"]
  SG --> SGA["Orders API Singapore"]
  JP --> JPA["Orders API Tokyo"]
  SGA --> DBG["Primary region DB"]
  JPA --> DBR["Standby DB / data"]
  DBG -.->|"Data sync per separate design"| DBR
~~~

**DR decision point:** if Tokyo only has data from 15 minutes ago, DNS may shift users within minutes while still causing **data loss (non-zero RPO)** or duplicate orders. Distinguish:

- **RTO:** target time to restore application availability after an incident.
- **RPO:** maximum acceptable data loss measured in time.
- **Readiness:** an endpoint should report healthy only when the region can serve business traffic on consistent data.

Choose **active-active** only when applications and data layers share a consistency strategy preventing split-brain/conflicting writes. If standby requires database promotion, coordinate GTM failover with **promotion/fencing procedures** rather than letting both regions write concurrently as primaries unchecked.

## 7. Verifiable GTM 3.0 Configuration Workflow

### Step 1 — Prepare Public Ingresses and DNS

1. Verify both Singapore and Tokyo ingresses are **Internet-reachable** on required ports.
2. Create the public DNS zone for `example.com` in your account with management permissions.
3. Deploy valid certificates for `api.example.com` on **both ingresses**; users keep the same hostname after failover.
4. Ensure `/readyz` handles **Host headers and HTTPS SNI** identically to live traffic.
5. Snapshot pre-change DNS records and write a rollback plan.

### Step 2 — Create Health Check Template

In **Alibaba Cloud DNS → Global Traffic Manager → Health Check Template**, build the HTTPS template from section 4.2. Pick **probe locations** representing user geographies, port 443, path `/readyz`, timeout, retries, and failure threshold. Allow **GTM's published probe source IPs** through firewalls/WAFs, restricted to the probe path if appropriate.

If probes fail HTTPS due to hostname/certificate/SNI issues, fix Host/SNI and certificates first; **never downgrade to plain HTTP or disable checks just to turn icons green**.

### Step 3 — Create Addresses (Endpoints)

Under **Address → Create Address**, create `sg-ingress` and `jp-ingress`:

~~~yaml
# Logical example; NOT an official OpenAPI payload.
addresses:
  sg-ingress:
    type: IPv4
    endpoint: 203.0.113.10
    protocol: HTTPS
    port: 443
    health_check_template: orders-https-ready
  jp-ingress:
    type: IPv4
    endpoint: 198.51.100.20
    protocol: HTTPS
    port: 443
    health_check_template: orders-https-ready
~~~

Enable **Automatic Failover** and verify each address shows **Normal/Available**. For addresses shared across pools, assess impact before choosing Disable Globally.

### Step 4 — Create Address Pools

Under **Address Pool → Create Address Pool**, create two IPv4 pools, bind their respective addresses, and pick **Address Pool Health** conditions matching capacity. With one IP per pool, the pool fails when that IP is unhealthy. With multiple IPs, set the minimum threshold based on remaining IPs' capacity.

### Step 5 — Create Access Domain

In **Global Traffic Manager → Create Access Domain**, pick **Active-Standby Disaster Recovery** or **Custom Scenario** for custom topologies. Set managed hostname `gtm.example.com`, record type **A**, suitable TTL, and billing mode. Enable the domain only after pools, addresses, and health checks are configured and verified.

### Step 6 — Set Inter-Pool Policy

Set **Sequential (Primary/Secondary)** at the **inter-pool** level:

~~~text
orders-sg: sequence = 1, primary
orders-jp: sequence = 2, standby
Failback:  Non-Preemptive for active/standby data models needing verification
           (fail back only after data sync is verified and approved)
~~~

If a pool holds multiple addresses, also configure the **inter-address** policy. Never set 80/20 weights when the goal is **keeping all normal traffic off standby**.

### Step 7 — Enable Access Domain and Connect Business Domain

1. Confirm **Service Availability** of the Access Domain is **Available**.
2. Enable the Access Domain during an agreed deployment window; wait for activation.
3. In `example.com`'s authoritative DNS, create/enable:

~~~dns
; Zone representation example, NOT an auto-provisioned value.
api.example.com.  60  IN  CNAME  gtm.example.com.
~~~

4. If `api.example.com` already has an **A/AAAA** record at the same owner name, resolve the **record conflict** during a low-traffic window: create the CNAME disabled, disable existing A/AAAA, then enable CNAME.
5. Verify from multiple recursive resolvers and independent networks; log change timestamp, TTL, and observed behavior. If using GTM 3.0's **same-name Access Domain and business domain** mode, check Public Zone record override rules instead of adding a self-referential CNAME loop.

### Step 8 — Monitor and Hand Off to Operations

Verify alerts for **Address** and **Address Pool** failures/recoveries, priority shifts, probe counts, DNS query volume, and app metrics. Tag owners, environment, regions, and change request IDs for traceability. Write runbooks for **manual** maintenance switches, post-sync failback, and DNS record rollback if GTM misconfigures traffic.

## 8. Real Switchover Time and the Role of TTL

GTM controls **new DNS answers**, while **recursive resolvers, OSes, browsers, SDKs, and applications** may cache results or reuse connections. Total user failover time therefore equals:

~~~text
T_user_failover ≈ T_health_detection
                + T_GTM_policy_publish
                + T_DNS_cache_expiration
                + T_client_reconnect_or_retry
~~~

In our lab example—**60-second probe**, **3 consecutive failures**, **TTL = 60 seconds**:

- **Failure detection** alone takes roughly **120–180 seconds** plus processing (depending on when in the probe cycle failure strikes).
- Once GTM updates its answer, resolvers holding cached answers can keep returning Singapore's IP for up to nearly the full TTL; some resolvers/apps cache longer than configured TTL.
- Already-open **HTTPS/TCP connections to Singapore** do not migrate to Tokyo just because DNS changed. Applications must time out, retry, open fresh connections, and re-resolve.
- GTM 3.0 includes optimizations to notify integrated resolvers/HTTPDNS to refresh caches, yet **cannot force every recursive resolver on the Internet to flush cache immediately**.

**Low TTL** shortens caching on compliant resolvers at the cost of higher DNS query volume and potential **DNS query fees**. Low TTL **cannot save an app that never retries or keeps reusing a stale socket**. In DR planning, state RTO based on **live end-to-end tests**, never TTL alone.

## 9. Verifying DNS and Endpoint Health

The commands below are **read-only** and illustrative; replace placeholder domains/IPs with lab values before running.

~~~bash
# Verify CNAME from business domain to GTM access domain.
dig api.example.com CNAME +noall +answer

# Query public resolvers; responses may be cached per TTL.
dig @8.8.8.8 api.example.com A +noall +answer
dig @1.1.1.1 api.example.com A +noall +answer

# Inspect delegation and CNAME chain if needed.
dig +trace api.example.com

# Query the GTM-managed domain.
dig gtm.example.com A +noall +answer

# Check HTTPS readiness of each ingress while keeping hostname/SNI intact.
curl --resolve api.example.com:443:203.0.113.10 https://api.example.com/readyz
curl --resolve api.example.com:443:198.51.100.20 https://api.example.com/readyz
~~~

**Interpreting outputs accurately:**

- `dig` confirms the **DNS response from a specific resolver**, not what every end user currently uses.
- `curl --resolve` overrides DNS IP selection for **HTTP(S) testing** while keeping real hostname/SNI; useful for testing regional apps independently of GTM. Documentation IPs are unreachable—run against authorized lab endpoints only.
- Check **authoritative DNS** if suspecting a wrong CNAME; check **GTM health state** if DNS picks the wrong pool; check **ALB, ECS/ACK, RDS, and WAF** if DNS is right yet HTTPS fails.
- Use `curl -v` or TLS tools to isolate cert, SNI, redirect loop, and readiness errors when needed.

## 10. Failover and Failback Drills

**Never break production apps merely to observe DNS.** Run drills in lab or staging first; when testing production, use maintenance windows, formal change control, and authorized operators.

| Scenario | Controlled action | Expected outcome | What to measure |
| --- | --- | --- | --- |
| **F0: Normal** | Both SG/JP healthy | DNS returns SG per Sequential | DNS answer, health state, p95 latency |
| **F1: One endpoint in SG pool fails** | Make `/readyz` on one endpoint fail | Failed endpoint removed; pool keeps serving via healthy one if threshold met | Health timeline, HTTP 5xx rate |
| **F2: Entire SG pool fails** | Fail all SG probes in lab | GTM returns JP for new queries | Detection time, TTL/cache, regional shift rate |
| **F3: Singapore recovers** | Restore readiness | Preemptive flips back to SG; non-preemptive holds JP per policy | Data state, failback rate, session errors |
| **F4: Every pool fails** | Simulate SG and JP both unhealthy | GTM may still return fallback address; app must handle outage cleanly | Global alerts, UX, maintenance mode |
| **F5: Stale resolver cache** | Compare two resolvers and long-lived clients | Some clients hit old IP until cache/retry | DNS TTL, reconnect time, error spikes |
| **F6: Wrong SNI/Host header** | Probe with wrong Host in lab | Health check fails; fix template | Cert/HTTP 4xx/5xx errors |
| **F7: Test 90/10 weights** | Switch to Ratio policy when allowed | DNS answers roughly match ratio | Actual HTTP requests, not just DNS queries |

### Operational Acceptance Metrics

~~~text
t0 = timestamp controlled fault injected on primary
t1 = timestamp health transitions to Abnormal
t2 = timestamp GTM starts returning secondary for new queries
t3 = timestamp fresh synthetic client succeeds via secondary
t4 = timestamp system-wide error rate returns to target

Detection_time   = t1 - t0
DNS_policy_time  = t2 - t1
User_recovery    = t4 - t0
~~~

Deploy **multi-region/multi-ISP synthetic monitoring** and **application metrics in both regions**. Seeing `dig` return Tokyo only proves DNS policy for that query; it does not prove requests succeed, transactions lose no data, or existing users migrated.

## 11. Security, Data Consistency, and Access Control

1. **RAM least privilege:** separate permissions to edit GTM policies from read-only health log access. Audit CNAME, pool, endpoint, and template edits; avoid undocumented manual changes.
2. **Protect health endpoints:** return minimal output without exposing internal topology or secrets; allow official probe IPs through WAF/firewalls per docs and update when IP lists change.
3. **HTTPS across all regions:** user hostnames remain identical during DNS failover, so certificates, SNI, TLS policies, and redirects in both SG and JP must match.
4. **Never use private IPs in public GTM:** Internet clients cannot reach private VPC IPs. For internal-only services, evaluate **PrivateZone/VPC DNS** and context-appropriate failover.
5. **Sync data before failback:** GTM only switches resolution paths; it does not manage active writers, replication lag, backup/restore, or duplicate-write prevention.
6. **Multi-region resilient sessions/cookies/tokens:** signing keys and session state must use DR-capable stores or stateless designs.
7. **Never enable under-provisioned endpoints:** passing a probe does not prove Tokyo's cluster can handle 100% of Singapore's load.
8. **Prevent route flapping:** tune probe thresholds, use non-preemptive mode when needed, and pick sensible health dependencies rather than toggling pools on single probe blips.

## 12. Monitoring and Estimating GTM Costs

### 12.1 Signals to Monitor

| Group | Data | Purpose |
| --- | --- | --- |
| GTM Endpoint | Health Normal/Warning/Abnormal, probe location, failed thresholds | Separate app faults from probe/network faults |
| GTM Pool | Healthy endpoint count, pool availability | Predict imminent regional failover |
| GTM Access Domain | Enabled, Service Availability, DNS query count | Catch inactive DNS policies |
| DNS resolvers | CNAME, A/AAAA, TTL, NXRRSET, query source | Confirm users receive intended routes |
| ALB/Application | Request rate, HTTP 5xx, p95/p99 latency, active connections | Measure real traffic split and post-switch errors |
| Database | Replication lag, writer/reader roles, failover status | Prevent data corruption or split-brain |
| Monitoring system | Alert latency, synthetic probes, incident timeline | Measure real RTO and speed up triage |
| Billing | Access Domains, DNS queries, health probes, SMS, logs | Control routing and observability costs |

### 12.2 Billing Models

Per GTM 3.0 billing docs updated **September 2026**, two payment options exist:

- **Subscription:** periodic fee for Standard or Ultimate instances; includes default **detection tasks** with add-on packages available. Task count depends on Addresses and applied Health Check Templates.
- **Pay-as-you-go:** billed by **Access Domains/day**, **DNS queries**, **health probe executions**, and **SMS alerts**; enabling **Traffic Analysis** or shipping logs to **SLS** incurs extra fees. Disabling an Access Domain does not automatically stop existing probes.

To focus on estimation methodology rather than hardcoding fluctuating unit prices, substitute unit rates from the billing page at deployment time:

~~~text
PayGo_GTM_monthly =
   access_domain_count × billable_days × P_domain_day
 + DNS_queries_month / 10_000 × P_10k_queries
 + Health_probes_month / 10_000 × P_10k_probes
 + SMS_count × P_sms
 + Traffic_Analysis_and_SLS_cost

Health_probes_month ≈ endpoint_count
                    × template_or_port_checks_per_endpoint
                    × probe_location_count
                    × (seconds_in_month / probe_interval_seconds)

# Health probe formula estimates uniform tasks only;
# reconcile against Usage Quantity recorded by billing.
~~~

**Quantity calculation example:**

~~~text
2 endpoints × 1 HTTPS check/endpoint × 3 probe locations
× 1 probe/min × 60 min/hr × 24 hr/day × 30 days
= 259,200 probes/month.
~~~

Attaching more templates, ports, or probe locations increases probe counts and **pay-as-you-go costs**. Under subscription, verify **task limits**, editions, and add-on packages; do not confuse **task** count with executed **probe** count.

GTM is only one cost layer. Running Singapore → Tokyo DR also incurs **standby ALB/ECS/ACK/RDS/OSS**, **public data transfer**, **cross-region replication**, DR upkeep, and **logs/monitoring**. Warm standbys cost substantial budget even with zero DNS traffic; conversely, undersized standbys can collapse when 100% of traffic arrives.

## 13. Common Faults and Remediation

| Symptom | Common causes | Verification / fix |
| --- | --- | --- |
| App CNAME rejected | Same owner name already has A/AAAA or another CNAME | Resolve record conflict in a safe change window |
| DNS still returns Singapore IP after SG pool fails | Stale TTL/cache, persistent client connections, GTM has not marked pool down | `dig` from multiple resolvers, check health states and timers |
| HTTPS probe red while API works normally | Wrong Host/SNI, cert, path, redirect, or firewall blocking probe IPs | `curl --resolve`, inspect template, ingress logs, probe allowlist |
| Probe green yet real transactions fail | Readiness path too shallow, shared dependency broken | Add essential readiness checks and synthetic transactions |
| Pool stays active with too few backends left | Pool threshold requires only one healthy endpoint | Calculate minimum healthy backends for capacity and update threshold |
| 90/10 weighted policy gives 70/30 traffic | Recursive resolver caches, client behavior, external stickiness | Compare **actual HTTP requests** per region, adjust gradually |
| Queries from one ISP route to unexpected region | Resolver IP differs from client IP, ECS not forwarded | Inspect query source/EDNS Client Subnet and default line |
| All pools down yet DNS still returns an IP | GTM 3.0 fallback resolution | Trigger outage alerts and maintenance mode; never treat DNS as a strict circuit breaker |
| Disabled Access Domain yet still billed | Health Check Templates/tasks still running; domain may remain billable | Audit billable items and delete unused tasks/domains per docs |
| Failback causes data loss or duplicate writes | Primary recovered before data synced, active writer unfenced | Use non-preemptive mode, clear RPO/RTO, fail back only after data verification |
| Cannot bind IPv4 pool to CNAME Access Domain | CNAME Access Domain Record Type accepts matching Domain Name pools only | Use Access Domain A with IPv4 pools or switch entire design to Domain Name |

**Investigation sequence:** verify domain/record type → check authoritative CNAME → verify Access Domain enabled and policy → check per-pool/address health status → inspect regional resolver/TTL outputs → test HTTPS directly to each ingress and check app/DB health → reconcile billing/alerts post-incident.

## 14. Case Study Exercise

**Prompt:** an `orders-api` system runs across Singapore and Tokyo for global users accessing `api.example.com`. Singapore has two endpoints handling normal load; Tokyo has one standby endpoint able to absorb 100% of load. Traffic must fail over to Tokyo when all Singapore endpoints fail, without automatically failing back to Singapore before database sync completes.

1. Diagram **business domain → GTM Access Domain → two Address Pools → three Addresses → ALB/app**. Clearly label **Record Type A**, public DNS CNAME, and TTL's role.
2. Pick **inter-pool Sequential**, SG=1, Tokyo=2, and **non-preemptive**. Pick SG's inter-address policy and pool health threshold based on single-endpoint capacity.
3. Design an HTTPS probe for `/readyz` with `Host: api.example.com`, port 443, 60-second interval, 3 consecutive failures; explain pros/cons of switching to 1 failure or Ultimate 15 seconds.
4. Estimate **failure detection time** for 60s / 3 failures, then explain why a 60-second TTL still does not guarantee every user switches regions within 3–4 minutes.
5. List **6 tests**: normal, one SG endpoint fails, entire SG fails, SG recovers while DB unsynced, both pools fail, one resolver holds stale cache. Specify both **DNS response** and **HTTP/application outcome** to watch.
6. Estimate monthly health probes (30 days) for **3 endpoints × 1 HTTPS template × 3 probe locations × 1/minute**; distinguish one **task** from many **probes**.
7. Propose alerts covering pool availability, DNS answers, error rates, replication lag, and cost; write a 5-step rollback runbook if the CNAME renders the service unreachable.

### Suggested Solution

- **Diagram:** `api.example.com CNAME gtm.example.com`; `gtm.example.com` has two Address Pools: SG priority 1 and JP priority 2.
- **When only one SG endpoint fails:** if the pool needs only 1 healthy endpoint, SG stays valid and GTM keeps returning SG. If policy demands all backends healthy, SG turns abnormal sooner.
- **When entire SG fails:** new DNS queries shift to JP via Sequential; existing clients may keep using SG IPs until caches/connections refresh.
- **After SG recovers:** non-preemptive stays on JP until the organization verifies data sync and approves failback.
- **All pools fail:** GTM may return an unhealthy fallback address; apps and ops runbooks must handle the outage.
- **Probe count:** `3 × 1 × 3 × 60 × 24 × 30 = 388,800` probes/month (assuming continuous execution); reconcile against billing usage metrics.

## 15. Official Alibaba Cloud Documentation

The pages below describe **GTM 3.0** and reflect published content through **11/2026**; verify current docs and pricing before production use:

- [What is Global Traffic Manager 3.0?](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction) — DNS-level routing, GTM objects, CNAME flows.
- [Configure an Access Domain](https://www.alibabacloud.com/help/en/dns/gtm3-access-domain-name-configuration-mode) — A/AAAA/CNAME, TTL, status, fallback on pool failure.
- [Configure an Address Pool](https://www.alibabacloud.com/help/en/dns/gtm3-address-pool-configuration) — pool health conditions, Address mapping, and status.
- [Endpoint configuration](https://www.alibabacloud.com/help/en/dns/gtm3-address-configuration) — Address health states, automatic/manual failover.
- [Health check templates](https://www.alibabacloud.com/help/en/dns/probe-template-configuration) — Ping/TCP/HTTP(S), intervals, timeouts, Host/SNI, probe locations.
- [Set load balancing policies](https://www.alibabacloud.com/help/en/dns/set-the-load-balancing-strategy) — inter-pool/inter-address policies, Sequential, Ratio, Round Robin, Nearest Source.
- [Enable an access domain and direct traffic](https://www.alibabacloud.com/help/en/dns/service-domain-name-access-and-flow.md) — enabling domains, CNAMEs, record conflicts, DNS verification.
- [GTM 3.0 FAQs](https://www.alibabacloud.com/help/en/dns/gtm3-faq) — TTL scenarios, probe source IPs, DNS errors.
- [Billing of Global Traffic Manager 3.0](https://www.alibabacloud.com/help/en/dns/gtm3-product-billing) — Subscription, Pay-as-you-go, detection tasks/probes, and logs.
