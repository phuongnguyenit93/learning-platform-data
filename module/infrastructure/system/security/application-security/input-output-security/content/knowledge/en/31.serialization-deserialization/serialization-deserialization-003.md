# Allowlist Types and Classes When Object Support Is Required

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, within the **Serialization and Deserialization** chapter. It focuses on restricting the data types and classes a deserializer is allowed to instantiate when a system must accept polymorphic objects. Object serialization may carry metadata specifying a concrete type; if the application trusts that metadata and allows arbitrary class instantiation, untrusted data can trigger constructors, setters, callbacks, or gadget chains in libraries present on the classpath.

The preferred solution is exchanging pure data under a fixed schema, without letting the payload decide which class to instantiate. If a feature genuinely requires polymorphism, use an application-defined discriminator and map it via an exact allowlist to known DTOs. Constrain the object graph, depth, element counts, and size; validate data after parsing; and never allow arbitrary type names, packages, or assemblies from the payload.

## 1. Why does type metadata increase risk?

A data format may carry a type discriminator, class name, or equivalent metadata so the deserializer knows which object to construct. While useful for systems supporting multiple variants of a contract, it opens a sensitive decision point: the payload can influence which object type gets instantiated.

Conceptual example:

~~~json
{
  "$type": "Some.Namespace.SpecialHandler, Some.Library",
  "name": "example",
  "enabled": true
}
~~~

If the framework interprets `$type` as a class name and instantiates it directly, a sender can attempt to request a type outside the intended business model. Certain classes execute behavior in constructors, setters, property getters, callbacks, or during object graph completion. Some libraries can even assemble chains of objects (gadget chains) whose dangerous behavior runs during deserialization.

The risk is not limited to application-authored classes. Third-party libraries may contain classes with side effects when created or when properties are assigned. If an application permits arbitrary type metadata, the entire set of loadable classes in the runtime becomes a potential attack surface.

Possible consequences include:

- Executing unintended behavior inside the application process.
- Reading/writing files or accessing resources available to the process.
- Making network calls, spawning processes, or triggering unexpected callbacks.
- Consuming excessive CPU, RAM, or creating oversized object graphs.
- Overwriting properties, altering state, or bypassing domain object invariants.
- Corrupting data written to databases or used in authorization decisions.

Not all deserializers share the same mechanisms or risk levels. Always inspect the exact framework, version, polymorphism configuration, and instantiable types.

## 2. Prefer fixed data schemas over arbitrary object graphs

If an API only needs to exchange data, use plain DTOs or records with defined fields. Avoid serializing domain objects, services, repositories, file handles, streams, exceptions, or complex runtime objects directly.

A well-designed DTO typically has:

- Simple data fields: strings, booleans, integers, decimals, dates, or lists of DTOs.
- No constructor side effects.
- No direct file opening, network calls, database queries, or command execution.
- No service references, delegates, callbacks, or runtime type handles.
- No client control over class or assembly names.
- Explicit schemas/versions and depth and size limits.

Data schema example:

~~~json
{
  "version": 1,
  "kind": "email-notice",
  "recipient": "user@example.test",
  "subject": "Notification",
  "body": "Notification content"
}
~~~

The `kind` field is a business discriminator defined by the API. The application maps `email-notice` to a concrete DTO; payloads cannot supply class names or package paths. This keeps type selection under server control.

Do not serialize entire ORM entities over APIs. Entities can contain lazy proxies, navigation properties, circular references, internal fields, or data outside the public contract. Dedicated DTOs keep both types and permitted fields under control.

## 3. An allowlist must be an exact list of types

A type/class allowlist is the specific set of types the application explicitly allows the deserializer to create. The list should be small, stable, and tied to a concrete use case.

A strong allowlist has the following properties:

- Lists exact types or defined discriminators; disallows wildcards.
- Includes only the DTOs required by the current protocol.
- Avoids broad packages/namespaces simply for configuration convenience.
- Does not allow every subclass of a base class unless every subclass has been reviewed.
- Disallows types from arbitrary assemblies/plugins.
- Has an owner and a review process when adding new types.
- Is tested to verify that every type outside the list is rejected.

Discriminator mapping example:

~~~ts
type Notice =
  | { kind: "email"; recipient: string; subject: string; body: string }
  | { kind: "sms"; phone: string; text: string };

