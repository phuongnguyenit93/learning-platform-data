# Model Serialization

When building a **Domain-Specific Language (DSL)**, an abstract model is typically constructed after the parser analyzes source code and checks its structure. This model can be an Abstract Syntax Tree (AST), a domain model, or an intermediate representation (IR). **Model serialization** is the process of converting an in-memory model into a data form that can be stored or transmitted; **deserialization** is the process of reading that data and restoring the model.

Serialization lets a DSL tool save analysis results for reuse, share models across processes, exchange data with IDEs or other services, store configurations, and build caches. However, an in-memory model often has its own data types, reference relationships, identities, and invariants. A plain JSON or YAML format does not automatically preserve all of those traits. Therefore, you must clearly design how the model maps to data, how data is validated on read, and how versions are managed.

## 1. What Is Model Serialization?

Suppose a parser reads a DSL:

```text
pipeline "nightly" {
    step compile {
        command "gradle build"
    }

    step test {
        command "gradle test"
        after compile
    }
}
```

After parsing and semantic analysis, the tool may construct an in-memory model consisting of a `Pipeline`, `Step`s, and dependency relationships among them. Serialization converts this model into a string or byte stream, such as JSON:

```json
{
  "kind": "Pipeline",
  "name": "nightly",
  "steps": [
    {
      "id": "compile",
      "command": "gradle build",
      "dependsOn": []
    },
    {
      "id": "test",
      "command": "gradle test",
      "dependsOn": ["compile"]
    }
  ]
}
```

Here, JSON is a data representation of the model. It is not necessarily the original DSL source: DSL syntax has the `step` keyword, braces, and `after compile`, whereas JSON uses a `steps` field and a `dependsOn` array.

High-level workflow:

```mermaid
flowchart LR
    A[DSL source] --> B[Lexer / Parser]
    B --> C[AST or domain model]
    C --> D[Serializer]
    D --> E[JSON / YAML / Binary]
    E --> F[Storage or network]
    F --> G[Deserializer]
    G --> H[Restored model]
    H --> I[Validation / Runtime / Editor]
```

Serialization and deserialization form a data boundary. This boundary needs a clearly defined format, data types, versioning, relationship representation, and model validity rules.

## 2. Distinguishing DSL Source, AST, and Serialized Data

These three representations are related, yet serve different goals:

- **DSL source** is the text or document written by users. It prioritizes readable syntax, comments, whitespace, and layout.
- **AST or domain model** is an in-memory structure representing the components and relationships needed for semantic analysis, processing, or execution.
- **Serialized model** is the persisted or interchange representation of the model. It needs a schema and compatibility rules so it can be read back at another time or in another environment.

For example, source may contain explanatory comments:

```text
step test {
    # Run tests after compilation succeeds.
    command "gradle test"
    after compile
}
```

An AST built for execution might only hold the step name, command, and dependencies. If comments are only for human readers, they might not appear in a serialized model intended for runtime. If the product must save and reopen documents with comments intact, a separate source-preserving model or storing the source alongside the model is needed.

| Data form | Primary question | Information typically retained |
|---|---|---|
| DSL source | What did the user write and how? | Syntax, comments, trivia, source locations |
| AST/domain model | What is the program's structure and meaning? | Nodes, types, attributes, relationships, and semantic metadata |
| Serialized model | How is the model stored or transmitted? | Schema, data, identifiers, references, version |

Do not assume serializing an AST can reproduce the exact original source. If the AST discarded comments, redundant parentheses, or whitespace, that information cannot magically reappear after deserialization.

## 3. Why Does a DSL Need Model Serialization?

Common needs include:

### 3.1. Persisting and Reopening Models

A DSL design tool may allow users to create models, save them to files or databases, and reopen them to continue editing. Serialization lets models outlive the process that created them.

### 3.2. Exchanging Data Between Components

The parser might run in one service while the validator, runtime, or GUI runs in another process. A serialized model creates a data contract between components without forcing them to share in-memory objects directly.

