# Data Schemas

In a Domain-Specific Language (DSL), models typically describe business concepts such as customers, orders, products, transactions, events, and the relationships between them. When data needs to be stored in a database, written to a file, or exchanged via an API, the system must have a consistent way to describe data structure, field types, required fields, constraints, and value representations. That structured description is called a **data schema**.

A data schema defines the shape and rules that data must satisfy. For example, an `Order` schema may specify that each order has an identifier, a status, a creation timestamp, a total amount, and a reference to a customer. The identifier field is required; status accepts only a defined set of values; total amount is a non-negative decimal; creation timestamp uses a uniform time format.

Schemas help different components understand data under the same contract. A DSL can use a domain model as a source to generate SQL DDL, JSON Schema, OpenAPI schemas, or serialization structures for an interchange format. However, each target has its own capabilities and limitations, so how mappings and semantics are preserved must be clearly defined.

This lesson covers the concept of data schemas, schema layers, common components, describing types and constraints, relationships between schemas and storage/exchange, version management, backward compatibility, migration, validation, schema generation from DSLs, and testing techniques.

## 1. What is a data schema?

A data schema is a structured description of valid data. It specifies which fields or components data contains, their data types, how relationships are organized, and the conditions values must satisfy.

For example, a simple schema for a customer:

~~~json
{
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "format": "uuid"
    },
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "email": {
      "type": "string",
      "format": "email"
    },
    "active": {
      "type": "boolean"
    }
  },
  "required": ["id", "name", "email"]
}
~~~

This schema describes an object with `id`, `name`, `email`, and `active` fields. The first three fields are required; `active` may be absent per the schema's rules. If data has an empty string for `name` or a malformed `email`, a validator can reject the data.

A schema does not have to be JSON. It can be expressed in SQL DDL, XML Schema, Protocol Buffers, Avro, a DSL metamodel, or a custom declarative format.

### 1.1. Schemas describe structure and contracts

Schemas typically contain two groups of information:

- **Structure:** field names, data types, collections, nested objects, relationships, and ordering if required by the format.
- **Rules:** required fields, value ranges, lengths, patterns, uniqueness, defaults, references, and other constraints.

For example, a field having type `Integer` only determines its basic value kind. The schema can additionally specify that the number must lie between 1 and 100, or must be unique within a table.

### 1.2. A schema is not actual data

Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Schema | Rules describing valid data | `Order` has `id`, `status`, and `total` |
| Record or instance | A concrete data value | Order 1024 has total `250000` |
| Model | Representation of concepts and relationships in the domain | Entity `Order` links to `Customer` |
| Serialization format | How data is encoded into bytes or text | JSON, XML, Avro binary |
| Data contract | Agreement between data producer and consumer | API returns `Order` per schema version 2 |

One schema can be used to validate many records. A record typically conforms to a specific schema or schema version.

### 1.3. Schemas can be used at multiple stages

Schemas do not only serve at data-write time. They can be used to:

- Validate DSL models before code generation.
- Create table structures and constraints in databases.
- Validate API requests and responses.
- Specify how to serialize and deserialize.
- Generate classes, DTOs, or type definitions.
- Document interchange contracts.
- Support migrations and change control.
- Validate legacy data during system upgrades.

## 2. Role of schemas in a DSL

DSLs often allow users to describe data at a level close to the business domain. Schemas provide the contract to transform that model into storable or exchangeable structures.

DSL example:

~~~text
entity Customer {
  id: UUID required
  name: String required length(1..120)
  email: Email required unique
  active: Boolean default true
}

entity Order {
  id: UUID required
  customer: Customer required
  total: Decimal required min(0)
  status: OrderStatus default PENDING
}
~~~

From this model, a system can generate multiple types of schemas:

- SQL schema to create `Customer` and `Order` tables.
- JSON Schema to validate API payloads.
- Java or TypeScript types to assist programming.
- Avro or Protobuf schemas for message exchange.
- Documentation describing fields and constraints.

### 2.1. One source model, multiple target schemas

A common architecture:

~~~text
DSL Source
    |
    v
Parser
    |
    v
Validated Domain Model
    |
    +------------------+
    |                  |
    v                  v
SQL Schema       JSON Schema
    |                  |
    v                  v
Database         API Validation

    +------------------+
    |
    v
Java / TypeScript Types
    |
    v
Application Code
~~~

A single source model helps maintain a unified domain definition. Each generator transforms the model into a schema suited to its target purpose.

### 2.2. Not every constraint maps directly

A constraint may be supported in one target yet lack an equivalent representation in another.

For example:

- SQL can enforce a `UNIQUE` constraint within a table.
- JSON Schema can check structure and certain conditions within a single document.
- A rule requiring queries against another table may need application validation.
- An invariant spanning multiple services may need runtime or transaction logic.

A generator must understand target limitations. If a constraint cannot be represented, report it clearly or generate an extra check step; do not silently ignore it.

## 3. Schema layers: conceptual, logical, and physical

In data design, schemas can be examined at multiple levels of abstraction.

### 3.1. Conceptual schema

A conceptual schema describes main domain concepts and their relationships without focusing on implementation details.

Example:

~~~text
Customer places Order
Order contains OrderItem
OrderItem refers to Product
~~~

At this level, designers care about business meaning, cardinality, and general rules.

### 3.2. Logical schema

A logical schema describes detailed data structure relatively independent of a specific management system:

- Entities or relations.
- Attributes and logical types.
- Primary keys and foreign keys.
- Cardinality.
- Nullability.
- Unique and check constraints.
- Normalization and data dependencies.

Example:

~~~text
Customer(
  customerId: UUID [PK],
  name: String [NOT NULL],
  email: String [NOT NULL, UNIQUE]
)

Order(
  orderId: UUID [PK],
  customerId: UUID [FK -> Customer.customerId],
  createdAt: Instant [NOT NULL]
)
~~~

### 3.3. Physical schema

A physical schema describes how data is implemented on a specific technology:

- Actual table and column names.
- Database-specific data types.
- Indexes.
- Partitions.
- Tablespaces or storage options.
- Encoding and collation.
- Locking strategies and query optimization.

