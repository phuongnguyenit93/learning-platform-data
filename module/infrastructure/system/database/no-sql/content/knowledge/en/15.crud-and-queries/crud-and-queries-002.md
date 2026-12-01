# Insert, Upsert, and Distinguishing Creation from Overwriting

When an application writes data to NoSQL, two requirements sound very similar yet have different consequences:

- **"Create a new order."** If an order with the same identifier already exists, the operation must report a duplicate and must not silently modify the old order.
- **"Sync customer profile."** If the profile does not exist yet, create it; if it already exists, update certain fields to match current data.

The first requirement is close to **insert**; the second is typically **upsert**. Another requirement, "replace the entire configuration with a new version," may need **replace**. Meanwhile, "only edit the shipping address" should be a **field-level update**, not overwriting the whole document.

The difference is not just in the API name. It determines what happens when **the key already exists, the key does not exist yet, a request is retried, two clients write concurrently, fields are missing, or a newer version was just updated**. Choosing the wrong operation can drop fields, create duplicate records, overwrite a newer value with an older one, or apply a business effect twice.

This lesson uses **MongoDB/mongosh** as the primary example, then contrasts Redis, DynamoDB, Cassandra, and Couchbase. Each product has different write semantics; do not assume that terms like **INSERT** or **upsert** mean the exact same thing across all NoSQL engines.

## 1. Four write intents to distinguish

| Business intent | If record is absent | If record is present | Candidate operation |
|---|---|---|---|
| **Create only** | Create | Reject or report conflict | Insert / conditional create |
| **Update only** | Do nothing or report not found | Modify specified fields | Update without upsert |
| **Create if missing, update if present** | Create | Controlled update | Upsert |
| **Replace entire record** | May create if allowed | Replace document/item content per engine semantics | Replace / put |

In MongoDB, these can be mapped as:

~~~javascript
db.orders.insertOne(document);

db.orders.updateOne(filter, { $set: fields });

db.orders.updateOne(filter, updateOperators, { upsert: true });

db.orders.replaceOne(filter, replacementDocument);
~~~

Only **updateOne** and **replaceOne** can take the **upsert** option to create when no matching record is found. **insertOne** already carries create-new intent. In this example, **updateOne** without **upsert** only updates when a matching document is found.

**Terminology note:** "upsert" expresses the **intent to update if present, insert if absent**. Meanwhile, **"overwrite"** can mean overwriting one field, multiple fields, or an entire document; always state the overwrite scope clearly rather than using these terms synonymously.

## 2. Building a unified business example

Suppose an application manages orders for multiple stores. Each order has:

~~~text
tenantId             Owning store/organization ID
externalOrderId      Order ID supplied by the ordering system
customerId           Customer ID
status               PENDING | PAID | CANCELLED
totalMinor           Amount in the smallest currency unit
currency             VND
createdAt            Order creation timestamp
updatedAt            Most recent modification timestamp
shippingAddress      Shipping address
checkoutRequestId    ID of a checkout intent
~~~

Suppose for tenant **shop-a**, order **web-1001** has the data:

~~~javascript
{
  _id: "order-1001",
  tenantId: "shop-a",
  externalOrderId: "web-1001",
  customerId: "customer-07",
  status: "PENDING",
  totalMinor: NumberLong("240000"),
  currency: "VND",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  updatedAt: ISODate("2026-11-14T09:00:00Z"),
  shippingAddress: {
    city: "Da Nang",
    street: "12 Nguyen Van Linh"
  }
}
~~~

In this example, **totalMinor = 240000** is the order amount already calculated by business rules; creating the document does not by itself verify that the amount matches the cart. Fields like **tenantId**, **externalOrderId**, and **checkoutRequestId** serve different roles: tenant scopes permissions, externalOrderId identifies an order within a source, and requestId can identify **a single request** to prevent duplicate creation on retry.

We will use the same order to observe the effects of write operations.

## 3. Keys are the basis for knowing what "already exists"

An "if it already exists" operation must first answer the question:

> **Exists by which key?**

MongoDB always has a unique **_id** field within a collection. If the application does not provide **_id**, the driver/mongosh usually generates a new **ObjectId** for the inserted document. Therefore, sending the same payload twice while letting each attempt generate a different `_id` **can create two distinct documents**.

If the business identifies an order by the pair **(tenantId, externalOrderId)**, express that uniqueness rule in the database:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true, name: "uniq_tenant_external_order" }
);
~~~

Once the index is successfully created, two documents cannot share the same key tuple under the index's uniqueness semantics. This matters when **two concurrent requests** both try to create the same order.

In production, you must also ensure **externalOrderId** has a valid type/value and is not missing or null outside policy. Unique indexes on fields with missing/null values have specific semantics and do not replace schema validation. If the collection already contains duplicate key tuples, creating the unique index can fail and existing data must be cleaned up first.

**An ID is not a global key if the business only guarantees uniqueness within one tenant.** If two stores both have order **web-1001**, the unique key should reflect tenant scope instead of accidentally forbidding valid records.

## 4. Insert: create new without silently modifying old records

### insertOne

~~~javascript
db.orders.insertOne({
  _id: "order-1001",
  tenantId: "shop-a",
  externalOrderId: "web-1001",
  customerId: "customer-07",
  status: "PENDING",
  totalMinor: NumberLong("240000"),
  currency: "VND",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  updatedAt: ISODate("2026-11-14T09:00:00Z")
});
~~~

On success, mongosh reports **acknowledged** and **insertedId** per the API. A successful insert means the new record was created according to the operation's write concern; it **does not automatically guarantee** that other systems such as payment, cache, or search indexes have updated.

If you run the **same command** again with **_id: "order-1001"**, MongoDB rejects it because `_id` already exists, typically as a **duplicate key error**. If you use a different `_id` but repeat the same **(tenantId, externalOrderId)**, the unique index above also blocks the business duplicate.

That is the crucial difference from upsert:

~~~text
Insert:
  Not exists -> create document
  Exists     -> report duplicate key/conflict

There is no branch for "if it exists, update status".
~~~

### When is insert appropriate?

- Creating an **order**, **payment event**, **certificate**, or **audit event** with a new identity.
- Recording a transaction that must be clearly distinguished from existing transactions.
- Creating an account by username/email governed by a uniqueness rule.
- Writing immutable finalized records, such as invoice snapshots or ledger events.

If a client resends the same request after losing the response, a duplicate key error **may** indicate the previous attempt succeeded. However, you should not automatically assume every duplicate is a success: you must compare the key, owner, and payload/intent of the prior write.

## 5. insertMany is not "all or nothing"

MongoDB supports inserting multiple documents:

~~~javascript
db.orders.insertMany(
  [
    {
      _id: "order-1002",
      tenantId: "shop-a",
      externalOrderId: "web-1002",
      status: "PENDING"
    },
    {
      _id: "order-1003",
      tenantId: "shop-a",
      externalOrderId: "web-1003",
      status: "PENDING"
    }
  ],
  { ordered: true }
);
~~~

