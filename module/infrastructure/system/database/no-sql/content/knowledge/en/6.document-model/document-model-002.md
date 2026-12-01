# JSON, BSON, or Other Formats and Data Type Differences

## 1. Why Data Formats Matter in the Document Model

In a **document database**, data is typically organized into **documents** containing field–value pairs. A single document can carry related information about the same entity, such as an order, a product, or a user profile. Fields can hold nested objects and arrays, making it easy for an application to read a group of data in a single query.

Consider an order:

```json
{
  "orderId": "ORD-1001",
  "customerId": "U42",
  "total": 259.90,
  "currency": "USD",
  "createdAt": "2026-11-14T08:30:00Z",
  "paid": true,
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPrice": 129.95
    }
  ]
}
```

This is a **valid JSON document**. However, just looking at the JSON does not tell you:

- Is `total` stored as a binary floating-point number or an exact decimal number?
- Is `createdAt` a temporal type recognized by the database or merely a character string?
- Is `orderId` used as the primary key or is there still an internal identifier field?
- If an ID exceeds JavaScript's safe integer limit, will its value change when passing through an API?
- When sending a document from Java to the database, does the driver preserve the semantics of each type?

These questions show why it is necessary to distinguish the **data model**, the **data representation format**, and the **actual data types the database stores and queries**.

A document database may accept JSON-like data at its programming interface while storing it in a typed binary format such as BSON. Conversely, a product that uses JSON as its primary format can still have its own internal representation, indexing, and storage rules. You cannot infer the actual storage type solely from the shape returned by an API.

## 2. Three Layers to Distinguish

```text
       Business Layer
  Order, Product, User, Event
               |
               v
       Document Model
  document, field, array, subdocument
               |
               v
      Representation / Transport
  JSON, Extended JSON, BSON,
  CBOR, MessagePack, ... (system-dependent)
               |
               v
    DB Data Types & Storage
  string, int, long, decimal, date,
  binary, index, codec, storage engine
```

- **The document model** describes how information is grouped into an object with fields, values, arrays, and nested structures.
- **The representation format** defines how a document is encoded into a byte sequence when stored, transmitted over the network, exported/imported, or logged.
- **The data type system** determines whether the database distinguishes strings from timestamps, integers from decimals, or binary identifiers from character strings; these distinctions affect comparisons, indexes, sorting, and conversions.

Not every database uses all three layers in the exact same way. For example, MongoDB uses BSON documents; REST APIs commonly exchange JSON; Java applications work with objects, `Document`, POJOs, or specialized BSON classes via the driver.

## 3. JSON: A Ubiquitous Text Format and Basic Type Set

**JSON (JavaScript Object Notation)** is a text-based data interchange format that is syntactically independent of any programming language. JSON is widely used in HTTP APIs, configuration files, messages, and data processing services.

Standard JSON has the following value types:

| JSON Type | Example | Meaning |
|---|---|---|
| Object | `{"name":"An"}` | Set of field-name and value pairs |
| Array | `["java","nosql"]` | Ordered list of values |
| String | `"ORD-1001"` | Unicode string |
| Number | `42`, `19.95`, `-3.5e2` | Numeric value following JSON syntax |
| Boolean | `true`, `false` | Logical value |
| Null | `null` | Explicit null value |

A JSON document can nest objects and arrays according to the data structure. For example:

```json
{
  "userId": "U42",
  "profile": {
    "displayName": "An",
    "preferences": {
      "language": "vi",
      "notifications": true
    }
  },
  "roles": ["reader", "member"],
  "lastLogin": null
}
```

### 3.1. What JSON Cannot Express Directly

JSON **has no dedicated standard value type** for:

- Date and time (Date, Timestamp);
- 32-bit integers, 64-bit integers, or arbitrary-length integers;
- Exact decimal numbers such as Decimal128;
- Raw binary data, typed UUIDs, or ObjectId;
- Regular expressions as a data type;
- Distinguishing `NaN`, `Infinity`, or `-Infinity` in standard JSON.

For example:

```json
{
  "createdAt": "2026-11-14T08:30:00Z",
  "receipt": "AAECAw==",
  "externalId": "9007199254740993"
}
```

All three fields above **are strings in JSON**. An application may interpret them respectively as an ISO 8601 timestamp, Base64-encoded data, and a large numeric identifier, but JSON itself does not attach those types to the values.

This creates a distinction between:

1. **Value in the JSON document**: recognized by the parser as a number, string, null, object, etc.;
2. **Business meaning**: whether a field represents a payment date, price, product code, or file contents;
3. **Actual type in the database**: which may be a specialized type such as BSON Date, Decimal128, or Binary.

### 3.2. JSON Syntax and Key Caveats

- Object field names must be double-quoted strings.
- Standard JSON does not allow comments or trailing commas.
- Duplicate field names should be avoided; parsers and systems may handle them inconsistently.
- Element order in arrays is meaningful; object field order should generally not be relied upon for business rules.
- JSON numbers share one syntax, but **precision and numeric type after parsing** depend on the language and library.

For example, the snippet below is not valid JSON because it contains a comment and a trailing comma:

```javascript
{
  "name": "Product A", // Standard JSON does not allow comments
  "price": 100,
}
```

A parser that accepts the snippet above is using an extension or a non-standard syntax mode. Do not assume other APIs and databases will accept it.

## 4. BSON: Binary Documents with Type Information

**BSON (Binary JSON)** is a binary document encoding format used primarily in MongoDB to represent documents. BSON preserves the concept of objects made of fields and values while providing **more data types than standard JSON**.