function parseNotice(input: unknown): Notice {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_NOTICE");
  }

  const value = input as Record<string, unknown>;

  switch (value.kind) {
    case "email":
      return validateEmailNotice(value);
    case "sms":
      return validateSmsNotice(value);
    default:
      throw new Error("UNSUPPORTED_NOTICE_KIND");
  }
}
~~~

In this example, `kind` is never turned into a class name. Each branch constructs an object with a known structure and validates its fields separately. If polymorphic runtime objects are required, the mapping must still remain managed by the server.

Never use patterns like `Class.forName(payload.type)`, `Type.GetType(payload.type)`, dynamic module imports from payload names, or `eval` to choose classes. Those approaches hand type selection control to the sender.

## 4. Do not allowlist broad namespaces or packages

Allowlisting a large namespace can inadvertently permit classes added later without security review. The same occurs when configuring "all types in this assembly", "all subclasses of BaseMessage", or "all classes with the Serializable attribute".

Consider the risks:

- A new library introduces a gadget class into an already-trusted namespace.
- A new subclass is automatically registered via dependency injection or plugin discovery.
- An internal-only class becomes reachable by the framework during deserialization.
- A dependency upgrade changes constructor or setter behavior.
- A type added for another feature happens to fall within an existing allowlist scope.

Exact allowlists make changes to the class graph intentional. When adding a type, review the type's code, its dependencies, callbacks, setters, properties, serialization hooks, and behavior when constructed from untrusted data.

Do not treat a company namespace or signed assembly as proof that a type is safe. Code origin and class behavior are two separate questions.

## 5. Allow only data DTOs, never behavioral objects

An allowlisted type can still be dangerous if the class has side effects or excessive capabilities. An allowlist controls type selection; it is not a guarantee that every allowed class is safe.

Prefer data DTOs:

~~~csharp
public sealed class EmailNoticeDto
{
    public string? Recipient { get; init; }
    public string? Subject { get; init; }
    public string? Body { get; init; }
}
~~~

Do not use behavioral objects such as:

~~~csharp
public class ReportJob
{
    public string OutputPath { get; set; } = "";

    public void Execute()
    {
        // Open files, access databases, or spawn processes.
    }
}
~~~

If a deserializer directly instantiates behavioral objects from input, sender-controlled fields can influence subsequent actions. Instead, deserialize into a plain DTO, validate it, and invoke the service using a business command built from the verified fields.

Never invoke methods, event handlers, callbacks, or service operations simply because an object was deserialized. Converting a DTO into a domain command must be an explicit step after authorization and validation.

## 6. Constrain polymorphism with business discriminators

If a contract needs multiple object kinds, use a discriminator with a finite set of values, such as `kind`, `eventType`, or `messageType`. Each value maps to a known DTO.

Example:

| Discriminator | Allowed DTO | Required fields |
|---|---|---|
| `email` | `EmailNoticeDto` | recipient, subject, body |
| `sms` | `SmsNoticeDto` | phone, text |
| `push` | `PushNoticeDto` | deviceId, title, message |

Rules:

1. The discriminator must be a string/enum in the allowlist set.
2. Unknown types must be rejected; do not fall back to a generic type with broad capabilities.
3. Each DTO has its own schema and field limits.
4. Disallowed fields must be rejected or ignored per an explicit contract.
5. Do not use discriminators to choose assemblies, modules, namespaces, or arbitrary types.
6. Schema versions are handled separately; do not infer types from versions.

Do not let clients send a runtime type name and merely check whether it "ends with Dto" or belongs to a namespace. String checks like that do not prove a specific class is safe.

## 7. Java native serialization: filtering classes and object graphs

Java native serialization can reconstruct object graphs from a byte stream. For untrusted data, avoid native serialization whenever migration to JSON/schema or data-only formats is possible. If a legacy system must support it, filter classes and bound the graph before accepting objects.

`ObjectInputFilter` allows enforcing policies while reading an object graph. The policy should:

- Allow only exact required classes and minimal foundational types.
- Reject any class not on the list.
- Limit depth, reference count, stream size, and array length.
- Check array component types as well.
- Avoid broad package names whenever exact classes can be listed.
- Apply the filter to every read path, not just a single endpoint.

Illustrative class-allowlist filter example:

~~~java
ObjectInputFilter filter = info -> {
    if (info.depth() > 12) return ObjectInputFilter.Status.REJECTED;
    if (info.references() > 2000) return ObjectInputFilter.Status.REJECTED;
    if (info.streamBytes() > 1_000_000) return ObjectInputFilter.Status.REJECTED;
    if (info.arrayLength() >= 0 && info.arrayLength() > 10_000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();
    if (type == null) return ObjectInputFilter.Status.UNDECIDED;

    if (type == NoticeEnvelope.class
            || type == EmailNoticeData.class
            || type == String.class
            || type == Integer.class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};
~~~

This is a policy example that must be tailored to the actual graph. An object graph may require specific collection/array types; add types only after review. `UNDECIDED` should not be interpreted as unconditional allowance; how global and stream-level filters combine must be verified for the target JDK version.

Do not use `ObjectInputStream` on client-controlled byte streams if alternatives exist. Where compatibility must be kept, install the filter prior to calling `readObject`, and still perform DTO validation, authorization, and business invariant checks afterward.

## 8. .NET: avoid BinaryFormatter and control polymorphic types

`BinaryFormatter` is unsafe for untrusted data and is marked obsolete in modern .NET platforms. Do not re-enable it or work around warnings to process client payloads. Replace it with a schema-backed data format such as JSON, protobuf, or a safer serialization contract.

With `System.Text.Json`, polymorphism should declare allowed derived types directly in the model or via explicit configuration. Example:

~~~csharp
[JsonPolymorphic(TypeDiscriminatorPropertyName = "kind")]
[JsonDerivedType(typeof(EmailNoticeDto), "email")]
[JsonDerivedType(typeof(SmsNoticeDto), "sms")]
public abstract class NoticeDto
{
}
~~~

The `email` and `sms` discriminators map to two concrete types. Do not enable mechanisms accepting arbitrary CLR type names from payloads. Verify unknown-discriminator behavior against your version/configuration; the safe default is rejecting payloads with unsupported types.

For other libraries, check equivalent features. For example, Newtonsoft.Json has `TypeNameHandling`; do not enable broad type metadata processing for untrusted data. If type metadata is truly required, use an `ISerializationBinder` allowlisting exact types and disallowing arbitrary resolution by assembly-qualified name. Even with a binder, DTOs, validation, and resource limits remain mandatory.

## 9. Python and PHP: do not turn payloads into arbitrary objects

Python `pickle` can execute behavior during unpickling. Never unpickle data sent by clients or untrusted sources, even if signed by an improperly authenticated system. HMAC only helps when keys are protected and verified prior to unpickling; the design must still address replay, key rotation, and issuer trust. For APIs, prefer JSON and schema validation.

YAML also has different loaders. Use a safe loader that creates only basic types allowed by the library; do not use unsafe loaders capable of instantiating arbitrary objects or calling constructors for untrusted content. After parsing, validate the schema and limit depth/size.

PHP `unserialize` can trigger magic methods such as `__wakeup` or `__destruct` when objects are recreated or freed. Do not use it on client data. If a legacy system must use it, the `allowed_classes` option must restrict exact required classes; reject other classes and audit magic methods, autoloading, and dependencies. Migrating to JSON or a schema-based format remains preferable.

Do not allow a class merely because it is declared in the application. A class can perform I/O, invoke methods, or contain unexpected magic methods.

## 10. JSON polymorphism: discriminators are not class names

JSON itself describes only objects, arrays, and primitives. Polymorphism is typically layered on by frameworks using discriminators. Keep discriminators in the business domain rather than using runtime type names.

Valid payload example:

~~~json
{
  "schemaVersion": 1,
  "kind": "sms",
  "phone": "+84000000000",
  "text": "Notification"
}
~~~

The server maps `kind = sms` to the SMS DTO. If it receives `kind = admin-command`, an unknown `kind`, or out-of-schema type metadata fields, reject the request. Never look up classes via reflection using the value of `kind`.

Do not allow a DTO to carry fields like `type`, `class`, `assembly`, `module`, or `constructor` for runtime control unless they are benign, explicitly controlled business fields. Metadata-like field names are not inherently dangerous, but the framework must never interpret them as type instructions.

## 11. An allowlist does not replace field validation

Once a type is selected, every field remains untrusted input. An object of an allowlisted class can still contain:

- Strings exceeding length limits or containing abnormal encodings.
- Negative numbers, overflows, or out-of-range values.
- Unsupported enums.
- IDs belonging to another tenant or user.
- Invalid paths, URLs, or command parameters.
- Oversized collections or excessively nested objects.
- Fields incompatible with the schema version.

Validate against schemas and business rules after deserialization. For critical fields, check types strictly and build a fresh canonical object instead of retaining the parser's raw object graph.

Example:

~~~ts
function validateEmailNotice(value: Record<string, unknown>) {
  if (typeof value.recipient !== "string" || value.recipient.length > 254) {
    throw new Error("INVALID_RECIPIENT");
  }
  if (typeof value.subject !== "string" || value.subject.length > 160) {
    throw new Error("INVALID_SUBJECT");
  }
  if (typeof value.body !== "string" || value.body.length > 8000) {
    throw new Error("INVALID_BODY");
  }

  return {
    kind: "email" as const,
    recipient: validateEmailAddress(value.recipient),
    subject: value.subject,
    body: value.body
  };
}
~~~

This example illustrates shape and length validation only; `validateEmailAddress` must follow product rules. If a DTO contains `tenantId`, `ownerId`, or `role`, do not trust those values for authorization decisions. The server must obtain identity from the authenticated session and enforce authorization independently.

## 12. Limiting object graph size and complexity

A payload composed strictly of allowlisted classes can still cause denial of service. Nested collections, circular references, huge strings, or very long arrays can exhaust RAM/CPU during parsing, allocation, and validation.

Apply layered limits:

- Request byte limit before deserialization.
- Depth and object/reference count limits.
- Array length, collection item count, and string length limits.
- Total field/object count and JSON size limits.
- Timeouts for parsing and validation if supported by the runtime.
- Concurrency limits on simultaneous deserialization tasks.
- Streaming parsers where appropriate to avoid holding the entire payload in RAM.
- Reject circular structures if the schema permits only trees.

Do not check size only after the object graph has been built. By then, resources may already be exhausted. Prefer parsers/filters capable of enforcing limits while reading.

## 13. Schema versioning and backward compatibility

When payloads must persist across application versions, the schema version should be explicit data. Do not use assembly versions or runtime class names as contract versions.

Example:

~~~json
{
  "schemaVersion": 2,
  "kind": "email",
  "recipient": "user@example.test",
  "subject": "Hello",
  "body": "Message"
}
~~~

Versioning rules:

- Each version has a specific schema and list of permitted types/discriminators.
- Do not implicitly accept new fields just because the deserializer ignores unknown properties.
- Explicitly define whether unknown fields are rejected or ignored; for security-sensitive contexts, prefer rejecting them.
- Migrations from older versions must be controlled code, not arbitrary instantiation of legacy types.
- Never downgrade incompatible payloads into a broad-privilege default type.
- Emit metrics on deprecated versions to plan retirement.

If the same discriminator changes meaning across versions, separate mappings by version. Avoid deserializing into the current class and assuming legacy payloads retain identical semantics.

## 14. Signatures, origin, and integrity

Digital signatures or HMACs can verify the issuer and detect payload tampering. However, signatures do not make an unsafe deserializer safe.

When using signed payloads:

1. Verify the signature/MAC over raw bytes or the canonical representation before deserializing.
2. Select algorithms and keys from trusted configuration, not from arbitrary payload metadata.
3. Manage key rotation, expiration, and replay protection.
4. Bound size and processing attempts before parsing.
5. Still enforce type allowlists, safe parsers, and schema validation.

Do not verify a signature by deserializing first and reading a signature field from the object, as deserialization code may already have executed. Likewise, never trust a payload solely because it arrives from an internal queue or cache; data may have been written by another producer or altered in storage.

## 15. Do not let type selection become authorization

An allowlist only defines which object types may be created. It does not verify that the sender is authorized to use the capability the object represents.

For instance, `kind = refund-request` may be a valid DTO, yet the current user may not be allowed to issue refunds. After deserialization and validation, the service must:

- Authenticate identity from a verified session/token.
- Check permissions on the resource and tenant.
- Check current state and business invariants.
- Apply CSRF or request integrity controls where appropriate.
- Audit sensitive actions.

Never let clients submit `AdminCommand`, `RoleChange`, or `FileAccessGrant` objects and treat class membership in an allowlist as sufficient. If privileged operations are needed, construct internal commands only after authorization succeeds.

## 16. Configuration and dependency review

Deserialization risk depends on runtime, framework, serializer, and dependency graph versions. Maintain an inventory covering:

- Serializer and version.
- Enabled polymorphism/type metadata features.
- Allowlisted types and justification for each.
- Dependencies containing deserializable classes.
- Applied filters/limits.
- Payload entry points: HTTP, queues, caches, files, databases, or inter-service calls.
- Owner and last review date.

When upgrading dependencies, review changes in constructors, setters, serialization hooks, type resolvers, and default behaviors. Do not allow plugin scanning to auto-register every class into a deserializer. Enable static analysis or code review rules flagging dangerous APIs such as Java `ObjectInputStream`, .NET `BinaryFormatter`, Python `pickle.loads`, PHP `unserialize`, and unsafe YAML loaders.

## 17. Testing type/class allowlists

Tests must demonstrate that valid types are accepted and all out-of-policy types are rejected before unintended behavior occurs.

| Test | Input | Expected result |
|---|---|---|
| Allowed type | Registered discriminator `email` | Instantiates the correct EmailNotice DTO and validates fields. |
| Unknown type | Unrecognized discriminator | Rejected with a stable schema error. |
| Runtime class name | Payload containing arbitrary class/assembly name | Does not resolve or instantiate types from payload. |
| Unlisted subclass | New class extending the base DTO | Rejected unless explicitly registered. |
| Extra fields | Internal control fields outside schema | Rejected or handled per explicit contract. |
| Deep object graph | Nested objects exceeding depth | Parser/filter rejects during reading. |
| Large collection | Arrays/references exceeding limits | Rejected before exhausting quota. |
| Side-effect class | Test DTO with constructor/callback | Never invoked if unlisted; valid DTOs have no side effects. |
| Old schema | Still-supported version | Runs defined migration and validates. |
| New schema | Unsupported version | Rejected cleanly without unsafe fallback. |
| Tampered payload | Invalid HMAC/signature | Rejected prior to deserialization when protocol uses signatures. |

Use safe test fixtures and never deploy dangerous gadget payloads into production environments. Test HTTP paths, queue consumers, background jobs, and file imports alike; the same serializer may be called from multiple entry points.

## 18. Common mistakes

- **Allowing all classes in a package:** new dependencies can unintentionally expand the allowlist.
- **Using payload class names with reflection:** hands runtime type selection to the sender.
- **Allowing all subclasses of a base class:** subclasses may introduce unexpected behaviors or fields.
- **Assuming a DTO allowlist is enough:** fields still require validation and authorization.
- **Deserializing into domain/service classes:** objects may have side effects or excessive permissions.
- **Enabling type metadata by default:** payloads may select types the API never intended to support.
- **Validating only after deserialization:** gadgets/constructors may already have executed before validation.
- **Checking size only after parsing:** the object graph has already consumed resources.
- **Using signatures as an allowlist substitute:** signed payloads can still be dangerous if a producer or key is misused.
- **Letting plugins auto-register types:** loses control over class graph changes.
- **Ignoring unknown discriminators:** can introduce unsafe fallback semantics.
- **Failing to audit dependencies on upgrades:** deserialization behavior may change.

## 19. Implementation checklist

- [ ] Prefer data-only formats and fixed schemas over native object deserialization.
- [ ] Where polymorphism is needed, use a business discriminator with a finite value set.
- [ ] Map discriminators to exact server-managed DTOs/classes.
- [ ] Never resolve classes, packages, modules, or assemblies from raw payloads.
- [ ] Never allowlist broad namespaces/packages or all subclasses.
- [ ] DTOs have no constructors, setters, callbacks, or hooks that cause side effects.
- [ ] Never deserialize directly into domain entities, services, repositories, streams, or exceptions.
- [ ] Configure type filters/binders before object graphs are constructed.
- [ ] Reject unknown types/discriminators; never fall back to broad-privilege types.
- [ ] Validate fields, schema versions, value ranges, and authorization after parsing.
- [ ] Limit request bytes, depth, references, array/collection lengths, and string lengths during reading.
- [ ] Process signed payloads only after verifying signatures/MACs prior to deserialization.
- [ ] Inspect every entry point: HTTP, queues, caches, file imports, and inter-service calls.
- [ ] Review dependencies, serializer configurations, and type graphs on upgrades.
- [ ] Include tests for unlisted types, subclasses, side effects, graph limits, and schema versions.

## 20. Conclusion

When polymorphic object support is unavoidable, type selection authority must remain with the application. Use business discriminators and reviewed exact type/class allowlists; never resolve class names or packages from payloads. Deserialize only into plain DTOs without side effects, then validate schemas, fields, permissions, and invariants before executing actions. Configure filters/binders to reject unlisted types and bound object graphs while reading. Signatures, schema versions, and parameter limits are complementary layers; they do not replace allowlists and data-only design.
