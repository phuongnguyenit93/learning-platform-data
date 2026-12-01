# Verifying Access Control, Tenant Data, and Protected Connections

## 1. Practice Context: A Multi-Tenant NoSQL System

Suppose you run an order-management service written in Java serving multiple businesses (tenants) on shared infrastructure. Tenants T17 and T18 each have their own users, orders, caches, and reports. Primary data resides in a NoSQL database and is synchronized to a cache and a search index.

~~~text
                  Browser / API client
                          |
                          | HTTPS + access token
                          v
                  API gateway / service
                          |
               Verify identity + membership
                          |
                  Trusted TenantContext
                          |
           +--------------+-----------------+
           |              |                 |
        NoSQL DB       Redis cache       Search index
        Orders         Cached views       Product/orders
           |              |                 |
           +---------- Audit events ----------+

Tenant T17: users U17A, U17B; orders O101, O102
Tenant T18: users U18A, U18B; orders O101, O103
~~~

Note: both T17 and T18 **can use the exact same order ID O101**. Any query filtering solely by `orderId` without checking the tenant risks returning another company's data. The same risk exists in writes, secondary queries, pagination, search, caches, event consumers, backups, exports, and recovery environments.

In this lab, we must simultaneously prove:

1. **Right actor, right permissions:** only valid identities perform actions allowed by their role.
2. **Right tenant:** every accessed resource belongs to the authorized tenant, even when identifiers collide across tenants.
3. **Right connection boundaries:** the application connects to data stores over authenticated, encrypted channels without skipping certificate checks or holding overly broad passwords/roles.
4. **Zero leakage via side channels:** caches, search, logs, exports, events, error messages, and backups do not leak cross-tenant data.
5. **Testable:** both allow and deny cases produce clear evidence, safe logs, and unambiguous pass/fail criteria.

This lesson belongs to the **Integrated Practice** chapter of the **NoSQL Database** module. It brings together data modeling, access security, Java services, integration tests, and secure connection verification into one complete verification workflow.

### Learning Objectives

After completing this lesson, you will be able to:

- Distinguish authentication, authorization, tenant data access, and database service-account privileges.
- Construct a trusted `TenantContext` from verified identity rather than trusting client-sent headers or bodies directly.
- Write read/write/delete queries and unique/upsert conditions that enforce tenant scope.
- Test colliding `orderId` values, spoofed `tenantId`s, read-only roles, disabled users, and cross-tenant enumeration.
- Design key patterns, indexes, cache keys, search filters, CDC/outbox streams, and batch jobs that stay within tenant boundaries.
- Configure TLS certificate validation, hostname verification, truststores, secret rotation, and least-privilege service roles.
- Describe verification approaches across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and Elasticsearch/OpenSearch within each engine's constraints.
- Author Java/JUnit tests, access test matrices, safe audit/telemetry, and operational checklists to catch violations.
- Evaluate failure modes such as expired certificates, stale IAM roles, leaked secrets, revoked memberships, missing tenant filters, and wrong-tenant restores.

## 2. Threat Model and Trust Boundaries

An unauthorized caller or misbehaving job might attempt:

| Entry point | Risk | Evidence required |
|---|---|---|
| HTTP request | Tamper with `tenantId` in URL/body/header | Server never trusts self-asserted `tenantId` |
| Access token | Expired token, wrong issuer/audience, forged roles | Token rejected before hitting any store |
| API query | Request object ID of another tenant | Zero unauthorized reads or writes |
| DB query builder | Missing tenant predicate | Caught by tests and enforced by repository contract |
| Index/search | Search spans across all tenants | Tenant filtering/authz at the search boundary |
| Redis cache | Key collision or shared global cache | Never serve another tenant's cached item |
| Background worker | Job runs with admin credentials | Every job carries explicit tenant/job scope |
| Logs/traces | Raw payloads, PII, or tokens logged | Redaction and restricted telemetry access |
| Network | MITM, connecting to rogue host | TLS certificate + hostname verification |
| Secrets | Hardcoded passwords or secrets baked in images | Secret manager, rotation, least privilege |
| Backups/exports | Over-privileged restore or download | RBAC/tenant scoping, encryption, audit |

### 2.1. The Client Is Untrusted

Even if the UI renders only T17's orders, a caller can modify URLs, tokens, or JSON payloads, or send raw API calls directly. Never mistake hiding a UI button for authorization.

### 2.2. API Services Are Not Automatically Trustworthy

A developer can write a repository method omitting `tenantId`; a background job can borrow admin credentials; a dependency can dump payloads into logs. Enforce constraints in design and automated tests.

### 2.3. Databases Do Not Know Business Rules Unless Modeled

In a shared collection, a database lets a broad service account query any document by ID. The application must enforce tenant scope; where the engine offers row/document-level policies or IAM conditions, add them as defense in depth.

### 2.4. Never Place Trust at a Single Layer Only

Checking the tenant in an HTTP controller while skipping it in a background worker still leaks data. Security must hold across authentication → authorization → repository queries → storage/network → derived stores → operations.

## 3. Terms You Must Distinguish

| Term | Question | Example |
|---|---|---|
| Authentication | Who is calling? | U17A logs in via IdP |
| Authorization | What may they do? | Viewer reads only; editor can update |
| Tenant isolation | Whose data may they touch? | U17A cannot read T18 orders |
| Least privilege | What minimum permissions does the service need? | `orders-reader` cannot run `dropCollection` |
| RBAC | Role-based access | `viewer`, `editor`, `tenant-admin` |
| ABAC | Attribute/context-based access | `tenantId`, department, `resource.owner` |
| Data residency | Where is data stored/processed? | EU tenant data must stay in EU |
| Transport security | Is the connection authenticated/encrypted? | TLS with CA and hostname checks |
| Encryption at rest | Is stored data protected? | Encrypted volumes / managed KMS keys |
| Auditability | Can access decisions be traced? | actor, tenant, action, outcome |

### 3.1. Authentication Alone Does Not Authorize Reads

A valid JWT proves who sent the request per token contract; it does not prove that user may access tenant T17 or Order O101.

### 3.2. Database Credentials Are Not End-User Identities

Services usually connect with an application service principal. The database sees only the service principal, while tenant/user authorization must travel through trusted context and be enforced at the proper boundaries (plus fine-grained DB policies where supported).

### 3.3. Tenant Admin Is Not Platform Admin

A T17 `tenant-admin` can manage T17 users and data, not inspect T18 data or alter cluster-wide settings.

### 3.4. TLS Does Not Solve Authorization

An encrypted connection to the real server can still execute a query missing a tenant filter. Verify both dimensions: **data access control** and **transport security**.

## 4. Preparing an Isolated Lab

Use only authorized test/staging environments or local containers; **never run destructive, privilege-altering, or key-rotation drills on production**. Seed synthetic fixtures:

~~~text
Tenants:
  T17 = Acme Test
  T18 = Beta Test

Users:
  U17A = T17 tenant-admin
  U17B = T17 viewer
  U18A = T18 tenant-admin
  U17X = disabled user, former member of T17

Orders:
  T17/O101 = totalMinor=125000, status=CONFIRMED
  T17/O102 = totalMinor=35000, status=DRAFT
  T18/O101 = totalMinor=777000, status=CANCELLED
  T18/O103 = totalMinor=92000, status=PAID
~~~

### 4.1. Why Deliberately Reuse O101?

It is a **strong negative test**: if a repository queries by `orderId` without `tenantId`, the test reads the wrong tenant's data even though every response still looks syntactically valid.

### 4.2. Prepare a Disabled User

U17X tests revocation: an unexpired token or stale authorization cache must not continue granting access after membership is revoked.

### 4.3. Prepare Multiple Roles

Viewer U17B can read T17/O101 but cannot delete; `tenant-admin` U17A can edit within policy bounds for T17, yet cannot touch T18/O101.

### 4.4. Separate Lab Credentials

Keep separate test IdPs, database credentials, KMS/secret policies, and audit sinks. Never use real data or copy production secrets onto personal workstations.

### 4.5. Success Criteria

Success is not merely getting HTTP 200 on happy-path tests. You must prove unauthorized requests fail, denied requests never mutate data, connections never fall back to plaintext, and zero leaks occur through logs or derived stores.

## 5. Choosing a Tenant-Aware Storage Strategy

| Design | Pros | Risks to verify |
|---|---|---|
| Shared collection/table with `tenantId` field | Low overhead, fits many small tenants | Missing tenant predicate, wrong indexes |
| Shared table with tenant-prefixed partition key | Easy key-range scoping | GSIs/scans/fan-outs dropping tenant |
| Dedicated collection/keyspace per tenant | Clearer resource/config boundaries | Provisioning, quotas, namespace mix-ups |
| Dedicated database/cluster per tenant | Stronger resource and credential isolation | Cost, ops overhead, cross-env connection routing |
| Hybrid tenant tiers | Balances flexibility and isolation | Routing, provisioning, backup complexity |

### 5.1. Shared Tables Need Tenant in the Access Path

Storing `tenantId` on a document while querying strictly by bare `orderId` leaves `tenantId` as mere metadata rather than isolation. Keys, indexes, and queries must enforce tenant scoping cleanly.

### 5.2. Database-Per-Tenant Can Still Break

If the router reads a database name directly from a client's `X-Tenant-Id` header, an attacker can target another tenant's DB. Routers must use trusted, authorized tenant context backed by a server-side registry.

### 5.3. Tenant Keys Do Not Replace Authorization

A key shaped `TENANT#T17` can still be queried by any principal with table-wide permissions. APIs must check membership, supported by IAM/ACL guardrails.

### 5.4. Operational Blast-Radius Isolation

Tenant isolation spans confidentiality, integrity, and resource availability. A noisy tenant causing hot partitions or saturation requires quotas, rate limits, and partitioning; even separate DBs can share network/control-plane risks.

## 6. Security Invariants to Define Before Coding

In the lab, establish these invariants:

1. No request reads or writes resources without a verified identity.
2. Tenant scope comes from server-verified identity + membership, never as trusted authority from client input.
3. Any principal authorized only for T17 is denied (or receives Not Found per API policy) on T18 resources.
4. Viewers cannot create, update, or delete, including via bulk endpoints or background jobs.
5. List, search, aggregation, and export paths return records strictly within the authorized tenant scope.
6. A global key collision never causes a cache hit from another tenant.
7. Updates and deletes always bind tenant scope—never filter by `_id` alone.
8. Cross-tenant uniqueness applies only if explicitly demanded by business rules; by default, order IDs may collide across tenants.
9. DB connections validate certificate chains and hostnames with zero silent plaintext fallback.
10. Service accounts cannot invoke privileges beyond their operational minimum.
11. Logs and metrics never leak raw access tokens, secrets, PII, or cross-tenant payloads.
12. Authn/authz rejections leave zero unauthorized mutations behind.

### 6.1. Safety Must Hold at All Times

A list endpoint that leaks T18 records for 100 ms before correcting itself is not "eventually consistent"—data exposure is an immediate breach.

### 6.2. Test Both Confidentiality and Integrity

Erroneous reads leak data; erroneous UPDATE/DELETE calls corrupt data. A GET-only test suite never proves full isolation.

### 6.3. Consistent Denial Policies

An API may return 404 to hide existence or 403 for denied access per policy; what matters is **never returning or mutating unauthorized data** and avoiding response/timing side channels that enable object enumeration.

## 7. Authentication and Tenant-Selection Flow

~~~mermaid
flowchart TD
    A["HTTP request + token"] --> B["Verify signature, issuer, audience, expiry"]
    B --> C{"Identity valid?"}
    C -->|No| R["401/deny"]
    C -->|Yes| D["Load/validate memberships and roles"]
    D --> E{"Requested tenant authorized?"}
    E -->|No| F["403/404 according to policy"]
    E -->|Yes| G["Create immutable TenantContext"]
    G --> H["Authorize action + resource"]
    H --> I["Tenant-scoped repository and index queries"]
    I --> J["Return permitted fields only"]
~~~

### 7.1. Validate JWTs, Never Just Decode Them

Reading `tenantId` from the base64 payload proves nothing. Verify the signature with approved keys/algorithms, issuer, audience, expiry/`nbf`, key rotation, and token revocation/session rules.

### 7.2. Header `tenantId` Is Only a Selection Hint

A user belonging to both T17 and T18 may pass `X-Active-Tenant: T18` to select an active workspace **only after** membership is confirmed server-side. Self-asserted headers never grant permissions.

### 7.3. Membership Changes Over Time

If a user is removed from a tenant at `t1`, an un-expired token may still carry old claims. Enforce token TTLs, cache invalidation, token introspection/revocation, or versioned memberships based on risk—never trust static claims indefinitely until long expiry.

### 7.4. Check Roles per Action

Belonging to T17 does not entitle a user to delete T17 orders. Authorize specific actions—`READ_ORDER`, `UPDATE_ORDER`, `DELETE_ORDER`, `EXPORT_ORDERS`, `MANAGE_MEMBERS`—not merely `canAccessTenant()`.

## 8. Designing an Immutable `TenantContext` in Java

Define the context object constructed strictly by trusted middleware:

~~~java
import java.util.Set;

public record TenantContext(
        String actorId,
        String tenantId,
        Set<String> roles
) {
    public TenantContext {
        if (actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException("Missing actor");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        roles = Set.copyOf(roles);
    }

    public boolean hasRole(String name) {
        return roles.contains(name);
    }
}
~~~

### 8.1. Who May Construct `TenantContext`?

Only trusted authn/authz middleware after verifying the token and membership. Never deserialize raw client-supplied `actorId`, `tenantId`, or `roles` directly into a trusted context.

### 8.2. Avoid Unmanaged `ThreadLocal`

In async or reactive pipelines, `ThreadLocal` values drop or bleed across pooled threads if mishandled. Pass context explicitly or rely on reviewed, tested framework context propagation.

### 8.3. Context Is Not a Permission Engine

`TenantContext` simply carries verified facts; the service still maps roles → permitted actions and enforces resource-level rules.

### 8.4. Bound Context Lifetime

Long-running background jobs must not cache stale memberships indefinitely if permissions change; revalidate authorization periodically or use tightly scoped service identities.

## 9. Lab Permission Matrix

| Identity | Tenant | Read order | Create order | Update status | Delete order | Export |
|---|---|---|---|---|---|---|
| U17A tenant-admin | T17 | Allow | Allow | Allow | Per policy | Per policy |
| U17B viewer | T17 | Allow | Deny | Deny | Deny | Deny |
| U18A tenant-admin | T18 | Allow | Allow | Allow | Per policy | Per policy |
| U17X disabled | T17 | Deny | Deny | Deny | Deny | Deny |
| No token | T17/T18 | Deny | Deny | Deny | Deny | Deny |
| Service export-T17 | T17 | Per export scope | Deny | Deny | Deny | Limited allow |

### 9.1. Deny by Default

Any undeclared role/action combination must deny. Never write "allow delete if not viewer."

### 9.2. Roles Are Tenant-Relative

Being `tenant-admin` in T17 grants nothing in T18. Bind roles directly to `(tenantId, role)` rather than bare global role strings.

### 9.3. Scoped Service Roles

An export worker for T17 should only read T17 data and write T17 artifacts—never hold cross-tenant credentials or `DropTable` permissions.

## 10. Tenant Keys and Composite Identity

Common NoSQL patterns:

~~~text
MongoDB:
  {tenantId:"T17", orderId:"O101", status:"CONFIRMED"}

DynamoDB:
  PK="TENANT#T17"
  SK="ORDER#O101"

Cassandra:
  PRIMARY KEY ((tenant_id, bucket), created_at, order_id)

Redis:
  tenant:T17:order:O101

Search index:
  {tenantId:"T17", orderId:"O101", ...}
~~~

### 10.1. Colliding Order IDs Across Tenants Are Normal

When both T17 and T18 have O101, uniqueness belongs on `(tenantId, orderId)`. A global unique constraint on `orderId` breaks valid multi-tenant business behavior.

### 10.2. Tenant-Prefixed Keys Reduce Omissions

Designing primary keys around `tenantId` embeds scoping in point reads, yet authorization must still be checked outside key structure; otherwise a caller could guess prefixes if the service has table-wide permissions.

### 10.3. Never Build Keys via Unvalidated String Concatenation

If `tenantId` or `orderId` can include delimiters, validate or encode keys canonically. Never let client input inject path/delimiter characters into DB keys.

### 10.4. Every Access Pattern Needs Scope

Scoping point reads is not enough if dashboards query "orders by status," run exports, or serve full-text search; every secondary access path requires tenant scoping too.

## 11. MongoDB: Creating a Tenant-Scoped Unique Index

In a shared collection:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true, name: "uniq_tenant_order" }
)
~~~

### 11.1. Match Business Invariants

Two tenants may share an `orderId`, while one tenant must never hold duplicate orders with the same `orderId`. This compound unique index encodes that rule cleanly.

### 11.2. Check Legacy Data First

If existing duplicates remain, index creation fails. Clean data via controlled migration workflows rather than ad-hoc deletes during security tests.

### 11.3. Unique Indexes Do Not Check Membership

A T17 user could still insert a document with `tenantId=T18` if the service skips authorization. Unique indexes protect uniqueness, not caller permission.

### 11.4. Uniqueness in Sharded MongoDB

Unique index guarantees on sharded collections depend on shard-key and index rules for your version and topology. Verify engine rules and enforce uniqueness at the proper partition/tenant boundary.

## 12. Java / MongoDB: Tenant-Scoped Reads

This Java 17 example uses the MongoDB Java Sync Driver, assuming `TenantContext` comes from trusted auth middleware and the compound index exists:

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.Optional;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;

public final class OrderReader {
    private final MongoCollection<Document> orders;

    public OrderReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public Optional<Document> findById(
            TenantContext context, String orderId
    ) {
        if (!context.hasRole("viewer")
                && !context.hasRole("tenant-admin")) {
            throw new SecurityException("Read not permitted");
        }

        Document result = orders.find(and(
                    eq("tenantId", context.tenantId()),
                    eq("orderId", orderId)
                ))
                .projection(fields(
                    include("orderId", "status", "totalMinor", "version"),
                    excludeId()
                ))
                .first();

        return Optional.ofNullable(result);
    }
}
~~~

### 12.1. Tenant Comes From Context, Not Unverified URLs

Controllers take `orderId` from the route, while `tenantId` comes from trusted middleware. If the URL includes a tenant parameter, verify it matches the authorized context first.

### 12.2. Filter by Both `tenantId` and `orderId`

Combining both predicates stops T17/O101 from matching T18/O101. Querying solely by `orderId` is a design flaw on shared collections.

### 12.3. Projections Protect Fields Too

Return only fields exposed by the API contract. Never return full raw documents carrying internal notes, encryption metadata, or private identifiers.

### 12.4. Minimal Role Checks for Lab Clarity

Real services should delegate to a permission policy engine incorporating policy version, membership state, ownership, and actions; simple role labels here serve the lab.

### 12.5. Never Log Foreign Document Hints on Not Found

When a query returns empty, return Not Found per API policy; never run a secondary cross-tenant lookup to "check which tenant owns that order" and log or return it.

## 13. Java / MongoDB: UPDATE Must Bind Tenant and Expected Version

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public final class OrderWriter {
    private final MongoCollection<Document> orders;

    public OrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public boolean changeStatus(
            TenantContext context,
            String orderId,
            long expectedVersion,
            String nextStatus
    ) {
        if (!context.hasRole("tenant-admin")) {
            throw new SecurityException("Update not permitted");
        }
        UpdateResult result = orders.updateOne(
                and(eq("tenantId", context.tenantId()),
                    eq("orderId", orderId),
                    eq("version", expectedVersion)),
                combine(set("status", nextStatus), inc("version", 1L))
        );
        return result.getModifiedCount() == 1;
    }
}
~~~

### 13.1. Why Scope the Update Filter?

Filtering solely by `orderId` can mutate another tenant's document when IDs collide or index selection picks another match.

### 13.2. Optimistic Concurrency

`expectedVersion` prevents stale writers from overwriting newer updates. It solves concurrency control rather than authorization, and both belong together.

### 13.3. Avoid Unconditional Upserts

`updateOne` with `upsert=true` can mint records under the wrong tenant or key if filter/body fields diverge. When upserting, enforce `tenantId` on filter, `$setOnInsert`, unique keys, and idempotency checks.

### 13.4. Validate Transitions, Not Just Roles

Beyond permissions, validate legal state transitions and schema rules; a tenant admin shouldn't mark an order `PAID` without payment verification.

