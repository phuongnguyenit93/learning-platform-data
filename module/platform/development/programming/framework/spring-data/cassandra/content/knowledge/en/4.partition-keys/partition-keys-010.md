# Immutable keys, changing keys, and moving data across partitions in Cassandra

## 1. The problem: a record needs to move to another group

In **Spring Data Cassandra**, Java applications can access Apache Cassandra via entity mapping, repositories, **CassandraTemplate**, and CQL. Yet when business logic requires **changing the value of part of the primary key**, the approach differs significantly from updating a regular column.

For example, a task management system lists tasks by **assigned team and due date**. Task 42 initially belongs to team A, due March 10. Later, a user moves the task to team B, due March 12. If team and date are in the **partition key**, this changes the data's logical placement. Cassandra provides no "change the partition key of an existing row" command as an in-place update.

Lesson objectives:

1. Distinguish **partition keys**, **clustering keys**, and updatable data columns.
2. Explain why changing a key value requires **writing a row under the new key and removing the row under the old key**.
3. Execute the migration flow in CQL and understand failure modes, retries, concurrency, and consistency.
4. Map composite keys in Spring Data Cassandra without accidentally creating extra rows or leaving stale data behind.
5. Design a lookup path using a **stable identifier** when records must move across partitions repeatedly.

This is core knowledge in the **Keys and Partitioning** chapter, directly tied to query-driven table design, pagination, and performance in a distributed data system.

## 2. What do Cassandra keys determine?

Consider a table dedicated to the query "list tasks of a team on a day":

~~~sql
CREATE TABLE tasks_by_team_day (
    tenant_id uuid,
    team_id uuid,
    due_day date,
    task_id uuid,
    title text,
    state text,
    revision bigint,
    PRIMARY KEY ((tenant_id, team_id, due_day), task_id)
);
~~~

In **`PRIMARY KEY ((tenant_id, team_id, due_day), task_id)`**:

| Component | Role | Consequence when changed |
| --- | --- | --- |
| `tenant_id` | First part of the **composite partition key** | Changing tenant changes partition; may also involve access-control boundaries |
| `team_id` | Second part of the partition key | Reassigning to another team requires writing a row in a new partition |
| `due_day` | Third part of the partition key | Changing the due date also requires writing a row in a new partition |
| `task_id` | **Clustering column**, distinguishing tasks within a partition | Changing this creates a new primary key even if the partition stays the same |
| `title`, `state`, `revision` | Regular columns | Can be updated in place under the current primary key |

Cassandra uses the partition key to compute the token and locate the partition's replica nodes under the data distribution mechanism. The clustering key determines row position/order **within the partition**. All primary key components together uniquely identify a row in **that table**.

A statement updating regular columns:

~~~sql
UPDATE tasks_by_team_day
SET title = ?, state = ?, revision = ?
WHERE tenant_id = ? AND team_id = ? AND due_day = ? AND task_id = ?;
~~~

This is valid CQL when `WHERE` provides the full row key. Conversely, the following attempt is **invalid** because `team_id` is part of the primary key:

~~~sql
-- INVALID STATEMENT ILLUSTRATION: primary-key columns cannot be SET
UPDATE tasks_by_team_day
SET team_id = ?
WHERE tenant_id = ? AND team_id = ? AND due_day = ? AND task_id = ?;
~~~

**Rule:** Cassandra does not support `UPDATE ... SET` or `DELETE` to "modify in place" a primary key component. You must write **a new row with the new key** and delete **the old row with the old key**. Changing a clustering key follows the exact same rule; immutability is not limited to partition keys alone.

> "Immutable key" refers to **the identity of a stored row in Cassandra**. At the business layer, values like assigned team or due date can still change; the application must express those changes through appropriate storage operations.

## 3. Distinguishing key changes from column updates and cluster rebalancing

Three easily confused situations:

| Situation | What happens | Must rewrite row under a new key? |
| --- | --- | --- |
| Editing task `title`, `state` | Mutates data at the same primary key | **No** |
| Changing `team_id` or `due_day` | New primary key, hence new logical access path | **Yes: insert/upsert new key, delete old key** |
| Adding/removing Cassandra nodes shifts token ownership | Cassandra may **stream** data between nodes during topology changes | **Application does not change partition keys** |

**Changing a partition key at the application layer** does not mean issuing a command to move an SSTable from node A to node B. A write with the new key routes to the replicas determined by the new key; deleting the old key is a separate mutation. The two keys may even live on different replicas.

