# Application-Owned Referential Integrity Boundaries in Spring Data Couchbase

A `Shipment` document containing an `orderId` field does not mean Couchbase automatically verifies that the Order exists. An `Order` document holding `customerId` does not prevent deleting the Customer, changing a Customer ID, cascade-deleting Orders, or forcing all referencing documents to update together. Unlike a relational schema declaring foreign keys and `ON DELETE` rules, links in Couchbase's document model are largely **data conventions and business invariants that the application must enforce**.

That does not mean Couchbase lacks mechanisms supporting correctness: KV inserts by document ID, CAS, optimistic locking, SDK transactions, SQL++, and indexes all play vital roles. Yet **each mechanism protects a specific boundary**. A successful transaction does not create a global foreign key across every writer in the system; a fast index does not guarantee business-key uniqueness; `@N1qlJoin` does not police `save` or `delete`; and checking whether a parent exists before writing a child still leaves a race window.

This lesson belongs to the **Relationships and JOINs** chapter of the **SPRING_DATA_COUCHBASE** module. Within building a Couchbase access layer using Spring Data, document mapping, repositories, `CouchbaseTemplate`, and SQL++, you will design explicit invariants across buckets/scopes/collections, choose KV/Query/reactive paths, handle TTL, CAS, and transactions, and build reconciliation—so linked data is **accurate on write, clear on read, and recoverable when a step fails**.

Examples illustrate common Couchbase Server/Java SDK/Spring Data Couchbase patterns and capabilities. Exact class names, Transaction APIs, index/consistency options, and association behaviors vary by version; verify against your actual dependencies and Server. This lesson assumes neither a running production cluster nor automatic referential integrity guarantees.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **document value validation**, **document ID uniqueness**, **query predicates**, **optimistic concurrency**, **transactions**, and **business referential integrity**.
2. Define invariants for 1:1, 1:N, and N:M relationships: existence, tenant alignment, valid state, uniqueness, update permissions, and deletion policies.
3. Choose embedding, ID references, business-key references, or edge documents based on aggregate boundaries and data lifecycles.
4. Explain why **check-then-write**, **check-then-delete**, and disconnected mutations suffer races; design guard/state transitions, CAS, transactions, or compensating workflows accordingly.
5. Enforce uniqueness via deterministic document IDs and `insert-if-absent`; recognize limits when business keys span multiple documents or keyspaces.
6. Design read paths for missing, soft-deleted, expired, or cross-tenant references; know when to use `LEFT JOIN` instead of `INNER JOIN`.
7. Understand that TTL, `@N1qlJoin`, GSIs, `REQUEST_PLUS`, and reactive APIs **do not automatically create foreign keys, cascades, or transactional snapshots**.
8. Build migration, reconciliation, metrics, and integration tests to detect and repair broken links safely.

## 2. Data Scope: Independent Collections

Assume the `commerce` bucket and scopes:

```text
commerce
├── crm
│   └── customers
└── sales
    ├── orders
    ├── shipments
    ├── memberships
    └── relationship_events
```

Customer document (ID `customer::TENANT-A::42`) in `commerce.crm.customers`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "displayName": "Nguyen An",
  "state": "ACTIVE",
  "deleted": false
}
```

Order document (ID `order::TENANT-A::1001`) in `commerce.sales.orders`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerId": "customer::TENANT-A::42",
  "customerCode": "C-42",
  "customerNameAtPurchase": "Nguyen An",
  "state": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "items": [
    { "sku": "SKU-42", "quantity": 2, "priceAtPurchase": 350000 }
  ]
}
```

Shipment document (ID `shipment::TENANT-A::S-7`) in `commerce.sales.shipments`:

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderId": "order::TENANT-A::1001",
  "trackingNumber": "TRACK-7001",
  "state": "IN_TRANSIT",
  "createdAt": "2026-11-21T08:00:00Z"
}
```

In a multi-tenant system, the same `ORD-1001` or `C-42` can be valid in different tenants. Hence `customerCode` and `orderNumber` are not globally unique keys. A **document ID** identifies one document within a **specific keyspace**; scopes and collections cannot be ignored when designing lookups.

`Customer`, `Order`, and `Shipment` documents exist independently. Even when `customerId` looks like a valid ID string, writing an Order **does not automatically issue** a KV GET, insert a Customer, or lock the Customer against deletion.

## 3. Referential Integrity Is a Set of Explicit Invariants

### 3.1. "Has a Reference" vs. "Valid Reference"

A field:

```json
{
  "orderId": "order::TENANT-A::1001"
}
```

may satisfy Java validation like `@NotBlank` yet still fail to guarantee:

- The Order actually exists in `commerce.sales.orders`.
- The Order belongs to the same tenant as the Shipment.
- The Order is in a state allowing Shipment creation.
- The Order has not entered a deletion workflow.
- The acting user has permission to create a Shipment for that Order.
- The Order will still exist after writing the Shipment.

A complete invariant specifies **target resource, tenant scope, valid state, verification timing, and concurrency handling**.

### 3.2. Sample Invariant Matrix

| Relationship | Invariant to Protect | Policy on Violation |
| --- | --- | --- |
| Order → Customer | Customer shares tenant; allowed when Order is created | Reject or use guest/snapshot per domain rules |
| Shipment → Order | Order exists and is not `DELETING`; Shipment shares tenant | Block Shipment; surface error or conditional retry |
| Customer 1:1 Preferences | At most one preferences document per Customer | Deterministic ID + KV insert-if-absent |
| User–Team membership | No two active memberships for same user/team/tenant | Deterministic edge ID or guard; rejoin policy |
| Order → Embedded items | `quantity > 0`, valid snapshot prices | Validate and update within single Order document |
| Payment → Order | Never record payment twice for same idempotency key | Idempotency key + write transaction/workflow |
| Order deletion | Preserve required historical data; explicit child lifecycle | Controlled RESTRICT/DETACH/CASCADE/ARCHIVE |

Never impose a blanket "every reference must exist forever" policy across all relationships. Historical records may intentionally retain an ID after a personal profile is purged; an active Shipment generally cannot lack a valid Order.

### 3.3. Strong Invariants vs. Periodically Reconciled Invariants

**Strong invariant:** must hold the moment an operation is acknowledged as succeeded—for instance, never accept creating a Shipment for a `DELETING` Order.

**Eventual invariant:** permits measurable, repairable transient states—for instance, a `shipmentCount` read model updating slightly after Shipment creation events.

Never lump both under "integrity" without stating SLAs. When a financial transaction demands atomicity, "a job will fix it later" is unacceptable; when a recommendation list only needs eventual accuracy, multi-document transactions add needless cost.

## 4. Responsibility Matrix: What Couchbase Guarantees vs. What the App Must Do

| Mechanism | Can Support | **Does Not Guarantee Automatically** |
| --- | --- | --- |
| KV document ID | Reading/writing by exact key; `insert` detects existing ID | Uniqueness on non-ID business keys; cross-collection foreign keys |
| Java schema validation | Types and field rules across writers using the validator | Compliance by external writers/CLI/imports; target existence |
| Secondary / GSI indexes | Fast field search, filtering, query sorting/joining | Relational-style unique constraints; blocking parent deletion |
| SQL++ `JOIN`/`NEST` | Combining documents by ID or JSON conditions | Creating, updating, deleting, or validating references on write |
| `@N1qlJoin` | Declaring association fetch rules in Spring Data | JPA-style cascades, foreign keys, default transactions |
| CAS / `@Version` | Detecting concurrent edits on the document being written | Atomic invariants spanning multiple documents |
| Couchbase transactions | Atomic commit/rollback across participating operations in scope | Writers outside transactions obeying business invariants |
| TTL | Expiring documents per policy | Cleaning incoming references or preserving historical truth |
| GSI scan consistency | Controlling index freshness requirements for one query | Multi-request transaction snapshots, FKs, or uniqueness |
| Reconciliation jobs | Detecting/fixing drift per policy | Zero drift before the job runs |

**Critical boundary:** a unique document ID inside a collection is a useful storage property, yet does not enforce a "unique business key" if writers can insert two different IDs containing the same `customerCode`.

## 5. Set Aggregate Boundaries Before Choosing a JOIN Method

### 5.1. Shared Lifecycle: Consider Embedding First

If an Order has a few `items` tied strictly to one invoice, with price/quantity snapshots changing alongside the Order, embedding is straightforward:

```json
{
  "orderNumber": "ORD-1001",
  "items": [
    { "lineId": "L1", "sku": "SKU-42", "quantity": 2 }
  ]
}
```

When updating the Order via a CAS-protected mutation, embedded items reside **inside the same document**. No JOIN is needed to read them; invariants like "every item quantity must be positive" are validated right before replacing the document.

**Yet embedding does not fit every relationship:**

- Unbounded arrays cause oversized documents, contention, and heavy rewrites.
- Children have a vastly different lifecycle or TTL from the parent.
- Children are accessed independently, need pagination, or mutate frequently.
- Multiple parents share references to a single entity.

### 5.2. Independent Lifecycles: Use ID References

Shipments typically carry their own IDs, delivery states, events, and retention. `Shipment.orderId` links two independent documents, making child queries convenient while **shifting Order existence checks onto the application layer**.

One read path:

```text
Order (ID o1)
    |
    | Shipment.orderId == o1
    v
