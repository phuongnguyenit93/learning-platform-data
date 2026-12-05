# Immutable Keys, Changing Keys, and Document Migration in Spring Data Couchbase

## 1. The Problem: Changing an Attribute Differs from Changing Document Identity

In Couchbase, a document is identified by its **document ID (key)** within a **collection**. With Spring Data Couchbase, the property annotated with `@Id` maps to the document ID, and operations such as `CouchbaseRepository.findById(id)` use that exact ID.

Suppose a commerce platform uses the key:

```text
order::acme::ORD-2026-0007
```

After a few months, the business wants to change the order's display code from `ORD-2026-0007` to `WEB-0007`. If the display code is also a component of the document ID, a business change triggers a **key change**:

```text
Before: order::acme::ORD-2026-0007
After:  order::acme::WEB-0007
```

To Couchbase, these are **two completely different IDs**. Changing the `@Id` property value in Java does not cause Couchbase to rename the old document, update references, or preserve metadata.

Therefore, an essential design principle is:

> **Once a document ID has been exposed to other services, treat it as an immutable identifier.** If you must move from an old key to a new key, execute it as a controlled migration workflow.

This lesson explains why immutable keys matter, the options when business identifiers change, workflows for migrating documents within the same or across collections, and how to control CAS, TTL, transactions, repositories, SQL++, and application traffic during transition.

## 2. What Does "Immutable" Mean?

An **immutable key** is a document ID determined when the entity is created and kept unchanged throughout the lifetime of *that same entity*. This does not mean the document body is immutable: content attributes can still be updated repeatedly.

Example:

```text
document ID: customer::acme::a9eaee95-5d6c-4776-b1fa-d0126b63106b

email:       old@example.com   -> new@example.com
displayName: Lan               -> Lan Anh
status:      active            -> suspended

document ID: unchanged
```

Benefits of immutable keys:

1. **Stable links:** other documents, caches, internal URLs, events, and audit logs can continue referencing the same ID.
2. **Direct KV lookups:** no need to hunt for a new ID after every business-code change.
3. **Reduced race-condition risk:** updating data does not require creating a new document and deleting the old one.
4. **Simplified idempotency:** retried requests can reuse the ID of the same entity.
5. **Decoupling identity from attributes:** email, name, display code, status, or organizational unit can evolve independently.

### 2.1. Choosing Components for a Durable Key

| Candidate component | Include in key? | Reason |
| --- | --- | --- |
| UUID issued once for the entity | Usually yes | Independent of mutable names/codes |
| Business code guaranteed never to change or be reused | Possible | Useful if APIs always know the code |
| Tenant ID | Possible | Separates identity when tenants share a collection; consider tenant transfers |
| Email, phone number, display name | Usually no | Mutable and risks exposing personal data |
| Order status, `updatedAt` | No | Volatile state data |
| CAS, `@Version` | No | Changes on every write |
| TTL duration | No | Lifecycle policy, not identity |
| `warehouseId` or `courseId` | Depends on model | Suitable if the combination defines one state and components are truly immutable |

The "immutable" requirement must rest on the **business contract**, not a field name. An `sku` might never change at one company yet be editable at another.

### 2.2. Immutable IDs vs. Recomputed Keys

The key `progress::<tenant>::<learner>::<course>` makes sense if each triple has only **one current progress document**. When a learner switches to another course, that is normally **the progress of a different combination**—a different entity—rather than changing the old progress record's ID.

Conversely, if business rules state that an "enrollment record" remains the same entity when switching courses, do not make `courseId` an immutable part of that record's ID. In that case, a surrogate ID such as `enrollment::<tenant>::<uuid>` is far more durable.

## 3. Namespaces and Uniqueness Scope: Keys Do Not Exist in Isolation

Couchbase organizes data as **bucket → scope → collection → document**. Document IDs must be unique **within a collection**, not across the entire cluster.

Example:

```text
commerce.sales.orders / order::acme::o-101
commerce.audit.events / order::acme::o-101
```

Identical ID strings do not mean the same document because they reside in **two different collections**.

