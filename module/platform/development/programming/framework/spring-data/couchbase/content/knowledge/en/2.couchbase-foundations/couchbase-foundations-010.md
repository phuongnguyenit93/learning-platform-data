# Boundary Between Application-Level Knowledge and Advanced Cluster Administration

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **Couchbase knowledge a Spring Data developer must master** so the application works reliably.
2. Distinguish **data access design** from **production cluster configuration and operations**.
3. Understand enough about Data/Query/Index Services, vBuckets, replicas, failover, and rebalance to assess request impact.
4. Clarify decisions that **must be coordinated**: indexes, permissions, quotas, durability, capacity, backups, and RPO/RTO.
5. Classify incidents along **KV**, **SQL++**, **network/TLS**, **data contention**, or **infrastructure** paths before routing to the right owner.
6. Propose index/schema migrations, collect measurements, and supply useful technical evidence to DBAs/SREs.
7. Choose synchronous, template, or reactive APIs based on workload without mistaking programming style for cluster capacity scaling.

## 2. The Boundary Is Not "Developers Don't Need to Understand Infrastructure"

An application using Couchbase cannot completely ignore how data is stored and queried. However, **understanding a mechanism** differs from **owning the configuration of that mechanism**.

For example:

- Developers need to know `findById(id)` typically uses KV to the Data Service, whereas `findByStatus(...)` typically uses SQL++ and a Global Secondary Index (GSI).
- Developers need to know failovers can cause timeouts and **ambiguous mutation outcomes**.
- Yet developers are not necessarily responsible for adjusting node counts, memory quotas, replica placement, or triggering hard failovers in production.

A useful guiding principle:

> **The application team owns API correctness and SLOs; the DBA/SRE/platform team owns database health, capacity, and lifecycle.** Changes across the boundary must be coordinated.

In a small team, one person may wear both developer and administrator hats. Even then, keep **permissions, approval workflows, backups, testing, and rollback plans** separated rather than skipping controls because "it's the same person."

## 3. Three Tiers of Responsibility

~~~mermaid
flowchart TD
    A["Application layer<br/>Spring Data + business logic"]
    B["Shared contract<br/>SLO, schema, index, RBAC, durability"]
    C["Cluster operations<br/>Topology, resources, failover, backup"]
    A --> B --> C
~~~

| Tier | Typical Decisions | Primary Owner |
|---|---|---|
| **Application** | Document IDs, JSON schema, repositories, queries, CAS, TTL, idempotency | Development team |
| **Shared interface** | Index migrations, RBAC, consistency, durability, capacity planning, DR objectives | Jointly agreed |
| **Deep cluster ops** | Node/service placement, vBuckets, failover/recovery, upgrades, backup/restore, resource tuning | DBA/SRE/platform or managed service |

This boundary does not let developers offload every performance issue onto DBAs. A query scanning far too many documents or an API creating duplicates due to missing idempotency must still be fixed in **the application**, even on a well-managed cluster.

## 4. Competency Map

| Topic | Developer Must Master | Must Understand to Diagnose | DBA/SRE Usually Owns |
|---|---|---|---|
| **Document ID / JSON** | Naming, schema, mapping, validation | Hot keys, document sizes | Quotas and storage |
| **Bucket / scope / collection** | Selecting the right keyspace | Permissions and resource boundaries | Provisioning/organizing resources |
| **KV / SQL++** | Choosing the right API, parameterized queries | Data/Query/Index Services | Service placement and sizing |
| **GSI** | Query-driven index design, reading `EXPLAIN` | Index lag, `IndexScan`/`Fetch`/`Sort` | Index placement, replicas, builds |
| **CAS** | Optimistic locking and conflict handling | Contention, hot keys | Resource investigation under overload |
| **TTL** | Absolute/sliding expiry | `maxTTL` and behavior on updates | Storage/retention policies |
| **Consistency** | KV vs. SQL++, `request_plus`, `MutationState` | Index backlog | Index Service tuning |
| **Durability** | Selecting levels and handling ambiguous timeouts | Replicas, failover | HA topology and recovery |
| **Transactions** | Boundaries, idempotency, external side effects | Isolation/retries/overhead | Version support, cluster resources |
| **Reactive** | Backpressure, concurrency, retry safety | Retry storms | Database capacity |
| **Security** | SDK TLS, secrets, least privilege | Networking/DNS/RBAC | PKI, firewalls, rotation |
| **Backup / DR** | Defining RPO/RTO and testing app post-restore | Data loss scenarios | Backup/restore, XDCR, DR runbooks |

