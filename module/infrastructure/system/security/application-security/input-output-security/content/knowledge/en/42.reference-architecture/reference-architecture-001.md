# Validation at the API Boundary and Domain Boundary

An application receives data from HTTP APIs, message queues, batch imports, CLIs, webhooks, and internal services. Each source has a different format and trust level, yet all of them can ultimately modify business state. If requests are only checked in the controller, another entry path may bypass validation. If you rely solely on the domain model, structurally malformed requests can travel too deep into the system before being rejected.

A secure architecture places validation at multiple boundaries with distinct responsibilities. The **API boundary** checks whether the data conforms to the protocol and endpoint contract, then transforms it into a strongly typed command. The **domain boundary** protects the invariants of the business model regardless of whether the data originates from an API, queue, job, or test. The two layers complement each other: the API boundary protects the contract and reduces anomalous input; the domain boundary protects the correctness of business state.

Validation does not replace authentication, authorization, canonicalization, sanitization, or output encoding. A request may match the schema while the caller lacks permission to modify the resource; a value may have the right type while a URL still points to a disallowed host; a valid string still must be encoded for the appropriate context when rendered.

## 1. Two Boundaries Answer Two Different Questions

| Boundary | Primary question | Typical responsibilities | Example |
|---|---|---|---|
| API/transport boundary | Is the request valid according to the protocol and endpoint contract? | Parsing, size limits, schema, types, required/optional fields, unknown fields, format, and conversion into a command | `quantity` is an integer within the allowed range; JSON has no unknown fields |
| Application/use-case boundary | Is the actor permitted to perform this operation on this resource? | Authentication context, authorization, orchestration, and use-case preconditions | A user may only update profiles belonging to their own tenant |
| Domain boundary | Does this change preserve business invariants? | Value objects, aggregate/entity methods, domain rules, and state transitions | A closed order cannot have line items added; a balance cannot go negative if the domain forbids it |
| Persistence boundary | Does the state satisfy storage constraints? | Transactions, foreign keys, unique/check constraints, and optimistic locking | Two concurrent requests do not create two duplicate order codes |

In this lesson, the API boundary is the boundary that ingests external representations; the domain boundary is the boundary that creates or mutates business objects with invariants. The application/use-case and persistence boundaries still need to be considered to see where authorization and race conditions sit, though they do not replace the two primary validation layers.

### 1.1. The API Boundary Checks Shape and Contract

The API boundary typically checks:

- Whether the request uses the right method, content type, encoding, and protocol contract.
- Whether the body/headers/query stay within byte, field count, and processing time limits.
- Whether JSON/XML/form data parses according to the grammar.
- Whether required, optional, nullable fields, types, enums, formats, and numeric ranges match the schema.
- Whether unknown fields are rejected or ignored according to the endpoint policy.
- Whether strings stay within max length, arrays within max item count, and nested objects within allowed depth.
- Whether representations are canonicalized according to a deterministic rule before comparison/lookup.

The API boundary should not decide whether an entity can transition state merely by inspecting a few fields in the request. Nor should it accept server-owned fields such as `tenantId`, `ownerId`, `role`, `balance`, or `approvedBy` just because the entity has those attributes.

### 1.2. The Domain Boundary Protects Invariants

The domain boundary checks what must always hold true for the business logic, regardless of the caller:

- An order does not have a negative total amount.
- An account cannot withdraw beyond its balance if the domain forbids overdrafts.
- A booking is confirmed only when capacity remains and the current state permits it.
- A time range must have `start` before `end`.
- A quantity must be greater than zero and not exceed business limits.
- A state transitions only along permitted edges of the state machine.
- An aggregate must not reference an entity belonging to another tenant if that invariant belongs to the domain.

The domain should not trust that every caller ran the right controller validator. A queue consumer, scheduled job, admin command, or internal code path may invoke a domain service directly. Constructors, factories, value objects, and aggregate methods need to enforce invariants right at the point where state is created or modified.

## 2. Multi-Layer Validation Pipeline

A request processing flow can be organized as follows:

```mermaid
flowchart TD
    A[HTTP / Queue / CLI / Import] --> B[Transport limits and parser]
    B --> C[API or adapter schema validation]
    C --> D[Typed command]
    D --> E[Authentication and authorization]
    E --> F[Domain value objects and invariants]
    F --> G[Aggregate state transition]
    G --> H[Transaction and persistence constraints]
    H --> I[Response or event serialization]
```

