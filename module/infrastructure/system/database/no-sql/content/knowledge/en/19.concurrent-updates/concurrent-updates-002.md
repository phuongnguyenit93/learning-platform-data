# Lost Updates, Value Overwrites, and How to Reproduce Them

In an application using a NoSQL database, two requests can read **the same stale value**, compute a new result independently, and overwrite a field one after another. Both write commands may be acknowledged as successful by the DBMS, yet the result of one request **disappears from the final state**. This phenomenon is called a **lost update**.

For example, a store has 10 units of a product in stock. Two customers simultaneously buy 1 unit each:

~~~text
Initial: available = 10

Request A reads available = 10
Request B reads available = 10

A computes 10 - 1 = 9
B computes 10 - 1 = 9

A writes available = 9
B writes available = 9

Stored result: available = 9
Correct result if both orders were accepted: available = 8
~~~

**One inventory deduction was lost**, even though both requests may have received successful write responses. The bug is not in the subtraction. It lies in both requests **making write decisions based on the same stale state** without any mechanism to detect or coordinate contention.

This lesson belongs to the **Concurrent Updates** chapter of the **NoSQL Database** module. Its contents focus on:

1. Understanding lost updates accurately and the difference between **full-document overwrites**, **single-field overwrites**, and **atomic updates**.
2. Reproducing the bug using a controlled execution schedule rather than relying on multithreaded luck.
3. Understanding why **atomicity of individual write commands** is not enough to protect a **read–compute–write** sequence.
4. Fixing the issue with **server-side atomic updates**, **conditional writes / compare-and-set (CAS)**, **version/revision**, transactions, and proper retries.
5. Comparing MongoDB, Redis, DynamoDB, and Cassandra, while recognizing remaining issues related to **idempotency**, **write skew**, replication, and multi-record operations.

## 1. A Three-Step Operation and a Window of Risk

Updating a field by incrementing or decrementing in application code is often written like this:

~~~text
1. READ:    fetch current state from DB
2. MODIFY:  compute new state in application
3. WRITE:   write new state back to DB
~~~

This pattern is called **read-modify-write**. It is not inherently wrong; the problem is **the time window between the read and the write**:

~~~text
       READ                       WRITE
        │                           │
        ▼                           ▼
App holds a local copy ----------> Writes based on copy
          \_____________________/
             Contention window

During this interval, another client may update the same data.
~~~

A DBMS command like `updateOne` may execute atomically at the single-document level, but that does not make **the entire three-step sequence in the application** atomic.

### Like Counter Example

~~~javascript
// Illustrates a pattern prone to lost updates.
const post = await posts.findOne({ _id: "POST-7" });
const nextCount = post.likeCount + 1;

await posts.updateOne(
  { _id: "POST-7" },
  { $set: { likeCount: nextCount } }
);
~~~

If two users both read `likeCount = 100`, both may write `101`. The correct result for the total increments is `102`.

**Key takeaway:** an operation shaped like "take the current value and add/subtract" should not by default be implemented by **reading into the application, computing, and overwriting** when multiple writers can contend.

## 2. What Does Value Overwrite Mean?

An **overwrite** is when a writer replaces an existing value with a new value. Overwriting can be completely valid behavior or the cause of lost updates, depending on semantics.

### Intentional Overwrite

An admin updates a product description:

~~~text
description: "100-page notebook"
       ↓
description: "120-page notebook"
~~~

If this is the latest intentionally accepted change, replacing the old value can be correct.

### Overwrite Based on a Stale Copy

User A and User B both open an edit form:

~~~text
Initial:
  title       = "Notebook"
  description = "100 pages"
  revision    = 4

A opens form at revision 4, edits title to "A5 Notebook".
B opens form at revision 4, edits description to "120 pages".

A writes full object:
  title       = "A5 Notebook"
  description = "100 pages"

B writes full object:
  title       = "Notebook"
  description = "120 pages"
~~~

If B writes last, **A's title edit can disappear**, even though the two users edited different fields. The reason is that B sent back **the old object including fields B did not intend to edit**.

### Distinguishing Three Update Approaches

| Approach | Example | Risk |
| --- | --- | --- |
| Replace entire document | `replaceOne` with previously read copy | Easily overwrites fields the writer did not intend to change |
| Write a field with a value computed from a stale read | `$set: {count: oldCount + 1}` | May lose an increment/decrement |
| Express the transformation directly in the DBMS | `$inc: {count: 1}` | Avoids lost updates for single-field increments within an appropriate atomic scope |

**Not every `$set` is bad.** If a request intends "set name to X regardless of the previous name", `$set` may be the right update. But if the intent is "add 1 to the current value", writing `$set` with a value computed from an old snapshot **does not express concurrent intent accurately**.

## 3. Execution Schedules (*Interleaving*) Explain Lost Updates

Given `count = 10` and two logical transactions:

~~~text
T1: count = count + 1
T2: count = count + 1
~~~

### Safe Serial Schedule

~~~text
Time      | T1                    | T2
--------- | --------------------- | ---------------------
1         | Read count = 10       |
2         | Write count = 11      |
3         |                       | Read count = 11
4         |                       | Write count = 12

Result: count = 12
~~~

### Interleaved Schedule Causing a Lost Update

~~~text
Time      | T1                    | T2
--------- | --------------------- | ---------------------
1         | Read count = 10       |
2         |                       | Read count = 10
3         | Compute next = 11     |
4         |                       | Compute next = 11
5         | Write count = 11      |
6         |                       | Write count = 11

Result: count = 11
~~~

Both T1 and T2 can say "my write command executed", yet the logical effect of **two increments** is stored as only one increment.

### "Last Writer Wins" Does Not Solve Business Intent

If the write command is "set avatar to new image", a **last writer wins** policy is sometimes acceptable. But for "add points", "deduct stock", "write two parts of an order", or "debit balance", losing one effect is a business bug.

We must distinguish:

- **Final value**: the DB shows 11.
- **Set of effects acknowledged by the application**: two users incremented once each.
- **Desired invariant**: the result must reflect two increments, i.e., 12.

A lost update is identified when a valid effect, semantically accepted by the application, **is no longer present in the final state**.

## 4. Is Lost Update a Bug Exclusive to NoSQL?

No. Lost updates can occur whenever developers use unprotected read-modify-write in **SQL, NoSQL, file storage, or shared memory**.

In NoSQL, this phenomenon is especially notable because:

- Many APIs provide very simple **get–put** commands that tempt applications to run logic on the client.
- Data may span multiple **documents/partitions** with different atomicity boundaries.
- Some systems prioritize scalability and support **eventual consistency** on secondary read paths.
- Update, CAS, transaction, or LWT protocols differ across DBMSs.
- Clients may retry after timeouts and apply duplicate effects without idempotency.

**You cannot conclude that "NoSQL allows lost updates" as a mandatory trait.** Many systems provide atomic updates and conditional operations sufficient to prevent this bug within their design scope. Choosing the right operations and data model is the designer's responsibility.

## 5. Atomicity of a Single Write Differs from Atomicity of Read-Modify-Write

MongoDB, for example, guarantees that a single-document update executes **atomically at the document scope**. Now look at this snippet:

~~~javascript
const doc = await collection.findOne({ _id: "counter" });
const next = doc.value + 1;

await collection.updateOne(
  { _id: "counter" },
  { $set: { value: next } }
);
~~~

There are two separate DB operations:

~~~text
findOne()          → returns snapshot at read time
updateOne($set)    → writes the exact computed value next
~~~

`updateOne` cannot know on its own that `next` was computed from a **stale** value. It obeys the request "set value to next" and can succeed even if another writer updated the document in between.

