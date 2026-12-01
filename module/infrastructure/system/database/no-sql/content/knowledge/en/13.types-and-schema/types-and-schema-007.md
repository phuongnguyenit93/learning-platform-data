# Nested Data Types, Extension Fields, and Size Limits

## 1. Why Do Data Types and Size Limits Directly Affect NoSQL Design?

An online learning platform needs to store learner profiles, contact addresses, enrolled courses, notification preferences, and activity history. In a document model, related information can be grouped into a single JSON object:

~~~json
{
  "learnerId": "L001",
  "displayName": "An",
  "contact": {
    "email": "an@example.test",
    "address": {
      "city": "Hồ Chí Minh",
      "country": "VN"
    }
  },
  "preferences": {
    "language": "vi",
    "notifications": {
      "email": true,
      "push": false
    }
  },
  "enrollments": [
    {
      "courseId": "C101",
      "status": "ACTIVE",
      "progressPercent": 65
    },
    {
      "courseId": "C102",
      "status": "COMPLETED",
      "progressPercent": 100
    }
  ]
}
~~~

This document illustrates three common NoSQL characteristics:

1. **Nested data types:** A field can hold another object, an array, or multi-level structures.
2. **Extension (flexible/dynamic) fields:** Two documents need not share the exact same set of fields, or different object categories may carry extra attributes as needed.
3. **Size and depth limits:** Databases still impose limits on item/document size, nesting depth, attribute count, value types, or update cost; you cannot embed unbounded data into a single record.

Flexible JSON storage is very useful, yet easily leads to uncontrolled designs: arrays growing forever, dynamic fields with no clear owner, incompatible old/new data, hard-to-index queries, and tiny updates rewriting huge objects.

**Lesson objectives:** Distinguish nested data structures, design controlled extension fields, understand product-specific limits, manipulate and index nested data accurately, recognize when to embed versus split into separate records, and build a safe schema evolution strategy.

**Technology scope:** Examples use MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis. These engines do not share the same type model: BSON documents, Map/List inside items, CQL collections/UDTs, and Redis values have distinct semantics. Quantitative limits must be interpreted within the exact product, API, and version context.

## 2. Classifying Data Types: Scalars, Objects, Arrays, and Sets

### 2.1. Scalar Types

Common basic values:

| Category | JSON example | Notes |
|---|---|---|
| String | `"An"`, `"C101"` | Used for names, IDs, status codes, descriptions |
| Number | `65`, `1590000`, `3.14` | Concrete numeric types differ across JSON, BSON, DynamoDB, CQL |
| Boolean | `true`, `false` | Used for flags with clear on/off semantics |
| Null | `null` | Field exists with null value; differs from missing field |
| Date/time | `"2026-11-14T08:40:00Z"` | JSON only has strings; some databases have native date types |
| Binary | No direct standard representation in JSON | Many databases support native binary representations |

An important note: **JSON Number does not distinguish integers, floats, and decimals** the way databases enforce them. When dealing with money, large identifiers, timestamps, or exact arithmetic, choose a concrete storage type.

For example, 1,590,000 VND can be represented as an **integer in Dong** rather than a float. For currencies with minor units, standardize on integer minor units or a decimal type with guaranteed precision.

### 2.2. Object/Map: Keyed Structure

Example:

~~~json
{
  "profile": {
    "displayName": "An",
    "avatar": "/avatars/L001.webp"
  },
  "settings": {
    "theme": "dark",
    "language": "vi"
  }
}
~~~

A JSON **Object** or database **Map** is a collection of name–value pairs. It fits when fields have semantic names and are accessed by name, such as `profile.displayName` or `settings.theme`.

However, a Map does not mean every field should arbitrarily change types. If one record stores `settings.notifications.email` as a boolean while another stores `"yes"`, the application must handle inconsistent types.

### 2.3. Array/List: Ordered Multi-Element Structure

~~~json
{
  "chapters": [
    {"chapterId": "CH01", "title": "Introduction"},
    {"chapterId": "CH02", "title": "Document Model"}
  ]
}
~~~

An array holds **multiple elements**, usually ordered, and may contain nested objects. Arrays fit small lists read alongside the parent document with a closely aligned lifecycle.

However, an array can contain duplicate elements unless prevented by the application. If a learner may have only one active enrollment per `courseId`, never assume “because it is an array, it cannot contain duplicates.”

### 2.4. Set: Duplicate-Free Collection by Semantics

Example tag set:

~~~text
{"nosql", "database", "backend"}
~~~

A Set differs from a List in that **it does not retain duplicate elements** according to the engine's equality rules. In Redis, `SET` is a set of strings; DynamoDB provides String Set, Number Set, and Binary Set; Cassandra provides `set` in CQL. These engines differ in ordering, ability to hold objects, empty values, and update operations.

If tags must be displayed in a user drag-and-drop order, a set is usually unsuitable because order is not part of set semantics. If uniqueness is required and order does not matter, a set can fit well.

### 2.5. Map/List/Set Do Not Always Behave Identically to JSON

Standard JSON has objects and arrays, yet **no dedicated Set type**. When exchanging data over HTTP JSON, a set is commonly serialized as an array; the persistence step must ensure deduplication. Conversely, when reading a Set from a driver, the returned value may be a language-native set type rather than an array.

## 3. Understanding Nested Structures Through an Example

Consider an order:

~~~json
{
  "orderId": "O1001",
  "customerId": "C17",
  "shipping": {
    "recipient": {
      "name": "An",
      "phone": "0900000000"
    },
    "address": {
      "country": "VN",
      "city": "Đà Nẵng",
      "district": "Hải Châu",
      "line1": "Illustrative address"
    }
  },
  "items": [
    {
      "lineId": "L1",
      "sku": "SKU-42",
      "qty": 2,
      "unitPriceMinor": 1590000,
      "attributes": {
        "color": "black",
        "warrantyMonths": 12
      }
    },
    {
      "lineId": "L2",
      "sku": "SKU-99",
      "qty": 1,
      "unitPriceMinor": 500000,
      "attributes": {
        "storage": "128GB"
      }
    }
  ],
  "status": "PENDING",
  "schemaVersion": 2
}
~~~

Paths in the structure can be addressed as:

~~~text
orderId
shipping
shipping.recipient
shipping.recipient.name
shipping.address.city
items
items[0]
items[0].sku
items[0].attributes.color
items[1].attributes.storage
~~~

Paths help express logical access, yet **each database's query and update path syntax does not necessarily match JavaScript object access syntax**.

Semantically:

- `shipping.recipient` is a single nested object.
- `items` is an array of line items.
- `attributes` is an object holding product-category-specific properties.
- `schemaVersion` provides version metadata so the application can interpret documents written under different schemas.

**Analytical point:** An order may have a handful of line items, yet if business rules allow tens of thousands of line items or continuously appended shipment events, embedding becomes unsuitable even though the JSON syntax remains valid.