Two modes to understand:

| Option | Behavior when a document hits a write error |
|---|---|
| **ordered: true** | Executes sequentially and stops processing the batch after the first error per operation semantics |
| **ordered: false** | May continue inserting remaining documents even if some fail; execution order is not guaranteed like ordered |

In both cases, if some writes succeeded before an error, **do not assume the entire batch rolls back automatically**. If you need "all these records succeed together or none succeed," examine transactions and database limits, or design an appropriate stateful/reconcilable workflow.

When importing data, check the number of succeeded records, duplicate IDs, validation errors, checkpoints, and batch retry capability. If a batch fails mid-way, retrying with stable IDs and duplicate controls is safer than generating new random IDs on every attempt.

## 6. Update: modify only existing records

Suppose order **order-1001** currently has **status = PENDING** and needs its shipping address updated.

~~~javascript
db.orders.updateOne(
  {
    _id: "order-1001",
    tenantId: "shop-a"
  },
  {
    $set: {
      "shippingAddress.city": "Hue",
      updatedAt: ISODate("2026-11-14T09:30:00Z")
    }
  }
);
~~~

**$set** updates only the specified paths. Fields like **totalMinor**, **currency**, **createdAt**, and **status** remain intact.

If no document matches the filter, with the default **upsert: false**:

~~~text
matchedCount  = 0
modifiedCount = 0
No new document.
~~~

If a match is found but the new value equals the stored value, you may see:

~~~text
matchedCount  = 1
modifiedCount = 0
~~~

Therefore, **modifiedCount = 0 does not mean "record not found"**. You must check **matchedCount** to distinguish no-match from a match that made no data changes.

### Common update operators

| Operator | Purpose | Example |
|---|---|---|
| **$set** | Assign a value to a field | Change shipping address |
| **$unset** | Remove a field from a document | Drop unused temporary field |
| **$inc** | Increment/decrement a numeric value | Add to counter or conditionally decrement stock |
| **$addToSet** | Add element to array if not already present per MongoDB comparison | Add a unique tag |
| **$push** | Append element to array | Append bounded log if model fits |
| **$pull** | Remove array elements matching condition | Remove a tag |
| **$currentDate** | Set current time on database side per API | Record technical update timestamp |

Not every operator is **idempotent** when a request repeats. **$set status = PAID** can write the same value multiple times, whereas **$inc points = 100** adds 100 every time. **$push** can also duplicate elements on retry.

## 7. Upsert: update if present, insert if absent

In MongoDB, **updateOne** can accept the **upsert: true** option:

~~~javascript
db.customerPreferences.updateOne(
  {
    tenantId: "shop-a",
    customerId: "customer-07"
  },
  {
    $set: {
      language: "vi",
      theme: "dark",
      updatedAt: ISODate("2026-11-14T10:00:00Z")
    },
    $setOnInsert: {
      createdAt: ISODate("2026-11-14T10:00:00Z"),
      schemaVersion: 1
    }
  },
  { upsert: true }
);
~~~

If preferences for **(shop-a, customer-07)** do not exist yet, MongoDB creates the document. If they already exist, MongoDB only updates **language**, **theme**, and **updatedAt** from **$set**, while **createdAt** and **schemaVersion** inside **$setOnInsert** are left untouched.

**$setOnInsert** is an important distinction when designing data with fields that should only be set at creation time:

~~~text
INSERT branch:
  receives values from matching equality conditions,
  update operators, and $setOnInsert

UPDATE branch:
  only runs update operators applicable to the existing record;
  does not apply $setOnInsert
~~~

To avoid creating two preference documents for the same customer, add a uniqueness constraint:

~~~javascript
db.customerPreferences.createIndex(
  { tenantId: 1, customerId: 1 },
  { unique: true, name: "uniq_preferences_by_customer" }
);
~~~

### A very short example

~~~javascript
db.counters.updateOne(
  { _id: "daily-2026-11-14" },
  {
    $setOnInsert: { label: "Daily requests" },
    $set: { updatedBy: "metrics-job" }
  },
  { upsert: true }
);
~~~

This command guarantees the logic **"update metadata if present, create if absent"** for a specific key without incrementing a counter. If you want to count requests, retry correctness must be designed separately; adding **$inc** to an upsert without idempotency can cause double counting.

## 8. Does the updateOne result tell whether it created or updated?

For an acknowledged **updateOne(..., {upsert: true})** operation, the key result fields are:

| Result field | Meaning | Notable case |
|---|---|---|
| **acknowledged** | Server acknowledged operation per write concern | Does not mean other consumers have updated |
| **matchedCount** | Documents matched by filter in update branch | Usually 1 if found, 0 if inserted |
| **modifiedCount** | Documents actually modified | Can be 0 if old value equals new value |
| **upsertedCount** | Documents inserted by upsert | 1 when upsert creates in updateOne |
| **upsertedId** | ID of document inserted via upsert | Populated on creation |

Example of reading the result:

~~~javascript
const result = db.customerPreferences.updateOne(
  { tenantId: "shop-a", customerId: "customer-07" },
  { $set: { language: "en" } },
  { upsert: true }
);

if (result.upsertedCount === 1) {
  print("Created new preferences");
} else if (result.matchedCount === 1 && result.modifiedCount === 1) {
  print("Updated preferences");
} else if (result.matchedCount === 1) {
  print("Found but content unchanged");
} else {
  print("Check response/write condition");
}
~~~

This applies **when the operation receives a deterministic response**. If the connection drops during commit, the client may not know whether the command succeeded. In that case, do not retry by generating a new ID just because no response arrived; follow a retry policy and business identifier.

## 9. Upsert does not mean "duplicates are impossible"

Suppose two service instances run concurrently:

~~~javascript
db.customerPreferences.updateOne(
  { tenantId: "shop-a", customerId: "customer-07" },
  { $set: { language: "vi" } },
  { upsert: true }
);
~~~

Without a **unique index** on the key tuple, both operations can see that no document exists yet and each create a new document. The result is **two preference records for one customer**.

With an appropriate unique index, the database constraint prevents two documents with the same key tuple. However, under concurrent upserts, depending on filter/index/update and execution order, one request may take the update branch or hit a **duplicate key error**. Do not assume every upsert race automatically resolves into a clean update.

~~~mermaid
flowchart TD
    A["Two requests upsert the same logical key"] --> B{"Appropriate unique constraint exists?"}
    B -->|"No"| C["Risk of creating two equivalent documents"]
    B -->|"Yes"| D["Database prevents duplicate-key documents"]
    D --> E{"Request hits duplicate key?"}
    E -->|"Yes"| F["Re-read and handle per business intent"]
    E -->|"No"| G["Created or updated per result"]
