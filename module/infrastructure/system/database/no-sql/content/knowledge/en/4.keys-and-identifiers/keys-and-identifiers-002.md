# Natural Identifiers, Generated Identifiers, and Trade-offs When Data Changes

A NoSQL system can retrieve data extraordinarily fast by key and still suffer severe bugs if **the key used to look up a record is confused with the entity's long-term identity**. For example, if you use email as an account's `_id`, changing an email can cascade into changing API paths, cart records, caches, event messages, and embedded documents across multiple collections. Meanwhile, the user remains **the exact same person** before and after the email change.

Deciding whether to use a **natural identifier** or a **generated/surrogate identifier** is therefore not merely picking a string format for a key. It governs how the application enforces uniqueness, structures queries, partitions data, handles changes to business information, and migrates data as the system evolves.

This lesson places identifier choices in the context of NoSQL: document, key-value, wide-column, distributed data, and search indexing systems. The focus is on separating **identity**, **business values**, and **access paths**, and then evaluating the cost when each of these can change.

## 1. Four things easily lumped together as "ID"

Consider a product with SKU `VN-SHOE-001`. The system might hold the following values:

```json
{
  "productId": "018d962e-8918-745d-b5db-4c825d9b8861",
  "tenantId": "shop-42",
  "sku": "VN-SHOE-001",
  "externalCatalogId": "supplier-A:98721",
  "category": "shoes"
}
```

| Value | Role | Who manages it and when does it change? |
| --- | --- | --- |
| `productId` | Stable internal identity of a product | System-issued, normally unchanged throughout the entity's lifecycle |
| `sku` | Business code for sales and inventory management | Sellers may change it due to coding rules, mergers, or supplier changes |
| `externalCatalogId` | Mapping code with a partner system | Partner-managed; may change during integrations or system migrations |
| `tenantId` | Ownership scope, authorization, possibly part of the partition key | Usually stable within a tenant; needs a policy for ownership transfers |
| `category` | Attribute used for filtering and organizing queries | May change depending on taxonomy |

An entity can also carry a **storage primary key**, a **partition/shard key**, a **sort/clustering key**, and **secondary index keys**. These keys may share the same value, though they do not have to be identical.

```text
Long-term entity identity ─── productId
Human-facing business value ─ sku
Routing to storage location ─ partition key
Lookup by usage need ──────── index: (tenantId, normalizedSku)
Detecting a retried request ─ idempotencyKey
```

Do not assume every field ending in `Id` is an immutable key or globally unique. Uniqueness must specify a **scope**—for instance, a SKU may only be unique **within one store**, not necessarily across the entire platform.

## 2. What is a natural identifier?

A **natural identifier** is a value generated or recognized by the business domain itself, existing to name or identify an object even before considering a database. Examples:

- A tax ID in a corporate management system, paired with the appropriate country or issuing authority.
- An order code issued by an external system, within the scope of the issuing partner.
- A SKU within a store or catalog scope.
- An ISBN for a publication edition within ISBN rules.
- An email or username if the business allows it to identify an account.

A value that seems "natural" **is not automatically a good key**. Every candidate should be evaluated against:

1. **Uniqueness:** can two valid entities share the same value? Is it unique per tenant, organization, country, or system-wide?
2. **Mandatory presence:** does the value always exist when the record is created, or must you wait for an external system to issue it?
3. **Stability:** can the value be changed, corrected for typos, revoked, or reassigned to another object?
4. **Normalization:** are `ABC-1`, `abc-1`, and `ABC 1` the same or different? Who defines casing, whitespace, and Unicode rules?
5. **Disclosure risk:** does the key contain personal data, confidential information, or clues that leak business scale?
6. **Size and distribution:** is the key long or monotonically increasing, inflating index/storage size or creating hot partitions?
7. **Governance:** who is allowed to edit or reissue the code, and what does the system do if an external party changes the rules?

### Example: why is email usually not a good long-term primary key?

An email may be unique among **active** accounts per application rules, yet it can still change when a user switches addresses, fixes a typo, changes domains, or recovers an account. Email is also personal data and can end up scattered across many places if used as a storage key.

Moreover, "email normalization" is not simply lowercasing the entire string. Different email providers handle local-parts, aliases, dots, and plus signs differently. The application must publish and enforce a concrete comparison policy; do not arbitrarily strip dots or plus suffixes for every address.

