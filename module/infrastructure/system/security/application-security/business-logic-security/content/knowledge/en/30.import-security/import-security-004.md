# Import duplicate handling

## 1. How can duplicate records become a business logic vulnerability?

In the **Import Security** chapter of the business logic security module, duplicate handling during import is not merely removing identical rows. The goal is to ensure that resubmitting, splitting, or concurrently running a dataset does not produce effects that business rules forbid.

For example, a partner submits a file recording loyalty reward points. A row with event code `reward-204` adds 500 points to a customer. The partner resends the file because they did not receive a response. If the system treats every import as a fresh credit, the same event is applied twice. An authorized importer could also intentionally rename the file, reorder rows, or spawn two concurrent jobs to exploit this flaw.

Conversely, overly broad deduplication causes data loss. Two legitimate transactions with the same amount, customer, and date are not necessarily the same transaction. You must define **object identifiers**, **operation identifiers**, and **conflict policies** before writing deduplication logic.

This lesson focuses on business invariants, object-level authorization, atomicity, and idempotency in duplicate handling. File format validation is an input precondition; it does not stop a syntactically valid operation from being applied multiple times.

## 2. There are multiple kinds of duplicates

| Duplicate layer | Example | Question to answer |
|---|---|---|
| Request | User clicks twice or client retries | Is this the same job-creation request? |
| File | Same content resubmitted under a different name | Is running that file again allowed for a different purpose? |
| Rows within a file | Two rows have the same customer code | Ignore, merge, update, or reject? |
| Business object | Customer already exists in the tenant | Is the importer allowed to create new or update that object? |
| Event/operation | Same point-award code appears in two files | Has this effect already been committed? |
| Concurrent work | Two workers process the same key | Which mechanism arbitrates and protects invariants? |

Do not use a single `deduplicate=true` flag to gloss over all the distinctions above.

### 2.1. Duplicate data does not equal duplicate effect

Two rows with the same `customerCode` can be two consecutive updates to the same customer. Two rows with different payloads sharing the same `eventId` can be a dangerous conflict: an event once used to add 500 points is resubmitted to add 5,000 points.

Therefore, an “already exists” result is insufficient. The system must distinguish:

```text
Same key + same operation semantics      → may be a valid replay.
Same key + different operation semantics → conflict, do not overwrite silently.
Different key + identical payload        → may be two valid operations.
```

### 2.2. Duplicate filenames are not business identifiers

Filename, upload path, row number, and submission timestamp are not stable enough to identify an operation. Senders can change them easily. Row numbers are helpful for pinpointing errors, but they are not durable identifiers when an event is resent in a different file.

## 3. Write invariants before choosing a handling strategy

Suppose the system imports partner-issued point-credit commands. A set of invariants might be:

| Code | Invariant |
|---|---|
| D1 | An object key is unique only within the defined tenant and data source scope |
| D2 | A business event produces at most one committed effect within its identifier scope |
| D3 | Same operation identifier with different payload must conflict, not silently update |
| D4 | Replay must not bypass current permission checks or disclose out-of-scope results |
| D5 | Key collision does not automatically grant permission to update an existing object |
| D6 | Deduplication record and business change must commit together within the same atomic boundary |
| D7 | Two concurrent workers must not both win the right to apply the same operation |
| D8 | Duplicate-row handling policy must be deterministic and not depend arbitrarily on worker scheduling |

For instance, D2 does not mean “each customer can receive points only once.” The right scope is an explicitly identified event. A customer can still receive points from multiple distinct valid events.

If the business operation is creating customers rather than crediting points, an invariant might be “each `externalCustomerId` from a source maps to at most one customer within the tenant.” That is an object invariant, distinct from an operation-application-count invariant.

## 4. Designing identifier keys and normalization

### 4.1. Keys must have the right scope

A key typically needs multiple components:

```text
Object key:
  (tenantId, sourceSystem, externalCustomerId)

Operation key:
  (tenantId, sourceSystem, operationType, sourceEventId)

API idempotency key:
  (tenantId, subjectId, endpointOrAction, idempotencyKey)
```

`tenantId` and `sourceSystem` must be bound from server-verified context. Do not allow senders to change the source system freely to bypass the deduplication ledger unless they are authorized to use that source and the business genuinely treats it as a separate namespace.

