# Do Not Deserialize Arbitrary Untrusted Objects

## Objectives

Serialization converts data or state into a representation that can be stored or transmitted over a network. Deserialization reads that representation and reconstructs data inside the program. Some formats describe only simple data; some native formats can reconstruct object graphs, select classes, invoke object lifecycle hooks, or trigger library behavior during decoding.

If an application deserializes arbitrary objects from requests, message queues, file uploads, caches, or other services, input data can cause the runtime to instantiate unexpected types, execute logic during object restoration, or consume excessive CPU/memory. This is the risk of unsafe deserialization.

After this lesson, you will be able to:

- Distinguish data parsing from reconstructing behavioral object graphs.
- Explain gadget chains and why native object serialization expands the attack surface.
- Avoid deserializing untrusted data via arbitrary native mechanisms.
- Choose simple data formats with explicit schemas and DTOs.
- Enforce limits on types, size, depth, element counts, and processing resources.
- Plan migrations away from legacy formats and test trust boundaries.

## 1. Why deserializing arbitrary objects is dangerous

An object decoder can do far more than read strings, numbers, and lists. Depending on the runtime and format, it can:

- Reconstruct classes by name or type metadata embedded in the data.
- Build an object graph containing deeply nested objects and mutual references.
- Invoke special constructors, callbacks, hooks, or state-restoration methods.
- Assign private fields or internal state that normal application code does not expose.
- Trigger library logic when objects are restored, inspected, compared, converted to strings, or destroyed.

If a sender controls the object graph, they can attempt to combine classes available in the application or its dependencies to trigger unintended behavior. A collection of classes and methods that can be chained into a sequence of actions is called a *gadget chain*. Impact can include code execution, file access, network calls, state tampering, or denial of service, depending on the runtime, available classes, process privileges, and configuration.

An application does not need to contain a command-execution function inside its own deserializer for this risk to exist. Merely having a library on the classpath or in dependencies with hooks triggered during object restoration can create an exploitable surface.

**Principle:** external data must only be parsed into simple data structures, then validated and explicitly mapped to internal models. Never let input data decide which classes or behaviors are instantiated.

## 2. Distinguishing data parsing from object graph restoration

The two approaches differ fundamentally:

| Approach | Behavior | Risks to control |
| --- | --- | --- |
| Parse JSON into map/list/string/number/boolean/null | Produces simple data structures | Invalid schema, oversized/deep input, out-of-range values |
| Parse CSV into rows and cells | Produces tabular data | Large row/column counts, invalid types and content |
| Parse Protobuf against compiled schema | Reads fields per schema | Size, cardinality, unknown enums, parser resource exhaustion |
| Deserialize native object graph | Can restore classes, references, and hooks | Type confusion, gadget chains, side effects, and denial of service |
| Deserialize with polymorphic type metadata | Data may select subtypes/classes | Instantiating types outside an allowlist or types with dangerous behavior |

Simple data formats are usually easier to inspect, though not automatically safe. JSON can still contain deep objects, massive arrays, out-of-range numbers, or type metadata that a library maps to classes. Protobuf can still exhaust parser resources if size and repeated field counts are unbounded.

The key is constraining data to declarative forms and validating it before use. Avoid mechanisms where input can instruct the runtime to instantiate any accessible class.

## 3. Native formats to avoid for untrusted data

Many runtimes provide serialization mechanisms intended for internal objects or temporary storage between components under shared control. They should not be treated as safe interchange formats for data supplied by users or external systems.

| Technology/format | Primary risk | Remediation |
| --- | --- | --- |
| Java native serialization (`ObjectInputStream`) | Reconstructs object graphs and invokes hooks in classpath classes | Do not use for untrusted data; migrate to data-only formats and DTOs |
| .NET `BinaryFormatter` | Unsafe deserialization mechanism capable of triggering behavior from object graphs | Do not use; replace with schema-based, strictly typed data serializers |
| Python `pickle` | Unpickling can execute arbitrary behavior during restoration | Never unpickle data from users or untrusted sources |
| PHP `unserialize()` with objects | Can trigger magic methods and object injection | Avoid deserializing untrusted objects; use JSON or simple data formats |
| Ruby `Marshal.load` | Reconstructs native objects and can invoke hooks | Do not use for untrusted data; use data-only formats |
| Unsafe YAML loaders | May support tags/types and object construction depending on the loader | Use a safe loader, then validate schema and enforce resource limits |

A function name or format alone is not enough to conclude safety. Inspect the exact API, version, type-resolution options, hooks, and default behavior of the library in use. For legacy native formats, the safe choice is usually complete replacement rather than trying to find a configuration flag to turn it into a trusted interchange format.

## 4. Gadget chains and side effects during deserialization

