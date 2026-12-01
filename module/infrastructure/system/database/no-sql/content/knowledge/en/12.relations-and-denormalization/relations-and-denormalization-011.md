# The Cost of Changing Relationships or Moving Data Between Groups

## 1. Why Can a Relationship Change Be Very Expensive?

In NoSQL databases, data is typically organized around **the queries the application runs most often**. To read a project's tasks quickly, you might place the project ID in the partition key, embed tasks inside the project document, or maintain a dedicated per-project read table. These choices make reads convenient, yet create trade-offs when relationships change.

Suppose a task-management platform has:

~~~text
Project A
  ├── Task 17: "Write NoSQL lesson"
  ├── Task 18: "Review lesson"
  └── Task 19: "Publish"

Project B
  ├── Task 31: "Design API"
  └── Task 32: "Write tests"
~~~

A manager wants to move **Task 17** from Project A to Project B while keeping its ID, assignee, content, and history unchanged. Business-wise, that is a single change:

~~~text
Before: Task 17 belongs to Project A
After:  Task 17 belongs to Project B
~~~

Yet storage-wise, the system may have to:

1. Update state on the source record.
2. Remove Task 17 from Project A's list.
3. Add Task 17 to Project B's list.
4. Update indexes or move the record to a new partition.
5. Update counters and read projections used by APIs.
6. Invalidate caches for both projects.
7. Emit events, write audit logs, and handle retries.
8. Protect consistency if a step fails mid-way.

Therefore, **the cost of changing a relationship** is not merely the bytes modified in one attribute. It encompasses **read, write, routing, storage, consistency, operational, and recovery costs**.

This lesson explains why different relationship representations lead to different move costs, how to calculate trade-offs, and how to structure a safe group-move operation.

## 2. Terminology and Scope

| Term | Meaning |
|---|---|
| **Relationship mutation** | Creating, deleting, or changing a relationship between entities |
| **Reparenting** | Moving a child object from an old parent/group to a new parent/group |
| **Rekeying** | Moving data to a different identity/location key |
| **Repartitioning** | Data moving to a different partition because the partition key changed |
| **Denormalization** | Intentionally storing copies to optimize certain read operations |
| **Read model / projection** | A view organized around a defined query pattern |
| **Source of truth** | The authoritative data source when copies disagree |
| **Write amplification** | One business change generating multiple writes or I/O operations |
| **Idempotency** | Re-executing the same request without causing duplicate wrong business effects |
| **Consistency window** | The interval during which copies may not yet reflect the same state |

We use examples from **MongoDB, Cassandra, DynamoDB, and Neo4j** for comparison. Never assume one product's transaction guarantees, key updates, or write costs apply to another.

### 2.1. Changing a Relationship Does Not Necessarily Change the Entity

For example, a `User FOLLOWS User` relationship is deleted while both Users remain. A learner leaves Group A while learning history stays intact. A Task moves Projects while `taskId` remains unchanged.

This suggests an important design principle: **entity identity and relationship identity/address must be separated**. If Task's ID always embeds Project A, moving Projects can force updates to every path or reference relying on the old ID.

## 3. The Same 1:N Relationship Can Be Stored in Many Ways

### 3.1. Option A — Task Stores Project ID as an Attribute

~~~json
{
  "_id": "task-17",
  "title": "Write NoSQL lesson",
  "projectId": "project-A",
  "status": "IN_PROGRESS",
  "version": 4
}
~~~

If `_id` is an immutable key and `projectId` is an ordinary field, moving to B at the data-model level edits `projectId`. If an index exists on that field, the DBMS must maintain it. If `projectId` is part of a shard key, update behavior and physical data movement depend on the DBMS, version, and configuration.

### 3.2. Option B — Embed Tasks Inside the Project Document

~~~json
{
  "_id": "project-A",
  "name": "Project A",
  "tasks": [
    { "taskId": "task-17", "title": "Write NoSQL lesson" },
    { "taskId": "task-18", "title": "Review lesson" }
  ]
}
~~~

Moving Task 17 requires **removing it from A's array and adding it to B's array**. That updates at least two documents if Project A and B are stored separately. An atomic write on document A does not make editing document B atomic too.

When a Project holds hundreds of thousands of Tasks, embedded arrays also risk oversized documents, write contention, and awkward pagination. For child objects that frequently switch groups, embedding all children in the parent fits poorly.

### 3.3. Option C — Task Key Embeds the Group ID

~~~text
PK = PROJECT#A
SK = TASK#17
~~~

Moving to B:

~~~text
PK = PROJECT#B
SK = TASK#17
~~~

In engines that disallow mutating primary keys in place, this usually means **putting the record under the new key and deleting the record under the old key**. Data may also route to a different partition/shard.

### 3.4. Option D — Relationship as an Independent Record

~~~json
{
  "_id": "relation-task17-projectA",
  "taskId": "task-17",
  "projectId": "project-A",
  "relationshipType": "IN_PROJECT",
  "since": "2026-11-14T08:00:00Z"
}
~~~

When relationships have independent IDs and metadata, you can update or replace the link record while keeping Task and Project untouched. However, the application must ensure two active links do not coexist if business rules state each Task belongs to at most one Project.

### 3.5. Option E — Relationship as a Graph Edge

~~~text
(Task 17)-[:IN_PROJECT]->(Project A)
~~~

Moving groups means deleting the old edge and creating a new edge. The Task node keeps its ID and payload untouched. Graph DBMS transactions can swap both edges together within supported bounds, while the system still needs business constraints, cache invalidation, and auditing.

### 3.6. Comparison Matrix