Event identifiers must also be stable on the event producer side. If a caller can generate a fresh `sourceEventId` on every submission, the ledger only deduplicates matching IDs; it does not stop someone from fabricating multiple distinct event IDs. Business logic still needs trusted origins, reconciliation, quotas, and event validity checks.

### 4.2. Normalization must follow the data contract

For example:

```text
" KH-001 " and "KH-001" share the same key if rules permit trimming outer whitespace.
"kh-001" and "KH-001" share a key only if codes are case-insensitive.
"00123" and "123" may be two distinct codes if leading zeros are significant.
```

Do not blindly apply lowercasing, diacritic stripping, or numeric casting across all columns. Those transformations can merge two distinct objects. For Unicode, pick explicit normalization rules if the domain requires it; person or company names are usually insufficient as unique keys.

Normalization rules in the parser, in-file duplicate checker, and database constraints must be consistent. If the application compares case-sensitively while the database compares case-insensitively, import outcomes can depend on when constraints are hit.

Required keys should not be left blank. Do not expect a unique constraint over nullable columns to enforce business invariants as intended; define missing-value rules and account for the behavior of the database in use.

### 4.3. Payload fingerprints for conflict detection

For each applied operation, store a fingerprint of the canonicalized payload:

```text
canonicalPayload = {
  schemaVersion,
  operationType,
  targetCustomerId,
  points,
  effectiveDate,
  businessReason
}
payloadFingerprint = hash(canonicalPayload)
```

The canonical form must retain every field that changes business semantics, including currency, operation type, target object, or relevant mapping options. Do not hash only the “most important” fields and omit a field that can alter the effect.

Transport attributes like filename or row number generally should not dictate whether two operations mean the same thing. However, processing options like `CREATE_ONLY` vs. `UPSERT` can alter semantics, so include them in the request identifier or appropriate fingerprint.

Hashes assist with comparison; they do not authenticate the sender and do not replace authorization checks. For high-risk data, store canonical content or sufficient reconciliation evidence rather than keeping only an opaque digest.

## 5. Choosing duplicate-handling policies explicitly

| Policy | Behavior | Conditions to control |
|---|---|---|
| `REJECT` | Reject duplicate-key rows or groups | Must specify rejected scope and whether other parts can commit |
| `SKIP_IDENTICAL` | Skip replays with identical semantics | Must compare payloads, not merely check key existence |
| `CREATE_ONLY` | Create only when object does not exist | Must not silently switch to update on collision |
| `UPDATE_EXISTING` | Update only existing objects | Must check permissions on target object and editable fields |
| `UPSERT` | Create or update by key | Both branches may require distinct permissions and invariants |
| `MERGE` | Merge per business rules | Requires deterministic, tested rules; never sum all fields by default |

### 5.1. “Last row wins” can turn into manipulation

A file contains two rows:

```csv
externalCustomerId,creditLimit
C-17,1000000
C-17,900000000
```

If the preview screen shows the first row while the worker applies the last row, an approver may approve a different value than what is actually applied. Parallel execution also makes “last row” depend on completion order rather than file order.

For sensitive fields, the easily defensible choice is to reject the entire duplicate-key group with conflicting payloads and require the sender to clarify. If a precedence rule is accepted, compute the deterministic outcome before approval and bind approval to that exact normalized dataset.

### 5.2. Merging does not mean accumulating

`balance`, `inventory`, or `rewardPoints` can represent either an absolute value or a delta. `SET points = 500` and `ADD points = 500` behave very differently under replay.

Do not infer the operation from column names. State the operation type explicitly. For additive changes, use event identifiers and a ledger to prevent duplicate application. For absolute updates, still check versions or ordering so an old import does not overwrite newer state.

## 6. Object-level authorization must be checked on both branches

Someone permitted to create customers is not necessarily permitted to update every existing customer. This is a common bug when adding `UPSERT` for import convenience:

```text
If not exists → check CREATE → create.
If exists     → update immediately because it's treated as duplicate handling.
```

The second branch has become an authorization bypass.

The proper flow verifies tenant, data source permission, operation permission, and target object permission. For updates, it must also verify editable fields, business state, and approval conditions.

When colliding with an object the sender is not allowed to know about, do not return details such as owner name, email, or internal ID. Return a limited-disclosure error code such as `ROW_NOT_APPLICABLE` per API conventions. Error reports must also enforce corresponding read permissions.

