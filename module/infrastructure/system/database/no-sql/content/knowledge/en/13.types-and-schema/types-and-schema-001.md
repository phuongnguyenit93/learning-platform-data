# Storage-Level Schema, Application-Level Schema, and Data Contracts

## 1. Is NoSQL Schemaless, or Does the Schema Live in Multiple Places?

A common misconception is: **“NoSQL is schemaless, so we can just store arbitrary JSON and figure it out later.”** That understanding is only partially true. Many document databases do not enforce that every record in the same collection has the exact same structure; a key–value store may only know the key and the byte sequence of the value. However, that **does not eliminate rules about field names, data types, identifiers, timestamps, and business behavior**.

Suppose an orders collection contains two documents:

~~~json
{
  "orderId": "O1001",
  "status": "PAID",
  "totalVnd": 450000,
  "createdAt": "2026-11-14T03:00:00Z"
}
~~~

~~~json
{
  "orderId": "O1002",
  "status": "paid",
  "totalVnd": "450,000 VND",
  "createdAt": "yesterday"
}
~~~

The database can accept both if no validator is configured. However, the application cannot simply sum total revenue, compare statuses, or sort by date because the same fields carry **different types and conventions**.

In NoSQL design, it is important to distinguish **three schema layers**:

1. **Storage schema:** in what shape, types, keys, indexes, and policies is data stored in the database?
2. **Application/domain schema:** how does the program understand entities, business rules, and valid operations?
3. **Data contract:** which fields do clients, services, and consumers agree to send/receive, with what types and meaning, and for how long?

All three layers describe the same business domain, yet **they do not need to have identical structures**. For example, a create-order request must not contain an amount decided by the client, whereas the domain `Order` must have a calculated total, and storage may also persist database-specific metadata.

## 2. The Big Picture of the Three Schema Layers

~~~mermaid
flowchart TD
    C["Client or partner system"] -->|"HTTP JSON / API contract"| A["DTO + validation at API boundary"]
    A --> B["Domain / Application service"]
    B --> M["Repository + storage mapper"]
    M --> D[("NoSQL storage")]
    B --> O["Outbox / domain event"]
    O --> E["Event contract / message broker"]
    E --> R["Consumer / read projection"]
    R --> P[("Search / cache / analytics")]
~~~

A single feature can pass through multiple types:

~~~text
Client JSON
   -> CreateOrderRequest
   -> CreateOrderCommand
   -> Domain Order
   -> OrderDocument
   -> BSON in MongoDB

Domain Order
   -> OrderResponse sent to client
   -> OrderCreated event sent to consumer
~~~

At each arrow, there may be **mapping, validation, or type conversion**. These steps are not merely boilerplate: they protect the boundary between external data, business behavior, and internal storage representation.

### 2.1. Three Questions That Must Not Be Conflated

| Layer | Core question | Example |
| --- | --- | --- |
| Storage | How does the database accept a record and by which key is it accessed? | `orders` collection has index `(tenantId, orderId)` |
| Application | What does a valid Order state mean? | Do not allow transitioning `CANCELLED` to `PAID` unconditionally |
| Contract | What can the client see/send? | `POST /orders` only accepts `customerId` and `items` |

A field that is valid under **JSON Schema** is not necessarily valid under business rules. A valid state in the domain is not necessarily permitted to be exposed via the API. A document that is valid when written to the database is not necessarily indexed for efficient querying.

## 3. Storage Schema: The Data Structure the Database Actually Manages

**Storage schema** is not just a list of fields. It typically includes:

- Namespace: database, keyspace, collection, table, bucket, or key naming convention.
- Structure: document, row, value, node/edge, nested array, map.
- Identifiers: primary key, unique key, partition key, sort/clustering key.
- Storage types: string, number, integer, timestamp, BSON Decimal128, binary...
- Indexes serving access patterns.
- Validation and constraints supported by the engine.
- Retention, TTL, tombstones, version, and internal metadata.
- Sharding/replication rules, when they affect keys and queries.

Depending on the product, the storage schema may be **explicitly declared**, **partially enforced**, or **kept mostly in application conventions**.

### 3.1. Storage Schema Across NoSQL Families

| NoSQL Family | What typically needs to be designed | Example |
| --- | --- | --- |
| Key–value | Key naming, value structure, TTL, serializer, secondary lookup paths | `order:T01:O1001` |
| Document | Collection, fields, BSON/JSON types, indexes, validator | `orders` with `lines` array |
| Wide-column | Keyspace/table, column types, partition/clustering keys | `orders_by_customer_day` |
| Graph | Node labels, relationship types, properties, indexes/constraints | `Person -PLACED-> Order` |
| Search | Field mapping, analyzer, keyword/text, indexing and sorting | `title.text`, `tenantId.keyword` |

There is no single storage schema that fits all cases. **Keys and query patterns** are a critical part of NoSQL design, sometimes even more important than listing attributes.

## 4. Storage Schema Example with MongoDB

Consider an order belonging to tenant `T01`:

~~~javascript
{
  _id: ObjectId("6735cbd8a7d1e9f58b320001"),
  tenantId: "T01",
  orderId: "O1001",
  customerId: "C08",
  status: "PENDING",
  lines: [
    {
      sku: "P10",
      quantity: 2,
      unitPriceVnd: NumberLong("225000")
    }
  ],
  totalVnd: NumberLong("450000"),
  currency: "VND",
  createdAt: ISODate("2026-11-14T03:00:00Z"),
  updatedAt: ISODate("2026-11-14T03:00:00Z"),
  version: NumberLong("1"),
  schemaVersion: 2
}
~~~

This is a **mongosh/BSON representation**, not pure JSON. `ObjectId`, `NumberLong`, and `ISODate` are types/expressions that the application may need to map when sending data as HTTP JSON.