A more maintainable design is typically:

```json
{
  "_id": "usr_8b2c6b15",
  "email": "new-address@example.org",
  "normalizedEmail": "new-address@example.org",
  "emailVerified": true
}
```

`_id` is the entity identity, while `normalizedEmail` is checked for uniqueness within the business scope using the database's actual enforcement mechanism. Changing the email does not change `_id`. Verifying the new address and preventing account takeover are **separate security workflows**, not inferred merely from writing a new email value.

## 3. What is a generated identifier?

A **generated/surrogate identifier** is a key assigned by the application, a library, or the database to identify an entity, usually carrying no business meaning. It can be generated when creating a request, inside a processing service, or at the database, depending on synchronization needs and technology.

| Generation method | Characteristics | Best suited for | Considerations |
| --- | --- | --- | --- |
| UUID version 4 | Nearly random value from an appropriate random source; no central allocator needed | Multiple services generating IDs independently | Larger than integers; lacks time ordering; requires storage format management |
| UUID version 7 | Includes a timestamp component and distinguishing bits per the UUID spec | Time-trending IDs generated distributedly | Ordering across nodes is not strictly guaranteed; leaks approximate creation time; requires a compliant generator |
| ULID | 128-bit ID with a string representation containing time and random parts | APIs needing compact, lexicographically sortable strings | Must standardize generation/normalization; intra-millisecond ordering depends on generator implementation |
| MongoDB ObjectId | 12-byte value, typically driver-generated, containing timestamp and distinguishing bytes | MongoDB documents when no separate ID is needed | Exposes approximate creation time; do not rely on monotonicity as a substitute for clock or transaction guarantees |
| Snowflake-like ID | Integer typically combining timestamp, node/worker ID, and sequence | Compact integers distributedly generated with node coordination | Must manage worker IDs, clock rollbacks, bit limits, and per-worker throughput |
| Sequence/counter | Human-readable incrementing number, easy to reconcile | Small scopes, admin tools, regulated document numbering | Allocator can bottleneck; reveals volume/counts, unsuitable as a security barrier |
| Opaque random string | Random token with no business meaning | Public reference codes, IDs not needing ordering | Length/entropy and collisions; never replaces authorization |

UUIDs, ULIDs, ObjectIds, and Snowflake IDs are **value generation methods**; on their own, they do not enforce controlled uniqueness in the database. Even if collision probability for a strong algorithm is minuscule, you still need an explicit policy when a write hits a duplicate key—usually a **controlled failure or safely regenerating a new ID**.

### Generate IDs in the application or let the database issue them?

**Pre-write generation** fits when a request needs the ID upfront to emit events, construct related documents, call other APIs, or perform idempotent retries. UUIDv4/UUIDv7 are common choices when multiple services operate independently. However, generating an ID early does not mean the record already exists: its state may still be *uncommitted*.

**Database-issued IDs** reduce application responsibility and suit data stores with built-in allocators. In return, the application receives the ID only after the insert; creating multiple linked records may require extra coordination. Some databases/drivers actually generate IDs client-side even when it looks "database-issued"; verify the actual mechanism before relying on its ordering or uniqueness.

### Do not confuse time-ordered IDs with an exact event history

IDs with a timestamp component help queries and storage locality, but:

- Clocks across multiple machines can drift or step backward.
- Multiple IDs generated within the same millisecond may not reflect true processing order.
- One request can be created earlier yet commit after another request.
- Sorting by ID does not establish **commit order**, **causal order**, or **business event order**.

If you need strictly ordered event processing, include an explicit `version`, per-aggregate `sequence`, or dedicated ordering mechanism; do not rely solely on the timestamp embedded in an ID.

## 4. Comparing the two strategies across the data lifecycle