Key point to remember: BSON is not simply a "compressed JSON string." It has a binary layout, type tags for each element, and dedicated encodings for types such as integers, dates, and ObjectId. BSON size **is not guaranteed to be smaller than JSON**; BSON can be larger due to metadata, field names, and encoding overhead. Compression at the storage or network layer is a separate mechanism.

### 4.1. Important BSON Data Types

| BSON Type | Example in Application/MongoDB Code | Purpose |
|---|---|---|
| String | `"Laptop"` | Text string |
| Boolean | `true` | Status flag |
| Null | `null` | Explicit null |
| Embedded document | `{"cpu":"8-core"}` | Nested object |
| Array | `["blue","black"]` | Ordered list |
| Int32 | `NumberInt("42")` | 32-bit signed integer |
| Int64 / Long | `NumberLong("9007199254740993")` | 64-bit signed integer |
| Double | `12.75` | IEEE 754 double-precision binary floating point |
| Decimal128 | `NumberDecimal("19.99")` | 128-bit decimal floating point, suitable for exact decimal calculations within type limits |
| ObjectId | `ObjectId("507f1f77bcf86cd799439011")` | 12-byte BSON identifier, commonly used as `_id` |
| Date | `ISODate("2026-11-14T08:30:00Z")` | UTC point in time stored in milliseconds |
| Binary | `BinData(...)` | Byte sequence with a subtype |
| Timestamp | `Timestamp(...)` | Dedicated BSON timestamp type with time and counter components |
| Regular Expression | `/java/i` | BSON regular expression type |
| MinKey / MaxKey | `MinKey()`, `MaxKey()` | Special values used in comparison/boundary ordering |

Expressions such as `ObjectId(...)`, `NumberDecimal(...)`, and `ISODate(...)` are **MongoDB tool helpers or driver representations**, not standard JSON syntax.

BSON also includes several historical types such as Undefined, Symbol, DBPointer, or Code; many are legacy or should not be used in new designs. When exchanging data across technologies, verify which types the target driver supports.

### 4.2. BSON Extends Types While Keeping the Document Structure

A MongoDB record can carry types that JSON does not distinguish:

```javascript
// Example run in mongosh
db.orders.insertOne({
  _id: new ObjectId(),
  customerId: "U42",
  itemCount: NumberInt(2),
  total: NumberDecimal("259.90"),
  createdAt: ISODate("2026-11-14T08:30:00Z"),
  paid: true,
  tags: ["new", "priority"],
  metadata: {
    source: "mobile"
  }
});
```

Here:

- `_id` is a BSON ObjectId rather than a string.
- `itemCount` is explicitly Int32.
- `total` is Decimal128, distinct from Double.
- `createdAt` is a BSON Date, distinct from a plain ISO 8601 string.
- `tags` and `metadata` remain an array and an embedded document.

Keep in mind that many data viewers **display** these BSON types as readable text; how a viewer displays a value does not mean its stored type is a string.

### 4.3. Size and Product Limits

BSON is a format, whereas MongoDB is a database management system with its own rules. For example, MongoDB limits a standard BSON document to **16 MiB**. This is **MongoDB's per-document limit**, not a universal rule that "every document database holds at most 16 MiB."

For large payloads such as images, videos, or attachments, consider using object storage, GridFS, or an appropriate file storage solution, and keep metadata and reference keys in the document.

## 5. How Do JSON and BSON Differ?

| Criterion | JSON | BSON |
|---|---|---|
| Encoding form | Unicode text, usually transmitted as UTF-8 | Binary according to the BSON specification |
| Direct human readability | Typically human-readable in a text editor | Requires a decoder or display tool |
| Numeric types | Single `number` syntax; concrete type decided by parser | Distinguishes Int32, Int64, Double, Decimal128 |
| Temporal types | No dedicated type; typically uses string | Dedicated Date and Timestamp types |
| Identifiers | Usually string or number | Includes ObjectId and Binary |
| Binary data | Usually Base64-encoded string | Native Binary type |
| System interoperability | Broad across nearly all APIs/languages | Requires compatible BSON libraries/drivers |
| Size | Depends on data and number/string forms | Not smaller by default; depends on fields and types |
| Type fidelity across conversion | Can lose specialized types | Preserves BSON types when passed through an appropriate codec |

Example of two JSON values:

```json
{
  "count": 42,
  "amount": 19.99
}
```

A JavaScript parser normally produces two `Number` values. BSON can store `count` as Int32 and `amount` as Decimal128 if the application declares them explicitly. This choice affects arithmetic, numeric precision, and conversion behavior through drivers.

## 6. Extended JSON (EJSON): Representing BSON Types in JSON

When BSON needs to be exported or imported as text, MongoDB uses **Extended JSON**. The idea is to wrap values in objects with special keys to preserve BSON types.

### 6.1. Plain JSON Can Lose Type Information

Suppose a document in MongoDB contains:

- `_id` of type ObjectId;
- `amount` of type Decimal128;
- `createdAt` of type BSON Date;
- `externalId` of type Int64 with a very large value.

If exported naively as:

```json
{
  "_id": "507f1f77bcf86cd799439011",
  "amount": 19.99,
  "createdAt": "2026-11-14T08:30:00Z",
  "externalId": 9007199254740993
}
```

A receiving system might treat the ID and date as strings, the amount as a double, and `externalId` might get rounded in JavaScript. When written back into MongoDB, the original types are not guaranteed to be restored.

### 6.2. Canonical Extended JSON

Illustrative example:

```json
{
  "_id": {
    "$oid": "507f1f77bcf86cd799439011"
  },
  "amount": {
    "$numberDecimal": "19.99"
  },
  "itemCount": {
    "$numberInt": "2"
  },
  "externalId": {
    "$numberLong": "9007199254740993"
  },
  "createdAt": {
    "$date": {
      "$numberLong": "0"
    }
  }
}
```