| Representation | Work When Moving A → B | Notable Risks |
|---|---|---|
| Task has `projectId` | One source update, plus related indexes | Version contention, shard keys, caches |
| Project has `tasks[]` | Remove item from A, add item to B | Two documents and large arrays |
| Primary key includes Project | Create record with key B, delete key A | Rekeying and intermediate states |
| Relationship collection | Update/replace link | Uniqueness constraints, orphaned links |
| Project-keyed read model | Delete projection A, insert projection B | Lagging data, out-of-order events |
| Graph edge | Delete edge A, create edge B | Multiple active edges, auditing, permissions |

**Business cardinality alone is insufficient to dictate storage layout.** A 1:N relationship can still be stored via references, embedded arrays, partition keys, or edges.

## 4. Classifying Relationship Mutation Operations

### 4.1. Creating a Link

For example, a Student enrolls in a Course. When `Enrollment` is stored separately, one record is created; when both Student and Course hold ID arrays, both sides may need updates.

### 4.2. Deleting a Link

For example, User A unfollows B. Deleting a `FOLLOWS` relationship does not delete User A or B. If follow/unfollow history is needed, keep events or relationship statuses instead of erasing every trace.

### 4.3. Changing a Link's Target

For example, moving Task A → B or reassigning a manager from group X to group Y. Business rules must specify whether Task belongs to strictly one parent or can belong to multiple simultaneously.

### 4.4. Mutating an Attribute Used as a Grouping Key

An order changes `PENDING → PAID`. If status is a regular field, this is a normal update. If status is embedded in a partition key or dedicated read table, changing status moves data between two groups.

### 4.5. Bulk Moves

For example, merging Project A into Project B and moving 500,000 Tasks. Rather than one simple transaction, the system needs batches, checkpoints, backfills, capturing live edits, reconciliation, and cutover.

Never assume all of the above reduce to a `setParentId(newId)` function; complexity depends on storage layout and business invariants.

## 5. Types of Costs to Measure

### 5.1. Write Cost

One source Task and three projections might be structured as:

~~~text
Task source
  ├── tasks_by_project
  ├── tasks_by_assignee
  └── tasks_by_status
~~~

Moving a Task from A to B may require:

1. Update Task source.
2. Delete entry in `tasks_by_project(A)`.
3. Put entry in `tasks_by_project(B)`.
4. Update `tasks_by_assignee` if that projection copies `projectId`.
5. Update `tasks_by_status` if that projection also holds `projectId`.
6. Adjust counters for A and B.
7. Invalidate caches and emit events/audits.

Which steps are actually needed depends on **which fields are duplicated in each read model**. Application-level write amplification differs from internal I/O caused by indexes, replication, and compaction.

### 5.2. Read Cost

If Tasks are stored only by `taskId`, querying "Tasks in Project A" needs a suitable index or filter. A read table keyed by `projectId` accelerates group reads, yet must update whenever Project changes.

This is the trade-off:

~~~text
Fewer copies
  -> simpler writes/moves
  -> some queries require more reads/indexes/assembly

Query-driven projections
  -> convenient group reads
  -> moves must update multiple locations with sync cost
~~~

### 5.3. Storage Cost

Copy-before-delete temporarily stores a Task in both group A and group B. Migrations may also hold parallel old/new datasets, indexes, event logs, rollback copies, and backups. Moving hundreds of millions of records makes temporary storage a real constraint.

### 5.4. Consistency Cost

When the source already assigns Task to B while projections have not caught up:

~~~text
Task source          -> project-B
tasks_by_project(A)  -> still lists Task 17
tasks_by_project(B)  -> does not yet list Task 17
~~~

This is a **stale** state. If the application permits eventual consistency, specify how stale and for how long, when to read the source, how to observe lag, and how to repair projections that fall behind.

### 5.5. Operational Cost

Includes retries, drift investigation, index/read-model rebuilds, migrations, permission checks during moves, monitoring, overload handling, and rollback procedures. Complexity should not be dismissed vaguely without detailing concrete failure modes.

---

## 6. One-to-One: Transferring Ownership

Suppose a User has at most one `Preferences` or personal `Profile`:

~~~text
User A -> Profile P
User B -> no Profile yet
~~~

When transferring Profile P to User B:

- Does B already have a Profile?
- Does Profile have a lifecycle independent of User A?
- Where is "at most one Profile per User" enforced?
- Is Profile's ID derived from `userId`?
- How do access permissions change before and after transfer?

If Profile uses `_id = user-A`, transferring ownership may require **rekeying**; you cannot update an ordinary field while keeping a primary key matching the old owner. If Profile has its own ID and `ownerUserId` has a unique index, you can update the owner field—while handling uniqueness and conflicts if two requests transfer simultaneously.

**A unique constraint guarantees at most one record per constrained key; it does not guarantee the referenced User exists or that Profile is deleted alongside User.**

## 7. One-to-Many: The Cost of Moving Children

For `Course → Lesson` or `Project → Task`, distinguish:

- Children small and **never** changing parents: embedding is often convenient.
- Children long, with independent lifecycles or frequent reparenting: ID referencing is usually more flexible.
- Huge child counts mostly read by parent: parent-keyed partitioning works, provided rekey cost is budgeted.
- Children queried along many dimensions: use secondary indexes/read tables with sync mechanisms.

For instance, a lesson moves from Course A to B. If Course embeds full lesson content, the system must edit two large documents. If Lesson is a separate document holding `courseId`, usually only one source document and its indexes update. If Lesson's key embeds Course, keys must be rekeyed or copied.

### 7.1. Moving Groups and Ordering Within a Group

Moving a Task to Project B often requires determining a new `position`. If `position` is a clustering key or primary key component, changing positions also becomes a rekey.

If a project orders Tasks by:

~~~text
Task 31: position = 1
Task 32: position = 2
Task 17: position = 3
~~~