This reflects **responsibility levels**, not a restriction against learning deeper topics. When developers join on-call rotations or operate clusters, their learning scope and operational permissions grow accordingly.

## 5. Essential Knowledge: Keyspace, Document Mapping, and IDs

Logical model:

~~~text
Bucket: commerce
├── Scope: sales
│   ├── Collection: orders
│   └── Collection: payments
└── Scope: catalog
    └── Collection: products
~~~

In Spring Data Couchbase:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private Long total;

    // Constructors and getters/setters omitted.
}
~~~

Developers must understand:

- `@Id` identifies the document within its collection; the same ID in another collection is a separate document.
- `@Scope` and `@Collection` specify the keyspace in supported Spring Data versions.
- `@Version` typically binds to CAS, distinct from `schemaVersion` in JSON.
- Business rules such as `status = "PAID"` or `total >= 0` belong to the application.
- IDs must be deterministic across retries when idempotency is required. Prefixes like `tenant::42::order::1001` do not pin a tenant's documents onto one Data node.

### Where Does Admin Take Over?

DBAs/SREs create buckets/collections, set quotas, configure retention/`maxTTL`, and manage RBAC. They cannot decide for the application whether cancelling an order after payment is permitted, or which fields belong inside an aggregate.

## 6. Essential Knowledge: KV and SQL++ Are Two Distinct Access Paths

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId,
            String status);
}
~~~

~~~java
// By ID: typically the KV path on the Data Service.
OrderDocument order = orderRepository
        .findById("tenant::42::order::1001")
        .orElseThrow();

// By attribute: typically SQL++ via Query/Index Service.
List<OrderDocument> paidOrders =
        orderRepository.findByTenantIdAndStatus("42", "PAID");
~~~

Developers must know how API choices dictate which components bear load:

| Access Pattern | Processing Path | Key Concerns |
|---|---|---|
| `findById`, `deleteById`, ID mutations | KV / Data Service | ID, KV latency, CAS, TTL, retries |
| Derived query by fields | SQL++ / Query Service and usually GSI | Query plan, Index Service, scan consistency |
| `CouchbaseTemplate` by ID | Typically KV | Mapping and mutation semantics |
| Template/SDK running SQL++ | Query/Index Services | SQL++, indexes, query timeouts |
| Reactive repository | Depends on KV vs. SQL++ operation | Concurrency, backpressure, retries |

**Adding Data nodes does not fix a SQL++ query missing an index.** Switching to reactive APIs does not optimize a query with missing predicates or overly broad scans either.

## 7. Essential GSI Mastery Without Operating the Index Service

Developers should be able to write SQL++ queries:

~~~sql
SELECT META(o).id AS id, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

And propose a matching index:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId, status, createdAt DESC
);
~~~

Then verify it:

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

At the application level, learn to recognize `IndexScan`, `Fetch`, `Filter`, and `Sort`/`Order`. You do not necessarily need to design Index node partitioning/replicas or tune Index Service memory/storage quotas yourself.

### Operational Boundary in Production

| Task | App Team | DBA/SRE |
|---|---|---|
| Describe queries and propose indexes | Leads | Reviews |
| Inspect SQL++ generated by Spring Data | Leads | Assists if needed |
| Benchmark and analyze `EXPLAIN` | Leads | Assists with deep tuning |
| Create dev/test indexes | Per environment permissions | Manages resources |
| Create/drop/build production indexes | Provides migration and rollback | Leads/approves per change process |
| Index Service placement, replicas/partitioning | Supplies SLOs and load specs | Leads |

Never grant index create/drop privileges to an API's runtime database user merely for convenience.

## 8. CAS: Business Correctness, Not Just Server Mechanics

