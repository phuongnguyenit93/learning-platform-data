# Tenant Scope, Geography, Deployment Regions, and Data Location

When designing a NoSQL system, asking “which key should store the data?” is not enough. The system must also know **which customer/organization (tenant) owns the data**, **where users and traffic originate**, **which infrastructure regions run the application and database**, and **where data may be stored, processed, replicated, and restored**.

These decisions tie directly to workload and data requirements: latency, traffic distribution, customer isolation, partitioning, replication, data transfer cost, fault tolerance, and data governance policies. A query design that is ultra-fast inside one region may fail requirements when users span continents or when a tenant mandates keeping data within a specific geographic boundary.

This lesson explains how to define these scopes and turn them into verifiable NoSQL design decisions.

## 1. Four Concepts to Distinguish

| Concept | Question to Answer | Example |
|---|---|---|
| **Tenant scope** | Who owns the data, and who is allowed to read, write, or share it? | Company A can only view Company A’s orders, even when other companies share a cluster |
| **Geographic scope** | Where are users, devices, data producers, and access requests distributed? | Most users are in Southeast Asia; telemetry devices span multiple countries |
| **Deployment region** | Which infrastructure regions actually run the app, auxiliary services, DB, and replicas? | API service and primary DB deploy in region R1 |
| **Data location / residency** | Where do primary copies, replicas, backups, logs, caches, and exports live; are there placement constraints? | Tenant B’s profiles may only be stored within an approved region list |

**A tenant does not equal a country.** A single tenant may employ staff across many countries. A single country may contain thousands of tenants. **Deployment region does not equal user residency**: users in Vietnam can access a service hosted in another region. And **placing the primary database in one region does not mean all data stays in that region** if replicas, backups, logs, search indexes, or analytics services reside elsewhere.

Treat these four aspects as **four dimensions of the same design problem**, not four interchangeable labels:

~~~mermaid
flowchart TB
    R["Product, security, contractual, and real-workload requirements"]
    R --> T["Tenant scope<br/>Ownership and isolation"]
    R --> G["Geographic scope<br/>Traffic origin and latency"]
    R --> D["Deployment region<br/>Availability and topology"]
    R --> L["Data location<br/>Residency, replicas, backups"]
    T --> N["NoSQL model: keys, partitions, indexes, replicas"]
    G --> N
    D --> N
    L --> N
    N --> O["Operations: performance, cost, recovery, reconciliation"]
~~~

### 1.1. Tenant as a Business and Access Boundary

In multi-tenant SaaS software, a **tenant** typically represents an organization or an independent data space. A tenant can contain many users, projects, stores, and sub-applications. This relationship must be clearly defined before selecting storage keys.

Example:

~~~text
Tenant: T-100 (Company A)
  ├── User: U-1, U-2
  ├── Store: S-1, S-2
  └── Orders: O-1, O-2, ...

Tenant: T-200 (Company B)
  ├── User: U-8
  └── Orders: O-9, ...
~~~

If a user can belong to both tenants, resolving the tenant for **each request** must remain explicit. Having only `userId` is not always enough to determine data scope.

### 1.2. Geography Includes Both Traffic Origin and Processing Constraints

Geographic scope has at least three facets:

- **Where users are:** Impacts round-trip time, response latency, and reachability from different networks.
- **Where data originates:** IoT devices, branch transactions, orders, GPS coordinates, uploaded files; impacts write ingestion locations.
- **Where data is allowed to travel:** Constrained by contracts, data classification, organizational policies, and applicable regulations.

These three facets can diverge. For example, an employee traveling abroad still accesses company data stored in their tenant’s home region. Do not automatically migrate or replicate corporate data toward an employee’s temporary travel location.

### 1.3. Regions, Zones, and Logical Locations

A **region** is a deployment area defined by an infrastructure provider or organization. An **availability zone / failure domain** is typically an isolated fault domain within a region, though exact models depend on the provider. One region can have multiple zones; two zones inside the same region do not constitute a multi-region system.

Beyond physical locations, there are **logical** locations:

- **Home region:** The region holding authoritative primary writes for a tenant or dataset.
- **Read region:** A region permitted to serve reads, possibly from replicas or caches.
- **Allowed regions:** Regions permitted by policy to store or process a specific data category.
- **Failover region:** A standby region authorized to take over if the primary region fails.

These concepts must be encoded as enforceable configurations and deployment controls, not left solely in architecture docs.

## 2. Gathering Tenant, Geography, and Workload Requirements

Before designing collections, tables, or partition keys, collect answers to the questions below.

### 2.1. Tenant Profile and Scale Skew

