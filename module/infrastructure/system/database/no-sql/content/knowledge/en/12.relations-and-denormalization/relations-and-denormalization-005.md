# Fan-Out on Write vs. Fan-In on Read

In NoSQL databases, when an object is consumed by many users or features, we often have to choose between **doing extra work at write time** or **doing extra work at read time**. These two strategies are commonly called **fan-out-on-write** (distributing/updating multiple read locations when writing) and **fan-in-on-read** (gathering and combining data from multiple sources when reading).

This is a central decision in **Relationships and Denormalization**: we can **duplicate part of the data for fast reads**, or **keep fewer copies and query/assemble data on demand**. Both approaches carry costs. There is no rule stating "NoSQL always means denormalize" or "fewer copies is always better".

This lesson uses a *social feed* application as a running example. Each author publishes posts; followers want to see new posts. The same data and UI requirements can be served in two ways:

- **Fan-out-on-write:** when a new post is created, insert an entry into each follower's feed inbox.
- **Fan-in-on-read:** when a user opens their feed, look up the authors they follow and gather posts from those authors.

We will model the data, write MongoDB queries, compare read–write costs, handle consistency, and find a middle ground using a hybrid strategy.

## 1. Definitions in a NoSQL Context

### 1.1. Fan-Out-on-Write: Write One Event, Update Many Read Locations

Post `post-101` is created by author An. An has 10,000 followers. If each follower has a dedicated feed list, the system can distribute the post into 10,000 lists:

~~~text
                     WRITE ONE POST
                     An creates post-101
                             |
                             v
                    Collection posts
                             |
                             v
                    Fan-out dispatcher
                      /      |      \
                     v       v       v
              Mai's Inbox  Bình's Inbox  ... 10,000 Inboxes
               post-101     post-101         post-101
                     \       |       /
                      \      |      /
                       Read each inbox:
                       posts ready to view
~~~

Fan-out can run **synchronously** inside the post-creation request or **asynchronously** via a queue/stream and workers. With large follower counts, the asynchronous approach is usually easier to throttle and recover from errors; however, it introduces **a delay before the post appears on feeds**.

An inbox entry **does not have to be a full copy of the post**. Usually it suffices to store `postId`, `authorId`, `publishedAt`, and minimal metadata needed for sorting/display. The canonical content can remain in the `posts` collection.

### 1.2. Fan-In-on-Read: Keep Source Data, Assemble on Read Requests

Instead of creating feed entries for every follower, the system stores posts by author. When Mai opens her feed, the application fetches the authors Mai follows, queries their recent posts, merges, and sorts:

~~~text
                   Mai opens her feed
                          |
                          v
                 Check who Mai follows
                          |
            +-------------+-------------+
            |             |             |
            v             v             v
        An's posts   Bình's posts   Chi's posts
            |             |             |
            +-------------+-------------+
                          |
                          v
                    Merge + filter + sort
                          |
                          v
                    20 most recent posts
~~~

When An publishes a post, the primary write may just be inserting one document into `posts`, without updating anyone's feed. In return, every feed read may need to process **many authors**, **many result sets**, and access-control filters.

### 1.3. Fan-Out and Fan-In Are About Where Work Happens

| Aspect | Fan-Out-on-Write | Fan-In-on-Read |
| --- | --- | --- |
| Where does the main work happen? | When a post is created/updated: distribute to read locations | When a feed is opened: fetch and aggregate |
| Derived data | Per-recipient inbox/feed entries | May have no separate inbox |
| Common read path | Query `feed_inbox` by `userId` and time | Query `follows`, then `posts` by authors |
| Write cost | Scales with recipient count or maintained views | Usually close to the number of source entities written |
| Read cost | Can be low if inbox is pre-sorted | Can scale with followed authors and candidate volume |
| Freshness | Depends on fan-out speed and sync | Can see new source posts immediately, depending on read/index model |
| Primary complexity | Queues, retries, purging old items, state sync | Querying many sources, merging, pagination, bounding fan-in |
| Notable risk | Authors with huge follower counts cause write amplification spikes | Readers following too many sources cause read amplification spikes |

This table describes tendencies, **not performance guarantees**. A precomputed inbox that still requires verifying permissions on every post still performs extra reads; a well-indexed and cached fan-in can sometimes be very fast. Always measure your actual workload.

## 2. Distinguishing Fan-Out From Replication, Sharding, and Denormalization

These concepts are related but not synonymous:

- **Fan-out-on-write:** one business write creates **multiple data entries serving different recipients or query paths**. For instance, one post creates 10,000 inbox items.
- **Denormalization:** storing duplicated attributes or derived structures to reduce read-time work. Fan-out-on-write is often **one way to implement denormalization**, though not all denormalization is feed fan-out.
- **Replication:** keeping multiple physical/logical replicas of the same data for fault tolerance or read scaling. Database-managed replicas **differ** from per-user inbox items.
- **Sharding/partitioning:** splitting data into chunks distributed across nodes. Sharding helps distribute inboxes, yet does not eliminate the total number of fan-out writes.
- **Pub/sub:** broadcasting a message to multiple subscribers. This can be **the event-delivery mechanism** implementing fan-out; a subscriber receiving a message does not automatically mean inbox records are durably written and queryable.

If a post is replicated across three nodes and also logically copied into 10,000 inboxes, there are **two distinct layers of duplication**. Distinguish them when calculating storage and throughput.

## 3. Lock Down Business Semantics Before Choosing a Model

A feed application has three entity types:

1. **User:** users, identified by a stable `userId`.
2. **Follow:** relationship `followerId → followeeId`, meaning the first user follows the second author.
3. **Post:** a post created by an `authorId`, with publish timestamp and status.

A post:

~~~json
{
  "_id": "post-101",
  "authorId": "u-an",
  "body": "First post",
  "publishedAt": "2026-11-14T08:00:00Z",
  "visibility": "PUBLIC",
  "status": "PUBLISHED"
}
~~~

A follow relationship:

~~~json
{
  "_id": "u-mai|u-an",
  "followerId": "u-mai",
  "followeeId": "u-an",
  "createdAt": "2026-11-14T07:00:00Z"
}
~~~

Basic feed requirements:

- Return at most the **20 newest posts** from authors the reader currently follows.
- Sort by `publishedAt DESC` and use `postId DESC` as a **tie-breaker**, keeping order deterministic when two posts share a timestamp.
- Only include posts still **PUBLISHED** that the reader is authorized to view.
- Never duplicate the same post within a page.
- Support pagination when post counts grow huge.
- When unfollowing or when a post is deleted/hidden, content must not be shown in violation of access policy.

To illustrate queries, posts in the small sample dataset are marked `visibility: "PUBLIC"`. For private posts, closed groups, or multi-tenant setups, add authorization policies; never trust an item solely because it exists in an inbox.

### 3.1. Same Requirement, Two Access Paths

**Fan-out-on-write:**

~~~text
WRITE:
  create post
  -> find followers of author
  -> create feed item for each follower

READ:
  query feed_inbox WHERE userId = viewer
  ORDER BY publishedAt DESC, postId DESC
  LIMIT 20
~~~

**Fan-in-on-read:**

~~~text
WRITE:
  create post

READ:
  find followeeIds of viewer
  -> find posts WHERE authorId IN followeeIds
  -> filter visibility/status, ORDER BY time + id, LIMIT 20
~~~

Both share the same output contract, while their **write path and read path** differ.

## 4. Data Model for Fan-Out-on-Write

We maintain three collections: `posts`, `follows`, and `feed_inbox`.

### 4.1. The Post Is the Source of Truth

~~~json
{
  "_id": "post-101",
  "authorId": "u-an",
  "body": "First post",
  "publishedAt": "2026-11-14T08:00:00Z",
  "visibility": "PUBLIC",
  "status": "PUBLISHED",
  "version": 1
}
~~~

`posts` is the source of truth for content and access permissions. A post can appear in many inboxes, yet **canonical content** need not be copied verbatim everywhere.

### 4.2. An Inbox Item Is Derived Data for Reading

~~~json
{
  "_id": "u-mai|post-101",
  "userId": "u-mai",
  "postId": "post-101",
  "authorId": "u-an",
  "publishedAt": "2026-11-14T08:00:00Z"
}
~~~

Several intentional design choices:

- `_id = userId|postId` serves as an **idempotency key** in this example. One recipient and one post yield at most one inbox item.
- `userId` supports querying by reader.
- `publishedAt` is copied for fast sorting. If publish time can be edited, a rule must update duplicated timestamps.
- `postId` points to the source document. When rendering content, corresponding posts can be fetched from `posts`.
- We omit full `body` from every inbox item to avoid needless content duplication. However, storing only references can require a **hydration** step on read.

In multi-tenant systems, unique keys must include **tenant scope** when `userId`/`postId` are not globally unique; use an encoding scheme that prevents component collisions. Concatenating with `|` is only for illustration because the sample IDs do not contain that character.

### 4.3. Reading From the Inbox

~~~javascript
db.feed_inbox.find(
  { userId: "u-mai" },
  { _id: 0, postId: 1, authorId: 1, publishedAt: 1 }
)
  .sort({ publishedAt: -1, postId: -1 })
  .limit(20);
~~~

With an index on `userId + publishedAt + postId`, the system fetches the newest items without scanning all posts across all authors.

However, this query only returns **IDs and metadata**. If the UI needs current content, status, or author details, the application must fetch source data and verify permissions. That is the difference between **pointer fan-out** and **full-content copy fan-out**.

## 5. Data Model for Fan-In-on-Read

With fan-in, you can use just `posts` and `follows` **without `feed_inbox`**.

First, retrieve the list of authors Mai follows:

~~~javascript
const followeeIds = db.follows.find(
  { followerId: "u-mai" },
  { _id: 0, followeeId: 1 }
).toArray().map(edge => edge.followeeId);
~~~

Then query posts from those authors:

~~~javascript
const feed = followeeIds.length === 0
  ? []
  : db.posts.find({
      authorId: { $in: followeeIds },
      status: "PUBLISHED",
      visibility: "PUBLIC"
    })
    .sort({ publishedAt: -1, _id: -1 })
    .limit(20)
    .toArray();
~~~

This query expresses **the public feed of followed authors**. However, an `$in` containing thousands of authors can generate complex query plans; a single index on `authorId` does not guarantee **global sorting** is cheap. Inspect with `explain`.

Another implementation fetches **several newest posts per author** and merges them using a *k-way merge* in the application or query service. This leverages per-author time-sorted indexes, yet requires bounding author counts, candidate counts, pagination, and network round-trips. **Do not assume every fan-in is a single simple MongoDB query.**

## 6. MongoDB Hands-On: One Feed, Two Strategies

This hands-on section uses `mongosh` and the test database `nosql_fanout_lab`. All IDs and contents are synthetic data, not real users.

> Note: the initialization snippet below **drops `posts`, `follows`, and `feed_inbox` in the practice database** so every run starts from the same state. Never run this against collections containing important data.

### 6.1. Create Source Data

~~~javascript
const lab = db.getSiblingDB("nosql_fanout_lab");

["posts", "follows", "feed_inbox"].forEach(name =>
  lab.getCollection(name).drop()
);

lab.follows.insertMany([
  {
    _id: "u-mai|u-an",
    followerId: "u-mai",
    followeeId: "u-an"
  },
  {
    _id: "u-mai|u-binh",
    followerId: "u-mai",
    followeeId: "u-binh"
  },
  {
    _id: "u-lan|u-an",
    followerId: "u-lan",
    followeeId: "u-an"
  }
]);

lab.posts.insertMany([
  {
    _id: "post-101",
    authorId: "u-an",
    body: "An's post 1",
    publishedAt: new Date("2026-11-14T08:00:00Z"),
    visibility: "PUBLIC",
    status: "PUBLISHED"
  },
  {
    _id: "post-102",
    authorId: "u-binh",
    body: "Binh's post 1",
    publishedAt: new Date("2026-11-14T09:00:00Z"),
    visibility: "PUBLIC",
    status: "PUBLISHED"
  },
  {
    _id: "post-103",
    authorId: "u-an",
    body: "An's post 2",
    publishedAt: new Date("2026-11-14T10:00:00Z"),
    visibility: "PUBLIC",
    status: "PUBLISHED"
  }
]);
~~~