~~~

Practical takeaway: **upsert + stable logical key + unique constraint + retry/conflict handling** together form a reliable design. Writing **upsert: true** alone is not a complete deduplication design.

## 10. Replace: completely different from updating a few fields

Suppose an existing document is:

~~~javascript
{
  _id: "profile-07",
  tenantId: "shop-a",
  displayName: "An",
  phone: "0900000000",
  notificationSettings: {
    email: true,
    sms: false
  },
  createdAt: ISODate("2026-11-10T08:00:00Z")
}
~~~

The application wants to edit the name, but sends:

~~~javascript
db.profiles.replaceOne(
  { _id: "profile-07", tenantId: "shop-a" },
  {
    tenantId: "shop-a",
    displayName: "An Nguyen"
  }
);
~~~

When the document is found, the result is **replacing the document's content with the replacement**. Fields omitted from the replacement such as **phone**, **notificationSettings**, and **createdAt** will no longer exist in the new document. The matching document's **_id** is preserved if the replacement does not supply a different `_id`; you cannot change an existing document's `_id`.

If the goal is only to change `displayName`, use:

~~~javascript
db.profiles.updateOne(
  { _id: "profile-07", tenantId: "shop-a" },
  { $set: { displayName: "An Nguyen" } }
);
~~~

Then **phone**, **notificationSettings**, and **createdAt** remain intact.

### Comparison by example

~~~text
Before:
  { _id: "p1", name: "An", age: 20, city: "Hue" }

Update $set name:
  { _id: "p1", name: "Binh", age: 20, city: "Hue" }

Replace with {name:"Binh"}:
  { _id: "p1", name: "Binh" }
  -> age and city are removed
~~~

Therefore, **replaceOne** fits when the replacement represents the **entire desired state** of a record and the application owns all fields being replaced. It is dangerous for partial update APIs (PATCH) or when multiple services own different fields within the same document.

## 11. Replace with upsert is two combined decisions

**replaceOne** can also accept **upsert: true**:

~~~javascript
db.profiles.replaceOne(
  { _id: "profile-07" },
  {
    displayName: "An Nguyen",
    notificationSettings: {
      email: true,
      sms: true
    },
    schemaVersion: 2
  },
  { upsert: true }
);
~~~

If the document does not exist yet, the operation can create it. If it already exists, it replaces all non-`_id` content with the replacement. **Upsert decides whether creation when missing is allowed**, while **replace decides how to modify when present**.

Those are two independent axes of choice:

| Call style | When absent | When present |
|---|---|---|
| **updateOne + $set** | Does not create | Modifies specified fields |
| **updateOne + $set + upsert** | Creates | Modifies specified fields |
| **replaceOne** | Does not create | Replaces document |
| **replaceOne + upsert** | Creates | Replaces document |

With **replaceOne**, never pass a replacement document containing update operators like **$set**. With **updateOne**, do not pass a plain object as the update argument when the API expects operators/pipelines; use the proper update form supported by MongoDB.

## 12. When should you use findOneAndUpdate?

Many workflows want to **perform a write and receive the current state back**:

~~~javascript
const current = db.customerPreferences.findOneAndUpdate(
  { tenantId: "shop-a", customerId: "customer-07" },
  {
    $set: {
      language: "en",
      updatedAt: ISODate("2026-11-14T11:00:00Z")
    },
    $setOnInsert: {
      createdAt: ISODate("2026-11-14T11:00:00Z")
    }
  },
  {
    upsert: true,
    returnDocument: "after"
  }
);
~~~

Depending on the API/driver version, the default may return **the pre-update version**; **returnDocument: "after"** requests the post-operation version. Check the documentation for your driver version, as return shapes can differ between the shell and client libraries.

If you need to clearly distinguish **whether an insert or an update happened**, statistics from **updateOne** (such as **upsertedCount**, **upsertedId**) are usually more direct than inspecting the document returned by **findOneAndUpdate**. Do not infer from **createdAt == updatedAt** that a document was just inserted, because an older document may simply never have been modified.

## 13. Choose upsert filters by identity, not mutable state

A common design mistake:

~~~javascript
// Risky if the intent is "find the order and transition its state".
db.orders.updateOne(
  {
    _id: "order-1001",
    status: "PENDING"
  },
  {
    $set: { status: "PAID" }
  },
  { upsert: true }
);
~~~

If the order exists but **status is already CANCELLED**, the filter **does not match**. Because **upsert: true** is set, MongoDB may attempt to create a new document from the filter and update, only to be blocked by unique `_id` — or if the filter lacks a stable unique key, it could create an invalid record.

This is not the right way to handle state transitions.

Better, for an existing order where only **PENDING → PAID** is allowed:

~~~javascript
const result = db.orders.updateOne(
  {
    _id: "order-1001",
    tenantId: "shop-a",
    status: "PENDING"
  },
  {
    $set: {
      status: "PAID",
      paidAt: ISODate("2026-11-14T11:10:00Z")
    }
  }
);

if (result.matchedCount === 0) {
  print("Order does not exist, wrong tenant, or no longer PENDING");
}
~~~

**Do not enable upsert** because the business logic **does not allow creating an order while receiving a payment result**. If the filter fails, the application should read the current state, classify whether it is already PAID from a retry, CANCELLED, or missing, and handle it according to the state machine.

**Rule of thumb:** if the operation means **"change the state of a known record,"** you generally need **conditional update, upsert: false**. If it means **"ensure a configuration exists,"** consider upsert by **identity key**.

## 14. "Check then insert" does not replace a unique constraint

Suppose creating an account by email:

~~~javascript
const found = db.users.findOne({
  tenantId: "shop-a",
  normalizedEmail: "an@example.com"
});

if (!found) {
  db.users.insertOne({
    tenantId: "shop-a",
    normalizedEmail: "an@example.com"
  });
}
~~~

Two requests can both run **findOne** before either inserts. Both see that it does not exist yet and both call **insertOne**. This is the classic **race condition** of separating the check step from the write step.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: findOne(email)
    B->>DB: findOne(email)
    DB-->>A: not found
    DB-->>B: not found
    A->>DB: insertOne(email)
    B->>DB: insertOne(email)
    Note over DB: Unique index decides whether duplicates are allowed
~~~

If the business constraint is "each tenant has at most one account per normalizedEmail," create a unique index:

~~~javascript
db.users.createIndex(
  { tenantId: 1, normalizedEmail: 1 },
  { unique: true }
);
~~~

Then **handle duplicate key as a normal outcome of contention**, rather than assuming a pre-check eliminates duplicates.

**normalizedEmail** must be produced by a verified normalization rule; a unique index does not decide case-sensitivity or Unicode rules on its own if the application fails to design the proper field/collation.

## 15. Retry after timeout: is upsert idempotent?

