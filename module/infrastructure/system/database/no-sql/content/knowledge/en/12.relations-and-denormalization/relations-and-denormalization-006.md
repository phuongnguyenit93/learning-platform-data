# Reverse Indexes or Secondary Lookup Tables for Bidirectional Relationships

## 1. The Problem: Storing a Relationship in One Direction While Querying From Both Sides

A learning application has an **instructor-following** feature. When learner An follows instructor Bình, the system must answer at least two questions:

1. **Which instructors is An following?**
2. **Which learners are following Bình?**

Both questions use the same business relationship, yet **their query starting points differ**. If you only store the list of followed users keyed by the follower, the second question may have to scan huge numbers of records.

Suppose the data is:

~~~text
An   --FOLLOWS--> Bình
An   --FOLLOWS--> Chi
Dung --FOLLOWS--> Bình
~~~

Simple storage model:

~~~text
following[An]   = [Bình, Chi]
following[Dung] = [Bình]
~~~

Finding "Who does An follow?" reads one list. Yet finding "Who follows Bình?" requires scanning An's list, Dung's list, and everyone else's unless an auxiliary lookup structure exists.

We can maintain an additional mapping:

~~~text
followers[Bình] = [An, Dung]
followers[Chi]  = [An]
~~~

That is the idea behind a **reverse relationship index** or **reverse lookup table**: storing or maintaining an access path from the opposite side so you do not have to scan the whole dataset.

In NoSQL, this design is commonly used for:

- Followers and followees.
- Learners and courses.
- Customers and orders.
- Products and categories/tags.
- Members and groups.
- Posts and likes.
- Vehicle owners and vehicles; vehicles and related bookings.

**Lesson objectives:** Know how to design two read directions for a relationship; distinguish an auxiliary index from duplicating records; describe how to maintain data on relationship creation, update, and deletion; understand guarantee scopes and trade-offs across network, latency, write amplification, hotspots, and pagination.

## 2. Bidirectional Queries Do Not Imply a Symmetric Relationship

### 2.1. One Directed Edge Queried From Both Endpoints

Denote the follow relationship as:

\[
R \subseteq U \times U
\]

Where \(U\) is the set of users; \((a,b)\in R\) means **a follows b**. Then:

\[
F(a)=\{b\mid(a,b)\in R\}
\]

is the set of people **a follows**; and:

\[
B(b)=\{a\mid(a,b)\in R\}
\]

is the set of people **following b**.

F is the **forward lookup** (by source); B is the **reverse lookup** (by target).

One directed relationship **An → Bình** appears in both results:

~~~text
F(An)   contains Bình.
B(Bình) contains An.
~~~

However, that **does not mean Bình → An exists**. Both query directions are merely two views over **the same business edge**.

### 2.2. Distinguish Three Cases

| Case | Data Representation | Meaning |
|---|---|---|
| One directed edge | An → Bình | An follows Bình |
| Reverse edge also exists | An → Bình and Bình → An | Mutual follow |
| Reverse lookup structure | `following[An]` has Bình and `followers[Bình]` has An | Two query paths for **one edge An → Bình** |

A common mistake is creating an edge `Bình → An` just to look up Bình's followers. That reversed edge corrupts business semantics: it asserts **Bình follows An**, not "An is a follower of Bình".

### 2.3. Diagram of Both Read Directions

~~~mermaid
flowchart LR
    An["An"]
    Binh["Bình"]
    Chi["Chi"]
    Dung["Dung"]
    An -->|FOLLOWS| Binh
    An -->|FOLLOWS| Chi
    Dung -->|FOLLOWS| Binh
~~~

From this graph:

- Reading outgoing edges from An → Bình, Chi.
- Reading incoming edges to Bình → An, Dung.
- Finding mutual followers requires checking **both opposing edges**, not just searching one direction.

## 3. How Does a "Reverse Index" Differ From a Text-Search Inverted Index?

The term **reverse index** is easily confused with an **inverted index** in full-text search engines.

In full-text search:

~~~text
token "NoSQL"    -> [Document D1, D4, D9]
token "Database" -> [Document D1, D2]
~~~

This maps from **words/tokens to documents containing those tokens**.

In business relationships:

~~~text
following[An]   -> [Bình, Chi]
followers[Bình] -> [An, Dung]
~~~

This maps from **one endpoint of a relationship to the other endpoints**.

Both share a general principle: **turning a search over a large set into a lookup by an indexed key**. Yet their structures, uniqueness rules, update mechanics, ordering, and data bounds differ.

In this lesson, **reverse index** primarily refers to **an index for accessing a relationship in the reverse direction**, not a keyword analyzer with tokenizers, BM25, or relevance scoring.

## 4. What Happens Without a Reverse Lookup Path?

### 4.1. Forward-Only Storage Model

A simple key–value table:

~~~text
Key                 Value
------------------------------------
following:An        [Bình, Chi]
following:Dung      [Bình]
following:Hoa       [Chi, Dung]
~~~

Forward read path:

~~~text
GET following:An -> [Bình, Chi]
~~~

Reverse read path:

~~~text
Who follows Bình?
  For each person X:
    read following:X
    check if Bình is present
~~~

That is an **application-side scan**. As user counts grow to millions, latency and network traffic skyrocket and costs become uncontrollable.

### 4.2. A Reverse Index Changes the Lookup

Maintain:

~~~text
Key                 Value
------------------------------------
followers:Bình      [An, Dung]
followers:Chi       [An, Hoa]
followers:Dung      [Hoa]
~~~

Now:

~~~text
GET followers:Bình -> [An, Dung]
~~~

No need to scan all `following:*` keys.

### 4.3. Cost Shifts From the Read Path to the Write Path

When An follows Bình:

~~~text
Primary change:
  following[An] adds Bình

Reverse-path change:
  followers[Bình] adds An
~~~

When An unfollows Bình:

~~~text
following[An] removes Bình
followers[Bình] removes An
~~~

Both sets must reflect **the same business event**. Updating only one set causes two APIs to return contradictory answers.

**Core trade-off:** Reverse reads become efficient, while the application incurs extra update, synchronization, repair, and storage costs.

## 5. Three Ways to Design a Reverse Lookup Path

There are three common implementation styles; do not treat them as completely equivalent.

### 5.1. Option A: One Relationship Record, Two Indexes

