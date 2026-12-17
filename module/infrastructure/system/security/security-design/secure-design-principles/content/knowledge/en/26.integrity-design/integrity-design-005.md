# Optimistic Concurrency and Integrity: Protecting Data Invariants Against Concurrent Updates

## 1. Opening scenario: two valid requests yet an invalid result

A SaaS system tracks warehouse inventory. At 09:00, product `SKU-17` has 10 units. Staff member A opens the screen, sees 10, and prepares to update it to 7. Simultaneously, staff member B opens the screen, sees 10, and updates it to 8. If both applications run `UPDATE inventory SET quantity = :new_quantity WHERE id = :id`, the result becomes 7 or 8 depending on write order, even though the last writer never observed the first writer's change.

~~~text
Time           Staff A                      Staff B                   Database
T0                                                                    quantity=10
T1             GET quantity=10
T2                                          GET quantity=10
T3             Compute new value = 7
T4                                          Compute new value = 8
T5             UPDATE quantity=7                                      quantity=7
T6                                          UPDATE quantity=8         quantity=8
T7             A believes update succeeded; B is unaware of overwriting A
~~~

This is a **lost update**: an accepted modification is silently overwritten without the subsequent writer knowing. The system may still return two `200 OK` responses, write two audit entries, and use HTTPS, yet **business integrity is broken**.

A more severe case: **one last ticket** remains for an event. Two purchase requests both read `available=1` and both confirm the sale, issuing **two ticket entitlements** for a single seat. With proper optimistic concurrency control at the write point, only one request commits the `available=1` condition; the other must handle the conflict or rely on a transaction providing equivalent invariant protection.

**Optimistic concurrency control (OCC)** is a class of concurrency control techniques that **allows work to proceed based on a previously read state, yet commits only if the underlying state still satisfies expected conditions**. If the state changed, the system detects the conflict instead of silently overwriting.

