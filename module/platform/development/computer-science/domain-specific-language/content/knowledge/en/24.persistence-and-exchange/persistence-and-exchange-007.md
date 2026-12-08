# Merging

In a Domain-Specific Language (DSL), data and configuration are often stored across multiple files or exchanged between multiple systems. A project may have default configuration, environment-specific configuration, per-customer overrides, and updates imported from external sources. When these sources describe the same object or affect the same dataset, the system must combine them under consistent rules. That process is called **merging**.

Merging is not simply concatenating two files or overwriting old data entirely with new data. It is a semantic combination: determining which elements represent the same entity, which fields are kept, which fields are replaced, how conflicts are handled, and how the outcome is guaranteed to be valid under the DSL schema.

In the persistence and exchange chapter, merging frequently arises when combining layered configurations, importing data, synchronizing replicas, applying patches, merging snapshots, or handling concurrent edits. Good design clearly specifies strategies per data type, precedence rules, handling of missing values and deletions, determinism, atomicity, and source traceability.

## 1. What is merging?

Merging is the operation of combining two or more data sources into a single result according to a defined policy. It can be denoted as:

```text
result = merge(base, incoming, policy)
```

Where `base` is existing data, `incoming` is new input data, and `policy` determines how they combine. Some systems also have `local`, `remote`, and `commonBase` to handle concurrent changes.

Example with two configuration files:

```yaml
# defaults.yml
service:
  port: 8080
  timeout: 30
logging:
  level: INFO
  file: app.log
```

```yaml
# production.yml
service:
  timeout: 60
logging:
  level: WARN
```

Using deep merge with a scalar-replacement policy, the result can be:

```yaml
service:
  port: 8080
  timeout: 60
logging:
  level: WARN
  file: app.log
```

Fields not declared in `production.yml` are preserved from the default configuration. This is a common use of merging in configuration DSLs.

### 1.1. Merging differs from concatenation

Concatenation typically places elements of one source after another, such as joining two lists. Merging must understand data structures and duplication rules. For maps, it can combine by key; for records, by field; for lists, it can concatenate, replace, or merge by identity.

### 1.2. Merging differs from overwriting

Overwriting replaces the entire target value with the source value. Merging modifies only the parts permitted by policy, keeps other parts intact, and can detect conflicts.

### 1.3. Merging differs from synchronization

Synchronization keeps multiple replicas converging toward the same state over a protocol. Merging can be a step within synchronization, yet synchronization must also handle change detection, data transfer, update ordering, acknowledgments, and network error handling.

## 2. Scenarios requiring merging in a DSL

Common scenarios include:

- **Layered configuration:** combining defaults, environment, tenant, and override configurations.
- **Data import:** merging records from multiple files or API sources into a datastore.
- **Partial updates:** applying patches containing only changed fields.
- **Snapshots:** combining persisted state with new changes.
- **Synchronization:** handling changes from clients, servers, or multiple replicas.
- **Schema evolution:** migrating data from old formats to new formats and then merging.
- **Domain modeling:** combining attributes of an entity from multiple authoritative sources.
- **Workflows:** merging outputs from multiple parallel steps or branches.

For example, a DSL describing configuration may declare:

```text
config service {
    defaults from "defaults.yml"
    overlay from "production.yml"
    overlay from "tenant-acme.yml"
    conflict = prefer_later_source
}
```

This syntax is illustrative only. Semantics must specify layer ordering, how maps/lists merge, `null` handling, key identification, and what happens when two sources modify the same value.

## 3. Data structures determine the merge strategy

There is no single merge policy suited for every data type. How elements combine must depend on the structure and meaning of each value.