This explains why a **Spring Data repository** has no "rename primary key" equivalent to mutating a Java field: a migration can span multiple partitions, multiple replicas, and intermediate states.

## 4. Basic data migration using CQL

Suppose a task has a fixed `task_id` and must move from:

- **Old key:** `(tenant_id=T, team_id=A, due_day=2026-03-10, task_id=X)`.
- **New key:** `(tenant_id=T, team_id=B, due_day=2026-03-12, task_id=X)`.

Basic workflow:

~~~mermaid
flowchart TD
    A[Read row by old key] --> B[Prepare new key and data to preserve]
    B --> C[INSERT or upsert row at new key]
    C --> D{Write and business verification succeeded?}
    D -->|Uncertain or failed| E[Reconcile state, retry safely]
    E --> C
    D -->|Yes| F[DELETE row at old key]
    F --> G[Verify result and complete]
~~~

### Step 1 — Read the old record by full key

~~~sql
SELECT title, state, revision
FROM tasks_by_team_day
WHERE tenant_id = ? AND team_id = ? AND due_day = ? AND task_id = ?;
~~~

This read targets one exact row in a known partition. Preserve the business values being moved and capture the **data revision** to avoid overwriting newer updates from another thread.

### Step 2 — Write the copy under the new key

~~~sql
INSERT INTO tasks_by_team_day (
    tenant_id, team_id, due_day, task_id, title, state, revision
) VALUES (?, ?, ?, ?, ?, ?, ?);
~~~

The `INSERT` parameters use the **new key**; `task_id` stays unchanged to identify the task at the business layer. Cassandra performs an **upsert**: writing to the same primary key updates the specified columns rather than creating a second row at that key. However, retries must still account for competing writers and timestamp/TTL values.

### Step 3 — Delete the record at the old key

~~~sql
DELETE FROM tasks_by_team_day
WHERE tenant_id = ? AND team_id = ? AND due_day = ? AND task_id = ?;
~~~

The `DELETE` parameters must be the **old key**. Accidentally passing the new key can delete the data just written and leave the old row behind. After this step, Cassandra writes a deletion marker (**tombstone**); data does not necessarily vanish from disk immediately. Compaction and distributed mechanisms handle tombstone lifecycle afterward.

### Step 4 — Verify the outcome

Depending on application requirements, verify that the new-key row is readable, the old-key row no longer appears in the primary read path, and no concurrent update was lost. **Do not rely solely on a single command's HTTP/driver return** when requirements are critical. Use appropriate read/write consistency levels, explicit timeout handling, and reconciliation when outcomes are uncertain.

**Limitation of the basic workflow:** it consists of at least two separate mutations and can fail in the middle. Therefore it serves only to illustrate key mechanics, and is insufficient for production workflows needing concurrency control or automatic recovery.

## 5. Why INSERT followed by DELETE is not an atomic move transaction

A move from partition A to partition B carries no built-in guarantee that "readers observe exactly one row at all times."

| Moment or failure | Observable state | Risk |
| --- | --- | --- |
| Before writing new key | Only the old row exists | Querying the new team misses the task |
| New key written, old key not yet deleted | **Two rows** describing the same task in two partitions | Team/day lists may show duplicates |
| Deleted old before writing new | A window with **no row** in either location | Task temporarily unfindable during move |
| New write times out though some replicas persisted it | Outcome uncertain | Premature retry/delete can corrupt desired state |
| Another writer updates old row mid-move | New copy may miss the recent change | Lost logical update or old data resurfacing |
| Old deleted, but worker crashes before recording completion | New row exists; orchestration may rerun | Must recognize completion instead of causing new side effects |

### Does a logged batch make moving completely safe?

Cassandra supports **batches**. With a logged batch, the batch log helps ensure mutations in the batch are eventually applied across certain failures; however, **batches are not multi-partition transactions with relational-style isolation**. Readers can observe intermediate states across different partitions. Batches also do not solve concurrent business modifications and are not a default performance booster for writes scattered across the cluster.

Therefore, **never claim "using BEGIN BATCH makes partition moves atomic to all readers."** Evaluate whether business rules tolerate temporary duplicates, temporary gaps, or require a stable lookup identifier and dedicated orchestration.

### Lightweight transactions also have bounded scope

**`IF`** conditions in Cassandra execute via **lightweight transactions (LWT)**, useful for guarding conditional updates within a given key/partition scope. For example, an application can update a move-status record only when `revision` still matches the expected value. Yet **an LWT on one partition does not turn an INSERT into a new partition and a DELETE in an old partition into an isolated cross-partition transaction**.