| Question | Why Ask It? |
|---|---|
| How many tenants exist today and are projected in 1–3 years? | Determines storage object counts, provisioning mechanics, and manageability |
| How many records and GB/TB does each tenant hold? | Forecasts total capacity and partition sizing |
| What share of traffic does the largest tenant generate? | Exposes **noisy neighbor**, hot-key, and hot-partition risks |
| How many concurrent active users does one tenant have? | Sizes connection caps, concurrency limits, and quotas |
| Do any tenants require dedicated isolation or custom regions? | Decides shared DB, per-tenant DB, or dedicated cluster |
| Do tenants need self-service export, erasure, restore, or region migration? | Affects data ownership, backup design, and migration tooling |

Averages alone are unusable. Suppose 10,000 tenants average 2 requests/second each, yet one large tenant sends 3,000 requests/second during peak hours. Designing around averages easily misses hot spots.

### 2.2. Access Distribution Map

For each user group or tenant, record:

- Geographic regions where users, devices, or branches originate writes.
- Read/write request ratio by region and time of day.
- Frequent queries: per tenant, per user, by time window, by location, or system-wide.
- Payload sizes, returned record counts, **p95/p99** latency targets, and peak-hour throughput.
- Which data must be read immediately after writing, and which tolerates lag.
- Dependencies on cross-region services: auth, message brokers, object storage, search, and analytics.

Sample survey table:

| Workload | Tenant Scope | Geographic Distribution | Desired Latency and Consistency |
|---|---|---|---|
| View order | One tenant, one order | Users across many countries | Fast reads, trustworthy order status |
| Create transaction | One tenant, possibly multiple records | Clustered near operating branches | Protect invariants, prevent duplicate writes |
| Revenue aggregation | One tenant or system-wide | Background jobs in permitted regions | Scheduled delay acceptable |
| Find nearby stores | Single tenant or public scope | Depends on querying user’s coordinates | Spatial query inside permitted data region |

### 2.3. Placement Constraints Must Be Per Data Type

Not all data belonging to one tenant shares identical rules. A contract may distinguish customer records, technical logs, aggregated metrics, backups, and operational metadata.

Build a **data inventory**:

| Data Type | Owner | Allowed Storage / Processing Regions | Retention | Primary Access Path |
|---|---|---|---|---|
| Customer profiles | Tenant | Per tenant policy | Per applicable policy | `tenantId` + `customerId` |
| Transactions | Tenant | Approved home region | Per business obligation | `tenantId` + `orderId` |
| Click events | Tenant/product (must clarify) | Per classification and policy | Short or tiered | `tenantId` + timestamp |
| Operational logs | Ops team; may contain tenant data | Depends on actual log contents | Per log policy | `service` + `timestamp` |
| Backups | Follows source dataset | Allowed regions and DR policy | Per backup schedule | `snapshot`/`time` |

These examples merely illustrate how to organize information; they do not replace legal, contractual, and compliance reviews specific to each system.

## 3. Tenant Scope Drives the Multi-Tenancy Model

NoSQL can serve multiple tenants at different levels of resource sharing. Each option affects access keys, isolation, operability, and cost.

### 3.1. Tenant Storage Strategies

| Model | Implementation | Benefits | Trade-offs |
|---|---|---|---|
| **Shared collection / table** | Multiple tenants in one collection, each record tagged with `tenantId` | Fewer objects to administer, high resource utilization | Every query must filter by tenant; resource contention; hard to migrate single tenants |
| **Per-tenant collection / table** | One DB/cluster holding many collections | Clearer data boundaries, partial per-tenant customization | Many indexes, schema migrations, and objects to manage |
| **Per-tenant database** | One logical database per tenant | Easier per-tenant policies, quotas, or backups where supported | Management, connection, and resource overhead grows with tenant count |
| **Per-tenant cluster / instance** | Dedicated physical or logical resources per tenant | Stronger isolation and regional/scale customization | High provisioning, monitoring, and operational cost |
| **Hybrid / tiered** | Small tenants shared; large or regulated tenants dedicated | Balances resource efficiency with isolation needs | Requires routing and tenant migration mechanisms across tiers |

These are **design patterns**, not default security guarantees. Each NoSQL product varies in authorization, partitioning, transactions, encryption, backups, and administration. A dedicated logical database does not guarantee dedicated compute; a dedicated cluster still requires proper access control configuration.

### 3.2. Tenant Keys in a Shared Model

Suppose an order document looks like:

~~~json
{
  "tenantId": "T-100",
  "orderId": "O-1042",
  "customerId": "C-27",
  "createdAt": "2026-11-14T08:00:00Z",
  "status": "CONFIRMED",
  "total": 530000
}
~~~

A common access path:

~~~text
primary key: (tenantId, orderId)
query:       Fetch order O-1042 belonging to tenant T-100

secondary access path:
  partition: (tenantId, customerId)
  sort:      createdAt DESC
query:       Fetch 20 newest orders of customer C-27 in tenant T-100
~~~

