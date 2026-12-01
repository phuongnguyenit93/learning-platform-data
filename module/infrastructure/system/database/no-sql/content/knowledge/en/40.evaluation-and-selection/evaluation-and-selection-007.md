# Comparing Editions, Licenses, Services, and Costs by Usage Scope

A Java team is preparing to select a NoSQL database for a booking management platform. They test two products: an engine with a free-to-download Community edition and a managed service billed per request. Both demos with 10,000 documents run smoothly. The team concludes the Community edition is "free" so it will be cheaper, while the managed service "needs zero operations" so they only need to look at price per million requests. Six months later, the system needs per-tenant auditing, point-in-time backups, multi-region deployment, incident on-call support, new index-based search, and data stored in approved regions. Some features require a different edition; compute, staffing, bandwidth, index, and recovery costs grow; and the team discovers the source license prohibits offering the software the way they planned without satisfying extra conditions.

The issue is not "which NoSQL is best", but that **one product name can have multiple editions, license types, service tiers, and billing units**, and their implications change with **specific usage scope**.

This lesson belongs to the **Evaluation and Selection** chapter of the **Database NoSQL** module. The goal is to build an accurate comparison matrix to decide among self-managed engines, commercial editions, managed services, or hybrid models; avoid confusing "zero license fee" software with "zero cost" systems; verify license obligations before deployment; and calculate **total cost of ownership (TCO)** using real workloads, capacity, business requirements, and operational risks.

> **Principle:** Comparisons must always bind to **product name + version + edition + deployment model + region + service tier + usage scope + quote date**. Never infer all of those from a logo, a pricing page, or the phrase "open source".

## 1. Four Questions That Must Be Separated

| Evaluation Axis | Question to Answer | Examples |
|---|---|---|
| **Edition** | Which edition has which features and limits? | Community, Enterprise, Developer, cloud tier |
| **License** | What may we do with the software and what obligations apply? | Apache/MIT, GPL/AGPL, SSPL, BSL, commercial |
| **Service** | Who operates, supports, backs up, upgrades, and handles incidents? | Self-managed, managed, support contract |
| **Cost** | Which units are billed and how much under real workload? | Node/core, request/RU, GB-month, backup, egress |

### 1.1. Edition Does Not Equal License

A Community edition may carry its own restrictive license; an Enterprise edition may use a commercial agreement; a managed service may run that engine while the customer signs only a **service agreement** without receiving binary distribution rights.

### 1.2. "Free to Download" Does Not Mean "Open Source"

Some software provides viewable source code while restricting usage patterns, service hosting, or distribution. Read the license and verify whether it meets recognized open-source definitions rather than relying on marketing wording.

### 1.3. "Managed" Does Not Mean Zero Operational Responsibility

The provider may handle hosts, patching, and replica repair; the application team still owns key/index/consistency design, cost monitoring, backup/restore design, data management, and access control.

### 1.4. Software Price Is Only Part of TCO

Self-managed may have zero licensing fees yet still requires machines, storage, network, backups, monitoring, security, on-call, and specialist skills. Managed services charge service fees yet can substantially reduce that toil.

## 2. Usage Scope Is the Starting Point

Before comparing prices, describe a concrete deployment:

~~~yaml
useCase: "multi-tenant-booking"
environment: "production"
deployment: "managed-or-self-hosted"
region: "<approved-location>"
workload:
  peakReadRequestsPerSecond: "<measured>"
  peakWriteRequestsPerSecond: "<measured>"
  queryPatterns: ["lookup", "tenant-time-range", "conditional-reservation"]
  documentSizeDistribution: "<p50-p95-p99>"
data:
  logicalSize: "<GB>"
  yearlyGrowth: "<percent>"
  retention: "<months>"
requirements:
  availabilitySLO: "<target>"
  recoveryPointObjective: "<target>"
  recoveryTimeObjective: "<target>"
  tenantIsolation: "required"
  audit: "required"
  dataResidency: "<allowed regions>"
  supportHours: "<coverage>"
distribution:
  deliverSoftwareToCustomers: false
  offerDatabaseAsAServiceToThirdParties: false
~~~

### 2.1. Internal Application Use

A company running NoSQL behind an internal application can face different license obligations from one shipping an appliance containing the database binary or selling database services to customers. Describe **actual behavior**, not just the system name.

### 2.2. Selling SaaS Using the Database as a Component

A SaaS storing data for a business application is not automatically identical to a service selling database functionality itself. However, under certain network/service-triggered licenses, that boundary matters greatly and requires legal review.

### 2.3. Embedding the Engine in a Distributed Product

Shipping database binaries, images, or libraries inside customer-facing devices/apps can trigger distribution, notice, and source-disclosure clauses. Never extrapolate from internal server-only use.

### 2.4. Demo, Educational, and Production Use

Developer/free tiers may restrict scale, features, or permitted usage. A PoC running validly in trial mode does not grant equivalent production rights.

### 2.5. Sensitive Data and Residency

A cheap option stops being viable if storage/backups/telemetry move data outside allowed regions or lack contractually required controls.

## 3. Mapping Deployment Options

~~~mermaid
flowchart TD
    APP["Java service with workload and SLO"] --> CHOICE{"Deployment type?"}
    CHOICE --> SELF["Self-managed cluster"]
    CHOICE --> ENT["Commercial/Enterprise self-managed"]
    CHOICE --> MNG["Managed NoSQL service"]
    CHOICE --> MIX["Hybrid / cloud marketplace"]
    SELF --> OPS["Own patching, backups, on-call, capacity"]
    ENT --> OPS2["Self-operate + support/feature contract"]
    MNG --> OPS3["Shared responsibility with provider"]
    MIX --> OPS4["Must verify licensing and accountable party"]
~~~

### 3.1. Self-Managed

The team owns installation, configuration, upgrades, quorum/replica checks, backups, monitoring, access control, performance tuning, and recovery. Offers deeper control yet demands staffing and process.

### 3.2. Commercial/Enterprise Self-Managed

May add features, security, integrations, compliance, support, or commercial usage rights. **Do not assume** every Enterprise edition includes every add-on; check the contract and support scope.

### 3.3. Managed Service

The provider manages part of the infrastructure, maintenance, and service plane; the customer owns schemas, data quality, IAM, workloads, bills, and application resilience. Read the specific shared-responsibility model.

### 3.4. Marketplace and Third-Party Managed

A vendor selling a database through a cloud marketplace can involve two layers of terms: software/vendor and cloud infrastructure/billing. Clarify who bills, who handles on-call incidents, and who grants the license.

## 4. Where Do "Editions" Commonly Differ?

| Aspect | Verification Questions |
|---|---|
| Engine core | Are CRUD, queries, indexing, and consistency identical? |
| High availability | What conditions govern replication, elections, and multi-AZ? |
| Scalability | Are sharding/partitioning/online rebalancing supported? |
| Backup | Scheduled backups, PITR, restore scope, retention? |
| Security | SSO, LDAP/OIDC, encryption, KMS/BYOK, auditing? |
| Monitoring | Metrics, query profilers, event logs, tracing? |
| Data governance | Data residency, legal hold, retention, encryption controls? |
| Integrations | Are connectors, CDC, search/vector/analytics billed separately? |
| Operations | Rolling upgrades, automation, control plane, IaC? |
| Support | Response times, coverage hours, severities, escalation? |
| Limits | Storage, nodes, cores, requests, tenants, index counts? |
| SLA | Service credits, eligible tiers, exclusions, obligations? |

### 4.1. Feature Matrices Can Depend on Version

A feature previously Enterprise-only may move to Community, become managed-only, or split into a separate plugin in another release. Always record **exact edition/version** and source verification date.

### 4.2. "Has Feature" Does Not Mean "Usable as Required"

PITR may support only a short retention window; audit logs may lack fields needed for tenant compliance; vector search may carry index or region caps. Check **scope, quotas, and recovery semantics**.

### 4.3. Driver SDK and Server Differ

The Java driver can carry a different license from the engine server, a different support matrix, and separate feature flags. A free driver does not make server features or vendor support free.

### 4.4. Trial / Free Tiers

Never treat temporary free tiers and credits as "permanent production cost"; evaluate what happens once credits expire or trials end.

## 5. Distinguishing Open Source, Source-Available, and Commercial

### 5.1. Recognized Open-Source Licenses

Permissive licenses like Apache License 2.0, MIT, or BSD grant specific rights and obligations; GPL/AGPL belong to the copyleft family. Simply having public source code does not reveal which category applies.

### 5.2. Source-Available

A project with viewable source code whose license restricts service hosting or commercial use. Never call it OSI-open-source merely because it has a Git repository.

### 5.3. Commercial License

Usage rights, core/node counts, environment types, audits, indemnity, support, and distribution rights can come from a paid contract. Such a license may coexist alongside a separate open-source option.

### 5.4. Dual/Multi Licensing

