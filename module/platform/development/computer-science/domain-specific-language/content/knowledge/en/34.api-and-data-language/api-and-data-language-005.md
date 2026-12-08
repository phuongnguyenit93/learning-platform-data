# Model Mapping

## 1. Model Mapping in API and Data DSLs

A Domain-Specific Language (DSL) typically has its own model for representing business concepts, data structures, rules, and relationships between components. When the DSL communicates with APIs, databases, message brokers, or other systems, the internal model must be transformed into a representation understood by the target system. The reverse direction is also necessary when data from APIs or storage is brought into the DSL.

**Model mapping** is the process of defining how components in a source model correspond to components in a target model, along with the rules for converting structures, data types, values, relationships, and semantics.

DSL example describing an order:

~~~text
order {
    id = "ORD-1042"
    customer {
        id = "CUS-81"
        display_name = "An Nguyen"
    }
    total = 1250000 VND
    status = PAID
}
~~~

An API may require JSON with a different structure:

~~~json
{
  "orderId": "ORD-1042",
  "customerId": "CUS-81",
  "customerName": "An Nguyen",
  "amount": 1250000,
  "currency": "VND",
  "paymentStatus": "paid"
}
~~~

The mapping must know that `customer.id` becomes `customerId`, `customer.display_name` becomes `customerName`, `total` is split into `amount` and `currency`, and the enum `PAID` is converted to the string `"paid"`. This is not merely renaming fields; it is a contract between two models.

In the context of API and data DSLs, model mapping helps:

- Decouple the domain model from specific API or database formats.
- Convert data between the DSL and external systems.
- Keep conversion rules consistent across multiple endpoints.
- Validate data before sending or after receiving.
- Support schema evolution and versioning.
- Trace the origin of values when debugging.
- Reduce errors caused by ambiguous type, unit, or structural conversions.

## 2. Source Models, Target Models, and Metamodels

Before writing mappings, the participating models must be clearly identified.

### 2.1. Source model

The source model is the model where data originates. In a DSL, it may be:

- An AST or typed AST of a program.
- A domain model produced after semantic analysis.
- A runtime object model.
- A model read from another API.
- A schema or metadata loaded from a repository.

Not every AST node is domain data. An AST may contain brackets, tokens, and source positions purely for syntax. Business model mapping should generally operate on the typed domain model after the parser and semantic analyzer have verified structure.

### 2.2. Target model

The target model is the structure to produce, such as:

- A REST request/response DTO.
- A GraphQL input or output type.
- A JSON document.
- An XML document.
- A database row or document.
- A message event.
- Another framework's model.
- A runtime or SDK data structure.

### 2.3. Metamodel

A metamodel describes the structure and rules of a kind of model. For example, a metamodel can define `Order` as having `id`, `customer`, `items`, `total`, and `status`, where each field has a type, cardinality, and constraints.

If a DSL lets users define custom models, the metamodel is the basis for the compiler to understand fields, types, relationships, and annotations before generating mappings.

### 2.4. Schema and instance

A schema describes data shape and constraints. An instance is a concrete dataset conforming to the schema.

For example, a schema specifies `amount` is `Decimal`, `currency` is an enum, and `customerId` is a string. An instance contains `amount` `1250.00`, `currency` `USD`, and `customerId` `C-19`.

Mapping can operate at the schema level (determining which fields correspond) or at the instance level (converting concrete values). Many systems need both: compile-time verification of mappings against schemas, and runtime application of mappings to each record.

### 2.5. Mapping is not parsing

Parsing transforms text into a syntactic structure. Mapping transforms one known structure into another structure. A parser can recognize the field `total`; the mapper decides whether `total` becomes `amount` and `currency` or maps to a different field.

### 2.6. Mapping is not validation

Validation determines whether data conforms to a schema or domain rules. Mapping may invoke validation before or after conversion, but these two responsibilities should be kept distinct so errors can be explained accurately.

## 3. Types of Mapping

Model mappings can be classified by direction and purpose.

### 3.1. Model-to-model mapping

Converts one object model into another object model, such as `DomainOrder` to `ApiOrderRequest`.

### 3.2. Model-to-document mapping

Converts a model into JSON, XML, YAML, Avro, or another document format.

### 3.3. Document-to-model mapping

Reads a document and constructs a typed object model. This process must handle missing fields, extra fields, type mismatches, and schema versions.

### 3.4. Model-to-relational mapping

Converts objects or domain relationships into tables, rows, columns, foreign keys, and join tables.

### 3.5. Model-to-event mapping

Converts domain changes into events with dedicated schemas, typically requiring event identity, timestamp, version, and payload.

### 3.6. One-way and bidirectional mapping

- One-way mapping: converts only source to target.
- Reverse mapping: converts target back to source using separate rules.
- Bidirectional mapping: keeps two models synchronized via a consistent rule set.

Bidirectional does not mean simply inverting every assignment. If a conversion loses information, the reverse direction cannot reconstruct the original data.

### 3.7. Static and dynamic mapping

Static mapping is resolved at compile or build time. Dynamic mapping is selected or interpreted at runtime based on metadata, tenant, version, or data type. Dynamic mapping is more flexible, but requires managing type safety and performance.

## 4. Determining Field Correspondences

A correspondence is a relationship indicating which source field or component corresponds to which target component.

### 4.1. Direct mapping

Two fields share the same meaning and compatible types:

~~~text
source.order_id -> target.orderId
source.created_at -> target.createdAt
~~~

### 4.2. Rename mapping

Field names differ while meanings match:

~~~text
source.display_name -> target.fullName
~~~

Correspondences should be declared explicitly rather than relying solely on automatic `snake_case`-to-`camelCase` rules. Naming rules only work when both schemas follow compatible conventions.

### 4.3. Nested mapping

The source has nested objects while the target may flatten them:

~~~text
source.customer.id   -> target.customerId
source.customer.name -> target.customerName
~~~

The reverse direction must reconstruct the `customer` object and specify how to handle cases where only one field is present.

### 4.4. One source to multiple targets

A field can be split:

~~~text
source.full_name -> target.firstName
source.full_name -> target.lastName
~~~

Splitting requires a reliable domain rule. Splitting on spaces can fail on multi-part names, names without spaces, or differing cultural conventions.

### 4.5. Multiple sources to one target

Multiple fields can be combined:

~~~text
source.country_code + source.phone_number -> target.phone
~~~

The mapping must specify formatting, normalization, and how to handle a missing part.

### 4.6. Derived fields

The target may contain a field computed from multiple source fields, such as `lineTotal = quantity × unitPrice`. It must be clear whether this is a derived value or independently stored data.

### 4.7. Constants and defaults

The target may need a fixed value or default when the source does not supply one. Distinguish:

- Constant: a value always assigned per the mapping contract.
- Default: used only when the source lacks a value.
- Fallback: a substitute value when a lookup or derivation fails or does not qualify.

Do not use defaults to mask missing required data errors.

### 4.8. Ignored fields

A source field may remain unmapped if the target does not need it. Ignoring fields should be explicitly declared or documented, especially when the field carries important business information.

## 5. Type Mapping

Two models may use different data types even when representing the same concept.

### 5.1. Primitive types

Common types:

- Boolean.
- Integer and integer types of varying widths.
- Decimal.
- Floating point.
- String.
- Binary or byte array.
- Date, Time, and DateTime.
- UUID or identifier.

Mapping must account for value ranges, precision, and serialization.

### 5.2. Numeric conversion

Converting `Long` to `Integer` can cause overflow. Converting `Decimal` to `Integer` may require rounding or rejecting the fractional part. Converting large integers to floating point can lose precision.

Rules must explicitly state:

- Exact conversion vs. narrowing conversion.
- Rounding mode.
- Overflow behavior.
- Precision and scale.
- Whether `NaN` or `Infinity` are permitted.

### 5.3. String conversion

Converting every value to `String` may be convenient for logging, but loses type information. Do not arbitrarily turn numbers, dates, or enums into strings when the target has explicit types.

### 5.4. Enum mapping

Enum names across two models can differ:

~~~text
Domain: PAID
API:    "paid"
DB:     2
~~~

Use an explicit mapping table. Do not rely on enum ordinals because declaration order can change.

### 5.5. Date and time

Date/time mapping must specify:

- `LocalDate` vs. `Instant`.
- Time zone.
- Offset.
- Precision to seconds, milliseconds, or nanoseconds.
- Serialization format.
- Daylight saving time rules.

A local date-time without a timezone cannot automatically be interpreted as a global instant without a convention.

### 5.6. Binary and encoded data

Byte arrays can be represented as Base64, hex, or binary fields. Encoding and size limits must be agreed upon.

### 5.7. Domain types

Types such as `Money`, `EmailAddress`, `PostalCode`, or `CustomerId` should retain their domain meaning instead of being flattened into primitives too early. Mappers may convert to primitives at the API boundary, but should restore domain types when data re-enters the domain.

## 6. Null, Missing, Empty, and Default

One common source of bugs is treating all "no value" cases identically.

### 6.1. Null

`null` typically indicates a field is present without a value, depending on schema and semantics.

### 6.2. Missing

Missing means a field does not appear in the payload. In update APIs, missing can mean keeping the current value.

### 6.3. Empty

An empty string, empty list, or empty object is a present value containing zero elements. It is not necessarily equivalent to `null`.

### 6.4. Default

A default is applied according to rules when a field is missing or `null`. Which case triggers the default must be specified.

### 6.5. Presence model

Three states can be modeled explicitly:

~~~text
FieldValue<T> =
    Missing
  | PresentNull
  | Present(T)
~~~

For PATCH APIs, this model distinguishes leaving a field unchanged, clearing its value, and setting a new value.

### 6.6. Nullability mismatch

If the source permits `null` while the target requires non-null, the mapper must:

- Reject with a diagnostic.
- Use a business-approved default.
- Omit the field if the target allows.
- Transition to a state requiring handling.

Do not automatically synthesize empty strings or `0` if they carry different business meaning from `null`.

## 7. Collections and Cardinality

Collections can differ in type, ordering, and element count.

### 7.1. List-to-list

Map each element using the same element mapper:

~~~text
target.items = map(source.items, mapOrderItem)
~~~

### 7.2. Set-to-list

Sets do not guarantee order across all implementations. If the target is a list and order matters, specify a sort key or deterministic ordering.

### 7.3. List-to-set

Converting a list to a set can eliminate duplicate elements. Define whether equality is based on identity or all fields.

### 7.4. Map mapping

Maps can change key types or value types. Handle key collisions after conversion.

### 7.5. Cardinality

A relationship can be:

- One-to-one.
- One-to-many.
- Many-to-one.
- Many-to-many.