Relationships:

~~~text
Mai ──FOLLOWS──> An
Mai ──FOLLOWS──> Bình
Lan ──FOLLOWS──> An

Posts:
  08:00 An   -> post-101
  09:00 Bình -> post-102
  10:00 An   -> post-103

Expected feeds:
  Mai: post-103, post-102, post-101
  Lan: post-103, post-101
~~~

We will use these expected results to verify **business correctness** before discussing performance.

### 6.2. Create Indexes Along Access Paths

~~~javascript
// Find authors a user follows.
lab.follows.createIndex(
  { followerId: 1, followeeId: 1 },
  { unique: true }
);

// Find followers of an author: used during fan-out.
lab.follows.createIndex({ followeeId: 1, followerId: 1 });

// Find posts of an author chronologically during fan-in.
lab.posts.createIndex({
  authorId: 1,
  publishedAt: -1,
  _id: -1
});

// Read a user's inbox newest-first.
lab.feed_inbox.createIndex({
  userId: 1,
  publishedAt: -1,
  postId: -1
});
~~~

Standard MongoDB collections already have a unique index on `_id`. The `followerId + followeeId` index prevents duplicate follow relationships per pair; the reverse index `followeeId + followerId` finds all recipients when an author publishes.

An index on `posts(authorId, publishedAt, _id)` serves **"posts of one author chronologically"**. For `$in` queries across many authors with global sorting, MongoDB may choose different plans depending on statistics and version. Do not claim this index solves every fan-in issue.

### 6.3. Populate the Inbox via Fan-Out

Define an experimental function to create inbox entries for all followers of a public post:

~~~javascript
function fanOutPost(post) {
  if (
    post.status !== "PUBLISHED" ||
    post.visibility !== "PUBLIC"
  ) {
    return;
  }

  const followers = lab.follows.find({
    followeeId: post.authorId
  }).toArray();

  for (const edge of followers) {
    const itemId = edge.followerId + "|" + post._id;

    lab.feed_inbox.updateOne(
      { _id: itemId },
      {
        $setOnInsert: {
          userId: edge.followerId,
          postId: post._id,
          authorId: post.authorId,
          publishedAt: post.publishedAt
        }
      },
      { upsert: true }
    );
  }
}

// Backfill all existing posts to compare with fan-in.
lab.posts.find({
  status: "PUBLISHED",
  visibility: "PUBLIC"
}).forEach(post => fanOutPost(post));

print("Inbox items:", lab.feed_inbox.countDocuments({}));
~~~

With the sample data, the expected output is **5 inbox items**:

- An has 2 followers and 2 posts → 4 items.
- Bình has 1 follower and 1 post → 1 item.
- Total: 5 items.

This demonstrates **synchronous fan-out in `mongosh`**, not a production worker. With many followers, never load millions of edges via `toArray()` or write sequentially inside a request. Use batching, rate limiting, queues/streams, and crash-resume mechanisms.

`$setOnInsert` combined with a deterministic `_id` makes fan-out **idempotent at item creation**: re-running for the same post and recipient will not create duplicates. It does not by itself handle edited content, permission changes, or deleted posts.

### 6.4. Read the Feed via Fan-Out-on-Write

~~~javascript
function feedByFanOut(viewerId, limit = 20) {
  return lab.feed_inbox.find({ userId: viewerId })
    .sort({ publishedAt: -1, postId: -1 })
    .limit(limit)
    .toArray()
    .map(item => item.postId);
}

printjson(feedByFanOut("u-mai"));
// ["post-103", "post-102", "post-101"]

printjson(feedByFanOut("u-lan"));
// ["post-103", "post-101"]
~~~

This helper returns **a list of IDs for comparison**, omitting source hydration and permission checks. In a real API, add those steps before returning content to users.

### 6.5. Read the Same Feed via Fan-In-on-Read

~~~javascript
function feedByFanIn(viewerId, limit = 20) {
  const authorIds = lab.follows.find(
    { followerId: viewerId },
    { _id: 0, followeeId: 1 }
  ).toArray().map(edge => edge.followeeId);

  if (authorIds.length === 0) {
    return [];
  }

  return lab.posts.find({
    authorId: { $in: authorIds },
    status: "PUBLISHED",
    visibility: "PUBLIC"
  })
    .sort({ publishedAt: -1, _id: -1 })
    .limit(limit)
    .toArray()
    .map(post => post._id);
}

printjson(feedByFanIn("u-mai"));
// ["post-103", "post-102", "post-101"]

printjson(feedByFanIn("u-lan"));
// ["post-103", "post-101"]
~~~

On the current dataset, both strategies should return the exact same set and order of IDs:

~~~javascript
for (const viewerId of ["u-mai", "u-lan"]) {
  const byWrite = feedByFanOut(viewerId);
  const byRead = feedByFanIn(viewerId);

  print(
    viewerId,
    JSON.stringify(byWrite) === JSON.stringify(byRead)
  );
}
~~~

Expected result is `true` for both users. This only checks **output on the sample dataset after backfill completes**. It does not test worker lag, follow updates, private posts, deleted posts, or concurrent mutations.

## 7. A New Post Arrives: Differences Appear Immediately on the Write Path

Now An publishes another post:

~~~javascript
const newPost = {
  _id: "post-104",
  authorId: "u-an",
  body: "An's post 3",
  publishedAt: new Date("2026-11-14T11:00:00Z"),
  visibility: "PUBLIC",
  status: "PUBLISHED"
};

lab.posts.insertOne(newPost);
~~~

Right after **inserting into `posts`**:

- `feedByFanIn("u-mai")` can see `post-104` as soon as the read observes the new record under the consistency policy.
- `feedByFanOut("u-mai")` **does not yet have `post-104`** because the inbox has not been updated.

Then run:

~~~javascript
fanOutPost(newPost);

printjson(feedByFanOut("u-mai"));
printjson(feedByFanIn("u-mai"));
~~~

Now both feeds match again in this example: the newest post precedes older ones. The elapsed time from inserting the post to updating inboxes is **fan-out lag** when distribution runs asynchronously.

### 7.1. Why Fan-Out Usually Needs a Queue

