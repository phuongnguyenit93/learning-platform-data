# Changing Identifiers, Old/New Key Mapping, and Data Migration in NoSQL

Changing an object's identifier in a NoSQL database is usually far more complex than renaming a single field. One identifier can simultaneously appear in **storage keys**, **partition keys**, **referencing documents**, **caches**, **API paths**, **events**, and external systems' records. Swapping a key in one place while missing another can create duplicate records, broken links, or two divergent copies of the same entity.

This lesson explains how to map out blast radius, build an **old key → new key mapping**, migrate data in phases, and protect correctness while the application remains live. The running example migrates from using email as a user key to a stable internal ID. The same principles apply when changing composite key layouts, changing partition keys, or migrating across NoSQL models.

## 1. Identify exactly what is changing

Not every value called an "ID" serves the same role.

| Identifier / key type | Responsibility | Example |
| --- | --- | --- |
| **Business identifier** (*business/natural identifier*) | Carries meaning for users or business processes | Email, username, partner-issued product code |
| **Internal identifier** (*surrogate/canonical ID*) | Stably identifies an entity within the system | `usr_7f42a9`, UUID |
| **Storage key** (*storage/primary key*) | Identifies the record inside the database per product rules | MongoDB `_id`, DynamoDB item key |
| **Partition key** (*partition/shard key*) | Routes data to a storage partition or shard | `tenantId`, `customerId`, `(deviceId, day)` |
| **Reference key** | Links one record to another entity at the application layer | `orders.customerId` |
| **Cache or event key** | Identifies a cached entry or event stream partition | `user:old-email`, Kafka record key |

One field can serve multiple roles. For example, if `users._id = email`, email is both the business identifier and the storage key. If orders store `customerId = email`, it is also the reference key.

**Changing an attribute does not have to mean changing an identifier.** If a user changes their email while the app already uses an immutable `userId`, you only update the email attribute and its indexes. Conversely, if email is `_id`, changing email can force rekeying and updating every reference.

### Example of the initial problem

Suppose a legacy user document is keyed by email:

```json
{
  "_id": "user:mai@example.invalid",
  "email": "mai@example.invalid",
  "name": "Mai",
  "status": "ACTIVE",
  "version": 12
}
```

An order document references the old identifier directly:

```json
{
  "_id": "order:2501",
  "customerId": "user:mai@example.invalid",
  "amount": 420000
}
```

The system wants to move to `usr_7f42a9` so emails can change without breaking the link between users and orders. To achieve this, manage the **logical entity**, **old key**, **new key**, and **references** as separate concerns.

## 2. Why can't you just edit the key in place?

In many NoSQL databases, the primary key—or part of it—is **immutable** once a record is created. Key examples:

- **MongoDB:** a document's `_id` field cannot be changed via standard updates. Changing `_id` fundamentally requires inserting a document with the new `_id` and handling the old one.
- **DynamoDB:** attributes forming an item's primary key cannot be updated in place; you typically write an item with the new key and delete the old item via a controlled workflow.
- **Cassandra:** `PRIMARY KEY` column values identify the row/partition and cannot be updated like regular columns; changing keys means writing a row under the new key and handling the old row.
- **Redis:** keys can be renamed with Redis commands, yet that does not automatically update references embedded inside other keys' values, apps, caches, or external services. Also check behavior if the destination key exists and Redis Cluster slot constraints.

Even when a database supports renaming a key, **system-wide correctness** is not guaranteed by the rename command alone.

For example, moving the user document from `user:mai@example.invalid` to `usr_7f42a9` without updating `orders.customerId` leaves orders pointing at the old key. If you delete the old key immediately, order history screens will fail to resolve the user.

A key change can also cause **physical partition movement**. If the new key participates in sharding, data may move to another shard, incurring data-transfer and coordination costs. Verify your product's key mechanics before picking a migration operation.

## 3. Canonical identifiers and old/new key mapping tables

A standard solution is choosing a **canonical ID** and maintaining a lookup store for **identity aliases**. In this example, `usr_7f42a9` is the canonical ID; `user:mai@example.invalid` is a legacy alias still accepted during transition.

```text
Old key sent by client/orders
  user:mai@example.invalid
             |
             v
     Identity mapping
             |
             v
       usr_7f42a9
             |
             v
     New user document
```

