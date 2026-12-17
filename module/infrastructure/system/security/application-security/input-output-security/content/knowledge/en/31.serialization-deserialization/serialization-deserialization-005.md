# Validate After Deserialization Before Business Logic

Deserialization converts external data into structures the program can use: objects, arrays, strings, numbers, booleans, or library data types. This process only proves that the parser can read the representation according to a given format. It does not prove that the data matches the schema, falls within valid value ranges, aligns with business state, or is authorized for the action requested by the client.

Therefore, after deserialization, the application must validate both structure and data before passing them to business logic. Parse into a data transfer object (DTO) or plain data structure, check types, required fields, disallowed fields, lengths, element counts, enums, and cross-field relationships. Next, canonicalize values that require normalization, re-check invariants, and only then invoke the business service. Authorization remains a separate step: a valid payload does not prove the actor is permitted to perform the action.

Another critical boundary is that **the parser/deserializer must be safe before validation runs**. If the deserialization library can instantiate arbitrary classes, invoke constructors/hooks, load types from metadata, or resolve external entities, dangerous impact can occur during deserialization itself. Subsequent validation cannot undo side effects that have already happened. Prefer pure data formats and safely configured parsers; never use untrusted native object deserialization.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish parsing/deserialization, schema validation, semantic validation, and authorization.
- Design a pipeline in which data reaches business logic only after passing verification layers.
- Use DTO/schema allowlists instead of deserializing directly into domain entities.
- Validate types, shapes, required/optional fields, unknown fields, enums, and data limits.
- Handle duplicate keys, numeric precision, Unicode, timestamps, and nested data.
- Identify polymorphic deserialization, type metadata, gadget chains, and unsafe native formats.
- Limit size, depth, element counts, and parsing cost to prevent resource exhaustion.
- Test parsers, validators, business invariants, and authorization independently.

## 1. Deserialization does not equal validation

Suppose an API receives JSON to create a shipping request:

~~~json
{
  "recipient": "Nguyen An",
  "quantity": 2,
  "deliveryMode": "standard"
}
~~~

The parser can read this JSON into an object. Yet the object may still miss fields, contain wrong field types, hold out-of-range values, include sensitive fields the client must not set, or conflict with the order state.

| Stage | Question | Example |
|---|---|---|
| Parsing | Do the bytes/text follow format syntax? | JSON has valid braces and commas |
| Deserialization | What data structure is the representation converted into? | JSON object into object/array |
| Schema validation | Do structure and each field conform to the contract? | `quantity` is an integer within the allowed range |
| Canonicalization | Does the representation need normalization before comparison? | Identifiers normalized according to rules |
| Semantic validation | Do values satisfy business invariants? | End date is not earlier than start date |
| Authorization | Is the actor allowed to do this on that resource? | User may only edit documents in their own tenant |
| Business logic | Can the verified action be executed? | Create order and update inventory |

Stages may be implemented across multiple code layers, but boundaries must remain clear. Never invoke a business service with an object that has not passed schema and semantic validation.

### Example of a syntactically valid but invalid payload

~~~json
{
  "recipient": 42,
  "quantity": -900,
  "deliveryMode": "teleport",
  "isAdmin": true,
  "unitPrice": 0.01
}
~~~

This JSON is completely valid syntactically. However, `recipient` has the wrong type; `quantity` is out of range; `deliveryMode` is not in the enum; `isAdmin` and `unitPrice` may be fields the client is not allowed to set. If the application merely deserializes and maps the object onto an entity, the client can modify internal properties.

## 2. Safe pipeline before business logic

A typical processing flow includes these steps:

~~~text
HTTP bytes
   |
   v
Transport limits and media-type checks
   |
   v
Safe parser / data-only deserializer
   |
   v
Schema and type validation
   |
   v
Canonicalization of selected fields
   |
   v
Semantic and cross-field validation
   |
   v
Authentication + authorization
   |
   v
Business service
   |
   v
Persistence / external side effects
~~~

Some checks must occur before deserialization: body size limits, decompressed size limits, content-type verification, parser configuration, and depth limits if supported by the parser. After deserialization, validate the schema and data domains. Before side effects, verify business invariants and actor permissions.

Do not assume a middleware named `validate` is sufficient. Verify whether it runs before or after the parser, which fields it checks, whether any routes bypass it, and whether the business service can be reached via other paths.

### Handler pattern

