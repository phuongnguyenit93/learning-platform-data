# Indexing Sparse Data, NULL, and Missing Fields

## 1. The Problem: An Optional Field Makes Queries Unpredictable

A customer management platform stores multiple profile shapes inside the same collection. Some customers provided an email while others did not; legacy records stored email as `NULL`, whereas newer records omit the field completely when absent.

~~~json
{"customerId":"C01","name":"An","email":"an@example.com"}
{"customerId":"C02","name":"Binh"}
{"customerId":"C03","name":"Chi","email":null}
{"customerId":"C04","name":"Dung","email":""}
{"customerId":"C05","name":"Ha","email":"ha@example.com"}
~~~

The application needs to answer different questions:

1. Which customers **have a valid email**?
2. Which customers **lack the email attribute**?
3. Which customers have an email field whose **value is NULL**?
4. Can email be enforced as **unique whenever provided**?
5. Can an index include only a small subset of customers to cut storage and query costs?

If you treat **missing**, **NULL**, and **empty string** as a single state, queries and unique constraints easily behave unexpectedly. If you create a sparse index assuming it excludes `NULL` values too, user registration can fail with duplicate-key errors. If you query missing-field records using an index holding only present-field records, the system can omit data or perform broad scans.

**Learning goal:** understand the semantics of sparse data, `NULL`, and missing fields; know which index actually contains which records; write accurate queries; choose sparse, partial, or dedicated state/projection models; and verify performance without sacrificing correctness.

## 2. Three Foundational Concepts

### 2.1. What Is Sparse Data?

A dataset is **sparse** on an attribute when only a small fraction of records carry a value for that attribute.

For example, 10 million products where only 200,000 carry **`discountCode`**:

~~~text
Total products                     10,000,000
Products with discountCode            200,000
Products without discountCode       9,800,000

Presence ratio = 200,000 / 10,000,000 = 2%
~~~

If queries only look up products **with `discountCode`**, an index covering only that 2% subset cuts entry count and maintenance overhead relative to a full-collection index. Yet if queries primarily seek **products without `discountCode`**, an index holding only the 2% **does not** provide a direct lookup path for the remaining 98%.

**Sparse does not mean rare value**: a field might exist on 100% of records while only 1% have `status = OPEN`; a **partial index on `status = OPEN`** is still very valuable even though `status` is not sparse.

### 2.2. Missing, NULL, and Actual Values

Distinguish these states:

| State | Illustrative JSON | Possible meaning |
| --- | --- | --- |
| **Missing / absent** | No `email` key | Not provided, not applicable, or legacy data |
| **Explicit NULL** | `"email": null` | Attribute known, currently has no value per contract |
| **Empty string** | `"email": ""` | Zero-length string, not NULL |
| **False** | `"verified": false` | Valid Boolean value |
| **Zero** | `"score": 0` | Valid numeric value |
| **Empty array** | `"tags": []` | Collection with 0 elements |
| **Non-empty value** | `"email": "an@example.com"` | Has a value |

**Missing** and **NULL** may be treated as equivalent by business logic, yet storage engines and indexes do not necessarily treat them identically. Values **`false`**, **`0`**, and `""` must also never be treated as missing merely because some programming languages treat them as *falsy*.

### 2.3. NULL Does Not Have Uniform Meaning Across All NoSQL Systems

In traditional SQL, schemas declare columns upfront and a column value may be `NULL`. In document databases, **a field can be completely absent** from a document. In DynamoDB, an item can omit an attribute or hold an explicit `NULL`-typed attribute. In Cassandra, writing `NULL` to a column typically denotes **deleting that cell value** and creates a tombstone, rather than storing a `NULL` value the way MongoDB stores `BSON Null`. In Elasticsearch, you must examine **whether an indexed value is generated**, not merely whether the key appears in source JSON.

Thus, the right question is always:

> For my exact engine, index type, and version, does this state produce an index entry, and which query finds that entry?

## 3. How Does Sparse Data Affect Indexes?

An index can be pictured as a set of entries:

~~~text
indexKey -> documentId
~~~

For example, an index on `email`:

~~~text
"an@example.com" -> C01
"ha@example.com" -> C05
~~~

What happens to C02, C03, and C04?

- C02 lacks `email`.
- C03 has `email: null`.
- C04 has `email: ""`.

The outcome depends on index type:

1. **Standard index:** may store entries representing missing/`NULL`, depending on the system.
2. **Sparse index:** skips certain records failing field/key presence rules.
3. **Partial/filtered index:** stores only records matching a filter expression.
4. **Index on a dedicated read model:** the application explicitly writes derived records for target states.

A sparse index can be smaller and cheaper to maintain, yet **does not contain every record**. That is both its benefit and its primary limitation.

### 3.1. Queries an Index Should Serve

| Access pattern | Candidate access path |
| --- | --- |
| Exact customer lookup by verified email | Index on normalized email, scoped unique |
| Find customers with non-NULL email | Index on real values / partial by data type |
| Find customers who never provided an email | Explicit state field or projection for missing state |
| Find customers with explicit `email: null` | Specialized query or explicit state field |
| Fetch 50 newest `OPEN` orders | Partial index restricted to `OPEN` |
| List all customers, including missing fields | Full-coverage read path/index |

No single index optimizes all six queries. Choose based on **read frequency, selectivity, write rate, storage cost, and correctness constraints**.

## 4. MongoDB: Missing vs Explicit NULL in Queries

MongoDB distinguishes a **field absent from a BSON document** from a field holding **BSON Null**. Yet certain query syntax intentionally matches both.

Sample data in a separate collection:

~~~javascript
db.customers.insertMany([
  { _id: "C01", name: "An",   email: "an@example.com" },
  { _id: "C02", name: "Binh" },
  { _id: "C03", name: "Chi",  email: null },
  { _id: "C04", name: "Dung", email: "" },
  { _id: "C05", name: "Ha",   email: "ha@example.com" }
]);
~~~

### 4.1. Querying `email` Equal to NULL

~~~javascript
db.customers.find({ email: null });
~~~

On the sample data, this matches **C02 and C03**:

- C02 **lacks** the `email` field.
- C03 **has** the `email` field with value `null`.

**Common pitfall:** `{ email: null }` in MongoDB does not mean "only documents containing the field with BSON Null."

### 4.2. Matching Only Missing Fields

~~~javascript
db.customers.find({
  email: { $exists: false }
});
~~~

On sample data, this returns **C02**. It queries **field presence**, not field contents.

### 4.3. Matching Only Present Fields

~~~javascript
db.customers.find({
  email: { $exists: true }
});
~~~

On sample data, this returns **C01, C03, C04, and C05**. C03's `email` field exists even though its value is `null`; C04's exists even though it is an empty string.