Each step has a specific responsibility:

1. **Transport limits:** reject oversized bodies/headers, timeouts, and invalid protocol framing before consuming excessive resources.
2. **Parser:** turn the representation into a data structure according to the standard grammar; the parser does not instantiate arbitrary classes.
3. **API schema:** confirm the request matches the endpoint/version contract and accept only permitted fields.
4. **Typed command:** convert parsed data into typed input, stripping from the command any fields that the client is not allowed to control.
5. **Authentication/authorization:** identify the actor and verify permissions on the specific action/resource.
6. **Domain validation:** construct value objects, enforce invariants, and validate state transitions.
7. **Persistence:** write within a transaction and rely on constraints/locking to protect consistency under concurrency.
8. **Output:** build the response/event DTO and serialize/encode according to the target format and context.

Not every flow starts with HTTP. A message consumer still needs to check the envelope/schema at the adapter boundary before constructing a command; domain invariants still must run when the command is executed.

## 3. Designing the API Boundary

The API boundary is where untrusted representations enter the application. The goal is to turn flexible input into a small, explicit, typed command without letting the raw request object propagate deep into the domain.

### 3.1. Limits Before Parsing

Before schema validation, enforce limits on:

- Total request body bytes and header bytes.
- Number of headers, query parameters, and form fields.
- Individual string length and array element count.
- Nesting depth of objects/arrays.
- Time spent reading the body, parsing, and validating.
- Decompressed size if content encoding is used.

Schema validators typically run after the parser has already allocated objects; therefore, `maxLength` or `maxItems` do not replace body limits at the server/proxy. For file uploads, enforce stream limits while receiving rather than checking only after the entire file has been saved.

### 3.2. Parse as `unknown`, Then Validate

In statically typed languages, do not cast a payload with a type assertion and treat it as valid. `as CreateOrderInput` only changes how the compiler views the object; it does not check runtime data.

TypeScript example with Zod:

```ts
import { z } from 'zod';

const CreateOrderRequest = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(50),
  note: z.string().max(300).optional()
}).strict();

type CreateOrderRequest = z.infer<typeof CreateOrderRequest>;

function parseCreateOrder(body: unknown): CreateOrderRequest {
  const result = CreateOrderRequest.safeParse(body);
  if (!result.success) {
    throw new RequestValidationError('INVALID_CREATE_ORDER');
  }
  return result.data;
}
```

`.strict()` in the example requires rejecting unknown fields. If an API chooses to ignore unknown fields for compatibility, it must be configured explicitly and still map only declared fields; never merge the request object into an entity. Do not enable implicit coercion or defaults if they could alter the meaning of the input.

### 3.3. Distinguish Absent, `null`, and Value

JSON can represent a missing field, `null`, or a specific value. These states have different semantics:

| State | Common meaning in a request |
|---|---|
| Absent | Field not provided; for PATCH, this usually means leave unchanged |
| `null` | Clear/remove the field if the contract allows nullable; otherwise a validation error |
| Value | Client requests setting the field to a specific value |

Do not use schema defaults to accidentally overwrite missing fields in a PATCH request. For PUT, explicitly define whether full representation or replacement semantics apply. The API contract must specify the behavior; the domain method still decides whether the change is valid.

### 3.4. Unknown Fields and Per-Operation Allowlists

Do not share a single request DTO across create, update, admin update, and response. For example, a response may return `status`, but a client profile update must not be able to write `status`; an admin API may have a separate command to change status after authorization.

| Operation | Fields the client may send | Fields decided by server/domain |
|---|---|---|
| Create order | `productId`, `quantity`, `note` | `orderId`, `customerId`, `unitPrice`, `total`, `status`, `createdAt` |
| Update profile | `displayName`, `bio` | `ownerId`, `tenantId`, `role`, `verifiedAt` |
| Cancel order | `reason` if permitted by contract | Actor, cancellation permission, new status, `cancelledAt` |
| Approve | `decisionNote` or required data | `approvedBy`, policy outcome, approval timestamp |

Field allowlisting at the API boundary helps prevent mass assignment. However, the domain boundary must still enforce invariants because commands can be created from other sources.