## 4. Nesting and Extension Are Two Different Decisions

### 4.1. Nesting Reflects Structure and Shared Lifecycle

Example:

~~~json
{
  "customerId": "C17",
  "preferredContact": {
    "channel": "email",
    "address": "an@example.test"
  }
}
~~~

`preferredContact` belongs to the customer, is small, and is typically read alongside the profile, making embedding reasonable.

### 4.2. Extension Fields Support Business Variants

Product example:

~~~json
{
  "sku": "SKU-42",
  "category": "HEADPHONE",
  "attributes": {
    "color": "black",
    "wireless": true,
    "batteryHours": 20
  }
}
~~~

While a phone product has:

~~~json
{
  "sku": "SKU-99",
  "category": "PHONE",
  "attributes": {
    "storageGb": 128,
    "simType": "eSIM",
    "screenSizeInches": 6.1
  }
}
~~~

Both products share core fields `sku`/`category` while `attributes` varies by category. This is **intentional schema flexibility**; it does not mean the whole object may arbitrarily change types or add uncontrolled field names.

### 4.3. Even a Flexible Schema Needs a Contract

Instead of letting every client write arbitrary payloads, specify:

~~~text
Required core fields:
  sku: non-empty string
  category: enum
  status: enum
  schemaVersion: integer

Extension fields:
  attributes: object
  Allowed keys depend on category.
  Each key has a defined type, range, and unit.
  Limits on depth, key count, and byte size.
~~~

Without such a contract, adding fields gradually turns into an **unpredictable schema**, making indexing, debugging, and application evolution difficult.

## 5. When to Embed vs. Split into Separate Records

### 5.1. Factors Favoring Embedding

Embedding fits when child data:

- Has a **small or strictly bounded** count.
- Is read together with the parent object in most requests.
- Is updated alongside the parent or within single-document atomicity.
- Does not require independent querying across many different access paths.
- Shares storage retention and deletion lifecycle with the parent.

For instance, a learner profile with at most two contact addresses or a relatively small notification preferences block.

### 5.2. Factors Favoring References / Separate Collections

Splitting fits when child data:

- Can **grow unboundedly**: activity logs, comments, followers, notifications.
- Experiences high write throughput or concurrent updates from many clients.
- Needs independent pagination, filtering, and sorting.
- Is referenced by multiple different parent objects.
- Has different retention periods or access controls than the parent.
- Involves large binary payloads such as images, videos, or attachments.

Example:

~~~text
Learner document
  learnerId
  displayName
  preferences

LearningActivity collection
  activityId
  learnerId
  occurredAt
  eventType
  metadata
~~~

Do not dump all `LearningActivity` records into `learner.activities` just because MongoDB or a document store supports arrays.

### 5.3. Decision Table

| Requirement | Embed | Separate records |
|---|---|---|
| A few small addresses | Usually suitable | Needed if addresses have independent lifecycles |
| 10 fixed configuration entries | Suitable | Little benefit |
| 1 million user events | Unsuitable as one array | Suitable keyed by time bucket |
| 5 product images with small metadata | Metadata can be embedded | Binary files belong outside large documents |
| Varying course enrollments per learner | Depends on scale | Usually split into `enrollment` |
| Audit version history | Do not grow unboundedly in parent | Version table or event log |
| Subobject frequently updated atomically with parent | Benefits from embedding | Needs transactions or redesign if split |

### 5.4. Do Not Confuse Embedding with Data Duplication

Embedding **one** child list inside a parent document is a **data co-location** decision. Copying a course title into many `EnrollmentView` documents is a **denormalization** decision. The two techniques can be combined, yet they are not the same thing.

## 6. Difference Between Missing Fields, Null, and Empty Values

### 6.1. Three Distinct States

Consider:

~~~json
{"learnerId": "L001"}
~~~

~~~json
{"learnerId": "L001", "middleName": null}
~~~

~~~json
{"learnerId": "L001", "middleName": ""}
~~~

Three cases:

1. **Missing:** `middleName` does not exist in the document.
2. **Null:** Field exists with value `null`.
3. **Empty string:** Field exists as an empty string.

Similarly, an empty array `[]` differs from an absent array and differs from `null`.

### 6.2. Impact on Schema Evolution

Suppose `notificationsEnabled` is added in schema version 2. Version 1 documents may lack this field.

The application must define:

~~~text
If notificationsEnabled is missing:
    default to false or true?

If notificationsEnabled = null:
    does it mean unconfigured, unspecified,
    or invalid data?

If notificationsEnabled = "yes":
    accept legacy value or reject due to wrong type?
~~~

Never assume “missing field = null” across all query engines. For example, certain MongoDB operators have special semantics when matching `null` and also match missing fields; when strict distinction is needed, use explicit existence and type checks.

### 6.3. Designing a Single Unambiguous Meaning

For `shipping.address.line2`:

- Missing: field did not exist under legacy schema.
- Null: user explicitly indicated no second address line.
- `""`: form submitted an empty string that should be normalized on write.

If those states carry no distinct business meaning, normalize them into one canonical representation to reduce branching logic.

## 7. Numbers, Dates, and Binary Values in JSON Environments

### 7.1. JSON Number Is Not a Precision Contract

JSON has numeric values such as `10`, `10.5`, `9007199254740993`; however, runtimes and databases use different integer/float/decimal representations.

Large integers can lose precision when passing through IEEE-754 double environments such as JavaScript `Number`. Therefore, **large integer IDs, versions, money, or counters** must be designed with explicit data types and serialization rules.

Example worth considering:

~~~json
{
  "amountMinor": 1590000,
  "currency": "VND",
  "paymentReference": "9007199254740993"
}
~~~

`paymentReference` is a string because it is an **identifier**, not a number for arithmetic.

### 7.2. Dates/Times and Timezones

