# Schema Description

In a system using a Domain-Specific Language (DSL) to define APIs and data, components need a unified way to describe the shape, types, meaning, and rules of exchanged data. An API request might contain a customer ID, an amount, a creation timestamp, and a list of items; a response might contain status, results, and pagination information. If each service interprets fields in its own way, discrepancies easily arise: the same field having different types, a field required in one service being optional in another, or a small change breaking a deployed consumer.

**Schema description** is the structured declaration of what shape data is allowed to have, what fields it contains, what data types they have, which fields are required, what constraints must be satisfied, what relationships exist, and how the data is represented when stored or transmitted over an API. A schema can serve as a contract between producer and consumer, between an application and a database, or between components within a DSL.

For example, a schema for an order can describe:

~~~text
schema Order {
    id: OrderId required;
    customerId: CustomerId required;
    createdAt: Instant required;
    currency: CurrencyCode required;
    total: Decimal(precision = 18, scale = 2) required;
    status: OrderStatus required;
    items: List<OrderItem> minItems 1;
    note: String optional maxLength 500;
}
~~~

This declaration states that an Order has an identifier, a customer, a creation timestamp, a currency, a total amount, a status, at least one item, and an optional note. Validators can use the schema to check data; API tools can use it to generate documentation; code generators can produce Java records or DTOs; database mappers can map fields to columns; and DSL editors can provide completion based on field types.

A schema is not just a list of fields. It also has semantics: Decimal differs from Float; null differs from missing; an identifier differs from an arbitrary string; a reference differs from a nested object; an enum has a finite set of values; a field may be read-only or appear only in responses; a constraint may depend on multiple fields. A good schema description must make both this structure and meaning explicit.

## 1. What is a Schema?

A schema is a declarative model describing the structure and rules of a dataset. It defines which values are considered valid in a specific context.

A schema typically describes:

- The name and identifier of the data type.
- Fields or properties.
- The data type of each field.
- Cardinality: a single value, optional, or a list of multiple values.
- Requiredness, nullability, default, and computed behavior.
- Constraints such as length, numeric range, pattern, or relationships between fields.
- References to other schemas or entities.
- Metadata such as description, examples, deprecation, and sensitivity.
- Serialization and versioning rules if the schema is used as an exchange contract.

### Schema and data instance

A schema describes the kind of data; an instance is a concrete value conforming to the schema.

Schema example:

~~~text
schema Customer {
    id: CustomerId required;
    displayName: String required maxLength 120;
    email: EmailAddress optional;
}
~~~

Illustrative instance:

~~~json
{
  "id": "CUS-1042",
  "displayName": "Nguyen An",
  "email": "an@example.test"
}
~~~

A schema can be used to validate many instances. An instance does not become a schema merely because it contains all the fields; a schema also defines the types, constraints, and semantics of those fields.

### Schema and type

A type answers the question of what kind a value belongs to, such as Integer, String, Order, or Instant. A schema typically combines multiple types and rules to describe a complete structure. In a DSL, a type system can serve as the foundation for building a schema language.

### Schema and contract

A contract describes the agreement between components. A schema is often an important structural part of a contract, but an API contract also includes method, path, authentication, status codes, error behavior, pagination, idempotency, and other operational rules. Having request/response schemas alone does not constitute the entire API contract.

## 2. The Role of Schemas in API and Data DSLs

A schema is the intersection between many parts of a system.

### Data design

Schemas describe entities, records, value objects, events, commands, and responses. They help teams align on fields, types, and semantics before writing code.

### API design

Request and response schemas define the payloads that clients send and servers return. From them, OpenAPI, API documentation, client SDKs, and validators can be generated.

### Data validation

Validators check whether payloads have the right types, required fields, enums, formats, and constraints. Validation can happen at compile time, at the request boundary, or before storing data.

### Storage

A schema can map to relational tables, document collections, columnar data, or binary records. However, API schemas and database schemas do not necessarily have to be identical because each serves a different purpose.

### Code generation

Code generators can produce DTOs, Java records, serializers, deserializers, mappers, database migrations, or test fixtures from a schema.

### Data exchange

Schemas clarify how producers and consumers interpret payloads. A schema registry can store versions and check compatibility before publishing.

### Governance

Schemas can carry owner, classification, retention, sensitivity, deprecation, and lineage metadata to support data governance.

## 3. Common Types of Schemas

A system may have multiple types of schemas describing the same data domain across different boundaries.

| Schema type | Purpose | Example |
|---|---|---|
| Domain schema | Business conceptual model | Order, Customer, Invoice. |
| API request schema | Payload sent by client | CreateOrderRequest. |
| API response schema | Payload returned by server | OrderResponse. |
| Event schema | Data emitted via message/event bus | OrderCreated. |
| Database schema | Tables, columns, indexes, and constraints | orders, order_items. |
| Configuration schema | Configuration file structure | ServiceSettings. |
| File/document schema | JSON, XML, or document structure | ImportBatch. |
| Binary schema | Binary data structure | Protocol Buffers message. |
| Analytics schema | Data structure for analytics | DailySalesFact. |

### Do not mechanically use one schema for every boundary

A domain model may contain internal fields that should not be exposed through an API. An API response may aggregate multiple entities or rename fields for client convenience. A database may be normalized into multiple tables while an API returns a nested object. An event schema may keep immutable fields so older consumers can read historical data.

It is best to clearly identify which schema is the source of truth for each contract and how mapping between schemas is performed.

## 4. Basic Components of a Schema

A schema declaration typically has identity, version, field definitions, and metadata.

~~~text
schema Order version "2.1" {
    description = "An order placed by a customer";
    owner = "Commerce Platform";

    field id: OrderId {
        required = true;
        immutable = true;
    }

    field total: Money {
        required = true;
        description = "Total amount payable";
    }

    field status: OrderStatus {
        required = true;
        default = PENDING;
    }
}
~~~

### Schema identity

A schema name helps human readers recognize it, but a stable identity should include a namespace or URI. For example, `com.example.commerce.Order` avoids confusion with an `Order` schema in another domain.

### Version

A version identifies the structure and semantics of a schema at a point in time. One should not assume identical names imply identical contents.

### Field identity

A field can have a name and a stable ID. If a field is renamed, a stable ID or migration metadata helps distinguish a rename from deleting an old field and adding a new one.

### Description

A description explains business meaning, units, data sources, and usage conditions. A field name alone is often insufficient; for example, `amount` needs clarification on whether it is gross amount, net amount, or tax amount.

### Metadata

Metadata can include owner, tags, classification, deprecation, source, retention, examples, and generation hints. Metadata that affects semantics must be distinguished from metadata intended only for tooling.

## 5. Primitive Data Types

A schema language needs a clear set of basic data types.