### 3.3. Caching Analysis Results

If parsing and semantic analysis are expensive, tools can save the model or intermediate results for reuse. Caches must be keyed to the grammar, compiler, schema versions, and any inputs affecting the outcome; otherwise, stale models may be reused erroneously after language changes.

### 3.4. Tooling and Platform Integration

A DSL may serialize a model to JSON for API calls, YAML for deployment tool configuration, or a binary format for efficient transport. The serialized model bridges the abstract model and external systems.

### 3.5. Testing and Bug Reproduction

Saving the input model helps reproduce a run, share bug reports, or run regression tests without re-parsing the entire source. Store the schema version and relevant environment details alongside it if they affect how data is interpreted.

## 4. Choosing a Serialization Format

No single format suits every scenario. The choice depends on readability, size, speed, schema support, library ecosystem, and compatibility needs.

### 4.1. JSON

JSON is a ubiquitous text format, easy to exchange across languages and widely supported. It fits APIs, configuration files, and serialized models with tree structures or graphs represented using identifiers.

Advantages:

- Easy to read, search, and debug.
- Library support in nearly every programming language.
- Supports objects, arrays, strings, numbers, booleans, and null.
- Pairs easily with JSON Schema or API contracts.

Limitations:

- No built-in date-time, decimal, or reference types in the core standard; representation conventions are needed.
- Standard JSON does not support comments.
- Does not natively represent object identity or reference cycles.
- Payloads can be larger than binary formats.

### 4.2. YAML

YAML is commonly used for configuration files because it supports nested structures, lists, and relatively readable formatting.

```yaml
kind: Pipeline
schemaVersion: 1
name: nightly
steps:
  - id: compile
    command: gradle build
  - id: test
    command: gradle test
    dependsOn:
      - compile
```

YAML fits cases where humans edit files frequently. However, specify data types, scalar parsing rules, and policies on anchors/aliases if used. Certain YAML idioms can be interpreted differently across parsers or library versions. For untrusted input, use a safe parser configuration and disable unnecessary features.

### 4.3. XML

XML represents tree data using elements and attributes. It has a mature schema and tooling ecosystem, useful when strict data contracts or integration with existing XML systems is required.

```xml
<pipeline schemaVersion="1" name="nightly">
    <step id="compile">
        <command>gradle build</command>
    </step>
    <step id="test">
        <command>gradle test</command>
        <dependsOn ref="compile" />
    </step>
</pipeline>
```

XML can be more verbose than JSON or YAML, yet supports namespaces, attributes, schemas, and extensive validation mechanisms. When reading XML from untrusted sources, configure the parser to disable external entity access and unnecessary features.

### 4.4. Binary Formats

Protocol Buffers, CBOR, MessagePack, or custom binary formats can reduce size and parsing overhead in certain systems. They are useful for high-frequency transmission, large payloads, or strongly typed data contracts.

Common trade-offs are poor human readability, reliance on schemas or decoding tools, and careful compatibility management. Binary formats do not automatically solve versioning; schemas still must be designed so producer and consumer versions interoperate.

### 4.5. General Comparison

| Criterion | JSON | YAML | XML | Schema-based binary |
|---|---|---|---|---|
| Human readability | Good | Good for config | Good but verbose | Usually low |
| Cross-language exchange | Very common | Common | Very common | Depends on ecosystem |
| Schema/validation | JSON Schema available | External tools | XSD and other schemas | Usually tied to schema IDL |
| Comments | Not in standard JSON | Yes | Yes | Usually no |
| Size | Medium | Can be long | Can be long | Usually more compact |
| Best suited for | APIs and exchange models | Human-edited config files | XML contracts, system integration | High-performance communication |

Choose a format that consumers can support reliably. Do not choose merely because one format looks shorter in a small example; evaluate schema, tooling, debuggability, security, and data lifecycle.

## 5. Designing the Data Contract and Schema

A serialized model needs a well-defined structure. The schema specifies which fields exist, their data types, which fields are required, default values, and constraints to validate.

