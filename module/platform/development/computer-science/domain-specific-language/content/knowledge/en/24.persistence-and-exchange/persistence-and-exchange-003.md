# Deserialization

## What is deserialization in a DSL?

In a system using a domain-specific language (DSL), data and models are often saved as files or exchanged between components. When data is written to JSON, XML, YAML, a binary format, or a custom format, the system needs a mechanism to read that representation and rebuild a usable data structure in the program.

This process is called **deserialization**. It transforms serialized data into an object, model, AST, configuration structure, or typed domain representation.

For example, a rule can be stored as JSON:

~~~json
{
  "name": "Free shipping",
  "condition": {
    "operator": "greaterThanOrEqual",
    "left": { "property": "order.total" },
    "right": { "value": 500000, "unit": "VND" }
  },
  "action": {
    "set": "shipment.fee",
    "value": 0,
    "unit": "VND"
  }
}
~~~

When loading the file, the system reads the JSON, identifies the structure, checks the schema, constructs the `Rule`, `Condition`, `PropertyReference`, and `Action` objects, and then validates references and domain rules. The result can be fed into a compiler, rule engine, or editing interface.

Deserialization is commonly viewed as the inverse of serialization:

~~~text
In-memory model
      |
      | Serialization
      v
Stored / exchanged representation
      |
      | Deserialization
      v
Reconstructed model
~~~

These two directions are related, yet not necessarily perfect inverses. A storage format may drop comments, runtime info, or internal details. Conversely, loading may supply default values, resolve references, migrate schemas, or normalize data.

Within DSL persistence and exchange, deserialization plays a critical role because it governs how external data is brought into the internal model, how it is checked, and how safely it can be used.

## Distinguishing deserialization, parsing, and model loading

The terms parsing, deserialization, and model loading are sometimes used interchangeably, yet they describe different tasks.

| Concept | Input | Main output |
|---|---|---|
| Decoding | Byte sequence | Characters or primitive values |
| Parsing | Text or tokens | Syntactic structure per grammar |
| Deserialization | Stored representation | Typed object or model |
| Validation | Model or data | Validity conclusion and diagnostics |
| Name/reference resolution | Model with references | Links to identified elements |
| Migration | Old-version model | Model conforming to new schema |
| Runtime initialization | Prepared model | Executable state |

For example, a DSL parser can accept text:

~~~text
RULE "Free shipping"
WHEN order.total >= 500000
THEN shipment.fee = 0
~~~

and build an AST. Meanwhile, a JSON deserializer can receive a stored object and construct a `RuleModel` directly. Both paths can yield a canonical domain model, yet how syntax and metadata are handled differs.

A data loading pipeline can consist of multiple steps:

~~~text
Bytes
  |
  v
Character decoding
  |
  v
Format parsing
  |
  v
Raw data structure
  |
  v
Schema and version check
  |
  v
Typed deserialization
  |
  v
Reference resolution
  |
  v
Domain validation
  |
  v
Loaded DSL model
~~~

In some frameworks, parsing and deserialization are performed in a single API. Even so, from a design standpoint it is wise to understand their separate responsibilities in order to classify errors and control data.

### Deserialization does not equal validation

A JSON document can parse successfully yet be invalid according to the schema. For instance, the `name` field may be missing or the `condition` field may contain an unsupported data type.

A model can conform to the structural schema yet still violate domain rules. For example, a rule may have all fields present yet reference a property that does not exist in the domain schema.

Therefore, at least three outcomes should be distinguished:

- Data is syntactically valid per the storage format.
- Data conforms in structure and types to the schema.
- The model is semantically valid in the DSL domain.

A system may combine these steps, but should not treat successful parsing as proof that data is ready for execution.

## Stages of a deserialization pipeline

A clear pipeline helps control data from external sources to internal models.

### 1. Receiving data

The source may be a local file, HTTP response, message queue, database column, cache, object storage, or a plugin API.

At this step, determine:

- Data source and resource identifier.
- Size and read limits.
- Encoding or content type.
- Expected format.
- Schema version if available.
- Tenant, module, or project context.
- Access permissions for the resource.

Never assume a file extension always determines the format accurately. A file named `rules.json` may still contain XML or invalid content. Content type, magic bytes, or contract configuration can be used to determine the format.

### 2. Decoding bytes into characters

If the data is text, the byte sequence must be decoded according to the encoding. UTF-8 is commonly used for interchange data, yet the system must explicitly handle BOMs, invalid encodings, and unrepresentable characters.

Decoding errors differ from JSON or DSL syntax errors. For instance, an invalid UTF-8 byte sequence must be reported as an encoding error rather than a missing JSON bracket error.

If the data is in a binary format, this step can be replaced by reading headers, versions, and primitive values according to the corresponding format.

### 3. Parsing the storage format

A parser for JSON, XML, YAML, CBOR, or a custom format produces a raw data structure. At this step, the system checks format syntax: brackets, delimiters, escapes, tags, length fields, or binary structure.

Valid JSON example:

~~~json
{
  "name": "Rule A",
  "enabled": true
}
~~~

Invalid JSON example:

~~~json
{
  "name": "Rule A",
  "enabled": true,
}
~~~

If the format forbids trailing commas, the second document must be rejected at the parsing step. It never reaches type checking for `Rule`.