If the intent is to increment, express the intent directly:

~~~javascript
await collection.updateOne(
  { _id: "counter" },
  { $inc: { value: 1 } }
);
~~~

Two `$inc` commands on the same document are applied under MongoDB's atomic update semantics; each increment **operates on the current value at update time**, not an old number computed in the application.

> **Guarantee scope:** the `$inc` solution works for simple increments/decrements within a single document, provided data types are valid and other writers do not overwrite the field using the old pattern. It does not by itself protect an operation spanning multiple documents or a call retried after a timeout.

## 6. Reproducing the Bug with a Controlled Schedule

To study lost updates, you do not need to fire thousands of requests hoping for a race. You can **force two workers to read the same value before either writes**.

Steps:

~~~text
Initialize value = 10
       │
       ├─────────────┐
       ▼             ▼
   Worker A       Worker B
   READ 10        READ 10
       │             │
       └──────┬──────┘
              ▼
      Barrier: both have
      finished reading
              │
       ┌──────┴──────┐
       ▼             ▼
   WRITE 9         WRITE 9
       │             │
       └──────┬──────┘
              ▼
         value = 9
~~~

A **barrier** is a synchronization point in the test: neither worker writes until both have finished reading. This reproduces the failure condition **deterministically**; the order of the two writes does not matter because both write 9.

### Why Not Use `sleep(100)` as the Sole Evidence?

A program like:

~~~javascript
const current = await read();
await sleep(100);
await write(current - 1);
~~~

may make a race more likely, but **does not guarantee** the two workers read the same value: scheduler decisions, CPU load, networking, and request ordering can vary. An explicit barrier ensures the test result is explained by the operation schedule rather than lucky sleep timing.

## 7. MongoDB Lab: Complete Reproduction Script

The example below uses **Node.js and the MongoDB driver** to reproduce a lost update on a single document. It does not require multi-document transactions.

### 7.1. Environment and Safe Scope

Setup:

- A **test-only** MongoDB instance accessible at `mongodb://127.0.0.1:27017`.
- Node.js and the `mongodb` package compatible with your environment.
- Run only against the test database `nosql_lost_update_lab`.

You can install the package in a dedicated lab directory:

~~~bash
npm init -y
npm install mongodb
~~~

Create `lost-update-demo.js`. **Never run against production data**: the script intentionally replaces the demo document on each run.

### 7.2. Script

~~~javascript
const { MongoClient } = require("mongodb");

const uri = process.env.MONGO_URL || "mongodb://127.0.0.1:27017";
const client = new MongoClient(uri);

async function resetCounter(collection) {
  await collection.replaceOne(
    { _id: "counter-demo" },
    {
      _id: "counter-demo",
      value: 10,
      revision: 0
    },
    { upsert: true }
  );
}