Two requests read the same order concurrently:

~~~text
T0: status=NEW, CAS V1
T1: Request A reads V1
T2: Request B reads V1
T3: A writes PAID → CAS V2
T4: B writes CANCELLED based on V1
~~~

If B overwrites unconditionally, A's change is lost. **CAS** detects that the version changed.

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.java.kv.GetResult;

GetResult current = orders.get("tenant::42::order::1001");

orders.replace(
    "tenant::42::order::1001",
    current.contentAsObject().put("status", "PAID"),
    replaceOptions().cas(current.cas())
);
~~~

The application must:

1. Validate allowed state transitions.
2. Catch CAS mismatch / optimistic locking conflicts.
3. Re-read and re-evaluate business rules before retrying.
4. Cap retries; never strip CAS checks just to "force the write."
5. Write concurrency tests simulating two simultaneous requests.

DBAs/SREs do not need to intervene on routine CAS conflicts. They get involved if a hot key triggers extreme contention, server latency spikes, or retry storms beyond cluster capacity.

## 9. TTL/Expiry: Business Lifecycle and Cluster Policy

Developers decide how long sessions stay valid, when shopping carts expire, and how long payment records must be retained. TTL/expiry is Couchbase metadata, distinct from an application-managed `expiresAt` JSON field.

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

sessions.upsert(
    "session::abc123",
    sessionBody,
    upsertOptions().expiry(Duration.ofMinutes(30))
);
~~~

Developers must understand:

- **Absolute expiry:** never exceeds a fixed cutoff.
- **Sliding expiry:** extended upon valid user activity.
- `touch`, `getAndTouch`, or `preserveExpiry` per SDK/version and policy.
- Updates can alter or reset expiry; test explicitly.
- Expired documents no longer exist for KV reads; physical compaction/index updates may occur asynchronously afterward.
- TTL is not a timer guaranteeing notifications fire at an exact second.

DBAs/SREs configure bucket/collection `maxTTL` limits per version, manage storage capacity, and enforce retention policies. **Both teams must align** so infrastructure `maxTTL` never accidentally purges orders before business retention ends.

## 10. Scan Consistency: Application Choice, Cluster Cost

GSIs are updated **asynchronously** by the Index Service from Data Service mutations. Therefore, a completed KV write does not prove a field-based SQL++ query immediately sees the change.

| Case | Appropriate API / Mechanism | Notes |
|---|---|---|
| ID known; need to read the just-saved doc | KV `get(id)` | No GSI scan required |
| Listing tolerating brief update lag | SQL++ `not_bounded` | May miss recent mutations |
| Listing must catch up as of query start | `request_plus` | May wait on index backlog |
| Query must observe known mutations | `MutationState` and `consistentWith` | Requires SDK tokens/results |
| Replica read | Explicit replica-read API | May return stale data |

SDK example:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var rows = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId='42' AND o.status='PAID'",
    queryOptions().scanConsistency(QueryScanConsistency.REQUEST_PLUS)
).rowsAsObject();
~~~

Developers pick consistency per endpoint SLA; DBAs/SREs address Index Service backlogs if `request_plus` waits too long.

CAS does not force faster GSI updates. Adding nodes does not replace proper indexing.

## 11. Durability, Replicas, and Failover: Understand Impact, Split Roles Clearly

Developers must distinguish:

- **Atomicity:** single-document mutations are atomic units; transactions cover multiple documents when needed.
- **Durability:** guarantee that an acknowledged mutation survives defined failure modes.
- **Availability:** ability to keep serving when a node/service fails.
- **Query freshness:** which mutations GSIs have ingested.

Synchronous durability levels supported per version/bucket type may include:

| Level | General Meaning |
|---|---|
| No extra synchronous durability requested | Acknowledged under default mutation semantics |
| `MAJORITY` | Must be replicated to a majority of involved data copies |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Replicated to majority and persisted on active node |
| `PERSIST_TO_MAJORITY` | Persisted to a majority per supported mechanism |

No level replaces backups/restores or prevents logic errors like accidental deletes. Replicas also do not guarantee a mutation without durability has reached replicas before returning to the caller.