In the snippet above, `createdAt` intentionally uses the **Unix epoch 1970-01-01T00:00:00Z** to illustrate `0` milliseconds; this value is not the order creation date from the earlier example.

Wrappers such as `$oid`, `$numberDecimal`, `$numberInt`, `$numberLong`, and `$date` allow an **EJSON decoder to recognize and restore BSON types**. Calling plain `JSON.parse(...)` yields ordinary JSON objects with fields named `$oid`, `$date`, etc.; it does not automatically construct an ObjectId or Decimal128.

### 6.3. Relaxed Extended JSON

Relaxed mode prioritizes readability; some values can be represented directly as JSON numbers, and dates can appear as ISO strings inside a wrapper.

```json
{
  "_id": { "$oid": "507f1f77bcf86cd799439011" },
  "itemCount": 2,
  "amount": { "$numberDecimal": "19.99" },
  "createdAt": { "$date": "2026-11-14T08:30:00Z" }
}
```

Canonical mode is generally useful when **type distinctions must be preserved during export/import**, whereas Relaxed mode is convenient for human reading and interchange. Verify whether your export/import workflow actually requires preserving Int32/Int64/Double distinctions; do not assume types are preserved just because the format looks clean.

| BSON Value | Illustrative Canonical EJSON Representation | Notes |
|---|---|---|
| ObjectId | `{"$oid":"507f1f77bcf86cd799439011"}` | Not equivalent to a plain string |
| Int32 | `{"$numberInt":"42"}` | Distinguishes 32-bit integers |
| Int64 | `{"$numberLong":"9007199254740993"}` | Avoids rounding through JS Number |
| Decimal128 | `{"$numberDecimal":"19.99"}` | Preserves decimal semantics |
| Date | `{"$date":{"$numberLong":"0"}}` | UTC milliseconds since Unix epoch |
| Binary | `{"$binary":{"base64":"AAECAw==","subType":"00"}}` | Byte payload and subtype |

EJSON does not replace a business schema definition. A special key that looks like a wrapper could carry another meaning in a plain JSON system; use **the right parser, the right EJSON specification version, and the right export/import purpose**.

## 7. Numeric Type Differences: The Most Common Source of Bugs

### 7.1. JSON Numbers Differ from Specific Numeric Types

JSON defines how numeric literals are written, such as `1`, `1.25`, or `1e6`, but does not force every language to parse them into the same machine type.

In Java:

- `int` holds a 32-bit signed integer.
- `long` holds a 64-bit signed integer.
- `double` is a binary floating-point number with precision limits.
- `BigInteger` supports arbitrarily large integers.
- `BigDecimal` supports decimal numbers with controlled decimal precision.

In JavaScript, `Number` is typically an IEEE 754 double-precision floating-point number. Integers larger than **2^53 - 1 = 9,007,199,254,740,991** can no longer be represented accurately for all integer values.

Example:

```javascript
const payload = JSON.parse('{"externalId":9007199254740993}');
console.log(payload.externalId);
// Usually prints 9007199254740992 because Number cannot preserve this integer.

console.log(Number.isSafeInteger(payload.externalId));
// false
```

If that number is an ID, being off by even 1 unit is a critical bug. For JSON APIs passing through JavaScript or systems with mismatched numeric types, large identifiers should be **transmitted as formatted strings** or using a typed format/codec.

### 7.2. Int32, Int64, and Double in BSON

In BSON:

- **Int32** is a 32-bit signed integer.
- **Int64** is a 64-bit signed integer.
- **Double** is a 64-bit binary floating-point number.
- **Decimal128** is a decimal floating-point number with finite precision.

You should not automatically treat:

```text
Int32(42)
Int64(42)
Double(42.0)
Decimal128("42")
String("42")
```

as the same stored type. Some databases, including MongoDB, compare numeric types by value in many queries; however, **strings are still not numeric types**, and conversion/serialization, client tools, and arithmetic operations follow separate rules.

For example, a document storing `quantity` as a string:

```json
{
  "quantity": "10"
}
```

is not equivalent to:

```json
{
  "quantity": 10
}
```

In string comparisons, lexicographical order can place `"10"` before `"2"`; in numeric comparisons, 10 is greater than 2. Therefore, do not use strings in place of numeric types just because they look alike.

### 7.3. Double and Monetary Amounts

Binary floating-point numbers cannot represent every decimal fraction exactly, including `0.1` and `0.2`.

```javascript
console.log(0.1 + 0.2 === 0.3);
// false
```

For monetary amounts, there are two common approaches:

1. **Decimal128 / BigDecimal** for decimal arithmetic within the type's precision limits and defined rounding rules.
2. **Integer minor units** (e.g., cents) to represent amounts with fixed subdivisions; currency and scaling factor must be explicitly specified.

Example document with Decimal128 in mongosh:

```javascript
db.payments.insertOne({
  _id: "pay-1001",
  currency: "USD",
  amount: NumberDecimal("19.99")
});
```

Equivalent in Java using `BigDecimal` and BSON `Decimal128`:

```java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("19.99");
Decimal128 bsonAmount = new Decimal128(amount);
```

For `BigDecimal` in Java, passing the string `"19.99"` avoids introducing binary double inaccuracy into the data:

```java
BigDecimal good = new BigDecimal("0.1");
BigDecimal risky = new BigDecimal(0.1);
// risky receives the exact double value passed in,
// which does not represent decimal 0.1 accurately.
```

Rounding rules, value ranges, and business precision must be defined upfront. Decimal128 provides about **34 significant decimal digits** of precision, not infinite decimal precision.

