# Canonical Representation

A Domain-Specific Language (DSL) is often written in a readable syntax for business users, such as statements describing rules, workflows, data models, or configurations. However, for long-term persistence, exchange between tools, version comparison, digital signing, or cross-platform processing, a system needs a structured representation with uniform rules. That representation is called a **canonical representation**.

A canonical representation is a representation with defined rules for structure, data types, identifiers, references, ordering, and encoding so that systems can interpret the same content in the exact same way. It may be a text format such as JSON, XML, or YAML; a binary format such as CBOR or Protocol Buffers; a schema-backed AST/semantic model; or a normalized DSL syntax. The core lies not in the file extension, but in a published and verifiable representation contract.

For example, the following two DSL snippets can carry the same meaning:

~~~text
policy OrderApproval{when order.total>=1000 then approveOrder;}
~~~

~~~text
policy OrderApproval {
    when order.total >= 1000 then approveOrder;
}
~~~

If whitespace and newlines do not affect semantics, both snippets can be converted into the same canonical representation. Tools can then compare, hash, sign, or persist the content without being affected by surface formatting.

A good canonical representation enables multiple tools to exchange a single model, reduces reliance on custom parsers, supports schema validation, preserves identifiers and references, and provides a basis for versioning and backward compatibility. However, canonicalization must preserve DSL semantics. Expressions must not be reordered, information stripped, or types converted merely because a new form looks shorter.

## 1. What is a canonical representation?

A **canonical representation** is a representation with deterministic rules so that a logical piece of content has one standard representation within the scope of specified choices. Depending on the system, canonicalization may apply to source syntax, semantic models, exchange data structures, or compiled artifacts.

A canonical representation typically defines:

- Document structure and schema.
- Field names, data types, and required fields.
- How numeric values, strings, dates/times, enums, and empty values are represented.
- Rules for identifying elements and referencing between elements.
- Ordering of collections and sorting rules for fields without semantic order.
- How default values and omitted fields are represented.
- Encoding, newlines, and Unicode rules.
- Language, schema, and extension versions.
- How unknown data, extension data, and future structures are handled.
- How to validate, normalize, and convert into internal models.

### Canonicalization differs from formatting

*Formatting* primarily alters presentation: indentation, whitespace, line breaks, quotes, or table wrapping. *Canonicalization* defines a single representation or a stable representation rule for the same logical content.

For instance, a formatter may choose two or four spaces per indentation level. A canonical serializer must have a deterministic rule, such as always using UTF-8, LF newlines, and a defined field order. A formatter may retain comments and personal style; a canonical model may omit trivia if the goal is solely semantic exchange.

### Canonicalization differs from serialization

Serialization converts an in-memory structure into a sequence of bytes or text for storage/transmission. Canonicalization defines a stable representation. An ordinary serializer might write the same object to JSON with different key orders on each run; a canonical serializer must apply rules so that the output is deterministic per the specification.

### Canonicalization differs from compilation

Compilation transforms a program into a representation suited for execution such as IR or bytecode. Canonical representation serves persistence, interchange, comparison, or interoperability. Both goals can share a semantic model, yet executable artifacts usually depend more heavily on compiler version, target, and environment than interchange representations do.

## 2. Why does a DSL need a canonical representation?

### Interchange between tools

A DSL may have an editor, compiler, validator, runtime, management system, and documentation generator developed by different teams. If each tool interprets its own format, exchange easily diverges. A canonical schema helps components understand the same structure.

### Long-term persistence

A DSL document may outlive the editor or compiler version that created it. A stable format with versioning rules helps the system read back data after upgrades.

### Comparison and version management

Two documents may differ in whitespace or field order yet share the same semantics. Canonical representation reduces noise during diffs, reviews, or fingerprinting.

### Hashing and digital signatures

If the same logical content always encodes into the same byte sequence under a canonical rule, the system can compute stable hashes, verify integrity, and apply digital signatures. If serialization is non-deterministic, the same model could yield different hashes simply due to key order or numeric formatting.

### Cross-platform integration

A tool written in Java can exchange models with tools written in Python, Go, or JavaScript. Canonical schemas and encodings avoid dependence on a single runtime's proprietary class serialization.

### Testing and reproducibility

Canonical output can serve as fixtures, golden files, or comparison inputs. It helps detect unintended semantic changes when parsers, compilers, or serializers are upgraded.

## 3. Representation layers of a DSL

A DSL system can have multiple representations, each serving a distinct goal.

| Layer | Representation | Goal |
|---|---|---|
| Source text | DSL text written by users | Readable, editable, and reviewable. |
| Concrete syntax tree (CST) | Tree preserving both tokens and trivia | Near-verbatim round-trip, formatters, and editors. |
| Abstract syntax tree (AST) | Syntax tree with unnecessary details stripped | Syntactic analysis and transformation. |
| Semantic model | Model with resolved names, types, and relationships | Semantic checking, exchanging logical models. |
| Canonical interchange document | JSON/XML/binary per canonical schema | Persistence and cross-system exchange. |
| Intermediate representation (IR) | Lowered intermediate representation | Optimization and execution. |
| Executable artifact | Bytecode or target code | Running on a specific runtime. |

Do not assume an AST is the canonical interchange form by default. An AST is typically parser-dependent and may contain internal nodes, source spans, or unstable implementation details. If multiple tools must exchange models, define a semantic/interchange model independent of a specific compiler's class layout.

### Conversion flow

~~~mermaid
flowchart TD
    A[DSL source] --> B[Parser]
    B --> C[CST / AST]
    C --> D[Semantic analysis]
    D --> E[Canonical model]
    E --> F[Canonical serializer]
    F --> G[Stored / exchanged document]
    G --> H[Canonical parser and validator]
    H --> I[Canonical model]
    I --> J[Target tool / compiler / runtime]
~~~