Decisions at the storage layer:

- **_id** is the internal document ID; **orderId** is the stable business ID.
- **lines** is embedded because an order is usually read together with its line items.
- **unitPriceVnd** is the price at the time the order was placed, not the current product price.
- **tenantId** is stored to scope queries and enforce data isolation boundaries.
- **version** is the state revision for concurrent updates; **schemaVersion** describes the document shape.
- **totalVnd** is an integer in Vietnamese Dong, avoiding ambiguity between binary floating-point numbers and currency units.

### 4.1. Indexes Are Also Schema

Example index for the business key:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
~~~

And an index for the order history screen:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  orderId: 1
});
~~~

These two indexes serve **two different access patterns**: looking up an exact order and browsing history by customer/time.

If the collection is sharded, you must verify the limitations of unique indexes, the shard key, and the scope of uniqueness guarantees in the actual topology; do not assume any unique index preserves uniqueness across arbitrary partitioning schemes.

### 4.2. Database Validators Protect Basic Types

MongoDB supports validation using **$jsonSchema**. A minimal example when creating a new collection:

~~~javascript
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "tenantId",
        "orderId",
        "customerId",
        "status",
        "totalVnd",
        "createdAt"
      ],
      properties: {
        tenantId: { bsonType: "string" },
        orderId: { bsonType: "string" },
        customerId: { bsonType: "string" },
        status: {
          enum: ["PENDING", "CONFIRMED", "CANCELLED"]
        },
        totalVnd: { bsonType: "long" },
        createdAt: { bsonType: "date" }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

This command illustrates creating a **new collection**. For an already running collection, changing a validator requires the appropriate administrative command and consideration of existing data.

A validator helps block some records with missing fields or wrong types, but it **cannot know on its own** whether `totalVnd` accurately sums the `lines`, whether payment has been confirmed, whether the caller is authorized for the tenant, or whether two concurrent updates violate business state transitions.

## 5. In Key–Value or Wide-Column Stores, Storage Schema Takes a Different Shape

### 5.1. Key–Value: Key Conventions Are Part of the Schema

~~~text
Key: order:T01:O1001

Value:
  {"schemaVersion":2,"status":"PENDING","totalVnd":450000,...}

Retention:
  official orders must not auto-expire like session cache
~~~

If the database sees the value purely as a byte sequence, **the actual schema lives in the serializer/deserializer and key conventions**. You must define:

- How to escape key components to prevent collisions.
- Whether the value uses JSON, MessagePack, Protobuf, or another format.
- Serialization versioning and how old values are read.
- Whether the engine supports range/prefix scans, or if keys are hashed.
- What secondary structures are needed to list a customer's orders.
- TTL, backup, and deletion rules.

You cannot assume all keys prefixed with `order:T01` can be queried efficiently by prefix if the engine only supports exact lookups.

### 5.2. Wide-Column: Keys Determine How Data Is Grouped

Cassandra example for a read model:

~~~sql
CREATE TABLE orders_by_customer_day (
    tenant_id text,
    customer_id text,
    order_day date,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, order_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

This table serves queries by **tenant + customer + day**, reading the newest orders first. This may be an **order history projection**, not necessarily the transactional source containing full order data.

Changing a field in the application does not automatically change the partition key. If you need to query by `status` across a whole tenant, you may need an index or another table/projection. With Cassandra, the CQL schema and partition/clustering rules are all storage-level decisions.

### 5.3. Graph: Schema Lives in Labels, Relationships, and Constraints

Example:

~~~text
(Customer {customerId: "C08"})
       -[:PLACED]->
(Order {orderId: "O1001", status: "PENDING"})
~~~

The application must standardize labels, relationship types, relationship directions, IDs, and constraints. Not having SQL-style foreign key constraints does not mean relationships can be created arbitrarily without conventions.

## 6. Application Schema: Structure and Meaning Inside the Program

**Application schema** describes the objects and states that the source code understands:

- Domain entities/aggregates, value objects, and enums.
- Commands, internal DTOs, and service inputs/outputs.
- Validity constraints on state and behavior.
- Input validation, business rules, and authorization.
- Mappers connecting the database to the domain and the domain to APIs/events.
- Defaulting rules, legacy handling, and optimistic concurrency.

The key point is that **a domain object is not just a copy of a database document**. The domain may carry behavior that the document does not represent directly; the document may contain operational metadata that the domain does not need to know about.

### 6.1. Distinguishing CreateOrderRequest, Order, and OrderDocument

~~~text
CreateOrderRequest:
  customerId
  items[{sku, quantity}]

Domain Order:
  tenantId, orderId, customerId
  lines[{sku, quantity, unitPriceVnd}]
  totalVnd, currency, status
  createdAt, version, state transition rules

Storage OrderDocument:
  _id, tenantId, orderId, customerId
  lines, totalVnd, status, createdAt
  version, schemaVersion, storage metadata
~~~

The client is only allowed to choose **valid products and quantities**. Prices, totals, tenant, and initial status are the server's responsibility. If you accept a raw document from the request and write it straight to the database, a client could try sending `status=CONFIRMED` or `totalVnd=0`.

### 6.2. Java Record Illustrating an Input DTO

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.util.List;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid LineRequest> items
) {
    public record LineRequest(
        @NotBlank String sku,
        @Min(1) int quantity
    ) {}
}
~~~

This is Java syntax with Jakarta Bean Validation. Annotations only take effect when **validation is triggered** at the appropriate boundary; defining the record does not automatically validate every instantiation.

The input above does not include `totalVnd`, `status`, or `tenantId`. The application service layer must obtain the tenant from the authenticated identity, read authoritative prices, and compute the total.

### 6.3. The Domain Model Protects Invariants

A domain `Order` may have invariants such as:

~~~text
Order:
  lines is non-empty
  each quantity > 0
  each unitPriceVnd >= 0
  totalVnd is calculated from price snapshot, taxes/discounts if any
  initial status = PENDING
  only transition status according to a valid state machine
  version increments upon successful update
~~~

Not all of those rules can be checked with JSON Schema. For instance, confirming payment requires a result from an authoritative payment source; updating inventory requires a transaction/conditional write mechanism; some invariants span **across multiple records or services**.

### 6.4. Value Objects Clarify Data Semantics

~~~java
public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}