~~~javascript
async function createOrderHandler(request, response) {
  const rawBody = await readBodyWithLimit(request, 64 * 1024);
  const parsed = parseJsonDataOnly(rawBody);

  const result = createOrderSchema.safeParse(parsed);

  if (!result.success) {
    return response.status(400).json({
      error: "invalid_request"
    });
  }

  const command = canonicalizeCreateOrder(result.data);
  validateOrderInvariants(command);

  const actor = await authenticateRequest(request);
  await authorizeCreateOrder(actor, command);

  const created = await orderService.create(actor, command);
  return response.status(201).json(toOrderResponse(created));
}
~~~

These helpers are conceptual pseudocode; use your framework's appropriate body-limiting, parsing, and schema-validation APIs. The core point is that the service receives only a verified command. Never pass the request object or raw parsed object directly into an entity.

## 3. Use DTO/schema allowlists

A DTO defines the data an operation is permitted to receive. The schema should describe fields explicitly rather than accepting every client property and forwarding it to the model.

Example using TypeScript and a schema validator:

~~~typescript
const createOrderSchema = z.object({
  recipient: z.string().min(1).max(120),
  quantity: z.number().int().min(1).max(20),
  deliveryMode: z.enum(["standard", "express"]),
  deliveryDate: z.string().datetime({ offset: true })
}).strict();

type CreateOrderCommand = z.infer<typeof createOrderSchema>;
~~~

In this example, strict mode rejects undeclared fields such as `isAdmin`, `unitPrice`, or `tenantId`. Another API might choose to strip unknown fields, but the choice must be explicit and consistent. For fields affecting permissions or state, rejecting unknown fields typically helps surface out-of-contract client payloads.

### Do not deserialize directly into domain entities

Avoid this pattern:

~~~java
// Risk: client data may map onto internal entity fields
Order order = objectMapper.readValue(body, Order.class);
orderRepository.save(order);
~~~

An entity may hold `ownerId`, `tenantId`, `status`, `approvalState`, `internalPrice`, or audit fields. Clients should not control those fields via payloads.

Use a dedicated request DTO:

~~~java
CreateOrderRequest request =
    objectMapper.readValue(body, CreateOrderRequest.class);

validateCreateOrderRequest(request);

Order order = new Order();
order.setRecipient(request.getRecipient());
order.setQuantity(request.getQuantity());
order.setDeliveryMode(request.getDeliveryMode());
order.setTenantId(authenticatedActor.getTenantId());
~~~

Explicit mapping makes it clear during code review which fields are client-supplied and which are server-determined. A DTO alone does not protect you if the deserializer can still instantiate dangerous types; parser configuration and type handling must still be controlled.

### Required, optional, and null fields

Distinguish three states:

- Missing field.
- Field with value `null`.
- Field with a correctly typed value.

For `PATCH`, a missing field may mean keep unchanged, whereas `null` may mean clear. For `POST`, required fields generally must be present and non-null. Define these semantics in the schema rather than letting each handler guess.

## 4. Validate types, shapes, and value ranges

Validation must inspect both overall structure and individual fields.

| Data type | Required checks |
|---|---|
| String | Type, length, character set, or purpose-specific format |
| Integer | Genuine integer, min/max, overflow, and business range |
| Decimal | Precision/scale, range, and currency rules |
| Boolean | Genuine boolean; do not coerce any non-empty string to true |
| Enum | Published values only |
| Array | Element types, maximum item count, duplicates if meaningful |
| Object | Allowed fields, required/optional, depth, and nested relationships |
| Date/time | Format, timezone/offset, range, and calendar rules |
| Identifier | Parse as UUID/ULID/schema ID, canonical form, and ownership check |

### Avoid arbitrary type coercion

For example, the string `"12abc"` should not be parsed into the number `12` simply because a numeric parser reads the prefix. The string `"false"` must not be interpreted as `true` merely because it is non-empty. A `null` value should not silently become zero or an empty string unless specified by the contract.

Use a parser with strict behavior and verify types prior to conversion. If an API intentionally accepts numeric strings, define a clear grammar and limits—for instance, accepting only ASCII digits with no decimal point or exponent.

### Numeric precision

JSON numbers are often converted into floating-point types in many runtimes. Integers exceeding the safe integer range can lose precision. Monetary amounts or long numeric identifiers must not be processed casually as floating point.

- Use smallest-unit integer representations for money where ranges permit.
- Use decimal types/libraries for exact decimal arithmetic.
- Use schema-validated strings for long identifiers or formatted numbers.
- Check finite, integer, min/max, and overflow before use.
- Never let `NaN` or `Infinity` enter business logic if a parser/framework can produce them from non-JSON formats.

