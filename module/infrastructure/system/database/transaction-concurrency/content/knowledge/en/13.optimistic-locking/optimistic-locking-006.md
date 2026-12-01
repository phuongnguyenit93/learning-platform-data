# Distinguishing Stale Data Detection from Automatic Conflict Resolution

In optimistic concurrency control, multiple transactions are allowed to read data without holding an exclusive lock throughout processing. When a transaction wants to write, the system checks whether the data is still at the version the transaction read. If the version has changed, the write operation is rejected to avoid overwriting a newer update.

The distinction to keep clear is: **detecting stale data only indicates that the transaction's assumption no longer holds; it does not automatically decide how to combine two changes**. The database can report a conflict, abort the transaction, or return an updated row count of `0`. Rejecting, reloading, merging, reapplying, or asking the user to choose is an application and business policy.

For example, two staff members open the same document at version `7`. Staff member A saves first and creates version `8`. When staff member B saves content based on version `7`, the version check detects that the document has changed. The system can reject B's save, but it cannot automatically know which paragraphs B wants to keep, whether to accept A's content, or how to combine both edits.

## 1. What Are Stale Reads and Write Conflicts?

A **stale read** is data that an application retrieved from the database that no longer reflects the current version at the moment the application wants to write. A read becomes stale when another transaction updates and commits after that read.

A **write conflict** occurs when a transaction attempts to save based on a stale state while the underlying data has already been modified. If the system allows a blind overwrite, newer changes can be overwritten, causing a lost update.

For example, the `documents` table contains a document:

| id | title | content | version |
|---:|---|---|---:|
| 42 | Refund Process | Initial content | 7 |

Two sessions both read the row at version `7`:

```text
Time 1:
    A reads document 42, version = 7
    B reads document 42, version = 7

Time 2:
    A edits content and saves successfully
    Database stores version = 8

Time 3:
    B submits content edited from version = 7
    Database sees current version is 8
    -> B's write is based on stale data
    -> B's update operation is rejected
```

The system has detected that B is writing from a stale version. It has not resolved the content that both A and B edited.

### A Stale Read Does Not Always Create a Conflict

An application might read version `7`, after which another transaction creates version `8`. If the application only displays the data and never writes back, the stale read causes no lost update. The issue only needs handling when the application intends to perform an action depending on the stale data, such as updating, confirming, deducting inventory, or transitioning state.

Conversely, not every update conflicts. Two transactions can read from the same table while writing to independent rows. If versions are managed per row and changes have no cross-row invariants, both can update successfully.

## 2. Detecting Stale Data with a Version Column

A common approach is adding an integer `version` or `revision` column to the data row. After each successful update, the version increments.

Example schema:

```sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

When reading, the application fetches both the content and the version:

```sql
SELECT id, title, content, version
FROM documents
WHERE id = 42;
```

Suppose the application receives `version = 7`. When saving, the application sends back the version it read:

```sql
UPDATE documents
SET title = :newTitle,
    content = :newContent,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

`expectedVersion` is the version the application retained from the earlier read. The statement updates only if the row still has that version. Checking and incrementing the version occur within the same atomic database statement.

### Reading the Update Result

The application checks the affected row count:

| Updated row count | Interpretation |
|---:|---|
| `1` | The row exists and the version matched. Update succeeded; version incremented by one. |
| `0` | No row satisfied both `id` and `version`. The row may have been deleted or the version may have changed. |

If the update statement always increments the version as in the example, a matching row genuinely changes its version and is normally counted as one updated row. If the version condition is omitted, two writes can succeed sequentially and overwrite each other's content.

A result of `0` does not by itself prove that only a version conflict occurred. The row might not exist, might be filtered out by an additional predicate, or might no longer belong to a scope the user is permitted to edit. The application must distinguish cases according to security and business rules, avoiding leaking information about rows the user is not authorized to access.

### Two Transactions Updating Concurrently

Suppose A and B both read version `7`:

```sql
-- A
UPDATE documents
SET content = 'Content edited by A',
    version = version + 1
WHERE id = 42 AND version = 7;
-- row count = 1; version becomes 8

-- B
UPDATE documents
SET content = 'Content edited by B',
    version = version + 1
WHERE id = 42 AND version = 7;
-- row count = 0; current version is no longer 7
```

Only one update based on version `7` can win. If A and B run genuinely concurrently, the database may make one statement wait for the other's write lock; afterward, the version condition is evaluated against the appropriate state and one statement no longer matches. Waiting details and error modes depend on the engine, yet the version condition prevents both from blindly overwriting the same revision.