Conceptual schema example for a pipeline:

```text
Pipeline {
    schemaVersion: integer       required
    name: string                 required
    steps: list<Step>            required
}

Step {
    id: string                   required
    command: string               required
    dependsOn: list<string>       optional, default []
}
```

The schema must answer:

- Which fields are required and which are optional?
- How are default values applied when a field is omitted?
- How does `null` differ from an omitted field?
- Are unknown fields permitted?
- Within what scope are identifiers unique?
- Are references represented by ID, path, or nested objects?
- How are special types like duration, decimal, or date encoded?

### 5.1. Distinguishing Omitted, `null`, and Default

In JSON, a field can be omitted, present as `null`, or present with a value. These three states can have distinct meanings.

Example:

```json
{
  "name": "nightly"
}
```

An omitted `timeout` field may mean using the 30-second default.

```json
{
  "name": "nightly",
  "timeout": null
}
```

`null` may mean no timeout set, inherit timeout from the environment, or clear a configured value. The system must choose one clear meaning. If both omitted and `null` collapse to the same value in the deserializer, that distinction cannot be recovered.

### 5.2. Data Types and Precision

Do not serialize every value as a string when its type carries meaning. For instance, `replicas` should be an integer, `enabled` a boolean, and `dependsOn` a list of identifiers. For money or decimals requiring exact precision, use a decimal representation or a conventional string format rather than relying on binary floating-point numbers.

Timestamps, durations, units, and paths also need clear conventions. For instance, durations may be represented in milliseconds or as strings like `"30s"`; timestamps may use ISO 8601 UTC. Consumers must interpret them identically.

## 6. Representing Relationships and Object Identity

An abstract model is not always a simple tree. It can be a graph whose nodes are referenced by multiple other nodes. For example, multiple steps may depend on the same `compile` step; a type node may be referenced from many places.

If serialization nests every object in full, the same object can be written repeatedly. On deserialization, those copies become distinct objects, losing original identity. With shared references or cycles, direct object nesting can produce infinite or unrepresentable data.

A common approach is to serialize each node once with an ID, while relationships are represented by ID references:

```json
{
  "nodes": [
    { "id": "compile", "kind": "Step", "command": "gradle build" },
    { "id": "test", "kind": "Step", "command": "gradle test" }
  ],
  "edges": [
    { "from": "test", "relation": "dependsOn", "to": "compile" }
  ]
}
```

On read, the deserializer creates nodes first, builds an `id -> object` lookup table, and then resolves edges to wire up references. This preserves identity and supports graphs with cycles when the model permits them.

### 6.1. Nesting Objects vs. Reference IDs

| Scenario | Typically suitable representation |
|---|---|
| Tree structure; child belongs to only one parent | Nesting objects |
| One node referenced by multiple other nodes | ID and reference |
| Graph with cycles | ID and reference |
| Small model, simple relationships | Nesting objects may be more readable |
| Large model needing per-node queries | Separate lists of nodes and relationships |

Do not use IDs for every field if the structure is genuinely a tree with no sharing needs. Conversely, do not nest objects just to make JSON look natural if doing so loses identity or duplicates data.

### 6.2. Stable Identifiers

Serialized IDs should be stable across the scope consumers rely on. If IDs are regenerated randomly on every serialization, diff tools or storage systems may treat every node as brand new even when contents did not change. Depending on the domain, an ID can be a user-assigned name, UUID, composite key, or scoped identifier.

Do not assume a display name is an ID by default. Users may rename a node while references must still point to the same object. In that case, separate a stable identity from a mutable `name` attribute.

## 7. Polymorphic Types and Node Kind Discrimination

ASTs often have many node kinds inheriting from a base type—for instance, `Expression` has `Literal`, `NameReference`, `BinaryExpression`, and `FunctionCall`. When serialized, the data must indicate each object's type so the deserializer constructs the right class.

One representation adds a discriminator field such as `kind`:

```json
{
  "kind": "BinaryExpression",
  "operator": "+",
  "left": {
    "kind": "NameReference",
    "name": "price"
  },
  "right": {
    "kind": "Literal",
    "valueType": "integer",
    "value": 2
  }
}
```

`kind` is part of the serialized model contract. Use an explicit set of permitted values and map them to internal types. Avoid letting external data specify arbitrary class names for the runtime to load; doing so introduces security risks and tightly couples the format to internal class names.

When adding a new node kind, old consumers may not recognize that `kind`. Define the behavior: reject with a clear error, retain the node as extension data if possible, or allow only when schema versions are compatible.

## 8. Serializing ASTs vs. Semantic Models

An AST reflects syntactic structure. A domain model reflects business concepts. An IR reflects an intermediate form tailored for processing or code generation. They can map one-to-one, one-to-many, or many-to-one.

For example, source may use the syntax:

```text
after compile
```

The AST may hold a `DependencyDeclaration` node with the reference name `"compile"`. After semantic analysis, the domain model may hold a direct reference to the resolved `Step` object. The serialized model may choose to write the ID `"compile"` instead of the full `Step` object.

Choices depend on the goal:

- Serialize the **AST** if you need to store the parsed source structure, including syntax nodes and source locations.
- Serialize the **domain model** if you need to exchange business meaning independently of how source is written.
- Serialize the **IR** if you need to cache compiler output or pass it to a backend/runtime.

Do not force a single schema for every purpose when needs diverge sharply. For example, a serialized AST can change whenever the grammar changes, whereas a domain model can remain more stable for external consumers. An IR may be optimized for runtime yet unsuitable as a long-term exchange format.

## 9. Safe Deserialization Pipeline

Reading data and instantiating objects does not mean the model is valid. A safe pipeline separates the steps:

1. **Read bytes or text**: enforce input size limits and decode characters using the specified encoding.
2. **Parse format**: read JSON, YAML, XML, or binary using an appropriate parser.
3. **Validate schema**: verify data types, required fields, structure, and version.
4. **Construct model**: instantiate nodes, objects, and reference relationships.
5. **Validate semantics**: verify unique identifiers, existing references, compatible types, absence of forbidden cycles, and domain invariants.
6. **Apply migrations if needed**: transform legacy version data into the current model according to defined rules.
7. **Hand off to consumer**: only after required checks succeed.

```mermaid
flowchart TD
    A[Serialized input] --> B[Size limit and decode]
    B --> C[Parse format]
    C --> D[Validate schema/version]
    D --> E[Instantiate objects and resolve references]
    E --> F[Semantic validation]
    F --> G{Valid?}
    G -->|No| H[Diagnostics / Reject]
    G -->|Yes| I[Model ready for use]
```

If data is invalid, error messages should pinpoint the offending field or data path. For example: `steps[2].dependsOn[0] references ID 'package', but no step has this ID.` That is far more helpful than a generic `Invalid model` error.

## 10. Java Example: Serializing and Deserializing with JSON

The following example illustrates how a simple model can be represented using Java records and converted to/from JSON with Jackson. In a real application, declare dependencies and configure `ObjectMapper` according to the project's schema, null rules, special types, and compatibility policies.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

record PipelineModel(
        int schemaVersion,
        String name,
        List<StepModel> steps) {
}

record StepModel(
        String id,
        String command,
        List<String> dependsOn) {
}

