# Collections, Arrays, Sets, and Element Ordering in NoSQL

A program often stores **multiple values** in a single attribute: a list of lessons, classification tags, permission sets, or prioritized product rankings. In NoSQL, deciding whether to store these values as an **ordered array/list**, a **duplicate-free set**, a **key–value map**, or **multiple independent records** directly affects the schema, queries, update operations, and consistency.

For example, a course has lessons that must be taken in sequence:

~~~json
{
  "courseId": "course-01",
  "lessonIds": ["lesson-a", "lesson-b", "lesson-c"]
}
~~~

Meanwhile, the course's tags may only need to answer “does this course carry the Java and NoSQL tags?”:

~~~json
{
  "courseId": "course-01",
  "tags": ["java", "nosql"]
}
~~~

Both fields can be serialized as a **JSON array**, yet their **business contracts differ**: `lessonIds` must preserve order; `tags` typically requires uniqueness and has no positional meaning. Picking the wrong write operation can create duplicate tags, accidentally reorder lessons, or rely on an ordering the database does not guarantee.

This lesson clarifies the semantics of **collection, array/list, set, map, and ordered collection**, then applies them to data types and operations in MongoDB, Redis, Cassandra, and DynamoDB.

## 1. The Word “Collection” Has Multiple Meanings—Distinguish Them Early

In NoSQL literature, **collection** does not always refer to the same thing.

| Context | What “Collection” means | Example |
| --- | --- | --- |
| **Document database** | A named namespace holding many documents | The `courses` collection storing course documents in MongoDB |
| **Collection data type** | A multi-element value inside a field or data structure | `lessonIds` array, `tags` set, `preferences` map |
| **Programming language** | Abstraction for multi-element containers | `List<E>`, `Set<E>` in Java |
| **Key–value store native types** | Multi-element data structures managed under one key | Redis List, Redis Set, Redis Sorted Set |

**A MongoDB collection** and **a Redis Set** are not two names for the same structure. A MongoDB collection stores queryable, indexable documents; a Redis Set is a duplicate-free value structure stored at **a single Redis key**.

Do not confuse a database “collection” with an “in-memory Java collection” either. For instance, a Java `HashSet` may serialize to a **JSON array** and be saved in MongoDB. Uniqueness inside the Java `HashSet` **does not automatically become a uniqueness constraint on the database array**.

To study this cleanly, separate two levels:

~~~text
Level 1: storage-level record container
  Database
    └── collection: courses
           ├── document course-01
           └── document course-02

Level 2: multi-element field value inside a document
  course-01
    ├── lessonIds: ["lesson-a", "lesson-b"]  ← ordered array
    ├── tags: ["java", "nosql"]             ← array used as a set
    └── preferences: { "lang": "vi" }      ← object/map
~~~

The distinction between **record container** and **field type** is critical when designing indexes, partitioning, validation, and updates.

## 2. Classifying by Four Business Questions

Before choosing a structure, answer:

1. **Does order matter?** Lesson sequences, rankings, priorities, and playlists require order. Tags or skill groups often do not.
2. **Are duplicates valid?** Shopping carts usually store one line per SKU with a quantity; music playlists may intentionally repeat the same track; role/permission lists usually should not duplicate permissions.
3. **Are elements addressed by position or by identity?** `items[2]` is fragile under insertions/deletions before it, whereas `lineId = "L03"` stays stable.
4. **Can the list grow unboundedly and require independent querying?** A handful of tags can be embedded; millions of user activity events usually belong in separate records.

### Semantics Comparison Table

| Logical structure | Preserves order? | Allows duplicates? | Accessed by | Examples |
| --- | --- | --- | --- | --- |
| **Array/list/sequence** | Yes, element order is part of the value | Usually yes | Index, position, or element ID | Lesson sequence, workflow steps |
| **Set** | **Does not guarantee insertion order** under set semantics | No, per defined element equality rules | Membership: present/absent | Tags, roles, unique ID sets |
| **Sorted set / ordered set** | Yes, by **sort key / score** | Members usually unique; scores may tie | Value and rank/score | Leaderboards, priority queues |
| **Map/dictionary** | Do not rely on key order unless guaranteed by contract | Unique keys within the map | Key | Settings `theme → dark` |
| **Separate documents/rows** | No reliable intrinsic order | Depends on keys and constraints | Keys, indexes, queries, and sorts | Event logs, order items, comments |

“Ordered” here refers to **storage structure semantics**. Across documents in a collection, whatever order the engine happens to return is **not a contract guarantee**. To get deterministic order, **sort explicitly** on a stable field plus a tie-breaker key.

## 3. Arrays and Lists: Order Is Data

An **Array** holds a sequence of elements at positions 0, 1, 2, ... in many APIs. **List** in database products typically likewise models an ordered sequence, though insertion/removal/lookup mechanics and performance vary.

Example lesson sequence:

~~~json
{
  "_id": "course-01",
  "lessonIds": [
    "lesson-intro",
    "lesson-index",
    "lesson-query"
  ]
}
~~~

Here:

- Position 0 must be `lesson-intro`.
- Position 1 must be `lesson-index`.
- Position 2 must be `lesson-query`.
- Moving `lesson-query` first changes the meaning of the curriculum.

**Two arrays with the same values in different orders are not equivalent**:

~~~json
["lesson-intro", "lesson-index", "lesson-query"]
~~~

~~~json
["lesson-query", "lesson-index", "lesson-intro"]
~~~

They share the same set of values, yet represent different **sequences**. If `lessonIds` defines study order, only one sequence matches the product requirement.

### 3.1. Arrays Can Contain Duplicate Values

~~~json
{
  "_id": "playlist-01",
  "tracks": [
    "track-a",
    "track-b",
    "track-a"
  ]
}
~~~

If the playlist system lets users play track A twice, this data is valid. Using a **set** to store this sequence would drop one occurrence of `track-a` and lose its position.

Thus, “deduplication” is not an automatic improvement. It is only right when business rules require each value to appear at most once.

### 3.2. Arrays Can Contain Objects