### 7.4. Store Numeric Types Consistently

If a collection has some documents storing `price` as Double, others as Decimal128, and another group as String, the system can run into issues with querying, summing, driver conversion, and comparison.

A solid design should specify:

- Which type is `price` stored as?
- Is `quantity` Int32 or Int64?
- Is `externalId` a string or a large integer?
- Are negative values and zero accepted?
- How will legacy data with different types be handled/migrated?
- Does the JSON API pass through JavaScript or any system that does not preserve Int64 precision?

## 8. Date and Time: ISO 8601 Strings vs. BSON Date

### 8.1. A String That Looks Like a Date Is Still Just a String

The following two documents are not equivalent:

```javascript
// Using a string
{ createdAt: "2026-11-14T08:30:00Z" }

// Using BSON Date in mongosh
{ createdAt: ISODate("2026-11-14T08:30:00Z") }
```

With a Date field, the database can support point-in-time comparisons and temporal indexing. With a string, the system performs text comparisons according to string rules. If all string values are normalized to the exact same fixed-width UTC format, lexicographical order may align with chronological order; however, once different time zones, sub-second precisions, or formats appear, that assumption breaks easily.

For example, two ways of writing the exact same instant:

```text
2026-11-14T08:30:00Z
2026-11-14T15:30:00+07:00
```

They represent the same point in time, yet their character strings differ. Storing dates as strings and sorting lexicographically is therefore error-prone without an extremely strict normalization contract.

### 8.2. What Does BSON Date Actually Store?

BSON Date represents a point in time as a **64-bit signed integer counting milliseconds since the UTC Unix epoch**. It does not store an associated time-zone name such as `Asia/Ho_Chi_Minh`. When displaying the value, the application can convert that instant to the user's time zone.

In Java, `Instant` represents a point on the UTC timeline; the MongoDB Java driver can work with `java.util.Date` or properly configured Java time types/codecs.

```java
import java.time.Instant;
import java.util.Date;

Instant createdAt = Instant.parse("2026-11-14T08:30:00Z");
Date bsonCompatibleDate = Date.from(createdAt);
```

Converting `Instant` to BSON Date has **millisecond resolution**. If the source data carries nanoseconds, precision finer than milliseconds is not preserved in the standard BSON Date type.

### 8.3. BSON Timestamp Is Not Date

BSON has a separate type named **Timestamp**, typically used for internal MongoDB purposes or event/changelog ordering mechanisms. It consists of a time component and an incrementing counter. Do not choose BSON Timestamp merely because a field is named `createdAt` or `updatedAt`.

For business timestamps such as order creation date or login time, you should generally use **BSON Date** or a clearly documented time convention.

### 8.4. Be Careful When Comparing Values

Assuming the `createdAt` field in the database is BSON Date, use a MongoDB query such as:

```javascript
db.orders.find({
  createdAt: {
    $gte: ISODate("2026-11-14T00:00:00Z"),
    $lt: ISODate("2026-11-15T00:00:00Z")
  }
});
```

Passing two ISO strings directly instead of BSON Date values may not yield the expected results due to the type system. The application should convert input timestamps into the **driver's Date type** before constructing the query.

## 9. Identifiers: String, ObjectId, UUID, and Large Integers

### 9.1. String and ObjectId Are Different Types

MongoDB typically generates an **ObjectId** for `_id` if the application does not provide one. An ObjectId is a 12-byte binary identifier, commonly displayed as 24 hexadecimal characters.

Example with the same hex character string:

```javascript
const textId = "507f1f77bcf86cd799439011";
const typedId = ObjectId(textId);

// Do not assume these are the same filter type.
db.products.findOne({ _id: textId });
db.products.findOne({ _id: typedId });
```

If `_id` is stored as an ObjectId, a filter using a string typically **will not match the same ID**. Parse, validate, and use the proper driver type.

### 9.2. ObjectId Is Not a Business Timestamp

An ObjectId usually embeds a creation-time component at one-second resolution, but that does not make it a completely reliable creation timestamp:

- IDs can be generated client-side before the document is saved;
- Client clocks can drift or differ;
- The timestamp component lacks sub-second resolution for multiple events within the same second;
- Global ordering across multiple machines is not always guaranteed.

Therefore, if business logic needs to query, display, or audit creation time, store a dedicated `createdAt` field of type Date.

### 9.3. UUID and Binary

A UUID typically represents 128 bits. In BSON, applications can store it as **Binary** with an appropriate subtype. In MongoDB, standard UUIDs typically use **binary subtype 4**; some legacy systems/drivers used other legacy representations.

If two services use UUIDs with different byte mappings or subtypes, the same textual UUID may not be stored as the same byte sequence. When integrating, agree on:

- String UUID or Binary UUID?
- If Binary, which subtype?
- How are drivers and `UuidRepresentation` configured?
- When transferring between Java and another language, has cross-language readability been tested?

A string UUID is easy to exchange over JSON, though it takes more characters; Binary can be more compact and provide clearer typing when supported by the system.

### 9.4. Identifiers Do Not Have to Be Numbers

Many systems generate string IDs such as `"ORD-2026-000001"`, ULIDs, or UUIDs. Choosing the type depends on ID generation, partitioning, uniqueness, import/export needs, and business rules. Do not convert an ID to a number just because it consists solely of digits.

## 10. Binary Data, Text, and Base64 Encoding

JSON has no standalone byte-array type, so APIs commonly represent binary data as **Base64 strings**:

```json
{
  "mimeType": "image/png",
  "contentBase64": "AAECAw=="
}
```

Base64 inflates size compared to raw bytes because every 3 bytes is typically encoded as roughly 4 characters (excluding other overhead). BSON has a **Binary** type to store raw bytes and a subtype directly.