### 4.4. Matching Explicit BSON Null

~~~javascript
db.customers.find({
  email: { $type: "null" }
});
~~~

Or using BSON type code 10:

~~~javascript
db.customers.find({
  email: { $type: 10 }
});
~~~

On sample documents with scalar `email`, this returns **C03**. When a field can hold arrays or nested data, check `$type` semantics on array elements; never extrapolate "scalar null only" to arbitrary shapes without testing.

### 4.5. Non-Null Does Not Mean Valid Email

~~~javascript
db.customers.find({
  email: { $ne: null }
});
~~~

This matches fields whose values are not null under MongoDB semantics, yet still includes **`email = ""`**, wrong-type values, or malformed email strings. **Non-NULL** is a technical check; **valid email** is a domain rule.

If the application requires emails to be normalized strings, validators and domain validation should enforce valid values before indexing.

### 4.6. Result Matrix on Sample Data

| MongoDB Query | C01 | C02 (missing) | C03 (null) | C04 ("") | C05 |
| --- | --- | --- | --- | --- | --- |
| `{ email: null }` | No | Yes | Yes | No | No |
| `{ email: { $exists: false } }` | No | Yes | No | No | No |
| `{ email: { $exists: true } }` | Yes | No | Yes | Yes | Yes |
| `{ email: { $type: "null" } }` | No | No | Yes | No | No |
| `{ email: "an@example.com" }` | Yes | No | No | No | No |

This table uses **scalar `email`** in the sample dataset. Operators with nested fields, arrays, regex, collations, or mixed BSON types introduce additional edge cases to test.

## 5. What Does a MongoDB Sparse Index Actually Contain?

Create a single-field sparse index:

~~~javascript
db.customers.createIndex(
  { email: 1 },
  { sparse: true, name: "email_sparse_idx" }
);
~~~

In MongoDB, a single-field sparse index **includes only documents containing that field**, even when the field value is **`null`**; it skips documents that completely lack the field.

Therefore, on the sample above:

| Document | email | Entry in `email` sparse index? |
| --- | --- | --- |
| C01 | `"an@example.com"` | Yes |
| C02 | Missing | **No** |
| C03 | `null` | **Yes** |
| C04 | `""` | **Yes** |
| C05 | `"ha@example.com"` | Yes |

Crucial distinction:

> **Sparse is NOT a "NOT NULL index" in MongoDB.**

A standard single-field index in MongoDB creates entries for missing-field documents too, whereas a sparse index omits them. Still, **index keys for missing and explicit null do not inherently distinguish those two states in the index key alone**; the planner may need to inspect base documents to verify presence.

### 5.1. Why Can a Sparse Index Return Incomplete Results?

Consider:

~~~javascript
db.customers.find().sort({ email: 1 });
~~~

This requests **all customers**, including C02 without an email. Scanning only the sparse `email` index would omit C02. Consequently, MongoDB's query planner normally **refuses to pick a sparse index when doing so would return an incomplete result set**.

If a developer forces it with **`hint()`**, they can get **incomplete results**:

~~~javascript
db.customers
  .find({})
  .sort({ email: 1 })
  .hint("email_sparse_idx");
~~~

Never force `hint()` to "optimize performance" without proving the index covers the full required result set. With sparse/partial indexes, **result completeness overrides execution speed**.

### 5.2. Queries Better Suited to a Sparse Index

Finding customers who have an `email` field:

~~~javascript
db.customers.find({
  email: { $exists: true }
});
~~~

`$exists: true` matches the document set included in the sparse index. Depending on projection, index, and optimizer, it may still fetch base documents; never assume a sparse index query is automatically a covered query.

Conversely:

~~~javascript
db.customers.find({
  email: { $exists: false }
});
~~~

cannot be answered simply by scanning the sparse `email` index, because the target documents **have no entries in it**.

### 5.3. Compound Sparse Indexes Have Special Rules

A compound index:

~~~javascript
db.customers.createIndex(
  { tenantId: 1, email: 1 },
  { sparse: true }
);
~~~

**Never assume** that every document lacking `email` is omitted from this compound index. In MongoDB, inclusion rules for a **compound sparse index** depend on component index types and are not as simple as a **single-field** sparse index. With standard ascending/descending keys, a document having at least one of the indexed fields can still be included in the index.

If `tenantId` is present on every document, adding **`sparse: true`** to `(tenantId, email)` may **fail to exclude documents lacking `email`** as intended. When you need to index only documents having `email`, use an explicit **`partialFilterExpression`**.

## 6. MongoDB Unique Sparse Indexes: Missing Fields Differ From NULL

Suppose a business rule requires:

> Email must be unique when provided, though many users have not entered an email yet.

One option:

~~~javascript
db.users.createIndex(
  { email: 1 },
  {
    unique: true,
    sparse: true,
    name: "email_unique_sparse"
  }
);
~~~

With a **single-field unique + sparse** index:

- **Multiple documents missing `email`** can coexist, because they produce no index entries.
- Two documents cannot share the same indexed email string.
- **Explicit `null` IS indexed**, so in a single-field unique sparse index at most **one document can have `email: null`**.
- Empty string **`""`** is an indexed value; two documents with `""` trigger a duplicate-key error.

### 6.1. User Insertion Scenario

Suppose the index is created on a clean collection:

~~~javascript
db.users.insertOne({ _id: "U01", name: "An" });
db.users.insertOne({ _id: "U02", name: "Binh" });
// Both users lacking email succeed.

db.users.insertOne({ _id: "U03", email: null });
// One explicit null is indexed.

db.users.insertOne({ _id: "U04", email: null });
// Rejected due to duplicate key.
~~~

If existing data already contains duplicates within the index scope, **building the unique index** fails too. Audit and clean legacy data before enforcing the constraint.

### 6.2. Normalize Emails Before Enforcing Uniqueness

A technical unique index does not enforce semantic equivalence:

~~~text
An@Example.com
an@example.com
 an@example.com 
~~~

Depending on domain rules and email standards, these may need to be treated as equivalent. Never blindly lowercase every character of every address if contracts forbid it; define explicit normalization rules covering whitespace, Unicode, and collation per policy.

In multi-tenant systems, uniqueness is often **per tenant**, not global:

~~~text
(tenantId, normalizedEmail) unique
~~~

Verify uniqueness enforcement across shards/partitions under your exact database design.

## 7. MongoDB Partial Indexes: Filter by What You Actually Need

When you want to index only documents matching a specific condition, a **partial index** is generally far more expressive than a sparse index.

For example, indexing only string emails:

~~~javascript
db.users.createIndex(
  { email: 1 },
  {
    name: "email_string_only",
    partialFilterExpression: {
      email: { $type: "string" }
    }
  }
);
~~~

