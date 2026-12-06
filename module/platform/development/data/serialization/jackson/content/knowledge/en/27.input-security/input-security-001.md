# Treat External JSON Data as Untrusted Input

JSON is a text format, but that does not mean JSON data received from a client, webhook, imported file, message broker, or partner system is safe. A payload can be syntactically valid yet intentionally cause the application to consume excessive memory or CPU, instantiate unexpected objects, overwrite server-managed properties, or inject malicious data into logs and downstream systems.

Jackson parses JSON and maps tokens into Java objects. It does not authenticate the sender on its own, decide whether the user is authorized to perform an operation, or replace the application's security policy. You must deliberately configure the parser and mapper, limit resources at the ingress layer, use DTO allowlists, control polymorphic typing, validate data after binding, and handle payloads according to clear trust boundaries.

This lesson focuses on Jackson Databind/Core in Java applications. Examples use Jackson 2.x and the `com.fasterxml.jackson` package. Some parser limit APIs are available in newer Jackson 2.x versions; verify against the actual version in your project's dependency tree.

## 1. Valid JSON Does Not Mean Trusted Data

A parser can only confirm that data conforms to JSON syntax. The following example is valid JSON:

```json
{
  "username": "an",
  "role": "admin",
  "quantity": 999999,
  "note": "..."
}
```

However, that does not prove:

- The sender is allowed to choose `role` themselves.
- Such a large quantity is permitted by business rules.
- `username` belongs to the currently logged-in user.
- `note` does not contain malicious data when displayed or logged.
- The payload has a reasonable size and depth.
- The object type requested in the JSON is a type the application wants to instantiate.

A helpful perspective is to distinguish three questions:

| Question | Primary Responsible Component |
|---|---|
| Is the body valid JSON and within resource limits? | HTTP ingress, Jackson Core parser, and stream constraints configuration |
| Does the JSON map to the exact data types allowed by the API? | Jackson Databind, DTOs, subtype allowlist, and mapper configuration |
| Is the data authorized and valid in the current system state? | Authentication, authorization, Bean Validation, and domain/application service |

Do not collapse these three questions into a single notion of "Jackson parsed it successfully."

## 2. Identify Trust Boundaries

Treat data arriving from the following sources as untrusted until authenticated and validated:

- HTTP requests from browsers, mobile apps, or external clients.
- Webhooks and callbacks from partners.
- Messages from a queue/topic, even when the broker resides in an internal network.
- JSON files uploaded or fetched from object storage.
- Synchronized data from other systems.
- Cached or long-lived stored data created by older application versions.
- Payloads sent by another internal service that could itself have bugs or be compromised.

An internal network, a valid webhook signature, or TLS does not automatically make a payload conform to a schema or be valid for business logic. They authenticate the source or protect transport; the application still needs to validate the content.

Classifying data sources helps choose the right policy:

| Source | Checks Needed |
|---|---|
| Public API | Body size, token/type, field allowlist, authorization, constraints, and business rules |
| Webhook | Signature/timestamp against replay, schema version, payload limits, and idempotency |
| Message broker | Producer identity/ACL, schema version, retry/dead-letter policy, and record limits |
| File import | File size, encoding, record count, duplicate IDs, and error record quarantine |
| Internal service | Contract version, service identity, timeout/retry, and independent validation |

## 3. Do Not Let JSON Arbitrarily Decide Which Java Class Is Instantiated

An important risk in Jackson Databind is polymorphic deserialization. If a payload can specify the class to instantiate, the application could be led into instantiating a type outside the intended contract.

For example, JSON might contain class information:

```json
{
  "@class": "some.package.SomeType",
  "value": "..."
}
```

Do not enable broad default typing or use `JsonTypeInfo.Id.CLASS` for JSON from untrusted sources just to automatically deserialize an object graph. Under certain classpaths and configurations, allowing external data to control runtime types can open the path to gadget chains: a collection of existing classes that execute dangerous behavior during instantiation or binding.

JSON does not execute code on its own. Risk arises when the application allows type metadata to drive object creation and the chosen class has dangerous behavior or side effects.

### 3.1. Prefer Logical Type IDs with an Explicit Allowlist