Extended JSON representation of Binary:

```json
{
  "content": {
    "$binary": {
      "base64": "AAECAw==",
      "subType": "00"
    }
  }
}
```

If you store a large image inside a document:

- Every full document read pulls in a large byte payload;
- The document may hit the product's size limit;
- Updating small metadata becomes more expensive operationally when attached to a large binary blob;
- Serving images via an API is often better suited to file/object storage with access-controlled URLs.

For this reason, it is usually better to store `fileId`, `contentType`, `size`, `checksum`, and access-control metadata in the document, while keeping the file contents in an appropriate store. The final choice depends on size, load, and transactional requirements.

## 11. Null, Missing Fields, and Default Values

This is an important distinction between **data type** and **field presence**.

Consider three documents:

```javascript
{ _id: 1, phone: null }
{ _id: 2 }
{ _id: 3, phone: "" }
```

Their meanings can be:

- Document 1: the `phone` field exists and holds `null`.
- Document 2: **the `phone` field does not exist**.
- Document 3: the field exists but holds an empty string.

In MongoDB, the condition:

```javascript
db.users.find({ phone: null });
```

matches both documents with `phone: null` **and** documents missing the `phone` field. If the business logic needs to distinguish them, use the appropriate filters:

```javascript
// Field does not exist
db.users.find({ phone: { $exists: false } });

// Field exists and has value null
db.users.find({ phone: { $exists: true, $eq: null } });

// Field exists with type string (including empty string)
db.users.find({ phone: { $type: "string" } });
```

Null/missing matching rules can vary across databases or query languages. Do not assume every document system behaves identically to MongoDB.

### 11.1. APIs and Applications Need Explicit Null Conventions

In a partial update request:

```json
{
  "displayName": "An"
}
```

this may mean "update only `displayName`, leave other fields untouched." Meanwhile:

```json
{
  "displayName": "An",
  "phone": null
}
```

may mean "clear/null out `phone`," depending on the API specification. If Java code automatically populates all omitted fields with `null` in the document, the application could inadvertently wipe out data.

Distinguish **omitted**, **explicit null**, **empty string**, and **valid value** at the request, validation, and database update layers.

## 12. Arrays, Nested Documents, and Query Semantics

Document databases commonly allow fields to have array and embedded document types:

```json
{
  "orderId": "ORD-1001",
  "items": [
    { "sku": "A", "qty": 1 },
    { "sku": "B", "qty": 5 }
  ],
  "shipping": {
    "city": "Ho Chi Minh City",
    "country": "VN"
  }
}
```

A common pitfall involves predicates applied to fields inside arrays.

Suppose MongoDB holds the document:

```javascript
{
  orderId: "ORD-1001",
  items: [
    { sku: "A", qty: 1 },
    { sku: "B", qty: 5 }
  ]
}
```

The filter:

```javascript
db.orders.find({
  "items.sku": "A",
  "items.qty": { $gte: 5 }
});
```

matches because **one element** has `sku = "A"` and **another element** has `qty >= 5`.

If you want the same element to satisfy both conditions:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "A",
      qty: { $gte: 5 }
    }
  }
});
```

This is a difference in **query semantics over array structures**, not merely JSON syntax.

### 12.1. Choosing Between Embedding and Referencing

Embedding works well when child data is small, bounded in count, and frequently read together. When an array can grow to millions of elements, embedding creates huge documents, causing heavy read and write overhead.

For example, `order.items` for a typical order has a bounded size; by contrast, `product.pageViews` recording an entry per view can grow unboundedly. For page views, consider a separate events collection, a time-series model, or another suitable pattern.

### 12.2. Indexing Arrays

Some document systems, such as MongoDB, provide **multikey indexes** to index array elements. However, combining multiple array fields in an index or matching elements satisfying compound predicates follows engine-specific rules. Do not assume every nested array query uses the same index efficiently.

## 13. Types in Java and Mapping Through the MongoDB Java Driver

In a Java project, data passes through multiple layers:

```text
JSON from HTTP
     |
     v
Jackson / JSON parser
     |
     v
DTO / Java class
     |
     v
MongoDB Java Driver + codecs
     |
     v
BSON document in MongoDB
```

At each layer, type mapping must be controlled. A JSON parser can produce `Integer`, `Long`, `Double`, `BigDecimal`, or `BigInteger` depending on configuration and usage; the driver then encodes them into corresponding BSON types if supported.

### 13.1. Creating Explicitly Typed Documents in Java

The following example uses MongoDB Java Driver types (the appropriate driver dependency must be declared in the project):

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;
import java.util.List;

import org.bson.Document;
import org.bson.types.Decimal128;
import org.bson.types.ObjectId;

public class OrderDocumentExample {
    public static Document createOrder() {
        return new Document("_id", new ObjectId())
                .append("orderId", "ORD-1001")
                .append("itemCount", Integer.valueOf(2))
                .append("externalId", Long.valueOf(9_007_199_254_740_993L))
                .append("total", new Decimal128(new BigDecimal("259.90")))
                .append("createdAt", Date.from(
                        Instant.parse("2026-11-14T08:30:00Z")))
                .append("paid", Boolean.TRUE)
                .append("tags", List.of("new", "priority"));
    }
}
```

Meaning of the values:

| Java | Expected BSON with Corresponding Codec | Notes |
|---|---|---|
| `String` | String | Not automatically treated as ObjectId/Date |
| `Integer` | Int32 | Check range if source values can be large |
| `Long` | Int64 | Do not coerce to JavaScript Number when sending JSON |
| `Double` | Double | Unsuitable for monetary calculations needing exact decimals |
| `Decimal128` | Decimal128 | Subject to Decimal128 precision limits |
| `Date` | Date | UTC milliseconds |
| `ObjectId` | ObjectId | Distinct from a 24-hex-char string |
| `List<?>` | Array | Element types still matter |
| `Document` | Embedded document | Can be nested |

