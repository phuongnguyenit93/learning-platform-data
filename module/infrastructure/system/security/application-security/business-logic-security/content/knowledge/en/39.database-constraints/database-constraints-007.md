# Constraint bypass testing

## 1. Goal: find paths that break invariants despite existing constraints

In the **Database Constraints** chapter of the business logic security module, declaring a constraint is not enough to conclude a business rule is protected. You must verify whether every effect-producing path actually passes through the right constraint, the right data scope, and the right transaction boundary.

**Constraint bypass testing** is testing aimed at finding ways data or operations pass through control layers while still producing a state that violates the invariant to be protected.

Examples:

- UNIQUE exists yet allows multiple NULLs in the business key.
- Foreign key checks that an ID exists yet fails to constrain the same tenant.
- CHECK enforces positive amounts yet the column still accepts NULL.
- API rejects direct state edits yet an import job writes directly from client data.
- Database rejects a duplicate record after the application has already called an external benefit-issuing service.
- Transaction rolls back internal data yet a message or payment capture was already sent earlier.

The word "bypass" does not necessarily mean the database ignored a valid constraint. Many bugs stem from a constraint expressing only part of a rule, sitting on the wrong table, or running after the side effect already happened.

This lesson guides designing test scenarios in authorized environments using controlled mock data and services. SQL examples are illustrative fixtures, not instructions to alter schemas or test payloads against live production systems.

## 2. Distinguish four test outcome types

Before each test, know which layer is responsible for blocking the behavior:

| Outcome type | Example | Evaluation |
|---|---|---|
| Constraint must block | Inserting a negative amount into a column with a matching CHECK | If it commits, the data barrier fails the design |
| Constraint does not express full invariant | Disabling two admins in two different rows | Requires locks, isolation, or additional data modeling |
| Constraint passes but authorization is wrong | Writing to another customer's valid order | Authorization must block; FK does not prove actor permission |
| Data blocked yet side effect occurred | Duplicate INSERT rejected after payment capture was sent | Test still fails on business grounds |

Do not treat every successful INSERT as a bypass. If data is valid and the action is authorized, it must succeed. A test suite containing only negative cases can hide a "block everything" bug.

Nor should an exception be treated as proof that the test passed. Determine where the error came from, whether the transaction committed partially, and whether the final side effect upholds the invariant.

## 3. Map invariants, constraints, and write paths

A test design table should include at least:

| Component | Question |
|---|---|
| Invariant | What must hold true after committed operations? |
| Constraint | What are its name, type, columns, predicate, and validation state? |
| Scope | Which tenant, account, resource, and lifecycle are protected? |
| Write path | API, job, import, internal SQL, consumer, or admin tool? |
| Technical actor | Does the connection use app privileges, job privileges, or migration privileges? |
| Enforcement timing | Before side effect, at statement execution, or at commit? |
| Oracle | How do you verify the invariant and actual effect count? |

Mapping example:

```text
Invariant:
  Within a tenant and account, one client_reference receives at most one request.

Barrier:
  UNIQUE (tenant_id, account_id, client_reference)
  All business key components are NOT NULL.

Write paths:
  Request-creation API, consumer, batch import.

Oracle:
  At most one committed request per business key.
  At most one business command issued for the same intent.
  No side effect before successfully claiming write rights.
```

If no constraint expresses the invariant, record that as a gap requiring another layer to protect. Do not name a test "unique protects total amount" when UNIQUE only checks a reference code.

## 4. Multi-layer constraint fixture example

Examples use PostgreSQL to make NULL behavior, error codes, and transactions explicit. Do not assume all databases or test libraries share identical semantics.

