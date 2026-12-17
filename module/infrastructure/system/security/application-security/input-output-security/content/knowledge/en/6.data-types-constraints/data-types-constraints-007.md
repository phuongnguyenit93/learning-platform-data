# Aligning Validation Between API and Domain Model

Within the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, input validation must be applied consistently from the request ingestion boundary down to where business logic actually mutates state. The API can validate HTTP/JSON structure, data types, and the endpoint contract; the domain model must protect its own business invariants. If these two layers enforce different rules, the application may wrongly reject valid data, accept data disallowed by business rules, or allow an internal flow to bypass controls simply because it did not enter over HTTP.

Aligning validation does not mean stuffing every rule into a single middleware or duplicating the exact same checks everywhere. Ownership of each rule must be clearly assigned: the API owns protocol and request shape; the domain model owns business meaning, state, and invariants; the database reinforces constraints requiring storage-level and transactional protection. Layers coordinate through clear data types and contracts.

## 1. Why validation drifts between API and domain model

An application typically has multiple entry points into the same business capability: REST/GraphQL APIs, message queues, scheduled jobs, imports, admin UIs, or service-to-service calls. If rules live only in controllers, other entry points can produce invalid state. Conversely, if the API redefines all business rules locally, endpoints gradually diverge as requirements evolve.

Common scenarios:

- API A allows `quantity` from 1 to 100 while API B allows up to 500 because it uses an older validator.
- A controller verifies `startDate` precedes `endDate`, yet a worker updates both fields directly without checking their relationship.
- A DTO exposes `status` and binds directly onto the entity, allowing clients to transition records into internal-only workflow states.
- The API checks balance before calling the service, but the domain does not re-check inside a transaction; two concurrent requests spend the same balance.
- A rule is duplicated across multiple annotations or regexes, and one copy gets updated while others remain stale.
- The database accepts data without matching constraints; legacy data or import pipelines create records violating invariants.

The consequences extend beyond data quality. Invalid data can skew authorization decisions, bypass financial limits, enable cross-tenant access, trigger injection at downstream sinks, or cause unexpected resource consumption.

## 2. Dividing validation responsibilities by layer

| Layer | Validation responsibility | Example |
|---|---|---|
| Transport/API | Protocol parsing; check Content-Type, request schema, required fields, types, sizes, and request bounds | JSON must provide `amountMinor` as a safe integer; body size is within limit |
| Application/use case | Orchestrate steps, resolve actor and context, invoke domain and authorization appropriately | Resolve current user; load aggregate; execute transfer command inside a transaction |
| Domain model | Protect invariants, business rules, state transitions, and object consistency | Amount must be positive; source and destination accounts must differ; no transitions out of closed state |
| Persistence/database | Reinforce storage constraints, uniqueness, relationships, and transactional conditions | `NOT NULL`, `CHECK`, unique constraints, foreign keys, and transactions |
| Output/API response | Return only permitted fields; serialize and encode for target format/context | Response DTO omits secrets; JSON produced by a serializer |

API validation answers: “Does the request conform to the endpoint contract?”. Domain validation answers: “Does this operation produce a valid business state?”. Both questions are related, not identical.

For example, JSON may be structurally valid with `status: "approved"`, yet the current user lacks approval permission. The API parser can recognize the enum value, while authorization determines whether the caller is permitted and the domain workflow confirms the current state allows transitioning to `approved`.

## 3. Identifying the source of truth for each rule

Before writing validators, classify each rule:

- **Protocol rules:** HTTP body size, Content-Type, encoding, JSON syntax, and header limits belong to the transport or gateway layer.
- **API contract rules:** required fields, public field names, representation formats, wire data types, and error formatting belong to the API version/schema.
- **Domain value rules:** positive amounts, supported currency codes, valid time intervals, business identifier formats, and product limits belong to domain/value objects or authoritative business policies.
- **Aggregate invariants:** cross-field relationships, state transitions, ownership, and preconditions for mutating an object belong to the domain model/domain service.
- **Storage constraints:** uniqueness, foreign keys, non-nullability, and conditions enforceable via transactions/constraints belong to the database and must also be reflected in the domain model.
- **Access control:** which actions an actor may perform on a resource is authorization; it must never be replaced by type or enum validation.