If you want to use Java POJOs instead of `Document`, configure codecs/serialization appropriately, especially for `Instant`, `BigDecimal`, enums, UUIDs, and custom application types. Do not assume every class maps automatically to BSON as intended.

### 13.2. Parsing JSON Does Not Automatically Create Specialized BSON Types

Suppose an API receives:

```json
{
  "createdAt": "2026-11-14T08:30:00Z",
  "total": 259.90
}
```

If code simply parses this into a generic map, `createdAt` may be a `String` and `total` may be a `Double`. To persist them with the right types, apply mapping at the application layer:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;

import org.bson.Document;
import org.bson.types.Decimal128;

// Example assuming both input variables have already been validated.
// createdAtText: "2026-11-14T08:30:00Z"
// totalText:     "259.90"

Document doc = new Document()
        .append("createdAt",
                Date.from(Instant.parse(createdAtText)))
        .append("total",
                new Decimal128(new BigDecimal(totalText)));
```

The snippet above is an illustrative mapping; `createdAtText` and `totalText` must come from a validated input layer. For money, the API should follow a convention that preserves exact decimal digits (such as a decimal string or a parser producing `BigDecimal` directly from the JSON number) rather than converting to Double first.

### 13.3. Converting Java Objects to JSON Can Lose Information

Methods such as `toJson()` in the BSON library may output Extended JSON, which differs from ordinary API JSON. Meanwhile, generic JSON serializers may turn specialized types into strings or other objects depending on configuration.

When reading/writing across multiple services, test a boundary-value suite:

- Int64 larger than `2^53 - 1`;
- Decimal128 with many decimal digits;
- Dates with time zones and milliseconds;
- ObjectId/UUID in binary form;
- null, missing fields, and nested arrays.

These cases readily expose type mismatches across conversion layers.

## 14. Other Formats: CBOR, MessagePack, Avro, Protobuf, and JSONB

Beyond JSON and BSON, document data can be encoded or stored using several other formats. Distinguish the **wire/serialization format** from the **data model the database supports for querying**.

| Format / Mechanism | Key Characteristics | Typical Use Cases |
|---|---|---|
| JSON | Text-based, human-readable, wide interoperability | REST APIs, configuration, data interchange |
| BSON | Binary, adds types like ObjectId, Decimal128, Date | MongoDB documents and BSON tooling |
| CBOR | Binary, JSON-like data model with additional values and tags | Compact protocols, IoT, binary exchange |
| MessagePack | Compact binary, supports maps/arrays, numeric types, extensions | RPC, caching, message transport |
| Apache Avro | Schema-coupled serialization; supports structured schema evolution | Event streams, data pipelines |
| Protocol Buffers | Schema-defined messages using field tags | Service-to-service RPC, events, and storage |
| JSONB | JSON storage/representation type in some RDBMSs like PostgreSQL | Querying, indexing, and updating JSON inside SQL |

Assessment:

- **JSON** is simple to integrate, but does not preserve specialized types without extra conventions.
- **CBOR/MessagePack** can be more compact or efficient on the wire for suitable payloads; type and extension interpretation must still be agreed upon.
- **Avro/Protobuf** support communication with well-defined structures and help control schema changes across services. They do not by themselves turn data into a field-queryable document database.
- **JSONB** in PostgreSQL lets you store and query JSON inside a relational system. A "JSONB" name in another product may have a different internal meaning; do not assume every type with a "B" in its name is BSON or binary-compatible with it.

For example, a Protobuf record might be defined as:

```proto
syntax = "proto3";