Mappings must preserve cardinality per contract or report an error if the target cannot represent the source relationship.

### 7.6. Flattening collections

An object containing a list can be expanded into multiple target records. Keep linking keys so records can be grouped back together.

### 7.7. Empty collections

An empty list can differ from `null` or a missing field. APIs and databases may apply different semantics; the mapping must specify this clearly.

## 8. Object Graphs, Identity, and References

Domain models can contain relationships across many objects, not only nested trees.

### 8.1. Object identity

Two objects with identical field values are not necessarily the same entity. Mappings must distinguish identity (such as customer ID) from content equality.

### 8.2. Shared references

Two source objects may point to the same customer instance. If the mapper copies the customer into two independent target objects, identity or consistency can be lost.

### 8.3. Cyclic references

Object graphs can contain cycles:

~~~text
Department.manager -> Employee
Employee.department -> Department
~~~

A naive recursive mapper can loop infinitely. An identity map, reference IDs, or depth limit is required.

### 8.4. Reference mapping

Instead of embedding the entire object, the target can keep only the ID:

~~~json
{
  "orderId": "O-1",
  "customerId": "C-7"
}
~~~

This reduces payload size and avoids cycles, though the target system must resolve references when needed.

### 8.5. Embedded objects

A target may embed a snapshot of the customer at order-creation time. These semantics differ from a reference to the live customer. Mappings must clarify whether data is a snapshot or a live relation.

### 8.6. Identity map

During a mapping pass, an identity map records the correspondence between source objects and created target objects. When encountering the same source identity again, the mapper reuses the existing target instead of creating a duplicate copy.

## 9. Inheritance and Polymorphism

Object-oriented models or schema unions can have multiple subtypes.

### 9.1. Base type

A field of type `Payment` might hold `CardPayment`, `BankTransfer`, or `WalletPayment`.

### 9.2. Discriminator

An API may use a `type` field to identify the subtype:

~~~json
{
  "type": "card",
  "lastFour": "4242",
  "brand": "Example"
}
~~~

The mapper reads the discriminator and selects the corresponding subtype.

### 9.3. Unknown subtypes

If an API sends a new `type` unknown to older clients, specify whether to reject, preserve the raw payload, use an `Unknown` variant, or ignore the unrecognized part. The choice depends on forward compatibility requirements.

### 9.4. Flattened inheritance

A target can represent subtypes as a flat object with a discriminator. Mappings must ensure fields specific to one subtype are not misapplied.

### 9.5. Sealed unions

A DSL can describe a closed set of variants so the compiler can check exhaustiveness. When an external schema adds a variant, mappings may need to be updated.

## 10. Mapping Between Domain Models and API DTOs

An API DTO (Data Transfer Object) is a structure designed to transfer data across the API boundary. DTOs do not have to match the domain model.

### 10.1. Why separate DTOs are needed

A domain model may contain:

- Business behavior.
- Internal identifiers.
- Audit metadata.
- Lazy relations.
- Sensitive fields.
- Internal invariants.

APIs should expose only the fields required by the contract. Separate DTOs prevent accidentally exposing internals.

### 10.2. Request mapping

When receiving an API request, the mapper converts the DTO into a typed command or domain input. API format validation and business validation can occur at separate layers.

### 10.3. Response mapping

When returning results, the mapper converts domain state into a response DTO. It may flatten relations, translate enums, format dates, and strip internal fields.

### 10.4. API versions

API v1 and v2 may differ in field names or structure. Do not force the domain model to change just because one API version changes its contract.

### 10.5. Partial responses

An API may return fields conditionally based on permissions, query parameters, or projections. Mappers must distinguish fields not returned from fields that genuinely have no value.

### 10.6. PATCH semantics

PATCH requests often need to represent missing, `null`, and present values distinctly. Regular DTOs with nullable fields may not suffice to preserve all three states.

## 11. Mapping Between Domain Models and Databases

Database schemas can differ from domain models in structure and how relationships are represented.

### 11.1. Object-relational mapping

ORM maps objects and relationships to tables, rows, columns, primary keys, and foreign keys. Model mapping can use an ORM or a dedicated mapper.

### 11.2. Aggregate boundaries

Domain aggregates define consistency boundaries. Do not let a mapper accidentally load or update an entire object graph across aggregates simply because relations are navigable.

### 11.3. Embedded values

`Money` or `Address` can be stored in the same table across multiple columns, or in a separate table. Mappings must reflect value-object semantics.

### 11.4. Join tables

Many-to-many relationships may require join tables. Keys, unique constraints, and duplicate handling must be defined.

### 11.5. Database-generated values

IDs, timestamps, or versions may be generated by the database. When writing data, mappers must distinguish application-supplied fields from database-generated fields after insert.

### 11.6. Lazy loading

Mapping an object with lazy relations can trigger unintended queries. Control fetch plans and avoid N+1 queries.

### 11.7. Denormalized models

Document stores or read models may store duplicated data to optimize queries. Mappings must identify the source of truth and how synchronization occurs when source fields change.

## 12. Mapping to JSON, XML, and Document Formats

Serialization is the step of converting objects into an interchange format. It typically builds on model mapping with additional representation rules.

### 12.1. JSON field naming

Choose conventions such as `camelCase`, `snake_case`, or explicit names from the API contract. Do not let serializer defaults dictate public contracts without control.

### 12.2. Number representation

