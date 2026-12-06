# Preserving Invariants Across Multiple Records

> **Chapter:** Concurrency Control  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — from data modeling and schemas to queries, indexes, transactions, isolation, and concurrency control; Java applications must uphold business constraints when multiple requests access data concurrently, including during failures or schema evolution.

## Learning Objectives

After this lesson, learners can:

1. State a **data invariant** spanning multiple rows or tables and identify write paths capable of breaking it.
2. Reproduce **check-then-act**, **phantom**, and **write skew** bugs when multiple transactions read an aggregate condition and then update data.
3. Choose the right protection mechanism: database constraints, conditional atomic updates, locking a representative row, optimistic concurrency, or `SERIALIZABLE` isolation.
4. Write PostgreSQL transactions and Java/Spring JDBC code protecting aggregate limits, handling rollbacks, conflicts, and retries.
5. Design concurrency tests, execute migrations, and monitor the performance of invariant-protection mechanisms.

## 1. What Is a Multi-Record Invariant?

An **invariant** is a condition that must always hold for committed data, regardless of the order in which users act. Some invariants can be checked on a single row: `balance >= 0`, `quantity > 0`, `start_time < end_time`. Others span **multiple rows or multiple tables**:

| Business Domain | Invariant to Preserve | Why Single-Row Checks Are Insufficient |
| --- | --- | --- |
| Study group with member cap | `COUNT(active_members) <= group.capacity` | Counts multiple `membership` rows and compares against the `group` row. |
| Hospital on-call roster | Every shift always has at least one doctor on call | Must inspect the set of doctor rows for the shift. |
| Room booking | No two confirmed bookings for the same room overlap in time | Must compare a new booking against existing bookings. |
| Funds transfer | Debits and credits match; ledger entries balance | Updates multiple accounts and multiple ledger rows. |
| Budget limit | Sum of approved expenses never exceeds project budget | One expense row looks valid, yet the sum across rows exceeds the cap. |

For example, a group has capacity 2 and currently 1 member. A "join group" request must succeed only if **after commit**, active members do not exceed 2. This rule applies to **the set of members**, not an isolated new row.

You cannot infer that because each individual `INSERT` is valid, the whole remains valid. Users acting via UI, APIs, background jobs, import commands, or older app versions can all alter the same invariant. Therefore, the control boundary must live at the shared persistence layer with a consistent write protocol.

## 2. Why Can "Check Before Write" Still Corrupt Data?

Consider this initial schema:

```sql
-- PostgreSQL
CREATE TABLE study_group (
    id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

CREATE TABLE group_member (
    group_id BIGINT NOT NULL REFERENCES study_group(id),
    user_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (group_id, user_id)
);

INSERT INTO study_group(id, capacity) VALUES (7, 2);
INSERT INTO group_member(group_id, user_id, active)
VALUES (7, 101, TRUE);
```

An error-prone implementation:

```sql
BEGIN;

SELECT capacity FROM study_group WHERE id = 7; -- 2
SELECT COUNT(*) FROM group_member
WHERE group_id = 7 AND active = TRUE;            -- 1

-- If COUNT < capacity:
INSERT INTO group_member(group_id, user_id) VALUES (7, 202);
COMMIT;
```

Even with `BEGIN`/`COMMIT`, two requests adding different users can interleave:

| Time | Transaction A: add user 202 | Transaction B: add user 303 |
| --- | --- | --- |
| T1 | Reads `capacity = 2`, `count = 1` | |
| T2 | | Reads `capacity = 2`, `count = 1` |
| T3 | `INSERT (7, 202)` | |
| T4 | | `INSERT (7, 303)` |
| T5 | `COMMIT` | |
| T6 | | `COMMIT` |
| **Result** | | **3 active members in a group with capacity 2** |

Both transactions insert **two distinct primary keys**, so `PRIMARY KEY(group_id, user_id)` detects no conflict. Each transaction individually saw space available, yet its count was stale by commit time.

