# Cutover Rehearsal, DNS Switching, and Downtime Evaluation

> **Chapter:** Migrating Systems to Alibaba Cloud  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Migrating a live user-facing application from a data center or another cloud to Alibaba Cloud, where the new platform uses VPC, ECS/ACK, ALB, RDS, OSS, RAM, monitoring, backups, and event integration services. The running example is a Java/Spring Boot order-processing service.
>
> **Expected outcome:** Have an executable, rehearsable cutover plan, safely switch DNS, verify data consistency, measure user-perceived outage duration, and know exactly when to stop or roll back.

## 1. What Is Cutover and Why Is Changing DNS Alone Not Enough?

**Cutover** is the moment and process of shifting primary serving authority from the old system (**source**) to the target system (**target**) after preparation, data migration, and testing. It is an **operational state transition of the entire service**, not simply editing an A/CNAME record in DNS.

Picture an online store with:

- Users calling **api.shop.example.com** over HTTPS.
- A Java/Spring Boot application running on VMs in the old data center.
- Legacy MySQL storing orders, customers, and payment status.
- Invoice files stored on a file server.
- A queue processing `OrderCreated` and sending emails.
- Third parties sending webhooks to that domain.

After migration, the corresponding services are planned to run on **Alibaba Cloud ACK or ECS**, behind an **Application Load Balancer (ALB)**, with data in **ApsaraDB RDS for MySQL**, files in **OSS**, permissions via **RAM/KMS**, and monitoring on **SLS/ARMS**.

If you only change DNS and let both old and new applications write to two separate databases, orders can be **lost, duplicated, or split into two irreconcilable histories**. If the new app returns HTTP 200 on health checks yet payment webhooks are blocked by WAF/ALB or TLS certificates mismatch, users still experience an outage.

### 1.1. Lesson Objectives

After this lesson, learners can:

1. Distinguish cutover, failover, migration, blue/green, canary, DNS propagation, and rollback.
2. Define the boundary for shifting traffic and the boundary for shifting data write authority.
3. Plan T-minus/T-zero/T-plus timelines, owners, and go/no-go decision points.
4. Rehearse an end-to-end cutover on Alibaba Cloud without disrupting production.
5. Configure and verify DNS switching to ALB, understanding TTLs, caches, and nameserver changes.
6. Use DTS incremental migration/CDC status as a gate before switching database writers.
7. Verify TLS, Host/SNI, WAF, ALB, networking, identity, APIs, and data consistency.
8. Measure downtime, error rates, latency, RTO/RPO, and business impact with evidence.
9. Design a rollback that handles data generated after cutover.
10. Close out migration after hypercare with an acceptance sign-off record.

## 2. Distinguishing Commonly Confused Terms

| Term | Meaning | Example |
|---|---|---|
| Migration | Moving data/systems from source to target | Old MySQL to RDS MySQL, file server to OSS |
| Cutover | Switching official primary serving system | API shifts from old edge to new ALB |
| DNS change | Updating domain records | `api.shop.example.com` CNAME pointed to new ALB |
| DNS propagation | Resolvers/clients refreshing cached records | Some clients still hit old IP during TTL |
| Failover | Switching to standby resources during an incident | RDS standby or DR region |
| Blue/green | Two ready environments, switching traffic | Old and new both running to pre-test |
| Canary | Shifting a portion of traffic or cohort | Start 1%, then 10%, 50%, 100% |
| Maintenance window | Approved time window to apply changes | 00:00–02:00 with on-call staff |
| Freeze writes | Preventing new writes on source data | API temporarily rejects new orders or shifts to unified writer |
| Rollback | Reverting to the prior state via a designed procedure | Traffic and data writer safely returned to source |
| Roll forward | Fixing the target and continuing on the new platform | Fix secret on ACK without reverting to old DB |
| Hypercare | Intensive post-cutover monitoring period | Watch for 24–72 hours per policy |
| RTO | Target maximum time to restore service | 30 minutes |
| RPO | Maximum acceptable data loss | 0 confirmed transactions or up to N minutes per BIA |

**Core point:** DNS decides where clients connect, whereas database ownership decides where data is written. These two switches must be coordinated, though they do not necessarily occur in the exact same second.

## 3. Sample Migration Architecture

~~~mermaid
flowchart LR
    U["Customers / mobile / webhooks"] --> DNS["Public DNS: api.shop.example.com"]
    DNS --> OLD["Legacy edge / API"]
    DNS --> NEW["Alibaba Cloud ALB"]
    OLD --> APP1["Old Spring Boot"]
    APP1 --> DB1[("MySQL source")]
    NEW --> APP2["New ACK checkout-api"]
    APP2 --> DB2[("Target RDS MySQL")]
    DB1 -->|"DTS: full + incremental"| DB2
    APP1 --> FS["Legacy file store"]
    FS -->|"Verified file migration"| OSS[("OSS")]
    APP2 --> OSS
    APP2 --> Q["Queue / event workflow"]
    APP2 --> OBS["SLS / ARMS / metrics"]
~~~

The diagram depicts the **parallel preparation phase**; it does not mean old and new apps may write to two independent databases simultaneously. Throughout cutover, establish a single **writer authority** or a separately proven consistent multi-writer design.

### 3.1. What Must Be Ready Before DNS Cutover

- New ALB has HTTPS listeners, certificates, and forwarding rules matching Host/path.
- ACK/ECS application is ready with exact image version, environment variables, and secrets.
- RDS has compatible schemas, data, and privileges.
- OSS holds required objects, metadata, checksums, and bucket policies.
- Queues, scheduled jobs, outboxes, callbacks, and payment systems have transition plans.
- RAM roles, KMS keys, security groups, VPC, NAT, and DNS resolution work.
- Monitoring, alerts, synthetic probes, and logs run on both systems.
- Rollback runbook, owners, and decision milestones are in place.

Never switch DNS just because Alibaba Cloud resources show **Running**. Criteria must be based on **end-to-end business journeys**.

## 4. Choosing a Cutover Strategy by Disruption Tolerance

### 4.1. Big-Bang with a Maintenance Window

High-level steps:

1. Announce maintenance.
2. Block writes to source and wait for in-flight transactions to finish.
3. Sync final data and check consistency.
4. Promote target as sole writer.
5. Switch traffic via DNS/edge.
6. Run smoke tests and reopen service.
7. Monitor during hypercare.

**Pros:** simpler consistency. **Cons:** write-unavailable period; effective downtime can be prolonged by DNS caching and connection switching.

Fits internal apps, low-transaction systems, or businesses accepting maintenance windows.

### 4.2. Near-Zero-Downtime with Incremental Replication

Before cutover, run **schema/full + incremental data migration** via Alibaba Cloud DTS so target tracks source changes. In the final window:

- Pause writes briefly.
- Wait for sync lag to fall within threshold and stabilize.
- Verify business checkpoints.
- Switch writer authority and traffic.
- Resume writes on target.

This **reduces** write-freeze duration; never label it zero-downtime without empirical measurements. DTS does not automatically change DNS, validate the new app, or evict stale client caches.

### 4.3. Blue/Green or Canary at the HTTP Layer

If old/new backends can read/write **a single coordinated data source consistently**, shift traffic gradually via ALB routing or traffic management, observe, and ramp up.

**Prerequisites:** resolve database writer boundaries, session state, schema compatibility, and idempotency first. Routing 10% of customers to a new app writing to a new DB while 90% write to the old DB is **unsafe** without a designed and tested consistency mechanism.

### 4.4. Selection Matrix

| Need | Approach to Consider | Key Risk |
|---|---|---|
| 1-hour maintenance acceptable | Big-bang + freeze writes | Outage length and DNS cache |
| Large data, tight downtime | DTS full + incremental + brief write stop | Binlogs, lag, consistency |
| Shared gateway/ingress | Blue/green at ALB/edge | Writer split, routing, and sessions |
| Small incremental shifts | Canary by cohort, path, tenant | Schema/data compatibility |
| Need post-migration failback | Pre-tested reverse sync or other data plan | Divergence and reverse replication |
| Multi-region traffic management | GTM / health-checked DNS traffic routing | DNS cache, non-instantaneous routing |

## 5. Business Impact Analysis and Success Criteria

### 5.1. Never Guess Downtime Targets

Before cutover, Product and SRE jointly define:

- User journeys that must not lose data: login, order placement, payment, invoice lookup.
- Allowed minutes of read/write downtime.
- Can the system be placed in **read-only** mode?
- May users see HTTP 503 and maintenance notices, and for how long?
- Can new requests be queued? If so, the system must **persist them durably and support replay** before acknowledging success.
- Order and payment RPO, and how third-party statuses reconcile.
- Peak business dates to avoid: flash sales, financial close, payroll days.
- Which notifications and approvers are required by regulations or SLAs.

### 5.2. Illustrative Acceptance Criteria Table

| Criterion | Assumed Target | Measurement |
|---|---|---|
| Zero lost confirmed orders | 0 | Reconciliation of IDs/outbox/payments |
| Planned write unavailability | Max 10 minutes | Synthetic create-order probe |
| End-to-end service downtime | Max 15 minutes | External probes from multiple locations |
| HTTP 5xx ratio | Not exceeding 1% in approved window | ALB + app metrics |
| P95 checkout latency | Under 1.5 seconds once stabilized | ARMS/tracing |
| Database incremental lag before freeze | Under 5 seconds and stable | DTS console + checkpoint |
| Target database writer | Solely target after commit | DB sessions and app telemetry |
| TLS/Auth/Webhook | 100% critical checks PASS | Synthetic and integration tests |
| Rollback readiness | Executable within 20 minutes if still safe | Runbook drill |
| Monitoring/alerts | Complete, data flowing from both paths | SLS/ARMS/ALB/dashboards |

**Values are illustrative for learning**, not Alibaba Cloud commitments. Choose thresholds matching approved SLO/RTO/RPO and keep written sign-off.

### 5.3. Go/No-Go Criteria Must Be Measurable

Never write "system looks okay." Example:

- DTS is in incremental stage with zero error records;
- Writes are frozen, zero new source transactions;
- Source/target data checkpoints match;
- Synthetic order via target succeeds;
- Zero critical TLS/Host/WAF errors;
- Full on-call roster present, on-call authorized to roll back;
- Old edge remains available during dual-DNS window;
- Target quotas/IPs/capacity handle peak load.

If any critical condition is FAIL or UNKNOWN, defer or secure formal risk acceptance; never guess it as PASS.

## 6. Division of Responsibilities and Decision Authority

| Role | Before Cutover | At T0 | After Cutover |
|---|---|---|---|
| Cutover commander | Author runbook, align owners | Issue GO/STOP/ROLLBACK orders | Close out results and incidents |
| Business owner | Approve maintenance and impact | Decide service acceptability | Confirm business operations |
| DBA/Data lead | DTS, backups, checkpoints, writer | Freeze/sync/commit DB | Reconcile data |
| Platform/SRE | VPC, ACK/ECS, ALB, autoscaling | Traffic shift, monitoring | Capacity, hypercare |
| DNS/Network owner | TTLs, records, certificates, routes | Flip records, inspect resolvers | Maintain old edge and watch caches |
| App lead | APIs, jobs, sessions, feature flags | Smoke tests and enable writes | Monitor errors/latency |
| Security/Compliance | RAM, KMS, WAF, audit, PII | Control risky changes | Audit and credential cleanup |
| Incident scribe | UTC timestamps, commands, evidence | Log every decision | Draft downtime report |
| External integrations owner | PSP/webhook/email/SMS | Verify callback routes | Reconciliation and backlog |

**Appoint one single commander** to coordinate sequence. Never let DBA, DNS owner, and app owner apply config changes on independent clocks without a unified "ready → freeze → commit → route" chain.

### 6.1. Controlled Change Approval

A change ticket should contain:

- Domain details, source/target endpoints, and region.
- Scope of impacted transactions.
- Maintenance window in local timezones and UTC.
- Runbook version and Git commit.
- Checkpoint/snapshot backups, RPO/RTO targets.
- Forward/rollback options.
- Commit authority and verifiers.
- War-room/bridge channel, contacts, and stop conditions.

## 7. Cutover Rehearsals Cannot Be Skipped

### 7.1. What Is a Dry-Run?

A **dry-run** rehearses the migration sequence on staging or an equivalent environment using synthetic or anonymized data, timing each step, catching errors, and refining the runbook.

Never treat "new app deployed on ACK" as a cutover rehearsal. You must test **writer switching, routing, DNS, validation, rollback, keeping the old edge, and handling stale clients**.

### 7.2. Rehearsal Levels

| Level | Scope | Value |
|---|---|---|
| Tabletop | Walk through runbook on paper | Catches ambiguous steps, missing owners, missing rights |
| Preflight technical | Test network, certs, RDS, OSS, ACK, probes | Catches invalid connections and permissions |
| Functional cutover lab | Switch dummy app/data + lab DNS | Measures downtime, lag, rollback |
| Load/performance rehearsal | Simulated near-peak traffic, cut over under load | Verifies headroom/timeouts/retries |
| Failure injection | DTS lag, stale resolvers, target 5xx | Validates STOP/ROLLBACK |
| Full dress rehearsal | Simulates time window, on-call staff, decisions | Tests end-to-end coordination |

### 7.3. Environment Equivalence

A lab with a 1 GB database does not prove a 2 TB production restore/initial sync finishes in the same time. For trustworthy tests:

- Representative data size and cardinality.
- Realistic write/read/queue rates.
- Network topology/VPC/NAT/firewalls close to production.
- Matching ALB/ACK node pools/engine versions.
- Compatible schemas, indexes, and constraints.
- External integration stubs sufficient to test callbacks/timeouts.
- RAM/KMS/CORS/cert permissions configured close to reality.
- Preserve secrecy; never copy raw PII/credentials into labs.

Where full parity is impossible, document **differences and measurement confidence**.

## 8. T-Minus, T-Zero, and T-Plus Timeline

A cutover might follow this plan (illustrative milestones; adapt per BIA):

| Milestone | Task | Evidence / Owner |
|---|---|---|
| T-14 days | Inventory dependencies, assess RTO/RPO, start DTS full sync | Data/platform |
| T-7 days | End-to-end rehearsal #1, refine runbook | All leads |
| T-3 days | Complete app/API tests, WAF, DNS, TLS, backups | SRE/security |
| T-2 days | Lower record TTL per DNS edition support | DNS owner |
| T-1 day | Verify old TTL expired, DTS lag stable | DNS/DBA |
| T-4 hours | Freeze releases, confirm support/on-call, final backup | Commander |
| T-1 hour | Preflight ALB, ACK, RDS, OSS, queues, security | Tech leads |
| T-15 min | War-room, final GO/NO-GO, verify probes | Commander |
| T0 | Enable write freeze, drain requests/jobs, mark checkpoint | App/DBA |
| T+5 min | Confirm incremental sync caught up and consistent | DBA |
| T+8 min | Switch database writer to target and verify | DBA/App |
| T+10 min | Switch edge/DNS, allow traffic per plan | DNS/SRE |
| T+15 min | Run E2E checks, watch 5xx/latency/orders | QA/SRE |
| T+30 min | Approve GO or trigger rollback before deadline | Commander |
| T+2 hours | Reconcile backlog/callbacks/data | App/Data |
| T+24–72 hours | Hypercare and tuning, decide decommission | All leads |

**Never follow this hypothetical schedule as a literal clock.** If the T+5 minute step has not finished, never blindly proceed to T+8 minutes. Runbooks advance on **state-transition gates**, not wall-clock alarms.

## 9. DNS Propagation Delay: TTL Is Necessary but Insufficient

### 9.1. How DNS Caching Works

**TTL (Time to Live)** is how long a resolver may cache a DNS response. When authoritative DNS updates a record, recursive resolvers can still serve the old answer until TTL expires. ISP resolvers, corporate DNS, browsers, JVM/mobile apps, and connection pools can keep clients hitting the old address even longer.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Recursive resolver
    participant A as Authoritative DNS
    C->>R: Resolve api.shop.example.com
    R->>A: Cache miss -> query
    A-->>R: Old endpoint, TTL=3600
    R-->>C: Old endpoint
    Note over A: Operator changes record at T0
    C->>R: Resolve again before expiry
    R-->>C: Still old endpoint from cache
    Note over R: TTL expires
    C->>R: Resolve
    R->>A: Fresh query
    A-->>R: New ALB endpoint
    R-->>C: New endpoint
~~~

Per Alibaba Cloud DNS docs, brand-new uncached records take effect quickly, whereas **modified/deleted records** usually wait for old cached TTLs to expire. Some recursive resolvers cache longer than the set TTL; therefore **there is no single exact global DNS cutover instant**.