### Boolean

Boolean represents true or false. If data may be unknown or not yet provided, it should not be coerced to false; nullable/optional or a tri-state type should be distinguished according to semantics.

### Integer

Integer represents whole numbers. A schema should specify the value range and signedness if target formats have limits.

~~~text
quantity: Integer(min = 0, max = 1000000);
retryCount: Int32(min = 0);
sequence: Int64(min = 0);
~~~

### Decimal

Decimal is suitable for currency and values requiring exact precision. Precision and scale should be described instead of arbitrarily using binary floating point.

~~~text
unitPrice: Decimal(precision = 18, scale = 2);
taxRate: Decimal(precision = 7, scale = 4);
~~~

### Float and Double

Float/Double are suitable for measurement data or scientific calculations where floating-point rounding error is acceptable. They should not be used for currency when exact rounding is required.

### String

String is a sequence of characters. A schema can specify `minLength`, `maxLength`, `pattern`, normalization, or allowed alphabet. It is necessary to specify whether length is measured in bytes, UTF-16 code units, or Unicode code points when limits have technical significance.

### Bytes

Bytes represent binary data. When serialized to JSON, an encoding such as Base64 is typically needed; the schema must specify the encoding and size limits.

### Date, Time, and DateTime

Temporal types need to be distinguished:
- Date: calendar date without a time of day.
- LocalTime: local time without a timezone.
- LocalDateTime: local date and time with an unspecified offset.
- Instant: a point in time on the timeline.
- OffsetDateTime: date and time with a UTC offset.
- ZonedDateTime: date and time bound to a timezone rule set.

A single generic String type should not be used for all temporal fields when accurate validation and timezone handling are required.

### Duration

Duration represents a span of time, such as a 30-second timeout or a 4-hour SLA. Units or a standard format must be specified.

### Identifier

Identifier represents a domain identifier. It may be serialized as a string, but its semantics differ from a free-form string. A schema can specify prefix, format, uniqueness scope, and immutability.

### URI, Email, IP, and specialized formats

Formats such as URI, email, IPv4/IPv6, or CIDR can be described using a dedicated type or a String with a format constraint. Dedicated types help tooling understand semantics better.

## 6. Composite Types: Record, Object, and Nested Schema

An object/record combines multiple named fields.

~~~text
schema Address {
    line1: String required maxLength 150;
    line2: String optional maxLength 150;
    city: String required;
    postalCode: PostalCode optional;
    country: CountryCode required;
}

schema Customer {
    id: CustomerId required;
    name: String required;
    address: Address required;
}
~~~

### Nested object

A nested schema represents an ownership structure. `Customer.address` contains an `Address` object. If `Address` is a value object without its own identity, a nested representation is usually appropriate.

### Reusable type

If multiple schemas share `Address`, a separate schema/type can be defined and referenced. This reduces duplication, though version dependencies must be managed.

### Inline schema

A small object used in only one place can be declared inline. Reusability and generated type naming should be considered.

### Record with dynamic fields

Some structures have a non-fixed set of keys, such as a map from locale to label. Schemas should use `Map<K,V>` with explicit key/value types rather than an unconstrained object.

## 7. Collections: List, Set, and Map

Collections describe multiple values. Ordered and unordered collections must be distinguished.

### List

A list preserves order and can contain duplicate elements.

~~~text
items: List<OrderItem> minItems 1 maxItems 200;
~~~

### Set

A set represents a collection of unique values, independent of order. If the exchange format lacks a dedicated set type, the serializer may represent it as an array, while the validator must check uniqueness.

~~~text
permissions: Set<Permission>;
~~~

### Map

A map associates keys with values.

~~~text
localizedNames: Map<LocaleCode, String>;
quantitiesByWarehouse: Map<WarehouseId, Integer>;
~~~

The schema must specify the key type and key serialization rules. JSON objects only allow string keys, so maps with complex keys require explicit mapping.

### Tuple

A tuple is a positional collection of values that may have different types.

~~~text
coordinate: Tuple<Decimal, Decimal>;
~~~

Tuples are useful for fixed structures, though records with named fields are generally easier to read and evolve.

### Cardinality

Constraints such as `minItems`/`maxItems` or exact size specify the number of elements. An empty collection must be distinguished from a missing or null field.

## 8. Enums and Finite Discriminated Types

An enum restricts values to a defined set of names or codes.

~~~text
enum OrderStatus {
    PENDING;
    CONFIRMED;
    PAID;
    SHIPPED;
    CANCELLED;
}
~~~

### Enum code and label

An API should have stable codes, while display labels can be translated. Translated labels should not be used as wire values because language changes would alter the contract.

### Unknown enum value

A consumer might receive a new enum value from a newer producer. Schemas and code generation need to define how to handle it: reject, preserve the unknown value, or map to an `UNKNOWN` state. For event contracts requiring compatibility, the ability to preserve unknown enums can be important.

### Enum evolution

Adding an enum value can be breaking for consumers using exhaustive switches. Therefore, adding values is not always backward-compatible. How consumers handle unknown values must be considered.

### Discriminated union

A union has multiple variants distinguished by a tag.

~~~text
union PaymentMethod discriminator "kind" {
    CardPayment;
    BankTransfer;
    CashOnDelivery;
}
~~~

Each variant has its own schema. The discriminator helps deserializers identify the right subtype without guessing from coincidental fields.

## 9. Optional, Nullable, Missing, and Default

This is one of the most error-prone areas when describing schemas.

### Required

Required means the field must appear in the payload or object according to the contract.

### Optional

Optional means the field may be omitted. If the field is omitted, the consumer can apply specific semantics such as "not provided."

### Nullable

Nullable means the field may be present with a `null` value. `null` may signify unknown, not applicable, or intentional clearing, depending on the contract.

### Missing differs from null

Example:

~~~json
{}
~~~

The `nickname` field is missing.

~~~json
{
  "nickname": null
}
~~~

The field is present with value `null`. These two payloads can carry different meanings in a PATCH API: missing keeps the old value, whereas `null` clears the value.

### Default

A default is the value used when a field is not supplied according to a defined rule. It must be specified whether the default is applied at the client, server, deserializer, or database.

~~~text
pageSize: Integer optional default 50;
enabled: Boolean required default true;
~~~

### Required and nullable can coexist

A field may be required to appear while its value is allowed to be `null`. For example, `middleName` must be present in a standard export but may be `null` if unknown. Schemas need to express these two dimensions independently.

### Default does not replace required semantics

If a field has a default, a payload omitting the field may still be valid. However, the system needs to define whether the default is materialized into the model or only used on read.

## 10. Constraints and Validation Rules

Constraints describe conditions that data must satisfy.

Common groups:

- Numeric range: `min`, `max`, `exclusiveMin`, `exclusiveMax`.
- String length: `minLength`, `maxLength`.
- Pattern: regular expression or format.
- Collection size: `minItems`, `maxItems`, `uniqueItems`.
- Requiredness and nullability.
- Enum membership.
- Uniqueness within a scope.
- Cross-field validation.
- Referential integrity.
- Business invariants.

Example:

~~~text
schema User {
    id: UserId required;
    email: EmailAddress required;
    age: Integer min 0 max 130;
    password: String minLength 12 maxLength 128;
    roles: Set<Role> minItems 1;
}
~~~

### Field-level constraints

Field-level constraints check a single value independently, such as a non-negative amount or a properly formatted email.

### Cross-field constraints

Cross-field constraints check relationships, such as `endAt` must be after `startAt`, `minValue` not greater than `maxValue`, or `currency` matching the account.

~~~text
constraint validDateRange on Booking {
    endAt > startAt;
}
~~~

### Conditional requirement

A field may be required when another field holds a specific value.

~~~text
if deliveryMode == PICKUP then pickupLocation required;
if deliveryMode == SHIPPING then shippingAddress required;
~~~

### Uniqueness

Uniqueness can apply within an object, a batch, a table, or the entire system. A schema needs to specify the scope and whether checking requires storage access.

### Referential integrity

A reference must point to an existing entity of the right type. Validation might only check the ID format at the boundary; checking that the target exists requires a lookup or appropriate transaction.

### Constraints and business rules

Schema constraints should describe data validity. Business rules that depend on state or timing, such as not being able to cancel a shipped order, may belong to domain rules rather than pure schemas. Clear separation keeps the schema from becoming a dumping ground for all workflow logic.

## 11. References, Relationships, and Ownership

A schema needs to describe when data is nested directly and when it references another entity.

### Embedded value

An address can be embedded in `Customer` if it is a value component of `Customer` and has no independent lifecycle.

### Entity reference

`Order` can reference `Customer` via `CustomerId`. `Customer` exists independently and can be used by many `Order`s.

~~~text
schema Order {
    id: OrderId required;
    customer: Reference<Customer> required;
}
~~~

### One-to-one, one-to-many, and many-to-many

A domain model can describe relationship cardinality:
- One Order has one Customer.
- One Customer has many Orders.
- One Product can appear in many Orders and one Order has many Products.

### Ownership and cascade

If a child belongs to the parent's lifecycle, deleting the parent may delete the child. If a child is an independently referenced entity, it should not be cascade-deleted merely because a parent is deleted. Schema metadata can describe ownership, though deletion behavior typically belongs to persistence/domain policies.

### Circular reference

Entities can reference each other circularly. Serializers must avoid infinite recursion, potentially using identity references or a graph format. For JSON trees, a strategy such as ID references must be chosen instead of infinite object embedding.

### Reference resolution

A schema can define references by ID, URI, natural key, or composite key. Scope and resolution rules must be specified.

## 12. Inheritance, Composition, and Polymorphism

Schemas can reuse structure through inheritance or composition.

### Inheritance

A subtype inherits fields from a base type.

~~~text
schema Person {
    id: PersonId required;
    name: String required;
}

schema Employee extends Person {
    employeeNumber: String required;
    department: DepartmentCode required;
}
~~~

Inheritance can fit a domain type hierarchy, but when serializing, the discriminator and how consumers identify subtypes must be specified.

### Composition

Composition combines smaller schemas into larger ones without creating a subtype relationship.

~~~text
schema AuditFields {
    createdAt: Instant required;
    updatedAt: Instant required;
}

schema Order {
    id: OrderId required;
    audit: AuditFields required;
}
~~~

### Polymorphism

A field can accept one of several subtypes. A discriminator or tagged union is generally safer than inferring subtypes from the set of present fields.

### Multiple inheritance

If multiple base schemas are allowed, field conflicts, precedence, and semantics must be specified. Many systems choose composition to avoid diamond inheritance and ambiguity.

### Schema composition

Operators such as `allOf`, `anyOf`, and `oneOf` in JSON Schema have distinct semantics. A DSL should clearly define how constraints combine and how duplicate fields are handled.

## 13. Schemas for API Requests and Responses

API schemas describe data at the communication boundary. Requests and responses usually serve different purposes, so the same schema should not be used by default for both directions.

### Request schema

A request typically contains fields the client is allowed to send. Certain fields like server-generated IDs, audit timestamps, or computed statuses may be forbidden.

~~~text
schema CreateOrderRequest {
    customerId: CustomerId required;
    currency: CurrencyCode required;
    items: List<CreateOrderItem> minItems 1;
    note: String optional maxLength 500;
}
~~~

### Response schema

A response can contain IDs, status, timestamps, links, and aggregated data.

~~~text
schema OrderResponse {
    id: OrderId required;
    customerId: CustomerId required;
    status: OrderStatus required;
    total: Money required;
    createdAt: Instant required;
    items: List<OrderItemResponse> required;
}
~~~

### Create, update, and patch

A create request typically requires enough data to create the resource. `PUT` may represent replacing the entire resource according to the contract; `PATCH` represents a partial update. A `PATCH` schema must clearly describe missing, `null`, and field-clearing semantics.

### Read-only and write-only

A field may be returned only or accepted only. For example, `password` is write-only; `createdAt` is typically read-only. Schema metadata needs to be interpreted consistently by code generators and API documentation.

### Request context

Some information belongs in headers/path/query rather than the body, such as tenant ID, locale, page token, or idempotency key. The API contract must describe where data is passed and its corresponding schema.

## 14. Schemas for Events and Messages

Event schemas often have different evolution requirements than request/response schemas.

An event may consist of an envelope and a payload:

~~~text
schema EventEnvelope<T> {
    eventId: UUID required;
    eventType: String required;
    occurredAt: Instant required;
    producer: ServiceId required;
    schemaVersion: String required;
    correlationId: UUID optional;
    payload: T required;
}
~~~

### Event identity

Event IDs support deduplication and tracing. Event type together with schema version tells the consumer which contract to interpret the payload under.

### Immutable events

Published events are generally treated as immutable. When semantics change, a new event version/type or an additional new event is usually created rather than rewriting history.

### Additive evolution

Adding an optional field can be compatible with consumers that ignore unknown fields, if serialization and consumer policies allow it. Adding a required field usually poses risks for older producers.

### Unknown fields

Consumers should have a strategy for unknown fields: ignore, preserve when proxying, or reject according to contract. With an event bus having many independent consumers, forward compatibility is often important.

### Event payload is not a database row

An event describes an occurrence that happened, not necessarily the entire current state of an entity. Event schemas need event-oriented names and semantics, such as `OrderPlaced`, rather than an arbitrary copy of an `Order` table.