This index skips documents missing `email` or having `email: null`, since neither satisfies **`$type: "string"`**. Note that **`email = ""`** is still a string; excluding empty strings requires input rules or additional supported filter predicates.

### 7.1. Unique Partial Index by Data Type

To enforce uniqueness across string emails:

~~~javascript
db.users.createIndex(
  { tenantId: 1, email: 1 },
  {
    unique: true,
    name: "unique_tenant_email_string",
    partialFilterExpression: {
      email: { $type: "string" }
    }
  }
);
~~~

Key facts:

1. Uniqueness applies only to **documents matching the partial filter**.
2. Documents missing `email` or holding `null` are excluded from this index.
3. A document with a numeric/object `email` is also excluded—which **must not be permitted** if the app mandates strings.
4. Pair with schema validators and domain validation to block wrong types.
5. Before deploying on sharded collections, check unique-constraint, shard-key, and MongoDB-version rules.

Never use a partial index as a substitute for **"email must be valid and belong to the right tenant."** The index enforces uniqueness within its declared scope; it cannot verify email ownership.

### 7.2. Partial Index by Business Status

Suppose only 3% of orders are `OPEN`, while 97% are `CLOSED`. An API frequently fetches a tenant's 50 newest `OPEN` orders.

~~~javascript
db.orders.createIndex(
  { tenantId: 1, updatedAt: -1, orderId: 1 },
  {
    name: "open_orders_by_tenant",
    partialFilterExpression: {
      status: "OPEN"
    }
  }
);
~~~

Query:

~~~javascript
db.orders
  .find({
    tenantId: "T01",
    status: "OPEN"
  })
  .sort({
    updatedAt: -1,
    orderId: 1
  })
  .limit(50);
~~~

When the index matches and the optimizer selects it, the index stores only `OPEN` orders within the filter rather than all historical `CLOSED` orders.

### 7.3. Queries Must Imply the Partial Index Filter

A partial index **does not** automatically serve every query touching `tenantId`.

Example:

~~~javascript
db.orders.find({ tenantId: "T01" });
~~~

This query needs both `OPEN` and `CLOSED`. Using the `OPEN` partial index alone would omit `CLOSED` orders, so the planner will not use it for complete reads.

Similarly:

~~~javascript
db.orders.find({
  tenantId: "T01",
  status: { $ne: "CLOSED" }
});
~~~

When records can have `PENDING`, `CANCELLED`, or missing `status`, "not `CLOSED`" **does not equal "`OPEN`"**. Never assume this query will use the `status = OPEN` partial index.

Core rule:

> Query predicates must **guarantee** that all matching results lie inside the document set covered by the partial index; otherwise, using the index risks missing records.

### 7.4. How Does Sparse Differ From Partial?

| Property | MongoDB sparse index | MongoDB partial index |
| --- | --- | --- |
| Primary criterion | Field/index-key presence per sparse rules | Document matches filter expression |
| Single-field explicit `null` | Indexed when field is present | Depends on filter |
| Filtering by `status=OPEN` | Cannot filter arbitrarily on values | Supports `status: "OPEN"` |
| Indexing only string emails | Single-field sparse is insufficient | Supports `$type: "string"` |
| Query planner | Skipped if results would be incomplete | Skipped if query does not imply filter |
| Unique constraint | Applies only to present entries | Applies only to filter-matching docs |

Partial indexes express **domain intent much more clearly**, though not every operator combination is supported in `partialFilterExpression`. Stick to operators supported by your MongoDB version and verify plans.

## 8. Querying Missing Values Is Usually Harder Than Querying Present Values

An index storing **present** values easily answers:

~~~text
email = "an@example.com"
status = "OPEN"
discountCode = "NEWUSER"
~~~

Yet the request:

~~~text
Fetch all documents where email does not exist
~~~

seeks records that **have no entry in that index**.

### 8.1. Why Scanning a Sparse Index Cannot Find Missing Fields

Suppose:

~~~text
Collection:
  C01 email present
  C02 email missing
  C03 email missing
  C04 email present

Sparse index:
  email(C01)
  email(C04)
~~~

From the sparse index alone, there is no record of C02 or C03; the index covers **only the present subset**. Finding the complement requires another access structure or scanning the collection.

### 8.2. Turn the Problem Into an Indexed State

If "customers who have not entered an email" powers a hot operational screen, consider storing an **explicit state**:

~~~json
{
  "customerId": "C02",
  "emailState": "NOT_PROVIDED"
}
~~~

For customers with an email:

~~~json
{
  "customerId": "C01",
  "email": "an@example.com",
  "emailState": "VERIFIED"
}
~~~

Index `emailState`:

~~~javascript
db.customers.createIndex(
  { tenantId: 1, emailState: 1, updatedAt: -1 }
);
~~~

Query:

~~~javascript
db.customers
  .find({
    tenantId: "T01",
    emailState: "NOT_PROVIDED"
  })
  .sort({ updatedAt: -1 })
  .limit(50);
~~~

In return, the system must keep **`emailState` synchronized with `email`** across every write path and migration. If `email` changes while `emailState` is forgotten, the index stays technically valid yet business-wrong.

### 8.3. When Is an Explicit State Better Than Checking Field Absence?

An explicit state field pays off when:

- Operational screens frequently filter "missing / verified / rejected."
- The domain must distinguish "not applicable" from "not collected yet."
- Missing-field queries carry high volume or strict latency SLAs.
- Multiple services write data and already synchronize state transitions.
- Time-ordered pagination or prioritized queues over missing items are needed.

If you only run an occasional data-quality audit, a controlled scan or batch job may be wiser than maintaining extra fields and indexes forever.

## 9. DynamoDB: Sparse Global Secondary Indexes by Omitting Key Attributes

In DynamoDB, a **Global Secondary Index (GSI)** defines its own key schema. If an item **lacks** the GSI's partition key attribute—or lacks the sort key when the GSI requires both—that item **has no entry in the GSI**.

This creates a sparse index **through data modeling**, distinct from MongoDB's `sparse: true` option.

### 9.1. Example: Indexing Only Orders Needing Review

Base table:

~~~text
Table: Orders
PK = TENANT#T01
SK = ORDER#O1001
~~~

Order needing review:

~~~json
{
  "PK": "TENANT#T01",
  "SK": "ORDER#O1001",
  "orderId": "O1001",
  "reviewState": "NEEDS_REVIEW",
  "GSI1PK": "REVIEW#T01",
  "GSI1SK": "2026-11-14T08:30:00.000Z#O1001"
}
~~~

Approved order:

~~~json
{
  "PK": "TENANT#T01",
  "SK": "ORDER#O1002",
  "orderId": "O1002",
  "reviewState": "APPROVED"
}
~~~

Suppose `GSI1` is defined with:

~~~text
GSI1 partition key = GSI1PK (String)
GSI1 sort key      = GSI1SK (String)
~~~

Only O1001 has valid `GSI1PK` and `GSI1SK`, so only it enters `GSI1`. O1002 omits both attributes and stays out of `GSI1`.

When the API fetches T01's orders needing review:

~~~text
Query GSI1 where GSI1PK = REVIEW#T01
order by GSI1SK
~~~

This read path touches only `NEEDS_REVIEW` items rather than scanning all `Orders`.

### 9.2. Never Use DynamoDB NULL as a GSI Key

DynamoDB distinguishes:

- An attribute **absent** from the item.
- An attribute of explicit **`NULL`** type.
- An attribute of valid string, number, or binary key type.

Index key attributes must satisfy DynamoDB key-schema type rules; **`NULL` is not a valid index key type**. To exclude an item from a GSI, **omit/remove the GSI key attributes completely**, rather than setting them to `NULL` or empty strings.

### 9.3. State Transitions Must Update GSI Keys

When O1001 is approved:

~~~text
Before:
  reviewState = NEEDS_REVIEW
  GSI1PK = REVIEW#T01
  GSI1SK = ...

After:
  reviewState = APPROVED
  GSI1PK is REMOVED
  GSI1SK is REMOVED
~~~

The base item updates `reviewState` and deletes the derived key attributes via conditional writes. As the base-table update propagates to the GSI, the old index entry is removed.

**GSIs are eventually consistent**: briefly after approval, a GSI Query may still return the newly approved item. When approval decisions carry real consequences, never trust an unconverged GSI alone; verify against the authoritative source before committing.

### 9.4. `attribute_exists` and `attribute_not_exists`

In DynamoDB expressions:

~~~text
attribute_exists(email)
attribute_not_exists(email)
~~~

check attribute presence under DynamoDB semantics. An attribute holding an explicit **`NULL`** value is still considered **present**.

Notes:

- In `Query`, `KeyConditionExpression` still requires valid equality on the **partition key** and optional sort key predicates.
- **`FilterExpression`** evaluates after DynamoDB reads items along the access path; it does not turn unkeyed filters into efficient index seeks.
- You cannot use `attribute_not_exists` on an optional attribute to substitute for designing a GSI or dedicated table when querying missing values is a hot access pattern.

### 9.5. Distinguishing Sparse GSIs From Projected Attributes

**Index key attributes** determine whether an item appears in the GSI. **Projection** determines which extra attributes are copied into the GSI. Not projecting a regular attribute **does not exclude the item from the GSI**.

For instance, `GSI1` projecting only `orderId` and `reviewState` still holds every item with valid `GSI1PK/GSI1SK`; lacking another attribute affects only returned fields, without making the index sparse on that unprojected field.

## 10. Cassandra: NULL Typically Means Value Deletion

Cassandra is a wide-column database whose **NULL semantics differ sharply from MongoDB documents**. On non-primary-key columns, writing `NULL` in CQL typically means **deleting the corresponding cell/column**, creating a tombstone. Leaving a column unset vs writing explicit `NULL` are not equivalent.

Suppose a table:

~~~sql
CREATE TABLE profiles_by_id (
    tenant_id text,
    profile_id text,
    display_name text,
    nickname text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), profile_id)
);
~~~

Updating a nickname:

~~~sql
UPDATE profiles_by_id
SET nickname = 'AnN'
WHERE tenant_id = 'T01'
  AND profile_id = 'P01';
~~~

Deleting a nickname:

~~~sql
UPDATE profiles_by_id
SET nickname = null
WHERE tenant_id = 'T01'
  AND profile_id = 'P01';
~~~

In Cassandra, setting `null` deletes the `nickname` value rather than storing a `BSON Null` distinguishable from missing via a generic index. Depending on driver and prepared statements, **`UNSET`** means "do not write this column," distinct from explicit `null`.

### 10.1. Never Use NULL in Primary Keys

Primary key components identify partitions/rows and cannot be `NULL`. You cannot put `NULL` in a primary key to form a "group of rows missing nicknames" the way someone might reason from JSON.

### 10.2. Querying Missing Columns Is Not a Natural Access Pattern

Cassandra tables primarily serve lookups by partition/clustering keys. Querying "all profiles missing a nickname" across millions of partitions is not naturally an efficient indexed query.

Instead of assuming a generic relational `IS NULL` predicate works, model explicit read paths:

~~~text
profiles_by_id:
    (tenantId, profileId) -> primary profile

profiles_by_review_state:
    (tenantId, state, bucket) -> profileId, updatedAt
~~~

Values like **`NO_NICKNAME`** or **`PROFILE_INCOMPLETE`** are **valid non-NULL strings** stored in a dedicated access path.

### 10.3. Tombstones and Query Cost

Writing `null` to many columns, deleting records, or using TTLs creates tombstones. Tombstone accumulation degrades reads, compaction, and repairs depending on topology and workload. Never treat "writing `NULL` for every optional attribute" as a free way to keep schemas uniform.

Secondary indexes or Storage-Attached Indexes (SAI) support specific predicate scopes depending on Cassandra version. Check column types, operators, and query plans; never assume an index handles missing/`null` queries like MongoDB.

## 11. Elasticsearch/OpenSearch: `exists` Checks Indexed Values

In Elasticsearch, the **`exists`** Query DSL operator matches documents that have an **indexed value** for a field, not merely whether the key appears in source JSON.

Example:

~~~json
{"docId":"D1","nickname":"An"}
{"docId":"D2"}
{"docId":"D3","nickname":null}
{"docId":"D4","nickname":[]}
{"docId":"D5","nickname":""}
{"docId":"D6","nickname":[null,"Binh"]}
~~~

With standard mappings and no `null_value` setting, typical behavior is:

| Document | JSON field | Has an indexed value for `nickname`? |
| --- | --- | --- |
| D1 | `"An"` | Yes |
| D2 | Missing | No |
| D3 | `null` | No |
| D4 | `[]` | No |
| D5 | `""` | **Yes** |
| D6 | `[null, "Binh"]` | **Yes** |

A critical difference from MongoDB: **explicit `null` in `_source` normally produces no indexed value**, so `exists` treats it as "no searchable value."

### 11.1. `exists` Query

~~~json
GET profiles/_search
{
  "query": {
    "exists": {
      "field": "nickname"
    }
  }
}
~~~

This matches documents with an indexed value for `nickname`.

### 11.2. Querying Absence of Indexed Values

~~~json
GET profiles/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "nickname"
          }
        }
      ]
    }
  }
}
~~~

This returns the set **lacking an indexed value**, which can combine missing fields, explicit `null`, empty arrays, and values skipped during indexing. **Never equate this directly with "field does not exist in `_source`."**