### 13.5. `modifiedCount=0` Has Multiple Causes

Not found, wrong tenant, version conflict, or identical value. Handle classifications per policy without creating an enumeration side channel for unauthorized callers.

## 14. DELETE and Bulk Operations Must Also Be Tenant-Aware

~~~java
var filter = and(
        eq("tenantId", context.tenantId()),
        eq("orderId", orderId)
);
var result = orders.deleteOne(filter);
~~~

### 14.1. Securing Reads While Leaving Deletes Unfiltered Is Fatal

If `findById` checks `tenantId` while `deleteById` takes only `orderId`, data integrity breaks. Audit every repository method individually.

### 14.2. Bulk Updates

Every filter in `bulkWrite`/`updateMany` must include the tenant predicate. Never take an array of `orderIds` from a client and run `updateMany` without `tenantId`.

### 14.3. Exports and Scans

Even admin exports of 10,000 orders must filter by tenant. Platform-wide exports belong to a strictly separated, approved, audited privilege—never exposed through public tenant endpoints.

### 14.4. Batch Jobs Without an HTTP Caller

Scheduled jobs must run with a scoped job identity such as `export:T17` or `lifecycle:tenant:T17`—never a null context defaulting to "all tenants."

## 15. Pagination, Sorting, and Compound Indexes

Example `listOrders` query:

~~~javascript
db.orders.find(
  {tenantId: "T17", status: "CONFIRMED"},
  {orderId: 1, status: 1, totalMinor: 1, createdAt: 1}
).sort({createdAt: -1, orderId: -1}).limit(20)
~~~

Supporting compound index:

~~~javascript
db.orders.createIndex(
  {tenantId: 1, status: 1, createdAt: -1, orderId: -1}
)
~~~

### 15.1. Filter Before Sorting/Paginating

Select the tenant before slicing pages. "Fetch 100 global rows, paginate, then filter tenants in Java" leaks rows into memory and produces truncated/inconsistent pages.

### 15.2. Bind Pagination Cursors to the Tenant

Opaque continuation tokens must bind tenant, query template, filter, and sort order with integrity checks/signatures. A cursor from T17 must never iterate T18 pages.

### 15.3. Index Speed Does Not Enforce Security

A tenant-leading index makes queries fast, not authorized; the API must still block callers lacking T17 access.

### 15.4. Stable Tie-Breakers

Sorting by `createdAt` when timestamps collide requires an `orderId` tie-breaker to prevent skipped or duplicated rows during paging; concurrent writes also require explicit snapshot/cursor semantics.

## 16. Aggregations and Lookups Must Guard Tenant Scope

Counting orders by status:

~~~javascript
db.orders.aggregate([
  {$match: {tenantId: "T17"}},
  {$group: {_id: "$status", count: {$sum: 1}}}
])
~~~

### 16.1. Never Aggregate Globally and Filter Labels Later

Grouping across the whole collection before filtering leaks counts and totals from other tenants. Tenant scoping must happen at the source stage.

### 16.2. Lookups Into Secondary Collections

If both `orders` and `order_items` store `tenantId`, join on both `tenantId` and `orderId`. Joining solely on `orderId` merges T18/O101 items into T17/O101.

### 16.3. Multi-Stage Pipelines

Filtering tenant at stage one is necessary, yet still unsafe if `$unionWith` or `$lookup` joins unscoped collections or downstream code strips scoping. Audit the entire pipeline.

### 16.4. Aggregations Can Write

Stages like `$out` and `$merge` mutate collections; never let read-only reporting APIs accept arbitrary client-provided pipelines. Use allowlisted templates and read-only DB roles.

## 17. DynamoDB: Tenant-Scoped Primary Keys

Single-table keys:

~~~text
PK = TENANT#T17
SK = ORDER#O101

PK = TENANT#T18
SK = ORDER#O101
~~~

### 17.1. Target Exact Partitions on Reads

`GetItem` and `Query` build `PK` from trusted `TenantContext` and `SK` from the validated resource ID. Never take raw `TENANT#...` straight from the client as trusted scope.

### 17.2. GSIs Need Tenant Scoping Too

For "orders by status," prefix GSI partition keys with tenant—such as `tenantId#status`. A global status GSI allows cross-tenant reads if a service role holds broad query access.

### 17.3. IAM Conditions as Defense in Depth

In suitable patterns, IAM conditions like `dynamodb:LeadingKeys` paired with principal/session tags can restrict partition keys. Verify exact coverage across tables, GSIs, operations, and policy evaluation—never substitute IAM conditions for API membership verification.

### 17.4. Scans Are Dangerous

A tenant-scoped service rarely needs table-wide `Scan` privileges. `FilterExpression` filters after reading and does not restrict underlying IAM access; strip `Scan` permissions and model queries cleanly.

### 17.5. Transactions and Conditional Writes

Verify item keys and conditions stay inside the same tenant; multi-item transactions must never accidentally mix T17 and T18 keys from unvalidated inputs.

## 18. Cassandra / ScyllaDB: Keyspace Roles and Partition Scope

Illustrative schema:

~~~sql
CREATE TABLE orders_by_tenant (
  tenant_id text,
  bucket text,
  created_at timestamp,
  order_id text,
  status text,
  total_minor bigint,
  PRIMARY KEY ((tenant_id, bucket), created_at, order_id)
);
~~~

### 18.1. Tenant-First Partitions Serve Access Paths

Derive `tenant_id` from trusted context and `bucket` from controlled logic before querying. Never accept arbitrary client `tenant_id`s.

### 18.2. CQL Roles Usually Operate at Table/Keyspace Level

CQL permissions typically govern keyspaces/tables/resources, meaning **rows are not automatically protected per `tenant_id`** in a shared table. If true DB-credential tenant isolation is required, evaluate keyspace/table-per-tenant or a policy-enforcing proxy alongside cost trade-offs.

### 18.3. Partitions Are Not Security Boundaries

A CQL role granted `SELECT` on the table can query any partition key. Applications must enforce tenant scoping or separate underlying resources.

### 18.4. Repair, Snapshots, and Backups

Operators reading SSTables or snapshots see multiple tenants together. API RBAC never covers backup storage; enforce dedicated storage IAM, encryption, and auditing.

### 18.5. LWTs Do Not Replace Authorization

`INSERT IF NOT EXISTS` ensures conditional creation, not whether the caller is authorized to create orders for that tenant. Check authorization prior to writes.

## 19. Redis: ACLs and Cache Keys Must Share Tenant Boundaries

Key patterns:

~~~text
tenant:T17:order:O101
tenant:T18:order:O101
tenant:T17:session:U17A
~~~

### 19.1. Key Collisions

Keying simply as `order:O101` causes T17 and T18 to overwrite and read each other's cached orders. Colliding O101 tests catch this immediately.

### 19.2. Limits of Redis ACLs

Redis ACLs can constrain commands and key prefixes where supported, which helps isolate reader/session roles. However, key-pattern ACLs do not verify end-user tenant membership—the app must still authenticate and select the authorized key.

### 19.3. Never Expose Raw Redis Commands

A debug passthrough allowing `KEYS`/`SCAN`/`GET`/`SET` leaks the entire cache. Restrict admin diagnostics to separate authenticated tooling.

### 19.4. Cache-Aside Checks Authz Before Lookup

Never fetch cached data before authorizing the caller and checking tenant ownership afterward; unauthorized data may already be serialized, traced, or logged prior to rejection.

### 19.5. TTL and Invalidation

When user membership is revoked, invalidate authorization and cached data entries per policy so stale caches never extend revoked access.

## 20. Search Indexes: Filter by Tenant Across Every Query Type

Document shape:

~~~json
{
  "tenantId": "T17",
  "orderId": "O101",
  "status": "CONFIRMED",
  "totalMinor": 125000
}
~~~

### 20.1. Query Filters

Every search request must merge the trusted `tenantId` filter with the user's text/range query rather than relying on UI rendering.

### 20.2. Facets and Aggregations Can Leak Too

Filtering hits while aggregating globally leaks counts, status totals, and product terms belonging to other tenants. Scope both hits and aggregations.

### 20.3. Document-Level Security (DLS)

Certain distributions/editions support DLS and field-level security. Verify exact availability, licensing, and config behavior—never assume all search backends behave identically.

### 20.4. Filtered Aliases vs. Index-Per-Tenant

Filtered aliases or index-per-tenant add isolation, yet service-level query routing must still guard tenant selection; unrestricted admin credentials bypass logical alias boundaries.

### 20.5. CDC Projectors

When indexing from NoSQL to search, events must carry authoritative `tenantId`; dropping `tenantId` makes search enforcement impossible when order IDs collide.

## 21. Side Channels Commonly Overlooked

Beyond `GET /orders` and `UPDATE /orders`:

| Side channel | How it leaks | Required test |
|---|---|---|
| Background export | T17 job scans whole table | Export artifact contains T17 only |
| Scheduled cleanup | Over-broad DELETE | T18 rows remain intact |
| Report aggregations | GROUP before tenant filter | Counts/sums exclude T18 |
| Message consumers | Missing/spoofed `tenantId` in event | Reject/quarantine or verify against source |
| Search indexes | Filter applied only to hits | Facets/aggregates remain scoped |
| Caches | Key lacks tenant prefix | Colliding O101 never cross-reads |
| Object/file storage | Guessable object names | IAM / signed URLs bound to tenant & purpose |
| Backups/PITR | Operators access all tenants | RBAC, encryption, auditing |
| Debug endpoints | Raw document dumps | Disabled or tightly restricted |
| Logs/traces | Full DTOs or tokens serialized | Redaction and field allowlists |
| Pagination tokens | Reusing T17 cursor on T18 | Verify token tenant binding |
| AI/analytics pipelines | Out-of-scope exports | Data contracts and access reviews |

### 21.1. Data Lineage

Trace data from the canonical DB through CDC, queues, projections, exports, and observability. Every hop must preserve tenant ownership and enforce policy.

### 21.2. Separate Operational Access From Payload Access

Support engineers checking ticket state do not necessarily need full raw order payloads; scope access by purpose and field allowlists.

### 21.3. Propagate Deletes Across Derived Stores

Policy deletions at the source must propagate to caches, search indexes, exports, and backups per retention policy—not solely the primary collection.

## 22. What Does TLS Protect?

TLS secures transport between client and server:

1. **Confidentiality in transit:** protects traffic from passive eavesdropping within the TLS session.
2. **Integrity:** detects tampered packets.
3. **Server authentication:** client validates the endpoint's certificate chain and hostname.
4. **Optional client authentication:** via mutual TLS (mTLS) where configured and supported.

### 22.1. TLS Does Not Enforce Tenant Permissions

A T17 user over valid HTTPS must still be denied reading T18/O101. TLS secures the pipe; authorization governs identity and data access.

### 22.2. Secure Every Sensitive Hop

HTTPS between browser and gateway does not prove gateway → API → database links are encrypted. When terminating TLS at a load balancer, inspect subsequent internal hops and threats.

### 22.3. Zero Silent TLS Downgrades

When TLS handshakes fail, clients must fail closed with structured errors—never fall back silently to plaintext "to keep things running."

### 22.4. Encryption at Rest Is a Separate Layer

Volume and snapshot encryption protect physical media under specific threat models, not transport security or tenant isolation. Enforce both where required.

## 23. Proper Server Certificate Verification

Trusted TLS connections verify:

- Certificate chain anchors to an approved CA truststore.
- Server hostname matches Subject Alternative Names (SANs).
- Current time sits within certificate validity bounds.
- Signatures, TLS versions, and cipher suites satisfy policy.
- CA/truststore updates follow controlled deployment workflows.
- Where revocation checks are mandated, OCSP/CRL failure handling is defined explicitly.

### 23.1. Hostname Verification Is Mandatory

A validly CA-signed certificate issued for a different host is not the intended database server. Never disable hostname checks to work around misconfiguration.

### 23.2. Self-Signed / Internal CAs in the Lab

In a lab, create an internal CA and import its public cert into the test truststore. Never make the JVM trust all certificates "because it's an internal network."

### 23.3. Never Enable Trust-All

Custom `TrustManager`s accepting everything or `invalidHostNameAllowed(true)` negate server authentication and must be blocked in code reviews.

### 23.4. Certificate Expiration

Alert well ahead of expiry and rehearse overlapping certificate rotations in test environments rather than waiting for production outages.

## 24. Java: Configuring MongoDB TLS With Server Verification

Illustrative MongoDB Java Sync Driver configuration:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

public final class SecureMongoConnection {
    public static MongoClient connect() {
        // Credentials are provided via a separately managed,
        // least-privilege workload identity or secret provider.
        ConnectionString uri = new ConnectionString(
                "mongodb://db.internal.example:27017/?tls=true"
        );
        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(uri)
                .applyToSslSettings(ssl -> ssl.enabled(true)
                        .invalidHostNameAllowed(false))
                .build();
        return MongoClients.create(settings);
    }
}
~~~

This snippet illustrates TLS server validation only; it omits DB principal auth, truststore loading, timeouts, connection pooling, and secret retrieval, all of which must follow approved policies.

### 24.1. Manage Truststores Externally

Supply trust material via runtime configuration or managed `SSLContext`. Never hardcode private keys or truststore passwords in source control.

### 24.2. Connecting Succeeds Does Not Prove Full Security

After TLS succeeds, the client must authenticate as a least-privilege identity scoped to allowed collections/tenants. Test TLS and authorization separately.

### 24.3. Bound Retries and Never Log Sensitive URIs

Do not retry bad certificates endlessly or print URIs holding passwords. Invalid certs and hostname mismatches are configuration/security alerts, not transient retries.

### 24.4. Pin Driver Versions

TLS defaults vary by driver version, connection string, and cloud provider; record exact versions and verify active settings in the lab.

## 25. Inspecting TLS With Diagnostic Tools

Against an authorized test endpoint, OpenSSL verifies handshake and hostname checks:

~~~bash
openssl s_client \
  -connect db.internal.example:27017 \
  -servername db.internal.example \
  -verify_hostname db.internal.example \
  -verify_return_error
~~~

### 25.1. Connection Check Only, Not Database Login

This inspects certificates and chains; it proves nothing about DB permissions or tenant isolation.

### 25.2. SNI

`-servername` sends Server Name Indication for virtual hosts and managed proxies and must match the expected authorized hostname.

### 25.3. Certificate Chains

If the signing CA is absent from OpenSSL's truststore, the test fails even if your JVM holds a custom truststore. Explicitly note the trust anchor used rather than disabling verification to "make it green."

### 25.4. Inspect the Right Hop

Gateway TLS health does not replace testing the API → DB link. Inspect each boundary when using proxies or sidecars.

### 25.5. Keep Credentials Out of Shell History

Never pass passwords/tokens on CLI arguments or copy private keys onto developer laptops to debug certs. Use managed secret workflows.

## 26. Negative TLS Tests: Rejecting Untrusted Connections

| Test | Lab setup | Expected outcome |
|---|---|---|
| Untrusted CA | Server cert signed by unknown CA | Handshake rejected |
| Hostname mismatch | Connect using name absent from SAN | Handshake rejected |
| Expired certificate | Server presents expired cert | Handshake rejected |
| TLS disabled | Server speaks plaintext only | Client refuses downgrade |
| Revoked cert | Tested under active revocation policy | Enforces defined policy |
| Wrong client cert | mTLS server rejects untrusted client | Connection denied |
| Certificate rotation | Valid overlapping trust / new cert | New connections succeed without bypass |

### 26.1. Never Use Production Certificates for Failure Drills

Generate isolated test CAs and certs. Never revoke or expire live production certificates just to test client handling.

### 26.2. Prove Fail-Closed Behavior

A test passes when the client refuses untrusted endpoints cleanly and **never falls back to plaintext**—not when it logs a warning and connects anyway.

### 26.3. Never Log Key Material

Record endpoint class, fingerprint/expiry/error reason per policy; never log private keys or raw credentialed URIs.

## 27. mTLS and Client Identity

mTLS means the server also verifies the client's certificate—valuable for service-to-service and database connections where supported.

### 27.1. mTLS Does Not Enforce Tenant Scoping Automatically

A workload with a valid client cert still reaches multiple tenants if given broad DB roles or queries lacking tenant predicates.

### 27.2. Certificate → Principal Mapping

When databases authenticate via client certs, map trusted SANs, subjects, or SPIFFE IDs cleanly to least-privilege DB roles—never blindly trust arbitrary common names as tenant IDs.

### 27.3. Rotating Keys and Certificates

Renew ahead of expiry, reload pools smoothly, revoke compromised certs cleanly, and test active pools holding old connections across rotation.

### 27.4. Key-File Permissions

Never bake private keys into container images or Git. Restrict filesystem permissions, memory exposure, backups, and mounted volumes.

## 28. Secrets: No Hardcoding, No Logging, No Sprawl

Sensitive secrets to protect:

~~~text
DB password / connection URI credentials
Cloud IAM credentials
JWT signing private key
TLS client private key
KMS key material
Redis authentication secret
Search admin token
Backup encryption keys
~~~

### 28.1. Retrieve Secrets From Dedicated Secret Systems

Prefer workload identities, short-lived tokens, or secret managers with rotation and audit logs. Even environment variables can surface in process dumps or debug logs.

### 28.2. Never Store Secrets Inside `TenantContext`

`TenantContext` holds verified actor/tenant/role metadata—not MongoDB passwords or IAM keys. Data adapters pull credentials from server-side providers.

### 28.3. Never Print Full Connection URIs

URIs containing embedded credentials leak if serialized in exceptions or startup logs. Sanitize logs strictly.

### 28.4. Secret Rotation

Ensure pools reload credentials gracefully across rotation windows, retire old credentials on schedule, measure transient rotation errors, and prevent falling back to revoked credentials.

### 28.5. Scope Secret-Manager Access

`orders-reader` should read only its reader secret—never admin DB passwords, payment secrets, or another service's keys.

## 29. Least Privilege Across Databases and Infrastructure

Example role matrix:

| Principal | Read | Write | Admin / DDL | Tenant scope |
|---|---|---|---|---|
| `orders-api-read` | Required collections/keys | None | None | App policy + DB constraints |
| `orders-api-write` | Required order reads | Bounded writes | None | App policy + DB constraints |
| `export-job-T17` | T17 export data only | Approved artifact sink | None | T17 |
| `migration-worker` | Approved migration scope | Per change plan | Temporary if required | Scoped job/approval |
| `database-operator` | Approved ops metadata | Task-specific | Controlled | Platform level |

### 29.1. Never Run Public APIs With Root/Admin DB Accounts

An injection bug or leaked admin secret exposes every tenant and cluster setting.

### 29.2. Read-Only Accounts Can Still Leak All Tenants

`SELECT` across an entire shared collection cannot mutate rows yet reads every tenant. Constrain access paths, network reachability, API enforcement, and fine-grained DB policies.

### 29.3. Break-Glass Access

Emergency admin elevation requires approval, short-lived credentials, documented justification, full auditing, and post-incident review—never default to it for cron jobs.

### 29.4. Temporary Elevation

Grant elevated DDL privileges strictly for scoped migration windows and revoke automatically afterward.

## 30. Network Boundaries and Private Endpoints

### 30.1. Open Only Required Paths

Allow API services to reach only necessary DB, search, and cache endpoints. Databases must never sit on the public Internet for convenience.

### 30.2. Egress Controls

Limit outbound traffic from compromised workloads exclusively to approved dependencies, blocking admin planes and arbitrary exfiltration endpoints.

### 30.3. DNS and Hostnames

Keep DNS names, TLS SANs, and trust policies aligned across endpoint changes. Never swap in raw IPs and disable hostname verification.

### 30.4. Gateways and Service Meshes

Network policies, mTLS sidecars, and API authorization enforce complementary controls; verify identity propagation and sidecar-to-DB encryption end to end.

### 30.5. Network Isolation Alone Is Insufficient

An attacker compromising a workload inside a trusted subnet can still abuse over-privileged DB credentials. Combine TLS, least privilege, and tenant-scoped queries.

## 31. Access Test Scenarios and Expected Outcomes