The canonical model should represent public DSL concepts rather than exposing consumers to internal node classes or in-memory structures of a specific compiler.

## 4. Canonical representation and semantic models

A semantic model represents the meaning of a program after names and relationships have been resolved. This is often an ideal foundation for cross-tool exchange because it spares each consumer from re-parsing source syntax.

DSL example:

~~~text
workflow OrderReview(order: Order) {
    if order.total >= 1000 {
        call ManagerApproval(order);
    }
}
~~~

The semantic model can represent:

~~~text
Workflow
  id: wf-order-review
  name: OrderReview
  parameters:
    - name: order
      typeRef: type-order
  body:
    - If
        condition: GreaterOrEqual
          left: PropertyAccess
            receiver: VariableRef(parameter-order)
            propertyRef: property-order-total
          right: DecimalLiteral(1000)
        then:
          - ActionCall(actionRef: action-manager-approval)
~~~

References are stored by ID or reference objects rather than keeping only text names. Thus, two declarations sharing a name in different namespaces can still be distinguished.

### Does a semantic model need source locations?

It depends on the goal. A model used for editors and diagnostics needs source spans or source maps. A model used for long-term interchange can separate provenance into dedicated metadata so that reformatting or moving documents does not change semantic content.

### Does a semantic model need to retain comments?

Comments generally do not affect semantics, yet may contain documentation, directives, or user-written metadata. If round-tripping or exchanging annotated documentation is needed, store comments in a separate annotation/documentation layer. Do not silently strip information that consumers are expected to preserve.

## 5. Choosing an interchange format

A canonical representation can be encoded in various formats. Choose a format based on users, data size, inspectability, streaming requirements, versioning, and tooling ecosystem.

| Format | Advantages | Limitations | Suitable use cases |
|---|---|---|---|
| JSON | Popular, easy cross-language support, clear structure. | No standard comments; numeric types and ordering need additional rules. | APIs, document interchange, semantic models. |
| YAML | Easy to read and hand-write, supports comments and nesting. | Many scalar/typing rules prone to parser discrepancies. | Configuration and hand-edited documents. |
| XML | Schemas, namespaces, attributes, and mature tooling. | Verbose; namespace and canonicalization require deep understanding. | Enterprise integration, schema-rich documents. |
| CBOR | Compact binary, rich data type support, good for transport. | Hard to inspect directly; needs explicit canonical profile. | Binary APIs, devices, or compact payloads. |
| Protocol Buffers | Clear schema, code generation, governed evolution. | Coupled to schema/compiler; field numbers and presence must be managed. | Service-to-service and contracted messages. |
| MessagePack | Compact binary, convenient maps/arrays. | Schema and canonical profile must be defined separately. | Flexible binary payloads. |
| DSL canonical text | Human-readable, close to source syntax. | Parser/formatter must have stable rules; easy to mix style and semantics. | Reviews, saving canonical source, exchanging with DSL authors. |

No format automatically becomes canonical simply by being popular. For instance, JSON allows multiple ways to write numbers and does not enforce key order; YAML can interpret certain scalars differently depending on schema; XML has namespaces and equivalent syntactic forms. A canonical profile must narrow down these choices.

### JSON

JSON suits tree models, APIs, and document interchange. A schema can define objects, arrays, strings, numbers, Booleans, and null. Specify required fields, unknown fields, exact decimal representation, references, and versions.

### YAML

YAML is often convenient for hand-written configuration. However, if hashes or signatures are needed, parse into a canonical data model first and then serialize under a canonical encoding. Do not directly sign arbitrary YAML text without a defined canonicalization profile.

### XML

XML supports namespaces and schema validation. When signatures or hashes are needed, use an XML canonicalization standard suited to the XML profile in use. Specify namespaces, attributes, significant whitespace, and entity handling.

### Binary formats

CBOR, Protocol Buffers, or similar formats can reduce size and parsing overhead. However, integrators need schemas, debugging tools, and clear compatibility rules. Binary formats do not automatically guarantee stable byte order unless an appropriate deterministic/canonical mode is selected.

## 6. Defining the schema of a canonical representation

A schema describes permitted data structures and validation rules. A good schema not only defines fields, it also describes types, cardinality, defaults, references, versions, and extension points.

Example JSON workflow document:

~~~json
{
  "format": "example.dsl-model",
  "formatVersion": "1.0",
  "languageVersion": "2.1",
  "id": "wf-order-review",
  "kind": "workflow",
  "name": "OrderReview",
  "parameters": [
    {
      "id": "parameter-order",
      "name": "order",
      "typeRef": "type-order"
    }
  ],
  "steps": [
    {
      "id": "step-approval",
      "kind": "actionCall",
      "actionRef": "action-manager-approval"
    }
  ]
}
~~~

This is an illustrative schema example, not a universal JSON standard. A real system must publish exact required fields, ID types, expression representations, source maps, and allowed values.

### Schema and semantic validation

A schema can verify structure: `formatVersion` is a string, `parameters` is an array, `id` is non-empty. Semantic validation must verify that `typeRef` points to an existing type and `actionRef` points to a compatible action. Both steps complement each other.

### Closed schemas and open schemas

A **closed schema** rejects undefined fields. It helps catch typos and reduces the risk of consumers misinterpreting data.

An **open schema** permits extension fields or extension namespaces. It supports evolution and third-party tool metadata, yet requires rules on preserving unknown fields.

A common strategy is a strict core schema plus a namespaced `extensions` region:

~~~json
{
  "id": "wf-order-review",
  "kind": "workflow",
  "extensions": {
    "com.example.editor": {
      "collapsed": false,
      "color": "blue"
    }
  }
}
~~~

Consumers that do not understand an extension can preserve it across read-write cycles instead of deleting it.

## 7. Canonicalization rules