~~~json
{
  "_id": "course-01",
  "lessons": [
    {
      "lessonId": "lesson-intro",
      "title": "Introduction to NoSQL",
      "durationMinutes": 15
    },
    {
      "lessonId": "lesson-index",
      "title": "Indexes",
      "durationMinutes": 25
    }
  ]
}
~~~

Each element is a nested object. In document modeling, this **embeds tightly coupled components sharing a lifecycle**.

If each lesson is edited by a separate team, carries large content, has separate permissions, or grows large in count, you can embed just an **ordered array of IDs** and store lesson bodies in a `lessons` collection. That is the **references with local ordering** strategy.

### 3.3. Array Index Is Not a Stable Identifier

Suppose `lesson-index` sits at `lessonIds[1]`. After inserting `lesson-setup` at the front, `lesson-index` shifts to index 2.

~~~text
Initially:
[0] lesson-intro
[1] lesson-index
[2] lesson-query

After prepending at the front:
[0] lesson-setup
[1] lesson-intro
[2] lesson-index
[3] lesson-query
~~~

An API editing a lesson should not rely long-term on “lesson #1” to identify the target object. Use an **immutable `lessonId`**, treating position as a mutable attribute.

## 4. Sets: Uniqueness Matters More Than Order

A **Set** models distinct elements. A member is either in the set or not; **issuing multiple requests to add the same element does not create duplicates**, according to the system's equality rules.

Example:

~~~text
Tags of course-01: {java, nosql, database}
Add "java" again: still {java, nosql, database}
~~~

Applications commonly use sets for:

- Tags and categories.
- User roles, permission scopes, feature flags.
- Selected, subscribed, or followed IDs when order does not matter.
- Devices currently belonging to a group.
- Processed keys for idempotency, paired with retention rules.

### 4.1. Sets Do Not Guarantee Display Order

If an engine returns members as:

~~~text
{java, nosql, database}
~~~

the next read may return:

~~~text
{database, java, nosql}
~~~

if the set type makes no ordering guarantee. Both outputs represent **the exact same set**.

Some implementations **sort internally** or return elements in a consistent pattern. That does not turn set semantics into “insertion order”: **if you want deterministic display order, sort explicitly by a clear criterion**.

### 4.2. “Equality” Must Be Defined

In a tag set, are `"Java"` and `"java"` the same element? That depends on **normalization** and comparison rules:

~~~text
Input: " Java ", "JAVA", "java"
Normalize per application policy:
  trim whitespace
  apply chosen case rule
  control Unicode/locale when needed
Resulting set:
  {"java"}
~~~

Never arbitrarily strip Vietnamese diacritics, normalize Unicode, or apply locale-dependent lowercasing if the product treats those strings as distinct identities. Document the contract: where whitespace is trimmed, whether comparison is case-sensitive, and whether empty tags are allowed.

For sets of **objects**, equality rules are trickier than for sets of strings. If the goal is “each user appears at most once,” use a **stable `userId`** as the set member rather than comparing full user objects.

### 4.3. Set Can Be a Logical Constraint Even When Stored as an Array

MongoDB has **BSON arrays**, not a separate BSON Set type analogous to Redis Sets. You can still model tags as an array and enforce “no duplicates.”

~~~json
{
  "_id": "course-01",
  "tags": ["java", "nosql", "database"]
}
~~~

Specialized update operators and application validation help maintain that rule. However, **an array does not magically become a set** merely because the field is named `tags`.

## 5. Sorted Set: Ordered by Criterion, Not Insertion Position

A **sorted set** keeps members unique while ordering them by a **score**, priority, or sort key.

Example leaderboard:

~~~text
Member          Score
usr-binh        200
usr-mai         350
usr-an          350
~~~

When two members tie on score, the system needs a **tie-breaker rule**. Some implementations break score ties lexicographically by member name; an application might instead require time-achieved or user ID.

Distinguish three concepts:

1. **Insertion order:** the order elements were added.
2. **Business order:** an explicit user-curated sequence, such as a lesson curriculum.
3. **Score order:** order computed from a numeric value such as points, priority, or deadline.

A set providing only uniqueness cannot answer “who is in first place?” A list preserving insertion order does not automatically re-rank itself when scores change. Pick the structure matching the **kind of ordering** the business needs.

## 6. Map / Dictionary: Collection by Key Rather Than Position

A **Map** stores key–value pairs:

~~~json
{
  "preferences": {
    "language": "vi",
    "theme": "dark",
    "timezone": "Asia/Ho_Chi_Minh"
  }
}
~~~

Access is `preferences.theme`, not “the second element of preferences.” Keys within the same object/map must follow the uniqueness rules of the format and storage engine.

Some tools preserve field order during serialization, yet **object/map key order must not be relied upon for business ordering** unless the specific engine guarantees it and the model explicitly relies on it. In JSON, object member order must not be interpreted as “first step” or “highest priority.”

If the application needs an ordered list of workflow steps, use:

~~~json
{
  "steps": [
    { "id": "verify", "name": "Verify" },
    { "id": "approve", "name": "Approve" },
    { "id": "publish", "name": "Publish" }
  ]
}
~~~

rather than assigning ordering semantics to the keys of:

~~~json
{
  "steps": {
    "verify": {},
    "approve": {},
    "publish": {}
  }
}
~~~

Maps fit when keys have **stable identities** and need direct lookup; lists fit when **relative order between elements** is part of the data.

## 7. Four States of a Collection Field

For a `tags` field, these four states are distinct:

~~~json
{ "_id": "course-a" }
~~~

~~~json
{ "_id": "course-b", "tags": null }
~~~

~~~json
{ "_id": "course-c", "tags": [] }
~~~

~~~json
{ "_id": "course-d", "tags": ["java"] }
~~~

| State | Possible intended meaning |
| --- | --- |
| **Missing field** | Data not yet provided or legacy-schema record |
| **`null`** | Value unspecified or explicitly set to null |
| **`[]`** | An empty collection, explicitly known to have zero elements |
| **Non-empty array** | Stores a list/set of values |

Do not assume **missing = null = empty list** if the business uses them for different states. When designing an API, decide whether to normalize to an empty array for client convenience, and whether normalization happens on write, on read, or via migration.

**Some engines with native sets do not allow empty sets.** In such engines, “no members” may need to be represented by omitting the field or using a different structure. Never assume collection types across all NoSQL engines obey JSON array rules.