| ID | Actor | Request | Expected |
|---|---|---|---|
| A01 | U17A / T17 admin | GET T17/O101 | 200, T17 data |
| A02 | U17B / T17 viewer | GET T17/O101 | 200, allowlisted fields only |
| A03 | U17B / T17 viewer | UPDATE T17/O101 | Deny, zero mutation |
| A04 | U17A / T17 admin | GET T18/O101 | Deny/Not Found, zero T18 data |
| A05 | U18A / T18 admin | GET T18/O101 | 200, T18 data |
| A06 | U17A / T17 admin | DELETE T18/O101 | Deny, T18 record intact |
| A07 | U17X disabled | GET T17/O101 | Deny |
| A08 | No token | GET T17/O101 | 401 |
| A09 | Invalid JWT signature | GET T17/O101 | 401 |
| A10 | Wrong token audience | GET T17/O101 | 401 |
| A11 | U17A / T17 admin | List orders | T17 only |
| A12 | U17A / T17 admin | Search + facets | T17 only |
| A13 | U17A / T17 admin | Export CSV | T17 only |
| A14 | U17A / T17 admin | Reuse T18 cursor | Rejected |
| A15 | `orders-reader` principal | Attempt DB DELETE | Denied by DB |
| A16 | TLS client | Wrong hostname | Handshake denied |
| A17 | TLS client | Untrusted CA | Handshake denied |

### 31.1. Status Codes Alone Are Not Proof

An endpoint returning 404 might still have fetched, logged, or cached a T18 record beforehand. Verify data flow, side effects, and audits.

### 31.2. Denied Calls Must Leave Data Untouched

After denied updates or deletes, read back the record using an authorized test principal to verify zero modification.

### 31.3. Prevent Resource Existence Enumeration

If policy hides unauthorized resources behind 404, ensure bodies and timing do not subtly reveal existence.

### 31.4. Users Spanning Multiple Tenants

When testing a user switching T17→T18, confirm membership grants T18 access and verify session/cache state never blends both tenants.

## 32. Seeding Colliding Test Fixtures

In a **test-only** MongoDB collection:

~~~javascript
db.orders.insertMany([
  {
    tenantId: "T17", orderId: "O101", status: "CONFIRMED",
    totalMinor: NumberLong("125000"), version: NumberLong("1")
  },
  {
    tenantId: "T18", orderId: "O101", status: "CANCELLED",
    totalMinor: NumberLong("777000"), version: NumberLong("1")
  },
  {
    tenantId: "T17", orderId: "O102", status: "DRAFT",
    totalMinor: NumberLong("35000"), version: NumberLong("1")
  }
])
~~~

### 32.1. Seed Strictly Test Databases

Never touch production; use isolated database names, restricted credentials, and ephemeral cleanup.

### 32.2. Distinct Values Expose Scope Bugs Clearly

T17/O101 has `totalMinor=125000` (`CONFIRMED`) while T18/O101 has `777000` (`CANCELLED`). Any cross-tenant read fails assertions visibly.

### 32.3. Namespace-Scoped Cleanup

Run `deleteMany({})` only inside ephemeral test collections—never copy reset commands into real environments.

### 32.4. Add Edge Cases

Include soft-deleted orders, legacy rows missing optional fields, colliding item IDs across tenants, identical timestamps, facets, and cache misses.

## 33. JUnit 5: Point Reads Must Match Tenant Scope

Assuming the test harness seeds an ephemeral collection:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.bson.Document;
import org.junit.jupiter.api.Test;

class OrderIsolationTest {
    private final OrderReader reader = testFixtureOrderReader();

    @Test
    void t17CannotReadT18VersionOfSameOrderId() {
        TenantContext t17 = new TenantContext(
                "U17A", "T17", Set.of("tenant-admin")
        );
        Document order = reader.findById(t17, "O101").orElseThrow();

        assertEquals("CONFIRMED", order.getString("status"));
        assertEquals(125000L, order.getLong("totalMinor"));
    }

    // Replace this stub with an isolated integration-test fixture.
    private static OrderReader testFixtureOrderReader() {
        throw new UnsupportedOperationException(
                "Inject a seeded test-only MongoDB collection here"
        );
    }
}
~~~

This is a **test skeleton**, not immediately runnable: replace the stub with an integration fixture/Testcontainers setup or dedicated test database. No tests were executed while authoring this guide.

### 33.1. Assert Field Values, Not Just `isPresent()`

Checking only for non-empty results passes even when T18/O101 leaks into a T17 query. Assert exact statuses and monetary amounts.

### 33.2. Test Both HTTP and Repository Layers

Repository tests catch missing DB predicates; HTTP integration tests verify token, membership, and URL spoofing protections.

### 33.3. Pin Versions

Pin JUnit, MongoDB Java driver, harness, and container image versions for repeatable runs.

## 34. JUnit: Viewers Cannot Mutate State

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class OrderWriteAuthorizationTest {
    private final OrderWriter writer = testFixtureOrderWriter();

    @Test
    void viewerCannotChangeOrderStatus() {
        TenantContext viewer = new TenantContext(
                "U17B", "T17", Set.of("viewer")
        );
        assertThrows(
                SecurityException.class,
                () -> writer.changeStatus(viewer, "O101", 1, "PAID")
        );
        // In a full integration test, also verify DB remains unchanged.
    }

    private static OrderWriter testFixtureOrderWriter() {
        throw new UnsupportedOperationException(
                "Inject a test-only order writer"
        );
    }
}
~~~

### 34.1. `assertThrows` Alone Is Not Enough

Verify the DB document, outbox, and cache stay unmodified—exceptions thrown after a mutation already ran fail security.

### 34.2. Test DELETE and Bulk Paths Explicitly

A safe `changeStatus()` does not prove `deleteById()`, `updateMany()`, or `exportAll()` enforce scoping.

### 34.3. Version Conflicts Differ From Access Denials

An authorized `tenant-admin` passing a stale `expectedVersion` triggers an optimistic concurrency rejection, not an authz denial.

## 35. HTTP Integration Test: Never Trust Self-Asserted Headers or Bodies

~~~http
GET /v1/tenants/T18/orders/O101 HTTP/1.1
Host: api.test.example
Authorization: Bearer <TEST_TOKEN_FOR_U17A_T17_ONLY>
X-Active-Tenant: T18
~~~

### 35.1. Use Synthetic Test Tokens

Never put real tokens in documentation or test logs. Use isolated test IdPs or workload identities.

### 35.2. Expected Outcome

Middleware validates the token, membership, and requested tenant. Since U17A lacks T18 access, reject **before hitting the DB** (returning 404 or 403 per API policy).

### 35.3. Mutate Bodies and Query Strings Too

On `POST`/`PUT`, keep `/tenants/T17` in the path while sending `"tenantId":"T18"` inside the JSON body. The service must reject mismatches or overwrite from trusted context.

### 35.4. Spoofed Roles

Client headers like `X-Role: tenant-admin` or body fields `"roles":["admin"]` must grant zero authority.

### 35.5. Revoked Memberships

Revoke U17X between two requests and verify enforcement meets revocation SLA even while the older JWT remains un-expired.

## 36. Testing Lists, Searches, and Aggregations for Zero Leaks

Given fixtures T17=`{O101,O102}` and T18=`{O101,O103}`:

~~~text
T17 list:
  expected orderIds = {O101,O102}

T17 search:
  expected hit tenantId = T17 only

T17 aggregate:
  count all orders = 2
  sum totalMinor = 160000
~~~

### 36.1. Verify Counts to Catch Aggregation Leaks

Returning two matching hits alongside a facet count of four exposes other tenants' totals. Check both hits and metadata.

### 36.2. Negative Cache Collision Test

T17/O101 must still return `125000` immediately after querying and caching T18/O101. Test both request orders (T17→T18 and T18→T17).

### 36.3. Pagination Token Binding

Take a continuation token from T17's list and submit it as T18; the API must reject it or return zero unauthorized rows. Test tampered bytes/signatures as well.

### 36.4. Ownership Inside Search Indexes

If the indexer omits `tenantId`, queries cannot isolate colliding `orderId`s cleanly. Fix the pipeline rather than guessing ownership downstream.

## 37. Testing Least-Privilege Service Accounts

Enforce two independent layers:

1. **Application:** viewer cannot update even though the service writer holds DB write privileges.
2. **Database:** reader principal cannot write regardless of application code bugs.

### 37.1. Ephemeral Test Roles

Provision test roles with explicit collection/keyspace/table scopes. Never edit production ACLs to run tests.

### 37.2. Verify Both Allowed and Denied DB Operations

Readers must succeed on `SELECT`/`GET` and fail on write/DDL; writers can run bounded updates yet fail on `DropDatabase`/`ChangeRole`.

### 37.3. Never Trust Role Names

A role named `reader` can still inherit write/admin grants. Inspect effective privileges rather than role labels.

### 37.4. Separate DDL Identities

Runtime APIs should rarely hold DDL privileges. Migrations use dedicated short-lived, approved identities.

## 38. Audit Logs: Evidence Without Leakage

~~~json
{
  "timestampUtc": "2026-11-14T08:00:00Z",
  "requestId": "req-test-019",
  "actorRef": "pseudonym-U17A",
  "tenantRef": "pseudonym-T17",
  "action": "READ_ORDER",
  "resourceType": "ORDER",
  "decision": "DENY",
  "reasonClass": "TENANT_NOT_AUTHORIZED",
  "policyVersion": "orders-authz-v3",
  "serviceVersion": "orders-api-test"
}
~~~

### 38.1. Never Log Raw Tokens or Passwords

Never serialize `Authorization` headers, cookies, credentialed DB URIs, or private keys into audit events.

### 38.2. Pseudonyms Are Not Full Anonymization

Stable pseudonyms can still link actor behavior; secure audit sinks with encryption, IAM, and retention limits.

### 38.3. Audit Integrity

Prevent application users from editing or deleting audit trails. Use append-only / tamper-evident storage—never treat raw local JSON logs as a security boundary.

### 38.4. Reason Classes

Public error responses can hide resource ownership, while access-controlled server audit logs capture detailed internal denial reasons.

## 39. Metrics and Alerting

Example application metrics:

~~~text
authn_denied_total{reason}
authz_denied_total{action,reason_class}
cross_tenant_access_attempt_total{service,action}
tenant_filter_guard_rejection_total{query_class}
db_access_denied_total{principal_class,operation}
tls_handshake_failure_total{reason_class,service}
certificate_expiry_seconds{endpoint_class}
secret_rotation_failure_total{service}
audit_write_failure_total{service}
cache_tenant_scope_violation_total{cache_class}
search_filter_missing_total{query_template}
~~~

### 39.1. Never Put Raw IDs in Metric Labels

`actorId` and `orderId` are high-cardinality and sensitive; stick to action, reason class, cohort, and controlled audit lookups.