### 3.5. Format Validation Differs from Meaning Validation

An API schema can verify that an email has valid format, a UUID is syntactically valid, or a URL parses cleanly. But the following questions require the appropriate policy/use case/domain layer:

- Does the email belong to the current account or has it been verified?
- Does the UUID point to a resource the caller is permitted to access?
- Is the URL allowed to use this scheme/host/port in this specific feature?
- Is the product currently on sale, in stock, and allowed to be ordered in this region?
- Is the start date valid with respect to the business calendar and timezone?

Do not cram every check into one regex or one giant schema. Keep format validation in the adapter, and semantic policy in the application/domain according to rule ownership.

## 4. Designing the Domain Boundary

The domain boundary protects invariants close to where state is created or mutated. The domain model should expose meaningful business APIs instead of letting callers set arbitrary attributes.

### 4.1. Value Objects Protect Intrinsic Value Rules

A value object represents a value that already satisfies its intrinsic rules. For example, `Quantity` cannot be zero or negative:

```ts
class Quantity {
  private constructor(readonly value: number) {}

  static create(value: number): Quantity {
    if (!Number.isSafeInteger(value) || value < 1 || value > 50) {
      throw new DomainRuleError('QUANTITY_OUT_OF_RANGE');
    }
    return new Quantity(value);
  }
}
```

The API boundary may already have checked integer type and range, but `Quantity.create()` still protects the domain when called from a queue, import, or test. If the limit of 50 is a rule that varies by product/region, the context-dependent policy can move to a domain service/use case, while the value object preserves the true invariants of the `Quantity` type.

### 4.2. Aggregates Protect State Transitions

Do not let controllers assign `order.status = 'CANCELLED'` directly. The aggregate should expose methods representing valid operations:

```ts
type OrderStatus = 'DRAFT' | 'CONFIRMED' | 'SHIPPED' | 'CANCELLED';

class Order {
  private constructor(
    readonly id: string,
    private status: OrderStatus,
    private readonly lines: OrderLine[]
  ) {}

  cancel(reason: string): void {
    if (this.status === 'SHIPPED' || this.status === 'CANCELLED') {
      throw new DomainRuleError('ORDER_CANNOT_BE_CANCELLED');
    }
    if (reason.trim().length === 0 || reason.length > 300) {
      throw new DomainRuleError('INVALID_CANCELLATION_REASON');
    }
    this.status = 'CANCELLED';
  }
}
```

Simplified example: in a real system, authorization determines whether the actor has permission to cancel the order before calling the method; the aggregate ensures the current state permits cancellation. If `reason` is user-supplied content, it still must be encoded/redacted according to context when displayed or logged.

### 4.3. Multi-Object Invariants

Some rules span multiple pieces of data: total quantity must not exceed a quota, a booking must not exceed capacity, two time intervals must not overlap, or an account may have only one primary address. Place the rule in the aggregate/domain service that has sufficient data to check it, and use transactions/locking when concurrent requests can modify the data simultaneously.

Do not put every business rule into the API schema, because the schema sees only the current request and cannot guarantee the latest database state. For example, `availableSeats > 0` requires reading current state and protecting concurrent updates; a one-time check in the controller is vulnerable to a race condition.

### 4.4. The Domain Should Not Depend on HTTP

Domain errors should describe business failures such as `ORDER_ALREADY_SHIPPED`, `QUANTITY_OUT_OF_RANGE`, or `INVALID_STATE_TRANSITION`. The HTTP adapter maps them to appropriate statuses such as `409` or `422`; a message consumer can map them to a different retry/dead-letter policy.

Do not throw `BadRequestException` or return a `Response` directly from an entity. This keeps the domain callable from HTTP, queues, batch jobs, and CLIs without transport coupling.

## 5. Distinguishing Validation from Authorization

Validation asks whether data has the right shape and conforms to rules. Authorization asks whether the current actor has permission to perform the action on the specific resource. The two checks must be independent.

For example, the following request may match the schema:

```json
{
  "documentId": "d7e9f4a0-2d5a-4f22-8b15-11f20d9b7b10",
  "title": "Quarterly Plan"
}
```

Yet a valid UUID does not prove the document belongs to the caller's tenant. The use case must load the resource within the actor's scope, check permissions, and then invoke the domain method:

```ts
async function renameDocument(
  input: RenameDocumentCommand,
  actor: AuthenticatedActor
) {
  const document = await documents.findByIdAndTenant(
    input.documentId,
    actor.tenantId
  );
  if (!document) throw new ResourceNotFoundError();

  await authorization.require(actor, 'document:rename', document);
  document.rename(input.title);
  await documents.save(document);
}
```

`actor.tenantId` comes from the verified authentication context, not from the request. `document.rename()` can enforce invariants such as a non-empty title and a document state that allows renaming. Authorization checks permission; the domain method protects valid state.

Do not use domain invariants in place of authorization. An operation may be valid in business terms while the caller lacks permission to perform it. Conversely, a caller with the appropriate role still must not be allowed to perform a transition that violates domain state.

## 6. Canonicalization and Validation in the Right Order

Some values have multiple equivalent representations: URL percent-encoding, Unicode normalization, hostname casing, or path separators. If validation checks one representation while lookup/routing uses another, policy can be bypassed.

General flow:

1. Parse according to the format's grammar using a standard parser.
2. Produce the canonical representation according to the rules defined for that data type.
3. Validate the allowlist/format on the canonical representation.
4. Use the same representation for lookup, authorization, and downstream processing.
5. Retain raw input separately only when genuinely required for audit, with redaction and access control.

Do not arbitrarily canonicalize every string. Emails, usernames, URL paths, filesystem paths, and Unicode identifiers follow different rules. The domain should receive value objects already canonicalized according to the appropriate policy, rather than guessing how to decode.

### 6.1. URL Example

The API boundary can parse the URL with a standard URL parser, validate the scheme, and produce a `ValidatedCallbackUrl`. The domain/use case can apply policy for callback destinations per tenant or integration. When the server performs a fetch, additional egress/SSRF controls, redirect policies, and DNS/IP validation are needed where the connection is made; a valid URL schema alone does not protect against SSRF.

### 6.2. Do Not Substitute Sanitization for Validation

Stripping strange characters and continuing processing can collapse two distinct inputs into the same value or turn invalid input into a value with a different meaning. For identifiers, enums, hosts, or paths, it is usually better to reject invalid representations against an allowlist. Sanitization is meant for producing safe content in a specific output context, such as rich HTML text; it does not replace API/domain validation.

## 7. Other Adapters Also Need API-Boundary Validation

The domain boundary protects shared invariants, yet each adapter must still parse and validate the contract of its data source.

| Adapter | Validation at boundary | Next |
|---|---|---|
| HTTP REST | Method, content type, body limit, schema, headers/query, and field allowlist | AuthZ, command, and domain invariants |
| GraphQL | Input types, resolver arguments, depth/complexity, and request limits | Per-resolver/resource AuthZ and domain invariants |
| Message queue | Envelope/schema version, producer identity, message size, timestamp/replay policy | Idempotency, use case, and domain invariants |
| Webhook | Signature, timestamp/replay window, schema, and size limit | Event mapping, authorization/trust policy, and domain invariants |
| CSV/batch import | Encoding, column schema, row count, cell types, and duplicate policy | Per-record domain validation and transaction/batch policy |
| CLI/admin tool | Argument parsing, config schema, and operator identity | Permission check, command, and domain invariants |
| Internal service call | Typed contract still needs a runtime trust boundary if data crosses network/process | Service authorization and domain invariants |

Do not mark data as trusted merely because it arrives from a queue or internal service. A producer may have bugs, be compromised, or emit stale messages; schema/version and domain invariants still need to be checked.

## 8. Avoiding Duplicate Validation While Still Protecting Invariants

Putting the same regex in the controller, service, entity, and database can create multiple sources of truth. Yet dropping domain validation because the controller already checked it is also unsafe. A sound separation is:

- API schema validates the specific contract and returns client-appropriate errors.
- Value objects hold the intrinsic rules of a value type.
- Aggregate methods protect state transitions and state invariants.
- Domain services hold rules that coordinate multiple aggregates when they genuinely belong to the domain.
- Database constraints protect uniqueness, referential integrity, and invariants expressible in storage.

An API validator can call the same value object factory to avoid duplicating basic rules, while the adapter still translates errors into safe responses. Do not couple the domain model to a schema library or HTTP framework solely to share validators.