~~~json
{
  "occurredAt": "2026-11-14T08:30:00Z",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

An ISO 8601 string with a UTC offset and a native timestamp can both represent an instant, yet engines do not store and compare them identically. Specify:

- UTC/offset instant or calendar date?
- Where is the business timezone stored?
- Precision to seconds, milliseconds, or microseconds?
- Sorted using a native date type or string?

In particular, an **activityDay** field used as a partition/bucket must be computed under a unified timezone. If two services split days differently, the same event lands in two different partitions.

### 7.3. Binary Payloads Should Not Be Embedded Arbitrarily

Images, PDFs, videos, or blobs can be stored via native binary types in some databases or Base64 in JSON. However, Base64 inflates payload size beyond raw binary bytes, plus document overhead.

Common pattern:

~~~json
{
  "attachmentId": "A1001",
  "fileName": "assignment.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 3500000,
  "objectKey": "assignments/A1001",
  "sha256": "illustrative-digest"
}
~~~

Small metadata lives in the document; large content resides in **object storage or an appropriate file store**. `objectKey` must be gated behind proper authorization rather than assuming public URLs.

## 8. Size Limits: Think in Bytes, Not JSON Line Counts

### 8.1. Common Limits

| Engine / data model | Typical limits to remember | Context |
|---|---|---|
| **MongoDB** | Maximum BSON document size **16 MiB**; maximum nesting depth **100 levels** | Applies to documents and nested BSON objects/arrays; large files can use GridFS or split documents |
| **Amazon DynamoDB** | Maximum item size **400 KB** per service item-size rules; maximum Map/List depth **32 levels** | Counts attribute names, values, and encoding overhead, not just pretty-printed JSON |
| **Cassandra/ScyllaDB** | Technical limits on collection types, value/partition sizes, request size, and deployment version | Avoid embedding huge collections; evaluate partition sizing and update costs |
| **Redis** | Limits depend on data type, version, RAM config, and persistence settings | A large JSON string or collection still incurs memory, network, and update costs |
| **Search index** | Field/mapping limits, document size, and depth depend on engine and configuration | Nested dynamic fields can trigger mapping explosion |

**Never deduce** that “supports nested JSON” means “send arbitrarily huge objects.” Numbers in this table are common benchmarks, yet in production you must verify **the exact engine version, API, and storage mode**. MongoDB's 16 MiB limit applies to the serialized BSON document, not literally 16 million JSON characters.

### 8.2. Bytes and Characters Differ

Example:

~~~text
"A"       -> one ASCII character, typically 1 UTF-8 byte.
"Đ"       -> one Unicode character, multiple UTF-8 bytes.
"📚"      -> one emoji, typically 4 UTF-8 bytes.
~~~

Document size includes:

- Field name bytes.
- Value bytes.
- Type tags and storage-format metadata.
- Array/object wrappers, IDs, and system fields.

Thus, counting characters in pretty-printed JSON **is not as accurate as measuring the serialized BSON/item byte size**. Vietnamese diacritics and emojis make character-count estimates even more inaccurate.

### 8.3. Average Size Multiplied by Element Count

A learner has 120,000 activities, averaging 300 bytes of application payload each:

\[
120,000 \times 300 = 36,000,000\ \text{bytes}.
\]

That is already roughly **36 MB of raw data**, before overhead. Trying to store it in one MongoDB document exceeds the 16 MiB limit; putting it in a DynamoDB item far exceeds 400 KB.

The fix is not “compress the JSON slightly and skip checks,” but splitting activities into separate documents/items by key, date, or bucket.

### 8.4. Leave Headroom for Growth

If a document sits near the hard limit, adding one small field or element can make writes fail. **Never design right up to the maximum limit.**

Applications should enforce limits well below engine limits, for example:

~~~text
Max items in embedded array: 100
Max input object depth: 8
Max custom metadata size: 16 KiB
Max request payload size: per API contract
~~~

These numbers are purely **illustrative application policy examples**, not default MongoDB/DynamoDB limits. Actual bounds must fit query patterns, growth rates, and operational headroom.

### 8.5. Single-Document/Item Size Is Not the Only Limit

Even when a document stays under 16 MiB or an item under 400 KB, operations can still hit limits on:

- Request/response payload size.
- Batch size and item count per batch.
- Result page payload limits.
- Number of update expressions, fields, or supported indexes.
- Timeouts, CPU/IO, network bandwidth, and rate limits.
- Hot partitions and overly contended keys.

Hence, **fitting within size limits does not guarantee good performance**.

## 9. Nesting Depth and Field Count

### 9.1. Excessive Depth Makes Code Hard to Maintain

Example:

~~~json
{
  "config": {
    "ui": {
      "dashboard": {
        "widgets": {
          "course": {
            "progress": {
              "display": {
                "format": "percent"
              }
            }
          }
        }
      }
    }
  }
}
~~~

When structures nest too deeply:

- Multi-layer validation easily misses branches.
- Deep-path updates are error-prone.
- Any structural refactor impacts many clients.
- Updates easily create objects at the wrong level or overwrite whole subobjects.
- Queries and indexes hit database depth limits.

Structures should reflect real business boundaries, not extra nesting added just to organize field names “neatly.”

### 9.2. Unbounded Extension Fields Cause Schema Explosion

A product system lets every client send:

~~~json
{
  "attributes": {
    "color": "black",
    "storageGb": 128,
    "vendor_random_field_001": "value",
    "vendor_random_field_002": "value"
  }
}
~~~

In a document database, thousands of distinct field names complicate schema maintenance, indexing, and queries. In a search engine using dynamic mapping, each new field can allocate a new field mapping, causing **mapping explosion** and heavy memory/metadata overhead.

Never interpret “no upfront column declarations” as **no need to bound field names**.

### 9.3. Controlled Dynamic Attributes Pattern

You can define:

~~~json
{
  "category": "PHONE",
  "attributes": {
    "storageGb": 128,
    "screenSizeInches": 6.1,
    "hasEsim": true
  },
  "attributesSchemaVersion": 3
}
~~~

The application enforces a registry:

| Category | Allowed key | Type | Constraint |
|---|---|---|---|
| PHONE | `storageGb` | integer | Within valid capacity list |
| PHONE | `screenSizeInches` | decimal | Positive number |
| PHONE | `hasEsim` | boolean | `true`/`false` |
| HEADPHONE | `batteryHours` | number | Non-negative |
| HEADPHONE | `wireless` | boolean | `true`/`false` |

Unregistered keys can be rejected, routed to a low-risk extension bag, or stored only after product approval.

## 10. MongoDB: Nested BSON Documents

### 10.1. BSON Is Not Identical to JSON

MongoDB stores BSON, supporting specialized types such as `ObjectId`, `Date`, `Decimal128`, `Binary`, and distinct numeric types. JSON in examples is an accessible notation; drivers convert between language types and BSON.

Example:

~~~javascript
db.learners.insertOne({
  _id: "L001",
  displayName: "An",
  contact: {
    email: "an@example.test",
    address: {
      city: "Hồ Chí Minh",
      country: "VN"
    }
  },
  preferences: {
    language: "vi",
    notifications: { email: true, push: false }
  },
  enrolledCourses: [
    { courseId: "C101", progressPercent: 65 },
    { courseId: "C102", progressPercent: 100 }
  ],
  schemaVersion: 2
});
~~~

If the number of embedded courses is strictly bounded, the document can be convenient. If `enrolledCourses` grows unboundedly or multiple processes update progress concurrently, revisit the model.

### 10.2. Querying Paths with Dot Notation

~~~javascript
db.learners.find(
  { "contact.address.city": "Hồ Chí Minh" },
  { displayName: 1, "contact.address.city": 1 }
);
~~~

Dot notation addresses nested field paths. Indexes can target a specific nested path:

~~~javascript
db.learners.createIndex({
  "contact.address.city": 1
});
~~~

Do not reflexively index every nested field; indexes consume storage and add write overhead.

### 10.3. Updating a Single Nested Field

~~~javascript
db.learners.updateOne(
  { _id: "L001" },
  {
    $set: {
      "preferences.notifications.push": true
    }
  }
);
~~~

Here, `$set` on a **specific path** updates only the child field. Contrast this with:

~~~javascript
db.learners.updateOne(
  { _id: "L001" },
  {
    $set: {
      preferences: {
        notifications: { push: true }
      }
    }
  }
);
~~~

The second command **replaces the entire `preferences` object**, wiping out `preferences.language` and `notifications.email`. This is a classic nested-update bug: confusing **patching a field** with **replacing an object**.

### 10.4. Appending Elements to an Array

~~~javascript
db.learners.updateOne(
  { _id: "L001" },
  {
    $push: {
      enrolledCourses: {
        courseId: "C103",
        progressPercent: 0
      }
    }
  }
);
~~~

`$push` can append duplicates if the same request runs twice. If the rule is “each learner has at most one active enrollment per course,” never rely on `$push` without duplicate protection.

`$addToSet` avoids inserting **an identical array value under MongoDB equality**, yet that **does not mean unique by a sub-property** like `courseId`: two objects with the same `courseId` and different `progressPercent` are considered distinct values.

For business uniqueness, usually move enrollments to a dedicated collection with a compound unique index or design explicit conditional updates.

### 10.5. Updating Array Elements Conditionally

Example updating progress for `courseId` `C101`:

~~~javascript
db.learners.updateOne(
  { _id: "L001" },
  {
    $set: {
      "enrolledCourses.$[course].progressPercent": 70
    }
  },
  {
    arrayFilters: [
      { "course.courseId": "C101" }
    ]
  }
);
~~~

`arrayFilters` targets matching array elements. If the array already contains **two objects with the same `courseId`**, all matching elements update; it is not an automatic deduplication mechanism.

### 10.6. Atomicity and Concurrent Updates

MongoDB provides atomicity for writes on **a single document** within supported bounds. That helps when multiple nested fields must change together.

However, two clients reading the same stale version and overwriting a large object still cause lost updates without version preconditions or targeted operators.

Example optimistic concurrency pattern:

~~~javascript
const result = db.learners.updateOne(
  { _id: "L001", version: 7 },
  {
    $set: {
      "preferences.language": "en"
    },
    $inc: {
      version: 1
    }
  }
);
~~~

The application must inspect `matchedCount`/`modifiedCount` per API contract and handle version mismatches. Single-document atomicity does not stop an application from blindly overwriting newer data using stale reads.

## 11. MongoDB: Querying Nested Arrays and Cross-Element Matching

### 11.1. Two Conditions Can Match Two Different Elements

Consider the document:

~~~json
{
  "_id": "L001",
  "enrolledCourses": [
    { "courseId": "C101", "progressPercent": 100 },
    { "courseId": "C102", "progressPercent": 20 }
  ]
}
~~~

The application wants learners enrolled in **C101 with progress below 50% in C101 itself**. A carelessly written filter:

~~~javascript
db.learners.find({
  "enrolledCourses.courseId": "C101",
  "enrolledCourses.progressPercent": { $lt: 50 }
});
~~~

matches this document because **`courseId` C101 belongs to the first element**, while **`progressPercent` 20 belongs to the second element**. Thus, it does not guarantee a single element satisfies both conditions.

### 11.2. Using `$elemMatch` to Bind Conditions to the Same Element

~~~javascript
db.learners.find({
  enrolledCourses: {
    $elemMatch: {
      courseId: "C101",
      progressPercent: { $lt: 50 }
    }
  }
});
~~~

On the data above, this query does not match `L001` because the `C101` element has progress `100`.

This is a critical distinction when querying arrays of objects. **Sharing the same array path name does not automatically bind multiple predicates to the same element.**

### 11.3. Multikey Indexes

MongoDB can use a **multikey index** on an array field. Example:

~~~javascript
db.learners.createIndex({
  "enrolledCourses.courseId": 1
});
~~~

Indexing an array creates index entries for its elements. When combining multiple array paths, understand compound multikey index constraints, `$elemMatch` behavior, and how the query planner uses predicates.

Do not create a compound index over multiple independent array fields without checking MongoDB's limitations. Compound multikey indexes restrict having more than one parallel array field per document; not every array combination is valid or efficient.

### 11.4. Does Indexing Solve Unboundedly Growing Arrays?

No. Indexes speed up lookups, yet **they do not turn a document with millions of elements into an infinitely scalable design**. Element count still impacts:

- Document size.
- Index size and maintenance overhead.
- Write contention on the document.
- Serialization/deserialization cost.
- Deletion paths and retention.

If enrollments must be queried independently by `learnerId` and `courseId`, extract an `enrollments` collection:

~~~javascript
db.enrollments.createIndex(
  { learnerId: 1, courseId: 1 },
  { unique: true }
);
~~~

This index only fits if **business rules forbid multiple enrollments between the same learner and course** in that collection. If retaking across multiple terms is allowed, identity needs `enrollmentId` or `term`, and the unique constraint must adjust accordingly.

## 12. DynamoDB: Maps, Lists, and Sets Inside Items

### 12.1. An Item with Nested Map/List

Example:

~~~json
{
  "PK": "LEARNER#L001",
  "SK": "PROFILE",
  "displayName": "An",
  "contact": {
    "city": "Hồ Chí Minh",
    "country": "VN"
  },
  "preferences": {
    "language": "vi",
    "notifications": {
      "email": true,
      "push": false
    }
  },
  "recentCourses": [
    {
      "courseId": "C101",
      "lastAccessedAt": "2026-11-14T08:40:00Z"
    }
  ]
}
~~~

In DynamoDB, Map and List are **document data types**. String, Number, Binary, Boolean, Null, and String/Number/Binary Sets follow distinct rules; Maps and Lists can nest within supported bounds.

The **400 KB maximum item size** and **32-level Map/List nesting limit** must be designed for from the start. Never store a learner's entire activity history inside one `PROFILE` item.

### 12.2. List Differs from Set

A List is ordered and may contain duplicates. A DynamoDB Set represents an unordered, duplicate-free set of strings, numbers, or binaries per service rules; it cannot hold arbitrary Maps.

Example:

~~~text
List:
  ["C101", "C101", "C102"]  -> allows duplicates

String Set:
  {"C101", "C102"}          -> no duplicates
~~~

If you must record multiple enrollments in the same course with per-enrollment metadata, a `courseId` set loses information. Design separate `Enrollment` items with full keys.

### 12.3. Updating a Nested Map with `UpdateExpression`

Suppose the item already contains:

~~~json
{
  "PK": "LEARNER#L001",
  "SK": "PROFILE",
  "preferences": {
    "notifications": {
      "email": true,
      "push": false
    }
  },
  "version": 7
}
~~~

AWS SDK for JavaScript v3 example using Document Client:

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  UpdateCommand
} from "@aws-sdk/lib-dynamodb";