Every rule should have one authoritative owner. Other layers may run early checks for fast feedback, but early checks do not absolve the rule owner of its responsibility. For instance, the API may pre-check an amount to return a friendly error; the domain value object must still reject out-of-range amounts because it can also be instantiated from a queue or batch job.

## 4. Embedding invariants in the domain model

The domain model should protect valid state through constructors, factory methods, value objects, or state-transition methods. Callers should never be able to construct arbitrary invalid objects and slap on a `validated = true` flag to skip checks.

A value object representing a business concept can own that concept's invariants. The example below illustrates a transfer amount stored in the currency's smallest unit:

```typescript
type CurrencyCode = "VND" | "USD" | "EUR";

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: string; message: string };

function isCurrencyCode(value: unknown): value is CurrencyCode {
  return value === "VND" || value === "USD" || value === "EUR";
}

class TransferAmount {
  private constructor(
    readonly minorUnits: number,
    readonly currency: CurrencyCode
  ) {}

  static create(minorUnits: unknown, currency: unknown): Result<TransferAmount> {
    if (typeof minorUnits !== "number" || !Number.isSafeInteger(minorUnits)) {
      return { ok: false, code: "AMOUNT_NOT_INTEGER", message: "Amount must be a safe integer" };
    }

    if (!isCurrencyCode(currency)) {
      return { ok: false, code: "CURRENCY_UNSUPPORTED", message: "Currency is not supported" };
    }

    if (minorUnits <= 0 || minorUnits > transferPolicy.maxMinorUnits(currency)) {
      return { ok: false, code: "AMOUNT_OUT_OF_RANGE", message: "Amount is outside the allowed range" };
    }

    return {
      ok: true,
      value: new TransferAmount(minorUnits, currency)
    };
  }
}
```

In this design, `TransferAmount.create` is the gateway for constructing a meaningful monetary value in the domain. It validates safe integer status, supported currency, and business bounds. `transferPolicy` is the authoritative domain policy supplied from controlled configuration or a policy service. The API does not invent its own separate limit and treat it as final.

Domain aggregates must also guard multi-field invariants:

```typescript
class Transfer {
  private constructor(
    readonly sourceAccountId: string,
    readonly destinationAccountId: string,
    readonly amount: TransferAmount
  ) {}

  static create(
    sourceAccountId: string,
    destinationAccountId: string,
    amount: TransferAmount
  ): Result<Transfer> {
    if (sourceAccountId === destinationAccountId) {
      return {
        ok: false,
        code: "SAME_SOURCE_AND_DESTINATION",
        message: "Source and destination must differ"
      };
    }

    return {
      ok: true,
      value: new Transfer(sourceAccountId, destinationAccountId, amount)
    };
  }
}
```

These checks do not replace authorization or balance verification. The use case must confirm the actor is permitted to transfer from the source account, the destination account can receive funds, and the current balance suffices. Checks depending on current mutable state must run inside a transaction or proper synchronization mechanism to prevent race conditions.

## 5. APIs should parse contracts into typed commands

The API adapter is responsible for translating external data into internal types. It should reject malformed syntax, wrong field types, unsupported fields, or protocol-limit violations before invoking business logic. Then the API builds commands/value objects matching the domain contract and maps errors to appropriate HTTP status codes.

Overall flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Parse JSON and validate API schema]
    B -->|Contract violation| C[400 or 422]
    B -->|Structurally valid| D[Canonicalize and construct domain value objects]
    D -->|Invalid domain value| E[Map domain error to API error]
    D -->|Command constructed| F[Application use case]
    F --> G[Authentication and authorization]
    G -->|Unauthorized| H[403 or 404 per policy]
    G -->|Authorized| I[Domain aggregate and invariants]
    I -->|Invalid| J[Domain error]
    I -->|Valid| K[Transaction and persistence constraints]
    K --> L[Response DTO and JSON serializer]
```

For example, an adapter can validate request structure before invoking domain factories:

```typescript
type CreateTransferRequest = {
  sourceAccountId: string;
  destinationAccountId: string;
  amountMinor: number;
  currency: string;
};

