# Conditional uniqueness: uniqueness under business conditions

## 1. The problem is not always "never duplicate"

In the **Database Constraints** chapter, conditional uniqueness is the rule that a business key may appear at most once among the subset of records satisfying a condition. Records outside that subset can still share the key to preserve history.

For example, for each tenant, resource, and action type, there may be at most one active approval request. Once a request is rejected or completed, the system retains the historical record and allows a new request to be created.

Within module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, this rule prevents multiple concurrent requests from claiming the same business right—such as two price-change flows awaiting approval for the same product. It complements object-level authorization, state machines, transactions, and idempotency; each mechanism protects a different condition.

The partial unique index examples in this article use PostgreSQL 18 syntax. SQL statements with `:name` parameters illustrate bind values for the data-access layer, not string interpolation. The reservation-table section presents an alternative pattern when avoiding dependence on a specific engine's partial indexes.

## 2. Abuse scenario: two active requests for the same object

Suppose a user submits two price-change requests for product `PRODUCT-42`. The service only checks before inserting:

```text
if not exists_live_request(tenant, product, CHANGE_PRICE):
    insert_request(status = PENDING)
```

Two instances can both observe none exists and both insert:

| Order | Request A | Request B |
| --- | --- | --- |
| 1 | Check: no active request exists | |
| 2 | | Check: no active request exists |
| 3 | Insert request A | |
| 4 | | Insert request B |

Later one person approves A, another approves B; workers may apply prices in an unexpected order or act on an approval decision that no longer matches current data. Concurrent requests turn an integrity gap into a logic-abuse vector.

Wrapping a plain read and insert in a transaction does not by itself create uniqueness across transactions. Pre-checks help with early feedback, but the final gate must be a contention-safe claim mechanism.

## 3. Explicitly state the key and protected state set

The example's rule:

```text
key = (tenant_id, resource_id, action_code)
live = status in {PENDING, APPROVED, EXECUTING}

For every key:
  count of records with the same key and live = true does not exceed 1
```

This is an **at-most-one** requirement, not **always-exactly-one**. It neither guarantees the system created a request when needed nor guarantees a request will run to completion.

| Status | In the live set? | Reason |
| --- | --- | --- |
| `DRAFT` | No | Has not claimed processing rights; example allows multiple drafts |
| `PENDING` | Yes | Awaiting approval for this operation |
| `APPROVED` | Yes | Approved, and execution rights are still held |
| `EXECUTING` | Yes | Side effect is running or its outcome needs resolution |
| `EXECUTED` | No | Side effect completed per contract |
| `REJECTED` | No | Terminated by rejection |
| `CANCELLED` | No | Validly cancelled and no longer holds execution rights |
| `EXPIRED` | No | Rights terminated under expiration flow |

If only `PENDING` were included in the condition, a request transitioning to `APPROVED` would release the slot too early. A second request could be created while the first still holds execution rights.

Do not add `requested_by` to the key if the rule applies to the whole object: two different users still contend for the same price-edit right. Do not add `target_version` just to avoid conflicts if requests on two versions still must not run concurrently.

`action_code` should split the key only when distinct action types are genuinely allowed to coexist. If all actions on an object must be mutually exclusive, omit that column from the unique key. Action values must be determined by authoritative business routes, not let clients supply arbitrary new codes to evade the key.

## 4. PostgreSQL model with partial unique index

### 4.1. Illustrative schema