const client = DynamoDBDocumentClient.from(
  new DynamoDBClient({ region: "ap-southeast-1" })
);

await client.send(new UpdateCommand({
  TableName: "LearningData",
  Key: {
    PK: "LEARNER#L001",
    SK: "PROFILE"
  },
  UpdateExpression:
    "SET #prefs.#notifications.#push = :enabled, #v = #v + :one",
  ConditionExpression:
    "attribute_exists(PK) AND #v = :expected",
  ExpressionAttributeNames: {
    "#prefs": "preferences",
    "#notifications": "notifications",
    "#push": "push",
    "#v": "version"
  },
  ExpressionAttributeValues: {
    ":enabled": true,
    ":one": 1,
    ":expected": 7
  }
}));
~~~

This command updates the nested path **provided the parent Maps already exist** and `version` equals 7. If a parent Map is missing, a deep-path update fails; the application must initialize parent Maps or adjust its update strategy per schema.

`ConditionExpression` is evaluated atomically alongside the item write, preventing stale-version writes from overwriting newer state within DynamoDB's single-item guarantees.

### 12.4. Writing an Entire Map vs. Writing a Single Field

To change only `push` from `false` to `true`:

~~~text
SET preferences.notifications.push = true
~~~

differs from:

~~~text
SET preferences = {"notifications": {"push": true}}
~~~