Store each relationship **once**:

~~~json
{
  "followerId": "An",
  "followedId": "Binh",
  "createdAt": "2026-11-14T09:00:00Z",
  "status": "ACTIVE"
}
~~~

Create indexes:

~~~text
Index forward: (followerId, followedId)
Index reverse: (followedId, followerId)
~~~

When querying by `followerId`, use the forward index; when querying by `followedId`, use the reverse index. **The business record itself is not duplicated**, though index structures maintain key copies supporting both read directions.

Pros:

- Only one relationship record is modified or deleted.
- Indexes are maintained alongside writes under the database's guarantees.
- Easy to enforce a unique constraint on the source–target pair where supported.

Trade-offs:

- Every write must maintain an additional index.
- Indexes consume storage and write resources.
- Some NoSQL engines lack needed secondary indexes or only support eventually consistent reads on indexes.

### 5.2. Option B: One Primary Record and a Managed Secondary Index

In a partition-key / sort-key database, store the item in the primary direction and create a **secondary index** for reverse queries.

~~~text
Primary key:        followerId + followedId
Secondary index:    followedId + followerId
~~~

This is still typically a single business item. However, the secondary index may update **asynchronously**, depending on the product. For instance, DynamoDB GSIs are eventually consistent.

Advantage: no need to write two separate Insert operations for two items. In exchange, you accept the **consistency level, limits, and costs** of the secondary index.

### 5.3. Option C: Two Physical Records or Two Read-Model Tables

If the engine cannot serve reverse lookups efficiently with an index, explicitly write two projections:

~~~text
forward item:
  PK = FOLLOWING#An
  SK = USER#Binh

reverse item:
  PK = FOLLOWERS#Binh
  SK = USER#An
~~~

The same relationship `An → Bình` is materialized on two read paths.

Pros:

- Independent control over partition keys and sort order per direction.
- Can serve two vastly different query patterns.
- Fits engines optimized for partition-key queries.

Trade-offs:

- Must keep two projections synchronized.
- Can increase write amplification.
- If the two operations hit independent partitions/systems, they lack automatic atomic transactions.

### 5.4. When Is a Graph Model More Natural?

In a **graph database** supporting outgoing and incoming edge traversal, one directed edge `An → Bình` can be traversed from either node without building separate `following`/`followers` tables. Graph engines have internal adjacency structures suited for traversal.

However, **multi-hop queries are not automatically cheap**, especially with very high-degree nodes or rapidly expanding path counts. Evaluate starting-node indexes, traversal bounds, edge types, hop counts, and actual data shapes.

## 6. Data Design and Business Rules for Bidirectional Relationships

### 6.1. Relationship Identity

A `FOLLOWS` record can use the key:

\[
K = (\text{followerId},\ \text{followedId})
\]

If a user may follow a target at most once at a given time, this serves as a **business unique key**.

~~~text
(An, Bình) -> one active FOLLOWS relationship
(Bình, An) -> a distinct relationship, must not be merged
~~~

In multi-tenant applications, key scope should be:

\[
K = (\text{tenantId},\ \text{followerId},\ \text{followedId})
\]

Never omit `tenantId` if IDs are only unique within each tenant.

### 6.2. Relationships That Can Validly Occur Multiple Times

Not every relationship has a unique key on source–target pairs.

Example:

~~~text
Learner L001 enrolls in Course C101 as E1001.
Learner L001 re-enrolls in Course C101 as E2026.
~~~

If both enrollments must be preserved, the identity key needs **`enrollmentId`** or an equivalent term/attempt identifier:

\[
K = (\text{learnerId},\ \text{courseId},\ \text{enrollmentId})
\]

The reverse index by `courseId` must also distinguish individual enrollment instances if APIs ask for "how many enrollments" rather than "how many distinct learners".

### 6.3. Designing Fields in the Projections

Example `FOLLOWS` edge:

~~~json
{
  "tenantId": "T1",
  "followerId": "An",
  "followedId": "Binh",
  "createdAt": "2026-11-14T09:00:00Z",
  "status": "ACTIVE",
  "relationVersion": 3
}
~~~

Reverse path can contain:

~~~json
{
  "tenantId": "T1",
  "followedId": "Binh",
  "followerId": "An",
  "createdAt": "2026-11-14T09:00:00Z",
  "status": "ACTIVE",
  "relationVersion": 3
}
~~~

Do not copy full profiles of An and Bình into both places. Copy only fields needed to answer queries or display lists. If users change display names often, duplicating `displayName` across millions of follower records causes massive write fan-out.

### 6.4. Bidirectional Contract

If the relationship set is:

~~~text
R = { (An, Bình), (An, Chi), (Dung, Bình) }
~~~

then both structures must reflect the same `R`:

~~~text
Forward(An)    = {Bình, Chi}
Forward(Dung)  = {Bình}

Reverse(Bình)  = {An, Dung}
Reverse(Chi)   = {An}
~~~

Desired invariant:

\[
b\in F(a)\ \Leftrightarrow\ a\in B(b).
\]

If the system uses asynchronous updates, this invariant may hold **only after the pipeline converges**, not at every instant. Document the exact guarantee window.

## 7. MongoDB: One Relationship Collection and Two Indexes

### 7.1. Store Each Edge Once

A **follows** collection:

~~~javascript
db.follows.insertOne({
  tenantId: "T1",
  followerId: "An",
  followedId: "Binh",
  createdAt: new Date("2026-11-14T09:00:00Z")
});
~~~

For a model keeping only **active current relationships**, create a unique index on the directed pair within the tenant:

~~~javascript
db.follows.createIndex(
  { tenantId: 1, followerId: 1, followedId: 1 },
  { unique: true }
);
~~~

This enforces "at most one record for `An → Bình`" within the selected fields. It **does not forbid `Bình → An`**, because that is a different directed pair.

### 7.2. Forward Index: Who I Follow

~~~javascript
db.follows.createIndex({
  tenantId: 1,
  followerId: 1,
  createdAt: -1,
  _id: 1
});
~~~

Query:

~~~javascript
db.follows
  .find(
    { tenantId: "T1", followerId: "An" },
    { followedId: 1, createdAt: 1 }
  )
  .sort({ createdAt: -1, _id: 1 })
  .limit(20);