## 3. Why Does Conflict Detection Not Automatically Resolve Conflicts?

A version only indicates that the row changed since the read the application relied upon. It contains no information about user intent or rules for combining changes.

Suppose a document has two fields:

```text
title   = "Refund Process"
content = "Refund within 7 days"
version = 7
```

A changes `title` to `"Refund Policy"`. B changes `content` to `"Refund within 14 days"`. Both read version `7`.

After A saves successfully, the version becomes `8`. When B saves against version `7`, the system rejects it. This is a safe reaction, yet B is not automatically saved merely because B edited a different field. The row-level version column detects that the row changed; it does not automatically determine that two edits are independent and mergeable.

The application can choose from several policies:

- Reject and ask B to reload and edit again.
- Automatically merge if fields or content regions can be proven independent.
- Reapply B's intent onto the new version after re-validating business rules.
- Ask the user to review the diff and choose which content to keep.
- Use an atomic update or an associative domain operation if business rules allow.

No single policy fits every kind of data. For instance, automatically adding a quantity may make sense for a counter, whereas automatically overwriting an account balance or approval decision can have serious consequences.

## 4. Handling Strategies After Conflict Detection

### Reject and Ask the User to Reload

This is a simple, safe strategy for human-edited data. When the version mismatches, the application notifies the user that the record was updated by someone else, loads the latest version, and lets the user view the current content before deciding how to proceed.

Example message:

```text
Unable to save changes.
The document was updated by another session.
Please reload the data, review the latest changes, and try saving again.
```

The advantage is never arbitrarily choosing whose change wins. The drawback is that the user must redo part of their work, especially for long edits.

### Reload and Reapply Intent

For an expressible business operation, the application can load the latest data, re-check conditions, and execute the action against the current state.

For example, a user's request to "increase quantity by 5" can be represented as an operation adding `5`, instead of resending an absolute number computed by the UI from a stale value. After a conflict, the application reads the new state and applies the addition if rules remain valid.

Do not take an old payload and resend it verbatim without rechecking. A transaction that failed due to stale data may have relied on prices, limits, approval statuses, or access permissions that are no longer valid.

### Field-Level Merging

If A edited `title` and B edited `content`, the application can compare three versions:

1. The original copy B read (base version).
2. The current copy in the database after A committed.
3. The copy B wants to save.

If `title` was untouched by B and `content` was untouched by A, the two changes can be merged:

```text
Original copy:
    title   = "Refund Process"
    content = "Refund within 7 days"

Current version after A:
    title   = "Refund Policy"
    content = "Refund within 7 days"

B's changes:
    title   = "Refund Process"            (unchanged from base)
    content = "Refund within 14 days"     (modified)

Possible merged result:
    title   = "Refund Policy"
    content = "Refund within 14 days"
```

After merging, the application must conditionally update against the latest version just read. If another transaction modifies the row again before the update, the version check must detect the new contention. Never skip the version check merely because an in-memory merge succeeded.

Field-level merging is safe only when fields are genuinely independent. Two fields may be coupled by business rules—for example `currency` and `amount`, or `start_time` and `end_time`. Also consider updates to collections, JSON documents, or long text, where seemingly independent edits can still overlap.

### Specialized Content Merge Algorithms

For text, source code, or collaborative structures, three-way diff/merge, Operational Transformation (OT), or Conflict-free Replicated Data Types (CRDTs) can be used depending on product requirements.

These algorithms help combine concurrent edits, yet they are conflict-resolution mechanisms at the application layer or data model. The version column only detects that the base version is stale and triggers the merge workflow. It does not perform the merge algorithm itself.

After producing a merged result, the application still needs to save conditionally against the current version. If the version changed again, it must reload and recompute the merge or ask the user to handle it.

### Retrying the Entire Transaction

For transactions that can be safely re-executed, the application can roll back, start a new transaction, read the new state, and re-run the business logic. This is a retry that refreshes its input data.

```text
BEGIN new transaction
    read current data and new version
    re-check permissions and business invariants
    recompute result
    UPDATE ... WHERE version = expectedVersion
COMMIT if successful
```

If the version mismatches again, retry up to a configured limit or return a conflict to the caller. Retries must not run unbounded, because a hot row can cause transactions to fail continuously.

### Asking the User to Resolve Manually