Replaying an old operation must never resurrect revoked permissions. The system can note internally that the event was already applied, while allowing the caller to view results, download reports, or proceed must obey current permissions.

## 7. Multi-layered duplicate protection

### 7.1. API layer: preventing duplicate job creation

Clients can send an `Idempotency-Key` when creating a job. The server stores the key scoped to tenant, subject, and action, along with a request fingerprint.

```text
Same key + same request      → return created job if caller is still allowed to view it.
Same key + different request → report conflict.
Different key                → may create another job, but must not bypass business deduplication.
```

The fingerprint definition must include the immutable upload or file digest, mapping, processing mode, and options affecting outcomes. Do not use filename alone to identify requests.

### 7.2. File layer: detecting resubmission of identical content

File digests are useful to notify “this file was already processed” or reduce redundant work. However:

- Same data with reordered rows produces a different digest.
- Changing encoding or line endings alters bytes without changing meaning.
- Same bytes with a different mapping can yield different effects.
- Identical content is sometimes legitimately re-imported for a new period or business context.

Thus, a file digest is an orchestration-layer signal. It does not replace operation keys and data-layer constraints.

### 7.3. Staging layer: grouping and detecting in-file conflicts

After parsing and normalization, group by business key. Reconcile rows sharing the same key, preserving row origin and decision outcomes.

If files are chunked, checking within each chunk is insufficient. Two duplicate rows can sit in different chunks. Use a staging table indexed by canonical key, partition processing by key, or run a whole-file grouping pass before apply. Choose an approach suited to scale while upholding the same invariant.

### 7.4. Database layer: concurrency arbitration point

Pre-checking with `SELECT` only provides early feedback; a unique constraint or equivalent mechanism arbitrates two concurrently writing transactions.

Illustrative constraint SQL—adapt types and syntax for your target database:

```sql
CREATE TABLE imported_operation (
    tenant_id          VARCHAR(64)  NOT NULL,
    source_system      VARCHAR(64)  NOT NULL,
    operation_type     VARCHAR(64)  NOT NULL,
    source_event_id    VARCHAR(128) NOT NULL,
    payload_fingerprint VARCHAR(128) NOT NULL,
    result_reference   VARCHAR(128) NOT NULL,
    applied_at         TIMESTAMP   NOT NULL,
    UNIQUE (tenant_id, source_system, operation_type, source_event_id)
);
```

The unique constraint protects key uniqueness; it does not check payloads, permissions, or effect validity. Never use `ON CONFLICT DO NOTHING` to turn every conflict into a silent success without comparing semantics.

## 8. Transactions: ledger and effect must move together

### 8.1. Both separated write orders are flawed

```text
Point credit commits → ledger write fails
  → retry sees no ledger entry, may credit points again.

Ledger write commits → point credit fails
  → retry sees ledger entry, may skip an effect that never happened.
```

Within a transactional database, place the business change, ledger entry, and row outcome inside the same apply-unit transaction. If emitting external events, write to an outbox inside that transaction; actual dispatch occurs afterward.

A row lock, unique constraint, or claim operation must ensure only one transaction wins the right to apply the same key. Never catch a unique error and continue querying within a transaction already marked failed by the database; use proper conflict handling or roll back and re-read in a valid transaction.

### 8.2. Illustrative Java pseudocode

The following example describes importing point-credit events. This is pseudocode, not a complete implementation. It assumes point updates, the ledger, and the outbox reside in the same database; current permissions are verified within the consistency boundary of the apply decision.

```java
ApplyResult applyReward(ImportContext context, CanonicalReward row) {
    return transactions.required(() -> {
        access.requireCurrentImportPermission(context);

        OperationKey key = OperationKey.of(
            context.verifiedTenantId(),
            context.verifiedSourceSystem(),
            "ADD_REWARD_POINTS",
            row.sourceEventId());

        // Repository must arbitrate concurrency, not unrestricted SELECT then INSERT.
        // An incomplete claim state must not commit independently of the effect.
        OperationClaim claim = ledger.claimOrLoadWithinTransaction(key);

        Customer customer = customers.lockByTenantAndExternalId(
            context.verifiedTenantId(), row.externalCustomerId());

        access.requireCanApplyReward(context.subject(), customer);

        String fingerprint = fingerprints.forReward(row, customer.id());

        if (claim.alreadyApplied()) {
            if (!claim.fingerprint().equals(fingerprint)) {
                throw new OperationPayloadConflict();
            }
            return ApplyResult.replayed(claim.authorizedResultReference());
        }

        businessRules.requireRewardEventAllowed(context, customer, row);
        customer.addRewardPoints(row.points());
        customers.save(customer);

        RewardEntry entry = rewardEntries.record(key, customer.id(), row.points());
        ledger.completeClaim(claim, fingerprint, entry.id());
        rowResults.markApplied(context.jobId(), row.rowId(), entry.id());
        outbox.appendRewardApplied(key, entry.id());

        return ApplyResult.applied(entry.id());
    });
}
```