JSON numbers do not preserve a distinct `Decimal` type. When monetary precision matters, agree on parsing and serialization rules; decimal strings per contract or integer minor units can be used.

### 12.3. Date serialization

Choose standard date/time formats, timezones, and precisions. Avoid formats dependent on machine locale.

### 12.4. XML namespaces

XML mapping must handle namespaces, elements, attributes, ordering if required by schema, and rules for unknown elements.

### 12.5. Unknown fields

When reading a document with new fields, clients can reject, ignore, or preserve extension data. This decision affects forward compatibility.

### 12.6. Canonical representation

Canonical serialization creates a stable representation for the same model, useful for hashing, signatures, caching, and diffs. Field ordering, number formats, Unicode normalization, and `null` representation must be specified.

## 13. Mapping Between APIs and Events

API requests typically express caller intent; events typically express occurrences that have happened. These two payload types should not be treated as equivalent.

### 13.1. Commands and events

A command might be `CreateOrderRequest`. An event might be `OrderCreated`. Events typically carry an event ID, `occurredAt`, aggregate ID, and schema version.

### 13.2. Mapping commands

Command mapping converts a DTO into a typed command and checks permissions and required data.

### 13.3. Mapping events

Event mapping must specify which data is published, avoiding emitting internal fields or sensitive information.

### 13.4. Event evolution

Consumers may receive old or new events during a rollout window. Mappers need to handle schema versions and intentional defaults.

### 13.5. Snapshots and deltas

An event may contain a full snapshot or only changed fields. Delta mapping needs to know how to apply changes to current state and handle duplicate or out-of-order events.

## 14. Declarative and Imperative Mapping

There are two common approaches to defining mappings.

### 14.1. Declarative mapping

Authors describe correspondences and transformations through configuration:

~~~text
mapping "OrderToApi" {
    source = DomainOrder
    target = ApiOrder

    field orderId <- id
    field customerId <- customer.id
    field customerName <- customer.displayName
    field amount <- total.value
    field currency <- total.currency
    field paymentStatus <- status using enum("PAID" -> "paid")
}
~~~

Declarative mappings are readable, statically analyzable, able to generate code, and expose dependencies. However, complex expressions can turn a mapping DSL into a second programming language.

### 14.2. Imperative mapping

Developers write conversion code directly:

~~~java
ApiOrder toApi(DomainOrder source) {
    ApiOrder target = new ApiOrder();
    target.setOrderId(source.id());
    target.setCustomerId(source.customer().id());
    target.setAmount(source.total().amount());
    target.setCurrency(source.total().currency().code());
    return target;
}
~~~

Imperative mappings are flexible and handle general logic easily, but can become repetitive and hard to analyze holistically without conventions.

### 14.3. Hybrid mapping

Field correspondences can be declared in the DSL while calling custom converters for special cases. Keep custom code bounded so the compiler can still verify most of the mapping.

### 14.4. Mapping generation

From declarative mappings, the compiler can generate Java code, serializers, validators, or schema adapters. Generated code needs source mappings and a safe regeneration workflow.

## 15. Mapping Expressions and Transformations

A field may need processing before assignment to the target.

### 15.1. Rename

Only changes the field name without altering the value.

### 15.2. Convert

Changes type, such as `Integer` to `Decimal` or enum to string.

### 15.3. Normalize

Standardizes data, such as trimming whitespace, normalizing country codes, or canonicalizing identifiers.

### 15.4. Derive

Computes a new value from source fields.

### 15.5. Filter

Includes elements in the target only if a condition holds. Filtering can discard data, so it must be explicit.

### 15.6. Aggregate

Combines multiple elements into a sum, count, or grouping. Define behavior for empty collections.

### 15.7. Lookup

Queries a lookup table or external metadata. Lookups make mappings depend on external data, requiring versioning, caching, and missing-entry handling.

### 15.8. Context-dependent mapping

Target values may depend on tenant, locale, API version, or user role. Context must be passed explicitly rather than read from hard-to-control global state.

### 15.9. Pure transformations

Whenever possible, transformations should be pure: the same input and context yield the same output, without external service calls or state mutation. Pure mappings are easier to test, cache, and reproduce.

## 16. Conditional Mapping

Some fields are mapped only when specific conditions are satisfied.

### 16.1. Conditional fields

~~~text
field discountCode <- promotion.code
    when promotion.active == true
~~~

### 16.2. Conditional target types

One domain object type may map to different target variants based on a discriminator.

### 16.3. Context conditions

A field may be returned only in responses intended for a specific role or API scope. This requires coordination with authorization; hiding fields in a mapper should not be treated as the sole authorization mechanism.

### 16.4. Precedence

If multiple rules assign the same target field, the DSL must define precedence or report a conflict. Never let results depend on unstable iteration order.

### 16.5. Default branches

If no condition matches, define whether the field is omitted, receives a default, or causes the mapping to fail.

## 17. Bidirectional Mapping and Round-Trip

Bidirectional mapping keeps two models synchronized across changes.

### 17.1. Round-trip property

For a source model $S$, mapping to target $T$ and back to $S'$ may be expected to satisfy:

~~~text
S -> mapForward -> T -> mapBackward -> S'
~~~

If the mapping is lossless and canonicalization is defined, $S'$ can be equivalent to $S$. Equivalence does not necessarily mean identical object identity or identical field ordering.

### 17.2. Lossy mapping