This topic belongs to the **Integrity design** chapter of the **Secure Design Principles** module, service code `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module focuses on applying **least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, and evaluating architectural decisions before deployment**. OCC is an essential tool, yet does not replace authorization, business invariants, transactions, or appropriate isolation.

### Learning objectives

After this lesson, learners can:

1. Distinguish **lost updates, write skew, stale state, TOCTOU, ABA, and duplicate side effects**.
2. Explain the **read–compute–compare–commit** mechanism and why application-level version checks differ from **atomic conditional writes** at storage.
3. Design **version columns, compare-and-swap (CAS), strong ETag/If-Match**, and appropriate conflict responses.
4. Combine OCC with **tenant/resource authorization, domain invariants, SQL constraints, transaction isolation, and idempotency**.
5. Apply OCC to APIs, workers, queues, caches, multi-record operations, and distributed systems.
6. Test contention, retries, failover, stale approvals, and dependency failures to gather evidence of **real-world integrity**, not just happy paths.

## 2. What is integrity and which part does OCC protect?

**Data integrity** encompasses accuracy, completeness, consistency, and ensuring data changes solely through valid actions. For security-focused systems, integrity typically requires that **no one alters data outside permissions**, **invariants are not broken**, and **updates are not lost under contention**.

| Requirement | Question | Typically needed mechanisms |
|---|---|---|
| **Authorization integrity** | Who may edit this object/field? | Authentication, action/resource policies, tenant scope |
| **State integrity** | Is the state transition valid? | Domain state machines, preconditions, constraints |
| **Concurrency integrity** | Did anyone alter state since the read? | Versions, CAS/OCC, transactions/isolation |
| **Referential integrity** | Are references valid and in the right tenant? | Foreign keys, scoped lookups, authorization |
| **Uniqueness integrity** | Could two records be created where one must be unique? | Unique constraints/indexes, atomic inserts |
| **Event integrity** | Could messages duplicate, reorder, or be forged? | Producer identity, idempotency, versions, broker controls |
| **Audit integrity** | Can actor/action/outcome be proven? | Audit, outbox, tamper protection per threat model |
| **Confidentiality** | Could unauthorized readers see data? | Authorization, encryption, data minimization — **not OCC** |

**OCC does not prove a request is authorized.** Two requests with valid versions can still carry `is_admin=true` that the caller is forbidden to modify. Likewise, OCC does not stop SQL injection or duplicate inserts without appropriate constraints.

### 2.1. What does "optimistic" mean?

OCC rests on the practical assumption that **conflicts are relatively infrequent** for the chosen workload, avoiding holding exclusive locks from read time until the user clicks Save.

~~~mermaid
flowchart TD
    R["Read entity + version v"] --> C["Compute change based on v"]
    C --> A["Authenticate + authorize + validate"]
    A --> W["Atomic conditional write WHERE version=v"]
    W --> D{"Committed matching conditions?"}
    D -- "Yes" --> S["Persist version v+1, audit outcome"]
    D -- "No" --> X["Conflict: do not overwrite"]
    X --> F["Refetch/merge/review or notify user"]
~~~

The **mandatory** requirement is checking the version predicate **atomically together with the write at storage**, or via a provably equivalent mechanism. Running a `SELECT` and then `if version == old` in memory **is insufficient**, because state can change before `UPDATE`.

### 2.2. Where OCC applies well

OCC typically fits:

- Editing profiles, documents, settings, drafts, and configurations.
- Updating workflow states under low contention probability.
- Job workers updating records by expected revision.
- API mutations using ETag/If-Match.
- Certain counters/bookings with appropriate conditional updates/transactions.

OCC can be **ineffective** on high-contention hotspots with many writers, long-running operations, frequent conflicts, or invariants spanning multiple resources uncontrolled by storage.

## 3. Threat model: how concurrency bugs become security vulnerabilities

A race condition doesn't always involve a deliberate adversary, yet if an attacker can send concurrent requests or manipulate timing, it becomes an **integrity vulnerability**.

### 3.1. Actors and capabilities

- Two legitimate users editing the same resource simultaneously.
- An attacker sending parallel requests to redeem promotions repeatedly, exceed quotas, or double-spend.
- A worker receiving a replayed queue message after a resource changed owner/tenant.
- A client holding an offline draft and submitting an old revision.
- An internal service making state-transition decisions from stale cache data.
- An operator restoring an old backup that wipes or resurrects revoked state.

### 3.2. Assets and invariants at risk

| Asset / invariant | Concurrency risk |
|---|---|
| Wallet balances and transactions | Two spending commands both read the same initial balance |
| Inventory or ticket counts | Selling beyond available supply |
| Roles/memberships | Revoked privileges re-granted by a stale workflow |
| Approval workflows | Approval applied to content modified after review |
| Tenant ownership | Stale job edits resource after ownership transfer |
| Quotas/rate limits | Requests exceed cap due to non-atomic check-then-increment |
| Coupons/credits | Single-use code redeemed multiple times |
| Config files | Security hardening overwritten by stale config |
| Deletions/restores | Job recreates deleted record or overwrites tombstone |
| Events/outboxes | Emails, webhooks, payments sent twice on retry |

### 3.3. Protection scope must be explicit

Single-row OCC does not automatically protect **cross-table invariants**. A unique index protects uniqueness yet may not enforce total on-call staff counts. Weak transaction isolation can allow **write skew** even when every row carries a version.

Before picking mechanisms, write invariants explicitly:

~~~text
INV-1: stock_available >= 0 for every SKU.
INV-2: each seat_id is successfully sold at most once.
INV-3: tenant admin quorum always >= minimum threshold.
INV-4: invoice is APPROVED only if the reviewed content version
       is the exact version committed.
INV-5: tenant A cannot edit resources belonging to tenant B.
INV-6: each payment intent creates at most one actual charge.
~~~

**Every invariant requires defined scope, enforcement points, and test evidence.** When invariants span multiple records, OCC must either cover that scope or pair with transactions/constraints.

## 4. Anomalies to distinguish

### 4.1. Lost update

Two writers read the same value and both write new values. The later writer erases the earlier writer's effect.

~~~text
version=5, balance=100
A reads balance=100, version=5 and plans to set 90.
B reads balance=100, version=5 and plans to set 80.
A writes 90; B writes 80 without seeing A's update.
~~~

If each writer sends `expected_version=5` and storage accepts only one mutation before bumping version to 6, the other receives a conflict.

### 4.2. Check-then-act / TOCTOU

A condition is checked at T0, yet acted upon at T1 after the condition changed:

~~~python
# CONCURRENCY-UNSAFE:
if inventory.available >= quantity:
    inventory.available -= quantity
    save(inventory)
~~~

If two requests run concurrently, both can see sufficient stock. **Checking and decrementing** must happen atomically or inside an appropriately isolated transaction.

### 4.3. Write skew

Two transactions read a shared global condition yet write **two different rows**, so per-row versions appear valid.

Example: there must be **at least one active administrator**. Admins A and B both read two active admins, then each deactivates **themselves**. Updating distinct rows may not conflict under certain snapshot isolation implementations, leaving zero active admins after commit.

~~~text
Initial: A.active = true, B.active = true
Tx-A reads A and B -> plans to deactivate A
Tx-B reads A and B -> plans to deactivate B
Tx-A updates row A -> succeeds
Tx-B updates row B -> succeeds
Result: zero active admins (invariant broken)
~~~

**Per-row OCC will not necessarily catch write skew** unless the invariant scope is included in the conflict point. Use appropriate constraints, coordination, or transaction isolation—such as an aggregate guard row version, serializable isolation, locking, or designed quorum protection.

### 4.4. Phantoms and predicate anomalies

One transaction checks "no overlapping reservation exists in this time slot," while another inserts a matching reservation. Checking versions only of rows already read misses **newly inserted rows**.

Uniqueness/range invariants may require **unique constraints, exclusion constraints, serializable transactions**, or equivalent synchronization. Running `SELECT COUNT(*)` then `INSERT` does not guarantee uniqueness.

### 4.5. The ABA problem

A value transitions `A → B → A`. Comparing only the **final value** misleads callers into thinking state never changed, ignoring meaningful intermediate transitions.

~~~text
T0  state=ACTIVE, version=10
T1  state=DISABLED, version=11
T2  state=ACTIVE, version=12
T3  Stale worker checks state==ACTIVE -> assumes unchanged
~~~

A **monotonic version** or generation token incremented on every meaningful mutation catches this sequence. Never rely on low-resolution timestamps or plain content hashes alone when intermediate changes matter.

### 4.6. Duplicates, replays, and out-of-order delivery

A message can arrive twice, or `v10` can arrive after `v11`. OCC can block stale writes via `expected_version`, yet **cannot prove side effects like disbursements/emails occurred only once**.

For out-of-transaction side effects, enforce **idempotency, job state, outbox/inbox, or reconciliation** per contract.

### 4.7. Dirty writes, non-repeatable reads, and serialization

Application-level OCC alone cannot address every anomaly. DBs offer varying transaction isolation semantics; some prevent dirty writes, some guarantee snapshots, and **serializable** aims for equivalence to a serial execution order (per engine semantics).

Correctness must be verified against the **actual DB engine, isolation level, query structure, and transactions**, never trusting an isolation-level label as a universal blanket promise.

## 5. Versioning and basic compare-and-swap (CAS)

Suppose a `documents` table stores `id`, `tenant_id`, `content`, `version`. Each mutation creates a new revision.

### 5.1. SQL: atomic conditional write

~~~sql
-- SQL pseudocode for DB engines supporting corresponding syntax.
UPDATE documents
SET content = :new_content,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version
  AND status = 'DRAFT';
~~~

**After UPDATE, inspect affected rows**:

- **1 row:** current conditions matched; DB accepted the change. Do not report final success before transaction commit.
- **0 rows:** could be stale version, changed state, missing resource, or wrong tenant scope. Classify errors **per authorization and contract**, never leaking other tenants' existence.
- **More than 1 row:** if ID should be unique, schema/predicates are flawed; never treat as "success"—handle as an invariant violation.

**OCC works only when version comparison and mutation form one atomic operation in storage.** Never perform a standalone `SELECT` followed by an unguarded `UPDATE`.

### 5.2. Increment version on every meaningful change

If an API updates `owner_id`, `status`, or `role` without incrementing version, stale callers can pass subsequent CAS checks. Define **what state set the version covers** and ensure every mutation path (API, batch, import, worker, admin script) complies.

Fields excluded from versioning (e.g., observation-only timestamps) need clear justification and tests. **Never bump version arbitrarily on reads** without business mutations, or false conflicts arise.

### 5.3. Who supplies expected version?

The client reads version 5 and submits a modification with `expected_version=5`. This is a **client precondition**, not authority. The server verifies:

1. Which resources is the caller permitted to access?
2. Is the modified field/action permitted?
3. Is the current resource still at the version the intent relied on?
4. Do domain invariants and tenant boundaries still hold at write time?

An attacker can easily send the latest version; that **never replaces authorization**. OCC is not a standalone defense against unauthorized reads/writes.

### 5.4. CAS beyond SQL

Some storage systems support compare-and-swap, conditional puts, or preconditions by ETag/generation. Example:

~~~text
Read  object generation = 417
Write object IF generation still equals 417
  -> success: new generation
  -> precondition failed: do not overwrite
~~~

Verify the real backend's contract for **atomicity, consistency, version scope, and error behavior**. Never assume every cache or object store offers CAS identical to a database transaction.

## 6. Designing REST APIs with ETag and If-Match

An **Entity Tag (ETag)** is an HTTP representation validator. A common OCC pattern returns a **strong ETag** on GET and requires `If-Match` on updates.

### 6.1. HTTP flow example

~~~http
GET /api/tenants/A/documents/doc-31 HTTP/1.1
Authorization: Bearer TEST_TOKEN

HTTP/1.1 200 OK
ETag: "doc-31-v7"
Content-Type: application/json

{"id":"doc-31","title":"Draft proposal","status":"DRAFT"}
~~~

Client requests an update:

~~~http
PATCH /api/tenants/A/documents/doc-31 HTTP/1.1
Authorization: Bearer TEST_TOKEN
If-Match: "doc-31-v7"
Content-Type: application/json

{"title":"Revised proposal"}
~~~

If the resource remains at that revision, the server updates it and returns the new ETag. If the revision changed, the server rejects the mutation per precondition:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"https://example.test/problems/stale-version",
 "title":"Resource changed; fetch current representation"}
~~~

### 6.2. Deliberate status code choices

| Scenario | Typical suitable HTTP code | Notes |
|---|---|---|
| Client omits required precondition | `428 Precondition Required` | Server advertises `If-Match`/precondition requirement |
| `If-Match` mismatches current resource | `412 Precondition Failed` | Standard code for HTTP conditional requests |
| Domain state forbids action despite right ETag | `409 Conflict` (or suitable code) | E.g., APPROVED cannot be edited |
| Request unauthenticated | `401 Unauthorized` per authn protocol | Never leak state |
| Principal lacks permission | `403 Forbidden` or `404` per disclosure policy | Never use ETag to infer permissions |
| Update committed | `200`/`204` | Return new ETag where useful |
| Schema-invalid request | `400`/`422` per contract | Separate validation from concurrency |

In HTTP, **If-Match uses strong comparison**; weak ETags (`W/"..."`) are unsuitable for strong `If-Match` conditions. Avoid generating ETags from coarse timestamps or hashes omitting meaningful changes.

### 6.3. ETags and representation scope

ETags validate **representations or selected representations** per HTTP semantics. Applications offering distinct projections (reader/admin/locale/encoding) must design validators accordingly. When basing ETags on a **domain revision**, document which domain changes update the validator and prevent clients from bypassing checks via differently scoped representations.

Never turn `If-Match: *` into "always allow overwrite" when policy requires an **exact prior version**. In HTTP, `*` checks resource existence per method semantics; it does not prove which revision the caller observed. For APIs preventing lost updates, establish a policy on accepting/rejecting wildcards.

### 6.4. Non-HTTP paths must also enforce versions

If REST PATCH requires ETag yet batch imports, gRPC updates, or queue consumers update rows without expected versions, attackers or buggy workers can still lose data. **Enforcement must reside in shared mutation paths or storage**, not just one HTTP controller.

## 7. Optimistic locking in ORMs: convenient, not self-sufficient

Many ORMs support optimistic locking via version fields or annotations like `@Version` in Java persistence frameworks. Crucially, **an ORM session does not guarantee bulk queries and native SQL obey versioning**.

### 7.1. Illustrative ORM model

~~~java
// Pseudocode illustrating JPA-like syntax; not an executable project.
@Entity
class Project {
    @Id
    String id;

    String tenantId;
    String name;

    @Version
    long version;
}
~~~

When the ORM performs an optimistic update, it may generate an equivalent statement:

~~~sql
UPDATE projects
SET name = :name,
    version = :new_version
WHERE id = :id
  AND version = :old_version;
~~~

However:

- If tenant isolation exists only in preceding caller code, queries may still need **tenant/resource-scoped enforcement**.
- **Bulk updates/native SQL** can bypass ORM versioning.
- Callbacks/triggers, migrations, imports, and external jobs can mutate rows outside entity flushing.
- `OptimisticLockException` often surfaces at flush/commit, not immediately on setter calls.
- `@Version` does not verify action/field-level permissions.

### 7.2. Mapping from DTO to domain command

Never bind raw JSON bodies directly onto entities carrying `version` and `role` and call `save`. DTOs must contain only allowed fields; version is a **client-declared precondition**, not an overwritable field.

~~~text
UpdateProjectNameRequest {
  new_name: string
  expected_version: integer
}

Domain command:
  update_project_name(actor, tenant, project, new_name, expected_version)

Protected fields:
  tenant_id, owner_id, status, role, version-managed-by-storage
~~~

### 7.3. External side effects must wait for commit

If code dispatches a "project updated" webhook before transaction flush and an optimistic conflict occurs, subscribers receive an event for an **uncommitted change**. Use an outbox or event synchronization aligned with committed state per contract (see later sections).

## 8. Safe conditional mutations in multi-tenant services

### 8.1. Anti-pattern: check permission then update by ID

~~~python
# UNSAFE: TOCTOU window and missing scope conditions on write.
def update_project_bad(actor, project_id, new_name):
    project = repository.get(project_id)
    if policy.can(actor, "project:update", project):
        project.name = new_name
        repository.save(project)  # May write by id, omitting version/tenant.
~~~

Potential vulnerabilities:

- A job transfers owner/tenant after the policy check but before the write.
- Another user edits the same project and gets overwritten.
- `repository.save` updates unintended fields.
- On storage conflict, code retries with a versionless update.
- Client-supplied or stale cached role/tenant used as authority.

### 8.2. Service pseudocode with conditional write

~~~python
def rename_project(request, project_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    dto = parse_rename_project_dto(request.body)
    if not dto.expected_version_is_present:
        return response(428)

    try:
        with database.transaction() as tx:
            project = tx.get_scoped_project(
                project_id=project_id,
                tenant_id=actor.authorized_tenant,
            )
            if project is None:
                return response(404)

            # Object/action authorization against authoritative state.
            if not policy.can(actor, "project:rename", project):
                return response(403)
            require_valid_name(dto.new_name)
            require_domain_state(project.status, allowed={"DRAFT", "ACTIVE"})

            # Atomic conditional write. Never declare success before COMMIT.
            affected = tx.rename_if_unchanged(
                project_id=project.id,
                tenant_id=project.tenant_id,
                expected_version=dto.expected_version,
                expected_state=project.status,
                new_name=dto.new_name,
            )
            if affected != 1:
                raise StaleOrUnauthorizedState()

            tx.append_outbox_event(
                event_type="project.renamed.v1",
                project_id=project.id,
                tenant_id=project.tenant_id,
            )
        return response(200)
    except StaleOrUnauthorizedState:
        return response(409)  # Map per specific API contract.
    except PolicyUnavailable:
        return response(503)
~~~

**This is educational pseudocode**: database APIs, transaction semantics, error handling, and deriving authorized tenant are assumed properly implemented. When preconditions arrive via HTTP `If-Match`, mismatches should map to `412` semantics. For nonexistent or cross-tenant resources, avoid distinguishing responses if disclosure policy forbids it.

### 8.3. Tenant predicates at the write point

Queries should include both `tenant_id` and `version`, yet:

- Tenant predicates must derive from **verified membership/ownership/grants**, not body inputs.
- If a resource can transfer tenants in another transaction, appropriate isolation/locks or transfer invariants are needed.
- RLS/DB IAM can provide an additional defense layer.
- Where valid cross-tenant grants exist, policy must express scope explicitly rather than blindly banning all cross-tenant queries.

An exact version **is not a free pass**: a caller might know B's version 5 yet still remain forbidden to update B.

## 9. Business invariants: single-row OCC differs from system-wide correctness

### 9.1. Inventory: atomic decrement

When reserving `q` units, a conditional SQL statement can uphold `available >= 0`:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku_id = :sku_id
  AND tenant_id = :authorized_tenant
  AND available >= :quantity
  AND version = :expected_version;
~~~

If row count = 0, never confirm the order. Distinguish out-of-stock, stale version, and unauthorized per contract. **Crucially:** if multiple reservation/fulfillment paths exist, all must uphold the invariant.

Alternatively, use an **atomic conditional decrement** by quantity without requiring clients to read versions upfront; depending on the problem, this reduces false conflicts. OCC is a tool; **business invariants** are the objective.

### 9.2. Uniqueness: use real constraints

To ensure each `seat_id` is sold at most once, schemas can place a **unique constraint** on the business key (e.g., event + seat with required state conditions).

~~~sql
-- Simplified model example: seat sold at most once per event.
CREATE UNIQUE INDEX unique_sold_seat
ON seat_sales (event_id, seat_id);
~~~

Doing `SELECT check seat unsold` then `INSERT` creates a race. Unique constraints block concurrent transactions even when both observed "unsold," yielding explicit duplicate errors. If cancelled/reissued states exist, design keys/indexes and invariants for the real lifecycle; never copy this snippet blindly when rules differ.

### 9.3. Fund transfers: two-account invariant

A transfer requires at minimum:

1. Verifying actor is authorized to transfer from source account.
2. Checking source balance in minor units and limits.
3. Recording debit on source, credit on destination, and ledger **consistently**.
4. Preventing duplicate transfers on retried requests.

OCC on the source row stops two requests from reusing the same old version, yet **does not ensure source and destination commit together**, nor that a payment provider runs only once. Appropriate **database transactions, constraints, idempotency, and external protocols** are needed.

### 9.4. Multi-row invariants

Rules like "always keep at least one active approver," "tenant total quota cannot exceed limit," or "no overlapping room bookings" may not be protected by single-row CAS alone.

Options to consider:

- Maintain an **aggregate row/version** representing the invariant to create a conflict point.
- Enforce **DB constraints/indexes** (unique, check, exclusion, or equivalent).
- Run transactions under **serializable isolation** with retries on serialization failures.
- Use resource locking/serialization if workload and environment permit.
- Design state machines/ledgers so concurrent operations cannot violate invariants.

**Choices must reflect the real data model and DB engine.** Bumping a record's version helps nothing if two transactions alter two distinct records lacking a shared conflict point.

## 10. Transaction isolation: OCC is not "free serializability"

### 10.1. Isolation levels solve different problems

| Mechanism/conceptual level | Typical goal | Caveat |
|---|---|---|
| **Read committed** | Statements see only committed data per DB semantics | Multi-statement reads can shift; requires conditional writes |
| **Repeatable read** | More stable re-reads within a transaction | Phantom/write-skew behavior depends on DB engine |
| **Snapshot isolation** | Transaction reads from a consistent snapshot | Write skew can occur across distinct rows |
| **Serializable** | Results equivalent to some serial transaction order | May require serialization retries; throughput/lock trade-offs |
| **Row-level optimistic CAS** | Writes only if row revision/condition matches | Does not guard predicate/multi-row invariants |
| **Pessimistic locking** | Blocks/serializes conflicting access inside transactions | Deadlocks, lock contention, and timeouts |

Never treat this table as absolute guarantees across every SQL engine. PostgreSQL, MySQL/InnoDB, and distributed databases implement semantics differently. **Verify with concurrency tests against real storage.**

### 10.2. Snapshot isolation and write skew

Two transactions both evaluate `count(active_admins) >= 2` and update different rows. If snapshot isolation checks write conflicts only on the same row, both can commit and break quorum. A **serializable transaction**, **quorum guard row**, or **invariant locking mechanism** can protect depending on engine/design.

### 10.3. Serialization failures are not random errors to ignore

When the DB aborts a transaction due to a serialization conflict, the application may **retry the entire transaction from fresh reads**, bounded and with idempotent side effects.

Never do:

~~~python
# UNSAFE:
try:
    commit_with_serializable()
except SerializationFailure:
    commit_without_checks()  # Opens an invariant-free write path.
~~~

Retrying is valid only if:

- Domain/policy checks re-read and re-evaluate in the new transaction.
- No stale approvals or out-of-scope values are reused.
- No external side effects executed before rollback are repeated.
- Retries, backoff, and persistent-conflict handling are bounded.

### 10.4. Never hold transactions open while users edit

A user may keep an edit screen open for hours; holding DB locks/transactions until they click Save severely degrades availability. Version/ETag OCC fits long user think-times better. Short commit transactions at the end may still use strict locks/isolation.

## 11. Idempotency differs from optimistic concurrency

**OCC** asks: "Is state still at the exact version this action relied on?"

**Idempotency** asks: "Does redelivering the same intent/request create unintended extra effects?"

Two distinct questions:

| Scenario | Handled by OCC? | Handled by idempotency? |
|---|---|---|
| Two users edit document from version 5 | Can stop lost updates | Separate keys per user won't prevent conflict |
| Retrying same payment after timeout | Version may change, insufficient to tell which tx ran | Intent key returns prior outcome and prevents double charge |
| Queue redelivers `order.shipped` | Version may block stale DB state | Consumer still needs dedup for email/webhook side effects |
| Two requests race to deduct stock | Conditional update protects available | Key prevents duplicating one order/intent |
| Actor resends approve from old revision | Revision binding blocks it | Key does not make stale approval valid |

### 11.1. Request keys must bind to exact intent

Example:

~~~http
POST /api/payments HTTP/1.1
Idempotency-Key: intent-047
Content-Type: application/json

{"invoice_id":"inv-17","amount_minor":120000}
~~~

The server must not merely check "key seen?"—it needs an **atomic durable idempotency record** binding key to actor/tenant, action, payload/intent fingerprint, state, and policy lifetime. Reusing a key with different content must return an explicit error, never silently executing as a new request.

### 11.2. Effect execution and outcome recording must stay consistent

If the system charges a provider and crashes before saving the result, retries can trigger a second charge unless provider/idempotency design prevents duplicates. Single-table OCC **does not turn external charges into exactly-once**.

Suitable patterns include:

- Durable intents and idempotency keys.
- Internal transactions producing outbox events.
- Provider idempotency or transaction-reference reconciliation.
- State machines with `PENDING/PROCESSING/CONFIRMED/FAILED`.
- Worker retries/reconciliation instead of guessing on timeouts.

### 11.3. Retrying after conflict depends on semantics

For text editing, blindly retrying over a new version by writing stale text **wipes out another person's edits**—defeating OCC. For associative counter increments, retrying by **re-reading and adding a delta** may fit if business invariants allow.

**There is no universal retry policy for all mutations.** Decide based on business meaning, modified fields, and side effects.

## 12. OCC in queues, workers, and asynchronous processing

Requests do not always update the DB synchronously over HTTP. Many systems enqueue jobs for workers to run seconds, hours, or even after config/ownership changed. If payloads carry only `resource_id` and raw values, workers easily apply **stale intents** to newer state.

### 12.1. Event data does not imply write authority

Example message:

~~~json
{
  "job_id": "job-581",
  "tenant_id": "tenant-A",
  "document_id": "doc-84",
  "new_status": "APPROVED",
  "expected_version": 12
}
~~~

Schema-valid parsing does not prove:

- The producer was authorized to issue approvals.
- `tenant_id` and `document_id` belong to the granted scope.
- Approval remains valid for **version 12**.
- The worker hasn't already processed `job_id` on an earlier delivery.
- The resource hasn't transferred owner, been revoked, or changed state.

Workers may hold privileged DB credentials for technical reasons, yet must never substitute **technical privilege** for **business authority**. That is how consumers become *confused deputies*.

### 12.2. Payloads should reference authoritative jobs

A design can store intent and control state in a job store and put only `job_id` on the queue:

~~~text
ApprovalJob {
  job_id
  tenant_id
  resource_id
  expected_resource_version
  approval_reference
  requested_action
  requested_by
  authorization_scope / policy context reference
  status: PENDING | CLAIMED | SUCCEEDED | FAILED | CANCELLED
  created_at
  expires_at
}

Queue envelope:
  job_id
  message_id
  schema_version
~~~

**The job store is not an absolute source of authority.** Producer rights to create jobs, record integrity, status transitions, expirations, and execution-time reauthorization conditions must be defined. Some workflows freeze authority into **time-bounded capabilities**, whereas others mandate re-checking live permissions when workers execute.

### 12.3. Claiming jobs via conditional updates

~~~sql
-- SQL pseudocode: only one worker claims a PENDING job.
UPDATE jobs
SET status = 'CLAIMED',
    claim_generation = claim_generation + 1,
    claimed_by = :worker_id
WHERE job_id = :job_id
  AND status = 'PENDING'
  AND claim_generation = :expected_generation
  AND expires_at > CURRENT_TIMESTAMP;
~~~

If affected rows = 0, the worker must not process the job as claimed. For **lease**-based systems, account for deadlines and stale workers acting after lease expiration.

### 12.4. Fencing tokens to block stale workers

Suppose worker A receives lease generation 41 and pauses for a long time; the lease expires and worker B receives generation 42. If A wakes up and writes unguarded results, it can overwrite B's work.

~~~text
T0  Worker A claims lease generation=41
T1  A pauses for a long time
T2  A's lease expires, B claims generation=42
T3  B writes result with generation=42
T4  A resumes writing with generation=41  <- must be rejected
~~~

A **fencing token** is a monotonically increasing generation checked by the write destination. To work, **the storage or side-effecting target itself** must reject stale generations; putting a token in a message without enforcing it on write is useless.

A distributed lock or lease does not guarantee **eternal exclusivity** under pauses, partitions, or timeouts. Verify the consistency contracts of both the lock service and target backend.

### 12.5. At-least-once delivery and replay

Brokers can deliver messages multiple times. Designs must specify:

1. How consumers handle duplicate `message_id` deliveries.
2. Whether duplicates can increment counters, send emails, or repeat payments.
3. Whether stale event versions arriving after newer versions get overwritten.
4. Whether producer, tenant, and object permissions remain valid.
5. What retries do if processing succeeded yet queue ACK failed.

An inbox/deduplication record with a unique key paired with conditional domain state updates enables safe handling. **ID deduplication does not replace version checks**: two distinct message IDs can still try to mutate one resource from stale state.

### 12.6. Controlled approval worker example

~~~python
# Educational pseudocode; transaction, policy, and job store are abstractions.
def execute_approval_job(message, worker_identity):
    require_authorized_workload(worker_identity, "approval-worker")
    job = job_store.get_authoritative_job(message["job_id"])
    if job is None or job.is_expired() or job.status != "PENDING":
        raise JobRejected()

    with repository.transaction() as tx:
        # Claim and state/version check must share an appropriate transaction.
        claimed = tx.claim_job_if_pending(
            job_id=job.id,
            expected_generation=job.claim_generation,
        )
        if not claimed:
            raise JobConflict()

        document = tx.get_document_scoped(job.tenant_id, job.resource_id)
        if document is None:
            raise JobRejected()
        require_valid_approval_authority(job, document)
        if document.version != job.expected_resource_version:
            raise StaleApproval()

        updated = tx.approve_document_if_version(
            tenant_id=job.tenant_id,
            document_id=job.resource_id,
            expected_version=job.expected_resource_version,
            approval_reference=job.approval_reference,
        )
        if updated != 1:
            raise StaleApproval()
        tx.mark_job_succeeded(job.id)
        tx.insert_outbox_event_once(job.id, "document.approved.v1")
~~~

Depending on architecture, claiming jobs may require separate leases and transactions, and calling a policy service cannot sit inside a DB transaction. The snippet illustrates **conditions that must link together**, not a promise that all distributed systems share one encompassing transaction. Without atomic cross-service operations, design state machines and compensation/reconciliation accordingly.

## 13. Caches, replicas, and consistency: where is version read?

OCC typically needs an **expected version** from a prior read; yet reads may come from caches, replicas, or CDNs instead of the primary database. This affects UX and can compromise correctness if mutations rely on stale state.

### 13.1. Stale reads don't necessarily break integrity if writes check properly

If a client reads revision 17 from a replica while the primary holds revision 18, an `If-Match: "v17"` update against the primary using atomic CAS is rejected. **Lost updates are still prevented**, though avoidable conflicts arise if reads were fresher.

Conversely, if the server reads cache version 17 and runs `UPDATE ... WHERE id = ?` **without a version predicate**, stale caches cause lost updates.

| Read/write topology | Protection requirement |
|---|---|
| Read primary, write CAS primary | Sound if versions/transactions are right |
| Read stale replica, write CAS primary | Usually safe against lost updates, higher conflict rate |
| Read stale cache, write without CAS | Unsafe |
| Read cache and CAS only in cache, DB write later | No DB integrity without atomic linkage |
| Write primary CAS, invalidate cache | Keeps primary integrity; needs cache coherence design |
| Multi-primary or eventual storage | Understand conditional write/consistency scope per region |

### 13.2. Cache keys and tenant isolation

A cache entry `project:42` can serve multiple tenants if keys omit scope or IDs aren't globally unique. OCC helps nothing if the service already returned **another tenant's data**. Require:

- Tenant/resource-scoped cache keys where appropriate.
- Read permission checks even on cache hits.
- Never trust cached revoked roles as eternal authority.
- Version/TTL/invalidation aligned with the consistency contract.
- Never overwrite primary with stale cached records.

### 13.3. Read-your-writes and UX

After a successful update, a client reading from a replica may observe the old revision and assume Save failed or resend updates. Systems can use post-write primary reads, session consistency, version-aware caches, or return the new representation from the commit.

**Read-your-writes** is a distinct UX/consistency requirement; OCC detects conflicts yet does not ensure replicas caught up.

### 13.4. Revisions vs timestamps

Using `updated_at` as a version risks:

- Insufficient timestamp resolution for rapid updates.
- Clock skew across nodes.
- Mutation paths that leave timestamps unchanged.
- Precision loss across timezones/serialization.

A **monotonically increasing integer revision inside transactions** or storage-provided generation token is easier to model safely. UUIDs/timestamps can work in alternative designs yet must prove **uniqueness/change detection** meets requirements.

## 14. Stale approvals and permission changes in workflows

Concurrency affects not just ordinary data but **security decisions**.

### 14.1. Approvals must bind to exact versions

A manager approves a 1,000,000 VND transfer at version 8. After approval, the creator edits the amount to 10,000,000 VND at version 9. If the worker checks only `approved=true` and pays the latest amount, approval has been **detached from the reviewed content**.

~~~text
T0  Payment request v8: amount=1,000,000
T1  Approver A approves hash/scope of v8
T2  Request edited to v9: amount=10,000,000
T3  Execute applies v8's approval to v9   <- must be rejected
~~~

Solutions:

- Approval records reference **resource ID, tenant, revision or canonical digest**, and action scope.
- Editing meaningful fields invalidates old approvals or mandates re-approval.
- Execution checks the **exact approved version** at commit time.
- Approval rights and execution rights are not identical by default.
- Audit records both the approved version and executed version.

### 14.2. Approval digests do not replace authorization

A valid payload hash proves linkage to content only if encoding/canonicalization and hash origin are protected. It does not prove the signer/caller had permission or the approval wasn't revoked.

Likewise, `approved=true` in JSON is a **data value**, not a policy engine decision.

### 14.3. Roles revoked between steps

User A was an approver when the job was created. By the time the worker executes, A's role has been revoked. Policy must specify clearly:

- Must permissions **remain valid at execution** or is approval stored as a bounded delegated capability?
- Is the capability bound to amount, tenant, target, expiry, approval ID, and version?
- Does revocation cancel pending approvals/jobs?
- Does the worker read policy state with adequate freshness rather than stale cache?

No single answer fits every domain, yet **policy must be decided before writing jobs**, never left to accidental queue behavior.

### 14.4. Separation of duties and concurrency

If policy prohibits self-approval, check this against trusted workflow state. Creator ID changes post-approval or accounts self-granting roles mid-flow must be controlled via invariants and version/authorization checks.

If two approvers approve concurrently, handle duplicate audit suppression, quorum counting, and final outcome through **atomic state transitions**.

## 15. Multi-resource integrity and choosing mechanisms

Many problems lack a single row expressing the entire invariant—for example, fund transfers, quorum management, scheduling, and multi-warehouse inventory.

### 15.1. Designing around aggregate/invariant boundaries

If the invariant is "tenant total quota usage never exceeds 100," do not merely put versions on individual `usage_event` rows expecting them to conflict. Establish a shared decision point:

~~~text
TenantQuota {
  tenant_id
  used_units
  limit_units
  version
}

ConsumeQuota(tenant_id, delta, expected_version):
  atomic update IF used_units + delta <= limit_units
  increment version
  append usage event inside matching transaction
~~~

When actors concurrently consume quota, predicates on an aggregate row enforce the invariant more reliably than summing rows before insert. The trade-off is that the quota row can become a **hotspot**.

### 15.2. Picking mechanisms by invariant type

| Requirement type | Primary mechanism to consider | Rationale |
|---|---|---|
| Prevent overwriting concurrent object edits | Version CAS / strong ETag | Blocks stale writers |
| Only one record per business key | Unique/exclusion constraint | Prevents phantom/duplicate inserts |
| Non-negative counter | Atomic conditional increment/decrement | Condition and mutation on same source |
| Multi-record quorum | Serializability, aggregate guard, locks, or state machines | Individual row versions miss write skew |
| Balance transfer within same DB | Transaction + invariants + idempotency | Multiple mutations must commit atomically |
| Multi-service transaction | Durable intent, saga/outbox, compensation/reconciliation | No easy shared ACID transaction |
| Job retry/lease | Idempotency + CAS job state + fencing | Prevents duplicate/stale workers |
| Tenant/owner transfer | Ownership revision + reauthorization + scoped write | Prevents stale rights and isolation leaks |
| Approved resource creation | Approval-bound revision/digest + state transition | Stops approving one content and executing another |

Never adopt a blanket "add `version` to every table" without defining **conflict scope and correctness**.

### 15.3. Distributed transactions and external side effects

In microservices, a DB commit cannot roll back sent emails, payment charges, or external storage writes. Explicitly select:

- **At-most-once effect** when lost requests are tolerable?
- **At-least-once delivery** paired with consumer idempotency?
- **Exactly-once business outcome** using which proof/reconciliation despite duplicate deliveries?
- Is a true undo possible, or only a compensating business action?

For example, a refund does not erase a prior charge; it is **a new transaction** with its own trail. State the word "atomic" **with its exact resource/transaction boundary**.

### 15.4. Outboxes and inboxes: linking state to notifications

Common pattern:

~~~mermaid
flowchart TD
    REQ["Authorized command"] --> TX["DB transaction"]
    TX --> STATE["CAS update domain state"]
    TX --> OUT[("Insert outbox event")]
    STATE --> COMMIT{"Commit succeeded?"}
    OUT --> COMMIT
    COMMIT -- "No" --> FAIL["No committed state / no durable outbox"]
    COMMIT -- "Yes" --> RELAY["Outbox relay"]
    RELAY --> BROKER["Broker at-least-once delivery"]
    BROKER --> INBOX["Consumer dedupe / inbox"]
    INBOX --> EFFECT["Idempotent side effect or reconciliation"]
~~~

The goal is **committing domain state and outbox records together** when supported in one DB. Relays can duplicate publishes if crashing after publish but before marking sent, so consumers must still deduplicate.

**Never call external providers inside a DB transaction expecting DB rollback to roll back the provider.** If forced to for specific reasons, analyze failure modes and lock durations; usually a well-designed outbox/intent is safer to manage.

### 15.5. Fencing across multiple systems

If a worker whose lease expired can still reach an external provider **that ignores fencing tokens**, job-store CAS stops updating job state yet cannot stop the provider from executing the stale call. Use **provider-side idempotency**, bounded capabilities, state workflows, or reconciliation per target capabilities.

## 16. Handling conflicts and safe user retries

### 16.1. Conflicts aren't always technical failures

A client sending `expected_version=7` against version 8 may need:

- A message: "Document was updated by someone else."
- Returning the current version if the caller may view it.
- Letting the user diff/merge changes.
- Canceling the operation if the new state forbids it.
- Requiring re-approval if security-relevant content changed.

**Never auto-retry by dropping preconditions** for a "smoother UX." That converts recoverable conflicts into silent lost updates.

### 16.2. When is auto-retry reasonable?

| Mutation | Auto-retryable? | Condition |
|---|---|---|
| Non-sensitive view counter increment | Often yes | Recomputed delta remains valid, bounded retries |
| Adding item to a set | Yes | Idempotent semantics and explicit uniqueness |
| Replacing full document content | Do not auto-overwrite | Needs merge or user decision |
| Approving a payment revision | Do not auto-shift to new revision | Approval must bind to reviewed content |
| Decrementing stock for purchase | Only per sales policy | Recheck availability and intent, no oversell |
| Granting admin privileges | Typically recheck all conditions | Never skip separation of duties or role bounds |
| Retrying provider charge | Needs idempotency/reconciliation | Never auto-create a new intent on timeout |

### 16.3. Backoff, bounds, and hotspots

If 1,000 requests read version 1 and CAS concurrently, most will conflict. Immediate blind retries cause **retry storms**.

Mitigations:

- Bounded retries with backoff and jitter where appropriate.
- Refactor to atomic deltas rather than read-modify-write where valid.
- Partition hotspots, serialize per key via queues, or redesign aggregates.
- Track conflict rates, retry counts, and latency metrics.
- Circuit breakers/overload protection that never fail-open.
- Define max attempts before returning conflict to clients.

### 16.4. Surfacing errors without leaking data

If a Tenant A user submits a Tenant B resource ID, never return "current version of B is 12" merely to help OCC. Follow disclosure policy with `404` or `403` **without exposing out-of-scope bodies/ETags**.

Never use conflict responses to enumerate owners, roles, or sensitive business states of unauthorized resources.

### 16.5. Retrying when commit status is unknown

If the connection drops after DB commit before the response reaches the client, the client cannot tell whether it succeeded. OCC sees the bumped version and returns conflict on retry, even though **that very request** succeeded.

Options per contract:

- Idempotency keys persisting durable outcomes alongside intent.
- Querying operation status by operation ID.
- An explicit response showing the prior request already succeeded.
- Never guessing from a version mismatch that the earlier request definitely failed.

This shows why **concurrency control and idempotency must work together**.

## 17. Watch out for fake "optimistic locks"

### 17.1. Anti-pattern: checking version outside transactions

~~~python
# UNSAFE: two workers can both pass the if-check.
current = db.get(document_id)
if current.version == expected_version:
    db.update_content_by_id(document_id, new_content)
~~~

For integrity, **comparison must bind to the write** or transactions/isolation must provably prevent TOCTOU gaps.

### 17.2. Anti-pattern: version fully controlled by client

~~~python
# UNSAFE: caller dictates post-update version too.
db.save({
    "id": request["id"],
    "content": request["content"],
    "version": request["version"] + 1,
})
~~~

Clients may **propose expected versions**, never dictate authoritative DB versions or bypass constraints.

### 17.3. Anti-pattern: only one update path bumps version

REST controllers use CAS, while a cron worker executes:

~~~sql
UPDATE documents SET status = 'ARCHIVED' WHERE id = :id;
~~~

If this SQL omits bumping/checking versions appropriately, clients holding stale versions can update and corrupt state. Inventory **every mutation path**: APIs, admin tools, batch jobs, imports, migrations, queues, RPCs, SDKs, and maintenance scripts.

### 17.4. Anti-pattern: checking optimistic conflicts after side effects

~~~python
# UNSAFE: email sent even if DB commit hits conflict.
send_email("Document approved")
document.status = "APPROVED"
orm.save(document)  # Can throw OptimisticLockException.
~~~

Prefer writing **outbox records inside the transaction** alongside conditional domain mutations, or explicit states/compensation if impossible.

### 17.5. Anti-pattern: catching every conflict and overwriting

~~~python
# UNSAFE:
try:
    save_with_expected_version(record)
except OptimisticConflict:
    save_without_version(record)
~~~

Conflict errors are **data protection signals**. Dropping predicates in the error handler defeats the control.

### 17.6. Anti-pattern: external locks without correctness proof

Distributed mutexes, cache locks, or per-process locks can fail to cover:

- Multiple parallel instances/regions.
- Paused workers resuming after lease expiry.
- Legacy endpoints ignoring the lock.
- Direct DB edits outside the lock protocol.

When using locks, define ownership, leases/fencing, failure handling, and backend enforcement. **Source-level OCC/constraints are often still needed** as the final barrier.

### 17.7. Anti-pattern: comparing unstable JSON hashes

Some systems hash serialized payloads as revisions. Key ordering/formatting changes for equivalent data trigger false conflicts; omitting a meaningful field misses **real tampering**. If using digests as preconditions, review canonicalization, collision assumptions, and scope.

### 17.8. Anti-pattern: mismatch between policy check state and write state

If policy permits based on a `status=DRAFT` snapshot yet at conditional write time status became `PUBLISHED`, an update checking only version (incremented inconsistently across paths) can bypass the domain rule. Protect **policy-relevant state** within transactions, CAS predicates, and every mutation path.

### 17.9. Anti-pattern: treating every version conflict as an attack

Many conflicts are normal contention, especially in collaborative workflows. Metrics should distinguish source, frequency, and impact; avoid auto-locking user accounts after a few conflicts. However, unusual spikes in conflicts/conditional-write failures on sensitive actions merit security monitoring.

## 18. End-to-end case study: invoice approval in a multi-tenant SaaS

### 18.1. Context and invariants

**Aurora Billing** hosts tenants **Aster** and **Boreal**. Aster staff create invoices, separate approvers approve content, and payment workers dispatch charges to a provider.

~~~text
Invoice {
  invoice_id
  tenant_id
  creator_id
  amount_minor
  currency
  status: DRAFT | SUBMITTED | APPROVED | PAID | CANCELLED
  approved_version
  approved_by
  version
}

PaymentIntent {
  intent_id
  invoice_id
  tenant_id
  approved_invoice_version
  idempotency_key
  status
}
~~~

**Invariants to uphold:**

1. Only authorized actors may edit or approve invoices belonging to their tenant.
2. When an invoice is APPROVED, the billed content is the exact **approved content**.
3. One invoice never generates two actual charges for the same payment intent.
4. A PAID invoice never reverts to DRAFT via a stale request/worker.
5. Requests targeting Aster never alter or expose Boreal's private data.
6. Retries, crashes, failovers, and provider timeouts never become uncontrolled repeat charges.

### 18.2. Flawed initial design

~~~python
# UNSAFE: example intentionally containing concurrency and authorization bugs.
def approve_invoice_bad(request, invoice_id):
    invoice = database.get_invoice(invoice_id)
    if request.user.is_logged_in and invoice.status == "SUBMITTED":
        invoice.status = "APPROVED"
        database.save(invoice)
        queue.publish({"type": "charge", "invoice_id": invoice_id})
    return response(200)
~~~

Issues:

- Authentication does not prove **tenant/object approval permission**.
- `database.get_invoice` and `save` omit tenant scope and version CAS.
- No separation of duties or approver workflow checks.
- Invoice content can change after approval yet before charging.
- Queue publish is inconsistent with DB commit.
- Charge worker may receive duplicates or rerun after timeout.
- Returns `200` even when no mutation occurred or real outcome is unverified.

**Adding a `version` field to the entity alone will not fix all of these bugs.**

### 18.3. Target design: revision-aware state machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit(v)
    SUBMITTED --> DRAFT: withdraw(v)
    SUBMITTED --> APPROVED: approve(exact v)
    APPROVED --> PAID: provider outcome + reconcile
    DRAFT --> CANCELLED: cancel(v)
    SUBMITTED --> CANCELLED: cancel(v)
    APPROVED --> CANCELLED: cancel if business rules allow
~~~

Each transition must:

- Authorize by **actor–action–resource–tenant**.
- Verify **expected version and expected state** atomically at write time.
- Never relax rules on conflict.
- Bind events/intents to committed transactions.
- Define impact on approvals, payments, and audit.

Transitioning APPROVED to CANCELLED **is not always valid**: if charging already occurred, workflows may require refunds/reversals rather than arbitrarily rewriting history.

### 18.4. Approval transaction

~~~sql
-- Illustrative SQL: column names and syntax may differ on real DBs.
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :approver_id,
    approved_version = :expected_version,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND creator_id <> :approver_id;
~~~

**The `creator_id <> approver_id` predicate represents only part of separation of duties.** Still verify approver roles/permissions, prevent self-asserted `approver_id`, and check limits, currency, customer state, and data classification.

When affected rows = 1 and the transaction is about to commit, create an outbox event **in the same transaction** containing:

~~~json
{
  "event_type": "invoice.approved.v1",
  "tenant_ref": "Aster",
  "invoice_ref": "inv-A31",
  "approved_invoice_version": 18,
  "approval_reference": "approval-581"
}
~~~

This is an example schema. Omit raw customer/payment credentials if consumers don't need them, and never treat `approved_invoice_version` self-asserted inside an event as independent authority bypassing authoritative DB/job records.

### 18.5. Concurrent invoice edit

~~~text
T0  Invoice SUBMITTED v18, amount=500,000
T1  Approver reads v18
T2  Creator edits amount -> transaction updates to v19
T3  Approver sends approve expected v18
T4  UPDATE ... WHERE version=18 -> 0 rows
T5  No approval commits and no charge outbox created
~~~

If the approval transaction commits first, the creator's v18 update conflicts or is blocked because state no longer permits editing. **Both valid orderings preserve invariants**, rather than depending on which request was "faster."

### 18.6. Worker executing payment

A payment worker should rely on a **durable payment intent** linking:

- Invoice ID, tenant, and approved revision.
- Amount/currency frozen per business rules.
- Tenant-owned provider/account.
- Intent-scoped idempotency key and processed state.
- Provider outcome with reconciliation reference.

If the worker crashes after the provider confirms charge success but before the DB records `PAID`, recovery must **query by intent/reference** or rely on provider idempotency—never creating a new payment intent merely because the invoice version bumped.

### 18.7. Check all inputs used in the decision

Invoice amount might stay unchanged while **exchange rates, tax rules, discount eligibility, or customer status** change post-approval. If business invariants depend on those inputs, specify whether they are:

- Snapshotted and bound to the approved calculation.
- Version-bound to the policy/config active at approval.
- Re-evaluated at execution with re-approval conditions if needed.

**OCC on the invoice row alone does not protect decisions relying on external dependencies** outside that conflict domain.

### 18.8. Verification checklist for a sound design

| Concern | Evidence required |
|---|---|
| Approve right tenant | Negative test: Aster approver vs Boreal invoice |
| Reject stale-version approval | Race test: update v18 vs approve v18 |
| Separation of duties | Creator self-approval blocked |
| No duplicate external charges | Timeout/retry/provider idempotency test |
| Exact payment amount | Reconcile approved snapshot with provider request |
| No orphan events | DB commit failure emits no uncommitted event |
| Worker rejects stale state | Job version/intent/revocation tests |
| No cross-tenant leak on conflict | Response hides Boreal's ETag, owner, and amount |
| Crash recovery | Durable intent, replay, and reconciliation runbook |

## 19. Security invariants for optimistic concurrency

The invariants below serve as **design and testing criteria**, not assertions a system passes prior to empirical verification.

| ID | Invariant to maintain | Evidence |
|---|---|---|
| OC-01 | Every mutation in OCC scope checks state/version preconditions | Mutation inventory and conditional write tests |
| OC-02 | Compare and write occur atomically or via proven equivalent protocol | Storage transaction/CAS integration tests |
| OC-03 | Every path modifying related resources bumps meaningful revisions | API, batch, worker, admin, trigger reviews |
| OC-04 | Version/ETag does not replace authentication and object authorization | Cross-tenant/forbidden action tests |
| OC-05 | Failed preconditions never commit or emit unauthorized side effects | Before/after DB, outbox, and provider captures |
| OC-06 | CAS affected rows are checked; 0 rows never treated as success | SQL/ORM conflict tests |
| OC-07 | Stale requests never overwrite updated state | Two-writer lost-update tests |
| OC-08 | Domain state follows valid state-machine/invariant transitions | State-transition and negative tests |
| OC-09 | Multi-row invariants are enforced beyond single-row versions | Write-skew/phantom tests |
| OC-10 | Uniqueness is enforced at appropriate data sources | Concurrent insert/unique constraint tests |
| OC-11 | Clients omitting required preconditions are rejected | HTTP 428/contract tests |
| OC-12 | HTTP If-Match/ETag obeys strong validator semantics | 412, weak/wildcard ETag tests |
| OC-13 | Conflicts never leak out-of-scope resource data/ETags | Tenant/BOLA disclosure tests |
| OC-14 | OCC retries never drop versions, authorization, or invariants | Fault/retry tests |
| OC-15 | Idempotency keys bind to exact intent/actor/tenant/payload | Duplicate/mismatch key tests |
| OC-16 | External side effects never fire from failed transactions | Outbox/commit-failure tests |
| OC-17 | Queues/jobs never trust self-asserted versions, tenants, or approvals | Producer/workload authority tests |
| OC-18 | Duplicates, replays, and out-of-order messages never invert state | Inbox/deduplication/version tests |
| OC-19 | Stale/expired-lease workers cannot overwrite newer workers | Fencing/claim-generation tests |
| OC-20 | Stale caches/replicas never act as mutation authority | Cache/primary CAS tests |
| OC-21 | Approvals bind to exact approved revisions/content | Change-after-approval tests |
| OC-22 | Role/owner/tenant changes are evaluated at execution | Revocation/ownership race tests |
| OC-23 | Transaction isolation matches actual invariants | Serializable/write-skew tests |
| OC-24 | Timeouts or unknown commit outcomes have lookup/reconciliation | Retry-after-timeout tests |
| OC-25 | Schema or API version changes open no OCC bypass paths | Legacy/rollback/compatibility tests |
| OC-26 | Conflicts, retries, and reconciliation have secret-safe observability/audit | Telemetry/redaction review |

### 19.1. Distinguishing "has version column" from "enforces invariant"

A `version` column and ORM `@Version` alone are insufficient. Stronger evidence demonstrates:

1. Concurrent edits are genuinely detected.
2. No mutation path bypasses versioning.
3. Multi-row invariants are enforced via suitable transactions/constraints.
4. After failures and retries, events/payments/outboxes and final state align.
5. Tenant and permissions are verified before exposing or writing data.

### 19.2. Residual risks

Even with working OCC, systems can face:

- Over-privileged actors intentionally writing bad values.
- Misdefined business conditions or missing constraints.
- SQL injection on another query.
- Forged messages from an over-privileged producer.
- Sensitive data leaks via caches/logs/errors.
- External providers duplicating work without boundary idempotency.

OCC is **one layer in defense in depth**, not an overall security certification.

## 20. Concurrency and integrity testing matrix

Implement tests against **real transactions/databases/backends or high-fidelity equivalents**. Sequential mocks usually fail to reproduce interleavings, lock contention, serialization errors, or snapshot semantics.

### 20.1. Lost updates, versions, and HTTP preconditions

| ID | Scenario | Expected |
|---|---|---|
| T01 | Two clients read v5 and edit same record | At most one v5 CAS succeeds; other gets conflict |
| T02 | Client edits with expected v4 against DB v5 | No commit, no events emitted |
| T03 | Client omits mandatory `If-Match` | Returns `428` or contract error, zero mutations |
| T04 | Exact strong ETag | Update proceeds to authz/domain evaluation |
| T05 | Weak ETag `W/"v5"` in If-Match | Never treated as valid strong match |
| T06 | Client sends `If-Match: *` when exact revision required | Wildcard cannot bypass revision check |
| T07 | Client sends current version without permission | Rejected, zero writes |
| T08 | Client A knows B's resource ID/version | No update or ETag leak outside tenant |
| T09 | PATCH edits one field while ORM writes all stale fields | Does not erase another actor's field changes |
| T10 | Bulk SQL omits ORM versioning | CI/integration tests catch it; OCC not bypassed |
| T11 | Client tries setting version=999 in DTO | Server blocks overwriting authoritative revision |
| T12 | Two valid updates reach same final value via different intents | Conflict/idempotency matches contract |

### 20.2. Invariants, TOCTOU, and transactions

| ID | Scenario | Expected |
|---|---|---|
| T13 | Two requests buy last ticket simultaneously | Never two successful sales for one seat |
| T14 | Two requests decrement stock from 1 simultaneously | Never negative stock or oversold confirmations |
| T15 | Two admins deactivate themselves concurrently | Minimum-one-admin invariant holds |
| T16 | Two concurrent reservations for same time slot | Protected by unique/exclusion/serializable constraints |
| T17 | Two transactions consume quota near cap simultaneously | Limit never exceeded post-commit |
| T18 | Transfer debit+credit fails mid-transaction | Ledger balance invariant preserved per contract |
| T19 | Policy checks owner=A; owner becomes B before write | Write blocked when scope changes out of bounds |
| T20 | Resource v8 cycles `ACTIVE→DISABLED→ACTIVE` | Version/generation detects ABA |
| T21 | Trigger/admin job mutates state between requests | Revisions/invariants stay protected |
| T22 | Snapshot isolation transaction causes write skew | Tests expose risk or prove extra control blocks it |
| T23 | Serializable transaction hits serialization failure | Bounded safe full-transaction retry |
| T24 | Two requests insert identical business key | Unique constraint prevents duplicate |

### 20.3. Approvals, authorization, and workflows

| ID | Scenario | Expected |
|---|---|---|
| T25 | Invoice v8 approved, creator edits to v9 before execution | v8 approval cannot execute v9 |
| T26 | Creator attempts self-approval under SoD | Rejected even with latest version |
| T27 | User loses role before pending job runs | Reauthorization/delegation contract enforced |
| T28 | Resource moves from tenant A to B while job queued | Worker refuses cross-tenant update |
| T29 | Approval digest/scope altered post-approval | Rejected or re-approval required |
| T30 | Admin-credentialed worker receives self-asserted `approved=true` | Refused without authoritative authorization |
| T31 | Two approvers reach quorum concurrently | Quorum and audit accurate, no double count |
| T32 | Stale request attempts reverting `PAID` to `DRAFT` | Transition blocked |
| T33 | Invoice amount unchanged while tax policy changes | Snapshot/re-evaluation rules verified |
| T34 | API returns conflict for unauthorized resource | Leaks no owner, revision, content, or state |

### 20.4. Queues, retries, caches, and external effects

| ID | Scenario | Expected |
|---|---|---|
| T35 | Broker delivers same message twice | No out-of-contract duplicate side effects |
| T36 | Message v10 arrives after v11 | Old state not resurrected |
| T37 | Worker A lease=41 expires, B writes with lease=42 | A cannot write using stale generation |
| T38 | Queue ACK fails after DB commit | Retry creates no duplicate events/charges |
| T39 | DB commit fails after preparing outbox | Uncommitted state event never published |
| T40 | Relay publishes outbox then crashes before marking done | Consumer idempotent on repeated delivery |
| T41 | Provider charge succeeds yet response times out | Retry/reconciliation does not re-charge intent |
| T42 | Same idempotency key with different payload | Conflict/error per contract, not treated as new intent |
| T43 | Cache serves stale version while primary advanced | Primary CAS rejects stale update |
| T44 | Read replica lags after successful write | UX/read-after-write matches consistency contract |
| T45 | Two workers process same job via different message IDs | Job-state CAS protects beyond message ID |
| T46 | Retry storm on hotspot | Bounded backoff/rate limit, no fail-open |

### 20.5. Fault injection, compatibility, and recovery

| ID | Scenario | Expected |
|---|---|---|
| T47 | DB connection drops after commit, response lost | Operation lookup/idempotency safely determines result |
| T48 | Policy engine times out before conditional write | Never skips authorization to proceed |
| T49 | Deadlock/serialization error | Bounded retry, re-read, zero extra side effects |
| T50 | App rolls back to older version lacking version check | Deployment/compatibility gate blocks bypass |
| T51 | Migration alters version column/triggers | Every mutation preserves revision contract |
| T52 | Data restore reverts records to stale state | Recovery workflow handles event replay/permissions/stale revisions |
| T53 | Tenant deletion races with old import job | Deleted data not unlawfully resurrected |
| T54 | Provider lacks idempotency yet receives retries | Reconciliation/compensation and disclosed risk |
| T55 | Concurrent insert hits unique constraint | Never retries as a different record outside intent |
| T56 | Outbox/DLQ contains PII or secrets | Logging/data minimization controls access and retention |

**These scenarios are a test plan**, not executed results. Run with synthetic data in authorized environments; never trigger real payments or disrupt production locks/races just to prove a test.

### 20.6. Pseudocode testing two writers on the same revision

~~~python
# Pseudocode using a barrier to increase interleaving reproduction.
project = fixture.create_project(tenant="A", version=7, name="Original")
barrier = TestBarrier(parties=2)

def contender(new_name):
    snapshot = repository.read(project.id, tenant="A")
    assert snapshot.version == 7
    barrier.wait()
    return service.rename_if_version(
        actor=fixture.authorized_editor("A"),
        project_id=project.id,
        expected_version=7,
        new_name=new_name,
    )

results = run_concurrently(
    lambda: contender("Name-A"),
    lambda: contender("Name-B"),
)
assert sum(result.committed for result in results) == 1

stored = repository.read(project.id, tenant="A")
assert stored.version == 8
assert stored.name in {"Name-A", "Name-B"}
assert exactly_one_committed_rename_audit_event(project.id)
~~~

**Limitation:** test barriers create contention yet do not exhaust all interleavings. Repeat tests, inject delays at meaningful points, and verify CAS/transactions against real storage. Never declare race-free after running two threads once.

### 20.7. Pseudocode testing write skew

~~~python
# Pseudocode describing invariant, not an executed test.
fixture.set_active_admins(tenant="A", users=["admin-1", "admin-2"])
fixture.force_two_transactions_to_read_same_admin_snapshot()

results = run_concurrently(
    lambda: deactivate_self_as("admin-1"),
    lambda: deactivate_self_as("admin-2"),
)

active = repository.count_active_admins(tenant="A")
assert active >= 1
assert not both_deactivations_committed_if_that_breaks_invariant(results)
~~~

If this fails, **do not "fix" it by adding independent versions to rows A and B** without a shared conflict point. Change the invariant model or isolation level, then rerun equivalent interleavings.

### 20.8. Criteria beyond HTTP status codes

Concurrency tests should inspect:

- **Committed DB state** and final revision.
- Row counts and uniqueness/constraints.
- Audit actor/action/resource/version/outcome.
- Outbox, inbox, job status, and publish counts.
- Actual provider-side effects in test sandboxes.
- Cache/replicas, stale events, retries, and DLQs.
- Tenant scoping and sensitive fields in error responses.

`409` or `412` are helpful signals, yet if the DB already persisted invalid writes before returning conflict, **the security invariant failed**.

## 21. Practical exercise: tenant quota and permission management

A document platform serves tenants **Orchid** and **Maple**. Each tenant may have up to 100 active documents. Role `editor` creates, edits, or deletes drafts; role `approver` approves documents; the system must always retain at least one tenant administrator.

### 21.1. Initial design

~~~text
POST /documents
  SELECT count(*) WHERE tenant_id = input.tenant_id
  if count < 100: INSERT document

PATCH /documents/{id}
  SELECT document
  if user.canEdit(document): UPDATE document WHERE id=?

POST /documents/{id}/approve
  if request.body.approved: UPDATE status='APPROVED'

POST /users/{id}/deactivate
  if count(active_admins) > 1: UPDATE user.active=false

Worker:
  Queue message {document_id, tenant_id, action, payload}
  Worker can write any tenant; no version checks.

Cache:
  document_cache[document_id] stores full entity and version.
~~~

### 21.2. Requirements

1. Identify **at least eight race conditions or integrity/authorization flaws** in the design.
2. Write precise invariants for quota, approval, role quorum, and cross-tenant ownership.
3. Propose where to apply **CAS, unique/conditional inserts, serializable transactions, or guard rows**, explaining choices.
4. Design the HTTP PATCH contract with strong `ETag` and `If-Match`.
5. Design worker jobs binding revision, authority source, expiration, idempotency, and fencing.
6. Contrast conflict retry strategies across `create document`, `rename document`, and `approve document`.
7. Write **six negative tests, three concurrency tests, and two fault-injection tests**.
8. Describe evidence to inspect across DB, cache, outbox, audit, and external systems.

### 21.3. Analysis hints

**Flaws to spot:**

- Non-atomic count-then-insert quota → exceeds 100.
- `input.tenant_id` is not an authoritative tenant source.
- ID-only PATCH omits tenant/version → BOLA, lost updates, and TOCTOU.
- Approval trusts self-asserted `approved=true`, lacking revision/actor authority.
- Counting admins then updating two separate rows → write skew can eliminate the last admin.
- Worker trusts queue payload with broad DB role → confused deputy.
- Worker lacks version/CAS → stale messages overwrite newer state.
- Unscoped document-ID cache key → data leaks / wrong authority.
- Retries or duplicate messages can multiply side effects.
- Missing preconditions and atomic outbox → events emitted for uncommitted state.

### 21.4. Quota protection proposal

Replace standalone count-then-insert with a **tenant quota aggregate** updated conditionally inside the same transaction as document insertion:

~~~sql
-- Transaction pseudocode:
UPDATE tenant_quotas
SET used = used + 1,
    version = version + 1
WHERE tenant_id = :authorized_tenant
  AND used < quota_limit;

-- Insert document only if exactly one quota row updated,
-- within the same transaction so failed insert doesn't bump quota.
INSERT INTO documents (id, tenant_id, status, version)
VALUES (:new_id, :authorized_tenant, 'DRAFT', 1);
~~~

Also handle document deletions/restores, quota reconciliation, duplicate request prevention, and lock contention. Alternatively, use serializable transactions when the DB/model suits it. **Do not assume the quota row alone suffices** if import/restore paths skip quota updates.

### 21.5. Admin quorum protection proposal

Introduce a guard resource/aggregate representing tenant admin status and update it atomically on deactivation, or use serializable transactions with tested quorum checks. Account for adding admins, role revocation, disabled users, service accounts, and bulk actions.

Adding `@Version` solely to individual user entities **will not block** two transactions modifying two distinct users.

### 21.6. Suggested test suite

| Test | Acceptance condition |
|---|---|
| Two editors create documents with 1 quota slot left | Only one create succeeds; quota never exceeds limit |
| Two admins deactivate themselves concurrently | Never ends with zero active admins |
| Two editors rename doc from v5 | Only one CAS wins; other receives conflict |
| Orchid editor submits Maple doc ID | Neither edits nor leaks Maple data |
| Approve v6 after content advances to v7 | v6 approval rejected or re-approval required |
| Duplicate queue message | Produces no duplicate outbox/webhook |
| Broad-role worker receives job from unauthorized producer | Does not execute |
| Cache returns v4 when primary is v5 | Primary never overwritten with v4 |
| Policy timeout before execution | No fail-open |
| DB commit fails after intended outbox insert | No committed event without committed state |
| Worker A lease expires after B claims | A fenced at write point |

### 21.7. Evaluating solutions

A strong solution **doesn't just add version columns**. It proves every invariant at the **authoritative source** across **all mutation paths**, even under non-ideal interleavings, timeouts, or workers holding broader technical privileges than the originating actor.

## 22. Architecture, CI/CD, and operational review

### 22.1. Pre-coding review

1. **Inventory resources and mutation paths**: REST, RPC, workers, imports, batches, admin, migrations.
2. Write testable **domain/security invariants**.
3. Identify **consistency scope**: single row, aggregate, multi-row, multi-DB, or external provider.
4. Choose **CAS/version, transaction isolation, constraints, state machines, locks/fencing** per scope.
5. Verify **actor, tenant, resource, and permissions at write time**, not just read time.
6. Design **If-Match/version, conflict handling, retry, and idempotency** contracts.
7. Route events/side effects via **outbox/inbox or equivalent**, never assuming external transactions.
8. Bind expected state and revision for approvals/tenant transfers.
9. Design error, timeout, unknown commit outcome, and recovery/reconciliation behavior.
10. Plan how to test interleavings and performance under contention.

### 22.2. Pull request review checklist

| Question | If "Yes," what must happen? |
|---|---|
| Does a new code path update a versioned row? | Prove version is checked and incremented properly |
| Any bulk/native SQL bypassing the ORM? | Test conditional predicates and triggers/constraints |
| Any "SELECT then UPDATE/INSERT"? | Check TOCTOU/phantoms; use atomic ops/transactions |
| Does an invariant span multiple rows? | Review write skew and isolation/guard mechanisms |
| Any callback/email/payment before commit? | Review outbox, idempotency, and failure paths |
| Any retry after conflict/timeout? | Re-read, reauthorize, and never replay destructive actions |
| Any long-running job or distributed lease? | Review fencing/revocation/claim generation |
| Reading from cache or replica? | CAS on primary and define consistency/read-after-write contract |
| Any owner/tenant/role transfer? | Review stale policies, approvals, grants, and resource scope |
| Client-supplied ETag or expected_version? | Never treat as authentication/permission |
| Any legacy endpoints/imports/admin scripts? | Prove no bypass of OCC/constraints |
| Any non-rollbackable provider side effect? | Reconciliation and durable intents |

### 22.3. Integration testing on real databases

Mocks verify code called `rename_if_version`, yet cannot prove DB isolation or affected-row semantics. CI should include:

- Tests with **production-matching engine/isolation level**.
- Controlled interleavings via barriers, transaction hooks, or fault injection.
- Repeated stress runs to increase anomaly detection odds.
- Unique/constraint violation tests.
- HTTP precondition/ETag tests.
- Worker replay/fencing/idempotency tests.
- Outbox/commit/retry/timeout scenarios.
- Cross-tenant authorization and disclosure tests.

For distributed systems, add network partition, restart, and multi-region failover tests **in authorized environments**, checking real storage backend behavior.

### 22.4. Metrics and alerts

Useful signals:

- `optimistic_conflict_total` by operation and sanitized tenant scope.
- Retry attempts, exhausted retries, and transaction serialization failures.
- Contention/hotspots on masked/anonymized aggregate/resource IDs as needed.
- Counts of stale/expired/duplicate jobs and fencing rejections.
- Outbox lag, inbox duplicates, DLQ volume, reconciliation backlogs.
- Payment/notification outcomes mismatched with committed state.
- Frequency of role/owner/approval changes while jobs wait in queue.

**Never log full documents, payment bodies, tokens, or PII merely to inspect conflicts.** Log before/after versions, action type, safe correlation IDs, policy decisions, and error categories within telemetry access bounds.

### 22.5. Runbook for conflict spikes

1. Check recent releases, schema migrations, or new workers omitting version checks.
2. Identify hotspots and separate true contention from stale caches/replicas.
3. Check for retry storms, queue replays, and outbox duplicates.
4. Reconcile external side effects/provider calls against committed intents.
5. Never disable OCC or drop conditional predicates to temporarily reduce error rates.
6. Throttle/serialize per resource where appropriate, enhance observability, and fix logic.
7. If an invariant broke, trigger reconciliation/incident response with evidence and audit.

### 22.6. Evaluating Architecture Decision Records (ADR)

A solid ADR records:

~~~text
Decision:
  Use version CAS for document PATCH and serializable transactions
  or quota guards for creates near quota cap.

Invariant:
  No lost updates; quota never exceeds limit; no cross-tenant mutations.

Assumptions:
  DB engine, isolation, writers/sec, retry capability, replica lag.

Failure behavior:
  Conflict -> no commit, return contract code.
  Policy outage -> deny/defer.
  Provider timeout -> intent lookup/reconcile, no blind re-charge.

Trade-offs:
  Conflicts/latency under hotspots, version metadata, outbox complexity.

Evidence:
  Concurrency tests, constraint tests, fault injection,
  tenant negative tests, and runtime metrics.
~~~

Assumptions can shift as workloads grow or DBs migrate regions; update ADRs whenever protective mechanisms cease to hold.

## 23. Final checklist: optimistic concurrency and integrity

- [ ] Inventoried assets, domain invariants, and security invariants to protect.
- [ ] Defined invariant scope: row, aggregate, multi-row, or cross-service.
- [ ] Every in-scope mutation checks expected version/state or equivalent guard.
- [ ] Version comparison and data write execute as one atomic storage operation.
- [ ] Affected rows / ORM optimistic conflicts handled; 0 rows never treated as success.
- [ ] All API, batch, worker, admin, import, migration, and legacy paths uphold versions/invariants.
- [ ] Versions increment on every meaningful change, including role/owner/status per contract.
- [ ] Insufficiently guaranteed timestamps/hashes are not relied upon as trustworthy versions.
- [ ] Clients propose expected versions only; cannot overwrite authoritative versions.
- [ ] HTTP PATCH/PUT enforce appropriate preconditions, strong ETag/If-Match, and explicit status codes.
- [ ] `If-Match: *` never bypasses exact-revision requirements where policy mandates them.
- [ ] Actor–action–resource–tenant authorization runs independently of OCC.
- [ ] Conflict responses never disclose out-of-scope versions or resource metadata.
- [ ] Domain state machine and expected state verified at commit time.
- [ ] Multi-row invariants protected via appropriate constraints/aggregates/serializable isolation/locking.
- [ ] Uniqueness, non-negative counters, and quotas enforced at the data source.
- [ ] Tested lost updates, write skew, phantoms, ABA, and TOCTOU per threat model.
- [ ] Distinguished OCC, idempotency, locking, fencing, and transaction isolation.
- [ ] Auto-retry runs only when semantics allow, with re-reads and bounded backoff.
- [ ] Retries never drop preconditions, permissions, or approvals; never overwrite with stale content.
- [ ] Unknown commit outcomes have operation lookup/idempotency/reconciliation.
- [ ] External side effects bind to committed intents via appropriate outboxes/workflows.
- [ ] Inboxes/dedup prevent duplicate messages from causing invalid side effects.
- [ ] Job state/leases/fencing tokens stop stale workers from overwriting newer workers.
- [ ] Producers/queues never self-grant authority via `approved` flags or self-asserted tenant IDs.
- [ ] Approvals bind to exact resource versions/digests and timely permissions.
- [ ] Role revocations, tenant transfers, deletes, and restores cannot be bypassed by stale jobs.
- [ ] Caches/replicas serve reads only; primary writes maintain CAS and proper data scope.
- [ ] Tested contention, restarts, retries, timeouts, transaction rollbacks, and provider duplicates.
- [ ] Real tests verify DB state, events, caches, audit, jobs, and side effects—not just HTTP status.
- [ ] CI/CD blocks legacy paths or version rollbacks dropping enforcement.
- [ ] Conflict/retry/fencing/reconciliation metrics and hotspot runbooks exist.
- [ ] Documented owners, DB assumptions, isolation semantics, performance trade-offs, and residual risks.

**Conclusion:** **Optimistic concurrency** forces every write decision to be re-verified **against the exact state it relied on** before the system commits results. A `version` or `ETag` has value only alongside **atomic conditional writes, resource/tenant authorization, domain invariants, and appropriate transactions**. Across multiple records, queues, caches, payments, or approvals, add **constraints, isolation, idempotency, outboxes, fencing, and reauthorization** at the proper boundaries. Only when every mutation path upholds these conditions—verified under contention, faults, and retries—does a system safeguard **integrity** and prevent valid-yet-stale requests from causing unauthorized changes.