### What Do Developers Own?

- Defining business RPO/RTO and collaborating with ops to choose durability levels.
- Handling **ambiguous timeouts** rather than always assuming the write failed.
- Using deterministic IDs/idempotency keys when clients retry.
- Measuring mutation latency and durability failure rates.
- Writing controlled concurrency, retry, and failover tests.

### What Do DBAs/SREs Own?

- Node counts, data replicas, index replicas, failure domains, and N-1 capacity.
- Failover, recovery, rebalance, and maintenance/upgrades.
- Verifying topology and networking so the SDK receives accurate cluster maps.
- Backup/restore, DR, and replica/cluster health monitoring.

## 12. Multi-Document Transactions: Boundaries Driven by Invariants

When a workflow must atomically create an order and reserve inventory inside Couchbase, separate KV mutations are not atomic together. Developers may need **Couchbase Transactions**.

~~~java
cluster.transactions().run(ctx -> {
    var stock = ctx.get(inventory, "inventory::sku-A1");
    var current = stock.contentAsObject();
    long available = current.getLong("availableStock");

    if (available < 1) {
        throw new IllegalStateException("Out of stock");
    }

    ctx.replace(
        stock,
        current.put("availableStock", available - 1)
    );

    ctx.insert(
        orders,
        "tenant::42::order::1001",
        com.couchbase.client.java.json.JsonObject.create()
            .put("status", "RESERVED")
            .put("sku", "A1")
            .put("quantity", 1)
    );
});
~~~

This illustrates the Java SDK transaction API; production code needs validation, exception handling, idempotency, and server/SDK version verification.

Crucially: **transaction callbacks may be re-executed by the SDK** on certain conflict scenarios. Never call payment gateways, send emails, or publish non-idempotent messages directly inside the callback. External systems require sagas, outboxes, and idempotency tailored to your architecture.

Developers define invariants, boundaries, and error handling. DBAs/SREs verify capacity, compatibility, and cluster health under heavy transaction workloads. Never assume Spring `@Transactional` configures multi-document Couchbase transactions automatically without verifying your actual transaction manager.

## 13. Reactive: Different Programming Style, Same Physical Capacity

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByTenantIdAndStatus(
        String tenantId,
        String status);
}
~~~

Reactive APIs use `Mono`/`Flux` to organize asynchronous I/O pipelines. However:

- A hot document still causes contention on its active vBucket.
- SQL++ queries still incur GSI lag and Index Service cost.
- `retryWhen` can **resubscribe** and repeat side-effecting mutations.
- Backpressure does not provide durability, consistency, or transactions.
- High concurrency can overwhelm Data/Query/Index Services.

Developers must bound concurrency, deadlines, and retries. DBAs/SREs need real load metrics when clusters bottleneck. Switching from synchronous repositories to reactive **never** fixes an overly expensive query automatically.

## 14. Networking, TLS, Secrets, and RBAC Are Shared Responsibilities

A completely healthy cluster can still be unreachable from an application due to DNS, firewalls, certificates, authentication, or database permissions.

Example Spring Boot configuration using placeholders:

~~~yaml
spring:
  couchbase:
    connection-string: "<COUCHBASE_CONNECTION_STRING>"
    username: "<COUCHBASE_USERNAME>"
    password: "<COUCHBASE_PASSWORD>"
  data:
    couchbase:
      bucket-name: "commerce"
~~~

Replace placeholders with configuration and secrets from the deployment environment. Verify property keys against your Spring Boot/Spring Data version. With TLS, the connection scheme is typically `couchbases://` when supported and required for encrypted access.

| Task | Application Team | DBA / SRE / Security |
|---|---|---|
| Connection string, runtime credentials | Configures/integrates secrets manager | Provisions endpoints and database users |
| RBAC | Lists required read/write/query privileges | Grants least-privilege roles |
| TLS | Verifies trust/hostname; never bypasses certs | PKI, certificates, network policies |
| DNS / firewalls | Tests from exact app runtime; reports errors | Routes, DNS, firewalls, private connectivity |
| Secret rotation | Supports reload/reconnect; never logs secrets | Rotation policy and schedule |
| Multi-tenancy | Enforces tenant checks in business code | System-level isolation/RBAC per design |