Exact key representation depends on the NoSQL system. What matters is that both **resource identity** and **queries** are tenant-scoped. Querying by `orderId` alone when order IDs are not globally unique or permission checks are absent can leak data across tenants.

An API should derive the tenant from **authenticated context and verified permissions**. Any `tenantId` sent by the client is merely a selection hint; never trust it unless the caller is verified authorized for that tenant.

~~~text
Example request handling logic (pseudocode):

principal = verifyAuthentication(request)
tenantId = resolveAuthorizedTenant(principal, request.tenantSelection)
assert principal.canRead(tenantId, orderId)

order = orders.get(key=(tenantId, orderId))
return order
~~~

Including `tenantId` in keys scopes access paths, yet **the partition key itself is not an authorization mechanism**. Enforce tenant boundaries across APIs, queries, background workers, exports, and admin tasks. In shared collections, secondary indexes and batch jobs must also respect tenant scope.

### 3.3. Beware Using `tenantId` as the Sole Partition Key

If every record for a tenant maps to one logical partition key:

~~~text
partition key = tenantId
sort key      = createdAt
~~~

small tenants run smoothly, yet one large tenant can create an oversized partition or overload a single shard with writes. **Skewed** workload distribution is the real hazard, not merely total tenant count.

Depending on query patterns, you can split keys:

~~~text
partition key = (tenantId, yearMonth)
sort key      = (createdAt, eventId)
~~~

or:

~~~text
partition key = (tenantId, shardNo)
sort key      = (createdAt, eventId)
~~~

Monthly or shard suffixes shrink per-key size and load, yet querying full history requires reading multiple groups and merging results. You must plan shard discovery, pagination, global sorting, and growing-tenant scaling. **Partitioning optimized for writes can complicate reads**, so evaluate both sides.

### 3.4. Noisy Neighbors and Per-Tenant Quotas

In a shared model, Tenant A importing millions of records can spike query latency for Tenant B. Mitigations include:

- Tracking request rate, storage, errors, and p95/p99 latency **per tenant**.
- Enforcing per-tenant/per-workload rate limits and concurrency limits.
- Using queues to smooth bulk imports or background jobs.
- Moving large, noisy, or strict-SLO tenants onto dedicated resources when needed.
- Defining quotas across storage, throughput, and hot-key metrics.

Application-tier quotas promote fairness but do not prevent all database-layer contention. Cross-check against the NoSQL engine’s actual throttling controls.

## 4. Geographic Scope: Move Load Near Data or Data Near Load?

### 4.1. Network Latency Is Part of Every Access Path

Suppose a user in region A calls an API in region B, which reads a database in region C. A single request pays multiple round-trip penalties:

~~~text
Client A
    |
    | RTT to API
    v
API region B
    |
    | RTT to database
    v
Database region C
~~~

End-to-end latency can be modeled as:

~~~text
T_response ≈ T_network_client_api
           + T_api_processing
           + T_network_api_db
           + T_db_execution
           + T_serialization_and_return
~~~

This is a simplified model for locating latency sources, not an exact prediction formula. Phases can overlap, caches can skip DB calls, and tail latency is also affected by retries, queues, congestion, and replica lag.

Placing APIs near users while sending every DB query across long distances rarely helps much. Conversely, moving data closer to users must weigh residency rules, replication cost, and consistency.

### 4.2. User Geography Differs from Geospatial Queries

Two scenarios are commonly confused:

1. **Users across multiple countries:** Raises questions about routing, local latency, replicas, and home regions.
2. **Data containing coordinates:** Raises questions about geospatial indexes, radius filters, bounding boxes, geohash/cells, and precision.

For example, a store-finder app might run:

~~~text
findStores(
  tenantId = "T-100",
  point = (latitude, longitude),
  radiusKm = 5
)
~~~

This access path requires a geospatial index or spatial partitioning. When using grid cells or geohashes to fetch candidates, you typically recompute exact distances and filter edges accurately. **A geospatial key does not dictate which infrastructure region may store the data.** Location data can live in a home region and serve geospatial queries there, or use permitted replicas to cut latency.

### 4.3. Geo-Routing Must Respect Tenant and Residency Rules

A naive “route to the region closest to client IP” strategy can be wrong. An employee of Tenant B traveling elsewhere still needs data in Tenant B’s region. An edge node near the user may terminate the connection, yet the backend must route to the **tenant’s or dataset’s home region**.

Logical flow:

~~~mermaid
flowchart LR
    U["User"] --> E["Gateway / edge"]
    E --> A["Auth and tenant context"]
    A --> R["Look up tenant → home region mapping"]
    R --> B["Authoritative region API"]
    B --> DB[("NoSQL data in allowed region")]
~~~

The region mapping must be highly available so it does not become a single point of failure. If the mapping holds sensitive info, apply matching storage and access controls to it as well. Caching the mapping speeds routing, provided tenant region migrations invalidate caches cleanly.