async function main() {
  await client.connect();

  try {
    const collection = client
      .db("nosql_lost_update_lab")
      .collection("counters");

    await resetCounter(collection);

    // Neither worker may write until BOTH have read.
    let readersReady = 0;
    let releaseBarrier;
    const barrier = new Promise((resolve) => {
      releaseBarrier = resolve;
    });

    async function naiveDecrement(workerName) {
      // READ: fetch a copy of the current value.
      const snapshot = await collection.findOne({
        _id: "counter-demo"
      });

      console.log(workerName, "read", snapshot.value);

      readersReady++;
      if (readersReady === 2) {
        releaseBarrier();
      }

      // Block until both workers have finished reading.
      await barrier;

      // MODIFY: value computed from stale snapshot.
      const next = snapshot.value - 1;

      // WRITE: does not check current value or revision.
      const result = await collection.updateOne(
        { _id: "counter-demo" },
        { $set: { value: next } }
      );

      console.log(
        workerName,
        "set value to",
        next,
        "matched",
        result.matchedCount,
        "modified",
        result.modifiedCount
      );
    }

    await Promise.all([
      naiveDecrement("A"),
      naiveDecrement("B")
    ]);

    const finalDoc = await collection.findOne({
      _id: "counter-demo"
    });

    console.log("Expected value:", 8);
    console.log("Actual value:  ", finalDoc.value);
  } finally {
    await client.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
~~~

Run:

~~~bash
node lost-update-demo.js
~~~

### 7.3. Output to Observe

~~~text
A read 10
B read 10
A set value to 9 matched 1 modified 1
B set value to 9 matched 1 modified 0
Expected value: 8
Actual value:   9
~~~

This is **one illustrative output**. Log ordering may vary. On the second write, `matchedCount` can still be `1`, while `modifiedCount` can be `0` because the field already holds 9 from the previous write. The key point is that **both workers intended to perform one decrement, yet the final state reflects only one decrement**.

### Why Does This Script Reproduce Deterministically?

1. `resetCounter` resets the document to `value = 10`.
2. `barrier` guarantees both A and B received `snapshot.value = 10`.
3. Both compute `next = 9`.
4. Both `updateOne` calls filter only by `_id`, so both match and execute.
5. Without CAS or server-side decrement, the final value is 9.

This is an **intentionally forced interleaving**; in a real system, races happen not because of a barrier, but because concurrent user requests naturally overlap within that read–write window.

## 8. Fix 1: Server-Side Atomic Updates

For **increments, decrements, array appends, and simple conditional updates**, the right approach is usually to push the operation into the DBMS.

### 8.1. Replace Snapshot-Based `$set` with `$inc`

~~~javascript
await collection.updateOne(
  { _id: "counter-demo" },
  { $inc: { value: -1 } }
);
~~~

Two workers executing this command concurrently change `value: 10 → 9 → 8` in the order the DBMS serializes atomic updates on the document.

There is no need for:

~~~javascript
const snapshot = await collection.findOne(...);
const next = snapshot.value - 1;
~~~

because the application **does not need to compute the new value itself**.

### 8.2. Re-Running the Two Workers with `$inc`

After running the buggy example, reset the document:

~~~javascript
await resetCounter(collection);

await Promise.all([
  collection.updateOne(
    { _id: "counter-demo" },
    { $inc: { value: -1 } }
  ),
  collection.updateOne(
    { _id: "counter-demo" },
    { $inc: { value: -1 } }
  )
]);

const result = await collection.findOne({
  _id: "counter-demo"
});

console.log(result.value); // 8
~~~

This snippet is an add-on running in the same driver environment with `collection` already initialized. Do not run both demos concurrently on the same document when measuring individual outcomes.

### 8.3. When Business Conditions Are Needed

If `value` represents **sellable inventory**, deduct only when sufficient stock exists:

~~~javascript
const quantity = 3;

if (!Number.isSafeInteger(quantity) || quantity <= 0) {
  throw new Error("Invalid quantity");
}

const result = await inventory.updateOne(
  {
    _id: "SKU-100",
    available: { $gte: quantity }
  },
  {
    $inc: { available: -quantity }
  }
);

if (result.matchedCount !== 1) {
  // SKU does not exist or insufficient quantity.
}
~~~

The `available >= quantity` check and stock deduction occur in **the same single-document atomic update**. Two customers both wanting 3 units when only 5 remain cannot both use the same "5 remaining" state to subtract down to 2 twice.

**Difference from the buggy code:** the condition is not in an application `if` statement checking a stale snapshot; it is in the **filter of the update operation itself**.

### Do Not Use `$inc` for Every Intent

`$inc` fits addition/subtraction well, but does not by itself solve:

- Replacing an entire document where version conflicts must be detected.
- Protecting multiple documents that must update together.
- Ensuring a retried request does not deduct inventory twice.
- Updating a state machine with complex conditions.
- Monetary arithmetic with precision/overflow beyond the chosen numeric type.

Those needs require CAS, transactions, idempotency, or an appropriate data model.

## 9. Fix 2: Optimistic Concurrency with Revision

**Optimistic concurrency control (OCC)** lets multiple readers read the same data, but requires writes to prove that **the version they relied on is still current**.

Add a `revision` field:

~~~json
{
  "_id": "counter-demo",
  "value": 10,
  "revision": 7
}
~~~

The client reads `value = 10, revision = 7` and wants to write 9. Instead of:

~~~javascript
collection.updateOne(
  { _id: "counter-demo" },
  { $set: { value: 9 } }
);
~~~

use:

~~~javascript
const result = await collection.updateOne(
  {
    _id: "counter-demo",
    revision: 7
  },
  {
    $set: { value: 9 },
    $inc: { revision: 1 }
  }
);

if (result.matchedCount === 0) {
  // Either revision changed or the document no longer exists.
}
~~~

If worker A advances revision from 7 to 8, worker B still carrying revision 7 will **no longer match the filter**.

### CAS Execution Schedule

~~~text
Initial: value=10, revision=7

A reads: 10, revision=7
B reads: 10, revision=7

A:
  UPDATE IF revision=7
  SET value=9, revision=8
  → matchedCount=1

B:
  UPDATE IF revision=7
  SET value=9, revision=8
  → matchedCount=0

Result:
  value=9, revision=8
  B detects a conflict and must not report success.
~~~

CAS **does not complete B's request automatically**; it turns a silent overwrite into a **detectable conflict**.

### Retrying After Conflict

If B still wants to decrement by one, B must:

1. Re-read the new state `value=9, revision=8`.
2. Verify that business conditions still hold.
3. Recompute `next=8`.
4. Send the update with condition `revision=8`.
5. If matched, the result is `value=8, revision=9`.

**Never retry by resending `value=9` with the new revision**, as that still records only one decrement. Retries must **recompute from the latest state**.

## 10. CAS Retry Pattern in Node.js

Example function to decrement by one with a bounded number of attempts:

~~~javascript
async function decrementWithRevision(
  collection,
  documentId,
  maxAttempts = 5
) {
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const snapshot = await collection.findOne({
      _id: documentId
    });

    if (snapshot === null) {
      throw new Error("NOT_FOUND");
    }

    if (
      !Number.isSafeInteger(snapshot.value) ||
      !Number.isSafeInteger(snapshot.revision)
    ) {
      throw new Error("INVALID_COUNTER_STATE");
    }

    if (snapshot.value < 1) {
      return { applied: false, reason: "INSUFFICIENT_VALUE" };
    }

    const result = await collection.updateOne(
      {
        _id: documentId,
        revision: snapshot.revision
      },
      {
        $set: { value: snapshot.value - 1 },
        $inc: { revision: 1 }
      }
    );

    if (result.matchedCount === 1) {
      return { applied: true, attempts: attempt };
    }

    // Revision changed during the read-write window.
    // Re-read and recompute; do not use next from the old snapshot.
  }

  throw new Error("TOO_MANY_CONCURRENT_CONFLICTS");
}
~~~

Usage:

~~~javascript
await resetCounter(collection);

await Promise.all([
  decrementWithRevision(collection, "counter-demo"),
  decrementWithRevision(collection, "counter-demo")
]);

const finalDoc = await collection.findOne({
  _id: "counter-demo"
});

console.log(finalDoc.value);    // 8
console.log(finalDoc.revision); // 2
~~~

This example **decrements a counter from a fresh snapshot**. In production:

- Under high contention, add **backoff/jitter** and sensible retry limits.
- If multiple fields depend on one another, compute and update them together under appropriate conditions.
- If a request can be resent after a **timeout where commit status is unknown**, you need an **idempotency key**, because CAS retry handles *conflicts*, not re-executing an already succeeded intent.
- If another writer modifies `value` **without incrementing revision**, detection breaks down.

### Revision Is a Contract Across All Writers

If an admin script runs:

~~~javascript
db.counters.updateOne(
  { _id: "counter-demo" },
  { $set: { value: 999 } }
);
~~~

without incrementing `revision`, an older client may still see a matching revision and overwrite `value=999`. Therefore, OCC is only safe when **every relevant write path updates revision under the same rule**.

Batch migrations, background jobs, and admin operations must never silently bypass that contract.

## 11. Compare-and-Set by Value, Version, and Business Conditions

CAS does not strictly require a revision field. You can match against the **value that was read**:

~~~javascript
const snapshot = await collection.findOne({
  _id: "counter-demo"
});

const result = await collection.updateOne(
  {
    _id: "counter-demo",
    value: snapshot.value
  },
  {
    $set: { value: snapshot.value - 1 }
  }
);
~~~

If the value changed, the filter will not match. However, **matching only by value can suffer from the ABA problem**.

### The ABA Problem

~~~text
T0: value = A
Client X reads A

T1: another writer changes A → B
T2: another writer changes B → A

T3: Client X sees value still equals A
    → assumes nothing changed between T0 and T3
~~~

If the operation's meaning depends on **whether the state ever changed**, checking value A alone is insufficient. A reliably incremented revision:

~~~text
T0: value=A, revision=1
T1: value=B, revision=2
T2: value=A, revision=3
~~~

detects the modification even when the value returns to A.

### CAS and Business Conditions Often Work Together

Stock reservation example:

~~~javascript
await inventory.updateOne(
  {
    _id: "SKU-100",
    revision: observedRevision,
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      reservedTotal: quantity,
      revision: 1
    }
  }
);
~~~

Here:

- `revision` detects changes since the client's snapshot.
- `available >= quantity` protects the sufficient-stock condition.
- `$inc` updates the counters together on **one document**.

Not every business operation needs all three. Pick the **simplest mechanism that still protects all invariants**.

## 12. Java: Broken Read-Modify-Write vs. Correct Atomic Update

Since Java applications commonly use the MongoDB Java Sync Driver or similar abstractions, let us look at two code patterns.

### 12.1. Pattern Prone to Lost Updates

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

// collection is already configured and connected.
void decrementNaively(MongoCollection<Document> collection) {
    Document snapshot = collection
            .find(eq("_id", "counter-demo"))
            .first();

    if (snapshot == null) {
        throw new IllegalStateException("Missing counter");
    }

    int oldValue = snapshot.getInteger("value");
    int nextValue = oldValue - 1;

    // Can overwrite another writer's result.
    collection.updateOne(
            eq("_id", "counter-demo"),
            set("value", nextValue)
    );
}
~~~

If two threads read the same `oldValue` and then write, each sends **a constant nextValue**. The DBMS executes the update commands, unaware that both constants were derived from a stale copy.

### 12.2. Using Atomic Increment/Decrement

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.inc;

void decrementAtomically(MongoCollection<Document> collection) {
    collection.updateOne(
            eq("_id", "counter-demo"),
            inc("value", -1)
    );
}
~~~

This operation does not need to read `value` into Java before decrementing. **DBMS atomicity** handles two decrements on the same document without bugs from stale client-side computation.

### 12.3. Java with Revision/CAS

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

boolean decrementWithCasOnce(
        MongoCollection<Document> collection
) {
    Document snapshot = collection
            .find(eq("_id", "counter-demo"))
            .first();

    if (snapshot == null) {
        throw new IllegalStateException("Missing counter");
    }

    int observedValue = snapshot.getInteger("value");
    int observedRevision = snapshot.getInteger("revision");

    if (observedValue < 1) {
        return false; // Out of stock.
    }

    UpdateResult result = collection.updateOne(
            and(
                    eq("_id", "counter-demo"),
                    eq("revision", observedRevision)
            ),
            combine(
                    set("value", observedValue - 1),
                    inc("revision", 1)
            )
    );

    // false may indicate conflict; caller should re-read or
    // distinguish outcomes per the business contract.
    return result.getMatchedCount() == 1;
}
~~~