An **idempotent** operation is one where repeating the same intent does not produce unintended additional business effects.

Compare:

~~~javascript
// Sets the same value:
db.profiles.updateOne(
  { _id: "profile-07" },
  { $set: { language: "vi" } },
  { upsert: true }
);

// Increments counter on every call:
db.counters.updateOne(
  { _id: "daily-2026-11-14" },
  { $inc: { requests: 1 } },
  { upsert: true }
);
~~~

In the simple case, calling **$set language = vi** again on the same key simply sets that field to the same value; calling **$inc requests = 1** again increments it one more time. Therefore:

> **Upsert is not automatically synonymous with idempotency.**

If a request writes **$set: {updatedAt: current time}**, repeating it can alter the timestamp. If an event uses **$addToSet** with a stable ID, its deduplication behavior differs from **$push**. If there are side effects outside the database, even an idempotent upsert command does not protect them.

### Idempotency key for checkout

Suppose a client creates an order with:

~~~text
POST /orders
Idempotency-Key: checkout-req-123
~~~

The API can use **insert** on orders with unique key **(tenantId, checkoutRequestId)**:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, checkoutRequestId: 1 },
  { unique: true, name: "uniq_checkout_intent" }
);
~~~

The first call creates the order. If the response is lost and the client retries with the same key, the next attempt hits duplicate key. The application **reads back the existing order and compares fingerprint/payload** to confirm it is truly the same intent, then returns the appropriate result without creating a second order.

If the client reuses the same idempotency key with a **different quantity or total amount**, never silently treat it as the same request. Reject it or apply explicit product rules.

## 16. Upserting a derived read model vs business insert

A system has an authoritative **orders** collection and a **recentOrdersByCustomer** read model. A consumer receiving an **OrderUpdated** event might write:

~~~javascript
db.recentOrdersByCustomer.updateOne(
  {
    tenantId: "shop-a",
    orderId: "order-1001"
  },
  {
    $set: {
      customerId: "customer-07",
      status: "PAID",
      totalMinor: NumberLong("240000"),
      sourceVersion: 7
    },
    $setOnInsert: {
      createdInProjectionAt: ISODate("2026-11-14T11:20:00Z")
    }
  },
  { upsert: true }
);
~~~

Here, upsert means **"ensure the read model has a record for this order"**. It does not create a new order in the authoritative source.

However, if event **version 6** arrives after **version 7**, the unconditional upsert above can overwrite the state with an old status. You must guard using **sourceVersion**, event ordering, or source reconciliation.

An illustrative version-conditioned example:

~~~javascript
db.recentOrdersByCustomer.updateOne(
  {
    tenantId: "shop-a",
    orderId: "order-1001",
    sourceVersion: { $lt: 8 }
  },
  {
    $set: {
      status: "PAID",
      sourceVersion: 8
    }
  }
);
~~~

This example **intentionally omits upsert**: if the document does not exist yet, it does not create one. If you want both **create if missing** and **update only if version is newer**, do not carelessly add **upsert: true** to a version-conditioned filter; an existing document with a higher version will fail to match and the insert branch will collide with the unique key. You should design a workflow such as **conditional create via unique key → if duplicate, conditional update**, or a controlled transaction/atomic pipeline with retries per engine capabilities.

This shows that **create-if-missing intent and update-if-newer conditions may require two business branches**, rather than a single blanket upsert regardless of conditions.

## 17. Partially overwriting a nested object: mind the path

Suppose the document is:

~~~javascript
{
  _id: "profile-07",
  shippingAddress: {
    city: "Da Nang",
    street: "12 Nguyen Van Linh",
    postalCode: "550000"
  }
}
~~~

Two different updates:

~~~javascript
// Only change city, keep street and postalCode.
db.profiles.updateOne(
  { _id: "profile-07" },
  { $set: { "shippingAddress.city": "Hue" } }
);

// Replace the entire shippingAddress object in the document.
db.profiles.updateOne(
  { _id: "profile-07" },
  { $set: { shippingAddress: { city: "Hue" } } }
);
~~~

In the second case, the new object **lacks street and postalCode**, so those subfields are lost from **shippingAddress**. Even though **$set** was used instead of **replaceOne**, you can still **overwrite an entire nested object**.

Therefore, when handling a PATCH request:

- Distinguish a **missing field** from a field set to **null**.
- Clarify whether the request intends to **delete a field**, **set null**, or **leave unchanged**.
- Avoid serializing a nested object with only a subset of fields and **$set**-ting the whole object.
- If multiple services edit the object concurrently, consider version checks/CAS.

**Null is not the same as unset**: **$set: {phone: null}** keeps the `phone` field with a null value; **$unset: {phone: ""}** removes the field from the document.

## 18. Lost update: both update and replace can overwrite newer changes

Suppose two staff members open a customer profile simultaneously:

~~~text
09:00  A reads: {name:"An", phone:"111"}
09:00  B reads: {name:"An", phone:"111"}

09:01  A edits phone to "222" and saves
09:02  B edits name to "An Nguyen", but submits
       the entire old document containing phone:"111"
~~~

If B uses **replaceOne** with the entire document read earlier, **phone** can revert to **111**, losing A's update. If B only uses **$set: {name:"An Nguyen"}**, A's new phone is preserved; however, a race still occurs if A and B both edit **name**.

One **optimistic concurrency** safeguard is storing **revision**:

~~~javascript
{
  _id: "profile-07",
  tenantId: "shop-a",
  revision: 5,
  name: "An",
  phone: "111"
}
~~~

When B has read revision 5, the operation:

~~~javascript
const result = db.profiles.updateOne(
  {
    _id: "profile-07",
    tenantId: "shop-a",
    revision: 5
  },
  {
    $set: { name: "An Nguyen" },
    $inc: { revision: 1 }
  }
);

if (result.matchedCount === 0) {
  print("Version changed or document does not exist; re-read");
}
~~~

If A updates first and bumps revision to 6, B no longer matches revision 5. B must **re-read, resolve the conflict, and retry**, rather than enabling upsert.

A prerequisite is that **every writer touching protected data increments revision consistently**. If a background job silently modifies fields without incrementing revision, this mechanism cannot detect that conflict.

## 19. Insert, upsert, and invariants under concurrent writes

### Case A — Creating a unique record

Requirement: one email within a tenant can create at most one account.

Solution: **insert with a unique index**, handle duplicate key, and verify payload/owner on retry. No prior lookup is needed to enforce uniqueness.

### Case B — Configuration exists or updates

Requirement: each user has one preferences record, which may not exist on first access.

Solution: **upsert with a unique identity key**, using **$set** for updated fields and **$setOnInsert** for initialization values.

### Case C — Order state transition

Requirement: only **RESERVED → PAID**, never create a new order.

Solution: **conditional update** on **_id + tenantId + status**, **without upsert**.