### 4. Schema and version checking

After obtaining the raw structure, the system determines which schema the document follows. The schema specifies required fields, data types, enum values, nested structures, multiplicities, and bounds.

For example, a schema may require:

- `name` is a non-empty string.
- `enabled` is a Boolean.
- `condition` is an expression object.
- `actions` is a list of actions.
- `version` is a supported schema version.

The version dictates how fields are interpreted and compatibility rules. Do not deserialize a document of an unsupported version by guessing its structure.

### 5. Converting to internal data types

The deserializer maps raw data to typed classes, records, structs, or model elements.

Example:

~~~text
Raw object
  name: "Rule A"
  enabled: true

        |

        v

Rule
  name: String("Rule A")
  enabled: Boolean(true)
  condition: Optional<Expression>
  actions: List<Action>
~~~

At this step, specify how missing fields, nulls, default values, enums, numbers, and subtypes are handled.

### 6. Building relationships and resolving references

Some models contain IDs referencing other elements. The deserializer can create objects first and then resolve references once all elements have been loaded.

For example, a rule references a function with ID `function-42`. The deserializer must locate the corresponding function in a registry or module context. If it does not exist, the model can be marked unresolved or emit an error per policy.

### 7. Domain validation and initialization

Once the object graph is constructed, the system checks domain invariants: type compatibility, value bounds, valid relationships, permissions, and business conditions. If needed, the runtime can initialize caches, indexes, or service bindings.

Only after these mandatory steps should the model be passed to the execution engine or published as a loaded configuration.

## Data forms and interchange formats

A DSL can use multiple formats depending on readability, performance, compatibility, and data size needs.

### JSON

JSON is common in REST APIs, configuration, artifacts, and cross-language interchange. It has objects, arrays, strings, numbers, Booleans, and null.

Advantages:

- Easy to read and debug.
- Broadly supported.
- Integrates well with web APIs.
- Rich schema and validation tooling.

Limitations:

- No built-in date, decimal, binary, or reference types in the core format.
- Numbers can lose precision when read as floating-point types.
- Comments are not part of standard JSON.
- Objects do not guarantee meaningful key order.
- Polymorphic types must be described via discriminators or schemas.

For a DSL, JSON works well for configuration and APIs, yet requires clear conventions for `Decimal`, timestamps, enums, units, and IDs.

### YAML

YAML is commonly used for configuration because it supports hierarchical structures and a relatively readable syntax.

Example:

~~~yaml
name: Free shipping
enabled: true
condition:
  operator: greaterThanOrEqual
  left:
    property: order.total
  right:
    value: 500000
    unit: VND
~~~

YAML has many rules regarding scalars, implicit typing, anchors, aliases, and tags. Certain strings such as dates or specially shaped values can be interpreted by parsers as unexpected types.

If a DSL uses YAML as a storage format, specify the supported schema and parser profile, avoiding reliance on extensions that differ across libraries.

### XML

XML features elements, attributes, namespaces, and text nodes. It is useful when strong schemas, namespaces, or enterprise system integration are required.

Example:

~~~xml
<rule name="Free shipping">
  <condition operator="greaterThanOrEqual">
    <property>order.total</property>
    <constant value="500000" unit="VND"/>
  </condition>
</rule>
~~~

XML can use XSD to check structure. However, the parser must be configured securely, especially regarding external entities, DTDs, and resource resolution.

### Binary formats

Formats such as Protocol Buffers, Avro, MessagePack, or CBOR can reduce size and increase exchange efficiency. Some formats include schemas or strong versioning support.

Common advantages:

- Smaller size than text.
- Efficient parsing.
- Can support schema evolution.
- Suited for high-throughput messages.

Limitations:

- Hard to inspect directly.
- Needs debugging tools or a text representation.
- Compatibility depends on schemas and field numbering rules.
- Some formats do not self-carry full schemas.

Choosing a binary format does not eliminate the need for validation. Binary data can still contain invalid enums, missing fields, wrong lengths, or nonexistent references.

### Custom DSL formats

A DSL can store ASTs or models using a custom format. For instance, a compiled artifact may contain a magic header, version, symbol table, instruction data, and source map.

When designing a custom format, specify:

- Header and magic bytes.
- Version and flags.
- Encoding and byte order.
- Section layout.
- Lengths and offsets.
- Checksums or integrity metadata if needed.
- Compatibility rules.
- Handling of unknown fields or sections.

A custom format grants control over performance and semantics, yet creates the responsibility of maintaining parsers, migrations, and inspection tools.

## Mapping stored data to DSL types

A crucial part of deserialization is converting primitive values in the format into meaningful DSL data types.

### Strings and identifiers

A string in JSON may be a display name, identifier, qualified name, path, symbol ID, or text literal. Not every string should be treated as the same type.

Example:

~~~json
{
  "ruleName": "VIP discount",
  "targetSymbol": "symbol-42",
  "property": "order.total"
}
~~~

All three fields are strings in JSON, yet can be mapped to distinct `RuleName`, `SymbolId`, and `PropertyPath` types. Domain types prevent passing the wrong value accidentally.

### Numbers and precision

JSON numbers do not distinguish integers, decimals, or floating-point values of a specific machine type. The deserializer must know which type the target field requires.