The second form replaces **the entire `preferences` Map**, dropping `language` and `notifications.email`. As in MongoDB, overwriting whole subobjects risks erasing fields omitted by the client.

### 12.5. Never Use a Large List as an Unbounded History

Suppose every completed lesson appends an event to a List on the `PROFILE` item. After a few years, the item can hit 400 KB and every write contends on the same item.

An alternative model:

~~~text
PK = LEARNER#L001, SK = PROFILE
PK = LEARNER#L001, SK = ACTIVITY#2026-11-14#E1001
PK = LEARNER#L001, SK = ACTIVITY#2026-11-14#E1002
~~~

These are multiple items, each with its own key, rather than one item holding an infinite List. Add time buckets or another table if a single partition key gets too hot or daily queries need better efficiency.

### 12.6. Query Conditions on Nested Attributes

DynamoDB supports condition and filter expressions on Map/List paths where applicable. However, **a nested path does not automatically become a partition key or GSI key**.

If the API must Query efficiently by every learner's `city`, promote `city` to an **indexed scalar attribute** in an appropriate read model or secondary index. Adding `contact.city` inside a Map alone does not create an efficient Query path by city.

## 13. Cassandra/ScyllaDB: Collections, Tuples, and User-Defined Types

### 13.1. Unlike Free-Form JSON Documents

Cassandra uses table schemas and CQL types. It supports collection types such as **list, set, map**, as well as **tuple** and **user-defined type (UDT)** in supported versions/features.

Example:

~~~sql
CREATE TABLE learner_settings (
    learner_id text PRIMARY KEY,
    language text,
    favorite_tags set<text>,
    ordered_topics list<text>,
    preferences map<text, text>
);
~~~

Meaning:

- `favorite_tags`: duplicate-free tag set.
- `ordered_topics`: ordered list.
- `preferences`: Map with declared key and value types.

Do not read this example as “Cassandra stores arbitrary JSON objects.” Each collection's types are statically defined in the schema.

### 13.2. UDTs for Named-Field Structures

Example:

~~~sql
CREATE TYPE postal_address (
    country text,
    city text,
    line1 text
);

CREATE TABLE learner_profile (
    learner_id text PRIMARY KEY,
    display_name text,
    address frozen<postal_address>
);
~~~

UDTs model structured data so an `address` field contains named components. Using **frozen** affects whether the value is stored and updated as an atomic unit; mechanics and limits of frozen vs. non-frozen UDTs vary across versions and scenarios.

### 13.3. Why Avoid Huge Collections?

Suppose you create:

~~~sql
CREATE TABLE learner_history (
    learner_id text PRIMARY KEY,
    events list<text>
);
~~~

and append years of events into `events`. Problems:

- Collection values can grow huge.
- All updates concentrate on a single partition/row.
- Hard to paginate by time or query individual events.
- Element updates/deletions and tombstones add significant overhead.

A time-series table model:

~~~sql
CREATE TABLE activity_by_learner_day (
    learner_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
      (learner_id, activity_day),
      occurred_at,
      event_id
    )
) WITH CLUSTERING ORDER BY (
      occurred_at DESC,
      event_id ASC
);
~~~

Each event is a row, grouped by learner/day and sorted chronologically. This model fits “20 newest activities of the day” far better than a giant List.

### 13.4. Collection Updates Do Not Equal Broad ACID Transactions

CQL provides type-specific collection updates. However, that does not automatically make multi-row or multi-table changes fully ACID like relational transactions. Distinguish single-operation atomicity, LWT/conditional updates, and the configured consistency level.

## 14. Redis: String Values and Module-Provided JSON Structures

### 14.1. JSON Can Be Stored as a Plain String

An application may store:

~~~redis
SET learner:L001 "{\"displayName\":\"An\",\"preferences\":{\"language\":\"vi\"}}"
GET learner:L001
~~~

This is a **Redis string** holding serialized JSON text. Redis does not understand nested fields merely because the bytes look like JSON; the application usually has to GET, parse, modify, and SET the entire string unless using an extension module.

Two clients concurrently calling GET then SET from a stale version cause **lost updates**. Use WATCH/MULTI, Lua scripts, or conditional update patterns when contention exists.

### 14.2. RedisJSON Is a Separate Module/Feature

In environments running **RedisJSON** or Redis variants with compatible JSON support, nested paths can be manipulated with commands such as:

~~~redis
JSON.SET learner:L001 $ "{\"displayName\":\"An\",\"preferences\":{\"language\":\"vi\"}}"
JSON.GET learner:L001 $.preferences.language
JSON.SET learner:L001 $.preferences.language "\"en\""
~~~

These `JSON.*` commands **are not guaranteed to be available on every Redis deployment**; verify modules and versions. Having JSON path commands does not eliminate RAM limits, item size overheads, persistence, replication, or concurrency design considerations.

### 14.3. Using Redis Hash for Flat Objects

Simple flat fields can live in a Hash:

~~~redis
HSET learner:L001 displayName "An" language "vi"
HGET learner:L001 language
HSET learner:L001 language "en"
~~~

Hashes suit simple field–value pairs, not arbitrary deeply nested JSON objects. For complex structures, pick explicit serialization, multi-key models, or appropriate modules.

### 14.4. Never Store Unbounded Data Under One Key

A Redis key holding a massive JSON/String value:

- Consumes significant RAM.
- Increases network/serialization latency.
- Makes full-value reads/writes expensive.
- Strains replication, persistence, and eviction.

Redis enforces specific limits per data type and configuration; yet tighter bounds driven by **latency SLOs and RAM budgets** usually dictate real-world design.