A vendor may offer different license choices by version, distribution, or contract. Never mix rights from one license with binaries covered under another.

### 5.5. Trademarks and Branding Are Separate Topics

Even when permitted to fork and distribute source under a license, using brand names, logos, or certifications may be governed by separate trademark rules.

## 6. Comparison Table of License Families

| License Family | Common Intent | Special Verification Points |
|---|---|---|
| MIT/BSD/Apache-2.0 | Permissive OSS | Notices, attribution, license copies, patent terms |
| GPL | Copyleft | Distribution/conveying, corresponding source, linking/derivative boundaries |
| AGPL | Network copyleft | Obligations to network users per license/modified-program rules |
| SSPL | Source-available service-related | Obligations when offering software as a service under specific terms |
| BSL / Business Source License | Source-available, use grants and future conversion | Additional use grant, restrictions, change date/license |
| Elastic License / other custom | Vendor-defined terms | Managed service restrictions, redistribution, field-of-use |
| Commercial EULA / subscription | Contract-defined rights | Cores/nodes/tenants, deployment, audits, support, termination |

**Note:** This is an orientation summary to prompt questions, not a full interpretation or legal advice. Actual impact depends on the exact-version license text, your usage, and applicable law; escalate to legal counsel when distribution or service-hosting risks exist.

### 6.1. Apache 2.0 Does Not Mean Zero Obligations

A distribution may still need to retain license text, notices, and follow patent/notice clauses. "Free" does not mean "zero duties".

### 6.2. GPL and AGPL Cannot Be Lumped into One Rule

Network access, what constitutes a modified program, distribution type, and source availability must be checked against the specific license. Never assume every Java app using a driver must open-source the entire app.

### 6.3. SSPL Differs from Apache and GPL

SSPL is a source-available license carrying obligations when offering the program as a service per its text; do not group it under OSI-approved licenses.

### 6.4. BSL Has Additional Use Grants

Sharing the name "BSL" does not guarantee identical permissions; read the exact grant/restrictions and change license/date for that specific project and version.

### 6.5. "Free for Production" Needs Evidence

An edition may allow production use under certain conditions while features, plugins, support, or sublicensing differ. Never infer legal clearance just because the server boots successfully.

## 7. Licenses Change by Version and Component

Over the years, one product may change licenses across versions or move functionality into plugins.

### 7.1. Record Exact Artifacts

Records need: engine name, version, distribution artifact/container digest, edition, license file, source repository tag, driver version, plugins, and deployment method.

### 7.2. Do Not Substitute Driver License for Server License

The Java driver may be Apache-licensed while the server under the same brand carries SSPL/commercial terms; the two rights differ.

### 7.3. Separate Plugins/Connectors

JDBC connectors, Kafka CDC connectors, auth plugins, vector extensions, or admin UIs may come from different publishers with distinct licenses and support lifecycles.

### 7.4. Container Images Need Auditing Too

Base OS, OpenSSL, Java runtime, and utilities inside the image carry separate license/security duties; inspect the Software Bill of Materials (SBOM) if policy requires.

### 7.5. Record Date-Stamped Evidence

Save links to official terms, license checksums/texts, and review dates. Crucial when procurement spans a vendor term change.

## 8. Checklist to Determine Usage Obligations

| Question | Why It Matters |
|---|---|
| Internal use or distributed? | Source/notice obligations can change |
| Modifying engine or building a fork? | Modified-work/source obligations |
| Embedding binaries in customer products? | Distribution rights |
| Offering database API as a service? | Service-related restrictions |
| Giving copies to partners? | Conveying/sublicensing |
| Third-party marketplace/hosting? | Clarifies service operator |
| Running multiple engine versions? | License scope/version mixing |
| Using commercial plugins? | Feature licensing/compliance |
| License audits or telemetry? | Contractual duties |
| Future license conversion clauses? | Long-term upgrade path |

### 8.1. Write a "Use Description" for Legal Instead of Asking Generically

For example: "Company runs engine X in its private cloud to store bookings for a SaaS; end users access only the booking API and never the database API; company distributes no binaries; uses connector Y." This gives legal enough specifics to evaluate.

### 8.2. Do Not Self-Conclude Legal Rules

Avoid rules of thumb like "SaaS is always exempt from copyleft" or "any network use of AGPL forces open-sourcing the whole app". These are legal/technical integration questions requiring specific license and architecture review.

### 8.3. Version Upgrades Can Re-Introduce Obligations

Major upgrades or changing distribution channels can alter licenses/features. Add license review to the dependency-upgrade workflow, not only at project kickoff.

## 9. Separating Licenses from Service Terms and SLAs

A managed database is typically governed by **service terms, data processing/security terms, and pricing schedules**. Engine source-code rights may not be what the customer directly receives.

### 9.1. Software License

Governs copying, modifying, distributing, running, or offering a program under specific terms.

### 9.2. Service Agreement

Governs the provider-operated service: billing, support, data handling, service limitations, termination, and responsibilities.

### 9.3. SLA

Defines availability targets for **eligible services**, measurement rules, incident reporting windows, exclusions, and remedies/service credits. It is not automatically an end-to-end application SLO guarantee.

### 9.4. Support Contract

Defines response times, support hours, severities, escalation, and upgrade help. Response time does not equal fix time or restoration time.

### 9.5. DPA / Privacy

Governs personal data, subprocessors, regions, incident notification, retention, and termination obligations; cannot be inferred from an edition name.

## 10. Shared-Responsibility Matrix

| Task | Self-Managed | Managed (Typical; Must Confirm) |
|---|---|---|
| Install DB engine | Customer | Provider |
| OS/DB patching | Customer | Provider usually handles service layer |
| Key/index/schema design | Customer | Customer |
| Backup/PITR configuration | Customer | Shared responsibility |
| Business restore testing | Customer | Customer; provider assists per tier |
| IAM and tenant authorization | Customer | Customer |
| Network/KMS policies | Customer | Shared responsibility |
| Capacity/query optimization | Customer | Customer; advisors may exist |
| Infra monitoring and node replacement | Customer | Provider usually handles service layer |
| App SLO/RPO/RTO | Customer | Customer must design and verify |
| Billing/quotas/egress | Customer | Customer |
| Incident escalation | Self on-call + vendor if any | Customer + provider per support tier |

### 10.1. "Managed Backup Enabled" Does Not Equal "Restore Ready"

The database may back up automatically while the application has never tested restoring indexes, credentials, event offsets, or payment reconciliation.

### 10.2. App Admins Can Still Delete by Mistake

A managed service does not prevent every destructive query; retention, PITR, least privilege, and backup isolation must still be designed.

### 10.3. Check Provider Data Access Rights

Audits, data residency, KMS ownership, support access, and subprocessor arrangements belong in the evaluation.

## 11. Build an Edition Matrix by Requirements, Not Marketing

One approach: each requirement is a row, and each **candidate/edition/version** is a column.

| Requirement | Community Self-Managed | Enterprise Self-Managed | Managed Tier A | Managed Tier B |
|---|---|---|---|---|
| CRUD/query correctness | VERIFY | VERIFY | VERIFY | VERIFY |
| Multi-AZ recovery | VERIFY | VERIFY | VERIFY | VERIFY |
| PITR per RPO | VERIFY | VERIFY | VERIFY | VERIFY |
| Encryption + customer keys | VERIFY | VERIFY | VERIFY | VERIFY |
| Per-tenant/admin audit | VERIFY | VERIFY | VERIFY | VERIFY |
| Auth federation | VERIFY | VERIFY | VERIFY | VERIFY |
| CDC at required latency | VERIFY | VERIFY | VERIFY | VERIFY |
| Online index builds | VERIFY | VERIFY | VERIFY | VERIFY |
| Quota/cost controls | VERIFY | VERIFY | VERIFY | VERIFY |
| Data residency | VERIFY | VERIFY | VERIFY | VERIFY |
| Support coverage | VERIFY | VERIFY | VERIFY | VERIFY |
| License matches use | VERIFY | VERIFY | VERIFY | VERIFY |

`VERIFY` does not imply every edition supports it. Fill in `YES / NO / CONDITIONAL / UNKNOWN` along with **source + date + plan limit**. Never treat an unsourced checkmark as purchasing justification.

### 11.1. Hard Gates Cannot Be Offset by Points

If policy requires data strictly in region A while a candidate only offers service in B, do not use high throughput or low price to "make up points".

### 11.2. Record Conditions for Conditional Items

For instance `PITR: yes, only under tier X and window Y` or `SSO: requires add-on Z`. Each condition translates into cost or risk.

### 11.3. Edition Features and Deployment Features Differ

A capability present in the Enterprise binary may be unavailable in the evaluated managed tier, or vice versa. Verify the exact SKU/region.

## 12. Classify Needs into Must-Have and Optional

### 12.1. Must-Have

Business invariants, correctness, residency, encryption rules, legal license permission, recovery objectives, scalability floor, and policy-required supportability.