A physical identifier must be understood in the context of its target collection. Changing keys within the same collection and moving a document to another collection are **two distinct scenarios**, though both require reviewing read paths, access control, and references.

**Prefixes like `order::` or tenant segments like `acme::` inside an ID are application conventions**; they do not create collections or enforce permissions. The service must authenticate and authorize the tenant before reading or migrating data. For tenant moves, verify authorization on both source and target tenants.

## 4. Does Couchbase Have a "Rename Document Key" Operation?

Among standard KV operations, Couchbase provides `insert`, `get`, `replace`, `upsert`, and `remove` by ID; **there is no single in-place KV rename-ID operation** analogous to renaming a file on a filesystem.

At the data layer, moving from `oldKey` to `newKey` generally requires:

```mermaid
flowchart TD
    A["Document at oldKey"] --> B["Read and verify content / CAS"]
    B --> C["Create document at newKey"]
    C --> D["Switch write paths and references"]
    D --> E["Verify read paths, content, and required metadata"]
    E --> F["Retire oldKey, delete or retain temporarily per plan"]
```

These steps are not automatically **a single atomic action**. If the system keeps writing to the old document while copying, the new copy can quickly go stale. If creating the new document succeeds but deleting the old one fails, both documents coexist. If deleting the old document happens before the new one succeeds, users can lose access.

**Do not edit `@Id` on a managed entity and call `save` assuming the old document will disappear.** Saving an entity with a different ID targets a different document; it does not automatically update all references to the old ID.

## 5. Three Strategies When Business Information Changes

Before running a migration, confirm whether you actually need to change the document ID.

### 5.1. Keep the ID and Update Attributes — Preferred Option

Suppose a customer uses:

```text
customer::acme::<customerUuid>
```

The email changes from `first@example.com` to `second@example.com`. Simply update the email fields in the body; the document key stays unchanged.

If APIs look up customers by email, use one of two mechanisms:

- A SQL++ lookup backed by an index on `tenantId` and `normalizedEmail`.
- Maintaining an email → customer ID mapping/reservation document if uniqueness and KV read paths are required.

With reservations, changing an email may require a transaction or compensation flow to update related documents. **Email uniqueness is a business constraint; it does not arise automatically just because customers have UUIDs.**

### 5.2. Keep the Primary Key, Add Aliases for Old or New Codes

If many clients still know `legacyOrderCode` while the system already uses a UUID, you can maintain a lookup mapping:

```text
order::acme::12e40c58-3f8e-4c57-bf68-49def12844b7
order-code-alias::acme::OLD-1007
order-code-alias::acme::WEB-1007
```

The alias body can point to the same `orderId`:

```json
{
  "docType": "order-code-alias",
  "tenantId": "acme",
  "orderId": "12e40c58-3f8e-4c57-bf68-49def12844b7"
}
```

When changing the display code, update the associated alias without **changing the Order's primary key**. This is a form of *indirection*: the display ID changes while the internal identifier stays immutable.

You must manage alias lifecycles: avoid unbounded alias chains, prevent code reuse from pointing to the wrong entity, set alias retention/TTL if needed, and keep mapping additions/deletions consistent.

### 5.3. Migrate to a New ID — When Change Is Unavoidable

Migration is genuinely necessary when:

- The legacy ID convention lacks a tenant namespace and risks collisions.
- Switching from a business key to a UUID, or changing prefix/delimiter.
- Moving collections due to a bucket/scope/collection redesign.
- Merging or splitting data domains forces a document to be identified under a different key.
- A business code used directly as the key must change and an alias compatibility layer is not viable.

At that point, create a **data migration plan** rather than treating it as editing a Java field.

## 6. Safe Migration Workflow: Prepare Before Copying

Before starting, clarify:

| Question | Why does it matter? |
| --- | --- |
| Which collection holds the old document? | Two collections can share the same ID |
| Where will the new document live? | Requires proper RBAC permissions and repository/template configuration |
| Who is still writing to the old key? | Prevents lost updates and stale copies |
| Do other documents store the old ID? | References must be updated or aliases maintained |
| Is TTL in effect? | Copying without expiry can retain data too long or expire it prematurely |
| Are there XATTRs, binary payloads, or special metadata? | Copying only the JSON body can drop data |
| Is atomicity required? | Copy, reference updates, and delete usually span multiple operations |
| Are older client/service versions running? | Legacy read paths may still depend on the old key |
| How do retries and rollbacks work? | Prevents bad copies or data loss on errors |