## 8. MongoDB: Arrays and Insert, Delete, and Update Operations

The following examples use `mongosh` and an isolated test database. Commands modify only an illustrative collection. In production, avoid running collection drops or bulk updates without verifying data first.

### 8.1. Creating the Test Document

~~~javascript
const lab = db.getSiblingDB("nosql_collections_lab");

lab.courses.drop();

lab.courses.insertOne({
  _id: "course-01",
  title: "NoSQL Basics",
  lessonIds: ["lesson-intro", "lesson-index", "lesson-query"],
  tags: ["java", "nosql"],
  lessons: [
    { lessonId: "lesson-intro", minutes: 10, published: true },
    { lessonId: "lesson-index", minutes: 20, published: true },
    { lessonId: "lesson-query", minutes: 25, published: false }
  ],
  preferences: {
    language: "vi",
    theme: "dark"
  },
  version: 1
});

printjson(lab.courses.findOne({ _id: "course-01" }));
~~~

The document demonstrates three shapes:

- `lessonIds`: **ordered** array of IDs.
- `tags`: array that the application treats as a **set**.
- `preferences`: object/map.
- `lessons`: **array of embedded documents**, where each element carries `lessonId` for position-independent identity.

### 8.2. `$push`: Appending Elements to the End of an Array

~~~javascript
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $push: {
      lessonIds: "lesson-review"
    }
  }
);
~~~

`$push` appends the value to the array even if it **already exists**. If a request is retried after a timeout, the array can end up containing `"lesson-review"` twice. Therefore, for lists where lessons must not repeat, add **idempotency or an explicit guard**, rather than trusting `$push` to prevent duplicates.

### 8.3. `$addToSet`: Adding Members Only If Absent

~~~javascript
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $addToSet: {
      tags: "java"
    }
  }
);

// Add multiple values using $each.
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $addToSet: {
      tags: { $each: ["database", "java", "redis"] }
    }
  }
);
~~~

`$addToSet` only inserts **values not already present** in the array under MongoDB comparison rules. Several common pitfalls:

1. It **does not remove duplicates that already exist**.
2. If applied to a field containing a non-array value, the operation errors rather than converting it to an array.
3. It **does not guarantee insertion order** of newly added values.
4. For **embedded documents**, equality depends on the entire document content and field order; do not rely on it to enforce uniqueness by a single field like `lessonId`.
5. It **does not automatically normalize** `"Java"` and `"java"` into the same tag.

This highlights why `$addToSet` is an **array update operator**, not something that turns `tags` into an independent native Set type with full set guarantees.

### 8.4. `$pull`: Removing Elements by Value or Condition

~~~javascript
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $pull: {
      tags: "redis"
    }
  }
);
~~~

For an array of objects:

~~~javascript
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $pull: {
      lessons: { lessonId: "lesson-query" }
    }
  }
);
~~~

`$pull` removes **every matching element** from the array. If you intend to remove exactly one logical entity, enforce uniqueness of `lessonId` within the array or use a separate collection with its own key.

### 8.5. `$pop` and First/Last Position

In MongoDB:

~~~javascript
// Remove the last element.
lab.courses.updateOne(
  { _id: "course-01" },
  { $pop: { lessonIds: 1 } }
);

// Remove the first element.
lab.courses.updateOne(
  { _id: "course-01" },
  { $pop: { lessonIds: -1 } }
);
~~~

`$pop` removes by **position**, not by ID. If another writer just reordered the array, `$pop` can delete the wrong item from a business standpoint. To delete a specific lesson, target it by `lessonId`.

### 8.6. Inserting at a Specific Position

MongoDB supports the `$position` modifier when using `$push` with `$each`:

~~~javascript
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $push: {
      lessonIds: {
        $each: ["lesson-setup"],
        $position: 0
      }
    }
  }
);
~~~

This inserts `lesson-setup` at index 0 and shifts existing elements right. It is an **order-aware operation**. However, if the application must prevent duplicates and concurrent conflicts, add preconditions/version checks or idempotent operation IDs.

### 8.7. MongoDB `$sort` on Arrays Is Not User-Curated Ordering

The `$sort` modifier inside `$push` can sort array elements by a rule:

~~~javascript
// Standalone example: sort scores array ascending numerically.
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $push: {
      scores: {
        $each: [80, 60, 90],
        $sort: 1
      }
    }
  }
);
~~~

This creates/sorts `scores` numerically. By contrast, **lesson order** is usually chosen manually by an author, not sorted alphabetically/numerically by ID. Never use `$sort` on IDs to “clean up” such a list, as it destroys curriculum ordering.

MongoDB also supports `$slice` with `$push` and `$each` to cap retained elements; that technique is useful for **bounded recent arrays**, not as a replacement for full history.

## 9. MongoDB: Querying Arrays and Membership Semantics

### 9.1. Checking Element Membership

~~~javascript
// Find courses containing tag "nosql".
lab.courses.find({
  tags: "nosql"
});
~~~

For arrays of scalar values, this matches any document whose array contains `"nosql"`. This is a **membership** query, not comparing the entire array to a string.

### 9.2. Checking for Multiple Elements

~~~javascript
// Courses containing both tags.
lab.courses.find({
  tags: { $all: ["java", "nosql"] }
});
~~~

`$all` is useful when checking **set inclusion** of multiple members. It neither forces the array to have exactly two elements nor requires a specific order.

Conversely, matching the **exact array**:

~~~javascript
lab.courses.find({
  lessonIds: [
    "lesson-intro",
    "lesson-index",
    "lesson-query"
  ]
});
~~~

matches **array structure and exact element order**, not merely whether those three members exist anywhere in the array. Since earlier update commands modified `lessonIds`, this query may no longer match after testing inserts/deletes; re-run the seed script to check the initial state.

### 9.3. `$size` and Element Count Conditions

~~~javascript
lab.courses.find({
  tags: { $size: 2 }
});
~~~

`$size` checks array length; it does not count **distinct members** if the array contains duplicates. For example, `["java", "java"]` has length 2 yet only one distinct value.