### 12.2. Should-Have

Query optimizations, automated consoles, dashboards, scheduled scaling, or advanced backup UIs where alternatives are acceptable.

### 12.3. Nice-to-Have

Plugin ecosystems, slick UIs, index advisor suggestions, or multi-model APIs that help yet should not override gates.

### 12.4. Distinguish "Can Build Ourselves" from "Unneeded"

Lacking an audit console might allow building custom audit logs, yet effort and security reviews could be prohibitive. "Workaround available" must be priced into TCO and risk.

## 13. Workload Profile: Do Not Compare Price Tables Before Knowing Load

Parameters to gather:

| Quantity | Example Questions |
|---|---|
| Read/write per second | Average, minute-level p95, 1–5 minute peaks? |
| Request size | 1 KB, 4 KB, or 200 KB per item? |
| Query shape | Key lookups or scans, ranges, app-side joins, vector? |
| Consistency | Strong, eventual, transactional, conditional writes? |
| Tenant skew | How much traffic does a single whale tenant drive? |
| Data growth | GB/day, deletes/TTL, retention? |
| Indexes | Index count, index bytes, write amplification? |
| Regions | Single region, multi-AZ, multi-region, active-active? |
| Availability | N−1 headroom, failover, peak capacity? |
| Events | CDC, Streams, connectors, Kafka, outbox? |
| Backups | Snapshot frequency, PITR, immutable/offsite, drills? |
| Network | Cross-AZ/region transfers and client egress? |
| Operations | Support, monitoring, security, engineer hours? |

### 13.1. Do Not Use Record Count Alone

50 million 2 KB documents with key lookups differ from 50 million 100 KB documents with range queries, and differ sharply from 50 million documents updated many times per second.

### 13.2. Peak Load Drives Capacity Purchases

Self-managed often provisions for peak + headroom, whereas request-billed managed options track actual usage. Yet managed offerings also have throttling, quotas, minimum capacity, and burst rules.

### 13.3. Hot Partitions Make Costs Nonlinear

Increasing total provisioned capacity does not always let one hot logical key handle more writes. You may need data-model redesign, transaction serialization, or sharding.

### 13.4. Read Units Do Not Equal HTTP Requests

One `GET` can read multiple items/pages, strong vs eventual reads have different multipliers, and item size scales billable units. Calculate **billable units**, not just request counts.

## 14. Common Billing Units

| Model | Common Meter | Pitfalls |
|---|---|---|
| Node/instance-hours | Hourly rate by machine size | N−1 capacity, idle cost, HA |
| vCPU/core subscription | Cores or node entitlements | Hyperthreading, cluster scope, minimums |
| Provisioned throughput | RCU/WCU/RU/s or capacity units | Peak provisioning, autoscale thresholds |
| On-demand requests | Million read/write units/operations | Item sizes, consistency, multi-item queries |
| Storage | Logical/billed GB-month | Indexes, replicas, WAL, compression |
| Backup/PITR | GB-month, snapshot retention | History windows, restore fees |
| Network | GB egress/cross-region/AZ | Replication, CDC, read clients |
| Index/search | Index GB, provisioned compute, query units | Write amplification, separate SKUs |
| Security | KMS/API requests, audit logs, private links | Per-key/request/GB overhead |
| Support | % of spend, subscription, per-account min | Support tier and coverage |
| Observability | Log ingestion/storage, metric cardinality, traces | High-cardinality tags, retention |
| Restore/migration | Retrieval, compute-hours, egress, specialist labor | Disaster recovery costs |

### 14.1. Fixed vs Variable Groups

Fixed/minimum fees apply even at tiny workloads; variable meters scale with usage. Two apps with identical average RPS yet different burst profiles can face very different bills.

### 14.2. Free Tiers and Discounts

Credits/trials, committed-use discounts, and negotiated private pricing must be kept distinct from public list prices; forecasts include expiration dates and minimum spends.

### 14.3. Do Not Multiply Replication Arbitrarily

One service bills logical/billed storage with replicas already baked in; another bills per node volume. Multiply by replica factor only when the **actual pricing model requires it**, avoiding double-counting.

## 15. Estimating Storage by Size and Growth

A physical model for self-managed:

\[
S_{\text{logical}} = N_{\text{documents}}\times S_{\text{avg document}}.
\]

An aggregate estimate:

\[
S_{\text{physical}} \approx
S_{\text{logical}}\times R\times C
 + S_{\text{indexes}}
 + S_{\text{logs/temp}}
 + S_{\text{backup staging}},
\]

where \(R\) is the replication factor counted when storing physical copies, and \(C\) captures compression/metadata/overhead effects in an illustrative model. Never fold factors implicitly; measure real compression ratios and index footprints.

### 15.1. Document Example

50 million documents averaging 2 KB (decimal) is about 100 GB of logical data before indexes, replicas, and overhead. This is only an estimate; JSON/serialization sizes and index entries must be measured.

### 15.2. Retention Differs from Growth Rate

At 1 million records/day with a 30-day TTL and timely deletion, storage may stabilize around the working retention window; under long legal holds, growth behaves differently.

### 15.3. Index Bytes

Indexes can consume substantial storage, especially with many composite/multikey indexes. Never count primary data alone.

### 15.4. Compaction/Headroom

LSM engines typically need free space to rewrite files; snapshot/backup hard links can pin old blocks. Running out of disk risks worse failure than a higher bill.

### 15.5. Capacity Runway

Forecast current, 6, 12, 24, and 36 months including high-growth scenarios and scaling/migration lead times.

## 16. Counting Read/Write Units Deliberately

A service may bill units **normalized** by item size, consistency mode, and API.

~~~text
Logical HTTP request:
    GET /orders?tenant=T1&month=2026-11

Database work:
    query 8 partitions
    read multiple pages/documents
    maybe use secondary index
    return one HTTP response
~~~

### 16.1. One Request Can Consume Many Units

A broad query returning many documents or scanning lots of data costs far more than a point lookup. Never multiply endpoint QPS by the cost of a single "GET" when billing meters read units.

### 16.2. Strong vs Eventual Reads

Some services convert requests differently by consistency level. Use the official SKU/region conversion table rather than applying one multiplier across all NoSQL stores.

### 16.3. Transactional Writes

Conditional/transactional writes can cost differently from regular writes. Compute using the actual API mix, not just business command counts.

### 16.4. Index Maintenance

Adding an index may cut read units while raising write/storage units; total across the whole workload.

### 16.5. Retry Storms

429s/timeouts trigger extra attempts, raising billable work or required provisioned capacity. Enforce retry budgets and measure client/SDK behavior.

## 17. Backups, PITR, and Restores Belong in the Quote

### 17.1. Backup Frequency and Retention

Keeping 7 days of PITR differs from 90 days of restore history; long-tail monthly snapshots have distinct sizes and retention rules.

### 17.2. Offsite/Immutable Copies

Cross-region/cross-account backups for major fault tolerance can incur separate storage, transfer, KMS, retrieval, and API fees.

### 17.3. Restore Drills

Verifying RTO requires actually downloading/restoring, spinning up a temp cluster, computing, and verifying data. Include periodic drill costs in the forecast.

### 17.4. Recovery Is Not Always Free

Some tiers charge restore operations, egress, or retrieval fees. Protecting data yet taking three days to restore 10 TB may miss requirements despite low backup prices.

### 17.5. Licensing for DR Sites

Under commercial self-hosted subscriptions, rights to run standby/DR clusters may be priced differently from production. Clarify active/passive DR entitlements.

## 18. Network Is an Easily Overlooked Cost Component

| Traffic | Source |
|---|---|
| Client egress | API/service returning data outside the network/provider |
| Cross-AZ | App-to-DB, replicas, or cross-zone coordination |
| Cross-region | Replication, CDC, backup copies, disaster recovery |
| Migration | Exporting/importing to another engine or account |
| Analytics/search | Copying data to warehouses, search, stream processors |
| Monitoring | Exporting logs/metrics/traces to observability services |

### 18.1. Architecture Placement Drives Cost

An app in region A talking to a DB in region B incurs both latency and transfer fees on every request, even with cheap DB instances.

### 18.2. Egress When Leaving a Provider

Exiting/migrating can require exporting all data, transferring to another service, and running dual writes. Account for this future cost, not just monthly steady-state.

### 18.3. Distinguish Network Traffic from Billable Traffic

Not all internal bytes carry the same charge. Check tier pricing, endpoint types, zones, private links, and negotiated terms.

## 19. Security and Compliance Can Change the Edition

### 19.1. Identity Federation

Enterprises may mandate SSO/OIDC/SAML/LDAP or IAM integration; check authn/authz at both DB and management-console levels.

### 19.2. Audit Logs

Check which editions log data access/admin actions, retention windows, and per-tenant export without exposing unnecessary PII.