### 6.1. Split Migration into Checkpointed Phases

1. **Inventory:** determine current ID rules, document counts, sensitive data, TTLs, and referencing systems.
2. **Define the v2 contract:** prefix/namespace, delimiter, canonicalization, version, collision policy, and test vectors.
3. **Prepare the new read path:** support reading v2; during transition, optionally fall back to reading v1 after authorization checks.
4. **Control writers:** pause writes, route writers through one controlled path, or use transactions/coordinated updates.
5. **Conditional copy:** read the source document and create the target document with overwrite protection.
6. **Verify:** compare data, references, permissions, TTL, and read paths.
7. **Cutover:** switch all writers/readers to v2 and monitor errors and drift.
8. **Clean up v1:** delete only after data is verified and old services are retired or covered by compatibility layers.

If writes cannot be paused, the problem is harder: you must preserve **update ordering** and reconcile changes occurring after the copy. Merely enabling dual-writes in two places without error coordination/rollback risks diverging copies.

## 7. Java SDK Example: Copy Then Remove During a Write Freeze

Assume the application is in maintenance mode, **no writers are updating the source document**, both source and target store standard JSON, and the migration applies only to documents with no TTL or XATTRs to carry over.

The code below illustrates basic KV primitives; it is **not** a complete migration protocol safe for live concurrent writes.

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public final class BasicKeyMove {

    private BasicKeyMove() {}

    public static void moveJsonDuringMaintenance(
            Collection source,
            Collection target,
            String oldKey,
            String newKey) {

        if (oldKey.equals(newKey) && source == target) {
            throw new IllegalArgumentException(
                    "Cannot move to the same key in the same collection");
        }

        // 1. Read the source document and its current CAS.
        GetResult found = source.get(oldKey);
        JsonObject content = found.contentAsObject();

        // 2. Create only if the target key does not exist yet.
        // DocumentExistsException must be handled in the orchestration layer.
        target.insert(newKey, content);

        // 3. Delete the source only if CAS still matches.
        // If CAS changed, remove fails: handle the existing target copy,
        // and never blindly delete or overwrite data.
        source.remove(oldKey, removeOptions().cas(found.cas()));
    }
}
```

**Intentional limitations of this example:**

- Does not make copy and remove **atomic** on its own.
- Does not preserve CAS: the new document receives a new CAS.
- Does not automatically transfer TTL/expiry, XATTRs, or other metadata.
- `contentAsObject()` applies only when the source is a compatible JSON object.
- If `target.insert` succeeds but `source.remove` fails, both documents can coexist.
- If the connection drops after `insert`, a retry sees the target key exists without knowing whether it came from the previous attempt or another entity; reconcile against a stable identity/migration record.
- `source == target` only compares Java object references; real applications must verify **physical collection identity** from configuration rather than relying on reference equality as a full guard.

To reduce risk in production, use an orchestration workflow with migration logs, content/identity verification, idempotent retries, and—where supported and within limits—Couchbase transactions.

### 7.1. Why Check the Source's CAS?

CAS is a version value provided by Couchbase to detect whether a document changed after being read. With a concurrent writer:

```text
T0: Migrator reads oldKey (CAS = 100)
T1: Writer updates oldKey (CAS = 101)
T2: Migrator inserts newKey with data from T0
T3: Migrator attempts to remove oldKey with CAS = 100 -> conflict
```

Having `remove` fail prevents accidentally deleting the newer version at `oldKey`, yet **it does not fix `newKey` that was copied from stale data**. The migration job must record and reconcile the state rather than catching the error and treating it as success.

In Spring Data Couchbase, `@Version` integrates CAS version control when updating entities. Do not confuse `@Version` with key-format versions (v1/v2), and do not attempt to carry CAS values across two documents with different IDs.

## 8. Transactions When Multiple Operations Must Succeed Together

Couchbase supports **distributed ACID transactions** under documented conditions and APIs. A migration flow can read the old document, create the new document, and remove the old document **within the same transaction** if that is a required atomic boundary and all participating operations/collections are supported.

However, do not assume "turning on transactions" solves the entire migration:

- Only operations **inside the transaction** share that atomic boundary; external events, caches, other systems, and old clients are not updated automatically.
- Features such as expiry/TTL, XATTRs, specialized KV operations, or durability settings have specific constraints or handling paths to verify for your SDK version.
- Transactions may retry on conflicts; transaction callbacks must not trigger non-idempotent external side effects.
- If the target document already exists, determine whether it is from a valid retry or a collision with another entity; never overwrite blindly.
- For bulk migration across many entities, one giant transaction is usually unsuitable. Split into batches and checkpoint progress.

In a Spring Data Couchbase application, pick the transaction API compatible with your **actual Spring Data and Couchbase SDK versions**. This guide does not assume any arbitrary `@Transactional` or JPA transaction annotation automatically turns `findById` → `save` → `delete` into an atomic migration.

### 8.1. When Is Compensation Needed?

If a transaction cannot cover the whole scope, design a *saga* or migration state machine:

```text
PLANNED
  -> TARGET_CREATED
  -> REFERENCES_SWITCHED
  -> SOURCE_RETIRED
  -> VERIFIED