~~~

This index filters by `tenantId + followerId` and supports newest-first ordering with a stable tie-breaker. The unique index on the follower/followed pair is still needed for business enforcement; a sort-supporting index **is not automatically unique**.

### 7.3. Reverse Index: Who Follows Me?

~~~javascript
db.follows.createIndex({
  tenantId: 1,
  followedId: 1,
  createdAt: -1,
  _id: 1
});
~~~

Query:

~~~javascript
db.follows
  .find(
    { tenantId: "T1", followedId: "Binh" },
    { followerId: 1, createdAt: 1 }
  )
  .sort({ createdAt: -1, _id: 1 })
  .limit(20);
~~~

**Key property:** There is **one canonical `FOLLOWS` record in the collection**, while two indexes serve both read directions. When a record is deleted, the database updates indexes per its write semantics and guarantee level; the application does not manually delete a separate "reverse row".

### 7.4. Checking Whether Two Users Follow Each Other

Both opposing relationships must **coexist**:

~~~javascript
const anFollowsBinh = await db.follows.findOne({
  tenantId: "T1",
  followerId: "An",
  followedId: "Binh"
});

const binhFollowsAn = await db.follows.findOne({
  tenantId: "T1",
  followerId: "Binh",
  followedId: "An"
});

const mutual = Boolean(anFollowsBinh && binhFollowsAn);
~~~

This illustrates query logic. If an atomic snapshot answer under concurrent mutations is required, two separate reads do not automatically guarantee it. Choose read concern and transactions/snapshots per business requirements.

### 7.5. Storing History Instead of Only the Current Relationship

If business rules require tracking whether An followed Bình across **multiple periods**, a direct unique index on the pair forbids multiple historical records for that pair.

One design:

- `follows_current` collection holds at most one active relationship per pair.
- `follow_events` collection logs `FOLLOWED`/`UNFOLLOWED` with `eventId` and timestamp.

Or use historical records with `validFrom`/`validTo` and a **partial unique index** covering records where `status = ACTIVE`, if supported by the product and appropriate for the schema.

Never expect a plain unique index on `(tenantId, followerId, followedId)` to allow unlimited historical periods while simultaneously restricting to one `ACTIVE` period without extra conditions.

## 8. DynamoDB: Using a GSI for the Reverse Direction

### 8.1. Table With Primary Key by Follower

Suppose the `SocialRelations` table has attributes:

~~~text
PK            SK               GSI1PK          GSI1SK
-------------------------------------------------------------------
FOLLOWING#An  USER#Binh        FOLLOWERS#Binh  2026-11-14T09:00:00Z#An
FOLLOWING#An  USER#Chi         FOLLOWERS#Chi   2026-11-14T09:05:00Z#An
FOLLOWING#Dung USER#Binh       FOLLOWERS#Binh  2026-11-14T09:07:00Z#Dung
~~~

Item attributes might include:

~~~json
{
  "PK": "FOLLOWING#An",
  "SK": "USER#Binh",
  "GSI1PK": "FOLLOWERS#Binh",
  "GSI1SK": "2026-11-14T09:00:00Z#An",
  "relationType": "FOLLOWS",
  "createdAt": "2026-11-14T09:00:00Z"
}
~~~

In a multi-tenant table, keys must encode `tenantId` or use key components enforcing tenant isolation. The example omits tenant prefixes intentionally to illustrate query shape.

### 8.2. Forward Query

AWS SDK for JavaScript v3 Document Client example:

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  QueryCommand
} from "@aws-sdk/lib-dynamodb";

const docClient = DynamoDBDocumentClient.from(
  new DynamoDBClient({ region: "ap-southeast-1" })
);

const forward = await docClient.send(new QueryCommand({
  TableName: "SocialRelations",
  KeyConditionExpression: "PK = :pk AND begins_with(SK, :p)",
  ExpressionAttributeValues: {
    ":pk": "FOLLOWING#An",
    ":p": "USER#"
  },
  Limit: 20
}));
~~~

This queries the base table by `PK`. Here, sort key `USER#...` looks up by followee, **not sorted by relationship creation time**.

### 8.3. Reverse Query via GSI

Create `GSI1` with partition key **GSI1PK** and sort key **GSI1SK**. Query:

~~~javascript
const reverse = await docClient.send(new QueryCommand({
  TableName: "SocialRelations",
  IndexName: "GSI1",
  KeyConditionExpression: "GSI1PK = :pk",
  ExpressionAttributeValues: {
    ":pk": "FOLLOWERS#Binh"
  },
  ScanIndexForward: false,
  Limit: 20
}));
~~~

If `GSI1SK` is a fixed-format lexicographically sortable UTC timestamp string suffixed with `followerId`, results return newest followers first per the indexed key.

**Critical guarantee scope:** **DynamoDB Global Secondary Indexes (GSIs) update asynchronously and only support eventually consistent reads.** You cannot set `ConsistentRead: true` on a GSI to make it strongly consistent.

Thus, right after An follows Bình:

~~~text
PutItem to SocialRelations table -> succeeds.
Query GSI1 for FOLLOWERS#Binh    -> may not see An immediately.
~~~

This is lag on the **reverse read path**, not necessarily a failure of creating the relationship in the base table.

### 8.4. Notes on GSIs and Business Permissions

If `FOLLOWS` is purely a display list, brief GSI lag may be acceptable depending on the product. If a rule like "must be following to enter a private group" must take effect immediately, do not rely solely on an eventual GSI query to grant or deny access.

The application can verify the base-table item by full primary key with an appropriate read consistency in the same Region before deciding. Guarantees still depend on topology, Region, and API mode.

### 8.5. Preventing Duplicates on the Base Item

To forbid duplicate follow pairs in the base table:

~~~javascript
import { PutCommand } from "@aws-sdk/lib-dynamodb";

await docClient.send(new PutCommand({
  TableName: "SocialRelations",
  Item: {
    PK: "FOLLOWING#An",
    SK: "USER#Binh",
    GSI1PK: "FOLLOWERS#Binh",
    GSI1SK: "2026-11-14T09:00:00Z#An",
    relationType: "FOLLOWS"
  },
  ConditionExpression: "attribute_not_exists(PK)"
}));
~~~

The condition is evaluated during the write on the base item. Two concurrent requests creating **the exact same primary key** cannot both succeed as new creates under conditional writes.