An object can contain logic that runs when it is created or restored. Conceptual examples include:

- A class that restores state and then performs a file read operation.
- A class that performs a lookup or service call when a property is accessed.
- A class that invokes a parser or expression engine on data stored inside the object.
- A class that converts itself to a string or checks equality by invoking complex logic.

If a deserializer allows input to select or combine such classes, an object graph can chain multiple behaviors together. This is why a dependency seemingly unrelated to uploads or APIs can still impact deserialization security.

The risk depends on:

1. Which classes are present in the runtime and dependencies.
2. Whether the deserializer lets input choose types.
3. Which hooks are invoked during object restoration.
4. Filesystem, network, and database permissions of the process.
5. Whether the runtime and libraries are patched.

Do not attempt to assess safety solely by searching for known "dangerous" classes. New dependencies can introduce new gadgets. Reducing the surface by avoiding arbitrary object deserialization and running processes with least privilege is far more effective than maintaining a blocklist of dangerous classes.

## 5. Designing data-only formats and explicit schemas

For APIs, message queues, or file exchanges, prefer formats that describe data only. For example, JSON can represent objects using fixed fields, arrays, strings, numbers, booleans, and null.

A schema-defined message:

```json
{
  "message_type": "invoice.created",
  "schema_version": 1,
  "invoice_id": "inv_2048",
  "customer_id": "cus_123",
  "amount_minor": 125050,
  "currency": "VND",
  "created_at": "2026-12-12T12:37:00Z"
}
```

The schema should specify:

- Required/optional fields and unknown-field policy.
- Data types, enums, patterns, lengths, and min/max ranges.
- Maximum array/object cardinality and nesting depth.
- Representation rules for currency, timestamps, IDs, and binary data.
- Versions and compatibility rules when producers change.
- Which fields are permitted to affect business actions.

Do not add type metadata allowing payloads to send class names and instruct a library to instantiate arbitrary subtypes. If polymorphism is a business requirement, use an application-defined enum discriminator mapped to specific DTOs via fixed code.

## 6. Parse JSON into untrusted data, then validate

An insecure design pattern is parsing JSON and automatically mapping all type metadata into internal classes or entities. A better approach is parsing into simple data structures, validating them, and constructing DTOs by explicitly selecting fields.

TypeScript pseudocode example:

```typescript
type CreateInvoiceInput = {
  invoiceId: string;
  customerId: string;
  amountMinor: number;
  currency: "VND" | "USD";
};

function parseCreateInvoice(rawBody: string): CreateInvoiceInput {
  const value: unknown = JSON.parse(rawBody);

  if (!isPlainRecord(value)) {
    throw new ValidationError("Expected an object");
  }

  const invoiceId = requireString(value.invoice_id, 1, 64);
  const customerId = requireString(value.customer_id, 1, 64);
  const amountMinor = requireSafeInteger(value.amount_minor, 0, MAX_AMOUNT);
  const currency = requireEnum(value.currency, ["VND", "USD"] as const);

  return { invoiceId, customerId, amountMinor, currency };
}
```

The functions `isPlainRecord`, `requireString`, `requireSafeInteger`, and `requireEnum` represent schema validators. In a real implementation, define how extra fields, `null`, objects with special prototypes, out-of-range numbers, and parse errors are handled. Do not use the raw parse result directly as an entity with domain privileges or behaviors.

Even once a DTO is valid, authorization and business invariants must still be verified. Schema validation does not prove the sender has permission to create an invoice for that `customer_id`.

## 7. Polymorphic deserialization and type metadata

Some serializers support polymorphic deserialization so a base field can restore multiple subtypes. Mechanisms may use class names, assemblies, packages, type IDs, or equivalent metadata in the payload.

If a payload freely chooses types, the sender can request instantiation of classes outside the endpoint's design. Risk increases when the runtime has many dependencies and classes with hooks or side effects.

If polymorphism is truly necessary:

- Use a stable enum discriminator such as `"kind": "card_payment"` instead of a runtime class name.
- Map each discriminator to a specific DTO using a fixed lookup table.
- Reject unknown discriminators; never fall back to an arbitrary class.
- Disable auto type resolution or default typing for untrusted input.
- Do not allow payloads to specify assembly, namespace, module, or class names.
- Validate each subtype's schema independently.
- Convert DTOs to domain objects only after verifying permissions and invariants.

Example:

```typescript
switch (message.kind) {
  case "card_payment":
    return parseCardPaymentDto(message);
  case "bank_transfer":
    return parseBankTransferDto(message);
  default:
    throw new ValidationError("Unsupported message kind");
}
```

The subtype list is determined by application code. Never execute `import(message.className)`, reflection, or class lookups using strings received from the payload.