Shipments (s1, s2, ...)
```

and the write path can differ. The Shipment list API uses an index on `tenantId/orderId`; the Shipment creation API must verify the parent is valid **at write time**.

### 5.3. Business Keys vs. Document IDs

Query:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = "TENANT-A";
```

uses a **business key**. If Customers duplicate `(tenantId, customerCode)`, one Order can match multiple Customers. If a Customer changes code, older Orders stop matching.

If Order stores `customerId`:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

key lookups are more explicit; yet the ID can still be wrong-tenant, deleted, or in another collection. Choosing ID references helps stabilize identity management, **without creating automatic referential integrity**.

## 6. Deterministic IDs to Protect Uniqueness of a Relationship

### 6.1. One Customer Preferences per Customer

Suppose each Customer has at most one Preferences document in `crm.customer_preferences`. An ID scheme:

```text
customer-preferences::<tenantId>::<customerId-encoded>
```

Every writer must derive the identical ID for the same Customer. On creation, use **KV insert-if-absent**, never `upsert` to "create if missing":

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public boolean createPreferencesOnce(
        Collection preferences,
        String preferencesId,
        JsonObject data) {
    try {
        preferences.insert(preferencesId, data);
        return true; // No document existed with this ID previously.
    } catch (DocumentExistsException alreadyExists) {
        return false;
    }
}
```

This pattern protects **document ID uniqueness inside that collection** as long as all writers follow the ID rule. It does not check whether Customer exists or shares the tenant; add invariants/validation and operation boundaries for those.

### 6.2. Canonicalization Is Part of the Constraint

If IDs derive from `customerCode` or email, specify:

- Data types: does `"042"` differ from `42` or `"42"`?
- Casing, whitespace, and Unicode normalization.
- Whether tenant is mandatory in the uniqueness scope.
- Whether delimiters can appear inside raw input values.
- Whether sensitive business keys must be hashed to avoid leaking PII in document IDs or logs.
- When business keys change, should the ID change or remain a stable surrogate ID?

Never concatenate `tenant + ":" + code` naively if two distinct pairs could collide onto the same ID. Use explicit encoding or ID schemas, collision tests, and versioning rules.

### 6.3. Guard / Claim Documents for Business-Key Uniqueness

If Customers use random IDs yet `(tenantId, customerCode)` must be unique, you can maintain a **claim** in a keyspace:

```text
customer-code::<tenantId>::<normalizedCustomerCode>
    -> customerId
```

A writer claims the key via `insert-if-absent`. However, **inserting a claim and then inserting the Customer in two separate commands** opens a failure window: the claim may exist without a Customer, or vice versa. Use supported transactions or stateful workflows with idempotency and reconciliation.

When using claims, every writer (APIs, imports, event consumers, migrations) must obey the protocol. A single writer bypassing claims can still create duplicate Customers.

## 7. Check-Then-Write Boundaries: TOCTOU Does Not Vanish with `findById`

This is a common bug:

```java
SalesOrder parent = orderRepository.findById(orderId)
    .orElseThrow(() -> new IllegalArgumentException("Order not found"));

if (!"PAID".equals(parent.getState())) {
    throw new IllegalStateException("Order not ready");
}

shipmentRepository.save(new Shipment(orderId, trackingNumber));
```

This is **abbreviated service pseudocode**, not a production-ready method to copy verbatim. It shows two independent operations:

1. Read Order, validate state.
2. Write Shipment.

Between the two steps, another thread can start deleting the Order or transition it to `CANCELLED`.

### 7.1. Race Timeline

```text
T1  Service A: GET Order -> PAID
T2  Service B: Order PAID -> DELETING
T3  Service A: INSERT Shipment
T4  Service B: DELETE Order
---------------------------------
Result: Shipment points to an Order that is no longer valid
```

Checking before writing is necessary yet **insufficient when competing creators and deleters lack a shared protocol**.

### 7.2. Two Valid Design Choices

**A. Strong invariant:** design a shared guard/state transition and ensure both creators and deleters participate in the same synchronization mechanism, using transactions or optimistic conflicts where supported.

**B. Eventual invariant:** accept a `PENDING` Shipment state, withholding publication until parent confirmation; if the parent was deleted, compensating/reconciliation workflows cancel or clean up the Shipment.

Never label option B "atomic." Nor should you call option A safe merely from slapping `@Transactional` on a method if the transaction manager/runtime is misconfigured or another writer bypasses the protocol.

## 8. Child Creation Protocol with a Parent Guard

### 8.1. Parent State as a Lifecycle Signal

An Order may carry:

```json
{
  "state": "PAID",
  "relationState": "OPEN",
  "childGeneration": 7
}
```

Under domain rules:

- Create Shipments only when `relationState = "OPEN"`.
- Order deletion/closure first transitions `relationState` to `CLOSING`.
- Only after blocking new Shipments via the **shared protocol** does the system process remaining Shipments and complete `CLOSED`/deletion.

`childGeneration` is one way to model relationship phase versioning; Couchbase does not supply it automatically. If child writers merely **read** `relationState` and write independently, the race persists.

### 8.2. Shared Contention Point Required for Strong Invariants

A stronger protocol can use transactions:

```text
CREATE SHIPMENT TRANSACTION
  - Read Order
  - Verify tenant + relationState == OPEN
  - Update guard/version on Order
  - Insert Shipment with deterministic ID