If a property truly requires polymorphism, use `JsonTypeInfo.Id.NAME` and register the subtypes accepted by the use case:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferRequest.class, name = "bank_transfer")
})
public interface PaymentRequest {
}
```

A valid payload according to the allowlist:

```json
{
  "kind": "card",
  "last4": "4242"
}
```

Jackson only has mappings for the registered names. Type IDs are not Java class names, so package refactoring does not alter the wire contract.

If registering via a module, declare concrete `NamedType` entries:

```java
SimpleModule paymentTypes = new SimpleModule("payment-request-types");
paymentTypes.registerSubtypes(
        new NamedType(CardPaymentRequest.class, "card"),
        new NamedType(BankTransferRequest.class, "bank_transfer")
);

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(paymentTypes);
```

The base type still needs `@JsonTypeInfo` or an equivalent type resolver. Registering subtypes only defines the mapping from logical names to classes; it does not automatically enable polymorphic typing for every property.

### 3.2. Reject Unsupported Type IDs

Do not automatically fall back from an unrecognized type to an implementation with broad privileges. For example, `"kind": "admin_command"` must be rejected if that subtype is not in the API's allowlist.

Jackson provides `DeserializationFeature.FAIL_ON_INVALID_SUBTYPE`; keep the behavior of rejecting invalid type IDs. Do not disable this feature to hide errors or silently produce null for an unrecognized subtype.

If older payload versions must be supported, deliberately register type ID aliases or write an explicit version migration step. Do not use `defaultImpl` to turn any unknown type into a subtype with business meaning unless a clear policy is established.

### 3.3. Use `PolymorphicTypeValidator` Only When Default Typing Is Truly Needed

In a legacy system whose protocol forces default typing, Jackson requires a validator in modern default typing APIs. The validator must restrict allowed classes to the narrowest scope possible.

However, for external data, the safer choice is usually not enabling default typing and switching to logical type IDs with an explicit subtype list. `PolymorphicTypeValidator` does not automatically make an overly broad type metadata design safe; it is only one part of a subtype allowlist policy and must be reviewed against the actual classpath.

Avoid allow rules like "every class in the entire application package" if that package contains many types with side effects. Also do not use `Id.CLASS` merely because it is convenient when serializing internal object graphs.

## 4. Do Not Deserialize Directly into Arbitrary Classes or Overly Broad Models

An API should have a concrete target type:

```java
CreateOrderRequest request = mapper.readValue(
        json,
        CreateOrderRequest.class
);
```

Avoid receiving external data into overly general types such as:

- `Object` followed by using reflection to instantiate classes based on a field in the payload.
- `Class<?>` or a class name supplied by the client.
- An internal entity with many sensitive properties and administrative state.
- A model containing many unnecessary implementations/plugins for the endpoint.

For dynamic JSON, `JsonNode` or `Map<String, JsonNode>` can be suitable for holding data without instantiating arbitrary types. Even then, you still need to allowlist keys and check node types, sizes, and schemas before using the data.

Do not call `Class.forName()` based on a string provided by JSON. If a handler must be selected, map a validated logical code through a server-managed map:

```java
Map<String, Handler> handlers = Map.of(
        "create", createHandler,
        "cancel", cancelHandler
);

Handler handler = handlers.get(request.action());
if (handler == null) {
    throw new UnsupportedActionException(request.action());
}
```

## 5. Use DTO Allowlists to Prevent Mass Assignment

Mass assignment happens when the application binds JSON directly into an object that has more fields than the client is allowed to modify. For example, an entity:

```java
public class UserAccount {
    private Long id;
    private String username;
    private boolean admin;
    private boolean locked;
    private String passwordHash;
    private Instant createdAt;