For instance, the logical type `Decimal` may map to `DECIMAL(18, 2)` in one database. Another database may use `NUMERIC(18, 2)` or an equivalent type.

### 3.4. Relationship between the three layers

~~~text
Conceptual Schema
  Customer places an order
          |
          v
Logical Schema
  Customer, Order, OrderItem
  keys, attributes, constraints
          |
          v
Physical Schema
  table, column, index, database types
~~~

Separating layers makes the domain model less coupled to a specific database. When switching databases or adding interchange targets, the system can keep the conceptual model and modify the physical mapping.

## 4. Basic components of a schema

A schema typically contains the following components.

### 4.1. Identifiers and names

Each schema, entity, field, or type needs a stable name or identifier. Display names may change, yet identifiers used in migrations and references should be managed carefully.

Example:

~~~text
schema sales
entity Order
property orderId
~~~

Names must comply with DSL rules and may need to be mapped to table, column, or field names in the target format.

### 4.2. Data types

Types define the accepted value set and valid operations.

Common groups:

- Boolean.
- Integer, Long, Decimal.
- String and Text.
- Date, Time, Instant.
- UUID or domain identifiers.
- Enum.
- Object or record.
- Array, List, Set, and Map.
- Binary.
- References to other entities or schemas.

### 4.3. Nullability and requiredness

A field may be required, may be absent, or may allow a `null` value. These concepts must be distinguished.

Example:

~~~text
property phone: String optional
property nickname: String nullable
property email: String required
~~~

Depending on the DSL, `optional` may mean the field is permitted not to appear; `nullable` means the field may appear with a `null` value. Some formats combine these two cases, while others distinguish them.

### 4.4. Default values

A default value is applied when a field is not supplied according to schema or runtime rules.

~~~text
property active: Boolean default true
property retryCount: Integer default 3
~~~

Specify at which stage defaults are applied: upon record creation, upon reading, in the database, or in the application. A SQL column `DEFAULT` does not automatically mean a JSON payload missing that field will have a value populated.

### 4.5. Constraints

Constraints describe conditions that data must satisfy:

- Minimum and maximum.
- String length.
- Pattern.
- Uniqueness.
- Not null.
- Referential integrity.
- Check expressions.
- Cardinality.
- Relationships across multiple fields.

A good schema captures important rules and specifies where they are enforced.

### 4.6. Relationships and references

A schema can describe nested objects, ID-based references, foreign keys, or links to other schemas.

For example, `Order` can contain `customerId` instead of embedding the entire `Customer`. The representation depends on storage needs, payload size, access permissions, and data lifecycle.

## 5. Designing data types

Choosing a data type is more than picking a name. Consider value ranges, precision, serialization, and cross-platform compatibility.

### 5.1. Integers

Integers are commonly used for counts, quantities, or numeric identifiers. Determine value bounds and overflow potential.

A 32-bit integer has a smaller range than a 64-bit integer. If data can grow beyond limits, the schema should use a wider type or a different identifier type.

### 5.2. Decimals

`Decimal` suits currency, rates, or data needing decimal precision. A schema can declare precision and scale:

~~~text
property unitPrice: Decimal(precision = 18, scale = 2)
~~~

Precision is the total number of significant digits; scale is the number of digits after the decimal point. Check rounding rules and out-of-range values.

Using floating-point for currency can introduce rounding errors. Mapping to databases, Java, or message formats must preserve precision per the contract.

### 5.3. Strings

Strings may require constraints:

~~~text
property code: String length(3..20)
property email: String format(email)
property countryCode: String pattern("[A-Z]{2}")
~~~

The schema must specify whether length is measured in bytes, code points, or characters per platform conventions. Unicode can cause byte counts and character counts to differ.

### 5.4. Dates and times

Distinguish:

- `Date`: calendar date without time.
- `Time`: time of day.
- `LocalDateTime`: date and time without timezone.
- `Instant`: absolute point in time.
- `ZonedDateTime`: point in time with timezone.

In data interchange, ISO 8601 is commonly used for dates and times. Specify timezone, precision, and handling of values without offsets.

### 5.5. UUIDs and domain identifiers

UUIDs are useful when distributed identifiers are needed. However, a domain ID such as `CustomerId` can be represented by a UUID while still keeping a distinct type name in the model to avoid mixing different ID kinds.

~~~text
type CustomerId = UUID
type OrderId = UUID
~~~

Both types share the same underlying representation yet carry different meanings. The type system and schema should preserve that distinction if important to the domain.

### 5.6. Enums

Enums restrict values to a finite set:

~~~text
enum OrderStatus {
  PENDING
  CONFIRMED
  PAID
  CANCELLED
}
~~~

When serializing, decide whether to use symbol names, display strings, or ordinal numbers. Using ordinals can be dangerous if enum order changes between versions. Using stable names is usually more readable, yet renaming enum values also requires compatibility management.

## 6. Objects, collections, and nested types

Schemas often need to describe data more complex than scalars.

### 6.1. Nested objects

Example:

~~~json
{
  "type": "object",
  "properties": {
    "shippingAddress": {
      "type": "object",
      "properties": {
        "street": { "type": "string" },
        "city": { "type": "string" },
        "postalCode": { "type": "string" }
      },
      "required": ["street", "city"]
    }
  }
}
~~~

Nested objects suit structured data belonging to one record and usually read together. However, if the object has its own lifecycle or is referenced by many records, an independent entity may be needed.

### 6.2. Arrays and Lists

Arrays or Lists represent an ordered sequence of elements:

~~~text
property tags: List<String>
property lineItems: List<OrderItem>
~~~

The schema can limit the number of elements:

~~~text
property tags: List<String> size(0..20)
~~~

Determine whether order is significant and whether duplicate elements are allowed.

### 6.3. Sets

Sets represent a collection of unique elements, not necessarily ordered. If a target only has arrays, the generator can emit validation to detect duplicates or normalize into a set.

### 6.4. Maps

Maps associate keys with values:

~~~text
property labels: Map<String, String>
~~~

Specify key types, serialization method, and ordering if the target format can sort. JSON objects only support string keys; maps with complex keys may need to be converted into lists of key/value pairs.

### 6.5. Recursive schemas

A type can reference itself:

~~~text
entity Category {
  id: UUID
  name: String
  parent: Category?
  children: List<Category>
}
~~~

Recursive schemas require a reference mechanism rather than expanding definitions infinitely. When serializing data, determine how to handle object graph cycles, maximum depth, and whether to reference by ID or embed objects.

## 7. Required, optional, null, and default

This group of concepts is prone to bugs when translating schemas across formats.

### 7.1. Absent fields differ from null

One payload:

~~~json
{
  "name": "An"
}
~~~

does not have a `nickname` field.

Another payload:

~~~json
{
  "name": "An",
  "nickname": null
}
~~~

has a `nickname` field with value `null`.

Some systems treat both cases as equivalent; others use them to distinguish "unchanged", "clear value", or "unknown".

### 7.2. Required does not necessarily forbid null

A field may be required to appear yet permit `null`. For example, a schema may require the `nickname` key to exist while allowing its value to be a string or `null`.

Conversely, a field may be optional to appear, yet if present must be a non-null string.

### 7.3. Defaults do not automatically populate at every layer

Suppose a schema declares `default true` for `active`. That can have different meanings:

- A validator merely treats a missing value as valid.
- A deserializer fills in `true` when the field is absent.
- A database applies `DEFAULT` when an `INSERT` omits the column.
- An application constructor initializes `true`.

These layers do not automatically stay in sync. Determine whether defaults are part of the schema contract or only an implementation behavior.

### 7.4. Decision table

| Input state | Meaning to define |
| --- | --- |
| Field missing | Absent or apply default |
| Field has `null` | Explicit null |
| Field has value | Supplied value |
| Field has wrong-type value | Validation error |
| Field has out-of-bounds value | Constraint violation |

The schema and runtime must agree on how each state is handled.

## 8. Data constraints

A schema not only describes shape, it can also describe validity conditions.

### 8.1. Value range constraints

Example:

~~~text
property age: Integer min(0) max(130)
property score: Decimal min(0) max(100)
~~~

Validators check that values lie within range. Specify whether bounds are inclusive and how `null` values are handled.

### 8.2. String constraints

Common rules:

- `minLength` and `maxLength`.
- Pattern or regular expression.
- Format such as `email`, `URI`, or `date-time`.
- List of permitted values.

Format may only be a syntactic check. For instance, a string matching email structure does not prove the address exists or that the user owns it.

### 8.3. Uniqueness

A unique constraint ensures values do not duplicate within a defined scope.

~~~text
property email: Email unique
~~~

In a database, a unique index or constraint can enforce this rule. Application validators can check beforehand to provide friendly messages, yet database constraints remain necessary to handle concurrent requests.

### 8.4. Referential integrity

Foreign keys or reference constraints ensure a value points to a valid record.

~~~text
Order.customerId references Customer.id
~~~

If the target is a relational database, a foreign key can be generated. If the target is a JSON document or message stream, validation or lookup at the application layer is needed.

### 8.5. Cross-field constraints

Some conditions depend on multiple fields:

~~~text
constraint dateRange:
  endDate >= startDate
~~~

Some schema formats support expressing part of this condition; the rest may require an application validator.

### 8.6. Entity-level invariants

An invariant is a condition that must hold for the entire object:

~~~text
constraint paidOrderHasPayment:
  status != PAID or paymentId != null
~~~

Invariants typically require validators capable of accessing multiple fields. Specify whether they are checked on creation, update, serialization, or before transaction commit.

## 9. Keys and data relationships

Storage schemas typically need to describe identifiers and relationships between entities.

### 9.1. Primary key

A primary key uniquely identifies a record in a table. It can be a single field or a composite of multiple fields.

~~~text
entity Customer {
  id: UUID primaryKey
  name: String
}
~~~

A primary key should be stable and not depend on mutable attributes such as name or email.

### 9.2. Natural keys and surrogate keys

- A natural key comes from domain data, such as a country code or a managed product code.
- A surrogate key is a technical identifier, such as a UUID or an auto-incrementing number.

Natural keys carry business meaning yet can change or have complex uniqueness rules. Surrogate keys are usually more stable for internal relationships. A schema can retain both with distinct roles.

### 9.3. Foreign key

A foreign key links one record to another:

~~~sql
CREATE TABLE Orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES Customer(id)
);
~~~

Determine the behavior when the referenced record is deleted or modified: restrict, cascade, set null, or another policy.

### 9.4. Cardinality

Relationships can be:

- One-to-one.
- One-to-many.
- Many-to-one.
- Many-to-many.

Cardinality in the domain model must be mapped accurately to foreign keys, join tables, or collections. Do not simply create a collection on one side and assume that suffices to enforce all constraints.

### 9.5. Relationships with their own attributes

If a relationship has its own data, such as member role or join timestamp, it can be modeled as an intermediate entity:

~~~text
entity Membership {
  userId: UserId
  groupId: GroupId
  joinedAt: Instant
  role: MembershipRole
}
~~~

This structure clearly represents keys, attributes, and the lifecycle of the relationship.

## 10. Data normalization and relational schema design

For relational databases, schemas should consider normalization to reduce redundancy and inconsistency.

### 10.1. Why normalize?

If a table stores repeated customer information in every order, updating an address may require modifying many rows. If only some rows are modified, data becomes inconsistent.

Normalization separates data according to dependencies and relationships to reduce issues:

- Update anomaly: out-of-sync updates.
- Insert anomaly: inability to add one piece of information without another.
- Delete anomaly: deleting one record accidentally loses information that should be retained.

### 10.2. First Normal Form

A relation is typically designed in 1NF when each cell holds an atomic value per attribute domain and does not store repeated lists in a single column in a way that makes querying difficult.

For instance, instead of storing the string `"red,blue,green"` in a `colors` column if each color must be queried, a junction table can be used.