public record MoneyVnd(long amount) {
    public MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }
    }
}
~~~

**MoneyVnd** explicitly represents the unit as Vietnamese Dong, helping prevent accidental mixing with USD or floating-point numbers. For multi-currency applications, use a value object with explicit currency, amount, and minor units/rounding policies.

### 6.5. Concurrent Updates Must Rely on Real Guarantees

Two requests read `Order` version 5, then one request confirms it and the other cancels it. Checking only in memory is not enough to prevent both from writing.

~~~text
UPDATE Order
SET status = CONFIRMED, version = 6
WHERE orderId = O1001
  AND version = 5
  AND status = PENDING
~~~

This is **pseudocode** describing compare-and-set / optimistic concurrency, not a universal statement across all NoSQL engines. You must use conditional writes or transactions that the engine guarantees to execute atomically within the corresponding scope.

## 7. Data Contract: The Structure Guaranteed at System Boundaries

A **data contract** is the agreement between producer and consumer on the payload exchanged across:

- HTTP REST or GraphQL APIs.
- gRPC or other RPCs.
- Events over a message broker.
- Batch files in CSV/JSON/Parquet.
- CDC feeds, data lakes, or integration APIs.

A good contract does not merely list field names; it also specifies:

| Contract aspect | Example |
| --- | --- |
| Fields and types | `orderId` is string, `totalVnd` is int64 |
| Required/optional | `orderId` required, `note` optional |
| Meaning and units | `totalVnd` is the amount in VND, not USD |
| Date-time | `createdAt` is an ISO 8601 UTC instant |
| Enum | Which values `status` accepts; how unknown values are handled |
| Versioning | Which changes are compatible, deprecation window |
| Errors | HTTP 400/409/404 and error payload structure |
| Retry/idempotency | Can a request be resent with the same ID? |
| Consistency | Does the response confirm the authoritative source or only queue acceptance? |
| Permissions | Which fields are exposed to which roles |

**Using the same field name does not guarantee the same meaning.** A field `price=100` could mean VND, USD cents, or tax-inclusive price. The contract must state units and rules explicitly.

## 8. Example of an API Contract Differing from the Storage Document

An HTTP response might look like:

~~~json
{
  "orderId": "O1001",
  "customerId": "C08",
  "status": "PENDING",
  "items": [
    {
      "sku": "P10",
      "quantity": 2,
      "unitPriceVnd": 225000
    }
  ],
  "totalVnd": 450000,
  "currency": "VND",
  "createdAt": "2026-11-14T03:00:00Z"
}
~~~

This response **does not return** MongoDB's `_id`, internal `tenantId`, storage `schemaVersion`, `migrationMarker`, or unnecessary operational fields. If the API needs to expose `tenantId`, that must be an intentional design decision, not an accidental side effect of serializing the entire document.

Abbreviated OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order detail
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
components:
  schemas:
    OrderResponse:
      type: object
      required: [orderId, status, totalVnd, currency, createdAt]
      properties:
        orderId:
          type: string
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
        totalVnd:
          type: integer
          format: int64
          minimum: 0
        currency:
          type: string
          const: VND
        createdAt:
          type: string
          format: date-time
~~~

This is an illustrative contract snippet, not a complete API specification. A real API must define `items`, authentication, errors, visibility, responses when an order is not found, and related conditions. Support for JSON Schema/OpenAPI keywords must be verified against the specific generator/validator version in use.

### 8.1. Why Should DTOs Not Depend Directly on the Database?

Suppose the database renames **customerId** to **customerKey** to fit a new index. If the response serializes the persistence entity directly, an internal change could cause clients to stop seeing `customerId`.

With a mapper:

~~~text
Storage:
  customerKey = "C08"

Mapper:
  customerId = storage.customerKey

HTTP API:
  customerId = "C08"
~~~

The API can remain stable while storage evolves. Similarly, the API can add a new field without forcing every collection to store that field if it can be safely computed from the domain.

## 9. An Order Creation Flow Across All Three Schema Layers

### Step 1 — Client Sends Request

~~~json
{
  "customerId": "C08",
  "items": [
    {"sku": "P10", "quantity": 2}
  ]
}
~~~

### Step 2 — Application Creates Order

~~~text
1. Authenticate identity and obtain authoritative tenantId.
2. Validate customerId, SKU, quantity, and purchase permissions.
3. Read authoritative prices and product information.
4. Create line-item snapshots and compute totalVnd.
5. Set status to PENDING, assign orderId.
6. Persist using an appropriate transaction/conditional write.
7. Build response according to the HTTP contract.
8. Emit event reliably if downstream systems need to know.
~~~

### Step 3 — Storage Receives OrderDocument

~~~text
_id, tenantId, orderId, customerId
lines, totalVnd, currency, status
createdAt, updatedAt
version, schemaVersion
~~~

### Step 4 — HTTP Response Returns Public Data

~~~text
orderId, customerId, items
totalVnd, currency, status, createdAt
~~~

### Step 5 — Event Notifies Consumers via a Separate Contract