If a poster has **2 million followers**, an HTTP post-creation request cannot execute 2 million individual writes and still stay low-latency. A common architecture:

~~~text
POST /posts
     |
     v
Write canonical post to posts
     |
     v
Write durable event / outbox
     |
     v
Queue or event stream
     |
     +── Worker 1: recipient batch 1
     +── Worker 2: recipient batch 2
     +── Worker 3: recipient batch 3
     |
     v
feed_inbox (idempotent upsert)
     |
     v
Record progress / lag metrics
~~~

A system can use **transaction + outbox**, CDC, or an equivalent reliable event mechanism to avoid writing the post while losing the fan-out event. Issuing two independent operations—database write followed by message publish—without recovery risks **dual-write failures**.

### 7.2. Fan-Out Can Complete Partially

Suppose a new post must reach 10,000 users:

~~~text
Created 7,000 inbox items
Worker restarts
3,000 recipients still missing
~~~

A sound approach is **resuming or replaying the remaining work** via durable events/cursors/batches. Because each inbox item uses an idempotent key per recipient and post, retries do not create duplicates. However, "7,000 recipients completed" must be measured by successful writes, not merely inferred from requests dispatched by the worker.

Also distinguish **at-least-once delivery** of messages from **exactly-once effect** on target data. Queues may deliver a message multiple times; idempotent design ensures correct final state even when workers restart.

## 8. Estimating Read and Write Costs

Let:

- `P`: number of newly published posts in a time window.
- `F(p)`: number of fan-out recipients for post `p`.
- `R`: number of feed opens in that window.
- `K`: number of items returned per page (e.g., 20).
- `S(u)`: number of authors user `u` follows.
- `C_merge(u, K)`: cost of gathering and filtering `K` posts from sources followed by `u`.

**Fan-out-on-write** creates approximately this many new inbox entries:

\[
W_{\mathrm{fanout}} = \sum_{p=1}^{P} F(p)
\]

This excludes the canonical post write, indexes, physical replicas, retries, and future updates/deletes. Reading the inbox usually involves fetching `K` newest items by an indexed key, plus hydration and permission checks if applicable.

**Fan-in-on-read** avoids writing `F(p)` inbox items per post, while total read-side aggregation cost is roughly:

\[
C_{\mathrm{fanin}} = \sum_{r=1}^{R} C_{\mathrm{merge}}(u_r, K)
\]

`C_merge` depends on query engine execution, how many sources actually have posts, indexes, caches, filters, and candidate counts examined. **There is no single `O(S × K)` formula true for all fan-in implementations.**

### 8.1. Illustrative Arithmetic Example

Suppose in one day:

- 1,000 posts are published.
- Each post goes to an average of 500 recipients.
- Feeds are opened 20,000 times.

The number of inbox entries to create is roughly:

\[
1\,000 \times 500 = 500\,000\ \text{items}
\]

This is **logical write operations generated**, not bytes or wall-clock time. A tiny item may be cheaper than a large document; index updates and replication still add cost.

If a celebrity with 5,000,000 followers publishes one post, that single post can require **5 million inbox items**. System-wide average follower counts hide this shock.

### 8.2. Choosing Based on Read/Write Ratio

| Workload | Typical Tendency |
| --- | --- |
| Users open feeds often, authors post rarely, moderate followers | Fan-out-on-write can save read work |
| Many new posts, readers rarely open the app | Fan-in-on-read avoids building inboxes for inactive readers |
| A few authors have millions of followers | Pure fan-out easily causes massive write amplification |
| Users follow huge numbers of authors | Fan-in may face heavy merge and filter costs |
| Feeds need personalized ranking by latest behavior | Fan-in or hybrid can be more flexible than freezing order on write |
| System needs chronological timeline with high read load | Pre-sorted inbox can fit well |
| Frequent edits/deletes/visibility changes after publishing | Fan-out incurs copy sync cost or source verification |

These are **architectural hypotheses** to verify with representative data and real load. Beyond average follower counts, inspect **tail distributions**: mega-celebrity authors and users following tens of thousands of accounts can dominate p99.

## 9. Fan-In on Read Does Not Necessarily Mean Scanning Everything

Simple fan-in uses `$in` across the entire author set in one query. More advanced strategies exist:

### 9.1. Fetch Top N per Author and Merge

Suppose Mai follows An, Bình, and Chi and needs the 20 newest posts:

~~~text
An:    10:20 post-A3, 09:10 post-A2, 08:00 post-A1
Bình:  10:40 post-B2, 08:50 post-B1
Chi:   10:30 post-C2, 07:00 post-C1

Merge by publishedAt DESC:
post-B2, post-C2, post-A3, post-A2, post-B1, ...
~~~

You can maintain a cursor per source and use a **priority queue / heap** to pick the newest item. When an item is popped from An's stream, advance An's cursor and push the next item into the heap. This is the *k-way merge* pattern.

If source streams are already sorted, picking `K` items from `S` sources via a heap has application-side CPU cost typically `O(K log S)` **once suitable candidates/cursors are ready**; that excludes initializing `S` streams, request counts, network overhead, and filtered records. In practice, querying 20,000 authors synchronously on feed open can still be very expensive.

### 9.2. Index by Author and Time

Suggested index:

~~~javascript
lab.posts.createIndex({
  authorId: 1,
  publishedAt: -1,
  _id: -1
});
~~~

This index serves **"posts of one author chronologically"**. When querying many authors with `$in` plus a global sort, inspect with `explain("executionStats")`: the optimizer may choose different access paths depending on cardinality, data distribution, and filters.

### 9.3. Caching and Partial Materialization

You can cache `feedByFanIn` results briefly, or maintain a **candidate pool** for prominent authors. Caching cuts repeated queries yet requires defining TTLs, invalidation, and consistency policies when new posts or permission changes happen.

Caching does not eliminate cost: it **shifts cost to cache refresh and temporary-copy governance**. A cache ignoring privacy changes can still leak content.

## 10. Fan-Out on Write Need Not Duplicate the Full Post

Suppose each post has a 10 KB body, while an inbox item holds only ID, author, and timestamp—tens or hundreds of bytes before storage overhead. **Pointer fan-out** can save vastly more space than **full-content fan-out**.