CLOSE ORDER TRANSACTION
  - Read Order
  - Update guard/version from OPEN -> CLOSING
  - Commit
```

When both competing operations modify the same guard document inside transactions, conflict detection forces one side to retry instead of allowing blind concurrent writes on separate documents. Check your Couchbase version's actual transaction behavior and retry/exception semantics.

**Core note:** A transaction that merely **reads** Order and **writes** Shipment may fail to prevent phantom races if deletion and child creation do not contend on a shared guard or skip the protocol. Design the protocol and run concurrency tests—never rely on API names alone.

### 8.3. Idempotency on Retries

Shipment creation should carry a deterministic ID/idempotency key from the business request:

```text
shipment::<tenantId>::<shipmentRequestId>
```

If a transaction or network timeout leaves the client unsure whether commit succeeded, retrying with the same ID prevents creating duplicate Shipments. Still, distinguish:

- Retrying the **same business command**: recognize the processed duplicate and return its outcome.
- Two **distinct business commands**: can create two valid Shipments.
- Same ID with a **different payload**: report a conflict—never silently overwrite.

`insert-if-absent` guards duplicate IDs, while application-level idempotency logic must verify payloads and states.

## 9. 1:N Creation and Order Deletion: RESTRICT Cannot Be Just a SELECT COUNT

A naive proposal:

```sql
SELECT COUNT(1) AS shipmentCount
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = "TENANT-A"
  AND s.orderId = "order::TENANT-A::1001";
```

followed by:

```text
if shipmentCount == 0:
    delete Order
```

The flaw lies in **the gap between steps**: a Shipment can be inserted right after the count query returns 0. GSI lag can also hide a freshly written Shipment from field queries.

### 9.1. Multi-Step Protocol for RESTRICT

A safer workflow:

1. Transition Order from `OPEN` to `CLOSING` via CAS/transaction on the guard shared by all child writers.
2. When a Shipment writer sees `CLOSING`, it aborts insertion; if racing, the guard detects the conflict.
3. Scan existing Shipments using a read path matching freshness needs; handle or reject deletion accordingly.
4. Only after verifying no required children remain and no new writers are permitted, transition to `CLOSED` or hard-delete.
5. If deletion is blocked, keep a recoverable state or revert to `OPEN` per policy.

`CLOSING` is a **business workflow**. Couchbase does not stop a rogue writer from ignoring that state; every write path must share the service/protocol and be tested.

### 9.2. Never Read an Unbounded GSI and Assert Zero Children Exist

GSIs update asynchronously. For irreversible deletions, a `NOT_BOUNDED` query returning 0 does not prove no Shipment was just written.

When strong guarantees are needed, combine guard/transaction protocols, proper consistency levels, and reconciliation. `REQUEST_PLUS` improves query index freshness, yet **does not lock predicate ranges** against new inserts after `COUNT` finishes.

## 10. DETACH, CASCADE, ARCHIVE: Business Choices

| Policy | Meaning | When Used | Risks |
| --- | --- | --- | --- |
| `RESTRICT` | Block deletion while required links exist | Active shipping Orders, in-use resources | Races if check-then-delete is naive |
| `DETACH` | Keep child while clearing/invalidating reference | Optional links, wishlists, saved searches | May weaken traceability |
| `CASCADE` | Workflow-driven delete/mark of related children | Co-lifecycle dependent data | Deleting records with independent retention; partial failures |
| `ARCHIVE` | Keep snapshot/audit, restrict live source access | Invoices, historical records | PII, TTL, permissions, retention rules |

### 10.1. Multi-Document CASCADE Is Not One `delete(orderId)` Call

If an Order has 20,000 Events, "cascading deletion" spans multiple batches. A single gigantic transaction hits resource and timeout limits; instead, design:

```text
Order OPEN -> DELETING
    |
    +--> block new child creation via guard
    |
    +--> process Shipment batches
    |       +--> process related Events
    |
    +--> persist progress/checkpoint
    |
    +--> verify completion
    |
    +--> Order DELETED / archived
```

Each batch must be **idempotent**, retryable, and authorized; never hard-delete the parent upfront hoping children vanish on their own.

### 10.2. Deletion Workflows Must Never Leak Data

When a Customer requests erasure of personal data, account for copies in Orders, read models, caches, event payloads, logs, and downstream systems per applicable rules. Retaining "historical snapshots" is valid only when retention policies permit.

Never label code `ON DELETE CASCADE` in a way that misleads maintainers into thinking Couchbase performs cascading automatically.

## 11. Changing References: Updating One Field Can Affect Multiple Invariants

Suppose an Order moves from Customer C-42 to C-99 due to an account merge.

**Unsafe update path:**

```java
order.setCustomerId(newCustomerId);
orderRepository.save(order);
```

Without checks:

- Does `newCustomerId` belong to the same tenant?
- Is the new Customer ACTIVE or soft-deleted?
- Is the user authorized to reassign Customer on a paid Order?
- Should Order snapshots change or stay locked to purchase-time values?
- Is a sync job modifying the Order concurrently?
- Must read models or `customerCode`-based queries also update?

### 11.1. CAS Protects Against Overwriting Concurrent Order Edits

Spring Data Couchbase supports `@Version` for optimistic locking:

```java
import org.springframework.data.annotation.Version;

@Version
private Long version;
```

When two flows save an Order from the same stale version, optimistic locking detects the conflict under supported mappings. Yet CAS/`@Version` **does not validate the new Customer**, nor does it update Preferences or related read models.

On conflict, re-read the Order, re-verify permissions and reference-transfer rules against the latest state, then perform bounded retries or return conflict. Never blindly retry in a loop just to force an update over someone else's business change.

### 11.2. Updating Multiple Sources of Truth

If Order stores both `customerId` and `customerCode`, clearly define:

- Which ID is the **authoritative relationship source**.
- Whether `customerCode` is a snapshot, alias, or live search key.
- Who/what updates the secondary field when the ID changes.
- Whether `ON KEYS` reads and `customerCode` ANSI JOINs must agree.

Dual references raise drift risk. Unless clearly justified, avoid maintaining two unmanaged sources of truth.

## 12. SDK Transactions: Providing Atomicity, Not Automatic Invariants

In Couchbase Java SDK versions providing the Transactions API, a transaction block groups supported operations to commit or roll back together. Use it when **multiple document states must change as one unit**.

### 12.1. Example Guarded Shipment Creation Flow

Pseudocode highlighting **business steps inside a transaction**:

```text
transactions.run(context -> {
    order = context.get(orders, orderId)
    assert order.tenantId == authenticatedTenant
    assert order.relationState == OPEN

    context.replace(order, order.withGuardRevisionIncremented())
    context.insert(shipments, stableShipmentId, shipmentBody)
})
```

This is **pseudocode**, not a verbatim compilable Java SDK snippet. Real code requires `TransactionGetResult`, serialization, exception semantics, and version-appropriate `context` calls.

Because both creator and deleter mutate Order's guard, transactions catch conflicts—provided **both write paths obey** the protocol. If a rogue job deletes the Order directly via KV outside the protocol, the invariant can still break.

### 12.2. Key Rules for Designing Transactions

- Include only operations genuinely requiring atomicity inside transactions.
- Never invoke irreversible external HTTP/queue side effects inside a transaction expecting rollback to undo them.
- Transaction retries must be idempotent; SDKs may re-execute the lambda on contention.
- Never rely on side effects inside a transaction lambda running exactly once.
- Verify transaction limits, durability, timeouts, consistency, and query behavior in your version.
- If non-transactional writers exist, add separate gates/policies to preserve invariants.

### 12.3. Transactions Alone Do Not Guarantee Unique Query Predicates

Suppose two transactions concurrently run:

```sql
SELECT META(c).id
FROM `commerce`.`crm`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.customerCode = "C-42";
```

both can observe "zero records" in isolation and then insert Customers under **two distinct IDs** if no shared lock/key rule exists. Never treat an emptiness check inside a transaction as a predicate-range **unique constraint**.

For stronger uniqueness, use **a deterministic ID or single claim/guard key that all writers contend on**, paired with transactions/protocols for multi-document writes.

## 13. When Transactions Cannot Span Everything: Sagas and Outbox

Across microservices, a business flow might create an Order in Couchbase, call a shipping carrier API, and publish events elsewhere. Couchbase transactions cannot roll back an external carrier booking already sent over HTTP.

### 13.1. State Machines and Compensation

Example:

```text
Order PAID
   |
   v