~~~json
{
  "eventId": "EVT-1001",
  "eventType": "OrderCreated",
  "eventSchemaVersion": 1,
  "aggregateId": "O1001",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-14T03:00:00Z",
  "payload": {
    "orderId": "O1001",
    "customerId": "C08"
  }
}
~~~

An **OrderCreated** event only means the order has been created according to the contract; it does not mean **OrderPaid** or **OrderConfirmed**. Consumers must understand which business state each event corresponds to.

## 10. Type Conversions Between BSON, Java, and JSON

| Meaning | Storage | Java application | JSON contract |
| --- | --- | --- | --- |
| Business ID | string / text / encoded key | `String`, `OrderId` | string |
| MongoDB internal ID | `ObjectId` | `ObjectId` or wrapper at repository | Usually not exposed |
| Absolute point in time | BSON Date / timestamp | `Instant` | ISO 8601 UTC string |
| Calendar date | date or formatted string | `LocalDate` | string format date |
| VND money | BSON int64 / CQL bigint | `long`, `MoneyVnd` | integer int64 or specified string |
| Fractional currency | Decimal128/decimal or integer minor units | `BigDecimal` + `Currency` | decimal string or contract format |
| Status | string | enum/state machine | string enum |
| Order lines | array/list | `List<OrderLine>` | JSON array |
| Version | integer/long | `long` | number or string per contract |
| Absence | absent/null | nullable/`Optional`/tri-state | optional, null, empty must be distinguished |

### 10.1. Money Should Not Arbitrarily Use Floating-Point

Binary floating-point types such as `double` do not represent all decimal numbers accurately. When adding or subtracting money, unit and precision must be defined:

- For VND, integer **Dong** can be used if the value range is sufficient.
- For currencies with fractional units, integer minor units or exact decimal types can be used.
- Every calculation must follow explicit rounding and currency rules.

A field `amount=100` without a specified unit is a major source of contract bugs.

### 10.2. Large Numbers Over JavaScript

A Java `long` can hold integers beyond the safe precision range of JavaScript `Number`. If a contract sends `int64` as a JSON number, JavaScript consumers must be designed to handle the actual value range. For values that may exceed **Number.MAX_SAFE_INTEGER**, you can choose a **string** representation with a well-defined format.

Do not send a number sometimes and a string other times just because a value exceeds a threshold; changing the type is a schema change and must be communicated.

### 10.3. Timestamps Must Carry Time Semantics

Two strings:

~~~text
2026-11-14T10:00:00+07:00
2026-11-14T03:00:00Z
~~~

represent the same **instant**. However, **2026-11-14 10:00** without a timezone is ambiguous. Define clearly:

- Instant or local date/local datetime?
- Are offsets allowed or is UTC required?
- Millisecond or microsecond precision?
- How to deserialize and compare?

Do not use user-locale display timestamps as sort/range keys without normalization.

### 10.4. Missing, Null, and Empty Are Not Necessarily the Same

~~~json
{}
~~~

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

In a PATCH API, you can specify:

- **Missing:** leave `note` unchanged.
- **Null:** clear the `note` value.
- **Empty string:** set `note` to an empty string or return a validation error.

If the framework deserializes both missing and null to the same Java value, a dedicated mechanism is needed to preserve the distinction when the contract requires it.

### 10.5. Adding a New Enum Value Can Also Be a Breaking Change

An old client understands **PENDING / CONFIRMED / CANCELLED**. The server adds **ON_HOLD**. The JSON type is still a string, yet client code using a closed enum may fail when encountering `ON_HOLD`.

You must decide: is the enum treated as open with an **UNKNOWN** branch, or does adding a value require API versioning/coordinated rollout? Do not equate JSON type compatibility with business compatibility.

## 11. Schema-on-Write vs. Schema-on-Read

**Schema-on-write** validates or normalizes structure at write time. **Schema-on-read** interprets the shape at read time, potentially based on the record's version or shape.

~~~text
Schema-on-write:
  input -> validate + normalize -> persist

Schema-on-read:
  input -> persist
  reader -> detect version/shape -> map to domain
~~~

These two strategies are not mutually exclusive:

- MongoDB allows flexible documents yet can enforce a schema validator.
- Cassandra has an explicit column schema, yet the application still has to understand semantics and handle legacy data conversion.
- Legacy JSON data can be upcast on read even when new records are validated on write.
- An event log may use a schema registry, yet consumers must still process older versions within the retention window.

**Schema-on-read does not mean every reader is free to interpret data however it wants.** Contracts regarding meaning and units must still remain consistent.

## 12. Schema Evolution: Why Small Changes Can Have Large Impacts

In a running system, all of the following can exist simultaneously:

~~~text
Document v1: millions of old records
Document v2: newly created records
Service A: old code still running
Service B: new code already deployed
Event v1: still in queue or archive
Search index: partially reindexed
Mobile client: has not upgraded API version yet
~~~

**Schema evolution** is changing a structural definition or contract. **Data migration** is transforming already stored data to be compatible with the new definition. The two are related, not identical:

- Adding an optional field to a model might not require updating all old documents immediately.
- Turning a string field into an object structure may require a mapper/backfill.
- Changing a partition key may require creating a new table/index and shifting reads/writes.
- Changing the meaning of the same field can silently corrupt reports without raising any parse errors.

Therefore, changes must be evaluated from the perspective of **writers, readers, old records, new records, and related projections**.

## 13. Backward, Forward, and Full Compatibility

With a producer writing data and a consumer reading data:

- **Backward compatibility:** a new reader can read data produced by an old writer.
- **Forward compatibility:** an old reader can read data produced by a new writer.
- **Full compatibility:** both directions are satisfied within the defined scope.

Schema registries may apply detailed definitions referencing either the immediately preceding version or all historical versions; you must check the specific policy and semantics of the tool in use.

### 13.1. Adding an Optional Field