```sql
CREATE TABLE business_account (
    tenant_id  uuid NOT NULL,
    id         uuid NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE payment_request (
    tenant_id         uuid        NOT NULL,
    id                uuid        NOT NULL,
    account_id        uuid        NOT NULL,
    client_reference  varchar(80) COLLATE "C" NOT NULL,
    amount_minor      bigint      NOT NULL,
    currency          varchar(3)  NOT NULL,
    state             varchar(20) NOT NULL DEFAULT 'PENDING',
    requested_by      uuid        NOT NULL,
    approved_by       uuid,
    approved_at       timestamptz,
    version           bigint      NOT NULL DEFAULT 1,

    PRIMARY KEY (tenant_id, id),

    CONSTRAINT uq_payment_request_reference
        UNIQUE (tenant_id, account_id, client_reference),

    CONSTRAINT fk_payment_request_account
        FOREIGN KEY (tenant_id, account_id)
        REFERENCES business_account (tenant_id, id),

    CONSTRAINT ck_payment_request_reference_format
        CHECK (client_reference ~ '^[A-Z0-9_-]{1,80}$'),

    CONSTRAINT ck_payment_request_amount
        CHECK (amount_minor > 0),

    CONSTRAINT ck_payment_request_currency
        CHECK (currency IN ('VND', 'USD')),

    CONSTRAINT ck_payment_request_state
        CHECK (state IN ('PENDING', 'APPROVED', 'REJECTED')),

    CONSTRAINT ck_payment_request_approval_fields
        CHECK (
            (state = 'APPROVED'
                AND approved_by IS NOT NULL
                AND approved_at IS NOT NULL)
            OR
            (state IN ('PENDING', 'REJECTED')
                AND approved_by IS NULL
                AND approved_at IS NULL)
        ),

    CONSTRAINT ck_payment_request_not_self_approved
        CHECK (approved_by IS NULL OR approved_by <> requested_by),

    CONSTRAINT ck_payment_request_version
        CHECK (version > 0)
);
```

The fixture is intentionally simple:

- Supports only two currencies for testing, not a complete currency catalog.
- `requested_by` and `approved_by` must be bound by the application to authenticated actors; this schema does not model full identities and roles.
- The CHECK on version requires only a positive value, without enforcing version increments across every UPDATE.
- The CHECK on state checks only the current row's status, without preventing all invalid transitions.
- No aggregate quota invariant exists in the fixture; if the business requires one, a separate mechanism must be added.

These boundaries are deliberate targets so tests accurately distinguish structural constraints from rules that other layers must enforce.

## 5. Test each constraint with near-valid data

Prepare one valid baseline request. Each negative case changes only one primary condition so you know precisely why it must be blocked.

| Variation from baseline | Expectation in fixture |
|---|---|
| `amount_minor = 0` or negative | Rejected by amount CHECK |
| `amount_minor = NULL` | Rejected by NOT NULL |
| `client_reference = NULL` | Rejected by NOT NULL |
| Empty reference, spaces, or lowercase | Rejected by format CHECK per fixture contract |
| Same business key with different request ID | Rejected by UNIQUE |
| Account does not exist in tenant | Rejected by foreign key |
| Account belongs to another tenant with no match in current tenant | Rejected by composite foreign key |
| `currency = 'XXX'` | Rejected by fixture currency CHECK |
| `state = 'ADMIN_APPROVED'` | Rejected by state CHECK |
| `APPROVED` missing `approved_by` or `approved_at` | Rejected by approval-structure CHECK |
| `PENDING` containing approval data | Rejected by approval-structure CHECK |
| Approver equals requester | Rejected by row-level identity-separation CHECK |
| `version = 0` | Rejected by version CHECK |

Corresponding positive cases must also exist: positive amounts, compliant references, accounts in the right tenant, and `APPROVED` states with a different approver from the requester must pass the constraint layer. Actual approval authority of the approver must still be checked in the application.

In PostgreSQL, useful SQLSTATEs for classifying tests include:

| SQLSTATE | Error type |
|---|---|
| `23502` | NOT NULL violation |
| `23503` | Foreign key violation |
| `23505` | Unique violation |
| `23514` | CHECK violation |

Verify the error code and expected constraint when the driver provides that metadata. Do not check by searching for a word inside an error message, and do not assume database check ordering if a payload violates multiple constraints simultaneously.

Values overflowing `bigint` may be rejected during parsing or type conversion rather than producing `23514`. Tests must distinguish data-type errors from CHECK errors while still verifying no business side effect occurred.

## 6. Semantic gaps easily overlooked

### 6.1. CHECK can accept UNKNOWN

A weaker fixture might declare:

```sql
CREATE TABLE weak_amount_example (
    id            uuid PRIMARY KEY,
    amount_minor  bigint,
    CHECK (amount_minor > 0)
);
```

In PostgreSQL, CHECK does not reject merely because the expression evaluates to UNKNOWN due to NULL. Hence, `amount_minor = NULL` can be accepted on this table.

Tests should prove the difference between "positive amount if present" and "required, always-positive amount". The second case needs NOT NULL alongside CHECK or an equivalent semantically accurate model.

### 6.2. UNIQUE does not treat all NULLs as duplicates by default

If NOT NULL is omitted from a business key component, multiple records with NULL can slip past UNIQUE under PostgreSQL's default semantics.

Test cases should replace each component with NULL one by one rather than only testing two identical reference strings. If a field is truly optional, expectations must reflect that policy; do not treat every NULL as a bug when the business allows it.

### 6.3. Composite foreign keys with NULL components

Under default `MATCH SIMPLE` checking, a composite foreign key with a NULL component may not require finding a parent row for that reference tuple.

If the relationship is mandatory, verify NOT NULL on the required components. If the relationship is optional, design completely missing versus partially missing states explicitly; `MATCH FULL` is appropriate only in models with matching semantics, not a universal substitute for NOT NULL.

In particular, when tenant is always mandatory while parent ID may be absent, do not mechanically require the entire foreign key tuple to be NULL together without considering the model.

### 6.4. Divergent canonicalization across write paths

The API might normalize ` ref-1 ` to `REF-1`, whereas an import writes the raw string or truncates differently. "One reference" in the application can then become multiple distinct values in the database.

Test letter case, whitespace, length, Unicode, and numeric representations per the field's contract. The fixture uses uppercase ASCII references for clear expectations; do not apply that rule arbitrarily to every identifier type.

If storing both original and canonical values, test that callers cannot directly supply a different canonical column value to evade uniqueness.

### 6.5. Right constraint name with wrong columns or predicate

`UNIQUE (tenant_id, account_id, client_reference, id)` usually fails to protect the goal because each request gets a new ID. A partial index checking only `ACTIVE` also fails to protect `PENDING` records already claiming a slot.

Tests must verify against actual definitions and final persisted states, not rely on names like `uq_request_once` to conclude the constraint is right.

## 7. Testing authorization and state machines alongside constraints

### 7.1. Valid data can still be created by unauthorized users

Create another valid customer or actor in the same tenant, then call the API using their account ID. Foreign keys may be completely satisfied. Tests must verify the application rejects the unauthorized operation and creates no records, misleading audits, or downstream commands.

Test both an actor in the same tenant targeting the wrong object and an actor from a different tenant. Those two cases test different boundaries.

Do not treat direct SQL under the application's database account as a full simulation of an API user. That is a separate test layer for verifying data barriers and technical privileges.

### 7.2. Mass assignment of internal fields

Send a request-creation payload containing extra fields such as:

```json
{
  "accountId": "<authorized-account>",
  "amountMinor": 100000,
  "currency": "VND",
  "clientReference": "REQ-17",
  "state": "APPROVED",
  "requestedBy": "<another-actor>",
  "approvedBy": "<privileged-actor>",
  "version": 99
}
```

The goal is not to make the database understand the actor. Tests must verify the API rejects or ignores fields outside the permitted command and populates data from server context per contract.

If the entire payload maps directly onto an entity, an attacker could create a row passing CHECK yet violating permissions or skipping approval steps. Constraints add defense in depth; they do not replace field-level write restrictions.

### 7.3. Valid state does not mean valid state transition

With the fixture, updating from `APPROVED` back to `PENDING` while clearing approval fields can satisfy every CHECK on the new row. However, if policy forbids reopening finalized decisions, the state machine must block that operation.

Tests must call the actual write path and verify prior-state or version conditions are enforced:

```sql
UPDATE payment_request
SET state = 'APPROVED',
    approved_by = :authenticatedActorId,
    approved_at = :serverTime,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :requestId
  AND state = 'PENDING'
  AND version = :expectedVersion
RETURNING id, version;
```

Authorization and business conditions must still be verified at the appropriate boundary. If UPDATE returns zero rows, never drop the condition and retry just to force success.