Illustrative mapping document:

```json
{
  "_id": "legacy-user:user:mai@example.invalid",
  "entityType": "USER",
  "legacyId": "user:mai@example.invalid",
  "canonicalId": "usr_7f42a9",
  "state": "ACTIVE",
  "mappingVersion": 1,
  "createdAt": "2026-11-14T09:00:00Z"
}
```

With real data, old identifiers may contain PII such as email addresses. Minimize logging them, restrict read permissions on the mapping table, and enforce retention policies. The `example.invalid` addresses here are dummy values.

### 3.1. Critical invariants

An identifier migration must preserve these **invariants**:

1. **One old key maps consistently** to one canonical entity within the defined identifier scope. Two workers retrying the same job must never mint two different canonical IDs.
2. **Canonical IDs never change with business attributes** such as email, phone number, or display name.
3. **No ambiguous mappings:** if two old keys truly belong to one user, define explicit merge rules; if they belong to two different people, never merge them blindly due to matching fields.
4. **No arbitrary reuse of old keys:** if an old email is later registered by someone else, historical mappings must never transfer ownership to the new person.
5. **Old-key lookups never bypass authorization:** mapping only resolves the target entity; authentication and authorization still execute against the canonical entity.

When one entity has **multiple legacy aliases**, you have a many-to-one mapping from old keys to one canonical ID. Thus, uniqueness normally rests on **`(entityType, legacyId)`**; whether `canonicalId` is also unique depends on merge requirements and mapping design.

### 3.2. Decouple identity from mutable attributes

The new document might look like:

```json
{
  "_id": "usr_7f42a9",
  "email": "mai@example.invalid",
  "name": "Mai",
  "status": "ACTIVE",
  "schemaVersion": 2,
  "version": 12
}
```

When the user changes their email, the app updates `email` and any relevant unique index. `_id = usr_7f42a9` stays intact, and orders referencing it require no modification just because email changed.

**Do not hash emails by default as canonical identifiers.** Emails can still change or be recycled; deterministic hashes over guessable domains do not guarantee anonymity either. Mint canonical IDs independently with sufficient uniqueness and store them durably in the mapping table.

## 4. Choosing a migration strategy for your system

No single "rename ID" command works safely across every NoSQL system. Three common approaches exist:

| Strategy | Execution | Best suited for | What to control |
| --- | --- | --- | --- |
| **Stop writes, cut over at once** (*offline migration*) | Pause data mutations; create new records, rewrite references, reconcile, switch app | Small datasets or maintenance windows | Downtime duration; recovery if migration aborts |
| **Migrate incrementally while live** (*online migration*) | Add mappings, support dual reads, batch backfill, sync live changes, phase cutover | Systems requiring continuous availability | Race conditions, late data, idempotency, dual versions coexisting |
| **Keep old identifiers as long-term aliases** | Canonical store uses new keys; legacy APIs/partners resolve via mapping table | Hard-to-change legacy API contracts or archival references | Alias lifecycle, security, recycled key handling |

The sections below follow **online migration**, as it exposes the toughest consistency challenges. For small systems able to pause writes completely, several steps simplify, though mapping and reference-repair rules still apply.

## 5. Preparation before migrating keys

### 5.1. Inventory everywhere the identifier appears

Before changing a field, map out its usage:

| Component | Location holding old ID | Required action |
| --- | --- | --- |
| Primary data | `users._id` | Create new document under canonical ID |
| Related data | `orders.customerId`, `carts.ownerId` | Rewrite references or provide read compatibility |
| Embedded docs, ID arrays | `groups.memberIds[]`, activity logs | Translate every element via mapping |
| Search indexes, views, aggregates | Read-optimized copies | Rebuild or update |
| Caches | `user:old-id`, membership caches | Switch key namespaces, invalidate stale entries |
| APIs and clients | URLs `/users/{id}`, payloads, bookmarks | Support old IDs during published deprecation window |
| Events and integrations | `userId` in messages, webhooks, exports | Update contracts and consumers; support compatibility |
| Auth and sessions | Subject claims in sessions/ACLs | Migrate mappings safely; enforce auth on canonical ID |
| Logs, audits, backups | Historical traces of old ID | Preserve traceability per retention policy |