## 5. Unknown fields and mass assignment

If a client sends extra fields not documented in the API, the application must have an explicit policy: reject or strip. Never automatically bind every field into an object model.

Payload example:

~~~json
{
  "displayName": "An",
  "role": "admin",
  "tenantId": "other-tenant",
  "approved": true
}
~~~

An endpoint allowing only `displayName` updates must not bind the entire object onto the user entity. Validate a narrow DTO and map specific fields:

~~~javascript
const updateProfileSchema = z.object({
  displayName: z.string().min(1).max(80)
}).strict();

const parsed = updateProfileSchema.safeParse(requestBody);

if (!parsed.success) {
  throw new InvalidRequestError();
}

await profileService.updateDisplayName(
  authenticatedActor,
  parsed.data.displayName
);
~~~

Never use object spread or mass assignment to copy input into entities:

~~~javascript
// Unsafe: applies client-sent fields onto the domain object
Object.assign(user, requestBody);
~~~

Even when a schema strips unknown fields, explicit mapping reduces risk as schemas evolve. Fields such as `role`, `tenant`, `owner`, `balance`, `price`, `permission`, and workflow state must be set by the server according to policy.

## 6. Canonicalization before comparison and policy checks

Two strings can represent the same value or appear identical while having different code points. If one layer checks before normalization while another uses the normalized value, policy enforcement can become inconsistent.

For example, Unicode supports precomposed characters or combining character sequences. Identifiers, usernames, or comparison keys require a predetermined canonicalization rule.

An appropriate pipeline:

1. Verify the input uses a supported type and encoding.
2. Apply canonicalization suitable for that field.
3. Re-check length, character set, and format on the canonical value.
4. Perform policy comparisons and uniqueness checks on the same canonical form.
5. Store a consistent representation, or retain both raw and canonical forms if business logic requires.

Do not apply the same normalization across every field. Never trim, lowercase, or Unicode-normalize passwords, bearer tokens, signatures, opaque identifiers, or byte-exact data. For domains/emails/usernames, define case, Unicode, and uniqueness rules per product standards.

### Example: normalizing a display name

~~~javascript
function canonicalizeDisplayName(value) {
  return value.normalize("NFC").trim();
}

const canonicalName = canonicalizeDisplayName(parsed.displayName);
validateDisplayName(canonicalName);
~~~

NFC is one option for certain Unicode text fields; it is not a default policy for every identifier. If a product allows leading/trailing spaces or needs to preserve exact user entry, store the raw value separately and canonicalize only the comparison field. Always define length limits measured in code points, graphemes, or whatever unit the API publishes.

## 7. Semantic validation and cross-field invariants

A schema can verify that each field is individually valid while their combination remains nonsensical.

Example:

~~~json
{
  "startDate": "2026-12-20T09:00:00+07:00",
  "endDate": "2026-12-19T09:00:00+07:00",
  "quantity": 4,
  "deliveryMode": "standard"
}
~~~

Each field has a valid type and format, yet `endDate` precedes `startDate`. Semantic validation verifies relationships:

~~~javascript
function validateReservation(command) {
  const start = Date.parse(command.startDate);
  const end = Date.parse(command.endDate);

  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
    throw new InvalidRequestError("invalid_date_range");
  }

  if (command.quantity > 4 && command.deliveryMode === "express") {
    throw new InvalidRequestError("unsupported_delivery_combination");
  }
}
~~~

In this example, combined rules are checked before invoking the service. Invariants depending on current database state, inventory, or permissions must be checked inside the service/transaction to avoid race conditions. Never check once in the handler and assume state cannot change.

### Distinguish validation from authorization

Validation answers "is this payload valid according to the contract?". Authorization answers "is this actor allowed to perform this action on this resource?". A properly formatted document ID can still belong to a different tenant. A `role` value within an enum still does not mean the client is permitted to assign itself that role.

## 8. Polymorphic deserialization and type metadata

Some serializers support polymorphism: payloads contain metadata selecting which class or subtype to construct. If a client can specify arbitrary class names, type IDs, or packages, the parser can instantiate unexpected objects.

Example of an insecure design pattern:

~~~json
{
  "type": "ArbitraryRuntimeClass",
  "data": {
    "value": "untrusted"
  }
}
~~~

Never let untrusted data choose class names, assemblies, packages, modules, or constructors. Some native deserializers can trigger constructors, setters, callbacks, hooks, or gadget chains while creating objects. Once side effects have executed, post-deserialization validation is too late.

