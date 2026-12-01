# Designing a Minimal Example to Prove an Invariant Holds

In NoSQL design, choosing a data model is not only about making queries fast. We must also ensure that **after every permitted operation, data never enters a state forbidden by the business**. Conditions that must always hold true are called **invariants**.

For example: a store has only 5 units in stock, while two customers simultaneously request to hold 4 and 3 units. If both requests are accepted, the system has allocated 7 units from a warehouse holding only 5. The bug does not necessarily show up as a negative inventory number: if both requests read the same value and overwrite each other, the stored count in the DBMS can still look valid yet **fail to reflect all accepted allocations**.

This lesson builds **a minimal example sufficient to reason that a specific invariant holds**. We pick the problem of allocating item quantities from a warehouse for a SKU, store the protected state **in a single MongoDB document**, and mutate it only via **one conditional, atomic operation**. Then we analyze concurrent access, write a small test, and state precisely what has—and has not—been proven.

The key is not memorizing MongoDB. The method applies more broadly:

1. State the **invariant** as a testable condition.
2. Identify the **data group** that must change together.
3. Define **valid initial state** and **valid state transitions**.
4. Choose the DBMS **atomicity boundary** covering that data group.
5. Reason that every transition **preserves the invariant**, even under contention.
6. Use tests and observation as supporting evidence, without mistaking a single test run for a proof of all scenarios.

## 1. What Is an Invariant?

A **data invariant** is a predicate that must hold across all states the system commits to treating as valid. For example:

| Context | Illustrative invariant |
| --- | --- |
| Warehouse | Never allocate more than available supply |
| Reservation system | Total allocated seats never exceed capacity |
| Digital wallet | Available balance is non-negative unless overdraft is permitted |
| Club membership | One person cannot hold two active memberships of the same type in the same scope |
| Order status ordering | A cancelled order never transitions directly to shipped if forbidden by workflow |
| Shopping cart | Quantity of each line item must be a positive integer per business rules |
| Reporting | Grouped item counts must match the source dataset at the same reconciliation cutoff |

These examples have different **guarantee scopes**. One invariant may involve a single document; another requires multiple documents, partitions, or even services. Controlling them depends on the data model and the DBMS's transaction guarantees.

### How Do Invariants Differ from Input Validation?

Input validation answers: **is this request valid?** An invariant answers: **does the data state remain valid after requests execute?**

For a stock-hold request:

- Checking `quantity > 0` and integer type is **input validation**.
- Ensuring `available >= 0` after every allocation is a **state invariant**.
- Ensuring `available + reservedTotal = capacity` is a **quantity-conservation invariant** in the minimal model.

Good validation is still insufficient if two valid requests **concurrently** mutate the same state without atomic coordination.

### Invariants Differ from Request Outcome Rules

A request to hold 4 units can be valid yet **rejected** when the warehouse has only 3 left. That is not a data bug: the system rejects the request to protect the invariant. When building APIs, distinguish:

- **Invalid request:** `quantity = -3`, missing SKU, wrong data type.
- **Valid request failing current precondition:** only 2 units remain, customer asks for 4.
- **Accepted and committed request:** operation decrements available stock and records allocated quantity.
- **Indeterminate outcome from the client's viewpoint:** timeout or disconnect; the DBMS may have committed while the client never received the response.

The last category is crucial: **the invariant can still hold in the DBMS even when the client does not know whether its operation succeeded or failed**. However, retrying the request introduces a separate invariant around duplicate handling.

## 2. Choosing a Provable Minimal Problem

We pick one warehouse and one SKU, excluding returns, hold cancellations, restocks, or inventory adjustments from the initial example.

**Business requirement:**

> Warehouse `WH-1` currently holds exactly 5 units of product `SKU-100`. A request may ask to allocate `q` units, where `q` is a positive integer. The request is accepted only if remaining quantity suffices. Arbitrary distinct requests may arrive concurrently. The system must never allocate more than 5 units.

We store three values:

- `capacity`: initial total units, constant in this example.
- `available`: unallocated units.
- `reservedTotal`: total units successfully allocated.

Initial state:

~~~json
{
  "_id": "WH-1:SKU-100",
  "warehouseId": "WH-1",
  "sku": "SKU-100",
  "capacity": 5,
  "available": 5,
  "reservedTotal": 0
}
~~~

**Invariants to preserve** across all committed states:

\[
\begin{aligned}
I_1 &: \quad available \ge 0 \\
I_2 &: \quad reservedTotal \ge 0 \\
I_3 &: \quad available + reservedTotal = capacity
\end{aligned}
\]

Since `capacity = 5` and both `available` and `reservedTotal` are non-negative, it follows that `reservedTotal <= 5`. That directly expresses “never allocate more than 5 units” as a condition verifiable on the data.

### Why Store Both `available` and `reservedTotal`?

If we stored only `available`, we could still prevent it from going negative via conditional updates. Yet storing `reservedTotal` alongside it inside **the same atomic update unit** lets us verify a stronger invariant: remaining plus allocated units must equal `capacity`.

This model is intentionally minimal:

- It does not track **which order owns each allocation**.
- It does not support **hold expiration** or **returns**.
- It has no payments.
- It has no inter-warehouse transfers.
- It does not log per-request history.