## 15. Schema Description and Serialization Formats

A schema describes data abstractly; a serialization format determines how data is encoded into bytes or text.

One schema can be serialized using JSON, XML, YAML, CBOR, Avro, or Protocol Buffers given an appropriate mapping.

| Format | Characteristics | Common use cases |
|---|---|---|
| JSON | Human-readable, ubiquitous in HTTP APIs. | REST APIs, config, and document exchange. |
| XML | Has namespaces and a mature schema ecosystem. | Enterprise integration, SOAP, and document-centric data. |
| YAML | Easy to write for configuration, supports rich syntax. | IaC and config authoring. |
| Protocol Buffers | Compact binary, field numbering, and schema evolution. | RPC and service-to-service. |
| Avro | Schema-aware binary serialization, often used in data pipelines. | Event streaming and data platforms. |
| CBOR | Binary representation close to the JSON model. | IoT and constrained systems. |

### Schema is not identical to format

A domain schema can be mapped to JSON Schema for API validation and Avro for event streams. Two formats can express the same meaning while differing in nullability, defaults, unions, and unknown fields.

### Mappings must have rules

One should not assume every type converts one-to-one. Decimal, date-time, map keys, unknown enums, recursive references, and polymorphism require defined mappings.

### Canonical representation

If hashing, signatures, or byte comparison is needed, canonical serialization may be required. Canonicalization must define field ordering, number representation, Unicode normalization, and null/default behavior.

## 16. Describing Schemas with JSON Schema

JSON Schema is a vocabulary for describing and validating JSON structures. It supports `type`, `properties`, `required`, array constraints, `enum`, `pattern`, composition, and many other keywords.

Corresponding example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/commerce/order.schema.json",
  "title": "Order",
  "type": "object",
  "required": ["id", "customerId", "total", "status"],
  "properties": {
    "id": {
      "type": "string",
      "description": "Stable order identifier"
    },
    "customerId": {
      "type": "string"
    },
    "total": {
      "type": "number",
      "minimum": 0
    },
    "status": {
      "type": "string",
      "enum": ["PENDING", "CONFIRMED", "PAID", "CANCELLED"]
    },
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "additionalProperties": false
}
~~~

### type and properties

`type` specifies the JSON value kind; `properties` describes the object's fields. `required` is the list of fields that must be present.

### additionalProperties

This keyword determines whether an object can contain fields outside the declared list. Closing the schema with `false` helps catch typos, though it can affect forward compatibility if a consumer receives payloads with new fields.

### $ref

`$ref` enables reusing other schemas. URIs, versions, and resolution policies must be managed so as not to reference a document that changes unexpectedly.

### Composition keywords

`allOf`, `anyOf`, `oneOf`, and `not` support combining schemas. They are not entirely equivalent to OOP inheritance; validation semantics and discriminator strategies must be understood.

### Dialect/version

JSON Schema has multiple dialects/drafts. A schema should declare the appropriate dialect, and tooling must support the same vocabulary. Keywords from different drafts should not be mixed without defining behavior.

## 17. Describing Schemas with OpenAPI

OpenAPI describes HTTP APIs: paths, operations, parameters, request bodies, responses, security schemes, and schema components. It uses the Schema Object to describe payloads.

An API operation can reference a schema:

~~~yaml
paths:
  /orders:
    post:
      operationId: createOrder
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
components:
  schemas:
    CreateOrderRequest:
      type: object
      required:
        - customerId
        - items
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/CreateOrderItem'
~~~

### Schema component

Components allow reusing schemas across multiple operations. Creating one giant schema for every endpoint when request/response semantics differ should be avoided.

### Parameter schema

Path, query, header, and cookie parameters also need schemas. Data types in URLs may have serialization rules different from JSON bodies.

### Response schema

Each status code can return a different payload. `200`, `201`, `400`, `404`, and `500` should not be merged into a single response shape if semantics differ.

### OpenAPI and source DSL

An internal DSL can be the source of truth from which OpenAPI is generated; or OpenAPI can be the source imported into the DSL. Either way, it must be specified which artifacts may be edited directly and how round-trips are handled.

## 18. Describing Schemas with Protocol Buffers and Avro

Schema-aware formats often require their own identity and evolution rules.

### Protocol Buffers

Protocol Buffers uses messages and field numbers. Field names can change in source, but field numbers are critical for wire compatibility.

Example:

~~~proto
syntax = "proto3";

message Order {
  string id = 1;
  string customer_id = 2;
  int64 created_at_epoch_ms = 3;
  string currency = 4;
  int64 total_minor_units = 5;

  reserved 6;
  string status = 7;
}
~~~

Deleted field numbers must not be reused if wire compatibility must be guaranteed. Changes to type, cardinality, `oneof`, and default semantics must be evaluated.

### Avro

Avro schemas typically define records, fields, types, defaults, and unions. Reader/writer schema resolution allows certain forms of evolution, but compatibility depends on reading direction and resolution rules.

Example:

~~~json
{
  "type": "record",
  "name": "Order",
  "namespace": "example.commerce",
  "fields": [
    {"name": "id", "type": "string"},
    {"name": "customerId", "type": "string"},
    {"name": "note", "type": ["null", "string"], "default": null}
  ]
}
~~~

### Field identity

In JSON, fields are typically identified by name. In Protobuf, field numbers serve as wire identity; in Avro, names and aliases participate in resolution. An intermediate schema DSL must retain sufficient metadata to generate the target format properly.

### Default semantics

Defaults in a DSL, JSON Schema, Protobuf, and Avro can differ. Defaults should be defined at the domain layer along with mapping rules rather than mechanically copying keywords.

## 19. Schema Validation in the Data Lifecycle

Validation can occur at multiple stages.

~~~mermaid
flowchart TD
    A[Schema DSL declaration] --> B[Parse and resolve]
    B --> C[Schema validation]
    C --> D[Generate API / DTO / validators]
    D --> E[Receive payload]
    E --> F[Decode and normalize]
    F --> G[Runtime validation]
    G --> H[Domain processing]
    H --> I[Persistence / event publication]
~~~

### Parse-time validation

Checks schema DSL syntax: braces, field declarations, type syntax, and annotation formats.

### Schema-time validation

Checks that type references exist, there are no duplicate fields, constraints are valid, dependencies resolve, and schema compositions do not conflict.

### Compile-time validation

If the DSL has a type system, mappings between schemas, API operations, serializers, and target types can be checked prior to deployment.

### Runtime validation

Checks actual payloads at the trust boundary. External payloads must not be trusted simply because a client SDK was generated from the schema.

### Persistence validation

Checks invariants before writing data. Constraints like uniqueness or foreign keys need protection via transactions/database constraints to avoid races between validation and writing.