public class ModelSerializationExample {
    public static void main(String[] args) throws Exception {
        PipelineModel model = new PipelineModel(
                1,
                "nightly",
                List.of(
                        new StepModel("compile", "gradle build", List.of()),
                        new StepModel("test", "gradle test", List.of("compile"))
                )
        );

        ObjectMapper mapper = new ObjectMapper();

        // Serialize: Java model -> JSON text.
        String json = mapper.writerWithDefaultPrettyPrinter()
                .writeValueAsString(model);
        System.out.println(json);

        // Deserialize: JSON text -> Java model.
        PipelineModel restored = mapper.readValue(json, PipelineModel.class);

        System.out.println(restored.name());
        System.out.println(restored.steps().get(1).dependsOn());
    }
}
```

Here, `PipelineModel` and `StepModel` are interchange models designed specifically for the serialized form. They may match the internal domain model in a small example, but for larger systems, consider using DTOs (Data Transfer Objects) to decouple the external contract from internal object structures.

After `readValue`, do not treat `restored` as valid simply because Jackson succeeded in constructing objects. The application must still validate `schemaVersion`, non-empty names, unique IDs, and that every `dependsOn` reference exists. Deserialization verifies mapping data to Java types; semantic validation verifies that the model is valid in the domain.

## 11. DTOs and Internal Models

A common mistake is serializing internal classes directly. Internal structures may contain caches, loggers, service references, lazy proxies, short-lived objects, or fields that should not be exposed. Using internal objects directly as the storage contract risks accidentally altering the schema whenever implementation changes.

A DTO is a data type designed for transmitting or storing data. You can convert between the domain model and DTOs:

```mermaid
flowchart LR
    A[Domain model] --> B[Mapper]
    B --> C[Serialization DTO]
    C --> D[Serializer]
    D --> E[JSON / Binary]
    E --> F[Deserializer]
    F --> G[DTO]
    G --> H[Mapper]
    H --> I[Domain model]