### 10.3. Second and Third Normal Form

2NF eliminates partial dependencies on part of a composite key. 3NF addresses inappropriate transitive dependencies among non-key attributes.

In practical design, candidate keys and functional dependencies must be understood before deciding to split tables.

### 10.4. Denormalization

Sometimes a system intentionally stores redundant data to optimize reads or fit a document model. This is denormalization.

For example, an `Order` document may embed a snapshot of the customer's name at purchase time to display history. Snapshot data is not necessarily a synchronized copy of the current `Customer`; it has its own semantics.

The schema should clearly state which data is the canonical source and which data is a snapshot or cache.

## 11. Schemas for storage and schemas for exchange

Schemas used for databases and schemas used for APIs/messages have different objectives.

### 11.1. Storage schema

A storage schema optimizes for persistence, querying, transactions, and integrity:

- Primary keys.
- Foreign keys.
- Indexes.
- Unique and check constraints.
- Partitions.
- Database-specific data types.
- Delete and update policies.

### 11.2. Exchange schema

An exchange schema describes payloads exchanged between systems:

- Field names and types.
- Required/optional.
- Serialization format.
- Enum representation.
- Version.
- Compatibility.
- References or nested objects.
- Metadata for APIs or message brokers.

Exchange schemas must consider network stability and compatibility between producers and consumers that may be deployed at different times.

### 11.3. Do not use one physical schema for all purposes

A database table may have internal columns such as `deletedAt`, `internalNote`, or `tenantPartitionKey` that should not be exposed in a public API. Conversely, an API may have a `displayName` field computed from multiple columns and not stored directly.

One can use a shared domain model and then define separate storage projections and exchange projections.

~~~text
Domain Model
   |
   +--> Persistence Schema
   |
   +--> API Request Schema
   |
   +--> API Response Schema
   |
   +--> Event Schema
~~~

Projections require mapping rules and traceability to prevent unintended discrepancies.

## 12. JSON Schema

JSON Schema is a way to describe the structure and constraints of JSON data. It is commonly used to validate requests/responses, configuration, and interchange documents.

Example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/order.json",
  "title": "Order",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "format": "uuid"
    },
    "status": {
      "type": "string",
      "enum": ["PENDING", "PAID", "CANCELLED"],
      "default": "PENDING"
    },
    "total": {
      "type": "number",
      "minimum": 0
    }
  },
  "required": ["id", "total"],
  "additionalProperties": false
}
~~~

### 12.1. Common keywords

- `type`: data type.
- `properties`: object field definitions.
- `required`: list of required fields.
- `items`: schema for array elements.
- `enum`: set of permitted values.
- `minimum` and `maximum`: numeric bounds.
- `minLength` and `maxLength`: string length bounds.
- `pattern`: regular expression.
- `format`: standardized format.
- `additionalProperties`: whether unlisted fields are allowed.
- `$ref`: reference to another schema.
- `allOf`, `anyOf`, `oneOf`: schema composition or choice.

### 12.2. Required and nullable in JSON Schema

In JSON Schema, `required` specifies that a property must appear in the object. Whether a property accepts `null` is expressed through `type` or the corresponding subschema.

Example:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    }
  }
}
~~~

The `nickname` property may be absent because it is not listed in `required`; if present, it can be a string or `null`.

### 12.3. References and reuse

A separate `Customer` schema can be defined and referenced from `Order`:

~~~json
{
  "$defs": {
    "CustomerRef": {
      "type": "object",
      "properties": {
        "customerId": {
          "type": "string",
          "format": "uuid"
        }
      },
      "required": ["customerId"]
    }
  },
  "type": "object",
  "properties": {
    "customer": {
      "$ref": "#/$defs/CustomerRef"
    }
  }
}
~~~

References avoid schema duplication and support nested structures. URIs, identifiers, and referenced schema versions must be managed.

### 12.4. Format is not always full validation

A validator may support formats like `email`, `date-time`, or `uri` at the syntax-check level; support levels depend on the implementation and configuration. Never assume every validator enforces every format identically.

If a format is a mandatory requirement, check the validator's capabilities or add custom validation.

## 13. XML Schema and XML data

XML Schema (XSD) describes the structure, types, and constraints for XML documents.

XML example:

~~~xml
<Order>
  <Id>6d2b2a9e-40e7-4d6c-b58a-123456789abc</Id>
  <Status>PENDING</Status>
  <Total>125000.00</Total>
</Order>
~~~

XSD can define elements, attributes, complex types, simple types, sequences, choices, `minOccurs`, `maxOccurs`, and constraints.

### 13.1. Elements and attributes

XML distinguishes elements and attributes. The schema must determine which data is represented as elements and which as attributes. That choice affects reading, namespaces, and compatibility.

### 13.2. Namespaces

XML namespaces distinguish elements sharing the same name but belonging to different vocabularies. The schema must define the target namespace and import/include rules.

### 13.3. Sequence and choice

XSD can require elements to appear in order or allow only one among choices. This differs from JSON objects, which usually do not depend on key order.

When mapping a DSL model to XML, decide whether element order is part of the contract.

### 13.4. Schema validation

An XML document can be syntactically valid XML yet invalid against XSD. Distinguish well-formedness from schema validity.

## 14. Schemas in message formats: Avro and Protocol Buffers

When exchanging messages between services or over event streams, schemas are commonly used to serialize data efficiently and manage changes.

### 14.1. Apache Avro

Avro describes schemas in JSON and supports binary serialization. Schemas typically declare records, fields, types, unions, enums, arrays, maps, and defaults.

Example:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "sales.events",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "total", "type": "double" },
    {
      "name": "currency",
      "type": "string",
      "default": "VND"
    }
  ]
}
~~~

Avro typically uses writer and reader schemas to interpret data. When a schema changes, compatibility depends on how the reader and writer handle new fields, removed fields, and defaults.

For monetary data, consider a decimal representation with appropriate precision instead of `double` if exact values must be preserved.

### 14.2. Protocol Buffers

Protocol Buffers (Protobuf) uses messages and field numbers:

~~~proto
syntax = "proto3";

package sales.events;

message OrderCreated {
  string order_id = 1;
  string customer_id = 2;
  int64 created_at_epoch_ms = 3;
  string status = 4;
}
~~~

Field numbers are a crucial part of the wire format. When removing a field, reserve the previously used field name and number to avoid reuse that could misinterpret old data.

### 14.3. Why do field numbers matter?

Protobuf does not rely completely on field names when encoding on the wire. Field numbers identify the data. If an already-used number is assigned to another field, old consumers can misread the data.

Therefore, Protobuf schema evolution requires specific rules: add fields with new numbers, avoid incompatible type changes, and reserve deleted fields.

### 14.4. Choosing an interchange format

| Format | Common strengths | Considerations |
| --- | --- | --- |
| JSON | Readable, ubiquitous on the web | Text payload, schema managed separately |
| XML | Rich namespace and schema support | Verbose and more complex for many applications |
| Avro | Schema-aware binary, writer/reader schema support | Must manage schemas and codecs |
| Protobuf | Compact binary, stable field numbers | Must manage field numbers and generated code |

There is no best format for all systems. Choose based on readability, performance, size, compatibility, ecosystem, and operational needs.

## 15. Schema registries and centralized schema management

In event-driven systems or microservices, multiple producers and consumers may share a schema. A **schema registry** is a service or repository that manages schemas and their versions.

A registry can provide:

- Registering new schemas.
- Assigning identifiers and versions.
- Checking compatibility.
- Storing schema history.
- Looking up schemas by ID.
- Managing subjects or namespaces.
- Integrating with producers and consumers.

### 15.1. Subjects and versions

A subject can represent the schema of a message type, such as `sales.OrderCreated`. Each schema change stores a new version in the registry.

Define subject naming rules and how schemas link to domain events. Do not rely solely on filenames since multiple teams can create colliding names.

### 15.2. Compatibility modes

Registries typically support checks such as backward, forward, or full compatibility. Exact meanings depend on the tool and configuration.

- Backward: consumers using the new schema can read data written under the old schema, per format rules.
- Forward: consumers using the old schema can read data written under the new schema.
- Full: both directions must be satisfied.
- Transitive: checked against multiple or all previous versions, depending on the registry.

Verify the exact definition of the registry in use. Do not assume all tools handle defaults or optionals identically.

### 15.3. Registries do not replace integration testing

A schema registry can verify certain compatibility rules, yet cannot prove that consumers understand new business meanings correctly. Adding an enum value may be valid on the wire yet leave old consumers without a handling branch.

Test producers, consumers, and deployment workflows together.

## 16. Schema evolution and version compatibility

Schemas are rarely immutable. Changing business requirements lead systems to add fields, change types, remove fields, or alter constraints.

**Schema evolution** is the process of modifying a schema over time while still managing existing data and systems running older versions.

### 16.1. Types of changes

- Adding a field.
- Removing a field.
- Renaming a field.
- Changing a field type.
- Changing requiredness or nullability.
- Adding an enum value.
- Removing an enum value.
- Changing a default.
- Changing a nested schema.
- Changing constraints or references.

Not all changes carry the same level of risk.

### 16.2. Backward compatibility

Backward compatibility usually means new software can read data produced under an old schema.

For instance, adding an optional field with a default can be compatible if the new reader knows how to handle old data lacking that field.

However, changing requiredness or changing types can prevent new readers from reading old records.

### 16.3. Forward compatibility

Forward compatibility usually means old consumers can read data produced under a new schema, within the fields and rules they understand.

If an old consumer does not know a new field, a format may allow ignoring that field. However, if the new field alters the meaning of an old field or is considered business-critical by the old consumer, ignoring it can yield wrong results.

### 16.4. Full compatibility

Full compatibility requires both new readers reading old data and old readers reading new data under the applied rules. This is a stricter goal and can constrain schema changes.

### 16.5. Schema change example

Version 1:

~~~json
{
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" }
  },
  "required": ["id", "name"]
}
~~~

Version 2 adds an optional `phone`:

~~~json
{
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "phone": { "type": "string" }
  },
  "required": ["id", "name"]
}
~~~

Old payloads remain valid under the new schema because `phone` is not required. However, if version 2 adds `phone` to `required`, old data may no longer be valid.

### 16.6. Renaming a field

Renaming a field can behave like removing an old field and adding a new field in many formats. Old consumers only read the old name; new consumers only reading the new name may be incompatible.

A transition phase can be used:

1. Add the new field.
2. Producers write both old and new fields for a period.
3. Consumers read the new field and fall back to the old field.
4. Wait until consumers are upgraded.
5. Stop writing the old field.
6. Remove the old field in a later version.

The specific workflow depends on the capabilities of the serialization format and system.

## 17. Schema versioning

Schemas need a version identification strategy so producers, consumers, databases, and tools know which contract is being used.

### 17.1. Explicit versioning

Can be declared as:

~~~text
schema Order version 2 {
  id: UUID required
  total: Decimal required
  currency: String default "VND"
}
~~~

Explicit versioning allows documentation and migrations to reference a concrete definition. Specify when versions increment and whether modifying the content of an already published version is allowed.

### 17.2. Semantic versioning

Some projects use major/minor/patch:

- Major: incompatible changes.
- Minor: compatible additions per policy.
- Patch: description or metadata fixes that do not alter the contract.

Not all schema registries or formats use semantic versioning. If chosen, document criteria clearly so development teams do not interpret it arbitrarily.

### 17.3. Immutable published schemas

Once a schema is published and data depends on it, do not silently modify the contents of the old version. Instead, create a new version and retain history.

This helps reproduce old payloads, test migrations, and investigate incidents.

### 17.4. Version inside or outside the payload?

The version can be placed inside the payload:

~~~json
{
  "schemaVersion": 2,
  "id": "..."
}
~~~

Or managed outside the payload via message headers, schema IDs, or API endpoints. Putting the version in the payload makes it easy to identify when saving files, yet increases payload size and requires rules for handling unknown versions.