Options:

- Integer with a defined range.
- `Int64` or `BigInteger`.
- `Decimal` with precision and scale.
- `Rational` when exact fractions are needed.
- Floating-point when semantics tolerate rounding errors.

For example, a monetary amount like `123456789012345.67` should not pass through a binary floating-point type if financial requirements demand preserving every digit accurately. The deserializer should read directly from the numeric representation into `Decimal` or an integer in the smallest currency unit.

Overflow, exponents, negative numbers, non-finite values, and out-of-bounds scale must also be handled. Standard JSON does not represent `NaN` and `Infinity`; some libraries have custom extensions, so a consistent policy is needed.

### Booleans

Booleans should be read with proper types. Do not automatically treat the string `"true"`, the number `1`, or the string `"yes"` as a Boolean unless the schema or format specifies such conversion.

Implicit coercion makes data easier to input, yet can mask errors from the producer. For APIs or artifacts requiring stability, strict typing is usually more predictable.

### Enums

Enums can be stored by name, code, or ordinal number.

Example:

~~~json
{
  "operator": "GREATER_THAN_OR_EQUAL"
}
~~~

If storing ordinals, changing the enum declaration order can alter the meaning of old data. Using stable names or managed codes is usually safer. The deserializer needs clear behavior for unknown enum values: reject, retain as an unknown enum, or convert to a documented fallback value.

### Dates, times, and durations

The storage format must distinguish:

- `Instant`: an absolute point in time.
- `LocalDateTime`: local date and time.
- `Date`: calendar date.
- `Time`: time of day.
- `Duration`: elapsed time span.
- `Period`: calendar span such as one month.

Do not deserialize every date-time string into a timestamp using the machine's default timezone. Store offsets or timezones when semantics require them.

Example:

~~~json
{
  "createdAt": "2026-11-15T09:30:00Z",
  "timeoutSeconds": 30,
  "billingPeriod": "P1M"
}
~~~

`createdAt` can be an `Instant`; `timeoutSeconds` is a `Duration`; `billingPeriod` is a `Period`. One calendar month is not equivalent to a fixed number of seconds.

### Quantities and units of measure

If a DSL supports quantities, data must preserve both value and unit:

~~~json
{
  "value": 12.5,
  "unit": "km"
}
~~~

The deserializer must:

1. Read the value using an appropriate numeric type.
2. Resolve the unit symbol in a catalog.
3. Determine the dimension.
4. Check whether the target type is compatible.
5. Apply normalization if required by the model.
6. Preserve precision and original unit if needed.

Do not store only `12.5` and infer the unit from the field name. If a unit is unrecognized or its dimension is incompatible, emit specific diagnostics.

### Null and missing values

In structured data, a missing field and a field with a `null` value can carry different meanings.

Example:

~~~json
{}
~~~

~~~json
{ "description": null }
~~~

The first document does not supply `description`. The second supplies `description` with value `null`. Depending on the schema, the two cases can mean:

- Use default when the field is missing.
- Keep `null` to indicate no value.
- Reject `null` if the field is required.
- Use missing to mean do not update the field in a patch request.

For partial-update APIs, distinguishing missing and `null` is especially critical: missing can mean keep the old value, while `null` can request clearing the value.

## Building object graphs and handling references

DSL models are often not just nested trees. Multiple elements may share or reference one another.

Example:

~~~text
Module
  Rule A ---- references ----> Function F
  Rule B ---- references ----> Function F
  Function F ---- references ----> Type T
~~~

If the deserializer creates a separate copy of `Function F` for each rule, identity and shared state can break. Containment must be distinguished from reference.

### Containment

Containment indicates that a child element belongs structurally to a parent element. When the parent is deleted, the child can be deleted with it. For instance, `Rule` contains a `condition` and a list of `actions`.

### Reference

A reference points to an independently existing element. For example, a `Rule` calls a `Function` declared in another module. References are typically stored by ID or qualified name.

### Two-phase model loading

A common way to handle references is two-phase loading:

1. Create elements and register IDs in an object registry.
2. Resolve references after target elements have been registered.

Diagram:

~~~text
Read document
     |
     v
Create model elements
     |
     v
Register stable IDs
     |
     v
Resolve references
     |
     v
Validate graph
~~~

This approach supports forward references, meaning an element can reference another element declared later in the document.

### Nonexistent references

If a reference points to an ID missing from the registry, the system must determine:

- Is this a mandatory error or an optional reference?
- Is lazy-loading another module allowed?
- Can an unresolved reference be retained so the IDE can keep working?
- Should both the declaration site and reference site be reported?

Do not fabricate an empty object to substitute for a missing reference if doing so could cause the model to be falsely considered valid.

### Cycles and object identity

An object graph can have cycles, such as two modules referencing each other or an entity with a bidirectional parent-child relationship. The deserializer must support or reject cycles according to the schema.

If the format is plain JSON, references are typically represented by IDs rather than nesting objects directly to avoid infinite loops. For in-memory object graphs, a registry keeps one instance per ID.

## Polymorphism and discriminators

A field can hold multiple subtypes. For instance, `Expression` can be `Constant`, `PropertyReference`, `BinaryExpression`, or `FunctionCall`.

Data should have a discriminator identifying the subtype:

~~~json
{
  "kind": "binary",
  "operator": "greaterThanOrEqual",
  "left": {
    "kind": "property",
    "path": "order.total"
  },
  "right": {
    "kind": "constant",
    "value": 500000,
    "unit": "VND"
  }
}
~~~

The deserializer reads `kind` and selects the corresponding class or factory. Specify:

- The list of valid discriminators.
- Which versions support which subtypes.
- Behavior for an unknown `kind`.
- Required fields for each subtype.
- Whether extension subtypes are allowed.
- How to prevent producers from instantiating arbitrary classes.

Do not allow external data to specify arbitrary class names and instantiate them via reflection. Discriminators should be mapped through a registry or allowlist of permitted types.

## Default values, constructors, and invariants

A domain object may require default values or initialization conditions. The deserializer must know when using defaults is permitted and when a missing field is an error.

For example, `Rule` can default `enabled` to `true` if absent. However, if `name` is required, do not automatically assign an empty name just to proceed.

Fields can be classified as:

| Field category | When missing |
|---|---|
| Required | Report error |
| Optional | Use absent or null per schema |
| Defaulted | Assign published default value |
| Derived | Compute from other fields |
| Runtime-only | Initialize at runtime, not read from file |
| Deprecated | Ignore, warn, or migrate per version |

### Constructors and factories

Some models have constructors that enforce invariants at creation time. A factory can be used to ensure the object is only created after basic data is valid.

Example:

~~~text
RuleFactory.create(
  name,
  condition,
  actions,
  enabled
)
~~~

The factory can check that `name` is non-empty, `condition` has type `Expression`, and the action list satisfies multiplicity. If a complex model has circular references, a builder or two-phase initialization may be needed instead of a direct constructor.

### Computed fields

Some values should not be deserialized directly because they are derived from other data. For instance, `compiledCondition`, `cacheKey`, or `runtimeIndex` can be recomputed after loading.

If both source values and derived values are stored, specify which is authoritative. A stale derived value may no longer be accurate after migration or when the schema changes.

## Schema validation and data contracts

A schema is the contract between producer and consumer. The producer serializes data according to the schema; the consumer deserializes according to a compatible schema.

A schema can specify:

- Field names and types.
- Required or optional fields.
- Defaults.
- Enum values.
- Object and array structures.
- Length bounds and numeric ranges.
- Patterns for identifiers.
- Cross-field relationships.
- Version and extensions.

JSON Schema, XSD, Protocol Buffers schemas, or custom schemas can all be used. The choice depends on the format and toolchain requirements.

### Structural validation and semantic validation

Structural validation checks that the document has the right shape. For instance, `actions` is an array and each element has a `kind` field.

Semantic validation checks meaning across fields. For instance, if a `SetProperty` action has a target of type `Money`, the value must have a compatible currency unit.

The two validation layers should emit distinct diagnostics so users know whether the error lies in the schema or domain logic.

### Strict mode and permissive mode

Strict mode rejects unknown fields, unrecognized enums, or wrong types. It suits artifacts requiring determinism and controlled data.

Permissive mode can retain extensions, ignore non-critical fields, or allow partial models. It is useful for IDE tools, forward-compatible data, or plugin systems.

Each case must be clearly defined. Ignoring unknown fields can aid compatibility, yet if that field affects semantics, an old consumer may run incorrectly without realizing it. A good policy can allow unknown metadata while rejecting unknown instructions or actions.

## Schema evolution and version compatibility

DSLs and storage formats typically evolve over time. New versions may add fields, change types, rename fields, split one field into multiple, or change semantics.

Deserialization must handle documents created by older or newer versions.

### Backward compatibility

New consumers can read data created by old producers. This is typically feasible when the new schema can provide defaults for new fields and still understand old structures.

For example, version 1 lacks `enabled`; version 2 adds `enabled` defaulting to `true`. A version 2 consumer can load a version 1 document by applying the default.

### Forward compatibility

Old consumers can read data created by new producers. This is harder if the new producer uses fields or semantics that the old consumer does not understand.

A consumer can ignore a new metadata field, yet should not ignore a new action that could change execution results.

### Compatibility matrix

| Schema change | Usually compatible? | Condition |
|---|---|---|
| Add optional field | Possibly | Old consumer ignores safely or preserves extension |
| Add required field | Usually not | Needs default or new version |
| Remove field | Risky | Producer/consumer need migration |
| Rename field | Risky | Alias or migration |
| Change field type | Usually not | Needs explicit converter |
| Add enum value | Conditional | Consumer handles unknown enum |
| Change semantics | Not automatic | Needs language/schema version |
| Change ID or reference rule | Risky | Needs graph migration |

### Explicit versioning

A document can contain an explicit version:

~~~json
{
  "schemaVersion": 3,
  "languageVersion": "2.1",
  "rules": []
}
~~~

`schemaVersion` specifies the storage structure; `languageVersion` specifies DSL semantics or syntax. These two versions can differ. A change in serialization layout is not necessarily a language change, and a semantic change may not alter the JSON schema shape.

If the format has a binary header, the version can be stored in the header rather than the payload.

## Migration during deserialization

Migration transforms old data into a new model or schema. It is typically performed after parsing the old structure and before creating the new internal model, or through a chain of transformations across versions.