For decisions with legal, financial, or business significance, automatic merging may be inappropriate. The system can display the original copy, the latest copy, and the user's pending change for an authorized person to decide.

For example, two staff members simultaneously approving or rejecting a request. This is not simply two text values that can be merged; the application needs clear state rules and usually must reject an action based on a stale state.

## 5. Optimistic Updates in SQL and Result Semantics

An optimistic update operation usually has three parts:

1. Read the row and obtain its version.
2. Perform work in the application based on the read data.
3. Update under the condition that the version still equals the read value, while incrementing the version.

Complete example:

```sql
-- Read
SELECT id, title, content, version
FROM documents
WHERE id = 42;

-- Suppose the read version is 7.
-- Application computes new content.

-- Conditional write
UPDATE documents
SET title = :newTitle,
    content = :newContent,
    version = version + 1
WHERE id = 42
  AND version = 7;
```

If the update affects `0` rows, the application must determine whether the record no longer exists, access is no longer permitted, or a version conflict occurred. If the update affects `1` row, the change was accepted at that statement; the transaction still needs to commit successfully for the change to become committed data.

### Why Must the Check Be Inside the UPDATE Statement?

A flawed approach is reading the version, comparing in Java, and then running an `UPDATE` without a version condition:

```text
SELECT version -> 7
if (version == 7) {
    UPDATE documents SET content = ... WHERE id = 42
}
```

Between the comparison in the application and the `UPDATE` statement, another transaction can update the row to version `8`. The unconditional `UPDATE` then overwrites the newer version. This is a *time-of-check to time-of-use* (TOCTOU) bug.

Putting `version = :expectedVersion` in the `WHERE` clause makes the check and modification an atomic operation at the database. No exclusive lock needs to be held from the initial read until the user finishes editing.

### Every Writer Must Follow the Same Protocol

Optimistic versioning is reliable only when every relevant write path updates and checks the version. If a script, batch job, or another service updates `content` without incrementing `version`, the application may fail to detect stale reads.

Verify:

- Does every `UPDATE` statement increment the version?
- Does every update statement include a version condition?
- Do batch/native SQL statements bypass ORM versioning?
- Do triggers or stored procedures modify data without updating the version?
- Are there cases where the version is reset, overflows, or is reused?

The version is a contract among data writers, not merely a decorative column in the schema.

## 6. Integer Versions and Timestamps

### Monotonically Increasing Versions

An integer column is usually the easiest choice to understand:

```text
version 7 -> version 8 -> version 9 -> ...
```

Each successful update increments the revision. The value does not depend on application clocks and is easy to compare with equality in `WHERE`.

### Using a Timestamp as a Version

Some systems use `updated_at` to detect stale data:

```sql
UPDATE documents
SET content = :newContent,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND updated_at = :expectedUpdatedAt;
```

This can work if the timestamp is updated on every write and has sufficiently high precision. However, it carries risks:

- Time resolution may cause two very close updates to receive the same timestamp.
- Clocks across multiple application nodes can skew if timestamps are generated in the application.
- Time zone conversions, formatting, and rounding during serialization/deserialization can break comparisons.
- A modification might fail to update the timestamp due to a write path bypassing the convention.

If a timestamp has only millisecond or second precision, two updates within the same interval may not produce distinct tokens. Integer versions are generally clearer and safer for optimistic locking. If using a timestamp, let the database generate the value and verify the precision of the column type, driver, and application.

### Other Version Tokens

A system can use a UUID, hash, or opaque token as a revision. The core requirement remains the same: the token must change when protected content changes and must be compared atomically on update. Content hashes can be useful when data is managed outside the database, though they do not automatically solve consistency between content and token.

## 7. Optimistic Locking in ORMs

ORMs typically provide a versioning mechanism so applications do not have to hand-write version conditions for ordinary update statements.

Example with JPA:

```java
@Entity
public class Document {
    @Id
    private Long id;

    private String title;

    @Lob
    private String content;

    @Version
    private Long version;
}
```

`@Version` marks the attribute used for optimistic locking checks. When an entity is read, the ORM stores its current version in the persistence context. When flushing changes, the ORM emits an update statement conditioned on the read version and increments the version if the update succeeds.

An illustrative SQL statement the ORM might emit:

```sql
UPDATE documents
SET title = ?,
    content = ?,
    version = 8
WHERE id = 42
  AND version = 7;
```