LWTs carry consensus overhead and latency; use them only where genuine concurrency protection is required.

## 6. Designing a stable identifier and location table

A common requirement: **`task_id` must remain constant**, even as the task changes team/day. If every ID lookup required knowing the current `team_id` and `due_day`, clients could barely locate a task after a move.

The practical solution separates:

- **Stable business identity:** `(tenant_id, task_id)`.
- **List-serving placement:** `(tenant_id, team_id, due_day, task_id)` in `tasks_by_team_day`.
- **Lookup table by ID:** stores the latest location and transition state, queried directly by the stable identifier.

Example lookup table:

~~~sql
CREATE TABLE task_location_by_id (
    tenant_id uuid,
    task_id uuid,
    team_id uuid,
    due_day date,
    revision bigint,
    move_state text,
    PRIMARY KEY ((tenant_id, task_id))
);
~~~

The partition key of `task_location_by_id` is the **pair `tenant_id + task_id`**, giving ID-based location lookups a direct access path and avoiding dumping all of a tenant's tasks into one partition. Example:

~~~sql
SELECT team_id, due_day, revision, move_state
FROM task_location_by_id
WHERE tenant_id = ? AND task_id = ?;
~~~

The application can read the location from this table and then query the list table by full key. The two tables maintain **two intentional representations** for two different access patterns, fitting Cassandra's data model. The trade-off is orchestrating updates, reconciliation, and handling state divergence.

### 6.1. Orchestrating a move with state and revision

A design approach worth considering for critical applications:

1. **Assign a move operation ID** (e.g. `move_id`) or use an incrementing revision. Repeated requests for the same operation must be identifiable.
2. **Claim move ownership:** use a conditional update on the `task_location_by_id` row to transition from `ACTIVE` to `MOVING` if `revision` still matches the read value. With LWT, check `[applied]` rather than treating query completion as guaranteed success.
3. **Write the target row** with the same stable ID and expected revision. Ensure retries do not emit unwanted side effects.
4. **Flip the location pointer** to the new key conditionally, only after the target write is confirmed at the required consistency level.
5. **Delete the source row**, reconcile both locations, and mark complete. If interrupted, a worker can resume from persisted state.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Row exists at old location
    ACTIVE --> MOVING: Claim move ownership and record revision
    MOVING --> TARGET_READY: Target row written/verified
    TARGET_READY --> POINTER_UPDATED: Update lookup pointer to new key
    POINTER_UPDATED --> CLEANUP: Delete source row and reconcile
    CLEANUP --> ACTIVE: Complete with new revision
~~~

The diagram depicts **logical business states**; the sample table only includes `move_state` and `revision`, so a real implementation must add storage for `move_id`, source/target keys, processing stage, or an operation log for full recovery. The states in the diagram are not generated automatically by Cassandra.

Example statement guarding the initial claim conditionally:

~~~sql
UPDATE task_location_by_id
SET move_state = 'MOVING'
WHERE tenant_id = ? AND task_id = ?
IF move_state = 'ACTIVE' AND revision = ?;
~~~

This statement operates within the **stable partition of the location row**, preventing two threads from simultaneously claiming the move at the conditional update point. To protect the full lifecycle, the system also needs lease/timeout recovery strategies, writer coordination on the task, and differentiation between retries of the same operation and new requests.

### 6.2. Consistency between the ID table and the list table

During the transition window, the old team's list and new team's list may momentarily diverge. Several design choices exist:

- **Accept eventual consistency** on list screens, letting the cleanup flow remove the old row.
- **Verify via the stable identifier** on critical operations: read current location state and check revision before executing business logic.
- **Use a resilient event stream or outbox** to update projections and run periodic reconciliation.
- **Reconsider the storage engine** if the product strictly demands atomic cross-partition moves and instantaneous multi-partition queries; never promise guarantees Cassandra does not provide.

This is a problem of **defining behavior for intermediate states**, not simply appending a DELETE statement.

## 7. Connecting to Spring Data Cassandra: entity and repository

One way to model a composite key in Spring Data Cassandra is with **`@PrimaryKeyClass`** and **`@PrimaryKeyColumn`**. Illustrative mapping structure:

~~~java
@PrimaryKeyClass
public class TaskByTeamDayKey implements java.io.Serializable {
    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0, type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "team_id", ordinal = 1, type = PrimaryKeyType.PARTITIONED)
    private UUID teamId;

    @PrimaryKeyColumn(
        name = "due_day", ordinal = 2, type = PrimaryKeyType.PARTITIONED)
    private LocalDate dueDay;

    @PrimaryKeyColumn(
        name = "task_id", ordinal = 3, type = PrimaryKeyType.CLUSTERED)
    private UUID taskId;

    // Constructors, getters/setters, equals(), and hashCode().
}

@Table("tasks_by_team_day")
public class TaskByTeamDay {
    @PrimaryKey
    private TaskByTeamDayKey key;

    @Column("title")
    private String title;

    @Column("state")
    private String state;

    @Column("revision")
    private Long revision;

    // Constructors, getters/setters, and business methods.
}
~~~

These annotations show the **mapping idea**; add imports, constructors, methods, and verify compatibility with your Spring Data Cassandra version. Ensure the key's `equals/hashCode` reflects all identity components.

Repository:

~~~java
public interface TaskByTeamDayRepository
        extends CassandraRepository<TaskByTeamDay, TaskByTeamDayKey> {
}
~~~

Assuming `oldKey`, `newKey`, and data state have been accurately determined, high-level illustration of the two mutations:

~~~java
TaskByTeamDay source = repository.findById(oldKey)
    .orElseThrow(() -> new IllegalStateException("Task not found"));

TaskByTeamDay copy = copyWithNewKey(source, newKey);
repository.save(copy);        // INSERT/upsert at new primary key
repository.deleteById(oldKey); // Delete row at old primary key
~~~

**This snippet only illustrates the mechanism**, not a production-safe migration workflow: it lacks concurrency control, timeout ambiguity handling, replica checks, and crash recovery. More importantly, **do not mutate `source.getKey().setTeamId(...)` and expect Cassandra to move the row and delete the old one automatically**. Saving with a new key is a mutation to a different row identity.

When you need finer control over queries, consistency, TTL, or specialized CQL conditions, use **CassandraTemplate** or the Java driver. Every access layer must still respect primary key immutability and cross-partition transaction limits.

## 8. Factors often overlooked when moving partitions

### 8.1. Race conditions and lost updates

While a worker moves a task, a user may update `state` or `title` at the old location. If the worker copies a stale snapshot to the new location and deletes the source, the recent update can be lost. Solutions typically require:

- A coordination point with clear revision/ownership per task.
- Writers checking the `MOVING` state and redirecting or temporarily rejecting conflicting edits.
- An idempotent workflow capable of resuming after crashes, plus reconciliation across secondary projections.

**Cassandra write timestamps and last-write-wins do not replace business-level version control.** Two different keys are two separate rows and do not conflict with each other on primary key.

### 8.2. TTL and data expiration

If source data has a **TTL**, performing a fresh INSERT without preserving TTL can make the new copy outlive the retention target. TTL in Cassandra can apply per column and per write; remaining lifetime does not equal the original TTL. To preserve data lifetime, compute expiration from an **absolute deadline** at the application layer and derive the remaining TTL for the target row, while handling records that expire mid-move.

You can inspect current TTL on regular columns in CQL:

~~~sql
SELECT TTL(title), TTL(state)
FROM tasks_by_team_day
WHERE tenant_id = ? AND team_id = ? AND due_day = ? AND task_id = ?;
~~~

Never assume all columns share the same TTL, or that every column has a TTL. Deleting old rows and expiring data both create **tombstones**, increasing read/compaction cost if moves occur at high frequency.

### 8.3. Consistency, timeouts, and retries

With replicated data, the consistency level confirming a mutation affects whether subsequent reads observe the result. Choose consistency levels based on replication factor and business needs; for example, in one datacenter with RF = 3, `LOCAL_QUORUM` typically requires responses from two replicas for that operation.

Crucially, **WriteTimeout does not prove a mutation was not applied**. When retrying a move step, identify the exact task/key/revision and ensure repeated execution causes no duplicate side effects. For multi-step workflows, persist progress durably; never blindly retry the whole sequence.

### 8.4. Partition design, paging, and system load

If `tasks_by_team_day` uses `(tenant_id, team_id, due_day)`, measure task counts per partition and watch for **hot partitions** on large teams or peak dates. Moving many tasks at once generates read/write load and tombstones; batch and rate-limit migrations.

For team/day task list screens, Cassandra pagination relies on **paging state**. When rows are actively moving between partitions, two paged queries taken at different instants do not form a global consistent snapshot. If the UI must prevent duplicate items, deduplicate by **`(tenant_id, task_id)`** at an appropriate layer and provide a refresh strategy when placements change.