## 15. Search Engines and the Risk of Mapping Explosion

### 15.1. Dynamic Fields Can Turn Into Thousands of Index Fields

Suppose products look like:

~~~json
{
  "productId": "P1001",
  "attributes": {
    "brand": "A",
    "batteryHours": 20,
    "vendorCustomName01": "x",
    "vendorCustomName02": "y"
  }
}
~~~

If the search engine auto-creates mappings for each new field name, thousands of vendors sending thousands of custom keys can bloat index metadata massively.

This is **mapping explosion**, distinct from single-document size limits. Each individual document may be small, while the total field count across the index grows out of control.

### 15.2. `object` vs. `nested` Queries Have Different Semantics

An array of objects:

~~~json
{
  "variants": [
    { "color": "red", "size": "M" },
    { "color": "blue", "size": "L" }
  ]
}
~~~

A query for “has a variant with `color = red` and `size = L` in **the same variant**” must preserve the correlation between both fields of **a single array element**.

In Elasticsearch/OpenSearch, standard `object` mapping and **nested** mapping have different query semantics. With ordinary object arrays, predicates on fields can cross-match across elements; `nested` mapping/queries preserve “same subobject” semantics when configured properly.

`nested` carries its own indexing and query costs; never assume every array of objects should be mapped as `nested` by default.

### 15.3. Extension Fields Do Not Mean Index Everything

Options depending on the search engine:

- Maintain a registry for frequently searched/filtered fields.
- Cap mapping field count and depth.
- Use flexible key–value types (e.g., `flattened` where supported) when full nested query features are unnecessary.
- Keep display-only metadata in the primary store instead of indexing it.
- Promote common attributes into standardized typed fields.

**The authoritative business store** and **the search index** can have different schemas: the primary store may accept a flexible `attributes` object while search indexes only an approved subset of keys.

## 16. Flexible Schemas Still Need Validation

### 16.1. Layered Validation

A system should validate at multiple boundaries:

1. **API boundary:** payload types and sizes from clients.
2. **Domain validation:** business rules such as percentage 0–100, positive `qty`, valid state transitions.
3. **Database validation:** schema constraints and atomic conditions supported by the DB.
4. **Projection validation:** transformations before writing search/read models.

Never rely solely on the front end: clients may be outdated app versions, scripts, or direct API calls.

### 16.2. JSON Schema Example

A simple schema for learner preferences:

~~~json
{
  "type": "object",
  "required": ["learnerId", "preferences"],
  "properties": {
    "learnerId": {
      "type": "string",
      "minLength": 1
    },
    "preferences": {
      "type": "object",
      "required": ["language"],
      "properties": {
        "language": {
          "type": "string",
          "enum": ["vi", "en"]
        },
        "notifications": {
          "type": "object",
          "properties": {
            "email": { "type": "boolean" },
            "push": { "type": "boolean" }
          },
          "additionalProperties": false
        }
      },
      "additionalProperties": false
    },
    "extensions": {
      "type": "object",
      "maxProperties": 20
    }
  },
  "additionalProperties": false
}
~~~

This example uses **standard JSON Schema** to express a contract, not a verbatim MongoDB `$jsonSchema` declaration. MongoDB has specific BSON type keywords and validation rules that must be adapted to its actual API.

In this schema:

- Core fields are strictly controlled.
- `preferences` disallows arbitrary extra keys.
- `extensions` is a bounded extension area.

**`maxProperties` alone is not enough:** also bound depth, value sizes, key patterns, total bytes, and write permissions for each extension.

### 16.3. Strict, Permissive, and Extension Bag

Three common strategies:

| Strategy | Advantages | Risks |
|---|---|---|
| Strict schema | Predictable and easy to govern | Adding fields requires contract updates |
| Fully permissive | Fast prototyping | Mistyped data, field name typos, mapping explosion |
| Strict core + bounded extensions | Balances stability and flexibility | Needs a registry/policy for extension fields |

For critical business data, **strict core + governed extension bag** is usually much easier to operate than unrestricted document freedom.

## 17. Schema Evolution: Old and New Data Coexist

### 17.1. Example Schema Change

Version 1:

~~~json
{
  "schemaVersion": 1,
  "learnerId": "L001",
  "fullName": "Nguyễn Văn An"
}
~~~

Version 2:

~~~json
{
  "schemaVersion": 2,
  "learnerId": "L001",
  "name": {
    "givenName": "An",
    "familyName": "Nguyễn Văn"
  }
}
~~~

Replacing string `fullName` with object `name` is a **breaking structural change**. An old client reading `fullName` will not know to read `name.givenName` and `name.familyName`.

### 17.2. The Expand–Migrate–Contract Strategy

A safe workflow typically includes:

1. **Expand:** Add new fields and deploy readers supporting both old and new versions.
2. **Controlled dual-read or dual-write:** During transition, serve old and new clients under clear contracts.
3. **Backfill:** Migrate legacy records to the new structure in checkpointed batches.
4. **Measure:** Track remaining old-schema documents, parse errors, and affected queries/indexes.
5. **Contract:** Remove legacy fields only after required clients and data have transitioned.

Across multiple services, establish **deployment order**: readers usually need to support the new shape before writers switch exclusively to writing it.

### 17.3. Where Should Versions Live?

Depending on the need:

- `schemaVersion` at the document root for the overall document shape.
- `eventSchemaVersion` for events.
- `attributesSchemaVersion` for category-specific extensions.
- Entity `version` for optimistic concurrency.

Never collapse all concepts into a single version number. **Schema version** describes data shape, whereas **entity version** tracks update ordering on an entity.

### 17.4. Legacy Data May Lack New Fields

Example reader:

~~~javascript
function getLanguage(learner) {
  const value = learner.preferences?.language;
  return typeof value === "string" ? value : "vi";
}
~~~

This pattern applies a default when a field is missing or does not match the expected type. In real business code, encountering the **wrong type** may need to raise an error or route to data remediation rather than silently falling back to a default.

### 17.5. Structural Changes May Require Rebuilding Indexes / Read Models

If an API previously filtered on `fullName` and now uses `name.givenName` and `name.familyName`, review:

- Query predicates.
- Indexes on nested fields.
- Search projections.
- Serialization for legacy clients.
- Reports and exports.

Adding a nested field does not automatically update every read path built against the previous schema.

## 18. Security for Extension Fields and Nested Updates

### 18.1. Prevent Mass Assignment

A user request:

~~~json
{
  "displayName": "An",
  "role": "ADMIN",
  "accountBalanceMinor": 999999999
}
~~~

If the server passes every client-sent key straight into the database without authorization checks, users can overwrite privileged fields. Schema flexibility **does not grant unrestricted write authority**.

Define an explicit allowlist of updatable fields per endpoint and role:

~~~text
PATCH /me/profile:
  allowed: displayName, avatarUrl, preferences.language
  forbidden: learnerId, role, balance, tenantId
~~~

