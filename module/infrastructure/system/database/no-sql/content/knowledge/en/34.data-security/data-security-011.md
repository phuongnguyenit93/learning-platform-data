# Tenant Isolation and Record/Query-Level Authorization Verification

## 1. Opening scenario: valid login yet reading another company's data

A SaaS platform built with Java and MongoDB stores orders for multiple enterprises. The application successfully validates the JWT and handles:

```http
GET /api/orders/O-1008
Authorization: Bearer <valid-token-of-tenant-A>
```

The repository runs:

```java
orders.find(eq("_id", orderId)).first();
```

If `O-1008` belongs to tenant B, this query can still return that order because the application's MongoDB connection account has read permission across the entire collection. This is **Broken Object Level Authorization (BOLA)/IDOR**: the user is authenticated and the database holds the record, yet the application fails to prove the caller is allowed to view that record.

Fixing it in the controller with a post-fetch check:

```java
Order order = repository.findById(orderId);
if (!order.getTenantId().equals(currentTenantId)) {
    throw new ForbiddenException();
}
```

may reduce some bugs, yet it still lets another tenant's data pass through multiple layers where it can be logged, cached, mapped, or processed before the check happens. A stronger design embeds **tenant scope directly in the source query**, alongside business-level authorization checks on the action and record.

Conceptual example:

```java
orders.find(and(
    eq("_id", orderId),
    eq("tenantId", verifiedTenantId)
)).first();
```

**Important warning:** a single `tenantId` filter does not automatically solve all security. Authorization also depends on tenant membership, roles, ownership, resource state, the operation being performed, data relationships, and side access paths such as caches, search indexes, exports, and background jobs.

This lesson explains how to design, implement, and **verify tenant isolation at the record and query level** in a multi-tenant NoSQL system, focusing on Java and real-world failure modes.

---

## 2. Learning objectives

After this lesson, you will be able to:

1. Distinguish identity authentication, business authorization, and tenant isolation.
2. Compare dedicated cluster/database/collection/table models with shared models.
3. Resolve the tenant from a **trusted identity context**, never trusting an arbitrary client-supplied `tenantId`.
4. Design data models with `tenantId`, keys, indexes, partition keys, and versions aligned to tenant boundaries.
5. Enforce tenant predicates across reads, writes, deletes, statistics, pagination, aggregations, and joins.
6. Combine **RBAC, ABAC, and resource-level authorization** under a deny-by-default principle.
7. Prevent BOLA/IDOR, NoSQL operator injection, mass assignment, and cross-tenant cache collisions.
8. Apply Java patterns for MongoDB, DynamoDB, Cassandra, Redis, and Search engines.
9. Recognize the limits of database-native ACLs/roles and where application-level enforcement is mandatory.
10. Test tenant isolation across positive/negative cases, concurrency, migrations, and async pipelines.
11. Design auditing, metrics, operational runbooks, and incident response when data exposure occurs.

## 3. What is a tenant? It is not synonymous with a user or a database account

A **tenant** is the unit of data/access isolation in a multi-tenant model—typically a company, organization, workspace, or SaaS customer.

```text
SaaS platform
  Tenant T-A: Company A
    User U1: admin
    User U2: viewer
  Tenant T-B: Company B
    User U3: admin
    User U4: editor
```

Identifiers to distinguish:

| Identifier | Meaning | Possible relationship |
| --- | --- | --- |
| `tenantId` | Organizational/data boundary | One tenant has many users |
| `userId` / `subject` | Human or workload identity | One user may belong to multiple tenants |
| `role` | Permission group within a scope | `admin` in A is not `admin` in B |
| `resourceId` | ID of an order/document | Can collide across tenants by design |
| `ownerId` | Owner within a tenant | Not always equal to `tenantId` |
| `servicePrincipal` | Backend identity connecting to the DB | May physically access multiple tenants |
| `operationId` | A business intent | Must be scoped by tenant when stored/deduplicated |
| `requestId`/`traceId` | Telemetry correlation | Not authorization evidence |

A person granted an admin role in Tenant A **does not automatically gain admin privileges in Tenant B**, even if both tenants live in the same database or the user logs in with the same email.

## 4. Three defense layers to distinguish

```mermaid
flowchart TD
    C["Client / API caller"] --> I["Authentication: identity"]
    I --> M["Membership: which tenant is selected?"]
    M --> P["Authorization policy: action + resource"]
    P --> R["Scoped repository/query"]
    R --> D[("NoSQL data")]
    D --> O["Authorized projection/response"]
```

**Authentication (AuthN):** Verifies identity and session/token validity.

**Authorization (AuthZ):** Decides which `subject` may perform which `action` on which `resource` in which `tenant` and context.

**Data isolation:** Ensures storage mechanisms and access paths never return or modify another tenant's data, even if a developer omits a query predicate or a service holds overly broad database privileges.

These three layers complement rather than replace one another. Database RBAC may allow a service account to read the `orders` collection; the business service must still control which specific records each user may view.

## 5. Asking the right security questions: Who? Doing what? On what? When?

An authorization decision can be represented as:

```text
Subject:      user U17
Tenant:       T-A (verified membership)
Action:       orders.read
Resource:     order O1008 belonging to T-A
Context:      session still valid; not locked
Decision:     ALLOW/DENY
```

Or:

```text
Subject:      user U17
Tenant:       T-A
Action:       orders.delete
Resource:     order O1008, state=PAID
Context:      role=viewer
Decision:     DENY
```

Key components:

- **PEP – Policy Enforcement Point:** Where the decision is enforced (e.g., service, repository, or gateway).
- **PDP – Policy Decision Point:** The function or service that evaluates policy.
- **PIP – Policy Information Point:** The source of roles, memberships, owners, and resource states.

You do not need a heavy policy engine for every project. However, you must know **where authorization is checked and what data it relies on**.

## 6. Threat model for multi-tenant NoSQL

Scenarios to defend against:

1. User A guesses B's order ID and calls the API directly.
2. Client alters `tenantId` in the request body, header, or query string.
3. A list/filter API omits the tenant predicate.
4. An aggregation `$lookup` joins into another tenant.
5. A cache key uses only `orderId`, colliding across tenants.
6. An Elasticsearch query or vector search returns documents from the wrong tenant.
7. A bulk update/delete lacks scoping and mutates the entire collection.
8. A background consumer processes an event payload with a spoofed tenant.
9. A mixed export/report/backup is downloaded by an unauthorized tenant.
10. Cached role mappings remain stale after a user is removed from a workspace.
11. A restore or migration assigns records to the wrong tenant.
12. An SDK uses overly broad service credentials with no DB-layer defense.
13. Logs or traces accidentally capture tenant B data inside a tenant A request.
14. A pagination cursor issued to tenant B is replayed under tenant A.
15. IDOR via a presigned download link or an improperly scoped object storage key.

Passing a single happy-path `GET /orders` test does not prove that all of these paths are protected.

## 7. Choosing a data isolation model

| Model | Example | Pros | Limitations |
| --- | --- | --- | --- |
| **Dedicated cluster/account per tenant** | One deployment per tenant | Strong resource isolation, easier custom policies | High cost and orchestration overhead |
| **Dedicated database/keyspace** | One MongoDB database or Cassandra keyspace per tenant | Easier per-scope permissions and backups | Growing object count, complex schema management |
| **Dedicated collection/table/index** | `orders_tenant_A` | Clear logical separation on some engines | Metadata/index explosion, onboarding/migration friction |
| **Shared collection/table with tenant key** | `orders{tenantId,...}` | Efficient infrastructure usage, scales to many tenants | Every query and mutation must be scoped properly |
| **Hybrid** | Large tenants dedicated, small tenants shared | Tunes isolation/cost per tier | Data placement and migration require strict discipline |

### 7.1. No single model fits every SaaS

Choose based on:

- Tenant count and growth rate.
- Legal and contractual isolation requirements.
- Cost and billing model.
- Data residency rules.
- Size of the largest tenant.
- Manageability of schemas, indexes, and backups.
- Workload profile and noisy-neighbor risk.
- Query engine features and per-resource limits.
- Per-tenant encryption / KMS key requirements.
- Per-tenant recovery and deletion capabilities.

### 7.2. One collection per tenant is not always simpler

With 100,000 tenants, creating a collection and index set per tenant can exceed engine metadata and management limits. The burden grows even faster with change streams, schema migrations, and per-collection backups.

### 7.3. Shared tables are not inherently insecure

A shared table can be strongly protected if every access path uses a trusted tenant scope, DB constraints, conditional writes, and thorough testing. Still, a `tenantId` field alone should never be treated as a complete security boundary.

## 8. Physical, logical, and cryptographic boundaries

Three distinct forms of isolation:

- **Physical/resource:** tenants reside on separate clusters, VPCs, accounts, or disks.
- **Logical:** application/DB policies and query constraints keep data confined to the right tenant.
- **Cryptographic:** data is encrypted with keys managed per tenant or appropriate scope.

A separate KMS key per tenant helps manage key lifecycles, yet **it will not fix a query that returns the wrong tenant's ciphertext or plaintext** if the service itself is authorized to decrypt all keys.

Conversely, accurate tenant filters on a shared cluster can still suffer from noisy-neighbor interference. Specify clearly which kind of isolation your security contract requires.

## 9. The tenant ID source must be trusted

Dangerous example:

```http
GET /orders?tenantId=T-B
Authorization: Bearer token-of-user-T-A
```