### 19.3. Customer-Managed Keys

Compliance policies may mandate BYOK/CMK, rotation, key residency, backup encryption, and separation of duties. KMS operations carry costs and support constraints.

### 19.4. Network Isolation

Private endpoints, VPC/VNet peering, allowlists, TLS/mTLS, and egress restrictions can be tiered features or separate networking charges.

### 19.5. Residency and Subprocessors

Production data, backups, support snapshots, and telemetry may be processed in different locations. Verify thoroughly so you do not buy a service with an "approved region" whose auxiliary flows leave it.

## 20. Support and Availability: Read Commitments Accurately

### 20.1. Support Response Differs from Resolution

"Severity 1 response within 1 hour" does not guarantee resolution within 1 hour. Ask about escalation, practical RTO, and incident communication.

### 20.2. SLA Is Not Application SLO

99.9% database availability does not give a booking API 99.9% when network, SDK, auth, app, and downstream providers sit in series.

### 20.3. Multi-Region Is Usually a Distinct Architecture

Distinguish active-active, active-passive, async replication, conflict resolution, failover, and data residency. Multi-region pricing is never simply "double the nodes".

### 20.4. RPO and Durability

If the service guarantees only async cross-region replication, failover can lose some acknowledged writes per the failure model. Never buy on uptime SLA without checking data semantics.

### 20.5. Exit and Support Upon Termination

Ask about data export formats, post-termination read windows, migration help, and data/backup deletion.

## 21. TCO: Three Main Cost Groups

~~~text
TCO = Direct platform spend
    + People and operations
    + Risk, migration and lifecycle
~~~

### 21.1. Direct Spend

Compute, storage, network, backups, support subscriptions, licenses, managed service units, monitoring, and keys.

### 21.2. People and Operations

DBA/SRE on-call, incident response, tuning, schema/index reviews, backup drills, upgrades, security assessments, and capacity planning.

### 21.3. Risk and Lifecycle

Migration downtime/cost, compliance audits, capacity buffers, DR failure exposure, vendor lock-in/exit, re-platforming, and long-term support.

### 21.4. Do Not Price Data Loss as a Routine Line Item

Risk-adjusted costs aid decisions, yet losing acknowledged writes or breaching residency can be a hard gate that cannot be offset by a small expected cost.

## 22. Self-Managed Model

\[
C_{\text{self/month}}=
C_{\text{nodes}}+C_{\text{disks}}+C_{\text{network}}
+C_{\text{backup}}+C_{\text{observability}}
+C_{\text{license/support}}+C_{\text{labor}}.
\]

A **completely hypothetical** example in USD/month:

| Component | Assumption | Cost |
|---|---|---:|
| 3 nodes | 450 USD/node-month | 1,350 |
| Disks for nodes | 3 × 500 GB × 0.08 | 120 |
| Backup repository | 700 GB × 0.025 | 17.50 |
| Network | 300 GB × 0.10 | 30 |
| Monitoring/logs | Assumed flat package | 100 |
| Operations labor | 30 hours × 60 USD | 1,800 |
| Commercial support | Assumed package | 400 |
| **Hypothetical total** | | **3,817.50** |

### 22.1. These Are Not Real Vendor Prices

Numbers only illustrate the formula. In real markets, node sizes, disk tiers, networks, DR, licenses, and salaries vary; obtain official quotes.

### 22.2. Staffing Cost Is Never Zero When SREs Work on It

A DBA spending 30 hours/month is not "free" even as internal staff. Comparing managed vs self-managed must count opportunity cost and 24/7 escalation.

### 22.3. Are 3 Nodes Enough HA?

This example has not yet proven replica factor, N−1 capacity, multi-AZ, disk headroom, or peak throughput; benchmark before using numbers to compare.

### 22.4. DR and Test Environments

If the organization needs staging, DR standby, load-test clusters, or active-active, add them; the table above does not cover all environments.

## 23. Managed Usage-Based Model

\[
C_{\text{managed/month}}=
C_{\text{readUnits}}+C_{\text{writeUnits}}
+C_{\text{storage}}+C_{\text{index}}
+C_{\text{backup}}+C_{\text{egress}}
+C_{\text{security}}+C_{\text{support}}+C_{\text{monitoring}}.
\]

A **hypothetical** example, not representing pricing or billing formulas of any provider:

| Meter | Monthly Volume | Illustrative Rate | Amount |
|---|---:|---:|---:|
| Read units | 600 million units | 0.25 USD/million | 150 |
| Write units | 60 million units | 1.20 USD/million | 72 |
| Data storage | 500 GB-month | 0.20 USD/GB-month | 100 |
| Index storage | 120 GB-month | 0.20 USD/GB-month | 24 |
| Backup/PITR storage | 500 GB-month | 0.08 USD/GB-month | 40 |
| Egress | 300 GB | 0.10 USD/GB | 30 |
| Monitoring/logs | Assumed fixed | | 50 |
| Support | Assumed fixed | | 200 |
| **Hypothetical total** | | | **666 USD/month** |

### 23.1. Do Not Interpret as 600 Million HTTP GETs

In this table, 600 million **billable read units** were already converted from the workload. If one query consumes 20 units, HTTP requests are far fewer.

### 23.2. Avoid Double-Counting Indexes

The table treats 500 GB data and 120 GB index as **non-overlapping**. If a service includes indexes in the same storage meter, adjust the model so you do not double-charge.

### 23.3. Do Not Assume 666 USD Is Automatically Cheaper Than 3,817.50 USD

The two tables have not yet proven equivalent throughput, p99, replication, region count, compliance, recovery objectives, or on-call models. Comparisons must normalize for **the same service-level outcome**.

### 23.4. High-Traffic Query Shapes Can Flip the Outcome

A range scan consuming many units or a throttled hot partition can make usage-based options expensive, slow, or force redesigns. Measure units in a PoC with realistic datasets.

## 24. Evaluating Numbers Across Scenarios

| Scenario | Workload | Items to Check |
|---|---|---|
| **Low/base** | 30–50% forecast, minimal bursts | Minimum fees, idle nodes, expired free tiers |
| **Expected** | Seasonal forecast | Units, write amplification, growth |
| **Peak/stress** | 2–5× during campaigns/incidents | Autoscale, throttling, hot keys, overprovisioning |
| **DR/failover** | Node/region loss, rebuild | Egress, restore compute, temporary double capacity |
| **Migration/exit** | Backfill + dual running | Double billing, data export, engineering effort |

### 24.1. Expected Average Is Insufficient for Node Sizing

Self-managed provisions for peak + failure headroom; managed provisioned throughput may also need high baseline capacity before autoscale catches up.

### 24.2. Even a 10-Minute Peak Carries Risk

Autoscale lag can cause throttling during bursts; evaluate SLA right inside the peak window, not just on the monthly bill.

### 24.3. Compounding Growth

At 40%/year data growth, storage/indexes/backups/network can multiply severalfold over three years. Three-year TCO must model growth and hardware refreshes/upgrades.

### 24.4. Reasonable Worst-Case Differs from Infinite

You need not buy capacity for every implausible fantasy, yet you need buffers and a plan when forecasts are exceeded.

## 25. Costs Over Time: 12, 24, 36 Months

A decision signed today may run for three years:

\[
TCO_{36m}=
C_{\text{one-time migration}}
+\sum_{m=1}^{36} C_m
+C_{\text{planned upgrades}}
+C_{\text{exit reserve}}.
\]

### 25.1. Do Not Multiply Month 1 Cost by 36 When Data Grows

Forecasts need data growth, query growth, pricing tiers, support escalation, headcount, and SLA changes.

### 25.2. One-Time Migration

Data movement, dual runs, CDC, schema conversion, training, load tests, and downtime risk can make a "cheaper monthly" option costlier in year one.

### 25.3. NPV When Finance Requires It

Cash flows can be discounted at a finance-approved discount rate; never pick an arbitrary rate and call it an official business case.

### 25.4. Price Increase Risk

Subscription fees, cloud rate cards, and volume discounts can change; run ±20–50% sensitivity or per contract terms instead of assuming today's price stays frozen.

## 26. Java: Cost Calculation Model with Explicit Units

Java 17+ example taking **normalized units** and hypothetical rates; it does not convert raw API calls into request units:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public record MonthlyUsage(
    BigDecimal millionReadUnits,
    BigDecimal millionWriteUnits,
    BigDecimal dataGbMonth,
    BigDecimal indexGbMonth,
    BigDecimal backupGbMonth,
    BigDecimal egressGb
) {
    public MonthlyUsage {
        for (BigDecimal v : new BigDecimal[] {
                millionReadUnits, millionWriteUnits, dataGbMonth,
                indexGbMonth, backupGbMonth, egressGb }) {
            Objects.requireNonNull(v);
            if (v.signum() < 0) {
                throw new IllegalArgumentException("negative usage");
            }
        }
    }
}