If polymorphism is required, use a narrow discriminator and subtype allowlist:

~~~typescript
const eventSchema = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("document.created"),
    documentId: z.string().uuid()
  }).strict(),
  z.object({
    kind: z.literal("document.archived"),
    documentId: z.string().uuid(),
    reasonCode: z.enum(["expired", "requested"])
  }).strict()
]);
~~~

The discriminator selects solely among predefined shapes. Never use reflection or dynamic type loading from client-supplied strings. Subtypes must still pass semantic validation and authorization.

## 9. Choose safe formats and parsers

Prefer pure data formats such as JSON or explicitly schema-bound protocols, using maintained parsers configured for your threat model. Never deserialize native objects from untrusted sources if the format can instantiate classes or invoke code.

Risks to control:

| Format/mechanism | Risk to control |
|---|---|
| Java native serialization | Object graphs and gadget chains; avoid deserializing untrusted data |
| .NET BinaryFormatter and equivalents | Can instantiate types and trigger dangerous behavior; do not use on untrusted data |
| Python pickle | Can execute code on unpickling; never use on untrusted input |
| PHP object unserialize | Magic methods and object injection; avoid or strictly constrain types |
| XML | DTDs/external entities, entity expansion, and external resource resolution |
| YAML | Tags/type constructors can instantiate objects; use safe mode and pure data schemas |
| JSON | Type confusion, duplicate keys, large numbers, nested objects, and resource exhaustion |

Format names alone do not guarantee safety. Parser configuration, library version, extensions, type resolvers, and object mapping determine actual behavior.

### XML and external entities

If XML must be accepted, disable DTDs and external entity resolution when the feature does not need them. Prevent the parser from accessing local files or external URLs to resolve entities/schemas. Cap entity expansion, depth, and total size. Verify the actual parser and framework configuration; never rely solely on a flag copied from a documentation snippet.

### JSON duplicate keys

Some JSON parsers accept objects with duplicate keys and choose either the first or last value. Different systems may pick different values. When payloads are signed, policy checks, proxies, and backends must interpret the exact same representation. Prefer parsers that detect and reject duplicate keys; if the library lacks support, consider another parser or design protocols avoiding ambiguity.

## 10. Resource limits before and after deserialization

A syntactically valid payload can still exhaust CPU, memory, or connections. Limits belong at multiple layers:

- Cap request body bytes before parsing.
- Cap decompressed size, not only compressed bytes.
- Cap nesting depth and total node count if supported by the parser.
- Cap key count per object and element count per array.
- Cap string length and total field size.
- Cap polymorphic objects and reference counts in graphs.
- Enforce parse timeouts and concurrency limits.
- Reject payloads with unsupported types or encodings.

For example, body limits must be enforced while reading the stream rather than buffering the whole body into memory first:

~~~javascript
const rawBody = await readBodyWithLimit(request, MAX_BODY_BYTES);
const parsed = safeJsonParser.parse(rawBody, {
  maxDepth: 32,
  rejectDuplicateKeys: true
});
~~~

The API and options shown here are illustrative; choose a parser offering equivalent support. If your parser lacks depth/duplicate-key limits, enforce limits at the gateway or adopt a suitable parser. Limits must reflect product needs and load testing rather than arbitrary numbers.

### Decompression bombs

If requests support gzip or other content encodings, a small wire body can expand enormously upon decompression. Cap compressed size, decompressed size, expansion ratio, and decompression time. Never let middleware decompress unboundedly before request limits run.

## 11. Checking encoding, Unicode, and timestamps

Deserializers may accept multiple representations or convert data according to runtime defaults. Standardize the contract:

- Accept only declared charsets, typically UTF-8 for JSON.
- Reject invalid byte sequences per policy; avoid parsers silently substituting replacement characters if that alters identifiers.
- Define Unicode normalization and control-character handling per field.
- Check lengths after canonicalization because normalization can alter code-point counts.
- Timestamps must include an explicit timezone/offset when representing absolute points in time.
- Never implicitly use the server's local timezone to interpret offsetless strings.
- Large numbers, decimals, and identifiers require lossless representations.

Do not apply global lowercasing, trimming, or normalization across the payload. Opaque fields such as passwords, tokens, signatures, and binary digests must remain byte-for-byte intact per protocol.

## 12. Do not trust deserialized data from queues or databases

Deserialization does not happen only in HTTP APIs. Applications also deserialize messages from queues, event buses, caches, files, import jobs, webhooks, database JSON columns, and backups.