This is **a single CAS attempt**, without retry/backoff/idempotency yet. Never write an unbounded `while(true)` retry loop in a high-contention system; contention can trigger a retry storm and spike p99 latency.

## 13. Full-Document Overwrites vs. Field-Level Updates

Returning to two users editing a profile:

~~~json
{
  "_id": "U42",
  "displayName": "An",
  "city": "Da Nang",
  "revision": 7
}
~~~

Both read revision 7:

- A changes `displayName` to `"An Nguyen"`.
- B changes `city` to `"Ha Noi"`.

### Replacing the Document with an Old Snapshot

~~~javascript
// B sends the entire object read before A's change.
await users.replaceOne(
  { _id: "U42" },
  {
    _id: "U42",
    displayName: "An",
    city: "Ha Noi",
    revision: 7
  }
);
~~~

If A already changed `displayName`, B's full-document replacement can restore `displayName="An"`. This is a lost update even though B only meant to update the city.

### Field-Level Patching Reduces Overwrite Scope

~~~javascript
await users.updateOne(
  { _id: "U42" },
  { $set: { city: "Ha Noi" } }
);
~~~

If A only updates `displayName` with a separate `$set`, updates to distinct fields can generally coexist in the document.

However, **field-level patches do not replace OCC in all cases**:

- Two users changing `city` still conflict on intent.
- A change in `city` may need to stay consistent with `country` and `postalCode`.
- The rule "allow edits only if revision is still current" is not checked when filtering solely by `_id`.

### Choosing a Conflict Policy by Business Semantics

| Data | Is last-write-wins acceptable? | Mechanisms to consider |
| --- | --- | --- |
| UI theme color | Possibly | `$set`/LWW if product accepts it |
| Collaboratively edited document text | Usually needs concurrent edit protection | Revision, merge, OT/CRDT depending on problem |
| Like count | Should not lose valid increments | Atomic increment/idempotency |
| Account balance | Must not lose ledger entries | Atomic conditional update/ledger/transaction |
| Inventory | Must not oversell stock | Conditional atomic decrement |
| Order status | Arbitrary transitions unacceptable | Conditional state transition/revision |

**Right or wrong depends on semantics.** LWW can be a deliberate conflict policy for overwritable data, but is unsuitable when every increment/decrement effect must be preserved.

## 14. Do Transactions Automatically Eliminate Lost Updates?

**Transactions** provide guarantees within a defined scope, but you must check the **isolation level**, query patterns, and update operations.

Suppose two transactions both read a document and then attempt to write back from the snapshot:

~~~text
T1: read value=10
T2: read value=10
T1: write value=9
T2: write value=9
~~~

A DBMS may detect a write conflict and abort one transaction under an appropriate isolation configuration. Another system or different transaction usage might behave differently, especially if reads occur outside the transaction or under weaker isolation.

**Do not conclude "just turn on transactions" without asking whether the transaction actually prevented the invalid schedule.**

### MongoDB Multi-Document Transactions

In MongoDB, multi-document transactions can allow inventory and reservation operations to commit together. Competing writes can cause write conflicts/aborts and must be retried following driver guidelines.

However:

- If the invariant is only decrementing a counter in a single document, `$inc`/conditional updates are usually simpler than multi-document transactions.
- If transactions modify **different documents** based on the same predicate over aggregate totals, you must analyze **write skew** risks.
- Reads executed outside the transaction do not automatically become part of the transaction snapshot.
- Retried transaction callbacks must never send emails, invoke payment gateways, or trigger non-idempotent external side effects.

### A Small Transaction Beats a Vague Large Transaction

For example:

~~~text
BEGIN
  Conditional decrement inventory
  Insert reservation keyed by requestId
COMMIT
~~~

is far more appropriate than:

~~~text
BEGIN
  Read inventory
  Call payment HTTP (waits 8 seconds)
  Send email
  Update inventory
COMMIT
~~~

HTTP calls and emails do not belong inside a DB transaction. Holding a transaction open across slow steps increases contention, timeouts, and recovery complexity.

## 15. Lost Update Differs from Write Skew

Both phenomena can break an invariant, yet they are **not identical**.

### Lost Update — Same Value Overwritten

~~~text
count = 10
A reads 10, writes 11
B reads 10, writes 11
→ one increment is lost
~~~

### Write Skew — Two Different Records Together Violate a Condition

For example, there must always be **at least one person on call**:

~~~text
Initial:
  doctorA.onCall = true
  doctorB.onCall = true

T1 reads both, then turns off doctorA.onCall
T2 reads both, then turns off doctorB.onCall

Both transactions write to two different records.
Possible outcome:
  doctorA.onCall = false
  doctorB.onCall = false
  → invariant broken
~~~

In some systems under **snapshot isolation**, two transactions modifying two different records do not hit a direct write-write conflict; hence write skew remains possible.

| Criterion | Lost update | Write skew |
| --- | --- | --- |
| Typical scope | One value/record overwritten by multiple writers | Multiple records linked by a shared invariant |
| Failure symptom | One update disappears | Combined updates produce an invalid state |
| Single-field atomic increment | Often solves simple increments | Insufficient if the invariant spans multiple records |
| CAS via a shared revision | Can detect contention | Needs a shared conflict point or serializable/suitable protocol |

Therefore, when data becomes corrupted, identify the **specific update schedule** instead of calling every concurrency bug a lost update.

## 16. Redis: GET/SET Can Lose Updates

Redis executes single commands atomically according to each command's semantics on a single instance, but **two separate `GET` and `SET` commands from an application do not form a read-modify-write transaction**.

Example:

~~~text
GET counter  → A gets 10
GET counter  → B gets 10
SET counter 9  (A)
SET counter 9  (B)
~~~

Result is 9 instead of 8.

### Use Atomic Commands

~~~redis
SET counter 10
DECR counter
DECR counter
GET counter
~~~

Expect `GET counter` to return `8` if all commands succeed and no other writer intervenes.

For compound conditions like "deduct only if enough stock exists", a bare `DECRBY` can go negative when multiple requests deduct concurrently, so checking and updating must happen in **one coordinated operation**.

### WATCH + MULTI/EXEC

Pseudocode:

~~~text
WATCH inventory:SKU-100
current = GET inventory:SKU-100

if current < quantity:
    UNWATCH
    return INSUFFICIENT_STOCK

MULTI
DECRBY inventory:SKU-100 quantity
EXEC

if EXEC indicates watched key changed:
    retry by reading a new value
else:
    success
~~~

`WATCH` implements a form of **optimistic concurrency**: if the key changed before `EXEC` under Redis semantics, the queued commands do not execute as intended and the application can re-read and retry.

**Note:** `MULTI/EXEC` does not provide general rollback on runtime errors like SQL transactions. For complex scripts/commands, you must consider type errors and partial effects. Redis durability also depends on persistence, replication, and configuration, which cannot be inferred from `WATCH`.

### Lua Script to Check Then Deduct

On a Redis instance supporting atomic script execution with valid keys within the deployment scope:

~~~lua
-- KEYS[1] = inventory key
-- ARGV[1] = quantity as a positive integer validated by the caller

local current = tonumber(redis.call("GET", KEYS[1]))
local quantity = tonumber(ARGV[1])