| Data type | Common strategies |
|---|---|
| Scalar (number, string, Boolean, enum) | Replace, prefer source, keep existing, report conflict |
| Record/object | Field-by-field merge, deep merge, schema-aware merge |
| Map/dictionary | Merge by key, handle duplicate keys |
| List/array | Replace, append, merge by identity, preserve order |
| Set | Union, intersection, difference, or add/remove elements |
| Counter | Add delta or use distributed counter structure |
| Reference relationship | Merge by ID and validate referential integrity |
| Blob/file | Replace whole, compare hash, or format-specific merge |

For instance, two email recipient lists can be merged via union to deduplicate elements. However, two lists of workflow steps with execution order cannot be arbitrarily unioned because order is part of their semantics.

## 4. Basic merge strategies

### 4.1. Replace

The new value completely replaces the old value:

```text
merge(oldValue, newValue) = newValue
```

This strategy suits scalars, configurations managed as a single unit, or lists where the incoming source represents the entire desired content.

Example:

```yaml
features: [search, export]
```

If incoming is `[search, audit]`, replace yields `[search, audit]`; `export` is removed from the result.

### 4.2. Keep existing

The old value is preserved if it already exists; incoming only supplies values for fields not yet present. This is often used when the base source has higher precedence than supplemental sources, though a clear policy name is needed to avoid confusion with replace.

### 4.3. Prefer incoming

Incoming replaces the existing value when both supply the field. This is a straightforward policy for configuration overrides:

```text
merge(base, incoming) = incoming when incoming has a value
```

Distinguish "field absent" from "field has value null". If incoming lacks the field, base is usually kept; if it contains `null`, the outcome depends on published `null` semantics.

### 4.4. Deep merge

Deep merge recurses into nested objects and merges field by field rather than replacing the entire object.

```yaml
# base
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 10
```

```yaml
# incoming
database:
  host: db.production
  pool:
    max: 30
```

Deep merge result:

```yaml
database:
  host: db.production
  port: 5432
  pool:
    min: 2
    max: 30
```

Deep merge usually applies to maps or records. When encountering two scalars for the same field, scalar policies such as prefer incoming or conflict error apply.

### 4.5. Append (list concatenation)

Append places incoming elements at the end of the existing list:

```text
merge([A, B], [C, D]) = [A, B, C, D]
```

This strategy suits logs or ordered event lists when the incoming source always carries new elements. If incoming can resend the same data, append risks creating duplicate records.

### 4.6. Union (set union)

Union combines elements and removes duplicates per equality or identity rules:

```text
merge({A, B}, {B, C}) = {A, B, C}
```

Define what makes two elements equal. Comparing full objects, ID keys, or a business attribute can yield different outcomes.

### 4.7. Keyed merge

For lists of records, a field can serve as identity:

```yaml
users:
  - id: u1
    role: reader
  - id: u2
    role: editor
```

Incoming may update `u2` and add `u3`. Instead of concatenating the entire list, the resolver matches elements by `id` and merges each record's fields. Policies must define handling of duplicate IDs, missing IDs, and element ordering.

## 5. Identifying data identity

Merging can only combine accurately when it knows whether two elements represent the same entity.

Identity options:

- Primary keys such as `id` or `code`.
- Composite keys from multiple fields.
- Qualified keys consisting of namespace and name.
- Content hashes if data is immutable and content equality applies.
- Natural keys such as email or business code, if uniqueness is guaranteed.

Example two records:

```json
{"id":"order-42","status":"PAID","total":120000}
```

```json
{"id":"order-42","status":"SHIPPED"}
```

If `id` is identity, both records describe the same order and can merge field by field. Without stable identity, the system may treat them as two separate elements, causing duplicate data.

### 5.1. Identity is not necessarily a display name

Customer names or labels can change and do not guarantee uniqueness. Using them as merge keys can accidentally merge two distinct entities or split one entity after a rename.

### 5.2. Namespaces and colliding keys

When data arrives from multiple systems, ID `123` may exist in both sources yet represent two different objects. A composite key `(source, id)` or a global identifier can be used.

### 5.3. Changing identity

If a business key can change, an alias or mapping from old ID to new ID is needed. Otherwise, merging may create a new record instead of updating the old one.