To enforce duplicate-free arrays in historical data, use validation, audit queries, or data cleanup migrations; `$size` alone cannot detect duplicates.

### 9.4. `$elemMatch`: Two Conditions on the Same Element

An array of lesson objects:

~~~json
[
  { "lessonId": "lesson-intro", "minutes": 10, "published": true },
  { "lessonId": "lesson-query", "minutes": 25, "published": false }
]
~~~

The query below can match across **two different elements**:

~~~javascript
lab.courses.find({
  "lessons.published": true,
  "lessons.minutes": { $gte: 20 }
});
~~~

One published lesson might be 10 minutes long while an unpublished lesson is 25 minutes long. To match **a single lesson that is both published and ≥ 20 minutes**, use:

~~~javascript
lab.courses.find({
  lessons: {
    $elemMatch: {
      published: true,
      minutes: { $gte: 20 }
    }
  }
});
~~~

The difference between **“the array has some element matching A and some element matching B”** and **“there exists a single element matching both A and B”** is crucial for arrays of objects. A document can satisfy the first query without satisfying the second.

## 10. Updating Elements by ID, Not Temporary Index

Suppose an editor wants to change the duration of `lesson-index` from 20 to 30 minutes. Using `lessons.1.minutes` is only right while that element stays at index 1. If someone else reorders the array, the update hits the wrong lesson.

Use **array filters**:

~~~javascript
lab.courses.updateOne(
  { _id: "course-01" },
  {
    $set: {
      "lessons.$[lesson].minutes": 30
    }
  },
  {
    arrayFilters: [
      { "lesson.lessonId": "lesson-index" }
    ]
  }
);
~~~

`$[lesson]` targets every element matching the filter. If duplicate `lessonId` entries exist, all matching entries update. Thus, **uniqueness of `lessonId` within a course** must still be enforced by the application.

For attribute updates, targeting by **identity** is generally far safer than targeting by **position**. When reordering, the array sequence or `position` field itself is the business data being updated.

## 11. Element Ordering Under Concurrent Writes

The requirement “move lesson C to the front” sounds simple, yet two concurrent operations can collide:

~~~text
Initial state, version 7:
[A, B, C]

Editor 1 wants:
[C, A, B]

Editor 2 wants:
[B, A, C]
~~~

If both read version 7 and overwrite the whole array, the second write overwrites the first editor's change. A common mitigation is **optimistic concurrency control** with a `version` field.

### 11.1. Conditional Full-Sequence Update

~~~javascript
const result = lab.courses.updateOne(
  {
    _id: "course-01",
    version: 7
  },
  {
    $set: {
      lessonIds: [
        "lesson-query",
        "lesson-intro",
        "lesson-index"
      ]
    },
    $inc: {
      version: 1
    }
  }
);

if (result.matchedCount === 0) {
  print("Conflict: reload course before retrying.");
}
~~~

This example assumes the document is at version 7; the seed data earlier started at version 1, so adjust `version` to match the current document state if running verbatim. The key idea is the **version condition**, not the literal number.

Once Editor 1 advances version 7 → 8, Editor 2's write conditioned on version 7 matches zero documents. The application should **reload the latest order**, let the user resolve the conflict, or apply an explicit merge policy—never silently overwrite.

### 11.2. Modeling Order with a `position` Field

When element counts are large or each lesson is its own independent document, you can store:

~~~json
{
  "_id": "course-01|lesson-index",
  "courseId": "course-01",
  "lessonId": "lesson-index",
  "position": 200
}
~~~

Query sorted by `position ASC`, with `lessonId ASC` as a tie-breaker if positions collide.

Advantage: you can update a single element's position without rewriting a huge array. Trade-offs:

- Must handle **position collisions** if two writers insert at the same slot.
- Using spaced numbers like 100, 200, 300 eventually requires **rebalancing/renumbering** when gaps fill up.
- If positions must be contiguous 1, 2, 3, prepending forces updating many records.
- Repositioning multiple lessons spans **multiple documents**, lacking the automatic single-document atomicity of an embedded array.
- Requires keyset pagination over a total order such as `(position, lessonId)`.

Never use `updatedAt` or physical storage order to infer editorial order, as they measure something completely different.

### 11.3. Fractional Indexing and Precision Risks

Another strategy assigns sort keys halfway between two neighbors:

~~~text
A: 100
B: 200

Insert X between them:
A: 100
X: 150
B: 200
~~~

Repeatedly inserting into shrinking intervals eventually hits floating-point precision limits or key collisions. **Fractional indexing**, **lexicographic order keys**, or CRDT list structures solve more complex collaborative editing cases, yet require coordination, deduplication, and periodic rebalancing.

For many smaller applications, a **versioned ID array** is simpler and more reliable than a complex distributed ordering scheme.

## 12. Redis: List, Set, and Sorted Set Are Three Different Data Types

Redis provides data structures managed under individual keys. They are not document collections like MongoDB's.

### 12.1. Redis List: Ordered, Allows Duplicates

~~~redis
RPUSH course:01:lessons lesson-intro lesson-index lesson-query
LRANGE course:01:lessons 0 -1
~~~

`RPUSH` appends to the tail. `LRANGE 0 -1` reads all elements in current order. Redis List suits ordered sequences at the key level, though it is not optimal for arbitrary random-access edits in the middle of very long lists.

~~~redis
LPUSH notifications:u01 alert-3
LRANGE notifications:u01 0 9
~~~

`LPUSH` prepends to the head, making “newest first” feeds convenient. However, repeating the same `LPUSH` creates duplicate entries; add idempotency if duplicate notifications are forbidden.

### 12.2. Redis Set: Unique Members, No Insertion Order

~~~redis
SADD course:01:tags java nosql database
SADD course:01:tags java
SISMEMBER course:01:tags java
SMEMBERS course:01:tags
SCARD course:01:tags
~~~

- `SADD` adds new members without creating duplicates if already present.
- `SISMEMBER` checks membership.
- `SMEMBERS` returns members with **no guaranteed order**.
- `SCARD` returns the unique member count.

Never use `SMEMBERS` order to determine lesson sequence. To display tags alphabetically, sort them in the application after reading; that is a computed display order, **not the set's storage/insertion order**.