if not current or not quantity or quantity <= 0 then
    return redis.error_reply("INVALID_STATE_OR_QUANTITY")
end

if current < quantity then
    return 0
end

redis.call("DECRBY", KEYS[1], quantity)
return 1
~~~

This snippet applies to an integer counter where no other writer bypasses the rule. In production systems, you must handle numeric range/overflow, authoritative sources, idempotency, and Redis Cluster key-slot rules if the script touches multiple keys.

**Do not use a Redis script as the default way to protect money/inventory if Redis is only a cache that can evict data** while the business requires durable authoritative storage.

## 17. DynamoDB: UpdateExpression and ConditionExpression

DynamoDB supports updating an item using in-database arithmetic and **conditional writes**.

### Pattern Prone to Lost Updates

~~~text
A GetItem inventory → available=10
B GetItem inventory → available=10

A PutItem with available=9
B PutItem with available=9
~~~

Without version/state conditions, one deduction can be lost. Replacing an item with `PutItem` can also overwrite other attributes if a stale snapshot is sent.

### Putting the Deduction Inside UpdateItem

Low-level API request payload example:

~~~javascript
const input = {
  TableName: "Inventory",
  Key: {
    pk: { S: "SKU#100" }
  },
  UpdateExpression: "SET available = available - :q",
  ConditionExpression:
    "attribute_exists(pk) AND available >= :q",
  ExpressionAttributeValues: {
    ":q": { N: "3" }
  }
};
~~~

This request expresses:

- Update only an existing item.
- Deduct only when `available >= 3`.
- Compute the new value at update execution time rather than passing a stale constant.

This is an **illustrative payload** for `UpdateItem`, not a complete SDK call. You must use the proper client, marshalling, permissions, key schema, attribute types, and error handling.

### CAS with Revision

If the application needs to guard form edits:

~~~text
Key = USER#42
revision = 7
~~~

A conditional update can require:

~~~text
ConditionExpression: revision = :expectedRevision
UpdateExpression:
  SET displayName = :newName,
      revision = revision + :one
~~~

If revision has changed, DynamoDB returns a conditional check failure instead of silently accepting an overwrite.

### A GSI Is Not a Source for Strong Conditional Write Checks

DynamoDB GSIs update via **eventual consistency**. Do not rely on querying a GSI and not finding an item to conclude the item does not exist and perform a "check-then-put" to protect uniqueness or inventory.

**Conditional writes should target the authoritative item/key**, or use multi-item transactions within service limits if the invariant spans multiple items.

## 18. Cassandra: LWT/IF to Detect Stale Values

In Cassandra, a regular CQL operation updates columns according to Cassandra's write and conflict-resolution semantics. If an application reads a value, computes a new value, and sends an unconditional `UPDATE`, it risks overwriting based on stale data.

To implement **compare-and-set**, Cassandra provides **Lightweight Transactions (LWT)** using an `IF` clause within supported scope.

Suppose we have table:

~~~sql
CREATE TABLE stock_by_sku (
    sku text PRIMARY KEY,
    available int,
    revision int
);
~~~

The application reads:

~~~text
sku       = SKU-100
available = 10
revision  = 7
~~~

Then wants to deduct 1:

~~~sql
UPDATE stock_by_sku
SET available = 9,
    revision = 8
WHERE sku = 'SKU-100'
IF revision = 7;
~~~

If revision is no longer 7, LWT does not apply the update, and the application must re-read, check stock, and recompute.

### Do Not Confuse LWT with an Unconditional UPDATE

~~~sql
UPDATE stock_by_sku
SET available = 9
WHERE sku = 'SKU-100';
~~~

This command sends **a concrete value**; it does not express "subtract 1 from the current quantity". If two writers both pick 9 from a stale read, one decrement effect can be lost.

### Do Not Use Cassandra Counters Indiscriminately

Cassandra has a counter type and counter update semantics, but counters are not a drop-in replacement for **conditional stock decrements**, idempotency, or transactions. Constraints on counters, retries, and LWT must be verified against your actual Cassandra version and architecture.

**LWT has higher coordination/latency cost than normal writes**, so use it only when atomic conditions are genuinely needed. For high-volume updates and other access patterns, you may need partition/aggregate redesign or a dedicated update serializer.

## 19. Last-Write-Wins in Distributed Systems Is Not CAS

In some distributed systems, multiple updates may arrive at replicas at different times. One conflict-resolution policy is **last-write-wins (LWW)**: choosing whichever version is considered "newest" by system metadata/timestamps.

For example, two writers write to the same key:

~~~text
Writer A: profile.city = "Ha Noi"
Writer B: profile.city = "Da Nang"
~~~

If the product chooses "latest value wins", either value can be valid under that policy. But for:

~~~text
Writer A: increment counter by 1
Writer B: increment counter by 1
~~~

LWW over **two precomputed values** does not merge the two increment intents into +2.

### Distinct Concepts

| Mechanism | Designed for | Does not guarantee by itself |
| --- | --- | --- |
| LWW | Picking one value among competing writes | Merging all changes |
| Atomic increment | Applying addition/subtraction at storage | Preventing duplicate requests after timeout |
| CAS/revision | Writing only if state/version is unchanged | Correct retries and idempotency |
| Transaction | Protecting a set of operations within a boundary | Rolling back external non-DB side effects |
| Suitable CRDT counter | Merging increments/decrements across replicas per designed semantics | Enforcing invariants like "non-negative" without coordination |

### Physical Clocks and Update Ordering

A timestamp-based LWW policy is affected by how timestamps and clocks work. You cannot infer that "the value written last in wall-clock time always wins" when a system allows client-provided write timestamps, clock skew, or custom conflict resolution.

For money, quotas, or orders, you need an **explicit ordering and constraint model** rather than hoping timestamps resolve business contention.

## 20. Lost Updates and Idempotency Are Two Different Bugs

Suppose inventory is 10 and a client orders 1 unit:

~~~text
Client sends request R-100
Server executes atomic decrement → available=9
Server commits, but HTTP response is lost

Client retries request R-100
Server executes atomic decrement again → available=8
~~~

Here **there is no lost update**. Both decrements were faithfully stored, but **the same intent was applied twice**.

By contrast, in a lost update:

~~~text
Client A request R-100 → wants -1
Client B request R-101 → wants -1

Both read 10 and write 9.
Result is only -1 despite two independent intents.
~~~

### Comparison Table

| Phenomenon | What happened? | Typical mechanism |
| --- | --- | --- |
| Lost update | A valid effect disappears due to overwrite | Atomic operation, CAS, appropriate transaction |
| Duplicate effect | One intent is applied multiple times | Idempotency key, unique claim, transaction |
| Write skew | Different records modified, shared invariant breaks | Serializable/protocol/shared aggregate |
| Stale read | Client reads old data from replica/index/cache | Choose appropriate consistency/freshness path |
| Out-of-order event | Older update arrives later and overwrites newer state | Revision/sequence, conditional apply |

**Do not use `$inc` alone and claim "retries are safely handled".** If a request is resent, `$inc` executes again unless idempotency is enforced at the proper boundary.

## 21. Designing Idempotency for Stock Deduction

A business pattern might use:

~~~text
requestId = "R-100"
sku       = "SKU-100"
quantity  = 1
~~~

Constraints:

1. One `requestId` represents **one reservation intent**.
2. If the same ID and same payload are sent again, return the stored result.
3. If the same ID has a different payload, report a conflict.
4. Inventory deduction and reservation/claim ID creation must commit together if the invariant requires it.

A logical transaction:

~~~text
BEGIN
  Create reservation(requestId) only if absent
  Decrement inventory if available >= quantity