## 6. Two-way and three-way merging

Two models are common: direct two-source merging and three-way merging with a common base.

### 6.1. Two-way merge

Two-way merge combines two versions:

```text
result = merge(left, right)
```

It works when sources have clear precedence or fields combine independently. However, if both sides modified a field, looking only at the two current values is usually insufficient to tell which is an intentional change and which is a stale value.

### 6.2. Three-way merge

Three-way merge uses a common original version (`base`) alongside two modified versions:

```text
              common base
               /      \\
              v        v
          local       remote
              \\      /
               v    v
             three-way merge
                    |
                    v
                 result
```

For each field, compare `local` and `remote` against `base`:

- Only `local` changed: pick `local`.
- Only `remote` changed: pick `remote`.
- Neither changed: keep `base`.
- Both changed to the same value: keep that value.
- Both changed differently: detect conflict or invoke resolver.

For example, `base` has `status = DRAFT`. `local` changes to `REVIEW`; `remote` remains `DRAFT`. The result is `REVIEW`, since only `local` changed. If `remote` changed to `APPROVED`, both changed differently and conflict resolution is needed.

### 6.3. Why is a common base important?

Without a base, the resolver cannot tell which value is a new edit and which is merely an unchanged old value. Three-way merge eliminates false conflicts and preserves independent edits from both sides.

### 6.4. Merging without history

For data imported from files lacking versions or bases, source precedence, timestamps, or conflict errors can be used. State limitations clearly, as timestamps do not always reflect true ordering, especially when system clocks drift.

## 7. Merge conflicts

Conflicts occur when sources provide changes that cannot be combined automatically under the current policy.

Base example:

```yaml
order:
  status: DRAFT
  note: Original
```

Local:

```yaml
order:
  status: REVIEW
  note: Updated locally
```

Remote:

```yaml
order:
  status: APPROVED
  note: Original
```

The `status` field changed on both sides to different values; the `note` field changed only locally. Three-way merge can automatically take `note` from `local` and report a conflict on `status`.

### 7.1. Conflict resolution strategies

| Strategy | How it works | When appropriate |
|---|---|---|
| Reject | Halt merge and require intervention | Critical data without clear precedence |
| Prefer local | Pick local value | Local is the authoritative source |
| Prefer incoming/remote | Pick incoming value | New source is designated authoritative |
| Prefer latest timestamp | Pick edit with newer timestamp | Timestamps are trustworthy and synchronized |
| Custom resolver | Apply business logic | Clear domain rules exist |
| Manual resolution | User selects outcome | Meaningful changes needing human decision |

### 7.2. Field-level and object-level conflicts

Fields can merge independently if they have no semantic dependencies. However, some properties must be handled together. For example, `startDate` and `endDate` must satisfy `startDate <= endDate`; merging field by field could produce an invalid date pair.

In such cases, the resolver must check invariants across the whole object after merging and may report a record-level conflict.

### 7.3. A conflict is not always an error

A conflict is information indicating there is no unique outcome under the current policy. An application can await user resolution, queue it, or apply a published precedence rule.

## 8. Missing values, nulls, and deletions

A common source of bugs is treating absent, null, and delete as the same state.

Distinguish:

- **Absent:** source does not provide the field; usually means do not change that field.
- **Null:** source provides the field with `null`; may mean clear value, unknown, or not applicable.
- **Delete:** explicit deletion request, potentially requiring tombstones or dedicated operations.
- **Default:** value taken from schema or default configuration.

Patch example:

```json
{
  "displayName": "Lan",
  "middleName": null
}
```

If absent means keep unchanged, `middleName: null` may clear or set null depending on the contract. Never leave users guessing.

### 8.1. Tombstones

In distributed synchronization, deleting a record merely by removing it from one replica can cause another replica to resend the old record and resurrect it. A tombstone is a deletion marker stored as a versioned or timestamped change so replicas know the record was deleted.