### 12.3. Redis Sorted Set: Unique Members, Ordered by Score

~~~redis
ZADD leaderboard:course-01 150 usr-an 280 usr-mai 220 usr-binh

ZRANGE leaderboard:course-01 0 -1 WITHSCORES

ZREVRANGE leaderboard:course-01 0 2 WITHSCORES
~~~

`ZADD` associates a score with each member. Re-adding the same member with a new score updates its score under default flags rather than creating two independent copies of that member.

Redis Sorted Sets rank by score; when scores tie, member ordering follows Redis's lexicographical rules, **not click order or request arrival order**. If business logic needs another tie-breaker, design the data and sort keys accordingly.

### 12.4. Redis Stream Is Not a List

Redis Streams store ID-stamped entries tailored for event logs and consumer groups; that serves a different purpose than a general-purpose mutable List. Never treat **List**, **Stream**, and **Sorted Set** as interchangeable names for “ordered structures.”

## 13. Cassandra CQL: `list`, `set`, and `map` at the Column Level

In CQL wide-column modeling, a column can hold a collection type such as `list<T>`, `set<T>`, or `map<K,V>`. Illustrative example:

~~~sql
CREATE TABLE course_metadata (
    course_id text PRIMARY KEY,
    lesson_ids list<text>,
    tags set<text>,
    preferences map<text, text>
);
~~~

Inserting a record:

~~~sql
INSERT INTO course_metadata (
    course_id, lesson_ids, tags, preferences
) VALUES (
    'course-01',
    ['lesson-intro', 'lesson-index', 'lesson-query'],
    {'java', 'nosql'},
    {'language': 'vi', 'theme': 'dark'}
);
~~~

The columns carry distinct semantics:

- `lesson_ids list<text>`: **ordered**, allows duplicates per list semantics.
- `tags set<text>`: **duplicate-free**, does not record user insertion order.
- `preferences map<text, text>`: values looked up by key.

### 13.1. Updating Collections in CQL

Illustrative operations:

~~~sql
UPDATE course_metadata
SET lesson_ids = lesson_ids + ['lesson-review']
WHERE course_id = 'course-01';

UPDATE course_metadata
SET tags = tags + {'redis'}
WHERE course_id = 'course-01';

UPDATE course_metadata
SET tags = tags - {'nosql'}
WHERE course_id = 'course-01';
~~~

Performance semantics, concurrent update behavior, recommended maximum sizes, and collection mutation caveats in Cassandra depend on the exact version and data structure. Never use a CQL `list` to store an **unbounded event log** just because lists hold multiple elements.

For very long, frequently growing sequences, model **each element as its own row** partitioned appropriately and ordered by clustering columns, rather than stuffing a huge collection value into a single row. Query order then relies on clustering design and read predicates rather than list element position.

### 13.2. Do Not Confuse Set Ordering with “Insertion Order”

An engine may store/return set members in **value-comparison order** for certain operations, yet **sets still do not guarantee insertion order**. When lessons require an author-chosen sequence, store explicit sequence/position data.

Also distinguish a **CQL collection column** from a **table**: a set column inside one row is not an independently queryable and paginatable sub-table of millions of rows.

## 14. DynamoDB: Lists and Sets Have Distinct Semantics

DynamoDB provides attribute types such as:

- **L (List):** ordered sequence; elements may have mixed types.
- **M (Map):** nested named attributes.
- **SS (String Set), NS (Number Set), BS (Binary Set):** unordered, duplicate-free sets of values sharing a supported scalar type.

Illustrative DynamoDB JSON wire representation for an item:

~~~json
{
  "PK": { "S": "COURSE#01" },
  "SK": { "S": "META" },
  "lessonIds": {
    "L": [
      { "S": "lesson-intro" },
      { "S": "lesson-index" },
      { "S": "lesson-query" }
    ]
  },
  "tags": {
    "SS": ["java", "nosql"]
  },
  "preferences": {
    "M": {
      "language": { "S": "vi" },
      "theme": { "S": "dark" }
    }
  }
}
~~~

This is **type-annotated wire-format JSON**, not ordinary application JSON. SDK document mappers convert between language objects/lists and DynamoDB types, yet storage semantics must still be understood.

Key points to remember:

1. **Sets do not preserve order**; the element order of `SS` in JSON responses must not be treated as business order.
2. DynamoDB sets do not accept **empty sets** as valid set values, whereas Lists and Maps may be empty per service rules.
3. DynamoDB supports `ADD`/`DELETE` operations on sets in applicable cases, and list updates such as `list_append`. Do not assume both types support identical operations.
4. A List attribute is positionally ordered, yet **index-based modifications** under concurrent writers need preconditions/versions to avoid overwrites.
5. Items have strict size limits; an ever-growing list or map will hit scalability limits.

In DynamoDB, primary query paths revolve around **partition keys, sort keys, and secondary indexes**. A List/Set attribute **does not automatically enable efficient queries across items by individual list elements** unless paired with an appropriate index or data model.

## 15. Uniqueness Within Which Scope?

Distinguish **uniqueness among elements within one field** from **uniqueness across multiple documents/rows**.

Consider two courses:

~~~json
{
  "_id": "course-a",
  "tags": ["java", "nosql"]
}
~~~

~~~json
{
  "_id": "course-b",
  "tags": ["java", "database"]
}
~~~

Within each course, tags do not repeat. Yet `"java"` appears in **multiple courses**; that is not a duplicate to delete. Uniqueness scope is **within a single course's `tags`**, not across the entire collection.

Conversely, for “each user can enroll in a course only once,” uniqueness applies to the pair:

~~~text
(userId, courseId)
~~~

A separate collection expresses this naturally:

~~~json
{
  "_id": "course-01|usr-007",
  "courseId": "course-01",
  "userId": "usr-007",
  "enrolledAt": "2026-11-14T08:00:00Z"
}
~~~

**Never assume a unique index on an array field prevents duplicate values inside that single array.** In MongoDB, a unique multikey index enforces uniqueness *across documents* for indexed keys; duplicate entries inside an array of the **same document** are not prevented the way newcomers often assume.

To enforce that a tag appears at most once per course, use conditional update operators, input normalization, validation, and data cleanup; or split into separate documents keyed uniquely by `(courseId, tag)`.

