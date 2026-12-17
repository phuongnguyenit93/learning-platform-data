# Validate Polymorphic Types and Prevent Type Confusion

This lesson falls within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, in the **Serialization and Deserialization** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. These controls help prevent injection, XSS, unsafe file handling, and data leaks through logs, APIs, and shells.

Deserialization converts data from a representation such as JSON, XML, or a message format into objects inside an application. When data describes a specific type or an object belonging to one of several subtypes, the serializer may need to support **polymorphism**. If the application allows external data to arbitrarily decide which class gets instantiated, an attacker can trigger type confusion, invoke out-of-contract behavior, or introduce unexpected objects into downstream processing layers.

The safe principle is to **allow only a predefined set of subtypes declared by the application, use a stable and explicit discriminator, reject unrecognized types, and validate objects after deserialization**. Never use client-supplied class names, assembly names, or class paths to load and instantiate arbitrary types. Never treat parse success as proof that an object is valid or that the sender is authorized to use it.

## 1. What is polymorphic deserialization?

Polymorphism allows a base contract to represent multiple concrete types. For example, a payment API might accept a `PaymentRequest` with subtypes `CardPaymentRequest` and `BankTransferRequest`. Both share common fields such as an order ID, while each subtype carries its own specific data.

A JSON message can use a discriminator to indicate the subtype:

~~~json
{
  "type": "card",
  "orderId": "order-opaque-id",
  "tokenRef": "payment-token-reference"
}
~~~

The `type` value is a protocol label, not a class name to be loaded from the runtime. The application maps `"card"` to a subtype registered in code. If it receives `"unknown"`, `"System.SomeType"`, or a name outside the allowlist, deserialization must fail per policy.

Contract example:

~~~text
PaymentRequest
  ├── CardPaymentRequest
  └── BankTransferRequest
~~~

A secure design has the following characteristics:

- The base contract and subtypes are defined in trusted code.
- The discriminator is a stable enum/string value, not an arbitrary class name.
- Each discriminator maps to exactly one permitted subtype.
- Unknown discriminators, missing discriminators, or disallowed subtypes are rejected.
- Constructed objects are validated for fields, value ranges, and business invariants.

## 2. Type confusion and risks of trusting input-specified types

Type confusion occurs when an application interprets a value or object as a different type than expected by the contract, caller, or processing layer. With deserialization, risk escalates when payload metadata can directly control which class is instantiated.

Potential consequences include:

- **Unexpected type instantiation:** the runtime loads classes that the API never intended to support.
- **Gadget chains or side effects:** some classes execute behavior in constructors, setters, callbacks, or deserialization hooks; unsafe class combinations can cause unintended execution.
- **Validation bypass:** data is deserialized into a subtype with different validation rules or skips the intended validator.
- **Authorization confusion:** downstream layers believe an object belongs to a verified type while the payload caused it to become a different type.
- **Mass assignment:** properties outside the DTO are mapped onto objects with sensitive privileges or state.
- **Logic confusion:** a discriminator, role, or action field is interpreted differently across the gateway, service, and domain layers.
- **Denial of service:** deeply nested object graphs, complex references, or resource-heavy subtypes spike CPU/memory usage.

Not all polymorphic deserialization is inherently dangerous. The risk lies in overly broad type sets, input-controlled metadata without allowlists, or trusting instantiated objects without post-deserialization checks.

## 3. Discriminators are protocol labels, not class names

A discriminator should be a small, stable, business-meaningful label:

| Discriminator | Mapped subtype in the application |
|---|---|
| `card` | `CardPaymentRequest` |
| `bank_transfer` | `BankTransferRequest` |
| `refund` | `RefundRequest` |

Do not accept values such as:

- Fully qualified class or package names.
- Assembly-qualified type names or Python module names.
- File paths or library names.
- Arbitrary strings passed into `Class.forName`, reflection, `Type.GetType`, dynamic imports, or equivalent mechanisms.

Mappings should be declared statically in code or in an application-governed registry:

~~~js
const requestTypes = new Map([
  ["card", CardPaymentRequest],
  ["bank_transfer", BankTransferRequest]
]);

function createRequest(payload) {
  if (
    payload === null ||
    typeof payload !== "object" ||
    Array.isArray(payload) ||
    typeof payload.type !== "string"
  ) {
    throw new Error("Invalid request type");
  }

  const RequestType = requestTypes.get(payload.type);
  if (!RequestType) {
    throw new Error("Unsupported request type");
  }

  return validateRequest(new RequestType(payload));
}
~~~