Example:

~~~text
Stored document v1
       |
       v
Deserialize v1 model
       |
       v
Migration v1 -> v2
       |
       v
Migration v2 -> v3
       |
       v
Current model
~~~

A migration can:

- Rename fields.
- Convert a scalar into a structured object.
- Add defaults.
- Split or merge elements.
- Convert old enums into new enums.
- Convert units or numeric types.
- Generate stable IDs for legacy elements.
- Migrate references to a new mechanism.

### Deterministic migration

Given the same document and the same migration version, the result should be identical. Migrations should not silently call external services or use system time unless explicitly passed into the context.

### Lossy vs. lossless migration

Some migrations may be irreversible. For instance, an old schema stored a single string without distinguishing display name and identifier, whereas the new schema separates the two fields. Without sufficient information, the migration must pick a clear policy and may emit a warning.

For critical data, preserve the original or create a backup before migrating. Do not overwrite stored data before migration and validation succeed.

### Migration chains and version support

One can support direct migration from every old version to the latest, or use a step-by-step migration chain. A step-by-step chain reduces the number of distinct mappings, yet requires ensuring every step remains supported and tested.

A large system may limit the oldest supported versions. Upon encountering a version that is too old, the deserializer should report an error and instruct upgrading via a compatible tool instead of guessing.

## Unknown fields, unknown enums, and extension data

When a schema changes, a document may contain fields or values unknown to the consumer.

There are three common policies:

1. Reject immediately.
2. Ignore unknown data.
3. Retain unknown data for re-serialization or forwarding.

The third policy is often called extension data or unknown-field preservation. It is useful for proxies, editors, or tools that edit only part of a document while needing to preserve parts they do not understand.

Example:

~~~json
{
  "name": "Rule A",
  "enabled": true,
  "vendorExtension": {
    "displayColor": "blue"
  }
}
~~~

An older consumer may not understand `vendorExtension`, yet still preserve this object when saving. However, if an unknown field is a type of action with semantics, retaining the data without executing it does not equate to supporting that feature.

Distinguish:

- Unknown metadata, which may be safe to retain.
- Unknown semantic constructs, which require warning or rejection.
- Unknown enum values, which can be kept as an unknown value if the API allows.
- Unknown binary fields, which can be retained according to format capabilities.

## Identifiers, external references, and resource linking

A model can reference resources outside the document: modules, schemas, files, secrets, services, or function registries.

Example:

~~~json
{
  "rule": "rule-17",
  "moduleRef": "module://pricing/common",
  "schemaRef": "schema://orders/v4"
}
~~~

The deserializer must distinguish reading a reference string from actually loading the resource. Resolution may require permissions, networking, or caching; therefore, a format parser should not automatically fetch every URI appearing in data.

A resource resolver should have a contract covering:

- Allowed schemes or namespaces.
- Authentication and authorization.
- Timeouts and retries.
- Version or content hash.
- Caching and invalidation.
- Behavior when a resource does not exist.
- Policy for circular references.

For untrusted data, allow resolving only configured schemes and locations. An arbitrary URI in a document should not automatically become a network or filesystem access request.

## Secure deserialization

Stored and exchanged data may come from users, other services, or legacy systems. The deserializer is an input boundary and must be designed to resist errors, resource abuse, and unintended execution.

### Do not instantiate arbitrary types

Some deserialization mechanisms rely on class names and reflection. If external data can specify any class, instantiation can invoke unsafe constructors or hooks.

Use a registry of permitted subtypes, controlled discriminators, and factories with clear contracts. Do not let documents arbitrarily dictate runtime classes.

### Size and depth limits

A small document can create a massive object graph if aliases, references, or expansions exist. Limit:

- Payload size.
- String length.
- Array element count.
- Model node count.
- Nesting depth.
- Number of references and cycles.
- Number of extension fields.
- Parse and resolution time.
- Memory allocated for the object graph.

Limits must be based on use cases and provide clear diagnostics. When thresholds are exceeded, the deserializer should stop cleanly.

### XML and external entities

XML parsers must be configured not to automatically load external entities or DTDs unless required by the use case. Entity resolution can lead to reading local files or making unexpected network calls.

If external DTDs or schemas are needed, use a trusted catalog and an allowlisted resolver instead of enabling unrestricted access.

### YAML tags and object construction

YAML can support tags and type-conversion mechanisms depending on the library. Restrict accepted tags and avoid configurations that allow constructing arbitrary objects from data.

For DSL configuration, a standard set of scalars and collections is usually easier to control than permitting arbitrary custom tags.

### Billion laughs and expansion

Some formats or parsers supporting entities, aliases, or references can produce expanded data far larger than the original payload. Limit expansion counts, detect cycles, and set memory budgets.

### Checking paths and resources

If a document contains file paths, module names, or URIs, validate them against policy. Prevent path traversal, loading files outside allowed directories, or accessing another tenant's resources.

### Do not execute during loading

Deserialization should reconstruct data and models. Invoking business functions, running scripts, or executing actions simply because a document contains a corresponding node must belong to a separate controlled runtime step.

## Error handling and diagnostics

A deserialization pipeline can detect errors at multiple layers. Diagnostics should indicate which error occurred, where, and how it might be fixed.

Error categories:

| Stage | Example |
|---|---|
| I/O | File unreadable, network timeout |
| Decoding | Wrong encoding or invalid byte sequence |
| Parsing | Malformed JSON/XML/YAML syntax |
| Schema | Missing required field, wrong type |
| Type mapping | Value cannot convert to `Decimal` or enum |
| Reference | Nonexistent ID or wrong kind |
| Migration | Unsupported version or conversion failure |
| Domain validation | Model violates invariants |
| Resource resolution | External module or schema failed to load |
| Initialization | Unable to create runtime state |

### Structured diagnostics

A diagnostic can contain:

~~~text
Diagnostic
  code
  severity
  message
  documentId
  path
  line
  column
  byteOffset
  relatedLocations
  stage
  suggestedFix
~~~

For JSON, `path` might be `$.rules[2].condition.right.unit`. For XML, `path` might be an XPath or element position. For binary formats, byte offset and field number may be more helpful than line/column.

### Separating fatal and recoverable errors

An error may make the document unusable, such as a wrong magic header or missing required field. Another error may allow loading the rest, such as unknown metadata or one broken rule in editor mode.

Define policies by goal:

- Formal import: usually requires the entire document to be valid.
- IDE: can retain a partial model and diagnostics.
- Preview: can skip some unsupported parts.
- Production runtime: generally does not execute a model with severe errors.
- Migration: can collect multiple independent errors so users can fix the data.

Do not ignore errors and return a default object silently. That makes it difficult for consumers to distinguish original data from substituted data.

## Streaming and deserializing large data

If a document is very large, reading the entire payload into memory and parsing it into an object graph can be costly. Streaming deserialization processes data token by token, record by record, or message by message.

Example:

~~~text
Input stream
     |
     v
Streaming parser
     |
     v
Record decoder
     |
     v
Validate record
     |
     v
Consume / persist / emit
~~~

Streaming is useful when:

- Importing millions of rules or records.
- Reading event logs.
- Processing message queues.
- Loading data in batches.
- Memory footprint must be bounded.
- The consumer does not need to hold the entire model at once.

### Streaming trade-offs

Streaming reduces memory usage yet makes some operations harder:

- Forward references may not have been declared yet when encountered.
- Document-wide validation requires accumulated state.
- An error near the end of the file can appear after earlier records have already been processed.
- Rollback or atomicity must be designed.
- Some migrations require knowing the entire model.

Two-phase processing can be used: stream-read and store temporary records with IDs; once finished reading, resolve references and validate globally. Or process in transactional batches to avoid publishing incomplete data.

### Backpressure and cancellation

In an asynchronous pipeline, the producer may emit data faster than the consumer processes it. Backpressure bounds the reading rate to avoid building large queues. Cancellation enables stopping when the user cancels, a timeout expires, or a fatal error occurs.

Streaming deserializers should clearly define resource ownership, close streams promptly, and avoid retaining references to reused buffers.

## Partial deserialization and recovery in IDEs

A DSL editor often needs to display a document even while the user is mid-typing. The document may be missing brackets, fields, or values. A strict deserializer may reject the whole file; an editor may need a partial model.

A partial model can contain:

- Validly parsed elements.
- Placeholders for missing fields.
- Unknown nodes preserving payloads.
- Unresolved references.
- Diagnostics attached to error regions.
- An `incomplete` status.

For example, when a document has three rules and the second rule is structurally invalid, the IDE can show Rule A and Rule C along with a diagnostic on Rule B if the parser supports record-level recovery. Production imports, however, may reject the entire file to avoid persisting an inconsistent state.

A partial model must carry an explicit status so it is not mistakenly passed to the execution engine. An API can return `LoadedModel` with status `Complete`, `Partial`, or `Invalid`.

## Deserialization and partial updates

Some APIs do not send the entire model, sending only changed fields instead. A patch format must specify the meaning of missing, `null`, and concrete values.

Example:

~~~json
{
  "name": "Updated rule"
}
~~~

May mean updating only `name` while keeping other fields unchanged. Whereas:

~~~json
{
  "description": null
}
~~~

may mean clearing `description`.

Common strategies:

- Full replacement: new document replaces the entire model.
- Merge patch: only sent fields are updated.
- JSON Patch: list of `add`, `remove`, `replace`, `move`, or `test` operations.
- Domain command: expresses intent such as `RenameRule` or `DisableRule`.

Do not use the same deserializer for full replacement and patch if the semantics of missing fields differ. Knowing the current model state and merge policy is necessary before applying updates.

## Round-trip with serialization

A storage system often needs to read and then re-write a model. Round-trip testing checks the relationship between serialize and deserialize.

A basic flow:

1. Construct an internal model.
2. Serialize into a document.
3. Deserialize the document into a new model.
4. Compare both models according to the semantics to be preserved.

~~~text
Model A
  |
  v
Serialize
  |
  v
Document
  |
  v
Deserialize
  |
  v
Model B

Assert: Model A ≈ Model B
~~~

The equivalence symbol does not necessarily mean object identity or identical metadata. Two models can differ in caches, runtime state, or field order while remaining equivalent in domain data.

### Structural round-trip

Checks structure: fields, collections, types, references, and values are preserved per the schema.

### Semantic round-trip

Checks behavior: the loaded model produces equivalent results when evaluated or executed under the same context.