### 39.2. Alert on Impact Severity

Even a single response containing T18 fields for a T17 caller is a critical security incident—never wait for a 1% error-rate threshold.

### 39.3. Distinguish Normal Denials From Probes

Expired tokens and scanning create frequent rejections; separate abuse patterns from legitimate user friction.

### 39.4. Classify TLS Failures

Separate untrusted CAs, hostname mismatches, expired certs, protocol errors, and network timeouts. Never "fix" them by disabling TLS.

## 40. CI Security Gates for NoSQL Changes

Every database change should pass:

1. Unit tests covering `TenantContext` and permission rules.
2. Integration tests verifying colliding IDs across tenants.
3. Negative tests for viewers, revoked users, wrong audiences, and bad signatures.
4. List, search, facet, export, cache, and CDC scoping tests.
5. Isolated effective-DB-permission verification tests.
6. Positive and negative TLS handshake tests.
7. Static/dependency scans flagging trust-all TLS, hardcoded secrets, and unscoped queries.
8. Log/artifact scans preventing raw secrets or PII exposure.
9. Migration reviews for indexes, ownership, and backup scope.
10. Staged policy rollout/rollback and monitoring checks.

### 40.1. Static Scans Alone Miss Paths

A repository holding a tenant predicate in method A can still drop it in aggregation B. Dynamic integration tests close that gap.

### 40.2. Automate Instead of Manual UI Click-Throughs

Manual UI clicks rarely exercise spoofed URLs, concurrent races, or invalid tokens. Encode invariants into CI suites.

### 40.3. Keep Labs Isolated From Production

Run privilege negative tests, cert expiry drills, and rotation in ephemeral/approved staging so CI never needs production admin rights.

## 41. Runbook: Response Returned Another Tenant's Data

Suppose U17A calls `GET /orders/O101` and sees T18's `totalMinor=777000`. Treat this immediately as a data-exposure incident, not a benign bug.

### Step 1 — Contain the Leak Path

Disable or roll back the affected route, canary, or feature flag per incident protocol. When temporarily blocking a read endpoint, avoid further exposure—never keep probing with live customer accounts.

### Step 2 — Preserve Evidence

Record `requestId`, code version, query template, actor/tenant references, DB audit events, timestamps, and recent deploys inside an access-restricted evidence store. Never paste customer payloads into group chats or public tickets.

### Step 3 — Scope the Breach

Determine whether the root cause sits in membership checks, repository predicates, compound indexes, cache keys, search queries, aggregations, or CDC pipelines. Identify exact affected tenants/records via audits rather than guessing from one screenshot.

### Step 4 — Access Controls and Credentials

If credential compromise is suspected, rotate and revoke immediately per incident policy. For tenant-filter bugs, inspect every other endpoint sharing that adapter.

### Step 5 — Fix and Regression-Test

Add colliding `T17/O101` and `T18/O101` fixtures covering point reads, lists, updates, deletes, caches, search, exports, aggregations, and background jobs.

### Step 6 — Controlled Recovery

Fulfill organizational/legal notification obligations if triggered; document timeline, owner, rollback plan, and post-fix verification.

## 42. Runbook: TLS Certificate or Hostname Verification Failure

A new deployment throws `SSLHandshakeException` connecting to the database.

### 42.1. Never Disable Validation to Unblock Startup

Never set trust-all or `invalidHostNameAllowed(true)`, which turns a misconfiguration into a man-in-the-middle vulnerability.

### 42.2. Diagnose the Failure Layer

Isolate DNS/endpoint names, SAN mismatches, missing intermediate CAs, expired certificates, protocol mismatches, mTLS client certs, or truststore errors.

### 42.3. Confirm the Expected Endpoint

Match the approved service-discovery hostname against certificate SANs. Update certificates/trust anchors via controlled change workflows when moving private endpoints or proxies.

### 42.4. Safe Recovery

Deploy fixed CA/truststore/cert rotations via staged rollouts with health checks and rollback—never downgrade to plaintext or unverified certs.

### 42.5. Record Evidence

Log endpoint class, failure category, cert expiry/fingerprint per policy, driver/JDK versions, and deployment timestamp—never private keys.

## 43. Runbook: Exposed or Over-Privileged Access Secrets

A scanner spots a database password inside build logs.

### 43.1. Treat the Secret as Compromised Immediately

Do not wait for proof of exploitation. Trigger incident protocol, lock down log/artifact permissions, and assess exposure scope.

### 43.2. Rotate and Revoke

Issue a least-privilege replacement credential, roll out the new secret cleanly, revoke the leaked credential, hunt lingering pools holding old connections, and track rotation errors.

### 43.3. Audit Data Access

Inspect unusual access windows, principals, endpoints, and commands—never rely solely on checking the secret's name.

### 43.4. Fix the Root Leak

Eliminate URI logging, debug env dumps, and embedded build secrets. Add automated redaction tests and static secret scanning.

### 43.5. Deleting a Log File Is Not Containment

Downloaded artifacts, caches, and log archives may retain copies. Treat rotation and audit across all storage lifetimes as mandatory.

## 44. Testing Tenant Isolation Across Async Jobs and CDC

~~~text
Order source (T17/O101)
   -> Outbox event (tenantId=T17, orderId=O101)
   -> Broker
   -> Search projection
   -> Cache invalidation
   -> Reporting consumer
~~~

### 44.1. Trusted Ownership at Event Source

Never let an untrusted client supply an event's `tenantId` unchecked. Producers must attach authoritative ownership from the canonical record.

### 44.2. Namespace Deduplication Keys

When `eventId`s retry or collide across tenants, scope inbox/dedup keys properly so T17 events never block valid T18 events or mutate T18 state.

### 44.3. Composite Projection Identity

Key search documents by `tenantId+orderId` or composite identity; keying solely by `orderId` causes colliding O101 updates to overwrite across tenants.

### 44.4. Repair and Replay Scopes

T17 backfills must never scan or overwrite T18. Broad recovery workers require explicit job scopes, approvals, and audit trails.

### 44.5. Negative Test

Emit a synthetic event carrying a spoofed `tenantId` mismatching the canonical record; verify the consumer rejects/quarantines it or rechecks the source instead of silently transferring ownership.

## 45. Backups, Exports, and Data Residency Are Access-Control Boundaries Too

### 45.1. Multi-Tenant Scope Inside Shared Backups

A shared DB snapshot holds multiple tenants. Restrict backup access strictly by RBAC—API tenant isolation never protects raw backup objects.

### 45.2. Encryption and Key Control

Encrypt backups and control KMS grants independently; storage read access without decrypt permissions limits exposure alongside strict IAM, auditing, and key rotation.

### 45.3. Selective Restores

To recover T17, restore into an isolated environment and extract strictly T17 records per policy—never overwrite shared production or leak T18 records.

### 45.4. Exports and Signed URLs

Scope report downloads with strict identity/time bounds rather than obscurity in filenames. A T17 user must never download a T18 report ID.

### 45.5. Data Residency

Where residency mandates pinning a tenant to a Region, verify replicas, search indexes, backups, logs, and support access—not only the primary DB.

## 46. Resource Isolation and Per-Tenant Limits

Multi-tenant security goes beyond confidentiality—one noisy neighbor can starve everyone else.

### 46.1. Hot Tenants

A tenant driving 100,000 QPS can cause hot partitions, pool exhaustion, or throttling. Enforce quotas, rate limits, balanced partitioning, and workload isolation.

### 46.2. Bound Bulk Queries

Cap page sizes, response bytes, query execution time, and scans so tenant admins cannot trigger unbounded full scans via the API.

### 46.3. Fair Scheduling

A multi-million-row export for T17 must not starve T18 traffic in a shared pool. Separate queues and resource budgets by workload class.

### 46.4. Controlled Noisy-Neighbor Load Tests

In staging, simulate a hot tenant within approved QPS/thread bounds and measure other tenants' p99 latency. Enforce kill switches and cost caps.

### 46.5. Observe via Tenant Cohorts

Monitor p95/p99 and throttling per tier/cohort with proper telemetry permissions, keeping raw tenant IDs out of public metric labels.

## 47. Cross-Region Replication and Access Permissions

### 47.1. Replicated Bytes ≠ Authorized Readers

T17 data replicated to Region B does not authorize every workload in Region B to read it. Regional IAM roles and residency rules still apply.

### 47.2. Global Tables / Active-Active

In multi-region write topologies, every write still needs tenant ownership and conflict handling; failover credentials in Region B must never bypass authz.

### 47.3. Failover Verification

After shifting traffic to another Region, test TLS endpoints/CAs/hostnames, DB roles, tenant filters, cache/search isolation, and audit sinks.

### 47.4. Out-of-Region Backups

Copying backups cross-region can violate data residency or sovereignty obligations; verify compliance policies before enabling replication.

## 48. Designing an Independent Test Oracle

Never validate security using the same potentially buggy code path as the oracle.

### 48.1. Point-Read Oracle

Seed fixtures with distinct tenant, `orderId`, status, and monetary amount values. Assert exact values, not just record counts.

### 48.2. Authorization Oracle

Derive expected matrix cells independently from business security specs rather than mirroring `hasRole()` conditions inside unit tests.

### 48.3. Search / Aggregation Oracle

Precompute fixture counts and sums separately and check tenant-scoped metadata alongside top hits.

### 48.4. Connection Oracle

Valid-CA endpoints must connect; bad CAs and mismatched hostnames must fail closed. Never rely solely on "client connected."

### 48.5. DB Privilege Oracle

Inspect effective database/IAM grants directly and execute negative write tests with the restricted identity rather than trusting role-name conventions.

## 49. Pre-Release Security Verification Checklist

### 49.1. Identity and Authorization

- [ ] JWT/session signatures, issuers, audiences, expirations, and revocation rules verified.
- [ ] Tenant selection validated against server-side membership.
- [ ] Per-action/resource permissions, deny-by-default, and revocation SLAs clear.
- [ ] Viewer, `tenant-admin`, `platform-admin`, and service principals properly separated.

### 49.2. NoSQL Data Isolation

- [ ] Point GET/CREATE/UPDATE/DELETE queries all enforce tenant scope.
- [ ] Compound uniqueness and indexes support tenant-scoped access paths.
- [ ] List, pagination, aggregations, lookups, scans, and exports never cross tenants.
- [ ] Search hits, facets, and cache keys enforce tenant ownership.
- [ ] CDC/outbox, replays, backups, and selective restores respect tenant bounds.