## 5. Deployment Regions: Choosing Topology by Latency and Fault Tolerance

How data is distributed across regions determines authoritative read/write placement, latency during network faults, and failover capability.

### 5.1. Single Region, Multiple Fault Domains

**Pattern:** APIs and database run in one region; the database spans multiple availability zones or intra-region replicas where supported.

**Fits when:** Traffic is localized, residency restricts data to one region, and availability targets do not require surviving a full-region outage.

**Pros:** Short write paths, minimal remote-sync complexity, simpler data governance.

**Limits:** Surviving a full-region outage requires another DR plan; multi-zone does not replace backups and does not guarantee survival of a region-wide failure.

### 5.2. Single Home Region with Read Replicas in Other Regions

**Pattern:** Writes go to the home region and replicate to permitted read regions.

**Fits when:** Users span distant geographies, read ratio is high, and certain screens tolerate replicas lagging behind primary.

**Pros:** Reads happen closer to users and offload the home region.

**Trade-offs:** Replica reads can lag; cross-region sync consumes bandwidth; both replicas and caches must sit in permitted regions. If **read-your-writes** is required right after edits, the app may have to read from the home region or use DBMS-supported consistency/session tokens.

### 5.3. Multi-Region Active–Passive

**Pattern:** The primary region handles writes; a standby region prepares to take over during an outage.

**Fits when:** Business continuity during a region outage is required while keeping a single clear primary write location.

Define **RPO** (acceptable data loss on recovery) and **RTO** (target recovery time). Asynchronous replication can leave data gaps on failover, so never claim RPO = 0 without a mechanism guaranteeing it. Failover plans must also address DNS/routing, tokens, background jobs, queues, unreplicated data, writer promotion, and **split-brain** risks where both sides accept writes.

### 5.4. Multi-Region Active–Active

**Pattern:** Multiple regions accept writes simultaneously and synchronize data among themselves.

**Fits when:** The app genuinely needs local writes near multiple user populations or extreme availability, and accepts the added complexity.

**Major trade-off:** Two regions can modify the same entity concurrently during a network split. Define semantics for concurrent writes:

- Assign each tenant or entity a fixed **home writer**, forwarding writes from other regions there.
- Allow multiple writers with conflict detection and resolution mechanisms.
- Restrict which data may merge safely per business semantics; counters or sets can use specialized designs, whereas order states or inventory cannot safely apply “last-write-wins” without checking invariants.

Multi-region/active–active capabilities, conflict ordering, consistency levels, and transaction models are **product-specific features**. Never infer from a marketing label like “global database” that every write worldwide is serializable.

### 5.5. Topology Comparison Table

| Topology | Strengths | Clarify Before Choosing |
|---|---|---|
| Single-region, multi-zone | Simple, low inter-component latency | Full-region DR; backup and restore |
| Home region + remote reads | Reads near users; single write source | Replica lag; read-your-writes; permitted replica regions |
| Active–passive multi-region | Clear DR path for region failures | RPO/RTO, role promotion, split-brain, failover drills |
| Active–active multi-region | Accepts writes in multiple regions | Conflicts, cross-region transactions, cost, consistency needs |
| Per-tenant home region | Controls locality, residency, and per-tenant load isolation | Tenant routing, provisioning, migrations, global reporting |

No topology fits every enterprise. Base the choice on **regional workload**, **latency targets**, **RPO/RTO**, **conflict tolerance**, **allowed regions**, and operational budget.

## 6. Data Location: Inspect the Entire Lifecycle, Not Just the Primary DB

### 6.1. Data Residency, Data Sovereignty, and Deployment Differ

- **Data residency:** Requirements or choices governing where data is stored and sometimes processed, as defined by specific policies.
- **Data sovereignty:** Which legal jurisdiction governs the data and related operations; cannot be solved merely by picking a cloud region.
- **Deployment location:** Where compute services run on infrastructure.
- **Access location:** Where end users or operations staff access the data.

Storing the primary database in region R1 does not automatically satisfy data obligations if exports land in R2, logs carrying payloads ship to R3, or third-party vendors process data outside approved locations. Interpret specific obligations from contracts, policies, and applicable regulations—never invent one universal rule for all countries.

### 6.2. Inventory Every Copy and Data Flow