If the controller uses `tenantId=T-B` directly as the query scope, the caller can switch access boundaries at will.

### 9.1. Trust chain

```text
Signed token/session
  -> Validate signature, issuer, audience, expiry, not-before
  -> Resolve authenticated subject
  -> Verify active membership in selected tenant
  -> Determine roles/permissions in that tenant
  -> Construct immutable TenantContext
  -> Use context for every data operation
```

An `X-Tenant-ID` header can only serve as the **requested tenant selection**, never as proof that the user belongs to that tenant. It must be checked against verified membership.

### 9.2. Is having the API gateway attach a tenant header enough?

Only under a threat model with clear trust boundaries: the gateway authenticates callers, strips spoofed client headers, secures downstream connections, and backends cannot be reached bypassing the gateway. Defense-in-depth still favors validating context/claims inside critical services.

### 9.3. Users belonging to multiple tenants

User U1 belonging to both A and B can switch active workspaces. The token or server-side session must represent **verified membership** rather than assuming that because the user has access to A, any request is valid for A.

## 10. Immutable `TenantContext` pattern in Java

```java
import java.util.Objects;
import java.util.Set;

public record TenantContext(
        String tenantId,
        String subjectId,
        Set<String> permissions
) {
    public TenantContext {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("No tenant");
        }
        Objects.requireNonNull(subjectId);
        permissions = Set.copyOf(
            Objects.requireNonNull(permissions)
        );
    }

    public void require(String permission) {
        if (!permissions.contains(permission)) {
            throw new SecurityException("Access denied");
        }
    }
}
```

**Important:** this constructor only checks syntax and immutability; it **does not verify JWT signatures or membership**. Only the trusted authentication/authorization layer may construct `TenantContext`.

### 10.1. Avoid accepting a client-supplied context as JSON

Wrong:

```java
public List<Order> listOrders(TenantContext body) {
    return repository.findByTenant(body.tenantId());
}
```

Because the client can populate `tenantId` and `permissions` itself. Derive the context from the verified security principal, and keep the JSON request limited to allowed business parameters.

### 10.2. Never use a static global tenant variable

In a Java server handling concurrent requests, `static String currentTenant` will overwrite across threads. Use request-scoped context or framework-supported propagation.

## 11. RBAC, ABAC, and record-level authorization

**RBAC:** decisions based on roles, e.g., `ORDER_VIEWER`, `ORDER_EDITOR`.

**ABAC:** decisions based on attributes, e.g., `tenantId`, `ownerId`, `departmentId`, `status`, `region`, `projectId`.

**Resource-level authorization:** checking permission against a specific resource instance, not merely the resource type.

Example:

```text
Role = ORDER_EDITOR
Tenant = T-A
Action = orders.update
Resource tenant = T-A
Resource state = DRAFT
Owner = current user OR has permission EDIT_ALL_ORDERS
```

Someone holding `orders.update` in a tenant can still be denied permission to edit a finalized Order or one belonging to another team.

### 11.1. Deny-by-default

If membership is missing, the resource owner is unknown, the policy provider fails, or the context lacks a tenant, the protected operation must be **denied by default**.

### 11.2. Never equate hiding a UI button with security

Hiding a Delete button in the UI does not make `DELETE /orders/{id}` safe. The server must enforce action/resource checks on every operation.

## 12. Take tenant from identity, take resource from request

A helpful rule of thumb:

```text
Trusted:
  tenant = authenticatedSubject.activeTenant
  permissions = verifiedMembership.permissions

Untrusted:
  resourceId = URL path
  filter = query parameters
  sort = user input
  update payload = request body
```

You can use client-supplied `resourceId` to **look up within the tenant boundary**, never to authorize access.

```text
SELECT-equivalent:
  tenantId = trustedTenant
  AND orderId = userProvidedOrderId
```

If nothing matches, APIs commonly return `404 Not Found` or another non-disclosing status per existence-hiding policy. Never return another tenant's record simply because `_id` matched.

## 13. Designing tenant-scoped identifiers

### 13.1. IDs may collide across tenants

```text
Tenant A: orderId = 0001
Tenant B: orderId = 0001
```

When uniqueness is only required within each tenant, use a composite unique key:

```text
(tenantId, orderId)
```

Do not require `orderId` to be globally unique unless the domain truly needs it.

### 13.2. Global UUIDs are still not an AuthZ mechanism

An unpredictable `ObjectId`/UUID reduces enumeration risk, yet once an ID leaks via email, logs, or shared links, an attacker can still query it. **Hard-to-guess IDs never replace tenant checks.**

### 13.3. Avoid namespace ambiguity

When constructing string keys like:

```text
tenantA:order:1
```

encode and validate components so a tenant ID containing separators or special characters cannot cause key collisions. Consider canonical tenant UUIDs, a single structured key builder, and collision tests.

## 14. Shared MongoDB collection schema design

Example document:

```json
{
  "_id": "O1001",
  "tenantId": "T-A",
  "ownerId": "U17",
  "status": "DRAFT",
  "amountMinor": 90000,
  "version": 5,
  "createdAt": "2026-11-14T09:00:00Z"
}
```

Suggested index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});
```

This index accelerates queries filtering by tenant and sorting by `createdAt`. Keep in mind that field order and query efficiency depend on cardinality, selectivity, and real access patterns.

### 14.1. Per-tenant unique business IDs

```javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true }
);
```

This constraint prevents duplicate `externalOrderId` values **within the same tenant** (review MongoDB unique index semantics for missing/null values, collation, and sharding for your version and schema).

### 14.2. A unique index does not automatically scope every query

The `{tenantId, externalOrderId}` index supports constraints and access paths. Yet a developer can still write `find({"externalOrderId":x})` without a tenant filter or expose an unscoped endpoint. **Query authorization and schema constraints are two separate layers.**

## 15. Java MongoDB: queries with tenant predicates

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Filters.*;

public final class OrderRepository {
    private final MongoCollection<Document> orders;

    public OrderRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public Document findOne(
            TenantContext context,
            String orderId) {

        context.require("orders.read");

        Bson scope = and(
            eq("tenantId", context.tenantId()),
            eq("_id", orderId)
        );

        return orders.find(scope).first();
    }
}
```

This example assumes the context was constructed by verified middleware and `_id` is a string. If `_id` is an `ObjectId`, apply proper type conversion and validation.

### 15.1. Why push the tenant predicate into the DB filter?

- Other tenants' data never leaves the database only to be discarded in app code.
- Reduces risk of mappers, caches, or logs touching unauthorized records.
- Uses indexes prefixed by the tenant key.
- Enables test assertions verifying that query predicates always carry tenant scope.

### 15.2. Fine-grained permissions are still required

If only users in the same department may read an Order, add `departmentId` to the filter or enforce the matching policy check. `tenantId` is a **mandatory prerequisite**, not sufficient by itself for every use case.

## 16. Java MongoDB: updates with tenant, ownership, and state checks

Updates should avoid non-atomic two-step patterns:

```text
1. find order and check role
2. concurrent request changes owner/status
3. update by orderId alone
```

Instead, for a **single document**, combine all invariants into one atomic conditional update:

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

Bson filter = and(
    eq("_id", orderId),
    eq("tenantId", ctx.tenantId()),
    eq("ownerId", ctx.subjectId()),
    eq("status", "DRAFT"),
    eq("version", expectedVersion)
);

Bson update = combine(
    set("note", validatedNote),
    inc("version", 1)
);

var result = orders.updateOne(filter, update);
```

Interpretation:

- `matchedCount == 1`: a document matched the predicate; evaluate the acknowledged write result.
- `matchedCount == 0`: the document may not exist, belong to another tenant, lack owner authorization, no longer be `DRAFT`, or have a newer version.
- Never infer “record does not exist” from `matchedCount == 0` in a way that leaks state to unauthorized callers.

### 16.1. Protect mutations, not just reads

An update omitting `tenantId` can corrupt another tenant's record even when `GET` endpoints are airtight. Explicitly test `PATCH`, `PUT`, `DELETE`, `bulkWrite`, `upsert`, and `findOneAndUpdate`.

### 16.2. Upserts demand extra care

With `upsert=true`, ensure tenant/owner fields are **populated from the trusted context**, unique keys are properly scoped, and no path can insert into another tenant. Letting clients control upsert filters easily breaks isolation.

## 17. Mass assignment: clients must never set owner or tenant

Payload:

```json
{
  "name": "Test Order",
  "tenantId": "T-B",
  "ownerId": "U999",
  "status": "PAID",
  "isAdmin": true
}
```

If the application converts the raw JSON directly into a MongoDB update document, the client can alter ownership, state, or protected attributes.

### 17.1. Allowlist explicit fields

```java
public record UpdateOrderRequest(String note) {}
```

```java
Bson update = combine(
    set("note", validatedNote),
    inc("version", 1)
);
```

Exclude `tenantId`, `ownerId`, `createdBy`, `isAdmin`, and `paymentStatus` from general update DTOs. Sensitive fields must have dedicated actions, policies, and server-side validation.

### 17.2. Test with extra payload fields

Security tests should include `tenantId`, `ownerId`, `$set`, `__proto__`, and disallowed fields; the system must reject them or apply zero unintended changes. Exact behavior depends on the serializer and API contract, yet **out-of-schema input must never be trusted**.

## 18. NoSQL operator injection and query composition

An API must never do:

```java
// DANGEROUS: userProvidedFilter comes from client JSON
orders.find(userProvidedFilter);
```

An attacker can submit operator structures like `$or`, `$ne`, or nested expressions that alter query scope if raw query DSLs are accepted.

### 18.1. Attaching tenant predicates in the wrong order

Suppose the client filter is:

```json
{"$or":[{"status":"PAID"},{"tenantId":"T-B"}]}
```

If the server naively merges objects via `putAll`, the `$or` clause can still open up unauthorized data.

### 18.2. Safer composition

```java
Bson tenantScope = eq("tenantId", ctx.tenantId());