### Textual round-trip

Checks that text is preserved verbatim. This is only possible when the serializer/deserializer retains comments, whitespace, ordering, and necessary syntactic details, typically requiring a CST or trivia.

### Canonical serialization

A canonical serializer generates a standard representation: fields or collections ordered by rule, numbers formatted deterministically, enums using canonical names, and consistent whitespace. Canonical form is useful for diffs, hashes, caches, and digital signatures.

However, canonicalization must not alter semantics. Collections must not be sorted if element order is meaningful.

## Determinism and canonicalization

The same model should deserialize to equivalent results when using the same schema, version, and context. Factors that can cause differing results:

- Environment-dependent defaults.
- Default locale or timezone.
- Changing enum or unit catalogs.
- Reference resolvers returning different versions.
- Unstable iteration order.
- Time-dependent migrations.
- Differing coercion across libraries.

To increase determinism:

- Pass locale and timezone explicitly in the context.
- Pin schema and catalog versions.
- Use defaults defined in the schema.
- Specify how unknown values are handled.
- Resolve references by version or content hash.
- Use `Decimal` or numeric types with deterministic semantics when needed.
- Avoid side effects during deserialization.

Canonicalization can normalize a document after loading, yet the normalized model must be distinguished from the original source text. If verbatim round-trip is needed, keep original text or tokens/trivia separately.

## Storage, API, and message contracts

Deserialization often sits at boundaries between components. Each boundary needs a clear contract.

### File storage

Files can store DSL source, model documents, or compiled artifacts. Specify encoding, schema version, atomic writes, and handling of corrupted files.

### REST API

APIs commonly use JSON or binary payloads. Consumers must check content type, version headers, authentication context, and schema before creating models.

### Message queue

Messages need an envelope containing message ID, schema version, producer, timestamp, and payload. Consumers must handle duplicates, ordering, retries, and poison messages.

### Database

Databases can store models as JSON columns, relational tables, or binary blobs. Deserializers must know the schema version and how to load relationships between tables. Lazy loading can affect object graphs and transactions.

### Compiled artifacts

Artifacts can contain IR or bytecode. Upon loading, the runtime must verify the magic header, version, target, checksum, and runtime ABI before decoding instructions. Incompatible artifacts should not be executed.

## Integrating deserializers into a DSL architecture

An architecture can separate layers:

~~~text
Storage / API adapter
        |
        v
Format decoder and parser
        |
        v
Raw document model
        |
        v
Schema/version validator
        |
        v
Typed deserializer
        |
        v
Reference resolver
        |
        v
Domain validator
        |
        v
Canonical DSL model
        |
        +----> Editor
        +----> Compiler
        +----> Interpreter
        +----> Runtime
~~~

Decoupling adapters from the model keeps the DSL independent of JSON or YAML. If the storage format changes, only the adapter and relevant mappings need to change, while the compiler can continue receiving the same canonical model.

### DTOs and domain models

Some systems use a Data Transfer Object (DTO) as a type close to the external schema, then convert the DTO into a domain model.

DTOs can contain optional fields and structures matching JSON. Domain models can use stronger types, invariant-enforcing constructors, and resolved references.

This separation is useful when:

- The API schema differs from the domain model.
- Multiple document versions must be supported.
- Migration is needed before creating the model.
- Untrusted data must be checked.
- Domain objects should not be instantiated directly from payloads.

Not every project needs two layers. With simple, rarely changing schemas, direct deserialization is viable if validation and constructors remain controlled.

## Conceptual implementation example

Suppose a DSL has a model:

~~~text
Rule
  id: RuleId
  name: RuleName
  enabled: Boolean
  condition: Expression
  actions: List<Action>
~~~

Stored data:

~~~json
{
  "schemaVersion": 2,
  "id": "rule-17",
  "name": "Free shipping",
  "enabled": true,
  "condition": {
    "kind": "comparison",
    "operator": "greaterThanOrEqual",
    "left": {
      "kind": "property",
      "path": "order.total"
    },
    "right": {
      "kind": "quantity",
      "value": 500000,
      "unit": "VND"
    }
  },
  "actions": [
    {
      "kind": "setProperty",
      "target": "shipment.fee",
      "value": {
        "kind": "quantity",
        "value": 0,
        "unit": "VND"
      }
    }
  ]
}
~~~

A deserializer can execute logic in order:

~~~text
document = parseJson(bytes)
version = readSchemaVersion(document)
rawRule = validateAndReadRuleV2(document, version)

ruleId = parseRuleId(rawRule.id)
name = RuleName(rawRule.name)
condition = deserializeExpression(rawRule.condition)
actions = rawRule.actions.map(deserializeAction)

rule = RuleFactory.create(
  ruleId,
  name,
  rawRule.enabled,
  condition,
  actions
)

resolveReferences(rule, moduleRegistry)
validateDomain(rule, domainSchema)
return rule
~~~

The functions above are pseudocode. The key point is that each step has a distinct responsibility: reading the format, determining version, converting types, building objects, resolving references, and checking domain rules.

If schema version 1 used `targetProperty` instead of `target`, migration can normalize the data before calling `deserializeAction` of the current model. Thus, the domain model does not need to carry every historical schema variant.

## Testing deserialization