This is a **check-then-act** bug: a write decision based on a read that another transaction can invalidate. In PostgreSQL `READ COMMITTED`, a re-check query in a later statement would see newer committed rows, yet the code above **does not re-read before writing**. In `REPEATABLE READ`, normal queries read a stable snapshot; two transactions writing different rows can still both commit, producing **write skew** against the aggregate invariant.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: SELECT COUNT(active) = 1
    B->>DB: SELECT COUNT(active) = 1
    A->>DB: INSERT user 202
    B->>DB: INSERT user 303
    A->>DB: COMMIT
    B->>DB: COMMIT
    Note over DB: COUNT(active) = 3 > capacity 2
```

**Atomicity does not automatically imply sufficiently strong isolation.** A transaction ensures internal changes commit/roll back together, yet does not automatically serialize aggregate checks across different transactions.

## 3. Identifying the Invariant, Lock Scope, and All Write Paths

Before picking SQL or an isolation level, state the exact post-commit condition:

> For every group `g`, the number of active members in `g` must not exceed `g.capacity`.

In notation:

\[
0 \le \sum_{m:\,m.group\_id=g.id} \mathbf{1}(m.active)
\le g.capacity
\]

Next, identify:

- **Data read:** `study_group.capacity` and `group_member` rows with `group_id = g.id`, `active = TRUE`.
- **Data written:** adding members, reactivating, transferring members to another group, deactivating, deleting members; updating group capacity.
- **Contention scope:** all transactions touching **the same group** must coordinate; transactions for other groups can run independently.
- **External paths:** import scripts, background jobs, migrations, admin UIs, triggers, and older app versions can bypass the rule if left uncontrolled.

Specifically, predicates like "no row matches `WHERE ...`" or "fewer than N rows currently exist" refer **to future rows that might be inserted too**. Locking only existing rows does not necessarily protect that gap.

If an invariant can be expressed using built-in SQL constraints, prefer those constraints. For aggregate invariants that cannot be declared directly, force competing transactions to **contend on a representative resource** or use sufficiently strong read–write conflict detection.

## 4. Prefer Data Constraints When Possible

Some multi-row rules can be pushed into the database via suitable constraints:

| Rule | PostgreSQL Protection | Limitations |
| --- | --- | --- |
| One normalized email per account in a tenant | `UNIQUE(tenant_id, email_key)` | Must define normalization, `NULL`s, and collation. |
| At most one active leader per group | Partial unique index on `(group_id) WHERE active AND role = 'LEADER'` | Enforces "at most one," **does not enforce** "at least one." |
| Confirmed bookings in the same room cannot overlap | Exclusion constraint on time range | Needs suitable range types, operators, and supporting index. |
| Members must belong to an existing group | `FOREIGN KEY(group_id)` | Does not cap member count per group. |
| Group row capacity must be positive | `CHECK(capacity > 0)` | Checks only the group row; does not count member rows. |

Example allowing at most one leader:

```sql
-- Alternative/adjusted schema example when a role column exists.
CREATE UNIQUE INDEX ux_one_active_leader_per_group
ON group_member (group_id)
WHERE active = TRUE AND role = 'LEADER';
```

This SQL assumes a `role` column and is a **standalone illustration**, not runnable directly on section 2's sample `group_member` table which omits `role`. In a real system, add/migrate the column and clean existing data before creating the index.

For time-interval bookings, PostgreSQL supports *exclusion constraints*:

```sql
-- Standalone example: requires permission to install btree_gist extension.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    CHECK (starts_at < ends_at),
    CONSTRAINT ex_no_confirmed_booking_overlap
        EXCLUDE USING gist (
            room_id WITH =,
            tstzrange(starts_at, ends_at, '[)') WITH &&
        )
        WHERE (status = 'CONFIRMED')
);
```

Two confirmed bookings for the same room with overlapping `[start, end)` intervals conflict; the half-open interval lets one booking start right when the previous ends. This is stronger than checking with `SELECT` then `INSERT` whenever the rule fits DB operators/constraints.

**Do not try to express multi-row sums in a plain `CHECK`.** A PostgreSQL `CHECK` applies only to the row being checked; it does not enforce `COUNT(group_member) <= capacity`. Triggers can encapsulate complex write logic, yet a trigger querying `COUNT` without concurrency coordination still suffers the same race condition.

## 5. Solution A: Lock a Representative Row Before Counting and Writing

To enforce the member cap, use the `study_group` row itself as a **guard row**. Every transaction capable of changing member count or group capacity must lock this row **before** checking the condition and modifying member rows.

In PostgreSQL `READ COMMITTED`:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

-- Blocks protocol-compliant transactions on group 7.
SELECT capacity
FROM study_group
WHERE id = 7
FOR UPDATE;

-- After acquiring the lock, read count in a new statement.
SELECT COUNT(*) AS active_members
FROM group_member
WHERE group_id = 7 AND active = TRUE;

-- Application confirms group row exists and count < capacity.
-- Only if the condition holds:
INSERT INTO group_member (group_id, user_id, active)
VALUES (7, 202, TRUE);

COMMIT;
```