Pay special attention to **IDs outside the database**. If a partner stores legacy codes for years, purging aliases immediately after internal migration can break external integrations.

### 5.2. ID allocation and conflict-resolution rules

Define clearly:

- Namespaces: `USER`, `ORDER`, and `DEVICE` must stay distinct; identical strings do not imply the same entity type.
- Old-key normalization: if legacy IDs contain emails or usernames, preserve legacy matching rules. Never blindly lowercase everything if the legacy system was case-sensitive, as that causes collisions.
- New-ID uniqueness: use a sufficiently collision-free generator or system-guaranteed allocator; enforce uniqueness at the storage layer where possible.
- Entity merges/splits: explicitly define **1:1**, **n:1**, or **1:n** business mappings. A `1:n` split cannot resolve to one `canonicalId` without extra routing rules.
- Missing data, duplicate legacy keys, deleted records, and malformed records: assign review states rather than silently skipping them.

In our baseline example, we pick **1 old key → 1 new ID**, while allowing multiple aliases to point to one canonical ID later if an approved merge workflow runs.

### 5.3. Prepare recovery paths

Before writing new data, ensure tested backups/recovery matching system requirements, recording start timestamp, schema version, app version, and current source of truth. **Replicas do not replace backups**: an accidental delete replicates across every replica.

Define tracking metrics such as expected record count, mappings created, successful migrations, error/conflict counts, legacy-ID traffic share, and discrepancies between dual reads. These metrics tell you when it is safe to advance to the next phase.

## 6. Phased online migration workflow

Structure the workflow so **every step is repeatable**, allowing the application to cross the transition without changing entity semantics.

```mermaid
flowchart TD
    A[Inventory and establish invariants] --> B[Add new schema and mapping store]
    B --> C[Deploy backward-compatible reads]
    C --> D[Sync ongoing changes]
    D --> E[Backfill legacy data in batches]
    E --> F[Migrate references and derived data]
    F --> G[Reconcile and switch read/write source]
    G --> H[Monitor legacy access and clean up safely]
```

### Phase 1: deploy the new structure while keeping legacy app paths working

Provision storage for new-version documents and ID mappings. Every mapping needs a stable lookup key by **entity type + old key**, plus a transition state so incomplete new documents are not exposed prematurely.

Example transition states:

| State | Meaning |
| --- | --- |
| `ALLOCATED` | Canonical ID reserved, new document payload not yet confirmed |
| `COPIED` | Primary record copied to the new key |
| `REFERENCES_UPDATED` | In-scope references have been updated |
| `ACTIVE` | Standard read/write paths ready to use the new ID |
| `CONFLICT` | Requires manual or business-rule intervention before proceeding |

States exist strictly for **workflow tracking**. Never treat `ALLOCATED` as proof that the new-key document is ready for client reads.

### Phase 2: deploy backward-compatible reads

During transition, the access layer accepts both new and old IDs:

```text
GET /users/usr_7f42a9
  -> look up document by canonical ID

GET /users/user:mai@example.invalid
  -> look up in mapping USER + legacyId
  -> obtain canonical ID
  -> read new document when state is ready
  -> if record is not yet migrated and window still allows:
       read old data via compatibility path
```

Pseudo-code:

```pseudo
function loadUser(requestedId, principal):
    if isCanonicalUserId(requestedId):
        user = newStore.get(requestedId)
    else:
        mapping = aliasStore.get("USER", requestedId)
        if mapping != null and mapping.isReadable():
            user = newStore.get(mapping.canonicalId)
        else if migrationWindowAllowsLegacyReads():
            user = legacyStore.get(requestedId)
        else:
            user = null

    if user == null:
        return NOT_FOUND

    authorize(principal, "user:read", user.canonicalIdentity())
    return user
```

This pseudo-code illustrates **the concept**, not a specific product API. Ensure both branches apply identical authorization rules and never return the wrong entity. In multi-tenant systems, include **tenant ID** in the mapping namespace if legacy IDs are only unique per tenant.

### Phase 3: keep up with live changes

If backfilling takes hours, users still update profiles while records are copied. Copying version 12 and overwriting version 13 written live loses updates.