## 18. Data migration and schema transformation

When a storage schema changes, existing data may need transformation. **Migration** is the process of transforming data structure or values from an old version to a new version.

### 18.1. Additive changes

Adding a nullable column or one with a default can be a relatively simple migration:

~~~sql
ALTER TABLE Customer
ADD COLUMN phone VARCHAR(30);
~~~

However, determine defaults, indexes, backfill, and how older applications handle the new column.

### 18.2. Backfill

If a new field needs values for existing data, a backfill can be run:

~~~sql
UPDATE Customer
SET country_code = 'VN'
WHERE country_code IS NULL;
~~~

Backfill values must be based on business rules or reliable data. Do not assign an arbitrary default value if it distorts historical meaning.

### 18.3. Changing data types

Changing a type may require data conversion and checking for invalid values:

~~~sql
ALTER TABLE Invoice
ALTER COLUMN amount TYPE NUMERIC(18, 2)
USING amount::NUMERIC(18, 2);
~~~

Exact syntax depends on the database. Before migrating, verify convertible data, overflow, rounding, and impacts on indexes or constraints.

### 18.4. Expand-and-contract

A safe deployment strategy for incompatible changes is expand-and-contract:

1. Expand: add the new structure while old code continues working.
2. Deploy applications capable of reading both old and new structures.
3. Backfill or synchronize data.
4. Switch producers to write the new structure.
5. Verify consumers and data.
6. Contract: remove the old structure once no longer used.

This approach reduces the risk of having to upgrade all services simultaneously.

### 18.5. Reversible vs. irreversible migrations

A migration may have a down migration, yet not every change is reversible. If multiple fields were merged into one or data was deleted, full recovery is impossible without backups or history.

Determine backup, rollback, and recovery strategies before running critical migrations.

## 19. Validation and when to check schemas

A schema is only valuable when used to validate data at appropriate boundaries.

### 19.1. Input validation

Validate requests or import files as soon as data enters the system:

- Object structure.
- Required fields.
- Types and formats.
- Value ranges.
- Payload size.
- Schema version.

Invalid data should be rejected with clear diagnostics.

### 19.2. Application validation

Some business rules cannot be fully expressed in static schemas. The application must check:

- User permissions.
- Current state.
- Rules depending on other data.
- Cross-service conditions.
- Transactional invariants.

### 19.3. Database validation

Database constraints are the last line of defense for stored data:

- `NOT NULL`.
- `UNIQUE`.
- `PRIMARY KEY`.
- `FOREIGN KEY`.
- `CHECK`.
- Indexes and database-specific rules.

Application validation provides early, friendly messages. Database constraints protect integrity when multiple applications or concurrent requests are active.

### 19.4. Do not rely on a single validation layer

A request can be valid per JSON Schema yet violate a foreign key in the database. A record can pass database constraints yet violate business rules requiring order status checks.

Validation layers complement one another and must have clearly divided responsibilities.

## 20. Schema registry, documentation, and data catalog

Beyond technical schemas, systems may need metadata so users understand the data.

### 20.1. Descriptions

Each entity and field should have a description:

~~~text
entity Order {
  /// Order created by a customer.
  id: UUID required

  /// Total amount before or after tax per order policy.
  total: Decimal required
}
~~~

Descriptions help generate documentation, IDE tooltips, and data catalogs. Avoid vague descriptions like "order value" if users need to know whether tax and shipping are included.

### 20.2. Data catalog

A data catalog can supplement:

- Data owner.
- Purpose of use.
- Sensitivity classification.
- Data source.
- Retention policy.
- Lineage.
- Data quality.
- Consuming systems.

This metadata does not necessarily become physical schema constraints, yet aids data governance.

### 20.3. Schema documentation

From the DSL, a generator can produce a documentation table:

| Field | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `id` | `UUID` | Yes | — | Order identifier |
| `status` | `OrderStatus` | No | `PENDING` | Current status |
| `total` | `Decimal` | Yes | — | Total amount in currency unit |
| `createdAt` | `Instant` | Yes | — | Creation timestamp |

Documentation should indicate units, timezones, nullability, and business meaning, not just names and types.

## 21. Schemas and data security

Schemas can contain sensitive metadata or describe fields holding personal data. Schema design must consider security and privacy.

### 21.1. Data classification

Labels can be attached:

- Public.
- Internal.
- Confidential.
- Sensitive or personal data.

Labels can be used to generate documentation, check policies, or warn when a sensitive field appears in a public API.

### 21.2. Do not expose all internal fields in exchange schemas

A storage entity may have `passwordHash`, `internalRiskScore`, or `auditMetadata`. Do not automatically export all such fields into response schemas.

Define separate projections or DTOs for each boundary.

### 21.3. Data minimization

Exchange only the fields needed for the specific purpose. Smaller payloads reduce data exposure risks and reduce coupling between producers and consumers.

### 21.4. Validation does not replace authorization

A schema can verify that `role` is one of the allowed values, yet cannot verify that the sender has permission to assign that role. Authorization must check identity and access policies at runtime.

### 21.5. Schemas and secrets

Do not store real secrets in schemas or examples. If a field references a secret, the schema should describe the reference type or source; secrets are provisioned through a dedicated secrets management mechanism.

## 22. Generating schemas from a DSL model

A DSL can use a metamodel as the source to generate schemas for multiple targets.

Model example:

~~~text
namespace sales {
  enum OrderStatus {
    PENDING
    PAID
    CANCELLED
  }

  entity Customer {
    id: UUID required
    name: String required length(1..120)
    email: String required unique
  }

  entity Order {
    id: UUID required
    customer: Customer required
    status: OrderStatus default PENDING
    total: Decimal(18, 2) required min(0)
    createdAt: Instant required
  }
}
~~~

### 22.1. Schema generation pipeline

~~~text
DSL Source
    |
    v
Parser
    |
    v
AST
    |
    v
Name Resolution
    |
    v
Type and Constraint Validation
    |
    v
Domain Schema Model
    |
    +-------------------+
    |                   |
    v                   v