[Docs: DNS resolution effective time](https://www.alibabacloud.com/help/en/dns/pubz-parse-effective-time-faq).

### 9.2. Lowering TTL Must Happen Early Enough

Example:

- Current TTL: **3600 seconds**.
- Desired cutover TTL: **300 seconds**.
- T-2 days: lower TTL from 3600 to 300.
- Wait **at least one old TTL cycle** (plus buffer per policy and resolver behavior).
- Verify live resolvers reflect the new TTL before T0.
- T0: change the record value from old endpoint to new ALB.
- Keep the old endpoint useful after T0 for long-caching clients/resolvers.

**Wrong way:** lowering TTL from 3600 to 60 at T0 and immediately editing the record. Many resolvers already cached the 3600-second TTL and cannot be forced to flush early.

### 9.3. Low TTL Does Not Mean Zero Downtime

A 60- or 300-second TTL is only part of the equation. Observed transition time also depends on:

- Recursive resolvers honoring or overriding TTLs.
- Browser/mobile/JVM DNS caches.
- HTTP Keep-Alive, HTTP/2, and WebSocket long-lived connections.
- Proxies/CDNs and internal/private DNS caches.
- IPv4 `A`, IPv6 `AAAA`, CNAME chains, or alias records.
- Session affinity, TLS, and retry settings.
- Resolver monitoring across networks/regions.

Hence **keep the old path operational or forward traffic under control** rather than shutting down the source right after updating DNS.

### 9.4. Changing DNS Records vs. Changing NS Nameservers

| Action | What Changes | Caveats |
|---|---|---|
| Change A/CNAME | IP or DNS target of one hostname | Bound by old record TTL and caches |
| Change TXT/MX | Verification or mail routing | Other services may be impacted |
| Change authoritative NS | DNS provider for the entire zone | NS delegation caches at registrar/TLD can linger |
| Change CNAME to ALB | App edge target | TLS/Host/routing and DNS caching |
| Change DNS via GTM | Answers based on health/weights | DNS-level steering; does not move open connections |

According to Alibaba Cloud, changing nameservers can take **up to ~48 hours** to propagate on some TLDs; if migrating DNS hosting, keep zone records **identical on both old and new DNS providers** during transition. [Alibaba Cloud DNS NS FAQ](https://www.alibabacloud.com/help/en/dns/pubz-dns-server-related-faq).

**Avoid bundling an unnecessary authoritative DNS migration into the application cutover window**; if needed, run it as a separate project phase.

## 10. CNAME for Alibaba Cloud ALB and Mandatory Checks

### 10.1. Pointing a Domain to ALB

For a public ALB, the recommended setup is a **CNAME on your enterprise-owned domain** pointing to the **ALB instance's DNS name**.

~~~text
Hostname: api.shop.example.com
Record type: CNAME
Record value: <your-alb-dns-name-provided-by-console>
TTL: <reviewed-value-supported-by-your-DNS-edition>
~~~

**Do not pin one AZ's EIP/VIP into an A record instead of using CNAME without a specific reason and failover mechanism.** Using the ALB CNAME allows ALB to return healthy zone addresses if a zone fails.

Per updated ALB docs, **the new instance's ALB DNS name must not be used directly as a business access URL**. Direct requests can receive 403 or a rejection page; use a custom domain and proper CNAME. [Docs: Configure CNAME for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb).

### 10.2. Pre-Cutover Verifications

- ALB public/private mode and matching AZ vSwitches.
- HTTPS listener, backend server group, ports, paths, forwarding rules.
- Certificate SAN/CN matches **api.shop.example.com**, not just the ALB name.
- Does WAF/CDN/routing use another domain or forwarding mechanism?
- Access controls, Security Groups, Network ACLs permit end users and health checks.
- Health check path reflects readiness without over-relying on slow dependencies.
- External provider callbacks/webhooks allowlist IPs or hosts?
- CORS origins, OAuth callback URIs, cookie `Domain`/`SameSite`/`Secure`, and CSP verified.
- If using IPv6, `AAAA`/dual-stack or clear plan in place.
- If the hostname is an apex domain, standard CNAME may be unsuitable; evaluate ALIAS/ANAME or supported DNS products separately.

### 10.3. Limitations of ALB Health Checks

ALB runs health checks to steer away from unhealthy backends, yet when **every backend in a server group is unhealthy**, ALB triggers a **fail-open** mechanism in some situations and still forwards requests to them. Never assume health checks alone guarantee safety; pair them with business synthetic probes and 5xx SLIs. [ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

## 11. Read-Only Pre/Post DNS Verification Tools

Examples use **api.shop.example.com** illustratively, not a real enterprise domain.

### 11.1. Querying Multiple Resolvers

~~~bash
# Current environment's resolver
dig api.shop.example.com CNAME +noall +answer
dig api.shop.example.com A +noall +answer

# Public resolvers (use only per permitted network policy)
dig @1.1.1.1 api.shop.example.com A +noall +answer
dig @8.8.8.8 api.shop.example.com A +noall +answer
dig @223.5.5.5 api.shop.example.com A +noall +answer

# Trace full DNS resolution chain and authoritative delegation
dig +trace api.shop.example.com
~~~

On Windows, use **`nslookup`**:

~~~powershell
nslookup -type=CNAME api.shop.example.com
nslookup api.shop.example.com 223.5.5.5
~~~

These are read-only DNS commands. Identical results across a few public resolvers **do not prove** all users switched; combine with real network telemetry and external probes.

### 11.2. Authoritative Answer vs. Recursive Cache

- Querying the authoritative DNS server proves the new record is published.
- Querying recursive resolvers shows what clients in that network may receive.
- Application DNS caches and connection pools can still hold old addresses.

Always record TTL, UTC time, resolver, A/AAAA/CNAME, and the returned answer—not just a screenshot from an admin laptop.

### 11.3. Health-Checking the Target Before Switching the Domain

**Preferred:** set up an approved pre-cutover hostname like **cutover-lab.shop.example.com** or **preprod-api.shop.example.com**, CNAME it to the new ALB, bind valid TLS and Host forwarding rules, and run end-to-end synthetic API tests on that hostname.

Never run `curl https://alb-name...` to judge production ALB readiness, since ALB DNS names are not intended for direct access. If you must test the production domain pre-cutover, use a test setup preserving TLS SNI and `Host` (such as routing inside a private test environment), e.g., `curl --connect-to` after the network owner confirms the endpoint/test support.

Example check on a **preprod hostname with configured certificate and backend rules**:

~~~bash
curl --fail-with-body --silent --show-error \
  --connect-timeout 3 --max-time 10 \
  https://preprod-api.shop.example.com/actuator/health/readiness
~~~

`--fail-with-body` requires a curl version supporting that flag. The Actuator path works only if Spring Boot Actuator and readiness probes are enabled.

## 12. Weighted DNS Traffic and GTM: When to Use?

To distribute traffic across edges/regions, Alibaba Cloud **Global Traffic Manager (GTM)** provides policy routing, health checks, and failover at the **DNS layer**.

- GTM returns target addresses per policy; **user requests do not proxy through GTM** like an HTTP proxy.
- Distribution happens per DNS answer/recursive resolver, so setting weight 10 **does not guarantee exactly 10% of HTTP requests** hit the target.
- Resolver caches and persistent HTTP connections can stick to old paths.
- A global health check does not prove business orders commit cleanly.
- Cross-region cutovers must evaluate RPO, data residency, DB writer, and session state.

If both old and new services sit behind a shared edge controlling ALB backends/forwarding rules, HTTP-layer traffic shifting offers finer control and faster rollback than DNS edits. Avoid proxy loops and verify backend health/capacity.

[Alibaba Cloud GTM 3.0](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction).

## 13. DTS: Migrating Data Before Switching Writers

### 13.1. Full Migration and Incremental Migration

**Data Transmission Service (DTS)** migrates data across many databases. For MySQL → RDS MySQL:

- **Schema migration:** creates table definitions, indexes, and supported objects.
- **Full data migration:** copies historical data.
- **Incremental data migration:** reads binlogs/changes to keep target updated while source keeps accepting writes.

To minimize write downtime, configure **schema + full + incremental together from the start**, rather than running full-only and enabling incremental later with a gap in between. [DTS migration FAQ](https://www.alibabacloud.com/help/en/dts/faq).

### 13.2. DTS Precheck

| Check | Why It Matters |
|---|---|
| Source and target engine/version | Prevents incompatible SQL/types/DDL |
| Binlog mode/format and retention | DTS needs an unbroken change stream |
| RAM/DB account permissions | Least-privilege yet sufficient migration rights |
| Network/VPC/VPN/allowlists | DTS reads source and writes target |
| DDL freeze | Certain DDL mid-migration can break tasks |
| Primary keys/unique constraints | Needed to preserve row semantics |
| Unsupported objects/triggers/events | May require separate migration and ordered enabling |
| Target capacity/storage/IOPS | Full load and replication can overload target |
| Character set/time zone/collation | Easily skews application data |
| Long transactions | Pins logs and delays cutover |
| Continuous CDC monitoring | Brief low lag is insufficient if job is unstable |
| Data validation | Row counts, checksums, business invariants |

Per MySQL DTS docs, binlog retention, DDL/trigger compatibility, and certain sources have strict limits. Never apply one default config to every database engine. [DTS MySQL precautions](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database).

### 13.3. Do Not Confuse DTS Lag with Full Data Consistency

During long idle periods without writes, DTS's timestamp-based lag calculation may not reflect what you expect. Always:

- Watch task state, warnings, throughput, and errors.
- Use a properly designed checkpoint/heartbeat.
- Stop source writes at cutover.
- Wait for a stable **Undelayed** incremental status.
- Reconcile business data up to the cutover mark.

**Lag = 0 does not guarantee all tables, triggers, events, OSS files, or side effects were migrated.**

## 14. Switching Write Authority: More Critical Than Changing DNS

### 14.1. Single-Writer Model

~~~mermaid
stateDiagram-v2
    [*] --> SOURCE_WRITES
    SOURCE_WRITES --> WRITES_FROZEN: T0 / stop accepting new writes
    WRITES_FROZEN --> SOURCE_DRAINED: active transactions complete
    SOURCE_DRAINED --> TARGET_CAUGHT_UP: DTS incremental synced
    TARGET_CAUGHT_UP --> TARGET_WRITES: verify consistency / transfer writer
    TARGET_WRITES --> HYPERCARE: route + validate user journeys
    HYPERCARE --> COMPLETED: approved stable
~~~

**Invariant:** never allow two independent writers without a formal dual-write/conflict-resolution design.

Components to stop/switch:

- DB-writing `POST`/`PUT`/`PATCH`/`DELETE` APIs.
- Background schedulers, cronjobs, queue consumers.
- Payment/webhook handlers, batch imports.
- Admin tools, database clients, ETL integrations.
- Cache warming/jobs causing side effects.
- Monitoring agents or DTS accounts causing unintended secondary writes.

### 14.2. Approaches During Write Freeze

Three options, each with limits:

1. **Maintenance mode:** return HTTP 503 with an informative payload; optionally include `Retry-After`, though **never assume every client retries automatically**.
2. **Read-only mode:** allow non-mutating business `GET`s while blocking write operations.
3. **Durable intake queue:** accept requests and acknowledge only once durably persisted; requires idempotency, ordering, and accurate post-cutover replay.

Never return HTTP 200 "order placed" if the request only sits in volatile memory that vanishes on server restart. For payments, reconcile PSP state and idempotency keys.

### 14.3. Reference DTS Cutover Sequence

Official DTS docs outline the workload switchover procedure:

1. DTS is in **Incremental Data Migration**, Undelayed or low lag.
2. **Stop write traffic** to source and confirm zero active write sessions remain.
3. Wait for DTS to return to **stable Undelayed** (docs give an example requirement of at least one minute) after stopping writes.
4. Pause/stop DTS per **current procedure and task type**.
5. If failback is needed, prepare reverse migration/synchronization per guide; never treat DNS rollback as data rollback.
6. Only once an approved data mark is established, switch the application writer to target and resume traffic.

[Official docs: DTS Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1).

**Note:** DTS docs include steps to temporarily permit source writes when setting up a reverse task under a specific workflow. Never follow lines mechanically while ignoring the app write lock: DBAs must coordinate so **source DB accepts zero new business writes once target becomes writer**, avoiding two tasks fighting over data.

## 15. Stale DNS Clients While the Old App Still Runs

### 15.1. The Problem

At T0, CNAME shifts to the new ALB, yet some clients retain cached old endpoints. If the old app still writes to source MySQL while the new app writes to target RDS, data diverges.

Choose how to handle the old endpoint after T0:

| Option | When to Use | Risks / Limits |
|---|---|---|
| Old edge reverse-proxies requests to target | Proxy support, matching TLS/Host/headers | Extra hop, rate limits, identity, latency |
| Old app reads/writes **the same authoritative target DB** | Old app compatible with schema, network, secrets | Both app versions writing simultaneously need compatibility |
| Old edge returns maintenance to stale clients | Business accepts brief downtime | Long-caching clients keep seeing errors |
| Controlled dual-write | Custom tested consistency/idempotency design | Complex; high risk of lost/duplicate data |
| GTM/ALB steering at common edge | Shared edge pre-built | TTL/state/capacity still need verification |

**Never let the source DB freely accept writes post-cutover** just to "stay compatible with DNS caches." Having the old edge proxy to the target, when designed properly, keeps stale clients on one backend writer without immediate reverse sync.

### 15.2. Multi-State Systems That Must Move Together

Items potentially needing coordinated transition:

- WebSocket/streaming sessions: drain or reconnect with notice.
- Background job schedulers: enforce single leader/single job authority.
- Payment callbacks: allowlists and webhook URLs, token/signature verification.
- OAuth redirect URIs: pre-registered URI lists.
- Cookies/session storage: compatible `Domain`, `Secure`, `SameSite`, and signing keys.
- Queue consumers: prevent old/new clusters from processing the same event twice.
- Object uploads/downloads: OSS buckets/keys, signed URLs, and CORS.
- Email delivery: avoid duplicates on replay.
- Webhook retries: idempotency on target.

## 16. Real Rollback Planning

### 16.1. Traffic Rollback Differs from Data Rollback

If target accepted **500 new orders** post-cutover, switching DNS back to source makes those 500 orders **vanish from users' view**, even though they remain in target RDS. If the old app cannot read the new schema or reverse CDC is missing, DNS rollback loses customer-visible data.

Define clearly:

1. **Rollback window**: until when is returning to source permitted?
2. **Data authority**: which store accepts writes right now?
3. **Reverse replication**: is target→source replication supported, configured, and tested?
4. **Reconciliation**: how are orders, payments, queues, OSS, and callbacks recovered?
5. **Schema compatibility**: which code/schema version runs at source?
6. **Traffic routing**: will clients caching the new ALB still be served if DNS reverts?
7. **Fencing**: how do you stop the old or new side from writing by mistake?

### 16.2. Rollback Strategies

| Strategy | When Suitable | Conditions |
|---|---|---|
| Abort before opening target writes | Cutover has not created new data | Can switch route back to source with un-diverged data |
| Roll forward on target | Small config/redeploy bug, target data is good | Faster fix than rollback, with guardrails |
| Fail back via reverse DTS | Supported reverse incremental task in place | Pre-configured/tested, lag, consistency |
| Read-only + reconcile | Data divergence or uncertain payments | Freeze writes, reconcile, decide |
| Restore from backup | Severe logic error/corruption | RPO/RTO, PITR, avoid overwriting newer data |

Reverse DTS is **conditional and must be pre-configured** for compatible sources/targets; it cannot usually be spun up in seconds mid-crisis. Where reverse sync is unsupported, rolling back after target business writes may be unfeasible in a short window.

### 16.3. Safe Stop Rules

If duplicate transactions or dual writers are detected, **never flip DNS back and forth**. Prioritize:

- Stopping writes under control.
- Capturing evidence, checkpoints, and logs.
- Identifying the authoritative store.
- Reconciling with payment providers and the event bus.
- Choosing roll-forward or failback jointly with DBA/data owner.
- Reopening traffic only after consistency is confirmed.

### 16.4. Dual-Run Window

Keep old edge/source infrastructure alive temporarily to handle cached clients, without necessarily allowing old DB writes. Decommission only once:

- DNS queries/old-edge requests drop below threshold.
- Zero callbacks or workers still rely on the old endpoint.
- Data reconciliation is complete.
- Business owner approves closing hypercare.
- Source backups/retention are established.
- IAM/credential cleanup and billing checks are governed.

## 17. How Is Downtime Measured?

### 17.1. Planned Window Does Not Equal Actual Downtime

A 01:00–03:00 maintenance window is the authorized change window—**not** necessarily 120 minutes of outage. Conversely, if DNS caching breaks a subset of users past 03:00, actual impact extends beyond the window.

Record explicit definitions:

- **Start:** first instant a critical journey fails success criteria.
- **End:** instant the journey returns to meeting approved criteria **and stays stable long enough**.
- **Population:** customer cohorts, regions, ISPs, APIs, mobile/web.
- **Metric:** request success, order creation success, 5xx, timeouts, latency.
- **Threshold:** whether brief glitches on a single probe count as downtime per SLO.

### 17.2. Outage Duration Formula

For a contiguous period of unavailability:

\[
D = T_{\mathrm{recovered}} - T_{\mathrm{unavailable}}
\]

Example:

~~~text
00:58:00  War-room starts
01:00:00  Write freeze enabled
01:02:30  Synthetic create-order begins returning maintenance
01:06:00  DTS lag hits 0, verify checkpoint
01:08:00  Target writer enabled
01:09:30  DNS CNAME updated
01:13:00  Synthetic create-order passes from 3 probes
01:15:00  Confirmed stable across multiple probe cycles

Actual measured downtime (by definition):
  01:02:30 -> 01:15:00 = 12 minutes 30 seconds

Write freeze total:
  01:00:00 -> 01:08:00 = 8 minutes

Change window:
  Started 00:58, still monitoring past 01:15
~~~

Do not label the 8-minute write freeze as total downtime if read APIs still worked or if stale clients failed afterward. Report metrics under their **exact observation conditions**.

### 17.3. Synthetic Probes Have Measurement Resolution

If a probe runs every 30 seconds, actual failure onset may fall between two ticks. Measurements are **estimates with error bounds**, not millisecond-exact timestamps.

To raise confidence:

1. Probe from multiple regions/networks.
2. Measure both DNS resolution and HTTP/TLS/critical journeys.
3. Log UTC timestamps, status, duration, route/source.
4. Separate probe network glitches from real system outages.
5. Correlate with request logs at old/new edges, ALB, and app.
6. Cross-check against real order data and synthetic transactions.

## 18. Post-Cutover RPO: Do Not Rely Solely on Replication Lag

**RPO** measures potential data loss during recovery, not DNS latency. At cutover, the target may be **zero lost orders already confirmed to customers**.

Measurements:

- Record source timestamp/checkpoint and transaction ID before freezing.
- Save the list or watermark of required orders/payments/outbox rows.
- Verify target contains those transaction IDs.
- Check for missing/duplicate records or wrong states.
- Reconcile with payment gateway, OSS invoices, and message consumers.
- Log requests in-flight at freeze and their final outcomes.

### 18.1. Row Counts Are Insufficient

Two DBs with identical **`COUNT(*)`** can still hold different records. Checks should cover:

- Primary keys, unique constraints, foreign keys.
- Group/partition checksums/hashes or approved validation tools.
- Business invariants, payment/order totals by period and status.
- Timezone, character set, decimal precision, and NULL semantics.
- Missing / duplicate outbox messages.
- Event ordering, retries, and dead-letter queues.

For large datasets, combine incremental validation and justified sampling with full/critical-domain validation per risk. **Avoid heavy full-table scans during production peak** just to produce a consistency report.

### 18.2. Example Read-Only Point-in-Time SQL

~~~sql
-- Illustrative only: schema and timezone must match reality
SELECT COUNT(*) AS total_orders
FROM orders
WHERE created_at < '2026-11-29 01:00:00';

SELECT status, COUNT(*) AS n
FROM orders
WHERE created_at < '2026-11-29 01:00:00'
GROUP BY status;
~~~

These queries give aggregate counts only; they **do not prove** zero row discrepancies. Reconcile on PKs/transaction IDs and corresponding side-effect states.

## 19. Measuring Error Ratios and Downtime Budgets

### 19.1. Error Ratio During Cutover

One formulation:

\[
\mathrm{ErrorRatio} =
\frac{\mathrm{Failed\ eligible\ requests}}
{\mathrm{Total\ eligible\ requests}}
\]

Define **eligible requests**: valid 401/403 responses from bad client tokens are not availability failures, whereas 503 maintenance responses may still impact customers and must be reported per SLO definitions.

### 19.2. Prioritize Business SLIs

| SLI | What It Detects |
|---|---|
| HTTP availability | Valid HTTP 2xx/3xx vs. 5xx responses? |
| Checkout success | Are valid orders persisted and confirmed? |
| Payment reconciliation | Captured payments missing corresponding orders? |
| P95/P99 latency | Are users experiencing unacceptable slowness? |
| DNS answer by resolver | Are clients pointed to old or new? |
| Old/new traffic share | Are stale clients still hitting old edge? |
| ALB backend health | Enough healthy backends to handle load? |
| RDS errors/connection pools | Is the data writer working cleanly? |
| DTS lag/status | Has data sync reached the cutoff? |
| Queue lag/retries | Are side effects backing up? |
| OSS 403/404/5xx | Are files and policies in sync? |
| TLS/auth failures | Are certificates and identities right? |

### 19.3. Short- and Long-Window Alerting

- **Fast burn:** checkout fails sharply within minutes post-cutover → consider immediate rollback.
- **Slow burn:** 1–2% errors affecting one ISP or cohort → investigate stale DNS, tokens, and cookies.
- **No data:** missing metrics from a region/network → status UNKNOWN, never assume 100% success.
- **Long-tail:** stale clients, webhooks, and legacy mobile apps hours/days later require dedicated monitoring.

## 20. Load Testing, Connection Draining, and Capacity Before T0

### 20.1. Do Not Test HTTP Health Alone

A new ALB/ACK setup may handle 100 RPS cleanly yet fail at 2,000 RPS due to:

- RDS connection pool oversized/undersized or insufficient `max_connections`.
- Node pools or vSwitches running out of IPs/ENIs.
- OSS throughput/latency differing from the old file server.
- NAT Gateway/egress throttling.
- TLS handshakes and WAF rule overhead.
- Slow rollouts from ACR image pulls.
- Autoscaler delay provisioning ECS nodes.
- Cold caches, Hibernate/connection warm-up.
- Untuned Spring Boot thread pools/GC.

### 20.2. Test Types

- Smoke tests for core read/write APIs.
- Load tests at **steady-state expected RPS**.
- Burst tests near peak with guardrails.
- Soak tests to uncover connection/memory leaks.
- Single-node/AZ failover tests if within exercise permissions.
- TLS handshake, HTTP/2/WebSocket tests matching real clients.
- Connection draining when removing old servers.
- Queue backlog/replay tests after a write pause.

**Never fire load tests at production or third-party services without approval.** Tests need rate limits, dummy data, and abort paths.

## 21. Pre-Cutover Safety Checklist

### 21.1. Infrastructure/Network

- [ ] Correct Alibaba Cloud account, region, VPC, vSwitch, and AZs.
- [ ] ECS/ACK has sufficient nodes/Pods and failover capacity.
- [ ] ALB HTTPS listeners, domain routing, and backend health work.
- [ ] TLS certificate matches Host, CA chain, and SNI properly.
- [ ] WAF/Security Groups/Network ACLs do not block users or health checks.
- [ ] OSS endpoints and bucket policies tested.
- [ ] DNS record type/TTL/caching confirmed; old records backed up.
- [ ] Quotas, IP headroom, DNS changes, and fallback routing ready.

### 21.2. Database/Data

- [ ] Full + incremental DTS tasks healthy with zero blocker alerts.
- [ ] Sufficient binlog retention; schema/DDL frozen as required.
- [ ] Target RDS has indexes, constraints, and engine compatibility.
- [ ] Consistency/reconciliation tested on business-critical tables.
- [ ] Source and target backups/PITR approved.
- [ ] Source write-freeze procedure and active-session check ready.
- [ ] Single writer authority defined post-cutover.
- [ ] Reverse sync or forward-only rollback policy approved.
- [ ] Queues/outbox/OSS files/callbacks have consistency plans.

### 21.3. Operations/Business

- [ ] Cutover commander and step owners present.
- [ ] Maintenance notices and customer support prepared if needed.
- [ ] Synthetic probes active from multiple networks.
- [ ] Dashboards for 5xx/latency/checkout/DB/DTS/ALB ready.
- [ ] Runbook specifies STOP/ROLLBACK decision deadlines.
- [ ] All commands/endpoints reviewed; zero secrets in docs.
- [ ] Scribe assigned to log UTC timeline and evidence.
- [ ] Go/no-go approved by business owner.
- [ ] Hypercare, on-call, and post-cutover data reconciliation scheduled.

## 22. Runbook: Preparing the New Environment

### Step 1 — Inventory and Confirm Dependencies

List source and target:

~~~text
Source:
  legacy-edge / Java API / MySQL / file store / queue / DNS / IDP

Target:
  ALB + WAF / ACK / RDS / OSS / queue / RAM + KMS / SLS + ARMS

External:
  payment provider, webhook allowlist, email/SMS, OAuth client,
  mobile apps, DNS registrar, corporate proxy
~~~

Mark for each: owner, which request paths it serves, domains/credentials used, test method, and rollback.

### Step 2 — Separate Testing Traffic from Data Migration

Never enable target production writes before data is consistent. To test the target:

- Use dummy/lab data or isolated snapshots.
- Use a staging hostname with a valid HTTPS cert and routing.
- Block unintended production callbacks.
- Use only test accounts and idempotency keys in E2E tests.

### Step 3 — Run DTS Prechecks and Migration

Record task IDs, source/target endpoints, engine versions, selected tables, excluded objects, binlog retention, and lag history. For objects not fully supported by DTS, maintain a separate migration and test list.

### Step 4 — Prepare the Old-Edge Plan

Decide whether the old edge post-T0 will:

- Forward requests to target;
- Serve read-only with clear notices;
- Return conditional maintenance pages.

Test old-edge behavior with stale clients, cookies, TLS, and webhooks.

### Step 5 — Prepare Rollback Before GO

Never invent a rollback plan **after** production writes land on target. Verify restore/reverse CDC constraints and permissions before T0.

## 23. Runbook: T0 Sequence with Decision Gates

~~~mermaid
flowchart TD
    A["Preflight PASS, war-room ready"] --> B{"GO approved?"}
    B -- "NO" --> STOP["Postpone and keep source running"]
    B -- "YES" --> C["Freeze writes + drain old jobs"]
    C --> D{"Active writes = 0?"}
    D -- "NO" --> HALT["Halt, locate remaining writer"]
    D -- "YES" --> E["DTS caught up + data checkpoint"]
    E --> F{"Consistency PASS?"}
    F -- "NO" --> HALT
    F -- "YES" --> G["Assign target as sole writer"]
    G --> H["Target end-to-end write tests"]
    H --> I{"Critical tests PASS?"}
    I -- "NO" --> DEC["Roll forward / controlled rollback"]
    I -- "YES" --> J["Switch ALB/DNS route"]
    J --> K["Monitor DNS clients + business SLI"]
    K --> L{"Guardrail breach?"}
    L -- "YES" --> DEC
    L -- "NO" --> HYPER["Hypercare and reconciliation"]
~~~

### 23.1. Essential Decision Gates

**GO-1: before freeze.** All preflights PASS and owners present.

**GO-2: before switching data writer.** Zero source writes remain, DTS caught up, checkpoint consistent.

**GO-3: before changing DNS.** Target serves real requests on a valid staging domain/test path; source no longer holds data authority.

**GO-4: before closing hypercare.** No critical errors, backlog and business data reconciled, stale clients within acceptable bounds.

**Any NO/UNKNOWN at a critical gate** halts execution or triggers an approved risk review.

### 23.2. Do Not Bundle Unrelated Changes at the Same Time

Avoid simultaneously switching DNS while:

- Upgrading RDS major version.
- Applying breaking schema changes.
- Rotating certificates/KMS keys.
- Enabling untested WAF rules.
- Changing session strategy.
- Switching payment providers.
- Editing OSS deletion policies.

Every extra change multiplies hypotheses during an outage. If unavoidable, assess dependencies and prepare dedicated rollbacks.

## 24. Document-Only YAML Runbook Template

~~~yaml
cutover:
  changeId: MIGRATION-CHECKOUT-EXAMPLE
  environment: staging
  businessJourney: create-order
  source:
    edge: legacy-edge.example.net
    database: source-mysql
  target:
    edge: approved-alb-custom-domain
    database: target-rds
    objectStore: oss-invoices
  dns:
    hostname: api.shop.example.com
    recordType: CNAME
    oldTtlSeconds: 3600
    plannedTtlSeconds: 300
    originalRecordBackup: required
  data:
    replicationMode: full-plus-incremental
    writerMode: single-writer
    freezeOldWrites: required
    checkDtsLag: required
    consistencyCheckpoint: required
  guardrails:
    maxWriteUnavailableMinutes: 10
    maxBusinessDowntimeMinutes: 15
    maxHttp5xxPercent: 1
    allowMissingConfirmedOrders: false
  approvals:
    businessOwner: required
    dataOwner: required
    cutoverCommander: required
  monitoring:
    - synthetic-create-order
    - alb-5xx
    - spring-checkout-success
    - dts-lag
    - rds-writer-sessions
    - queue-backlog
  rollback:
    beforeTargetWrites: return-to-source-if-consistent
    afterTargetWrites: require-data-reconciliation-or-verified-reverse-sync
  result: NOT_EXECUTED
~~~

**Not directly executable ROS/DTS schema.** This is a decision record/runbook template. Replace all addresses, TTLs, and thresholds with approved configurations.

## 25. Measuring with Simple Synthetic Probes in the Lab

A read-only script runnable from an isolated observer host to measure health endpoints periodically:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

URL="https://preprod-api.shop.example.com/actuator/health/readiness"

for i in 1 2 3 4 5 6 7 8 9 10; do
  date -u +"%Y-%m-%dT%H:%M:%SZ"
  curl -sS -o /dev/null \
    --connect-timeout 3 --max-time 10 \
    -w "status=%{http_code} total_seconds=%{time_total}\n" \
    "$URL" || true
  sleep 10
done
~~~

**Limitations:**

- Script measures HTTP health only; it does not prove checkout business success.
- Timeouts or network failures must log exit codes/mark FAIL; `|| true` only keeps the loop running, never turning failure into success.
- Run concurrently from multiple locations and store timestamped outputs in observability tools.
- Never log credentials, tokens, or PII-bearing requests.
- To measure downtime accurately, use scheduled probes with enough samples, synchronized clocks, and stated error margins.

### 25.1. Synthetic Transaction

A better E2E test:

1. Create an order using a test account and idempotency key.
2. Receive valid order ID and success status.
3. Read back the order by ID.
4. Verify DB commit and outbox event presence.
5. Verify webhook/callback against sandbox provider.
6. Clean up test data via approved procedures—never arbitrary `DELETE`s on shared DBs.

**Never run synthetic write probes on production** without data isolation and formal operational procedures.

## 26. Calculating Downtime and Rollout Budgets

### 26.1. Time Breakdown

A planned cutover might consist of:

| Activity | Illustrative Duration |
|---|---:|
| Freeze writes, drain requests | 2 min |
| Wait for DTS catch-up/checkpoint | 3 min |
| Consistency checks | 3 min |
| Switch target writer / API checks | 2 min |
| Update DNS/ALB routing | 1 min |
| E2E confirmation and initial monitoring | 4 min |
| **Assumed sequential total** | **15 min** |

However, **DNS caching can exceed 15 minutes for some clients**, while certain tasks can run in parallel. Total maintenance time does not equal elapsed outage for every user.

### 26.2. Critical Path

~~~mermaid
flowchart TD
    FREEZE["Freeze writes"] --> CATCH["DTS catch-up"]
    FREEZE --> JOBS["Drain workers/webhooks"]
    CATCH --> VERIFY["Data verification"]
    JOBS --> VERIFY
    VERIFY --> WRITER["Target sole writer"]
    WRITER --> ROUTE["DNS/ALB traffic"]
    ROUTE --> HEALTH["E2E user validation"]
~~~

The slowest branch determines earliest completion; adding people cannot speed up steps bound by IO or replication catch-up.

### 26.3. Error Budget

If a 30-day monthly availability SLO is **99.9%**, the error budget expressed in minutes is:

\[
30\times24\times60\times(1-0{,}999)=43{,}2\text{ minutes}
\]

This is a simple **time-based availability** calculation; request-based SLOs do not always convert linearly into minutes. Whether planned maintenance counts against SLO/SLA depends on approved policy, never excluded arbitrarily to make numbers look good.

Cutover consumes part of the error budget; weigh risk appetite before choosing the window.

## 27. Client- and Protocol-Specific Risks

### 27.1. HTTP Keep-Alive and Mobile DNS Cache

Even after recursive DNS returns the new target, open TCP/TLS sockets can keep hitting the old edge. Mobile SDKs/JVMs may cache DNS or pool connections aggressively; test lifecycles and retries with real clients.

Never judge traffic shift solely by DNS records; measure **logs and request counts on both old and new ingresses**.

### 27.2. WebSockets and Streaming

WebSockets do not migrate automatically when DNS updates. Plan to:

- Drain or close sessions under control.
- Ensure client reconnect and resume semantics.
- Avoid dropping/duplicating critical messages.
- Cap old session lifetimes under maintenance policy.

### 27.3. Session Cookies and Auth

An active login session encrypted with an old secret may be rejected by the target. Prepare:

- Shared session store or compatible tokens per design.
- Signing keys and safe rotation.
- Cookie `Domain`/`Path`/`SameSite`/`Secure`.
- CSRF/token audience/issuer.
- OAuth redirect URIs and callback destinations.

### 27.4. Payment Webhooks and Allowlists

Partners may cache DNS, call old endpoints, or pin IP allowlists. During migration:

- Update provider dashboards if required.
- Verify webhook signatures at target.
- Maintain idempotency.
- Audit `eventId` and handle replays.
- Keep old callback routing appropriately during transition.

Never confirm payment success merely because a webhook handler returned 200 if RDS failed to persist state.

## 28. Security and Compliance During Cutover

Controls:

| Issue | Safeguard |
|---|---|
| Credential migration | Use RAM/STS, Secrets Manager/KMS, rotate on schedule |
| Database access | Least-privilege migration account; revoke/delete afterward |
| Data in transit | TLS, VPN/Express Connect/appropriate network path |
| Data at rest | Encryption, key lifecycle, ability to decrypt backups |
| WAF/ALB | Port rules, inspect false positives and access logs |
| Audit | ActionTrail, SLS, DTS events, change tickets |
| PII in tests | Masking/synthetic data; never copy raw prod arbitrarily |
| Old system | Keep least privilege, isolate writes, plan decommission |
| DNS control | MFA/least-privilege RAM, backup records, approvals |
| Source artifacts | Verify images/versions/configs and SBOM/provenance as required |

Never open Security Group **0.0.0.0/0** to RDS or disable TLS verification just to pass prechecks. When connectivity fails, find the root cause: VPC, security groups, NAT, allowlists, certificates, routing.

### 28.1. Recording Secret-Free Evidence

Save:

- Source/target inventory identifiers.
- Git SHA versions, image digests, IaC change IDs.
- DTS task IDs, lag history, and write-freeze timestamps.
- Before/after DNS record values and TTLs.
- Checksums/reconciliation summaries without raw PII.
- ALB/SLS/ARMS metrics, alerts, and external probe outputs.
- Signed Go/No-Go decisions.
- Actual timestamps and exceptions.

## 29. Migration and Dual-Run Costs

Safe cutover often requires **running old and new infrastructure in parallel**, paying for DTS, RDS, ACK/ECS, ALB, NAT/egress, OSS, backups, and monitoring.

Items to estimate:

| Cost Source | When Incurred | Control |
|---|---|---|
| Target ECS/ACK/RDS | Provisioned ahead of cutover | Build only planned capacity with right headroom |
| ALB/WAF/DNS/GTM | Ingress paths, health checks, traffic | Check region/edition/LCU/requests |
| DTS migration/sync | Full, incremental, reverse sync | Forecast overlap duration, stop on time |
| Data transfer | On-prem/cross-region, VPN, Internet egress | Choose right link and transfer schedule |
| OSS | Storage + requests + replication | Measure data/object counts, later lifecycle rules |
| SLS/ARMS | Logs/traces/metrics spike in hypercare | Tune sampling/retention |
| Reverse rollback path | Source resources kept running | Set dual-run end milestone |
| Testing and staffing | Rehearsals, on-call, reviews | Automate runbooks and cut toil |

**Never save money by deleting sources/backups immediately after updating DNS.** Decommission timing is set by business/data/security owners after reconciliation and closing the rollback window.

## 30. Troubleshooting After DNS Change

| Symptom | Likely Cause | Where to Check |
|---|---|---|
| Some ISPs still hit old edge | Recursive cache/old TTL | `dig` multiple resolvers, old access logs |
| DNS returns ALB yet HTTPS 403 | Calling ALB DNS directly, wrong Host/forwarding/WAF | Custom domain CNAME, Host/SNI, rules |
| TLS certificate error | Wrong SAN/SNI/CA chain | Certificate binding, `openssl`/`curl` diagnostics |
| ALB 502/503 | Unhealthy backend, timeouts, network/SG | ALB health checks, backend logs |
| 200 health yet checkout fails | Broken DB/auth/payment dependency | E2E synthetic tests, traces |
| Old/New DB divergence | Stale clients writing source, DTS lag/gaps | Writer sessions, CDC checkpoints, reconcile |
| Payment double charge | Retry lacking idempotency | PSP transaction IDs, idempotency logs |
| Login loop | Cookie/domain/auth secret mismatch | `Set-Cookie`, IdP redirects, secret settings |
| API CORS errors | Wrong allowed origins/headers | Browser console, ALB/app config |
| 404 invoices | Wrong OSS keys/missing metadata/policy | Object inventory, permissions, checksums |
| Queue backlog rises | Consumers not switched or duplicate workers | Worker leader, DLQ, metrics |
| Pod `CrashLoopBackOff` | Runtime env/secret/RDS connectivity | Kubernetes events/logs |
| Cutover exceeds downtime | Lingering DNS caches, sync lag, slow validation | Critical-path timeline and external probes |
| DNS rollback fails to save data | Target already accepted new writes | Stop writes, reverse sync/reconcile |
| DTS lag shows 0 yet objects missing | Unsupported DDL/tables/file store | Selection rules, independent validation |
| Logs vanish | Monitoring agent not migrated / SLS network | Telemetry completeness and synthetic checks |
| Mobile app cohort fails longer | Hardcoded IP, DNS cache, cert pinning | Client telemetry, release compatibility |

**Never bounce DNS back and forth repeatedly to "see if errors clear."** Each flip creates another set of cached records with staggered TTLs, making system state harder to control.

## 31. End-to-End Lab Exercise

**Purpose:** rehearse migrating a Spring Boot app from `legacy-lab` to Alibaba Cloud staging without touching production domains or data.

### 31.1. Prepared Resources

- Two environments: **`old-lab`** and **`new-lab`**.
- A lab domain with a DNS zone you are authorized to manage.
- An Alibaba Cloud ALB target with custom hostname/certificate.
- Spring Boot API exposing `GET /health` and a test order creation endpoint.
- Source MySQL and lab target RDS with test data.
- DTS full + incremental task matching lab permissions.
- ALB/app/RDS metrics/logs and an external probe.
- Clear authorizations, instructor/lead, and rollback plan.

If real RDS/DTS are unavailable, incremental CDC can be simulated in a test environment, provided the report explicitly marks **simulation** and does not claim to prove live DTS migration timing.

### 31.2. Task A — Design the Inventory

List at least 12 items:

~~~text
1. Legacy API edge / hostname
2. New ALB + listener + backend group
3. TLS certificates and custom domain
4. DNS authoritative zone and current TTL
5. ACK/ECS app version and image digest
6. Source MySQL
7. Target RDS MySQL
8. DTS task / binlog
9. OSS invoices and object metadata
10. Queue/outbox and scheduled jobs
11. RAM/KMS/Secrets
12. Payment webhook sandbox
13. SLS/ARMS/metrics probes
14. Backup/rollback data path
~~~

Record owner, failure mode, test, and go/no-go evidence for each item.

### 31.3. Task B — Calculate TTL Readiness

Suppose original TTL = 3600 seconds, planned TTL = 300 seconds, and T0 is Sunday 01:00. Lower TTL far enough ahead of T0 so resolvers caching 3600 have time to expire, plus buffer; specify the exact schedule and plan for keeping the old edge running for stale clients.

### 31.4. Task C — Lab DNS Test

- Record old A/CNAME, TTL, and authoritative DNS before changing.
- On the lab hostname, configure the CNAME pointing to target.
- Query different resolvers every minute.
- Measure how long each resolver takes to pick up the new record.
- Compare with TTL and discuss why they differ.
- Restore the lab record afterward and verify.

Never modify NS records of a real domain just for a DNS cutover lab.

### 31.5. Task D — Rehearse DTS and Writer Switch

1. Create orders with fake transaction IDs.
2. Run DTS full + incremental and monitor state.
3. Freeze source writes via lab feature flag/gateway.
4. Confirm background jobs and callback handlers stop writing.
5. Wait for DTS catch-up; verify source/target checkpoints.
6. Promote target as sole writer.
7. Test order create/read on target.
8. Verify old-edge behavior while clients still cache DNS.
9. Never inject dual-writes against databases holding real data.

### 31.6. Task E — Measure Downtime

Set probes every 10–30 seconds from two or three different networks. Log:

~~~text
probe-id, timestamp-utc, dns-answer, tls-ok,
http-status, connect-time-ms, total-time-ms,
business-success, edge-old-or-new, order-test-id
~~~

Compute:

- Time of first failure and sustained recovery.
- Actual downtime and resolution/margin of error.
- Write unavailable duration.
- HTTP 5xx ratio and P95 latency.
- Lost or duplicated valid test orders.
- Share of traffic still hitting old edge over time.
- Achieved RPO at the business checkpoint.

### 31.7. Task F — Test Rollback

Simulate target returning 5xx before any new writes and test reverting to source. Then discuss the scenario **after target already accepted new orders**: requires reverse sync/reconciliation, not just DNS revert. Never execute reverse writes outside the lab.

### 31.8. Task G — Produce the Drill Report

~~~yaml
drill:
  id: MIG-CUTOVER-LAB-001
  environment: staging
  domain: cutover-lab.shop.example.com
  sourceSystem: old-lab
  targetSystem: alibaba-cloud-lab
  status: SIMULATED
  objectives:
    writeUnavailableMinutes: 10
    e2eDowntimeMinutes: 15
    lostConfirmedOrders: 0
  preflight:
    dnsTtlOldElapsed: true
    targetHealthPass: true
    dtsIncrementalHealthy: true
    backupVerified: true
  checkpoints:
    sourceWritesFrozenUtc: "2026-11-29T01:00:00Z"
    targetWriterEnabledUtc: "2026-11-29T01:08:00Z"
    dnsChangedUtc: "2026-11-29T01:09:30Z"
    sustainedBusinessRecoveryUtc: "2026-11-29T01:15:00Z"
  observed:
    writeUnavailableMinutes: 8
    businessDowntimeMinutes: null
    dnsLongTailClients: UNKNOWN
    dataReconciliation: NEEDS_REVIEW
  decisions:
    productionReady: false
    reason: "Full E2E downtime and reconciliation not yet captured."
  owner: migration-lead
~~~

**Never compute `businessDowntimeMinutes` from freeze start to recovery** unless first actual failure is determined. This snippet only illustrates report formatting.

### 31.9. Acceptance Criteria

- Serving/recovery dependency graph created.
- Inventory of old/new domains, SSL, data, queues, and identity complete.
- Maintenance window, RTO/RPO, and owners defined.
- TTL lowered sufficiently ahead of T0; stale DNS caching understood.
- ALB CNAME understood; direct ALB DNS not used as business URL.
- Data writer cutover creates no dual independent writers.
- DTS/consistency checkpoints and RDS/OSS validation present.
- Downtime measured via external probes and business SLIs with resolution stated.
- Rollback plan handles post-cutover writes.
- Go/no-go decisions and lab report completed.
- Zero destructive actions on production.

## 32. Post-Hypercare Migration Closeout Checklist

| Condition | Must Verify |
|---|---|
| DNS | Most clients on target; old-edge long-tail controlled |
| Network/TLS | Zero critical cert, WAF, ALB routing errors |
| Business | Checkout, payments, login, invoices, webhooks PASS |
| Data | RDS rows/PKs/invariants, OSS checksums, queue/outbox reconciled |
| Consistency | Zero dual writers or payment duplication |
| Availability | SLOs/SLIs stable, downtime reported accurately |
| Security | RAM, KMS, credentials, source access, and audits pass |
| Cost | Schedule set to shut down dual-run infra and DTS safely |
| Backup | Target backups/PITR and restore tests verified |
| Rollback | Owner decision to extend or close rollback window |
| Operations | Runbooks, on-call, dashboards, alerts, contacts updated |
| Compliance | Data residency, retention, PII handling approved |
| Closeout | Business sign-off, CMDB/inventory updated, lessons learned |

**Decommission source only** after closing the rollback window, confirming zero remaining writers/callbacks/caches needing attention, completing data reconciliation, and establishing retention for old data.

## 33. Self-Check Questions

1. How does cutover differ from an application deployment or a DNS change?
2. Why should two concurrently running Spring Boot apps not write to two independent MySQL databases?
3. What different aspects do RPO and downtime measure during cutover?
4. Does a 2-hour maintenance window mean 2 hours of actual downtime?
5. Why does a 60-second TTL not guarantee every client switches within 60 seconds?
6. When must TTL be lowered relative to changing the record?
7. How does changing a CNAME record differ from changing authoritative NS servers in timing and scope?
8. Why use a CNAME to the ALB DNS name instead of pinning one AZ's EIP?
9. Why can calling the ALB DNS name directly return HTTP 403?
10. Does an ALB HTTP 200 health check prove orders are being placed successfully?
11. Which components besides HTTP APIs must freeze writes?
12. When is DTS full migration insufficient, requiring incremental migration?
13. Why does low DTS lag alone not prove zero data loss?
14. Source writes stopped, yet old clients still cache DNS; what should you do?
15. After target wrote 500 new orders, is a DNS rollback safe?
16. At what stage must reverse DTS be prepared?
17. What must be verified regarding payment webhooks and idempotency?
18. Why are matching row counts insufficient to prove consistency?
19. How does querying authoritative DNS with `dig` differ from querying a recursive resolver?
20. Does a single synthetic HTTP 200 prove RTO was met?
21. How do per-ISP/mobile SLIs help detect long-tail failures?
22. When metrics from a region are missing, does that mean 100% healthy?
23. If HPA takes 15 minutes to scale post-cutover, how does that affect downtime?
24. Why should schema, DNS, WAF, and TLS certificates not all be changed simultaneously?
25. Which gates must PASS before retiring legacy infrastructure?

## 34. Conclusion

**Safe cutover is a verified service and data transition**, of which DNS is just one piece. On Alibaba Cloud, combine:

- **DNS/ALB:** TTL lowered early, CNAME to new ALB, valid TLS/Host/WAF, old edge serving stale clients under a single writer.
- **DTS/RDS:** full + incremental migration with binlogs, write freeze, consistent checkpoints, explicit reverse migration or roll-forward policy.
- **ACK/ECS/OSS/Queues:** workloads/capacity/secrets/objects/events running and observed.
- **SRE/Business:** T-minus/T-zero/T-plus runbook, owned go/no-go gates, downtime measured via external/user probes, SLO/RPO, and transparent reporting.
- **Security/FinOps:** least privilege, backups, audits, retention, and plan to end dual-run spending.

A migration is truly complete only when **user journeys run stably, zero data is lost or duplicated, and operations can recover from incidents**—not the moment authoritative DNS shows the new address.

## References

1. [Alibaba Cloud DNS — FAQ about DNS resolution effective time](https://www.alibabacloud.com/help/en/dns/pubz-parse-effective-time-faq): TTL, cached records, and propagation.
2. [Alibaba Cloud DNS — Configure TTL](https://www.alibabacloud.com/help/en/dns/pubz-how-to-modify-ttl-time): TTL by edition.
3. [Alibaba Cloud DNS — FAQ about modifying DNS servers](https://www.alibabacloud.com/help/en/dns/pubz-dns-server-related-faq): propagation when changing NS.
4. [Alibaba Cloud ALB — Configure CNAME for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb): custom domains/CNAMEs, avoiding direct ALB hostnames.
5. [Alibaba Cloud ALB — Health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): backend checks and fail-open behavior.
6. [Alibaba Cloud ALB — Create/manage instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): zones, vSwitches, listeners.
7. [Alibaba Cloud DNS — Global Traffic Manager 3.0](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction): DNS traffic management, health checks, and failover.
8. [Alibaba Cloud DTS — Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1): freeze writes, DTS lag, and reverse migration.
9. [Alibaba Cloud DTS — Migrate self-managed MySQL to RDS](https://www.alibabacloud.com/help/en/dts/user-guide/migrate-data-from-a-self-managed-mysql-database-to-an-apsaradb-rds-for-mysql-instance): schema/full/incremental workflow.
10. [Alibaba Cloud DTS — MySQL migration precautions](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database): binlogs, DDL, consistency, and limitations.
11. [Alibaba Cloud DTS — FAQs](https://www.alibabacloud.com/help/en/dts/faq): incremental migration and common issues.
12. [Alibaba Cloud ACK documentation](https://www.alibabacloud.com/help/en/ack/): clusters, deployments, autoscaling.
13. [Alibaba Cloud RDS documentation](https://www.alibabacloud.com/help/en/rds/): MySQL backups, connectivity, and migration.
14. [Alibaba Cloud OSS documentation](https://www.alibabacloud.com/help/en/oss/): object management, transfer, and access control.
15. [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): user-centric service reliability.
16. [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): overload limits, latency, and failover impact.