This shows the **happy path**, with application-controlled branching. If the group does not exist or has reached capacity, the app must `ROLLBACK` (or end the transaction without writing) and return a business result. Never run `INSERT` unconditionally after the two `SELECT`s.

When two requests both try adding a member to group 7:

1. Transaction A acquires the row lock on `study_group(7)`.
2. Transaction B waits at `SELECT ... FOR UPDATE`.
3. A reads the member count, inserts the second member, commits, and releases the lock.
4. B acquires the lock; in `READ COMMITTED`, its **subsequent** `SELECT COUNT` sees A's committed row.
5. B sees the group is full and does not insert. Across commits, member count never exceeds capacity.

**Success condition:** every write path affecting the group invariant must take the same lock in the same order—including reducing `capacity`, reactivating members, or transferring someone in. An import inserting straight into `group_member` without locking `study_group` breaks this guarantee.

Implementation notes:

- `SELECT ... FOR UPDATE` locks only an existing group row. If no group is found, no lock is placed on an imaginary row; check query results.
- Enforce a consistent **lock order** when touching multiple groups, e.g., moving a member from group 7 to group 9 always locks ascending by `group_id`. This reduces deadlocks.
- Never hold transactions open while sending emails, calling HTTP services, or waiting on users; locks persist until transaction end and can grow queues.
- Reading after locking is described here for PostgreSQL `READ COMMITTED`. Do not assume the same works under `REPEATABLE READ`: an already-established snapshot does not refresh automatically after waiting on a lock.

If counting members frequently, a partial index on `(group_id) WHERE active = TRUE` shrinks the rows scanned:

```sql
CREATE INDEX ix_group_member_active_by_group
ON group_member (group_id)
WHERE active = TRUE;
```

The index speeds up queries, yet **does not enforce the capacity cap itself**.

## 6. Solution B: Turning an Aggregate Invariant into an Atomic Single-Row Update

If counting every time is too costly, **materialize the active count** (*materialized counter*) on the group row. Adding a member then "reserves one slot" via **a conditional update**.

Here is an alternative design to section 2's schema, adding an `occupied` column and row constraint:

```sql
CREATE TABLE member_group (
    id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    occupied INTEGER NOT NULL DEFAULT 0,
    CHECK (occupied >= 0 AND occupied <= capacity)
);

CREATE TABLE membership (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    group_id BIGINT NOT NULL REFERENCES member_group(id),
    user_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE UNIQUE INDEX ux_active_membership
ON membership (group_id, user_id)
WHERE active = TRUE;

INSERT INTO member_group(id, capacity, occupied) VALUES (7, 2, 1);
INSERT INTO membership(group_id, user_id, active)
VALUES (7, 101, TRUE);
```