message OrderSummary {
  string order_id = 1;
  int64 external_id = 2;
  string amount_decimal = 3;
  int64 created_at_epoch_millis = 4;
}
```

Here, field numbers govern encoding; `amount_decimal` is chosen as a string by example convention, and the timestamp is epoch milliseconds. Protobuf does not include a built-in "MongoDB Decimal128" just because an application handles money. Whatever schema and encoding you choose, document the data contract explicitly.

### 14.1. Document Database Does Not Mean BSON

Some products store or represent documents as JSON, some have their own proprietary types, and some use BSON. For example:

- MongoDB is tightly tied to BSON and Extended JSON.
- Couchbase uses a JSON document model with its own type, indexing, and query rules.
- DynamoDB has an attribute structure with types such as String, Number, Binary, Map, List, and Set; its wire JSON format may include type descriptors rather than plain JSON documents.
- Firestore has its own defined value types, including timestamp, reference, geopoint, array, and map.

Therefore, the best way to design an application is to consult the **official type system of the exact database** rather than assuming all document stores handle BSON or JSON identically.

## 15. Data Types Directly Affect Queries and Indexes

Type-related bugs often surface only once real data grows or multiple services write to the same collection.

| Scenario | Potential Bug | Prevention Strategy |
|---|---|---|
| `createdAt` stored sometimes as string, sometimes as Date | Range filters miss results or sort incorrectly | Standardize on Date type and migrate legacy data |
| `_id` stored as ObjectId while API sends string | ID lookups fail to find the document | Parse and validate string to ObjectId |
| `amount` mixes Double and Decimal128 | Inconsistent arithmetic/serialization results | Standardize on one decimal type and rounding rule |
| 64-bit ID passes through JS Number | Precision loss on IDs | Transmit as string or typed serialization |
| `phone` null and missing are conflated | Incorrect updates/deletes or inaccurate reports | Clearly separate null, missing, and empty string |
| Array has multiple elements | Filters may match across different elements | Use `$elemMatch` or equivalent syntax |
| UUID stored with differing subtypes/byte orders | Cross-driver reads produce different IDs | Standardize subtype and UUID representation |
| Very large binary payloads embedded in documents | Expensive reads/writes, hitting document size limits | Offload to file/object storage, keep metadata |

### 15.1. Sorting Can Be Affected by Types

If a field holds mixed values:

```javascript
{ score: 2 }
{ score: "10" }
{ score: 15 }
{ score: null }
```

the sort result cannot be interpreted as "all documents sorted numerically ascending." The engine defines an ordering across different BSON types, and strings are compared lexicographically. Use consistent types and appropriate indexes.

### 15.2. Indexes Cannot Fix Mistyped Data

An index built on `amount` does not automatically convert the string `"19.99"` into Decimal128. If data already has mixed types, you need a cleanup and conversion plan before or alongside application updates.

### 15.3. Validation Does Not Equal a Rigid SQL Table Schema

Documents can be flexible, yet applications should still enforce a **schema contract**. MongoDB can validate conditions using a validator; illustrative example:

```javascript
db.createCollection("payments", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["orderId", "amount", "createdAt"],
      properties: {
        orderId: { bsonType: "string" },
        amount: { bsonType: "decimal" },
        createdAt: { bsonType: "date" }
      }
    }
  }
});
```

This example specifies:

- `orderId` must be a string;
- `amount` must be Decimal128;
- `createdAt` must be a BSON Date;
- all three fields must be present.

This validator uses **MongoDB's `$jsonSchema` syntax with `bsonType`**; do not confuse it with standard JSON Schema or assume every document database supports identical syntax. Validation rules do not replace business-logic checks (amount bounds, order states, authorization, uniqueness, etc.).

## 16. Designing Schemas When Data Evolves Over Time

Document databases allow documents in the same collection to have different structures. That flexibility is useful, but it also creates risk when old and new versions coexist.

Example:

**Version 1:**

```json
{
  "schemaVersion": 1,
  "orderId": "ORD-1001",
  "total": "259.90",
  "createdAt": "2026-11-14T08:30:00Z"
}
```

**Version 2:**

```javascript
{
  schemaVersion: 2,
  orderId: "ORD-1001",
  total: NumberDecimal("259.90"),
  createdAt: ISODate("2026-11-14T08:30:00Z")
}
```

Both documents represent the same semantics but use different types. If new code assumes `total` is always Decimal128, it may error or miscalculate on legacy string documents.

A transition process can include:

1. **Define the new type contract** and align API, application, driver, and database.
2. **Audit existing shapes**: which fields are missing, null, string, number, or Date?
3. **Deploy compatible read code** during the transition period if needed.
4. **Write new data using the target standard**; stop producing legacy types.
5. **Backfill/migrate legacy data** with controlled operations and error logging.
6. **Enable validation** with an appropriate policy once data and producers are compliant.
7. **Remove legacy read paths** after data and integrations are fully migrated.

Avoid treating a field rename or type change as a minor tweak. Filters, indexes, sorts, aggregations, APIs, and message streams can all be affected.

### 16.1. Never Coerce Types Unconditionally

For instance, `amount = "N/A"`, `amount = ""`, and `amount = "259.90"` are all strings, yet only one is a valid monetary amount. Migrations need rules for unconvertible values instead of silently replacing them with `0` and corrupting reports.

Similarly, a timezone-less timestamp string such as `"2026-11-14 08:30:00"` cannot be accurately converted to a UTC instant without knowing the original time-zone convention.

## 17. End-to-End Example: Designing a Safe Order Document

An order model might choose:

| Field | Recommended Type | Reason |
|---|---|---|
| `_id` | ObjectId or consistent string ID | Identifier key |
| `orderId` | String | Business order code with its own format |
| `customerId` | String or same ID type as customers collection | Easy querying and referencing |
| `total` | Decimal128 | Money with decimal arithmetic |
| `currency` | String | Currency code with validation rules |
| `createdAt` | Date | Querying and sorting by timestamp |
| `itemCount` | Int32 | Count within expected range |
| `items` | Bounded array of embedded documents | Line details read alongside the order |
| `schemaVersion` | Int32 | Managing structural evolution |
| `receiptFileId` | String/ObjectId depending on file store | Reference to large content stored separately |

In mongosh:

```javascript
db.orders.insertOne({
  _id: new ObjectId(),
  schemaVersion: NumberInt(2),
  orderId: "ORD-1001",
  customerId: "U42",
  total: NumberDecimal("259.90"),
  currency: "USD",
  createdAt: ISODate("2026-11-14T08:30:00Z"),
  itemCount: NumberInt(2),
  items: [
    {
      sku: "BOOK-01",
      quantity: NumberInt(2),
      unitPrice: NumberDecimal("129.95")
    }
  ],
  receiptFileId: "receipt-ORD-1001"
});
```

Querying by timestamp and customer:

```javascript
db.orders.createIndex({
  customerId: 1,
  createdAt: -1
});

db.orders.find({
  customerId: "U42",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}).sort({ createdAt: -1 }).limit(20);