```sql
CREATE TABLE business_resource (
    tenant_id VARCHAR(64) NOT NULL,
    resource_id VARCHAR(64) NOT NULL,
    owner_id VARCHAR(64) NOT NULL,
    current_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, resource_id),
    CHECK (current_version >= 0)
);

CREATE TABLE approval_request (
    request_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    resource_id VARCHAR(64) NOT NULL,
    action_code VARCHAR(32) NOT NULL,
    requested_by VARCHAR(64) NOT NULL,
    approved_by VARCHAR(64),
    target_version BIGINT NOT NULL,
    proposed_payload TEXT NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (tenant_id, resource_id)
        REFERENCES business_resource (tenant_id, resource_id),
    CONSTRAINT uq_approval_idempotency
        UNIQUE (tenant_id, requested_by, idempotency_key),
    CHECK (target_version >= 0),
    CHECK (expires_at > created_at),
    CHECK (action_code IN ('CHANGE_PRICE', 'PUBLISH_CONTENT')),
    CHECK (status IN (
        'DRAFT', 'PENDING', 'APPROVED', 'EXECUTING',
        'EXECUTED', 'REJECTED', 'CANCELLED', 'EXPIRED'
    )),
    CHECK (
        status NOT IN ('APPROVED', 'EXECUTING', 'EXECUTED')
        OR (
            approved_by IS NOT NULL
            AND approved_by <> requested_by
        )
    )
);

CREATE UNIQUE INDEX uq_approval_request_live
ON approval_request (tenant_id, resource_id, action_code)
WHERE status IN ('PENDING', 'APPROVED', 'EXECUTING');
```