Yet appearance in the GSI can still lag. **Pair uniqueness** in the base table and **read freshness** of the index are two separate concerns.

## 9. DynamoDB: Two Physical Items for Two Direct Read Paths

### 9.1. Design Without a GSI

Instead of one item plus a GSI, store two items:

~~~text
Item 1:
  PK = FOLLOWING#An
  SK = USER#Binh
  relationId = An#Binh

Item 2:
  PK = FOLLOWERS#Binh
  SK = USER#An
  relationId = An#Binh
~~~

Both `Query` operations read directly from the base table with their respective partition keys. Where supported by DynamoDB, base-table reads can opt for strong consistency—unlike eventual GSIs.

The drawback is that the application must **maintain two items**. Writing only Item 1 causes inconsistent API responses.

### 9.2. Using Transactions When Both Items Must Succeed Together

Illustrative example:

~~~javascript
import { TransactWriteCommand } from "@aws-sdk/lib-dynamodb";

await docClient.send(new TransactWriteCommand({
  TransactItems: [
    {
      Put: {
        TableName: "SocialRelations",
        Item: {
          PK: "FOLLOWING#An",
          SK: "USER#Binh",
          relationId: "An#Binh",
          createdAt: "2026-11-14T09:00:00Z"
        },
        ConditionExpression: "attribute_not_exists(PK)"
      }
    },
    {
      Put: {
        TableName: "SocialRelations",
        Item: {
          PK: "FOLLOWERS#Binh",
          SK: "USER#An",
          relationId: "An#Binh",
          createdAt: "2026-11-14T09:00:00Z"
        },
        ConditionExpression: "attribute_not_exists(PK)"
      }
    }
  ]
}));
~~~

Within DynamoDB's transaction scope, both items are written atomically: if either creation condition fails, the transaction rejects the entire group rather than committing half.

**Limits to remember:**

- Transactions have limits on item count, payload size, and operation types.
- They do not automatically span independent services or all Regions.
- If a client times out after commit, retries must handle ambiguous outcomes idempotently.
- If data drifted previously (only one item exists), a transaction putting both with `attribute_not_exists` fails; a separate repair workflow is required.

Avoid multi-item transactions for every projection at massive scale if asynchronous updates already meet freshness requirements at significantly lower cost.

### 9.3. Choosing Between a GSI and Two Items

| Criterion | One Item + GSI | Two Items in Table |
|---|---|---|
| Primary relationship storage | One item | Two projections |
| Who maintains the reverse path? | DynamoDB updates the GSI | Application or transaction/projection worker |
| Reverse read consistency | Eventual on GSI | Strong reads available on base table when appropriate |
| Write/storage cost | GSI storage and write overhead | Extra item storage and write overhead |
| Different sort keys per direction | Easy to define custom GSI keys | Easy to define custom SK on each item |
| Delete/repair logic | Delete base item; GSI converges via service | Must ensure both views are deleted/updated |
| Best suited for | Display lists tolerating brief lag | Read paths needing direct reads and explicit sync |

This is a selection matrix, not a verdict that GSIs are always slow or two items are always better. Measure costs and decide based on consistency, sort order, and workload.

## 10. Cassandra / ScyllaDB: Two Tables for Two Queries

### 10.1. Table Keyed by Follower

CQL example:

~~~sql
CREATE TABLE following_by_user (
    tenant_id text,
    follower_id text,
    followed_id text,
    created_at timestamp,
    PRIMARY KEY (
        (tenant_id, follower_id),
        followed_id
    )
);
~~~

Query:

~~~sql
SELECT followed_id, created_at
FROM following_by_user
WHERE tenant_id = 'T1'
  AND follower_id = 'An';
~~~

Partition key is `tenant_id + follower_id`; clustering column is `followed_id`. One partition holds the list of followed users.

### 10.2. Reverse Table Keyed by Followee

~~~sql
CREATE TABLE followers_by_user (
    tenant_id text,
    followed_id text,
    follower_id text,
    created_at timestamp,
    PRIMARY KEY (
        (tenant_id, followed_id),
        follower_id
    )
);
~~~

Query:

~~~sql
SELECT follower_id, created_at
FROM followers_by_user
WHERE tenant_id = 'T1'
  AND followed_id = 'Binh';
~~~

Key idea: **swap the partition key** so rows answering "who follows Bình?" land in the right partition. This is query-driven data duplication.

### 10.3. Writing Two Tables

~~~sql
INSERT INTO following_by_user (
    tenant_id, follower_id, followed_id, created_at
) VALUES ('T1', 'An', 'Binh', '2026-11-14T09:00:00Z');

INSERT INTO followers_by_user (
    tenant_id, followed_id, follower_id, created_at
) VALUES ('T1', 'Binh', 'An', '2026-11-14T09:00:00Z');
~~~

Two independent `INSERT` statements can fail halfway. Cassandra offers `BATCH` with specific semantics and limits, yet **BATCH must not be mistaken for a multi-row SQL transaction with general isolation/rollback**, especially across multiple partitions.

If business logic requires strict guarantees, use engine-supported mechanisms appropriately or design one authoritative source and sync the reverse table with retries/repair. Never infer instant two-table consistency merely because both use CQL.

### 10.4. Sorting by Time Needs a Different Clustering Key

Both tables above sort by user ID, **not `created_at`**. If an API needs "20 newest followers", design a dedicated table:

~~~sql
CREATE TABLE followers_recent_by_user (
    tenant_id text,
    followed_id text,
    created_at timestamp,
    follower_id text,
    PRIMARY KEY (
        (tenant_id, followed_id),
        created_at,
        follower_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    follower_id ASC
);
~~~

Now you must decide:

- When unfollowing, does the application know `created_at` to delete the exact row?
- When re-following, is it a new relationship period or the same old one?
- If `created_at` collides, is `follower_id` sufficient to distinguish each relationship?
- If a user can follow multiple times historically, is a separate `relationId` needed?

When `(created_at, follower_id)` is the clustering key, changing `created_at` is not a normal column update: it **changes the row's primary key**, typically requiring deleting the old row and inserting a new one.

### 10.5. Partition Size and Celebrities

A celebrity can have millions of followers. If all followers live in one partition of `followers_by_user`, evaluate:

- Partition byte size and row count.
- Write rate and fan-in.
- Read latency, compaction, and tombstones.
- Pagination at huge scale.

You can add a bucket or shard component to the partition key, though querying "all followers" must then **fan out across partitions** and merge results. Better write distribution usually trades off against higher read complexity.

## 11. Redis: Sets of Followers and Followees

### 11.1. Using Sets to Represent Unique Relationships

Redis provides a **set** type holding unique members. You can write:

~~~redis
SADD following:An Binh
SADD followers:Binh An

SADD following:An Chi
SADD followers:Chi An

SADD following:Dung Binh
SADD followers:Binh Dung
~~~

Bidirectional reads:

~~~redis
SMEMBERS following:An
SMEMBERS followers:Binh
~~~

Check relationship:

~~~redis
SISMEMBER following:An Binh
~~~

Delete relationship:

~~~redis
SREM following:An Binh
SREM followers:Binh An
~~~

Advantage: `SADD`/`SREM` per member are idempotent for **adding or removing set membership**. Re-sending `SADD` for the same member does not create a duplicate element.

### 11.2. Two Commands Do Not Form One Atomic Operation

If the application runs:

~~~text
SADD following:An Binh    -> succeeds
Connection drops
SADD followers:Binh An    -> never runs
~~~

the data drifts.

Redis offers `MULTI/EXEC`, Lua, or Functions within supported scopes. Distinguish carefully:

- A single `SADD` command executes atomically on Redis's key processing.
- `MULTI/EXEC` executes queued commands under Redis semantics, yet **lacks general rollback on runtime errors**.
- In Redis Cluster, multi-key operations/scripts are constrained by **hash slots**. `following:An` and `followers:Binh` likely map to different slots and cannot simply be combined into one multi-key operation.
- Replication/failover and persistence affect durability and replica visibility.

For caches or approximate lists, **eventual repair** may suffice. If the relationship governs permissions or critical transactions, store truth in an engine with suitable constraints/transactions rather than treating two unguarded Redis sets as the sole source of truth.

### 11.3. Sets Do Not Preserve Chronological Order

`SMEMBERS` does not guarantee insertion order. To get newest followers first, use a **sorted set (ZSET)** with scores encoding timestamps by convention:

~~~redis
ZADD followersByTime:Binh 1794646800 An
ZREVRANGE followersByTime:Binh 0 19 WITHSCORES
~~~

The score here is merely an **illustrative timestamp**. Production systems must compute timestamps consistently from the event source, considering precision, ties, and unfollow/re-follow semantics.

A `ZSET` uses the member string as its unique key; if you must retain multiple **historical follow periods** of An following Bình, `member = An` alone cannot preserve separate periods. You need `relationId` or a separate history structure.

### 11.4. Avoid Reading Entire Huge Sets

`SMEMBERS` returns the entire set. With millions of followers, one massive response strains network and memory. Redis provides **`SSCAN`** for cursor iteration, or `ZSET` range/cursor pagination. Still, multi-step scanning does not provide a fixed snapshot if the set mutates mid-scan.

For massive follower datasets, evaluate whether Redis fits as primary storage, a cache, or one tier in a multi-store architecture.

## 12. Many-to-Many Relationships: Learners and Courses

### 12.1. From One Relationship to Two Queries

Given:

~~~text
L001 --ENROLLED_IN--> C101
L001 --ENROLLED_IN--> C102
L002 --ENROLLED_IN--> C101
~~~

Two questions:

- Which courses is learner L001 enrolled in?
- Which learners are in course C101?

Two views:

~~~text
courses_by_learner[L001] = [C101, C102]
learners_by_course[C101] = [L001, L002]
~~~

This is an **N:M** relationship, yet it does not require a SQL join table. Depending on the technology, you can use one edge collection with two indexes, a GSI, or two read tables.

### 12.2. Relationships With Attributes

An enrollment has:

~~~json
{
  "enrollmentId": "E1001",
  "learnerId": "L001",
  "courseId": "C101",
  "enrolledAt": "2026-10-01T00:00:00Z",
  "status": "ACTIVE",
  "progressPercent": 65
}
~~~

When building the reverse table by `courseId`, choose which fields to copy:

- **`learnerId`, `enrollmentId`:** needed for identity and linking.
- **`enrolledAt`:** needed if paginating by enrollment timestamp.
- **`status`:** needed if filtering active learners; may lag.
- **`progressPercent`:** copy only if instructor rosters truly need it, since progress updates continuously.

Do not duplicate the entire learner profile and all quiz submissions into every read model if the question is merely "how many learners enrolled".

### 12.3. Counting Enrollments Differs From Counting Distinct People

If L001 enrolls in course C101 twice in different terms:

~~~text
E1001: L001 -> C101 (term 1)
E2008: L001 -> C101 (term 2)
~~~

then:

- Number of **enrollments** = 2.
- Number of **distinct learners** = 1.

If the reverse table stores `learnerId` once in a set, it answers "how many distinct people", yet **loses the two enrollment records**. When multi-attempt history is needed, keys must include `enrollmentId` or an equivalent identifier.

Each index must reflect the exact **relationship unit** the query intends to count.

## 13. Creating and Deleting Relationships: Consistency Boundaries

### 13.1. Strongly Synchronized Flow Within a Transaction Scope

If both forward and reverse records sit within a transaction scope supported by the engine, you can run:

~~~text
BEGIN
  validate An -> Bình relationship is allowed
  create forward(An, Bình) if absent
  create reverse(Bình, An) if absent
COMMIT
~~~

The **"if absent"** check must be enforced at write time, not just pre-checked outside the transaction. If two clients follow Bình from An concurrently, an unconditional `GET` then `INSERT` risks duplicates.

Even when a single-Region transaction commits, never assume items in other Regions or read replicas reflect it immediately; consistency scope depends on the specific engine.

### 13.2. Asynchronous Update Flow

When both directions do not need simultaneous instant visibility, choose an **authoritative source**:

~~~mermaid
flowchart TD
    A["API: An follows Bình"] --> B["Source FOLLOWS relationship"]
    B --> C["Outbox / CDC"]
    C --> D["Event stream"]
    D --> E["Reverse projection worker"]
    E --> F["followers_by_user"]
    F --> G["API: Bình's followers"]
~~~

The source accepts requests under its uniqueness/transaction rules; workers populate the reverse table from events. The reverse path may lag briefly. You need:

1. Reliable event emission after commit.
2. Protection against duplicate event processing.
3. Protection against older events overwriting newer ones.
4. Handling for delete/unfollow.
5. Backfill/rebuild and reconciliation capabilities.

### 13.3. Transactional Outbox

If the source database supports transactions, write the relationship and outbox event in the same transaction:

~~~text
transaction:
    CREATE FOLLOWS(An, Bình) if not exists
    INSERT OUTBOX(
        eventId = EVT-1001,
        relationId = REL-An-Binh,
        version = 1,
        type = FOLLOW_CREATED
    )
commit
~~~

A worker reads events from the outbox and updates the reverse table.

An outbox closes the gap where "the relationship committed but the app crashed before emitting an event", yet it does not solve everything automatically: workers can still redeliver events, lag, lack permissions, or hit projection errors.

### 13.4. Repairing Drift Between Directions

If source `R` has:

~~~text
(An, Bình) ACTIVE
~~~

while the reverse index lacks `An` in `followers[Bình]`, run a repair workflow:

~~~text
Read authoritative relationship
Compute expected reverse entry
Compare with actual reverse data
Insert missing entry or delete extra entry
Log root cause and processed version
~~~

Reconciling two copies without designating an authoritative source fails when they disagree: **you will not know which side is right**. There must be an authoritative source or explicit resolution rule.

## 14. Retries, Idempotency, and Event Ordering

### 14.1. Create Commands Can Be Sent Twice

Example:

~~~text
Client sends FOLLOW An -> Bình.
Server creates it successfully, but response is lost.
Client retries.
~~~

Using a deterministic business key `(tenantId, followerId, followedId)` with conditional insert, the retry receives "already exists". The application must distinguish **an already-applied identical intent** from **a genuine conflict** and respond appropriately.

A stable `eventId` or `idempotencyKey` helps trace operations. Yet simply putting `eventId` in JSON does not prevent double execution: enforce deduplication at **the point where side effects apply**.

### 14.2. Out-of-Order Events

Suppose:

~~~text
v1: An FOLLOWS Bình
v2: An UNFOLLOWS Bình
v3: An FOLLOWS Bình again
~~~

Due to retries or parallel workers, the reverse projection receives:

~~~text
v3 -> v1 -> v2
~~~

Applying updates unconditionally in arrival order leaves "An no longer follows Bình", even though the source is at v3.

Protection rule:

~~~text
Only apply event for relationId if:
    event.version > storedProjectionVersion
~~~

For projections that delete rows on removal, store a **version tombstone** or equivalent mechanism strong enough to block stale events from resurrecting deleted relationships.

### 14.3. One `relationId` or Multiple Follow Periods?

Two interpretations exist:

**A. Current relationship:** The pair `An–Bình` has one stable identity; follow/unfollow are state versions of the same relationship.

**B. Multi-period history:** Each follow spell has its own `relationId` or interval; the current relationship is derived from events.

If you want both "one ACTIVE edge" and full history, design keys and version rules accordingly. Never use the ID pair as the unique key across all historical records and then wonder why two valid periods cannot be stored.

## 15. Pagination and Ordering in Both Directions

### 15.1. Both Directions Can Require Different Sort Orders

The application may want:

- **An's following:** sorted by when An most recently started following.
- **Bình's followers:** sorted by when users most recently followed Bình.
- **Group members:** sorted by name or role.
- **Orders by customer:** newest first.
- **Orders by shop:** `PENDING` first, then by timestamp.

One sort key rarely serves every ordering. Auxiliary tables or secondary indexes must match the **filter + order + limit** of each API.

### 15.2. Cursors Need a Stable Tie-Breaker

If two users follow Bình at the exact same timestamp, a cursor containing only `createdAt` can skip or duplicate records. A sort key:

~~~text
(createdAt DESC, followerId ASC)
~~~

yields deterministic ordering on timestamp ties. With multi-period follow history from the same user, `relationId` may also be needed.

Avoid unbounded offsets on lists of millions of followers if the database does not support them efficiently. Depending on the engine, use:

- Driver paging state / cursor.
- Keyset pagination on the full sort key.
- DynamoDB `LastEvaluatedKey`.
- Redis `SSCAN` or sorted-set range pagination.

### 15.3. A Page Is Not Always a Frozen Snapshot

Between page 1 and page 2, users may follow or unfollow. Without a snapshot or consistent point-in-time mechanism, items may shift positions.

If a fixed list "as of time T" is required, define timestamps, versions, or engine-supported snapshot mechanisms; plain cursors alone do not guarantee snapshot isolation.

## 16. Hot Keys, Supernodes, and Load Distribution

### 16.1. One Endpoint Can Have Extreme Degree

Suppose Bình is a famous instructor with 2 million followers:

~~~text
followers[Bình] = [An, Dung, Hoa, ... 2,000,000 users]
~~~

If every entry lives in one partition or one massive set:

- Write load concentrates during follow/unfollow surges.
- Reading the entire list transfers enormous payloads.
- Partitions can grow oversized in wide-column systems.
- Deleting or reconciling massive entry counts becomes resource-heavy.

This is commonly called a **hot key / hot partition** or **supernode**, depending on the model.

### 16.2. Bucketing or Sharding the Reverse Direction

One option:

~~~text
followers:Bình:shard-0
followers:Bình:shard-1
followers:Bình:shard-2
...
followers:Bình:shard-15
~~~

Each follower maps to a shard via a stable hash of `followerId` (or `relationId` if multi-period). This spreads writes across partitions while complicating reads:

~~~text
Read shards 0..15
Merge results
Sort by time/ID
Paginate across multiple shards
~~~

**Trade-off:** Improves write distribution at the cost of read fan-out, request count, and multi-shard cursor state. Never shard impulsively if "newest followers" is a primary read path without a solid merge plan.

### 16.3. Scale and Relationship Ratios

A graph with 1 million users averaging 100 follows each has roughly 100 million directed edges. Storing both a forward and reverse item per edge produces roughly 200 million read-model items, before indexes and metadata.

\[
\text{Projection items} \approx
\text{Relationships} \times \text{directions stored separately}
\]

This is a model-level estimate, not exact disk storage. Item sizes, compression, replication, secondary indexes, and tombstones alter total cost substantially.

### 16.4. Counting Followers Need Not Read Every Entry

If an API only shows "Bình has 2 million followers", do not load the entire follower set/table on every request just to count. You can use:

- Engine-supported counts with acceptable cost within your data bounds.
- Intentionally maintained counters/aggregates.
- Approximate counts when allowed by the product.

However, **counters** must guard against retry double-counting and handle unfollows properly. Displayed follower counts may tolerate lag while authoritative relationship state enforces exact rules.

## 17. Security and Access Control on the Reverse Path

### 17.1. Reversing Queries Can Expose Sensitive Data

In an internal system, querying "Which employees belong to project P?" may be sensitive. Securing only the "My projects" API while forgetting "Project members" lets unauthorized users enumerate members.

**Both read directions** must enforce contextual and object-level authorization.

### 17.2. Tenant Scope

If IDs are reused across tenants:

~~~text
Tenant T1: user An
Tenant T2: user An
~~~

then a global `followers:An` key is invalid. Partition identifiers by tenant:

~~~text
followers:T1:An
followers:T2:An
~~~

Similarly, MongoDB unique indexes must include `tenantId` if uniqueness is per-tenant; DynamoDB PK/GSI and Cassandra partition keys must enforce the same boundary.

### 17.3. Account Deletion

When a user is deleted, you may need to clean up:

- Relationships where the user is the follower (outgoing edges).
- Relationships where the user is followed (incoming edges).
- Bidirectional read models.
- Follower/following counters.
- Caches, search indexes, notifications, and historical records.

The reverse lookup path helps locate incoming links to clean up, while workflows must also prevent stale events from **resurrecting** deleted edges or exposing deleted user identities.

## 18. Incidents and System Observability

### 18.1. One Direction Has Data, the Other Does Not

Example:

~~~text
GET following[An]   -> contains Bình
GET followers[Bình] -> missing An
~~~

Possible causes:

- Worker has not processed the event yet.
- Writing one projection failed.
- Event was dropped or expired past retention.
- Reverse index is eventually consistent and has not converged.
- Wrong `tenantId` or entity key.
- A delete workflow processed out of order.

Never "fix" this by adding the opposite `FOLLOWS Bình → An`; that is **corrupting business semantics in the wrong direction**.

### 18.2. Key Operational Metrics

| Metric | What It Detects |
|---|---|
| Forward/reverse mismatch count | Both directions do not hold the same relationship set |
| Projection lag | Reverse table lags behind source |
| Event backlog | Consumers falling behind |
| Retry / DLQ count | Events failing to complete |
| Version gap | Reverse table reflects stale version |
| Hot partition/key latency | An entity with extreme follower counts |
| Read p95/p99 | API latency in both directions |
| Storage/index size | Overhead from duplication |
| Repair success/failure | Ability to converge reverse views back to source |

### 18.3. Reconciling Against the Authoritative Source

Pseudocode:

~~~text
for each authoritative relation (a -> b):
    assert forward(a) contains b
    assert reverse(b) contains a

for each reverse entry (b <- a):
    verify authoritative relation (a -> b) exists

repair missing or stale entries with version protection
~~~

At very large scale, reconcile by bucket, version checkpoint, or sampling; scanning 100 million relationships at once is expensive. Define the **accuracy level and convergence SLA** the system commits to.

### 18.4. Rebuilding the Reverse Table

If `followers_by_user` is corrupted, rebuild from source:

1. Record a source change/CDC checkpoint.
2. Scan the source by partition and populate reverse entries.
3. Consume events occurring during the scan.
4. Reconcile versions/deletes so stale data does not overwrite newer state.
5. Verify counts, missing/extra keys, and lag.
6. Cut reads over to the rebuilt reverse table.

If you scan the source and only start listening for events **after the scan finishes**, changes during the scan window can be lost.

## 19. Choosing an Option for Each Scenario

| Scenario | Suggested Option | What to Verify |
|---|---|---|
| MongoDB relationship collection needing two directions & clear sort | One record + two compound indexes | Unique scope, sort order, index cost |
| DynamoDB where reverse-read lag is acceptable | One item + GSI | Eventual GSI, index keys, projections |
| DynamoDB needing two direct-read tables in one transaction | Two items + `TransactWriteItems` within supported limits | Transaction limits, retries, strong reads when needed |
| Cassandra/ScyllaDB with two distinct partition query patterns | Two tables keyed by each access path | Consistency, update/repair, hot partitions |
| Redis caching followers/following | Two keyed SETs/ZSETs | Multi-key atomicity, Cluster slots, persistence, memory |
| Multi-hop graph relationships | Graph database or suitable query model | Traversal complexity, supernodes, node degrees |
| Relationships governing permissions or money | Authoritative source with conditional writes/transactions | Never decide solely from an eventual reverse index |

Options are not mutually exclusive. For instance, MongoDB may hold the authoritative unique pair while Redis SETs cache follower lists or a search index powers profile discovery.

In such architectures, clearly document **which component is the source of truth, which are copies, how stale copies may get, and who repairs drift**.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `Bình → An` to serve reverse queries for `An → Bình` | Corrupts `FOLLOWS` meaning | Build a reverse index/lookup, not a reversed business edge |
| Storing only forward links despite frequent reverse reads | Full table scans or N+1 queries | Add a reverse index or lookup table |
| Writing two independent tables and assuming a transaction | One direction exists, the other is missing | Scoped transaction or event + repair |
| Reading a DynamoDB GSI expecting strong consistency | Newly created links appear missing | Accept eventual reads or verify base table |
| Issuing two Redis `SADD`s ignoring Cluster | Cross-slot/atomicity failures | Respect slot topology and authoritative source |
| Keying sets by `userId` when multi-attempt history is needed | Loses `enrollmentId`/follow spells | Assign per-instance identity and store history |
| Lacking unique pair protection at the source | Retries create duplicate records | Scoped unique index or conditional write |
| Old events overwriting newer events | Recently unfollowed links resurrect | Versioning/CAS/tombstones |
| Reading source first then writing unconditionally | Race conditions across concurrent clients | Enforce conditions at write time |
| Copying full profiles into every reverse entry | Massive write fan-out on profile edits | Store minimal fields; batch-lookup when appropriate |
| Reading all followers in one request | Huge payloads, overload | Pagination/cursors, separate aggregates |
| One partition for millions of followers | Hot key / large partition | Consider bucketing/sharding and merge costs |
| Omitting tenant from keys | Key collisions and data leaks | Tenant-scoped keys/indexes and authorization checks |
| Counting entries instead of distinct users | Wrong counts on repeat relationships | Pick the right unit and `DISTINCT`/IDs |
| No rebuild mechanism | Reverse table stays drifted long-term | CDC/checkpoints, reconciliation, and backfills |

## 21. Practice Exercises

### Exercise 1. Identify Relationship Directions

Given:

~~~text
An   FOLLOWS Bình
An   FOLLOWS Chi
Dung FOLLOWS Bình
Bình FOLLOWS An
~~~

Tasks:

1. Write the `following` and `followers` sets for each person.
2. Identify pairs that mutually follow each other.
3. Explain why `followers[Bình]` containing `An` does not imply creating an extra edge `Bình → An`.
4. Specify the query path when opening "Who follows Bình?".

**Hint:** `following[An]` contains Bình and Chi; `followers[Bình]` contains An and Dung. An and Bình mutually follow because **two opposing business edges** exist.

### Exercise 2. MongoDB Single Source, Two Indexes

An `enrollment` collection has:

~~~json
{
  "tenantId": "T1",
  "learnerId": "L001",
  "courseId": "C101",
  "enrollmentId": "E1001",
  "joinedAt": "2026-09-01T00:00:00Z",
  "status": "ACTIVE"
}
~~~

Design:

1. An index serving "courses of L001".
2. An index serving "learners of C101".
3. A uniqueness constraint preventing duplicate `enrollmentId` within a tenant.
4. A query returning the 20 newest enrollments by `courseId`.
5. How to keep multiple enrollments for the same `learnerId` and `courseId` without being blocked by a pair unique index.

**Hint:** Distinguish the identity of **one enrollment attempt** (`enrollmentId`) from the learner–course pair; use compound indexes leading with the filter field and `joinedAt` as the sort key.

### Exercise 3. Choosing Between a GSI and Two DynamoDB Items

An application requires:

- A user can follow many others.
- The "who I follow" API must read by primary key.
- The "who follows me" API can tolerate a few seconds of update lag.
- A security feature must accurately check **whether An currently follows Bình** during the request.

Choose the base item structure, GSI, and verification path for the security feature. Explain why querying an eventual GSI must not be the sole proof of instantaneous relationship state.

Next, change the requirement: **both lists must update in the same single-Region transaction, with low write volume**. How might the two-item model change the choice?

### Exercise 4. Cassandra Dual Read Tables

Given two tables:

~~~text
following_by_user(tenantId, followerId, followedId)
followers_by_user(tenantId, followedId, followerId)
~~~

Tasks:

1. Choose partition keys and clustering keys so querying one user avoids full-cluster scans.
2. Outline `INSERT` statements for `An → Bình` into both tables.
3. Describe the failure mode if only the first table write succeeds.
4. Propose a sync/repair approach.
5. If Bình has 10 million followers, what partition risks must be analyzed?

### Exercise 5. Retries and Unfollows

Event stream:

~~~text
v1: FOLLOW An -> Bình
v2: UNFOLLOW An -> Bình
v3: FOLLOW An -> Bình
~~~

The projection receives v3 first, v1 second, and v2 last.

Determine the correct final state and explain how to use versions/CAS or tombstones to avoid out-of-order overwrites. If historical follow periods must also be retained, how should schema identity change?

### Exercise 6. Calculating Projection Cost

A social network has 500,000 users, each following an average of 200 accounts.

1. Estimate total directed `FOLLOWS` relationships.
2. If storing one forward and one reverse item per relationship, how many projection items exist?
3. If each item averages 150 bytes of application payload, estimate raw storage excluding indexes and replication.
4. List factors making real operational storage larger than this calculation.

**Hint:**

\[
500,000 \times 200 = 100,000,000\ \text{relationships}.
\]

\[
100,000,000 \times 2 = 200,000,000\ \text{items}.
\]

At 150 bytes/item, raw payload is roughly 30 GB; in practice, add storage overhead, indexes, replication, partition metadata, tombstones, and additional attributes.

### Exercise 7. Authorization and Tenant-Aware Design

Two tenants T1 and T2 both have users with IDs `An` and `Bình`. T1 has `An → Bình`, while T2 does not.

Propose:

1. Forward/reverse keys isolating tenants.
2. Queries reading only authorized data.
3. Create/delete rules preventing users from spoofing `tenantId`.
4. How to handle reverse data when a user is deleted.

**Hint:** Tenant must be part of the key or partition/index scope and bound from verified authentication identity—never trust client-supplied `tenantId` for authorization.

## 22. Summary

**Reverse indexes or secondary lookup tables** solve the problem of **one relationship with multiple query starting points**. When storing `An → Bình`, we often need both "Who does An follow?" and "Who follows Bình?" without scanning every relationship.

Principles to remember:

1. **Reversing query direction does not mean reversing business direction.** A reverse lookup for `An → Bình` never creates `Bình → An`.
2. **One record with two indexes** is usually ideal when the database supports suitable indexing; **two tables / read models** fit when the two query patterns require separate partition keys.
3. **MongoDB compound indexes, DynamoDB GSIs, Cassandra dual tables, and Redis SET/ZSETs** have different sync guarantees, limits, and costs. Tie conclusions to the concrete engine and implementation.
4. **State consistency guarantees explicitly:** GSIs can lag; two independent writes can drift; transactions only protect within supported scopes.
5. **Give relationships proper identity:** source–target pair for a single current relationship; `relationId`/`enrollmentId` when multiple valid occurrences must be preserved.
6. **Guard against retries, out-of-order events, and resurrecting deleted records**, while preserving backfill and reconciliation capabilities.
7. **Cutting read scans usually increases write and storage costs.** For supernodes, fan-out, pagination, and privacy, measure real workloads before duplicating data.

The decisive question is not merely "Should we build a reverse table?" but rather: **Which keys do both APIs query by, what freshness is required, who owns the source data, and how do we guarantee all read paths reflect the exact same business relationship?**