Never use database admin credentials for runtime APIs, never disable certificate verification to bypass connection errors, and never paste secrets into tickets or traces.

## 15. vBuckets, Rebalance, and Failover: Know Enough to React Properly

Developers should know:

- vBuckets are logical partitions; the SDK uses the document ID and cluster map to locate the active Data node.
- Replicas support HA—they are not backups and are not guaranteed to be synchronously up to date by default.
- Rebalance moves partitions on topology changes and can temporarily raise load or latency.
- Failover promotes eligible replicas to active per cluster rules, potentially causing timeouts or ambiguous mutations.
- The SDK manages topology and routing automatically; application code never writes its own node-hashing function.
- `NOT_MY_VBUCKET` relates to a stale map, not proof that a document was deleted.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant SDK as Couchbase Java SDK
    participant Old as Old active Data node
    participant New as New active Data node
    App->>SDK: get(documentId)
    SDK->>Old: KV request using stale map
    Old-->>SDK: Routing error/timeout may occur
    Note over SDK: Refresh cluster map
    SDK->>New: Retry per policy and deadline
    New-->>SDK: Document if available
    SDK-->>App: Result or final error
~~~

Never assume the SDK will always retry every error to success. Retrying a mutation can be unsafe when the prior write outcome is ambiguous.

**Actions developers must never run unilaterally in production:** hard failover, node removal, changing replica counts, triggering rebalance, dropping indexes, editing system quotas, or disabling TLS. These actions can impact **every application sharing the cluster**.

## 16. Advanced Cluster Admin Domains to Know by Name Without Operating Directly

| Specialty | Typical Tasks | What the App Team Supplies |
|---|---|---|
| **Topology** | Node counts, Data/Query/Index Service placement | Workload profiles and SLOs |
| **Capacity** | RAM, CPU, disk/IOPS, networking, quotas | Data volume, growth rate, peak traffic |
| **HA** | Data/index replicas, failover, recovery | RTO/RPO, critical endpoints |
| **Data movement** | Rebalance, node replacement, upgrades | Maintenance windows, compatibility tests |
| **Index administration** | Index replicas, partitioning, build/rebuild | Queries, explain/profiles, index proposals |
| **Storage maintenance** | Persistence, compaction, version-specific engine tuning | Retention, churn, write rates |
| **Security infrastructure** | TLS PKI, firewalls, network segmentation, audits | Runtime identities and least-privilege needs |
| **Backup / DR** | Backup policies, restore drills, XDCR/DR | Critical datasets and recovery requirements |
| **Monitoring** | Service health, capacity, alert thresholds | Traces, request metrics, business impact |

In Couchbase Capella, the provider manages many infrastructure tasks. The application team still owns schemas, indexes, users/roles, service-supported backup policies, and access logic. Exact options vary by tier/cloud/region—never treat all Capella deployments as identical.

## 17. RACI: Who Decides and Who Executes?

RACI roles: **R** = Responsible (executes), **A** = Accountable (owns outcome/decision), **C** = Consulted, **I** = Informed.

| Task | App Team | DBA/SRE | Security |
|---|---|---|---|
| Document IDs and business schemas | **R/A** | C | I |
| SQL++ queries and index proposals | **R/A** | C | I |
| Creating/rebuilding production indexes | C | **R/A** | I |
| CAS, transactions, TTL, and idempotency rules | **R/A** | C | C |
| Replicas / failover / rebalance | C | **R/A** | I |
| Runtime RBAC / credential rotation | R (requests) | R (provisions) | A per policy |
| Backup / restore | C (tests app) | **R/A** | C |
| Application SLOs | **R/A** | C | I |
| Cluster sizing / upgrades | C | **R/A** | C |

This is a template, not a rigid rule. In some organizations, security/platform teams or managed providers take additional responsibilities. What matters is clear ownership and approval workflows for every task.

## 18. Safe Index Proposal Workflow

A ticket saying "database is slow, add RAM" lacks actionable detail. Developers should provide:

~~~text
Service: order-api
Environment: staging, targeting production after review
Keyspace: commerce.sales.orders
Endpoint: GET /orders?tenantId=...&status=...
SQL++: parameterized, excluding sensitive data
Internal SLO (example): p95 < 200 ms at 500 req/s
Current state (example): p95 850 ms, scanning 80,000 entries/query
Evidence: EXPLAIN/profile + measurement window
Proposal: ix_orders_tenant_status_created
Cost: storage/index maintenance, build time
Plan: before/after load test + rollback
Owner: app team, DBA review
~~~

The numbers above are **instructional placeholders**, not real Couchbase benchmarks.

A solid ticket includes **symptoms, impact, evidence, proposal, cost, owners, and validation**. Developers do not need to know how to balance index replicas across nodes to request a new index effectively.

## 19. Incident Triage: Routing to the Right Owner

| Symptom | Developer Checks First | Escalate When |
|---|---|---|
| `findById` not-found | ID, keyspace, TTL, genuine deletion, permissions | Multiple IDs disappear or cluster-wide fault signs appear |
| Slow ID-based KV | Tracing, body size, retries, hot keys | Data node overloaded, rebalance running, network errors |
| Slow derived query | SQL++, `EXPLAIN`, GSI, predicates, sort | Index/Query Service backlog or capacity exhaustion |
| KV finds doc, SQL++ misses it | Scan consistency, index lag, filters | `request_plus` stalls excessively or index offline |
| CAS conflicts | Business rules, concurrent writers, retries | Sudden spike alongside hot keys or server overload |
| Sessions expire unexpectedly | TTL, `preserveExpiry`, `touch`, `maxTTL` | Bucket/collection settings or cluster policy conflicts |
| Durability timeouts | SDK exceptions, deadlines, replica settings | Replica/node health or failover events |
| Connection errors after scaling | SDK version, DNS, TLS, credentials | Topology/advertised addresses/network policy |
| Permission denied | Required user/roles, keyspace | Provision RBAC through official workflow |
| Duplicates after retries | ID/idempotency, ambiguous outcomes | Concurrent infrastructure fault evidence |

### Five-Step Triage

1. Identify **KV vs. SQL++**, read vs. write, synchronous vs. reactive.
2. Confirm **bucket/scope/collection/ID** plus tenant and TTL conditions.
3. Gather **timestamps, frequency, exceptions, timeouts, p95/p99, and correlation IDs**.
4. Reproduce cleanly, preferably in staging with synthetic data; never test overwrites in production.
5. Escalate to the right owner with evidence and business impact rather than just pasting an error screenshot.

## 20. Observability: Two Layers Viewing the Same Incident

### What Developers Track

- Separate p50/p95/p99 for KV `get`, mutations, and SQL++.
- Error rates: document-not-found, CAS conflicts, duplicates, timeouts, ambiguous outcomes.
- Query latency, scan consistency, slow queries, and scanned entry counts when observable.
- Retry counts/concurrency, `retryWhen`, and deadlines in reactive pipelines.
- Business metrics: duplicate orders, double-charged payments, invalid state transitions, unexpected expirations.
- Trace IDs and before/after deployment windows.

### What DBAs/SREs Track

- Data/Query/Index Service health, throughput, and saturation.
- CPU, memory, disk/IOPS, networking, node/replica states.
- Active/replica vBucket placement, rebalance, and failover events.
- GSI availability/index lag, backup success, and DR readiness.

~~~text
Application dashboard:
  - HTTP API latency/errors
  - KV latency/errors/ambiguous outcomes
  - SQL++ latency + query/index diagnostics
  - Business consistency/idempotency

Cluster dashboard:
  - Data Service capacity/replicas
  - Query + Index Service saturation/backlog
  - Topology events/rebalance/failover
  - Backup/restore/security events
~~~

A "cluster healthy" chart does not prove duplicate orders aren't occurring. Conversely, a business CAS conflict does not prove database nodes are failing. Correlate across both layers using timestamps and correlation IDs while redacting secrets and PII.

## 21. Schema and Index Change Process in Releases

Never deploy a PR introducing a new derived query before its supporting index is built and ready.