Canonicalization converts equivalent representations under the DSL contract into a single stable representation. Rules must be concretely specified and applied consistently across all implementations.

Aspects commonly requiring canonicalization:

1. Encoding and newlines.
2. Field names and field order.
3. Collection ordering.
4. Numeric types and literal formatting.
5. Strings and Unicode.
6. Default values, nulls, and absent fields.
7. Enums and identifiers.
8. References and IDs.
9. Annotation or metadata ordering.
10. Representation of extensions and unknown fields.

Canonicalization should only normalize differences that do not affect semantics. If order is meaningful, it must be preserved.

## 8. Encoding, newlines, and Unicode

A canonical text format should specify encoding. UTF-8 is a common choice for text interchange documents. If a BOM is permitted, state clearly whether it is retained or stripped in canonical output.

### Newlines

Canonical text can specify LF (`\n`) even if the original source used CRLF. If source positions are stored by offset, changing newlines alters offsets; therefore, provenance must be mapped or separated from canonical content.

### Unicode normalization

Visually identical strings can have multiple Unicode encodings, such as precomposed characters or base characters plus combining marks. If a schema specifies Unicode normalization such as NFC, serializers and validators must apply the same rule. Do not automatically normalize identifiers or string literals if DSL semantics require preserving exact code points.

### Identifiers and string literals

Separate normalization rules can apply to identifiers without applying to string literals. For example, variable names can be compared after NFC, whereas data strings must retain exact user-entered content. Distinguish these two kinds.

### Encoding errors

If a byte sequence is not valid UTF-8 in a format requiring UTF-8, the parser should reject it with specific diagnostics. Substituting bad characters with a replacement character and continuing can silently alter IDs or data content without the user noticing.

## 9. Normalizing numbers and numeric values

Numbers are a source of discrepancy across serializers. A value may be written as `1`, `1.0`, `1e0`, or `1.000`. If the DSL treats them as the same decimal value, the canonical form can pick a single representation.

### Exact decimals

For financial data, decimal representations can be used instead of binary floating point. The schema must specify precision, scale, rounding mode, and exponent representation.

For example, if `1.00` and `1` share the same value yet scale carries business meaning, canonicalization must not strip scale automatically. If scale carries no meaning, it can be normalized into a deterministic form.

### Integers and decimals

Do not automatically convert `1.0` to integer `1` if the schema distinguishes types. `Integer(1)` and `Decimal(1)` can have the same mathematical value yet differ in type, overload resolution, or serialization contract.

### Special values

Standard JSON does not represent `NaN`, `Infinity`, or `-Infinity` as valid numbers. If a DSL supports them, specify an explicit representation, such as a tagged value, or reject them when serializing to a JSON profile.

### Negative zero

Some numeric types distinguish `-0.0` and `0.0` in certain operations or bit representations. Canonical form must preserve or normalize per published semantics.

## 10. Strings, escaping, and empty values

Strings can be serialized with multiple equivalent escape forms. Canonical JSON, for instance, can choose uniform escaping for quotes, backslashes, and control characters. Ensure that after parsing, the string value remains unchanged.

### Null, missing, and empty

These three states typically differ:

- **Missing:** field does not appear.
- **Null:** field appears with value `null`.
- **Empty:** field has an empty value, e.g., `""`, `[]`, or `{}`.

Examples:

~~~json
{}
~~~

~~~json
{"description": null}
~~~

~~~json
{"description": ""}
~~~

The schema must define whether these three cases carry the same or different meanings. For patch/update formats, missing usually means "no change", whereas `null` may mean "clear value". If a canonicalizer converts them into a single form, it can alter update semantics.

### Default values

If a field has a default, decide whether the canonical serializer always writes the default or omits it when equal to the default. Both can be valid, yet must be consistent. When defaults change across schema versions, omitting fields can cause older documents to be interpreted differently.

A safe option for long-term persisted data is to explicitly write values that affect semantics or attach the schema version so defaults are determined for the exact version.

## 11. Field and collection ordering

JSON objects and some maps have no semantic order. Serializers may need to sort keys deterministically to produce stable output. However, arrays or sequences are usually ordered and must not be sorted automatically.

### Field order

A canonical profile can specify field order per schema or lexicographical order on field names. All implementations must use the same rule, including how Unicode and byte encodings are compared if using lexical ordering.

### Ordered arrays

Example list of workflow steps:

~~~json
{
  "steps": [
    {"id": "validate", "kind": "action"},
    {"id": "approve", "kind": "action"},
    {"id": "ship", "kind": "action"}
  ]
}
~~~

This order represents execution semantics. Do not sort by ID or name.

### Unordered collections

A set of capabilities or labels may be unordered. If the schema defines a collection as a set, the canonicalizer can sort by a stable key and deduplicate by identity. If the schema merely calls it an array, one cannot assume order is unimportant.

### Map keys

If map keys are strings, they can be sorted per canonical rules. If keys are complex types, a canonical encoding for keys is needed before sorting. Do not rely on the default iteration order of hash maps.

## 12. Normalizing expressions and evaluation order

Normalizing expressions requires caution because algebraically equivalent expressions may not be equivalent in DSL semantics.

For example, `a + b` and `b + a` are only equivalent if addition is commutative in the type domain under consideration and evaluating both operands produces no order-dependent side effects.

### Safe to normalize

If the DSL specifies whitespace is insignificant outside strings/comments, a formatter can normalize whitespace. If numeric literals have multiple spellings with the same type and value, a canonical serializer can pick one form. If object fields have no semantic order, they can be sorted.

### Do not normalize arbitrarily

- Do not reorder statements in a sequence.
- Do not swap operands unless semantics prove equivalence.
- Do not simplify expressions with side effects.
- Do not replace `and` with `or` or alter precedence.
- Do not fold literals if doing so can change type or overflow behavior.
- Do not omit parentheses if they affect parsing.
- Do not change aliases or display names if they are part of a public contract.