### Validation result

A validation result should include path, error code, expected constraint, actual type/value summary, and source schema version. Simply returning an "invalid data" string that cannot be processed automatically should be avoided.

## 20. Schema Evolution and Versioning

Schemas change with business requirements. Versioning helps producers and consumers know how to interpret data.

### Semantic versioning

Major/minor/patch can be used if compatibility rules are clearly defined:
- Major: changes that may break the contract.
- Minor: compatible extensions per policy.
- Patch: metadata or description fixes that do not alter semantics.

Semver labels should not be used without actual compatibility rules.

### Immutable published schema

A published schema version should be considered immutable. If edits are needed, create a new version. This enables historical events and older clients to be interpreted consistently.

### Schema registry

A registry stores schema versions, IDs, metadata, compatibility policies, and reference dependencies. Producers can register new schemas; the registry checks compatibility before allowing publication.

### Version pinning

APIs or event producers can pin a schema version. Consumers need to know the payload's version or schema ID to decode it accurately.

### Migration

Migration transforms data or models from an old schema to a new schema. It may involve field renames, splits, merges, unit conversions, or representation changes.

### Schema version and API version

API versions and schema versions are related but do not necessarily match. An endpoint can keep its path version while its response schema expands; or one schema can be used by multiple API versions.

## 21. Backward, Forward, and Full Compatibility

Compatibility must be evaluated from both producer and consumer perspectives.

### Backward compatibility

A newer consumer can read data produced under an older schema.

Examples typically compatible if:
- Adding an optional field with an appropriate default.
- The newer consumer accepts older payloads missing the new field.

### Forward compatibility

An older consumer can read data produced under a newer schema.

Examples potentially compatible if:
- The newer producer adds a field and the older consumer ignores unknown fields.
- The enum consumer has a strategy for handling unknown values.

### Full compatibility

Both older consumers reading new data and newer consumers reading old data work according to the contract.

### Common breaking changes

- Removing a field in use by consumers.
- Changing a field's type, such as String to Integer.
- Changing semantics or units without changing the name.
- Adding a required field without a default for older producers.
- Narrowing the value range.
- Changing enum codes or discriminators.
- Changing nullability.
- Changing the meaning of missing/null/default.
- Changing identity or reference resolution.

### Compatibility depends on policy

Adding an optional field can still break a strict consumer if the consumer rejects unknown properties. Thus, compatibility must be verified against the actual behavior of producers/consumers and formats, not just a generic checklist.

## 22. Designing Schema Migrations

Migrations must describe how to convert existing data without losing semantics.

For example, a `fullName` field is split into `givenName` and `familyName`.

~~~text
migration Customer_1_to_2 {
    from Customer@1;
    to Customer@2;

    transform {
        givenName = splitName(fullName).first;
        familyName = splitName(fullName).last;
    }
}
~~~

This syntax is illustrative. Real migrations need to handle multi-part names, whitespace, missing data, and cases that cannot be split deterministically.

### Expand and contract

A common strategy:
1. Add the new field while older consumers continue working.
2. The producer begins writing both old and new fields.
3. Consumers switch to reading the new field.
4. Backfill historical data.
5. Stop writing the old field once all consumers have migrated.
6. Remove the old field in a subsequent version.

### Data backfill

Backfilling updates existing data. It requires idempotency, batching, checkpoints, retries, and resumability.

### Dual read/write

During the transition period, a service may read the new field first and fall back to the old field, or write both. Conflicting values between the two sources must be avoided.

### Rollback

Rolling back code does not necessarily roll back migrated data. Migrations need a forward-fix strategy or reverse migration if possible.

### Audit migration

Record source/target schema versions, migration ID, timestamp, succeeded/failed record counts, and per-record errors. Avoid logging sensitive data unnecessarily.

## 23. Schema Registry and Dependency Management

When multiple teams share schemas, a registry helps govern contracts.

A schema registry can manage:
- Schema ID and subject.
- Namespace and version.
- Serialization format/dialect.
- Compatibility mode.
- Owner and documentation.
- References to other schemas.
- Lifecycle: draft, approved, deprecated, retired.
- Signatures or provenance.
- Usage and consumer inventory.

### Subject naming

Subjects can be named by topic, API operation, record type, or domain. Conventions must avoid name collisions across environments and tenants.

### Reference dependency

An `Order` schema might reference `Address`, `Money`, and `CustomerId`. The registry needs to know which dependency versions are used so `Order` can be resolved reproducibly.

### Compatibility check in CI

When a PR changes a schema, CI can compare the new version against the published version and consumer contracts. If there is a breaking change, require a migration plan or a new API version.

### Deprecation lifecycle

A field or schema can move through these states:
- Active.
- Deprecated.
- Sunset announced.
- Retired.

Deprecation requires replacement guidance, a sunset date, and usage metrics if available.

## 24. Metadata and Documentation in Schemas

Schemas should contain information that helps both humans and tooling understand the data.

Useful metadata:
- Description and display name.
- Owner/team.
- Example values.
- Format and unit.
- Sensitivity classification.
- Read-only/write-only.
- Deprecated and replacement.
- Data lineage/source.
- Retention category.
- PII/secret markers.
- Validation message key.
- UI hints such as display order or widget type.

### Meaningful descriptions

For example, `amount: Decimal` is not enough. Describe it as "Total amount payable by the customer, excluding shipping fees" or "Value in minor currency units" to prevent misinterpretation.

### Units

Numeric fields should state their units: milliseconds, bytes, meters, percent, basis points, or minor currency units. Do not rely solely on field names.

### Examples

Examples help readers understand formats, though they do not replace validation. Examples should use synthetic or sanitized data and contain no real personal information.

### UI metadata

Metadata for form renderers can specify labels, placeholders, ordering, or widgets. Presentation hints should be separated from core schema semantics so consumers do not depend on a specific UI.

## 25. Unknown Fields and Strictness Policy

When schemas evolve, payloads may contain fields unknown to the consumer.

### Strict mode

Reject unknown fields. Suitable for boundaries needing tight control, catching typos, and rejecting out-of-contract payloads.

### Permissive mode

Ignore unknown fields. Can help older consumers keep reading newer payloads.

### Preserve mode

Retain unknown fields when parsing and re-serializing. Useful for gateways or proxies forwarding payloads without understanding every field.

### Per-boundary policy

One policy does not have to apply everywhere. A public API may be permissive on responses and strict on requests; security-critical config may be strict; event consumers may preserve unknown fields.

### Unknown enum values

Unknown enum values are a separate case from unknown fields. Consumers need a safe fallback and must not assume enums only contain values known at compile time.

### Forwarding

If a service reads and re-writes a payload, dropping unknown fields can lose data sent by newer producers. Consider preserve behavior for pass-through services.