```

Each state needs clear retry rules. For example:

- `TARGET_CREATED` before references switch: readers continue preferring source; the job can verify target and resume.
- `REFERENCES_SWITCHED` while source remains: do not rush to delete if legacy clients still read it; keep an alias or fallback read.
- `SOURCE_RETIRED` when a body error is discovered: rollback is safe only if a valid source/backup copy exists and writers are controlled.

Persist migration state durably with a job identifier `migrationId`; re-running the same batch must never randomly generate a new key.

## 9. Spring Data Couchbase: Keeping `@Id` Immutable in the Entity

An entity template using a stable surrogate key:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String orderId;
    private String displayOrderCode;
    private String status;
    private Instant updatedAt;

    @Version
    private Long version;

    protected OrderDocument() {}

    public OrderDocument(String id, String tenantId, String orderId,
                         String displayOrderCode) {
        this.id = id;
        this.tenantId = tenantId;
        this.orderId = orderId;
        this.displayOrderCode = displayOrderCode;
        this.status = "NEW";
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }

    public void renameDisplayCode(String newCode) {
        this.displayOrderCode = newCode;
        this.updatedAt = Instant.now();
    }
}
```

The ID has **no setter**, whereas the display code has a dedicated update method. This does not block every possible reflection/mapping change, but makes the object model express intent clearly.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Reading and updating the display code:

```java
public void updateDisplayCode(OrderRepository repository,
                              String authorizedOrderId,
                              String newCode) {
    OrderDocument order = repository.findById(authorizedOrderId)
            .orElseThrow();

    order.renameDisplayCode(newCode);
    repository.save(order);
}
```

This code assumes the caller has already verified access to the document and validated `newCode`. `@Version` can detect update conflicts on entities managed by Spring Data; the application must handle version errors and perform controlled retries if needed. If display codes must be unique per tenant, merely calling `save` on the updated body **does not enforce that**: a separate write rule must govern uniqueness.

### 9.1. What Not to Do

```java
// Do not treat changing @Id as a document rename operation.
order.setId("order::acme::NEW-CODE"); // assuming a setter exists
repository.save(order);
```

This illustrates an **anti-pattern**, not recommended code. The old document is not removed automatically; caches, references, events, and other writers may still point to `oldKey`.

If the ID truly must change, create a **new entity** or target document and run a controlled migration workflow.

## 10. Auxiliary Records: Aliases/Redirects to Minimize Impact on Legacy Clients

A less disruptive transition keeps a **stable ID** and provides a mapping from old codes or old keys:

```text
Old client -> key alias -> stable document ID -> Order
New client --------------------------------> Order
```

Example alias JSON:

```json
{
  "docType": "key-alias",
  "tenantId": "acme",
  "oldKey": "order::acme::ORD-2026-0007",
  "targetKey": "order::acme::12e40c58-3f8e-4c57-bf68-49def12844b7",
  "migrationId": "move-order-code-v2"
}
```

Operational rules:

1. Aliases must point deliberately to **authorized target IDs**; never let callers supply arbitrary `targetKey` values to bypass tenant checks.
2. Avoid chained aliases like `A → B → C → D`; point aliases directly to the stable ID.
3. Set an alias TTL/retention policy based on client lifecycles, logs, and compatibility targets.
4. Do not treat an alias as a complete copy of business data.
5. If the target is deleted or replaced, update or invalidate the alias accordingly; never leave aliases pointing to invalid documents.
6. Measure how often clients still call old keys to know when legacy support can be retired.

If aliases enforce business-code uniqueness, alias creation must use overwrite-preventing writes (typically `insert`) and alias–document synchronization needs transactions or appropriate compensation.

## 11. Changing Collections Differs from Changing Document Keys

A document can move from `commerce.sales.orders` to `commerce.archive.orders` while **keeping the exact same ID string**, yet those are still two distinct physical documents:

```text
SOURCE: commerce.sales.orders   / order::acme::o-101
TARGET: commerce.archive.orders / order::acme::o-101
```

With Spring Data Couchbase:

- A repository bound to the source collection will not automatically see documents in the target collection.
- `CouchbaseTemplate`/SDK calls must explicitly target each operation's bucket, scope, and collection.
- Read/write permissions on the target collection must be granted appropriately.
- SQL++ queries and indexes built for the source collection **do not move automatically** to the target collection.
- TTL, backup, lifecycle, or other operational policies may differ between the two collections.

If both collection and key change at the same time, track the full tuple `(sourceCollection, oldKey) → (targetCollection, newKey)`. Storing only two key strings is insufficient for an accurate migration ledger.

### 11.1. Tenant Migration

If a key contains the tenant, such as `order::acme::o-101`, moving an order to another tenant may require changing the key to `order::globex::o-101`. More importantly, that changes data ownership boundaries.

Before migrating, confirm:

- Business rules genuinely allow transferring the entity across tenants.
- The caller is authorized on both source and target tenants.
- Related documents, audit trails, and references are not orphaned.
- SQL++ queries and body fields do not retain the old tenant inadvertently.

In many systems, an order **should not** be allowed to switch tenants; creating a new entity under business rules may be required instead of changing identity.

## 12. TTL, CAS, XATTRs, and Metadata During Copy

Moving a document is more than copying JSON:

| Component | What to clarify |
| --- | --- |
| **Body** | JSON object, array, or binary? Copy using the matching data type |
| **CAS** | CAS belongs to a document's version; the target document gets a new CAS |
| **TTL/expiry** | Read source expiry when needed and apply the equivalent policy on target |
| **XATTR** | If the application relies on extended attributes, include an explicit transfer step |
| **`@Version` field** | Do not confuse source CAS with target entity metadata |
| **Indexes** | Indexes belong to collections and body fields; they do not copy with the document |
| **Durability** | Depends on required write/delete guarantees; do not assume all steps share the same durability |
| **External references** | The old ID may appear in other documents' bodies, caches, and events |
| **Security** | Source read and target write permissions must align with RBAC, preventing cross-tenant leaks |

For example, suppose the source document has 30 minutes of TTL remaining. If code only calls `get(oldKey)` and `insert(newKey, body)` without passing expiry, the target document may persist under a completely different default policy. Setting TTL to "30 minutes from now" after a long copy job can also extend expiration unintentionally.

To preserve the exact expiration time, **read and carry over the actual expiry** via the appropriate API, then configure the target accordingly. Also account for documents expiring mid-migration. Do not assume preserve-expiry options meant for updating **the same document** apply unchanged when inserting under a new key.

## 13. SQL++ When Lookup by Changed Business Code Is Needed

When the document ID is an immutable UUID, mutable business codes still need to be queryable.

Suppose an Order document stores:

```json
{
  "docType": "order",
  "tenantId": "acme",
  "orderId": "12e40c58-3f8e-4c57-bf68-49def12844b7",
  "displayOrderCode": "WEB-0007",
  "status": "PAID"
}
```

Create an illustrative index:

```sql
-- Bucket commerce, scope sales, collection orders.
CREATE INDEX ix_order_tenant_display_code
ON `commerce`.`sales`.`orders`(
    tenantId, displayOrderCode
);
```

Look up via SQL++:

```sql
SELECT META(o).id AS documentId,
       o.displayOrderCode, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.displayOrderCode = $displayOrderCode;
```

The application **binds parameters** `$tenantId` and `$displayOrderCode` via the query API rather than concatenating client input into SQL++. The index enables querying by code, yet **does not create a unique constraint** like a relational unique index.

Choose an appropriate scan consistency level if queries must reflect changes right after writes; when the ID is already known, KV `findById` is usually the more direct read path. When moving documents to another collection, create/adjust indexes on the target collection and update query paths accordingly.

## 14. Zero-Downtime Migration: Never Underestimate Legacy Writers

If the application cannot pause writes, account for this race:

```text
T0: copy oldKey -> newKey
T1: old service version writes oldKey
T2: new service version writes newKey
T3: the two copies hold divergent data
```

Allowing *dual-read* alone does not solve **dual-write divergence**. Consider these design strategies:

- **Route writers to one primary path** before copying; subsequent updates go through an orchestration layer writing to the authoritative version.
- **Compatibility reads:** readers prefer `newKey` and fall back to `oldKey` during transition, with clear rules defining the source of truth.
- **Change capture / change sync:** use only with reliable version tracking, ordering, and duplicate/missing-event handling; never blindly copy late updates.
- **Transactions for small enough operation groups:** if within limits and supported by the API, keep a set of changes inside an atomic boundary.
- **Maintenance window:** simpler and easier to prove correct when data volume is modest or full zero-downtime is not required.

The best approach depends on SLAs, data volume, service count, and writer coordination capabilities. A "quick copy script" is not enough to prove zero data loss.

### 14.1. Reactive APIs and Retries

With `ReactiveCouchbaseRepository` or Reactor, retries/resubscriptions can re-execute callbacks. If migration code randomly generates `newKey` inside each retry attempt, a single migration can create multiple target documents.

Determine `newKey` **once per `migrationId`**, pass the same value across retries, and make every state safe to re-execute. This is workflow-level idempotency, not something solved automatically by switching from blocking to reactive APIs.

## 15. Strategy Selection Scenarios

| Scenario | Usually sensible approach | Special points to watch |
| --- | --- | --- |
| Customer changes email | Keep UUID as ID; update body and email mapping | Email uniqueness, PII, and transactions |
| Order changes display code | Keep stable ID; query/alias by code | Legacy clients and caches keyed by code |
| v1 key missing tenant | Migrate to namespaced v2 | Collisions where two tenants used the same key |
| Move document to archive collection | Coordinated copy/move | TTL, RBAC, new indexes, and read paths |
| Update `courseProgress` with immutable composite key | Keep key, update content with CAS | Do not change `courseId` if it defines progress identity |
| Change owner tenant | Decide business rule first, then migrate or create new entity | Access rights, audit, and references |
| Move from business key to UUID | Issue durable IDs, aliases, and migration | Retries, API compatibility, preserving old code |
| Change `.` delimiter to `::` | Versioned key-format migration | Readers/writers running two versions |

### 15.1. Example Plan for Migrating v1 Keys to v2

Old format:

```text
v1 = order.<tenant>.<externalCode>
```

New format:

```text
v2 = order::<tenant>::<orderUuid>
```

A suitable plan might be:

1. Issue an immutable `orderUuid` for each order, storing it in the body and a `v1 -> v2` mapping.
2. Verify no two distinct v1 documents map to the same v2 UUID/ID.
3. Deploy readers supporting both formats; never treat any `oldKey` as safe without authorization checks.
4. Stop or coordinate v1 writers, and migrate data to v2 with state tracking.
5. Switch systems referencing or encoding `oldKey`; use aliases where needed.
6. Verify counts, bodies, expiry, live reads, and errors across services.
7. Retire v1 once exit criteria are met; retain audit logs and recovery plans.