### 11.3. Why Can JSON Have the Key While `exists` Returns False?

Beyond `null` or empty arrays, a field can lack an indexed value due to:

- Mapping configured with `index: false` and no doc values as applicable.
- Strings exceeding **`ignore_above`** and skipped from indexing.
- Malformed values skipped when **`ignore_malformed`** is enabled.
- Other mapping/field-type indexing rules.

Therefore, debugging "the field is in the document but queries miss it" requires inspecting **mapping, indexing status, and `_source`**, not just raw JSON.

### 11.4. `null_value` Mapping

To turn **explicit `null`** into a searchable indexed token, Elasticsearch provides **`null_value`** on suitable field types.

~~~json
PUT profiles_null_index
{
  "mappings": {
    "properties": {
      "nickname": {
        "type": "keyword",
        "null_value": "__NULL_SENTINEL__"
      }
    }
  }
}
~~~

Write:

~~~json
POST profiles_null_index/_doc/D3
{
  "nickname": null
}
~~~

Query:

~~~json
GET profiles_null_index/_search
{
  "query": {
    "term": {
      "nickname": "__NULL_SENTINEL__"
    }
  }
}
~~~

Semantics:

- Explicit `null` is **substituted by the sentinel at index time**.
- **`_source` still retains `null`**; `null_value` never mutates the source payload.
- **Missing fields** do not receive the sentinel automatically.
- Empty arrays are not replaced the way explicit scalar `null` is.
- The sentinel must match the field mapping's data type.

If real user input could ever contain **`__NULL_SENTINEL__`**, term queries will conflate real data with `null`. Pick a collision-free sentinel convention or use a **separate state field** to distinguish cleanly.

### 11.5. Search Schema Is Not Storage Schema

A document can carry `nickname` in `_source` while the mapping leaves it unindexed. Searchability is governed by **the search mapping**, not merely the app sending JSON.

In multi-projection pipelines, the source DB and Elasticsearch can interpret missing/`null` differently. Indexers/mappers must define conversions explicitly rather than forwarding raw source documents assuming MongoDB-like semantics.

## 12. Redis: Missing Keys, Missing Hash Fields, and Application-Encoded Nulls

Key–value Redis has no built-in secondary index across arbitrary JSON fields like a document database.

Two distinct operations:

~~~redis
EXISTS profile:T01:P01
~~~

and:

~~~redis
HEXISTS profile:T01:P01 nickname
~~~

- **`EXISTS`** checks whether a Redis key exists.
- **`HEXISTS`** checks whether field `nickname` exists inside that hash.

Example:

~~~redis
HSET profile:T01:P01 name "An" nickname "AnN"
HEXISTS profile:T01:P01 nickname
HDEL profile:T01:P01 nickname
HEXISTS profile:T01:P01 nickname
~~~

In a hash, a field holding `""` differs from a field removed with `HDEL`. Redis hash fields have no native `BSON Null` type; if the app needs explicit `null`, encode it per contract (such as an explicit state field) instead of storing the string `"null"` and pretending it behaves like MongoDB `null`.

**`SCAN`** iterates keys for maintenance yet does not create an index for "missing nickname" across millions of profiles. For frequent queries, maintain a dedicated Set/Sorted Set or state-keyed read model kept in sync on mutations.

## 13. Designing Indexes for Optional Fields: Decide From Queries

Suppose 5 million orders have **`assignedAgentId`** populated on only 8% of assigned orders.

Queries:

~~~text
Q1. Find orders assigned to agent A17.
Q2. Find all unassigned orders.
Q3. Fetch the 20 most urgent unassigned orders.
Q4. Count orders lacking assignedAgentId per tenant.
~~~

### 13.1. Q1: Indexing Present Values

When the engine supports sparse/partial indexes and the assigned subset is small, index:

~~~text
(tenantId, assignedAgentId, updatedAt)
~~~

indexing only records with a valid `assignedAgentId`. High-selectivity per-agent lookups are served well.

### 13.2. Q2: Missing Is a Business Group Requiring Its Own Read Path

If querying unassigned orders is frequent, store:

~~~text
assignmentState = UNASSIGNED | ASSIGNED
~~~

and index:

~~~text
(tenantId, assignmentState, createdAt)
~~~

or maintain a read model holding only **`UNASSIGNED`** orders. This serves Q2 directly.

### 13.3. Q3: Priority Ordering Needed

If operators frequently pull the 20 most urgent `UNASSIGNED` orders, design:

~~~text
group = (tenantId, assignmentState=UNASSIGNED)
order = (priority DESC, createdAt ASC, orderId)
~~~

A partial index on `UNASSIGNED` stays much smaller than indexing every order. However, when an order moves from `UNASSIGNED` to `ASSIGNED`, the entry must be **removed** from the partial index or read model, and queries must tolerate projection lag in eventually consistent systems.

### 13.4. Q4: Counting Missing Records

Counting unassigned orders per tenant can read directly from the state index; at heavy analytics scale, an aggregate counter or warehouse read model fits better than scanning.

Derived counters must handle idempotent updates; if users need an exact live count for critical decisions, never rely on an eventually consistent counter blindly.

## 14. Choosing Sparse, Partial, or Explicit State?

| Criterion | Sparse index | Partial index | Explicit state field / full index | Dedicated read model |
| --- | --- | --- | --- | --- |
| Rare present field | Good where supported | Good | Possible | Possible |
| Must exclude explicit `null` | Not by default | Depends on filter | Can express explicitly | Possible |
| Must filter by `status=OPEN` | Insufficient if checking field presence only | Very well suited | Well suited | Well suited |
| Frequent missing queries | Provides no entries for missing | Only if expressible in filter | **Well suited** | **Well suited** |
| Queries across multiple access patterns | Limited by index keys | Limited by filter/keys | Depends on indexes | Multiple tailored views |
| Maintenance on state transitions | Yes | Yes | Index updates | Sync with source data |
| Multi-system consistency | Same DB per engine semantics | Same DB per engine semantics | Same DB if atomic | Must manage convergence/lag |

### 14.1. Never Turn NULL Into a Sentinel Without Explicit Semantics

A convention like:

~~~text
email = "__MISSING__"
~~~

lets missing states enter an index, yet introduces hazards:

- Collisions with real input.
- Readers mistaking the sentinel for a valid email.
- Unique constraints rejecting every customer lacking an email as duplicates.
- APIs accidentally leaking the sentinel externally.
- Legacy records missing the field still lacking the sentinel.

An explicit **`emailState`** field is usually far clearer than overloading the email value domain with sentinels. If a sentinel is unavoidable, enforce strict encoding, validators, API mapping, and versioning.

### 14.2. Booleans Can Be Too Coarse