| Storage Form | Inbox Item Holds | Pros | Costs / Risks |
| --- | --- | --- | --- |
| **Pointer fan-out** | `postId`, `authorId`, `publishedAt` | Small copies; content edited in one place | Requires hydration step, status/ACL checks |
| **Snapshot fan-out** | ID, timestamp, plus title/avatar/preview | Fast reads, fewer extra queries | Metadata can go stale; multi-copy edits/deletes |
| **Full-content fan-out** | Full body and metadata | Reads avoid source joins | Heavy storage and write amplification; sync/delete hard |
| **Group fan-out** | One item per recipient group rather than per individual | Can cut replica count in some domains | Read time still resolves membership/access |

**Duplication has granularity.** Copy only the fields needed for sorting/previews, keep canonical content centralized, and hydrate in batches.

With pointer fan-out, fetching 20 posts one by one causes **N+1 queries**. Batch-fetch posts instead:

~~~javascript
const entries = lab.feed_inbox.find({
  userId: "u-mai"
})
  .sort({ publishedAt: -1, postId: -1 })
  .limit(20)
  .toArray();

const ids = entries.map(e => e.postId);

const posts = lab.posts.find({
  _id: { $in: ids },
  status: "PUBLISHED",
  visibility: "PUBLIC"
}).toArray();

const byId = new Map(posts.map(post => [post._id, post]));

const hydrated = entries
  .map(entry => byId.get(entry.postId))
  .filter(Boolean);
~~~

This snippet uses **PUBLIC posts in the lab**. With production data, **re-verify permissions** and current relationships—never treat an inbox item as proof the viewer still has access. If some posts were hidden or deleted, the page may have fewer than 20 items; the application may need to fetch additional candidates to fill the page within resource bounds.

An `$in` query does not guarantee result order matches `ids`. Mapping over `entries` preserves the feed's defined sort order.

## 11. Deleted, Edited, or Visibility-Changed Posts

This is where fan-out exposes **replica maintenance costs** most clearly.

### 11.1. Post Deletion

If `post-101` is deleted or marked `DELETED`:

- With **fan-in**, querying `posts` can exclude the post by source status, subject to read consistency.
- With **fan-out**, `userId|post-101` inbox entries may still exist. If snapshot contents are served directly, readers may still see the deleted post.

Several policies exist:

1. **Hide immediately on read via source state:** hydrate and filter status/ACL before rendering.
2. **Emit delete events to clean inboxes:** delete or tombstone entries matching `postId`.
3. **Combine both:** filter safely on read and clean derived data asynchronously to reclaim storage.

The third option is particularly useful when **retracted posts must never be shown**, yet cleaning millions of inboxes cannot finish instantaneously.

If privacy policies require data erasure, inspect snapshots, caches, search indexes, backups/retention, and event logs. **Deleting only the canonical document does not automatically delete every derived copy.**

### 11.2. Editing Content or Author Name

If inboxes store `bodyPreview` or `authorDisplayName`, views go stale when the post or author changes. The right rule depends on business semantics:

- Fields that must stay fresh: fetch from canonical source or emit copy-update events.
- Fields that are intentional **historical snapshots**: may not need updates.
- Sensitive or retracted fields: must have immediate read-time blocking, never relying solely on slow fan-out cleanup.

Never treat "data may lag a few seconds" as acceptable if the data has been revoked from access.

### 11.3. Visibility and Block / Unfollow

A followers-only post cannot be protected solely by "it was previously delivered to the inbox". Users can unfollow, get blocked by the author, or have access revoked.

Thus, **ACL enforcement is a read-time rule**, unless the business explicitly defines an immutable grant mechanism. For feeds containing private content, hydration typically checks **viewerId + postId + permitted relationship + current status**.

Even in fan-in, never check an old follow list while ignoring blocks/privacy; evaluate relationships and access policies against a committed consistent state.

## 12. New Follows, Unfollows, and Which History Appears

Someone starts following An at 11:00. Should An's posts from 08:00 and 10:00 appear in their feed?

There is no single answer. Define the **business policy** before modeling:

| Policy | Impact on Fan-Out | Impact on Fan-In |
| --- | --- | --- |
| **Show all historical public posts of the author** | Must backfill older posts into inbox or supplement reads | Query older posts of newly followed author |
| **Show only posts published after following** | Fan out new posts after follow | Must filter by follow edge timestamp, not just `authorId IN (...)` |
| **Show at most N recent posts upon following** | Backfill N items, avoid scanning unbounded history | Selectively fetch N posts per author or group |
| **Hide all author posts immediately on unfollow** | Must filter by current relationship or purge inbox items | Exclude author from source list immediately |

This highlights **correctness**: the fan-in query in the lab returns historical public posts of followed authors. If the product requires "only since follow time", store `createdAt` on the follow edge and filter by time accordingly. Returning the same count under the wrong policy is not a correct model.

### 12.1. Race Condition When Follow State Changes During Fan-Out

Suppose a worker snapshots the follower list at 10:00, Mai unfollows An at 10:01, and the worker reaches Mai at 10:02 and inserts the post into her inbox.

The solution must define **effective timestamps** and **read-time filtering rules**. If unfollowing takes effect immediately, never rely solely on the worker's snapshot. Combine old-item cleanup/filtering, current relationship checks, and follow-change events arriving after fan-out lists are built.

If business rules specify "users who followed at post time keep access to the copy even after unfollowing", that is a different contract and must be documented and tested explicitly.

## 13. Fan-Out Under Load: Batching, Idempotency, and Event Ordering

### 13.1. Batching and Backpressure

A post can have millions of recipients. Never hold all follower IDs in RAM and write one by one inside an HTTP request. A distribution system can use:

~~~text
Event post-104 published
        |
        v
Split follower list into cursor-based batches
        |
        +-- batch 1: recipients 1..1000
        +-- batch 2: recipients 1001..2000
        +-- batch 3: recipients 2001..3000
        ...
        |
        v
Bulk upsert into inbox partitions
        |
        v
Record progress + retry failed batches
~~~

Choose batch size based on throughput, write-command limits, and database latency. **A bulk write is not a single transaction across the whole batch**; individual items may succeed or fail, requiring result inspection and idempotent retries.