## 26. Schema Mapping Between DSL and Java

An API/data DSL can generate Java types to reduce boilerplate and improve type safety.

Schema example:

~~~text
schema Order {
    id: OrderId required;
    total: Decimal(18, 2) required;
    status: OrderStatus required;
    note: String optional nullable;
}
~~~

Can map to Java:

~~~java
public record Order(
    OrderId id,
    BigDecimal total,
    OrderStatus status,
    @Nullable String note
) {}
~~~

### Type mapping

| Schema type | Suggested Java mapping |
|---|---|
| Boolean | boolean or Boolean |
| Int32 | int or Integer |
| Int64 | long or Long |
| Decimal(p,s) | BigDecimal |
| String | String |
| Bytes | byte[] or ByteBuffer |
| Instant | Instant |
| LocalDate | LocalDate |
| Duration | Duration |
| List<T> | List<T> |
| Set<T> | Set<T> |
| Map<K,V> | Map<K,V> |
| Enum | Java enum or extensible value type |
| Reference<T> | ID type or reference wrapper |

### Primitive and boxed types

Java primitives cannot represent `null`. If a schema is nullable or optional, the generator must choose boxed types, `Optional` wrappers, or a presence-aware representation.

### Optional is not simply Optional<T>

Java `Optional` often represents presence in API code, but it cannot always distinguish missing, explicit `null`, and an applied default. For PATCH or schema evolution, a tri-state wrapper may be needed.

### Decimal precision

`BigDecimal` preserves precision/scale better than `double`. Generators or validators should check precision/scale according to the schema.

### Enum extensibility

Closed Java enums can run into trouble when a server sends a new enum value. An unknown constant or a value object holding the raw string can be used depending on compatibility requirements.

### Validation annotations

Jakarta Bean Validation annotations can be generated for basic constraints. Cross-field or reference validation typically requires custom validators and runtime dependencies.

## 27. Schema Mapping with Databases

API schemas and database schemas are often related but not identical.

### Relational mapping

An object may map to multiple tables:
- `Order` to the `orders` table.
- `OrderItem` to the `order_items` table.
- `Customer` reference to a `customer_id` foreign key.

### Normalization

Databases may normalize data to reduce duplication, while APIs return nested objects for client convenience.

### Nullability

Database column `NULL` and API optional/null have different semantics. Mapping must define when an omitted field is stored as `NULL`, left unchanged, or uses a default.

### Defaults

Database defaults only run when a column is omitted from `INSERT` per database rules; sending an explicit `NULL` may not trigger the default. API deserializers may apply defaults before persistence. Avoid applying defaults twice in conflicting ways.

### Constraints

Unique, check, and foreign key constraints in the database protect data against race conditions. Application validation helps return user-friendly errors, but does not replace database constraints when concurrent integrity is required.

### Schema migration

Database migrations may include table creation/alteration, indexes, backfills, and constraint rollouts. They must be synchronized with API schema evolution and deployment order.

### Document databases

With document stores, schemas may be more flexible, but versions and validation policies are still required. Lacking a rigid database schema does not mean the application does not need a schema contract.

## 28. Schema Normalization and Canonicalization

Normalization standardizes data so validation and comparison are consistent.

Examples:
- Trim or preserve whitespace according to semantics.
- Normalize Unicode when identifiers require it.
- Normalize timestamps to UTC or preserve offsets.
- Normalize decimal scale.
- Normalize enum codes.
- Normalize URIs or emails according to published rules.
- Normalize map/set ordering during canonical serialization.

### Do not normalize arbitrarily

Not every string should be trimmed or lowercased. Passwords, signatures, opaque tokens, and user-entered text may require preserving exact byte/character semantics. Normalization must be driven by type and contract.

### Validate before or after normalization?

Order affects semantics. For example, `maxLength` can be checked before or after Unicode normalization. A schema DSL must define the pipeline so producers and consumers produce identical results.

### Canonical form

Canonical form is useful for hashing, signing, cache keys, and diffs. Nulls, omitted defaults, number notation, property ordering, and Unicode behavior must be specified.

## 29. Schemas and Data Quality

Schema validation checks structure and some invariants, but data quality is broader.

Data quality dimensions can include:
- Completeness: whether important fields have data.
- Accuracy: whether data reflects reality.
- Consistency: whether sources agree.
- Timeliness: whether data is sufficiently fresh.
- Uniqueness: whether duplicates exist.
- Validity: whether data conforms to schemas and rules.

A schema can guarantee `createdAt` is an `Instant`, but cannot prove on its own that the timestamp matches the real-world event time. Data quality rules or provenance may be needed.

### Schema validation and semantic validation

Schema validation verifies that data has the right structure. Semantic validation checks meaning, such as an `Order` total equaling the sum of line items plus tax. Domain invariants typically require dedicated logic.

### Data contract tests

Producers can test real payloads against schemas; consumers can declare assumptions and test compatibility. Contract tests help catch discrepancies before deployment.

## 30. Security and Privacy Metadata

Schemas can serve as the place to declare data classification and handling rules.

Example:

~~~text
schema CustomerProfile {
    id: CustomerId {
        classification = internal;
    }

    email: EmailAddress {
        classification = personal;
        pii = true;
    }

    accessToken: Secret {
        classification = secret;
        writeOnly = true;
        log = never;
    }
}
~~~

### PII and sensitive data

Schemas can mark fields containing personal, financial, or secret information. Tooling uses this metadata to warn when fields are logged, exported, or exposed.

### Secret type

Secrets should have a dedicated type/reference instead of a plain `String`. This helps prevent serializing secrets into responses, logs, or debug output.

### Read/write access

Field-level access metadata can support API projections or authorization policies, though access decisions must be enforced at runtime on the server.

### Redaction

Redaction can replace values with placeholders when displaying logs or errors. The original payload should not be altered before validation if doing so changes semantics.

### Retention and deletion

Schema metadata can specify retention categories or deletion policies. Actual enforcement requires integration with storage, auditing, and legal policies.

### Do not let the schema itself become the security boundary

Marking a field `internal` does not automatically stop an API from returning it. Runtime serializers, authorization, and API contracts must enforce metadata.

## 31. Schema References and Dependency Graphs

Large schemas often reference other types.

Example:

~~~text
schema Order {
    customer: CustomerRef required;
    items: List<OrderItem> required;
    shippingAddress: Address;
}

schema OrderItem {
    product: ProductRef required;
    quantity: Integer min 1;
    price: Money required;
}
~~~

### Namespace

Namespaces avoid naming conflicts and support ownership boundaries.

### Import

Schemas can import types from other modules or packages. Dependencies should be version-pinned for reproducible builds.

### Circular dependencies