### Case D — Replacing configuration fully owned by the system

Requirement: deploy a new config version; all fields from the old version must be replaced by the current configuration.

Solution: **replace** with a version/condition mechanism if concurrent writers exist; enable upsert only if creating missing configs is desired.

### Case E — An event delivered multiple times

Requirement: one provider event must not credit funds twice.

Solution: **insert unique eventId** to detect already-seen events, then coordinate persisting processing state and business effects via transaction/outbox/inbox or an idempotent workflow. Do not rely solely on **upsert** of a counter.

## 20. Write results and errors must be classified

Not all write errors should be retried the same way.

| Scenario | Example | Handling approach |
|---|---|---|
| **Duplicate key** | Inserting account with existing email | Return conflict or verify idempotency |
| **Validation error** | Wrong type for `totalMinor`, invalid status | Fix input/writer logic; do not retry indefinitely |
| **MatchedCount = 0** | Status update where expected status mismatches | Inspect current state; do not auto-create |
| **Transient network error** | Timeout sending/receiving response | May need result verification; retry per supported mechanism and stable ID |
| **Write conflict** | Two transactions touch the same data | Retry transaction per policy, control contention |
| **Unauthorized / wrong tenant** | Client modifies out-of-scope ID | Reject; do not convert into creation |
| **Schema/version conflict** | Revision no longer matches | Re-read, merge, or ask user to resolve |
| **Rate limit / overload** | Too many writes to the same hot key | Backoff, queue, throttle load; avoid retry storms |

Example duplicate key handling in JavaScript:

~~~javascript
try {
  db.orders.insertOne({
    _id: "order-2001",
    tenantId: "shop-a",
    externalOrderId: "web-2001",
    status: "PENDING"
  });
  print("CREATED");
} catch (error) {
  if (error.code === 11000) {
    print("DUPLICATE_KEY: need to inspect existing record");
  } else {
    throw error;
  }
}
~~~

In the **mongosh** example, code **11000** typically indicates a MongoDB duplicate key error. Concrete error handling patterns in Node.js/Java/Spring Data have different exception shapes. Do not swallow every error as "already exists," since network, permission, or validation errors need separate handling.

## 21. Choosing a stable _id enables safe retries

Compare two ways to create a data import job:

**Unstable approach:**

~~~javascript
db.importedOrders.insertOne({
  tenantId: "shop-a",
  sourceOrderId: "source-501",
  amountMinor: 120000
  // No _id or unique index on sourceOrderId provided.
});
~~~

If the job times out and reruns, each insert can get a new ObjectId, multiplying logically duplicate orders.

**Stable approach:**

~~~javascript
db.importedOrders.createIndex(
  { tenantId: 1, sourceOrderId: 1 },
  { unique: true }
);

db.importedOrders.insertOne({
  _id: "shop-a:source-501",
  tenantId: "shop-a",
  sourceOrderId: "source-501",
  amountMinor: 120000
});
~~~

A stable key helps detect replays. However, before constructing `_id` from concatenated strings, define escaping/encoding rules so keys like **("a:b","c")** and **("a","b:c")** do not collide. A unique compound index is often cleaner if key components can contain delimiter characters.

If the source record intentionally changes, decide whether that represents **updating an existing order** or **a new event version**. Never use a unique key to accidentally overwrite immutable history.

## 22. Upsert with broad or unstable filters

The following command is very error-prone:

~~~javascript
db.products.updateOne(
  { category: "stationery" },
  { $set: { priceMinor: 90000 } },
  { upsert: true }
);
~~~

If the category has 1,000 products, **updateOne** updates **only one matching document** chosen by the database, not all of them. If no product exists in the category yet, upsert can create a document containing only category and price, **missing valid productId/title**.

An upsert filter must target **a single unique logical entity**:

~~~javascript
db.products.updateOne(
  { tenantId: "shop-a", productId: "p-42" },
  {
    $set: {
      priceMinor: 90000,
      updatedAt: ISODate("2026-11-14T12:00:00Z")
    },
    $setOnInsert: {
      title: "A5 Notebook",
      currency: "VND"
    }
  },
  { upsert: true }
);
~~~

Even then, use this example only if business logic genuinely permits **creating product p-42 when missing**. If the operation means "change the price of an approved product," use **update-only**, because auto-creating an incomplete product can bypass approval workflows.

**updateMany with upsert:** if matching records exist, it updates multiple records. If **no records match**, upsert may create **one** new document rather than creating one document per item the application imagined. Therefore, never use **updateMany(..., {upsert: true})** to "create multiple missing entities" without explicit key and input design.

## 23. Create and update inside bulkWrite

When syncing data in batches, MongoDB provides **bulkWrite** with mixed operation types:

~~~javascript
db.products.bulkWrite(
  [
    {
      insertOne: {
        document: {
          _id: "p-51",
          tenantId: "shop-a",
          title: "Red Pen",
          priceMinor: 12000
        }
      }
    },
    {
      updateOne: {
        filter: { _id: "p-42", tenantId: "shop-a" },
        update: { $set: { priceMinor: 90000 } },
        upsert: false
      }
    },
    {
      updateOne: {
        filter: { _id: "p-52", tenantId: "shop-a" },
        update: {
          $set: { title: "Sticky Notes" },
          $setOnInsert: { createdAt: ISODate("2026-11-14T12:00:00Z") }
        },
        upsert: true
      }
    }
  ],
  { ordered: false }
);
~~~

This batch contains **three distinct intents**: create new, update-only, and upsert. The bulk result returns counts such as inserted/matched/modified/upserted per the API.

**ordered: false** allows independent operations to proceed when one fails, but it does not make errors disappear or give the batch all-or-nothing atomicity. For operations with ordering dependencies, design an appropriate workflow and transaction/ordering strategy rather than simply flipping `ordered`.

Bulk writes reduce multi-request overhead but still require controlling retries, unique indexes, idempotency, per-operation results, and batch size.

## 24. When one operation touches multiple documents

Suppose checkout has two steps:

~~~text
1. Create new order.
2. Decrement stock in inventory.
~~~

Saving an order with insert and decrementing stock with update are **two operations on two documents**. If one step succeeds and the other fails, the system can end up in an inconsistent half-done state.

A MongoDB transaction in a supported deployment can group changes that need atomicity within database scope. However:

- You still need a unique index to prevent two orders with the same intent.
- You still need **conditional** inventory updates, such as **availableStock >= quantity**.
- Transactions have costs, limits, and write conflict/uncertain commit result scenarios.
- External payment gateway calls **do not automatically roll back** with a database transaction.
- If the workflow spans multiple services, idempotency/reservation/saga/outbox or another coordination pattern is needed.

**Upsert is not a cross-aggregate transaction.** Do not use "create if missing" to substitute for multi-step business invariant design.

## 25. Contrasting MongoDB operations with other NoSQL engines