This illustrates an allowlist; constructors should not accept arbitrary objects and assign all properties wholesale. In real applications, parse each known field, validate types and ranges, and construct objects via a controlled factory or mapper. Never use `Object.assign(instance, payload)` on objects with sensitive properties or setters.

## 4. Enable polymorphism only on contracts that need it

Do not enable global default typing or automatic subtype discovery just to support a single API. Configuration should be narrowly scoped:

- Only specific base types are permitted to be polymorphic.
- Only explicitly registered subtypes may be deserialized.
- Use logical name discriminators instead of class names.
- Unknown subtypes must be rejected; never fall back to broad types like `Object`, `Any`, or a base class if doing so weakens control.
- Avoid polymorphic deserialization for sessions, authorization claims, security configurations, or sensitive data unless clearly necessary.
- For long-lived stored data, version schemas and provide migrations instead of relying on internal class names.

If only a regular JSON object is needed, deserialize into a fixed DTO or neutral data structure and map to the domain model. Never enable polymorphism simply because the serializer supports it.

## 5. Safe example with System.Text.Json in .NET

In .NET 7 and later, `System.Text.Json` supports declaring allowed subtypes using attributes. Example:

~~~csharp
using System.Text.Json.Serialization;

[JsonPolymorphic(TypeDiscriminatorPropertyName = "type")]
[JsonDerivedType(typeof(CardPaymentRequest), "card")]
[JsonDerivedType(typeof(BankTransferRequest), "bank_transfer")]
public abstract class PaymentRequest
{
    public required string OrderId { get; init; }
}

public sealed class CardPaymentRequest : PaymentRequest
{
    public required string TokenReference { get; init; }
}

public sealed class BankTransferRequest : PaymentRequest
{
    public required string BankAccountReference { get; init; }
}
~~~

Deserializing against the base contract:

~~~csharp
var options = new JsonSerializerOptions
{
    UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow
};

PaymentRequest request =
    JsonSerializer.Deserialize<PaymentRequest>(json, options)
    ?? throw new JsonException("Missing payment request");
~~~

The `"card"` and `"bank_transfer"` discriminators are mapped explicitly. When an unrecognized discriminator arrives, the serializer rejects by default unless configured with fallback handling. Never add a fallback to a broad subtype just to accept every payload. `UnmappedMemberHandling.Disallow` enforces a closed schema when appropriate for the protocol; if forward-compatible extra fields are required, define an explicit versioning policy rather than ignoring fields arbitrarily.

After deserialization, still verify:

- Whether `OrderId` exists and belongs to the caller.
- Whether `TokenReference` or `BankAccountReference` has a valid format and usage permission.
- Whether the subtype is permitted in the current state and endpoint.
- Whether values lie within business ranges and resource limits.

Attribute polymorphism should be tested against the actual .NET version. Do not enable default typing or custom converters that dynamically load types from payloads. If a custom converter is used, it must enforce an equivalent allowlist mapping and reject invalid discriminators.

## 6. Safe example with Jackson in Java

With Jackson, use `JsonTypeInfo.Id.NAME` and an explicitly declared list of subtypes:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransferRequest.class, name = "bank_transfer")
})
public abstract class PaymentRequest {
    public String orderId;
}
~~~

Reading JSON against the base type:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);

PaymentRequest request =
    mapper.readValue(json, PaymentRequest.class);
~~~

Do not use `JsonTypeInfo.Id.CLASS` or `Id.MINIMAL_CLASS` on untrusted data because they tie metadata to runtime class names. Avoid enabling broad `activateDefaultTyping` for client-originated object graphs. If a legacy system strictly requires default typing, enforce a `PolymorphicTypeValidator` tightly restricting allowed packages/types, though migrating to logical-name discriminators and subtype allowlists is preferred.

Also audit mix-ins, modules, custom deserializers, and dependency annotations. A safe configuration on the primary DTO does not guarantee that every nested property or third-party library shares the same policy.

## 7. Python and serializers without built-in type allowlists

For JSON in Python, the straightforward approach is parsing into basic data types and mapping discriminators via a fixed registry:

~~~python
import json