COMMIT
~~~

Or adjust ordering as suited to the DBMS, provided atomicity and all conditions remain intact.

If the transaction aborts because the request ID already exists, the application layer must **read the committed reservation**, compare payloads, and return the corresponding result.

**Idempotency does not have to be implemented exclusively with multi-document transactions.** If all state can be modeled in a single atomic aggregate, or the DBMS supports transactional conditions across items, other paths work too. What matters is that **the same intent never applies extra effects within the commit boundary**.

## 22. Application-Level Conflict Resolution Strategies

Not every CAS failure should **automatically retry and keep writing**.

### 22.1. Increment/Decrement Counters

If the intent remains valid, the client can re-read and recompute, or use an atomic increment from the start.

### 22.2. Text Editing

If two users edit the same description, auto-retrying by fetching the latest copy and overwriting with old text can erase the other user's changes. Instead:

- Report a conflict and ask for review.
- Display a diff or the newer version.
- Perform a controlled merge.
- Use a dedicated collaborative editing mechanism if the product requires it.

### 22.3. Inventory, Balances, and Quotas

If CAS fails:

- Re-read the current value.
- Check the sufficient balance/stock condition **again**.
- If insufficient, return a proper business rejection.
- If sufficient, retry within bounded limits.
- Never alter price/quantity autonomously without business authorization.

### 22.4. State Machines

For example, transitions:

~~~text
PENDING → PAID
PENDING → CANCELLED
~~~

Two requests act on `PENDING`. Once one request transitions the state, the other cannot overwrite by default. You must check **whether transitioning from the new state is valid**.

### Conflict Policies Should Be Explicit

| Change type | Potentially appropriate post-conflict behavior |
| --- | --- |
| Repeatable counter increment intent | Recompute and retry, bounded retries |
| User-edited form data | Return `409 Conflict` or request merge |
| Stock deduction | Re-read and re-check condition; may reject |
| Order status update | Validate transition from new state |
| Payment recording | Look up by idempotency ID; do not charge again |

**Returning HTTP 409 is not an automatic DBMS feature**; it is a choice to map conflicts into your API contract.

## 23. Lost Updates Across Multiple Coupled Fields

Suppose an inventory document:

~~~json
{
  "_id": "SKU-100",
  "capacity": 10,
  "available": 10,
  "reservedTotal": 0
}
~~~

Simple invariant:

\[
available \ge 0,\qquad
reservedTotal \ge 0,\qquad
available+reservedTotal=capacity
\]

Two requests each reserve 3 units. A broken approach:

~~~javascript
const stock = await inventory.findOne({ _id: "SKU-100" });

if (stock.available >= 3) {
  await inventory.updateOne(
    { _id: "SKU-100" },
    {
      $set: {
        available: stock.available - 3,
        reservedTotal: stock.reservedTotal + 3
      }
    }
  );
}
~~~

If both read the initial state, both write:

~~~text
available=7
reservedTotal=3
~~~

Each final snapshot may still satisfy `available + reservedTotal = 10`, yet if both requests were accepted, the **total business reservations are 6** while the counter only records 3. A single-document invariant **is not enough to detect a lost request** when an external reservation/order list also exists.

### Expressing the Atomic Transition

~~~javascript
const q = 3;

const result = await inventory.updateOne(
  {
    _id: "SKU-100",
    available: { $gte: q }
  },
  {
    $inc: {
      available: -q,
      reservedTotal: q
    }
  }
);
~~~

After two successful writes, a consistent state:

~~~text
available=4
reservedTotal=6
~~~

When both carry distinct request IDs and two reservation records also need to be stored in another collection, you must protect the consistency of updating the counters **and** recording each reservation; single-document atomicity does not span other documents.

## 24. Proving Atomic Updates Preserve the Invariant

Suppose a valid state:

\[
available+reservedTotal=capacity
\]

For a reservation request `q > 0` and condition:

\[
available\ge q
\]

Atomic update:

\[
\begin{aligned}
available' &= available-q\\
reservedTotal' &= reservedTotal+q
\end{aligned}
\]

Then:

\[
\begin{aligned}
available'+reservedTotal'
&=(available-q)+(reservedTotal+q)\\
&=available+reservedTotal\\
&=capacity
\end{aligned}
\]

And:

\[
available'\ge 0
\]

Thus, if the initial data is valid and **every writer follows the same valid update rule**, every successful reservation preserves the invariant.

### Under Concurrent Writers

The condition `available >= q` is checked **at the moment the atomic update is applied**. If the first request already reduced stock, the second must be evaluated against the remaining state, not a stale application snapshot.

That is why conditional atomic updates are better than **check-then-set** for inventory.

### Assumptions of the Proof That Must Not Be Ignored

- `q` is a positive integer within the storage type's range.
- No arithmetic overflow occurs during addition/subtraction.
- No other write path arbitrarily modifies `available` or `reservedTotal`.
- Each intent is accepted at most once if business rules require it.
- If replicas or read models exist, decision paths use an **appropriate source/consistency level**.

**One correct operation cannot save a system if another writer violates the constraint.**

## 25. Multi-Request Testing: What to Measure Beyond Final State

When testing concurrent updates, record:

1. **Number of requests sent**.
2. **Number of requests accepted by business logic**.
3. **Number of updates that actually matched conditions**.
4. **Number of conflicts/retries/failures**.
5. **Final state**.
6. **Invariant checks after each batch of operations**.

For example, 100 independent requests, each incrementing a counter from 0:

~~~text
Expected:
  sentRequests    = 100
  acceptedEffects = 100
  finalCounter    = 100
~~~

A stress test that only checks "no exceptions were thrown" is insufficient. With lost updates, **writes can throw zero exceptions** while the final number is still wrong.

### Two-Mode Safety Testing

**Intentionally broken test:**

~~~text
Reset counter=0
N workers do read–modify–write with $set
Expected: May observe actual < N
~~~

**Correct test:**

~~~text
Reset counter=0
N workers use atomic $inc
Expected: actual = N if every command succeeds exactly once
~~~

With the barrier script above, two workers suffice to prove the bug; an N-worker test helps observe **conflict frequency and load handling**.

Never run both tests concurrently on the same key without separate resets, as the results would be hard to interpret.

## 26. Deterministic Tests and Stress Tests Serve Different Roles

| Test Type | Goal | Strengths | Limitations |
| --- | --- | --- | --- |
| **Barrier test** | Force a schedule leading to stale reads | Easy to reproduce and explain | Does not represent real production load |
| **Stress test** | Run many parallel requests | Measures conflicts, throughput, tail latency | One clean run does not prove safety |
| **Property-based test** | Generate many operation sequences and check invariants | Explores edge inputs and interleavings | Needs a model and data generator |
| **Fault injection** | Inject timeouts, crashes, restarts, disconnects | Tests retries/unknown outcomes | Needs isolated environment and recovery criteria |
| **History/linearizability analysis** | Validate outcome history against a sequential model | Evaluates concurrency guarantees | Needs accurate history logging, more complex than basic tests |

For this lesson's goals, **barrier tests** directly reveal the cause of lost updates; **stress tests and fault injection** validate the fixed design under realistic conditions.

### Recording a Useful History

~~~text
timestamp | requestId | operation | observedRevision | result | finalRevision
--------- | --------- | --------- | ---------------- | ------ | -------------
...       | R-A       | dec(1)    | 7                | commit | 8
...       | R-B       | dec(1)    | 7                | conflict | 8
...       | R-B       | retry     | 8                | commit | 9
~~~

This is an illustrative log format. In production, avoid logging sensitive data and do not assume log timestamps from different machines establish a strict total order.