Bson allowedUserFilter = and(
    eq("status", validatedStatus),
    gte("createdAt", validatedFrom),
    lt("createdAt", validatedTo)
);

Bson finalFilter = and(tenantScope, allowedUserFilter);
```

**Do not accept raw BSON operators** when the endpoint only needs status, date, and sort parameters. If offering an advanced search DSL, build an allowlisted AST parser/validator and ensure the tenant predicate can never be negated by `OR`/`NOT`.

### 18.3. Do not filter only after reading

`find({}).into(list).stream().filter(tenantMatch)` can scan the entire collection, create heavy load, and pull unauthorized records into memory and logs. Enforce tenant predicates at the data access layer.

## 19. Aggregations and `$lookup`: a common tenant escape route

Consider a pipeline:

```javascript
[
  {$match: {tenantId: "T-A"}},
  {$lookup: {
    from: "order_items",
    localField: "_id",
    foreignField: "orderId",
    as: "items"
  }}
]
```

The initial `$match` does not guarantee that joined documents in `order_items` belong to the same tenant if `orderId` collides or is not globally unique.

### 19.1. Joins must scope both sides

A deliberate pattern:

```javascript
db.orders.aggregate([
  {$match: {tenantId: "T-A"}},
  {$lookup: {
    from: "order_items",
    let: {
      orderKey: "$_id",
      tenantKey: "$tenantId"
    },
    pipeline: [
      {$match: {$expr: {$and: [
        {$eq: ["$orderId", "$$orderKey"]},
        {$eq: ["$tenantId", "$$tenantKey"]}
      ]}}}
    ],
    as: "items"
  }}
]);
```

This is an illustrative pattern; verify index usage and `explain` plans against your engine version and dataset. **Both sides of a join must uphold the tenant invariant**, not only the first pipeline stage.

### 19.2. Other aggregation operators

Audit every stage:

- `$facet`: does every branch preserve tenant scope?
- `$unionWith`: is the unioned collection appropriately scoped?
- `$graphLookup`: can relationship edges traverse across tenants?
- `$group`/`$count`: do aggregated statistics leak another tenant?
- `$merge`/`$out`: could targets write into a shared namespace or another tenant?
- Map-reduce / aggregation jobs: which service principal executes them?

Having a `$match` at the top of a pipeline does not prove every subpipeline or side effect is isolated.

## 20. Pagination and cursors also carry authorization scope

An API:

```http
GET /orders?cursor=eyJzb3J0Ijoi... 
```

must never accept a cursor created by tenant B and replay it under tenant A.

A cursor may hold:

```json
{
  "tenantId": "T-A",
  "sort": ["createdAt", "_id"],
  "after": ["2026-11-14T09:00:00Z", "O1008"],
  "filterHash": "controlled-reference",
  "expiresAt": "2026-11-14T10:00:00Z"
}
```

### 20.1. Cursors are not credentials

When using opaque cursors, verify they were issued for the same tenant, user/permission scope, and matching filter/sort parameters. Depending on your threat model, store cursor state server-side or use **signed, expiring, tamper-evident tokens**.

### 20.2. Keyset pagination

Mongo query pattern:

```text
tenantId = trusted tenant
AND (
  createdAt < lastCreatedAt
  OR (createdAt = lastCreatedAt AND _id < lastId)
)
ORDER BY createdAt DESC, _id DESC
LIMIT 50
```

The tenant predicate must cover the **entire `OR` expression**, not just one branch. Align indexes and sort orders to prevent full scans.

### 20.3. Do not leak counts via total count metadata

An API returning total cluster-wide record counts to tenant A leaks tenant B's activity. Counts, pagination metadata, and facets must share the exact same authorization scope as the list items.

## 21. Counts and statistics: `count`, `distinct`, `group`

Some endpoints return only numbers:

```http
GET /reports/orders/count
```

yet omitting the tenant filter exposes another organization's volume or revenue.

In MongoDB:

```java
long count = orders.countDocuments(
    eq("tenantId", ctx.tenantId())
);
```

For grouped reports, filter by tenant **before** grouping and make sure lookups or unions cannot widen the scope.

### 21.1. Aggregated counts can still be sensitive

A bucket count of `1` combined with narrow filters can allow inferring individual attributes; beyond tenant isolation, some reports require minimum group sizes, small-cell suppression, or differential privacy where needed.

### 21.2. Do not expose internal collection names

A user allowed to read orders has no business calling `listCollections` or querying system metadata. DBA/system metadata permissions are distinct from business query access.

## 22. DynamoDB: placing tenant in the partition key and write conditions

A single-table layout:

```text
PK = TENANT#T-A
SK = ORDER#O1001
tenantId = T-A
status = DRAFT
```

Java AWS SDK v2:

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public final class OrderTable {
    private final DynamoDbClient db;
    private final String tableName;

    public OrderTable(DynamoDbClient db, String tableName) {
        this.db = db;
        this.tableName = tableName;
    }

    public Map<String, AttributeValue> getOrder(
            TenantContext ctx, String orderId) {
        ctx.require("orders.read");

        var key = Map.of(
            "PK", AttributeValue.fromS(
                "TENANT#" + ctx.tenantId()),
            "SK", AttributeValue.fromS("ORDER#" + orderId)
        );

        var result = db.getItem(GetItemRequest.builder()
            .tableName(tableName)
            .key(key)
            .consistentRead(true)
            .build());

        return result.item();
    }
}
```

**Significance:** `PK` is derived from the verified tenant, so changing `orderId` cannot select another tenant's partition key when the key scheme and validation are sound.

### 22.1. Never derive PK from `tenantId` in the JSON body

Wrong:

```java
String pk = "TENANT#" + body.tenantId();
```

Instead, take the tenant from the trusted context and ignore or reject untrusted `tenantId` fields.

### 22.2. `ConsistentRead` is not authorization

`consistentRead(true)` (on base tables/LSIs where supported) controls read consistency, **not access privileges**. Do not confuse strong consistency with a security check.

## 23. DynamoDB: conditional updates and tenant invariants

Example ensuring an update cannot touch a misattributed item:

```java
var request = UpdateItemRequest.builder()
    .tableName(tableName)
    .key(Map.of(
        "PK", AttributeValue.fromS(
            "TENANT#" + ctx.tenantId()),
        "SK", AttributeValue.fromS("ORDER#" + orderId)
    ))
    .updateExpression("SET #note = :note")
    .conditionExpression(
        "attribute_exists(PK) AND tenantId = :tenant")
    .expressionAttributeNames(Map.of(
        "#note", "note"
    ))
    .expressionAttributeValues(Map.of(
        ":note", AttributeValue.fromS(validatedNote),
        ":tenant", AttributeValue.fromS(ctx.tenantId())
    ))
    .build();

db.updateItem(request);
```

Checking `tenantId = :tenant` adds defense-in-depth when the item stores that attribute and no out-of-band modification occurs. Primary protection still rests on **key derivation and IAM/application checks**.

### 23.1. `ConditionalCheckFailedException` does not always mean unauthorized

It could indicate the item does not exist, a business precondition failed, or the version mismatched. Never return “tenant B owns this order” when a conditional check fails.

### 23.2. Multi-item transactions

When updating Order and Inventory inside one transaction, **every item key must be tenant-scoped**, and invariants/authorization must cover all items in the transaction. Scoping Order while updating Inventory via a global key can cause cross-tenant side effects.

## 24. DynamoDB GSIs: secondary access paths can break isolation

Suppose the base table's PK carries the tenant, while a GSI is keyed as:

```text
GSI1PK = EMAIL#customer@example.com
GSI1SK = ORDER#...
```

Querying the GSI by email can mix records from multiple tenants when an email overlaps or a user works with multiple organizations.

### 24.1. Scope GSI keys by tenant whenever needed

```text
GSI1PK = TENANT#T-A#CUSTOMER#C100
GSI1SK = CREATED#2026-11-14#ORDER#O1001
```

GSI queries must take the tenant from the verified context and verify returned items per policy.

### 24.2. `FilterExpression` does not replace key design

In DynamoDB, `FilterExpression` runs after items have been read under the key condition. If a GSI partition mixes tenants, a filter trims the response yet still incurs read capacity/latency and keeps risky access paths open.

### 24.3. IAM fine-grained access control

IAM features can restrict partition keys using conditions such as `dynamodb:LeadingKeys`. Actual behavior and limits depend on API actions and key schemas. Verify policy evaluation across all access paths; **never assume an IAM condition automatically protects every GSI, `Scan`, or batch operation**.

## 25. Cassandra: tenant must sit in the partition key and every access path