Schema A referencing B and B referencing A can be valid with reference identities, but can complicate code generation and initialization. Forward declarations or extracting shared type modules must be supported.

### Dependency resolution

Resolvers must detect missing schemas, version conflicts, duplicate identities, and invalid cycles. Errors should pinpoint the dependency path causing the problem.

### Reference URI

A reference can use a fully qualified name, registry ID, or URI. Local file paths should not be used as public identities if schemas need to be exchanged across repositories.

## 32. Code Generation from Schemas

A schema can serve as input to multiple generators.

~~~mermaid
flowchart TD
    A[Schema DSL] --> B[Parse and resolve]
    B --> C[Canonical schema model]
    C --> D[Runtime validators]
    C --> E[Java DTOs]
    C --> F[OpenAPI / JSON Schema]
    C --> G[Database mapping]
    C --> H[Serialization adapters]
    C --> I[Documentation]
    C --> J[Test fixtures]
~~~

### Canonical schema model

Source DSL should be converted into a canonical model with resolved types, references, and metadata. Generators share the same model to avoid each generator interpreting the source differently.

### Deterministic generation

The same schema version and generator version should produce stable output. Field ordering, imports, annotations, and naming must be deterministic.

### Generated code ownership

Generated files should be marked and not edited manually if subsequent generations overwrite them. Custom behavior can live in partial classes, adapters, or designed extension points.

### Generator version

Generated artifacts can change when the generator is upgraded even if the schema has not changed. Builds should record generator/toolchain versions for reproducibility.

### Source mapping

Diagnostics from generated validators or target schemas should be able to point back to the source schema DSL field/constraint.

## 33. API Error Schemas and Validation Responses

When a payload is invalid, the API should return a structured error.

Example:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Request validation failed",
  "status": 400,
  "code": "VALIDATION_ERROR",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "MINIMUM",
      "message": "Quantity must be at least 1",
      "expected": 1,
      "actual": 0
    }
  ],
  "traceId": "trace-abc123"
}
~~~

### Stable error codes

Clients should handle error codes rather than parsing message text. Messages can change or be localized.

### JSON Pointer or field path

Paths must identify the erroneous field in the payload. JSON Pointer or a standard path syntax helps clients focus on the right field.

### Multiple errors

Validators can return multiple errors in a single response. Error counts and response sizes must be capped to prevent overly large responses for severely malformed data.

### Do not leak internals

Do not return stack traces, SQL, secrets, or internal class names to clients. A trace ID can be returned for authorized support log lookup.

### Error schema version

Error responses are also schema contracts and require compatibility. Older clients must have fallbacks when encountering new error codes.

## 34. Schemas for Pagination, Filtering, and Sorting

Collection APIs typically need contracts for page requests and responses.

~~~text
schema PageRequest {
    limit: Integer min 1 max 200 default 50;
    cursor: String optional;
}

schema Page<T> {
    items: List<T> required;
    nextCursor: String optional;
    hasMore: Boolean required;
}
~~~

### Offset pagination

Using `offset` and `limit` is simple, but can cause duplicates/missing items when data changes between pages, and large offsets are costly.

### Cursor pagination

A cursor represents a continuation position. It should be opaque to clients and tied to sort order or snapshot semantics.

### Filter schema

Filters should describe which fields are filterable, which operators are valid, and the corresponding operand types. Clients should not be allowed to pass arbitrary field names to build uncontrolled dynamic queries.

### Sort schema

Sort fields and directions need an allowlist. With multiple fields, a stable tie-breaker must be specified for consistent pagination.

### Query complexity

Query schemas can limit the number of filters, nesting depth, number of sort fields, and page size to prevent resource-intensive requests.

## 35. Schemas for PATCH and Partial Updates

Partial updates require clear semantics because fields can be missing, `null`, or carry a new value.

Example payload:

~~~json
{
  "displayName": "An Nguyen",
  "phone": null
}
~~~

A contract can define:
- `displayName` present: update the name.
- `phone` present and `null`: clear the phone number.
- `address` missing: keep the existing address unchanged.

### Presence-aware field

Fields can be represented using `Absent`, `Present(value)`, or `Present(null)` states when `null` is allowed. This avoids losing information when deserializing into an object where a field was omitted.

### Merge Patch and JSON Patch

JSON Merge Patch uses object merge semantics, where `null` typically deletes a member. JSON Patch uses a list of operations such as `add`, `remove`, `replace`, `move`, and `test`. The two formats have different semantics, and the schema must describe the exact contract.

### Validation after merge

For partial updates, validating individual fields is insufficient. After merging with the current state, whole-object invariants must be checked. For example, changing `currency` without updating `amount` could yield invalid data.

### Concurrency

`PATCH` can use `ETag`/`If-Match` or a version field to prevent overwriting concurrent updates. Payload schemas do not replace concurrency contracts.

## 36. Schema and Serialization Compatibility

A schema may be valid while serializers/deserializers remain incompatible.

Common issues:
- Large numbers exceeding JavaScript safe integer limits.
- Decimals converted to floating point.
- Timestamps losing timezone or precision.
- `null` and missing merged together.
- Unknown enum values rejected.
- Field order affecting signatures even when object semantics are unchanged.
- Binary fields encoded with the wrong Base64 variant.
- Differing Unicode normalization.
- Non-string map keys being altered.
- Polymorphic subtypes missing a discriminator.

### Wire compatibility tests

Check that payloads produced by an older producer version can be read by a newer consumer and vice versa according to the compatibility policy.

### Golden payloads

Store representative payloads for schema versions. Use them to test serialization, deserialization, and migration.

### Round-trip

Serializing and then deserializing must preserve semantics. With canonicalization or default materialization, byte output may differ, but model semantics must be clearly defined.

## 37. Schema Governance and Ownership

Schemas are shared assets. Without ownership, fields can be added or removed without anyone knowing which consumers are impacted.

### Schema owner

Each schema should have a team or domain owner responsible for its meaning and evolution.

### Consumer inventory

A registry or catalog should record which consumers use which schemas, which versions, and via which APIs/topics. This helps assess the blast radius before making breaking changes.

### Review policy

Public schema changes may require reviews from producer owners, consumer representatives, security, and data governance depending on the data type.

### Deprecation notice

Announcements for deprecated fields/schemas need replacements, sunset timelines, and consumer support plans.

### Schema catalog

A catalog can support searching by domain, owner, tag, classification, producer, and consumer. Descriptions and examples help reduce duplicate schemas.

### Data lineage

Schemas can link to data sources and downstream outputs. Lineage helps understand the impact when fields change.

## 38. Testing Schemas

Schemas should be tested as executable contracts.

### Schema compilation tests

Verify syntax, references, namespaces, dependencies, and constraints resolve properly.

### Positive validation tests