If the target drops fields, rounds numbers, or combines values, the reverse direction cannot accurately recover the source. Explicitly mark lossy mappings.

### 17.3. Bidirectional lenses

One way to model this separates two operations:

- `Get`: extracts a view from the source.
- `Put`: updates the source according to changes in the view.

Certain lens laws are often used as goals:

- `Get-Put`: reading a view and putting that same view back does not alter the source beyond permitted normalization.
- `Put-Get`: after updating the view, reading the view back returns the written result.

These laws must be adapted to real semantics, especially when defaults, derived fields, or read-only data exist.

### 17.4. Conflict resolution

If both source and target change, resolution rules are required:

- Source of truth wins.
- Target wins within writable fields.
- Merge field by field.
- Detect conflict and ask the user to resolve it.

### 17.5. Derived fields

Derived fields should generally not be written back directly. For example, `total` may be calculated from line items; if a client modifies `total` without modifying items, the mapping must reject or apply business rules.

## 18. Lossless and Lossy Mapping

A lossless mapping preserves enough information to reconstruct the source model within a defined scope. A lossy mapping discards or normalizes information.

### 18.1. Causes of information loss

- Dropping fields unsupported by the target.
- Rounding numbers.
- Converting timestamps to dates.
- Flattening collections without preserving identity.
- Merging multiple enums into one value.
- Truncating strings due to length limits.
- Stripping unknown fields.
- Normalizing data without keeping original values.

### 18.2. Lossiness metadata

Mappings can declare:

~~~text
mapping "LegacyCustomer" {
    field fullName <- name
    field age <- birthDate using calculateAge(referenceDate)
    loss "birthDate is not preserved"
}
~~~

If the target only stores `age`, `birthDate` cannot be reconstructed accurately.

### 18.3. Lossy conversions should be explicit

Compilers can require explicit annotations or policies when a conversion may lose data. For instance, `Decimal` to `Integer` requires a rounding mode or rejection.

### 18.4. Auditability

For financial or compliance data, retain the source and conversion rules to explain results. Do not silently round or drop important fields.

## 19. Schema Evolution and Mapping Versions

Source or target models can change over time.

### 19.1. Additive changes

Adding an optional field is usually more compatible than adding a required field. However, older consumers may reject unknown fields under strict configurations.

### 19.2. Renames

Renaming fields can break consumers. Aliases can be supported during a transition period, or separate mappings can be created per schema version.

### 19.3. Type changes

Changing `Integer` to `Decimal` or `String` to enum may require new converters and validation.

### 19.4. Removing fields

Removing a field can affect older clients, data migrations, and reports. A deprecation period is needed when contracts have multiple consumers.

### 19.5. Versioned mappings

~~~text
mapping "OrderToApiV1" {
    source = DomainOrder
    target = ApiOrderV1
}

mapping "OrderToApiV2" {
    source = DomainOrder
    target = ApiOrderV2
}
~~~

The domain model can remain stable while mappers support multiple API versions.

### 19.6. Schema registry

For events or messages, a schema registry can store versions and compatibility policies. Mappers need to know the writer schema version and reader schema version to convert properly.

### 19.7. Compatibility modes

Common modes:

- Backward: newer readers can read older data.
- Forward: older readers can read newer data within defined rules.
- Full: both directions are compatible per registry definitions.

Exact names and semantics depend on the schema system. Verify the contract rather than relying solely on labels.

## 20. Mapping Pipelines

In real systems, mapping is usually a pipeline of steps rather than a single conversion.

~~~text
Input Document
      |
      v
Parse / Deserialize
      |
      v
Structural Validation
      |
      v
Source Model
      |
      v
Normalize / Enrich
      |
      v
Model Mapping
      |
      v
Domain Validation
      |
      v
Target Model
      |
      v
Serialize / Publish
~~~

### 20.1. Parse

Reads the external format and constructs a typed structure. Syntax or format errors belong to the parse step.

### 20.2. Structural validation

Checks schema, required fields, types, and payload cardinality.

### 20.3. Normalize

Standardizes representations such as trimming, canonical identifiers, or timezones per contract.

### 20.4. Enrich

Looks up supplemental data if required by the mapping. Enrichment should be separated from pure field conversion because it may depend on network calls or external state.

### 20.5. Map

Applies correspondence and transformation rules.

### 20.6. Domain validation

Checks business invariants on the target model or domain command.

### 20.7. Serialize

Converts the target model into JSON, XML, rows, or messages.

### 20.8. Error boundaries

Each step should have distinct errors to reveal whether a payload failed formatting, a mapping lacked a rule, conversion failed, or a domain invariant was violated.

## 21. Mapping DSLs and Compilers

A mapping DSL can be viewed as a declarative language for correspondences and transformations.

### 21.1. Grammar

The grammar needs to express:

- Mapping declarations.
- Source and target types.
- Field paths.
- Expressions.
- Converters.
- Conditions.
- Defaults.
- Collection operations.
- Error policies.
- Versions and metadata.

### 21.2. Name resolution

The compiler must resolve field paths against source and target schemas. Non-existent fields should be reported at compile time when schemas are known.

### 21.3. Type checking

The compiler checks whether an expression's output type is assignable to the target field. Converters must have explicit input/output types.

### 21.4. Dependency graphs

If a target field depends on another target field, the compiler can build a dependency graph to determine evaluation order. Cycles among derived fields must be detected.