## 16. Testing Migration and Rollback Readiness

| Test | Expectation |
| --- | --- |
| Target absent, source stable | Target created accurately and verified |
| Target already exists from a valid migration | Recognized as the same entity; retry continues safely |
| Target exists but belongs to a different entity | Halts and reports collision; never overwrites |
| Source changes after read | CAS detects conflict; source is not deleted |
| Network error after `target.insert` | Can confirm target was created without generating a new random key |
| Failure before deleting source | State allows safe retry; no two independent writers |
| Very short remaining TTL | Accurate copy/skip/expiry policy applied |
| JSON with XATTRs or special payloads | Proper transfer mechanism beyond copying body alone |
| Legacy client keeps accessing old key | Controlled fallback/alias or explicit error response |
| Cross-collection move | Repositories/queries/RBAC/indexes target the destination |
| Business code changes while stable ID stays fixed | Only body and lookup mapping update; ID stays unchanged |
| Rollback after cutover | Valid backups and reconciliation for post-cutover changes |

### 16.1. Practice Exercise

A SaaS application uses keys:

```text
customer::<tenantId>::<email>
```

The application wants to migrate to:

```text
customer::<tenantId>::<customerUuid>
```

During migration, customers can still change their emails, some services only know old keys, and two tenants can share the same email address.

**Tasks:**

1. Explain why using email as a document ID is unstable and risks leaking sensitive information.
2. Design immutable UUID issuance per customer with retry handling.
3. Propose an `email -> customerUuid` alias and how to prevent two customers sharing an email within a tenant.
4. Outline migration phases so updates are not lost if a customer changes email mid-copy.
5. Specify checks for TTL, CAS, references, indexes, and rollback.

**Hint:** issue and persist stable UUIDs; scope tenants via namespaces within the chosen collection; build email aliases/reservations using safe opaque identifiers to avoid exposing PII. Coordinate writers before cutover or use a supported transaction/protocol rather than blindly copying JSON and deleting the source. Support legacy readers cleanly during transition, verify target identity, and remove old keys only after verification.

## 17. Checklist Before Changing Keys on Live Data

1. Have you proved you **cannot simply update attributes in the body** while keeping the ID unchanged?
2. Does the v2 key contract clearly define uniqueness scope, delimiter, normalization, and byte-length checks?
3. Have you verified tenant permissions and source/target bucket/scope/collection?
4. Have you identified all writers, readers, jobs, events, and documents referencing the old ID?
5. Have you designated one source of truth, avoiding two independent writers during transition?
6. Does the copy job use a stable `migrationId`, identity verification, and `insert-if-absent` at the target?
7. Do you handle source mutations after read, CAS failures, and target-created/source-not-deleted states?
8. Is there a deliberate plan to preserve or adjust TTL, XATTRs, body types, and durability?
9. Do you have a transaction or compensation strategy matched to document count and SLA?
10. Have you updated repositories, `CouchbaseTemplate`, reactive readers, and SQL++ queries at the destination?
11. Have you updated aliases/lookups, caches, events, URLs, and needed references?
12. Have you tested retries, mid-flight network drops, target key collisions, and rollback?
13. Is observability in place for copy counts, read errors, legacy writers, data mismatches, and fallback rates?
14. Are there explicit exit criteria before stopping `oldKey` support and deleting old data?
15. Have backups and restore procedures been verified before bulk changes?

## Conclusion

In Spring Data Couchbase, document IDs should be treated as **immutable over the entity's lifecycle**. When an email, SKU, or display code changes, prefer keeping a stable ID and updating business attributes or alias mappings. If changing keys or moving collections is unavoidable, treat it as a **multi-step migration**, not an `@Id` edit followed by `save`. A sound process coordinates writers, verifies identity, applies `insert` semantics, handles CAS, TTL, references, transactions or compensation, SQL++ queries, and retry/rollback paths. This keeps the Couchbase data layer stable even as naming rules and system structure evolve.