A CQL schema partitioned by tenant and day:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    order_day date,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY (
        (tenant_id, order_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
```

Query:

```sql
SELECT order_id, status
FROM orders_by_tenant_day
WHERE tenant_id = ?
  AND order_day = ?
LIMIT 50;
```

### 25.1. Why include tenant in the partition key?

CQL access paths revolve around the partition key. Putting `tenant_id` in the partition key for per-tenant/per-day queries routes directly to the target scope and avoids broad scans.

### 25.2. Cassandra roles do not universally enforce row-level tenancy

In many Cassandra setups, roles/`GRANT` operate at the keyspace/table/resource level. A service account with `SELECT` on a shared table can read across tenant partitions. **The application must enforce the tenant key**; when stronger separation is required, consider dedicated keyspaces/clusters or a policy-enforcing proxy.

### 25.3. Never rely on table scans / `ALLOW FILTERING` as a security predicate

Do not issue partition-less queries and filter `tenant_id` in Java. Scanning other tenants' data wastes resources and widens the blast radius.

## 26. Cassandra: secondary tables and denormalization

In NoSQL, data is frequently duplicated across query-specific tables:

```text
orders_by_id
orders_by_tenant_day
orders_by_customer
orders_by_status
```

If `orders_by_customer` keys solely on `customer_id` while `customer_id` is not globally unique, queries will mix tenants.

Rule of thumb:

```text
Every tenant-private read model
must have a tenant isolation contract
on its key/query path.
```

### 26.1. Duplicated fields do not update atomically by default

Writing an Order across three tables risks partial failures. Use workflows, outbox patterns, or idempotent updates per contract, and test that transient projection lag cannot turn into a cross-tenant leak.

### 26.2. When ownership changes

Stale copies in an old read model may keep exposing records after ownership transfers. Add invalidation, version guards, or authoritative re-checks for high-risk data.

## 27. Redis: namespaces and ACLs are not row-level DB security

Prefer scoped cache keys:

```text
tenant:T-A:order:O1001
tenant:T-B:order:O1001
```

Instead of:

```text
order:O1001
```

which invites cache collisions whenever `O1001` is only unique within a tenant.

### 27.1. Java key builder

```java
public final class CacheKeys {
    private CacheKeys() {}

    public static String order(
            TenantContext ctx, String orderId) {
        if (!orderId.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return "tenant:" + ctx.tenantId()
            + ":order:" + orderId;
    }
}
```

This assumes `tenantId` is already canonicalized by the identity context; production code should centralize key formatting and validate length and character encoding.

### 27.2. Redis ACLs restrict by key pattern

A Redis ACL can restrict a user by command and key pattern, yet if **one shared application Redis user** holds `~tenant:*`, Redis RBAC does not stop application bugs from reading the wrong tenant. Dedicated principals/namespaces per sensitive tenant can be considered where operational overhead permits.

### 27.3. Scope negative cache entries too

Caching `NOT_FOUND` for `orderId=O1001` under tenant A does not mean tenant B lacks `O1001`. Negative cache keys must carry tenant and policy context whenever outcomes depend on authorization.

## 28. L1 caches, CDNs, and response caches

Tenant isolation extends beyond Redis:

```text
Browser/private cache
CDN/edge cache
API gateway response cache
L1 Caffeine inside the JVM
L2 Redis
NoSQL source
```

If an API gateway caches solely by URL:

```text
GET /dashboard
```

without partitioning by identity/tenant or enforcing appropriate `private` directives, user A can receive user B's cached response.

### 28.1. Design rules

- Classify every response as public/shared vs private per tenant/user.
- Cache keys must capture every input that **affects authorized output**.
- Never cache authorization-sensitive responses in shared caches without trustworthy partitioning.
- Set `Cache-Control` headers with accurate semantics.
- Invalidate by tenant and resource version.
- Test switching tenants within the same browser/session.
- Test different roles hitting the same endpoint.

### 28.2. Putting only `tenantId` in the cache key is not always enough

If a viewer and an admin belong to the same tenant, an aggregated dashboard may differ by role. Cache keys may need a permission-set/role revision, or shared caching should be disabled for sensitive responses.

## 29. Search indexes: tenant must be in both indexed documents and queries

A document synced to Elasticsearch/OpenSearch:

```json
{
  "orderId": "O1001",
  "tenantId": "T-A",
  "customerName": "Customer A",
  "status": "PAID",
  "embedding": [0.12, -0.09, 0.32]
}
```

At query time:

```json
{
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "T-A"}},
        {"term": {"status": "PAID"}}
      ]
    }
  }
}
```

### 29.1. Filtered aliases are not an automatic security boundary

A filtered alias helps query ergonomics, yet if the service credential can still access the **underlying index**, another code path can bypass the alias and see other tenants. Real security requires index/role privileges, document-level security where supported by your product/edition, and application-layer authorization.

### 29.2. Aggregations and suggestions

Do not filter only `_hits`: facets, aggregations, completion suggesters, and highlighting can also leak data if the query context is not properly scoped.

### 29.3. Vector search

In semantic/vector search, `topK` must run over candidates restricted to the authorized tenant according to the engine's capabilities. Running global topK and post-filtering by tenant in Java both pulls unauthorized records into memory and degrades recall.

Engines differ in pre-filter vs post-filter behavior; verify the exact semantics of your deployed version.

## 30. Graph databases: relationship edges can cross tenant boundaries

In a graph:

```text
(Tenant A) --owns--> (Order A)
(Order A) --relatedTo--> (Customer B?)
```

A traversal starting at a tenant A node can cross an edge into tenant B if data or queries omit constraints.

### 30.1. Illustrative Cypher

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
RETURN o
```

With traversals:

```cypher
MATCH (o:Order {tenantId: $tenantId})-[:HAS_ITEM]->(i:Item)
WHERE o.orderId = $orderId
  AND i.tenantId = $tenantId
RETURN i
```

Ensure every sensitive node/relationship maintains the invariant, or define an explicit policy for intentionally shared cross-tenant edges (e.g., a shared public catalog node).

### 30.2. Starting in the right tenant does not guarantee ending in the right tenant

Do not check only the start node. Validate the entire path, projections, and aggregations across multi-hop graph queries.

## 31. Couchbase and document scopes

In Couchbase, isolation can use buckets/scopes/collections or a `tenantId` field inside shared collections.

- Dedicated collections provide resource-boundary isolation and capability-based RBAC.
- Shared collections require `tenantId` query predicates.
- SQL++ queries, KV access, indexes, and search services carry distinct permissions.
- An SDK principal authorized to query a collection does not prove application logic scopes requests correctly.

Every access path (KV by ID, SQL++, Full Text Search, Analytics) must enforce the same tenant policy.

## 32. Firestore security rules and server SDKs

Firestore client SDKs can be protected by **Firestore Security Rules** for requests subject to rule evaluation. However, **server/Admin SDKs using service credentials generally bypass Firebase client security rules** under the platform's permission model.

### 32.1. Why is this a trap?

A mobile app reading `/tenants/T-A/orders/...` is guarded by security rules. A backend Java Admin SDK running with service account credentials can read `/tenants/T-B/orders/...` if the code omits tenant scoping.

Therefore:

- Client rules protect direct client access per the product's model.
- Server business code must still verify tenant and permissions.
- IAM/service account scopes should be narrowed appropriately.
- Test both client rules **and** server-side backend APIs.

### 32.2. Paths do not replace authorization

A path like `/tenants/T-A/orders/O1001` helps structure data, yet if the client supplies `T-A` or the service runs with broad rights, the server must still prove the subject belongs to `T-A`.

## 33. Server-side policies and multiple tenants per user

User U1 belongs to tenants A and B; upon switching workspaces:

```text
Active tenant before: A
Active tenant after:  B
```

Common hazards:

- L1 cache serves A's order list after switching to B.
- Frontend retains a cursor from A.
- API gateway keeps forwarding header A even though the token switched to B.
- An async worker receives a pre-switch request and runs under a post-switch context.
- Authorization cache stores role “admin” without a tenant ID.
- A service misses a membership revocation.

### 33.1. Roles are always tenant-scoped

Wrong:

```text
U1 -> role=ADMIN
```

Better:

```text
U1 in Tenant A -> ADMIN
U1 in Tenant B -> VIEWER
```

### 33.2. Authorization cache keys

```text
authz:{subjectId}:{tenantId}:{policyVersion}
```

Choose TTL and invalidation aligned with revocation requirements. Including `policyVersion` or a revision number helps when roles/memberships change; never assume long TTLs are acceptable for sensitive systems.

## 34. Revocation and stale data

An administrator revokes U1's access from tenant A. An existing JWT may still be unexpired, and the membership cache may still return `ALLOW`.

Define:

- Access token lifetime.
- Authoritative membership store.
- Revocation event propagation.
- Authorization decision cache TTL.
- SLA requirement: “revoked permissions take effect within X seconds.”
- Whether critical actions require an authoritative re-check.
- Behavior during authz service outages.

### 34.1. Failing open is dangerous for sensitive data

When permissions cannot be verified, never default to granting access “because the user was allowed earlier.” Low-risk features may adopt different policies only after explicit review and documentation.

### 34.2. Temporal races

Even when authorization is checked before running a query, membership can be revoked while the query is in flight. Define the contract point at which an authorization decision applies, and consider versioned decisions, short-lived leases, or re-checks for high-risk operations.

## 35. TOCTOU: checking permissions right before ownership changes

Workflow:

```text
T0: API reads Order O1001, owner=U1.
T1: API confirms U1 is allowed to edit.
T2: Admin transfers ownership to U2.
T3: API runs UPDATE on O1001 matching only _id.
```