### AST canonicalization

An AST can be canonicalized by removing redundant syntactic nodes, converting aliases to canonical nodes, or normalizing literal representations. Yet every transformation must preserve observable behavior and source mappings if consumers need to navigate back to original text.

### Canonical form is not an optimizer

Canonicalization aims for a stable representation, whereas optimization aims for faster execution. An optimizer may inline, reorder, or eliminate computations based on semantic assumptions. Do not mix these two steps if consumers need an understandable and stable interchange form.

## 13. Stable identifiers for elements

In documents where multiple elements share names or are referenced from many places, stable IDs are needed.

Example:

~~~json
{
  "elements": [
    {
      "id": "entity-customer",
      "kind": "entity",
      "name": "Customer"
    },
    {
      "id": "entity-order",
      "kind": "entity",
      "name": "Order"
    }
  ]
}
~~~

IDs allow referencing an element without depending on display names. Renaming can change `name` while preserving `id`, keeping references pointed at the right target.

### How can IDs be generated?

- UUID or ULID.
- Repository-issued IDs.
- Deterministic IDs from namespace and name if rules allow.
- Content-derived IDs if identity is defined by immutable content.

No single option suits all cases. Random IDs are easy to generate yet unstable across export/import if not preserved. Name-based IDs are readable yet renaming can alter identity. Content-derived IDs suit immutable artifacts, yet do not suit objects that keep long-term identity across content changes.

### Identity and equality

Two elements with the same content do not necessarily share the same identity. For instance, two workflows with identical content belonging to two different projects or tenants. Schemas must distinguish identity, structural equality, and version identity.

### Scope of IDs

An ID may be unique within a document, workspace, tenant, or system-wide. References must carry sufficient context to identify the right target, such as document ID plus element ID or a full URI.

## 14. References between elements

A canonical representation needs explicit references to avoid depending on each consumer's own name-lookup logic.

Example reference by ID:

~~~json
{
  "id": "action-call-17",
  "kind": "actionCall",
  "actionRef": "action-approve-order"
}
~~~

Example reference by URI:

~~~json
{
  "target": "model://sales/Order#entity-order"
}
~~~

### Local references and external references

Local references point to elements in the same document or resource set. External references point to other resources via URI, registry key, or repository identity.

The schema must specify:

- Reference syntax.
- Resolution scope.
- URI resolution rules and base URI.
- Target version or version range.
- Behavior when target does not exist or is not yet loaded.
- Access and trust policies.
- How references are preserved during export/import.

### Dangling references

A reference can exist in a document yet fail to locate its target. A canonical parser can check reference syntax; a semantic validator must resolve targets and report errors if a target is missing per policy.

### Reference cycles

Models can contain references forming cycles. Serialization must represent graphs without infinite recursion. Usually IDs/references are used instead of nesting the entire target object at every site. Validators then decide which relationship kinds permit cycles.

## 15. Representing graphs instead of trees

JSON or YAML are commonly used as tree structures, yet a DSL's semantic model may be a graph: multiple elements referencing one target, or bidirectional and cyclic relationships.

One way to represent a graph is separating a list of nodes and a list of edges:

~~~json
{
  "nodes": [
    {"id": "start", "kind": "startEvent"},
    {"id": "approve", "kind": "approvalTask"},
    {"id": "ship", "kind": "shipmentTask"}
  ],
  "edges": [
    {"id": "edge-1", "from": "start", "to": "approve"},
    {"id": "edge-2", "from": "approve", "to": "ship"}
  ]
}
~~~

Advantages:

- Nodes have independent identity.
- Multiple edges can point to the same node.
- Can represent cycles without infinite nesting.
- Easy to check cardinality, reachability, and graph constraints.
- Can update a node without duplicating entire nested branches.

The limitation is that consumers must resolve IDs and may need multiple lookups. For small tree-shaped models, a nested representation may be easier to read. The choice depends on the DSL's relational structure.

## 16. Versioning of format and language

An interchange document must indicate which schema version and which language version it follows. These two concepts should be kept separate.

- **Format version:** serialization layout, fields, encoding, and reference representation.
- **Language version:** DSL syntax and semantics.
- **Compiler version:** implementation that produced or consumes the artifact.
- **Model version:** business version or revision of a specific document.

Example:

~~~json
{
  "format": "example.dsl-model",
  "formatVersion": "2.0",
  "languageVersion": "3.1",
  "modelVersion": "revision-42"
}
~~~

A JSON field change is not necessarily a language semantics change; conversely, semantics can change even if the format remains identical.

### Backward compatibility

New consumers can read old documents. Can be supported via defaults, migrations, or adapters. However, defaults should be tied to the version to avoid changing the meaning of old data.

### Forward compatibility

Old consumers encounter new fields or enum values. They can reject, ignore, or preserve unknown data. The choice depends on safety requirements and round-trip capabilities.

### Breaking changes

Changing a field type, changing meaning, removing an enum, or changing reference semantics can be breaking changes. Increment the major format version or provide mandatory migrations.

### Deprecation

Old fields can be marked deprecated for a period, supported for reading while new serializers no longer emit them. Document the removal timeline and migration tools.

## 17. Migration between versions

When the schema or language version changes, old documents may need conversion into the new representation.

Migrations can include:

- Renaming fields.
- Converting a scalar into a structured object.
- Replacing name references with stable IDs.
- Splitting one node kind into multiple kinds.
- Adding defaults for new fields.
- Converting old enums to new enums.
- Changing decimal or timestamp representations.
- Updating reference URIs or dependency versions.

### Migrations must specify source and target versions

Do not run a chain of transformations without knowing which version the document is at. Migrations must check `fromVersion`, `toVersion`, and may require multiple small ordered steps.

### Migrations are not always reversible