1. **Design the data contract:** JSON shape, IDs, `schemaVersion`, TTL, business invariants.
2. **Inventory access paths:** KV/SQL++, predicates, sorting, pagination, consistency.
3. **Plan migrations:** new GSIs, resource footprint, build duration, and rollback.
4. **Review with DBA/SRE:** storage, Index Service, and cross-application impact.
5. **Test in staging:** representative data/traffic, query plans, and p95/p99 latency.
6. **Roll out in order:** ensure indexes are ONLINE before enabling code that relies on them.
7. **Monitor post-release:** query errors, latency, index lag, CAS conflicts.
8. **Prepare rollback conditions:** keep code rollback and data/index migration rollback decoupled.

Changes requiring heightened review: changing ID formats, enabling default TTL on long-lived collections, system-wide `request_plus`, adding redundant overlapping indexes, introducing multi-document transactions, or enabling automatic retries on non-idempotent writes.

## 22. Case Study: Add Nodes or Tune the Query?

An application serves an endpoint:

~~~text
GET /orders?tenantId=42&status=PAID
p95: 900 ms
Example SLO: p95 < 200 ms
GET /orders/{id} remains fast
~~~

A developer asks to add Data nodes because "the database is slow." A better investigation:

1. The slow endpoint uses field-based SQL++, not ID-based KV.
2. Capture the actual SQL++ generated by Spring Data, checking `tenantId`/`status` predicates and `_class` if added by the framework.
3. Run `EXPLAIN` to inspect the chosen GSI and scan/Fetch/Sort counts.
4. Draft an index proposal, benchmark in staging, and compare before/after metrics.
5. If the query is already optimal yet the Index Service remains saturated, supply the metrics so DBAs/SREs can adjust sizing and placement.

**The app team** owns the query/index proposal; **DBAs/SREs** own Index Service resources and production index rollout. Both share accountability for the final SLO.

## 23. Case Study: Duplicate Orders After Failover

The `POST /orders` API calls `insert`. During a node failover, the request times out and the client retries.

If every retry generates a new document ID, the system can create **two orders for one checkout** even though each KV mutation is atomic.

### Idempotent Flow

~~~mermaid
flowchart TD
    A["POST /orders + idempotency key"]
    B["Derive deterministic order ID"]
    C["insert by ID"]
    D{"Outcome?"}
    E["Success → return order"]
    F["Duplicate → read/reconcile request"]
    G["Ambiguous timeout → check ID"]
    H{"Valid state already exists?"}
    I["Return stored result"]
    J["Bounded retry or flag for verification"]
    A --> B --> C --> D
    D -->|"Success"| E
    D -->|"Duplicate"| F
    D -->|"Ambiguous"| G
    G --> H
    H -->|"Yes"| I
    H -->|"Unclear"| J
~~~

Role split:

- **Developers:** deterministic IDs/idempotency, handling ambiguous outcomes, preventing double payment charges.
- **DBAs/SREs:** checking failover, replica health, routing, RPO/RTO, and why timeouts exceeded SLOs.
- **Both:** choosing durability levels, running drills, and measuring availability during node failures.

A single timeout never proves the fault lies purely in the app or purely in the cluster.

## 24. When Do You Need Deeper Cluster Administration Skills?

Developers may need deeper operational mastery when:

- Becoming a tech lead accountable for capacity or distributed data architecture.
- Joining a production on-call rotation with database incident privileges.
- Transitioning into SRE, DBA, or platform engineering roles.
- Building systems with hot keys, heavy transaction contention, massive GSIs, or write-heavy workloads.
- Leading cluster migrations, backup/restore DR, failovers, or version upgrades.
- Tuning infrastructure-level networking, storage, or CPU bottlenecks.

Progression path:

| Level | Knowledge | Goal |
|---|---|---|
| **Foundation** | Documents, KV, SQL++, GSIs, CAS, TTL | Write correct APIs |
| **Production-aware** | SDK topology, replicas, durability, scan consistency, metrics | Diagnose and collaborate |
| **Platform collaboration** | Index reviews, capacity planning, DR objectives, security | Propose and review changes |
| **Operator** | Failover/recovery/rebalance runbooks, upgrades, storage/network tuning | Operate production per granted privileges |