### 8.2. Defaults are not incoming data

If a field is omitted, the system may apply a default when creating a new object. When merging an existing object, however, automatically applying defaults can overwrite old data. Distinguish creation rules from merge rules.

### 8.3. Patch semantics

A patch describes changes to apply, not necessarily a full snapshot. For instance, a patch can have `set`, `remove`, `append`, or `test` operations. Merge patches must explicitly define ordering and handling when an operation fails.

## 9. Merging by schema and data types

Do not merge data solely by field name. The DSL schema defines types, permissions, identity, defaults, and invariants.

Schema example:

```text
entity Customer {
    id: CustomerId key
    name: String
    email: EmailAddress?
    tags: Set<String>
    addresses: List<Address>
}
```

A policy can specify:

- `id`: immutable, used as identity.
- `name`: prefer incoming or conflict if both changed.
- `email`: `null` means delete if the patch declares explicit delete.
- `tags`: union by value.
- `addresses`: keyed merge by `addressId`, not blind append.

### 9.1. Type compatibility before merging

If a source sends `age` as a string while the schema requires `Integer`, validate or convert under explicit rules before merging. Do not place mistyped data into the result only to fail later at persistence time.

### 9.2. Schema versions

Two sources may be produced under different schema versions. Before merging, the system may need to migrate them to a canonical version. If a field changed type or meaning, direct merging may be unsafe.

### 9.3. Unknown fields

When encountering a field absent from the current schema, the DSL can reject, ignore, retain as extension data, or forward to a newer version. This decision affects backward compatibility and cross-system interchange.

### 9.4. Post-merge invariants

Even when every field has the right type, the complete record can still violate invariants. For instance, total amount does not match line items, end date precedes start date, or status `SHIPPED` lacks a tracking code. Validate the complete object after merging.

## 10. Source ordering and precedence

When merging multiple layers, source order often determines the final value. Example:

```text
defaults < organization < environment < tenant < request
```

In a precedence model, sources on the right can override sources on the left. However, the order must be defined and clearly visible.

### 10.1. Precedence must not depend on accidental order

Never let results depend on map iteration order, OS file listing order, or thread completion order. The source list must have an intentional order, or the resolver must use order-independent precedence rules.

### 10.2. Per-field priority

One source may be authoritative for one field yet non-authoritative for another. For instance, the HR system is primary for `employeeName`, whereas the IAM system is primary for `accessRoles`.

Policies can then attach priority per field or domain owner rather than a single global source order.

### 10.3. Timestamps and clock skew

Prefer-latest can be useful, yet timestamps must be reliable. Clock skew, coarse time resolution, or re-importing historical data can scramble ordering. Version numbers, logical clocks, or source-issued sequences can be used instead.

## 11. Mathematical properties of merging

Properties of a merge operation determine how it behaves when applied repeatedly or in different orders.

### 11.1. Idempotence

A merge is idempotent when applying the same change multiple times produces no further change:

```text
merge(merge(A, B), B) = merge(A, B)
```

This property is useful when systems have retries or message redelivery. Union by identity is usually idempotent; ordinary append is not.

### 11.2. Commutativity

A merge is commutative when swapping source order does not alter the outcome:

```text
merge(A, B) = merge(B, A)
```

Set union can be commutative. Prefer incoming or ordered append is usually not commutative.

### 11.3. Associativity

A merge is associative when how sources are grouped does not affect the outcome:

```text
merge(merge(A, B), C) = merge(A, merge(B, C))
```

This property is useful when merging data in batches or parallel reduction trees. If a policy relies on source precedence or timestamps, ensure grouping does not lose necessary metadata.

### 11.4. Not every merge needs all three properties

Precedence-based configuration merges intentionally depend on order. Distributed state merges may need commutativity and associativity to converge. Choose properties based on system goals; never claim a merge is "safe" without stating which properties are actually guaranteed.