## 27. Production Observability: Signs of Lost Updates

Lost updates usually **do not raise errors on their own** when applications overwrite unconditionally. You must monitor at the business layer.

### Signals Worth Watching

- Counter totals grow by less than the number of validly accepted events.
- Total reserved stock does not match the reservation ledger.
- Balance computed from ledger entries differs from the balance field in the document.
- Users report that recently saved content reverted to an older version.
- Write API returns success, yet a subsequent query shows a field missing the change.
- Many writers edit a hot key simultaneously; CAS conflict rate is high.
- A migration or admin job updates documents via `replaceOne` from a stale snapshot.

### Metrics to Record

| Metric | Meaning |
| --- | --- |
| `concurrent_update_conflicts_total` | Number of conflicts detected by CAS/transactions |
| `concurrent_update_retries_total` | Number of retries triggered by conflicts |
| `update_retry_exhausted_total` | Number of requests exceeding retry limits |
| `business_events_accepted_total` | Number of accepted business effects |
| `inventory_reconciliation_mismatches_total` | Discrepancies between counters and reservation/ledger records |
| `update_latency_p95/p99` | Impact of contention and retries |
| `hot_keys_write_rate` | Update frequency on hot keys |

Metric names are suggestions; the system must determine which events **actually committed** for reconciliation, avoiding counting rejected or retried requests.

### Do Not Mask Bugs with Arbitrary Compensating Updates

If you discover a counter is lower than the ledger, you may need a reconciliation process or to rebuild derived data. Never just "add the missing difference" without knowing:

- Which events were recorded multiple times.
- Whether any timed-out requests actually committed.
- Whether the ledger is the authoritative source.
- Whether concurrent modifications are still ongoing.

**Reconciliation must also use transactions/versioning so it does not overwrite new changes while repairing data.**

## 28. Performance of Protection Mechanisms

Different mechanisms carry different costs:

| Mechanism | Benefits | Trade-offs / Limitations |
| --- | --- | --- |
| Server-side `$inc` | Few round trips, avoids stale snapshots | Only works for supported operations; does not prevent duplicates |
| Conditional atomic update | Guards conditions in the same command | Conditions must fit within the atomicity boundary |
| CAS/revision | Detects edits based on stale copies | Requires retries/merges and every writer honoring revision |
| Multi-document transaction | Multiple changes can commit together | Conflicts, metadata, retries, limits, and latency |
| Serialization per key/queue | Reduces contention for an aggregate | Creates hotspots, caps throughput, requires failover handling |
| Suitable conflict-free replicated type | Can merge certain concurrent effects | Does not apply to all invariants; requires understanding semantics |
| Authoritative read model/ledger | Easy to reconcile effects | Adds synchronization cost and event design overhead |

**Do not enable multi-document transactions just to increment a counter** when the DBMS already provides an appropriate atomic increment. Conversely, if an invariant requires updating two documents together, a single-document increment is not enough.

### Hot Keys and Retry Storms

A shared counter for millions of visits can become a contention hotspot. Having CAS read, attempt write, and retry on every request can severely degrade throughput under many concurrent workers.

Directions to consider when business rules permit:

- Atomic increments instead of read–CAS for simple additions.
- Sharded counters with aggregation when instant exact totals are unnecessary.
- Queues/workers serializing updates per aggregate.
- Batching/aggregation for analytics metrics.
- Concurrency limits and backoff.

However, sharded counters are unsuitable if you need a **strict global quota** where each shard can allocate independently: total allocations can exceed the quota without coordination.

## 29. Decision Pattern for Fixing Lost Updates

~~~text
Does the app update based on the current value?
                    │
              ┌─────┴─────┐
              │           │
             Yes          No
              │           │
              ▼           ▼
 Is a suitable server-side   Do we need to detect
 atomic operation available? intentional overwrites?
              │                   │
        ┌─────┴─────┐          ┌───┴────┐
       Yes          No        Yes       No
        │            │          │         │
        ▼            ▼          ▼         ▼
   $inc / atomic   CAS/version  CAS/merge  $set/overwrite
   condition       or txn      per domain  if LWW is valid
        │            │          │         │
        └────────────┴──────────┴─────────┘
                          │
                          ▼
         Do multiple documents share an invariant?
                          │
                 ┌────────┴────────┐
                Yes                No
                 │                  │
                 ▼                  ▼
       Transaction/suitable    Single-record
       coordination protocol   atomicity may suffice
                 │                  │
                 └────────┬─────────┘
                          ▼
            Can retries/timeouts occur?
                          │
                          ▼
             Design idempotency keys
             and handle unknown outcomes
~~~

This diagram is a **thinking guide**, not an automated algorithm. Real implementations must also account for isolation, write concern/durability, replication consistency, and authoritative data sources.

## 30. Common Design Mistakes

| Flawed Thinking or Implementation | Why It Is Dangerous | How to Fix It |
| --- | --- | --- |
| `GET count` then `SET count+1` | Two clients can read the same value | Atomic increment |
| `findOne` then `$set` with computed value | Snapshot may be stale | `$inc` or CAS |
| `replaceOne` with entire stale object | Overwrites fields not meant to change | Patch fields; use revision if needed |
| "Each updateOne is atomic so read–write is safe" | Atomicity covers only one command | Combine condition/operation in DB |
| "Both modifiedCount=0/1 means no error" | Command status doesn't reflect full business effects | Reconcile total events against invariant |
| Retrying CAS with old `nextValue` | Still drops newer effects | Re-read and recompute |
| Revision updated by only one API | Other writers can bypass OCC | Enforce revision contract on all write paths |
| Checking only current value | Vulnerable to ABA | Appropriate version/sequence |
| Incrementing via `$inc` without HTTP retry protection | One intent can apply twice | Idempotency key/transaction |
| Querying eventual GSI to decide "not exists" | Index data can lag | Conditional write at authoritative source |
| Cassandra UPDATE of stale value without LWT | Can overwrite newer values | LWT/CAS for appropriate invariants |
| Redis `MULTI` without checking sufficient stock | Can still go negative | WATCH or conditional Lua script |
| Using LWW for money/inventory totals | Keeps only one state, loses effects | Atomic ledger/transaction |
| Long transaction waiting on external HTTP calls | Contention/timeouts and non-rollbackable side effects | Short DB boundaries, workflow/outbox |
| Measuring request success rate without reconciliation | Lost updates can stay silent | Reconciliation and invariant metrics |
| Testing concurrency with sleep and running once | Easily misses buggy schedules | Barriers/histories and stress tests |
| Unbounded auto-retry | Retry storms and unbounded latency | Bounded retries, backoff, explicit failures |
| Coupling multiple fields in an invariant but patching one | Can produce invalid state | Atomic multi-field update/transaction |

## 31. Practice Exercises

### Exercise 1 — Reading a Concurrent Schedule

Given:

~~~text
count = 100
A reads 100
B reads 100
A writes 101
B writes 101
~~~

Identify expected vs. actual and explain which update was lost under the semantics of two independent increments.

**Hint:** expected=102, actual=101; both computed the same result from a stale snapshot.

### Exercise 2 — Distinguishing `$set` and `$inc`

In MongoDB, explain the difference between:

~~~javascript
{ $set: { viewCount: oldViewCount + 1 } }
~~~

and:

~~~javascript
{ $inc: { viewCount: 1 } }
~~~

when two requests run concurrently.

**Hint:** the first sends a client-computed constant; the second asks the server to increment the current value.

### Exercise 3 — Replacing the Whole Document

Two users edit a profile with `name`, `city`, and `revision`. A edits name and B edits city from the same revision. Describe how `replaceOne` loses changes and propose two fixes.