If no row matches, the ORM detects an optimistic lock failure. In JPA, the application may encounter `OptimisticLockException`; with Spring, the error may be wrapped in a framework- or persistence-provider-specific optimistic locking exception.

### Errors May Surface at Flush or Commit

Do not assume the error always occurs immediately at the `save()` call. Some ORMs defer SQL until flush, before a subsequent query, or at transaction commit. Therefore, tests and error handling must surround the boundary where updates are actually executed.

After an optimistic lock failure, the transaction may already be marked rollback-only or unusable. The safe approach is typically to roll back the current transaction and open a new transaction to re-read and handle the conflict.

### Bulk Updates and Native SQL

Bulk JPQL, native SQL, or updates outside the persistence context may bypass the ORM's automatic versioning mechanism depending on the statement and provider. When using these write paths, proactively add the version condition and increment the version, while synchronizing or refreshing the persistence context so in-memory entities do not retain stale state.

Never assume that simply declaring `@Version` automatically protects every SQL statement in the application. Inspect the actual SQL of every write path.

## 8. HTTP ETag and If-Match: The Same Idea at the API Layer

Stale data detection is not confined to databases. HTTP APIs can use an ETag to represent a resource version. The client receives the ETag on read, then sends the token back in the `If-Match` header on update.

Example:

```http
GET /documents/42
```

Response:

```http
HTTP/1.1 200 OK
ETag: "document-42-v7"
Content-Type: application/json

{
  "id": 42,
  "title": "Refund Process",
  "content": "Refund within 7 days"
}
```

Client updates with a precondition:

```http
PUT /documents/42
If-Match: "document-42-v7"
Content-Type: application/json

{
  "title": "Refund Process",
  "content": "Refund within 14 days"
}
```

If the resource still carries that ETag, the server can accept the update and issue a new ETag. If another client updated the resource, the `If-Match` condition no longer holds and the server returns `412 Precondition Failed` per HTTP semantics.

ETag/If-Match conveys the same idea: "execute only if the resource is still at the version I read." The server still must decide how to handle precondition failure. HTTP does not automatically merge two payloads or pick better content.

If an API uses `If-Match: *`, the condition only requires that the resource exist; it does not check the exact revision the client read. To protect against overwriting stale data, the client must send the specific validator provided by the server.

## 9. Choosing a Resolution Strategy by Data Type

Not every conflict should be handled the same way. Consider the meaning of the data and operation:

| Data/Operation Type | Typically Suitable Handling | Why |
|---|---|---|
| User-edited text documents | Display diff, three-way merge, or prompt reload | Users need to preserve intentional content. |
| Counters or cumulative quantities | Use atomic addition or associative operations | Both additions can be applied without overwriting absolute values. |
| Account balances | Conditional checks, locking, or atomic operations in a transaction | Balances must never be automatically merged from stale snapshots. |
| Approval states | Reject stale state transitions and require reload | State transitions carry business meaning, not text edits. |
| Configuration records with coupled fields | Compare and merge with invariant checks | Two separate fields may constrain each other. |
| Jobs in a queue | Atomic claim, lock, or lease with token | Must prevent multiple workers from claiming the same job. |

### Commutative or Associative Operations

Some actions can be modeled as change commands instead of resending the entire state. For example, `increment counter by 1` is usually easier to combine than `set counter = 10` when two clients both computed `10` from the same old value.

However, commutativity depends on business rules. Adding quantities may be mathematically commutative, yet still require non-negative bounds or maximum limits. An inventory restock command and a sales command may need to be checked against the same invariant. Do not skip checks merely because an operation looks additive.

## 10. Distinguishing Optimistic Locking from Automatic Merging and Retries

These three behaviors have distinct goals:

| Behavior | Question it answers | Example |
|---|---|---|
| **Stale data detection** | Is the data still at the revision I read? | `UPDATE ... WHERE version = 7` updates `0` rows. |
| **Conflict resolution** | When two changes compete, which business outcome is accepted? | Reject, field merge, three-way merge, or ask the user to choose. |
| **Retry** | Can the operation be re-executed after fetching fresh data? | Roll back, read version `8`, re-validate, and attempt update. |

Optimistic locking provides the signal for the application layer to begin conflict handling. It does not automatically perform the other two behaviors. A framework may provide a retry utility or a product may integrate merging, but those are additional features with their own policies—not automatic consequences of a version column.

### Retrying Is Not Blind Conflict Resolution