In this design, the application must uphold **two invariants**:

\[
0 \le \text{occupied} \le \text{capacity}
\]

and

\[
\text{occupied} =
\operatorname{COUNT}(\text{active membership rows for the group})
\]

The `CHECK` constraint protects only the first invariant; the second relies on **every write path updating both the counter and membership inside the same transaction**.

### 6.1. Adding a Member

```sql
BEGIN;

UPDATE member_group
SET occupied = occupied + 1
WHERE id = 7
  AND occupied < capacity
RETURNING occupied;

-- Must return exactly one row: slot reserved.
-- If no row returned, ROLLBACK and return group full / not found.

INSERT INTO membership (group_id, user_id, active)
VALUES (7, 202, TRUE);

COMMIT;
```

In PostgreSQL `READ COMMITTED`, when two `UPDATE`s touch `member_group(7)`, one waits for the other and `occupied < capacity` is evaluated against the appropriate version after waiting. If already full, the second `UPDATE` affects **0 rows**.

If `INSERT` fails due to duplicate `(group_id, user_id)` or another error, rolling back reverts the `occupied` increment too. Therefore, **never** swallow a duplicate error and commit, which would inflate the counter without a membership. For idempotent retries, identify the prior request and return its outcome rather than skipping errors via `ON CONFLICT DO NOTHING` after incrementing the counter.

### 6.2. Deactivating a Member

Deactivation must decrement the counter **exactly once**, inside the same transaction:

```sql
BEGIN;

-- Lock group first, matching lock order with add operations.
SELECT id FROM member_group WHERE id = 7 FOR UPDATE;

UPDATE membership
SET active = FALSE
WHERE group_id = 7 AND user_id = 101 AND active = TRUE
RETURNING id;

-- Decrement occupied only if UPDATE returned exactly one row.
UPDATE member_group
SET occupied = occupied - 1
WHERE id = 7 AND occupied > 0;

COMMIT;
```

This also depicts **the branch where one active member exists**; skip decrementing `occupied` if updating `membership` returns 0 rows. If the decrement fails to affect exactly one row, roll back and investigate inconsistent data. A repeated cancellation must not decrement twice.

With **soft deletes**, restoring a membership from `active = FALSE` to `TRUE` must also reserve a slot first; changing `capacity` must respect `occupied`. When moving a member between two groups, decrement and increment inside **one transaction**, locking both groups in deterministic order.

### 6.3. Trade-Offs of Storing a Counter

The benefit is checking the limit without running `COUNT(*)` over a large membership table; all requests for the same group contend on one explicit row. In return, the app assumes responsibility for maintaining the counter across every write path. Direct data edits, migrations, triggers, or background jobs forgetting the counter cause `occupied` to drift from reality.

Schedule periodic reconciliation queries and alerts—**never use reconciliation to replace write-time protection**:

```sql
SELECT g.id, g.occupied,
       COUNT(m.id) AS actual_active_members
FROM member_group AS g
LEFT JOIN membership AS m
  ON m.group_id = g.id AND m.active = TRUE
GROUP BY g.id, g.occupied
HAVING g.occupied <> COUNT(m.id);
```

Run reconciliation over committed data with appropriate consistency expectations; under continuous writes, define snapshot and timing clearly to avoid false alerts.

## 7. Solution C: `SERIALIZABLE` and Full-Transaction Retry

When an invariant is hard to express with a guard row or conditional update, `SERIALIZABLE` isolation lets the DBMS guarantee that **successfully committed** transactions match some serial execution order.