`claimOrLoadWithinTransaction` requires a concrete database design: locking an existing row, inserting with a unique constraint, or an equivalent arbitration mechanism. On losing contention, the flow must read the winner's committed result in a valid transaction and compare payloads; never treat an uncommitted claim as proof that the effect completed.

Pseudocode does not automatically solve all deadlocks. The entire system must follow consistent lock ordering and retry transactions when appropriate. Fingerprints must also bind the exact object mapping so changing external ID mappings does not turn a replay into an operation on a different object.

### 8.3. External systems

An outbox prevents losing the intent to send a message after commit, though the message itself can be delivered multiple times. Receiving systems need idempotency keyed by event identifier or an equivalent processing contract.

Do not conclude from “the internal ledger has no duplicates” that a payment gateway, inventory service, or email service executed only once. Deduplication boundaries must align with actual effects and inter-party protocols.

## 9. State machines, retries, and late-arriving data

Row outcomes should clearly distinguish:

```text
PENDING → APPLIED
        → REPLAYED_IDENTICAL
        → REJECTED_DUPLICATE_CONFLICT
        → REJECTED_FORBIDDEN
        → REJECTED_BUSINESS_RULE
        → RETRYABLE_FAILURE
```

`REPLAYED_IDENTICAL` means the corresponding effect was confirmed committed earlier; it does not mean “encountered any unique error.” Never use this state for a row where it is unknown whether a previous effect occurred.

### 9.1. Retries do not generate new identifiers for old operations

If a retry generates a new `sourceEventId`, the system treats it as a different event. A retry job may have a new ID for operational management, but it must preserve the original business identifier and evidence linking it to the prior attempt.

When a commit outcome is unknown due to a lost connection, query the ledger by the stable key before deciding to reapply. Never assume a timeout means the transaction rolled back.

### 9.2. Old updates must not win merely by arriving later

Suppose two updates for the same customer have source versions 10 and 11. Version 11 is imported first, and version 10 arrives late. Deduplicating by `eventId` alone does not prevent version 10 from overwriting newer data.

An additional invariant for ordering or object version is needed, such as only accepting updates when the source version exceeds the applied version and meets concurrency conditions. Two differing payloads with the same version must conflict for reconciliation, rather than arbitrarily choosing whichever arrived last.

### 9.3. Do not alter source data under an old approval

If a preview was approved, the file, mapping, duplicate policy, and canonical data form must be frozen via appropriate versions or digests. Changing a duplicate row, switching mode from `CREATE_ONLY` to `UPSERT`, or altering precedence rules can change effects; require re-approval when policy demands.

## 10. Common logic attacks

### 10.1. Resubmitting with a different filename or row order

An abuser renames the file or shuffles row order to bypass file-digest checks. If deduplication exists only at upload time, the event can be reapplied.

Mitigation is stable operation identifiers at the business layer, independent of position in the file.

### 10.2. Exploiting the upsert branch to edit out-of-scope objects

A user with only create permissions imports an existing customer code. The server falls into the update branch and overwrites credit limits or owners.

Mitigation is separating create and update permissions, checking object and field rights, and never treating key collisions as an authorization exception.

### 10.3. Resubmitting the same ID with an inflated value

An already-applied 500-point credit event is resent as 5,000 points under the same code. If `UPSERT` on the ledger or business table blindly overwrites, history and effects fall out of sync.

Mitigation is keeping committed operations immutable per identifier, comparing payloads, and creating a dedicated adjustment operation if correction is genuinely needed.

### 10.4. Running concurrently to bypass existence checks

Two jobs concurrently check that no record exists, then both create or credit points. Unique constraints protect objects, while the ledger and transactions protect effects.