This is a **time-of-check to time-of-use (TOCTOU) race**: permissions were checked at T1, but state changed before T3.

### 35.1. Design atomic conditional writes

Where the DB supports conditional updates, place `tenantId`, `ownerId`, `status`, and `version` inside the predicate/condition of **the write itself**.

### 35.2. Dynamic permissions outside the record

If membership lives in another store, an atomic DB write cannot on its own guarantee membership did not change unless paired with appropriate protocols, versions, transactions, or authorization leases. Document the consistency contract and choose protections proportional to business sensitivity.

### 35.3. Do not distinguish authz races from ordinary conflicts publicly

`matchedCount=0` or a failed conditional check may reflect a stale version, an ownership change, or a missing record. Keep external responses neutral so existence is not leaked, while logging precise diagnostics internally.

## 36. Transactions and multi-record invariants

Consider transferring funds between two tenant wallets:

```text
wallet:tenantA:W1
wallet:tenantB:W2
```

A standard service must never permit cross-tenant transfers based solely on external IDs unless the business defines an approved **cross-tenant transfer flow** with dual authorization, auditing, and settlement.

### 36.1. Scope every resource in the transaction

If a transaction touches Order, Stock, Payment, and Outbox, never authorize only the Order while ignoring the rest.

### 36.2. Cross-tenant workflows require dedicated policies

Marketplaces or shared customer catalogs legitimately span organizations. Never model them by simply “dropping the tenant filter” without access controls; explicitly mark shared/public entities, participating tenants, and per-field visibility rules.

### 36.3. Error semantics

A timeout after commit produces an **unknown outcome**. Use tenant-scoped operation IDs, transaction protocols, and authoritative lookups rather than retrying with a new ID and triggering duplicate or cross-tenant side effects.

## 37. Idempotency keys must be tenant-scoped

A client-provided idempotency key:

```http
Idempotency-Key: create-order-100
```

Both Tenant A and Tenant B can pick the same value.

If the ledger keys solely on:

```text
idempotencyKey = create-order-100
```

Tenant B's request could read Tenant A's business state or be falsely blocked as a duplicate.

A sounder design:

```text
unique business operation identity =
  tenantId + operationType + idempotencyKey
```

Bind payload hashes and retention per contract, deriving `tenantId` strictly from the trusted context.

### 37.1. Never return another tenant's result on key collision

Test with two tenants sending the same idempotency key (with both identical and differing payloads); the API must never expose the other tenant's resource or payment reference.

### 37.2. Trace IDs are not authorization

Request/trace IDs aid investigation rather than proving tenant authorization; never use trace IDs as idempotency keys or public lookup keys for business data.

## 38. Event-driven architecture: tenant context over brokers

Example event:

```json
{
  "eventId": "E-T-A-1001",
  "aggregateType": "Order",
  "aggregateId": "O1001",
  "tenantId": "T-A",
  "sourceVersion": 5,
  "eventType": "OrderUpdated",
  "payload": {
    "status": "PAID"
  }
}
```

Consumers must treat the envelope as **data from a producer at a specific trust level**, never assuming every message may write to any tenant.

### 38.1. Consumers must verify source and tenant invariants

- Verify producer/topic/identity per broker security controls.
- Accept only allowlisted event types.
- Cross-check `tenantId` against an authoritative source when necessary.
- Use tenant-scoped destination keys.
- Deduplicate by `tenantId + eventId` or a consistent contract.
- Prevent stale out-of-order versions from overwriting newer state.
- Quarantine/DLQ invalid events rather than defaulting to a fallback tenant.

### 38.2. Outbox and projections

If Order carries `tenantId` while the outbox event or Search projection drops it, derived-store queries can lose isolation. Preserve tenant metadata across every materialization and index.

### 38.3. Async context in Java

`MDC`/`ThreadLocal` generally do not propagate automatically across `ExecutorService`, `CompletableFuture`, or Reactor threads. **Never treat MDC as the authoritative source for authorization**; pass immutable tenant/security contexts explicitly with proper lifecycle verification.

## 39. Batch jobs, schedulers, and internal administration

Background jobs have no HTTP caller and therefore cannot rely on an arbitrary `currentRequestTenant`.

Safe patterns:

- **Single-tenant job:** `tenantId` comes from a server-approved job definition and scopes every query.
- **Multi-tenant job:** enumerate tenants from an authoritative registry and iterate with isolated contexts and metrics.
- **System-wide job:** run under approved internal identities/APIs with audit trails rather than reusing unscoped public endpoints.
- **Admin support:** time-bound break-glass access with MFA, justification, and audit logs instead of standing superuser roles.

### 39.1. Never treat `tenantId = null` as “all tenants”

A repository method like:

```java
findOrders(tenantId == null ? allOrders : byTenant)
```

is hazardous if any code path forgets to pass context. Define two distinct APIs instead: `findTenantOrders(TenantContext, ...)` and `findAllForAdmin(ApprovedAdminContext, ...)`.

### 39.2. Tenant-scoped dependency injection

You can wrap repositories so constructors or methods require `TenantContext`, avoiding error-prone generic APIs. Even then, write tests proving underlying SDK calls actually include the predicate.

## 40. Schema migrations and backfills: cross-tenant hazards

Consider a migration adding `tenantId` to a legacy collection.

Risks:

- Records missing `tenantId`.
- Duplicate external IDs across tenants.
- Backfill inferring tenant from mutable email/owner fields.
- New indexes built before data cleanup completes.
- Old app nodes still writing records without `tenantId`.
- Migration assigning the wrong `tenantId`, exposing data to another tenant.

### 40.1. Controlled procedure

1. Identify an authoritative source to verify tenant ownership.
2. Dry-run backfills on a sandbox or snapshot whenever possible.
3. Record mapping provenance and flag ambiguous records.
4. Never assign ambiguous records to a default tenant.
5. Enable validation so all new writes include `tenantId`.
6. Build new indexes/constraints per backend rules.
7. Canary the updated read/write application code.
8. Reconcile counts and checksums per tenant.
9. Run positive and negative access tests.
10. Keep data-safe rollbacks that do not restore corrupted mappings.

### 40.2. Never run `updateMany({})` to stamp tenants indiscriminately

An unfiltered bulk update can assign the same `tenantId` to the entire dataset. Every maintenance script must have explicit scoping, dry-runs, approvals, and audit trails—especially when run with privileged credentials.

## 41. Imports, exports, and file downloads

An endpoint:

```http
POST /reports/export
```

can produce CSV/JSON/S3 objects holding many records. If the export query omits the tenant predicate or the object storage path relies solely on `reportId`, tenant A can download tenant B's file.

### 41.1. Enforce authorization at two moments

- When **generating the export:** query the right tenant, project allowed fields, and enforce quotas.
- When **downloading the export:** verify the downloader still holds permission for that file, particularly when links remain valid for some time.

### 41.2. Presigned URLs

Presigned URLs grant temporary access constrained by signature and expiration, yet they do not re-check tenant membership on download. Issue URLs only after authorization, keep TTLs appropriately short, avoid logging URLs containing tokens/signatures, and support revocation where policy requires.

### 41.3. Never trust object naming alone

A path like `exports/T-A/report-123.csv` helps organization, yet embedding the tenant in an object key never replaces IAM/bucket policies and API-level authorization.

## 42. Backups, restores, and tenant-specific deletion

In a shared database, a backup holds records from **many tenants**. Restoring tenant A's data must never mean restoring the whole snapshot onto production and overwriting tenant B.

### 42.1. Per-tenant restore is harder than full-cluster restore

Requirements:

- Determine scope and recovery point.
- Filter documents, keys, and projections belonging strictly to the target tenant.
- Preserve unique IDs, referential links, and source versions.
- Avoid resurrecting records deleted under retention/erasure policies.
- Never overwrite another tenant's data.
- Account for outbox/CDC replay side effects.
- Verify ACLs, encryption keys, and data residency.

### 42.2. Deleting a tenant means more than deleting the source collection

Inventory every location:

```text
Source NoSQL
  + secondary indexes
  + L1/L2 caches
  + search/vector indexes
  + broker topics/DLQ
  + object storage exports
  + analytics/warehouse
  + backup retention
  + observability logs
```

Each store has distinct retention, legal-hold, and deletion semantics. Do not promise “instant total deletion” if backups follow fixed retention schedules; make contracts transparent and controls verifiable.

### 42.3. Tenant-specific encryption keys

Destroying a tenant-specific key can support cryptographic erasure in suitable architectures, yet **it does not replace handling plaintext copies, derived datasets, and downstream replicas**.

## 43. Noisy neighbors: access isolation is not load isolation

Tenant A submits heavy aggregations or scans, pushing up Tenant B's p99 latency.

Even without reading B's data, this remains a **performance isolation** failure.

### 43.1. Mitigations

- Tenant-aware rate limiting and admission control.
- Query limits: result size, timeout, and aggregation complexity.
- Per-tenant quotas/billing and workload classes.
- Partition/shard placement tuned to tenant scale.
- Pool and concurrency budgets.
- Dedicated clusters for very large tenants.
- Per-tier alerting rather than unbounded `userId` metric labels.

### 43.2. Avoid raw `tenantId` labels on every metric

With millions of tenants, per-`tenantId` metric labels explode time-series cardinality. Use tier/region/plan in aggregate metrics, plus restricted sampled diagnostics or Top-N views for hotspots.