~~~text
hasEmail = true / false
~~~

cannot distinguish:

~~~text
NOT_PROVIDED
PROVIDED_UNVERIFIED
VERIFIED
BOUNCED
REMOVED_BY_USER
NOT_APPLICABLE
~~~

When workflows depend on those distinctions, a Boolean leads to flawed assumptions. State models should reflect **real workflows** without inventing unused enum bloat.

## 15. Unique Constraints, Normalization, and Write Contention

### 15.1. "Unique When Present" Needs a Detailed Contract

Example:

> Within each tenant, no two users may share the same verified email.

Answer:

1. Are only **VERIFIED** emails unique, or unverified entered emails too?
2. Is uniqueness **per tenant** or global?
3. Is comparison case-insensitive?
4. May `NULL` and missing appear multiple times?
5. When a user removes an email, is the old index entry cleared properly?
6. If two concurrent requests claim the same email, who wins?

A partial unique index helps within one database, provided its filter, keys, collation, and distributed scope match the invariant.

### 15.2. Race Conditions From Check-Then-Write

~~~text
Request A: find(email="an@example.com") -> not found
Request B: find(email="an@example.com") -> not found
Request A: insert -> succeeds
Request B: insert -> succeeds without an atomic unique constraint
~~~

**Application-level check-then-insert fails** under concurrency. Use atomic unique indexes, conditional writes, or transactions with proper concurrency guarantees.

In DynamoDB, when uniqueness does not match the base table's partition/sort key, use a **reservation item** or transaction to guard the unique key. An eventually consistent GSI cannot prove "not found" safely for claiming unique usernames/emails.

### 15.3. Is an Empty String an Email?

If a form submits:

~~~json
{"email":""}
~~~

while the app interprets that as "no email provided," **normalize at the input boundary** per contract—for instance, omit the field or set `NOT_PROVIDED`. Allowing `""` straight into a unique index rejects every subsequent profile with a duplicate-key error on `""`.

Never blindly convert `false`, `0`, or `[]` into missing; they are valid business values.

## 16. Impact on Performance and the Query Planner

A sparse/filtered index can reduce:

- Index entry count.
- Disk footprint.
- Write/maintenance overhead for non-participating documents.
- Entries scanned when querying the small subset.

Yet it can increase:

- Data-model and application-rule complexity.
- Transition cost as records enter/exit partial index filters.
- Risk of incomplete-index usage or bad hints.
- Need for a separate read model for missing items.
- Reconciliation overhead when async projections sync.

### 16.1. Selectivity and Query Frequency

Suppose:

~~~text
10,000,000 documents
200,000 documents with discountCode (2%)
9,800,000 documents without discountCode (98%)
~~~

If 90% of queries ask **`discountCode = "NEWUSER"`**, an index on the 2% subset helps.

If 90% of queries ask **missing `discountCode`**, a sparse index on `discountCode` is **not** a direct access path. Indexing an explicit missing state or evaluating a full/aggregate model fits better.

Never judge solely by sparsity: inspect **value distribution inside the 2%**. If 99% of populated codes are `"NEWUSER"`, equality on that code is still unselective within the indexed subset.

### 16.2. Execution Plans Beat Guesswork

In MongoDB, run:

~~~javascript
db.customers
  .find({ email: { $exists: true } })
  .explain("executionStats");
~~~

Signals to inspect:

- Which index was chosen.
- **`IXSCAN`** vs **`COLLSCAN`**.
- Whether a `FETCH` stage inspects base documents.
- **`totalKeysExamined`**, **`totalDocsExamined`**.
- **`nReturned`** and execution latency on representative data.

Never assume `IXSCAN` always beats `COLLSCAN`; when a query returns most of a collection, a sequential scan can win. Nor should a fast query on a few hundred test docs pass for proof at millions of records.

### 16.3. Result Completeness Precedes Optimization

A planner may reject a sparse/partial index because it **omits records that the query might legitimately return**. Never force a hint just to get an `IXSCAN` while silently dropping customers from results.

Correctness tests must cross-check returned IDs against an authoritative scan over test data containing **missing, `null`, empty strings, `false`, `0`, arrays, and legacy shapes**, not merely measure speed.

## 17. Schema Evolution and Legacy Data

Schemas evolve over time:

~~~text
V1: always writes email = null when absent
V2: omits email completely when absent
V3: writes emailState = NOT_PROVIDED / VERIFIED
~~~

If all three versions coexist in a collection:

- **`{email: null}`** and **missing `email`** differ in certain queries.
- A MongoDB single-field sparse index still indexes V1 `null` records.
- A partial index on **string `email`** excludes both V1 `null` and V2 missing.
- Queries on **`emailState`** miss un-backfilled V1/V2 records.

Never switch writers to V3 and assume queries on `emailState` cover every record immediately.

### 17.1. Expand – Migrate – Contract

A safe workflow:

1. **Expand:** readers understand V1/V2/V3, defining "unprovided" consistently across formats.
2. **Introduce state:** new writers populate `emailState` explicitly.
3. **Backfill:** compute `emailState` for legacy documents safely.
4. **Build index:** create indexes for new access patterns; resolve duplicates before adding `unique`.
5. **Compare:** reconcile counts and IDs between old and new queries.
6. **Cutover:** switch APIs to the new query once verified.
7. **Contract:** retire legacy formats under appropriate retention/backup rules.

### 17.2. Backfills Must Never Overwrite Newer Mutations

~~~text
T0: backfill reads user U01, email missing, version 5
T1: user submits a new email, version 6
T2: backfill writes emailState=NOT_PROVIDED from version-5 snapshot
~~~

Blind updates corrupt state. Use **version-guarded conditional writes / CAS** or re-read before writing, with safe conflict retries.

### 17.3. Eventual Projections Can Lag

If `emailState` lives in the source DB while search/GSI/read models update asynchronously, a user who just added an email may briefly remain in the "not provided" list until convergence.

If that list merely prompts profile completion, brief lag is harmless. If it gates security or permissions, check the authoritative source at decision time.

## 18. Nested Documents and Arrays

### 18.1. Missing Along Nested Paths

Two documents:

~~~json
{"profile":{"contact":{"email":"an@example.com"}}}
{"profile":{"contact":{}}}
~~~

Querying **`profile.contact.email`** depends on parent objects existing too. If `profile` or `contact` is absent, the nested path yields no value to index.

In MongoDB:

~~~javascript
db.users.find({
  "profile.contact.email": { $exists: false }
});
~~~

This matches documents missing `email`, missing `contact`, or missing `profile`. If business logic wants "`profile` exists, `contact` exists, but `email` is missing," add predicates or an explicit state to distinguish them.

### 18.2. Empty Arrays Differ From Arrays Containing Null