### 21.5. Code generation

Mappings can be compiled into Java methods, serializers, or runtime plans. Generated code should avoid unnecessary reflection when performance matters.

### 21.6. Interpreters

An interpreted mapping engine can read mapping metadata at runtime. This is flexible, though it requires caching plans, checking schemas, and bounding expressions.

### 21.7. Static analysis

The compiler can detect:

- Unassigned target fields.
- Unused source fields.
- Two rules writing to the same target field.
- Type conversions risking data loss.
- Nullability mismatches.
- Non-exhaustive mappings over enums or unions.
- Incompatible collection cardinalities.
- Dependency cycles.

## 22. Illustrative Mapping Syntax

A mapping DSL can combine field declarations, converters, and policies:

~~~text
mapping "CustomerToPartner" {
    source = Customer
    target = PartnerCustomer
    version = "2"

    field partnerId <- id
    field displayName <- profile.name
    field email <- contact.email using normalizeEmail

    field createdAt <- createdAt
        using toIsoInstant

    field state <- status
        using enumMap {
            ACTIVE -> "enabled"
            SUSPENDED -> "blocked"
            CLOSED -> "archived"
        }

    field labels <- tags
        using mapEach(tag -> tag.value)

    ignore internalNotes
}
~~~

The compiler can verify field paths, converter signatures, and enum coverage. For special cases, mappings can invoke custom converters registered in the runtime.

### 22.1. Converter contracts

Converters should have explicit signatures:

~~~text
converter toIsoInstant(LocalDateTime, ZoneId) -> String
converter normalizeEmail(String) -> EmailAddress
~~~

If a converter needs a timezone or locale, that dependency should be an explicit input/context.

### 22.2. Error policy

Each mapping can define behavior when conversion fails:

- Reject the entire record.
- Emit a diagnostic and skip the record.
- Use a declared fallback.
- Route the record to an error channel or quarantine.

Do not silently skip failing fields by default, as doing so can produce target objects missing critical data.

## 23. Source Mapping and Traceability

In a DSL, it is important to know where a target value originated for explanation and debugging.

### 23.1. Field-level provenance

Target fields can carry metadata:

- Source model type.
- Source field path.
- Source record ID.
- Mapping rule ID.
- Mapping version.
- Converter used.

### 23.2. Mapping trace

A trace can show:

~~~text
target.customerId
  <- source.customer.id
  rule: CustomerToApi.customerId
  conversion: identity
~~~

### 23.3. Error navigation

If conversion fails, diagnostics can point to the relevant mapping rule and source field. In an editor, users can navigate from the target field back to the source declaration.

### 23.4. Provenance of derived fields

If `total` is computed from items, traces should record the list of inputs and expression version. This helps explain data or investigate discrepancies.

### 23.5. Privacy

Traces should not record sensitive raw values by default. Field paths, types, lengths, or masked values can be logged as needed.

## 24. Error Handling and Mapping Diagnostics

A mapper should return structured errors instead of throwing generic exceptions.

### 24.1. Missing source field

The source schema lacks a field referenced by the mapping. This is typically a compile-time error when schemas are known.

### 24.2. Missing target assignment

The target requires a mandatory field, but the mapping does not assign it. Compilers can catch this before execution.

### 24.3. Type conversion failure

A value cannot be converted, such as a non-numeric string or an enum lacking a matching value.

### 24.4. Constraint violation

A converted value violates range, pattern, or domain invariants.

### 24.5. Lookup failure

Reference data is not found or an enrichment service is unavailable. Data errors must be distinguished from infrastructure errors.

### 24.6. Partial mapping

For batches, some records may succeed while others fail. Contracts must specify batch-level vs. record-level atomicity, retry rules, and how failed records are quarantined.

### 24.7. Diagnostic structure

A mapping diagnostic can contain:

- Stable code.
- Mapping ID and rule ID.
- Source path.
- Target path.
- Record ID or correlation ID.
- Expected type and actual type.
- Severity.
- Remediation hint.

Avoid embedding entire payloads inside diagnostics, as payloads can be large or sensitive.

## 25. Mapping, Validation, and Data Quality

Structurally valid mapping does not guarantee business-valid data.

### 25.1. Structural validation

Checks schema compliance: types, required fields, formats, and cardinality.

### 25.2. Semantic validation

Checks meaning: end date not before start date, non-negative totals, valid state transitions.

### 25.3. Referential validation

Checks whether references exist or resolve, such as a customer ID belonging to the current tenant.

### 25.4. Cross-field validation

Checks relationships across fields, such as currency matching payment method or country.

### 25.5. Data quality metrics

Track rates of successful record mappings, missing fields, conversion failures, default usage, and rejected records. Metrics help detect upstream schema drift.

### 25.6. Validation placement

Input validation should run before transformation when protecting parsers/mappers. Domain validation should run after constructing the domain model. Target contract validation should run prior to serialization or sending requests.

## 26. Performance and Scale

Mappings may lie on the hot path of millions of records or real-time requests.

### 26.1. Reflection vs. generated code

Reflection enables dynamic mapping and reduces handwritten code, but can add overhead and defer errors to runtime. Generated code can be faster and easier to verify, though it requires a build step.

### 26.2. Cache mapping plans

When schema and mapping versions remain constant, plans or converter lookups can be cached. Cache keys must include version and any context affecting semantics.

### 26.3. Avoid N+1 enrichment