| Criterion | Natural identifier as primary key | Generated identifier as primary key |
| --- | --- | --- |
| Operational readability | Can look up directly by business code | Requires mapping the ID to the business code |
| Stability when business renames/re-codes | High risk if codes can change | Usually only updates an attribute or index |
| Uniqueness rules | Tied to business domain and uniqueness scope | Technical uniqueness for ID; business code still checked separately |
| Key size | Varies by code; can be long or variable | Can choose a fixed, uniform format |
| Distribution | Can be good or terrible depending on code patterns | Can pick a well-distributed generator; still must verify partition key |
| External dependency | May depend on suppliers or external issuing systems | Controlled internally unless using a centralized ID service |
| External integration | Easy if partners share the same code and scope | Requires an `externalId` field or mapping table |
| Information leaked when public | Code may expose email, phone, or order volume | Opaque ID hides business meaning, though authorization is still required |
| Cost of changing a code | May require rekeying, updating references, caches, and paths | Usually updates an attribute value, index, or alias |
| Query model | One natural lookup path if the key matches queries | May require a secondary index or mapping to look up by code |

The crux is **whether the business code is genuinely immutable over the entity's entire lifetime**. A code that has never changed so far can still change after a new system integration, a new standard, a company merger, or correcting data-entry mistakes.

## 5. In NoSQL, primary keys and partition keys determine more than record lookup

In many NoSQL databases, keys directly dictate the **query execution path**:

```text
Request by key
    -> compute hash / determine token / look up shard route
    -> locate partition
    -> read item/document/row

Request by non-key field
    -> secondary index or scan or fan-out
    -> may require multiple query steps / index sync
```

If you use email as a partition key, changing an email is not just updating one field: it can mean **moving the record to a different partition**. If you use sequentially increasing IDs with range-based partitioning, new records can concentrate on a single shard. If you use random IDs, write load may hash-distribute more evenly, but time-range queries will need a suitable index or sort key.

**There is no universal rule that "UUIDs always distribute evenly" or "sequential IDs always cause hot partitions" across all databases.** This depends on the partitioning strategy (hash, range, token), composite keys, query patterns, shard splitting, and how the engine manages capacity. Even a random ID cannot save a design where all traffic hits a single partition key value such as `TENANT#BIG_CUSTOMER`.

### Composite keys to establish the right scope

For example, when a SKU is only unique per tenant:

```text
Logical uniqueness: (tenantId, normalizedSku)

tenantId=shop-42, normalizedSku=shoe-001   -> productId=P101
tenantId=shop-43, normalizedSku=shoe-001   -> productId=P876
```

In a DynamoDB table, this can be modeled with keys:

```text
PK = TENANT#shop-42
SK = PRODUCT#P101

Additional attributes:
productId = P101
normalizedSku = shoe-001
```

This design makes it easy to fetch a product by ID within a tenant, but **does not automatically enforce** SKU uniqueness within the tenant; the same `normalizedSku` can still appear on two items without an atomic check/reservation mechanism. Additionally, placing all products of a tenant under one fixed partition key requires evaluating hot-key and throughput limits; the key schema should be driven by actual access patterns and load profiles.

### Do not turn a storage path into an immutable public identifier before locking the contract

An item might be stored under `PK=TENANT#42` and `SK=PRODUCT#101`, while the public API exposes only `productId=P101`. When moving a tenant or repartitioning, the application can change the storage location and update mappings while client APIs continue addressing the product by its existing ID.

This decoupling is especially valuable when reorganizing data, migrating between NoSQL engines, changing partitioning strategies, or serving multiple Regions.

## 6. What happens when a natural identifier changes?

Suppose accounts use email as their key:

```json
{
  "_id": "old@example.org",
  "displayName": "An",
  "status": "ACTIVE"
}
```

When the user changes their email to `new@example.org`, you must consider at least:

1. **Can the primary key be updated?** Many databases forbid updating a primary key in place, forcing you to create a new record and delete the old one.
2. **Where are references pointing?** Carts, orders, audit logs, comments, events, and records in other services may store the old email.
3. **Will public links break?** URLs, bookmarks, email links, cache keys, and old webhook payloads may contain the old ID.
4. **How is uniqueness resolved?** The new email may already belong to someone else, be reserved, or be pending verification.
5. **When do clients see the new value?** Changes across primary, replicas, indexes, and search engines may not appear simultaneously.
6. **Must the old identifier be kept as an alias?** If so, for how long, and is there a risk of someone else reusing it or accessing the wrong account?
7. **What about concurrent requests?** During the key change, new writes or updates might hit the old key without proper versioning, redirects, or constraints.
8. **How do you recover from failures?** If creating the new record succeeds but deleting the old one or updating references fails, the intermediate state must be detectable and recoverable.

This scenario is **rekeying**, no longer a simple `UPDATE email` statement.