Payload v1:

~~~json
{"orderId": "O1001", "status": "PENDING"}
~~~

Payload v2:

~~~json
{
  "orderId": "O1001",
  "status": "PENDING",
  "note": "Deliver during business hours"
}
~~~

A new reader can usually read v1 if `note` is optional and has a rule for when it is absent. An old reader **can** read v2 if it tolerates unknown fields. However, if it rejects undeclared properties, adding `note` still causes failures.

Therefore, **“adding an optional field is always safe”** is false unless consumer behavior is verified.

### 13.2. Changing a Type Causes Read/Write Failures

Changing from:

~~~json
{"totalVnd": 450000}
~~~

to:

~~~json
{"totalVnd": "450000"}
~~~

is a contract change even though the two values look similar. Consumers parsing an integer or performing arithmetic can break. You may need a new field, a mapper supporting both forms, or explicit versioning.

### 13.3. Renaming a Field Is Not a Simple Label Swap

Renaming **customerId** to **buyerId** can affect queries/indexes, serializers, events, batches, APIs, and clients. If the semantics remain the same, you can use read aliases, maintain the old field temporarily, and backfill later.

### 13.4. Changing Meaning While Keeping the Type Is Even More Dangerous

A field **totalVnd** originally meant item total before shipping, and is later repurposed as total payable including tax/fees. Even though the schema remains an integer, reporting consumers can miscalculate.

If semantics change significantly, consider introducing a new field such as **payableAmountVnd** and documenting the version rather than silently reusing the old name.

## 14. Expand – Migrate – Contract: A Safer Schema Change Workflow

Example legacy document:

~~~json
{
  "orderId": "O1001",
  "addressText": "12 Street A, District B"
}
~~~

The new design wants to transition to:

~~~json
{
  "orderId": "O1001",
  "shippingAddress": {
    "line1": "12 Street A",
    "district": "District B",
    "countryCode": "VN"
  }
}
~~~

Do not delete **addressText** immediately while part of the data and old clients still depend on it.

### 14.1. Expand: Readers Understand Both

~~~text
if shippingAddress exists:
    parse shippingAddress
else if addressText exists:
    map legacy addressText into a compatible domain representation
else:
    apply missing-value policy or report bad data
~~~

If a string address cannot be reliably split into `line1`/`district`, do not guess. You can preserve **rawText** or request supplemental information.

### 14.2. Migrate: New Writer and Backfill Old Data

1. Deploy the new writer using the v2 structure.
2. If old readers remain, consider maintaining legacy outputs/fields temporarily.
3. Backfill data in small batches with checkpoints and rate limits.
4. Use conditional writes to avoid overwriting newer user updates.
5. Track versions, conversion rates, and cases that cannot be converted automatically.

Pseudocode:

~~~text
for each order with old schema:
    read order and revision
    map old data if conversion is safe
    write new shape IF revision has not changed
    on conflict: reload or retry
    checkpoint success/failure
~~~

### 14.3. Contract: Retire Old Fields After Compatibility Is Guaranteed

Only remove legacy read/write logic when:

- Old writers have stopped.
- Necessary readers/consumers understand v2.
- Data migration meets completion criteria.
- Queues, batches, backups, and infrequently accessed systems have a plan for reading old data.
- Appropriate monitoring and rollback/runbooks are in place.

Tightening a DB validator to require v2 before legacy data is handled can cause valid updates on legacy documents to fail.

### 14.4. Dual-Write Is Not Free

If writing both the old and new structures in two places:

~~~text
write v1 -> success
write v2 -> timeout
~~~

the two copies can diverge. Updating a single document in one atomic operation carries different risks than writing across two separate systems. When dual-writing across multiple systems, transactions/outbox, idempotency, and reconciliation are required.

Not every change requires dual-write; **dual-read with a single canonical writer** can be simpler.

## 15. Which Version Should Increment When a Schema Changes?

A system has multiple kinds of versions:

| Version type | Example | Purpose |
| --- | --- | --- |
| Storage schema | `schemaVersion = 2` | How to deserialize the document |
| Domain aggregate revision | `version = 43` | Update ordering and lost-update prevention |
| API contract | `/v1/orders` | Compatibility with clients |
| Event schema | `eventSchemaVersion = 3` | How to decode the message |
| Event identity | `eventId = EVT-1001` | Duplicate processing prevention |
| Deployment | `release 2026.11` | Software release version |

These values **do not need to be equal or increment together**. An `Order` can be updated 43 times while its storage schema remains v2. A pure index change may have no effect on API/event schemas.

### 15.1. Is `schemaVersion` Needed on Every Record?

Options:

- **Explicit `schemaVersion` field:** useful when old and new documents coexist.
- **Shape detection:** usable for simple transitions, though ambiguous with optional fields.
- **Per-collection/index version:** convenient once the entire dataset is migrated, but complicated during rolling upgrades.

If using `schemaVersion`, specify the default for records missing the field, supported versions, and behavior when encountering a future version.

### 15.2. Upcaster: Transforming Old Data on Read

~~~text
Stored v1 -> v1-to-v2 mapper -> Domain v2
Stored v2 ------------------> Domain v2
~~~

Readers can read old data without immediately updating every document. However, upcasting is only safe if sufficient information exists to convert. If v1 lacked `currency` and multiple currencies might have been written, you must not assume every legacy amount was VND.

Upcasters must also be kept long enough to read backups/archives containing older schemas.

## 16. Contract Schemas for Events and Messages

Events are often stored in a broker/log for delayed processing or replay by consumers. Therefore, new code must be able to read payloads produced by **older versions**.

Example:

~~~json
{
  "eventId": "EVT-2001",
  "eventType": "OrderConfirmed",
  "eventSchemaVersion": 1,
  "aggregateId": "O1001",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-14T03:05:00Z",
  "payload": {
    "orderId": "O1001",
    "totalVnd": 450000
  }
}
~~~

**OrderConfirmed** is a fact that has already happened according to the producer's semantics. It differs from the **ConfirmOrder** command, which is merely a request that can fail.

A consumer should not need to know that MongoDB uses `ObjectId` or that a source table was renamed. Event contracts contain only the required fields, versioning, and idempotency metadata.

### 16.1. Consumers Must Handle Duplicate and Out-of-Order Messages

In an asynchronous pipeline, the same event may be redelivered:

~~~text
Order version 7 -> consumer receives
Consumer updates projection successfully
Consumer crashes before acknowledging processing
Broker redelivers event version 7
~~~

Consumers must be idempotent by **eventId**, **aggregateVersion**, or another suitable mechanism. If a full-state event for version 8 arrives before version 7, the projection must not be overwritten with stale state.

However, if events are deltas such as “add 1”, intermediate event versions cannot simply be skipped; they must be processed completely with the desired delivery/deduplication semantics or an appropriate aggregation mechanism.

### 16.2. Avro, Protobuf, JSON Schema, OpenAPI, AsyncAPI

| Technology | Role |
| --- | --- |
| JSON Schema | Describes/validates JSON data, required rules, types, and formats |
| Avro | Schema-driven data format supporting reader/writer schema resolution |
| Protocol Buffers | Defines messages using field numbers with compact serialization |
| OpenAPI | Describes HTTP APIs, requests/responses, and associated schemas |
| AsyncAPI | Describes asynchronous messages/interactions per tool specification |

A **schema registry** can manage versions and enforce technical compatibility rules. However, a registry cannot detect that changing `totalVnd` from “before fees” to “after fees” is a semantic break if the type stays numeric.

### 16.3. Protobuf Field Numbers Must Be Preserved

~~~protobuf
syntax = "proto3";

message OrderConfirmed {
  string event_id = 1;
  string order_id = 2;
  int64 total_vnd = 3;
  string confirmed_at = 4;
}
~~~

When removing a field, **do not reuse the old tag for a different meaning**:

~~~protobuf
message OrderConfirmedV2 {
  string event_id = 1;
  string order_id = 2;
  reserved 3;
  string confirmed_at = 4;
  string currency = 5;
}
~~~

This example only illustrates reserving tags and does not imply every change requires a new message name. Beyond field numbers, you must consider proto3 default/presence semantics and how old consumers read new payloads. For standard scalars, use appropriate **optional** or **oneof** mechanisms when business logic needs to distinguish “field absent” from “default value”.

## 17. Multiple Versions Running Together: Compatibility Matrix

During a rolling deployment, v1/v2 producers and v1/v2 consumers can coexist:

| Producer | Consumer | Question |
| --- | --- | --- |
| V1 | V1 | Is current behavior working properly? |
| V1 | V2 | How does the new consumer read old data? |
| V2 | V1 | How does the old consumer handle new fields/enums? |
| V2 | V2 | Does the target functionality work correctly? |

For storage schemas, replace producer with **writer** and consumer with **reader**. For APIs, clarify communication direction: when the server returns a response, the server is the producer; when the client sends a request, the client is the producer.

### 17.1. Contract Tests Need Historical Data Too

Test cases that should be included in the suite:

- Deserializing v1 records/events using v2 reader code.
- Reading v2 payloads with v1 consumer within contract scope.
- Optional/missing/null/empty handling.
- New enums or unknown fields.
- Large integers, decimals, timestamps/timezones, and Unicode.
- Validly formatted IDs belonging to a different tenant.
- Duplicate, out-of-order, and deleted messages.
- API error payloads and idempotency.

Contract tests catch coupling between parties; they **do not replace** checking business invariants, testing actual data migrations, or verifying database recovery.

## 18. NoSQL Characteristics That Easily Cause Schema Drift

### 18.1. Schema Drift in Flexible Documents

Three writers might write the same `createdAt` field as:

~~~json
{"createdAt": "2026-11-14T03:00:00Z"}
~~~

~~~json
{"createdAt": 1794625200000}
~~~

~~~json
{"createdAt": {"seconds": 1794625200}}
~~~

When formats are inconsistent, range/sort queries and mappers to Java `Instant` can fail or return unexpected results. Normalize at boundaries, standardize serialization, and monitor mistyped data.

### 18.2. Denormalization Creates Multiple Storage Schemas for the Same Entity

~~~text
orders_by_id:
    orderId -> full order

orders_by_customer_day:
    tenant/customer/day -> summary + createdAt

search_orders:
    text/keyword fields + permissions
~~~

These three projections serve three read patterns; they **do not need the same shape**. However, you must define the authoritative source, update pipeline, replay, and reconciliation. Writing to each store independently without an update contract allows projections to drift indefinitely.

### 18.3. Dynamic Mapping Can Cause Uncontrolled Field Growth

A search engine/document index that auto-creates mappings for new fields can suffer **mapping explosion** if payloads contain thousands of user-generated dynamic property names:

~~~json
{
  "attributes": {
    "field_0001": "A",
    "field_0002": "B",
    "field_0003": "C"
  }
}
~~~

As field counts climb, metadata overhead and index/cluster costs can become a serious issue. Limit dynamic field counts/names, choose appropriate mapping types or attribute models, rather than assuming arbitrary JSON can be indexed freely.

### 18.4. Type Changes Affect Queries Too

If **totalVnd** is stored as a string:

~~~text
"100", "20", "3"
~~~

lexicographical order differs from numeric order. Switching to integer changes not only the parser, but also sort/range semantics and indexes. Storage, queries, and contracts must all be migrated.

### 18.5. Changing a Partition Key Is Not Just a Rename