Shipment PENDING
   |
   +--> Partner API accepted --> Shipment ACTIVE
   |
   +--> Partner timeout -----> retry/idempotency check
   |
   +--> Partner rejected ----> Shipment FAILED / compensate
```

States must carry clear semantics. `PENDING` must never appear as `ACTIVE` simply because the document exists. If the Order disappears mid-flow, enforce agreed guards and compensating policies across writers.

### 13.2. Outbox to Prevent "DB Committed, Event Lost"

An outbox design persists business state and outgoing event records inside the same supported transaction boundary. A worker publishes events **after commit**, tracking delivery status and retries.

```json
{
  "_class": "relationshipEvent",
  "eventId": "evt::TENANT-A::shipment-request-723",
  "tenantId": "TENANT-A",
  "type": "SHIPMENT_CREATED",
  "aggregateId": "order::TENANT-A::1001",
  "shipmentId": "shipment::TENANT-A::S-7",
  "deliveryState": "PENDING"
}
```

Consumers must be idempotent because retries and redeliveries happen. Outbox alone does not guarantee "exactly once" external side effects; combine idempotency keys, state reconciliation, and deduplication.

### 13.3. Do Not Confuse Eventual Consistency with Solved Failures

When two documents temporarily diverge for seconds while a workflow finishes, define:

- Explicit transitional states.
- Completion SLAs and timeouts.
- API behavior while `PENDING`.
- Retry/backoff and dead-letter/review queues.
- Metrics for backlog size and pending age.

"Having events" without completion checks, retries, or reconciliation is not an operationally sound integrity design.

## 14. TTL and Deletion: Reference Lifecycles Do Not Follow Target Lifecycles Automatically

### 14.1. Dead References Caused by TTL

If Customer has a 30-minute TTL while Orders stay 7 years:

```text
T0 Customer created, expiry=30m
T1 Order paid, customerId saved
T2 Customer expired
T3 Order still exists; customerId still present
```

No default Couchbase behavior clears `order.customerId` or cascade-deletes Orders when Customer expires. When Customers have short retention, Orders need snapshots or policy-driven display fallbacks.

### 14.2. Separate "No Match" from Historical Cause

KV `DocumentNotFoundException` occurs alike for never-created, deleted, and expired IDs. An unmatched `LEFT JOIN` cannot tell them apart either. To report "deleted" or "expired" truthfully, maintain reliable, policy-compliant audits, events, or business tombstones.

Never catch every exception as "not found." Timeouts, RBAC denials, and cluster outages require separate classification.

### 14.3. TTL and Caches / Read Models

Systems with Customer caches or read models must answer:

1. When the source expires via TTL, does the cache still serve data?
2. When read access to Customer is revoked, can stale names still leak from cache?
3. Are historical snapshots legal and semantically accurate?
4. Can a claim/guard TTL expire **before** the protected business resource?
5. After a claim expires, could another writer seize the same business key and create "logical duplicates"?

In particular, **never assign short TTLs to uniqueness guards** when business documents hold exclusive keys longer. Expiring a guard does not safely release a business key.

## 15. Soft Deletes and Multi-Step Deletion Workflows

### 15.1. Soft Delete Preserves the Document While Changing Validity

Customer:

```json
{
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "state": "INACTIVE",
  "deleted": true,
  "deletedAt": "2026-11-24T12:00:00Z"
}
```

is still returned by KV GET and SQL++ JOIN. If domain rules state "new Orders may only reference ACTIVE Customers," services must check `state`/`deleted` and block writers per protocol—never rely on document existence alone.

### 15.2. Avoid Deleting the Parent Before Processing Children

Designed flow:

```text
Parent ACTIVE -> DELETING
    |
    +--> reject new child writes via guard
    +--> process child batches idempotently
    +--> record checkpoint
    +--> reconcile
    +--> Parent DELETED / archived
```

If interrupted midway, `DELETING` plus checkpoints let workers resume safely. Hard-deleting the parent first strands unprocessed children as hard-to-diagnose orphans.

### 15.3. Never Retain PII Solely to Keep a Link Alive

Historical Orders may need invoice retention without retaining every personal Customer detail. Define snapshot purpose, consent, retention, audit, and erasure rules before choosing `ARCHIVE`.

`customerNameAtPurchase` helps invoices, yet is not automatically exempt from deletion rules forever.

## 16. Read Paths When Linked Data Is Invalid

### 16.1. `INNER JOIN` Can Drop Parents

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId;
```

If Customer is missing, Order drops out. This is valid only when business rules explicitly **exclude Orders lacking a valid Customer**.

For lists of paid transactions, losing Orders when Customers expire distorts financial reports.

### 16.2. `LEFT JOIN` Retains Parents for Fallback Handling

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       o.customerId,
       o.customerNameAtPurchase,
       c.displayName AS currentCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId;
```

`currentCustomerName` evaluates to `MISSING` when unmatched, distinct from JSON `NULL`. DTOs must handle both. Never fall back to Customer data from another tenant.

### 16.3. ANSI Outer Joins and Right-Side Predicates

If Order stores `customerCode`:

```sql
SELECT META(o).id AS orderId,
       c.displayName AS activeCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
 AND c.deleted = FALSE