| Component | Contents That May Exist | Questions to Audit |
|---|---|---|
| **Primary database** | Primary records, indexes | Actual region; placement of partitions/replicas |
| **Replicas** | Full or partial copies | Is cross-region replication enabled? What is the lag? |
| **Backups / snapshots / archives** | Historical copies, possibly containing primary-deleted data | Where stored? Retention? Which regions allow restore? |
| **Search indexes** | Content and potentially sensitive fields | Which region hosts search? Does it auto-replicate? |
| **Caches** | Query results, sessions, tokens, profiles | Edge or multi-region caches? TTL and invalidation? |
| **Queues / event streams** | Event payloads, change logs | Where are brokers? Do DLQs and logs hold raw data? |
| **Application / audit logs** | IDs, headers, queries, errors, sometimes payloads | Where do log pipelines ship? Who can read them? |
| **Analytics / warehouses** | Exported data, aggregates, history | Do exports move tenant records into another region? |
| **Object storage** | Attachments, images, export files | Bucket region, replication, lifecycle rules |
| **Monitoring / support tools** | Traces, metrics with tenant tags and metadata | Do they capture sensitive fields or out-of-scope copies? |

Distinguish **technical identifiers** from protected data: even IDs can be considered sensitive in certain contexts. Never assume “it’s just metadata” and ship it anywhere unrestricted.

### 6.3. Encryption Does Not Replace Location Requirements

Encryption in transit and at rest, regional key separation, access control, and auditing are essential protection layers. However, if a policy forbids storing data outside a defined boundary, **encrypted ciphertext stored outside that boundary** may still fail the policy. Verify how applicable definitions treat encrypted data, copies, keys, and operational workflows.

### 6.4. Deletion, Retention, and Recovery

Deleting a document from primary does not instantly erase it from replicas, caches, search indexes, backups, or export files. Design:

1. **Authoritative sources** and a traceable map of all copies and derived outputs.
2. **Deletion / tombstone workflows** or TTLs so replicas never resurrect deleted data.
3. **Deletion propagation** to projections, caches, and search indexes within target lag.
4. **Retention rules for backups and immutable archives** aligned with real obligations.
5. **Restore procedures** capable of re-applying valid deletions issued after a snapshot’s timestamp.
6. **Auditing** proving each step executed within controlled boundaries.

Differing retention periods across transactions, logs, snapshots, and events determine how many storage tiers are needed, in which regions, and at what long-term cost.

## 7. Connecting Tenant Policies to Routing and Storage Strategies

Multi-region architectures typically need a compact **tenant registry** recording each tenant’s home region, databases, and active policies.

**Illustrative** configuration example (not a specific product’s schema):

~~~yaml
tenantId: T-100
homeRegion: R1
allowedDataRegions: [R1, R2]
readReplicaRegions: [R2]
writeMode: single-writer
isolationTier: shared
dataPlacementVersion: 7
datasets:
  orders:
    primaryRegion: R1
    backupRegions: [R1]
  customerProfiles:
    primaryRegion: R1
    backupRegions: [R1]
~~~

In this example, even though **R2** is in `allowedDataRegions`, not every dataset is permitted to replicate there under current settings. `allowedDataRegions` acts as an upper ceiling; individual datasets may enforce tighter rules.

A logical topology:

~~~mermaid
flowchart TD
    C["Client"]
    C --> GW["API gateway"]
    GW --> AUTH["Auth + tenant permission check"]
    AUTH --> MAP["Tenant registry / routing metadata"]
    MAP --> RA["Region R1 API"]
    MAP --> RB["Region R2 API"]
    RA --> D1[("NoSQL in R1")]
    RB --> D2[("NoSQL in R2")]
    D1 -. "Replication if policy allows" .-> D2
~~~

This illustrates the principle. Production systems may separate control planes from data planes, cache mappings, route via regional gateways, manage failover, and assign different home regions per dataset. **Replication arrows are never enabled by default.**

### 7.1. How Should a Single Request Be Routed?

~~~text
1. Authenticate user/service and selected tenant.
2. Check permission to perform action on tenant and resource.
3. Identify dataset that action will read or write.
4. Look up home region / allowed regions for the dataset.
5. Select serving endpoint:
   - Critical writes: route to authoritative writer.
   - Reads: pick an allowed replica if consistency fits.
6. Enforce tenant-scoped keys/queries and quotas.
7. Emit classified logs/metrics, avoiding creating data in forbidden regions.
~~~

Explicitly define behavior when the registry is unreachable: can valid cached mappings serve reads, or must writes pause? Using a stale mapping after a tenant migration can route writes to the wrong region. Base this decision on risk tolerance and version/cutover mechanisms.

### 7.2. Cross-Tenant Analytics Is a Separate Access Path

Business queries typically stay within one tenant, whereas operations teams may need statistics across all tenants. Never turn cross-tenant reporting into an excuse to let ordinary APIs read every tenant’s data.

Implementation options include:

- Aggregate metrics per tenant inside each permitted region, then ship **approved aggregated metrics** to central reporting.
- Run analytics inside each dataset’s storage region, then merge classified outputs.
- Build a dedicated batch/stream pipeline with explicit permissions, auditing, retention, and defined outputs.

Deciding **whether aggregated data reduces risk enough to cross regions** must rely on actual policy, re-identification risk, and data granularity—never assume every aggregate moves freely across regions.