dragging Task 17 to the top may force many Tasks to change `position`. Alternatively, spacing positions (`100, 200, 300`) delays renumbering, though repeated inserts eventually need rebalancing, contention handling, and order maintenance.

Thus, even **reordering within the same group** can incur multi-record update costs.

## 8. Many-to-Many: Updating Bidirectional Links

Suppose Users join Groups via `Membership`:

~~~json
{
  "_id": "membership-9001",
  "userId": "user-101",
  "groupId": "group-A",
  "role": "MEMBER",
  "status": "ACTIVE",
  "joinedAt": "2026-11-14T08:00:00Z"
}
~~~

An N:M relationship can be stored via:

- Two ID arrays on User and Group.
- A `Membership` collection as the link source.
- Two directional read tables `groups_by_user` and `users_by_group`.
- Graph edges `MEMBER_OF`.

When a User switches Groups:

- Both ID arrays must stay synced if both sides store lists.
- `Membership` may update `groupId` or create a new relationship, depending on history policy.
- `users_by_group` must delete from A and insert into B.
- `groups_by_user` may need its entry updated.
- Group-move history must be preserved if required by business rules.

If `Membership` has metadata and its own lifecycle, an **association document** is usually cleaner than two symmetric ID arrays—though a separate collection requires bidirectional indexes and orphan checks.

### 8.1. At Most One Active Group vs. Multi-Group History

Business rules may state a User belongs to **one current Group**, while having belonged to many Groups previously.

A clear structure:

~~~text
User.currentGroupId     -> active group
GroupMoveEvent          -> history A -> B -> C
users_by_group          -> projection of active members
~~~

If storing all historical Memberships as status-tagged records, enforce "at most one ACTIVE" separately instead of mechanically placing a unique index across all `(groupId, userId)` pairs.

---

## 9. MongoDB: Changing a Relationship Field on One Document

Consider source Task:

~~~json
{
  "_id": "task-17",
  "title": "Write NoSQL lesson",
  "projectId": "project-A",
  "status": "IN_PROGRESS",
  "version": 4
}
~~~

### 9.1. Index for Listing by Project

~~~javascript
db.tasks.createIndex({
  projectId: 1,
  updatedAt: -1,
  _id: -1
});
~~~

Query:

~~~javascript
db.tasks.find(
  { projectId: "project-A" },
  { title: 1, status: 1, projectId: 1, updatedAt: 1 }
).sort({ updatedAt: -1, _id: -1 }).limit(30);
~~~

Changing Project forces updating the `projectId` index. That cost sits on the write path even if the application issues only one command.

### 9.2. Conditional Update