### 43.3. Tenant-aware capacity testing

Do not test only uniform traffic. Test one tenant generating 70% of QPS while others must meet SLOs, including during scans and bulk writes.

## 44. Data residency: right permission in the wrong region is still a violation

A tenant may require data to remain within a specific geography. Routing an API call to a cluster in another region or writing a background export to an out-of-region bucket breaches contracts even when the caller holds valid roles.

Maintain trusted metadata:

```text
tenantId -> approved data region
tenantId -> storage placement
tenantId -> backup/DR placement policy
```

Never let clients send `region=anywhere` to bypass policy. Audit failover, backups, search indexing, and log shipping to confirm data stays within allowed regions.

## 45. Field-level authorization and projection

Two users in the same tenant with different roles:

```text
orders.read_basic:
  orderId, status, createdAt

orders.read_financial:
  orderId, status, amountMinor, paymentReference
```

If repositories always return full documents, serializers can accidentally expose sensitive fields as DTOs evolve.

### 45.1. Use projections and response DTOs

```java
Document doc = orders.find(and(
        eq("tenantId", ctx.tenantId()),
        eq("_id", orderId)))
    .projection(fields(
        include("_id", "status", "createdAt"),
        excludeId()
    ))
    .first();
```

This snippet only illustrates projection syntax; omit `excludeId()` if `_id` is needed in the response. Crucially, choose projections strictly from **permissions**, never from an arbitrary client-supplied field list.

### 45.2. Filter authorization differs from field authorization

Permission to view an Order does not imply permission to read every field. APIs may need field masking or redaction for PII, payment references, credentials, or internal notes.

### 45.3. Logs and search also have field-level permissions

Do not lock down JSON responses only to log full documents or index complete payloads into a shared search cluster. Design field-level access across derived stores and diagnostics alike.

## 46. Side channels: denying access while still leaking existence

Example:

```text
GET order O1001:
  404 if absent
  403 if present but owned by another tenant
```

Callers can deduce that `O1001` exists even without reading its contents.

### 46.1. Response policy

One option for private resources:

```text
Not found OR not accessible -> 404
```

Not every API should adopt this blindly, yet information disclosure must be evaluated. Do not claim `404` is always superior to `403`; for known resources where explicit permission denial needs explanation, semantics may differ.

### 46.2. Timing side channels

If `404` for a missing record returns immediately whereas `404` for another tenant's record runs extra queries, attackers can infer existence statistically. Evaluate against your threat model; do not rely on a naive random sleep and call it secure.

### 46.3. Error messages

Never return messages exposing:

```text
Owner tenant = T-B
User belongs to T-A
Permission denied on internal collection X
```

when the caller lacks authority to see those details. Log specifics internally under proper access controls.

## 47. Auditing and diagnosing cross-tenant access

An audit event should capture:

```json
{
  "eventType": "RESOURCE_ACCESS_DENIED",
  "timestamp": "2026-11-14T10:00:00Z",
  "subjectRef": "U17",
  "activeTenantRef": "T-A",
  "resourceType": "Order",
  "resourceRef": "opaque-controlled-reference",
  "action": "orders.read",
  "decision": "DENY",
  "reasonClass": "SCOPE_OR_PERMISSION_MISMATCH",
  "policyVersion": "P42",
  "requestId": "REQ-9CA",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### 47.1. Do not use traces as your security source of truth

Traces can be sampled and have short retention. Audit trails for access and permission changes require compliant storage, access control, and tamper evidence rather than relying solely on `DEBUG` logs.

### 47.2. Do not expose tenant B's resources to unauthorized investigators

Audit platforms themselves need RBAC: not everyone viewing a shared dashboard should see every tenant's order references.

### 47.3. Correlation IDs are not credentials

A request ID helps locate logs; it grants zero right to view records. Support tools must still enforce authorization on lookups.

## 48. Observability: spotting queries that forgot tenant scope

Illustrative metrics:

| Metric | Meaning |
| --- | --- |
| `tenant_authz_denials_total` | Denied decisions by action/class |
| `tenant_query_guard_rejections_total` | Data access layer blocked an unscoped query |
| `tenant_resource_scope_mismatch_total` | Scope mismatch caught by guarded checks |
| `tenant_policy_lookup_errors_total` | Failed to load membership/policy |
| `tenant_cache_scope_miss_total` | Cache key/policy context mismatch |
| `tenant_projection_invalid_total` | Derived record missing or carrying invalid tenant |
| `tenant_access_latency_seconds` | Latency of policy verification |
| `tenant_data_migration_ambiguous_total` | Records with undetermined tenant |
| `tenant_deletion_pending_age_seconds` | Lag in completing deletion workflows |
| `cross_tenant_security_incidents_total` | Confirmed incidents |

These names are proposed instrumentation examples, not default MongoDB or Micrometer metrics.

### 48.1. Do not log raw queries or bodies

A Mongo filter can hold emails, phone numbers, or tokens. Log query fingerprints, actions, error classes, and controlled identifiers instead of shipping full payloads to APM.

### 48.2. Rising 403s do not automatically prove a breach

Spikes in denied attempts may show defenses working as intended or probing/enumeration. Distinguish **expected denials** from **unexpected authorization regressions** and suspected abuse.

### 48.3. Detecting missing-predicate bugs

You can instrument repositories to check whether queries on scoped paths carry a tenant predicate. Still, client-code detectors cannot replace security testing; raw driver calls, aggregation subpipelines, or admin paths can bypass instrumentation.

## 49. Testing matrix: caller × tenant × action

An acceptance matrix:

| Actor | Resource | Action | Expected |
| --- | --- | --- | --- |
| A viewer | A Order | Read | ALLOW |
| A viewer | A Order | Update | DENY |
| A viewer | B Order | Read | DENY / opaque 404 |
| A admin | A Order | Update | Per business state |
| A admin | B Order | Update | DENY |
| B admin | B Order | Delete | Per policy |
| Unauthenticated user | A Order | Read | DENY |
| A ex-member | A Order | Read | DENY after revocation deadline |
| A support role | B Order | Read | DENY unless approved support scope |
| Platform break-glass | Selected tenant | Admin action | Approval + audit + expiry |

### 49.1. Test colliding IDs across tenants

Seed identical values across A and B:

```text
orderId = O1001
customerId = C1001
idempotencyKey = R1001
cache lookup key suffix = O1001
```

This catches bugs that treat a local ID as a global key.

### 49.2. Test every HTTP method

Do not test only `GET`. Cover `POST`, `PUT`, `PATCH`, `DELETE`, bulk endpoints, exports, counts, searches, admin routes, and GraphQL/gRPC if used.

### 49.3. Test same-tenant, wrong-owner/role cases

Testing solely across tenants can miss bugs where a viewer in tenant A modifies another user's record in A. Test **intra-tenant resource-level authorization** as well.

## 50. Java integration tests: per-tenant authorization

JUnit skeleton example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class OrderIsolationTest {

    @Test
    void tenantACannotReadTenantBOrder() {
        // Fixture:
        // Both A and B have orderId O1001.
        // Repository must use tenant from authenticated context.
        TenantContext tenantA = testContext(
            "T-A", "U-A", "orders.read");

        var order = repository().findOne(tenantA, "O1001");

        assertNotNull(order);
        assertEquals("T-A", order.getString("tenantId"));
        assertEquals("A-ONLY", order.getString("marker"));
    }

    @Test
    void viewerCannotEditOwnTenantOrder() {
        TenantContext viewer = testContext(
            "T-A", "U-Viewer", "orders.read");

        assertThrows(SecurityException.class,
            () -> service().updateNote(viewer, "O1001", "x"));
    }

    // testContext, repository, service are fixtures
    // to be defined in the actual test suite.
}
```

This is a structural skeleton and will not run unmodified without fixture definitions. Tests must also verify that **queries do not fetch B's data at all**, not merely that the response ended up carrying tenantId A.

### 50.1. Test absent resources

If only tenant B owns `O2000`, calling as A must return nothing. This catches ID-only lookups even more directly than colliding IDs between A and B.

### 50.2. Test write isolation

After sending an update from A targeting an ID owned by B, verify B's record remains unchanged and the denial/audit event was recorded—never assert HTTP status alone.

## 51. Property-based and fuzz testing for tenant isolation

Beyond fixed examples, generate:

- N tenants.
- M users/roles.
- Randomly distributed tenant resources.
- Colliding IDs across tenants.
- Nested `OR`/`AND` filters.
- Cross-tenant sort and pagination cursors.
- Concurrent creates, updates, and deletes.
- Keys with separators or Unicode characters.
- Multi-branch search queries and aggregations.

**Invariant to hold:**

```text
For every returned private record r:
    r.tenantId == authenticatedActiveTenant
AND subject is authorized for action/read fields
```

For public/shared resources, replace that clause with an explicit policy check rather than omitting checks altogether.

### 51.1. Do not test only “clean” inputs

IDs with `:`, `/`, `%`, Unicode, empty values, excessive lengths, and collisions expose key-building and escaping flaws. Validate canonical tenant and resource IDs against schemas instead of relying on ad-hoc string concatenation.

### 51.2. Mutation testing

Intentionally remove a tenant predicate in a test branch to confirm your negative suite catches it. If tests still pass, coverage is inadequate. Use this strictly to evaluate test strength—**never deploy mutations to production**.