If an old version lacked a new field or merged multiple states into one, it is impossible to accurately restore all information on downgrade. Tools should warn of data loss or preserve extension/legacy metadata if needed.

### Preserving the original

For critical documents, retain the immutable original and create the migrated version as a new revision. This supports auditing, rollback, and reproducibility.

## 18. Unknown fields and extensibility

When a consumer encounters an unknown field, behavior must be specified.

Strategies:

- Reject the document due to schema incompatibility.
- Ignore unknown fields when reading.
- Preserve unknown fields in an extension bag to write back later.
- Reject unknown fields in core namespaces while accepting extension namespaces.

### Why is preserving unknown fields important?

Suppose Tool A in a new version adds `layout` metadata, while older Tool B only understands workflow semantics. If B reads and writes back while dropping `layout`, A's information is lost even though B had no intention of editing it.

An intermediate consumer can preserve unknown fields by keeping raw nodes or extension objects. However, if an unknown field could affect semantics that the consumer does not understand, that consumer should not be permitted to execute the document as if fully validated.

### Namespaces for extensions

Extensions should have namespaces or vendor identifiers to avoid name collisions, e.g., `com.example.editor` or a URI namespace. Avoid arbitrarily adding fields to the root without ownership rules.

## 19. Round-trip and information preservation

Round-trip is the process of reading a representation into an internal model and writing it back out. A system may require two levels of preservation.

### Semantic round-trip

After parsing and serializing, semantics are preserved even if text or field ordering changes.

~~~text
source -> parse -> model -> serialize -> parse -> model2

semanticEqual(model, model2) == true
~~~

### Lossless/source round-trip

After parsing and re-writing, comments, whitespace, quotes, field ordering, and presentation details remain intact or change only per a chosen formatter.

~~~text
source -> lossless parse -> edit model -> print
~~~

To achieve lossless round-trip, retain the CST, token trivia, raw scalar representations, or equivalent source info. Pure ASTs are usually insufficient because they drop non-semantic details.

### Choosing the round-trip level

| Need | Suitable model |
|---|---|
| Semantic interchange only | Semantic model + canonical serializer. |
| Allow tools to read/write while preserving unknown metadata | Semantic model + unknown-field preservation. |
| Editor preserving comments and style | CST or lossless syntax tree. |
| Stable hashes/signatures | Canonical byte representation per profile. |
| Debugging and provenance | Model + source map/provenance. |

Do not claim lossless round-trip if the parser drops comments, quote styles, or unknown fields.

## 20. Canonical serialization and byte stability

If hashes, signatures, or content-addressable storage are needed, it is crucial that the same canonical model produces the exact same byte sequence.

Factors to fix:

- UTF-8 or selected encoding.
- Presence or absence of BOM.
- Newlines.
- Field and map key ordering.
- Numeric and exponent formatting.
- String escaping.
- Unicode normalization.
- Whitespace between tokens.
- Rules for representing null/default/missing.
- Timestamp and timezone serialization.
- Binary data representation.

### Canonical JSON

JSON itself does not force serializers to emit identical byte sequences. If using JSON for hashing or signing, select a canonicalization scheme such as JSON Canonicalization Scheme (JCS) or define an equivalent profile, and adhere to it strictly. Do not write a naive key sorter and call it canonical if numbers, Unicode, or escapes remain unaddressed.

### Canonical XML

XML has namespaces, attributes, and multiple equivalent forms. If XML signatures are needed, use a canonicalization method suited to the profile and handle namespaces properly. Pretty-printing XML is not equivalent to XML canonicalization.

### Deterministic binary encoding

For CBOR or binary formats, select a deterministic encoding profile. For Protocol Buffers, serialized byte order should not be assumed canonical by default in all cases; if hashes/signatures are needed, a defined and tested canonical layer is required.

### Hash semantic model or hash serialized bytes?

Hashing bytes answers "are the bytes identical?". Hashing a semantic model answers "are the logical components identical under the chosen comparison rules?". One can canonicalize the model first and then hash the canonical bytes. State clearly whether the hash is used for integrity, caching, identity, or comparison, as different purposes may require different data scopes.

## 21. Digital signatures and integrity

Canonical representation is commonly the input for hashes and digital signatures.

General workflow:

1. Parse the document and validate the schema.
2. Normalize per the published canonicalization profile.
3. Serialize into a deterministic byte sequence.
4. Compute the hash.
5. Sign the hash with a signing key.
6. Upon verification, re-canonicalize with the same profile and verify the signature.

### Sign content or sign envelope?

An envelope may contain transport metadata such as upload time, sender, or routing info. If this metadata is not part of the content to protect, the canonical payload can be signed separately. If the metadata has security significance, it must also be signed or bound by an outer signature.

### Signatures do not replace validation

A valid signature proves the data was signed by the corresponding key and has not been altered within the signed scope. It does not prove the DSL is valid, logic is safe, or the signer has authority to approve the content. Validate schema, semantics, identity, and authorization separately.

### Key rotation and algorithm agility

Envelopes can contain a key ID and signature algorithm. The system needs policies for key rotation, revocation, validity windows, and algorithm upgrades. Do not hard-code a single algorithm permanently into the format without an evolution mechanism.

## 22. Envelopes for interchange documents

An interchange document often needs metadata wrapping the payload so consumers know how to process it.

Example:

~~~json
{
  "envelopeVersion": "1",
  "mediaType": "application/vnd.example.dsl-model+json",
  "payload": {
    "formatVersion": "2.0",
    "languageVersion": "3.1",
    "id": "wf-order-review",
    "kind": "workflow",
    "name": "OrderReview"
  },
  "integrity": {
    "algorithm": "sha-256",
    "digest": "..."
  }
}
~~~

An envelope can contain:

- Media type or format identifier.
- Format version and language version.
- Document ID and revision.
- Producer/tool identity and version.
- Creation metadata if needed.
- Dependency manifest.
- Payload or payload reference.
- Hash, signature, or encryption metadata.
- Provenance and import context.

Not all metadata belongs inside the canonical payload. Creation timestamps or local machine paths may change even when logical content has not. Separating the envelope from the payload keeps content hashes stable.

## 23. Storing multiple documents and dependency packages

A DSL project may consist of multiple linked documents. The canonical representation must define package boundaries and how dependencies are packaged.

### Single document

Suitable when models are small, have few external references, or can self-contain all dependencies.

### Resource set

A package can contain multiple documents and a manifest:

~~~text
package/
  manifest.json
  models/order.json
  models/customer.json
  workflows/fulfillment.json
  policies/approval.json
~~~

The manifest can list document IDs, relative paths, versions, hashes, and dependencies. References between documents should use stable IDs or URIs rather than relying on absolute file paths on the author's machine.

### Bundles and external dependencies

A bundle can embed all dependencies for easy offline exchange. Another bundle may contain only a manifest and references to an external registry. State clearly whether dependencies pin versions and hashes.

### Import/export

Imports must check ID collisions, namespaces, versions, references, and permissions. Exports must specify whether dependencies, private metadata, comments, and source maps are included.

## 24. Streaming and large documents

For DSLs containing millions of nodes or many records, loading the entire document into memory may be unsuitable. The interchange format should consider streaming.

### Streaming JSON

A streaming parser reads tokens sequentially and can process each array element without building the full object graph. This suits large data exports/imports, though references to elements appearing later may require an extra pass or separate index.

### NDJSON or record streams

Some systems exchange one JSON record per line. An envelope or manifest is needed to determine the schema, ordering, completeness, and how faulty records are handled.

### Binary streams

Binary formats can support length-prefixed or framed messages. Frame sizes must be capped, recovery from corrupted frames defined, and differing versions handled.

### Forward references in streaming

If a node references a node not yet read, the consumer can hold a temporary unresolved reference and resolve it after reading finishes, or require writers to topologically order dependencies first. This rule must be published so implementations remain compatible.

### Backpressure

When a consumer processes slower than a producer, streams need backpressure or bounded buffers. Otherwise, memory can grow without bound.

## 25. Compatibility and interoperability across implementations

Two implementations only truly interoperate if they understand the same schema and semantics, not merely parse the same syntax.

Elements requiring standardization:

- How identifiers and names are compared.
- Numeric types and conversions.
- Null, missing, and defaults.
- Ordering of statements, maps, and collections.
- Reference resolution and namespaces.
- Enum values and unknown enum handling.
- Timezones, timestamps, and durations.
- Error representation and diagnostic codes.
- Extension namespaces and unknown-field preservation.
- Version negotiation and capabilities.

### Capability negotiation

Consumers can advertise supported features such as `workflow-v2`, `graph-reference`, `decimal-128`, or specific extensions. Producers select a compatible representation or reject if a mandatory feature is unsupported.

### Strict and permissive modes

Strict mode rejects structures or features not supported by the schema. Permissive mode can preserve unknown metadata or ignore non-impacting parts. For data with execution impact, strict mode is generally more appropriate; permissive mode can help intermediate editors or display tools.

### Conformance suite

A standard needs a shared test suite to verify parsers, serializers, canonicalization, version compatibility, and edge cases. Without a conformance suite, implementations may interpret subtle details differently despite claiming format support.

## 26. Security when reading canonical representations

A schema-valid file can still contain huge payloads, malicious references, or structures causing parsers to consume excessive resources. Canonical formats need limits and safe handling rules.

### Parser limits

- Limit document and string sizes.
- Limit nesting depth.
- Limit node, field, and collection item counts.
- Limit number of references to resolve.
- Limit parsing and validation time.
- Reject numbers or exponents exceeding supported bounds.

### XML entity expansion

If using XML, configure parsers securely, controlling external entities and DTDs per the threat model. Untrusted documents should not automatically read local files or call URLs via entity resolution.

### YAML features

YAML can support tags, anchors, and aliases. Parsers must define allowed tag sets, limit alias expansion, and avoid deserializing into arbitrary objects from document-supplied class names.

### JSON parsers

JSON is simpler in features, yet still requires limits on depth, size, duplicate keys, and exact number handling. Duplicate keys can be handled differently across parsers; canonical profiles should reject them or specify explicit handling rules.

### External references

Do not automatically fetch every URI appearing in a document. External references can lead to SSRF, internal resource access, or untrusted dependencies. Use a configured resolver, allowlists, timeouts, and access checks.

### Safe deserialization

Do not deserialize payloads into arbitrary classes based on sender-supplied type names. Use a schema registry or allowlisted type discriminators and verify types before instantiating objects.

## 27. Canonical representations and provenance

Provenance is information about the origin and history of an element or document. It can include author, generating tool, source file, revision, import origin, and transformation history.

Example:

~~~json
{
  "id": "workflow-fulfillment",
  "kind": "workflow",
  "provenance": {
    "sourceUri": "project://sales/workflows/fulfillment.dsl",
    "sourceRevision": "rev-42",
    "generatedBy": "dsl-compiler/5.2"
  }
}
~~~

Provenance aids auditing and navigating back to sources. However, this metadata can contain internal paths or user info. Classify what belongs to canonical semantics, what is optional metadata, and what must not be exported externally.

### Source maps

If a semantic model is generated from DSL source, a source map can link node IDs to file URIs and ranges. When another tool emits diagnostics on the model, it can map back to the corresponding DSL snippet.

### Provenance across transformations

When a model is transformed or merged, provenance can record multiple input sources. Do not assume a post-transformation node always has a single source span.

## 28. Example of canonicalizing a DSL document

Suppose two JSON documents have different field orders and whitespace:

~~~json
{
  "name": "OrderReview",
  "kind": "workflow",
  "id": "wf-17",
  "steps": ["validate", "approve"]
}
~~~

~~~json
{"steps":["validate","approve"],"id":"wf-17","kind":"workflow","name":"OrderReview"}
~~~

If the schema defines object field order as insignificant and `steps` as an ordered sequence, a canonicalizer can produce the same byte representation by:

1. Parsing both documents into a data model.
2. Validating fields and types.
3. Preserving the order of `steps`.
4. Sorting object fields per the canonical profile.
5. Normalizing string escaping and numeric representation.
6. Serializing per the defined encoding and whitespace.

The canonical result can be:

~~~json
{"id":"wf-17","kind":"workflow","name":"OrderReview","steps":["validate","approve"]}
~~~

This example is illustrative only. For hashing or signing, select an exact canonical JSON specification/profile and comply with it completely rather than relying on this simplified example.

## 29. Java example: separating the model from the serializer

A maintainable design uses an intermediate model independent of any specific JSON/XML library.

~~~java
record WorkflowModel(
    String id,
    String name,
    String languageVersion,
    List<WorkflowStep> steps
) {}

sealed interface WorkflowStep
    permits ActionStep, ConditionStep {}

record ActionStep(
    String id,
    String actionRef
) implements WorkflowStep {}

record ConditionStep(
    String id,
    Expression condition,
    List<WorkflowStep> thenSteps,
    List<WorkflowStep> elseSteps
) implements WorkflowStep {}
~~~

A serializer can convert `WorkflowModel` to JSON or another format. An interchange parser reconstructs the same model. The compiler does not need to depend on JSON library classes.

### Pseudocode canonical serializer

~~~text
serializeCanonical(model):
    validateModel(model)
    normalized = canonicalize(model)
    ordered = orderFieldsAndUnorderedCollections(normalized)
    encoded = encodeWithCanonicalProfile(ordered)
    return encoded
~~~

`canonicalize` must apply published rules. `orderFieldsAndUnorderedCollections` only sorts structures defined as unordered. `encodeWithCanonicalProfile` determines encoding, escaping, number formatting, and whitespace.

### Do not serialize arbitrary runtime objects directly

Runtime classes may hold caches, proxies, service handles, threads, callbacks, or internal state that do not belong to the DSL model. Convert to a DTO or canonical model before serializing. This reduces implementation coupling and avoids inadvertently writing data that should not be exchanged.

## 30. Testing canonical representations

A format is only trustworthy when its parser, serializer, and canonicalizer can be tested independently and across implementations.

### Round-trip tests

Verify:

~~~text
model1 = parseCanonical(bytes)
bytes2 = serializeCanonical(model1)
model2 = parseCanonical(bytes2)

assert semanticEqual(model1, model2)
assert bytes2 == serializeCanonical(model2)
~~~

The final condition verifies the stability of canonical serialization after the initial normalization.

### Golden file tests

Store canonical documents as fixtures. When the serializer changes, compare byte outputs to detect unintended changes. If a change is intentional, update the format version or fixture along with the rationale.

### Cross-implementation tests

Serialize with implementation A, parse with B, re-serialize with B, and compare the semantic model or canonical bytes per the contract. This catches discrepancies across programming languages and parser libraries.

### Property-based tests

Generate random valid models, serialize, parse, and compare. Cover deeply nested structures, graphs with references, empty collections, boundary decimals, Unicode, and extension fields.

### Fuzzing

Fuzz the parser with malformed byte sequences or documents. The parser must reject safely without hanging, consuming unbounded resources, or executing unintended content.

### Compatibility tests

Verify reading documents from older versions, handling new fields, new enum values, unknown extensions, and migrations. Test downgrades as well if supported by the system.

## 31. Diff and merge on canonical representations

Canonical representation can reduce noise when comparing documents, yet text diffs still do not necessarily reflect semantic relationships accurately.

### Text diff

Text diff compares line by line or byte by byte. Stable canonical output makes diffs easier to read because serializers do not vary formatting arbitrarily.

### Structural diff

Structural diff compares nodes by ID, kind, and attributes. It can recognize a renamed node, an added edge, or an updated field rather than treating an entire object as a block of text.

### Semantic diff

Semantic diff identifies whether a change affects behavior. For example, reordering workflow steps can be a semantic change; changing a node color in the editor may just be display metadata.

### Merge conflicts

Two users may edit the same node or two mutually referencing elements concurrently. A merge engine needs stable IDs, conflict resolution rules, and a post-merge semantic validation step. Do not simply concatenate two JSON files and treat the result as valid.

## 32. Canonical representations and durable persistence

Long-term storage requires attention to readability, durability, and migration.

### Atomic writes

When writing a document, prevent readers from seeing a partially written file. Write to a temporary file, flush per durability requirements, and then atomically rename if the storage supports it.

### Revisions and immutable snapshots

A document can be stored as immutable revisions. Each revision has an ID, parent revision, content hash, and metadata. This supports auditing, rollbacks, and comparisons.

### Indexing

A repository can index document IDs, element IDs, references, types, and versions for fast lookup. Indexes must be updated in the same transaction or have a mechanism to rebuild from canonical sources.

### Backup and restore

Backups must include payloads, schema/format versions, dependency manifests, and any keys or metadata needed to decrypt/verify. Restores must check integrity and compatibility before putting data into runtime.

### Retention

Not all caches, source maps, and provenance need to be retained for the same duration as canonical documents. Retention policies should match purpose and data sensitivity.

## 33. Choosing the canonical source of truth

A system may keep DSL source and canonical models side by side. Determine which is the source of truth.

### Source as source of truth

The canonical model is regenerated from source. This suits workflows where users edit DSL text and the semantic model is merely an analysis result.

### Model as source of truth