~~~javascript
const result = db.tasks.updateOne(
  {
    _id: "task-17",
    projectId: "project-A",
    version: 4
  },
  {
    $set: {
      projectId: "project-B",
      updatedAt: new Date()
    },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 0) {
  // Task may have already moved, version changed,
  // or this is a retry of a completed move.
  // Re-read state or look up requestId.
}
~~~

Filtering on `projectId` and `version` detects concurrent edits. Yet if the first request succeeded and its response was lost, retrying with the old version also returns `matchedCount = 0`. **Never interpret every zero match as a failed initial attempt.**

### 9.3. One Logical Update Can Become Physical Movement

If the collection is sharded by `projectId`, mutating the shard key carries version- and configuration-dependent rules and costs in MongoDB. Never assume a simple update runs identically across every cluster or avoids shard-migration overhead.

Keeping `taskId` as an immutable business ID prevents breaking references, while you still must consider how the DBMS stores and routes documents.

### 9.4. When Tasks Are Embedded in Project

Suppose:

~~~json
{
  "_id": "project-A",
  "tasks": [
    { "taskId": "task-17", "title": "Write NoSQL lesson" },
    { "taskId": "task-18", "title": "Review lesson" }
  ]
}
~~~

Reparenting requires removing from A and appending to B. If both updates run independently, a failure mid-way leaves Task in **both Projects** or temporarily **neither Project**.

If both documents lie within a supported MongoDB transaction scope and the move must be atomic, a multi-document transaction can be used. Transactions carry overhead and limits; never wrap moving millions of Tasks in one long transaction.

### 9.5. Transaction Example Across Source and Projection

Suppose `tasks` is the source and `task_project_feed` is a projection. Illustrative example using the Node.js MongoDB driver:

~~~javascript
const session = client.startSession();

try {
  await session.withTransaction(async () => {
    const db = client.db("learning");
    const tasks = db.collection("tasks");
    const feed = db.collection("task_project_feed");

    const update = await tasks.updateOne(
      {
        _id: "task-17",
        projectId: "project-A",
        version: 4
      },
      {
        $set: { projectId: "project-B", updatedAt: new Date() },
        $inc: { version: 1 }
      },
      { session }
    );

    if (update.matchedCount !== 1) {
      throw new Error("TASK_STATE_CHANGED");
    }

    await feed.deleteOne(
      { _id: "project-A#task-17" },
      { session }
    );

    await feed.updateOne(
      { _id: "project-B#task-17" },
      {
        $set: {
          projectId: "project-B",
          taskId: "task-17",
          title: "Write NoSQL lesson"
        }
      },
      { upsert: true, session }
    );
  });
} finally {
  await session.endSession();
}
~~~

**Limitations of this example:**

- Models only a single small move; the real environment must support transactions with appropriate configuration.
- The driver may retry the transaction callback on transient errors. Never place non-rollbackable external side effects—like sending emails—inside the callback.
- Omits idempotency keys, authorization, ambiguous-commit retries, and full projection attributes.
- MongoDB transactions do not cover message brokers, caches, or external services.
- When source and projection live in independent systems, use a cross-system protocol instead of a local transaction.

**A suitable transaction ensures writes inside its boundary commit or roll back together; it does not instantly synchronize systems outside the transaction.**

---

## 10. Cassandra: Changing a Partition Key Usually Means Copy-and-Delete

In wide-column Cassandra, the partition key determines the logical partition. Example read table:

~~~sql
CREATE TABLE tasks_by_project (
    project_id text,
    task_id text,
    title text,
    status text,
    updated_at timestamp,
    PRIMARY KEY ((project_id), task_id)
);
~~~

Old key:

~~~text
(project_id = project-A, task_id = task-17)
~~~

To move to B, you need a record with the new key:

~~~text
(project_id = project-B, task_id = task-17)
~~~

### 10.1. Cannot `UPDATE` a Primary Key Like a Regular Column

CQL primary keys cannot be updated in place like normal columns. Logically, you need:

~~~sql
INSERT INTO tasks_by_project (
    project_id, task_id, title, status, updated_at
) VALUES (
    'project-B', 'task-17',
    'Write NoSQL lesson', 'IN_PROGRESS',
    '2026-11-14T08:20:00Z'
);
~~~

~~~sql
DELETE FROM tasks_by_project
WHERE project_id = 'project-A'
  AND task_id = 'task-17';
~~~

`INSERT` writes to the new partition; `DELETE` removes the record from the old partition. If the two partitions sit on different replica sets, this spans different storage nodes as well.

### 10.2. Both Execution Orders Have an Intermediate Window

**Insert B first, delete A second:**

~~~text
In between:
  Project A still has Task 17
  Project B already has Task 17
~~~

**Delete A first, insert B second:**

~~~text
In between:
  Project A lacks Task 17
  Project B does not yet have Task 17
~~~

Neither order guarantees readers always see Task 17 in strictly one group when both commands run independently with latency and failure risks.

### 10.3. `BATCH` Is Not a General SQL Transaction

You could write:

~~~sql
BEGIN BATCH
  INSERT INTO tasks_by_project (
      project_id, task_id, title, status, updated_at
  ) VALUES (
      'project-B', 'task-17',
      'Write NoSQL lesson', 'IN_PROGRESS',
      '2026-11-14T08:20:00Z'
  );
  DELETE FROM tasks_by_project
  WHERE project_id = 'project-A'
    AND task_id = 'task-17';
APPLY BATCH;
~~~

However, Cassandra `BATCH` has specific atomicity/durability traits and limits; it is **not equivalent to a SQL transaction with strong isolation across multi-partition operations**. Multi-partition batches also carry coordinator overhead—they are not a throughput trick for bundling arbitrary writes.

Never assume all readers observe the move atomically across two partitions. Design around the consistency levels and actual guarantees of your Cassandra setup.

### 10.4. Separating Task Source by ID From Project Read Table

One model:

~~~sql
CREATE TABLE task_by_id (
    task_id text PRIMARY KEY,
    project_id text,
    title text,
    status text,
    version bigint,
    updated_at timestamp
);
~~~

~~~sql
CREATE TABLE tasks_by_project (
    project_id text,
    task_id text,
    title text,
    status text,
    updated_at timestamp,
    PRIMARY KEY ((project_id), task_id)
);
~~~

Here `task_by_id` serves as the authoritative source under application contract; `tasks_by_project` is an API projection. On a move, update the source and adjust the projection. If the projection lags, the source remains authoritative for reconciliation.

Trade-off: data is duplicated and needs retry/sync mechanisms, with no automatic cross-table transaction.

### 10.5. Tombstones and Frequently Moving Data

In Cassandra, `DELETE` creates tombstones in the storage engine; physical removal happens only after compaction/repair conditions are met. Repeatedly moving items across groups accumulates tombstones, hurting storage and read latency when queries scan past deleted data.

For frequently changing relationships, measure tombstones, compaction, repairs, and p95/p99 latency rather than benchmarking a lone `INSERT`.

---

## 11. DynamoDB: Primary Keys Are Not Arbitrarily Editable Attributes

Suppose an item has:

~~~text
PK = PROJECT#A
SK = TASK#17
~~~

After moving Task to B, the key must be:

~~~text
PK = PROJECT#B
SK = TASK#17
~~~

DynamoDB cannot use `UpdateItem` to change an item's primary key to another key. Model-wise, you must create an item under the new key and delete the old-key item.

### 11.1. Use Transactions Within Supported Scope

Consider `TransactWriteItems` containing:

- `Put` item in B with a condition preventing accidental overwrites.
- `Delete` item in A with a condition confirming expected version state.

DynamoDB transactions limit item counts, payload sizes, and supported scopes. Consult service documentation for your account, region, and workload. Moving millions of items is not a single transaction.

### 11.2. Keeping the Source Keyed by Task ID

Another design:

~~~json
{
  "PK": "TASK#17",
  "SK": "META",
  "taskId": "task-17",
  "projectId": "project-A",
  "title": "Write NoSQL lesson",
  "version": 4
}
~~~

If using a GSI on `projectId` to query group lists, updating `projectId` on the source item does not change source `PK` or `SK`. Still, the GSI must be maintained and has **its own read consistency characteristics**; never assume querying the GSI immediately after updating always sees Task in B.

### 11.3. DynamoDB Trade-Offs

| Design | Move | Read by Project | Trade-off |
|---|---|---|---|
| Base item keyed by Project | Put B + delete A | Direct PK `Query` | Rekeying, transactions/conditions |
| Base item keyed by Task + Project GSI | Attribute update | Query GSI | Index cost and eventual consistency |
| Source item + manual index items | Update source + swap A/B index | Query manual index | Sync, retries, and reconciliation |

Which pattern fits depends on move frequency, read-your-writes needs, write budget, and Project-query capacity.

---

## 12. Neo4j: Swap Edges, Keep Nodes Intact

In a property graph:

~~~text
(Task 17)-[:IN_PROJECT]->(Project A)
~~~

Moving groups replaces the old edge with a new edge while the Task node keeps its identity.

### 12.1. Create Test Data

~~~cypher
CREATE CONSTRAINT task_id_unique IF NOT EXISTS
FOR (t:Task)
REQUIRE t.taskId IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT project_id_unique IF NOT EXISTS
FOR (p:Project)
REQUIRE p.projectId IS UNIQUE;
~~~

~~~cypher
MERGE (a:Project {projectId: 'project-A'})
SET a.name = 'Project A';

MERGE (b:Project {projectId: 'project-B'})
SET b.name = 'Project B';

MERGE (t:Task {taskId: 'task-17'})
SET t.title = 'Write NoSQL lesson';

MATCH (t:Task {taskId: 'task-17'})
MATCH (a:Project {projectId: 'project-A'})
MERGE (t)-[:IN_PROJECT]->(a);
~~~

### 12.2. Move in One Statement

~~~cypher
MATCH (t:Task {taskId: 'task-17'})
      -[oldRel:IN_PROJECT]->
      (old:Project {projectId: 'project-A'})
MATCH (target:Project {projectId: 'project-B'})
DELETE oldRel
CREATE (t)-[:IN_PROJECT]->(target);
~~~

In Neo4j, writes inside one transaction commit or roll back under the DBMS contract. Still, this query only matches the old `Task -> Project A` edge; it **does not guarantee the entire graph lacks another `IN_PROJECT` edge** if prior data was dirty or concurrent writers raced.

If business rules dictate one Task belongs to exactly one Project, add appropriate concurrency controls and constraints at the transaction/application layer.

### 12.3. Retaining Relationship History

If you need to know which Projects a Task belonged to, deleting the old edge erases history. You can use:

~~~text
(Task)-[:CURRENT_PROJECT]->(Project B)
(Task)-[:WAS_IN {from: t0, to: t1}]->(Project A)
~~~

or store an independent `TaskMoveEvent`. **Graph edges make moves intuitive to express, yet do not eliminate auditing, authorization, caching, or external synchronization.**

---

## 13. Three Consistency Levels During a Group Move

### 13.1. Authoritative Source Has Changed

Source Task:

~~~json
{
  "_id": "task-17",
  "projectId": "project-B",
  "version": 5
}
~~~

Reading the source with suitable consistency confirms the new state. Yet APIs reading group lists via GSIs or async read models may still see stale data.

### 13.2. Projections Update Asynchronously

Source emits event:

~~~json
{
  "eventId": "move-9001",
  "taskId": "task-17",
  "fromProjectId": "project-A",
  "toProjectId": "project-B",
  "taskVersion": 5,
  "occurredAt": "2026-11-14T08:20:00Z"
}
~~~

Worker processes:

~~~text
Remove Task 17 from A
Add Task 17 to B
Record applied version 5
~~~

In the interim, projection-reading APIs need a clear policy for stale data.

### 13.3. Read-Your-Writes

A user who just moved a Task to B may demand **seeing the move immediately**. Options:

- Return the updated Task from source; client updates UI locally.
- Client temporarily reads source by Task ID instead of trusting unsynced read models.
- Update source and projection in one transaction where supported by DBMS scope.
- Wait for projection to reach the expected version with timeout and fallback.

Never merely write "eventual consistency" if the product requires read-your-writes. Document **which screens tolerate lag, for how long, and fallback behavior when breached**.

---

## 14. Retries and Concurrent Conflicts

### 14.1. Retrying After a Lost Response

Client sends request:

~~~json
{
  "requestId": "move-9001",
  "taskId": "task-17",
  "expectedFromProjectId": "project-A",
  "toProjectId": "project-B",
  "expectedVersion": 4
}
~~~

The server commits the move, yet the response is lost. The client retries; the old conditional update no longer matches.

Merely seeing `matchedCount = 0` and returning an error misleads the client into thinking the move never ran. Use a concurrency-safe **`requestId`/idempotency key**:

1. If the request already has a stored outcome, return that outcome.
2. Otherwise, check permissions and version.
3. Mutate the source once within supported guarantees.
4. Persist request/event outcome per protocol.
5. Consumers must handle redelivered events without corrupting state.

**Putting `requestId` in JSON does not create idempotency** unless the system persists and checks it.

### 14.2. Two Competing Move Requests

~~~text
R1: A -> B with expectedVersion = 4
R2: A -> C with expectedVersion = 4
~~~

If both read version 4, only one succeeds under proper compare-and-set. The loser receives a conflict, re-reads current state, and decides its next action.

Without this guard, one update silently overwrites the other.

### 14.3. Out-of-Order Events

~~~text
Version 5: A -> B
Version 6: B -> C
~~~

A worker may receive version 6 before version 5 due to queues/retries. Processing in **arrival order** lets the older event revert the projection back to B.

Use authoritative versions/sequences from the source:

- Projections record the applied version.
- Older or equal versions never overwrite newer state.
- If logic requires applying every step, detect intermediate gaps and resolve via an explicit gap protocol.
- Wall-clock timestamps do not guarantee event order across distributed nodes.

### 14.4. Counters Break Easily on Duplicate Events

If Move events are processed via:

~~~text
A.taskCount -= 1
B.taskCount += 1
~~~

delivering the event twice corrupts counts. Overwriting a projection by version and incrementing/decrementing counters are **two operations with very different idempotency properties**.

Use deduplication, conditional updates, suitable transactions, or source recomputation—never rely on "the queue rarely redelivers".

---

## 15. Group-Move Protocols Without a Shared Transaction

When Task source and read models reside in different systems, no single atomic transaction spans both.

### 15.1. Transactional Outbox

Sample flow:

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Source as Task source
    participant Outbox as Outbox/stream
    participant Worker as Projection worker
    participant View as Project read model

    Client->>Source: Move(Task17, A, B, requestId)
    Source->>Source: Check permissions and version
    Source->>Outbox: Write TaskMoved(v5) in source tx if supported
    Source-->>Client: Source committed
    Outbox-->>Worker: Emit event, may redeliver
    Worker->>View: Remove from A, add to B by version
    Worker-->>Outbox: Ack processing per protocol
~~~

**Transactional outbox** means writing the source change and event record atomically within the supported source transaction, then delivering asynchronously. Never write directly to a broker assuming broker and DBMS commit together.

Consumers must handle **at-least-once delivery** and support rebuilding projections from source or logs when drift happens.

### 15.2. Tracking Request State

~~~text
REQUESTED
   ↓
SOURCE_COMMITTED
   ↓
PROJECTION_UPDATING
   ↓
PROJECTION_CONVERGED
~~~

If a worker fails mid-way, projection steps retry without re-moving the source. This helps when moves are critical or long-running.

Detailed state tracking is unnecessary for every tiny edit; yet for cross-system moves, state and correlation IDs simplify debugging.

### 15.3. Projection Processing Order Has Trade-Offs

**Insert into B then delete from A** creates a window where Task appears in both groups.

**Delete from A then insert into B** creates a window where Task appears in neither group.

A multi-item transaction where supported gives stronger guarantees within its scope; under async updates, accept the stale window or verify against the source.

No order of two independent operations guarantees every reader sees Task in strictly one group at every instant.

---

## 16. Bulk Moves: Backfill, Checkpoints, and Cutover

Suppose Project A merges into B, moving **500,000 Tasks**. This is no longer a single move.

### 16.1. Distinct Challenges

- Cannot pack hundreds of thousands of items into a standard transaction.
- Tasks keep getting created/edited/deleted during migration.
- Workers may hit throttling, timeouts, or restarts.
- Old and new data may coexist temporarily.
- Must avoid missing edits occurring after a batch passes a cursor.
- Temporary storage and index sizes can surge.
- Must know precisely when the new read path is safe to serve traffic.

### 16.2. Reference Workflow

~~~mermaid
flowchart TD
    A["Design target schema and keys"] --> B["Provision target read path/indexes"]
    B --> C["Start capturing ongoing changes"]
    C --> D["Checkpoint-backed batch backfill"]
    D --> E["Catch up post-snapshot changes"]
    E --> F["Reconcile IDs, versions, invariants"]
    F --> G["Controlled read-path cutover"]
    G --> H["Monitor, roll back if needed"]
    H --> I["Clean up legacy data once safe"]
~~~

Phases:

1. Define authoritative source, new keys, and idempotency rules.
2. Provision new tables/indexes and capacity for temporary replicas.
3. Capture ongoing changes via logs, outbox, or equivalent.
4. Backfill in batches with retries and durable checkpoints.
5. Catch up events occurring after the snapshot point.
6. Reconcile IDs, counts, versions, and related fields.
7. Cut read traffic over to the new model with rollback readiness.
8. Monitor error rates, p95/p99, missing/duplicate records.
9. Drop old tables after rollback windows close and retention permits.

### 16.3. Checkpoints Must Carry Valid Semantics

Example:

~~~json
{
  "migrationId": "projectA-to-B-20261114",
  "phase": "BACKFILL",
  "lastTaskId": "task-30481",
  "processedCount": 30481,
  "failedCount": 3,
  "snapshotWatermark": "version-8172"
}
~~~

`lastTaskId` is a safe cursor only if iteration follows a **stable order** without skipping Tasks added/deleted mid-migration. Under live mutations, use snapshot semantics or reliable change streams.

A checkpoint must answer:

- Which batches completed durably?
- Does re-running a batch create duplicates?
- Where are post-snapshot writes captured?
- Will another restarted worker produce identical state?

### 16.4. Rate Estimation

Moving 500,000 Tasks in 2 hours requires an average of:

\[
500000 / (2 \times 3600) \approx 69.4\ \text{Tasks/sec}.
\]

If each Task triggers at least three logical writes, that equals roughly 208 logical writes/sec before replication, indexes, and retries. This is only a rough capacity estimate. Accelerating migration can degrade production API latency; enforce rate limits, backpressure, and resource budgets.

---

## 17. Immutable Group Keys or Immutable Entity Keys?

Suppose:

~~~text
Task ID:       task-17
Current group: project-A
~~~

Two keying choices:

**By group:**

~~~text
PK = project-A
SK = task-17
~~~

**By entity:**

~~~text
PK = task-17
projectId = project-A (attribute/index)
~~~

### 17.1. When Group-Keyed Layouts Make Sense

Data rarely changes groups and queries almost always stay within one group. For instance, device telemetry keyed by `(deviceId, eventDay)` never switches devices after ingestion. Putting the group in the partition key is natural.

### 17.2. When Group-Keyed Layouts Incur Heavy Costs

Tasks frequently switch Projects, Products switch categories, Orders switch statuses, or Users switch teams. When the group sits in the primary key, every change becomes a rekey/copy-delete.

Consider keeping immutable source IDs and adding group indexes/read models instead. In exchange, read and index-sync costs may rise. Neither option is universally optimal.

### 17.3. Avoid Turning Logical IDs Into "Physical Addresses"

If an API exposes `project-A/task-17` as an ID while Tasks can move to B, URLs, cache keys, and external references break. Keeping `task-17` as an independent logical ID and representing Project via a separate field/relationship keeps references stable.

---

## 18. Duplicated Data: Historical Snapshots vs. Current Projections

Do not edit every copy just because a current relationship changed.

### 18.1. Historical Snapshot

~~~json
{
  "taskId": "task-17",
  "projectNameAtCompletion": "Project A",
  "completedAt": "2026-11-13T10:00:00Z"
}
~~~

If this is a completion-time snapshot, even after Task moves to B it must retain `Project A`. It is an **immutable historical copy**, not a stale projection.

### 18.2. Current Projection

~~~json
{
  "taskId": "task-17",
  "currentProjectName": "Project B",
  "sourceVersion": 5
}
~~~

As a current projection, it needs source synchronization, version tracking, and bounded lag.

### 18.3. Audit Events

~~~json
{
  "eventId": "move-9001",
  "taskId": "task-17",
  "fromProjectId": "project-A",
  "toProjectId": "project-B",
  "actorId": "user-3",
  "sourceVersion": 5
}
~~~

Audits record **change events** and must never be overwritten like current state. Security and retention rules for audits may differ from operational data.

---

## 19. Caches, Counters, and Search Indexes Also Count

Suppose an application caches:

~~~text
project:project-A:tasks:page1
project:project-B:tasks:page1
task:task-17
~~~

Moving a Task can invalidate all three keys. When lists sort by `updatedAt DESC`, Tasks can also shift across pages; refreshing only one cache entry is not always enough.

If Project stores `taskCount`, move logic must decrement A and increment B. Duplicate event handling corrupts counts unless deduplication, conditional updates, or source reconciliation are used.

Search indexes may also store `projectId`. When the source has moved to B while search still returns the Task under A, UX breaks—and worse if authorization relies on group membership. Decide which APIs tolerate stale indexes and which must verify at the source before returning data.

---

## 20. Group Moves and Multi-Tenant Safety

A Task moving Projects **within one tenant** differs from data moving **between two tenants**.

In multi-tenant systems, changing tenants affects:

- Partition keys containing tenant IDs.
- Read/write permissions and authorization policies.
- Per-tenant encryption keys.
- Retention, data residency, and legal obligations.
- Search indexes, caches, and data exports.
- References from Invoices, Payments, Projects, or Users.
- Audits and approvals authorizing the transfer.

**Never treat mutating `tenantId` as a routine update** when tenants form a security boundary. A projection still holding data in the old tenant becomes a data leak, not merely a UI glitch.

Transfer workflows must verify permissions on both source and destination groups, resource states, retention rules, data scope, and revocation of prior access. Having tenant in the key does not replace authorization checks.

---

## 21. Quantitative Move Cost Model

Define:

- \(N_m\): number of move operations per day.
- \(W_s\): source writes per move.
- \(W_p\): projection puts/deletes/updates per move.
- \(W_o\): other side effects such as audits, outboxes, or counters.
- \(B\): bytes logically copied/moved per move.

Estimates:

\[
W_{\text{logic/day}} = N_m(W_s+W_p+W_o)
\]

\[
B_{\text{logic/day}} = N_m B
\]

These are **application-layer estimates**, not physical disk I/O or cloud billing. Indexes, replication, compaction, and retries multiply actual work.

### 21.1. Example

Suppose:

~~~text
10,000 Tasks moved per day.
Each Task copies ~4 KB payload.
One move comprises:
  1 source update
  1 projection A delete
  1 projection B put
  1 event/outbox write
~~~

Then:

~~~text
10,000 × 4 = 40,000 logical ops/day
10,000 × 4 KB = ~40 MB logical data copied/day
~~~

This excludes replicas, indexes, compaction, caches, and retries. If Tasks move repeatedly back and forth, events, tombstones, and updates climb while net source storage barely changes.

### 21.2. Cost of Intermediate States

Beyond latency and bytes, track:

| Metric | Meaning |
|---|---|
| `moveLatencyP95/P99` | User-facing latency of move API |
| `projectionLagP95/P99` | Delay from source commit to projection convergence |
| `staleEntries` | Tasks lingering in old group |
| `missingEntries` | Tasks missing from new group |
| `duplicateEntries` | Tasks appearing in both groups simultaneously |
| `moveConflictRate` | Rate of version conflicts |
| `moveRetryRate` | Rate of requests/events needing retries |
| `reconciliationFixes` | Records repaired by reconciliation |
| `bytesMoved` | Logical/physical data moved |
| `hotPartitionLoad` | Load on the hottest group/partition |

With eventual consistency, set **explicit acceptable thresholds** for lag and drift rather than measuring only read-query p95.

---

## 22. Practice Scenario: Moving a Member Between Two Groups

An online learning platform has:

~~~text
Group A: 100,000 members
Group B: 20,000 members
User 101 currently belongs to Group A
~~~

Business requirements:

1. Each User has **only one active Group**.
2. Group-move history must be retained.
3. Member-list API returns at most 50 people per page.
4. Some Groups can reach millions of members.
5. Upon successful move, access to Group A materials must be revoked immediately per policy at the authoritative source.
6. Member lists tolerate a small bounded update delay.
7. Clients may retry on timeouts.

### 22.1. Suggested Data Model

Source:

~~~json
{
  "_id": "user-101",
  "currentGroupId": "group-A",
  "version": 7
}
~~~

Event:

~~~json
{
  "_id": "group-move-5001",
  "userId": "user-101",
  "fromGroupId": "group-A",
  "toGroupId": "group-B",
  "sourceVersion": 8,
  "actorId": "admin-3"
}
~~~

Projection before move:

~~~json
{
  "_id": "group-A#user-101",
  "groupId": "group-A",
  "userId": "user-101",
  "sourceVersion": 7
}
~~~

Projection after move:

~~~json
{
  "_id": "group-B#user-101",
  "groupId": "group-B",
  "userId": "user-101",
  "sourceVersion": 8
}
~~~

### 22.2. Questions

1. If `currentGroupId` is a regular indexed attribute, can a move be a single source update? What must the index update?
2. If Group embeds a `members[]` array holding millions of IDs, what are the size and contention risks?
3. With a read model keyed by `(groupId, userId)`, which operations does a move require?
4. Should the permission-check API rely on the authoritative source or the potentially stale projection?
5. How do you handle two requests `A → B` and `A → C` sharing the same expected version?
6. If `group-move-5001` retries after the server already committed, how do you return the right result?
7. If event version 9 arrives before version 8, what must the projection do?
8. If Group A has 10 million members, does one partition holding all of them fit?
9. Which metrics detect drift between Group A/B lists and the source?
10. Write a brief ADR comparing embedded arrays, references, and Group-keyed read models.

### 22.3. Solution Direction

- Keep `userId` immutable; `currentGroupId` is current state guarded by versioning.
- Never embed unbounded member lists inside Group documents.
- Use Group-keyed associations/indexes/read tables for pagination; consider bucketing for huge groups.
- Use the authoritative source or an equivalently guaranteed mechanism for permission checks right after moves.
- Events carry `requestId` and `sourceVersion`; consumers process idempotently and never let old versions overwrite newer ones.
- Store move history in a separate audit source rather than overwriting it.
- Periodically reconcile IDs, versions, counts, and current groups; monitor projection lag and mismatch rates.

### 22.4. Matrix for the Exercise

| Criterion | Embed Members in Group | User Has `currentGroupId` | Source User + Group-Keyed Projection |
|---|---|---|---|
| Read member list | Convenient when small | Needs group index | Optimized group queries |
| Multi-million-member groups | Unsuitable | Works with suitable indexing | Supports bucketing / read models |
| Move A → B | Edit two Group documents | Update one User + index | Update source + swap projections |
| Permission check after move | Must identify authoritative source | Can rely on User source | User source is accurate; projection may lag |
| Move history | Needs separate events | Needs separate events | Needs separate events |
| Operations | Large/contended arrays | Index & query tuning | Lag, retries, reconciliation, backfills |

---

## 23. Documenting Trade-Offs via an Architecture Decision Record

A decision record must describe **move frequency**, **read patterns**, **write costs**, and **consistency guarantees**. Example:

~~~markdown
# ADR: Moving Tasks Between Projects

## Context
- Query: list Tasks by Project, 30 records/page.
- Move: Tasks may switch Projects frequently.
- Invariant: `taskId` immutable; strictly one active Project.
- Requirement: read-your-writes on source Task.
- List projection tolerates bounded lag.

## Options
A. Embed Tasks in `Project.tasks[]`.
B. Source Tasks by `taskId`, `projectId` as indexed attribute.
C. Source Tasks by `taskId` + async `tasks_by_project`.

## Trade-offs
- Reads: query count, partitions, p95/p99.
- Writes: records/indexes updated per move.
- Storage: copies, indexes, tombstones, backups.
- Consistency: truth source, staleness bounds, read-your-writes.
- Complexity: retries, migrations, backfills, reconciliation.

## Decision
Choose ... because ... (metrics).
Accept ... (downsides).
Reject alternatives because ...

## Safeguards
- Authorization checks on source and destination.
- Conditional update with `expectedVersion`.
- Idempotency key for Move requests.
- Version/event ordering for projections.
- Metrics, alerts, and reconciliation workflows.

## Revisit When
- Move rate exceeds forecast.
- A Project becomes a hot partition.
- p95/p99 or lag breaches budget.
- Consistency/retention requirements change.
~~~

Engineering records should never merely say "Option B is easier". Explain **why it is easier**, what work remains, and the conditions under which the decision stops holding.

## 24. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "Changing Project is just changing one field." | May require updating indexes, projections, caches, counters, or partition keys. |
| "Embedded data makes moving children atomic too." | Moving across two documents needs suitable transactions or protocols. |
| "Grouping keys are always better." | Group reads are convenient, yet rekeying is costly when groups change often. |
| "Just copy to B then delete A." | Must handle failures between steps, retries, versions, and stale windows. |
| "CQL BATCH is a global SQL transaction." | Guarantees and costs differ; understand Cassandra's exact scope. |
| "Editing an indexed attribute has no extra cost." | DBMS must maintain indexes, adding write amplification. |
| "Later-arriving events are always newer." | Events arrive out of order; use authoritative versions/sequences. |
| "Having `requestId` makes calls idempotent." | Must persist and check `requestId` in a concurrency-safe manner. |
| "Increment/decrement counters on events are always exact." | Duplicate events corrupt counts without deduplication. |
| "Historical snapshots must update with current group." | Snapshots often must remain immutable; do not confuse with projections. |
| "Migrations only need a one-time backfill." | Must capture live edits, checkpoints, reconciliation, and cutover. |
| "Cross-tenant moves only update `tenantId`." | Tenant is a security, retention, and permission boundary requiring verification. |

## 25. Conclusion

In NoSQL, a relationship can be stored as **a reference attribute, embedded array, partition key, association document, query-driven projection, or graph edge**. That representation determines the cost of mutating relationships and moving data between groups.

If data rarely switches groups and reads stay within a group, group-keyed partitioning works very well. If data frequently changes owners, states, or groups, consider **immutable source identifiers** with updatable attributes/links plus indexes or read models serving required queries.

A dependable move operation handles **source state, old/new group lists, retries, concurrent updates, lagging copies, audits, and authorization**. Bulk moves additionally require backfills, checkpoints, catch-up, reconciliation, and cutover/rollback plans.

**Query-driven NoSQL design does not ask only "which group read is fastest?", but also "when data changes groups, how will the system update, stay accurate, and recover?"**