### Redis: SET, NX, XX, and key overwriting

In Redis:

~~~redis
SET profile:customer-07 "{\"name\":\"An\"}"

SET profile:customer-07 "{\"name\":\"An Nguyen\"}"

SET profile:customer-07 "{\"name\":\"Binh\"}" NX

SET profile:customer-07 "{\"name\":\"Binh\"}" XX
~~~

Meaning:

| Command/option | When key is absent | When key is present |
|---|---|---|
| **SET key value** | Creates | Overwrites current value |
| **SET key value NX** | Creates | Does not write |
| **SET key value XX** | Does not write | Overwrites value |

In Redis, **SET** with a JSON String value typically replaces **the entire value** and does not merge fields inside JSON. If the value is a Hash, **HSET** can add/update **one field** without replacing the entire Hash.

A system doing **GET then SET NX** still needs to interpret the `SET` result and account for concurrent writers. Never treat a prior `GET` as a synchronization lock.

Redis also has TTL, transactions/scripts, and Redis Cluster multi-key limits. When using `SET` to overwrite a key with an existing TTL, check options to keep or reset TTL per the specific command; do not assume key lifetime is preserved across all write forms.

### DynamoDB: PutItem and UpdateItem

DynamoDB has two easily confused operations:

**PutItem** writes an item by primary key. If an item already exists, an **unconditional PutItem** can **replace the entire item**, rather than only adding missing attributes.

**UpdateItem** modifies attributes via `UpdateExpression` and conditions; by default it can create an item if the key does not exist when the expression permits. For update-only, use an appropriate **ConditionExpression**, such as **attribute_exists(PK)** with the actual primary key.

For **create-only** with `PutItem`, use a condition such as:

~~~text
ConditionExpression:
  attribute_not_exists(PK)
~~~

These conditions are evaluated at write time and guard against races better than "GetItem then PutItem". In tables with a partition key/sort key, construct conditions for the item and keys matching the actual table schema; do not use a placeholder **PK** as a literal column if the table names its keys differently.

Distinguishing examples:

| Intent | DynamoDB candidate |
|---|---|
| Create only if item is absent | PutItem + ConditionExpression attribute_not_exists(key) |
| Replace whole item if allowed | Unconditional PutItem or conditioned operation |
| Update fields of existing item | UpdateItem + exists condition |
| Increment counter | UpdateItem with numeric expression and retry/idempotency control |
| Multiple items must satisfy conditions together | TransactWriteItems within supported limits |

### Cassandra: INSERT inherently has upsert semantics

In Cassandra CQL, a standard **INSERT** does not mean "insert only if key does not exist" like MongoDB **insertOne**. With the same primary key, writing new values can **upsert** the corresponding columns.

Example:

~~~sql
-- Example on an already-created demo keyspace
CREATE TABLE demo.preferences (
  tenant_id text,
  customer_id text,
  language text,
  theme text,
  PRIMARY KEY ((tenant_id, customer_id))
);

INSERT INTO demo.preferences
  (tenant_id, customer_id, language)
VALUES ('shop-a', 'customer-07', 'vi');

INSERT INTO demo.preferences
  (tenant_id, customer_id, language)
VALUES ('shop-a', 'customer-07', 'en');
~~~

After both commands, **language** is overwritten according to Cassandra's timestamp/conflict resolution rules; do not assume the second command is rejected because the key exists. Columns **omitted from INSERT** do not imply "replace entire row" like MongoDB **replaceOne**; behavior also depends on writes, nulls, and tombstones.

If you need **create only when absent**, Cassandra supports **IF NOT EXISTS** under lightweight transaction (LWT) semantics:

~~~sql
INSERT INTO demo.preferences
  (tenant_id, customer_id, language)
VALUES ('shop-a', 'customer-08', 'vi')
IF NOT EXISTS;
~~~

LWT incurs extra coordination overhead and should be chosen when uniqueness/compare-and-set is genuinely needed within supported scope. Never assume a plain CQL **INSERT** behaves like a SQL INSERT with unique constraints across arbitrary logical keys.

### Couchbase: API names usually state intent explicitly

In Couchbase's key–value/document interface, operations typically distinguish **insert**, **upsert**, and **replace**:

- **insert:** creates a document only if the key does not exist; fails if the key already exists.
- **upsert:** creates if missing or updates/overwrites the document when the key exists per the API.
- **replace:** replaces an existing document; fails if not found.

Couchbase also provides **CAS (compare-and-swap)** to prevent lost updates. Consult the documentation and use the right SDK/version, as exact semantics for expiry, durability, and return values can differ from MongoDB examples.

## 26. Cross-engine comparison table

| Engine | Create only when absent | Create or modify | Modify only when present | Overwrite risk |
|---|---|---|---|---|
| MongoDB | insertOne + unique key | updateOne upsert | Default updateOne | replaceOne or $set nested object |
| Redis | SET NX | SET | SET XX / HSET per key semantics | SET replaces entire value |
| DynamoDB | PutItem with not-exists condition | PutItem/UpdateItem per command semantics | UpdateItem with exists condition | PutItem replaces item |
| Cassandra | INSERT IF NOT EXISTS (LWT) | Plain CQL INSERT/UPDATE can upsert | Conditional UPDATE/IF EXISTS as needed | Overwrites columns per timestamp/conflict rules |
| Couchbase | insert | upsert | replace | upsert/replace overwrites document per API |

The table shows that **the name "INSERT" is not enough to infer create-only semantics**. When migrating from MongoDB to Cassandra or DynamoDB, rewrite write conditions according to the product's API rather than mechanically translating command names.

## 27. Access permissions and tenant must sit on the write path

An API receiving:

~~~text
PATCH /orders/order-1001
Body: { tenantId: "shop-a", status: "CANCELLED" }
~~~

must never trust client-supplied **tenantId** by default. If a user from **shop-b** passes an ID belonging to **shop-a**, an update filtering only by `_id` can modify unauthorized data.

An illustrative filter:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-1001",
    tenantId: authenticatedTenantId,
    customerId: authenticatedCustomerId,
    status: "PENDING"
  },
  {
    $set: { status: "CANCELLED" }
  }
);
~~~

**authenticatedTenantId** and **authenticatedCustomerId** must come from a verified authentication/authorization context, not a self-declared request body. Other roles such as staff and admins may have separate write paths per policy.

If **upsert** is used on an endpoint meant only to modify an authorized record, a wrong-tenant filter can fail to match and **attempt to create a new record** unintentionally. That is another reason to define **create-only, update-only, or create-or-update** explicitly at the API layer.

Never treat a **successful upsert** as proof that the operation was authorized; authorization must be enforced beforehand and within proper data conditions.

## 28. Overwriting and schema evolution

Suppose an older application version only knows about:

~~~javascript
{
  _id: "profile-07",
  name: "An",
  phone: "111"
}
~~~