```

This section focuses on **data types**. Other critical constraints—such as consistency of `total` against the sum of line items, duplicate payment prevention, and preserving order state transitions—still require proper transaction design and business-logic checks.

### 17.1. What Should the JSON API Expose?

An API can use human-readable JSON:

```json
{
  "orderId": "ORD-1001",
  "total": "259.90",
  "currency": "USD",
  "createdAt": "2026-11-14T08:30:00Z",
  "itemCount": 2
}
```

Here, `total` is a string **by API contract**, preserving exact decimal digits across platforms; the application layer converts it to `BigDecimal` and the driver writes `Decimal128`. `createdAt` is an ISO 8601 string **at the API**, while stored as a BSON Date in the database. The two layers do not have to share the same format, as long as the mapping is clearly defined and consistent.

If you choose to return `total` as a JSON number, you must still clarify precision and how each client's parser behaves. There is no single best format for all APIs; the criterion is preserving the semantics and conversions required by the business.

## 18. Common Misconceptions

**"Document databases store JSON, so every field has one of the six JSON types."** False for systems with BSON or different type sets. MongoDB has Int32, Int64, Decimal128, ObjectId, Date, Binary, and other specialized types.

**"BSON always uses fewer bytes than JSON because it is binary."** False. BSON includes type metadata and structural framing, so it can be larger or smaller depending on the data. Compression is a separate mechanism.

**"As long as a date string is in ISO format, the database understands it as a Date."** False. Strings and BSON Dates are different types; an explicit codec or conversion is required.

**"A JSON number accurately represents every 64-bit integer."** False. JSON syntax lets you write large numbers, but parsers such as JavaScript `Number` can lose precision.

**"ObjectId is a 24-character hex string."** False. The hex string is a display representation of a 12-byte BSON identifier; typed matching in the database must use an ObjectId value.

**"Decimal128 is the same as Double, just with more bytes."** False. Decimal128 uses decimal floating-point representation to preserve decimal values within finite precision, whereas Double is binary floating-point.

**"Having a null field is equivalent to missing the field."** False at the document structure level. Certain queries may match both under their own semantics; business logic must distinguish them.

**"Any JSON library automatically understands Extended JSON."** False. Standard JSON parsers read wrappers like `$oid` or `$date` as ordinary objects; a dedicated EJSON decoder is needed to restore BSON types.

**"The serialization format determines query capabilities."** Only partially. Indexes, data modeling, storage engines, query APIs, sharding strategies, and consistency guarantees determine actual query capabilities.

## 19. Practice Exercises

### Exercise 1 — Type Classification

Examine the JSON:

```json
{
  "id": "507f1f77bcf86cd799439011",
  "count": 12,
  "amount": "199.90",
  "createdAt": "2026-11-14T08:30:00Z",
  "attachment": "AAECAw==",
  "tags": ["new", "sale"]
}
```

**Question:** Does a JSON parser automatically recognize `id` as ObjectId, `amount` as Decimal128, `createdAt` as Date, or `attachment` as Binary?

**Hint:** No. These are all strings at the JSON layer; `count` is a JSON number, and `tags` is an array. To restore BSON types, you need a mapping contract and the appropriate conversion/codec.

### Exercise 2 — Large Numeric Values

An API receives:

```json
{
  "externalId": 9007199254740993
}
```

A JavaScript application parses it with `JSON.parse` and sends it back.

**Question:** What is the risk, and how should the contract be designed?

**Hint:** Large integer precision can be lost because the value exceeds `Number.MAX_SAFE_INTEGER`. Use a string identifier or a serialization/typed-parser approach that preserves Int64 before converting to the target database type.

### Exercise 3 — Time-Based Queries

A collection contains two documents:

```javascript
{ _id: 1, createdAt: "2026-11-14T08:30:00Z" }
{ _id: 2, createdAt: ISODate("2026-11-14T08:30:00Z") }
```

**Question:** Why can the same filter query `createdAt >= ISODate(...)` treat these two documents differently?

**Hint:** One document holds a string, while the other holds a BSON Date. Comparators and query predicates distinguish types; data must be standardized and migrated.

### Exercise 4 — Null and Missing

Given:

```javascript
{ _id: 1, email: null }
{ _id: 2 }
{ _id: 3, email: "" }
```

**Question:** How do you find only the documents **without an `email` field** in MongoDB?

**Hint:**

```javascript
db.users.find({ email: { $exists: false } });
```

### Exercise 5 — Java and Monetary Amounts

Consider:

```java
BigDecimal a = new BigDecimal(0.1);
BigDecimal b = new BigDecimal("0.1");
```

**Question:** Why is `b` usually better when starting from a business decimal value?

**Hint:** `a` is constructed from a Double value that only approximates `0.1`; `b` is constructed directly from the decimal string. When writing to BSON, it can be converted to Decimal128 if the range and precision fit.

### Exercise 6 — Choosing a Format Across Services

A Java service publishes events to a queue; another service uses JavaScript, and a third uses Go. The event contains a UUID, a 64-bit integer, a Decimal, and a timestamp.

**Question:** What must the teams agree upon regardless of whether they choose JSON, BSON, Avro, or Protobuf?

**Hint:** Field names and meanings, numeric types, precision, time zone/time units, UUID/ID representation, null/missing semantics, rules for adding/removing fields, and schema versioning. Serialization technology by itself does not replace a data contract.

## 20. Conclusion

In the document model, **JSON is a flexible and ubiquitous text format**, whereas **BSON is a binary representation with additional specialized data types** such as ObjectId, Int32, Int64, Decimal128, Date, and Binary. Other formats like CBOR, MessagePack, Avro, and Protobuf address specific interchange or schema-constraint needs; they do not by themselves determine how a database engine can query documents.

When designing a document database, the core guarantee is that **values are interpreted accurately from the API, through the application and driver, all the way to stored data**. Numeric types must preserve the required precision; timestamps must carry unambiguous semantics; identifiers must use the right type; null and missing fields must be distinguished; and arrays and nested documents must be queried with the right operators. When these rules are established early, the flexibility of the document model becomes an advantage while keeping data under control across application versions.