Practice operator privileges in controlled labs and approved workflows—**never run failovers or restores in production just to learn**.

## 25. Self-Assessment Exercises

### Exercise A — Who Owns It?

Classify each task as Application team, DBA/SRE, or Joint:

1. Adding `@Id` and `@Version` to `OrderDocument`.
2. Creating a new GSI in production.
3. Choosing the RPO for payments.
4. Hard-failing over a Data node.
5. Diagnosing premature session expirations caused by TTL.
6. Granting a database user collection read/write privileges.
7. Writing idempotent retry logic after an ambiguous mutation.
8. Running a backup/restore drill and validating APIs post-restore.

### Exercise B — Which Layer Is Failing?

`findById` is fast while `findByStatus` is slow. List 5 diagnostic steps before requesting extra Data nodes and identify which metrics/operators to extract from `EXPLAIN`.

### Exercise C — CAS and Business Logic

Two concurrent requests attempt `NEW → PAID` and `NEW → CANCELLED`. Why does adding `@Version` detect conflicts without deciding which state transitions are valid?

### Exercise D — TTL and Retention

A bucket has a `maxTTL` causing orders to expire before retention policy allows. Who catches this in testing? Who defines business retention? Who updates the setting and reviews the impact?

### Exercise E — Reactive and Resources

After switching to `ReactiveCouchbaseRepository`, an app opens high concurrency and query latency climbs. Explain why reactive does not add Index Service capacity and propose shared metrics to watch.

### Exercise F — Connection Security

SDK bootstrap fails after moving to a new environment. Describe how to check DNS, TLS/CA, firewalls, database users, and privileges **without disabling certificate verification** and without logging passwords.

### Exercise G — Index Proposal

Draft a production index migration ticket including parameterized SQL++, `EXPLAIN`, load forecast, risks, approvers, benchmarking method, and rollback plan.

## 26. Pre-Production Checklist

### Application Scope

- [ ] Define buckets/scopes/collections, document IDs, schemas, and tenant boundaries.
- [ ] Distinguish ID-based KV operations from field-based SQL++; ensure queries have matching GSIs.
- [ ] Use CAS/`@Version` for read-modify-write flows needing lost-update protection.
- [ ] Define and test TTL, expiry, and retention policies.
- [ ] Choose scan consistency, durability, and transactions aligned with business SLOs/invariants.
- [ ] Implement deterministic IDs/idempotency and ambiguous timeout handling.
- [ ] Bound reactive concurrency/retries and apply appropriate backpressure.
- [ ] Instrument metrics/tracing while protecting secrets and PII.

### Operational Alignment

- [ ] Have index migrations reviewed by DBA/SRE with explicit rollback plans.
- [ ] Scope runtime users to least privilege; never use admin accounts.
- [ ] Test DNS/TLS/networking from the exact target application runtime.
- [ ] Agree on replicas, RPO/RTO, backup/restore, and fault-tolerance capacity.
- [ ] Establish escalation paths for Data/Query/Index Services and failovers.
- [ ] Load-test with representative data/traffic and measure p95/p99.
- [ ] Never make production cluster changes outside the change process.
- [ ] Verify application behavior after schema, index, or cluster version changes.

## 27. Summary

A **Spring Data Couchbase** developer must master **document mapping, IDs, buckets/scopes/collections, KV, SQL++, indexes, CAS, TTL, scan consistency, transaction boundaries, retries/idempotency, and reactive API choices**. Developers also need enough understanding of vBuckets, replicas, failover, and the Index Service to anticipate request impact and collaborate clearly with operations teams.

**Advanced cluster administration** focuses on topology, sizing, node/service placement, failover/recovery/rebalance, storage, index administration, TLS/networking, backups, and DR. Across the boundary between both roles, teams must align on permissions, indexes, durability, HA, SLOs, rollout plans, and incident triage responsibilities.

**The most vital skill is not memorizing every admin command, but writing correct applications, spotting risks at the right layer, and supplying clear evidence to collaborate effectively with operators when it matters.**