A newer version has added:

~~~javascript
{
  _id: "profile-07",
  name: "An",
  phone: "111",
  consent: {
    marketingEmail: false
  },
  schemaVersion: 2
}
~~~

If an old client reads the document and runs **replaceOne** without **consent**, the new field disappears. This is especially dangerous for privacy fields, consent flags, audit metadata, or versions.

Protective options:

1. **Patch/update individual fields** owned by the client.
2. **Schema validation** to reject replacements missing required fields.
3. **Version/CAS** to avoid overwriting from stale reads.
4. **Version-translating API**: old clients send change intents, and the server updates the existing document instead of accepting a full document from the client.
5. **Compatibility-window migrations** before dropping old fields.

Upsert can make the issue harder to spot: an update containing only a few fields can create **a new document missing required fields** without **$setOnInsert**, defaults, or validation.

## 29. TTL, soft delete, and recreating deleted records

Suppose an account is **soft-deleted**:

~~~javascript
{
  _id: "profile-07",
  deletedAt: ISODate("2026-11-14T12:00:00Z"),
  status: "DELETED"
}
~~~

An old sync job runs:

~~~javascript
db.profiles.updateOne(
  { externalId: "customer-07", status: "ACTIVE" },
  { $set: { displayName: "An" } },
  { upsert: true }
);
~~~

Because the existing record is no longer **ACTIVE**, the filter fails to match and upsert attempts to create a new record. Without proper uniqueness on logical identity, the job can **resurrect a new profile** even though the account was deleted.

With soft delete, you must decide:

- Is the logical ID still reserved or allowed to be reused?
- Are data pipelines permitted to recreate deleted entities?
- Is there a **tombstone/deletion ledger/version** to block stale events?
- Does the unique index apply to all records or only active ones?
- When restoring a backup, how is deletion state re-applied?

With TTL, physical cleanup is usually asynchronous and does not guarantee a record vanishes at a specific millisecond. An upsert after data expires or is cleaned up must follow the **lifecycle contract** rather than assuming "no record exists so creating a new one is valid".

## 30. Observing write outcomes in operations

To see whether the application is using insert/upsert as intended, monitor:

| Metric | Meaning |
|---|---|
| insert_success_total | Successful new inserts |
| duplicate_key_total | Rate of unique key collisions |
| update_matched_total | Updates that matched a document |
| update_no_match_total | Updates with no match; may indicate state/tenant conflict or missing record |
| upsert_insert_total | Upserts that actually inserted a new record |
| upsert_update_total | Upserts that took the update branch |
| replace_total | Full-document replacements |
| optimistic_conflict_total | Revision/CAS mismatches |
| retry_after_timeout_total | Retried requests due to unknown outcome |
| idempotency_replay_total | Detected duplicate requests |
| schema_validation_failure_total | Writes failing the data contract |
| projection_stale_event_total | Stale events blocked from overwriting read models |

Not every engine/driver emits all of these metrics automatically. This is a **candidate set of application/operational metrics** requiring concrete instrumentation.

A red flag worth investigating: an API named **"update profile"** where **upsert_insert_total spikes**. The filter might have the wrong tenant, wrong ID type, or be silently creating new documents whenever it fails to match.

Similarly, rising **duplicate_key_total** after deploying an import job may reflect heavy retries, duplicate producer IDs, or preexisting data; do not automatically assume it is a total failure if idempotency was designed from the start.

## 31. Essential test scenarios

| Test | Initial state | Action | Expected result |
|---|---|---|---|
| New insert | Key absent | insertOne | Creates 1 document |
| Duplicate insert | `_id` present | insertOne same `_id` | Duplicate key, old record untouched |
| Update missing | Key absent | updateOne without upsert | `matchedCount=0`, nothing created |
| Upsert missing | Key absent | updateOne `upsert=true` | Creates document; `upsertedId` populated |
| Upsert existing | Key present | updateOne `upsert=true` | Updates fields; `createdAt` unchanged by `$setOnInsert` |
| Update no-op | New value equals old | `$set` same value | `matched=1`, `modified` can be `0` |
| Replace missing fields | Has `phone`, `createdAt` | replaceOne with only `name` | Omitted fields removed |
| Patch nested field | Has `city`, `street` | `$set address.city` | Preserves `street` |
| Concurrent writes | Two requests create same key | Insert/upsert | Unique constraint prevents duplicate documents |
| CAS conflict | Revision already bumped | Update with old revision | `matchedCount=0` |
| Retry `$inc` | Counting request repeated | Upsert with `$inc` | Risks double-counting without idempotency |
| State transition | Order CANCELLED | Update PENDING → PAID | No match; nothing created |
| Wrong tenant | Order belongs to `shop-b` | `shop-a` update request | No out-of-scope modification |
| Out-of-order event | Read model version 8 | Consumer receives version 7 | Version is not downgraded |
| Soft-deleted | Record is DELETED | Old sync job upserts ACTIVE | Does not wrongly recreate per deletion contract |

In concurrency tests, run operations nearly simultaneously and verify **final data state**; checking HTTP 200/409 alone is insufficient to prove no duplicates or lost updates occurred.

## 32. Write operation decision flow

~~~mermaid
flowchart TD
    A["Business write request"] --> B{"Must record already exist?"}
    B -->|"Yes"| C["Conditional update-only / replace-only"]
    B -->|"No"| D{"If already present, allow modification?"}
    D -->|"No"| E["Insert / conditional create"]
    D -->|"Yes"| F{"Modify some fields or entire record?"}
    F -->|"Some fields"| G["Update operators + upsert if needed"]
    F -->|"Entire record"| H["Controlled replace / upsert"]
    C --> I["Filter by identity + state/version"]
    E --> J["Unique key + duplicate handling"]
    G --> K["Identity key, $setOnInsert, uniqueness"]
    H --> L["Ensure full replacement + CAS"]
    I --> M["Retries, idempotency, and permissions"]
    J --> M
    K --> M
    L --> M
    M --> N["Inspect write result, measure, and verify"]
~~~

Questions to answer before writing commands:

1. **Is the operation allowed to create new records?** If not, never enable upsert.
2. **How is the record identified?** `_id`, composite key, or external ID with a unique constraint?
3. **If it already exists, what should happen?** Reject, edit one field, merge by rules, or replace completely?
4. **Which fields are set only at creation?** `createdAt`, owner, initial source; consider `$setOnInsert`.
5. **Which fields must never be modified?** Historical snapshots, identity keys, finalized financial data.
6. **Are there concurrent writers?** Do you need state conditions, version/CAS, or transactions?
7. **Can the request be retried?** Would `$inc`/`$push`, external side effects, or random ID generation cause duplicates?
8. **Where is access permission verified?** Tenant and owner must be reliably authenticated.
9. **How are write results interpreted?** Matched, modified, upserted, duplicate, timeout.
10. **How are replicas and deleted data handled?** Are read models, replays, and TTL allowed to recreate records?