    // getters and setters
}
```

If an endpoint deserializes directly into `UserAccount`, a client can send:

```json
{
  "username": "an",
  "admin": true,
  "locked": false,
  "passwordHash": "attacker-controlled-value"
}
```

Just because a field has a setter and Jackson can bind it does not mean the caller is authorized to update that field.

Create a DTO containing only the fields the client is allowed to send:

```java
public record UpdateProfileRequest(
        @NotBlank String displayName,
        @Email String email) {
}
```

The service explicitly updates the allowed properties:

```java
public UserProfile updateProfile(UserId actor, UserId target,
                                 UpdateProfileRequest request) {
    authorization.requireCanEditProfile(actor, target);

    UserAccount account = repository.findById(target)
            .orElseThrow(UserNotFoundException::new);

    account.setDisplayName(request.displayName());
    account.setEmail(request.email());

    return repository.save(account).toProfile();
}
```

`admin`, `locked`, `id`, `passwordHash`, and `createdAt` are not in the request DTO, so the client cannot update them through normal binding on this endpoint.

### 5.1. `READ_ONLY` and `WRITE_ONLY` Are Additional Layers of Defense

For shared models, `@JsonProperty(access = READ_ONLY)` can ignore client-sent values for server-managed properties; `WRITE_ONLY` allows receiving a value without serializing it back out. `@JsonIgnore` can exclude a property from normal binding.

These annotations are useful, but they do not replace DTOs and authorization. Another endpoint might use a different mapper or a different DTO; the service still needs to verify permissions before updating sensitive state.

### 5.2. Do Not Rely on `@JsonIgnoreProperties(ignoreUnknown = true)` as Mass Assignment Protection

`ignoreUnknown = true` only ignores fields that Jackson does not recognize. If an entity has an `admin` field and the client sends `admin`, that field is not unknown; Jackson can bind it.

To prevent mass assignment, remove the field from the request type or apply an explicit input allowlist. Ignoring unknown fields does not prevent clients from writing to existing fields.

## 6. Configure the Mapper Intentionally Toward Strictness

A mapper receiving external input should be configured to match the contract. For example:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(100)
                .maxStringLength(1_000_000)
                .maxNumberLength(1_000)
                .build())
        .build();

ObjectMapper mapper = new ObjectMapper(factory)
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

The numeric limits in the example are illustrative values, not recommendations to apply verbatim to every application. Choose thresholds based on valid request sizes, model depth, and business needs.

`FAIL_ON_UNKNOWN_PROPERTIES` helps detect typos and out-of-contract fields. If an API requires forward compatibility, you can use a tolerant `ObjectReader` for that specific endpoint, while clearly documenting which fields are accepted and testing the behavior.

`FAIL_ON_TRAILING_TOKENS` requires a single read to contain only one JSON value/document. If the protocol is NDJSON or a sequence of multiple root values, use a dedicated parser/reader sequence rather than enforcing single-document mode across the entire stream.

`FAIL_ON_NULL_FOR_PRIMITIVES` prevents cases where null is converted to a primitive default value. Use wrapper types and Bean Validation when you need to distinguish a missing field, null, and an actual value.

### 6.1. Do Not Rely on Mapper Defaults

A framework may configure `ObjectMapper` differently from a mapper created with `new ObjectMapper()`. Explicitly declare important features in application configuration and inspect the actual mapper used by HTTP converters or message consumers.

Do not mutate global configuration after the mapper has started being shared across multiple threads. Create separate `ObjectReader` or `ObjectWriter` instances for per-use-case differences.

## 7. Detect Duplicate Keys to Avoid Parser Disagreement

Payload:

```json
{
  "amount": 10,
  "amount": 100000
}
```

If a gateway, WAF, audit logger, and service handle duplicate keys differently, one component might inspect the first value while another uses the last value. This discrepancy can bypass validation or create an inaccurate audit trail.

Enable strict duplicate detection:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();
```

The parser throws an error when the same object has repeated field names. This is a structural check at the parser layer, before objects are bound.

If the system receives JSON through multiple different parsers, standardize the duplicate-key policy across the gateway and consumers. Do not let one layer silently apply "first wins" while another applies "last wins."

## 8. Limit Body Size at the HTTP or Ingress Layer

Parser constraints only take effect once Jackson begins reading. Before that, an HTTP server, reverse proxy, or framework may have already received and buffered the entire body.

Therefore, limits are needed across multiple layers:

- Reverse proxy/API gateway: limit request body bytes.
- HTTP server/framework: limit content read or buffered.
- Jackson Core: limit depth, string length, and number length.
- DTO/validation: limit element counts and business lengths.
- Streaming consumer: limit record count and batch size.

For instance, a 500 MB JSON file could contain a valid array with millions of elements. `maxStringLength` does not limit total array size or total object count. If an endpoint only accepts 5 MB files, reject them at ingress before parsing.

Do not read the entire body into a `String` or `byte[]` if the size can be large and lacks strict bounds. Use streams, while still limiting total bytes and record counts.