Internal sources are not inherently trustworthy: another account might publish messages, a producer might have bugs, historical records might follow older schemas, a queue might hold poison messages, or an upstream system might be compromised.

At every trust boundary:

- Verify producer/source and message integrity as designed.
- Check schema version and compatibility.
- Validate after deserialization just like external requests.
- Bound retries and route poison messages to a dead-letter queue per policy.
- Never let messages dictate arbitrary classes or handlers.
- Handle idempotency and duplicate delivery.
- Authenticate actor/service identity and authorize side effects.

A schema-valid message may still be unauthorized to perform the requested action. Check permissions and current state inside the handling service.

## 13. Schema evolution and versioning

Payloads may be produced by older clients or newer producers. Schema versions tell the application which representation is arriving and enable explicit migrations.

- Include a stable version or event type in the envelope.
- Support only published versions.
- Validate against the version-specific schema before converting into internal commands.
- Migrations of legacy data must use explicit transformation steps.
- Never implicitly trust new fields just because the parser ignores unknown fields.
- Maintain compatibility per policy; never allow old versions to bypass security checks.
- Record metrics on version/validation failures without logging raw payloads.

Example:

~~~json
{
  "schemaVersion": 2,
  "eventType": "document.created",
  "payload": {
    "documentId": "7d3d2e6b-6a5e-4c6a-9c61-88e9e1f7a201"
  }
}
~~~

The envelope itself must undergo schema validation. Never allow `schemaVersion` to specify arbitrary classes or load schemas from message-supplied URLs.

## 14. Error handling and observability

Validation errors should inform the client which fields are invalid to the extent necessary, without revealing stack traces, parser internals, or sensitive data. Never echo the entire failing payload in responses or logs.

An error response might look like:

~~~json
{
  "error": "invalid_request",
  "details": [
    {
      "field": "quantity",
      "code": "out_of_range"
    }
  ],
  "requestId": "req_test_01"
}
~~~

Do not echo raw values. For sensitive fields such as passwords, tokens, or personal data, never reflect input values inside error details.

Logs should capture schema version, operation, normalized field path, error code, request ID, and outcome. Do not log full objects or raw bodies. When debugging parser behavior, use synthetic fixtures in isolated environments.

## 15. Testing validation after deserialization

Tests must confirm data cannot reach business logic when parsing or validation fails.

### Structural test suite

- Malformed JSON, empty bodies, and incorrect content types.
- Missing required fields, `null`, wrong types, or invalid shapes.
- Unknown fields, internal fields, and disallowed nested fields.
- Invalid enums, overly long strings, oversized arrays, and overly deep objects.
- Duplicate JSON keys and numbers exceeding safe integers.
- Unicode normalization edge cases, control characters, and malformed encodings.
- Timestamps missing timezones or out of range.
- XML DTDs/external entities if the system accepts XML.
- Unknown polymorphic discriminators or unexpected type metadata.
- Compressed payloads with high expansion ratios.

### Semantic and authorization test suite

- Cross-field invariant violations.
- Validly formatted identifiers belonging to another tenant/user.
- Client attempts to set `owner`, `role`, `price`, `balance`, or workflow status.
- Queue messages with invalid schema versions or unauthorized producers.
- Duplicate delivery and replay.
- State changes between validation and transaction execution.
- Validation failures producing zero database writes, message publishes, or external side effects.

### PASS criteria

- The parser creates only data structures under safe configuration; no arbitrary type instantiation occurs.
- Over-limit payloads are rejected before consuming excessive resources.
- Schema validation executes prior to business services.
- Unknown/sensitive fields are rejected or stripped per policy.
- Canonicalization is consistent and leaves opaque fields unaltered.
- Semantic invariants are checked before side effects.
- Authorization is independent of validation and relies on an authenticated actor.
- Errors never echo raw payloads or secrets.
- Logs exclude sensitive payloads.
- Regression/fuzz/property-based tests cover parsers and validators.

## 16. End-to-end example: validated command before service

~~~typescript
const createTransferSchema = z.object({
  destinationAccount: z.string().regex(/^[A-Z0-9]{8,24}$/),
  amountMinor: z.number().int().min(1).max(50000000),
  currency: z.enum(["VND", "USD"]),
  memo: z.string().max(140).optional()
}).strict();