SQL Generator      JSON Schema Generator
    |                   |
    v                   v
DDL Files          API Contract Files
~~~

### 22.2. Normalize before generating

Before rendering schemas, the generator should:

- Resolve all type references.
- Normalize defaults and constraints.
- Determine keys and relations.
- Check for duplicate names.
- Determine namespaces and target profiles.
- Detect unsupported types or constraints.

This prevents templates from having to infer meaning themselves.

### 22.3. Type mapping

A `TypeMapper` can translate domain types to target types:

| DSL Type | Illustrative SQL | JSON Schema |
| --- | --- | --- |
| `UUID` | `UUID` | `string`, format `uuid` |
| `String` | `VARCHAR(n)` | `string` |
| `Integer` | `INTEGER` | `integer` |
| `Decimal(18,2)` | `DECIMAL(18,2)` | `number` or decimal representation per contract |
| `Boolean` | `BOOLEAN` | `boolean` |
| `Instant` | `TIMESTAMP WITH TIME ZONE` | `string`, format `date-time` |
| `OrderStatus` | `VARCHAR` or native enum | `string`, `enum` |

Note that JSON numbers are often represented using the consumer's arithmetic; if absolute decimal precision is required, a decimal string under an explicit contract can be chosen instead of `number`.

### 22.4. Constraint mapping

Constraints must be classified:

- Directly generable as SQL constraints.
- Directly generable as JSON Schema keywords.
- Requiring an application validator.
- Cannot be mapped automatically.
- Requiring target-specific configuration.

The generator should clearly report which constraints are not enforced in the target.

### 22.5. Preserve traceability

Each generated table, column, property, or schema definition should retain a link to the source DSL declaration. When schema validation fails, tooling can navigate back to the exact line in the DSL.

## 23. Managing names, namespaces, and references

Schemas can be split across multiple files or modules. Names and references must be stable to avoid collisions.

### 23.1. Namespaces

Namespaces group schemas and form fully qualified names:

~~~text
sales.Customer
sales.Order
billing.Invoice
~~~

The same name `Customer` can exist in another namespace if rules permit. The generator must map namespaces to appropriate packages, SQL schemas, or URIs.

### 23.2. References

References can be:

- Internal references within the same schema.
- References to another file.
- URI references.
- Foreign keys to another table.
- Schema IDs in a registry.

Specify how references are resolved, the referenced version, and behavior when a resource does not exist.

### 23.3. Circular references

Two schemas can reference each other. Some formats support circular references, yet tools or validators may have limitations.

Distinguish valid type-level reference cycles from data cycles during serialization. If an object graph has cycles, the serializer must use IDs/references or detect cycles.

### 23.4. Technical names and display names

Schemas should keep technical names stable. Display labels can be localized separately:

~~~text
property createdAt {
  type: Instant
  displayName:
    en: "Created at"
    vi: "Thời điểm tạo"
}
~~~

Do not use translated display names as JSON field names or column names if doing so alters the contract across locales.

## 24. Canonicalization, ordering, and determinism

Two schemas can be semantically equivalent yet differ in key order, whitespace, or formatting. When storing schemas in version control or computing fingerprints, canonicalization rules are needed.

### 24.1. Canonical representation

Canonicalization can specify:

- Stable property ordering.
- Sorting of imports and references.
- Normalization of types and defaults.
- UTF-8 encoding.
- Consistent newlines.
- Omitting metadata that does not affect semantics from fingerprints if appropriate.

### 24.2. Hashes and schema identity

A hash can be computed from a canonical schema to identify content. However, hashes do not replace semantic versioning: two textually different yet equivalent schemas may have different hashes; a description change can change the hash even if the wire format is unchanged.

Specify whether the hash is used for caching, identity, or compatibility checks.

### 24.3. Do not let accidental map ordering determine output

If a generator iterates over an unstable `HashMap`, the schema can change field order across runs. Sort or use ordered structures according to a defined policy.

## 25. Testing schemas

Schemas must be tested at structural, validation, compatibility, and integration levels.

### 25.1. Schema syntax testing

Verify that schema files are accepted by the target format's parser or validator. For example, JSON Schema must match the dialect; XSD must be valid; Protobuf must compile.

### 25.2. Valid and invalid data testing

Create representative fixtures:

- Complete records.
- Optional fields omitted.
- Null fields.
- Wrong-type values.
- Invalid enum values.
- Out-of-range numbers.
- Overly long strings.
- Nonexistent references.
- Collections exceeding cardinality.

Verify the validator returns results as specified by the contract.

### 25.3. Schema evolution testing

Compare the new schema against published versions. Check backward/forward compatibility according to the specific policy and format.

Do not only check that a tool reports compatibility; run actual consumers with old and new payloads if changes affect logic.

### 25.4. Migration testing

Use a representative copy of data to run migrations. Verify:

- Record counts.
- Converted values.
- Post-migration constraints.
- Indexes and foreign keys.
- Execution time.
- Rollback or recovery capability.

### 25.5. Generator testing

The same model and configuration must produce stable schemas. Golden files, compiling/validating targets, and comparing canonical representations can be used.

### 25.6. Contract tests between producer and consumer

Producers generate payloads per the new schema; consumers read those payloads. Test scenarios where producers and consumers are deployed at different versions.

Contract tests catch issues that isolated schema tests may miss, especially when business semantics change.

## 26. Common design mistakes

**Equating schemas with data.** A schema is a descriptive contract; a record is concrete data. Separating the two aids validation and version management.

**Describing types while ignoring semantics.** `Decimal` without currency, `Instant` without timezone contract, `String` without meaning. Business metadata and appropriate constraints are needed.

**Confusing optional with nullable.** Absent fields and `null` fields can carry different meanings. Specify clearly for each target.

**Assuming defaults apply at every layer.** JSON validators, deserializers, applications, and databases may handle defaults differently. Indicate clearly where they apply.

**Using one schema for every boundary.** Storage models and API contracts typically have different needs. Use separate projections to avoid exposing internal fields and creating unnecessary coupling.