## 9. Limit Nesting Depth, Strings, and Numbers

Deeply nested JSON can increase parse cost, recursion during binding, or cause stack/memory pressure. Extremely long strings and numbers also consume resources and can trigger abnormal code paths.

In Jackson Core versions that support `StreamReadConstraints`:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
        .maxNestingDepth(80)
        .maxStringLength(256_000)
        .maxNumberLength(200)
        .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(constraints)
        .build();
```

Thresholds should be chosen from the largest valid data plus an appropriate margin. If a business field only holds a 32-character code, the DTO constraint `@Size(max = 32)` still needs to be applied after binding; parser string limits act as a general safeguard before validators run.

Parser constraints do not replace:

- Request body byte limits.
- Array/list size limits.
- Timeouts and rate limits.
- CPU/worker concurrency limits.
- Size limits on stored or forwarded data.

## 10. Limit Element Counts and Handle Large Collections

An array containing millions of elements can cause the application to allocate a massive number of objects even when each record is small. Bean Validation `@Size(max = ...)` only runs after Jackson has built the collection; it does not prevent allocation while parsing a huge list.

For endpoints expecting small lists, check the element count after binding:

```java
public record BulkUpdateRequest(
        @NotEmpty
        @Size(max = 500)
        List<@NotNull @Valid UpdateItemRequest> items) {
}
```

If a hard limit is required before instantiating the entire list, read in streaming mode using `JsonParser` and stop when the allowed record count is exceeded:

```java
try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new InvalidRequestShapeException("Expected an array");
    }

    int count = 0;
    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (++count > MAX_ITEMS) {
            throw new PayloadLimitException("Too many items");
        }

        UpdateItemRequest item = mapper.readValue(parser, UpdateItemRequest.class);
        process(item);
    }
}
```

This snippet illustrates streaming one item at a time; in a real implementation, handle end-of-input, trailing tokens, exceptions, and stream ownership according to the contract. `process()` also needs batch limits or backpressure so all items do not accumulate in memory.

## 11. Control Coercion and Token Types

Coercion can cause a JSON token of an unexpected type to still be converted into a Java value. For example, a numeric string might be converted to an integer depending on mapper configuration.

If an API requires `quantity` to be a JSON integer, reject strings:

```json
{"quantity":"3"}
```

With Jackson 2.12 and later, coercion can be configured per logical type:

```java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

Coercion APIs and defaults may vary by Jackson version and logical type. Test the actual tokens your API receives: strings, numbers, booleans, null, empty strings, and arrays/objects. Do not check only the Java result, because coercion can make two distinct payloads yield the same value.

For enums, avoid allowing ordinal numbers if the contract uses logical names. You can enable `FAIL_ON_NUMBERS_FOR_ENUMS` to reject mapping numbers to enum positions:

```java
mapper.enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS);
```

Enum names in JSON should be stable wire values or mapped via `@JsonValue`/custom serializer per the contract. Do not let clients send ordinals that depend on enum declaration order.

## 12. Handle Unknown Properties According to the Contract

Strict unknown-property handling helps catch out-of-schema fields:

```java
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

For example, a client sends `quanity` instead of `quantity`; strict binding catches the error rather than silently ignoring the typo.

However, some APIs require forward compatibility so newer clients can add fields that older servers can ignore. In that case, decide at the endpoint/DTO level:

- Strict: reject undefined fields.
- Tolerant: ignore unknown fields while still binding only into the defined DTO.
- Extension field: allow a dedicated area such as `metadata`, while applying limits on keys, depth, types, and sizes.

If tolerant input is needed, create a dedicated reader:

```java
ObjectReader tolerantReader = mapper.readerFor(PartnerEvent.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Do not disable strict mode globally without evaluating other endpoints. And remember that unknown-property handling does not prevent mass assignment into fields that already exist on the target class.

## 13. Check Trailing Tokens and Document Boundaries

An API expecting a single JSON document should reject trailing data after the root value:

```java
ObjectReader requestReader = mapper.readerFor(CreateOrderRequest.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

For example:

```text
{"quantity":1} {"admin":true}
```

If only the first object is read and the remainder is ignored, different components may interpret the request differently. For a single request body, clearly enforce a single document.

For NDJSON or a sequence of multiple root values, use a parser/reader sequence and protocol-level framing. Do not use a single-document reader and expect it to handle every record automatically.

## 14. Do Not Let Custom Deserializers Perform Side Effects

A custom deserializer should convert data into Java values. Avoid letting it:

- Write to a database or call a repository to mutate state.
- Send emails, make HTTP calls, or publish messages.
- Execute commands, download files, or open URLs from the payload.
- Instantiate plugins/classes by names supplied by JSON.
- Read filesystem files from paths supplied by JSON.
- Use payload values as SQL fragments or expressions.

Deserializers can be invoked again on retries, re-parsing, or in tests; they are not the transaction boundary of a use case. Side effects here make reading JSON unpredictable and can introduce vulnerabilities when payloads are replayed.

Example of what not to do:

```java
public Product deserialize(JsonParser parser,
                            DeserializationContext ctxt) throws IOException {
    String productCode = parser.getValueAsString();
    return productRepository.findByCode(productCode).orElseThrow();
}
```

Instead, deserialize into a code or DTO:

```java
public record CreateOrderRequest(String productCode, Integer quantity) {
}
```

Then the application service resolves the product, checks permissions, and validates state within the appropriate transaction.

A custom deserializer can still perform pure transformations such as parsing `Money`, normalizing formats, or constructing value objects with local invariants. Do not put external queries or actions inside the parsing phase.

## 15. Validate Data After Binding

After Jackson creates the DTO, continue validating:

```java
public record CreateUserRequest(
        @NotBlank
        @Size(max = 50)
        String username,

        @NotBlank
        @Email
        String email) {
}
```

After binding:

```java
CreateUserRequest request = mapper.readValue(json, CreateUserRequest.class);
Set<ConstraintViolation<CreateUserRequest>> violations =
        validator.validate(request);

if (!violations.isEmpty()) {
    throw new RequestValidationException(violations);
}
```

Bean Validation checks constraints on the object. It does not verify access permissions and does not confirm that referenced data exists. The application service still needs to check:

- Is the caller authorized to update the target?
- Does the ID belong to the current tenant?
- Does the entity's state permit the transition?
- Are the requested relationships valid?
- Does the data conflict with the current state?

## 16. Distinguish Authentication, Authorization, and Validation

Request protection steps do not substitute for one another:

- **Authentication:** determines who is sending the request.
- **Authorization:** determines which actions that principal is allowed to perform on which resources.
- **JSON parsing/binding:** converts the body into the data types defined by the API.
- **Validation:** checks values and data invariants.
- **Business rules:** checks whether the operation is valid in the current state.

Do not use client-sent fields such as `userId`, `ownerId`, `role`, or `isAdmin` as proof of identity or permissions. Obtain the actor from the authenticated security context, then enforce resource-level authorization in the service.

For example, a request might contain only:

```json
{
  "displayName": "An Nguyen"
}
```

The server obtains the user ID from the principal and determines the record to update itself. If the API needs to accept a `targetUserId`, the service must still verify that the caller has permission to act on that target.

## 17. Protect Sensitive Data When Logging

Untrusted payloads can contain passwords, tokens, personal data, control characters, or very long strings. Do not log the entire request body or DTO `toString()` by default.

Instead of logging the raw body, prefer:

- Correlation ID/request ID.
- Endpoint and operation type.
- Payload size.
- Categorized error code.
- Failing field name and JSON location if they do not contain secrets.
- Actor/tenant ID allowed to be logged by policy.
- A hash or fingerprint when correlation is needed without storing raw content.

If logging part of a payload is necessary for investigation, use an approved field allowlist and masking. Avoid logging Authorization headers, cookies, passwords, access tokens, refresh tokens, private keys, and secrets.

User-supplied newline/tab characters can forge multiple log lines or corrupt structured logs. Encode/sanitize values when logging. Do not pass raw JSON into a log format string without bounding size and characters.

## 18. Do Not Use JSON Strings Directly as HTML, SQL, or Shell Commands

Jackson guarantees JSON serialization according to JSON syntax. That does not make strings safe when placed into other contexts.

For example:

- JSON strings rendered in HTML still require HTML escaping or template framework auto-escaping.
- JSON values used in SQL must be passed via parameterized queries, not SQL string concatenation.
- JSON values used in shell commands must not be concatenated directly into command lines; use APIs that do not invoke a shell or pass arguments safely.
- URLs from JSON require scheme/host/allowlist validation before the server makes outbound requests.

These are injection flaws in the target context, not JSON parser bugs. Serializing a string into valid JSON does not protect systems that consume that string later.

## 19. Be Careful with URLs, Paths, and Filenames in JSON

If a payload contains fields like `callbackUrl`, `fileName`, `path`, or `imageUrl`, do not perform network/file operations simply because Jackson deserialized them successfully.

For URLs:

- Allow only necessary schemes, typically HTTPS for outbound fetches.
- Check hosts against an allowlist if the use case knows the allowed domains beforehand.
- Block loopback, link-local, private networks, and metadata addresses per SSRF policy.
- Handle redirects and DNS resolution carefully; re-validate the destination after redirects.
- Set timeouts, response size limits, and call rate limits.

For paths/filenames:

- Do not pass client-supplied paths directly to filesystem read/write calls.
- Normalize the path and ensure it stays within the permitted directory.
- Generate filenames server-side whenever possible.
- Restrict extensions, sizes, and content types per use case.

These checks belong in the service handling the action after deserialization, and should not be implicitly performed inside a setter or custom deserializer.

## 20. Be Careful with Deeply Nested Payloads and Large Object Graphs

A payload can contain huge arrays, deeply nested objects, or repeated references. Features like `@JsonIdentityInfo` help represent object graphs but do not automatically bound graph size or node count.

Define:

- Maximum nesting depth.
- Maximum total record/node count.
- Maximum size of each string/binary field.
- Number of map keys/array elements.
- Policy for duplicate IDs and unresolved references.
- Whether cycles are permitted.
- Maximum processing time and concurrency limits.

If a file contains millions of records, use a streaming parser/`MappingIterator` instead of deserializing everything into a `List`. Even with streaming, you still need total record limits, backpressure, and batch sizes; if the consumer accumulates every record, the memory benefit is lost.

## 21. Handle Unknown Fields and Extension Metadata Safely

Some protocols require extension fields:

```json
{
  "eventType": "order_created",
  "eventId": "EV-100",
  "metadata": {
    "source": "mobile",
    "region": "apac"
  }
}
```

You can define `metadata` as `Map<String, JsonNode>` instead of allowing arbitrary top-level fields:

```java
public record EventEnvelope(
        @NotBlank String eventType,
        @NotBlank String eventId,
        Map<String, JsonNode> metadata) {
}
```

Extension areas still require bounds:

- Maximum number of keys.
- Key and string value lengths.
- Accepted node types.
- Depth of nested objects/arrays.
- Forbidden or reserved key names.
- How data is forwarded downstream.

Do not turn `metadata` into a receptacle for arbitrary Java objects or commands. If downstream only needs a subset of keys, filter against an allowlist before forwarding.

## 22. Manage Schema Versions

Older payloads may differ from the current schema. Do not resolve every difference by disabling strict mode or accepting arbitrary coercion.

You can include an explicit version in an envelope:

```json
{
  "schemaVersion": 2,
  "eventType": "order_created",
  "payload": {
    "orderId": "ORD-100",
    "quantity": 2
  }
}
```

The application layer reads the version, selects the matching DTO/reader, and converts older payloads to the canonical internal model. Do not use a client-supplied version to select arbitrary classes; map versions through a fixed server-managed table.

If multiple versions must be supported:

```java
return switch (envelope.schemaVersion()) {
    case 1 -> migrateV1(readPayloadAsV1(envelope.payload()));
    case 2 -> readPayloadAsV2(envelope.payload());
    default -> throw new UnsupportedSchemaVersionException(
            envelope.schemaVersion());
};
```

Each version has an explicit schema and migration rules. Test representative payloads for each version, unsupported version payloads, and unknown fields according to the corresponding policy.

## 23. Do Not Reuse an ObjectMapper with Per-Request Configuration Changes

`ObjectMapper` is typically shared and reused across threads once configuration is complete. Do not toggle features, modify the subtype registry, or register mix-ins based on client data on each request.

Example of an unsafe design:

```java
// Do not do this in a request handler.
mapper.activateDefaultTyping(...);
mapper.addMixIn(ClientSuppliedType.class, ClientSuppliedMixin.class);
```

Instead:

- Configure mappers at startup.
- Use endpoint-specific DTOs/types.
- Use `ObjectReader` with specific features if a use case needs a different policy.
- Use separate mappers for integrations that have genuinely different contracts.
- Never let clients drive module or subtype registration.

## 24. Keep Jackson Updated and Manage Dependencies

Because Jackson processes input data, it must be kept up to date according to the organization's dependency policy. When a security advisory or patch is released:

1. Identify the actual versions of `jackson-core`, `jackson-databind`, `jackson-annotations`, and modules.
2. Inspect the dependency tree for transitive versions or multiple coexisting versions.
3. Upgrade to a supported patched version aligned with the project's BOM/platform.
4. Run JSON contract, subtype, custom serializer/deserializer, and integration tests.
5. Check accompanying Jackson modules to avoid version skew.
6. Monitor advisories from official sources and follow the organization's vulnerability management process.

Do not rely on a static "safe class" list from old articles. Polymorphic deserialization risk depends on version, classpath, configuration, and actual subtypes. Updating dependencies and narrowing type allowlists complement each other.

## 25. Security Testing for JSON Input

Beyond happy-path tests, add tests for abnormal cases:

| Category | Payload/Condition | Expected Outcome |
|---|---|---|
| Syntax | JSON missing braces or quotes | Parsing fails, service is not called |
| Trailing data | A root object followed by another root value | Rejected by single-document reader |
| Duplicate key | Same field name appears twice | Parser rejects if strict duplicate detection is enabled |
| Wrong type | Object sent for an integer property | Mapping fails |
| Coercion | Numeric string sent for a strict integer | Rejected per policy |
| Unknown field | Client sends a field outside the DTO | Rejected or ignored per published policy |
| Polymorphism | Type ID not in allowlist | Deserialization fails |
| Mass assignment | Client sends `admin`, `ownerId`, or server-managed state | Field is not bound or service rejects the update |
| Resource limit | Oversized body/string/number/nesting | Rejected before or during parsing per limits |
| Collection size | Array exceeds allowed element count | Processing stops without unbounded accumulation |
| Validation | Empty string, negative number, nested object violating constraints | Bean Validation fails |
| Business | ID does not belong to tenant or insufficient stock | Service rejects per rules |
| Logging | Payload contains secrets/newlines/long strings | Secrets not logged; logs bounded and sanitized |

### 25.1. Test That the Service Does Not Run When Parsing/Binding Fails

In controller integration tests, send malformed or mistyped JSON and verify the service is not invoked. For example with Mockito:

```java
mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"quantity\":{}}"))
    .andExpect(status().isBadRequest());