## 33. Common misconceptions

| Misconception | Why it is wrong | Right approach |
|---|---|---|
| "INSERT in every NoSQL engine is create-only" | Cassandra INSERT generally has upsert semantics | Read the specific engine's API |
| "Upsert is always safe to rerun" | `$inc`/`$push` and side effects can repeat | Use idempotency keys and suitable operators |
| "Upsert automatically prevents duplicate records" | Without a unique index, two writers can both insert | Identity key and unique constraint |
| "Adding status to filter makes upsert stricter" | Status change breaks match and triggers insert branch | Conditional update without upsert for state transitions |
| "Replace only edits submitted fields" | Replacement can drop any omitted fields | Use `$set` for patches |
| "`$set` nested object equals `$set` dotted path" | `$set` on whole object replaces all subfields | Use dotted paths when editing single subfields |
| "`modifiedCount=0` means not found" | Can match as a no-op | Distinguish `matchedCount`/`modifiedCount` |
| "GET then insert prevents duplicates" | Race between two requests | Unique key and conditional create |
| "Timeout means nothing was written" | Server may have committed before response was lost | Controlled retries and key verification |
| "Generating a new `_id` on every retry is harmless" | Can create duplicate business entities | Use a stable logical key |
| "One upsert is a multi-table transaction" | Only a single operation at supported boundaries | Transactions/workflows across multiple records/services |
| "Updating read models does not need versions" | Stale events can overwrite newer state | Versions, CAS, replay/reconciliation |
| "Recreating deleted data via upsert is always fine" | Can resurrect soft-deleted records | Lifecycle/tombstone rules |
| "Use replace for fast schema syncing" | Old clients drop fields created by new clients | Patches, versioning, and validation |

## 34. Practice exercises

### Exercise 1 — Distinguish four operations

An API has four requirements: **create an order**, **edit the address of an existing order**, **ensure user preferences exist**, and **replace a job's entire configuration**. Choose insert, update-only, upsert, or replace for each requirement. State what happens when the key exists and when it does not.

### Exercise 2 — Reading update results

Given three results:

~~~javascript
{ matchedCount: 0, modifiedCount: 0, upsertedCount: 1 }
{ matchedCount: 1, modifiedCount: 1, upsertedCount: 0 }
{ matchedCount: 1, modifiedCount: 0, upsertedCount: 0 }
~~~

Explain which branch ran in each case. Why is the third result insufficient to conclude the update failed?

### Exercise 3 — Preventing duplicates when creating orders

Two requests both try to create an order with **tenantId=shop-a** and **externalOrderId=web-1001**. Write the unique compound index and `insertOne`. Describe what happens when both requests arrive nearly simultaneously, and how to distinguish a retry duplicate from a different-intent payload.

### Exercise 4 — Upsert with $setOnInsert

Design `customerPreferences` with **tenantId**, **customerId**, **language**, **theme**, **createdAt**, and **updatedAt**. Write `updateOne` with `upsert=true` so `createdAt` is only set on creation. State which unique index is needed and what happens on repeated requests.

### Exercise 5 — Risks of replaceOne

A document has **name**, **phone**, **address**, and **consent**. An old client sends only **name** and **phone** via `replaceOne`. List which fields will be lost and rewrite it with `updateOne`/`$set` to change only name and phone.

### Exercise 6 — Updating a nested object

A document has **shippingAddress.city**, **street**, and **postalCode**. Compare:

~~~javascript
{ $set: { shippingAddress: { city: "Hue" } } }
{ $set: { "shippingAddress.city": "Hue" } }
~~~

Which fields remain intact and which fields can be removed?

### Exercise 7 — Order state transitions

A webhook wants to transition an order **PENDING → PAID**, but the order might already be **CANCELLED**. Why is **upsert: true** the wrong choice? Write the conditional update and describe how to classify `matchedCount=0`.

### Exercise 8 — Concurrent writes and revisions

Two staff members open a profile at revision 5. One changes phone, and the other changes name based on stale data. Design an update checking **revision = 5** and incrementing revision atomically. Explain how to detect conflict and handle it after re-reading.

### Exercise 9 — Counter retries

A job receives event ID **evt-77**, runs **$inc: {dailyCount: 1}**, then times out and retries. Why does upsert not prevent double counting? Propose an inbox/dedup mechanism by event ID before updating the counter, stating required transaction or reconciliation boundaries.

### Exercise 10 — Comparing NoSQL engines

For the goal "create user only if key is absent," write suitable approaches for **MongoDB**, **Redis**, **DynamoDB**, and **Cassandra**. Explain why **INSERT** in Cassandra is not equivalent to **insertOne** in MongoDB.

### Exercise 11 — Versioned read models

A consumer receives order events in version order **7, 9, 8**. Propose how to protect version 9 state from being overwritten by version 8, and how to handle when the read model record does not exist yet. Why does a filter **sourceVersion < incomingVersion** with `upsert=true` not solve every case automatically?

### Exercise 12 — Soft delete and synchronization

A profile is marked **DELETED**, yet an old import job keeps upserting with condition **status=ACTIVE**. Analyze the risk of recreating the record, pick a logical key, and define tombstone/version rules to block stale data.

### Exercise 13 — Bulk import with duplicates

A batch of 1,000 orders contains 20 IDs that already exist. Compare **insertMany ordered=true**, **ordered=false**, and **bulkWrite with upsert** under the goal: original data is immutable history, while metadata may be updated. Explain how to checkpoint, classify errors, and avoid overwriting old transactions.

### Exercise 14 — Protecting tenants

An API lets callers pass **tenantId** in the request body and then modifies a document by `_id`. Point out the risks when using update or upsert. Write a filter using tenant/customer from the authenticated context and current state, and identify cases where creation must be rejected.

### Exercise 15 — Designing around business intent

A colleague suggests replacing all **insertOne**, **updateOne**, and **replaceOne** calls with one auto-upserting **save(record)** helper to "simplify code". Build a table of workflows that could break: order creation, payment, state transition, profile editing, schema updates, event replay, and account deletion. Propose write APIs whose names clearly express intent and protective conditions.

---

**Conclusion:** When writing CRUD on NoSQL, the most important question is not **"which command can write data?"** but **"under what conditions does the business permit creating, updating, or replacing?"**. **Insert** expresses create-new intent and needs unique keys to prevent duplicates; **update** modifies a defined scope of an existing record; **upsert** combines creation and modification but requires logical keys, unique constraints, and retry handling; **replace** can drop fields absent from the replacement. When concurrent writes, duplicate events, multi-tenancy, or state machines are involved, you must add **conditional writes, version/CAS, idempotency, and result verification**. Choosing the right write operation means protecting data semantics, not just making a command succeed.