Synchronization options vary by platform:

- **Brief write freeze:** simplest when maintenance windows are permitted.
- **Controlled dual writes:** app writes both old and new structures with retries, idempotency, and partial-failure handling.
- **Change Data Capture (CDC) or event streams:** write to the current source of truth and stream every mutation to the new structure in proper order.

**Dual writes do not automatically guarantee atomicity.** Without a single transaction spanning both targets, one side can succeed while the other fails. Catch and repair discrepancies using queues, outboxes, CDC, or reconciliation jobs. Avoid leaving two peer write sources mutating independently for long periods.

### Phase 4: batch backfill legacy records

Backfilling reads legacy records and writes them into the new layout while maintaining reusable key mappings.

```pseudo
function migrateOne(legacyId):
    source = legacyStore.readWithVersion(legacyId)
    if source == null:
        return classifyMissingOrDeleted(legacyId)

    # Use insert-if-absent/conditional write with a uniqueness constraint.
    mapping = aliasStore.getOrReserve(
        entityType = "USER",
        legacyId = legacyId,
        candidateCanonicalId = generateOpaqueId()
    )

    # On retry, reuse the canonicalId that was already reserved.
    canonicalId = mapping.canonicalId

    target = transform(source, canonicalId, schemaVersion = 2)

    # Upsert by canonical key, checking source version to
    # prevent a stale run from overwriting a newer run's result.
    newStore.upsertConditionally(canonicalId, target, source.version)

    if legacyStore.currentVersion(legacyId) > source.version:
        scheduleRetry(legacyId)
        return RETRY_NEEDED

    aliasStore.markCopied(legacyId, canonicalId, source.version)
    scheduleReferenceMigration(legacyId, canonicalId)
    return COPIED
```

This is **pseudo-code**: `getOrReserve`, `upsertConditionally`, and `markCopied` are conceptual operations. Implement them using conditional writes, version checks, unique constraints, or transactions supported by your store. Checking source version **after** copying catches concurrent edits during the copy, yet does not replace CDC/sync for edits arriving immediately afterward; keep catching up until cutover.

Operational guidelines:

1. **Stable pagination:** iterate via cursors/tokens or scan ranges—never offsets that skip or duplicate rows under live mutations.
2. **Idempotent writes:** rerunning the same old ID never mints a second canonical ID or duplicate entity.
3. **Rate limiting:** backfill in small batches with throttling and backoff so live user queries are not degraded.
4. **Per-record/batch progress tracking:** log errors and timeouts so jobs resume cleanly.
5. **Preserve source data:** never delete old records before new records and references are verified.

If `getOrReserve` hits contention between two workers, the losing worker reloads the existing mapping and proceeds with the already-assigned ID rather than minting a second ID. If a target canonical ID belongs to an unrelated entity, flag a conflict and resolve it rather than overwriting.

### Phase 5: migrate references to the new ID

For an old order:

```json
{
  "_id": "order:2501",
  "customerId": "user:mai@example.invalid",
  "amount": 420000
}
```

After migration:

```json
{
  "_id": "order:2501",
  "customerId": "usr_7f42a9",
  "amount": 420000,
  "schemaVersion": 2
}
```

Referencing documents must update using **the established mapping**, never minting fresh IDs per reference. Beyond `orders.customerId`, audit ID arrays, embedded objects, search collections, caches, materialized views, and resource ownership fields.

Reference updates must tolerate **concurrent reads and writes**. For instance, conditional update:

```pseudo
update order
set customerId = "usr_7f42a9"
where orderId = "order:2501"
  and customerId = "user:mai@example.invalid"
```

If a rerun sees `customerId` already holds the new ID, treat it as done; if it holds an unexpected third value, raise a conflict instead of blindly overwriting.

In NoSQL databases without automatic joins or foreign-key constraints, **application and migration jobs own referential integrity**. While a reference still holds an old ID after the primary record has moved, compatibility lookups through the mapping keep the app working smoothly during transition.

### Phase 6: validate, cut over source of truth, and clean up

Once backfill and sync streams catch up:

1. **Reconcile primary data:** logical entity counts, checksums/hashes of key fields, versions, and business payloads post-transform. If merging entities, do not mechanically assert `old count == new count`.
2. **Reconcile relationships:** hunt for unresolvable references, references still pointing to old IDs, missing mappings, duplicate new IDs, or misassigned mappings.
3. **Monitor read paths:** track 404 errors, legacy fallback rates, mapping lookup latencies, and response diffs.
4. **Gradually switch reads and writes to canonical IDs:** use feature flags/canaries as needed, marking the exact instant the new store becomes the source of truth.
5. **Retain compatibility per contract (time-bounded or permanent):** old IDs can continue resolving in APIs while new records are written directly with canonical IDs.
6. **Clean up legacy data only after a safe soak period:** verify zero legacy writers, legacy consumers, or unmigrated references remain. Define explicit policies for tombstones and backups.

Setting a mapping state to `ACTIVE` is a commitment about **live read/write paths**; never mark it `ACTIVE` merely because the primary document finished copying.

## 7. Illustrating mapping operations in MongoDB

This example uses MongoDB syntax to illustrate **where mappings live** and **compatibility queries**. It is not a complete migration script; concurrency, reference updates, CDC, and cutover still require full implementation.

### Creating the mapping collection

Use `_id` combining namespace and old key to guarantee one mapping per old key:

```javascript
db.user_id_aliases.insertOne({
  _id: "USER|user:mai@example.invalid",
  legacyId: "user:mai@example.invalid",
  canonicalId: "usr_7f42a9",
  state: "ALLOCATED",
  mappingVersion: 1
});
```

The `_id` index is unique in the collection. To reverse-lookup all aliases for a canonical ID:

```javascript
db.user_id_aliases.createIndex({ canonicalId: 1 });
```

Do not make this index unique if one entity can accumulate multiple historical aliases. In production code, reserve mappings using **conditional upserts** or **insert-if-absent** and handle duplicate-key races when two workers run concurrently. Ensure the mapping is allocated once, then read back the winning canonical ID for all retries.

### Copying the document under the new ID

```javascript
db.users.updateOne(
  { _id: "usr_7f42a9" },
  {
    $setOnInsert: {
      email: "mai@example.invalid",
      name: "Mai",
      status: "ACTIVE",
      schemaVersion: 2,
      version: 12
    }
  },
  { upsert: true }
);
```

`$setOnInsert` prevents creating duplicate documents when rerunning the same key. However, it **does not apply edits made after the snapshot**; live sync/CDC must apply newer versions under version guards. Before marking the mapping `COPIED`, verify the document persisted and matches the expected source version.

### Conditional reference migration

```javascript
db.orders.updateMany(
  { customerId: "user:mai@example.invalid" },
  { $set: { customerId: "usr_7f42a9" } }
);
```

If legacy writers are still inserting orders with the old `customerId`, `updateMany` above will miss orders arriving afterward. You must **switch write paths**, sync ongoing changes, and reconcile again before retiring legacy data.

**Never run** `db.users.updateOne({ _id: oldId }, { $set: { _id: newId } })` expecting an in-place key swap: MongoDB forbids mutating `_id`. Creating and handling the document at the new key must be managed explicitly.

## 8. Edge cases that need explicit handling

### 8.1. Identifier collisions and duplicates

Suppose the legacy system distinguished `UserA` and `usera`, while the new policy normalizes usernames to lowercase. Using `lowercase(username)` as the new key wrongly merges two entities.

The fix is preserving **original keys under legacy comparison rules**, flagging collisions, and resolving them per business policy. Minting **independent canonical IDs** prevents attribute normalization from altering identity. Never merge two profiles automatically simply because email, name, or phone matches.

### 8.2. Records deleted mid-migration

A worker reads a record at T1. The user deletes it at T2. The worker finishes copying at T3. Relying solely on the T1 snapshot can "resurrect" the deleted record in the new store.

Sync **delete events** (or tombstones) with proper versioning/ordering—never sync only inserts and updates. Reconcile final states before cutover and retain tombstones long enough so stale retries cannot resurrect deleted records.

### 8.3. Concurrent writes and out-of-order events

Updates at version 13 and version 14 can arrive at the new store in order 14 then 13. Unconditional overwrites let version 13 clobber version 14.