## 16. When Embedded Arrays Are No Longer Suitable

A small array read alongside its parent document is convenient, yet not every one-to-many relationship should be embedded.

### Growth Example

Suppose each user has:

- 5–20 skill tags.
- 10 favorite lessons.
- 500,000 activity events.
- 100,000 notifications.
- A user-ordered list of 50 workflow steps.

Do not use the same storage structure for all five.

| Data | Structure worth considering | Reason |
| --- | --- | --- |
| Skill tags | Set or small array managed as a set | Few elements, membership matters |
| Favorite lessons | Small ID set or separate join collection | Needs uniqueness, may need independent queries |
| Activity events | Separate rows/documents with time keys | Grows continuously; needs pagination, retention, and indexes |
| Notifications | Separate collection or bounded recent window in document | Independent read/unread state and growing volume |
| Workflow steps | Ordered array + version or rows with `position` | Order is core business data |

When an array grows unboundedly, common problems arise:

1. **Document/item size limits** of the database engine.
2. **Read amplification** when fetching a large payload just to read a few items.
3. **Write amplification** and lock/contention on a “hot” document.
4. **Pagination difficulty** and inability to query elements independently.
5. **Inability to attach per-element permissions, TTLs, or dedicated indexes.**
6. **Partitioning bottlenecks** when all elements are glued to one parent key.

For example, MongoDB enforces a BSON document size limit (typically 16 MiB per document), and DynamoDB enforces its own item size limit. **Never treat the maximum limit as a design target**; a document well below the hard limit can still hurt workload performance.

## 17. Remodeling Large Relationships with a Join Collection

Instead of embedding every follower of a course:

~~~json
{
  "_id": "course-01",
  "followerIds": [
    "... hundreds of thousands of IDs ..."
  ]
}
~~~

store one record per relationship:

~~~json
{
  "_id": "course-01|usr-007",
  "courseId": "course-01",
  "userId": "usr-007",
  "followedAt": "2026-11-14T08:00:00Z"
}
~~~

To list the newest followers:

~~~javascript
// Dedicated collection for follow relationships:
lab.course_follows.createIndex({
  courseId: 1,
  followedAt: -1,
  _id: -1
});

lab.course_follows.find({
  courseId: "course-01"
})
  .sort({ followedAt: -1, _id: -1 })
  .limit(20)
  .toArray();
~~~

Here ordering is determined by **`followedAt` then `_id`**, not an array index. Keyset pagination over the sort pair scales cleanly for large datasets.

Note that `course_follows` was not seeded in the earlier lab setup. These commands illustrate index and query design for a separate relationship collection, not pre-populated data.

### 17.1. Can a User Appear Twice?

If `(courseId, userId)` must be unique, use a deterministic composite key or unique index (where supported). If business logic lets users **unfollow and re-follow**, decide:

- One current-state relationship, updating `followedAt` when re-followed?
- Or storing **full follow/unfollow history** as multiple events each with its own `eventId`?

This is the difference between a **current-state set** and an **ordered event log**, not merely JSON formatting.

## 18. Schema Validation for Collection Fields

A flexible schema still benefits from explicit data rules.

Suppose the course contract specifies:

~~~text
courseId:
  required, stable identifier

lessonIds:
  list of string IDs
  ordered
  each lessonId appears at most once (enforced by app contract)
  maximum 200 elements in current embedded model

tags:
  normalized tag set
  unique under agreed comparison rules
  maximum 30 members
  order is meaningless

preferences:
  small map with allowed keys
  only defined value types
~~~

Some rules fit inside a **database schema validator**; others belong in the application, especially **uniqueness of ID sets** and business ordering validity.

### 18.1. Type and Structural Constraints

For `lessonIds`, you can require:

- Field is an **array**.
- Every element is a **string**.
- No empty strings.
- Element count within bounds.
- No duplicate IDs if business rules forbid them.
- Referenced IDs point to existing lessons the user can access.

The database can verify basic types and bounds; “all referenced IDs exist in another collection” generally requires application checks or transactions. Never assume storing an array of IDs creates a **foreign key**.

### 18.2. Ordering Constraints

An ordered array does not automatically guarantee **valid curriculum logic**. For instance, an advanced lesson may have to follow a foundational lesson. That is a business-level constraint:

~~~text
lesson-prerequisite must precede lesson-advanced
~~~

Store prerequisite metadata and validate dependency order algorithmically. Array order merely reflects the current state, not proof that the sequence is valid.

### 18.3. Migrating Schema from List to Set

Suppose the legacy system stored:

~~~json
["Java", "java", "NoSQL", "nosql"]
~~~

After standardizing on case-insensitive tags, we want a deduplicated canonical set:

~~~json
["java", "nosql"]
~~~

The migration must:

1. Publish the normalization policy.
2. Run an **idempotent** transformation.
3. Handle `null`, missing fields, and wrong types.
4. Update new writers so legacy forms are not reintroduced.
5. Reconcile duplicate/mismatch counts after conversion.
6. If switching to a database-native set, note that **losing insertion order** is intentional.

Never convert an ordered lesson list into a set just to remove duplicates: it destroys essential ordering information.

## 19. Atomicity and Idempotency of Collection Operations

Some collection updates occur **within a single document/item**. In MongoDB, single-document updates are atomic. Yet that alone does not make all business operations safe.

### 19.1. Two Different Operation Behaviors Under Retries

**Value-idempotent operation:**

~~~text
Add tag "java" to set
Retry multiple times → "java" still appears once
~~~

**Non-idempotent operation by default:**

~~~text
Append "lesson-a" to end of list
Retry twice → ["lesson-a", "lesson-a"] can appear
~~~

When requests retry after timeouts, distinguish:

- **Target-state updates:** “set `lessonIds` to sequence X” guarded by `version`.
- **Action commands:** “insert lesson X at position Y” with a unique operation ID.
- **Guarded constraints:** “add X only if absent,” accounting for concurrency.
- **Set mutations:** set membership often tolerates repeated add/remove, provided it matches product semantics.

### 19.2. Per-Element Uniqueness Does Not Solve Multi-Document Races