Do not call a lookup API once per record when batching or preloading reference data is possible. Enrichment requires its own timeouts, caching, and rate limits.

### 26.4. Streaming

For large payloads, streaming parsers and mappers can process records incrementally without loading entire documents into memory.

### 26.5. Batch mapping

Batching can amortize overhead, though contracts must specify whether a single record failure fails the entire batch.

### 26.6. Parallel mapping

Independent records can be mapped in parallel. Ensure converters are thread-safe, context has no shared mutable state, and output ordering is preserved when required.

### 26.7. Memory allocation

Avoid creating unnecessary intermediate objects. However, allocation optimizations must not compromise validation, traceability, or data safety.

### 26.8. Realistic benchmarks

Measure mapping on production-like schemas and data, including error records, large collections, complex converters, and lookups. Benchmarking only small happy paths can lead to false conclusions.

## 27. Security and Trust Boundaries

Mapping is a boundary transferring data across systems that may have different trust levels.

### 27.1. Allowlist fields

Response DTOs should expose only permitted fields. Do not serialize entire domain objects hoping the framework automatically strips internal fields.

### 27.2. Mass assignment

When mapping requests directly onto entities, clients could send extra fields like `role`, `ownerId`, or `isAdmin`. If the mapper assigns those fields without authorization, it creates a mass assignment vulnerability.

### 27.3. Tenant boundaries

Do not allow requests to choose an arbitrary tenant ID and have the mapper write it to an entity unless the tenant is verified from security context. Enforce ownership at the application/domain layer.

### 27.4. Sensitive fields

Passwords, tokens, private notes, or personal data must be excluded from responses, logs, and traces per policy.

### 27.5. Untrusted converters

If mappings allow user-supplied plugins or expressions, sandbox them and restrict execution time and permissions. Converters must not arbitrarily read files, make network calls, or access secrets without authorization.

### 27.6. Injection

Mappings into SQL, expressions, or templates must use parameter binding and context-appropriate escaping. Never concatenate untrusted data into executable statements.

### 27.7. Denial of service

Deeply nested payloads, massive collections, or cyclic graphs can cause mappers to exhaust CPU and memory. Enforce size, depth, and element count limits.

## 28. Implementing Mappers in Java

A straightforward implementation uses explicit mappers at the API boundary.

### 28.1. Domain model

~~~java
public record Money(
        java.math.BigDecimal amount,
        String currency
) {
}

public record Customer(
        String id,
        String displayName
) {
}

public record DomainOrder(
        String id,
        Customer customer,
        Money total,
        OrderStatus status
) {
}
~~~

### 28.2. API DTO

~~~java
public record ApiOrder(
        String orderId,
        String customerId,
        String customerName,
        java.math.BigDecimal amount,
        String currency,
        String paymentStatus
) {
}
~~~

### 28.3. Explicit mapper

~~~java
public final class OrderMapper {
    public ApiOrder toApi(DomainOrder source) {
        return new ApiOrder(
            source.id(),
            source.customer().id(),
            source.customer().displayName(),
            source.total().amount(),
            source.total().currency(),
            mapStatus(source.status())
        );
    }

    private String mapStatus(OrderStatus status) {
        return switch (status) {
            case PAID -> "paid";
            case PENDING -> "pending";
            case CANCELLED -> "cancelled";
        };
    }
}
~~~

The example uses Java records and a `switch` expression. When an enum expands, a `switch` without a `default` branch helps the compiler flag places needing updates depending on configuration and Java version.

### 28.4. Mapper with validation

~~~java
public ApiOrder toApi(DomainOrder source) {
    if (source.customer() == null) {
        throw new MappingException("customer is required");
    }
    if (source.total() == null) {
        throw new MappingException("total is required");
    }
    return new ApiOrder(
        source.id(),
        source.customer().id(),
        source.customer().displayName(),
        source.total().amount(),
        source.total().currency(),
        mapStatus(source.status())
    );
}
~~~

In real applications, distinguish model structural errors from domain invariant errors. Do not use mappers to replace all business validation.

### 28.5. Converter registry

A system can register converters by type pairs:

~~~java
public interface Converter<S, T> {
    T convert(S source, MappingContext context);
}
~~~

`MappingContext` can carry locale, timezone, schema version, and authenticated tenant. It should not hold uncontrolled global mutable state or overly broad permissions.

### 28.6. Generic mapping

Reflection-based generic mappers can reduce boilerplate, but require clear rules for `null`, nested objects, cycles, collections, and unknown fields. For critical API contracts, explicit mappings or generated mappers are usually easier to review.

## 29. Testing Model Mappings

Mappings must be tested against schemas and semantics.

### 29.1. Field correspondence tests

Confirm each target field receives the expected source field or converter output.

### 29.2. Type conversion tests

Cover normal values, min/max, overflow, rounding, `null`, and invalid formats.

### 29.3. Enum exhaustiveness

When a new enum variant is added, tests or the compiler must catch unhandled mappings.

### 29.4. Collection tests

Check empty, singleton, duplicate, ordering, `null` elements, and large collections.

### 29.5. Cycle and identity tests

Use object graphs with shared references and cycles to confirm the mapper does not loop infinitely or duplicate identities incorrectly.

### 29.6. Round-trip tests

For mappings expected to be lossless, convert forward and back and compare under defined equality semantics. Do not apply round-trip assertions to dropped fields or lossy normalizations.