In PostgreSQL, `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI): reads still use MVCC while tracking read–write dependencies that could form non-serializable schedules. Facing dangerous conflict cycles, PostgreSQL can **abort a transaction with SQLSTATE `40001`** to protect correctness.

Applying it to section 2's `study_group` / `group_member` schema:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT capacity FROM study_group WHERE id = 7;
SELECT COUNT(*) AS active_members
FROM group_member
WHERE group_id = 7 AND active = TRUE;

-- If group exists and active_members < capacity,
-- INSERT one member; otherwise ROLLBACK and return business error.
INSERT INTO group_member (group_id, user_id, active)
VALUES (7, 202, TRUE);

COMMIT;
```

Two transactions both seeing one open spot and inserting two different members **cannot both commit to create 3 members** if the schedule is non-serializable and relevant write paths honor the condition. PostgreSQL can reject the second transaction with a serialization error.

You cannot fix this merely by retrying `INSERT`: **you must open a new transaction**, re-read `capacity` and `COUNT(*)`, re-evaluate the condition, and only then decide to insert. Once Transaction A adds the second member, the retrying transaction sees the group is full and rejects per business rules.

Costs to weigh include conflict tracking, rollback/retry overhead, and higher contention when transactions are long or scan wide ranges. Other write paths using weaker isolation or skipping checks must be evaluated separately; you cannot rely on one serializable transaction to protect arbitrary writes from other apps automatically.

**Never equate `REPEATABLE READ` with `SERIALIZABLE`.** In PostgreSQL, `REPEATABLE READ` maintains a snapshot and normally stops concurrent updates to the same row from an older snapshot, yet still permits *write skew* when transactions update different rows after reading a shared condition.

## 8. Solution D: Optimistic Concurrency with Versions

Under moderate contention, a representative row with a `version` column supports **compare-and-set (CAS)**:

```sql
-- Assumes study_group has column version BIGINT NOT NULL DEFAULT 0.
-- App reads version alongside capacity and COUNT inside transaction.
UPDATE study_group
SET version = version + 1
WHERE id = 7 AND version = :expected_version;
-- If affected rows = 0: concurrent change occurred; rollback and retry.
```

After confirming the version has not changed, the app inserts the membership in **the same transaction** and commits. For this protocol to hold, **every transaction altering member sets or capacity must update that same version**, and roll back if CAS fails. If one write path forgets to bump version, stale checks can still "succeed" and exceed the cap.

In PostgreSQL `READ COMMITTED`, competing CAS `UPDATE`s on the same row coordinate via row locks and predicate re-evaluation; the losing transaction must re-read state in a fresh attempt. This fits when conflicts should surface via versions, though it does not fully eliminate row-lock waits and still requires retries.

A JPA **`@Version`** on individual `membership` rows cannot detect conflicts when two transactions insert **two different new memberships**. To use optimistic locking for a set invariant, version the set itself—such as versioning `study_group`.

## 9. Implementing in Java with Proper Transaction Boundaries