### 8.1. Avoiding TOCTOU and Race Conditions

Checks at the API boundary may occur before a transaction begins. Database state can change between the check and the write. For example, two requests both read `availableSeats = 1`, both pass the controller check, and both book a seat.

Domain operations need to run within an appropriate transaction, using row locks, optimistic versioning, or conditional updates so that only one operation succeeds. Database constraints serve as the final layer of protection for invariants that storage can express.

Do not treat a one-time validation as a permanent pass. State-dependent conditions must be checked within the same transaction or a concurrency mechanism with equivalent semantics.

## 9. Error Handling at Each Boundary

Errors at the API boundary and domain boundary should be categorized distinctly so clients and monitoring interpret them accurately.

| Error source | Example | Common HTTP mapping |
|---|---|---|
| Protocol/parser | Malformed JSON, unsupported content type | `400` or `415` |
| API schema | Missing required field, type mismatch, unknown field under strict policy | `400` or `422` per contract |
| Authentication | Missing or invalid credentials | `401` |
| Authorization | Actor lacks permission | `403` or `404` per resource disclosure policy |
| Domain invariant | Order already closed, quantity exceeds business rule | `409` or `422` per semantics |
| Concurrency/precondition | ETag/version no longer matches | `412` or `409` per contract |
| Persistence constraint | Unique conflict or transaction conflict | Map to business error/`409` when identifiable; otherwise `500` |
| Unexpected failure | Bug or unclassified error | `500` with safe response |

Do not return stack traces, SQL, class names, internal paths, or raw input in error responses. Use stable error codes, filtered field paths, and an internal request ID. Do not log passwords, tokens, cookies, or sensitive payloads when recording parser/domain exceptions.

## 10. Testing the API Boundary and Domain Boundary

Each boundary must be tested for its specific responsibility. API tests prove the adapter rejects requests violating the contract; domain tests prove invariants cannot be broken by any caller.

### 10.1. API Boundary Tests

- Malformed body, wrong content type, and unsupported encoding.
- Oversized body/headers, deep nesting, and arrays with too many elements.
- Missing, null, empty, and concrete values for every field.
- Wrong type, unknown enum, out-of-range numbers, and oversized strings.
- Unknown fields, nested overposting, and server-owned fields.
- Duplicate JSON keys or form parameters per parser policy.
- Canonicalization edge cases for URLs/paths/identifiers.
- Error responses do not echo raw input or secrets.

### 10.2. Domain Boundary Tests

- Constructing value objects with valid and invalid boundary values.
- Invoking aggregate methods from allowed and disallowed states.
- Invariants involving multiple entities or aggregate totals.
- Domain commands originating from queues/CLIs are checked identically to HTTP commands.
- Concurrent updates do not break uniqueness, balances, or capacity.
- Domain errors have no dependency on HTTP statuses/frameworks.

### 10.3. Cross-Boundary Integration Tests

Test a request from the HTTP adapter to persistence and verify:

1. Schema-invalid input is rejected before invoking the use case.
2. Schema-valid input where the actor lacks permission produces no side effects.
3. Schema-valid and authorized input that violates a domain invariant is rejected by the domain.
4. Valid requests produce valid state and accurate audit records.
5. Response DTOs do not expose server-owned or secret fields.
6. Queue/import paths invoke the same use case/domain and enforce equivalent invariants.

Do not assert only the HTTP status. Re-read state in the test database, inspect emitted events, and verify there are no side effects when a request is rejected.

## 11. Complete End-to-End Flow Example

An order creation example shows the clear division of responsibilities:

```ts
// API adapter: parse and validate the contract.
const CreateOrderRequest = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(50)
}).strict();

async function postOrder(req: Request, actor: AuthenticatedActor) {
  const parsed = CreateOrderRequest.safeParse(req.body);
  if (!parsed.success) throw new RequestValidationError('INVALID_ORDER_INPUT');

  // Use case: resolve identity/resource from trusted sources and authorize.
  await authorization.require(actor, 'order:create');
  const product = await products.findAvailableInRegion(
    parsed.data.productId,
    actor.region
  );
  if (!product) throw new ResourceNotFoundError();

  // Domain: self-protect invariants when creating the aggregate.
  const quantity = Quantity.create(parsed.data.quantity);
  const order = Order.create({
    customerId: actor.subjectId,
    product,
    quantity
  });

  await unitOfWork.run(async () => {
    await orders.add(order);
  });

  return toOrderResponse(order);
}
```