def parse_payment_request(raw: str):
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Expected an object")

    kind = payload.get("type")
    if kind == "card":
        return parse_card_request(payload)
    if kind == "bank_transfer":
        return parse_bank_transfer_request(payload)

    raise ValueError("Unsupported request type")
~~~

Each `parse_*` function reads only defined fields, validates types, lengths, and ranges, and constructs the corresponding DTO. Never use `globals()`, `getattr(module, user_value)`, `importlib`, or `eval` to look up classes from payload strings.

In particular, never deserialize untrusted data with `pickle`. Pickle can invoke behavior during unpickling and is not a safe interchange format for data sent by clients or partners. Similarly, avoid YAML loaders capable of arbitrary object instantiation; use a safe loader and explicit schemas when YAML is needed.

Standard JSON parsers typically produce only dictionaries, lists, strings, numbers, booleans, and null. Mapping these structures into business classes should be a separate step with allowlists, validation, and authorization.

## 8. Validate the entire object graph, not just the root discriminator

An object valid at the root level can still contain nested objects or collections with disallowed types. Verify:

- Every nested polymorphic field.
- Which subtypes are accepted for elements inside lists/maps.
- Object graph depth, node counts, and element counts.
- Circular references or repeated structures if supported by the format and serializer.
- Extra fields and duplicate fields.
- Discriminator values appearing multiple times or in wrong positions.
- Object state after callbacks, setters, or custom converters.

Set request size limits before deserialization. Then enforce depth, element count, and string length limits matching the contract. If the serializer supports depth limits, configure them explicitly; limits at a reverse proxy or HTTP server do not replace object-graph limits.

Never allow a nested property to use `Object`, `object`, `Any`, or a generic catch-all type without justification. The broader the type, the harder it is to prove which subtypes can appear.

## 9. Validate schemas and invariants after deserialization

Deserialization only proves data can be converted into an object according to serializer rules. It does not prove the object satisfies the API contract or is valid in business logic.

Post-deserialization validation should check:

1. **Structure:** required fields, unrecognized fields, nullability, and nested shapes.
2. **Types:** strings, integers, decimals, booleans, enums, or concrete subtypes.
3. **Value ranges:** min/max, lengths, counts, formats, and precision.
4. **Relationships:** related fields must be consistent—for example, a `card` subtype must carry a token reference and reject a bank account reference.
5. **State:** whether the action is valid in the resource's current state.
6. **Authorization:** whether the caller has permission to perform the action on that specific object and resource.

Do not allow constructors or setters to perform side effects such as writing to databases, sending emails, making network calls, or altering permissions during deserialization. Construct plain data DTOs first; invoke service/domain actions only after validation and authorization succeed.

## 10. Do not deserialize directly into domain entities or privileged objects

Input DTOs should be separated from domain entities, ORM models, security principals, and internal configurations. Deserializing directly into objects containing fields such as `isAdmin`, `ownerId`, `status`, `balance`, or `permissions` allows clients to attempt setting properties the API never intended to expose.

Processing pattern:

~~~text
Untrusted JSON
    ↓
Parser + subtype allowlist
    ↓
Transport DTO
    ↓
Schema and business validation
    ↓
Authorization
    ↓
Explicit mapping
    ↓
Domain command/service
~~~

Map only the fields permitted by the endpoint. Values for `owner`, `actor`, `tenant`, or `role` must come from a trusted security context and be verified server-side, never taken from discriminators or payloads. A valid subtype does not mean the caller is authorized to execute the corresponding action.

## 11. Versioning and schema compatibility

Discriminators and subtypes are part of the external protocol; changing them can affect older clients, message queues, and stored data.

- Use stable labels decoupled from namespaces or class names.
- Version the contract when structure or semantics change significantly.
- Define clear behavior for old, new, or unknown discriminators.
- Reject unknown types by default; if compatibility is required, handle them through bounded version-specific adapters.
- Never automatically fall back from an unknown type to a default subtype if doing so alters meaning or privileges.
- When renaming internal classes, avoid changing discriminators if the protocol has not changed.
- Plan migrations for stored data before retiring old subtypes.

For message queues, a consumer may receive messages produced by a newer producer version. Provide dead-letter or quarantine queues for unsupported messages; never retry deserialization with a more permissive configuration. Log version metadata and reason codes, not raw payloads.