## 8. YAML, XML, and parsers with extensible features

### 8.1. YAML safe loaders

YAML supports tags and complex structural representations. Some loaders support creating objects or calling constructors via tags. For untrusted data, use a safe load mode that produces only basic library-supported data types; do not enable arbitrary object construction.

A safe loader still does not replace schema validation. Enforce limits on size, depth, alias/anchor expansion, node counts, and scalar types. A syntactically valid YAML document can still contain invalid business data or cause resource exhaustion.

### 8.2. XML parsers

If an API or file uses XML, configure the parser to disable DTDs and external entity resolution when not needed. External entities can cause the parser to access local files or network resources; this is an XXE risk at the XML parsing layer, related to untrusted input handling though distinct from native object deserialization.

In addition to entity configuration, enforce size, depth, node count, and parse-time limits. Do not use XML decoders that can automatically instantiate arbitrary objects from type metadata when the source is untrusted.

## 9. Resource limits during deserialization

Even data-only formats can cause denial of service if a parser must process oversized data or pathological structures. Enforce limits before and during parsing:

| Resource | Control |
| --- | --- |
| Input size | Cap bytes before parsing; do not check string length only after reading the entire payload |
| Nesting depth | Limit object/array depth |
| Node/field count | Limit total elements and fields |
| Array cardinality | Cap elements per list |
| String length | Cap byte and character counts per schema |
| Binary payload | Limit size after Base64 decoding or decompression |
| Object references | Avoid unnecessary graphs with references/cycles; enforce parser limits |
| CPU/time | Enforce timeouts or processing budgets; run complex parsers in bounded workers |
| Memory | Constrain process/container memory and avoid repeated copies |
| Compression | Cap both compressed bytes and decompressed bytes to prevent compression bombs |

Do not rely solely on HTTP request limits. Message queues, file imports, cache entries, and data fetched from internal services also require dedicated limits.

## 10. Signatures and encryption do not replace deserialization safety

Some systems sign or encrypt payloads prior to storage/transmission. These mechanisms are helpful, but they do not automatically make native object deserialization safe.

- **Encryption** protects confidentiality under a key model; it does not necessarily verify permitted content or eliminate gadget behavior.
- **Signatures/MACs** can verify message integrity and origin if keys are managed properly; they do not prove the data is valid for business logic or free from replay.
- **TLS/mTLS** protects the transport channel and peer identity; a legitimate service may still send malformed data, be compromised, or forward untrusted input.
- **Authentication** identifies the sender; it does not replace schema validation, type allowlists, or action-specific authorization.

Even when a payload is signed, it must still be parsed using a safe format and checked for schema, freshness, audience/recipient, and permissions. Never deserialize arbitrary object graphs solely because a signature is valid.

## 11. Runtime examples and alternatives

### 11.1. Java

Avoid using `ObjectInputStream` to read data controlled by clients, queues, or other services. Java native serialization can reconstruct object graphs and trigger class hooks. Prefer JSON/Protobuf with explicit DTOs and schemas.

If a legacy flow must be maintained during migration, use `ObjectInputFilter` to constrain allowed classes, depth, reference count, stream size, and array length via a very narrow allowlist. A filter is a defense-in-depth layer, not a justification to expose endpoints deserializing arbitrary native objects. Isolate the legacy flow, drop process privileges, and plan its removal.

### 11.2. .NET

Do not use `BinaryFormatter` for untrusted data. It is an unsafe mechanism and has been marked obsolete; in modern .NET runtimes, the API may be disabled or throw exceptions depending on version/configuration. Do not attempt to re-enable it for external data.

Choose data serializers like `System.Text.Json` with concrete DTOs. Disable or avoid unnecessary polymorphic type resolution; if subtypes are needed, use a discriminator and a fixed subtype list. Validate lengths, ranges, element counts, and business relationships after parsing.

### 11.3. Python

Do not call `pickle.loads()` or `pickle.load()` on data from requests, file uploads, queues, or untrusted services. Pickle can invoke callables during unpickling. Use JSON or another data-only format, parse into basic types, and validate the schema before constructing internal objects.

Do not treat data stored in a cache or database as automatically trusted enough to unpickle. If a cache can be written by multiple components or tampered with, the same principle applies.

### 11.4. PHP and Ruby

Avoid PHP `unserialize()` or Ruby `Marshal.load` on untrusted data because they can reconstruct objects and trigger magic methods/hooks. Prefer JSON and explicit mapping to arrays/DTOs or simple data structures.

In legacy PHP systems, class-restriction options such as `allowed_classes` can reduce some risk, but they do not replace eliminating native object deserialization at trust boundaries. Do not rely on it as an absolute guarantee.

## 12. Separating DTOs from domain objects and entities