## 52. Testing concurrent updates and ownership transfers

Scenario:

```text
T0: U1 holds edit permission on Order O1.
T1: U1 starts PATCH O1.
T2: Admin transfers ownership of O1 to U2.
T3: U1's PATCH completes.
```

Questions to settle:

- At what exact point is ownership checked?
- Is the PATCH permitted to complete if permissions are revoked mid-flight?
- Do version/CAS checks block stale mutations?
- Is an `UNKNOWN` outcome after timeout handled cleanly?
- If ownership crosses tenants, is it an approved administrative operation?

No single answer fits all domains, yet **the contract must be explicit and tested directly** rather than left to scheduling luck.

## 53. Testing query plans and tenant-filter performance

Tenant isolation must not degrade into full collection scans.

Example index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1
});
```

Query:

```javascript
db.orders.find({
  tenantId: "T-A",
  customerId: "C-1"
}).sort({createdAt: -1}).limit(50);
```

Measure:

- Keys/documents examined.
- p95/p99 latency by tenant tier.
- Shards/partitions touched.
- Index usage and scan ratios.
- Hot tenant partition load.
- Result size and pagination performance.
- Memory/CPU/IO usage.
- Request errors and timeouts.
- Correctness and scoping.

### 53.1. Never “optimize” by dropping the tenant predicate

If a query is slow, fix the index, data model, partitioning, or materialized read model. Never remove security conditions to hit p99 targets.

### 53.2. Sharding by tenant can create hot tenants

A very large tenant can become a hotspot when all of its records colocate on one shard. Choose composite/hashed/subpartitioned shard keys that preserve query isolation while spreading load, and test under skewed workloads.

## 54. Isolating service accounts and connections

If every Java service shares the same database admin credential, a bug in any app can reach out-of-scope data.

Suggested separation:

```text
catalog-reader -> reads only necessary catalog data
orders-api -> reads/writes orders per API contract
billing-worker -> performs scoped payment ledger operations
report-exporter -> holds reporting-only access
tenant-admin-tool -> dedicated workflows with auditing
```

### 54.1. DB privileges are defense-in-depth

With shared collections and DB roles lacking row-level restrictions, credentials constrain collection/operation access yet **never replace tenant predicates**.

### 54.2. Tenant-pooled connections

Two main models:

- A shared pool/service principal with tenant isolation enforced in app/queries.
- Dedicated pools/credentials per tenant or high-isolation tier.

Never spawn a new pool per request; manage pool counts, credential rotation, quotas, and memory. With per-tenant credentials, a bug in credential caching or tenant-to-pool mapping can route requests onto the wrong tenant's connection; test mapping and eviction thoroughly.

### 54.3. Never rely solely on `ThreadLocal`

In async/reactive stacks, contexts can drop or shift across threads. Propagate immutable, scoped authorization contexts using framework mechanisms, ensuring reused threads never retain a prior tenant.

## 55. When to use database-native row/document-level security

Some NoSQL, search, and cloud platforms offer forms of:

- Resource-level RBAC (database, keyspace, bucket, collection, index).
- Query/policy-based document-level security in specific editions.
- IAM attribute or partition-key conditions.
- Fine-grained field-level policies.
- Client-SDK security rule engines in certain managed services.

### 55.1. Never assume identical capabilities

MongoDB, Cassandra, Redis, DynamoDB, Elasticsearch/OpenSearch, Firestore, Couchbase, and graph databases vary widely in mechanisms, version constraints, licensing, and request paths.

Document clearly:

```text
Enforcement point
Authenticated principal
Allowed resource scope
Query restrictions
Operations not covered
Admin/service credential bypass paths
Consistency and revocation behavior
Auditing
```

### 55.2. Native policies do not eliminate app-level security

Resource-level policies do not replace business rules like `ownerId`, `status=DRAFT`, subscription tier, or workspace membership. Native enforcement serves as a layer to shrink the blast radius.

## 56. Investigation procedure for suspected cross-tenant leaks

**Symptom:** a user reports seeing another organization's orders or reports.

1. **Containment:** restrict the risky path via feature flag, circuit breaker, or endpoint disablement per runbook without destroying evidence.
2. **Triage:** identify routes, request IDs, timeframe, and affected versions/regions.
3. **Scope:** determine which records and tenants could have been read or modified.
4. **Source of tenant:** verify whether context came from a token, header, or request body.
5. **Authorization path:** inspect role/membership checks, resource policies, and tenant predicates.
6. **Actual queries:** audit query shapes, aggregations/subqueries, and bulk operations.
7. **Derived paths:** inspect caches, CDNs, search indexes, exports, event consumers, and reports.
8. **Credential privileges:** check whether overly broad admin or service accounts were used.
9. **Correctness:** confirm unauthorized reads, writes, or deletes against audits and authoritative stores.
10. **Remediation:** fix guards, queries, cache keys, or policies; roll out via canary with negative tests.
11. **Recovery:** invalidate/repair projections and reconcile any unauthorized mutations.
12. **Incident process:** trigger security/privacy escalation, notifications, and legal obligations per policy.
13. **Prevention:** add regression tests, static checks, safer repository APIs, and policy audits.

### 56.1. Do not broadcast raw PII from logs

During incident response, share only minimal necessary details with authorized responders. Internal logs may hold sensitive data and must be accessed over secure channels.

### 56.2. Do not infer blast radius from HTTP logs alone

A query that fetches another tenant's record and discards it in an upper layer can still leak data into logs, caches, or traces. Trace the full end-to-end data flow, not just the final HTTP response.

## 57. Runbook: query missing a tenant filter

1. Identify affected endpoints and repository methods.
2. Verify tenant context originates from a trusted source.
3. Gate the endpoint or switch to a safe fallback if active risk exists.
4. Fix the predicate at the DB boundary, not only by filtering responses.
5. Check `OR` branches, bulk writes, upserts, `$lookup`, and aggregations.
6. Audit cache keys, search queries, and pagination cursors.
7. Add positive and negative tests with colliding IDs across A and B.
8. Confirm B's records are untouched and unread in fixtures.
9. Inspect indexes and query plans to avoid scan amplification.
10. Canary under real roles and datasets.
11. Audit suspicious accesses spanning the exposure window.
12. Document the incident and preventive controls.

## 58. Runbook: stale data visible after switching tenants

1. Verify the active tenant changed in the trusted session.
2. Inspect frontend state, local storage, and browser response caching.
3. Check that L1 Caffeine and Redis keys carry tenant and permission scope.
4. Verify API gateway/CDN `Vary` headers and `private` cache policies.
5. Check whether cursors, reports, or export links were reused across workspaces.
6. Confirm authorization cache keys include tenant and policy revision.
7. Check whether long-running async tasks retained the old context.
8. Invalidate selectively by scope rather than blindly flushing entire clusters.
9. Test A→B→A switching with the same user and concurrent requests.
10. Confirm zero cross-tenant exposure or side effects remain.

## 59. Pre-release design checklist

- [ ] Tenant definition and threat model agreed upon.
- [ ] Shared vs dedicated database/collection/cluster choice justified.
- [ ] Storage, logical, and cryptographic boundaries documented separately.
- [ ] `tenantId` derived solely from verified identity and membership.
- [ ] Header/query/body `tenantId` values never trusted as authorization.
- [ ] Active tenant and roles scoped by user-tenant membership.
- [ ] Every private record carries clear tenant ownership or a trusted mapping.
- [ ] Primary/secondary keys and unique constraints properly tenant-scoped.
- [ ] Every `GET`/list/count/distinct query applies a tenant predicate at the DB.
- [ ] Every `PATCH`/`PUT`/`DELETE`/upsert/bulk write enforces a tenant guard.
- [ ] Conditional updates enforce owner/state/version where required.
- [ ] Mass assignment blocked for `tenantId`, `ownerId`, and `status`.
- [ ] Query filters, sorts, and DSLs use allowlists rather than raw operators.
- [ ] Aggregation `$lookup`, `$unionWith`, and graph paths preserve tenant scope.
- [ ] Pagination cursors cannot be reused across tenants or permission levels.
- [ ] Search/vector queries and aggregations enforce tenant scope.
- [ ] L1/L2/CDN cache keys reflect tenant and authorization state.
- [ ] Idempotency ledgers scoped by tenant + operation.
- [ ] Events, outbox records, and projections preserve `tenantId` and source version.
- [ ] Async jobs never read tenant state from reused `ThreadLocal` slots.
- [ ] Admin/break-glass paths isolated with MFA, auditing, and expiry.
- [ ] Role revocation enforces freshness and fail-closed policies.
- [ ] Data residency, backups, exports, and logs respect tenant boundaries.
- [ ] Tenant deletion covers derived copies and backup retention rules.
- [ ] Metrics avoid high-cardinality raw user/tenant ID labels.
- [ ] Positive and negative authorization tests implemented.
- [ ] Colliding cross-tenant IDs included in test fixtures.
- [ ] Concurrency tests cover owner, role, and version changes.
- [ ] Backend-native policy limitations documented.
- [ ] Load tests include hot-tenant skew and resource isolation.
- [ ] Incident and rollback runbooks ready.

## 60. Practice exercises

### Exercise 1 — IDOR/BOLA

A user in tenant A calls `GET /orders/O2`, where `O2` belongs to B. The repository queries solely by `_id`.

**Question:** What is the flaw?

**Hint:** Missing tenant/resource authorization in the query—not an invalid token.

### Exercise 2 — Spoofed header

A client sends `X-Tenant-ID: T-B`, while the token only grants access to `T-A`.

**Question:** What should the server do?

**Hint:** Verify membership and reject the unauthorized tenant rather than trusting the header.

### Exercise 3 — Multi-tenant user

U1 is admin in A and viewer in B.

**Question:** Should `role=ADMIN` be stored globally on U1?

**Hint:** No. Roles must be scoped by `(user, tenant)` membership.

### Exercise 4 — UUIDs

Order IDs are hard-to-guess UUIDv4 values.

**Question:** Can the tenant filter be omitted?

**Hint:** No. Opaque IDs do not replace authorization.

### Exercise 5 — Unique indexes

`externalOrderId=1001` needs to exist independently for both A and B.

**Question:** Which fields should the unique index cover?

**Hint:** `(tenantId, externalOrderId)`, subject to backend limitations.

### Exercise 6 — MongoDB filters

`find(eq("_id", id))` returns B's record when A calls.

**Question:** How should the query be fixed?

**Hint:** `and(eq("tenantId", verifiedTenant), eq("_id", id))`.

### Exercise 7 — Update race

U1 loses ownership between the read and the update.

**Question:** What is needed?

**Hint:** An atomic conditional update checking owner, version, and tenant where supported.

### Exercise 8 — Mass assignment

A client sends JSON with `"tenantId":"T-B"` and `"ownerId":"U99"`.

**Question:** Should the API pass the raw JSON into `$set`?

**Hint:** No; allowlist fields and derive tenant/owner on the server.

### Exercise 9 — `$or` injection

A client can submit a raw MongoDB JSON query.

**Question:** What is the risk to tenant scoping?

**Hint:** Operators can rewrite query logic; let the server build an allowlisted AST/filter.

### Exercise 10 — Aggregation lookup

Orders are filtered by `T-A`, yet `order_items` is joined solely on `orderId`.

**Question:** Is this safe when IDs collide?

**Hint:** No; joins must enforce tenant matching across both collections.

### Exercise 11 — Counts

`db.orders.countDocuments({})` powers a tenant dashboard.

**Question:** What is the issue?

**Hint:** It leaks platform-wide totals; counts must be tenant-scoped.

### Exercise 12 — Pagination cursors

User A submits a cursor generated for tenant B.

**Question:** What must be checked?

**Hint:** Cursor tenant, filter/sort match, expiration, and integrity bound to context.

### Exercise 13 — DynamoDB PKs

`PK=TENANT#T-A` and `SK=ORDER#O1` are derived from the trusted context.