verifyNoInteractions(orderService);
```

This confirms binding errors are handled before the use case runs. For service tests, do not mock Jackson; test business rules directly.

### 25.2. Test Invalid Type IDs

```java
@Test
void rejectsUnregisteredPaymentSubtype() {
    String json = """
            {
              "kind": "arbitrary_class",
              "value": "payload"
            }
            """;

    assertThrows(JsonProcessingException.class,
            () -> mapper.readValue(json, PaymentRequest.class));
}
```

Tests must use the mapper configured with the proper subtype allowlist. Do not test only valid subtypes; prove that unregistered subtypes are rejected.

### 25.3. Fuzz and Property-Based Testing

For critical parser boundaries, consider adding fuzz/property-based tests generating random or malformed JSON inputs. The goal is to verify:

- The parser throws controlled exceptions instead of crashing the process.
- No stack overflow or memory blowup occurs within configured limits.
- Deserializers perform no side effects before a payload is valid.
- Repeated/boundary inputs do not produce invalid object graphs or bypass policies.

Fuzz tests do not replace schema and business rule tests. They complement them by discovering uncommon parser/mapper edge cases.

## 26. Handle Errors Without Leaking Data

Parse/mapping errors often include details about fields, tokens, or input fragments. Do not return raw exception messages to clients if they could contain secrets or sensitive data.

You can standardize responses:

```json
{
  "code": "INVALID_REQUEST_BODY",
  "message": "Request body is invalid",
  "correlationId": "req-7f3a"
}
```

Internal logs can record the exception class, field path, correlation ID, and payload size according to policy. If a payload is needed for investigation, store it in a quarantine area with strict access control and retention, after redacting sensitive data.

Never log raw bodies unconditionally simply because `JsonProcessingException` has a helpful message. Do not expose stack traces, SQL, file paths, or classpath details in public responses.

## 27. Checklist Before Accepting JSON from External Sources

- [ ] Request body has byte limits at the gateway/server.
- [ ] Parser has appropriate limits for nesting depth, string length, and number length.
- [ ] Duplicate keys are handled under a consistent policy.
- [ ] Single-document APIs check for trailing tokens.
- [ ] DTOs contain only fields the caller is permitted to send.
- [ ] Server-managed fields are protected from mass assignment.
- [ ] Coercion is controlled for critical types.
- [ ] Unknown-property policy is chosen per endpoint/schema version.
- [ ] Polymorphic typing uses logical IDs and an explicit subtype allowlist.
- [ ] Broad default typing and client-controlled class names are disabled for untrusted input.
- [ ] Custom deserializers make no network or database calls and cause no side effects.
- [ ] Bean Validation and domain authorization run after binding.
- [ ] Array/record counts and batch sizes are bounded.
- [ ] Logs do not contain secrets or uncontrolled raw payloads.
- [ ] Jackson dependencies are managed and updated per advisories.
- [ ] Tests cover malformed payloads, wrong types, unknown type IDs, oversized payloads, and forbidden fields.

## 28. Secure JSON Processing Pipeline

A practical pipeline can be structured as follows:

```text
External Source
      |
      v