Those features matter in production systems, yet adding all of them at once obscures the core lesson of **proving an invariant is preserved by an atomicity boundary**.

## 3. Identifying the Data Group That Must Stay Consistent

With `capacity`, `available`, and `reservedTotal`, the condition `available + reservedTotal = capacity` ties multiple fields together simultaneously. If an operation decrements `available` without incrementing `reservedTotal`, the intermediate state breaks `I_3`.

Suppose updates used two independent commands:

~~~text
Command A: available = available - 3
Command B: reservedTotal = reservedTotal + 3
~~~

If A succeeds and B fails, we can end up with:

~~~text
capacity      = 5
available     = 2
reservedTotal = 0

available + reservedTotal = 2 != 5
~~~

Thus, in this example, the two co-changing fields must live **within one atomic update boundary**.

We choose a single document:

~~~text
inventory:

_id = "WH-1:SKU-100"
  ├── capacity = 5
  ├── available = 5
  └── reservedTotal = 0

One allocation:
  check available >= q
            │
            ▼
  decrement available and increment reservedTotal
            │
            ▼
  commit as a single document update
~~~

In MongoDB, **a write operation on a single document is atomic at the scope of that document**. Therefore, we can update both fields together with one `updateOne` command. That is why the document serves as the **consistency boundary** in this example.

**Putting fields in “the same document” is not universally right.** If documents grow too large, if multiple objects must mutate together, or if single-key throughput is too high, other tradeoffs must be evaluated. For three small counters on one SKU in one warehouse, this boundary is ideal for illustration.

## 4. Permitted State Transitions

An allocation request for `q` is accepted when:

\[
q \in \mathbb{Z}, \qquad q > 0, \qquad available \ge q
\]

When accepted, state transitions to:

\[
\begin{aligned}
available' &= available - q \\
reservedTotal' &= reservedTotal + q \\
capacity' &= capacity
\end{aligned}
\]

If `available < q`, the operation **leaves state unchanged**.

Examples:

| Prior state | Request | Outcome | Next state |
| --- | --- | --- | --- |
| `(available=5, reserved=0)` | Reserve 2 | Succeeded | `(3,2)` |
| `(available=3, reserved=2)` | Reserve 3 | Succeeded | `(0,5)` |
| `(available=0, reserved=5)` | Reserve 1 | Rejected | `(0,5)` |
| `(available=3, reserved=2)` | Reserve 4 | Rejected | `(3,2)` |

In every successful state, `available + reservedTotal` stays 5; `available < 0` never appears.

### The “Every Write Must Pass Through This Gate” Rule

The proof holds only if **every operation permitted to mutate those three fields** preserves the condition.

For example, if an admin script can run:

~~~javascript
db.inventory.updateOne(
  { _id: "WH-1:SKU-100" },
  { $set: { available: -100 } }
);
~~~

that command breaks `I_1` unless blocked by validation, access control, or write policies. You cannot claim “data is always valid” just because checkout uses the right query while admin scripts or migrations can write arbitrarily.

**Proof scope** must include every allowed write path in the system or explicitly state which paths sit outside the example.

## 5. Wrong Approach: Read First, Then Decide and Write

A common implementation:

~~~javascript
// WRONG example when multiple clients write concurrently.
const current = await inventory.findOne({
  _id: "WH-1:SKU-100"
});

if (current.available >= quantity) {
  await inventory.updateOne(
    { _id: "WH-1:SKU-100" },
    {
      $set: {
        available: current.available - quantity,
        reservedTotal: current.reservedTotal + quantity
      }
    }
  );

  return true;
}

return false;
~~~

Each read and write may be valid on its own, yet **the condition check and write are not one atomic decision**. Two clients can read the same stale state.

### Execution Schedule Causing a Lost Update

Initial stock: `available=5`, `reservedTotal=0`.

| Time | Client A wants 4 | Client B wants 3 | Stored document |
| --- | --- | --- | --- |
| T0 | — | — | `available=5, reservedTotal=0` |
| T1 | Reads `available=5` | — | Unchanged |
| T2 | — | Reads `available=5` | Unchanged |
| T3 | Condition `5>=4` true | — | Unchanged |
| T4 | — | Condition `5>=3` true | Unchanged |
| T5 | Writes `(1,4)` and returns success | — | `(1,4)` |
| T6 | — | Writes `(2,3)` and returns success | `(2,3)` |

In the end the document still satisfies `available + reservedTotal = 5`, yet **both clients were told “succeeded”** for a combined 7 units. Stored state reflects only one allocation while the business accepted more than initial supply.

This demonstrates:

1. Do not verify invariants only on **final state** when the system also returns **commitments to clients**.
2. To prove no overselling, tie every **acceptance decision** to a **committed state transition**.
3. Pulling `available` into the application to check and overwrite creates a **check-then-act race**.

Another buggy variant uses `$inc: {available: -q}` **without the `available >= q` filter**. That prevents lost updates because increment/decrement is atomic, yet drives `available` negative when demand exceeds stock. Preserving the invariant requires **both the predicate and the atomic update**.

## 6. Right Approach: Condition and Mutation in One Command