Conversely, if you use a stable internal ID:

```json
{
  "_id": "usr_8b2c6b15",
  "email": "new@example.org",
  "normalizedEmail": "new@example.org",
  "displayName": "An",
  "status": "ACTIVE"
}
```

Other documents continue referencing `usr_8b2c6b15`. Changing the email mainly involves checking uniqueness, verifying ownership, updating indexes/caches, and emitting events. Complexity **does not disappear completely**, but the blast radius of data modifications is far smaller and identity is decoupled from a mutable business value.

## 7. Product model example: stable ID, mutable SKU

A document model in MongoDB could look like:

```json
{
  "_id": "prd_01J8H7YTGK4E8S95T9KP5Y5P9D",
  "tenantId": "shop-42",
  "sku": "VN-SHOE-001",
  "normalizedSku": "vn-shoe-001",
  "name": "Running shoes",
  "version": 4,
  "status": "ACTIVE"
}
```

Orders reference `productId` while retaining a **snapshot of transaction-time information**, such as the SKU, name, and price at purchase:

```json
{
  "_id": "ord_01J8H84C3AJK3DNE6D0RK40G7G",
  "items": [
    {
      "productId": "prd_01J8H7YTGK4E8S95T9KP5Y5P9D",
      "skuAtPurchase": "VN-SHOE-001",
      "nameAtPurchase": "Running shoes",
      "quantity": 1,
      "unitPrice": 350000
    }
  ]
}
```

When the SKU changes to `RUN-2026-001`, older orders still point to the same product while accurately preserving the details used at purchase time. These are two distinct needs:

- **Referencing the current entity:** use the stable ID to open the product or link across aggregates.
- **Historical transaction evidence:** store a snapshot of meaningful attributes as of transaction time. Do not retroactively rewrite old invoices with current names, SKUs, or prices.

### Unique index on the business code

Example with MongoDB:

```javascript
db.products.createIndex(
  { tenantId: 1, normalizedSku: 1 },
  { unique: true }
);
```

Meaning: given the appropriate collection/index and deployment scope, two documents cannot share the same `(tenantId, normalizedSku)` pair. The application must apply a consistent normalization function and handle duplicate-key errors when two requests race for the same SKU.

**Preconditions to check before applying:** does existing data contain duplicates; can fields be missing/null; does the index apply only to `ACTIVE` products or all records; and in a sharded collection, is the unique index constrained by the shard key? Never claim that any arbitrary secondary index automatically guarantees uniqueness in every NoSQL engine.

### Changing the SKU without changing the ID

Example update with optimistic concurrency control:

```javascript
const result = await db.collection("products").updateOne(
  { _id: productId, tenantId, version: expectedVersion },
  {
    $set: {
      sku: newSku,
      normalizedSku: normalizeSku(newSku)
    },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 0) {
  throw new Error("Product does not exist or has already been modified");
}
```

`normalizeSku` is an assumed business function; it must be defined identically across all write paths. The unique index resolves contention between two products claiming the same SKU; the `version` check resolves concurrent overwrites on **the same product**. The two mechanisms protect two different invariants.

If old SKUs are allowed to become **aliases** for finding the product, enforce uniqueness across both primary codes and aliases; a unique index solely on `normalizedSku` does not automatically prevent A's alias from colliding with B's primary SKU.

## 8. Uniqueness does not come from "check then insert"

The following pattern has a race condition:

```text
Request A: find email=x -> does not exist
Request B: find email=x -> does not exist
Request A: create user A with email=x -> succeeds
Request B: create user B with email=x -> succeeds (if constraint is missing)
```

Checking in the application provides early feedback to users, but **does not replace an atomic uniqueness mechanism** where the data is persisted.

Protection approaches by database:

| System | Available mechanisms | Limitations to understand |
| --- | --- | --- |
| MongoDB | Unique index; transactions when updating multiple documents | Unique indexes in sharded collections are restricted by shard key rules; transactions require appropriate deployment and configuration |
| DynamoDB | `PutItem` with `ConditionExpression`; "reservation/claim" items and `TransactWriteItems` for cross-item constraints | GSIs do not enforce uniqueness; a condition on one item does not inspect other items |
| Cassandra | Primary-key uniqueness; `INSERT ... IF NOT EXISTS` via lightweight transactions (LWT) when conditional checks are needed | Key/partition must match the scope; secondary indexes are not global unique constraints |
| Redis | `SET key value NX` to create a key only if absent; transactions/scripts within supported scopes | Persistence/failover, TTL, and cluster semantics must fit; a TTL-based lock does not ensure permanent exclusivity after expiration |
| Elasticsearch | Write documents by ID with `op_type=create` to reject duplicate ID creation | Two documents with different `_id`s can still share the same email/SKU; there is no general field-level unique constraint |