DTOs (Data Transfer Objects) should be simple data structures used for exchange over APIs or messages. Domain objects and ORM entities may contain methods, invariants, lazy-loading, callbacks, or links to services. Never map untrusted payloads directly into these objects.

Recommended flow:

```text
Untrusted payload
        |
        v
Data-only parser
        |
        v
Schema validation + resource limits
        |
        v
Simple DTO, field allowlist
        |
        v
Authorization + business invariants
        |
        v
Create/update domain object via internal constructor/factory
        |
        v
Business execution
```

Internal constructors/factories accept only validated and controlled values. Never allow payloads to specify classes or invoke arbitrary domain methods. Sensitive fields such as `role`, `ownerId`, `tenantId`, `approved`, or `balance` must come from an authoritative security/business context, not directly from an external DTO.

## 13. Migrating away from legacy formats

Some systems must continue reading data previously stored using native serialization. Migration requires planning because legacy data may contain object graphs or incompatible versions.

Reference procedure:

1. Inventory all data sources and code paths performing deserialization: HTTP, queues, caches, databases, files, sessions, and backups.
2. Identify producers, consumers, runtimes, libraries, versions, and execution privileges for each flow.
3. Stop accepting new native serialization data from clients or external services.
4. Build a new data-only format with explicit schemas/versions and DTOs.
5. Convert stored data using an isolated, least-privilege, resource-bounded job over verified data sources.
6. Validate converted data; reject or quarantine records failing schema checks.
7. Migrate producers/consumers incrementally and monitor compatibility errors.
8. Remove native deserialization code paths and unneeded dependencies.
9. Add regression tests preventing new APIs or jobs from reintroducing native deserialization.

Do not run a high-privilege legacy migration tool over unverified files. If legacy data must be read, process it in an isolated environment with restricted network access, minimal filesystem permissions, and no production secrets.

## 14. Testing deserialization

Testing must verify format, schema, type policies, and resource limits:

| Category | Test case | Expected result |
| --- | --- | --- |
| Format | Valid JSON/Protobuf payload | Parsed into data structures matching the schema |
| Native serialization | Client or queue input using a native object format | Rejected; native deserializer is never invoked |
| Type metadata | Payload containing unknown class/type name | Rejected; no class loaded from payload |
| Polymorphism | Discriminator not in enum | Rejected |
| Schema | Missing required field, wrong type, or unknown enum | Validation fails cleanly |
| Range | Negative numbers, overflow, NaN/infinity, or overly long strings | Rejected per contract |
| Depth | Deeply nested object/array | Parser stops within limit |
| Cardinality | Array or node count exceeding limit | Rejected before business processing |
| Binary/encoding | Oversized Base64 or compressed payload | Both raw and decoded/expanded data capped |
| YAML/XML | Unsafe tags, DTDs, or external entities | No arbitrary object creation; external entities disabled when unneeded |
| Resource exhaustion | Payload causing high CPU/memory usage | Timeouts/budgets and memory caps enforced |
| DTO mapping | Payload adds `role`, `tenantId`, or `approved` | Not automatically written to domain entity |
| Authorization | Valid DTO but caller lacks resource permission | Action denied |
| Migration | Legacy record with wrong version or invalid data | Quarantined or rejected; never run with broad production privileges |

Beyond unit tests, search the codebase to review all native deserialization, polymorphic typing, and input-driven object construction APIs. Test cache, queue, and file read paths as well, since these sources are often mistakenly assumed safe merely because they reside in internal infrastructure.

## 15. Implementation review checklist

- Is there native object deserialization at any trust boundary?
- Can payloads specify classes, assemblies, modules, packages, or subtypes?
- Can native object graphs be replaced with JSON/Protobuf or a schema-backed data-only format?
- Does the parser produce simple data types prior to schema validation?
- Are DTOs separated from domain objects, ORM entities, and behavioral classes?
- Are types/discriminators mapped using a fixed allowlist?
- Are size, depth, cardinality, string length, binary size, and parse time bounded?
- Do YAML loaders use safe mode, and do XML parsers disable DTDs/external entities when unneeded?
- Do signed payloads or data from internal services still undergo validation and authorization?
- Are runtimes, serializers, and parsers kept updated and configured per official documentation?
- Are filesystem, network, and database privileges of the process restricted?
- Do legacy flows have a migration and removal plan for native deserialization?
- Do tests cover schema violations, type metadata, resource exhaustion, and internal data sources?

Refusing to deserialize arbitrary untrusted objects directly reduces the surface for gadget chains and runtime side effects. Use data-only formats, explicit schemas/DTOs, type allowlists, and resource limits; then enforce authorization before constructing domain objects. Source identity, signatures, or internal storage location do not replace these controls.