Ingress controls
- source verification / authn
- body byte limits
- timeout / rate limit
      |
      v
Jackson Core
- strict duplicate detection
- nesting/string/number constraints
- single document or explicit sequence
      |
      v
Jackson Databind
- concrete DTO
- strict type/coercion policy
- subtype allowlist
- no arbitrary class names
      |
      v
Bean Validation
- required / size / range
- nested / cross-field constraints
      |
      v
Application / Domain
- authorization
- resolve IDs and state
- business invariants
- transaction / atomic update
      |
      v
Output / downstream
- output DTO allowlist
- redact logs
- encode for target context
```

Each step must have its own limits and failure handling. If parsing or binding fails, do not proceed to invoke the use case. If Bean Validation fails, perform no side effects. If business rules fail, return errors per contract and keep transactions consistent.

## 29. Common Mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Assuming valid JSON is safe | Skips authorization, schema, and resource limits | Validate layer by layer |
| Enabling broad default typing for requests | Lets payloads influence runtime classes instantiated | Use DTOs and `Id.NAME` subtype allowlists |
| Using `Id.CLASS` with public JSON | Couples payloads to class names and widens polymorphic attack surface | Use server-defined logical type IDs |
| Deserializing directly into entities | Mass assignment into server-managed fields | Request DTO allowlist |
| Disabling unknown properties globally | Hides typos and unintended schema drift | Dedicated readers/DTOs per contract |
| Relying on `@NotNull` to bound payloads | Constraints run after object creation | Bound body/parser before binding |
| Using only `@Size` on massive arrays | Collection is already allocated before validation | Stream or bound before materializing |
| Querying the database in a deserializer | N+1 queries, side effects, and unpredictable binding | Resolve in batches in the service |
| Logging entire JSON payloads | Leaks secrets, PII, and enables log injection | Allowlist/redact/sanitize |
| Using payload URLs/paths directly | SSRF or path traversal | Validate at the action layer with allowlists and bounds |
| Disabling invalid subtype errors | Unknown types ignored or turned into unexpected nulls | Keep fail-fast behavior and test unknown types |

## 30. Key Takeaways

External JSON data must be treated as untrusted input, even when arriving from internal networks or authenticated partners. Jackson only parses and binds according to its configuration; the application still remains responsible for controlling runtime types, allowed fields, sizes, depth, coercion, permissions, and business rules.

Prefer DTO allowlists and logical type IDs with explicitly registered subtypes. Avoid broad default typing and client-controlled class names. Limit body size at ingress and tokens in the parser; enable appropriate strict checks such as duplicate detection, trailing-token, and unknown-property policies; keep custom deserializers free of side effects; and validate objects and enforce authorization in the application layer. Finally, test malformed payloads and resource limits, and never emit secrets or uncontrolled raw payloads into logs.