WHERE o.tenantId = $tenantId;
```

Putting `c.deleted = FALSE` in `ON` matches only non-deleted Customers while **preserving unmatched Orders**. Moving it to `WHERE` drops unmatched Orders because `c.deleted` fails.

Include `tenantId` in `ON` whenever business keys are tenant-scoped. JOIN indexes never act as authorization.

### 16.4. Fallbacks Must Not Lie

You can write:

```sql
IFMISSINGORNULL(
  c.displayName,
  o.customerNameAtPurchase,
  "Customer details unavailable"
)
```

yet the fallback string **does not determine** whether Customer was deleted, expired via TTL, or lacked data. When root cause must be shown, maintain dedicated audits/tombstones with proper read permissions.

## 17. GSI Consistency: Query Freshness Does Not Equal Strong Integrity

### 17.1. KV and Index-Backed SQL++ Have Different Freshness

`findById` by document ID uses KV. Query:

```sql
SELECT META(s).id AS shipmentId
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = $tenantId
  AND s.orderId = $orderId;
```

needs a supporting SQL++/index path. GSIs update asynchronously from KV mutations, so newly written Shipments may temporarily miss non-waiting index queries.

### 17.2. `NOT_BOUNDED`, `REQUEST_PLUS`, and What They Do Not Do

| Scan Consistency | Goal | Does Not Guarantee |
| --- | --- | --- |
| `NOT_BOUNDED` | Avoid waiting for indexes to catch up | Guaranteed read-after-write |
| `REQUEST_PLUS` | Wait for relevant index mutations at query time | Blocking another writer from inserting children right after |
| KV GET by ID | Read target document directly | Validity of every linked document |

Even right after a `REQUEST_PLUS` query sees "zero Shipments," a concurrent writer can insert a Shipment immediately afterward. Thus **read consistency never replaces race-safe write/delete protocols**.

### 17.3. Do Not Mistake Query Transactions for Foreign-Key Constraints

A transaction can run queries within supported API limits, yet that does not turn a SQL++ predicate into a global constraint blocking outside writers. Invariants require shared writer protocols, guards, or a single relationship owner.

## 18. Spring Data Mapping and Repositories: What Is Protected?

### 18.1. Entity with Reference and Optimistic Locking

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String customerId;
    private String orderNumber;
    private String customerNameAtPurchase;
    private String state;
    private String relationState;
    private Instant createdAt;

    // Constructors, getters, and setters omitted.
}
```

`@Version` provides optimistic concurrency on the Order document itself under supported Spring Data Couchbase versions; it **does not** touch Customers or Shipments.

### 18.2. Shipment Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("shipment")
@Scope("sales")
@Collection("shipments")
public class Shipment {
    @Id
    private String id;

    private String tenantId;
    private String orderId;
    private String orderNumber;
    private String state;