## 12. Merging in distributed systems

When multiple clients or replicas can update the same data without immediate coordination, merging becomes a concurrency and convergence problem.

### 12.1. Last-write-wins

Last-write-wins (LWW) selects the change with the highest timestamp or version. This is simple yet can lose updates if timestamps are unreliable or two edits carry distinct meanings.

### 12.2. Version vectors and causal order

Version vectors or causal metadata help identify whether two changes have a happens-before relationship or occurred concurrently. If two independent updates modify the same field, the system can detect a concurrent update and apply an appropriate resolver.

### 12.3. CRDTs

Conflict-free Replicated Data Types (CRDTs) are data structures designed so replicas can merge using operations with convergence properties. For example, grow-only sets merge via union; certain counters use separate metadata to accumulate deltas without double-counting.

CRDTs are not a solution for all data. Complex business operations like order state transitions or balance changes require invariants and custom domain rules.

### 12.4. Event logs and state merging

Instead of merging snapshots, a system can store immutable events and build state by applying events in order. The primary challenges then become ordering, duplicate delivery, idempotency, and late-arriving events.

## 13. Controlled merge workflow

A merge pipeline can be divided into steps:

```text
Receive sources / patches
          |
          v
Parse and validate format
          |
          v
Determine schema and version
          |
          v
Normalize data
          |
          v
Identify identity and provenance
          |
          v
Compare base/local/incoming
          |
          v
Apply merge policy
          |
          v
Detect and resolve conflicts
          |
          v
Validate types and invariants
          |
          v
Commit result atomically
          |
          v
Record audit and new version
```

### 13.1. Parse and validate sources

Do not merge content that fails to parse or conform to schema. If one source fails, policy may abort the entire merge or isolate the faulty source, yet atomicity must be clearly specified.

### 13.2. Normalize

Normalization can include normalizing field names, units, enums, date-time formats, and canonical representations. Normalize only when semantics allow; never drop meaningful distinctions.

### 13.3. Determine identity

The resolver determines which records or elements across sources represent the same entity. Results must include metadata on sources and keys used.

### 13.4. Apply policy

Policies can vary by data type, field, or operation kind. Use explicit declarative policies instead of a generic merge function ignorant of domain semantics.

### 13.5. Validate result

After merging, verify types, required fields, uniqueness, referential integrity, and invariants of the entire object or dataset.

### 13.6. Atomic commit

If the result is valid, write to storage under a transaction or suitable atomic replace mechanism. If any part fails, roll back or preserve pre-merge state to avoid half-old, half-new data.

## 14. Declarative merge policies in a DSL

A DSL can let users describe policies instead of writing manual merge logic.

Illustrative syntax example:

```text
merge policy CustomerMerge {
    identity by id

    field name prefer incoming
    field email conflict if both changed
    field tags union
    field addresses merge by addressId
    field createdAt keep existing
}
```

This policy specifies identity and handling for each field. The compiler can verify that field names exist, field types match strategies, and the policy contains all required rules.

### 14.1. Strategies must be type-compatible

Not every strategy applies to every type. `union` suits sets; `append` suits lists; `sum` can suit counters; `deep` suits records/maps. If a user picks `append` for a scalar, the compiler should report an error.

### 14.2. Default policies

A default strategy can exist, yet overly broad defaults should be avoided. A default like prefer incoming may fit configuration overrides yet be dangerous for financial data or workflow states.

### 14.3. Custom resolvers

For fields with business semantics, a DSL can allow invoking registered resolvers:

```text
field balance resolve with mergeBalance
```

Resolvers need type contracts, permissions, and determinism. If running in a distributed environment, specify whether the resolver is pure and idempotent.

## 15. Example of merging multi-layer configuration

Suppose there are three sources:

```yaml
# defaults
app:
  timeout: 20
  retries: 2
features:
  search: true
  export: false
```

```yaml
# environment
app:
  timeout: 45
features:
  export: true
```