**Ignoring target limitations.** A constraint without a direct representation in JSON Schema or SQL can be lost if the generator fails to report it. Classify and handle explicitly.

**Renaming fields without a transition plan.** Producers and consumers may run different versions. Aliases, dual-read/dual-write, or an appropriate migration strategy are needed.

**Reusing deleted Protobuf field numbers.** Old data may be misinterpreted. Reserve previously used numbers and names.

**Editing published schemas in place.** This destroys reproducibility and complicates handling historical data. Create a new version instead.

**Testing only schemas without testing data.** A valid schema does not guarantee real payloads or migrations are error-free. Fixtures and contract tests are needed.

**Not preserving lineage.** When generated schemas are wrong, users struggle to trace back to the DSL declaration. Preserve traceability.

## 27. Process for designing data schemas for a DSL

When adding a schema or generator to a DSL, follow these steps:

### Step 1: Identify purpose of use

Does the schema serve storage, APIs, events, configuration files, or multiple targets? Identify producers, consumers, and data lifecycle.

### Step 2: Identify domain concepts

List entities, value objects, enums, relations, and invariants. Define the business meaning of each field.

### Step 3: Choose data types

Determine value ranges, precision, scale, timezone, nullability, collections, and serialization representations.

### Step 4: Define keys and relationships

Select primary keys, natural keys, foreign keys, cardinality, and delete/update behavior.

### Step 5: Define constraints

Document required, unique, range, pattern, reference, cross-field rules, and where each constraint is enforced.

### Step 6: Choose target schema format

Choose SQL DDL, JSON Schema, XSD, Avro, Protobuf, or another format per requirements.

### Step 7: Define versioning and compatibility policy

Specify which changes are allowed, how defaults are handled, and how data is migrated.

### Step 8: Build generators and validators

Separate domain model, target mapping, rendering, and validation. Report unmappable features clearly.

### Step 9: Test data and consumers

Use valid/invalid fixtures, compatibility tests, migration tests, and contract tests.

### Step 10: Publish and govern

Store immutable versions, document schemas, record owners, provenance, and change procedures.

## 28. Comprehensive example: order schema for database and API

Suppose the DSL is:

~~~text
namespace sales {
  enum OrderStatus {
    PENDING
    CONFIRMED
    PAID
    CANCELLED
  }

  entity Customer {
    id: UUID required
    name: String required length(1..120)
    email: String required unique
  }

  entity Order {
    id: UUID required
    customerId: UUID required references Customer.id
    status: OrderStatus default PENDING
    total: Decimal(18, 2) required min(0)
    createdAt: Instant required
    note: String optional length(0..500)
  }
}
~~~

### 28.1. Logical schema

At the logical level:

- `Customer` has primary key `id`.
- `email` is unique.
- `Order` has primary key `id`.
- `customerId` references `Customer.id`.
- `status` belongs to `OrderStatus`.
- `total` is a non-negative decimal with specified precision and scale.
- `note` may be absent and has a length limit.

### 28.2. Illustrative SQL schema

~~~sql
CREATE TABLE Customer (
    id UUID PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE Orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    total DECIMAL(18, 2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    note VARCHAR(500),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES Customer(id),
    CONSTRAINT chk_orders_status
        CHECK (status IN ('PENDING', 'CONFIRMED', 'PAID', 'CANCELLED'))
);
~~~

This is illustrative SQL; UUID and timestamp syntax varies by database. Real generators need target profiles per dialect.

### 28.3. JSON Schema for API request

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateOrderRequest",
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "format": "uuid"
    },
    "status": {
      "type": "string",
      "enum": ["PENDING", "CONFIRMED", "PAID", "CANCELLED"],
      "default": "PENDING"
    },
    "total": {
      "type": "number",
      "minimum": 0
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  },
  "required": ["customerId", "total"],
  "additionalProperties": false
}
~~~

The API request does not need to accept `id` or `createdAt` if the server generates them. This demonstrates that an API request schema is a projection of the domain model, not a copy of the entire storage schema.

### 28.4. JSON Schema for response

The response can additionally include `id`, `createdAt`, and customer details:

~~~json
{
  "type": "object",
  "properties": {
    "id": { "type": "string", "format": "uuid" },
    "customerId": { "type": "string", "format": "uuid" },
    "status": {
      "type": "string",
      "enum": ["PENDING", "CONFIRMED", "PAID", "CANCELLED"]
    },
    "total": { "type": "number", "minimum": 0 },
    "createdAt": { "type": "string", "format": "date-time" }
  },
  "required": ["id", "customerId", "status", "total", "createdAt"],
  "additionalProperties": false
}
~~~

### 28.5. Schema changes in a later version

Suppose version 2 adds a `sourceChannel` field:

~~~text
property sourceChannel: String default "WEB"
~~~

If optional or default fields are handled properly, old payloads can still be read. However, verify whether old consumers ignore unknown fields. For databases, a migration adding the column and deciding on backfill is needed. For event schemas, compatibility must be checked per format and registry.

### 28.6. Pre-release checks

Before publishing a new schema, a team can:

- Validate schema syntax.
- Validate sample payloads.
- Compare compatibility against previous versions.
- Run migrations on a copy of data.
- Test producers and consumers.
- Verify mappings preserve `Decimal`, timezones, and enums.
- Review diffs of generated schema files.
- Confirm APIs do not expose internal fields.

## 29. Conclusion

A data schema is a contract describing the structure, types, and rules of data. In a DSL, schemas connect the domain model with databases, APIs, files, and messaging systems. They help producers and consumers understand the same structure, supporting validation, code generation, documentation, and change management.

When designing schemas, clearly specify the purpose, conceptual/logical/physical layers, data types, nullability, defaults, constraints, keys, relationships, and serialization format. Storage schemas and exchange schemas may need separate projections. Changes over time require versioning, compatibility policies, and controlled migrations.

A good schema not only keeps data in the right shape, it also preserves business meaning across system boundaries and versions. When a DSL uses a structured source model, generators follow clear rules, and real data is tested, schemas become a reliable foundation for persistence and exchange.