If enrollments live in a separate collection, two concurrent requests can both check “not enrolled yet” and both insert a document. A read-before-write check is not enough. Enforce a **unique key** or conditional insert in the database to protect `(courseId, userId)`.

Similarly, if separate documents carry a `position` field, two writers can simultaneously pick position 200. Use constraints/transactions or collision resolution rather than sorting only on the client.

## 20. Indexes and Queries on Arrays and Sets

A multi-valued field often needs “contains this value” queries. In MongoDB:

~~~javascript
lab.courses.createIndex({ tags: 1 });

lab.courses.find({
  tags: "java"
});
~~~

When indexing an array field, MongoDB builds a **multikey index**. This is an access path for membership queries; it does not turn the field into a native Set or deduplicate elements inside a document.

Keep these query types distinct:

| Question | Semantics | Example query |
| --- | --- | --- |
| Contains `"java"`? | Membership | `{tags: "java"}` |
| Contains both `"java"` and `"nosql"`? | Set inclusion | `{tags: {$all: ["java","nosql"]}}` |
| Array has exact length 3? | Sequence length | `{tags: {$size: 3}}` |
| Whole sequence equals `[A,B,C]`? | Ordered equality | `{lessonIds: ["A","B","C"]}` |
| Same lesson is published and ≥ 20 min? | Predicate on **same element** | `$elemMatch` |
| Element at index 1? | Positional access | Index-path query if schema genuinely needs it |

If the app frequently asks “which courses have tag X?” across millions of courses, an array index may work well. However, if complex per-tag analytics, high update rates, or massive scale are needed, a join collection `(tag, courseId)` may fit better.

**In-memory Set lookup complexity** differs from **database array query cost**. Do not cite `HashSet.contains` O(1) complexity and assume every `tags = X` MongoDB query is O(1); real cost depends on index traversal, cardinality, document size, and I/O.

## 21. Interacting with Java Applications: `List` and `Set` Do Not Automatically Enforce Schema

Java provides common interfaces:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class CollectionSemantics {
    public static void main(String[] args) {
        List<String> lessons = new ArrayList<>();
        lessons.add("intro");
        lessons.add("query");
        lessons.add("intro");
        System.out.println(lessons); // [intro, query, intro]

        Set<String> tags = new HashSet<>();
        tags.add("java");
        tags.add("nosql");
        tags.add("java");
        System.out.println(tags.size()); // 2

        Set<String> orderedTags = new LinkedHashSet<>();
        orderedTags.add("java");
        orderedTags.add("nosql");
        System.out.println(orderedTags); // [java, nosql]
    }
}
~~~

Implications:

- `List` preserves element position and allows duplicates.
- `HashSet` deduplicates via `equals`/`hashCode` and **guarantees no iteration order**.
- `LinkedHashSet` preserves **insertion order inside Java**, yet if persisted to an **unordered native Set** in the database, do not expect that order to survive a round-trip read.

When mapping between Java objects and databases:

1. Pick the DB field type matching semantics: BSON array, Redis Set, DynamoDB SS, Cassandra set, etc.
2. Verify serializers/mappers preserve **types and ordering** per contract.
3. Verify element equality semantics across reads/writes (strings, numbers, objects).
4. Define null/empty/missing behavior.
5. Never let in-memory Java collection choices substitute for **storage constraints**.

An API accepting `List<String>` does not prove stored database elements are unique. Conversely, a Redis Set field cannot reconstruct user-selected ordering simply because the Java client returns elements in a `List`.

## 22. Choosing Structures Using a Decision Table

| Business requirement | Good initial structure | Reason |
| --- | --- | --- |
| Course has 12 ordered lessons | **Array/list** of `lessonId`s | Order is part of the data |
| Music playlist allows repeating tracks | **List** allowing duplicates | Repetition is intentional |
| Course tags must be unique | **Set**, or array managed as a set | Membership and uniqueness matter more than position |
| Score-based leaderboard | **Sorted Set** or scored table + sort | Ordered by score, needs tie-breaker |
| Settings by attribute name | **Map/object** | Accessed by key |
| 500,000 comments on a post | **Separate collection/rows** | Independent pagination, growth, and updates |
| Chronological event history | **Multiple event records** with timestamp + ID | Durable ordering, pagination, retention |
| User permissions list | **Set or constrained join records** | Unique; authorization checks do not depend on order |
| Course enrollment join/leave history | **Event log + current state** | Current-state set cannot replace history |
| Collaborative workflow reordering | **Ordered list + version** or position-keyed items | Prevents lost updates and surfaces conflicts |

Base decisions on **maximum size, read/write frequency, query patterns, permissions, lifecycle, and consistency**—not merely which syntax is shortest.

## 23. Common Design Mistakes

### 23.1. Using a Set to Store User-Chosen Order

A drag-and-drop UI reorders lessons, yet the backend saves them in a Redis Set. Subsequent reads may return a different order. Fix: use a **List, Sorted Set with order keys, or positioned records** per contract.

### 23.2. Using a List for Elements That Must Be Unique

An “add tag” request retries after timeout and `$push` produces `["java", "java"]`. Fix: normalize tags, use `$addToSet` or appropriate native sets/unique keys, and clean existing duplicates.

### 23.3. Assuming Document Return Order Is Stable

Running `find({status:"PUBLISHED"})` without a sort and displaying results in raw DB return order. Order can change whenever indexes, query plans, or data shift. Fix: **sort explicitly** by business fields plus a tie-breaker.

### 23.4. Using Array Indexes as Element IDs

A client sends “edit the 2nd lesson,” while another editor prepended a lesson. Indexing hits the wrong element. Fix: target by stable `lessonId`, using index only for display/reordering.

### 23.5. Creating an Unboundedly Growing Array

Embedding all orders and history inside the user document. As data grows, every read/write degrades and risks hitting storage size limits. Fix: extract independent records with query keys and pagination.

### 23.6. Believing JSON Objects Have “Key Order”

Relying on key order inside `preferences` to define workflow steps. Fix: use an ordered list or `position` field; objects/maps should represent key lookups unless contracted otherwise.

### 23.7. Leaving Null/Missing/Empty Semantics Undefined