### DynamoDB example: reserving a business code

Suppose a product has stable ID `P101`, and SKU `shoe-001` must be unique within tenant `T42`. A single-table design might use:

```text
Item 1 (product):
  PK = PRODUCT#P101
  productId = P101
  tenantId = T42
  normalizedSku = shoe-001

Item 2 (SKU reservation):
  PK = SKU#T42#shoe-001
  productId = P101
```

To create a new product, use `TransactWriteItems` where both the product item and the reservation item are inserted conditionally on the key not existing. If another request has already claimed `SKU#T42#shoe-001`, the transaction is rejected, preventing two products from taking the same SKU.

```text
TransactWriteItems:
  Put PRODUCT#P101       IF attribute_not_exists(PK)
  Put SKU#T42#shoe-001  IF attribute_not_exists(PK)
```

When changing a SKU, the transaction must claim the new SKU reservation, update the product item, and handle the old reservation according to the alias/reuse policy. If the workflow exceeds API transaction limits or spans separate databases/services, design a multi-step stateful process with explicit recovery; do not issue two separate `PutItem` calls and assume they are atomic.

## 9. Key changes across different NoSQL engines

Different storage architectures handle "changing an ID" differently:

| Type/system | Changing the primary key | Design implications |
| --- | --- | --- |
| MongoDB | A document's `_id` is immutable on update; changing it means creating a new document with the new `_id` and handling the old one | Do not use mutable emails/SKUs as `_id` if you want lightweight updates |
| DynamoDB | Key attributes forming the primary key cannot be modified via `UpdateItem`; typically requires `Put` new item and `Delete` old item (transactional if within limits) | Changing a business code embedded in `PK` or `SK` changes its physical storage location |
| Cassandra | Primary key (partition + clustering columns) identifies the row; keys cannot be updated in place—you must insert a new row and delete the old one | Changing keys creates tombstones; account for propagation and data lifecycle |
| Redis | Supports key renaming commands within supported scopes; Cluster constrains key and slot handling | Caches, consumers, and references storing the old key name still need updating; `RENAME` is not a multi-system migration |
| Elasticsearch/OpenSearch | `_id` identifies the document in the index and cannot be modified via update; typically index a new document ID and delete the old one | Search indexes are usually projections rebuildable from the source of truth; aliases/mappings must be application-owned |

In Cassandra, MongoDB, or DynamoDB, writes and deletes have distinct replication, conditional, and consistency rules. Do not infer from "a transaction completed" that all replicas, secondary indexes, caches, and search projections reflect the result at the exact same instant.

## 10. Designing reference paths and links between data

NoSQL often allows embedded documents, separate collections, denormalization, or read-optimized copies. Stable identifiers become even more valuable when one entity appears across multiple projections.

```mermaid
flowchart LR
    P["Product: productId=P101"] --> O["Order item references P101"]
    P --> W["Warehouse record references P101"]
    P --> S["Search document attaches P101"]
    P --> E["Event productId=P101"]
    N["SKU shoe-001"] -. "mutable attribute" .-> P
```

When using a generated ID for references:

- Changing SKU/email/name does not require updating every reference just to preserve identity.
- Projections can still store copies of SKU, name, and status for fast reads, paired with an update mechanism and stale-data handling.
- Deleting an entity still requires rules for orphaned references, cascades, soft deletes, or retention; a generated ID **does not provide automatic foreign keys**.
- In events, emit both the stable `entityId` and an explicit `version` or `eventId` so consumers know update order and can handle redeliveries.

Not every collection needs joins to resolve IDs. In NoSQL, you can **intentionally denormalize** while keeping a shared stable key for reconciliation and rebuilding projections.

## 11. Three types of IDs to keep separate in distributed systems

An order creation request might carry:

```json
{
  "orderId": "ord_01J8H84C3AJK3DNE6D0RK40G7G",
  "idempotencyKey": "client-req-6fd8e9",
  "eventId": "evt_01J8H86JJ4EQ6W5DB6M5SAJ47Z"
}
```

| Key | Represents | Lifecycle |
| --- | --- | --- |
| `orderId` | The business order | Usually stable throughout the order lifecycle |
| `idempotencyKey` | Intent to process a retryable request | Scoped by caller/operation and retained per policy TTL |
| `eventId` | A specific event in an emit/consume stream | Used for deduplication, tracing, and retry handling |

Do not assume a single ID can replace all three. For example, one order has multiple valid events (`CREATED`, `PAID`, `CANCELLED`), each with its own `eventId`. An `idempotencyKey` may be resent by a client after a timeout to retrieve **the result of the first execution** instead of creating a second order.

When designing idempotency, determine:

1. Key uniqueness scope: per user, tenant, endpoint, operation type, or system-wide?
2. If the same key arrives with a different payload, should it be rejected or handled differently?
3. What result is saved to return on retries? If the first request is still running, what status does the client get?
4. How long is the key retained? Once expired, can the key be reused?
5. Is there an atomic guard tying idempotency key reservation to the business side effect?

Generated IDs simplify referencing, but they do not replace these design decisions.

## 12. Changing natural codes when legacy systems cannot be altered yet

Sometimes a system has used customer codes, usernames, or emails as primary keys for years. Swapping the storage key all at once can break compatibility with APIs and integrated services. You can introduce a **stable identity layer and mapping table** before migrating the physical key.

### Transition model

```text
API receives legacyKey = "old@example.org"
            |
            v
Alias / Identity mapping
  old@example.org -> usr_8b2c6b15
  new@example.org -> usr_8b2c6b15
            |
            v
Canonical user record
  userId = usr_8b2c6b15
  currentEmail = new@example.org
```

In this architecture, **one canonical ID** is the source of identity; old codes serve merely as time-bounded lookup paths. Avoid situations where multiple aliases diverge to point at different users after a chain of changes, or where an old code is reassigned to a new user while legacy clients still hold it.

### Controlled migration process

1. **Inventory where old keys are used:** primary database, secondary indexes, referencing collections, message schemas, API paths, caches, logs, backups, dashboards, and partners.
2. **Define the new identity:** uniqueness scope, generator, format, authorization rules, and legacy code policy. Lock in the invariant "one canonical entity has exactly one ID."
3. **Add generated IDs and mappings:** deterministically assign IDs to existing data. Backfills must be idempotent and resumable if interrupted, never generating new IDs on reruns.
4. **Introduce the new ID into write paths:** new records always receive a canonical ID; write aliases/natural keys using conditional operations or transactions where available. Keep old/new data synchronized through an explicit mechanism.
5. **Support dual reads during transition:** prefer lookups by the new ID; when an old key arrives, consult the alias table to resolve the canonical ID. Measure remaining traffic using legacy keys.
6. **Gradually migrate references:** consumers, order records, and new aggregates store the canonical ID; backfill and reconcile historical data in batches.
7. **Control the cutover:** block new references relying solely on old codes once enough clients have upgraded, handle late-arriving events and rollback plans, and check for duplicate/missing mappings.
8. **Retire legacy paths by contract:** clean up aliases only after the compatibility window expires and after reviewing integrations, audits, legal requirements, and code reuse rules.

Never delete all old records immediately upon seeing new data populated. Verify **reference completeness**, retries, and asynchronous pipelines. Eventually consistent systems may still have in-flight events or un-synchronized indexes.

### If you must change the physical primary key

An abstract procedure:

```text
1. Claim ownership of the new code, preventing contention.
2. Create the item/document with the new key and consistent data/version.
3. Migrate or map existing references using the old key.
4. Establish a redirect/alias for the compatibility window.
5. Block new writes targeting the old key.
6. Reconcile and only then delete/tombstone the old key per policy.
```

If the database supports transactions spanning steps within the **same scope**, use transactions for the local portion. Across independent services or Regions, build a stateful multi-step workflow with idempotent retries, checkpoints, and recovery actions. No single native transaction spans caches, search engines, message brokers, and every database.

## 13. Aliases, rename history, and reuse policies

An easily overlooked question: after a user renames `alice` to `alice2026`, can another account register `alice` immediately?

Three options carry distinct trade-offs:

| Policy | Benefits | Risks/costs |
| --- | --- | --- |
| Keep no alias, allow immediate reuse | Frees names quickly, simple if no legacy clients exist | Old links may point to the wrong person; higher identity confusion risk |
| Keep aliases forever | Old links stay stable | Codes can never be reclaimed; growing mapping data and privacy concerns |
| Keep time-bounded aliases with a reuse policy | Balances compatibility and namespace reuse | Must manage expiration, tombstones, caches, and contention on reclamation |

For **emails or usernames**, aliases can affect account security: never automatically turn an old email into an account recovery channel if the owner lost control of that address. For **company codes/SKUs**, policies usually tie into auditing and integrated systems.

If an API returns a `301/308 redirect` or alias object, watch out for client/proxy caching: permanent redirects can outlive alias revocation. For sensitive data, never grant access simply because a client knows an ID or alias; every lookup path must ultimately pass proper authentication and authorization.

## 14. Security and privacy trade-offs

An identifier that is "random and hard to guess" **is not access control**. If `GET /users/{id}` returns arbitrary user data just from knowing the ID, switching from sequential integers to UUIDs only makes ID enumeration harder—it does not fix broken authorization.

Key principles:

- **Do not put PII in storage/public paths unnecessarily.** Emails, phone numbers, and government IDs can leak into URLs, logs, caches, traces, analytics, and error messages.
- **Do not infer authorization from sequence numbers or ID obscurity.** Callers must be authorized against the target entity regardless of whether the ID is a UUID, ULID, or sequential integer.
- **Evaluate metadata leakage.** Snowflake, UUIDv7, ULID, and ObjectId carry timestamp bits; sequential numbers reveal relative creation order and volume.
- **Avoid embedding secrets in keys.** API tokens, passwords, verification codes, and credentials should not double as primary keys that easily appear in logs.
- **Account for separate retention rules.** When deleting personal data, inventory aliases, indexes, snapshots, events, and backups per compliance rules; a generated ID does not automatically anonymize data.

If partners need a short, stable public code, you can create a **publicId** separate from `internalId`, backed by a mapping and authorization policy. Treat a public ID as an address, not proof of ownership.

## 15. An identifier selection matrix across entity types

| Entity / need | Identifier key candidate | Lookup business fields | Rationale |
| --- | --- | --- | --- |
| User account | Generated `userId` | Email, username, phone | Users can change contact details; history and references must remain intact |
| Retail product | Generated `productId` | `(tenantId, sku)`, barcode | SKU/catalog info can change; orders retain snapshots |
| Order | Generated `orderId`; separate display code if needed | `orderNumber`, externalOrderId | Transaction has durable identity, while customer-facing codes follow separate formatting rules |
| Relationship between two entities | Composite key of two stable IDs or generated relation ID | Both endpoints and relation type | If the linked pair is stable, a composite key is clear; if the relationship has its own lifecycle, a dedicated ID helps |
| Partner mapping record | `(partnerId, externalId)` or dedicated ID with unique mapping | Partner-issued code | Must capture exact scope and survive partner code changes |
| Object identified by a truly immutable standard | Natural ID after verifying rules | Other descriptive attributes | Eliminates a mapping layer if immutability and clear scope are guaranteed |
| Event/log | Independently generated `eventId` | aggregateId, version, occurredAt | Events must be distinct from entities and support deduplication |

These are common design directions, not mandatory rules. **A natural key can be a great choice** when it is short, genuinely immutable, cleanly scoped, non-sensitive, and fits query patterns. For example, a versioned reference table with a fixed set of standard codes can use the standard code as its key, provided version updates to the code set are well-defined.

### Practical decision tree

```mermaid
flowchart TD
    A["Business identifier candidate"] --> B{"Can it change, be revoked, or be reassigned?"}
    B -->|Yes| C["Prefer a stable internal ID"]
    B -->|No| D{"Unique and always present within the required scope?"}
    D -->|No| C
    D -->|Yes| E{"Exposes PII / external dependency / hot key?"}
    E -->|Yes| C
    E -->|No| F["Consider natural key as PK"]
    C --> G["Store natural key as an attribute + unique mapping/index"]
    F --> H["Verify access patterns, partitioning, schema, and migration"]
    G --> H
```

## 16. Testing identifier design against change scenarios