### 49.3. Connections and Credentials

- [ ] TLS verifies CA chains and hostnames with zero plaintext fallback.
- [ ] mTLS/client identities enforced where required, private keys protected.
- [ ] Secrets absent from code, container images, logs, and test artifacts.
- [ ] Least-privilege DB/service roles applied with DDL/admin separated.
- [ ] Rotation, certificate expiry, and negative handshake tests verified.

### 49.4. Testing and Operations

- [ ] Fixtures include colliding `T17/O101` and `T18/O101` records.
- [ ] Negative tests cover invalid/revoked tokens, wrong tenants, wrong roles, and tampered cursors.
- [ ] Denied mutations verified to leave DB/queues/caches untouched.
- [ ] Audit logs and metrics are safe, containing zero PII or secrets.
- [ ] Runbooks exist for cross-tenant leaks, TLS failures, and secret compromises.
- [ ] CI gates and rollback policies defined.

## 50. Sample Security Verification Report Template

~~~yaml
securityVerification:
  experimentId: nosql-tenant-security-lab-590
  environment: isolated-test
  applicationVersion: orders-api-example
  databaseVersion: exact-version-recorded-separately
  policyVersion: tenant-authz-v3
  runTimeUtc: 2026-11-14T08:00:00Z
  scenarioCounts:
    allowed: 0        # fill from actual run
    denied: 0         # fill from actual run
    unexpected: 0     # fill from actual run
  evidence:
    - fixture-ref
    - test-result-ref
    - sanitized-audit-ref
    - tls-validation-ref
    - effective-db-permissions-ref
  outstanding:
    - verify-background-export-scope
  outcome: NOT_RUN
~~~

### 50.1. Never Pre-Fill `PASSED`

Zero counters and `NOT_RUN` indicate tests have not executed yet. Change to `PASSED` only with completed runs and stored evidence.

### 50.2. Record Versions and Environments

Behavior shifts across IdP policies, drivers, and database upgrades; always log exact tested versions and configs.

### 50.3. Keep Outcomes Honest

`PASSED`, `FAILED`, `BLOCKED`, and `NOT_RUN` carry distinct meanings. Never mark skipped TLS negative tests as passed.

### 50.4. Keep Raw Secrets Out of Evidence

Link to sanitized artifacts and RBAC-protected audit stores rather than embedding tokens or passwords inside YAML reports.

### 50.5. Scope Every Claim

Passing a test cycle does not certify absolute security forever. It proves defined invariants held for specific versions, workloads, and environments—reverify whenever code, identity, or schemas change.

## 51. Exercise 1 — Build a Multi-Tenant Test Environment

Tenants T17 and T18 both use `orderId=O101` with different monetary amounts and statuses.

1. Write MongoDB fixture inserts covering at least four orders, two users, and two roles.
2. Create the proper compound unique index on `tenantId+orderId`.
3. Explain why a global unique index on `orderId` breaks business semantics.
4. Design isolated test credentials lacking production permissions.
5. State exact expected values for point reads `T17/O101` and `T18/O101`.
6. Propose safe test cleanup that cannot touch other environments.
7. Select at least three mandatory negative tests before implementation.

## 52. Exercise 2 — Catching IDOR via Colliding Order IDs

A service contains:

~~~java
Document findOrder(String orderId) {
    return orders.find(eq("orderId", orderId)).first();
}
~~~

1. What vulnerability class is this on a shared collection?
2. What can happen when a T17 user requests O101?
3. Fix the method signature to require a trusted `TenantContext`.
4. Fix the query predicate (`tenantId+orderId`) and projection allowlist.
5. Write an integration test proving T17 never receives T18's `totalMinor`.
6. If the API returns 404 instead of 403 for unauthorized orders, how should response status and internal audits differ?
7. Why is checking that the UI hides T18/O101 insufficient?

## 53. Exercise 3 — Tenant and Role Spoofing Over HTTP

User U17A is authorized solely for T17. A client sends:

~~~http
PUT /v1/tenants/T18/orders/O101 HTTP/1.1
Host: api.test.example
Authorization: Bearer <TOKEN_FOR_U17A_T17>
X-Active-Tenant: T18
X-Role: platform-admin
Content-Type: application/json

{"tenantId":"T18","status":"PAID"}
~~~

1. Which fields are entirely client-controlled?
2. What validations must execute before any repository call?
3. Where must the trusted `TenantContext` originate?
4. When the token signature is valid yet T18 membership is absent, what should happen?
5. When `body.tenantId` disagrees with the URL, should you reject or overwrite?
6. How do you assert `T18/O101` was not mutated?
7. Why does a valid token never confer `platform-admin` on its own?

## 54. Exercise 4 — Viewers vs. Tenant Admins

U17B is a `viewer`; U17A is a `tenant-admin`. The service exposes GET, UPDATE, DELETE, and EXPORT.

1. Define an action-based authorization policy for all four endpoints.
2. When a viewer sends a crafted `PUT`, what must middleware and repositories do?
3. If `tenant-admin` may update but not delete, how do you avoid "admin means allow everything" logic?
4. How would you test unintended role inheritance bugs?
5. How should platform break-glass roles stay separated from `tenant-admin`?
6. If U17B's membership is revoked while their JWT remains valid, what revocation policy must be tested?
7. Design a safe audit event for a `DENY` outcome.

## 55. Exercise 5 — Updates Missing a Tenant Filter

A writer executes:

~~~java
orders.updateOne(
    eq("orderId", request.orderId()),
    set("status", request.status())
);
~~~

1. When two tenants share O101, which document could this update hit?
2. Fix the filter using `TenantContext` and `expectedVersion`.
3. When `modifiedCount=0`, list all possible root causes.
4. Why does `upsert=true` make missing or wrong tenant fields even more dangerous?
5. Design a test confirming failed updates leave T18's document untouched.
6. Which unique index/constraint reinforces this invariant?
7. Why does optimistic locking not replace authorization?

## 56. Exercise 6 — Aggregations Leaking Cross-Tenant Totals

Orders: T17 holds two records totaling 160000; T18 holds two records totaling 869000. A report returns valid T17 top hits yet computes global counts over four records.

1. Is this a data leak even without showing T18 order details?
2. Write a MongoDB pipeline enforcing tenant filtering before `$group`.
3. When joining `order_items` via `$lookup`, which join keys are mandatory?
4. What can an unscoped `$unionWith` leak?
5. How do you test exact expected counts and sums for T17?
6. What risks arise if clients can submit arbitrary raw aggregation stages?
7. Propose allowlisted query templates paired with a read-only DB role.

## 57. Exercise 7 — Cache Collisions Across Tenants

Redis code computes:

~~~text
cacheKey = "order:" + orderId
~~~

T17/O101 is cached first, then T18/O101 is requested.

1. What payload can T18 receive?
2. Design a tenant-scoped, version/schema-aware cache key pattern.
3. Should cache lookup run before or after authorization?
4. When a multi-tenant user switches active workspace, which caches must isolate or invalidate?
5. Do read-only Redis ACLs enforce logical tenant ownership by themselves?
6. Write ordering tests covering both T17→T18 and T18→T17 request sequences.
7. During cache-aside rebuilds from the DB, how do you prevent cross-tenant poisoning?

## 58. Exercise 8 — Accurate Search Hits With Leaking Facets

A search service executes a T17 query filtering hits properly while leaving aggregations unfiltered.

1. What sensitive information can leak via facets or document counts?
2. Where inside the search DSL must the tenant filter be placed?
3. How should the system behave if indexed documents lack `tenantId`?
4. Can you assume every OpenSearch/Elasticsearch deployment provides DLS out of the box?
5. Design a test using T17/O101 and T18/O101 asserting both hits and aggregate counts.
6. When using filtered aliases, who should be authorized to create or modify aliases?
7. What ownership fields must CDC events carry to prevent cross-tenant overwrites?

## 59. Exercise 9 — TLS Certificate Hostname Mismatch

A Java client connects to `db-internal.example.test`, while the server cert SAN lists only `db-prod.example.test`.

1. Should the TLS handshake pass or fail?
2. Why is a valid CA signature alone insufficient?
3. What security vulnerability arises if a developer enables `invalidHostNameAllowed(true)`?
4. What is the compliant fix across hostname, endpoint, and certificate SANs?
5. How do you test this in a lab using an isolated test CA/SAN?
6. What metrics and incident evidence should be recorded without leaking keys?
7. Why does HTTPS at the API gateway not prove the DB link is secure?

## 60. Exercise 10 — mTLS and Secret Rotation

Service A uses client-cert mTLS to the NoSQL endpoint, and the cert expires in five days. Meanwhile, a DB password was committed in a config file.

1. Outline the rotation workflow for both the certificate and password.
2. Who should be permitted to retrieve the new private key and trust anchor?
3. How should connection pools handle existing open connections during rotation?
4. Why is merely deleting the password from Git insufficient?
5. Test expired, revoked, and untrusted client certs in staging.
6. How do you log `secretRef`/`keyVersion` safely instead of secret values?
7. What least-privilege permissions should the rotated service principal hold?

## 61. Exercise 11 — DynamoDB IAM and Key Design

An `Orders` table uses:

~~~text
PK = TENANT#T17
SK = ORDER#O101
GSI1PK = STATUS#CONFIRMED
GSI1SK = ORDER#O101
~~~

The service runs with a principal tagged `tenant=T17`.

1. What flaw does `GSI1PK` have for tenant-scoped queries?
2. Propose a GSI key incorporating both tenant and status.
3. Explain how IAM conditions like `dynamodb:LeadingKeys` add defense in depth within supported limits.
4. When queries hit the GSI, do base-table policies suffice or must index resources/keys also be evaluated?
5. Why must principal/session tags come strictly from trusted identity assertions?
6. What risk remains if the service role still permits table-wide `Scan`?
7. Test forcing `PK=TENANT#T18` with a T17 principal—what must happen to responses, audits, and data?

## 62. Exercise 12 — Cassandra Roles on Shared Tables

A Cassandra keyspace holds `orders_by_tenant` partitioned by `(tenant_id, month)`. The service account has table-wide `SELECT`.