async function createTransferEndpoint(request: HttpRequest) {
  const body = parseJsonObject(request.body);
  if (!body) {
    return httpError(400, "INVALID_JSON");
  }

  if (
    typeof body.sourceAccountId !== "string" ||
    typeof body.destinationAccountId !== "string" ||
    typeof body.amountMinor !== "number" ||
    typeof body.currency !== "string"
  ) {
    return httpError(422, "INVALID_REQUEST_FIELDS");
  }

  const amount = TransferAmount.create(body.amountMinor, body.currency);
  if (!amount.ok) {
    return mapDomainValidationError(amount);
  }

  const command = {
    sourceAccountId: body.sourceAccountId,
    destinationAccountId: body.destinationAccountId,
    amount: amount.value
  };

  const result = await transferUseCase.execute(command, request.actor);
  return mapUseCaseResultToResponse(result);
}
```

This example is condensed to illustrate responsibility boundaries; `parseJsonObject`, `httpError`, and mapping helpers are framework/application utilities. Production code must also verify account ID lengths and formats, reject unsupported fields per API contract, enforce Content-Type and body size limits, and verify per-account authorization. Domain value objects must still be constructed on every entry path, not only this endpoint.

## 6. Applying the same domain rules across all entry points

A domain operation may be invoked by HTTP APIs, workers, imports, or admin tools. Every entry point must converge on the same application use case/domain API so identical invariants are enforced.

| Entry point | Adapter-specific checks | Shared checks to traverse |
|---|---|---|
| REST API | HTTP, JSON schema, fields, and request size limits | Domain value objects, aggregate invariants, authorization, and transaction |
| GraphQL | GraphQL schema, arguments, and query/depth limits | Domain value objects, aggregate invariants, authorization, and transaction |
| Queue worker | Message schema/version, sender authenticity, replay, and idempotency | Domain value objects, aggregate invariants, current state, and contextual authorization |
| Import/batch | File format, row count, encoding, and resource caps | Domain factories/use cases; per-record error reporting and transaction policy |
| Admin tool | Strong authentication, admin privileges, and operation schema | Domain invariants; auditing; dual-approval workflow if required |
| Service-to-service | Token/audience/scope, request schema, and caller identity | Domain invariants, resource authorization, and state checks |

Never let workers write directly to business tables or use repositories to bypass domain methods merely because the upstream service validated the message. Producers and consumers may both validate, but the consumer must protect the action it performs.

## 7. Avoiding rule duplication and drift

Copying the same bounds into controllers, GraphQL resolvers, workers, and domain services creates multiple sources of truth. After one change, copies fall out of sync.

Principles to reduce drift:

- Place business invariants in the domain model or a domain policy with a clear owner.
- Share value objects/factories for domain concepts such as currencies, time ranges, identifiers, or states when adapters require identical rules.
- Generate or share API schemas from managed contracts where appropriate, without making API frameworks a mandatory dependency of the domain layer.
- Keep DTOs/API requests separate from entities/domain aggregates; map public fields explicitly.
- Use constants or versioned policy objects instead of repeating literals in multiple places.
- For dynamic catalogs, read from an authoritative source of truth with defined cache/refresh policies; never maintain separate static lists per service.
- Maintain contract tests proving adapters accept and reject consistently with both the API contract and domain contract.

Not every check belongs in one shared function. The API must check HTTP syntax and request size; the domain must check state and invariants. Sharing an overly generic validator can couple the domain to transport details or prevent the API from returning appropriate errors. Share the domain-rule portion while keeping protocol rules in adapters.

## 8. Canonicalization and type conversion at the right boundary

APIs often receive strings in query strings or JSON and convert them into domain types. Conversion should follow explicit rules and execute once according to field semantics.

- Parse numbers strictly; reject strings with trailing garbage, non-finite numbers, precision overflow, or wrong units.
- Parse dates and times per published format and time zone; never make implicit assumptions based on the server's default time zone.
- Normalize Unicode or letter case only when business identifier rules allow it; never alter tokens, signatures, or case-sensitive IDs.
- Trim whitespace only when the field contract specifies it; never silently fix a control value so it turns into another option.
- Decode URLs strictly at the responsible layer; avoid repeated decoding across proxies, frameworks, and domain code.
- Keep units explicit, such as `amountMinor`, rather than an amount with unspecified unit and precision.

The domain should accept parsed types or value objects rather than ambiguous strings it has to guess how to interpret. Even so, domain factories must still enforce domain-type invariants so internal callers cannot construct invalid state.

## 9. Partial updates and cross-field invariants

PATCH or partial-update validation frequently fails when only the submitted fields are checked. A new field value may be valid in isolation yet become invalid when combined with the aggregate's current state.

For example, a reservation has `startAt` and `endAt`. A PATCH request changes only `startAt`; verifying that the new timestamp is a valid date is not enough. The domain must apply the change against the current state and verify `startAt < endAt`, duration limits, and whether the reservation's current state permits editing.

Safe workflow:

1. Parse and validate the patch shape against the API contract.
2. Load the current aggregate after authenticating the caller and verifying access permissions.
3. Apply permitted changes via domain methods; never bind the patch directly onto the entity.
4. Have the domain verify invariants over the complete resulting state.
5. Persist within a transaction using optimistic locking/version checks when concurrent updates are possible.
6. Build the response from persisted state rather than echoing the client's patch.

Never let clients directly modify internal fields such as `ownerId`, `approvedBy`, `balance`, `role`, or `version` unless that is a supported, separately authorized operation. This prevents mass assignment and out-of-workflow state tampering.

## 10. Database as an additional safeguard

The domain model expresses business rules, while database constraints are essential to protect data against race conditions, code bugs, or alternative write paths. For example:

- `NOT NULL` for mandatory fields.
- `CHECK` for simple arithmetic domains such as quantity greater than 0.
- Unique constraints for identifiers or business keys that must be unique.
- Foreign keys to enforce referential integrity.
- Transactions to ensure related mutations succeed or fail together.
- Optimistic locking or version-checked updates to prevent overwriting concurrent state changes.

Database constraints usually cannot replace full domain policies, especially rules spanning multiple aggregates or external services. Yet whenever an invariant can be reinforced in the database, doing so protects data against unexpected write paths. When a constraint is violated, the application layer must map the error safely without exposing raw SQL details to clients.

## 11. Consistent validation error mapping

Domain errors and API errors serve two different purposes. The domain should express failures using stable, business-meaningful codes; the API adapter maps those codes to status codes and response payloads per endpoint contract.

| Error category | Example | Common API response pattern |
|---|---|---|
| Parse/transport | Malformed JSON, unsupported Content-Type | 400 or 415 |
| Request schema | Missing field, wrong type, unsupported field | 400 or 422 per contract |
| Domain invariant | Amount out of bounds, invalid state transition | 422 or 409 depending on semantics |
| Authorization | Caller lacks permission on account | 403 or 404 per anti-enumeration policy |
| Concurrency/state conflict | Stale version, concurrent state update | 409 or safe retry handling |
| Infrastructure | Database or dependency unavailable | 5xx with generic error code and request ID |

Never return stack traces, SQL statements, internal configuration, or sensitive data in responses. User-facing messages should indicate actionable fields or rules; internal logs may capture domain error codes and correlation IDs while avoiding unnecessary storage of raw payloads.

## 12. Rule changes and version compatibility

When business rules change, assess the impact on APIs, workers, stored records, and older clients.

- If a new API version renames fields or changes wire representations, the new adapter maps onto the same command/domain concept if business meaning has not changed.
- If business bounds change, update the authoritative domain policy and define how in-flight requests, messages, and existing records are handled.
- If an enum adds a new state, audit every consumer, serializer, switch statement, database constraint, and client that could encounter it.
- For message queues, version schemas and define handling for older messages; never let a worker interpret a field under a new meaning unknown to older producers.
- For historical data, migrations and audits must determine which records are corrected, rejected, quarantined, or grandfathered under an explicit policy.
- Deploy in compatibility order: support the new schema before producers emit new messages; monitor legacy consumers before retiring old schemas.

Never relax domain invariants solely so an older client can keep sending bad data. When backward compatibility is needed, translate at the adapter/version boundary while preserving current domain rules.

## 13. Testing consistency between API and domain

Tests must prove both layers fulfill their responsibilities and all entry points converge on the same invariants.

**Domain unit tests:**

- Construct value objects with valid inputs, wrong types, out-of-range inputs, and exact boundaries.
- Test aggregate invariants, cross-field relationships, and state transitions.
- Verify domain methods cannot produce invalid states via public setters or constructors.
- Verify domain errors carry stable codes and have no HTTP/framework dependencies.

**API contract/integration tests:**

- Valid schema requests parse into typed commands.
- Malformed JSON, mistyped fields, unknown fields, and oversized payloads are rejected per contract.
- Schema-valid values that violate domain invariants map to the expected error responses.
- Domain errors never leak stack traces, SQL, or internal data.
- API responses contain only permitted fields and serialize in the expected format.

**Cross-entry tests:**

- The same data entering via REST, queues, imports, and admin tools is subject to identical domain invariants.
- No write path bypasses domain factories/use cases.
- Authorization and tenant ownership are verified independently of type/enum validation.
- Test concurrent requests, stale versions, retries, and idempotency.

**Boundary/property tests:**

- Test min, max, just below, and just above bounds.
- Test Unicode, whitespace, encodings, large numbers, and wrong units per contract.
- Test PATCH with individual fields and invariant-affecting combinations.
- Whenever a policy or schema changes, run regression suites across all affected adapters.

## 14. End-to-end example: updating a reservation

Suppose a product supports creating and updating reservations with `startAt`, `endAt`, and `participantCount`.

**API boundary:** parse timestamps per published ISO 8601 format, require participant count as an integer, enforce request limits, and reject unsupported fields. These are protocol and request-shape checks.

**Domain value objects:** construct `TimeRange` and `ParticipantCount`. `TimeRange` confirms start precedes end and duration does not exceed policy; `ParticipantCount` confirms the count sits within product-supported bounds. Both APIs and import workers reuse these factories.

**Domain aggregate:** verify the reservation is in an editable state, the venue has sufficient capacity, the actor is authorized to modify it, and the time/headcount combination satisfies booking rules. If schedule conflicts are possible, check inside a transaction or appropriate locking mechanism.

**Persistence:** persist inside a transaction, enforce database constraints for conditions expressible in SQL, and check versions to prevent conflicting updates from overwriting one another.

**Output:** build the response DTO from persisted state; serialize via JSON serializer and return only permitted fields.

If an import job creates a reservation without going through the API, it still invokes the same factories and use case. If a PATCH updates only `participantCount`, the domain still validates venue capacity and state on the full aggregate. Every adapter thus maintains its own contract while remaining unable to create a reservation that violates business invariants.

## 15. Design checklist

- [ ] Rules are classified across transport/API, application, domain, and persistence layers.
- [ ] Every business invariant has a single authoritative source of truth and clear owner.
- [ ] The API validates protocol, schema, types, sizes, and supported fields before invoking use cases.
- [ ] Domain factories/value objects/aggregates guard invariants regardless of whether callers come from HTTP, queues, imports, or admin tools.
- [ ] DTOs are never bound directly onto entities; privileged fields are protected against mass assignment.
- [ ] Canonicalization and type conversions follow explicit rules per field semantics.
- [ ] Authorization is enforced separately from validation and at the proper point for the action.
- [ ] PATCH/partial updates validate aggregate state after applying changes.
- [ ] Transactions, version checks, and database constraints protect invariants requiring atomicity.
- [ ] Domain errors map consistently to API responses without leaking internal details.
- [ ] APIs, workers, imports, and service-to-service paths have contract/cross-entry tests sharing domain rules.
- [ ] Schema/policy changes have compatibility plans for clients, messages, and historical data.

Consistent validation starts by clarifying responsibilities. The API protects the communication contract and rejects malformed requests early; the domain model guards business invariants across all entry points; the database reinforces integrity during persistence and concurrent updates. Use value objects, factories, typed commands, and stable error codes to minimize drift, while keeping authorization and output handling as distinct controls. That way, API-valid data is interpreted accurately in the domain, and internal paths cannot bypass rules merely by skipping HTTP.