In MongoDB, the allocation operation can be:

~~~javascript
const result = await inventory.updateOne(
  {
    _id: "WH-1:SKU-100",
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      reservedTotal: quantity
    }
  }
);

const accepted = result.matchedCount === 1;
~~~

Explanation:

- The `_id` filter targets **the exact document** for the SKU and warehouse.
- The `available: {$gte: quantity}` predicate matches only when enough units remain.
- Both increments/decrements in `$inc` execute as **a single document update**.
- `matchedCount = 1` indicates one matching document was selected and updated. With positive `quantity` and valid fields, the update adjusts counts; if unmatched, no allocation occurs.
- Never use `upsert: true`: if the document does not exist, the operation must reject rather than creating a broken document missing invariant fields.

**Validate inputs before the command**:

~~~javascript
function requirePositiveQuantity(quantity) {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("quantity must be a positive safe integer");
  }
}
~~~

If `quantity = -3` were allowed, `available >= -3` would match and `$inc` would **increase `available` and decrease `reservedTotal`**, breaking the model. If decimals or strings slipped in unchecked, predicates and arithmetic would lose integer-unit semantics.

In real systems, also align numeric types, max caps, overflow handling, whether stock can ever go negative by policy, and caller authorization.

### Example When Two Clients Compete

Initially `available=5`. A requests 4 and B requests 3; two outcomes are possible:

~~~text
Case where A is processed first:

A: condition 5 >= 4 is true
   updates to (available=1, reservedTotal=4)

B: condition 1 >= 3 is false
   no update

Outcome: A succeeds, B is rejected
~~~

Or B is processed first:

~~~text
B: condition 5 >= 3 is true
   updates to (available=2, reservedTotal=3)

A: condition 2 >= 4 is false
   no update

Outcome: B succeeds, A is rejected
~~~

We **do not need to predict which request wins**. What must be guaranteed is that both requests cannot succeed together when their sum exceeds capacity. The condition is evaluated as part of the atomic write on the same document—never using a previously read `available=5` snapshot in the client.

## 7. Proving the Invariant by Induction Over Updates

Tests can catch bugs, yet to explain **why the invariant holds**, we must show that:

- The initial state satisfies the invariant.
- Every permitted transition starting from a valid state leads to a valid state.

This is a simple inductive argument.

### Base Case: Initial State

With:

~~~text
capacity      = 5
available     = 5
reservedTotal = 0
~~~

We have:

\[
5\ge 0,\quad 0\ge 0,\quad 5+0=5
\]

Thus `I_1`, `I_2`, and `I_3` all hold.

### Inductive Step: One Subsequent Request

Assume before processing a request, the state satisfies:

\[
available\ge0,\quad reservedTotal\ge0,\quad
available+reservedTotal=capacity
\]

Consider a positive integer request `q`.

**Case 1 — condition fails:** `available < q`. The DBMS leaves the document untouched, so all invariants remain true.

**Case 2 — condition matches:** `available >= q`. After the update:

\[
available'=available-q\ge0
\]

\[
reservedTotal'=reservedTotal+q\ge0
\]

And:

\[
\begin{aligned}
available'+reservedTotal'
&=(available-q)+(reservedTotal+q)\\
&=available+reservedTotal\\
&=capacity
\end{aligned}
\]

Therefore, the invariants still hold after the update.

**Conclusion:** given a valid initial state and **only the described transitions**, after any number of accepted or rejected updates, the invariants continue to hold.

### What Role Does Atomicity Play?

This argument assumes each state transition is **one atomic logical step**: checking `available >= q` and updating both counters form **a single decision with no other write interleaved in between** on that document.

With multiple clients, MongoDB serializes updates on the same document so the update predicate evaluates against current state at write time rather than trusting a stale client pre-check. Conceptually, successful updates form a logical sequence, and the inductive step applies to each update in that sequence.

The whole system does not need to process requests on a single thread. What is required is that **the operation's atomicity boundary covers all fields forming the invariant**.

### What Invariant Has Been Proven?

Within the scope of this example:

\[
0\le reservedTotal\le capacity,\qquad
available=capacity-reservedTotal
\]

Thus **the total units recorded as allocated by committed updates** never exceed initial capacity.

To tie that claim to business outcomes, the application must **report “allocated” only after the corresponding write commits** and handle errors/timeouts properly. You cannot let two clients report success from stale reads and point to final DB state to claim zero overselling.

## 8. Minimal Hands-On Practice with MongoDB

We can use a test MongoDB instance and the MongoDB Node.js Driver to observe two competing calls.

**Prerequisites:**

- MongoDB running at an address you are authorized to use for testing.
- Node.js and a compatible `mongodb` package installed.
- Operate only on a test database, never production orders or inventory.

In a Node.js project, install the driver:

~~~bash
npm install mongodb
~~~

Save the following code into an example file `inventory-invariant-demo.mjs`. This is illustrative lesson content; STEP 4 only authors Markdown, **without running tests or creating code files outside Markdown**.

~~~javascript
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { MongoClient } from "mongodb";

const client = new MongoClient(
  process.env.MONGODB_URI ?? "mongodb://127.0.0.1:27017"
);