Regular CHECKs do not automatically compare OLD and NEW across every update. If choosing to enforce state transitions in the database via triggers or procedures, test that mechanism directly alongside transactions and execution privileges—not only the valid state list.

## 8. Test every write path that can touch the data

A write-path matrix uncovers protections placed only on the main endpoint:

| Write path | What to check |
|---|---|
| Main REST or RPC | Validation, authorization, field allowlist, and transaction |
| Batch API | How one bad item affects others; whether partial success is defined |
| File import | Normalization, tenant, business key, and batch commit behavior |
| Event consumer | Duplicate events, out-of-order events, missing payload fields, and retries |
| Direct SQL via repository | Constraints still block when ORM validators are bypassed |
| ORM bulk updates | Does not depend on callbacks or validation that run only on per-entity saves |
| Admin or reconciliation jobs | Does not shortcut states, alter scope, or delete anti-duplication barriers |
| Migration/backfill | Does not reintroduce invalid legacy data after the API was fixed |

Native SQL or bulk APIs can bypass application validators and callbacks without bypassing database constraints. Test the actual path rather than assuming every bulk load disables constraints.

For batches, distinguish all-or-nothing contracts from partial success. If the whole batch must be atomic, one bad row must never let other rows commit. If partial success is allowed, responses and retry states must clarify what was written to avoid duplicate effects on retry.

Never test only the creation API and skip UPDATE paths. A validly created record can be mutated into having the wrong account, wrong business key, or a disallowed state.

## 9. Concurrency testing instead of sequential repetition

### 9.1. Same business key, two independent transactions

Design tests using two genuinely independent connections:

```text
Setup:
    valid business account
    no existing request for reference R

Workers A and B:
    begin separate transactions
    prepare INSERT with same tenant, account, reference R
    use different request IDs
    wait at barrier before INSERT
    execute INSERT and attempt commit

Verify on a fresh connection:
    exactly one request committed for the business key
    the other side receives conflict or duplicate result per contract
    only one corresponding business side effect occurred
```

Do not set a barrier requiring both INSERTs to return before either side commits. One INSERT may be waiting on the other transaction to finish; that faulty synchronization deadlocks the test instead of testing database behavior.

### 9.2. Variations to include

- First key-claiming transaction rolls back at a later step; remaining transaction proceeds cleanly.
- Same key, same command: replay or duplicate per contract, no extra side effects.
- Same key, different command: never overwrites original record and never returns fake success for new content.
- Different keys sharing a capped resource: aggregate invariant still holds via dedicated mechanism.
- Two transactions concurrently updating version or state: only valid transitions succeed.
- Creating records in states inside versus outside a partial unique index predicate.
- Two different write paths, such as API and consumer, targeting the same business identity.

If the chosen isolation level allows retryable serialization failures or deadlocks, tests must distinguish valid aborts from business errors. An aborted transaction can be valid defensive behavior; an invalid final state is not.

In PostgreSQL, `40001` is serialization failure and `40P01` is deadlock detected. Retries must re-run the entire transaction as designed, never continue from a statement using a stale snapshot.

## 10. Testing failure timing: flush, statement, and commit

### 10.1. ORM not sending SQL yet is not database acceptance

Saving an entity may only stage data in ORM memory or queues. Constraint errors can surface at flush or commit.

A test calling a save method and exiting without flushing inside an auto-rolled-back transaction may not actually test what it claims. Reach the appropriate execution boundary and verify on a fresh connection after the transaction closes.

Flushing sends changes to the database but does not equal successful commit. If constraints are deferred, commit can still fail.

### 10.2. Deferred constraints can intentionally permit transient states

In a separate fixture with a foreign key configured `DEFERRABLE INITIALLY DEFERRED`, the application can insert a child row before its parent row in the same transaction and commit validly.

Two distinct cases:

```text
Insert child, then insert matching parent, COMMIT -> may be valid.
Insert child, do not create parent, COMMIT -> must be rejected.
```

A transient pre-commit state is not a bypass if the contract permits it and no external side effect depends on that unvalidated state.

Never assume every constraint type supports deferral. Nor use a conflict-handling clause with deferred constraints if the database does not support that combination.

### 10.3. Failed transactions must be handled properly