**Question:** What is the benefit?

**Hint:** Lookups stay confined to the tenant's partition when key derivation is sound; AuthZ is still required.

### Exercise 14 — DynamoDB GSIs

A GSI partition key uses only customer email across a multi-tenant user base.

**Question:** What is the risk?

**Hint:** Results and read load mix across tenants; scope GSI keys by tenant or guard queries/policies tightly.

### Exercise 15 — Cassandra

A shared CQL table grants `SELECT` on the whole table to the service role.

**Question:** Are rows automatically isolated per tenant?

**Hint:** Not by default; query with the tenant partition key and enforce app policies.

### Exercise 16 — Redis key collisions

Cache key is `order:O1`, and both A and B have `O1`.

**Question:** What can happen?

**Hint:** Cache returns the wrong tenant's data; keys must be tenant-scoped.

### Exercise 17 — Negative caching

Tenant A queries `O1`, finds nothing, and caches `NOT_FOUND`, while B actually owns `O1`.

**Question:** Can the negative cache marker be shared?

**Hint:** No. Negative cache entries carry tenant and permission context.

### Exercise 18 — CDNs

`GET /dashboard` returns tenant-specific data while the CDN caches solely by URL.

**Question:** What is the risk?

**Hint:** Cross-tenant response leakage; use `private` caching or proper partitioning.

### Exercise 19 — Search indexes

An Elasticsearch query returns tenant A `_hits`, while facets aggregate across the whole index.

**Question:** Is this safe?

**Hint:** No; aggregations and facets must also be scoped.

### Exercise 20 — Vector search

TopK similarity search runs across the whole index before Java filters by tenant.

**Question:** What is wrong?

**Hint:** Out-of-scope data flows through app memory and recall drops; filter within authorized candidates.

### Exercise 21 — Graph traversals

A traversal starts at Order A and hops to Customer B.

**Question:** What must be checked?

**Hint:** Enforce tenant invariants on all traversed nodes/edges or apply an explicit cross-tenant sharing policy.

### Exercise 22 — Firestore Admin SDK

Client rules block tenant B, while the backend Admin SDK returns B.

**Question:** Why?

**Hint:** Server/admin credentials follow a different privilege path; the backend must enforce AuthZ itself.

### Exercise 23 — Revoked roles

U1 is removed from tenant A, yet the authorization cache grants `ALLOW` for 1 hour.

**Question:** What is the issue?

**Hint:** Revocation lag violates freshness expectations when policy demands faster cutoffs.

### Exercise 24 — Async contexts

A `CompletableFuture` runs on a reused thread and reads a stale `ThreadLocal tenantId`.

**Question:** How to fix?

**Hint:** Pass an immutable verified context explicitly via framework propagation instead of shared mutable thread state.

### Exercise 25 — Idempotency

Both A and B send the key `create-order-100`.

**Question:** Can the ledger key solely on this string?

**Hint:** No; scope by tenant and operation type.

### Exercise 26 — Report exports

An export contains only A's data, yet the download URL lacks permission checks when fetched.

**Question:** What is the risk?

**Hint:** Anyone holding the link can download it; enforce authorization and short expirations.

### Exercise 27 — Restores

You need to restore a single tenant from a shared backup into production.

**Question:** What must you watch out for?

**Hint:** Avoid overwriting other tenants, reconcile IDs, versions, deletes, outbox replays, and policies.

### Exercise 28 — Noisy neighbors

Tenant A drives 90% of traffic, spiking B's p99 latency.

**Question:** Is tenant isolation complete?

**Hint:** Data confidentiality may hold, yet performance isolation is missing.

### Exercise 29 — 404 vs 403

An API returns 403 when an ID exists in B and 404 when it does not exist anywhere.

**Question:** Does this leak information?

**Hint:** It can disclose resource existence; choose response policies based on your threat model.

### Exercise 30 — End-to-end design exercise

A Java SaaS platform uses a shared MongoDB `orders` collection, Redis L2 cache, Elasticsearch read model, DynamoDB idempotency ledger, and Kafka/outbox. Users may belong to multiple tenants, and permissions can be revoked at any time.

**Requirements:**

- Design a trusted `TenantContext` and membership checks.
- Choose MongoDB keys, indexes, queries, and conditional updates.
- Scope Redis cache keys and Search queries/aggregations.
- Scope DynamoDB idempotency PKs and event envelopes.
- Design exports, pagination, auditing, and revocation.
- Write at least 12 negative tests against cross-tenant reads and writes.
- Define incident handling and reconciliation steps if exposure occurs.
- Measure hot-tenant load and enforce resource quotas.

**Hint:** Combine deny-by-default, tenant-aware keys, operation-specific permissions, server-enforced scoping on every read/write path, versioned invalidation, isolated admin paths, negative security tests, and protected telemetry.

## 61. References and further reading

When implementing, always check documentation for **your exact product version, SDK, and deployment mode**:

- OWASP API Security Top 10 (BOLA/IDOR): https://owasp.org/API-Security/
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP Insecure Direct Object Reference Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html
- MongoDB authorization: https://www.mongodb.com/docs/manual/core/authorization/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- DynamoDB IAM fine-grained access control: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html
- AWS SDK for Java v2 DynamoDB: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html
- Cassandra CQL: https://cassandra.apache.org/doc/latest/
- Redis ACL: https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/
- Elasticsearch security: https://www.elastic.co/docs/
- OpenSearch security: https://docs.opensearch.org/
- Neo4j Java driver: https://neo4j.com/docs/java-manual/current/
- Couchbase security: https://docs.couchbase.com/
- Firebase Security Rules: https://firebase.google.com/docs/rules
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/

Use these sources as starting references. Never assume every engine has native row-level policies, every license tier includes document-level security, or server SDKs obey the same rules as client SDKs.

## 62. Conclusion

**Tenant isolation is a security invariant running across the entire data flow, not just a `tenantId` field added to JSON to satisfy a schema.** Multi-tenant systems must derive the tenant from verified identity and membership, evaluate permissions per action and resource, and push that scope directly into database queries and mutations. Even a legitimately authenticated user must never access another tenant's data, and an admin role in tenant A confers zero rights in tenant B.

In NoSQL systems, pay special attention to **tenant-composite keys, conditional writes, secondary indexes, MongoDB aggregations/`$lookup`, Cassandra partition keys, DynamoDB GSIs, Redis cache namespaces, Search aggregations/vector retrieval, and graph traversals**. Side paths such as pagination, counts, exports, backups, events, async jobs, and telemetry can also break isolation even when primary `GET` endpoints are airtight.

Strong engineering combines **deny-by-default, least privilege, query scoping, version-aware authorization, negative security tests, auditing, and incident runbooks**. Only when every access path upholds tenant boundaries and verifies record permissions at enforcement points can a system achieve **data confidentiality, business correctness, and safe scalability** together.