## 8. Mapping Requirements to Partition Keys and Data Placement

Two questions must be answered separately:

1. **Placement:** Which region, database, or cluster holds the record?
2. **Access path:** Inside that datastore, which keys and indexes serve queries?

Example transaction system with tenants in multiple regions:

~~~text
Tenant registry:
    T-100 → R1
    T-200 → R2

R1 / Orders:
    partition key = (tenantId, month)
    sort key      = (createdAt, orderId)

R2 / Orders:
    partition key = (tenantId, month)
    sort key      = (createdAt, orderId)
~~~

Merely storing a **region** field inside a document does not guarantee the data stays in that region. If R1 and R2 share a globally replicated cluster, data can still be stored in both places. Placement policy must govern **infrastructure, storage resources, and replication**; a document field is only metadata.

### 8.1. Shared Data vs. Tenant-Specific Data

Not every dataset shares the same scope. For example:

| Dataset | Appropriate Scope | Typical Access Path |
|---|---|---|
| Profiles and orders | Tenant-specific | `tenantId` + `recordId` / timestamp |
| Public product catalog | Can be shared if business permits | `productId`, `category` |
| Tenant configuration | Tenant-specific and low churn | `tenantId` |
| Tenant registry | Control plane; minimal mapping | `tenantId` |
| Currency rates or country codes | Shared reference data | `code`, `version` |

Do not stuff `tenantId` into every key mechanically. For shared public data, a tenant key causes unnecessary duplication. Conversely, tenant-owned data must maintain strict isolation even when sharing a collection.

### 8.2. Separating Read and Write Paths Across Regions

Suppose a tenant has staff in R1 and R2, with authoritative records in R1:

~~~text
Write from R2 --> writer R1 --> commit in R1
Read in R1  --> data R1
Read in R2  --> replica R2 (if allowed and UI tolerates lag)
~~~

If updates must be visible immediately afterward, reading from the R2 replica may fall short. Route post-write reads to the writer, wait on a system-supported replication/causal token, or display a syncing status. No single consistency mechanism works identically across all NoSQL engines.

## 9. Illustrative Case Study: Multi-Region Retail SaaS

Suppose a platform serves three tenant tiers. Regions **R1, R2, and R3** are illustrative labels only; all location rules below are **hypothetical problem assumptions**, not legal interpretations for any country.

| Tenant Group | User Distribution | Data Requirements | Workload Pressure |
|---|---|---|---|
| **Group A** – small shops | Mostly near R1 | Data stays in R1 per assumed contract | Many small tenants, low load each |
| **Group B** – large chains | Users in R1, R2 | Primary in R1; read replica permitted in R2 | One tenant generates massive write bursts |
| **Group C** – strict residency | Users in multiple regions | Only R3 may store and process customer data | Moderate load, strict isolation and residency |

### 9.1. Proposed Tiering

**Group A:** Shared database/collection in R1, keys prefixed by `tenantId`. Use per-tenant quotas and metrics to contain noisy neighbors. No need to spin up a cluster per shop.

**Group B:** Consider a dedicated database/cluster or isolated resource pool if workload distribution and SLOs show shared infrastructure falls short. Keep writes in R1. If policy allows and latency benefits, add a read replica in R2—enabled strictly for approved data types.

**Group C:** Route all data-access operations to R3; audit backups, search, queues, audit logs, and support tooling. Provision dedicated resources in R3 if isolation or policy-configuration needs demand it.

### 9.2. Why Not Route Everything by IP Location?

A Group C employee near R1 might hit an edge gateway in R1 to reduce initial handshake latency. Yet if an API processes or caches Group C tenant data in R1 against policy, the system violates the assumed placement model. The request may need to forward to R3 services for execution, with responses traversing only permitted components.

Likewise, Group B having a read replica in R2 does not mean writes commit in R2. Order creation and stock deduction must follow the chosen write path with its required consistency guarantees.

### 9.3. Breaking Down Load by Region, Tenant, and Query Type

Suppose the platform peaks at 4,000 requests/second cluster-wide, distributed as:

~~~text
R1:  2,600 req/s (mostly Group A tenants)
R2:    900 req/s (Group B users)
R3:    500 req/s (Group C tenant)

Within R1:
  1 Group B tenant contributes 1,500 req/s to the same key group.
~~~

Looking solely at “2,600 req/s in R1” hides a hot key driving 1,500 req/s. Break metrics down further:

~~~text
region × tenant × operation × partition-key distribution
~~~

Useful metric layers include **region/request**, **tenant/request**, **tenant/write-conflict**, **partition/throttle**, **replica lag**, **cross-region transfer**, and **quota/tenant**. When tenant counts are huge, high-cardinality per-tenant metrics can explode observability costs; combine aggregations, top-N tracking, sampling, logs/traces, or VIP-tenant monitoring.

### 9.4. Scenarios Worth Rehearsing