The canonical model is edited via an editor or API; DSL text can be generated for display or export. This suits graph editors, form-based DSLs, or model-driven systems.

### Bidirectional

If both source and model can be edited, synchronization rules, conflict detection, and round-trip fidelity are required. Do not let both become independent sources of truth without a revision or merge protocol.

### Derived artifacts

ASTs, IRs, bytecode, indexes, and caches are typically derived data reproducible from the source/model plus toolchain version. They should not be treated as canonical sources without a clear reason.

## 34. Common pitfalls

**Treating JSON/YAML as canonical by default.** Formats are only containers; schemas and canonicalization profiles determine stable interpretation.

**Using internal ASTs as interchange contracts.** Internal node classes may change with compiler releases and expose details unsuitable for external consumers.

**Failing to distinguish format version from language version.** Changing serialization structure and changing language semantics are two different things.

**Sorting all collections.** Ordering of workflows, statements, or arguments can carry meaning. Only sort collections specified as unordered.

**Ignoring missing/null/default.** These three states can differ, especially in patches and migrations.

**Normalizing numbers in ways that lose types or precision.** `Integer`, `Decimal`, scale, and negative zero can carry distinct semantics.

**Not using stable IDs.** Renaming or moving elements can break all name- or path-based references.

**Serializing graphs as recursive trees.** Reference cycles can cause infinite loops or object duplication. Use IDs and edges when representing graphs.

**Dropping unknown fields during round-trip.** Intermediate tools may strip extensions they do not understand.

**Signing non-canonicalized text.** Differences in whitespace, key order, or escaping can make signatures unstable.

**Confusing a valid signature with safe content.** Signatures do not replace schema validation, semantic validation, or authorization.

**Not limiting the parser.** Malicious documents can trigger deep nesting, alias expansion, or unintended external reference loading.

**Skipping interoperability testing.** A serializer working with a parser from the same library does not prove another implementation can read the same content.

## 35. Process for designing a canonical representation

A practical process can include:

1. **Define goals:** source round-trip, semantic interchange, hashing/signing, runtime artifacts, or multiple goals.
2. **Choose model layer:** CST, AST, semantic model, or graph model independent of the compiler.
3. **Define schema:** documents, nodes, fields, types, cardinality, references, and extensions.
4. **Choose encoding:** JSON, XML, YAML, binary, or canonical DSL text based on consumers and workload.
5. **Define canonicalization:** encoding, newlines, field order, collection order, numbers, strings, Unicode, null, and defaults.
6. **Design identity/references:** stable IDs, URIs, namespaces, local/external targets, and cycle handling.
7. **Define versioning:** format, language, model, compiler, and dependency versions.
8. **Design migrations:** version transitions, handling downgrades, and preserving legacy data.
9. **Specify round-trip:** semantic, lossless, or unknown-field preservation.
10. **Design integrity:** hashes, signatures, encryption, and trust boundaries if needed.
11. **Design storage/packaging:** manifests, revisions, dependency bundles, atomic writes, and indexes.
12. **Design safe parsers:** size/depth limits, entity/alias limits, external reference control, and safe deserialization.
13. **Build conformance suite:** round-trips, golden files, fuzzing, cross-implementation, and compatibility.
14. **Publish contracts:** schemas, canonicalization profiles, version policies, and canonical examples.

## 36. Checklist for a new DSL format

Before publishing a canonical representation, answer:

- Is the primary goal storage, exchange, editing, hashing/signing, or execution?
- Do consumers need a semantic model or lossless source text?
- Does the schema fully define fields, types, defaults, and cardinality?
- Is format version separated from language version?
- How are encoding, newlines, and Unicode normalization specified?
- How are numbers, timestamps, durations, nulls, and missing fields represented?
- Do field order and collection order carry semantics?
- Do identifiers have stable IDs? Within what scope are IDs unique?
- How are internal and external references represented and resolved?
- Can graph cycles occur?
- Are unknown fields and extensions preserved or rejected?
- Does round-trip require semantic or lossless fidelity?
- Under which profile are canonical bytes produced if hashing or signing is needed?
- Across which versions are migration and compatibility supported?
- Does the parser have limits and protections against malicious payloads?
- Are there conformance tests across multiple implementations?
- Are source maps/provenance included if consumers need diagnostics or auditing?
- Who owns the schema, extension namespaces, and standard change process?

## 37. Deliverables after specifying a canonical representation

A complete specification typically provides:

- **Canonical model:** public concepts, nodes, attributes, and relationships of the DSL.
- **Serialization schema:** fields, types, cardinality, defaults, nulls, and extensions.
- **Canonicalization profile:** encoding, Unicode, numbers, strings, ordering, and byte stability.
- **Identity/reference model:** stable IDs, URIs, namespaces, graph edges, and resolution rules.
- **Version policy:** format version, language version, compatibility, and migrations.
- **Round-trip contract:** semantic fidelity, lossless source fidelity, and unknown-field preservation.
- **Integrity/security model:** hashes, signatures, encryption, trust, parser limits, and safe deserialization.
- **Storage/interchange package:** envelopes, manifests, dependencies, revisions, and provenance.
- **Conformance suite:** golden files, round-trips, cross-implementation, fuzzing, and compatibility tests.
- **Governance:** schema owners, extension namespaces, deprecation, and version release procedures.

A canonical representation establishes a shared contract so DSL tools can store, exchange, and understand the same model. To make that contract durable, separate the semantic model from implementation details, define schemas and versions explicitly, maintain stable identity/references, and specify canonicalization accurately for values and ordering. If hashes or signatures are required, canonical bytes must be generated according to a deterministic profile; if editor round-trip is needed, retain trivia and source metadata as well. When safe parsers, controlled migrations, and conformance tests are applied across implementations, canonical representation becomes a reliable foundation for long-term persistence and cross-system interoperability.