**Hint:** patch individual fields or use optimistic concurrency with revision; merge on conflict if needed.

### Exercise 4 — Building Your Own Barrier Test

Write a test with two workers:

1. Reset `value=10`.
2. Each worker reads `value`.
3. Wait until both workers finish reading.
4. Each worker writes `value-1` using `$set`.
5. Compare the result against 8.

Then change the code to `$inc` and compare again.

**Hint:** do not use a fixed sleep interval instead of a barrier.

### Exercise 5 — CAS with Revision

Initially `value=10, revision=3`. A and B both read this copy. A updates to `9, revision=4` requiring revision=3. B uses revision=3.

1. Can B write?
2. What must B do to complete its own decrement?
3. What is the final state once both valid decrements complete?

**Hint:** B hits a conflict, re-reads, and computes `8, revision=5`.

### Exercise 6 — ABA

A client reads `state=OPEN`, then other writers transition `OPEN→CLOSED→OPEN`. Why does CAS checking only `state=OPEN` fail to detect the change history? How does revision solve this?

**Hint:** the value returns to the old value, while revision increments on every transition.

### Exercise 7 — Lost Update or Duplicate Effect?

Classify:

1. Two requests with different IDs both read 10 and both write 9.
2. One request with the same ID is sent twice and executes `$inc:-1` each time.
3. Two transactions modify two different doctor records, leaving nobody on call.

**Hint:** lost update, duplicate effect, write skew, respectively.

### Exercise 8 — Conditional Stock Reservation

Inventory has 5 items. A wants 4, B wants 3.

- Why does checking stock in the application and then calling `$set` risk reporting success to both?
- Write the proper MongoDB filter and update for a single-document conditional decrement.
- What outcomes are possible when the two requests contend?

**Hint:** in a correct design, both cannot be accepted; which succeeds first is non-deterministic.

### Exercise 9 — Java and JavaScript

Rewrite a Java method that reads `likes`, computes `likes+1`, and calls `updateOne($set)` into a single command using `Updates.inc`. Do the same with the Node.js MongoDB driver.

**Hint:** keep the `_id` filter stable and push the increment to the DBMS.

### Exercise 10 — Redis

Why are two separate `GET` and `SET` commands unsafe for a multi-writer counter even though Redis executes each command atomically? Propose the right command or mechanism when:

- Only incrementing a counter.
- Deducting stock only if sufficient.

**Hint:** `INCR` for incrementing; a conditional script or `WATCH`/`MULTI` for conditional deduction.

### Exercise 11 — DynamoDB and Cassandra

A NoSQL application has `available` and `revision`. Briefly explain:

- What does DynamoDB's `ConditionExpression` help with?
- What does Cassandra's `UPDATE ... IF revision = ?` help with?
- Why is querying an eventually consistent secondary index unsuitable for proving a source value "does not exist yet"?

**Hint:** place conditions on the authoritative write operation rather than separating checks in the client.

### Exercise 12 — Retries and Idempotency

A client deducts stock once; the DB commits, but the response is lost. How does retrying with the same request ID differ from retrying with a new ID? Why is atomic decrement still not enough?

**Hint:** you need request state/a unique key alongside the business effect.

### Exercise 13 — Reconciliation

A system receives 1,000 view-count increment events; the consumer logged accepting all 1,000 unique events, yet the counter only increased by 973. State:

1. Why might you suspect lost updates?
2. What other causes must be ruled out?
3. How do you measure and redesign to prevent the bug?

**Hint:** rule out duplicate events, rejected events, pending jobs, wrong keys, stale caches; use atomic updates and logging/idempotency as required.

### Exercise 14 — Choosing a Strategy

Pick an appropriate approach and explain:

1. Two users editing the same long document.
2. Many users clicking like simultaneously.
3. Deducting balance without allowing negative values.
4. One operation must deduct inventory and create a reservation in two documents.
5. A dashboard that tolerates view counts lagging by a few minutes.

**Hint:** conflict/merge or collaborative editing, atomic increment, conditional decrement, appropriate transaction/read-model, eventual aggregate depending on domain.

## 32. Specification Template for a Concurrent Update Operation

Before implementation, a team can document a "concurrency contract":

~~~yaml
operation: ReserveProduct
entity: "Inventory aggregate for one SKU"
businessIntent: "Reserve q units exactly once per requestId"
inputs:
  - requestId
  - tenantId
  - sku
  - quantity
validations:
  - "quantity is a positive supported integer"
  - "authorized tenant and sku"
invariants:
  - "available >= 0"
  - "reservedTotal >= 0"
  - "available + reservedTotal = capacity"
conflictRisk:
  - "Two writers reading the same old available"
  - "Duplicate request after timeout"
  - "Admin or batch writer bypassing revision"
writeDesign:
  singleDocument:
    - "Atomic condition available >= quantity"
    - "Atomic inc available=-q, reservedTotal=+q"
  reservationRecord:
    - "Unique requestId"
    - "Same transaction or approved coordination protocol"
readConsistency:
  decisionSource: "Authoritative inventory state"
  secondaryReadModels: "Not used as sole strong-condition check"
retryPolicy:
  conflicts: "Read fresh state and recalculate, bounded backoff"
  unknownOutcome: "Resolve using the same requestId"
  idempotency: "Return committed result for same ID and payload"
observability:
  - "CAS conflicts"
  - "Successful reservations"
  - "Retries and exhausted retries"
  - "Inventory/reservation reconciliation"
verification:
  - "Deterministic barrier test"
  - "Concurrent insufficient-stock scenario"
  - "Duplicate request after simulated lost response"
  - "Mixed writer and admin job"
  - "Crash/failover at the commit boundary"
~~~

This is a **design documentation template**, not a runnable configuration for MongoDB, Redis, DynamoDB, or Cassandra. Each system must map these conditions/transactions to its actual APIs and guarantees.

## 33. Key Takeaways

A **lost update** occurs when multiple writers read stale state, compute new values independently, and overwrite without detecting changes between the read and the write. It arises most easily with **unconditional read–modify–write**, though it can also occur when replacing an entire document from a stale form or resolving conflicts with domain-inappropriate last-write-wins.

Key principles:

1. **An atomic write command does not make the entire read–compute–write sequence atomic.** If the client computes a constant from a stale snapshot and calls `$set`, the write can succeed while losing another writer's effect.
2. **Use server-side atomic operations** for simple increment/decrement updates, such as MongoDB `$inc` or Redis `INCR/DECR`.
3. **Put business conditions inside the write command** when preventing negative balances or stock. Reading first and checking with an `if` in client code is insufficient under concurrency.
4. **CAS/revision turns silent overwrites into handleable conflicts.** After a conflict, re-read, re-check, and recompute—never resend the old computed value.
5. **Field-level patching limits accidental overwrites**, but does not replace versioning when fields depend on each other or multiple users edit the same field.
6. **Choose transactions based on invariant boundaries.** Single-document atomic updates can suffice for one counter; multi-document invariants or write skew require isolation analysis and proper protocols.
7. **Idempotency is distinct from lost updates.** Atomic increments preserve multiple independent increments, yet a retried request can still increment twice without a request ID and deduplication mechanism.
8. **Reproduce with barrier schedules**, then measure stress, conflicts, retries, tail latency, and reconcile final state against accepted effects.

**Practical rule:** express the true **update intent**—"add one unit", "deduct if sufficient", "write only if revision is unchanged"—directly where atomicity can be guaranteed. Never turn that intent into **"overwrite with a number I just computed from stale data"** when the system has concurrent writers.