1. **Region R1 slows down:** Are any tenants pinned exclusively to R1 and barred from auto-failover? Surface degraded state rather than failing over in violation of policy.
2. **Tenant B hits a hot partition:** Do quotas, retries, shard splitting, and history reads still meet targets?
3. **Replica R2 lags by 30 seconds:** Which features may read stale data, and which must route to the R1 writer?
4. **Group C data leaks into shared logs:** Do log pipelines, support tools, and retention workflows detect and remediate it?
5. **Group A tenant grows large:** Is there a workflow to promote from shared to dedicated while preserving data, permissions, and downtime targets?

## 10. Tenant Migration and Changing Home Regions

Migrating across regions or between shared and dedicated tiers occurs frequently as tenants scale, contracts change, or businesses expand into new markets.

Never treat migration as merely copying a collection. At minimum, address:

- **Scope discovery:** Which datasets, indexes, files, events, caches, logs, and backups belong to the tenant.
- **Target eligibility:** The destination region must be permitted for each data type; must old-region data be purged post-migration?
- **Controlled backfill:** Copy a snapshot then sync ongoing deltas, or schedule an agreed write-freeze maintenance window.
- **Preserve idempotency and versions:** Prevent duplicate records or lost updates during synchronization.
- **Routing cutover:** Update tenant mappings atomically with versioning, drain in-flight requests, and switch the authoritative writer cleanly.
- **Full verification:** Compare record counts, checksums/business reconciliation, index status, and projections.
- **Rollback and cleanup:** Know when reverting to source is safe and when old data must be purged under policy.

General flow:

~~~mermaid
flowchart LR
    P["Prepare target region + policy"] --> S["Snapshot / backfill"]
    S --> C["Sync delta changes"]
    C --> V["Reconcile data"]
    V --> W["Safely block / switch writer"]
    W --> R["Update tenant routing"]
    R --> M["Monitor, confirm cutover"]
    M --> K["Decommission source data per policy"]
~~~

Exact steps vary by database engine. Without CDC or suitable transactions, schedule a brief write pause or sync via reliable business logs; **naive dual-writes alone never guarantee both sides stay consistent**.

## 11. Operations: Measurable Targets and Enforcement Controls

### 11.1. SLOs by Tenant Tier, Access Path, and Region

A global service-wide SLO can mask terrible experiences for a subset of tenants. Clarify:

| Metric Group | Example Questions |
|---|---|
| **Latency** | What are tenant read/write p95/p99 in home region vs. remote regions? |
| **Throughput** | Do peak requests or peak writes per tenant/partition breach caps? |
| **Consistency** | How do replica lag, projection lag, and stale reads affect product behavior? |
| **Availability** | During a zone/region outage, which tenants stay operational and at what level? |
| **DR** | What are measured RPO/RTO during per-dataset and per-tenant recovery drills? |
| **Residency** | Were any replicas, exports, queues, or backups created outside allowed regions? |
| **Costs** | What are storage, I/O, indexes, replicas, and cross-region transfer per tenant? |
| **Security** | Are wrong-tenant/unauthorized queries blocked? How does the system detect cross-tenant access? |

**“All nodes healthy”** does not mean the application meets SLOs for a tenant hitting a hot partition or traversing cross-region links.

### 11.2. Multi-Region Costs

Costs extend far beyond primary data storage:

~~~text
Placement-related costs
    ≈ primary data storage
    + indexes
    + replicas and backups
    + regional I/O and throughput
    + cross-region data transfer
    + compute / background services
    + log, search, analytics storage
    + operational effort and DR drills
~~~

This is a cost structure breakdown, not a vendor price sheet. A choice shaving 50 ms off read latency may inflate replication or write amplification costs. Weigh product gains against total operational expense.

### 11.3. Policies That Should Become Technical Controls

- **Region allowlists** for provisioning databases, storage, brokers, and backups.
- **Tenant-scoped access controls** at APIs, services, and data operations.
- **Provisioning templates** ensuring new tenants land in the right region and isolation tier.
- **Auditing** for changes to tenant routing, replication, exports, and read permissions.
- **Quotas / rate limits** so large tenants cannot starve smaller tenants.
- **Reconciliation and restore drills** catching missing copies or misplaced regional data.
- **Explicit data lifecycles** for retention, erasure, archiving, and migration.

Automate controls at provisioning and routing boundaries wherever possible. A policy doc saying “never store outside R3” while default replication still mirrors to R1 is a design failure.

## 12. Common Misconceptions

### “Having `tenantId` means data is isolated”

`tenantId` in a document is just a label. If a query omits the tenant filter, DB permissions are overly broad, or an export API skips auth checks, data still leaks. Protect from authentication through query paths and background workers.

### “One tenant equals one region”

A tenant can have users in many countries and data categories with different policies. Home region can be a **per-dataset or per-aggregate** decision rather than a single blanket rule.