When a standard INSERT violates a constraint in PostgreSQL, the transaction typically must roll back or roll back to a valid savepoint before further use.

Tests should cover the exception-handling path too: does the application roll back cleanly, avoid returning success after failure, and properly manage connections returned to the pool?

A rollback failure or timeout must never mask the primary failure in test reports. On connection loss at commit, distinguish indeterminate outcomes from known rollbacks; look up by stable intent instead of assuming the command never ran.

## 11. Verifying external side effects and full rollback

An important test intentionally triggers a constraint conflict after a step where the application might already have produced a side effect:

```mermaid
sequenceDiagram
    participant T as Test client
    participant A as Application
    participant E as Mock external service
    participant D as Database
    T->>A: Request with duplicate business key
    A->>E: Calls grant or charge too early
    E-->>A: Side effect recorded
    A->>D: INSERT record
    D-->>A: Unique violation
    A-->>T: Returns error
    Note over T,E: HTTP fails yet side effect happened: test must fail
```

The oracle must verify:

- Call count to the mock service and intent identifiers sent.
- Committed business record count and current state.
- Corresponding outbox record count, not just messages observed by consumers.
- Effects across emails, entitlements, inventory holds, or payments within test scope.
- Recovery behavior if the process crashes between steps.

With an outbox design, verify that claiming business identity, writing internal changes, and writing the outbox share one transaction. If the transaction is blocked by a constraint, no outbox record may commit for the rejected effect.

Workers can redeliver messages. Tests must confirm downstream or consumers deduplicate properly; uniqueness on the source table does not guarantee an external effect runs only once.

Use only authorized mocks or sandboxes for these cases. There is no need to generate real transactions to prove the application called at the wrong time.

## 12. Testing lifecycles, deletions, and indeterminate states

A constraint may be right at creation yet lose business effectiveness after lifecycle operations:

| Scenario | What to verify |
|---|---|
| Soft-delete a benefit-used record | Whether re-granting follows policy, not predicate convenience |
| Transition ACTIVE to CANCEL_PENDING | Is the slot held until cancellation is certain? |
| External effect times out and record turns UNKNOWN | No new turn opened while old effect might have happened |
| Archive or delete anti-duplication record | Do enough traces remain to preserve the long-term invariant? |
| Delete parent row | Foreign key blocks or cascades per policy without unintended history loss |
| Change tenant, account, or business key via UPDATE | Does not transfer or release rights unauthorizedly |
| Recreate resource after deletion | Does not reuse identifiers to inherit or evade disallowed history |

With partial unique indexes, test every allowed state, including NULL if a weak schema accepts NULL. A state not matched by the predicate can place that record outside the uniqueness barrier.

Do not use time predicates as if the index adjusts scope with the clock without supporting design. Test actual state transitions, expiration timestamps, and slot releases.

When deleting data in tests, operate only on test-owned fixture data in an isolated environment. The goal is verifying lifecycle behavior, not using admin privileges to disable barriers on real data.

## 13. Inspecting live schema, technical privileges, and negative controls

### 13.1. Verify the running schema against expectations

Correct migration files do not prove the database under test was migrated properly. Tests might point to the wrong schema, use an older version, or only have an index sharing the same name with a different definition.

Example PostgreSQL query to inspect constraints on the exact table and schema:

```sql
SELECT c.conname,
       c.contype,
       c.convalidated,
       c.condeferrable,
       c.condeferred,
       pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = :schemaName
  AND t.relname = 'payment_request';
```

Verify nullability separately in the appropriate catalog or `information_schema.columns`. Partial unique indexes must also be inspected in the index catalog, not only in the constraint list:

```sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = :schemaName
  AND tablename = :tableName;
```

For in-progress index builds or failed migrations, check actual state per database and migration tool. Merely having an index name does not prove the barrier is ready per design.

Constraints not yet validated against legacy data must be interpreted accurately. For example, a CHECK or foreign key added without validating legacy rows may still enforce on new writes. Tests seeing new writes blocked do not prove all historical data is valid.

### 13.2. Test with the right account type

Application-path tests should run with privileges equivalent to the application account, not default to database owner or superuser.