A test suite should verify valid data, malformed data, version compatibility, and security cases.

### Valid data tests

- Minimal document containing required fields.
- Full document with optional fields.
- Empty collections and multi-element collections.
- Each polymorphic subtype.
- Enums and default values.
- Decimals, timestamps, durations, and quantities.
- Internal references and cross-module references.
- Extension metadata retained if policy requires.

### Invalid data tests

- Syntactically invalid JSON/XML/YAML.
- Invalid encoding.
- Missing required field.
- Field with wrong type.
- Unrecognized enum.
- Number overflow or unsuitable precision.
- Null in a disallowed field.
- Nonexistent reference.
- Unsupported cycle.
- Unsupported schema version.
- Model violating domain invariants.

### Compatibility and migration tests

- Loading documents from every still-supported version.
- New fields receive proper defaults.
- Deprecated fields handled per policy.
- Unknown fields rejected, ignored, or preserved properly.
- Migration preserves semantics.
- Migrated document serializes to the current schema.
- Unsupported versions produce clear diagnostics.

### Security and resource limit tests

- Payload exceeding maximum size.
- Deeply nested objects.
- Oversized arrays.
- Alias or entity expansion exceeding limits.
- Discriminator pointing to disallowed subtype.
- Disallowed URI or path.
- Incorrect binary length field.
- Parser cancelled mid-way.
- Timeout when resolving references.

### Round-trip and differential tests

Create a model, serialize, deserialize, and compare by semantics. If multiple formats such as JSON and binary exist, deserialize the same model from both formats and compare results. If two deserializer implementations exist, differential tests can uncover discrepancies in handling fields, defaults, and references.

## Common design mistakes

### Treating successful parsing as valid data

A parser only validates format syntax. Schema validation, type mapping, reference resolution, and domain validation are needed.

### Using a single data type for all values

Primitive strings and numbers cannot preserve the full meaning of identifiers, money, quantities, timestamps, or symbol references. Use domain types when semantics demand it.

### Failing to distinguish missing and null

This can cause patch APIs to delete data unintentionally or misapply defaults. Specify absent, null, and value states separately.

### Relying on class names from external data

Instantiating arbitrary classes via reflection can expose unsafe behavior. Use discriminators and an allowlisted subtype registry.

### Not managing versions

Old documents can be misinterpreted under a new schema. Explicit versions and controlled migrations are needed.

### Resolving references eagerly while reading fields

Forward references or cycles may not be resolvable in reading order. Use a registry and a separate resolution phase when needed.

### Silently ignoring unknown fields

Consumers may drop important semantics. Distinguish unknown metadata from unknown constructs with execution significance.

### Letting deserialization trigger side effects

Loading a model should not automatically send emails, update databases, or call business actions. Execution must be a separate step with clear permissions and resource budgets.

### Not bounding resources

Deeply nested documents or large payloads can cause memory or CPU exhaustion. Set limits and cancellation.

### Not preserving diagnostics and source locations

Reporting only "invalid document" makes it hard for users to find the bad field. Preserve path, line/column, or byte offset from parsers and mappers.

## Process for designing DSL deserialization

A process can follow these steps:

1. **Identify data sources:** files, APIs, databases, message queues, or artifacts.
2. **Choose formats and encodings:** JSON, YAML, XML, binary, or custom formats; specify charsets and headers.
3. **Design the schema:** fields, types, multiplicities, defaults, enums, versions, and extensions.
4. **Define the target model:** DTO, domain model, AST, or canonical model.
5. **Design mappings:** specify primitive-to-domain types, subtypes, references, and null semantics.
6. **Separate the pipeline:** decoding, parsing, schema validation, deserialization, migration, reference resolution, and domain validation.
7. **Manage compatibility:** define backward/forward policies and supported versions.
8. **Design diagnostics:** error codes, paths, source locations, stages, and recovery options.
9. **Enforce safety:** subtype allowlists, resource limits, URI policies, and parser configuration.
10. **Determine streaming:** choose full-document or streaming based on size and dependencies.
11. **Design round-trip:** specify whether structural, semantic, or textual fidelity must be preserved.
12. **Test:** valid/invalid fixtures, migrations, security, limits, round-trips, and integration.
13. **Monitor operations:** metrics on errors, payload sizes, parse times, and producer versions.

The contract must be published for both producers and consumers. When the schema changes, update documentation, migrations, and tests together. Deserialization rules should not exist only implicitly in the implementation.

## Conclusion

Deserialization transforms stored or exchanged data into typed objects and models that a DSL can use. A complete pipeline typically includes receiving data, decoding, format parsing, schema and version checking, building internal types, resolving references, migration, and domain validation.

Good design distinguishes parsing from validation, missing from null, containment from reference, and structural data from domain semantics. It also handles controlled polymorphism, precision, units, timestamps, unknown fields, schema evolution, streaming, diagnostics, and resource limits. When data originates from untrusted sources, the deserializer must control subtypes, external resources, and side effects.

Serialization and deserialization need compatible contracts, yet do not necessarily reproduce the exact same document verbatim. What must be preserved should be stated clearly: structure, semantics, metadata, or text. With intentionally designed schema versioning, migrations, validation, and round-trip tests, a DSL can persist and exchange models reliably across versions and system components.