    // Constructors, getters, and setters omitted.
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ShipmentRepository
        extends CouchbaseRepository<Shipment, String> {

    List<Shipment> findByTenantIdAndOrderId(
        String tenantId,
        String orderId
    );
}
```

This queries children by field and needs a matching secondary index for SQL++. Calling `save(shipment)` does not validate that `orderId` exists; the service must check it.

### 18.3. `@N1qlJoin` Is a Fetch Mapping, Not a Write Constraint

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.N1qlJoin;
import org.springframework.data.couchbase.core.query.FetchType;

@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

**Mapping note:** This example relies on `orderNumber` present in both `SalesOrder` and `Shipment` JSON alongside `tenantId` to declare a business-key ANSI JOIN. `Shipment.orderId` remains the primary ID reference in the model; if `orderNumber` is also stored for JOINs, the application must synchronize both fields and enforce per-tenant uniqueness. When avoiding a duplicate business key, prefer explicit SQL++ `JOIN ... ON KEYS s.orderId` or KV lookups. Even with valid `on`, `@N1qlJoin` only **loads** associations; it creates no FK/cascade/unique constraint and guarantees no batching.

### 18.4. `CouchbaseTemplate`, Repositories, and Java SDK Must Share Policies

An app might save Orders via a repository, write Shipments via `CouchbaseTemplate`, and import Customers via the SDK. If one write path validates while another skips checks, invariants break.

Centralize relationship create/update/delete rules in an **application/domain service** or shared protocol library obeyed by every writer, backed by matching collection RBAC and event contracts.

## 19. Service Examples: Separating Validation from Commit Guarantees

### 19.1. Validating Before Creating a Shipment

Illustrative example:

```java
public void validateNewShipment(
        String authenticatedTenant,
        SalesOrder parent) {
    if (!authenticatedTenant.equals(parent.getTenantId())) {
        throw new SecurityException("Tenant mismatch");
    }
    if (!"PAID".equals(parent.getState())) {
        throw new IllegalStateException("Order not ready");
    }
    if (!"OPEN".equals(parent.getRelationState())) {
        throw new IllegalStateException("Order is closing");
    }
}
```

This clarifies domain rules, yet **does not** provide transactions or stop the Order from mutating after returning. To uphold strong invariants, Shipment persistence must coordinate with a guard/transaction or a serialized single owner.

### 19.2. Separate Explicit Outcomes

Result enum:

```java
public enum ReferenceCheckResult {
    VALID,
    NOT_REFERENCED,
    NOT_FOUND,
    INACTIVE,
    FORBIDDEN,
    TEMPORARILY_UNAVAILABLE
}
```

`NOT_FOUND` does not assert "deleted" or "TTL expired." Never collapse `FORBIDDEN` into `NOT_FOUND` in internal telemetry for convenience, even if public APIs mask existence per security policy.

### 19.3. Never Swallow Infrastructure Errors

Anti-pattern to avoid:

```java
try {
    return customerRepository.findById(customerId);
} catch (Exception anyError) {
    return Optional.empty(); // Wrong: timeout/RBAC turns into missing.
}
```

Instead, classify exceptions per your SDK/repository version, treating only true not-found states as absent while routing timeouts, permission denials, and serialization errors to error/observability paths.

## 20. Many-to-Many Relationships: Edge Documents and Membership Uniqueness

User-to-Team membership is N:M. Instead of keeping two mirrored ID arrays and updating both sides on every change, use `membership` documents:

```json
{
  "_class": "membership",
  "tenantId": "TENANT-A",
  "userId": "user::TENANT-A::U-7",
  "teamId": "team::TENANT-A::T-4",
  "role": "MEMBER",
  "state": "ACTIVE",
  "joinedAt": "2026-11-20T08:15:00Z"
}
```

Deterministic ID:

```text
membership::<tenantId>::<userId-encoded>::<teamId-encoded>
```

### 20.1. Required Invariants

1. User exists and is permitted to join the Team.
2. Team exists, shares the tenant, and accepts members.
3. At most one active membership exists per tenant/user/team tuple.
4. Only authorized actors can change `role` or `state`.
5. When User or Team is deleted, memberships follow explicit `RESTRICT`, `DETACH`, or cleanup rules.

`insert-if-absent` with deterministic IDs prevents duplicate membership documents for one tuple. If Users/Teams can be deleted concurrently, creators and deleters still need a reference-guard protocol as shown earlier.

### 20.2. Bidirectional Indexes

```sql
CREATE INDEX ix_memberships_by_team
ON `commerce`.`sales`.`memberships`(
    `tenantId`, `teamId`, `state`
);

CREATE INDEX ix_memberships_by_user
ON `commerce`.`sales`.`memberships`(
    `tenantId`, `userId`, `state`
);
```

These serve reading team members and user teams; they **do not** verify User/Team existence or enforce business-key uniqueness. For large associations, paginate via queries rather than loading unbounded `List` fields into entities.

### 20.3. Avoid Uncontrolled Duplication of Sources of Truth

If `team.memberIds` and `user.teamIds` are also stored alongside Membership, designate which is authoritative and which is a read model. Updating one side and forgetting the other creates persistent integrity drift; add events and reconciliation for derived copies.

## 21. Reconciling Existing Data: Detect, Classify, Repair

Even with solid write protocols, legacy data, manual imports, migrations, or old deployment bugs can leave dangling references. **Reconciliation** is required alongside endpoint checks.

### 21.1. Detecting Shipments Missing an Order

For children holding `orderId`, illustrative audit query:

```sql
SELECT META(s).id AS shipmentId,
       s.tenantId,
       s.orderId
FROM `commerce`.`sales`.`shipments` AS s
LEFT JOIN `commerce`.`sales`.`orders` AS o
  ON KEYS s.orderId
WHERE s.tenantId = $tenantId
  AND s.orderId IS NOT MISSING
  AND s.orderId IS NOT NULL
  AND META(o).id IS MISSING
LIMIT 100;
```

Results are **orphan candidates at query time**, not proof the Order was hard-deleted or expired. Recheck via KV, apply policy, and guard against races before mutating.

### 21.2. Detecting Cross-Tenant References

```sql
SELECT META(s).id AS shipmentId,
       s.tenantId AS shipmentTenant,
       s.orderId,
       o.tenantId AS orderTenant
FROM `commerce`.`sales`.`shipments` AS s
JOIN `commerce`.`sales`.`orders` AS o
  ON KEYS s.orderId
WHERE s.tenantId = $tenantId
  AND (
    o.tenantId IS MISSING
    OR o.tenantId IS NULL
    OR o.tenantId != s.tenantId
  )
LIMIT 100;
```

This is a privileged audit job, not a public endpoint query: because it inspects cross-tenant errors, isolate its permissions and scrub PII from logs.

### 21.3. Checkpointing and Resource Control

A job might run:

```text
Scan pages per tenant
  -> record candidate
  -> KV recheck parent
  -> classify: missing / inactive / mismatch / unavailable
  -> apply policy with CAS/transaction
  -> persist checkpoint and metrics
```

Never fire an unbounded cluster-wide scan. `LIMIT 100` does not guarantee few index entries are scanned; use `EXPLAIN`/Query Profile alongside stable keyset pagination and checkpoints.

### 21.4. Idempotency and Preventing Accidental Deletion

Track candidate state:

```json
{
  "id": "reconcile::TENANT-A::shipment::S-7",
  "tenantId": "TENANT-A",
  "referenceKind": "Shipment.orderId",
  "sourceId": "shipment::TENANT-A::S-7",
  "targetId": "order::TENANT-A::1001",
  "resolution": "NOT_FOUND_CANDIDATE",
  "action": "REVIEW",
  "attempts": 1
}
```

If an Order looked missing during scan yet was restored before repair, **recheck**. If the Shipment already updated `orderId`, CAS/`@Version` on Shipment prevents stale overwrites. Re-running the job must never wipe valid links.

## 22. Migrating Relationships: Dual-Write and Backfill Need Explicit Correctness Criteria

Suppose the old system used:

```text
Order.customerCode = "C-42"
```

and the new system moves to:

```text
Order.customerId = "customer::TENANT-A::42"
```

### 22.1. Phased Migration Process

1. **Audit:** find duplicate `(tenantId,customerCode)` Customers, missing Customers, type mismatches, and cross-tenant codes.
2. **Define IDs:** Customer IDs must be stable; never guess IDs for ambiguous business keys.
3. **Expand schema:** new Orders write `customerId` while keeping `customerCode` if older versions still read it.
4. **Backfill:** populate old Orders with unambiguous links; route unresolvable cases to a review queue.
5. **Track concurrent changes during backfill:** writers/consumers use idempotency and versions/checkpoints so fresh updates are not overwritten.
6. **Reconcile:** compare results between legacy ANSI JOINs and new `ON KEYS` joins on representative samples.
7. **Canary:** switch read paths for a small cohort/tenant; monitor not-found rates and cross-tenant mismatches.
8. **Contract:** drop `customerCode`/legacy indexes only once all writers, readers, and legacy jobs have cut over with rollback criteria satisfied.

### 22.2. Dual-Write Can Fail Between Two Fields or Documents

Updating two fields inside Order in **one document replace** keeps intra-document consistency simple compared to writing two separate collections. When also updating an independent Customer claim or read model, failure windows remain unless coordinated via transactions or workflows.

Never declare migration finished just because the backfill script exited; verify error queues, replays, live writes, and a post-switch observation period.

### 22.3. Changing Tenant or Ownership Is a Security Migration

Do not just edit `tenantId` or an ID prefix. Moving an entity across tenants impacts RBAC, queries, caches, scoped indexes, claim IDs, references, and audits. Require an approved workflow and full link reconciliation rather than a single `repository.save`.

## 23. Reactive Spring Data: Concurrent Writes and Read-After-Write

Reactive repositories schedule asynchronous I/O yet **do not create transactions** or serialize writers:

```java
Mono<Shipment> flow = reactiveOrderRepository
    .findById(orderId)
    .flatMap(order -> {
        validateNewShipment(tenantId, order);
        return reactiveShipmentRepository.save(shipment);
    });
```

This is **illustrative pseudocode** with application-defined `validateNewShipment` and beans. `flatMap` only sequences "read Order, then save Shipment" inside this pipeline; another request can still delete or change the Order concurrently.

### 23.1. Reactive Needs the Same Protocol as Synchronous Code

- When strong invariants are required, use transactions/guards or a single-writer protocol matching your reactive stack and version.
- Never fire-and-forget `.subscribe()` inside a handler and return success before writes complete.
- Never swallow all errors with `onErrorResume(error -> Mono.empty())`; timeouts and RBAC denials differ from missing references.
- Bound concurrency when creating/deleting many children, handle cancellation, and use idempotent retries.
- Track write counts and terminal outcomes rather than assuming an intermediate publisher guarantees commit.

### 23.2. Freshness When Querying Children After a KV Write

GSIs update asynchronously. A reactive SQL++ query reading children by field right after a KV write may observe stale index state under non-waiting consistency. `REQUEST_PLUS`/mutation consistency helps in supporting versions, yet **never replaces race-safe write/delete protocols**.

## 24. Observability and Accountability Across Every Writer

An invariant is only as strong as **the weakest write path**. Inventory every writer:

| Writer / Path | How It Can Break Invariants | Required Evidence |
| --- | --- | --- |
| Spring Boot REST API | Create Shipment for wrong Order or tenant | Validation, guards, integration tests |
| Batch imports | Bypass service, write duplicate business IDs | ID/claim rules and import tests |
| Scheduled cleanup | Delete parent while new child arrives | State transitions, checkpoints, CAS |
| Event consumers | Process duplicate or late events | Idempotency keys and versions |
| Admin scripts | Write directly bypassing validation | Runbooks, permissions, approvals, audits |
| Migrations | Change schema/IDs without backfill | Reconciliation and rollback |
| Read model updaters | Write drifted or out-of-order copies | Source versions, lag metrics |

### 24.1. Suggested Metrics

| Metric | Meaning |
| --- | --- |
| `reference.validation.failed` | Requests failing invariants on the write path |
| `reference.cross_tenant_blocked` | Requests blocked due to tenant mismatch |
| `reference.guard.conflict` | CAS/transaction conflicts on guards |
| `reference.orphan_candidates` | Suspect links flagged by scan jobs |
| `reference.orphan_confirmed` | Confirmed orphans after KV recheck |
| `reference.repair.success` | Repairs completed per policy |
| `reference.repair.retry` | Repairs hitting conflicts or transient errors |
| `relationship.workflow.pending_age` | Age of incomplete relationship workflows |
| `outbox.delivery.lag` | Event publish / read-model sync lag |
| `relationship.query.missing_ratio` | Unmatched lookup rate per endpoint/link type |

Never place raw `customerId`, `orderId`, or emails in metric labels; cardinality explodes and PII leaks. Log correlation/trace IDs while masking PII per policy.

### 24.2. Operational Error Classification

**NOT_FOUND** does not prove EXPIRED; **FORBIDDEN** must never be logged as "does not exist" internally; **UNAVAILABLE** from timeouts/query failures is not a data error; **INACTIVE** is a business state even though the document exists.

Public APIs may return 404 to mask resource existence per policy, while internal telemetry keeps classifications distinct and clear.

## 25. Testing Invariants: Essential Pipeline Scenarios

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Valid Shipment creation | `OPEN` Order, same tenant | Exactly one child created |
| Missing parent | `orderId` never created | Blocked or `PENDING` per policy |
| Cross-tenant parent | Tenant A Shipment pointing to Tenant B Order | Blocked, zero data leaked |
| `CLOSING` parent | Order mid-deletion | Rejects new children |
| Concurrent insert with same ID | Two requests sharing idempotency key | One logical operation; duplicate classified |
| Concurrent child create / parent delete | Both writers run simultaneously | Never "parent deleted with orphaned ACTIVE child" under strong invariants |
| Duplicate customer code | Two IDs sharing `tenant/code` | Caught by claim/guard or import test |
| Stale-version reference update | Two updates on same Order | CAS conflict, no lost update |
| Soft delete | Customer `deleted=true` | Rejected as active Customer |
| TTL expiry | Customer expires, Order remains | Never conflated with hard delete |
| GSI query lag | Freshly inserted Shipment | Read per SLA; never delete Order from stale count |
| `LEFT JOIN` missing | Order missing Customer | Preserves Order per contract |
| `INNER JOIN` missing | Order missing Customer | Confirms Order drops per semantics |
| Index missing/offline | Field-based link query | Surfaces plan/query error, not missing reference |
| Outbox retry | Redelivered event | Idempotent consumer |
| Reconcile race | Parent restored between scan and repair | Recheck + CAS prevents false detach |
| Legacy writer bypass | Import skipping guard | Blocked by RBAC/process or caught by audit |
| Reactive cancellation | Client cancels request | Never reports success without commit; workflow recovers |

### 25.1. Concurrency Tests Must Induce Controlled Races

A sequential unit test "Order exists → save Shipment" proves nothing about concurrent deletes. Use integration tests with synchronization barriers to force interleaving:

```text
Worker A: validate/prepare Shipment
                 |
           synchronization barrier
                 |
Worker B: close/delete Order
                 |
Worker A: attempt insert/commit
```

Verify final state, transaction conflicts, retries, and guard state. Never run destructive concurrency tests in production.

### 25.2. Version Upgrades Need More Than Compilation

When upgrading Couchbase Server, Spring Data, or the SDK, verify:

- `@Version` and CAS mapping still behave accurately.
- SQL++ generated by repositories and `@N1qlJoin` did not shift unexpectedly.
- Transaction APIs, retries, and exception classes.
- Scope/collection/TTL mappings.
- `EXPLAIN` and Query Profile on audit queries.
- RBAC roles, service accounts, and non-framework writers.

## 26. Hands-On Exercise: Building and Verifying a Shipment → Order Invariant

**Environment:** Test Couchbase bucket/scope/collection, supported Spring Data Couchbase and Java SDK versions, and authorized credentials. Run deletions, TTL tests, and race tests strictly in a lab.

### Step 1 — Write the Business Contract

Define explicitly:

```text
INVARIANT: Shipment.orderId must reference a valid Order
SCOPE: same tenant
STATE: Order.relationState must be OPEN when creating a child
UNIQUENESS: shipmentRequestId must not create duplicate shipments
DELETE: Order transitions to CLOSING before cleanup
FAILURE: timeout != not found; idempotent retries
VALIDATION: Order and Shipment creation must follow the shared protocol
```

Pick the guarantee level:

- **Strong:** requires verified guards/transactions or writer coordination.
- **Eventual:** uses `PENDING`, reconciliation SLAs, and withholds publishing until valid.

Never mix both guarantee levels ambiguously inside one contract.

### Step 2 — Create Lab Data

Create:

- Order `order::TENANT-A::1001` with `relationState=OPEN`.
- Order `order::TENANT-A::1002` with `relationState=CLOSING`.
- A Tenant B Order sharing the same `orderNumber` under a different ID.
- A valid Shipment for Order 1001.
- A Shipment intentionally referencing a non-existent Order ID (for audit testing only).
- Two requests carrying the same `shipmentRequestId`.

### Step 3 — Observe the Check-Then-Write Failure

Build a test service:

```text
read Order
if relationState == OPEN:
    insert Shipment
```

Use a concurrency barrier so a delete worker transitions the Order to `CLOSING` right after the read. Record the final state. The goal is **demonstrating the race**, never shipping this flawed pattern to production.

### Step 4 — Implement Guard/Transactions

Convert both workflows:

```text
Create child:
  transaction -> read Order, validate OPEN,
                 conflict-bearing guard update,
                 insert child by stable ID

Close parent:
  transaction -> read Order,
                 guard update OPEN -> CLOSING
  then cleanup / verify / close
```

Run both workflows concurrently. Measure conflicts and final state. If your SDK/version/edition/config lacks support for the planned option, document **the blocker and eventual protocol fallback** rather than claiming code is atomic.

### Step 5 — Run Audit Queries

```sql
SELECT META(s).id AS shipmentId,
       s.tenantId, s.orderId
FROM `commerce`.`sales`.`shipments` AS s
LEFT JOIN `commerce`.`sales`.`orders` AS o
  ON KEYS s.orderId
WHERE s.tenantId = "TENANT-A"
  AND META(o).id IS MISSING
LIMIT 100;
```

Find candidates, KV-recheck targets, and classify. Never hard-delete Shipments purely because an anti-join emitted a row. Assign severity by Shipment state and policy.

### Step 6 — Test Uniqueness Claims

Pick a `(tenantId,customerCode)` pair and fire two requests creating Customers with random IDs; observe duplicates without a guard. Then test a deterministic claim ID, `insert-if-absent`, and a transaction/workflow coordinating Customer + claim. Test the failure case where the claim exists yet Customer creation failed mid-way.

### Step 7 — Test TTL and LEFT JOIN

Create a temporary Customer with a short TTL in the lab and an Order referencing it. After expiration:

- Compare KV lookup vs. SQL++ `LEFT JOIN` by ID.
- Verify the Order remains while Customer fields are absent.
- Never report "hard deleted" from `NOT_FOUND` alone.
- Verify historical fallbacks and personal-data policies.

### Step 8 — Results and Report

| Test | Expected Invariant | Observed | Query/KV Count | Conflict/Error | Conclusion |
| --- | --- | --- | --- | --- | --- |
| Valid create | Same tenant, OPEN | Not measured | Not measured | Not measured | |
| Missing parent | Blocked or PENDING per policy | Not measured | Not measured | Not measured | |
| CLOSING parent | Zero new ACTIVE children | Not measured | Not measured | Not measured | |
| Concurrent create/delete | Holds strong invariant | Not measured | Not measured | Not measured | |
| Duplicate request | One logical shipment | Not measured | Not measured | Not measured | |
| Unique Customer claim | One logical business key | Not measured | Not measured | Not measured | |
| TTL + LEFT JOIN | Keeps Order, Customer optional | Not measured | Not measured | Not measured | |
| Reconciliation race | No false detach | Not measured | Not measured | Not measured | |

"Not measured" cells are for learners to fill during lab work; these are **not pre-run benchmark numbers**.

## 27. Diagnosing Relationship Implementation Bugs

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| New Shipment references a just-deleted Order | Check-then-write race | Parent guard and shared creator/deleter protocol |
| Child `COUNT` returns 0 yet children appear after delete | GSI lag or racing child insert | Guards, consistency, two-phase close, recheck |
| Two Customers share a code | Distinct IDs, no unique claim | Canonical keys + insert-if-absent/transaction |
| Claim exists without a Customer | Separate claim and entity writes failed mid-way | Transactions or reconciling workflows |
| Customer deleted despite `@Version` | CAS only protects the versioned document itself | Design cross-document invariants |
| Transaction used yet job breaks constraints | Writer outside protocol | Writer/permission audits, shared guards |
| `@N1qlJoin` returns empty when target deleted | No FK/cascade, unmatched fetch | Define fallbacks/retention |
| `LEFT JOIN` drops Orders | Customer filter placed in `WHERE` | Fix `ON`/`WHERE` semantics |
| Cross-tenant Customer joined | Wrong-tenant ID or ANSI join missing tenant | Dual-side validation and authorization |
| Partial delete workflow stalls | Missing checkpoints/retries | Saga states, idempotency, pending-age metrics |
| Claim TTL expires before Customer | Guard released prematurely | Align guard and resource lifecycles |
| Reference migration creates orphans | Incomplete backfill or drifted dual-writes | Phased rollout, reconciliation, rollback |
| Batch scan runs too slowly | Poor index/partitioning/checkpointing | `EXPLAIN`, keyset pagination, rate limits |
| Races still occur under `REQUEST_PLUS` | Scan consistency does not lock writers | Guard/transaction protocols |
| Reactive flow returns success before write finishes | Detached `subscribe()` or dropped errors | Compose publishers, await terminal signals |
| Retries create two Shipments | No deterministic idempotency key | Stable IDs, compare payloads/responses |
| Cache still returns deleted Customer | Broken read-model/cache invalidation | Retention rules, invalidation/refresh |
| New DDL index slows mutations | Write amplification / Index Service load | Prune indexes, weigh read/write trade-offs |

## 28. Self-Check Questions

1. What does a non-empty `orderId` guarantee, and what does it **fail** to guarantee?
2. Why is a Couchbase `JOIN` not equivalent to a foreign-key constraint?
3. When should you embed children inside a parent instead of splitting collections?
4. Why does a `(tenantId, customerCode)` index not create business uniqueness?
5. What scope of uniqueness do deterministic IDs and `insert-if-absent` protect?
6. Why does creating a claim and then creating a Customer in two separate calls leave a failure window?
7. In what scenario does check-then-write Shipment creation suffer TOCTOU?
8. Why can a transaction that only reads Order and inserts Shipment still fall short if deleters do not share a contention point?
9. Which step in `RESTRICT`/`CASCADE` does `OPEN → CLOSING` on the parent solve?
10. Why does `REQUEST_PLUS` not stop a Shipment from being inserted right after a `COUNT` query?
11. Which document does CAS/`@Version` protect, and which mechanisms does it not replace?
12. What problem does an outbox solve, and why do consumers still need idempotency?
13. Which fields should be preserved as historical snapshots instead of joining live data?
14. How must a uniqueness guard's TTL relate to the business entity's TTL?
15. Why can `INNER JOIN` drop valid Orders when a Customer expires via TTL?
16. How can a right-side predicate in `WHERE` cause a `LEFT JOIN` to lose parent rows?
17. When should you use KV `ON KEYS` vs. business-key ANSI JOINs?
18. If a cross-tenant Customer is resolved by ID, which layer must block returning the data?
19. Why are KV rechecks right before repair and CAS parent updates important?
20. Does an audit job returning orphan candidates prove the parent was hard-deleted?
21. Why should raw document IDs never go into metric labels?
22. For N:M memberships, why do deterministic edge IDs still need parent lifecycle protocols?
23. What are the core steps to migrate references from `customerCode` to `customerId`?
24. Name two concurrency test cases needed before rolling out a strong invariant.
25. Why does reactive `flatMap` not create a transaction?
26. Name three production metrics that reveal when a relationship protocol is failing.

## 29. References and Version Verification

When building real systems, consult documentation for **the exact versions** of Spring Data Couchbase, Java SDK, and Couchbase Server you deploy:

- [Spring Data Couchbase — Reference](https://docs.spring.io/spring-data/couchbase/reference/): document mapping, optimistic locking, repositories, operations, and queries.
- [Spring Data Couchbase — ANSI Joins](https://docs.spring.io/spring-data/couchbase/reference/couchbase/ansijoins.html): `@N1qlJoin`, `lks`/`rks` aliases, and fetch options.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `replace`, `remove`, CAS, and expiry.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction boundaries, retries, and SDK usage.
- [Couchbase Server — JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html): ANSI/key joins, `ON` predicates, inner/left semantics.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): inspecting query/index plans.

Guard and domain-state examples are **application design patterns**, not built-in Couchbase foreign-key features. If you need strong invariants, prove them with concurrent integration tests and audit every writer—never rely solely on compiling code or a single query returning expected rows.

## 30. Conclusion

**Referential integrity in a document model is an explicitly bounded application responsibility.** Couchbase supplies IDs, KV inserts, CAS, indexes, queries, and transactions to support you, yet it does not know on its own which Orders may accept Shipments, which Customers may be deleted, or which business uniqueness rules span collections. `@N1qlJoin` and SQL++ `JOIN` help **read relationships**, not enforce constraints on write.

For resilient relationships, start with **explicit invariants**, pick sound aggregate boundaries, use deterministic IDs/claims for uniqueness, put creators and deleters on a shared guard when strong guarantees are required, and use transactions or idempotent workflows across multiple documents. On read paths, handle absent data with clean semantics; in operations, pair migrations, reconciliation, telemetry, and race testing. Combining tenant/RBAC controls, TTL, CAS, and GSI consistency within their true boundaries ensures your system **not only joins data, but preserves relationship meaning and correctness across every change**.