If the old design was:

~~~text
PK = tenantId + orderId
~~~

and the new design wants:

~~~text
PK = tenantId + customerId + orderDay
SK = createdAt + orderId
~~~

this is a change to the **access path**. It may require creating a new table/index, backfilling, controlled dual-read/write, and shifting traffic. Do not expect merely editing a Java annotation to migrate data and rebalance load automatically.

### 18.6. TTL, Retention, and Deletion Belong to Schema Conventions

A draft shopping cart document may have a TTL; a paid order has different retention requirements. Applying TTL by mistake to a source of truth will cause data to vanish strictly according to configuration.

When changing schemas or deleting records, account for backups, tombstones, old events, search projections, and sensitive data. Do not assume deleting a record from one collection deletes it across the entire system.

## 19. At Which Layer Should Validation and Authorization Happen?

~~~mermaid
flowchart TD
    A["Untrusted request"] --> B["Parse and contract validation"]
    B --> C["Authentication / Authorization"]
    C --> D["Domain rules and state transitions"]
    D --> E["Atomic conditional write / DB constraints"]
    E --> F[("Persist")]
~~~

Each layer serves a distinct responsibility:

**Contract validation:** checks types, required fields, min/max, lengths, formats, and allowed fields. For example, `quantity` must be greater than 0.

**Authorization:** determines which customers/tenants the user is allowed to place orders for. A well-typed `tenantId` does not mean the caller has permission.

**Domain validation:** determines prices, totals, statuses, business limits, and coordination with other aggregates.

**Storage enforcement:** uses unique indexes, validators, transactions/conditional updates to prevent invalid writes under concurrency or from other writers.

An API error might return:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Invalid order request",
  "details": [
    {
      "field": "items[0].quantity",
      "reason": "must be at least 1"
    }
  ]
}
~~~

Error contracts also need consistency, avoiding stack traces or sensitive internal data in client responses.

## 20. Rolling Out Schema Migrations on a Loaded System

Before migrating, inventory all readers and writers:

- HTTP services and mobile clients.
- Background jobs and scripts.
- Event consumers and CDC connectors.
- Search indexers, cache builders, analytics.
- Admin tools and import/export utilities.
- Backups and archives that may need to be restored later.

A practical rollout plan for a field change might be:

1. **Define the new contract:** type, semantics, compatibility, owner.
2. **Deploy readers accepting both old and new:** avoid errors on legacy data.
3. **Add telemetry:** track how many old documents/events remain unconverted.
4. **Switch writers:** write the new shape; temporarily maintain old shape if needed.
5. **Batch backfill:** checkpointed, rate-limited, version-conditional to prevent lost updates.
6. **Switch indexes/queries:** do not drop old read paths before new data is ready.
7. **Reconcile:** verify counts, versions, invariants, and projections.
8. **Stop old writers:** only after all producers are accounted for.
9. **Remove old fields/tighten validators:** after retention windows and migration finish.
10. **Preserve restore capability:** old backups may contain old schemas that new code still needs to read.

### 20.1. Rollback Can Fail If Old Code Cannot Read New Data

If a v2 writer has already written new documents and code is rolled back to v1, v1 may fail to parse v2. Therefore, rollback plans need **dual-version read capability**, or a verified reverse data conversion if truly feasible.

Not every migration is reversible, especially when information has been dropped or field semantics changed. Backups do not replace compatibility planning, as restoring a backup can roll back valid recent writes.

### 20.2. Measure Progress Instead of Guessing Completion

Suggested metrics:

~~~text
number_of_documents_by_schemaVersion
deserialization_error_count
unknown_enum_count
old_client_version_usage
event_consumer_lag
dead_letter_event_count
backfill_conflict_and_retry_rate
projection_version_drift
reindex_completion
~~~

If 0.1% legacy documents remain, find out where they are, whether they are readable, and how to handle them, instead of deleting the converter immediately because “most records are migrated”.

## 21. Governing Contracts and Sensitive Data

When multiple teams produce and consume data, a schema should define:

| Aspect | Question to answer |
| --- | --- |
| Owner | Who is responsible for contract changes? |
| Canonical definition | Where are schema files or OpenAPI/AsyncAPI specs stored? |
| Version policy | When do major/minor or event schema versions change? |
| Compatibility rule | What changes are permitted while old consumers still run? |
| Consumers | Which services, jobs, and clients consume it? |
| Quality | Who owns missing/mistyped data issues? |
| Deprecation | When are legacy fields or endpoints retired? |
| Privacy | Which fields are PII, and who is authorized to receive them? |
| Retention | How long does data live in DBs, event logs, backups, indexes? |
| Recovery | Which code version reads old backups/events on restore? |

For example, customer email may be needed in the domain to send notifications, yet **does not belong in every search projection** or every event. Using separate response DTOs and event contracts enforces **data minimization**.

However, omitting `customerEmail` from responses does not automatically remove data already sitting in logs, backups, or caches. Retention and deletion policies must align with operational and security requirements.