For example, a transaction reads a product price of `100`, checks the buyer's credit limit, and writes an order. Meanwhile, the price changes to `150`. If the transaction fails due to a stale version and the application simply re-runs `INSERT order` with price `100`, it ignored the new data and may sell at the wrong price.

A proper retry must:

1. Roll back the failed transaction.
2. Open a new transaction and re-read the necessary data.
3. Re-check permissions, prices, limits, and relevant invariants.
4. Recompute the result based on the new state.
5. Update conditionally against the version just read.
6. Commit if all conditions remain valid; otherwise, return a business error or retry within bounds.

If the transaction sends an email or calls an external service before committing, a retry can cause duplicates. Such side effects require an idempotency key, outbox, or appropriate coordination mechanism.

## 11. Limitations of Single-Row Versioning

A version on one row protects conditional updates to that row. It does not automatically protect all data that a business decision read.

Suppose a rule requires at least one doctor on call at all times. `T1` reads the statuses of doctors 1 and 2, then updates doctor 1's row. `T2` reads the same state, then updates doctor 2's row. If each row's version is checked individually, both transactions can still write successfully because they update different rows. The final outcome may leave zero doctors on call.

This is a form of *write skew* under snapshot mechanisms. To protect cross-row invariants, you need synchronization whose scope covers all relevant data, such as:

- Serializable isolation or an equivalent dependency-tracking mechanism.
- A shared coordinating row that every transaction must conditionally update.
- A shared lock acquired before reading and checking the invariant, using appropriate database engine semantics.
- A database constraint capable of safely expressing and enforcing that invariant.

A single version column does not substitute for defining the invariant's scope. If a decision depends on multiple rows, protect every dependency that could invalidate the decision.

## 12. Testing Stale Data Detection

A useful test needs two independent transactions or two clients to create real contention.

### Testing Two Clients Saving the Same Version

Prepare a document at version `1`. Both clients read the document:

```text
Client A: GET document -> version 1
Client B: GET document -> version 1

Client A: UPDATE where version = 1 -> 1 row updated
          database version becomes 2

Client B: UPDATE where version = 1 -> 0 rows updated
```

The test must verify:

- Only one update succeeds from version `1`.
- The version increments exactly once.
- The winning transaction's content is preserved.
- The losing transaction receives a clear conflict outcome.
- The application does not silently overwrite or skip the version condition.

### Testing Independent Updates

Have two transactions edit two different rows with their own versions. Without cross-row invariants, both should succeed. This test prevents overly broad configurations that cause unrelated updates to conflict.

### Testing All Write Paths

Perform updates via ORM, native SQL, batch jobs, admin scripts, and other services. Verify all write paths advance the revision. A single write path bypassing the version can break the entire optimistic locking guarantee.

### Testing Post-Conflict Handling

Test all three possible policies: reject, merge, and retry. Verify merges always rely on base version, latest version, and intended content; verify retries re-read and re-validate business logic; verify external side effects outside the database are not duplicated.

## 13. Common Design Mistakes

- **Comparing version in the application and then running an unconditional update:** creates a TOCTOU window, because the version can change between checking and writing. Put the version in the `WHERE` clause.
- **Failing to increment the version on every write path:** one writer skipping the version prevents other writers from detecting data changes.
- **Using a low-precision timestamp:** two updates can receive the same token, losing conflict detection.
- **Automatically retrying an old payload:** can reapply a decision based on stale prices, permissions, or state.
- **Assuming version mismatch means fetching the latest record and overwriting:** that only changes who wins, without resolving the meaning of the two edits.
- **Versioning only one row when rules depend on multiple rows:** write skew can still occur.
- **Failing to handle errors at flush/commit:** exceptions may arise later than the `save` call, slipping past the handling scope.
- **Using bulk updates while forgetting versioning:** automatic ORM mechanisms may be bypassed.

## 14. Conclusion

Optimistic locking uses a revision or version token to detect that the data an application read is no longer the current version when it attempts to write. The version condition is checked atomically in the update statement, preventing blind overwrites and signaling contention to the application.

When the version mismatches, the system only knows the operation was based on stale data. The application must select an appropriate policy: reject, reload and re-validate, merge changes, reapply a business command, retry the entire transaction, or ask the user to decide. Each option must be grounded in data semantics and business invariants. In particular, retries must use a fresh snapshot and recompute; row-level versioning also does not automatically protect multi-row rules. **Conflict detection is a correctness safeguard; conflict resolution is a business and application policy decision.**