```yaml
# tenant
app:
  retries: 5
features:
  customBranding: true
```

With deep merge and precedence `defaults < environment < tenant`, the result:

```yaml
app:
  timeout: 45
  retries: 5
features:
  search: true
  export: true
  customBranding: true
```

The result shows each layer only needs to declare overrides. When a field is deleted, the DSL needs explicit deletion syntax or a marker; omitting a field from the tenant file does not clear the value inherited from defaults.

## 16. Example of merging a record list by identity

Base:

```json
{
  "rules": [
    {"id":"r1","enabled":true,"priority":10},
    {"id":"r2","enabled":true,"priority":20}
  ]
}
```

Incoming:

```json
{
  "rules": [
    {"id":"r2","enabled":false},
    {"id":"r3","enabled":true,"priority":30}
  ]
}
```

With keyed merge by `id`, the result can be:

```json
{
  "rules": [
    {"id":"r1","enabled":true,"priority":10},
    {"id":"r2","enabled":false,"priority":20},
    {"id":"r3","enabled":true,"priority":30}
  ]
}
```

This result assumes the incoming element with `id = r2` updates only supplied fields and keeps the old `priority`. Element `r3` is newly added. List order is preserved per base, followed by new elements in incoming order. These choices must be stated in the policy.

## 17. Patches and conditional merge operations

A patch is a set of operations describing changes. Example:

```text
patch order-42 {
    test status == PAID
    set shippingAddress.city = "Da Nang"
    remove note
    append tags "priority"
}
```

Operations can include:

- `test`: apply only if the current condition holds.
- `set`: assign a field value.
- `remove`: delete a field or element.
- `append`: add an element to a list.
- `increment`: increase a counter.
- `merge`: merge a nested object.

### 17.1. Preconditions

`test` prevents applying a patch to a state that no longer matches expectations. For instance, if `status` transitioned from `PAID` to `CANCELLED`, the patch is valid only while the precondition still holds.

### 17.2. Operation order

Patches are usually ordered; `remove` before `set` can differ from `set` before `remove`. The DSL must specify whether operations apply sequentially or coalesce by field.

### 17.3. Partial patch failure

Specify whether patches are atomic or allow partial success. For updates involving interdependent fields, atomic patches maintain invariants more reliably.

## 18. Merging, transactions, and integrity

Merges often modify multiple fields or multiple records. If only part is written, data can fall into an inconsistent state.

### 18.1. Atomicity

Atomic merge means all changes commit or none take effect. Database transactions, write-ahead logs, staging tables, or writing to a temporary file followed by atomic rename can be used.

### 18.2. Consistency

The post-merge result must satisfy schema and domain invariants. For example, an order cannot have a negative total if forbidden by the domain; foreign keys must point to existing records.

### 18.3. Isolation

If two merges run concurrently on the same data, locking, optimistic concurrency, or version checks are needed to prevent lost updates.

### 18.4. Durability

After a successful commit, results must be persisted durably per storage guarantees. Audit and version metadata should be written in the same transaction if they are mandatory parts of change history.

### 18.5. Optimistic concurrency

A client can submit the version it read. During merge, storage checks whether the current version still matches. If it has changed, the merge must be recomputed or report a conflict rather than blindly overwriting.

## 19. Provenance, auditing, and traceability

When a result is built from multiple sources, it is necessary to know where each final value came from and why it was chosen.

Provenance can store:

- Data sources and record identifiers.
- Versions or timestamps of each source.
- Which field came from which source.
- Which strategy was applied.
- Which conflicts occurred and how they were resolved.
- User or service that requested the merge.
- Input and output hashes.

Audit example:

```text
field: service.timeout
base value: 20
incoming value: 45
strategy: prefer incoming
result: 45
source: production.yml
```

This information helps investigate misconfigurations, explain post-sync data, and satisfy audit requirements.

### 19.1. Do not log secrets in audits