### 29.7. Schema compatibility tests

Run mappings with payloads from supported schema versions, including new fields, missing fields, and new enums.

### 29.8. Golden files

JSON/XML snapshots can catch contract changes. Canonicalize ordering and formatting so diffs stay clean.

### 29.9. Property-based tests

Generate random valid models and check invariants such as:

- Mapping never produces out-of-range values.
- IDs are preserved.
- Monetary totals remain unchanged across equivalent representations.
- Mapping never leaks forbidden fields.
- Round-trips preserve fields declared as lossless.

### 29.10. Performance tests

Measure throughput, latency, and memory on representative datasets, including deeply nested objects and lookup converters.

## 30. Common Mistakes

### 30.1. Sharing domain models and API DTOs

API contract changes can distort domain models or expose internal fields. Separate DTOs at system boundaries.

### 30.2. Relying solely on field names

Two fields with identical names may have different meanings; two fields with different names may correspond. Declare correspondences by semantics.

### 30.3. Coercing everything to String

Converting types to strings loses type safety and can cause formatting, locale, or comparison bugs.

### 30.4. Failing to distinguish missing and null

`PATCH` or partial responses can accidentally overwrite data if the mapper treats missing as `null`.

### 30.5. Ignoring units and timezones

`1000` milliseconds is not `1000` seconds; `LocalDateTime` does not specify a timezone. Use explicit types and units.

### 30.6. Using enum ordinals

Enum ordering can change across versions. Use stable codes or explicit mappings.

### 30.7. Not handling cycles

Recursive mappers on cyclic object graphs can stack overflow. Use identity maps or reference representations.

### 30.8. Triggering N+1 queries

Mappers accessing lazy relations per record can fire thousands of queries. Define fetch plans or batch lookups.

### 30.9. Ignoring unsupported fields

Silent ignoring can lose critical data. Distinguish intentionally ignored fields from unmapped fields.

### 30.10. Not versioning mappings

When schemas change, outdated mappings can produce wrong outputs without errors. Bind mappings to source/target schema versions.

### 30.11. Letting clients write internal fields

Mapping requests directly onto entities can cause mass assignment. Use request allowlist models and verify permissions.

### 30.12. Assuming round-trips must always be equal

Mappings can be lossy or normalizing. Clearly define which fields must be preserved and how equivalence is compared.

### 30.13. Putting side effects inside converters

Converters making network calls or database writes make mappings hard to reproduce and retry. Separate enrichment and side effects into steps with explicit contracts.

### 30.14. Losing provenance

When a value is wrong, teams cannot tell which source field or converter produced it. Retain mapping rule IDs and appropriate trace metadata.

## 31. Workflow for Designing Model Mappings

An implementation workflow can include:

1. **Identify boundaries.** Clarify source model, target model, and which system owns each model.
2. **Collect schemas.** Gather fields, types, cardinalities, constraints, enums, and versions.
3. **Define semantics.** Distinguish fields with identical names but different meanings, units, or lifecycles.
4. **Establish correspondences.** Document field-to-field, nested, flattened, split, combined, constant, and ignored fields.
5. **Define conversions.** Specify numeric, date/time, enum, unit, `null`, and collection behavior.
6. **Identify lossiness.** Document dropped, merged, or normalized information.
7. **Define versioning.** Choose schema versions, aliases, compatibility, and migration policies.
8. **Design mapping language.** Specify grammar, expressions, converters, conditions, and error policies.
9. **Static analysis.** Resolve field paths, type check, detect missing assignments, and detect dependency cycles.
10. **Implement mappers.** Use explicit code, generated code, or an appropriate interpreter.
11. **Add validation.** Separate structural, semantic, and target contract validation.
12. **Add traceability.** Keep mapping IDs, source paths, and versions for debugging.
13. **Protect boundaries.** Allowlist fields, check tenants, authorization, and sensitive data.
14. **Test.** Cover conversions, `null`, collections, round-trips, compatibility, and performance.
15. **Operate and evolve.** Monitor mapping failures, schema drift, version rollouts, and deprecation.

## 32. Self-Review Questions

1. What is model mapping and why is it needed in API and data DSLs?
2. Distinguish source model, target model, metamodel, schema, and instance.
3. How does model mapping differ from parsing and validation?
4. Describe model-to-model, model-to-document, model-to-relational, and model-to-event mappings.
5. How can field correspondences be direct, rename, nested, flatten, split, or combine?
6. Why must type mapping account for overflow, precision, rounding, and timezones?
7. How do `missing`, `null`, `empty`, and `default` differ in update APIs?
8. How must collection mapping handle ordering, duplicates, and cardinality?
9. How do object identity, shared references, and cyclic references affect mappers?
10. How do discriminators aid polymorphic model mapping and how should unknown subtypes be handled?
11. Why should domain models be separated from API DTOs?
12. What are the trade-offs between declarative mapping and imperative mapping?
13. What are the limitations of bidirectional mapping and round-trip properties?
14. In what situations can lossy mapping occur?
15. What versioning and compatibility strategies does schema evolution require?
16. What steps does a mapping pipeline typically include?
17. What mapping errors can a compiler detect at compile time?
18. How does source provenance assist in investigating conversion errors?
19. How can mapping introduce mass assignment or tenant leakage risks?
20. Design a mapping from `DomainOrder` to two different API versions, specifying field correspondences, converters, `null` policies, and testing strategies.