### 18.2. Prevent Field-Path Injection

If an API lets clients supply arbitrary paths:

~~~text
path = "permissions.isAdmin"
value = true
~~~

and performs dynamic updates, attackers can modify privileged fields. Key names containing path-control characters or special operators must also be handled safely per database semantics—never concatenate untrusted input directly into query/update paths.

Best practices:

- Accept only allowlisted paths.
- Validate types, depth, and size.
- Escape or map keys using safe APIs.
- Never allow modifying identity or permission fields from public endpoints.
- Audit sensitive changes.

### 18.3. Prevent Overload from Deep or Oversized JSON

Deeply nested inputs or payloads with millions of elements can cause overload:

- High CPU/memory during JSON parsing.
- Expensive recursive validation.
- Large response serialization.
- Excessive index fields.
- Writes hitting database limits and triggering retry storms.

APIs should enforce **request byte, depth, element count, and string length limits**, returning clear errors for invalid payloads before touching the database.

### 18.4. Minimize Sensitive Data in Dynamic Objects

An `extensions` field can accidentally accumulate emails, tokens, phone numbers, or payment details. If `extensions` gets replicated to search/read models or logs, the exposure blast radius widens.

Maintain an allowed-key catalog, masking policies, retention rules, read/write access controls, and personal-data deletion procedures across all copies.

## 19. Update Costs and Latency with Large Documents

### 19.1. Small Operations Do Not Always Have Small Costs

Suppose a document holds 10,000 elements in a nested array. Adding one element can:

- Grow the document size.
- Rewrite many index entries.
- Increase lock/write contention when multiple clients update the same document.
- Inflate read/network cost when APIs fetch the full document.
- Complicate pagination, filtering, or partial history deletion.

Internal storage engines optimize certain updates, yet designs must still evaluate **size, growth rate, and concurrency**, not just single-field update syntax.

### 19.2. Hot Documents / Items

A `Course` document embeds a progress array for 100,000 learners. As learners finish lessons, many workers simultaneously write to **that single Course document**, creating a contention bottleneck.

A better model:

~~~text
Course C101:
  metadata, chapter summaries

Progress:
  key = (learnerId, courseId)
  completedLessons, version
~~~

Each learner's progress updates under its own key. If dashboards need total completion counts, maintain an aggregate/read model with explicit idempotency rules.

### 19.3. Bucketing Time-Series Data

Partition activity history by learner/day or device/hour when appropriate:

~~~text
activity:L001:2026-11-14
activity:L001:2026-11-15
~~~

In Cassandra, the partition key can include `learnerId` and `activityDay`. In DynamoDB, use multiple items with time-ordered sort keys; in MongoDB, use separate documents indexed by `learnerId + occurredAt`.

**No single bucket size fits all systems.** Smaller buckets shrink individual partitions yet increase the number of partitions queried and merged over long time spans.

### 19.4. API Gateways Often Have Tighter Limits Than Databases

Even if MongoDB permits 16 MiB documents, an HTTP API gateway may cap payloads at 1 MiB. Reading an 8 MiB document just to extract three fields wastes bandwidth. Schema design must also align with:

- Gateway request/response limits.
- Pagination ergonomics.
- Serialization/deserialization latency.
- Mobile/browser memory constraints.
- Caching and CDNs.

Database document limits are **never a response size target**.

## 20. Practical Design Pattern: Orders and Line Items

### 20.1. Orders with Few Line Items

A typical retail order has a few line items and needs to display order details alongside locked-in prices:

~~~json
{
  "orderId": "O1001",
  "customerId": "C17",
  "status": "PAID",
  "currency": "VND",
  "lines": [
    {
      "lineId": "L1",
      "sku": "SKU-42",
      "qty": 2,
      "unitPriceMinor": 1590000
    },
    {
      "lineId": "L2",
      "sku": "SKU-99",
      "qty": 1,
      "unitPriceMinor": 500000
    }
  ],
  "totalMinor": 3680000,
  "schemaVersion": 2
}
~~~

Embedding `lines` makes sense when line counts are bounded and read together with the order. **Locked-in prices** are stored on each line so order history does not drift when catalog prices later change.

### 20.2. Orders with Very Large Line Counts

An enterprise procurement order has 50,000 line items, each with dozens of attributes and frequent adjustments. Embedding all lines in one document introduces severe size and update risks.

Alternative model:

~~~text
Order:
  orderId, customerId, status, totals, version

OrderLine:
  key = (orderId, lineId)
  sku, qty, unitPriceMinor, attributes
~~~

The detail API can paginate `OrderLine` and read precomputed totals. If enforcing the invariant “order total equals sum of lines,” design explicit transactional boundaries or reconciliation—do not assume splitting items preserves single-document atomicity automatically.

### 20.3. Nested Custom Attributes by Product Category

Lines of different categories carry different attributes:

~~~json
{
  "lineId": "L3",
  "sku": "PHONE-128",
  "attributes": {
    "storageGb": 128,
    "color": "black"
  }
}
~~~

For critical business records, also store a **snapshot of attribute values at purchase time** if policy requires it. Not every custom attribute should reflect live catalog edits retroactively.

## 21. Design Checklist for Nested Types and Extension Fields

When designing a schema, ask:

| Question | Related decision |
|---|---|
| What is the maximum number of elements in a child field? | Embed vs. split into separate items |
| Is child data routinely read together with the parent? | Optimize read path |
| How many actors update it concurrently? | Atomicity boundaries and hot documents |
| Which extension fields belong to each entity category? | Registry/validation and schema versions |
| Do dynamic fields need filtering or indexing? | Index design, avoiding mapping explosion |
| How do missing, null, and empty differ? | API contracts and migrations |
| How exact must numeric types be? | Decimal/integer, serialization |
| Is size measured in bytes or characters? | Database and API limits |
| Can data grow unboundedly? | Time buckets, pagination, separate history |
| Do subsets require partial deletion or differing retention? | Data separation and access control |
| How long can older schemas coexist? | Expand–migrate–contract |
| What happens if a nested update retries? | Idempotency/versioning/CAS |
| Can we measure size and alert early? | Operations and SLOs |

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Embedding unbounded history in one document | Exceeds size limits, hot document | Split records, key by ID or time |
| Letting clients add arbitrary fields | Uncontrolled schema, security gaps | Strict core + bounded extensions |
| Counting characters to estimate BSON/item size | Misjudges byte limits | Measure serialized storage format |
| Confusing missing fields with null | Wrong defaults and query behavior | Explicitly define missing/null/empty |
| Storing money as arbitrary floats | Precision drift | Use integer minor units or exact decimals |
| Overwriting whole nested Maps for single-field edits | Loses sibling fields | Path-level updates or controlled merges |
| Using `$push` assuming no duplicates | Retries create duplicates | Unique IDs and business preconditions |
| Using `$addToSet` expecting uniqueness on `courseId` | Two objects with same ID and different fields coexist | Separate collection/unique key or proper logic |
| Querying multiple conditions on an array without binding to one element | Cross-element matches | Use `$elemMatch` / proper nested queries |
| Indexing every nested field | High write cost, mapping explosion | Index only actual access patterns |
| Mixing old and new schemas under implicit interpretation | Readers misinterpret records | `schemaVersion`, migration, compatible readers |
| Sharing one version across independent field groups | Old events overwrite newer field groups | Separate versions or full-contract projections |
| Skipping depth and size checks at the API | Oversized payloads cause failures/overload | Enforce bounds before persistence |
| Storing large binaries inline unnecessarily | Bloated documents, high bandwidth | Object storage + metadata |
| Letting clients write arbitrary nested paths | Mass assignment / field injection | Allowlists and per-field authorization |
| Assuming items under max size are always fast | Hot keys, fan-out, heavy indexes | Measure p95/p99, payloads, partitions |
| Having no backfill plan for new schemas | Legacy shapes linger forever | Expand–migrate–contract and reconciliation |