## 12. Testing type confusion and unknown subtypes

Tests must prove the serializer creates only allowlisted subtypes, rejects unknown types, and produces no side effects before validation completes.

Test matrix:

| Case | Expected result |
|---|---|
| Valid discriminator `card` | Instantiates `CardPaymentRequest` properly |
| Valid discriminator `bank_transfer` | Instantiates `BankTransferRequest` properly |
| Unrecognized discriminator | Rejected; no fallback to broad type |
| Missing discriminator when required | Rejected |
| Payload containing class/assembly/module name | Does not load or instantiate class from string |
| Valid subtype missing required field | Rejected by schema validation |
| Valid subtype with wrong field type/out-of-range value | Rejected by validation |
| Nested object with unknown discriminator | Entire message rejected |
| Client-sent privilege fields like `isAdmin` or `ownerId` | Ignored or rejected per schema; authority derived server-side |
| Disallowed extra fields | Rejected if contract uses a closed schema |
| Overly deep or large object graph | Rejected by limits prior to resource exhaustion |
| Custom converter or subtype registry change | Regression tests confirm allowlist remains intact |
| Message newer than consumer version | Rejected/quarantined per protocol; broad deserialization not enabled |
| Validation/authorization failure | Zero side effects or data writes |

Property-based testing or fuzzing can target discriminators, nested structures, and boundary data types. Run tests in isolated environments with harmless fixtures; never deploy dangerous gadget payloads or classes to production. Observe deserialization results, instantiated object types, logs, responses, and side effects.

## 13. Common mistakes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Enabling default typing across the entire object graph | Input can choose unexpected runtime classes | Enable polymorphism only on required base types with subtype allowlists |
| Using class names as discriminators | Couples protocol to runtime and can trigger arbitrary class loading | Use stable logical labels such as `card` |
| Letting unknown types fall back to `Object`/`Any` | Breaks contract and misleads downstream layers | Reject or quarantine |
| Checking only the root discriminator | Nested objects can still contain disallowed subtypes | Enforce allowlists at every polymorphic boundary |
| Deserializing directly into ORM/domain entities | Risks mass assignment or side effects | Use DTOs and explicit mapping |
| Assuming parse success means valid | Serializers do not verify full business invariants | Run schema, business validation, and authorization after deserialization |
| Using pickle for untrusted input | Unpickling can execute behavior | Use JSON or safe data protocols with explicit mapping |
| Ignoring unknown fields without a policy | Hides contract drift and integration bugs | Use closed schemas or intentional versioning |
| Logging full payloads on error | Can expose PII, tokens, and sensitive data | Log type label, version, reason code, and correlation ID |

## 14. Review checklist

- [ ] Clearly identify which endpoints/messages genuinely require polymorphic deserialization.
- [ ] Base contracts and subtypes are declared in code or a trusted registry.
- [ ] Discriminators are stable logical labels, never class/module/assembly names.
- [ ] Unknown, missing, or invalid discriminators are rejected by default.
- [ ] Global default typing or type auto-discovery is disabled for untrusted data.
- [ ] Every nested polymorphic property has its own allowlist and schema.
- [ ] Size, depth, node count, collection, and processing-time limits are enforced.
- [ ] Objects deserialize into DTOs, never directly into domain entities or security principals.
- [ ] Structural, type, range, and business invariant validation runs prior to side effects.
- [ ] Authorization relies on server-side identity/session, never payload fields.
- [ ] Custom converters, mix-ins, modules, and dependencies do not unexpectedly expand the type set.
- [ ] Versioning and unknown-type handling have explicit contracts.
- [ ] Pickle or loaders capable of arbitrary object instantiation are not used on untrusted input.
- [ ] Logs/responses contain no raw payloads or sensitive exceptions.
- [ ] Regression tests cover unknown types, nested types, type confusion, and side effects.

## Conclusion

Polymorphic deserialization is safe only when the application strictly controls which subtypes may appear. Use logical discriminators and static allowlists; reject unknown types; avoid class names, assembly names, default typing, or input-driven class loading. Validate the full object graph, schemas, value ranges, and invariants after deserialization, and only then enforce authorization and execute side effects. Separate transport DTOs from domain entities, apply resource limits, and test valid subtypes, unknown subtypes, nested types, and privilege fields. Successful parsing is merely a representation conversion, not proof that the data or action is trusted.