One defense is conditionally applying updates only when `incomingVersion > storedSourceVersion`. Version assignment, per-entity ordering, and conflict resolution depend on your event source. Never naively compare wall-clock timestamps from different machines when they lack reliable total ordering.

### 8.4. New keys changing partition placement

Changing `partitionKey = accountId` to `partitionKey = tenantId + accountId` may move a record to another partition. Queries and indexes must also adapt because routing changed.

In DynamoDB/Cassandra, changing primary keys usually means **writing the new key and handling the old key**, not updating in place. In MongoDB, altering a shard key carries version- and topology-dependent requirements and is never equivalent to updating a normal field. Consult exact product documentation for your version.

### 8.5. Recycled historical IDs

If `email` used to be the ID and user A changes email, user B may later register A's old email. If the API still resolves the old email to A, searching by B's current email becomes ambiguous.

Strictly separate **historical legacy ID** from **current email attribute**. When keeping aliases, use a dedicated `LEGACY_USER_ID` namespace, forbid reuse in legacy APIs, or expire aliases with clear compatibility notices. Never treat a raw email string out of context as proof of account ownership.

### 8.6. References spanning multiple systems

An order platform may span MongoDB, Redis caches, Kafka streams, and search indexes. Updating MongoDB successfully does not guarantee Redis/Kafka/search are in sync. Treat every system as part of migration scope using outboxes, CDC, replay mechanisms, or reconciliation jobs.

If event keys switch from old IDs to new IDs, events for the same entity can land on **different event partitions**, losing prior relative ordering guarantees. Consumers need ID normalization, versioning, and idempotency while both keys coexist.

## 9. Error handling, retries, and rollbacks

### 9.1. Idempotency is a central requirement

In distributed systems, the exact same job can rerun due to timeouts, restarts, or redelivered messages. An ID migration job must satisfy:

```text
migrate(oldId) attempt 1 -> canonicalId = usr_7f42a9
migrate(oldId) attempt 2 -> canonicalId = usr_7f42a9
migrate(oldId) attempt N -> canonicalId = usr_7f42a9
```

If attempt 2 generates `usr_b84c10` instead of reusing the existing mapping, two entities appear for one user. Hence, **persisting the mapping first under a unique key**, **reading it back**, and **conditionally writing the new document** is an essential pattern.

Progress transitions must also tolerate retries. On retry, inspect destination state and status—**never turn retries into blind overwrites**.

### 9.2. How far can transactions help?

Some NoSQL databases support transactions within specific scopes; some restrict them by partition, item count, or topology. Transactions help ensure **a group of changes inside one store** succeed or fail together, yet rarely span external services, caches, and downstream consumers.

Therefore, separate:

- **Local atomicity:** mapping key, new document, and co-located updates inside supported transaction bounds.
- **Cross-system consistency:** CDC/outbox, retries, version checks, compensation, and reconciliation.

Never assume an entire identifier migration across multiple platforms can run inside a single transaction.

### 9.3. What does rollback really look like?

Before cutover, while the old store remains the source of truth and intact, you can halt backfilling and keep serving from legacy data. After cutover, if **new writes exist only in the new structure**, reverting to the legacy app will not automatically see those writes.

A rollback plan must specify:

1. **The source-of-truth cutover point** and which store accepts writes at each stage.
2. **How to reverse-sync or replay mutations** if falling back is necessary.
3. **How to avoid deleting or overwriting newer data** during rollback.
4. **The point of no return** where simple rollback ceases to be viable and controlled forward-recovery takes over.

Never assume "rollback" means dropping the new collection and turning the old app back on at any arbitrary moment.

## 10. Reconciling data with meaningful metrics

Counting total documents alone is insufficient. During migration, both old and new documents may coexist, inflating total counts while **logical entity count** stays unchanged.

| Verification question | Conceptual check |
| --- | --- |
| Does every valid legacy entity have a canonical ID? | Group counts, diff legacy ID set against mappings, list missing cases |
| Do two canonical IDs exist for the same legacy key? | Verify uniqueness constraints and conflict lists |
| Was the content migrated accurately? | Compare business fields post-transform; normalize before computing checksums |
| Has the new store caught up with recent writes? | Compare source versions, CDC offsets, or processed watermarks |
| Do any references still point to nonexistent entities? | Cross-check against mappings and canonical ID sets; count dangling references |
| Are clients still sending old IDs? | Measure request share by ID format across endpoints and consumers |
| Is an old ID colliding with another user's current ID? | Audit reuse policies, namespaces, and attribute-change events |