async function handleTransfer(request: Request) {
  const raw = await readBodyWithLimit(request, 16 * 1024);
  const parsed = safeJsonParser.parse(raw);

  const result = createTransferSchema.safeParse(parsed);
  if (!result.success) {
    throw new InvalidRequestError("invalid_transfer");
  }

  const command = {
    destinationAccount: result.data.destinationAccount,
    amountMinor: result.data.amountMinor,
    currency: result.data.currency,
    memo: result.data.memo
  };

  const actor = await authenticateRequest(request);
  await authorizeTransfer(actor, command.destinationAccount);
  validateTransferPolicy(actor, command);

  return transferService.execute(actor, command);
}
~~~

This example uses smallest-unit integers to avoid floating-point rounding errors. The schema rejects undeclared fields; the command is built explicitly; the actor is authenticated; authorization and policy are checked before calling the service. In production systems, balance, limit, and account-status checks must occur inside a transaction or appropriate synchronization mechanism to prevent race conditions.

## 17. Common mistakes and fixes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Assuming parse success means valid payload | Parsers only check syntax/representation | Perform schema and semantic validation before business logic |
| Deserializing directly into domain entities | Clients can set internal or privilege fields | Use DTO allowlists and explicit mapping |
| Using native object deserialization on untrusted input | Can instantiate types, hooks, or gadget chains | Use data-only formats and safe parsers |
| Letting payloads choose arbitrary classes/types | Can trigger unexpected objects | Use discriminators and subtype allowlists |
| Validating only on the frontend | Requests can be crafted or modified directly | Re-validate server-side after deserialization |
| Stripping unknown fields without a policy | Sensitive fields may be silently ignored, hiding client bugs | Reject or strip per contract; map fields explicitly |
| Using `Object.assign`/spread into entities | Mass assignment can alter `owner`/`role`/`status` | Use narrow DTOs and explicit mapping |
| Normalizing every string | Can corrupt passwords, tokens, signatures, or opaque IDs | Canonicalize per field |
| Not bounding body/depth/array size | Can cause memory/CPU exhaustion | Enforce limits before parsing and after decompression |
| Assuming JSON duplicate keys behave identically | Parsers may pick first vs last inconsistently | Reject duplicates or standardize parsers |
| Validating and skipping authorization checks | A valid payload can still access unauthorized resources | Enforce authorization by actor/resource |
| Validating only in HTTP handlers | Queues, imports, or internal paths can bypass | Validate at every trust boundary |
| Returning raw parser exceptions | Leaks payloads, schemas, and implementation details | Return safe error codes and request IDs |
| Failing to check side effects on validation failure | DB writes or message publishes may run before rejection | Validate and authorize before transactions/side effects |

## 18. Design and code review checklist

- [ ] Request size is bounded before buffering and parsing; decompressed size is also controlled.
- [ ] Content type, charset, and content encoding are verified against the contract.
- [ ] Parsers/deserializers are maintained and configured safely; external entities and arbitrary type loading are disabled.
- [ ] Native object deserialization is not used for untrusted data.
- [ ] Payloads are deserialized into plain DTOs/data structures, never mapped directly onto domain entities.
- [ ] Schemas enforce required/optional/null, types, shapes, enums, ranges, and lengths.
- [ ] Unknown fields and sensitive fields have explicit reject/strip policies.
- [ ] Polymorphic types select subtypes solely from allowlists.
- [ ] Duplicate keys, numeric precision, Unicode, and timestamps have defined behavior.
- [ ] Canonicalization applies only to necessary fields; opaque fields remain untouched.
- [ ] Semantic invariants and cross-field relationships are checked prior to business services.
- [ ] Authorization is performed independently by actor, tenant, resource, and action.
- [ ] All sources—HTTP, queues, files, caches, and databases—are validated at trust boundaries.
- [ ] Body size, nesting depth, array length, string length, timeouts, and concurrency are bounded.
- [ ] Validation failures produce no persistence, publishing, or external side effects.
- [ ] Error responses and logs never echo raw payloads, secrets, or sensitive exceptions.
- [ ] Fuzz/property-based/regression tests cover parsers, schemas, semantic rules, and authorization.

## Conclusion

Deserialization merely converts an external representation into a data structure; it does not confirm that the structure satisfies the contract or is safe for business logic. Use safe parsers to build data-only DTOs, validate schemas and enforce resource limits immediately after deserialization, canonicalize selectively, check invariants before side effects, and then authenticate and authorize the actor on the resource. Never allow payloads to dictate classes, internal fields, or privilege state. Apply this same pipeline across HTTP, queues, files, and all external data sources, and maintain regression tests ensuring business logic receives only verified commands.