The index restricts only rows matching the predicate, so multiple `REJECTED` or `EXECUTED` historical rows remain permitted. This is how PostgreSQL expresses uniqueness over a subset. [PostgreSQL 18: Partial Indexes](https://www.postgresql.org/docs/18/indexes-partial.html).

`proposed_payload` is the proposed content already validated and normalized by the server; `payload_hash` is computed under application rules. This article does not treat a hash string as proof of safe content. Before execution, the worker must use the exact approved payload and verify the object's version.

The `approved_by` condition illustrates requiring an approver distinct from the requester in approved states. The DB only checks relationships among stored values; the application must still prove the approver's identity and authority. Letting a client send a different `approved_by` does not satisfy approval rules.

### 4.2. Defense layers with distinct roles

| Component | What does it protect? |
| --- | --- |
| `NOT NULL` on key and status | Prevents missing values from altering comparison scope or falling outside the predicate |
| `CHECK` on status/action sets | Rejects codes outside the defined business domain |
| Tenant-scoped foreign key | Prevents linking requests to another tenant's object due to colliding resource IDs |
| `uq_approval_request_live` | At most one request across the entire live state set for the same key |
| `uq_approval_idempotency` | One caller key cannot create multiple requests, even after the old request ends |
| Authorization and state transitions | Only permitted principals can create, approve, or execute valid actions |

Important columns should not rely on `CHECK` alone to reject `NULL`: in PostgreSQL, a check expression evaluating to null is not treated as a violation. Use `NOT NULL` or an explicit check branch as appropriate. [PostgreSQL: Check Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-CHECK-CONSTRAINTS).

## 5. Designs that look equivalent but violate the rule

| Design | Deviation from requirement |
| --- | --- |
| `UNIQUE (tenant_id, resource_id, action_code)` across all rows | Also blocks storing multiple historical runs |
| `UNIQUE (..., status)` | Allows one `PENDING` row and one `APPROVED` row simultaneously |
| Three separate unique indexes for three states | Each state can have a row, totaling three live rows |
| `UNIQUE (..., is_active)` with non-null boolean | Also restricts the `false` group, blocking multiple historical records |
| Predicate containing only `status = 'PENDING'` | Releases the slot upon approval even though the side effect isn't finished |
| Key containing `requested_by` without business justification | Each user can create a live request for the same object |
| Checking `NOT EXISTS` in application only | Two transactions can pass the check concurrently |

Another technique uses a marker that is non-null on live rows and `NULL` on historical rows. That approach depends on `NULL` semantics, index type, and engine settings; it is not a portable default recipe. The example here uses non-null key columns and an explicit predicate to avoid relying on that trick.

Conditional uniqueness also cannot express limits such as "at most two holders" or "total quantity not exceeding 100". Those rules require counters, quota allocations, slot models, or other suitable protocols; a unique index cannot be renamed into an arbitrary quota.

## 6. Constraints protect both inserts and state transitions

### 6.1. Creating an active request

A flow to create `PENDING` can be structured as:

```text
authenticate caller, determine tenant and action from business route
validate request shape, normalize payload, and compute fingerprint

BEGIN TRANSACTION
  lock/read business_resource by tenant and resource
  check permission to create request on the object

  look up existing request by caller's idempotency key
  if found:
      verify same fingerprint and permission to read result
      end on read path, return stored request

  check target_version matches current_version
  validate conditions on proposed payload
  INSERT approval_request with status = PENDING
  write audit/outbox if needed
COMMIT

return committed request
```

Locking the parent object is one way to keep the version and part of the validation data stable during the transaction. Any flow editing related content must coordinate under the same mechanism or use equivalent versioned updates. The unique index remains necessary to protect the request set against races and other write paths.

If the insert violates `uq_approval_request_live`, roll back the transaction and return a business conflict or read back a valid result per permissions. Never commit audit/outbox records describing a new request as successful when that request was not created.

### 6.2. Moving a draft into the live set

Multiple drafts may coexist, but only one may enter the live set:

```sql
UPDATE approval_request
SET status = 'PENDING'
WHERE tenant_id = :tenant_id
  AND request_id = :request_id
  AND requested_by = :actor_id
  AND status = 'DRAFT';
```

This example is an update step within a transaction that has already checked authorization, version, and payload. If another live request shares the same key, the unique index blocks the update itself. Do not test only the insert path and assume every update path is safe.

Changes to `resource_id`, `action_code`, or tenant on a live row can also create conflicts. In this model, object identity and action should remain immutable after submission rather than offering an API to mutate the key and bypass the rule.

### 6.3. Hold the right until the true terminal point

```mermaid
stateDiagram-v2
    DRAFT --> PENDING: Valid submit and slot claimed
    PENDING --> APPROVED: Valid approval
    PENDING --> REJECTED: Rejected
    PENDING --> CANCELLED: Valid cancellation
    PENDING --> EXPIRED: Expiration processed
    APPROVED --> EXECUTING: Execution claimed
    APPROVED --> CANCELLED: Cancelled before execution
    APPROVED --> EXPIRED: Expired before execution
    EXECUTING --> EXECUTED: Confirmed completed
```

`PENDING -> APPROVED -> EXECUTING` remains inside the same uniqueness set. Only a valid terminal transition releases the slot for another request. Never temporarily revert to `DRAFT`, delete the row, or change the action to make room while the old side effect is still running.

Releasing the slot and creating a replacement request, if permitted, should occur in the same transaction with required checks. Other transactions must not rely on uncommitted changes; if the replacement transaction rolls back, the old request retains its previously committed state.

## 7. Handle conflicts intentionally

### 7.1. Do not treat every DB error as "request already exists"

The data-access layer must distinguish:

| Outcome | Handling |
| --- | --- |
| Conflict on exact `uq_approval_request_live` | Do not grant a second slot; return or resolve the in-progress conflict |
| Conflict on `uq_approval_idempotency` | Read back in a new transaction; verify fingerprint and authorization |
| Check or foreign key violation | Invalid data/domain/relationship error; never return fake success |
| Deadlock or serialization failure | Roll back and retry entire transaction if policy permits |
| Connection error or uncertain commit | Look up by operation identity; never assume nothing was written |

In PostgreSQL, after an error puts the transaction into an aborted state, do not continue as if insert simply returned `false`. The illustrative flow rolls back the entire transaction and reads back in a new transaction. Identify errors strictly by type and expected constraint/index name; never catch every `SQLException` and return "duplicate".

Do not expose the request ID, proposed payload, or approver of another request if the caller lacks read permission. A response indicating "an active request already exists" does not need to include the full conflicting record.

### 7.2. `ON CONFLICT` with matching predicate

PostgreSQL `ON CONFLICT` can skip inserting when hitting the live key:

```sql
INSERT INTO approval_request (
    request_id, tenant_id, resource_id, action_code,
    requested_by, target_version, proposed_payload,
    payload_hash, idempotency_key, status,
    created_at, expires_at
)
VALUES (
    :request_id, :tenant_id, :resource_id, :action_code,
    :actor_id, :target_version, :proposed_payload,
    :payload_hash, :idempotency_key, 'PENDING',
    :db_now, :expires_at
)
ON CONFLICT (tenant_id, resource_id, action_code)
WHERE status IN ('PENDING', 'APPROVED', 'EXECUTING')
DO NOTHING
RETURNING request_id;
```

The predicate in the conflict target serves index inference, not approval or authorization checks. A row from `RETURNING` proves this statement performed the insert. No row means no new record was created by this branch; it cannot yet be concluded to be a replay with identical content. [PostgreSQL 18: INSERT and ON CONFLICT](https://www.postgresql.org/docs/18/sql-insert.html#SQL-ON-CONFLICT).

`uq_approval_request_live` is an index name created with `CREATE UNIQUE INDEX`; do not default to using that name in `ON CONFLICT ON CONSTRAINT`. The example specifies columns and predicate explicitly to infer the partial index. Other conflicts, including idempotency key or request ID, still require proper handling.

After `DO NOTHING`, looking up the live record is a separate read step and can still face races: the winning record might just have finished or the read snapshot might not see it cleanly. If not found, never return a request ID this branch did not insert. Re-read or perform bounded retries in an appropriate transaction and re-verify conditions.

Avoid `DO UPDATE` to mutate the payload, requester, or approver of the currently occupying row. Doing so can turn a conflicting request into an unauthorized modification of already-approved content. A unique conflict does not grant permission to overwrite the winning record.

## 8. Conditional uniqueness and idempotency are distinct

The partial index answers: "Is there currently a request holding rights for this object and action?" The idempotency key answers: "Has the caller already created a request for this logical submission?"

| Scenario | Expected behavior |
| --- | --- |
| Same key, same content, request still live | Return existing request, do not create a new one |
| Same key, same content, request already `EXECUTED` | Still recognize old request; do not create a new one just because the live index released |
| Same key, different content | Reject request identity conflict |
| New key, same object/action currently live | Blocked by conditional uniqueness |
| New key after old request validly terminated | May start a new lifecycle if authorization, version, and policy allow |

The key in the schema belongs to creating the request. Approval or execution operations have their own state machine and operation identities when needed; do not assume one creation key governs every state transition.

Live uniqueness also does not guarantee "each request applies its side effect only once". Once `EXECUTED`, the row leaves the live index; a stale callback must still be blocked by state conditions and an execution receipt keyed uniquely by request if the business requires it.

For local effects, updating the resource at `target_version`, the execution receipt, the terminal state, and the outbox must share the same transaction. For external services, do not mark `EXECUTED` merely for sending a network request; handle unknown outcomes and retry using the same operation code. Releasing the slot too early can let a new effect race with an old one whose outcome is still unknown.

## 9. Expiration, soft delete, and time-varying predicates

### 9.1. Do not use a moving clock inside the predicate

The following design is invalid and will not be accepted by PostgreSQL as a valid index predicate:

```sql
-- Wrong example: do not use in this design.
CREATE UNIQUE INDEX uq_request_not_expired
ON approval_request (tenant_id, resource_id, action_code)
WHERE expires_at > now();
```

PostgreSQL requires functions in index definitions to be immutable; current time does not satisfy that requirement. Predicates also cannot arbitrarily read other tables or use subqueries. [PostgreSQL 18: CREATE INDEX](https://www.postgresql.org/docs/18/sql-createindex.html).

Crucially for the model: the passage of time is not a business state-transition transaction. State transitions must happen through a controlled step rather than expecting an index to release rights by the clock.

### 9.2. Transition to `EXPIRED` explicitly

Example for requests that have not started executing:

```sql
UPDATE approval_request
SET status = 'EXPIRED'
WHERE tenant_id = :tenant_id
  AND request_id = :request_id
  AND status IN ('PENDING', 'APPROVED')
  AND expires_at <= :db_now;
```

`:db_now` is the authoritative timestamp under policy and DB time semantics. An execution worker must compete via an `APPROVED -> EXECUTING` transition conditioned on status and expiration. Only the party winning that transition may proceed with the corresponding side effect.

An expired request that still carries a live status continues holding the slot until the expiration transaction commits. If expiration workers lag, accepting new requests may be delayed; do not solve this by dropping the index or ignoring conflicts.

Never automatically terminate `EXECUTING` merely because a timer elapsed if an external side effect remains uncertain. Resolve, coordinate cancellation, or compensate via the state machine before permitting a new lifecycle.

### 9.3. Soft delete does not replace business termination

If a `deleted_at IS NULL` predicate is added, marking a record deleted could release the slot while a side effect is still running. Use that rule only if "deletion" truly terminates rights and all stale workers are blocked by contract.

Similarly, never flip status from `EXECUTING` back to `DRAFT` to hide a failed request. The UI might hide it, but business rights and pending side effects must continue to be managed explicitly.

## 10. Alternative approach: reservation table with primary key

When not using a partial unique index, an occupied right can be represented as a separate row. This is an alternative to `uq_approval_request_live`, not a requirement to implement both models simultaneously.

Keep the history table `approval_request`, adding a reference key and a slot table:

```sql
ALTER TABLE approval_request
ADD CONSTRAINT uq_approval_slot_target
UNIQUE (tenant_id, resource_id, action_code, request_id);

CREATE TABLE live_approval_slot (
    tenant_id VARCHAR(64) NOT NULL,
    resource_id VARCHAR(64) NOT NULL,
    action_code VARCHAR(32) NOT NULL,
    request_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (tenant_id, resource_id, action_code),
    UNIQUE (request_id),
    FOREIGN KEY (tenant_id, resource_id, action_code, request_id)
        REFERENCES approval_request (
            tenant_id, resource_id, action_code, request_id
        )
);
```

The slot table's primary key enforces at most one holder per business key. The composite foreign key ensures the slot references an exact request belonging to the same tenant, object, and action—not merely any existing request ID.

Slot acquisition flow:

```text
BEGIN TRANSACTION
  verify authorization, object, and version
  create request or transition draft to PENDING
  INSERT live_approval_slot for that request
  if slot conflicts: roll back entire transaction
COMMIT
```

Termination flow:

```text
BEGIN TRANSACTION
  verify and transition request to a valid terminal status
  DELETE slot WHERE tenant/resource/action match
                    AND request_id = terminating request
  verify result per protocol
COMMIT
```

The `request_id` condition during deletion is critical. A stale callback must never delete a slot solely by object/action, because that slot may already belong to a new request. Deleting zero rows does not grant authority to delete another holder's slot.

A slot table does not automatically guarantee the equivalence "every live request has exactly one corresponding slot". All write paths must obey transactions, direct updates must be restricted, and slots must be verified when claiming execution. The foreign key also does not prove the request is in a live status. Hence this is an ownership model requiring a full protocol, not a way to offload all logic onto a primary key.

If using generated columns, expression indexes, or filtered indexes on another engine, verify predicate capabilities, null semantics, collation, and concurrency behavior for that specific engine. Do not copy `CREATE INDEX ... WHERE` syntax assuming every DB executes it with the same meaning.

## 11. Adding constraints to running data

### 11.1. Inventory violations before creating the index

A query finding keys with multiple live rows:

```sql
SELECT tenant_id, resource_id, action_code, COUNT(*) AS live_count
FROM approval_request
WHERE status IN ('PENDING', 'APPROVED', 'EXECUTING')
GROUP BY tenant_id, resource_id, action_code
HAVING COUNT(*) > 1;
```

Besides duplicate rows, check for nulls in key fields, inconsistent action code spellings, out-of-domain statuses, and `EXECUTING` requests with unknown outcomes. Do not fix conflicts by arbitrarily keeping the newest row and deleting the rest; an older row may already have been approved or produced external side effects.

Each conflict needs its true rightful holder identified and remaining requests handled per state machine, audit, and compensation rules as needed.

### 11.2. Close the window for new violations

An empty inventory scan does not prevent writers from creating duplicates right afterward. The migration plan must control writers and choose an index-building method suitable for the environment. Evaluate write locking, build failures, and index validity verification before treating the invariant as protected.

Do not use an index having the expected name as proof of a correct definition: PostgreSQL notes that `IF NOT EXISTS` does not verify an existing index matches the desired definition. Inspect key columns, predicate, and index validity status. [PostgreSQL 18: CREATE INDEX](https://www.postgresql.org/docs/18/sql-createindex.html).

Simultaneously deploy unique-conflict handling across APIs, workers, imports, data-fix jobs, and admin paths. A write path forgetting error handling can fail operations; a write path privileged to disable or drop constraints can break guarantees.

### 11.3. Changing the live set is a policy change

If adding a state such as `WAITING_EXTERNAL`, decide whether it continues holding rights. If yes, the index and processing flows must be safely extended before any writer uses that state. Do not add a state in code and forget that the DB treats it as outside the protected set.

For schema changes spanning multiple application versions, maintain continuous protection throughout rollout. Do not drop the old index first and leave a window without equivalent protection.

Uniqueness within one DB or partition scope is not automatically uniqueness across all shards and independent regions. If the same business key can be written in multiple places, an authoritative owner or appropriate coordination protocol is required. With partitioned tables, inspect engine-specific limitations when designing keys and index scope.

## 12. Testing by state and concurrency

### 12.1. Scenario matrix

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Two inserts with same key | Two transactions both create `PENDING` | At most one live request commits |
| Different requesters | Two actors for same object/action | Still only one live request |
| Different live statuses | `APPROVED` exists, attempt creating `PENDING` | Blocked even though statuses differ |
| Currently executing | `EXECUTING` exists, attempt new request | Blocked until old side effect terminates validly |
| Multiple historical rows | Create multiple valid `REJECTED` or `EXECUTED` rows | Allowed; not restricted to one historical row |
| Concurrent draft submissions | Two `DRAFT` rows transition to `PENDING` together | Only one row enters the live set |
| Mutating key of live row | Attempt changing to an occupied key | Constraint blocks; API must also enforce identity immutability |
| Missing tenant/action/status | Send null or disallowed value | Rejected; cannot bypass predicate |
| Different valid tenants | Same resource ID/action in two separate tenants | No cross-scope conflict; no cross-tenant references allowed |
| Replay same key | Same actor, key, and fingerprint | Return stored request; do not start a new lifecycle |
| Old key after termination | Old request is `EXECUTED`, resend same key | Still recognizes old request |
| New key while live | Change key while keeping object/action | Blocked by live uniqueness |
| Same key, different content | Change payload or target version | Rejected as conflict |
| Expired not yet processed | `expires_at` passed while status stays live | Still holds rights per model |
| Expiration racing execution | Two transactions contend for `APPROVED` | Only one valid transition wins |
| Rollback on slot release | Transition to terminal state then fail before commit | Old slot remains held after rollback |
| Lost response after commit | Commit request creation then drop response | Retry with same key finds existing request |
| Stale callback in slot model | Slot belongs to new request, stale callback releases | Does not delete the new request's slot |

When testing conflicts across states, all other values must be valid, including `approved_by` for approved states. A test failing due to an approver check does not prove live uniqueness works.

### 12.2. Force two transactions to contend for the slot

Use two independent connections and a barrier right before inserting or updating into the live set. Do not let a single-connection pool serialize the test.

```text
prepare a valid resource with no live request
commit setup data

worker A: prepare request A with its own key, wait at barrier
worker B: prepare request B with its own key, wait at barrier
release barrier
wait for both transactions to commit, roll back, or retry per policy

assert COUNT(live requests for the same business key) = 1
assert no success outbox/audit for rolled-back request
assert response to non-inserting caller receives no fake ID
```

Use distinct keys to test business uniqueness, then run a separate test with the same key to test idempotency. Those two tests contend on two different constraints.

Include direct DB insert/update tests across two transactions in addition to tests through the service layer. A parent-object lock in the service could serialize operations and mask a migration that missed the partial unique index.

### 12.3. Verify allowed behaviors too

Do not assert only that bad requests are rejected. Prove that multiple historical rows can be stored, that a new request can be created after valid termination, and that a request transitioning `PENDING -> APPROVED -> EXECUTING` does not lose its own slot.

Specifically, an `EXECUTED` request must not revert to `EXECUTING` merely because no other live row currently exists. The partial index might not trigger a conflict in that case; the state machine must still reject it.

Test against the target engine to cover predicates, nulls, locks, and actual error metadata. A substitute DB or mock proves only part of the application flow, not that production constraints are right.

## 13. Monitoring and operations

Logs should correlate tenant, object, action, request ID, authenticated actor, old/new status, target version, and conflicting constraint name. There is no need to log full sensitive payloads or tokens to explain a unique conflict.

Monitor separately:

- Live conflicts from contending requests, distinct from same-key replays.
- Key conflicts with mismatched fingerprints.
- Overdue live requests not yet processed.
- `EXECUTING` requests without confirmed outcomes within expected time.
- State transition errors, object version errors, and object-level authorization errors.
- With the slot model, live rows missing a slot or slots held by requests no longer valid.

An expected unique conflict is not a reason to disable the constraint. It indicates two flows are contending for the same right or an existing request has not terminated. Return an appropriate result and investigate stuck requests rather than deleting the winning record.

The live-row inventory query can be used in migrations and reconciliations. If multiple violating rows appear in a source presumed to have a valid index, verify the right DB/schema, predicate definition, index status, and shard scope. The invariant must not rely on a reconciliation job deleting extra rows later.

Application accounts and admin tools need privileges aligned with their roles. Constraints cannot protect against an operational path that can arbitrarily drop indexes or mutate control data outside business workflows.

## 14. Adoption checklist

- [ ] Stated the "at most one" rule with a specific business key scope.
- [ ] Tenant, object, and action reflect the true contention domain without fields that unintentionally split the key.
- [ ] Live set includes every state that still holds rights, including approved and executing states.
- [ ] Key and predicate columns have explicit nullability and value domains.
- [ ] Real DB concurrency enforcement exists, not just `NOT EXISTS` in code.
- [ ] Tested inserts, updates into the live set, and key mutations.
- [ ] Unique conflicts are properly classified; SQL errors are never turned into fake replay successes.
- [ ] Request-creation idempotency is independent of how long the request stays in the live set.
- [ ] Object-level authorization, content version, and state machine are still checked at effective points.
- [ ] Expiration and deletion do not release rights while prior side effects remain uncertain.
- [ ] Slot model, if used, has atomic acquire/release protocols and checks the owning request.
- [ ] Migration inspects legacy data, concurrent writers, and actual index definitions.
- [ ] Partition/shard boundaries do not break system-wide uniqueness promises.
- [ ] Monitoring covers conflicts, stuck requests, and operational paths that could alter protections.

Conditional uniqueness turns a conditional business right into a concurrency-safe data boundary. Choosing the right key, the right state set, and the right release point preserves full history while preventing multiple flows from occupying a single active entitlement simultaneously.