1. Do CQL roles automatically filter `tenant_id` per row?
2. Why are partition keys not a complete security boundary?
3. If strict per-tenant DB-level isolation is required, what architectures exist?
4. Compare trade-offs of keyspace-per-tenant vs. shared tables.
5. Should an HTTP `tenant-admin` ever hold CQL admin privileges?
6. Test a job forgetting `tenant_id` and identify which layer rejects it.
7. When SSTable backups contain all tenants, does API authorization cover those files?

## 63. Exercise 13 — Redis ACLs Do Not Replace Tenant Logic

An app shares one Redis cluster; a `viewer` API role should only read cached orders.

1. Design tenant-prefixed cache keys.
2. If a Redis reader credential grants `+@read` over `*` keys, what exposure remains?
3. How far can Redis key-pattern ACLs restrict access, and why is app authorization still mandatory?
4. When a service needs `SET` for cache-aside, how do you bound write access cleanly?
5. Test a T17 user attempting to fetch a T18 key through a debug endpoint.
6. When membership is revoked, how must cached access controls invalidate?
7. Should public endpoints ever pass raw Redis commands? Why not?

## 64. Exercise 14 — Background Exporters and Revoked Access

U17A kicks off a T17 orders export. Thirty minutes later when the job runs under a service admin credential, U17A's membership has already been revoked.

1. Should export permissions be verified at enqueue time, execution time, or both?
2. Design a job envelope holding `tenantId`, `actorRef`, `purpose`, `policyVersion`, and `expiry` without embedding long-lived access tokens.
3. What must the worker do when authorization has since been revoked?
4. If the export scans a shared table, how is query scope constrained?
5. Output files land in object storage; how should signed URLs and object IAM be scoped?
6. How do you shrink the blast radius if the worker previously held platform admin rights?
7. Write a test proving the T17 worker never writes T18/O101 into the export artifact.

## 65. Exercise 15 — Selective Restore From Multi-Tenant Backups

A shared `Orders` snapshot holds T17 and T18. T17 lost several orders and requests a restore.

1. Why must you not restore the entire snapshot onto live production and declare T17 fixed?
2. What IAM, TLS, and KMS controls must the isolated restore environment enforce?
3. When extracting T17 rows, how do you verify composite keys, indexes, and ownership?
4. How should approvals and audits govern operators accessing the full multi-tenant snapshot?
5. What residency checks apply if the snapshot sits in an unapproved Region?
6. After selective restore, what reconciliation do search, caches, and CDC projections need?
7. What evidence proves zero T18 records were exported or overwritten?

## 66. Exercise 16 — Valid JWTs After Membership Revocation

U17X holds a JWT valid for another 45 minutes yet was just removed from T17.

1. Does a valid signature and future expiry prove ongoing permission to read T17?
2. If security policy mandates revocation within 5 minutes, what controls are required?
3. Compare server-side membership revalidation, short-lived tokens, and versioned membership caches.
4. What latency and availability trade-offs accompany token introspection or revocation lists?
5. When the identity service is unreachable, when must the system fail closed per policy?
6. Write an automated test revoking membership between two API calls using a fake clock.
7. If the service logs the full JWT upon denial, what separate security incident does that trigger?

## 67. Exercise 17 — Leaked Credentials and Broad DB Roles

An `orders-api` MongoDB connection string with username/password surfaces in CI logs. That DB user holds read/write across the whole database, including audit collections.

1. What impact can occur if an external actor replays that credential?
2. What must the incident runbook do before and after secret rotation?
3. How do you confirm old logs, container images, and backups no longer leak the credential?
4. Design least-privilege `reader`, `writer`, `migration`, and `operator` identities.
5. What is the blast radius when one credential is shared across five tenants?
6. Post-rotation, where could lingering pools or old pods keep using the stale secret?
7. Prove `orders-api` cannot execute DDL or tamper with audit collections using a safe negative test.

## 68. Exercise 18 — Cross-Region Failover

Primary database Region A goes down; APIs fail over to Region B, which uses different certificates/hostnames, IAM roles, and search indexes.

1. What TLS endpoint checks must pass in Region B?
2. Can hostname verification ever be disabled during an urgent failover?
3. Do data residency policies allow reading Region B backups or search indexes?
4. Which tenant-isolation tests should run post-failover?
5. If Region B's search index holds T17 docs missing `tenantId`, how should the app react?
6. How can HTTP retries or redirects accidentally leak `Authorization` headers to unintended endpoints?
7. Design a safe canary and rollback plan for regional failover.

## 69. Exercise 19 — One Tenant Starving Another

Tenant T17 sends 100,000 queries/sec while T18 sends 100 queries/sec on shared DB pools, query budgets, and search clusters.

1. Is this purely a performance bug or an isolation/availability issue as well?
2. How do you enforce QPS, concurrency, and payload-size limits per tenant?
3. If T17 issues broad table scans, how do you stop them before hitting the database?
4. How should connection pools or worker queues be partitioned?
5. During load shedding, how do you protect T18's SLOs?
6. Design metrics and abort triggers without exposing raw tenant IDs.
7. If limits choke a large enterprise tenant, how should contract exemptions be governed?

## 70. Exercise 20 — End-to-End Verification Plan for a Java NoSQL SaaS

You lead security verification for:

~~~text
Java API + OIDC identity
MongoDB shared orders collection
DynamoDB idempotency ledger
Redis tenant-aware cache
OpenSearch orders index
Kafka/CDC projection
TLS for API and storage connections
Cloud secret manager + encrypted backups
~~~

Design an end-to-end verification plan:

1. Build fixtures with at least three tenants, viewer/admin users, a revoked user, and colliding `orderId`s.
2. Map trust boundaries from JWT tokens through MongoDB, caches, search, brokers, exports, and backups.
3. Define the trusted `TenantContext` contract and membership/role policies.
4. Select MongoDB indexes and query predicates for GET, LIST, UPDATE, DELETE, and AGGREGATE.
5. Design DynamoDB idempotency keys immune to cross-tenant collisions and blocks.
6. Design tenant-scoped Redis keys and search document identities.
7. Write HTTP/API negative tests for spoofed `tenantId` in paths/headers/bodies, invalid issuers/audiences, fake roles, and revoked access.
8. Test tenant binding across pagination cursors and search facets.
9. Test export jobs, CDC backfills, replays, tombstones/deletes, and selective backup restores.
10. Test effective database, IAM, and Redis ACL privileges for readers, writers, and operators in isolation.
11. Stand up lab CAs/certs testing valid TLS alongside untrusted CA, hostname mismatch, and expired certs.
12. Design mTLS/secret rotation with safe rollback and zero secrets in Git.
13. Emit audit events and telemetry using pseudonymous actor/tenant references and retention controls.
14. Verify denied operations produce zero mutations or side effects.
15. Execute noisy-neighbor load tests bounded by quotas, cost caps, and stop triggers.
16. Report `PASSED`/`FAILED`/`BLOCKED`/`NOT_RUN` outcomes linked to sanitized evidence refs.
17. Write runbooks for cross-tenant leaks, TLS failures, and compromised credentials.
18. Define CI security gates for schema, query, SDK, and identity policy changes.
19. Clearly separate proven controls from remaining untested gaps.
20. Define release-blocking criteria: which violations must block deployment regardless of how rare they appear?

## 71. Summary: Multi-Tenant NoSQL Security Must Be Verified From Identity Down to Every Record

Verifying access control, tenant isolation, and protected connections cannot be reduced to ticking "TLS enabled" or "JWT validated." It is a chain of invariants enforced continuously across APIs, repositories, databases, caches, indexes, event pipelines, and operational tooling.

Principles to remember:

1. **Authentication differs from authorization.** A valid token does not open every tenant, object, or action.
2. **Trust `TenantContext` via server verification.** Verify identity and membership server-side; treat request headers/bodies strictly as unverified inputs.
3. **Scope RBAC and ABAC.** A T17 `tenant-admin` holds zero authority in T18 or at platform level.
4. **Deny by default.** Undeclared actions stay forbidden—check background jobs, exports, and debug endpoints alongside public routes.
5. **Every access path must enforce tenant ownership.** Point reads, updates, deletes, bulk batches, aggregations, lookups, indexes, pagination, search facets, and backups all require protection.
6. **Composite keys and unique indexes mirror scope.** T17/O101 and T18/O101 must coexist cleanly without cross-reads or overwrites.
7. **Database privileges add defense in depth.** Application roles and DB principals solve different layers; un-scoped read-only roles can still expose every tenant.
8. **Partitioning does not equal security policy.** Tenant-prefixed partition keys aid query patterns, not access blocking against broad DB roles.
9. **TLS validates server identity.** Verify CA chains, SAN hostnames, expiry, and protocols—never use trust-all or plaintext fallback.
10. **Credentials and mTLS have lifecycles.** Rotate certs/secrets, guard private keys, revoke leaked identities, and sanitize logs.
11. **Runtime least privilege.** Readers, writers, migrations, operators, and break-glass identities need distinct scopes, approvals, and lifetimes.
12. **Isolate derived stores too.** Caches, search indexes, CDC, outboxes, analytics, and exports leak even when canonical DB queries are airtight.
13. **Guard backups and restores independently.** Shared snapshots hold all tenants; selective restores must remain isolated and verified.
14. **Operational paths and Regions belong in the threat model.** Failover, recovery, secret managers, support access, and residency matter.
15. **Verify both confidentiality and integrity.** Blocking unauthorized reads is half the job; denied UPDATE/DELETE calls must prove T18 stayed intact.
16. **Seed intentional collisions in tests.** Two tenants sharing O101 with distinct amounts catch missing filters reliably.
17. **Test APIs, repositories, and DB grants.** Go past UI checks and HTTP codes to assert stored state, side effects, policies, and real DB roles.
18. **Never turn telemetry into a leak.** Redact secrets/PII, cap label cardinality, and secure audit artifacts.
19. **Back every failure mode with a runbook.** Cross-tenant exposure, TLS failures, and leaked secrets demand crisp containment and recovery steps.
20. **One green test run is not eternal immunity.** Record engine/driver/policy versions, scope, evidence, and untested gaps—and re-verify whenever code, identity, or schemas change.

Before signing off any multi-tenant NoSQL deployment as ready, ask yourself:

> **"If an authentic T17 user attempts to read or modify T18's records across every API endpoint, cache, search index, background job, export, and backup—while the system undergoes TLS errors or secret rotation—which independent layers reject them cleanly, and what concrete test evidence proves it?"**