public record UnitRates(
    BigDecimal readPerMillion,
    BigDecimal writePerMillion,
    BigDecimal dataPerGbMonth,
    BigDecimal indexPerGbMonth,
    BigDecimal backupPerGbMonth,
    BigDecimal egressPerGb,
    BigDecimal monthlySupport,
    BigDecimal monthlyMonitoring
) {}

public final class MonthlyCost {
    private MonthlyCost() {}

    public static BigDecimal estimate(
            MonthlyUsage u, UnitRates r) {
        return u.millionReadUnits().multiply(r.readPerMillion())
            .add(u.millionWriteUnits().multiply(r.writePerMillion()))
            .add(u.dataGbMonth().multiply(r.dataPerGbMonth()))
            .add(u.indexGbMonth().multiply(r.indexPerGbMonth()))
            .add(u.backupGbMonth().multiply(r.backupPerGbMonth()))
            .add(u.egressGb().multiply(r.egressPerGb()))
            .add(r.monthlySupport())
            .add(r.monthlyMonitoring());
    }
}
~~~

### 26.1. Model Covers Part of Total Cost, Not a Vendor Price Sheet

Omits tiered rates, capacity minimums, storage replication metering, RU conversion, taxes, discounts, restore retrieval fees, and currency conversions. Never plug into real billing uncalibrated.

### 26.2. Use `BigDecimal` for Money

Avoids binary floating-point errors from `double` in monetary math, yet still requires defining currency, scale, rounding policy, and effective dates.

### 26.3. Model Units Must Be Named Explicitly

600 means 600 million units, not 600 requests. Confusing 1,000,000 units with 1 vendor billable unit can throw cost off by a millionfold.

### 26.4. Add Rate Validation

In production code, reject null/negative rates, verify SKU/region/price version, and attach source links; the example focuses on the calculation.

## 27. JUnit: Locking Hypothetical Calculations

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

final class MonthlyCostTest {
    private static BigDecimal d(String value) {
        return new BigDecimal(value);
    }

    @Test
    void estimatesIllustrativeMonthlySpend() {
        MonthlyUsage usage = new MonthlyUsage(
            d("600"), d("60"), d("500"),
            d("120"), d("500"), d("300"));
        UnitRates rates = new UnitRates(
            d("0.25"), d("1.20"), d("0.20"),
            d("0.20"), d("0.08"), d("0.10"),
            d("200"), d("50"));

        BigDecimal total = MonthlyCost.estimate(usage, rates);
        assertEquals(0, total.compareTo(d("666.00")));
    }
}
~~~

### 27.1. Arithmetically Passing Tests Do Not Validate Market Prices

It proves the formula produces the expected figure, not the actual rates of DynamoDB, Cosmos DB, MongoDB Atlas, or any service.

### 27.2. Add Corner-Case Tests

Zero traffic with minimums/support, storage growth, negative usage, index size included in base storage, peak autoscale, cross-region fees, and 3-year accumulation.

### 27.3. Regression Tests for the Cost Model

Keep golden scenarios and diff whenever finance/vendors update rate cards; pin data versions and never edit rates without review.

## 28. Sensitivity Analysis Matters More Than One Total

Vary a few inputs:

~~~text
Baseline assumption:
    600 million read units/month
    60 million write units/month
    500 GB data

Scenario A:
    Read units × 2 due to new query fan-out

Scenario B:
    Storage × 2 due to longer retention/index growth

Scenario C:
    Multi-region replication + backup offsite

Scenario D:
    Peak burst requires 3× provisioned capacity
~~~

### 28.1. Query Design Can Dictate the Bill

An `listOrders` endpoint touching 32 partitions instead of 1 can multiply read units dramatically; choosing a database before designing the data model ignores a dominant variable.

### 28.2. SLAs Reshape Architecture

Higher availability SLOs can mandate extra AZs/regions, standby capacity, support, backups, and DR drills. Cost cannot be compared flatly against a single-node dev box.

### 28.3. Lock-In Can Make Exit Costs Nonlinear

Relying on proprietary APIs, custom indexes, change streams, transaction semantics, or service-specific query languages makes migration far costlier than egress fees alone.

## 29. PoC Must Be a "Proof of Performance and Cost"

A properly scoped PoC measures:

~~~text
Seed representative data and indexes
    -> Run realistic API workload
    -> Collect operation-level billed units/cost
    -> Measure p95/p99, throughput, errors
    -> Simulate failover, restore and backup
    -> Measure admin effort and automation
    -> Reconcile cost estimate with provider invoice/usage metrics
~~~

### 29.1. Do Not Test Only Hello-World CRUD

A passing `insertOne` does not prove tenant queries, conditional reservations, online index builds, CDC, or cross-region restores.

### 29.2. Representative Data

Cover hot tenants, document sizes, TTL/tombstones, index selectivity, growth, read/write mix, and peaks. A 1,000-record PoC hides partition skew.

### 29.3. Measure Operation-Level Cost

For managed services, record consumed RU/read/write units, scanned vs returned, and cross-partition query cost. For self-managed, measure CPU/IO/bytes/op and headroom.

### 29.4. Exercise Real Operational Tasks

Add nodes, build indexes, fail over, run restore tests, and cut over services—this is where many edition and managed-tier differences surface.

### 29.5. Do Not Over-Tune the PoC

A specialist team spending weeks tweaking configs can achieve stellar benchmarks that production lacks the staff to sustain. Document required effort and tunings.

## 30. Product Group Comparison: Use as a Guide, Not a Price Quote

| Illustrative Group | Editions/Licenses to Verify | Services/Deployments to Compare |
|---|---|---|
| MongoDB | Community Server, Enterprise, versioned components/drivers | Self-managed, Atlas, and tiers |
| Apache Cassandra | Apache distro / third-party / commercial features/support | Self-managed, vendor-managed Cassandra-compatible |
| ScyllaDB | OSS/source-available/commercial terms per version/distribution | Self-managed / Cloud services |
| Redis | Licenses vary across releases/distributions; module support | Self-managed, enterprise, managed compatible services |
| OpenSearch | Apache-licensed distro and plugins; verify exact artifacts | Self-managed, managed OpenSearch services |
| Elasticsearch | Multi-license/source and distribution terms per version | Self-managed Elastic tiers/cloud |
| Couchbase | Community/Enterprise/Capella terms | Self-managed, managed service |
| DynamoDB | Managed service terms, not just engine binary license | On-demand/provisioned, global tables, backups |
| Cosmos DB | Managed service terms and API/consistency tiers | Provisioned/serverless/autoscale as supported |
| Firestore | Managed service terms, billing/query/listener units | Native/Datastore modes per application |

### 30.1. This Table Does Not Assert Current Prices, Licenses, or Features

Those change by release, region, and contract. This is a list of **questions to verify**; decision records must point to official terms verified at procurement time.

### 30.2. Compatible API Does Not Mean Equivalent Behavior

Two services accepting CQL/Redis APIs or MongoDB-like drivers may still differ in transaction isolation, CDC, TTL, consistency, indexes, quotas, or licensing.

### 30.3. Self-Hosted Engine and Same-Brand Managed Service Are Different Commercial Products

Backup management, networking, metrics, support, data residency, and storage metering can differ substantially.

## 31. MongoDB: Distinguishing Community, Enterprise, and Atlas

### 31.1. Community Server License

MongoDB Community Server releases from different eras carry different licenses; modern source releases since the 2018 transition typically use the **Server Side Public License (SSPL)** for server code. Never extrapolate from very old releases or the Java driver license. Check the exact source/binary version and vendor licensing page before approving.

### 31.2. Enterprise and Subscription

MongoDB Enterprise / Enterprise Advanced is typically a commercial option with contractually defined entitlements, support, and features. Verify cluster/node licensing scope, security/audit/backup tools, and upgrade rights.

### 31.3. Atlas Is a Service

Atlas offers service tiers, cluster/serverless or usage/capacity pricing per config; backups, data transfer, support, Search, and add-ons can introduce separate meters. Never apply Community licensing terms to infer Atlas contracts.

### 31.4. Workload

Measure index storage, writes with write concern, read fan-out on sharded clusters, replica placement, PITR, and cross-region networking; faster indexed reads can trade off against write cost.

### 31.5. Decision Gate

If planning to expose database functionality to customers as a service, obtain legal review of exact licenses/contracts. If simply using Atlas as an app backend, verify service terms, SLA, billing, and residency.

## 32. Cassandra and the CQL-Compatible Ecosystem

### 32.1. Apache Cassandra

Apache Cassandra is an Apache Software Foundation project under the Apache License 2.0 in official distributions; still inspect third-party dependencies, notices, and exact distro artifacts.

### 32.2. Self-Managed TCO

Usually requires operating replica topologies, compaction, repair, tombstones, schema changes, backups/restores, CDC, and capacity. "Zero license fee" does not erase those tasks.

### 32.3. Vendor Distributions / Managed