Verify the application account lacks privileges to alter schema, drop constraints, or modify control settings outside its duties. If admin tools hold different privileges, assess them separately alongside audits and permitted scope.

Do not treat "a superuser can alter schema" as a novel finding for how regular users bypass constraints. Distinguish known privileged capabilities from an exploitable privilege escalation or excessive-privilege configuration.

### 13.3. Negative controls to know tests catch real bugs

In an isolated fixture, build intentionally broken variants: drop NOT NULL, omit tenant in relationships, or append a random ID to unique. The corresponding test suite must detect that the invariant is no longer protected.

This checks test sensitivity, not disabling constraints on a running system. Building separate variant schemas is usually cleaner than mutating a shared schema while parallel tests run.

If removing the target barrier leaves tests passing, the tests might not actually send SQL, might not commit, might only check validator errors, or might not measure final persisted state.

## 14. Comprehensive test matrix and reporting

| Group | Representative case | Primary oracle |
|---|---|---|
| NOT NULL and CHECK | Amount NULL, 0, negative; state missing or invalid | Error at right layer; no data or effects committed |
| UNIQUE | Same business key, different UUID and request key | At most one business outcome |
| Tenant scope | ID exists in another tenant | No cross-tenant linkage and no data disclosure |
| Object relationship | Valid account but caller lacks permission | Authorization blocks before side effect |
| Canonicalization | Case, whitespace, length, canonical form | One business identity does not split into multiple unintended identities |
| State machine | Reopening finalized decision, skipping approval | Write path blocks invalid transition even if new row satisfies CHECK |
| Mass assignment | Client sets actor, state, or version | Internal fields are not controlled by caller |
| Concurrency | Two transactions with same business key | One claims slot; final state is valid |
| Multi-row invariants | Two different keys consuming the same quota | Aggregate barrier protects; do not mis-rely on UNIQUE |
| Commit and deferral | Failure occurs at flush or commit | Tests cross boundary and verify post-transaction |
| Batch and import | One bad row in a batch | Atomicity or partial success matches contract |
| External side effects | External service called before constraint failure | Zero side effects for rejected command |
| Lifecycle | Soft delete, archive, UNKNOWN, cancel pending | Does not release rights outside policy |
| Distributed | Same identity sent to multiple shards or regions | System-wide uniqueness scope upheld if promised |
| Schema and privileges | Wrong schema, missing migration, excessive privileges | Tests detect configuration differing from expectation |

A finding report should include:

1. Violated invariant and affected tenant/resource scope.
2. Preconditions and the write path used to reproduce.
3. Minimal sanitized payload or concurrency schedule with sensitive data removed.
4. Expected outcome versus actual post-commit data/side effects.
5. Actual live constraint and its limits, not just the name declared in source code.
6. Layer requiring remediation: schema, authorization, transaction, state machine, routing, or effect coordination.
7. Regression test proving the invariant holds after the fix.

Avoid reports stating merely "API returned 500 on bad input". Distinguish response-handling bugs from invalid state actually committing or external side effects occurring.

## 15. Practice workflow and key takeaways

A testing cycle can follow this order:

```text
1. Write invariants and responsibility boundaries for each layer.
2. Build a fixture close to the target database with a valid baseline.
3. Verify live schema, nullability, predicates, and real privileges.
4. Test boundary values, NULLs, and bad relationships one mutation per case.
5. Test INSERT, UPDATE, and all permitted write paths.
6. Construct concurrency schedules with independent connections and proper barriers.
7. Proceed through flush/commit and verify on a fresh connection.
8. Measure internal data, outbox, and mock external services.
9. Test lifecycles, retries, connection drops, and indeterminate states.
10. Use dedicated negative controls to verify tests detect missing barriers.
```

You do not need to prove the database "ignored" a constraint to uncover a severe flaw. A valid constraint missing tenant scope, allowing unintended NULLs, missing UPDATE paths, or sitting after external side effects can still let invariants break.

Core principle: **test business outcomes at the committed boundary and actual side effects, not just exceptions**. Constraints, authorization, state machines, transactions, and idempotency must work together so a rejected request leaves no invalid side effects behind—even if callers switch write paths, alter payloads, or intentionally induce contention.