An illustrative migration report:

```text
source_entities_seen       = 1,000,000
mapping_active             =   999,920
mapping_conflict           =        30
source_missing_or_deleted  =        50
unresolved_references      =         8
cdc_lag_seconds            =        12
legacy_read_rate           =      2.4%
```

These numbers are hypothetical examples showing **what to measure**, not universal acceptance thresholds. If `unresolved_references = 8` remains, triage and fix them before removing compatibility reads. If CDC lag remains, wait until sync reaches the cutover watermark.

## 11. Implementation summary drawn from the user example

Suppose the goal is replacing `user:mai@example.invalid` with `usr_7f42a9`.

| Step | Data / state | Expected outcome |
| --- | --- | --- |
| 1. Allocate canonical ID | `USER|user:mai@example.invalid → usr_7f42a9` | Single unique mapping, reusable across retries |
| 2. Create new document | `users._id = usr_7f42a9` | Document holds equivalent business data post-transform |
| 3. Catch up on updates | Version 12 → 13 → 14, including deletes | New store reflects mutations in proper order/version |
| 4. Migrate references | `orders.customerId = usr_7f42a9` | Orders point to the exact same logical entity |
| 5. Switch read/write paths | App uses canonical ID; old ID resolves via alias | Zero broken client links during compatibility window |
| 6. Reconcile and clean up | Zero broken references, zero legacy writers | Legacy data archived or purged per policy |

Note: copying and reference migration **do not finish instantaneously** or appear as a single atomic transaction. Maintaining the mapping layer and explicit serving phases shields clients from the transition under your defined contract.

## 12. Case study exercises

**Scenario 1 — Username change.** A system uses `username` as both the user document `_id` and `post.authorId`. A user renames from `nam01` to `nam.dev`. Can you simply update the `username` field in the document?

**Hint:** No, if `username` is the storage key and reference key. You must mint a canonical identifier or migrate keys via a controlled workflow, update references, and handle compatibility. Long-term design should separate immutable `userId` from mutable `username`.

**Scenario 2 — Retry after timeout.** A worker creates a mapping from `old-A` to `new-1`, then times out before receiving confirmation. The retry randomly generates `new-2` and writes a document. What bug happens?

**Hint:** Two canonical IDs risk representing the same entity. Use conditional mapping allocation and **read back the persisted mapping**; the retry must reuse `new-1`.

**Scenario 3 — Concurrent write.** Backfill copies profile version 6 to the new store. The app updates the phone number to version 7 in the old store. If reads switch to the new store right after the copy finishes, what happens?

**Hint:** Clients may see the stale phone number. You need change synchronization, version checks, and lag verification before cutover.

**Scenario 4 — Long-lived alias.** An email used to be user A's key; A changed emails and the old email was later registered by B. A legacy API accepts URLs containing email. How do you stop legacy URLs from exposing the wrong account?

**Hint:** Separate immutable legacy IDs from current emails, enforce explicit namespaces and reuse policies, and run authorization on the canonical entity. Never automatically grant historical alias access to a newly registered current email.

**Scenario 5 — Migration report.** After migrating 500,000 users, the new store holds 500,000 documents, yet 240 orders still reference old IDs. Should you delete all legacy documents now?

**Hint:** Not ready yet. Verify whether those 240 references safely resolve through aliases or would break, finish updating/reconciling them, and confirm zero legacy writers/consumers remain before deleting old data.

## 13. Key takeaways when changing identifiers

**An identifier is a data-linking contract, not just a string inside a document.** Before changing an active ID, determine whether it acts as a storage key, partition key, reference key, cache key, or event key.

A durable solution typically combines **a stable canonical ID**, **uniqueness-constrained old-to-new mappings**, **idempotent data migration**, **live update syncing**, **full reference migration**, and **reconciliation before retiring compatibility paths**. An identifier migration is truly complete only when every read, write, and integration path resolves the exact same entity accurately.