~~~json
{"tags":[]}
{"tags":[null]}
{"tags":["nosql"]}
~~~

In MongoDB, **`tags`** is present in all three documents, yet multikey indexes and array operators follow specific element semantics. In Elasticsearch, empty arrays produce no indexed values, whereas arrays with one real value do.

Never apply a **scalar `email`** truth table directly to arrays; write dedicated tests for empty arrays, `[null]`, nested arrays, and mixed element types.

### 18.3. Multiple Optional Fields in a Compound Index

Suppose:

~~~text
(tenantId, region, nickname, createdAt)
~~~

If both `region` and `nickname` are optional, verify:

- How key order affects prefix queries.
- Whether documents missing one component enter the index.
- Which tuple uniqueness applies to.
- Whether sorting by `createdAt` works when `nickname` is omitted.
- Whether the index covers every record expected by queries.

Avoid piling many optional fields into one wide compound index expecting every access pattern to perform well.

## 19. Operations: Small Indexes Can Still Cause Big Failures

### 19.1. Wrong-Type Data

If `email` can hold a number:

~~~json
{"email":12345}
~~~

a partial unique index filtering only strings will **not catch duplicates** among wrong-type records. Enforce schema validators or strict application validation. An index protects only the subset it covers.

### 19.2. Deletes/TTLs and Derived States

When a user deletes their email:

- Remove/update the source field per contract.
- Update `emailState`.
- Remove entries from indexes or GSIs.
- Update read models/analytics if present.
- Prevent delayed old events from re-inserting the deleted email.

In Cassandra, deleting a column creates tombstones; in DynamoDB, GSIs lag asynchronously; in Elasticsearch, deletes wait on refreshes. Deleting at the source does not instantly erase every derived copy.

### 19.3. Privacy: Missing in API Output Does Not Prove Physical Erasure

An API returning a document without `email` does not prove `email` is absent from search indexes, caches, logs, or backups. Conversely, missing search hits may stem from unindexed mappings rather than removal from `_source`.

For personal data deletion compliance, track every copy and retention policy explicitly; never use **`$exists: false`** or **`must_not exists`** as proof of system-wide physical erasure.

### 19.4. Online Index Builds and Mutations

Building unique/partial indexes over large datasets requires:

- Verifying existing data satisfies constraints.
- Measuring build cost, I/O, write amplification, and latency impact.
- Scheduling safe migration windows.
- Monitoring builds and post-cutover query plans.
- Maintaining rollback plans and legacy duplicate remediation.

Never delete duplicate records blindly just to "make the index build finish faster" without knowing which record is authoritative.

## 20. Process for Designing Indexes on Sparse Data

### Step 1 — Define Business Semantics Precisely

Ask:

~~~text
What does missing mean?
What does explicit NULL mean?
Is "" valid?
Are false and 0 valid values?
How does [] differ from an absent field?
Which operations transition these states?
~~~

If you cannot answer these, do not pick a sparse index yet.

### Step 2 — List Access Patterns

Write them explicitly:

~~~text
Q1: find customer by email
Q2: list customers without email per tenant
Q3: fetch OPEN tickets ordered by updatedAt DESC
Q4: count profiles missing email daily
~~~

Document frequencies, data sizes, latency targets, and returned counts.

### Step 3 — Measure Data Distributions

Compute:

- Missing rate.
- Explicit `null` rate.
- Empty string/array rate.
- Distribution of valid values.
- Wrong-type or legacy record rate.
- Mutation rate moving records into/out of the index.

### Step 4 — Choose Access Paths

- Querying rare present fields: consider sparse or partial indexes.
- Querying well-defined status subsets: partial index by status.
- Querying missing frequently: store explicit state and index it, or build a read model.
- Unique when present: unique partial/sparse index with exact null/missing semantics.
- Rare ad-hoc audits: controlled scan or analytics.

### Step 5 — Design Schema and Constraints

Pick standard data types, validators, nullability policies, tenant scoping, normalization, and concurrency controls. For GSIs/denormalization, define the authoritative source and sync mechanics.

### Step 6 — Test Result Completeness

Build test fixtures containing:

~~~text
missing, explicit NULL, empty string,
false, zero, empty array, array containing NULL,
real values, wrong-type fields, legacy records
~~~

Compare returned IDs against expected sets; never force a sparse index via hints when documents are omitted.

### Step 7 — Measure Query Plans, Cost, and Lag

Inspect execution plans, keys/docs examined, I/O, index size, update overhead, and GSI/search lag. Test p95/p99 under concurrent writes rather than benchmarking one tiny query.

### Step 8 — Execute Safe Migrations

Make readers handle old and new formats, backfill with conditional writes, build indexes, switch traffic, and only then retire legacy logic.

### Step 9 — Monitor Post-Deploy

Track schema drift, duplicate-key errors, partial-index selectivity, data mismatches, and projection lag. Run reconciliation jobs if derived views can drift.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming missing and `null` are always identical | Missing or extra documents in queries | Verify semantics per engine |
| Treating `""` as `null` | Broken unique constraints or filters | Normalize inputs intentionally |
| Treating `false`/`0` as missing | Drops valid data | Separate value from absence |
| Thinking MongoDB `{f: null}` matches only explicit `null` | Also matches missing fields | Use `$type` or explicit predicates |
| Thinking MongoDB sparse skips `null` | Unique sparse fails on second `null` | Remember single-field sparse indexes explicit `null` |
| Forcing `hint` onto an incomplete sparse index | Incomplete query results | Let the planner verify completeness |
| Assuming compound sparse requires "all fields present" | Index larger than expected | Check compound sparse inclusion rules |
| Using partial index without implying its filter in queries | Planner skips index, or hints drop data | Align queries with the partial filter |
| Using `NULL` or `""` as DynamoDB GSI keys | Validation errors or unintended indexing | Omit key attributes when excluded |
| Querying DynamoDB without PK/GSI and relying on `FilterExpression` | Broad reads consuming capacity | Design GSIs matching access patterns |
| Thinking Elasticsearch `exists` checks `_source` keys | Confuses `null`/ignored values with missing | Inspect mappings and indexed values |
| Using collision-prone `null_value` sentinels | Conflates `NULL` with real input | Use explicit state fields |
| Writing `null` in Cassandra as a "placeholder" | Deletes cell / creates tombstones | Understand `null` vs `UNSET` and model state |
| Checking uniqueness via a read before insert | Concurrency race creates duplicates | Atomic unique constraints / conditional writes |
| Backfilling state without version checks | Overwrites newer user updates | CAS, retries, and reconciliation |
| Treating index absence as proof of physical deletion | Leaves data in caches/source/backups | Build full deletion workflows |

## 22. Practice Exercises

### Exercise 1 — Distinguishing Five Documents