Offerings sold with support, enhanced tooling, or managed CQL services may differ in features, licenses, and operational models from upstream Apache Cassandra.

### 32.4. Compatible CQL Does Not Guarantee Free Exit

Storage internals, LWT/transaction semantics, CDC, drivers, backups, and performance tuning can differ. Test migration and API contracts.

### 32.5. Performance/Cost

For write-heavy workloads, factor in replication, compaction amplification, repair bandwidth, tombstone overhead, cluster headroom, and cross-AZ traffic.

## 33. DynamoDB: Buying a Service, Not a "Server Edition"

### 33.1. Service Model

DynamoDB is AWS-managed NoSQL; commercial decisions typically focus on capacity modes, table/index features, transactions, backup/PITR, Streams, global tables, and accounts/regions.

### 33.2. Units

Costs depend on read/write capacity units or request units normalized by API/size/consistency/transactions, index/storage/backups, and replication. Check official billing formulas for the target region and mode.

### 33.3. Hot Partitions

One hot partition key can throttle even when total provisioned capacity has headroom; benchmark partition distributions rather than inferring from aggregate bills.

### 33.4. GSIs

Adding Global Secondary Indexes increases storage and write maintenance; GSIs also carry read consistency constraints. Cheap point reads do not prove multi-index queries are cheap.

### 33.5. Cross-Region

Global tables/replication require understanding conflicts, RPO, data residency, and replicated-write billing—not merely adding "region B" to a diagram.

## 34. Cosmos DB for NoSQL: RUs Are Part of Data Design

### 34.1. Provisioned, Autoscale, and Serverless

Capacity/billing choices depend on account type, region, and supported capabilities. Verify where needed features exist and check minimums.

### 34.2. Request Charge

RUs for point reads differ from cross-partition queries or transactional batches; partition keys, indexing policies, document sizes, and consistency strongly influence cost.

### 34.3. Indexing Policy

Default vs custom indexing trades read convenience against write RUs and storage. PoCs must run the intended production indexing policy.

### 34.4. Multi-Region

Adding regions and read/write routing changes SLA/availability and cost; verify consistency levels and conflict-resolution semantics.

### 34.5. Backup/Recovery

Periodic/continuous backup modes, restore limits, and storage regions must be verified by account type/version; never assume every configuration shares identical PITR.

## 35. Redis: Pricing by Cache Role vs Source Role

### 35.1. Verify License by Version

Redis and its distributions/forks have changed licenses over time. When deciding on self-hosting, redistribution, or managed services, record exact engine version, vendor, and terms; never apply an older version's license docs to a newer release.

### 35.2. Redis as Cache

When backed by another authoritative DB, a Redis failure can be rebuilt; TCO centers on RAM, replicas, optional persistence, eviction, failover, and refill pressure.

### 35.3. Redis as Valuable Data Source

If data lives only in Redis, account for AOF/RDB persistence, backups, restores, write-loss contracts, replication durability, and monitoring just like any source database.

### 35.4. Hot Keys and Cluster

Buying more RAM/nodes may not fix a hot slot or hot counter. Benchmark key distributions, hash tags, and multi-key command constraints.

### 35.5. Managed Compatible Services

Never assume every Redis-compatible managed service supports identical scripts, modules, RESP versions, persistence, cluster topologies, or licenses.

## 36. OpenSearch and Elasticsearch: Separate Project, License, and Features

### 36.1. OpenSearch

OpenSearch distributes source under the Apache License 2.0; still inspect plugins, vendor distributions, and managed service terms separately.

### 36.2. Elasticsearch

Elasticsearch has a history of varying licensing choices across versions/source distributions, including vendor-managed licenses and other options. Never summarize licensing in one sweeping sentence across all artifacts/releases; check official sources for the exact version.

### 36.3. Search/Vector/Analytics Features

Indexing/search, security, connectors, alerting, and ML/vector features can vary by edition, service, and resource tier. Newer features sometimes carry separate compute charges.

### 36.4. Cost

Shard count, replica factor, segment merges, storage tiers, memory, indexing throughput, query caches, and snapshot repositories/egress all drive TCO.

### 36.5. Should Search Be the Primary Source?

Using a search projection rebuildable from a NoSQL authoritative source entails very different backup/consistency requirements from using the search index as the sole system of record.

## 37. Couchbase and ScyllaDB: Verify the Exact Distribution

### 37.1. Couchbase

Community, Enterprise, and Capella must be compared by exact version/contract across query/index, HA, backups, RBAC, support, and licensing. Never infer all features from the name "Couchbase".

### 37.2. ScyllaDB

Distributions, licensing, and service offerings can evolve over time and across versions; verify terms for the exact deployment. CQL compatibility does not imply full feature/operational compatibility.

### 37.3. Test Real Migration

In PoCs, run read/write workloads, LWT/CAS, compaction, CDC, backups/restores, and metrics—especially crucial when migrating from Cassandra to a CQL-compatible service.

### 37.4. Check Support Scope

Does the support contract cover driver/OS/Kubernetes/connector issues? Which layers of a distributed deployment does the vendor own?

## 38. Firestore and Cloud-Native Document Services

### 38.1. Service-Only Evaluation

Firestore is a managed document database; edition comparisons translate into modes, APIs, regions, billing meters, and service feature constraints.

### 38.2. Billing Units

Reads/writes/deletes, index storage, query/listener behavior, backups, and networking all affect cost; active app user counts alone cannot estimate bills.

### 38.3. Transaction Semantics

Client SDKs may retry transaction callbacks; PoCs must verify external side effects never double-run and measure contention costs.

### 38.4. Lock-In

Security rules, indexes, query languages, and offline client sync can make migrating off the service costly. Include an exit plan in the decision.

## 39. RFI/RFP Vendor Questionnaire

| Category | Questions for the Vendor |
|---|---|
| Product identity | Exact SKU, edition, release, engine/service version? |
| Legal | License text, permitted internal/SaaS/redistribution use? |
| Support | 24/7? Severity levels, response/escalation? |
| Features | Audit, SSO, encryption, KMS, CDC, PITR, indexing? |
| Limits | Transactions, max item size, quotas, partition limits? |
| Availability | HA architecture, failover, uptime SLA/exclusions? |
| Durability | ACK semantics, RPO by failure scenario? |
| Regions | Allowed regions, backup locations, subprocessors? |
| Pricing | Meters, minimums, overages, autoscale, egress, discounts? |
| Backups | Retention, cross-account/region, restore billing? |
| Migration | Import/export, CDC, schema transforms, downtime/egress? |
| Exit | Formats, time windows, deletion proof, termination process? |
| Audit | Security reports, SOC/ISO where applicable, responsibilities? |
| Roadmap | EOL policy, support duration, upgrade compatibility? |

### 39.1. Require Written Documentation

Do not rely on demos or sales assurances that "it can do that"; request SKU-specific docs/contracts, limitations, and pricing with effective dates.

### 39.2. Unknown Is Not "Yes"

An unverified capability needs a PoC, contract clause, or risk owner. Never fill in capabilities by analogy with sibling products.

### 39.3. Ask About Price Increases

Price-change notice periods, committed spend, renewals, minimum contract terms, annual uplifts, and termination rights shape multi-year TCO.

## 40. Scoring Options: Hard Gates Before Weighted Scores

Process:

~~~text
Candidates
  -> HARD GATES:
       legal use permitted?
       data residency?
       correctness/transaction semantics?
       RPO/RTO and compliance feasible?
       minimum support/availability?
  -> POC / measured constraints
  -> Weighted scores for survivors
  -> 3-year TCO and risk review
  -> Decision memo with tradeoffs
~~~

### 40.1. Hard Gates Cannot Be Compensated

A candidate lacking proper license rights or tenant isolation must be eliminated or redesigned rather than winning on low price.

### 40.2. Weighted Criteria

Example (summing to 100%): business fit 25%, performance 20%, operations 15%, security/compliance 15%, TCO 15%, portability 10%. These are illustrative weights; tailor to organizational goals.

### 40.3. Scores Must Have Sources

A 5/5 for "operational readiness" must be backed by a PoC, runbook, support contract, or repeatable observation.

### 40.4. Weight Sensitivity

If shifting TCO weight from 15%→30% flips the "winner", surface that sensitivity to decision makers rather than hiding it.

## 41. Example Conditional Decision Matrix

Three hypothetical options:

| Criterion | OSS Self-Managed | Commercial Self-Managed | Managed |
|---|---|---|---|
| Permitted usage rights | Legal review | Contract review | Service terms review |
| Enterprise features | May lack/need plugins | May be included; check SKU | Tier-dependent |
| Infra operations | Internal team | Internal team | Shared with provider |
| Capacity scaling | Self-orchestrated | Self-orchestrated | API/service limits |
| Low-load TCO | Min nodes + labor | Min nodes + license | Possible minimums/usage |
| High-load TCO | Efficiency-dependent | Efficiency + license | Unit rates/quotas |
| Custom tuning | Often deeper | Often deeper | May be constrained |
| DR controls | Self-designed/tested | Self + support | Service features + customer runbooks |
| Exit | Direct data file/API control | License/contract constraints | Export/egress/API lock-in |