## 23. Practice Exercises

### Exercise 1. Classifying Data Types

Given the document:

~~~json
{
  "userId": "U17",
  "age": 25,
  "verified": true,
  "address": {
    "city": "Đà Nẵng",
    "geo": {"lat": 16.05, "lon": 108.2}
  },
  "interests": ["database", "nosql"],
  "preferredChannels": null
}
~~~

Identify which fields are scalar, object, nested object, array, and null. Then answer: if `preferredChannels` is **completely missing**, can it be assumed equivalent to `null`? What contract is needed for consistent application handling?

### Exercise 2. Explaining a Nested Object Update Bug

Initial state:

~~~json
{
  "preferences": {
    "language": "vi",
    "notifications": {
      "email": true,
      "push": false
    }
  }
}
~~~

A worker uses MongoDB `$set` to assign:

~~~json
{
  "preferences": {
    "notifications": {
      "push": true
    }
  }
}
~~~

Explain which fields can be lost and rewrite the update to target only `preferences.notifications.push`.

**Hint:** Distinguish replacing a whole object from updating a single nested field.

### Exercise 3. Spotting an Array Query Bug

Given:

~~~json
{
  "enrolledCourses": [
    {"courseId": "C101", "progressPercent": 100},
    {"courseId": "C102", "progressPercent": 20}
  ]
}
~~~

Requirement: “Learners who have **C101** with progress **under 50%**.”

1. Why can two separate dot-path conditions on `enrolledCourses` return false positives?
2. Write the MongoDB filter using `$elemMatch`.
3. If a search engine uses object arrays, which mapping/query type is needed to enforce single-element matching?

### Exercise 4. Sizing Calculations and Data Partitioning

A device emits 3,000 events/second, each averaging 200 bytes of application data.

1. Calculate the number of events in one hour.
2. Estimate raw bytes in one hour.
3. Is it reasonable to embed an entire hour of events into one MongoDB document or DynamoDB item?
4. Design separate items/documents by `deviceId` and time bucket, and describe how that affects a “100 latest events” query.

**Hint:**

\[
3,000 \times 3,600 = 10,800,000\ \text{events/hour}
\]

\[
10,800,000 \times 200 = 2,160,000,000\ \text{bytes}
\]

This is roughly 2.16 GB of raw data, far exceeding the single-document/item limits discussed in this lesson.

### Exercise 5. Designing Extension Fields

A catalog has two categories: `PHONE` and `HEADPHONE`. Extension fields are:

~~~text
PHONE:
  storageGb, screenSizeInches, hasEsim

HEADPHONE:
  wireless, batteryHours, noiseCancelling
~~~

Tasks:

1. Identify shared core fields and the `attributes` area.
2. Define types and validation rules per category.
3. Specify limits for total fields, depth, and bytes.
4. Select which fields require indexes for real queries.
5. Explain how to prevent mapping explosion if sellers submit arbitrary keys.

### Exercise 6. Schema Evolution

Version 1 uses:

~~~json
{
  "schemaVersion": 1,
  "fullName": "Nguyễn Văn An"
}
~~~

Version 2 uses:

~~~json
{
  "schemaVersion": 2,
  "name": {
    "givenName": "An",
    "familyName": "Nguyễn Văn"
  }
}
~~~

Design an expand–migrate–contract plan so old and new clients do not break during the transition. Describe how to measure remaining version-1 documents, how to backfill, and which indexes/read models must be updated.

### Exercise 7. Protecting Client Updates

A `PATCH /me/profile` API accepts arbitrary objects. A client sends:

~~~json
{
  "displayName": "An",
  "permissions": {
    "isAdmin": true
  },
  "preferences": {
    "language": "en"
  }
}
~~~

Identify which fields are allowed, which must be rejected, and how to update the right path without losing sibling settings. Explain why flexible schemas and nested objects do not imply allowing mass assignment.

### Exercise 8. Extracting Enrollments from Learner Documents

A `Learner` has 200,000 `Enrollment` records, each 3 KB. Frequently used screens:

- 20 most recent courses.
- Progress of a specific course.
- Summary count of completed courses.

Propose:

1. What should the `Learner` document retain?
2. What primary key and indexes should the `Enrollment` collection/table have?
3. Which read model/aggregate keeps those screens fast?
4. How to prevent duplicate enrollments and concurrent progress lost updates?
5. Why should 200,000 enrollments not be embedded in `Learner` even though document databases support arrays?

## 24. Summary

NoSQL engines support **nested data types** such as objects, maps, arrays/lists, sets, and engine-specific structures. **Extension fields** allow a single system to store data variants without adding rigid columns for every attribute. Yet that flexibility never removes requirements for schemas, correctness, or performance.

Core principles:

1. **Embed small, bounded data frequently read together;** separate data that grows unboundedly, needs independent queries, or faces high write contention.
2. **Define field types and semantics explicitly:** missing differs from null, arrays differ from sets, string IDs differ from numbers used in arithmetic.
3. **Measure sizes in the actual storage serialization format,** not by counting JSON characters. MongoDB has a 16 MiB BSON document limit; DynamoDB has a 400 KB item limit; other engines have their own bounds.
4. **Scope nested field updates precisely** so you do not accidentally replace whole subobjects or overwrite concurrent changes.
5. **Array/object queries and indexes must preserve per-element correlation;** use `$elemMatch` or nested queries when needed.
6. **Dynamic fields still need registries/validation, depth bounds, and field-count limits,** especially when synced to search indexes.
7. **Evolve schemas deliberately:** `schemaVersion`, compatible readers, backfills, index updates, and legacy data tracking.
8. **Protect data at both API and database layers:** payload bounds, per-field write authorization, mass-assignment prevention, size monitoring, and remediation paths.

The ultimate question is not “Can the database store nested JSON?” but **“How big will this structure grow, how will it be read and written, what constraints must hold, and will it remain safe when data grows a thousandfold?”**