Backpressure prevents fan-out from saturating queues, disk I/O, or index writes to the detriment of other critical traffic.

### 13.2. Scope Idempotency Keys Properly

A feed entry per `(viewerId, postId)` usually needs to appear at most once. Using a unique key on this pair prevents duplicates when workers redeliver events.

However, in domains where the same post is distributed across **two separate campaigns** and must produce two separate notifications, the idempotency key must include `campaignId` or `deliveryId`. No single key formula fits all fan-out cases.

### 13.3. Sort by Publish Time, Not Worker Completion Time

Post A is created at 08:00, post B at 08:05. Due to retries, a worker delivers post A to an inbox at 08:10 while post B arrived at 08:06.

Sorting by **inbox item `insertedAt`** puts older A ahead of B. For chronological timelines, sort by **canonical `publishedAt`**, with `postId` as tie-breaker.

If the application uses a **personalized ranking score** instead of chronological order, define scoring, score stability, and re-ranking separately. Chronological rules cannot be assumed to handle interest-ranked feeds.

### 13.4. Metadata Updates Need Versioning

Suppose `post-101` is edited to version 2, yet a version-1 event arrives later and overwrites the preview in an inbox. Unconditional writes revert the reader's view to stale content.

Attach `sourceVersion` or a per-post sequence number and conditionally apply only newer updates. Do not compare wall-clock timestamps across machines as a strict total order unless the system guarantees synchronized clocks.

## 14. Hot Authors and Hot Readers: Two Different Bottlenecks

Total user count alone does not dictate the model. **Distribution skew** is often the deciding factor.

### 14.1. Hot Author: Authors With Huge Follower Counts

An author with 5 million followers publishes a post:

~~~text
One write to posts
        |
        v
5,000,000 inbox items needed under full fan-out
        |
        +-- heavy write load
        +-- deep queues
        +-- heavy index updates
        +-- slow propagation time
        +-- many items may never be read
~~~

This is **write amplification** proportional to recipient count. If most followers do not open the app that day, massive writes occur without immediate use.

### 14.2. Hot Reader: Users Following Huge Numbers of Authors

A user follows 20,000 accounts and refreshes their feed constantly:

~~~text
One read request
        |
        v
20,000 sources to inspect or prune
        |
        +-- multi-source fan-in
        +-- merging many lists
        +-- permission and status filtering
        +-- complex pagination
~~~

This is **read amplification** proportional to source and candidate counts. If the app still wants just 20 posts, finding **the exact 20 newest posts** without missing quiet sources is a nontrivial engineering problem—not merely applying `LIMIT 20` per source and merging arbitrarily.

### 14.3. Users With Both Characteristics

An account can both have millions of followers and follow tens of thousands of users. Inspect **follower count distributions**, **following count distributions**, **posting frequency**, **feed-open frequency**, and **engagement levels**. Averages mask tail accounts that consume the majority of resources.

## 15. Hybrid Strategy: Fan-Out Normal Authors, Fan-In Mega Authors

A conceptually common architecture is **hybrid fan-out**:

1. For authors of moderate size and reasonable posting rate, fan out into follower inboxes.
2. For authors with massive follower counts, skip per-user inbox writes; keep posts in the author's store for **fan-in at read time**.
3. When a user opens their feed, combine **pre-fanned-out inbox entries** with **recent posts from followed mega-authors**.
4. Merge, deduplicate by `postId`, verify permissions, and sort per feed rules.

~~~text
                         New Post
                            |
                      Classify Author
                      /             \
                     v               v
             Normal Author     High-Follower Author
                     |               |
                     v               v
               Fan-out inbox    Keep canonical post only
                     |               |
                     +-------+-------+
                             |
                     User opens feed
                             |
                             v
                     Inbox + pull sources
                             |
                             v
                  Merge / dedup / ACL / sort
                             |
                             v
                         Feed page
~~~

The advantage is avoiding **millions of writes per post** for mega-authors while preserving fast inbox reads for the vast majority of posts.

Hybrid strategies also carry their own costs:

- A user following many "large" authors still incurs substantial fan-in load.
- When an author crosses classification tiers, both old inbox items and pulled posts may exist, requiring **dedup**.
- Pagination across two sources must share **the same sort order and cursor**, avoiding duplicates or skips across pages.
- Delete/visibility policies must be enforced uniformly across both paths.
- Classification thresholds must reflect actual load rather than an arbitrary follower number.

### 15.1. No Single Follower Threshold Fits All Systems

An author with 100,000 followers posting once a month can cost less than an author with 20,000 followers posting 100 times a day.

A better criterion evaluates **fan-out work per unit time**:

\[
\text{fanoutWritesPerDay(author)} \approx
\text{postsPerDay(author)} \times \text{eligibleFollowers(author)}
\]

Also factor in how often followers **actually read**: for a post few ever see, writing to every follower's inbox wastes effort. For an active reader, a prepared view pays off.

## 16. Pagination and Ordering When Reading Feeds

Feeds are typically paginated. Whether using fan-out or fan-in, deep **offset pagination** is expensive and unstable as new items arrive continuously.

### 16.1. Cursor by `(publishedAt, postId)`

If the sort order is:

~~~text
ORDER BY publishedAt DESC, postId DESC
~~~

then the cursor for the next page should store **both timestamp and ID of the last item on the previous page**.

Fan-out example:

~~~javascript
// Actual cursor values must come from the last item of the previous page.
const lastTime = new Date("2026-11-14T09:00:00Z");
const lastPostId = "post-102";

lab.feed_inbox.find({
  userId: "u-mai",
  $or: [
    { publishedAt: { $lt: lastTime } },
    {
      publishedAt: lastTime,
      postId: { $lt: lastPostId }
    }
  ]
})
  .sort({ publishedAt: -1, postId: -1 })
  .limit(20)
  .toArray();
~~~

These cursor values are illustrative, not auto-generated tokens. If sorting by a **ranking score**, the cursor must match the score, algorithm version, and tie-breaker; never apply a time cursor blindly.

### 16.2. Fan-In May Require Multiple Source Cursors