const collection = client
  .db("nosql_invariant_training")
  .collection("inventory_example");

// Unique ID so runs do not collide with prior records.
const inventoryId = "proof-" + randomUUID();
let inserted = false;

function assertQuantity(q) {
  if (!Number.isSafeInteger(q) || q <= 0) {
    throw new Error("quantity must be a positive safe integer");
  }
}

async function reserve(q) {
  assertQuantity(q);

  const result = await collection.updateOne(
    {
      _id: inventoryId,
      available: { $gte: q }
    },
    {
      $inc: {
        available: -q,
        reservedTotal: q
      }
    }
  );

  return result.matchedCount === 1;
}

async function readState() {
  return collection.findOne({ _id: inventoryId });
}

function assertInvariant(state) {
  assert.equal(state.capacity, 5);
  assert.ok(state.available >= 0);
  assert.ok(state.reservedTotal >= 0);
  assert.equal(
    state.available + state.reservedTotal,
    state.capacity
  );
}

try {
  await client.connect();

  await collection.insertOne({
    _id: inventoryId,
    warehouseId: "WH-1",
    sku: "SKU-100",
    capacity: 5,
    available: 5,
    reservedTotal: 0
  });
  inserted = true;

  const initial = await readState();
  assertInvariant(initial);

  // Two requests sent without waiting for each other to finish.
  const [accepted4, accepted3] = await Promise.all([
    reserve(4),
    reserve(3)
  ]);

  const after = await readState();
  assertInvariant(after);

  // Combined demand 4 + 3 > 5: only one request may succeed.
  assert.equal(Number(accepted4) + Number(accepted3), 1);

  const expectedReserved = accepted4 ? 4 : 3;
  assert.equal(after.reservedTotal, expectedReserved);
  assert.equal(after.available, 5 - expectedReserved);

  // Excessive request must be rejected without mutating state.
  assert.equal(await reserve(6), false);
  const afterRejected = await readState();
  assertInvariant(afterRejected);
  assert.equal(afterRejected.available, after.available);
  assert.equal(afterRejected.reservedTotal, after.reservedTotal);

  // Invalid inputs must be blocked before calling the DBMS.
  await assert.rejects(reserve(0));
  await assert.rejects(reserve(-1));
  await assert.rejects(reserve(1.5));

  console.log({
    accepted4,
    accepted3,
    available: after.available,
    reservedTotal: after.reservedTotal,
    invariantHeld: true
  });
} finally {
  try {
    if (inserted) {
      await collection.deleteOne({ _id: inventoryId });
    }
  } finally {
    await client.close();
  }
}
~~~

### Valid Possible Outputs

Depending on which request executes first, either result can appear:

~~~json
{
  "accepted4": true,
  "accepted3": false,
  "available": 1,
  "reservedTotal": 4,
  "invariantHeld": true
}
~~~

Or:

~~~json
{
  "accepted4": false,
  "accepted3": true,
  "available": 2,
  "reservedTotal": 3,
  "invariantHeld": true
}
~~~

**Never assert that A must always beat B.** Execution order may vary. What is verified is that **both cannot succeed** when their combined demand exceeds capacity.

### Why Are Tests Useful Yet Not a Formal Proof?

`Promise.all` fires two operations without awaiting each sequentially, which is a useful concurrency test. However:

- Not every run produces the same server-side interleaving.
- A single run cannot cover millions of possible execution schedules.
- Passing tests do not prove other scripts in the system cannot write invalid data.
- Tests do not fully simulate network partitions, failovers, driver retries, historical imports, or admin edits.

The real guarantee comes from **transition specification + update predicates + single-document atomicity**. Tests help catch implementation bugs, wrong types, misspelled fields, or misread command results.

## 9. Building a Case Matrix Instead of Testing Only the “Happy Path”

A solid minimal example should cover **success, failure, boundary, and contention cases**.

| Case | Initial state | Request | Expected |
| --- | --- | --- | --- |
| Normal allocation | `available=5` | `q=2` | Accepted; `available=3`, `reservedTotal=2` |
| Exact remaining allocation | `available=5` | `q=5` | Accepted; `available=0` |
| Exceeds remaining | `available=2` | `q=3` | Rejected; unchanged |
| Empty stock | `available=0` | `q=1` | Rejected; non-negative |
| Zero quantity | Any valid | `q=0` | Validation error, no DBMS call |
| Negative quantity | Any valid | `q=-1` | Validation error |
| Fractional quantity | Any valid | `q=1.5` | Validation error |
| Two requests exceed sum | `available=5` | `q=4` and `q=3` concurrently | Exactly one succeeds |
| Two requests fit sum | `available=5` | `q=2` and `q=3` concurrently | Both can succeed, leaving 0 |
| Missing document | No record | `q=1` | No upsert; reject or report missing |
| Mistyped document | `available="5"` | `q=2` | Detect bad data; never treat as valid stock |

The `$gte` filter is part of the solution, **not a replacement for initial data validation**. If an import script leaves `reservedTotal` negative or omits `capacity`, the inductive base case no longer holds.

### Testing with Many Concurrent Requests

An additional stress test can:

1. Create a document with `capacity=1000`, `available=1000`, `reservedTotal=0`.
2. Send 2,000 requests, each asking for 1 unit.
3. Wait for all operations to finish or record indeterminate ones.
4. Verify the final invariant and the number of updates committed by the DBMS.
5. Repeat with varying quantities, retries, and high load.

If all commands finish normally, accepted requests must equal 1,000; however, under unknown-commit timeouts, **you cannot count successful HTTP responses to determine exact DBMS writes**. That leads directly to idempotency and per-request state tracking.

## 10. Atomicity Scope: When Should Data Be Grouped in One Document?

Design principle:

> When multiple attributes must change together to preserve an invariant, consider placing them **inside the same atomic update unit**, provided that layout still satisfies size, speed, and real access patterns.

Examples:

| Invariant | Data group to evaluate | Candidate boundary |
| --- | --- | --- |
| One SKU never allocates past warehouse stock | `available`, `reservedTotal`, `capacity` of SKU–warehouse | One document |
| A cart has no negative line quantities | Line items, cart update rules | One document or atomic-update structure |
| An account never has negative balance | Balance and conditional debit | One account record if rule depends only on that account |
| A registration has valid state transitions | Status and revision of the registration | One record/document with compare-and-set |
| Transfer between two accounts preserves sum | At least two accounts and related transfer record | Multi-record transaction or suitable business protocol |
| Finalized order has exact matching line items | Order, lines, and price snapshots | Embed together or use transaction as needed |

### Group by Invariant, Never Unboundedly

Suppose a warehouse document embeds **every product in the warehouse** so all quantity changes are atomic in one document:

~~~text
warehouse:WH-1
  products:
    SKU-1: ...
    SKU-2: ...
    SKU-3: ...
    ...
    SKU-1.000.000: ...
~~~

This is a poor model just to put “everything in one document.” The document can exceed DBMS size limits, create a hot document, suffer write contention, and make single-SKU queries costly.

Pick **the smallest boundary sufficient to protect the invariant**. If the invariant governs stock of **one SKU at one warehouse**, one document keyed by `(warehouseId, sku)` suffices. Not every SKU in a warehouse needs to update atomically together.

### Find the Real Invariants Before Choosing Aggregates

Ask:

- When updating this data, which values **must change together** to avoid forbidden states?
- Which objects can mutate independently?
- Must any operation observe intermediate states?
- Is one document modified heavily by many clients?
- Are there cross-document constraints such as payments, combined balances, per-order holds, or global caps?

A data group may be called an **aggregate** in domain design; still, business aggregate boundaries and **actual DBMS atomicity boundaries** must be compared explicitly rather than assumed identical.

## 11. When an Invariant Spans Multiple Documents

Real-world systems usually have at least:

~~~text
inventory:
  WH-1:SKU-100 → available=2, reservedTotal=3

orders:
  O-1001 → status=PENDING, items=[SKU-100 × 3]
~~~

Suppose the requirement is:

> “If an order is recorded as `RESERVED`, the corresponding stock must be held, and no stock may remain held without a valid requesting order.”

This invariant spans **two documents**: inventory and order. An `updateOne` on inventory keeps stock non-negative, yet **does not guarantee** creating or updating the order succeeds.

### Failure When Updating Two Documents Sequentially

~~~text
1. Decrement available, increment reservedTotal in inventory → succeeded.
2. Create order or update order status → network/DB error.

Result:
  Inventory holds stock.
  Order does not reflect the hold.
~~~

Reversing the order does not fix it either:

~~~text
1. Write order RESERVED → succeeded.
2. Update inventory → insufficient stock or error.

Result:
  Order claims stock is held.
  Inventory has not reserved it.
~~~

That is why you must state **which invariant is being proven**. Our opening minimal example proved quantity **never exceeds capacity inside the inventory document**; it **did not prove** immediate consistency between `inventory` and `orders`.

### Design Directions When Invariants Cross Document Boundaries

**Direction 1 — Group data together when small and co-lifecycled.** If fields are always read/written together within size bounds, embedding in one document works. Yet if one SKU has millions of orders, storing all reservations in one document is unworkable.

**Direction 2 — Multi-document transactions.** Some DBMSs like MongoDB support multi-document transactions with specific prerequisites and tradeoffs. You can update inventory and write the order in one transaction, while managing transaction lifetimes, conflict retries, write concerns, and infra capability. Never assume every NoSQL DBMS offers this or at the same cost.

**Direction 3 — Stateful workflows and compensation (*saga/compensation*).** When steps span multiple services, set `PENDING` first and confirm `RESERVED` once inventory accepts, compensating if later steps fail. This introduces **intermediate states**; do not claim strong instantaneous cross-service invariants unless the protocol genuinely guarantees them.

**Direction 4 — Split invariants into local guarantees and convergent conditions.** For instance, non-negative stock is enforced immediately at the source; order alignment can converge eventually with retries, reconciliation, and clear display states. This is an explicit business choice, not “ignoring” safety.

### An Example Invariant Hierarchy