Given:

~~~json
{"_id":"A","email":"a@example.com"}
{"_id":"B"}
{"_id":"C","email":null}
{"_id":"D","email":""}
{"_id":"E","email":"e@example.com"}
~~~

**Question:** In MongoDB, which IDs does `{ email: null }` return? Which does `$exists: false` return? Which does `$exists: true` return?

**Hint:** `{email: null}` returns B, C; `$exists: false` returns B; `$exists: true` returns A, C, D, E.

### Exercise 2 — Who Enters the Sparse Index?

On Exercise 1's dataset, create:

~~~javascript
db.customers.createIndex(
  { email: 1 },
  { sparse: true }
);
~~~

**Question:** Which document creates no entry? Is `email: null` indexed?

**Hint:** B creates no entry. C still creates an entry because the `email` field is present even though its value is `null`.

### Exercise 3 — Unique Sparse and NULL

A collection has many users missing `email`. You add a unique sparse index on `email`, then insert two users with `email: null`.

**Question:** Can two users missing `email` coexist? What about two explicit `null` users?

**Hint:** Multiple users missing the field can coexist. Two explicit `null` values trigger a duplicate-key error on a single-field unique sparse index.

### Exercise 4 — Type-Filtered Partial Index

An app wants to index `email` only when `email` is a string:

~~~javascript
partialFilterExpression: {
  email: { $type: "string" }
}
~~~

**Question:** Are missing, `null`, `""`, and `"a@example.com"` indexed?

**Hint:** Missing and `null` are excluded; both strings (`""` and `"a@example.com"`) are indexed. If `""` is disallowed, validate/normalize or filter with additional rules.

### Exercise 5 — Planner and Incomplete Results

A sparse index skips documents missing `email`. A developer forces a hint:

~~~javascript
db.customers.find({}).hint("email_sparse_idx");
~~~

**Question:** Why can this be wrong even though the query runs fast?

**Hint:** The query requests all customers, yet the sparse index omits missing-email documents; hinting forces scanning an incomplete index.

### Exercise 6 — Sparse GSI in DynamoDB

`GSI1` has keys **`GSI1PK/GSI1SK`**. Item A has both keys, Item B lacks `GSI1SK`, and Item C lacks both.

**Question:** Which item appears in `GSI1`?

**Hint:** Only A, assuming valid key values. Any item missing a required key creates no GSI entry.

### Exercise 7 — DynamoDB Explicit NULL

An item has:

~~~json
{"email": null}
~~~

In DynamoDB, the app represents explicit `NULL` with a `NULL`-typed `AttributeValue`.

**Question:** What do `attribute_exists(email)` and `attribute_not_exists(email)` evaluate to? Can `NULL` serve as a GSI key?

**Hint:** The attribute is present, so `attribute_exists` is true; `NULL` is not a valid GSI key type. To exclude an item from a GSI, omit the key attribute.

### Exercise 8 — Elasticsearch `exists`

Given:

~~~json
{"nickname":null}
{"nickname":[]}
{"nickname":""}
{"nickname":[null,"An"]}
~~~

**Question:** With a standard `keyword` mapping and no `null_value`, which documents match `exists` on `nickname`?

**Hint:** The empty string and `[null, "An"]` produce indexed values; `null` and `[]` normally do not.

### Exercise 9 — Finding Unassigned Work

Across 1 million tasks, only 5% have `assignedAgentId`. An ops dashboard frequently pulls the 50 newest `UNASSIGNED` tasks.

**Question:** Does a sparse index on `assignedAgentId` serve this query directly? What design fits better?

**Hint:** An index holding only assigned tasks cannot directly locate the 95% missing ones. Store `assignmentState = UNASSIGNED`, indexed by `(tenantId, state, createdAt)` or a dedicated read model for unassigned tasks.

### Exercise 10 — Cassandra NULL and Tombstones

In Cassandra, you run `UPDATE ... SET nickname = null` on a non-primary-key column.

**Question:** Should this be understood as storing a `NULL` value like BSON Null? What cost should be watched?

**Hint:** CQL `NULL` generally deletes the cell value and creates a tombstone. Watch read latency and compaction; use an explicit state column if business logic distinguishes "not provided" from "deleted."

### Exercise 11 — Migrating From NULL to Missing

V1 wrote `email: null`, V2 omitted the field, and V3 writes `emailState`. During rollout, a backfill reads a user at version 4 before the user submits an email at version 5.

**Question:** How do you prevent the backfill from wrongly writing `emailState = NOT_PROVIDED`?

**Hint:** Version-based conditional writes, conflict detection, re-reads, and safe retry logic. V3 queries need a strategy covering legacy records until migration completes.

### Exercise 12 — Per-Tenant Uniqueness

Requirement: `VERIFIED` emails must be unique per tenant, while two different tenants may share the same email; unverified emails may appear multiple times per policy.

**Question:** Which components are required?

**Hint:** A compound key of tenant and normalized email, `VERIFIED` filter condition, atomic unique constraint or reservation/transaction mechanism, plus input validation and authorization. Never rely on read-before-write checks on eventually consistent read models.

## 23. Official Technical References for Production Use

Verify behavior against official docs for your **exact deployed version**:

- MongoDB: [Sparse indexes](https://www.mongodb.com/docs/manual/core/index-sparse/) and [Partial indexes](https://www.mongodb.com/docs/manual/core/index-partial/).
- AWS DynamoDB: [Sparse indexes for GSIs](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-indexes-general-sparse-indexes.html).
- Elasticsearch: [Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query) and [null_value mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value).

These references describe **different** mechanisms—never copy syntax or semantics from one engine to another blindly. For Cassandra and Redis, also check your exact CQL/driver/client version and real secondary-index behavior before shipping queries to production.

## 24. Conclusion

**Sparse data is not merely an index-storage savings problem; it is a problem of state representation and exact result-set semantics.** Missing fields, explicit `NULL`, empty strings, `0`, `false`, and empty arrays carry distinct domain meanings and are stored and indexed differently by every engine.

In MongoDB, **single-field sparse indexes skip missing fields while still indexing explicit `null`**; **partial indexes** let you scope indexed documents using clearer expressions. In DynamoDB, **sparse GSIs** are modeled by omitting index key attributes on non-participating items. In Cassandra, **`NULL` generally deletes cells and creates tombstones**; and in Elasticsearch, **`exists` checks indexed values rather than raw keys in `_source`**.

Start from **data semantics and access patterns**, pick the right index, scope unique/conditional writes accurately, inspect query plans, and test across missing, `null`, and legacy edge cases. When querying **records missing a field** is a hot feature, an **explicit state field or dedicated projection** is far clearer and easier to optimize than trying to bend a sparse index that tracks only records **having** the attribute.