With *k-way merge*, each author has a chronologically ordered stream. Advancing pages requires tracking per-source positions or using a global predicate ensuring all candidates older than the cursor are fetched.

Naively fetching "20 newest posts per author" on every page can miss items on deep pages. Cursor design, memory bounds, and stability while follow relationships mutate must be clearly defined.

### 16.3. Deduplicate by Business ID

A post can surface from multiple paths: present in the inbox and pulled from an author, or recommended through multiple edges. Before returning a page, deduplicate by `postId` or `contentId` depending on business rules.

If the product treats a "repost" as a distinct activity, deduplicating by the original post can erase meaningful actions. The dedup key must reflect **the display unit** defined by the product, not blindly `postId`.

## 17. Validating With Representative Queries and Data

A model is only suitable when it meets **correctness** and **SLOs** on representative workloads.

### 17.1. Operations to Benchmark

| Code | Operation | Correctness Requirement | Metrics Measured |
| --- | --- | --- | --- |
| Q1 | Read 20 newest posts for typical user | Authorized posts only, exact order | p50/p95/p99, docs/keys examined |
| Q2 | Read feed of user following 20,000 authors | No missed/duplicate posts within bounds | Latency, sources/candidates examined, CPU |
| Q3 | Publish post from 100-follower author | Post appears within contract | Write latency, queue lag, inbox writes |
| Q4 | Publish post from 5M-follower author | Does not overload write path | Throughput, backlog, fan-out duration |
| Q5 | Delete or hide published post | Retracted content never leaks | Stale rate, remaining item count |
| Q6 | Follow/unfollow during active fan-out | Feed obeys follow policy | Wrong items, update lag |
| Q7 | Retry same event multiple times | No duplicate inbox entries | Duplicate count, retry count |
| Q8 | Mixed load: concurrent writes & reads | No dropped events, SLO met | RPS, error rate, backlog |

Concrete thresholds (e.g., p95 milliseconds, max lag seconds) must come from business needs and environment constraints—never invent arbitrary "NoSQL standard" numbers.

### 17.2. Representative Datasets Need Skew

A dataset where authors have 10 followers and readers follow 5 authors makes both approaches look effortless. Include:

- Normal authors, active authors, and mega-follower authors.
- Light readers and readers following tens of thousands of sources.
- Realistic rates of deletes, edits, permission changes, and status transitions.
- Skewed feed-open frequencies: per-minute, daily, and dormant users.
- Concurrent publishes and posts sharing identical timestamps.
- Old posts, cached data, and missing inbox items from simulated worker failures.

The lab uses three posts to clarify the algorithm. To benchmark performance, generate realistic scale with accurate read/write ratios, hot keys, and topology.

### 17.3. Inspecting Execution Plans in MongoDB

~~~javascript
printjson(
  lab.feed_inbox.find({ userId: "u-mai" })
    .sort({ publishedAt: -1, postId: -1 })
    .limit(20)
    .explain("executionStats")
);

printjson(
  lab.posts.find({
    authorId: { $in: ["u-an", "u-binh"] },
    status: "PUBLISHED",
    visibility: "PUBLIC"
  })
    .sort({ publishedAt: -1, _id: -1 })
    .limit(20)
    .explain("executionStats")
);
~~~

Check fields like `totalKeysExamined`, `totalDocsExamined`, `nReturned`, `winningPlan`, and `executionTimeMillis` per your MongoDB version. Note: `executionTimeMillis` inside `explain` **is not end-to-end API latency**. Fan-in also fetches follow edges; fan-out may also hydrate and check ACLs. For a fair comparison, measure **total work required to return identical data to the user**.

### 17.4. Storage and Write Amplification

For fan-out, measure:

~~~javascript
for (const collectionName of [
  "posts",
  "follows",
  "feed_inbox"
]) {
  const stats = lab.getCollection(collectionName).stats();

  printjson({
    collection: collectionName,
    count: stats.count,
    logicalSizeBytes: stats.size,
    storageSizeBytes: stats.storageSize,
    totalIndexSizeBytes: stats.totalIndexSize
  });
}
~~~

Account for indexes, replication, and derived data. `stats.storageSize` reflects the storage engine, compression, and allocation; never multiply document count by an invented byte size and call it real disk usage.

For fan-in, inbox storage may be zero, yet multi-source reads and caches/aggregators consume CPU, network, and memory. **Compare total system cost**, not just document counts.

## 18. Testing Failure Scenarios to Understand Strategy Limits

### Scenario A: Fan-Out Worker Stops Mid-Flight

A post has 10,000 followers; the worker writes 6,000 items and loses connectivity.

**Question:** How do you complete the remaining 4,000 items without creating 6,000 duplicates?

**Approach:** use idempotent upserts keyed by recipient and post, persist batch cursors/progress or replay batches cleanly, and reconcile target items against eligible recipients per policy. Queues may redeliver events; jobs must tolerate retries.

### Scenario B: User Unfollows

Mai unfollows An, yet Mai's inbox still contains 100 of An's posts.

**Question:** Under an "unfollow hides posts immediately" policy, is reading the inbox alone sufficient?

**Approach:** no. Filter against current follow state or an equivalent permission mechanism, and clean old entries asynchronously. Separate **immediate visibility rules** from **physical cleanup**.

### Scenario C: Post Removed for Policy Violation

A post switches to `DELETED`, while inbox snapshots have not updated yet.

**Question:** May the system keep serving snapshots until cleanup finishes?

**Approach:** no, if the contract forbids displaying retracted content. Maintain an authoritative status/ACL check on serve or an equivalent immediate revocation mechanism, then purge derived copies.

### Scenario D: Mega-Author Publishes 20 Posts in One Hour

Fan-out builds a large backlog, and posts arrive in inboxes out of worker completion order.

**Question:** How do you keep chronological display accurate?

**Approach:** store source `publishedAt` and sort by `publishedAt DESC, postId DESC`; monitor fan-out lag and retry idempotently. If full immediate feeds are mandatory, use a fallback or hybrid pull while workers lag.

### Scenario E: User Follows 30,000 Sources

Fan-in queries across thousands of `authorId`s turn slow.

**Question:** Does adding `LIMIT 20` solve the issue?