| Statement | Scope | Proven by opening example? |
| --- | --- | --- |
| `available >= 0` | Single inventory document | **Yes**, under stated assumptions |
| `available + reservedTotal = capacity` | Single inventory document | **Yes**, under stated assumptions |
| Each `requestId` allocates at most once | Inventory **and request identity** | **Not yet** |
| Every `RESERVED` order has a matching reservation | Inventory and order | **Not yet** |
| Payment and stock hold always complete together | Multiple services/sources | **Not yet** |
| Sum of stock across warehouses equals a global total | Multiple documents/warehouses | **Not yet** |

Knowing **what you have not proven** is a mandatory part of sound engineering.

## 12. Retries and Idempotency: State Invariants Alone Do Not Stop Duplicate Allocations

A common scenario:

~~~text
Client sends: reserve 2 units, requestId = R-101
         │
         ▼
MongoDB commits: available 5 → 3
         │
         X  Response lost due to network fault
         │
         ▼
Client unsure whether it succeeded
         │
         ▼
Client retries with same requestId = R-101
~~~

If the client calls the original `reserve(2)` again, the DBMS can **allocate 2 more units** if stock remains. Final state still satisfies `available >= 0` and `available + reservedTotal = capacity`, yet one business action consumed 4 units instead of 2.

That is a **different invariant**:

> For each valid `requestId`, at most one allocation may be recorded.

To protect this rule, track `requestId` alongside the allocation decision **within one consistency boundary** or through an appropriate transaction/idempotency protocol.

### An Extended Single-Document Illustration

For a small, bounded set of allocations, processed IDs could live inside the same document:

~~~json
{
  "_id": "WH-1:SKU-100",
  "capacity": 5,
  "available": 5,
  "reservedTotal": 0,
  "acceptedRequestIds": []
}
~~~

And use a conditional update:

~~~javascript
const result = await inventory.updateOne(
  {
    _id: "WH-1:SKU-100",
    available: { $gte: quantity },
    acceptedRequestIds: { $ne: requestId }
  },
  {
    $inc: {
      available: -quantity,
      reservedTotal: quantity
    },
    $addToSet: {
      acceptedRequestIds: requestId
    }
  }
);
~~~

In one atomic operation, the filter checks both **quantity** and **unseen ID**, recording the ID alongside the stock deduction. Across retries with the same ID, at most one update can match under the modeled operations.

**Limits of this illustration:**

- If `matchedCount = 0`, the cause could be **insufficient stock**, **already-processed ID**, or **missing document**. To return an accurate idempotent response, look up request state and verify request parameters (e.g., quantity) match the original call.
- The `acceptedRequestIds` array grows over time, inflating document size and hotspot contention. It is **unsuitable** when a SKU receives unbounded requests.
- Each ID must be stable, unique across distinct business actions, and governed by a retention policy.
- If a client reuses the same ID with a different requested quantity, return a conflict error rather than treating it as the same request.
- If the system must cancel/release reservations, track held quantities **per reservation**, not just an ID array.

In large production systems, use a separate `reservations` collection with a unique constraint on request ID and a suitable transaction, or a stateful allocation protocol. The array example simply shows how **an additional invariant requires additional state and predicates**.

## 13. When the System Allows Returns, Cancellations, or Restocks

The minimal example assumed constant `capacity` and allocation-only writes. When expanding business capabilities, **redefine the operation set and prove every transition**.

### Releasing Held Stock

For returning `q` previously held units:

\[
\begin{aligned}
available' &= available+q\\
reservedTotal' &= reservedTotal-q
\end{aligned}
\]

Keeping `reservedTotal' >= 0` requires `reservedTotal >= q`. Yet this aggregate check alone **does not prove a specific reservation is released only once**. Two cancellations for the same 2-unit reservation could both succeed if total `reservedTotal` exceeds 4 from other active holds.

Therefore, when adding cancellation, track **individual reservation IDs**, per-reservation quantities, `ACTIVE`/`RELEASED` statuses, and single-transition predicates.

### Restocking

When adding `q` valid units:

\[
\begin{aligned}
capacity' &= capacity+q\\
available' &= available+q\\
reservedTotal' &= reservedTotal
\end{aligned}
\]

This preserves `available + reservedTotal = capacity` as long as `q > 0` and additions stay within numeric bounds.

### Cycle-Count Stock Adjustments

A physical audit may find fewer real items than recorded. You cannot simply lower `capacity` below `reservedTotal` and still claim every reservation can be fulfilled. You need **business rules for shortages**: adjust unallocated stock, flag deficits, reallocate, or raise operational alerts.

Takeaway: never add a “special” write command and assume initial invariants still hold without proving the new case.

## 14. State Invariants and Behavioral Invariants

This problem highlights the distinction between:

**State invariants**

~~~text
available >= 0
reservedTotal >= 0
available + reservedTotal = capacity
~~~

**Behavioral invariants**

~~~text
Each requestId is allocated at most once.
Never report success without a corresponding committed update.
Never arbitrarily transition a reservation from RELEASED back to ACTIVE.
Every RESERVED order has a valid reservation.
~~~

State invariants can be checked by reading a single document. Behavioral invariants often require **operation identities, history, versions, event ordering, or cross-entity links**. A final number that looks valid **does not always prove the system handled every request correctly**.

### History Clarifies Commitments Made to Users

Suppose logs show:

~~~text
R-101: reserve 4 → success
R-102: reserve 3 → success
~~~

With `capacity=5`, those two responses prove a business violation even if the final document reads `available=2, reservedTotal=3`. Systems needing auditability must design request history or state so every **commitment returned to a user** reconciles with a **committed state transition**.

A well-defined invariant specifies **the observed subject**: data stored in one document, an entire distributed workflow, or responses returned to clients.

## 15. Choose Mechanisms by DBMS Instead of Guessing from the NoSQL Label

“NoSQL” is not a single set of consistency guarantees. To design a provable example, know the **atomicity unit**, **conditional write mechanics**, and **concurrency behavior** of your specific DBMS.

| System / mechanism | Invariant protection approach | What to verify |
| --- | --- | --- |
| **Document DBMS** (e.g., MongoDB) | Conditional multi-field updates inside one document | Single-document atomicity, match filters, transactions if multi-document |
| **Key–value** (e.g., Redis) | Atomic commands or scripts checking and updating together | Data types, single/multi-key scope, cluster rules, retries |
| **Wide-column** (e.g., Cassandra) | Key/partition design and conditional writes per DBMS support (possibly LWT) | CAS scope, load/latency, partitioning, consistency |
| **RDBMS** | `UPDATE ... WHERE available >= q` inside suitable transaction | Affected row count, isolation, deadlock retries, DB constraints |
| **Multi-service distributed systems** | Single-source transactions or sagas with intermediate states | Ordering, idempotency, compensation, immediate vs. eventual invariants |

For example, keeping both counters in a Redis hash and using a server-side script to check quantity and increment/decrement creates a transition un-interleaved by other clients within Redis's guarantees. By contrast, a client-side `HGET` followed by two separate `HINCRBY` commands **is not equivalent** to atomic check-and-update.

In Cassandra, writing multiple `UPDATE` statements does not prove an equivalent invariant; verify conditional update / lightweight transaction support for your version and partition design. Never assume a consistency mechanism exists merely because a DBMS is wide-column.

**Rule:** read your specific DBMS's guarantee docs, match them against the data unit forming the invariant, and only then write the update operation.

## 16. What Components Should a Minimal Proof Document?

So another team can review and challenge your design, record:

| Component | Content in this example |
| --- | --- |
| **Subject** | Inventory of one warehouse–SKU pair |
| **Invariants** | `available >= 0`, `reservedTotal >= 0`, sum equals `capacity` |
| **Initial assumption** | `capacity=5`, `available=5`, `reservedTotal=0` |
| **Data scope** | One inventory document with unique `_id` |
| **Valid inputs** | `quantity` is a positive integer within supported numeric range |
| **Update operation** | Predicate `available >= quantity`; simultaneously subtract `available` and add `reservedTotal` |
| **Atomicity** | Single MongoDB document update |
| **Valid failure** | Unmatched condition leaves data unchanged |
| **Concurrency** | Competing updates on the same document never reuse stale check snapshots |
| **Proof argument** | Base case + two cases in inductive step |
| **Tests** | Success, insufficient stock, boundary, invalid inputs, two concurrent requests |
| **Limitations** | Does not prove idempotency, order/payment consistency, or restock/cancel |

A vague claim like **“MongoDB writes atomically so it won't oversell”** is insufficient. Atomicity helps only when **both the guarding condition and all mutated fields** sit inside the right atomic unit.

## 17. From Business Requirement to a Provable Design

Follow this sequence:

~~~text
Requirement:
  Never allocate beyond stock
           │
           ▼
State invariants:
  available >= 0
  available + reservedTotal = capacity
           │
           ▼
Identify data group:
  One warehouseId + sku pair
           │
           ▼
Choose atomicity boundary:
  One inventory document
           │
           ▼
Define transition:
  q > 0 and available >= q
  $inc available -q, reservedTotal +q
           │
           ▼
Prove base case + inductive step
           │
           ▼
Run observable scenarios:
  exact q, excessive q, concurrent, retry
           │
           ▼
Explicitly document unproven invariants
~~~

This process does not begin with “which collection should I use?” or “what indexes do I need?” It begins with **what must always hold true**. Only once that condition is clear do data grouping, modeling, and update operations have a solid foundation.

## 18. Practice Exercises

### Exercise 1 — Prove a 10-Seat Limit

A classroom has 10 seats. The system stores:

~~~json
{
  "_id": "room-1",
  "capacity": 10,
  "available": 10,
  "bookedTotal": 0
}
~~~

Write:

1. Invariants relating `available`, `bookedTotal`, and `capacity`.
2. Preconditions for `book(q)`.
3. Update formula on acceptance.
4. Argument why booking 7 seats and 5 seats concurrently cannot both succeed if predicate and update are atomic.

**Hint:** this mirrors the stock allocation example. With `capacity=10` and total demand 12, at most one request may be accepted; remaining seats stay non-negative.

### Exercise 2 — Spot the Bug in the Update

A developer writes:

~~~javascript
await inventory.updateOne(
  { _id: "WH-1:SKU-100" },
  { $inc: { available: -quantity, reservedTotal: quantity } }
);
~~~

This command updates both fields in one document. What condition is missing to protect the non-negative invariant? What input validation is required?