### 41.1. Do Not Assume Managed Is Always Better

Managed appeals to small teams needing fast time-to-market and facing high ops complexity; yet heavy usage bills or strict data/latency constraints can favor self-hosting.

### 41.2. Do Not Assume Self-Managed Is Always Cheaper

If 24/7 coverage, multi-region, backup drills, security hardening, and DBAs are needed, operating labor can exceed subscription costs.

### 41.3. Hybrid Can Make Sense

For instance: managed authoritative NoSQL with self-managed Redis cache, or vice versa. Yet every extra system adds integration/ops and failure modes; never go hybrid solely to optimize one price sheet.

## 42. Vendor Lock-In and Right to Exit

### 42.1. Data Format

Can full records, metadata, indexes, TTLs, event positions, and auth mappings export cleanly to open formats? At what rate limits and cost?

### 42.2. Query Semantics

Document querying/indexing, consistency, transactions, CDC, and partition keys can differ drastically even when both products are called NoSQL.

### 42.3. Dual Run During Migration

To keep writes live, migration usually needs backfill + change capture + reconciliation + cutover. During that window you pay for both platforms and network transfer.

### 42.4. Operator Skills

Teams fluent in one system or cloud SDK need training when switching; that is real cost and incident risk.

### 42.5. Rehearse an "Exit Drill"

PoCs should export a sizable sample dataset, restore it elsewhere, and verify IDs/versions/TTLs/invariants—do not wait until contract end.

## 43. Security & Contract Risk Register

| Risk | Signal | Countermeasure |
|---|---|---|
| License mismatch | Unreviewed service offering | Legal check on exact version/use |
| Feature missing | SSO/PITR locked to higher tier | SKU proof, budget upgrade |
| Price uncertainty | Leaving trial; unmeasured request units | PoC cost telemetry, scenarios |
| Hidden egress | Heavy cross-region egress | Placement and transfer budget |
| Compliance gap | Backups outside allowed regions | Residency mapping and contractual proof |
| Vendor exit | Proprietary CDC/query semantics | Export drill, migration reserve |
| Availability mismatch | SLA excludes topology/maintenance | App SLOs, DR tests |
| Support gap | No 24/7 severity-1 coverage | Support tier or internal on-call |
| Budget overrun | Unbounded autoscale spend | Alerts, quotas, safeguards |
| Capacity bottleneck | Hot partitions despite idle cluster | Data model tests, per-key metrics |
| Data loss | Async replication treated as zero RPO | Durability contracts and failure drills |

### 43.1. Risk Owners Are Mandatory

Every `UNKNOWN` or conditional feature needs an owner, deadline, workaround, and decision criterion.

### 43.2. Do Not Turn Every Risk into Dollars

Breaching legal terms or data residency can be unacceptable at any price; enforce via hard gates.

## 44. Step-by-Step Selection Process

1. **Capture use case**: workload types, data sizes, peaks, queries/consistency, tenants, residency, RPO/RTO.
2. **Eliminate non-compliant options**: correctness, security, legal licensing, region, and support gates.
3. **Identify candidates**: product/version/edition/SKU/deployment/service terms.
4. **Build feature/limits matrix**: `YES/NO/CONDITIONAL/UNKNOWN` with evidence.
5. **Build workload model**: converted read/write units, hot keys, storage, indexes, CDC, backups.
6. **Build cost model**: direct spend, staff/ops, DR, network, support, migration, and growth.
7. **Run PoCs**: identical dataset and API workload, p99, throughput, fault/restore, billable units.
8. **Review with legal and security**: licensing, DPA, IAM, audits, data residency, and termination.
9. **Run sensitivity**: low/base/peak/DR/exit, 12–36 months, rate changes.
10. **Write decision**: choice, rationale, trade-offs, unknowns, approvals, fallback, and review date.

### 44.1. Never Invert the Order

Picking an option for advertised price first and checking consistency/edition/licensing later risks forced re-platforming right before production.

### 44.2. When Data Is Insufficient

Record "unverified" rather than inventing estimates as facts. Use conditional recommendations with clear pre-signing verification gates.

### 44.3. Schedule Re-Evaluations

Prices, licenses, edition features, workloads, and regulations evolve. A sound decision today is not guaranteed forever.

## 45. Short Decision Memo Template

~~~markdown
# Database selection decision

## Use scope
- Workload:
- Data/regions:
- Consistency and RPO/RTO:
- Internal/SaaS/redistribution:

## Candidates
| Product | Version | Edition/SKU | Deployment |
|---|---|---|---|
| Candidate A | ... | ... | ... |
| Candidate B | ... | ... | ... |

## Hard gates
| Gate | A | B | Evidence |
|---|---|---|---|
| License/use | ... | ... | official terms |
| Residency | ... | ... | region/DPA |
| Recovery | ... | ... | restore POC |
| Correctness | ... | ... | tests |

## Measured POC
- Dataset and load profile:
- p99/errors:
- Billable units/cost:
- Backup/restore result:

## Three-year TCO
- Base/peak/DR/exit assumptions:
- Cost ranges and sensitivity:
- Operational staffing:

## Decision
- Selected option:
- Tradeoffs and non-goals:
- Remaining risks and owners:
- Conditions before production:
~~~

### 45.1. Evidence Is Part of the Decision

Link terms, PoC results, rate card dates, invoices, support statements, and security reviews so newcomers understand why the choice was made.

### 45.2. Never Substitute a Memo for a Contract

Legal review and signed agreements grant usage rights—not a word like "licensed" inside an architecture doc.

## 46. Comprehensive Scenario: Multi-Tenant Booking Platform

Suppose the system uses Java Spring and needs:

~~~text
Tenants:
    2,000 small tenants
    4 enterprise tenants with burst traffic

Data:
    50 million Order/Reservation documents
    average logical 2 KB per document
    40% annual growth

Queries:
    get booking by ID
    list bookings by tenant and month
    conditional reserve one slot

Requirements:
    approved region only
    strict tenant isolation
    PITR and tested restore
    24/7 incident path
    no duplicate booking under retries
~~~

### 46.1. License Hard Gate

If exposing only a booking API, describe that explicitly and do not label it database-as-a-service; if later exposing direct database query APIs to customers, re-review licenses/service agreements.

### 46.2. Edition Hard Gate

Verify SSO/audit/backup/KMS/region and transaction/conditional-write limits at the exact tier. If Community requires building custom auditing, price that effort/risk into the option.

### 46.3. Cost

Calculate data+index bytes, billable read/write units, 2–3 regions if needed, backup/PITR, offsite copies, support, and engineering hours. Never treat 50M × 2 KB as the entire bill.

### 46.4. Workload Spikes

Whale tenants create hot partitions; PoCs must use skewed traffic, not uniform random IDs. Size capacity for bursts and N−1.

### 46.5. Correctness

No double-booking is a hard gate; a cheap storage option failing that invariant in the proposed architecture must be eliminated or paired with a verified separate authority layer.

## 47. Common Misconceptions

### "Community Is Completely Free"

Zero license fees do not erase infrastructure, staffing, security, backups, and incident costs.

### "Public Source Code Means Open Source"

Not necessarily; check what usage rights the license actually grants and whether it is recognized OSS.

### "All Versions of a Product Share One License"

Not necessarily, especially when projects change terms or multi-license.

### "Apache-Licensed Driver Means Apache-Licensed Server"

False; each artifact carries its own license.

### "Managed Service Has Identical Legal Rights to Self-Hosting Community"

No; customers typically sign distinct service terms and entitlements.

### "Just Compare Price per Million Requests"

No: billable units depend on item size, consistency, scans, indexes, and transactions.

### "Storage GB Equals JSON Size on Disk"

No: replication, indexes, metadata, compression, and provider billing differ.

### "Managed Needs Zero SRE"

False: app SLOs, key/index design, IAM, backup drills, incident response, and cost ownership remain necessary.

### "A 99.9% SLA Means the App Hits 99.9%"

No: app, network, auth, downstream services, and SLA exclusions also apply.

### "Enabling PITR Means Done"

No: retention windows, restore APIs, DR sites, and reconciliation must still be verified.

### "Multi-Region Means RPO Equals Zero"

Not if async replication, conflict models, and failover semantics allow losing acknowledged writes.

### "GSIs/Indexes Only Make Reads Cheaper"

No: index storage/write maintenance and query plans are trade-offs.

### "A 10,000-Record Test Forecasts 1 TB"

No: partition skew, compaction, caching, and read amplification behave differently.

### "Month 1 Price × 36 Equals Three-Year TCO"