To accurately assess the cost of key changes, simulate the following scenarios in a test environment:

1. **Email/username change:** after the change, old orders and events still resolve to the same `userId`; the old email no longer grants access.
2. **Two actors claiming the same SKU:** only one succeeds per the uniqueness rule; the other receives a clear business error with no duplicate record left behind.
3. **Retry after timeout:** resending the same idempotency key does not create a second product, order, or reservation.
4. **Partner code change:** mapping from the old external ID to the canonical ID follows policy; delayed webhooks do not recreate a duplicate entity.
5. **Tenant migration or repartitioning:** public IDs remain resolvable; ownership and access policies update consistently.
6. **Key change with many references:** after backfill, zero orphaned references remain; search and caches are reconciled.
7. **High-volume distributed ID generation:** measure collisions, generation latency, partition distribution, and write rates under hot keys—not just raw IDs generated per second.
8. **Releasing an old alias:** verify no legacy users or old clients are misrouted to a newly registered entity.

An acceptance table might look like:

| Code | Condition | Evidence |
| --- | --- | --- |
| `ID-01` | Changing a natural key does not alter the canonical entity ID | Compare IDs before/after update and trace references |
| `ID-02` | No two active entities share the same natural key within the declared scope | Concurrent create/rename tests, unique guard and final data checks |
| `ID-03` | Retrying the same request does not create a second entity | Inject timeouts, resend the same idempotency key, reconcile records |
| `ID-04` | Migration preserves mappings for all legacy records in scope | Source/target counts, valid mapping counts, zero orphaned references |
| `ID-05` | Key model meets target workload even with hot keys | Load testing on realistic distributions, latency, throughput, and partition metrics |
| `ID-06` | Knowing another entity's ID/alias does not bypass authorization | Cross-tenant/user access tests and security logs |

No ID generator guarantees all six conditions on its own: each criterion must be enforced by the appropriate schema, transaction/conditional write, application logic, access control, and operational procedure.

## 17. Common misconceptions

### "Are UUIDs always better than natural keys?"

No. UUIDs decouple identity from business attributes and simplify distributed generation, but they require extra indexes to look up by natural code, consume more storage than short keys, and do not optimize partitioning automatically. If a natural key is genuinely immutable, unique, safe, and query-aligned, using it directly can be simpler.

### "If we use a generated ID, do we skip unique indexes on email/SKU?"

False. A generated ID prevents two records from sharing the **same technical ID**; it does not prevent two accounts from having the same email or two products in a tenant from sharing a SKU. Business constraints require their own checking/reservation mechanism.

### "Does changing a natural key field mean changing the object's identity?"

Only if **the business defines** a code change as becoming a new object. For instance, fixing a typo in a SKU is usually updating an attribute of the same product; whereas changing a standard code might reflect reclassifying a product into a distinct entity version. This rule must be confirmed by domain owners, not inferred from database mechanics.

### "With a secondary index, is changing a key cheap?"

If the field is in a secondary index, updating it is relatively straightforward at the application level, though the index must still update; global secondary indexes may update asynchronously and uniqueness guarantees vary by engine. If the field also serves as a partition key or primary key, changing it can entail rekeying, moving records, and repairing references.

### "Do timestamped IDs guarantee exact creation order and safe public exposure?"

No. ID generation time can differ from commit time, clocks can drift, and timestamped formats leak approximate creation time. API security relies on authentication, authorization, validation, and access control—not on how hard an ID is to guess.

### "Is changing a key as simple as delete + insert?"

Only in an overly simplistic case with no references, no concurrency, and no clients holding the old key. In real systems, you must address atomicity, references, indexes, caches, events, aliases, retries, rollbacks, auditing, and data cleanup plans.

## Conclusion

**Natural identifiers** map closely to the business domain and can make effective keys when truly stable, unique within a clear scope, and aligned with query patterns. **Generated identifiers** decouple long-term identity from mutable values, typically lowering the cost of reference updates and data restructuring. Regardless of your choice, partition keys, uniqueness constraints, and access paths must still be designed specifically for your NoSQL engine.

When evaluating a key, ask a practical question: **"If a user, partner, or business rule changes this value tomorrow, is the entity still itself, and how many places must change for the system to remain correct?"** The answer tells you whether that value belongs as a stable identity, a business attribute, an alias, or a storage-only key.