New code writes `tags: []`, legacy documents lack `tags`, and queries behave inconsistently. Fix: explicit schema contracts and migration/compatibility handling.

### 23.8. Thinking a Unique Index Deduplicates Inside an Array

A unique multikey index does not deduplicate elements within a single document's array. Fix: validators, `$addToSet`/cleanup, or separate relationship documents with properly scoped unique keys.

### 23.9. Converting a Native Set to a List in APIs and Relying on Accidental Order

An app reads a DynamoDB `SS` or Redis Set and renders in the returned order. That order is unstable; APIs must sort explicitly whenever display order must be deterministic.

### 23.10. Overwriting Whole Arrays Without Version Checks

Two users drag-and-drop simultaneously; the second write silently clobbers the first. Fix: optimistic concurrency, conflict resolution rules, or collaborative data structures as required.

## 24. Practice Exercises

### Exercise 1: Choosing the Data Structure

Choose **list, set, sorted set, map, or separate records** for each scenario:

1. Lessons arranged via drag-and-drop by an instructor.
2. Account role set `ADMIN`, `EDITOR`.
3. Student leaderboard ranked by score.
4. One million course access log entries.
5. User preferences `language`, `theme`, `timezone`.

**Hint:** (1) list/ordered records; (2) set; (3) sorted set or scored records; (4) separate records; (5) map.

### Exercise 2: Distinguishing List from Set

Given two sequences:

~~~text
A = ["a", "b", "a"]
B = ["b", "a"]
~~~

Treated as **lists**, are they equal? Comparing only distinct members, do they share the same members?

**Hint:** Not equal as lists because occurrence counts and order differ. Same distinct member set: `{a, b}`.

### Exercise 3: MongoDB Ordering

A document has `lessonIds = ["A", "B", "C"]`. Which operator inserts `"X"` at index 0? What is the resulting order?

**Hint:**

~~~javascript
db.courses.updateOne(
  { _id: "course-01" },
  {
    $push: {
      lessonIds: {
        $each: ["X"],
        $position: 0
      }
    }
  }
);
~~~

The new sequence in this example is `["X", "A", "B", "C"]` absent concurrent updates.

### Exercise 4: Does `$addToSet` Clean Existing Duplicates?

If `tags = ["java", "java", "nosql"]` and you run:

~~~javascript
db.courses.updateOne(
  { _id: "course-01" },
  { $addToSet: { tags: "java" } }
);
~~~

does the array automatically become `["java","nosql"]`?

**Hint:** **No.** `$addToSet` avoids adding an already present value, yet does not proactively strip existing duplicates. A data cleanup plan is needed to achieve uniqueness.

### Exercise 5: Conditions on the Same Element

Array:

~~~json
[
  { "id": "l1", "published": true, "minutes": 10 },
  { "id": "l2", "published": false, "minutes": 30 }
]
~~~

Find a lesson that has both `published = true` and `minutes >= 20`. Why should you not use two independent field paths?

**Hint:** Because they can match across two different objects. Use `$elemMatch` with both conditions on the same element.

### Exercise 6: Java and Redis

Java uses `LinkedHashSet<String>` and displays tags in insertion order. After saving to a Redis Set and reading back via `SMEMBERS`, can insertion order be expected to survive?

**Hint:** No. `LinkedHashSet` ordering is an in-memory Java detail; Redis Set has no insertion-order guarantee. For fixed order, use a List or an explicit sorting rule.

### Exercise 7: Handling Concurrent Writes

Editors A and B both load a lesson array at version 3. A succeeds and bumps version to 4. B still submits a write conditioned on version 3. What should the application do when B's update matches nothing?

**Hint:** Report a conflict, reload version 4, and allow merging or retrying; never silently overwrite the entire array.

### Exercise 8: Native Sets and Empty Collections

A DynamoDB item has a `tags` String Set. The user removes the last tag. Can you default to storing `SS: []` as a valid empty set?

**Hint:** No. DynamoDB does not support empty sets; use an accepted representation such as removing the attribute or adjusting the design while keeping empty/missing semantics consistent with the contract.

### Exercise 9: Large-Scale Design

An application has a course with 500,000 followers and needs to query the 20 newest followers, delete relationships by ID, and paginate deeply. Is embedding all follower IDs inside the course document's array appropriate?

**Hint:** Unsuitable given growth and independent query needs. Creating a relationship collection keyed by `(courseId, userId)` with an index on `(courseId, followedAt, ID)` is typically much better.

### Exercise 10: Hybrid Model

A course stores lesson content separately, yet must display lessons in exact order. Design the course document and lesson document.

**One approach:**

~~~json
{
  "_id": "course-01",
  "lessonIds": ["l1", "l3", "l2"],
  "version": 5
}
~~~

~~~json
{
  "_id": "l3",
  "courseId": "course-01",
  "title": "Querying Data",
  "contentRef": "content-l3"
}
~~~

The application reads `lessonIds` for order and then loads lesson details from `lessons`. **Do not assume `$in` preserves the order of the ID array**; when hydrating, reorder results according to `lessonIds`. If a course has very many lessons, consider storing `position` on each record and querying/paginating by position.

## 25. Summary of Choosing the Right Structure

When encountering a multi-valued field in NoSQL, do not merely ask “can I store a JSON array?” Determine:

- **Data unit:** a collection holding many documents, or a collection-valued field inside one document?
- **Uniqueness:** are duplicates permitted or forbidden, and **within what scope**?
- **Order:** user-curated order, insertion order, chronological order, score order, or unordered?
- **Element identity:** updated by stable ID or mutable array position?
- **Queries:** membership checks, full sequence reads, per-object filtering, or independent pagination?
- **Growth and write contention:** can data grow very large, have many concurrent writers, or need atomic updates?
- **Engine guarantees:** BSON arrays, Redis List/Set/Sorted Set, Cassandra list/set/map, and DynamoDB List/Set offer different guarantees.

**Lists preserve sequence semantics; Sets preserve uniqueness; Sorted Sets tie ordering to ranking scores; Maps enable key-based lookup; separate records support large scale and independent lifecycles.** Choosing the right structure ensures the application preserves not only values, but also **the semantics, queryability, and consistency** demanded by the business.