Not when growth, support, pricing, DR, and migration costs evolve.

### "List Price Is Always What You Pay"

No: taxes, discounts, regions, private pricing, minimum spend, and currencies can differ.

### "Compatible API Means Zero-Effort Migration"

No: consistency, transactions, CDC, indexes, TTL, and ops semantics can differ.

### "A Candidate Violating Residency Can Win on Price Score"

No: residency/licensing/correctness are hard gates, not discretionary bonus/penalty points.

## 48. NoSQL Selection Sign-Off Checklist

1. Are **workload and usage scope** explicitly documented?
2. Did you separate internal, SaaS backend, DB-as-a-service, and binary redistribution?
3. Are exact product/version/edition/SKU/deployment recorded?
4. Did you obtain official license texts for exact artifacts/versions?
5. Did you distinguish open-source vs source-available vs commercial properly?
6. Did legal review service hosting, distribution, or modified source where applicable?
7. Did you check driver, plugin, connector, and container licenses?
8. Are usage rights verified for staging, production, and DR?
9. Is there a versioned feature matrix with sources and dates?
10. Are hard gates defined for correctness, residency, and security?
11. Did you verify SSO, auditing, KMS, encryption, and network isolation?
12. Did you verify PITR/backup/restore scope per tier?
13. Did you check support severities and SLA exclusions?
14. Is the managed service shared-responsibility matrix understood?
15. Did you capture real read/write rates, item sizes, and query patterns?
16. Are consistency/transaction semantics defined per operation?
17. Did you calculate billable units rather than merely counting HTTP requests?
18. Did you include indexes, CDC, backups, network, and monitoring?
19. Did you avoid double-counting storage/replicas?
20. Did you account for N−1, peak bursts, autoscale limits, and hot partitions?
21. Did you price on-call/tuning/upgrade staffing for self-managed?
22. Did you forecast storage/workload growth over 12–36 months?
23. Did you run sensitivity across low/expected/peak/DR/exit?
24. Did you check cost alerts, quotas, budget owners, and negotiated discounts?
25. Did you run PoCs with representative datasets measuring p99/errors?
26. Did you measure usage/cost from service metrics or sample invoices?
27. Did you run failover and restore drills in the PoC?
28. Did you assess API compatibility and exit/migration plans?
29. Did you archive vendor/SKU/price effective-date evidence?
30. Do you have a decision memo, risk owners, and review schedule?

## 49. Practice Exercises

### Exercise 1 — Separate Four Axes

Given a pitch: "Database X Enterprise managed, secure, 99.99% SLA, free trial", separate what belongs to edition, license, service, and price. What information remains unproven?

### Exercise 2 — Community vs Free

A company downloads a Community binary at zero cost. List at least eight TCO items that are not license fees.

### Exercise 3 — Open Source vs Source-Available

Why is public source code insufficient to claim software is OSI open source? List questions to ask about an SSPL/BSL/custom-license project.

### Exercise 4 — SaaS Backend

A booking app uses an internal database while clients call only the booking API. Write a use description for legal and explain why you must not self-conclude it is identical to DB-as-a-service.

### Exercise 5 — Distribution

A company embeds a NoSQL binary inside an appliance shipped to customers. Which license obligations differ from running on internal servers?

### Exercise 6 — Versions

Two versions of the same product can carry different licenses. Design an artifact/version/license evidence record to gate upgrades.

### Exercise 7 — Driver License

The Java driver uses Apache-2.0 while the server uses a different license. Why cannot the server license be inferred from the driver?

### Exercise 8 — Feature Matrix

Build a matrix across Community, Enterprise, Managed Basic, and Managed Advanced for PITR, SSO, auditing, BYOK, CDC, multi-region, and support.

### Exercise 9 — Hard Gate

Candidate A is cheap yet places backups outside allowed regions. Candidate B costs more yet satisfies residency. Would you use weighted scoring to let A win? Why?

### Exercise 10 — SLA

The DB has a 99.9% availability SLA while API auth fails frequently. Distinguish database SLA from application SLO and propose measurements.

### Exercise 11 — Support

A contract says "sev1 response within 30 minutes". Does that mean outages are fixed in 30 minutes? What else must you ask the vendor?

### Exercise 12 — Storage

50 million documents × 2 KB equals how many decimal GB of logical data? List additional items needed for 3-replica self-managed storage.

### Exercise 13 — Read Units

One API runs a range query returning 100 documents while another reads one item. Why do one million HTTP requests not equal one million billable read units?

### Exercise 14 — Transaction Cost

Adding conditional writes and transactional batches to the workload: which pricing/API semantics must you verify before estimating?

### Exercise 15 — Index Trade-Off

A new index cuts query units by 40% while increasing write costs and index storage. Set up a post-change TCO comparison.

### Exercise 16 — Managed Example

Recompute the table with 600M read units, 60M write units, 500 GB data, 120 GB index, 500 GB backup, 300 GB egress, and two fixed fees; explain why 666 USD is strictly hypothetical.

### Exercise 17 — Self-Managed Example

Sum nodes, disks, backups, network, monitoring, support, and 30 staff hours; why cannot you conclude self-managed is costlier than managed without measuring equal SLA/workload?

### Exercise 18 — Growth

500 GB of data grows 40%/year. Estimate data storage after three years with compounding growth, then examine effects on indexes/backups.

### Exercise 19 — Peak Load

Average traffic is 3,000 RPS while peak hits 15,000 RPS for 15 minutes. Compare provisioned capacity, on-demand/serverless, and autoscale behavior.

### Exercise 20 — Hot Tenant

One tenant drives 70% of writes on one partition. Why might raising provisioned capacity alone fail to stop throttling?

### Exercise 21 — Multi-Region

Propose three-AZ HA vs multi-region architectures; compare effects on RPO/RTO, networking, data residency, and price.

### Exercise 22 — Backups

Keep 7 days of PITR, 12 weekly snapshots, and one immutable offsite copy. List storage, transfer, key, restore-drill, and support costs.

### Exercise 23 — DR Licensing

A commercial database runs primary at A and standby at B. What must you ask the vendor about active/passive DR license entitlements and support?

### Exercise 24 — DynamoDB

Design measurements for read/write units, hot keys, GSIs, PITR, and global replication without relying on host-level disk metrics.

### Exercise 25 — Cosmos DB

Design a PoC covering partition keys, RU charges, consistency, indexing policies, and autoscale. Include enough data skew to test hot partitions.

### Exercise 26 — MongoDB

Compare self-managed Community, commercial Enterprise, and Atlas across license/use, audit/backup/support, queries/indexes, and TCO.

### Exercise 27 — Cassandra

Apache Cassandra carries no commercial engine license fee in appropriate distributions. Estimate costs for repair, compaction, disk headroom, backups, and 24/7 on-call.

### Exercise 28 — Redis

Compare Redis as a rebuildable cache vs Redis as a business-state source. What changes in durability, backups, and cost?

### Exercise 29 — OpenSearch/Elasticsearch

Compare source licenses of a specific distribution/version, managed service terms, security/vector features, and index storage costs; why must you not compare generically by logo?

### Exercise 30 — Provider Lock-In

To migrate off a managed database after three years requires export/CDC, dual run, schema translation, egress, and engineering hours. Build an exit-cost plan.

### Exercise 31 — Price Changes

Usage-based pricing rises 25% in year two, while the enterprise gets a 15% committed-spend discount. Design a scenario model with effective dates.

### Exercise 32 — Security

An edition lacks required auditing. The team proposes building it themselves. Assess licensing, effort, integrity, security, and support implications.

### Exercise 33 — PoC

Design a PoC with 10 million synthetic documents, hot tenants, point reads, conditional writes, index builds, backup restores, and billable-unit tracking.

### Exercise 34 — Scoring

Build a weighted matrix with business fit 25%, performance 20%, operations 15%, security 15%, TCO 15%, and portability 10%. Vary TCO weight and highlight outcome sensitivity risks.

### Exercise 35 — Selection Report

Write a decision memo for a Java booking service: scope, candidate editions, license risks, hard gates, measured benchmarks, 36-month TCO, support/DR needs, exit plan, owners, and production-readiness conditions.

---

**Conclusion:** **Comparing editions, licenses, services, and costs by usage scope** is a combined architectural, legal, and financial problem. Edition determines features and limits; license determines usage rights and obligations; service model determines how operational responsibilities are split; and total cost depends on **data scale, read/write units, query shapes, indexes, replication, backups, networking, support, staffing, and growth**. Never extrapolate rights or costs from a brand name or "free Community"; never infer SLOs from list pricing. Put **hard gates** on licensing, correctness, data residency, and recovery, then use a **versioned feature matrix, representative-load PoC, multi-scenario TCO, and exit plan** to make a verifiable choice. A sound NoSQL decision fits the **real workload and usage rights**, stays operable through incidents, and keeps lifecycle cost and risk within acceptable bounds.