**Approach:** no. Bounding output size does not bound candidate selection work; you need indexes, k-way merges, caching, source caps, candidate ranking, or selective fan-out. Benchmark on realistically skewed workloads.

## 19. When to Use Fan-Out-on-Write, Fan-In-on-Read, or Hybrid?

Decision matrix:

| Key Characteristic | Fan-Out-on-Write | Fan-In-on-Read | Hybrid |
| --- | --- | --- | --- |
| Feed read frequently | Can perform well | Can incur repeated aggregation cost | Often balanced |
| Few recipients per post | Fan-out cost manageable | Also works well | Hybrid may be unnecessary |
| Some authors have massive followers | Causes write spikes | Avoids per-recipient duplication | Pull mega-authors on read |
| Readers follow huge source sets | Inbox reads stay fast | Causes fan-in read spikes | Fan out most sources |
| Dynamic personalized ranking required | Must update views/ranks | Flexible read-time aggregation | Store candidates, rank on read |
| Content edited/deleted frequently | Needs copy sync or source checks | Direct source filtering | Still needs shared rules |
| Immediate visibility after publish | Async fan-out can lag | Visible at source earlier | Pull recent during lag window |
| Tight storage budget | Inboxes can grow large | Fewer copies | Eliminates costliest fan-outs |
| Implementation complexity | Workers/queues/backfill | Merge/indexes/pagination | Both plus dedup/cursors |

Do not decide from average follower counts alone. Instead:

1. Measure follower counts and post rates **per author**, including p95/p99/max.
2. Measure followed source counts per reader and feed-open rates.
3. Define read SLOs, acceptable publish-to-feed lag, and consistency/ACL requirements.
4. Estimate expected fan-out writes, index/storage footprint, backlog, and update cost.
5. Evaluate fan-in on high-following readers, including pagination and filters.
6. Adopt hybrid if both hotspot types coexist and either pure option hits limits.

## 20. Self-Check Exercises

### Exercise 1: Explain Both Strategies

An author with 500 followers publishes a new post. Trace the write and read paths under fan-out-on-write and fan-in-on-read.

**Hint:** Fan-out writes the post and creates up to 500 matching inbox items; each reader reads their inbox. Fan-in writes the source post; when a user opens their feed, it fetches followed authors and queries their posts.

### Exercise 2: Count Logical Writes

There are 2,000 posts/day; each post distributes to an average of 800 recipients. Ignoring retries, edits/deletes, and indexes, how many fan-out inbox items are expected?

**Hint:** `2,000 × 800 = 1,600,000` items/day. This counts logical feed writes only, not bytes or latency.

### Exercise 3: Correct Data, Not Yet Consistent

`post-104` exists in `posts` but not yet in `feed_inbox`. Both read paths return different results. Is this a bug or a valid transient state?

**Hint:** Depends on the contract. With async fan-out and bounded eventual consistency, this can be an expected transient state. If the SLO guarantees immediate appearance, add handling or fallback; always measure lag.

### Exercise 4: Fan-Out Idempotency

A worker receives the creation event for `post-104` twice. How do you prevent duplicate entries in Mai's inbox?

**Hint:** Unique key on `(viewerId, postId)` plus conditional upsert/insert. Retries must converge to identical data state.

### Exercise 5: Model Choice for a "Hot" Author

A user with 3 million followers posts 30 times/day, while many followers rarely open the app. Which strategy helps cut write volume?

**Hint:** Fan-in for this author or hybrid, avoiding 90 million logical inbox writes/day from one author unnecessarily. Still measure read load shifted to read time.

### Exercise 6: Two Privacy Requirements

A: public posts may appear after a few seconds of lag. B: deleted posts must vanish from every feed immediately. What mechanism does pointer fan-out need?

**Hint:** A tolerates queues and eventual consistency; B requires authoritative status/ACL checks when serving posts or an equivalent immediate revocation mechanism, not merely async cleanup.

### Exercise 7: Historical Follow Behavior

Lan starts following An at 11:00, after An posted at 08:00. Fan-in returns the older post when filtering only `authorId IN followees`. Is that right?

**Hint:** Right if the product shows historical posts of newly followed authors. Wrong if feeds only include posts since follow time; store follow timestamps and filter accordingly. Fan-out supporting history must likewise backfill.

### Exercise 8: End-to-End Comparison

Model A reads the inbox in 1 query plus 1 query to hydrate content and verify ACLs; Model B runs 1 query for follows and 1 query for posts. Can you conclude Model A is faster purely from its inbox query count?

**Hint:** No. Account for **every step needed to return identical valid data**, including round-trips, indexes, payload sizes, ACLs, caching, latency, and load.

### Exercise 9: Cursor Selection

Two posts share the exact same `publishedAt`. Why is storing only the timestamp in the cursor insufficient?

**Hint:** Posts with equal timestamps can be duplicated or skipped. Include a deterministic tie-breaker like `postId` and form next-page conditions matching the full sort order.

### Exercise 10: Hybrid Design

A system has a few authors with millions of followers while most authors have a few hundred. Describe how to merge feeds combining inbox data and direct pulls from mega-authors.

**Hint:** Gather candidates from both sources, verify status/permissions, deduplicate by the defined display unit, unify sort/ranking, and paginate with compatible cursors. Monitor fan-in load on mega-authors and fan-out lag for the rest.

## 21. Key Takeaways When Choosing Where Work Happens

**Fan-out-on-write** shifts work from read time to write time: pre-building entries so feeds query quickly. **Fan-in-on-read** maintains fewer derived copies while shifting gathering, filtering, and sorting to request time. **Hybrid** partitions work by author tier, reader tier, or data class to avoid extreme bottlenecks.

The core question is not "should we duplicate data in NoSQL?" but rather:

- **Who creates the data, who reads it, and at what frequencies?**
- **How many copies must one write update, and how many sources must one read touch?**
- **When data changes, is deleted, or loses permissions, how are copies handled?**
- **Is visibility lag acceptable?**
- **Which approach satisfies the business contract at lower total cost under representative load?**

Maintaining **a clear source of truth**, managing copies with **idempotent keys and recoverable sync**, enforcing **read-time authorization**, and measuring **read/write amplification** turn both fan-out and fan-in into verifiable engineering decisions.