Provenance does not require storing all sensitive values. Source IDs, field names, hashes, or change states can be recorded without storing tokens, passwords, or unnecessary personal data.

### 19.2. Merge history

Merge results can be stored alongside input versions to reproduce or explain outcomes. For large data, store events or metadata instead of duplicating full snapshots after every merge.

## 20. Merging and schema evolution

When a DSL or data format changes, sources may not share the same schema version.

For example, an old version uses:

```yaml
customer:
  fullName: Lan Nguyen
```

The new version splits into:

```yaml
customer:
  firstName: Lan
  lastName: Nguyen
```

Before merging, migration may be needed to bring data into the canonical schema. If one source already has `firstName` while another only has `fullName`, migration needs splitting rules or conflict reporting when exact splitting cannot be inferred.

### 20.1. Migrate before or after merging?

Usually each source should be migrated to the same target schema before merging so fields share corresponding meanings. However, some migrations require information from multiple sources or require merging data first; in such cases, ordering must be designed per clear dependencies.

### 20.2. Backward and forward compatibility

New consumers can read old data if migrations or defaults are defined. Old consumers may not understand new fields. Interchange systems must decide whether unknown fields are kept, ignored, or rejected.

### 20.3. Merge policy versioning

Changing a strategy from replace to keyed merge can produce different outcomes for identical inputs. Policy versions or compiler/resolver versions should be recorded in metadata to reproduce results.

## 21. Merging in workflows and parallel branch handling

A workflow can run multiple branches concurrently and then combine results at a join step.

Example:

```text
                 START
                   |
            +------+------+
            |             |
            v             v
       checkInventory  checkCredit
            |             |
            +------+------+
                   |
                   v
                MERGE
                   |
                   v
                decision
```

When two branches write to the same field, the engine needs a policy. Each branch can write to its own namespace and a merge step combines results afterward, or only one branch may be permitted to own a specific field.

### 21.1. Merging independent results

If two branches update different fields, they can merge field by field. If both update `decision`, a conflict resolver or decision-making business step is needed.

### 21.2. Partial failure

If one branch fails, the workflow must specify whether to wait, retry, use remaining results, or cancel entirely. Merging must not assume a failed result equates to an empty value.

### 21.3. Idempotency on retries

Workflow engines may redeliver results after timeouts. Merge operations need event IDs, operation IDs, or stable identities to avoid duplicate appends or repeated counter increments.

## 22. Security and trusting merge sources

Merging can combine data from users, external files, plugins, or other systems. Untrusted sources may submit unknown fields, duplicate keys, oversized data, or malicious values.

Controls to consider:

- Authenticate sources and authorize per-field update permissions.
- Check schemas, types, and size limits before merging.
- Do not let low-trust sources overwrite high-authority fields.
- Validate paths and filenames if merging artifacts.
- Limit object nesting depth to prevent deeply nested input attacks.
- Detect duplicate keys and unnormalized data.
- Never execute arbitrary scripts or resolvers from untrusted sources.
- Record appropriate audits while protecting secrets and personal data.

### 22.1. Field-level authorization

A source may be authorized to update `displayName` yet forbidden from changing `accountStatus` or `roles`. Permissions must be checked at the field or operation level, not only at the file level.

### 22.2. Trusted resolvers

Custom resolvers can execute logic. Allow only registered resolvers with clear type signatures and bounded permissions. Never load or run arbitrary code merely because a merge file requests it.

## 23. Testing merges

Merges must be verified using examples and policy properties.

Cases to cover:

1. Two sources with disjoint fields.
2. Two sources supplying the same scalar.
3. Nested objects and deep merges.
4. Lists with duplicate elements or missing identity.
5. Set unions and element ordering.
6. Absent, `null`, delete, and default.
7. Conflicts when both sides modify.
8. Three-way merges with independent edits.
9. Differing schema versions and migrations.
10. Referential integrity and domain invariants.
11. Retrying the same patch to verify idempotence.
12. Two concurrent merges and optimistic concurrency.
13. Mistyped inputs or unauthorized sources.
14. Partial failures and rollbacks.
15. Results carrying accurate provenance and audits.