```

Benefits of this separation:

- Data contracts remain more stable than internal class layouts.
- Classes can be renamed or reorganized without forcing external schema changes.
- Sensitive data or internal-only fields are easily excluded.
- Multiple DTO versions can be served to different consumers.
- Validation and data conversion have a clear home.

The trade-off is writing mappers and maintaining two models. For a small, stable model with a single consumer, sharing types can be acceptable. Base the decision on lifecycle and how much independence the data contract requires.

## 12. Versioning and Schema Compatibility

A serialized model can outlive the software version that created it. Hence, schemas must be versioned. A file can carry a `schemaVersion` field or use a version in metadata/paths.

Example:

```json
{
  "schemaVersion": 2,
  "kind": "Pipeline",
  "name": "nightly",
  "steps": []
}
```

When the schema changes, classify the change:

- **Adding an optional field** with a safe default is usually easy to keep compatible with older consumers if they ignore unknown fields.
- **Adding a new enum value or node kind** can break older consumers if they assume a closed set of values.
- **Renaming or removing a field** is normally a breaking change.
- **Changing a data type** can make old data fail to deserialize.
- **Changing semantics without changing structure** is dangerous because data still parses yet is interpreted differently.

A compatibility policy must state how far producer and consumer versions may diverge, how unknown fields are handled, how defaults are applied, and when migration is required.

### 12.1. Data Migration

If schema v1 stored `timeoutSeconds` while schema v2 uses `timeout` with a duration type, migration must convert both value and unit accurately:

```text
v1: timeoutSeconds = 30
v2: timeout = "30s"
```

Migrations should be explicit, testable steps that emit diagnostics when legacy data cannot be mapped. Do not silently guess meaning when an old field admits multiple interpretations.

For important data, keep originals or take backups before batch migrations. If a migration fails partway through, ensure a way to identify which data was converted and rerun safely.

### 12.2. Unknown Fields and Forward Compatibility

When a consumer reads a newer schema, it may encounter unknown fields. Two common policies exist:

- **Reject unknown fields**: reject to avoid silently dropping meaningful data or to catch schema mismatches early.
- **Ignore or preserve unknown fields**: allow older consumers to read what they understand, while optionally retaining unknown fields when writing back.

Which policy to pick depends on the consumer's role. A strict validator may need to reject; an intermediary editor modifying one field while preserving extensions may need to retain unknown fields. Stripping unknown fields and re-serializing can silently lose data added by newer versions.

## 13. Deterministic Serialization and Stability

Serializing the same model twice can produce different text if map key order, number formatting, timestamps, or field order are unspecified. For caches, digital signatures, diffs, and snapshot tests, deterministic serialization can be critical.

A stable representation must specify:

- Field or key order in output if output is compared byte-for-byte.
- How collections are sorted when order carries no meaning.
- How decimals, timestamps, encoding, and newlines are normalized.
- How default values and omitted fields are represented.
- String escaping and Unicode normalization rules.

Do not sort every list mechanically. A list of execution steps may have meaningful order; a set of permissions may not. The schema must state which fields are semantically ordered and which are unordered sets.

### 13.1. Canonical Serialization

Canonical serialization normalizes a model into a unique representation following a rule set. For example, object keys are sorted, timestamps are converted to UTC, numbers follow a standard format, and formatting whitespace is fixed.

Canonical forms are useful for hashes, signatures, cache keys, and version comparisons. However, canonicalization must be precisely specified. If two implementations normalize numbers, Unicode, or collection order differently, hashes will differ even for logically equivalent models.

## 14. Security During Deserialization

Serialized models can arrive from uploaded files, APIs, or external systems. Never trust data merely because its format is valid. A payload that parses cleanly can still exhaust resources, carry invalid references, or express dangerous configurations.

Measures to consider:

- Enforce limits on file size, nesting depth, node count, string length, and element count.
- Allow only registered node types; never load arbitrary classes by name from payload data.
- Validate schema and semantic invariants before passing the model to the runtime.
- Do not deserialize objects capable of executing code or triggering side effects in constructors/callbacks.
- For XML, disable external entities and external resource access unless required.
- For YAML, use a safe parser configuration and disable arbitrary object instantiation.
- Avoid storing tokens, passwords, or secrets in serialized models unless necessary; if stored, protect them appropriately.
- Verify provenance or signatures if the model can trigger deployments or critical actions.
- Log errors without leaking sensitive payload contents.

A schema-valid model is not automatically safe to execute. For example, a `command` field may be a valid string yet contain a disallowed command. Permissions and execution policies must be checked separately at the runtime boundary.

## 15. Errors and Diagnostics During Deserialization

Do not lump every failure into a single `Cannot deserialize` message. Categorize errors so users and systems can respond properly:

| Error category | Example | Response |
|---|---|---|
| Format error | JSON missing a brace or invalid YAML indentation | Report location and syntax error |
| Schema mismatch | `replicas` received a string instead of an integer | Report field path and expected type |
| Unsupported version | `schemaVersion = 99` | Report supported versions and upgrade guidance |
| Missing reference | `dependsOn` points to a nonexistent step | Report ID and relationship location |
| Domain violation | `replicas = 0` when domain requires at least 1 | Report violated business rule |
| Resource limit | File too large or nesting too deep | Reject cleanly and state the limit |

If a model is assembled from multiple files, diagnostics should indicate the source file and data path. A JSON Pointer such as `/steps/2/dependsOn/0` helps pinpoint the field in a serialized document; adding node names or IDs makes the message easier to read.

## 16. Testing Serialization and Deserialization

Testing must verify both the written output and the restored model. Useful test groups include:

- **Round-trip tests**: serialize a model, deserialize it back, and compare semantically.
- **Golden file tests**: compare output against approved sample files when format stability matters.
- **Schema validation tests**: test missing fields, wrong types, unknown fields, and unsupported versions.
- **Reference tests**: verify ID relationships are restored properly and identity is preserved where required.
- **Polymorphism tests**: verify each node kind deserializes to the right type.
- **Migration tests**: verify legacy-version data converts cleanly to the new model.
- **Compatibility tests**: verify producer/consumer combinations across supported versions per policy.
- **Security/resource tests**: test oversized payloads, deep nesting, disallowed types, and malformed input.

Round-trip tests do not necessarily require two objects to be byte-identical or share memory references. What matters is preserving meaningful attributes and relationships under the model's equality definition.

For example, if JSON key order has no meaning, tests should not fail just because a serializer reorders keys. If `steps` order determines execution order, tests must verify the list order is preserved.

## 17. Common Architectural Options

Depending on goals, choose one of these organizations:

### 17.1. Serialize the AST Directly

Suited to parser caches, analysis tools, or systems needing to persist syntax trees. Requires versioning tied to the grammar/AST and deciding whether to store source spans and trivia.

### 17.2. Map AST to DTOs, Then Serialize

Suited to APIs and long-lived inter-service exchange. DTOs keep schemas stable while mappers handle translation from internal models.

### 17.3. Serialize IR for the Backend

Suited when frontend and backend are decoupled, or compilation results are cached. The IR can be optimized for runtime, though compiler and IR format versions must be managed.

### 17.4. Store DSL Source Alongside Metadata

Suited to editors or document management systems where users reopen near-original content. Store source, schema version, encoding, and select metadata; the AST can be rebuilt on file open.

You do not have to pick only one option. A product might save source for editing, serialize DTOs for API exchange, and produce IR for execution. Each form needs its own purpose and contract.

## 18. Process for Designing Model Serialization for a DSL

A practical workflow includes:

1. **Identify purpose**: persistence, exchange, caching, execution, editing, or bug reproduction.
2. **Choose what model to serialize**: source, AST, domain model, DTO, or IR.
3. **Identify consumers**: which components read the data, in what languages, and with what lifespan.
4. **Design the schema**: data types, required fields, defaults, nulls, enums, IDs, and references.
5. **Choose the format**: JSON, YAML, XML, or binary based on readability, performance, and ecosystem.
6. **Define versioning**: version identification, unknown-field policy, and migration rules.
7. **Build serializer/deserializer**: separate mappers if the external contract must remain stable.
8. **Add validation**: validate schema, relationships, and domain invariants before use.
9. **Define security policies**: limits on size, depth, allowed types, and execution permissions.
10. **Test round-trip and compatibility**: use real data and sample files across versions.
11. **Document the contract**: describe fields, examples, errors, upgrade policies, and limits.

## 19. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Serializing internal classes directly | Code refactors accidentally alter the schema | Use DTOs or conversion layers when a stable contract is needed |
| No schema version | No reliable way to read legacy data | Attach versions and define migrations |
| Nesting objects with shared links or cycles | Duplicate data, infinite loops, or lost identity | Use IDs and references |
| Failing to distinguish omitted from `null` | Loses default or inheritance semantics | Define all three states explicitly |
| Relying on class names in payloads | Implementation coupling and type-loading security risks | Use discriminators mapped to an allowlist of types |
| Executing immediately after deserialization | Invalid data causes errors or dangerous side effects | Validate schema and semantics before execution |
| Stripping unknown fields when editing newer files | Drops extension data upon re-saving | Reject or preserve unknown fields per policy |
| Non-deterministic output when diffing/hashing | Unstable cache keys or signatures | Define canonical serialization |
| Unbounded input | Exhausts memory, CPU, or stack | Enforce limits on size, depth, and node counts |
| Assuming round-trip means byte-identical | Fragile tests when order/formatting is insignificant | Compare semantically or via canonical form |

## 20. Criteria of a Good Serialization Design

A good model serialization design lets components exchange data without tight coupling to in-memory object layouts. The schema must be clear, relationships consistently represented, versions identifiable, and incoming data validated before use.

Key questions to answer:

- Which model is being persisted: source, AST, domain model, or IR?
- Can consumers accurately restore types, attributes, and relationships?
- Do identifiers and references preserve node identity?
- How are missing fields, `null`, defaults, and unknown fields handled?
- How will legacy data be read and migrated when the schema changes?
- How are untrusted payloads bounded and checked?
- Does serializing the same model twice produce stable output when required?

Serialization is more than calling a library to turn objects into JSON or bytes. It is part of the abstract model architecture and the contract between components. When schemas, identity, versioning, validation, and security are clearly designed, DSL models can be stored, shared, and reused reliably across tools and versions.