### “Deploying the app near users is enough to cut latency”

If the API sits near users yet every operation issues multiple round-trips to a distant DB, response times remain high. Analyze the entire request path, DB call count, and eligible local replica reads.

### “Backups in another region are always safer”

Cross-region backups improve DR resilience yet may violate residency policies. Backups must also be restore-tested; existing snapshot files alone do not prove an app recovers within RTO.

### “Enabling global replication gives global strong consistency”

Replication alone says nothing about consistency levels, write ordering, conflicts, failover, or cross-region transactions. Verify exact semantics and design around what the engine truly guarantees.

### “Encrypted data can be stored anywhere”

Encryption protects confidentiality and access control, but does not automatically satisfy clauses governing storage location, processing, access, or backups. Data inventories must cover encrypted data too.

### “Hosting in a region inside that country guarantees full compliance”

Infrastructure location is only one factor. Processing scope, operators, subprocessors, backups, exports, remote access, legal jurisdiction, and contract terms also matter. Compliance must be verified against specific requirements, not inferred from a region’s name.

## 13. Design Decision Methodology

A practical workflow for a new NoSQL project:

1. **Define tenant scope:** Tenants, user memberships, shared vs. private data, isolation requirements.
2. **Profile workload:** Critical queries, read/write mix, large tenants, hot keys, growth rates, and request origin geography.
3. **Build data inventory & placement policies:** Where each dataset and copy may reside, who accesses it, and how long it is kept.
4. **Select home regions & topology:** Single-region, read replicas, active–passive, or active–active balancing latency, SLOs, RPO/RTO, and residency.
5. **Select multi-tenancy model:** Shared, dedicated, or hybrid based on scale and isolation; define tenant tier upgrades.
6. **Design keys & access paths:** Tenant-scoped keys, partitions/shards, indexes, and cross-tenant queries; avoid hot spots.
7. **Design consistency & failover:** Authoritative writers, stale-tolerant read paths, concurrent write handling, and partition/outage behavior.
8. **Cover secondary data paths:** Caches, queues, logs, search, analytics, backups, and exports must obey matching placement rules.
9. **Validate with simulated load & faults:** Per-tenant/region peaks, partition skew, replica lag, region outages, cutovers, and restores.
10. **Document decisions & bounds:** Measurable targets, policy assumptions, decision owners, and change procedures.

Use a concise decision matrix per dataset:

| Attribute | Value to Lock Down |
|---|---|
| Dataset and owner | What is the data, tenant-owned or shared? |
| Allowed regions | Where stored/processed, including replicas and backups |
| Home region / writer | Authoritative write location |
| Access pattern | Query keys, latency targets, record counts |
| Partition strategy | `tenantId`, time, shard, or composite |
| Consistency | Required read/write guarantees; where lag is allowed |
| Isolation tier | Shared or dedicated |
| DR plan | RPO/RTO, valid failover regions, restore path |
| Lifecycle | Retention, deletion, export, migration |
| Observability | Per-tenant/region metrics and audits |

## 14. Thought Exercises

**Exercise 1 – Large tenant in a shared cluster.** A platform hosts 2,000 tenants. One tenant drives 60% of throughput and writes heavily to the same `tenantId` key. Analyze why simply adding nodes may not cure the hot partition; propose an updated partition key and explain which queries grow more complex.

**Exercise 2 – Traveling user.** Tenant A requires all customer data to remain in R1. An employee of A logs in near R2. Sketch a request path meeting the policy, and list places where caches, logs, or proxies might accidentally copy data outside R1.

**Exercise 3 – Reading from the nearest region.** Tenant B writes orders in R1 with a replica in R2. A user in R2 updates an order status, reloads, and still sees the old status. Distinguish replica lag from data loss, and propose two ways to meet immediate read-after-write expectations.

**Exercise 4 – Full-region disaster.** Primary sits in R1 and backups sit in R2. Certain tenants allow data only in R1. Identify the conflict in the current DR plan and outline trade-offs to agree upon regarding service scope, backup placement, and recovery targets.

**Exercise 5 – Tenant migration.** A tenant grows from 5 GB to 10 TB and must move from a shared collection in R1 to a dedicated cluster in R3. Design the sequence covering snapshots, delta sync, reconciliation, routing cutover, rollback checks, and purging old data.

For each exercise, a solid answer clarifies **tenant scope**, **access paths**, **true data locations**, **consistency guarantees**, and **operational costs/limits**.

---

**Conclusion:** In NoSQL, tenants define ownership and isolation boundaries; geography tells you where traffic originates; regions determine serving and fault-tolerant topology; and data residency governs where primary data and every copy may exist. Embed all four decisions into your data model, access keys, routing layer, replication setup, and operations from day one—then validate them under realistic workloads and failure drills.