### 23.1. Property-based tests

For policies with defined properties, generate random data and verify:

- Idempotence if promised by policy.
- Commutativity if source order has no meaning.
- Associativity if batch merges must yield consistent results.
- Schema validity after every successful merge.
- No loss of independent changes in three-way merges.

Do not apply one mathematical property to every strategy. For example, prefer incoming is intentionally non-commutative.

### 23.2. Golden tests and conflict fixtures

Store `base`/`local`/`remote` inputs and expected outcomes for each conflict scenario. When policies change, tests reveal where new behavior diverges.

## 24. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using one strategy for all types | Lists, sets, and records combine with wrong semantics | Pick policies per type and domain meaning |
| Appending lists without identity | Duplicate data on retries or re-imports | Keyed merge or deduplication by stable key |
| Treating absent as `null` | Fields deleted unintentionally | Separate absent, `null`, and delete markers |
| Using uncontrolled last-write-wins | Meaningful updates lost | Version/causal metadata or conflict errors |
| Merging fields without object validation | Records violate invariants | Validate entire entity post-merge |
| Missing common base when 3-way merge needed | Cannot distinguish new edits from old values | Store versions/bases or use explicit policy |
| Relying on accidental file read order | Non-deterministic results | Declare explicit precedence |
| Partial commits without transactions | Data left half-updated | Atomic commits or rollbacks |
| Not storing provenance | Hard to explain final values | Record sources and applied policies |
| Ignoring schema versions | Old/new fields merged incorrectly | Migrate to canonical schema and version policies |
| Unrestricted custom resolvers | Code execution and side-effect risks | Use registered resolvers with bounded permissions |

## 25. Principles for designing merging in a DSL

When designing a merge mechanism, apply the following principles:

1. **Define semantics before syntax.** State what data merging combines and what the outcome means.
2. **Choose stable identity.** Use unique IDs or composite keys rather than mutable labels.
3. **Choose strategies per type.** Scalars, records, lists, sets, counters, and references have distinct policies.
4. **Distinguish snapshots from patches.** Full sources and change-only sources must not be handled identically.
5. **Separate absent, null, and delete.** Define behavior for each state clearly.
6. **Handle conflicts explicitly.** Reject, prefer source, resolver, or manual resolution must be published.
7. **Use a common base for three-way merges.** Never guess edits from only two current values.
8. **Validate schemas and invariants.** Check types, identity, references, and full objects post-merge.
9. **Ensure transactions.** Never let mid-way errors leave half-old, half-new data.
10. **Design idempotency and concurrency.** Retries and concurrent updates must not cause unintended duplication or data loss.
11. **Preserve provenance and audits.** Be able to explain the origin of every value.
12. **Version schemas and policies.** Outcomes remain reproducible when data or rules evolve.
13. **Protect trust boundaries.** Verify source permissions and restrict resolvers.
14. **Test promised properties.** Never assume every merge is commutative, associative, or idempotent.

## 26. Conclusion

Merging is a mechanism for combining data or configurations from multiple sources according to semantic rules. In a DSL, merging must understand data types, identity, schemas, source ordering, and change intent. Replace, deep merge, append, union, keyed merge, and three-way merge solve different problems; no single strategy fits every structure.

A reliable design distinguishes snapshots from patches, absent from `null` and deletes, detects conflicts, checks invariants after merging, and commits outcomes transactionally. In distributed systems or workflows, add idempotency, versioning, concurrency control, and provenance to prevent lost or duplicated updates.

When policies are explicitly declared and tied to schemas, DSL users can combine configurations and data from multiple sources predictably. The runtime can also explain why a value was chosen, catch conflicts at the right place, and maintain data integrity after every merge.