Never use in-memory locks within a single process as a uniqueness guarantee if the system has multiple instances or workers.

### 10.5. Mixing tenants or data sources

If tenant is omitted from keys and query predicates, a record can be merged wrongly with another tenant. If the data source can be declared arbitrarily by the client, they can change the source to evade the ledger.

Mitigation is explicit identifier scoping, verified context, and authorization checks on source usage.

## 11. Test matrix

Prepare two tenants, multiple users with different create/update permissions, two data sources, and an already-applied point-credit event. For point-credit scenarios, verify final balances and journal entries, not just the reported successful row count.

| Scenario | Outcome to prove |
|---|---|
| Same row appears twice in one file | Outcome obeys defined policy; effect not applied twice |
| Same event across two different chunks | Deduplication remains effective across the entire job |
| Same event across two different jobs | Only one effect commits; second receives appropriate replay result |
| Same key, different payload | Reports conflict; does not overwrite old effect |
| Two events with different IDs, same amount/points | Not mistakenly deduplicated if both are valid events |
| Same object code in two tenants | Not mistakenly merged or disclosed across tenants |
| Spoofed source system | Rejected if sender is unauthorized to use that source |
| Different representations treated as same key | Parser, staging, and database reach the same decision |
| Code with leading zeros | Not mistakenly merged if contract treats them as distinct codes |
| User with create permission encounters existing object | Not allowed to update without update permission |
| Replay after permission revocation | No new effect applied, no unauthorized result returned |
| Same Idempotency-Key with different mapping | Request conflict detected |
| Two workers process the same event | Only one creates the effect; the other reads the committed result |
| Crash after business change but before ledger inside transaction | Both roll back or both commit; no diverged state |
| Connection lost after commit | Retry reconciles ledger and creates no second effect |
| Old source update arrives after newer version | Does not overwrite contrary to version rules |
| Outbox re-delivers same event | Receiving system creates no duplicate effects beyond contract |

Concurrency tests should use barriers or controllable pauses so two transactions enter the contention region simultaneously. Verify that ledger, business records, row results, and outbox all remain consistent. A sequential test will never catch a `SELECT`-then-`INSERT` bug.

Failure tests should inject faults before commit, after commit but before recording response, and during external message dispatch. These fault points have different implications for retry decisions.

## 12. Import results and audits must be explainable

Do not merge the following counts into a single “success” number:

```text
appliedCount                 → new committed effects
replayedIdenticalCount       → previously committed operations, not reapplied
duplicateConflictCount       → same key with different semantics
rejectedCount                → rejected by authorization or other invariants
retryableFailureCount        → incomplete, retryable per workflow
```

Count buckets must be mutually exclusive for the chosen processing unit. When a key group spans multiple input rows, report both row counts and normalized operation counts clearly so users do not confuse the two quantities.

Audits should record tenant, subject, data source, job ID, row or row group, operation key, rule fingerprint/version, decision, and result reference. Do not log full personal data merely to explain duplicates. Error reports are also data requiring access control and retention limits.

Deduplication ledgers should not be arbitrarily deleted alongside uploaded files. If the ledger expires before the window during which an event can be resent, old replays can produce new effects. Retention policies or replacement markers must align with business lifecycles, reconciliation needs, and data protection requirements.

## 13. Design exercise

An inventory adjustment import system has three columns: `warehouseCode`, `eventId`, `quantityDelta`. Each file is split into multiple chunks. Currently, the server uses a file digest to prevent resubmission and executes `stock = stock + quantityDelta` for every valid row.

Redesign the system to satisfy:

1. The same event must not increase stock a second time, even if the file is renamed, reordered, or sent from another job.
2. Same event ID with changed warehouse or quantity must result in a conflict.
3. Users may only adjust warehouses within their currently granted scope.
4. Two concurrent workers and retries after timeout must not break invariants.
5. Modifying the quantity of an already-applied event must go through a new controlled adjustment workflow.

A sound solution scopes event IDs by verified tenant and source; stores a fingerprint covering warehouse, operation type, and quantity; arbitrates via a unique constraint; commits ledger, stock change, and outbox together; and checks warehouse permissions at apply time.

An acceptable design must answer: **“Is this a new operation or a resubmission, and what evidence guarantees the same operation cannot create additional effects?”** The answer must live in the persisted data, transactions, and actually enforced policies.