## 22. Common Design Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating “schemaless” as needing no conventions | Same field stores mixed types and meanings | Define schemas at all three layers |
| Returning persistence entities directly over APIs | Leaks metadata/PII, couples API to DB | Response DTOs and mappers |
| Letting request bodies dictate tenant, total, status | Clients can manipulate unauthorized data | Server authenticates, calculates, and validates |
| Validating only at the API | Other jobs/consumers can still write bad data | Enforce across writers and DB constraints |
| Validating only at the DB | Does not enforce authorization or domain invariants | Layered validation |
| Silently changing number to string | Parsing and sort/range queries break | New version/field or dual-read |
| Using arbitrary timestamp strings | Broken date filtering and timezone bugs | Explicit time types / UTC |
| Not distinguishing missing from null | PATCH requests can accidentally clear fields | Tri-state contract and parser |
| Adding required fields immediately | Legacy data cannot be read or written | Expand–migrate–contract |
| Adding enum values and assuming safety | Old clients can break | Compatibility tests and unknown strategy |
| Using one version field for everything | Confuses state revision with format version | Separate versions by purpose |
| Reusing old Protobuf field numbers | Messages get misinterpreted | Reserve removed field numbers |
| Blindly overwriting during backfill | Loses concurrent updates | Conditional write by revision |
| Maintaining multiple projections without reconciliation | Divergent copies across the system | Replay, idempotency, reconciliation |
| Auto-creating unbounded dynamic fields | Mapping/index explosion | Control dynamic fields and mappings |
| Rolling back to old code that cannot read v2 | Extended deployment outages | Compatible rollback plan |

## 23. Practice Exercises

### Exercise 1: Classify Schema Elements

Components:

~~~text
A. Unique index (tenantId, orderId)
B. Java Order.version
C. OpenAPI OrderResponse.totalVnd: int64
D. Rule that CANCELLED cannot arbitrarily become CONFIRMED
E. MongoDB validator requiring createdAt to be a Date
F. Event OrderConfirmed having eventSchemaVersion=2
~~~

**Question:** Which components belong to storage, application, and contract?

**Hint:** A and E are primarily storage. B and D belong to application/domain. C and F belong to contract. The same constraint may be represented at multiple layers, but enforcement responsibilities differ.

### Exercise 2: Request Containing Unauthorized Fields

The client sends:

~~~json
{
  "customerId": "C08",
  "items": [{"sku": "P10", "quantity": 2}],
  "status": "CONFIRMED",
  "totalVnd": 0,
  "tenantId": "T99"
}
~~~

**Question:** Does valid JSON mean a valid request?

**Hint:** No. The server must authenticate the tenant/permissions, read prices from an authoritative source, compute the total, and determine the status. The input contract should only allow clients to control appropriate fields.

### Exercise 3: Adding an Optional Field

V1 only has `orderId` and `status`. V2 adds optional `note`. Can a new reader read old data? Can an old reader read new data?

**Hint:** The new reader needs a rule for when `note` is missing; the old reader can only read v2 if it tolerates unknown fields and makes no conflicting assumptions. Optional does not guarantee automatic compatibility with every consumer.

### Exercise 4: Distinguishing Versions

~~~text
schemaVersion = 2
aggregateVersion = 17
eventSchemaVersion = 3
~~~

**Question:** Why do these three numbers not need to be equal?

**Hint:** They respectively refer to storage structure, state update ordering, and message contract version.

### Exercise 5: Backfilling Under Concurrent Updates

A job reads order revision 5 and is converting `addressText` to `shippingAddress`. Meanwhile, the user updates the address, advancing the order to revision 6.

**Question:** What happens if the job overwrites with the old document? How do you prevent this?

**Hint:** A blind overwrite can lose the new address. Use conditional updates on revision, detect conflicts, reload, and retry safely.

### Exercise 6: Missing vs. Null in PATCH

~~~json
{}
~~~

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

**Question:** Should all three cases be handled identically?

**Hint:** Not necessarily. For instance, missing means keep unchanged; null means clear; empty string means set an empty string or return an error. The contract must define this clearly and the parser must preserve the distinction.

### Exercise 7: Old Events in Queue

The `OrderConfirmed` v2 consumer was just deployed, while many v1 messages remain in the broker. Can the v1 reader be removed immediately?

**Hint:** No, if old messages still need to be replayed or consumed. Consumers need backward compatibility or an upcaster throughout the corresponding retention window.

### Exercise 8: Choosing Money and Time Types

~~~json
{
  "price": 0.1,
  "currency": "USD",
  "createdAt": "14/11/2026 10:00"
}
~~~

**Question:** What are the risks as data passes through Java, JavaScript, and different timezones?

**Hint:** Floats have representation errors; the monetary amount lacks minor units/rounding; the datetime lacks a timezone and can have ambiguous day–month ordering. Use decimal/minor units and standardized instant/offset formats.

### Exercise 9: Changing NoSQL Access Keys

The system currently stores orders only by `orderId`. Now it needs to fetch the 20 newest orders for a customer.

**Question:** Is adding `customerId` to the JSON enough?

**Hint:** Not necessarily. You need an index or a table/projection keyed by `(tenantId, customerId, createdAt)`, plus a backfill, synchronization, and pagination plan.

### Exercise 10: Data Minimization

Storage contains `_id`, `tenantId`, `customerEmail`, and migration metadata. The public API only needs `orderId`, `status`, and `totalVnd`.

**Question:** Should the storage document be serialized directly?

**Hint:** No. Use controlled response DTOs and appropriate authorization; avoid exposing PII and internal metadata to consumers that do not need them.

## 24. Conclusion

**NoSQL does not eliminate schemas; it highlights the need to manage schemas across multiple boundaries.** The storage schema determines how data is stored, identified, indexed, and retrieved. The application schema holds business semantics, domain types, and invariants. The data contract defines what external systems are allowed to send, receive, and rely on as stable.

A BSON document does not need to mirror a Java domain object; a Java domain object does not need to match an HTTP response or an event message. Separating the three schema layers protects permissions, reduces coupling to the database, enables controlled structural changes, and prevents leaking internal data.

When schemas evolve, you must consider **old/new documents, old/new writers/readers, keys and indexes, in-flight events, numeric/time types, enums, null/missing semantics, and business meaning**. Mappers, validators, independent versions, contract tests, and the **expand–migrate–contract** workflow are essential tools for evolving NoSQL systems without forcing every component to deploy simultaneously or silently corrupting data.