### 8.5. Is changing partition keys the answer to every new query?

No. If a task must be searched in many ways—by creator, assigned team, status, due date—do not force one table to serve every query via `ALLOW FILTERING` or constantly "moving rows" around to fit the active filter. Cassandra favors **tables tailored to each access pattern**, accepting intentional data duplication and organizing synchronization at the application layer.

## 9. Hands-on practice: changing team and due date

**Goal:** from a task under an old key, create the task under a new key, verify the outcome, and identify distributed risks.

### Part A — Observing key behavior

1. Create the `tasks_by_team_day` table in a test keyspace.
2. Insert a task with `tenant_id`, `team_id=A`, `due_day=2026-03-10`, and `task_id=X`.
3. Run an UPDATE changing only `title`; verify the row is still read using the **old key**.
4. Explain why `team_id` cannot be placed in the `SET` clause of an UPDATE.
5. Run an INSERT with `team_id=B` and `due_day=2026-03-12`, keeping `task_id=X`. Query both old and new keys: at this point **two rows** can be observed.
6. Run a DELETE with the **old key**, then query both locations to verify.

### Part B — Simulating step-by-step failures

| Simulated stop point | Question to answer |
| --- | --- |
| Before target INSERT | Where is the task found? |
| After target INSERT, before source DELETE | Can two list screens both show the task? |
| After source DELETE | If the worker restarts and resumes, how does it know which step to continue from? |
| Target INSERT times out | Is it safe to delete the source immediately just because a timeout occurred? |
| Another writer updates the source concurrently | How do you detect and avoid overwriting the newer version? |

### Part C — Designing a production flow on paper

Sketch `task_location_by_id` as a stable lookup point. Trace the states `ACTIVE` → `MOVING` → flipping the pointer to the new key → cleanup; pinpoint where **LWT** is needed, where **safe retries** apply, what state must be persisted for crash recovery, and the policy when lists temporarily duplicate entries.

**Completion criteria:** learners can not only execute INSERT/DELETE, but also explain why key changes require row creation/deletion, identify intermediate states, and propose recovery strategies for specific failures.

## 10. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`team_id` is a Java field; just set it and save and Cassandra moves the partition." | Saving with a new key writes a different row; the old-key row is not deleted automatically |
| "Only the partition key is immutable; clustering keys can be updated directly." | Every primary key component identifies the row and cannot be mutated via `SET` |
| "INSERT followed by DELETE is always atomic." | Two mutations across partitions can produce temporary duplicates or gaps |
| "A logged batch lets every reader see moved data simultaneously." | Batches do not provide cross-partition isolation like relational transactions |
| "LWT makes multiple tables change simultaneously." | LWT conditions are scoped and do not turn multiple partitions into a global atomic transaction |
| "WriteTimeout means nothing was definitely written." | The mutation may have reached some replicas; reconcile before acting further |
| "Deleting a row frees disk space immediately." | DELETE writes a tombstone; physical reclamation depends on storage/compaction |
| "The same Task ID in two partitions is the same Cassandra row." | Two distinct primary keys are two rows, even when representing the same business entity |
| "Changing the key solves every query requirement." | Tables must be designed per access pattern, potentially requiring multiple tables and lookup paths |

## 11. Self-check

1. With `PRIMARY KEY ((tenant_id, team_id, due_day), task_id)`, which columns determine the partition and which column is the clustering key?
2. Why is changing `state` different from changing `team_id`? What happens if `task_id` changes without changing partition fields?
3. Why can two writes with the same `task_id` but different `team_id` create two rows?
4. Explain the INSERT/DELETE ordering and two points where the application can lose observable consistency.
5. In a migration workflow, when is retrying safe? Why are idempotency and revisions needed?
6. Why don't logged batches and LWTs automatically solve atomic updates across two partitions?
7. How does `task_location_by_id` help look up tasks by stable ID? What extra synchronization obligation does it add?
8. If data has a TTL, what happens when rewriting to a new partition using the default TTL?
9. How do tombstones, hot partitions, and high-volume row moves affect performance?
10. Repositories and `CassandraTemplate` differ in API, yet can either bypass Cassandra's primary key rules?

**Takeaway:** a Cassandra row's primary key is its immutable identifier. Changing a partition key or clustering key means **creating a row under the new key and removing the old row**, while designing for intermediate states, concurrency, and retries. That is the bridge between Spring Data Cassandra mappings and the real-world guarantees of a distributed data model.