**Hint:** atomicity does not imply a sufficient-stock guard; add `available >= quantity` and validate `quantity` as a positive integer.

### Exercise 3 — Spot the Bug in Client-Side Checking

One request reads `available=5`, checks `q=4` is valid, and writes stock = 1. Another request reads the same 5, checks `q=3` is valid, and writes stock = 2.

Why can the final stored data appear non-negative while the business still over-allocated?

**Hint:** both requests returned success from a stale snapshot. Combined promised units exceed 5, while final state suffered a lost update.

### Exercise 4 — Releasing a Reservation

Suppose we add `release(q)`:

\[
available'=available+q,\quad
reservedTotal'=reservedTotal-q
\]

Identify the condition needed to avoid negative `reservedTotal`. Then explain why that condition alone does not guarantee a specific `reservationId` is released only once.

**Hint:** sufficient total reserved count does not prove that a specific reservation is currently in a releasable state.

### Exercise 5 — Per-Customer Limit

Policy states “each customer may hold at most 2 units of SKU-100.” Why is a document holding only `available` and `reservedTotal` insufficient to prove this rule?

**Hint:** you need to know **how many each customer currently holds**, not just warehouse totals. That is a separate invariant needing a different data group or update path.

### Exercise 6 — Multi-Warehouse Stock Totals

SKU-100 exists in two warehouses, one document per warehouse. The system promises total unallocated stock is never negative and network-wide holds never exceed total capacity. If the app updates only one warehouse at a time, under what conditions does the system-wide invariant follow from each warehouse's local invariant?

**Hint:** if the two warehouses hold disjoint inventory, every update keeps each warehouse valid, and there are no uncoordinated transfers, the sum of non-negative numbers stays non-negative. However, once **transfers, overlapping stock across warehouses, or global quota rules** enter, extra conditions and coordination are required.

### Exercise 7 — Retry After Timeout

A client calls `reserve(2)`; the DBMS commits, then the response drops. The client calls again. Can `available >= 0` still hold? What other business invariant is violated?

**Hint:** stock can stay non-negative while the same request allocates twice. You need stable request IDs and idempotency.

### Exercise 8 — Choosing Atomicity Scope

Suppose two requirements exist:

1. “Never sell past a SKU's quantity at one warehouse.”
2. “Never finalize payment without creating the order and holding matching stock across two different services.”

Identify the involved data groups and evaluate whether **a single inventory document** is enough to guarantee both.

**Hint:** the first can be guarded in one document; the second requires coordination across multiple states/services and explicit intermediate states.

## 19. Reusable Checklist for a New Invariant

For another problem, write a specification sheet:

~~~yaml
invariantId: INVENTORY-NO-OVERALLOCATE
businessMeaning: "Do not allocate more units than capacity"
entityBoundary: "One warehouse + one SKU"
storageExample: "One MongoDB document"
state:
  - capacity
  - available
  - reservedTotal
initialValidity:
  - "available >= 0"
  - "reservedTotal >= 0"
  - "available + reservedTotal == capacity"
allowedOperations:
  - name: reserve
    precondition: "quantity positive integer and available >= quantity"
    atomicChange:
      - "available -= quantity"
      - "reservedTotal += quantity"
  - name: reject
    precondition: "insufficient available or invalid request"
    atomicChange: "none"
atomicityBoundary: "Single document conditional update"
concurrencyAssumption: "Competing writes obey the DBMS single-document atomicity"
excludedForThisProof:
  - "Retry idempotency without request IDs"
  - "Cancellation and restock"
  - "Order and payment consistency"
  - "Arbitrary administrative writes"
tests:
  - "Initial state"
  - "Allocate exact available"
  - "Reject excessive quantity"
  - "Reject invalid inputs"
  - "Competing requests whose sum exceeds capacity"
evidence:
  reasoning: "Base case and transition preservation"
  runtimeCheck: "Observed tests in an isolated environment"
~~~

This is a **design documentation template**, not a self-enforcing MongoDB config. Real systems must add write permissions, input validation, schema versioning, recovery operations, retry rules, arithmetic bounds, and any other write paths.

## 20. Conclusion

To prove an invariant holds in NoSQL, clarify **state conditions**, **data scope**, **transition set**, and **the DBMS's true atomicity guarantees**.

The stock-allocation example demonstrated a concrete design path:

- Group `capacity`, `available`, and `reservedTotal` of one SKU–warehouse pair into one document.
- Initialize from a state satisfying `available >= 0` and `available + reservedTotal = capacity`.
- Accept only `quantity > 0` and update only when `available >= quantity`.
- Check the condition and update both counters **in one atomic operation**.
- Prove by induction that no permitted operation moves the document outside valid states.
- Test boundary and contention cases while recognizing tests provide empirical evidence rather than exhaustive proof.
- Explicitly note that **idempotency, orders, payments, hold releases, and multi-document data** are separate requirements needing dedicated design.

**A minimal example is valuable not because it covers every business case, but because it states precisely what is proven, why it holds, and which scopes remain unguaranteed.** That is how thinking in **data groups and invariants** guides choosing a NoSQL structure that both serves queries and protects correctness under concurrent operations.