The Spring JDBC example below uses **the counter solution** from section 6. Adding a member must increment `occupied` and insert a `membership` row in **one transaction**:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MembershipService {
    private final JdbcTemplate jdbc;

    public MembershipService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public void join(long groupId, long userId) {
        int reserved = jdbc.update(
            """
            UPDATE member_group
            SET occupied = occupied + 1
            WHERE id = ? AND occupied < capacity
            """,
            groupId
        );

        if (reserved != 1) {
            throw new IllegalStateException("Group is full or missing");
        }

        // Has unique index (group_id, user_id) WHERE active = TRUE.
        // INSERT failure rolls back the transaction,
        // reverting the occupied increment too.
        int inserted = jdbc.update(
            """
            INSERT INTO membership (group_id, user_id, active)
            VALUES (?, ?, TRUE)
            """,
            groupId, userId
        );

        if (inserted != 1) {
            throw new IllegalStateException("Membership not inserted");
        }
    }
}
```

Behaviors to verify:

1. `JdbcTemplate` and Spring's transaction manager must share the same managed `DataSource`; both SQL statements must join one transaction.
2. In typical proxy setups, calling `this.join(...)` inside the same class can **bypass the `@Transactional` proxy**. Invoke the service via its Spring-managed bean.
3. Spring rolls back by default on `RuntimeException` or `Error`. For *checked exceptions*, configure `rollbackFor` or equivalent rules—never catch errors and return "success," letting the transaction commit.
4. Unique violations from duplicate member inserts must be classified by exact constraint. Do not report "group full" for every SQL error; others may be duplicate users, lost connections, or foreign-key errors.
5. If **idempotency** is needed, use a durable request key, store processed outcomes, and inspect them on replay. Blindly retrying after connection drops near `COMMIT` can duplicate effects, since the client cannot know whether the prior transaction committed.
6. Never call external APIs or send notifications while holding counter locks assuming a DB rollback will undo them. Use post-commit mechanisms or a *transactional outbox* for reliable event publishing.

With the `SERIALIZABLE` approach, place the retry loop **outside the `@Transactional` method** so each try opens a fresh transaction. On `SQLSTATE 40001`, roll back and retry **the entire** read, check, and write; on "group full," return a business error rather than retrying. Cap attempts, use suitable backoff, and record metrics to spot contention hotspots.

## 10. Common Mistakes Protecting Multi-Row Invariants

| Error-Prone Pattern | Why Insufficient | Purpose-Built Fix |
| --- | --- | --- |
| `SELECT COUNT` then `INSERT` in default transaction | Another transaction can insert between steps. | Lock guard row, conditional counter update, or `SERIALIZABLE` with retries. |
| Locking existing `membership` rows with `FOR UPDATE` | Does not lock future rows; locks nothing when empty. | Lock existing representative group row, or use range-protecting isolation/constraints. |
| Only adding `UNIQUE(group_id, user_id)` | Blocks same user joining twice, does not cap **total distinct users**. | Add total-member enforcement mechanism. |
| Using `CHECK(capacity >= 0)` | Guards only the group row value. | Enforce relationship between `capacity` and member rows via proper transactions. |
| Using Java `synchronized` | Synchronizes only threads sharing one lock in one process; multiple instances still race. | Move coordination to the shared DB/infrastructure. |
| Using `REPEATABLE READ` assuming all invariants hold | Stable snapshot alone does not prevent write skew. | Analyze read/write sets; design shared contention or `SERIALIZABLE`. |
| Keeping a counter yet committing after `INSERT` fails | `occupied` drifts from actual members. | Update counter and membership in one transaction; roll back on error. |
| Retrying only the single failed SQL statement | Previously read business conditions may be stale. | Retry the entire transaction, re-reading conditions. |
| Locking groups in arbitrary order during multi-group transfers | Raises deadlock risk as flows invert lock order. | Lock groups in deterministic `id` order. |

**On locking a `COUNT` query:** PostgreSQL does not let you attach `FOR UPDATE` directly to an aggregate result to "lock the count." Even locking existing matching rows leaves open the arrival of new rows (*phantoms*). That is why you need a representative object or DB-level set/predicate protection.

## 11. Migrations, Reconciliation, Performance, and Security

Introducing a new invariant to a live system takes more than adding SQL. A safe rollout needs:

1. **Audit existing data:** which groups already exceed `capacity`, which memberships duplicate, and do soft-deleted records count toward totals? Define business rules and exception handling before adding constraints.
2. **Unify write paths:** if adding `occupied`, all services, batches, imports, and older app versions must adopt the shared update protocol; plan for overlapping versions during rollout.
3. **Initialize and reconcile counters:** compute from committed data, block or coordinate writes during backfill, and verify discrepancies before trusting `occupied` as authoritative.
4. **Add suitable indexes and constraints:** e.g., foreign keys, unique indexes, partial indexes filtering `active`; measure extra I/O and write overhead. Avoid redundant indexes.
5. **Load test:** measure latency, lock waits, deadlocks, `40001` rates, rollbacks, and throughput when many requests hit one "hot" group. A guard or counter row can bottleneck if thousands of transactions contend on it simultaneously.
6. **Post-deployment monitoring:** categorize errors, configure sensible timeouts, verify invariants via reconciliation queries, and prepare remediation for drifted data. Test backup restore too.

Privilege management also impacts correctness directly: restricting app writes to controlled APIs or stored procedures lowers the risk of rogue write paths bypassing the protocol. Still, authorization, constraints, and transactions must work together: a consistent transaction is not automatically an authorized one.

When data spans **multiple shards** or **independent databases**, locking a guard row on one shard **does not protect** a system-wide aggregate invariant. In that setting, scope invariants per shard, use a coordinator, distributed transactions where appropriate, or eventual consistency workflows with explicit reservation/compensation states. Never assume all DBMSs share identical isolation levels or `SELECT ... FOR UPDATE` behavior.

## 12. Lab Exercise: Group Capacity Under Concurrent Requests

**Context:** group 7 has `capacity = 2`, with one active member. Three more users submit join requests simultaneously. The API may run across multiple Java instances; each request has its own transaction.

**Implementation requirements:**

1. Build the `member_group` and `membership` schema from section 6, including foreign keys, a unique index for active memberships, and `0 <= occupied <= capacity`.
2. Implement `join(groupId, userId)` using `UPDATE ... WHERE occupied < capacity` and `INSERT` inside the same transaction.
3. Implement `leave(groupId, userId)`, locking the group row first; decrement `occupied` only if an active membership actually transitioned to inactive.
4. Run concurrent requests across separate transactions in a test environment; verify success counts and final committed state.
5. Deliberately inject an error during `INSERT membership` after reserving a slot, then verify rollback restores `occupied` to its initial value.

| Test Case | Expected Outcome |
| --- | --- |
| Three different users apply to a group with 1 spot left | Exactly **one** transaction adds a member; `occupied = 2` and active memberships = 2. |
| Same user sends two join requests | At most one active membership; any `occupied` increment rolls back if `INSERT` fails. |
| Member cancels participation twice | First call decrements by 1; second call decrements nothing. |
| Add member then trigger SQL error before commit | Leaves neither a membership row nor an incremented counter from the failed transaction. |
| Reduce `capacity` below `occupied` | Rejected by `CHECK`; over-capacity state never commits. |
| Move member between two groups in one transaction | Both groups' counts update atomically; lock groups in fixed order to curb deadlocks. |

**Self-Assessment Questions**

1. Why does a unique index on `(group_id, user_id)` still allow a group to exceed capacity?
2. Under `READ COMMITTED`, when is `SELECT ... FOR UPDATE` on the group row enough to guard member counting? What condition must other write paths obey?
3. Why does locking only existing `membership` rows fail to stop new members from being added?
4. If a transaction increments `occupied` and `INSERT` hits a duplicate user, how must the app handle it?
5. When is choosing `SERIALIZABLE` better than a counter-row design? Where do retry costs show up?
6. Moving a member between two groups must lock which rows and in what order?
7. If an import script updates memberships without updating the counter, which mechanisms detect the bug and which prevent it?
8. If a client loses connection right at commit time, why can't a retry be treated as a brand-new transaction without checking prior state?

## Key Takeaways

An invariant across multiple records is **a rule over an entire committed dataset**. Transactions and snapshots keep reads/writes consistent internally, yet **read-then-write** across concurrent transactions can still exceed limits, create overlapping records, or violate aggregate rules.

To uphold invariants, state the business rule precisely, identify every write path involved, prefer DB constraints when expressible, or force competing transactions onto **the same representative/counter row**. For complex rules, consider `SERIALIZABLE` and full-transaction retries. Java code must group related operations into one transaction, roll back on failure, handle idempotency, and verify concurrency behavior on a real DBMS.