Valid payloads must be accepted, including boundary values, optional fields, defaults, and nested structures.

### Negative validation tests

Payloads with wrong types, missing required fields, invalid enums, out-of-range numbers, or unresolved references must be rejected with appropriate error codes.

### Compatibility tests

Verify new schema versions against backward/forward/full compatibility policies.

### Serialization tests

Verify round-trips, canonicalization, number precision, timestamps, Unicode, null/missing, and unknown fields.

### Code generation tests

Generate Java DTOs, validators, and OpenAPI, then compile or verify the contract. Confirm generated code does not lose semantics of the source schema.

### Migration tests

Use old schema fixtures to migrate to new ones, checking for data loss, defaults, renames, splits/merges, and rollback policies.

### Consumer-driven contract tests

Consumers declare key assumptions; producers run contract tests to confirm actual responses still satisfy them. This complements static schema compatibility.

### Security tests

Verify PII/secret metadata, redaction, read-only/write-only, field authorization, and no data leakage via validation errors.

## 39. Common Design Mistakes

**Using String for everything.** Identifiers, emails, dates, currencies, and secrets have distinct semantics. Dedicated types make validation and tooling more accurate.

**Failing to distinguish optional from nullable.** Missing payloads and explicit `null` can carry different meanings, especially in `PATCH`.

**Using Float for currency.** Floating-point errors can cause discrepancies during calculation and serialization. Use `Decimal` with precision/scale or integer minor units per the contract.

**Using one schema for both requests and responses.** Clients could send server-owned fields or fail to receive needed fields. Separate schemas by direction and use case.

**Omitting units.** A field `timeout: Integer` does not indicate milliseconds or seconds. Units must be part of the semantics.

**Using enums without accounting for unknown values.** Consumers may crash when producers add new values. Provide an appropriate extensibility strategy.

**Adding required fields to an active schema.** Older producers may not send the new field and newer consumers will reject it. Use defaults, migrations, or a new version.

**Changing semantics while keeping the same name and type.** For example, changing `amount` from gross to net while keeping it `Decimal`. This is a breaking change even though schema syntax did not change.

**Allowing unknown fields unintentionally.** Strictness must match the boundary; overly permissive handling can hide typos or field injection.

**Not managing schema references.** Unpinned dependency versions can cause the same schema to resolve to different structures across builds.

**Generating multiple outputs from different parsers.** OpenAPI, DTOs, and validators may interpret the schema differently. Use a shared canonical schema model.

**Treating validation as a guarantee of data quality.** Valid schema compliance does not prove data reflects truth or is still fresh.

**Lacking owners and a consumer inventory.** Breaking changes can break services without the producer knowing.

**Not testing actual serialization.** Schema compatibility on paper does not guarantee the wire format preserves number, timestamp, null, and enum semantics.

## 40. Schema Design Workflow in a DSL

A practical workflow may include:

1. **Identify purpose:** domain model, API request/response, event, configuration, or persistence schema.
2. **Identify owner and namespace:** choose a stable identity and responsible team.
3. **Model fields:** name, type, description, unit, requiredness, and mutability.
4. **Choose type semantics:** integer, decimal, temporal, enum, collection, record, union, and reference.
5. **Define constraints:** range, pattern, cardinality, uniqueness, and cross-field invariants.
6. **Define null/default:** distinguish missing, `null`, default, and computed values.
7. **Design relationships:** embedded, reference, ownership, and cardinality.
8. **Design serialization:** JSON, XML, Avro, Protobuf, or other formats.
9. **Define validation:** compile-time, boundary, domain, and persistence checks.
10. **Define API/event usage:** request/response direction, errors, pagination, and partial update semantics.
11. **Design evolution:** versioning, compatibility, migration, and deprecation.
12. **Add metadata:** examples, sensitivity, owner, retention, and documentation.
13. **Generate artifacts:** DTOs, validators, OpenAPI, serializers, migrations, and documentation.
14. **Test:** positive/negative, compatibility, wire, migration, security, and consumer contracts.
15. **Register and publish:** schema registry, review, release notes, and consumer notification.

## 41. Pre-Publish Schema Checklist

Before publishing a shared schema, verify:

- Does the schema have a stable namespace and identity?
- Are the owner and intended use clear?
- Does each field have a sufficiently specific type and description?
- Are unit, precision, scale, and temporal semantics documented?
- Are required, optional, nullable, and default clearly distinguished?
- Do collections specify cardinality and ordering semantics?
- Do enums have a policy for unknown values?
- Do references specify identity, scope, and resolution policy?
- Are cross-field constraints described and tested?
- Are request/response/event schemas separated by direction?
- Does the unknown-field policy fit the boundary?
- Does the serialization mapping preserve semantics?
- Are the schema version and compatibility mode defined?
- Are migration/backfill plans and tests in place?
- Are PII, secrets, read-only/write-only, and retention marked?
- Are generated DTOs/validators/OpenAPI equivalent to the source schema?
- Are the consumer inventory and deprecation policy ready?
- Do example payloads contain no real sensitive data?

## 42. Expected Outcomes After Schema Description Design

A complete schema description design for an API and data DSL typically provides:

- **Schema identity:** namespace, name, version, and owner.
- **Type system:** primitive, decimal, temporal, identifier, enum, record, collection, union, and reference.
- **Field contract:** type, requiredness, nullability, default, mutability, and direction.
- **Constraint model:** range, length, pattern, cardinality, uniqueness, cross-field, and referential integrity.
- **Relationship model:** embedded value, entity reference, ownership, inheritance, and composition.
- **Serialization contract:** JSON/XML/binary mapping, encoding, canonicalization, and unknown-field policy.
- **API/event contract:** request/response, event envelope, error schema, pagination, and partial update semantics.
- **Validation pipeline:** parse, schema compile, runtime boundary, domain, and persistence validation.
- **Evolution strategy:** schema version, compatibility policy, migration, deprecation, and registry.
- **Generated artifacts:** Java DTOs, validators, serializers, OpenAPI, database mappings, and documentation.
- **Governance metadata:** owner, examples, sensitivity, lineage, retention, and access policy.
- **Test strategy:** positive/negative, compatibility, serialization, migration, consumer contract, and security.

Schema description is the foundation for components across a system to understand data under a shared contract. A useful schema must clearly define identity, types, fields, cardinality, constraints, references, and the semantics of missing/null/default, while also specifying how data is serialized, validated, and evolved across versions. In an API and data DSL, schemas should be transformed into a canonical model shared by multiple tools for OpenAPI, DTOs, validators, persistence mappings, and documentation. With ownership, compatibility policies, migrations, and contract tests in place, schemas become assets that can be governed long-term, enabling producers and consumers to evolve independently while maintaining interoperability.