The snippet illustrates each layer's responsibility. `products.findAvailableInRegion()` must query within the actor's scope and inspect current state; `Order.create()` must check totals, quantity, and aggregate invariants; the transaction must protect constraints subject to races. The request must not be allowed to supply `customerId`, `unitPrice`, `total`, or `status` to dictate server-owned fields.

If the same operation is invoked from a queue, the consumer validates the message schema and constructs the same command/use case; the domain factory and aggregate methods still run. Do not copy domain logic into the consumer and end up with two diverging versions of the invariants.

## 12. Architecture Checklist

### API/Adapter Boundary

- [ ] Every entry point has an explicit parser and schema/contract.
- [ ] Body, headers, depth, counts, timeout, and decompression are bounded before or during parsing.
- [ ] Payloads are treated as `unknown` until runtime validation succeeds.
- [ ] Dedicated DTOs per endpoint/operation; unknown field policy is documented.
- [ ] Absent, `null`, and value have clear semantics; PATCH is not overwritten by defaults.
- [ ] Server-owned fields are neither accepted from clients nor bound onto entities.
- [ ] Canonicalization is defined per data type and applied consistently.
- [ ] API boundary errors do not echo raw payloads, tokens, or secrets.

### Application/Use-Case Boundary

- [ ] Actor is derived from a verified authentication context.
- [ ] Authorization checks action, resource, tenant, and field-level policy where needed.
- [ ] Resources are loaded within the actor's scope before mutation.
- [ ] Idempotency/replay policy is applied to operations that require it.

### Domain Boundary

- [ ] Value objects protect intrinsic value invariants.
- [ ] Aggregate constructors/factories cannot produce invalid state.
- [ ] State transitions occur only through controlled business methods.
- [ ] Domain does not depend on HTTP frameworks or schema libraries.
- [ ] Domain invariants run across all adapters: HTTP, queues, batch, and CLIs.
- [ ] State-dependent rules are checked inside an appropriate transaction/concurrency control.

### Persistence and Output

- [ ] Database constraints enforce uniqueness, referential integrity, and applicable invariants.
- [ ] Transactions/locking/versioning handle race conditions.
- [ ] Response/event DTOs contain only allowed fields.
- [ ] Serialization and output encoding match the target format/context.
- [ ] Log/audit redaction and error mapping do not leak sensitive data.

## 13. Common Anti-Patterns

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Validate only in the controller | Queues/CLIs/imports can bypass | Domain protects its own invariants; every adapter has its own schema |
| Validate only in the domain | Malformed requests travel too deep, errors are hard to report to clients | API boundary parses/validates schema before building commands |
| Type assertions instead of runtime validation | Invalid payloads are processed as valid types | Parse `unknown` with a schema/runtime validator |
| Bind request directly into entity | Mass assignment and tampering with server-owned fields | DTO allowlists and explicit mapping |
| Domain returns HTTP responses | Domain coupled to transport, hard to reuse | Transport-independent domain errors and adapter mapping |
| Authorization inside schema | Schema lacks full identity/resource permission context | Authorization in use case with actor and resource |
| Check state before transaction | TOCTOU/race conditions | Check and update inside transaction/locking |
| Sanitize all inputs with one helper | Breaks grammar/context and corrupts data | Separate validation, canonicalization, sanitization, and encoding by purpose |
| Rely solely on DB constraints | Business errors are opaque and caught too late | Domain validation combined with persistence constraints |

## 14. Conclusion

The API boundary turns untrusted representations into typed commands according to a specific contract; the domain boundary protects immutable business invariants wherever state is created or modified. The application/use-case boundary verifies the actor is permitted to perform the action on the resource; persistence protects consistency under concurrency. When each layer maintains its proper responsibility, HTTP, queue, import, and CLI entry paths all share the same business rules without forcing the domain to depend on a single protocol.

Validate structure early at the adapter, keep field allowlists and parser limits in place, then enforce invariants inside value objects/aggregates and execute mutations within proper transactions. Do not confuse validation with authorization or output encoding. This design ensures data is checked in the right place, errors are clearly classified, and business state remains valid regardless of which entry point a request arrives through.
