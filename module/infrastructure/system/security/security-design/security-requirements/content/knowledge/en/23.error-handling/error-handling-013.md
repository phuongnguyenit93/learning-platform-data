# Validation errors and business errors

## 1. Error handling is part of security requirements

A request can fail for many reasons: missing fields, out-of-domain values, missing permissions, disallowed resource state, or the system being unable to establish an outcome. These cases must be classified to respond accurately, preserve data state, and guide appropriate next steps.

For example, requesting `-1` seats is an issue with request data. A well-formed request for `1` seat when the session is full is a business outcome given current state. An authorization service timing out, by contrast, proves neither that the caller lacks rights nor that the session is full.

In a security requirements module, contracts must clarify:

- Which conditions are rejected and which components perform checks.
- What error information callers are allowed to learn.
- Whether business state changed.
- When callers can fix data, refresh state, or retry.
- How rules hold under concurrent requests, retries, or infrastructure failures.
- What evidence suffices to accept that behavior.

Terms like "validation" and "business error" vary across teams. This lesson uses one convention to design requirements without forcing every library into the same exception hierarchy.

The critical objective is clarity on trust boundaries, error semantics, and post-processing state. Never let an exception name alone dictate the entire public response.

## 2. Error classification conventions

### 2.1. Validation covers input structure and semantics

Validation checks data against the input contract, such as:

- Can the request be parsed in an accepted format?
- Are required fields present, properly typed, and within domain bounds?
- Are string lengths, element counts, nesting depth, and sizes within limits?
- Do inter-field relationships hold, such as end date not preceding start date?
- Do values belong to permitted enums or formats?

Do not confine validation to regexes or annotations. Cross-field rules may need custom logic; parsers also need bounds before validators ever run.

### 2.2. Business errors tie to business rules and state

In this lesson, a business error is an expected outcome when a request is valid enough to evaluate yet cannot be accepted under business rules.

Examples: enrollment closed for the session, insufficient seats, record already in a non-cancelable state, or the user already holds an active reservation per policy.

Business errors can appear after initial validation because state changed or a concurrent operation won first. They are not necessarily programming bugs.

### 2.3. Categories that must never be conflated

| Category | Example | Handling to specify |
|---|---|---|
| Format or framing errors | Invalid JSON | Reject per contract without exposing parser internals |
| Value validation | Seat count out of allowed range | Point out public field and fixable rule |
| Authentication or authorization | Missing credentials, cross-tenant access | Apply security policy; limit resource disclosure |
| Business error | Insufficient seats at booking time | Respond with business code and verified state |
| Technical error | Database or dependency unavailable | Never disguise as client input error |
| Indeterminate outcome | Operation sent but response lost | Reconcile before concluding failure or retrying |

Checking "ID is properly formatted" does not prove the caller may act on that object. Input validation also never replaces parameterized queries, output encoding, or sink-specific controls where data is used.

## 3. Specifying validation at the trust boundary

### 3.1. Limits before and during parsing

Oversized or deeply nested requests can exhaust resources before schema checks finish. Bound size, depth, item counts, and parsing rules per endpoint type.

OWASP emphasizes enforcing request and parser limits ahead of post-parse validation. See [OWASP Input Validation Cheat Sheet — Parse Safely, Then Validate](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html#parse-safely-then-validate).

Specify which representation limits apply to: raw network bytes, decompressed content, or parsed values. Never check only client-declared size headers while ignoring actual payloads.

### 3.2. Schemas and value domains must be explicit

| Property | Decisions to specify |
|---|---|
| Requiredness | How do missing fields, `null`, and empty strings differ? |
| Data types | Is string `"3"` accepted for integer `3`? |
| Numbers | Integer or decimal, range, scale, and overflow handling? |
| Strings | Length in bytes or characters, and whether normalized? |
| Lists | Maximum items, duplicates, and null elements? |
| Enums | Unknown values rejected or mapped by what rule? |
| Unknown fields | Rejected or ignored per schema and API version? |
| Cross-field rules | Inter-field conditions and scope of returned errors? |

If normalizing inputs, define the transformation and apply it consistently before evaluating the value that will actually be used. Never blindly trim or case-fold everything, especially secrets or case-sensitive identifiers.

Never cast types in ways that lose information prior to validation. For instance, a huge integer must never overflow into a small valid number after casting.

### 3.3. The server must enforce necessary checks

UI validation helps users correct data early. APIs, imports, background tasks, and cross-system messages still need validation per their trust boundaries and contracts.

Never rely on form attributes or DTO types alone to assume all inputs are safe. Inspect actual parser, binder, and validator configurations.

For server-managed fields like tenant, owner, price, or approval status, specify how extra client-supplied fields are handled. In this lesson's example, strict schemas reject unlisted fields; privilege-bearing data comes from trusted sources.

## 4. Business errors and information access rights

### 4.1. Checking order impacts security

An illustrative flow:

```text
Request bounds and protocol recognition
    → endpoint authentication
    → parsing and schema validation
    → resolve object within permitted scope
    → evaluate business rules against consistent state
    → apply mutation with consistency controls
    → respond per verified outcome
```

Exact ordering depends on architecture; parser-protection bounds must run early enough. What must hold is that data validation never replaces authorization, and business details are never returned to callers lacking rights to know them.

For example, external tenants must not deduce remaining seats in a private session via differences between "full," "closed," and "not found."

### 4.2. Errors can become information-probing channels

A message saying "email already has an account" can leak identity in disallowed flows. An internal duplicate-code error can likewise expose another organization's structure or records.

Projects must pick detail levels per case. For users authorized to manage a resource, specific conflict info helps. On sensitive public endpoints, design responses to curb unauthorized distinction.

Check statuses, error codes, content, headers, sizes, and timing behavior. Identical prose alone does not guarantee zero distinguishing channels.

### 4.3. Never infer business decisions from failing dependencies

If the system cannot read class status, never default to returning "class full" to simplify clients. If permissions cannot be verified, never fall through to allow just because input matched the schema.

Messages must separate unmet business rules from missing evaluation evidence. Operations teams also need accurate failure classes so they do not mismodify user data.

## 5. API response contracts and user messages

### 5.1. HTTP mappings must follow semantics

An illustrative mapping:

| Scenario | HTTP status choices in contract |
|---|---|
| Syntactically invalid JSON or request | 400 |
| Payload exceeds accepted limits | 413 |
| Unsupported content format | 415 |
| Syntactically valid content violating domain rules | 422 |
| Request conflicts with current resource state | 409 |
| Request header precondition like `If-Match` failed | 412 |
| Unexpected internal error or service unavailable | 500 or appropriate 5xx |

RFC 9110 defines 400, 409, 412, 413, 415, and 422; notably, 412 ties to header preconditions and 409 ties to state conflicts. See [RFC 9110, Section 15.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5).

There is no universal rule that all validation is 400 or all business errors are 409. Choose and document per scenario while keeping actual HTTP status consistent with any body `status` field.

Authentication and authorization have separate contracts. Never turn them into "invalid ID" field errors if that breaks semantics or weakens security controls.

### 5.2. Use stable codes and fixable details

Responses should let clients recognize failure classes via stable codes or types. Human prose may be localized, yet automation must never depend on parsing localized sentences.

For public fields, indicate the path and violated rule. Never return table names, internal columns, complex regexes, SQL, or stack traces.

Rejected input values rarely need to be echoed back. For passwords, tokens, or sensitive data, reflecting values creates extra leaks in UIs, logs, and support tools.

### 5.3. Bounding error lists

Aggregating multiple field errors helps users fix issues in one pass, yet requires bounds on error counts and response size. Never run expensive checks purely to assemble an exhaustive list unnecessarily.

Specify where cross-field or business errors appear. Never force every business error onto an arbitrary field, misleading clients into thinking editing that field will make it succeed.

If fewer errors than total are returned due to limits, signal truncation properly in the schema. Never let error lists become a way to enumerate out-of-scope resources or rules.

## 6. Validation and business-error response examples

### 6.1. Hypothetical context

A service lets users book seats in a learning session belonging to a tenant they may access:

```json
{
  "sessionId": "session-example-12",
  "seatCount": 2,
  "note": "Weekend study group"
}
```

In the example:

- `seatCount` must be an integer from 1 to 4.
- `note` is optional with a defined length cap.
- Each booker may hold at most one active reservation per session within the tenant.
- Tenant and booker come from server context.
- The session must be open for registration with sufficient seats when the mutation is accepted.

These are rules of the illustrative app, not universal standards.

### 6.2. Response for out-of-range seatCount

Suppose JSON syntax is valid, yet `seatCount` is 0. The example API chooses 422:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Invalid request data",
  "status": 422,
  "detail": "Check the indicated fields.",
  "instance": "urn:example:problem:request-83",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "pointer": "/seatCount",
      "code": "OUT_OF_RANGE",
      "message": "Seat count must be between 1 and 4."
    }
  ]
}
```

RFC 9457 permits extension fields in Problem Details. `code`, `errors`, and array fields are contract choices of this example, not mandatory fields for every API. See [RFC 9457, Section 3](https://www.rfc-editor.org/rfc/rfc9457.html#section-3).

URLs and IDs are synthetic values. Instance or request references grant no permission to view internal evidence.

### 6.3. Response for full session state

If the request is valid yet lacks seats after authorization passes, the API may choose 409:

```json
{
  "type": "https://api.example.test/problems/session-capacity-conflict",
  "title": "Cannot book in current state",
  "status": 409,
  "detail": "The session no longer has enough seats for this request.",
  "instance": "urn:example:problem:request-84",
  "code": "SESSION_CAPACITY_CONFLICT"
}
```

Actual HTTP status is also 409. Return no details about existing bookers or other tenants. Clients can offer reloading permitted state or picking another session instead of infinitely retrying the same request.

## 7. Business rules must be protected at mutation time

### 7.1. Pre-checks fail when state can change

Suppose only one seat remains. Two requests both read one seat left and create reservations. Each individually "validated successfully," yet total reservations can exceed capacity.

A verifiable requirement must state the invariant:

> Total reserved seats across active states never exceed capacity; a rejected request leaves no out-of-contract partial business mutations.

Enforcement mechanisms include locks, conditional updates, optimistic versioning, appropriate isolation, or other designs. Choose based on where state lives and test under real concurrency.

### 7.2. Transactions and data-store constraints

An illustrative flow for a single database:

```text
begin transaction

    read and lock session within permitted tenant per design
    verify registration is open
    verify sufficient seats remain
    verify active-reservation uniqueness condition

    update seat count
    create reservation
    write outbox for post-commit notifications if applicable

commit

return success only once transaction commit confirms per contract
```

This pseudocode explains responsibilities. It does not solve authorization races or out-of-transaction dependencies; real requirements must define check points and freshness per piece.

Unique, not-null, check, or foreign-key constraints enforce database-supported rules. PostgreSQL documents how constraints bound values and uniqueness in storage. See [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

Application-level "does not exist yet" checks never replace proper uniqueness constraints. For "one active reservation," designs must model state and tenant scope accurately rather than slapping on an ill-fitting unique index that breaks history or valid actions.

### 7.3. Constraint-error mapping must be controlled

A known constraint may map to a defined business conflict. Mappings must rely on stable, system-controlled info rather than parsing raw database messages out to clients.

Finish rolling back failed transactions before returning rejections. Never catch an error and keep writing inside a transaction already marked aborted.

Never map every database exception to "already exists" or "full." Lost connections, schema bugs, and permission errors need technical classification. Unknown errors must route through safe paths instead of masquerading as familiar business errors.

### 7.4. Out-of-transaction side effects

Emails, webhooks, partner requests, or distributed events may not roll back with the database. If validation or business errors happen after sending them, unintended side effects already occurred.

Define commit boundaries, execution order, outboxes, or orchestration mechanisms. If partial states are accepted by the product, define dedicated states and handling flows; never claim "no changes occurred" when untrue.

## 8. Retries, idempotency, and indeterminate outcomes

### 8.1. Guidance by error class

| Outcome | Appropriate action in example | What never to infer |
|---|---|---|
| Out-of-domain input | Fix data and resend | Resending identical values will succeed |
| State conflict | Re-read permitted state or pick alternative | Rapid infinite retries will solve it |
| Precondition header unmet | Fetch fresh version and resolve conflict per contract | Drop preconditions to overwrite everything |
| Missing permissions | Follow access-granting or valid auth flows if available | Swap IDs or tenants hunting allowed paths |
| Dependency failed before verified effects | Follow bounded retry policy | Every 5xx is safe to replay |
| Operation sent but response lost | Reconcile or use idempotency per contract | Immediately issue a fresh operation to replace it |

Time of error reception and execution state are distinct facts. Post-commit timeouts must never be interpreted as guaranteed non-execution.

### 8.2. Idempotency contracts need clear scope

For creating reservations, projects can use idempotency. Specify scope by caller, tenant, and operation type; how keys bind to request intent; retention duration; and which outcomes are recorded.

If the same key arrives with different payloads, enforce an explicit conflict rule rather than silently running a new command. Conflict notices must not echo full prior payloads outside need or permissions.

Test concurrent requests sharing a key. Merely "having a key header" does not prevent duplicates if key reservation and business execution are uncoordinated.

For validation or business rejections, contracts must state how editing payloads affects old keys. Clients need to know when they are submitting a new intent versus reconciling an unknown prior operation.

### 8.3. Never alter security decisions during retries

Retries must still obey permission checks, resource limits, and current contract rules. A prior failure never grants permission to skip authorization or constraints next time.

If reusing recorded results for the same operation, reading that result also requires authorization. Never let holders of a key or request ID read another principal's reservation.

## 9. Structuring error models and logging

### 9.1. Normalizing at the right boundary

A design may separate:

- Parse or validation errors per input contract.
- Explicitly identified business outcomes.
- Authentication and authorization denials.
- Technical errors or indeterminate outcomes.
- Mappers to public responses, operator events, and audits per audience.

Not every business error needs to be modeled as an exception. Structured result types work too; what matters is that callers cannot ignore outcomes and data state stays protected.

Boundary catch-alls are the last line of defense for unexpected errors. They do not replace classifying known or detail-disclosable cases.

### 9.2. Never let mapping misrepresent reality

Serialization errors while building responses can occur post-commit. If handlers emit "validation failed" or "reservation not created," clients get misled about state.

Define what handlers know about transaction state. Response-emission errors may need reconciliation references; never pretend to roll back committed work by changing message prose.

Likewise, an HTTP success status carrying an `error` body misleads clients in APIs using HTTP statuses to signal failure. Contracts must stay consistent with the service's communication model.

### 9.3. Recording sufficient evidence while minimizing data

Operational events can hold error code, action type, permitted tenant reference, request reference, check group, and job state. Avoid logging raw bodies or every rejected field value.

Validator or exception messages can hold inputs, constraint names, SQL, or internals. Apply per-audience extraction and formatting rules before sending to logs, traces, or support tools.

Routine typos are not security incidents requiring pages. Resource-probing patterns, unauthorized attempts, or abnormal error spikes need separate detection policies. Preserving classification avoids hiding real incidents while curbing operational noise.

## 10. Resource bounds and complex flows

### 10.1. Expensive checks need bounds

Regexes can take excessive time on certain inputs. Existence checks across dependencies, reading many objects, or file checks can create heavy load.

Cap size before expensive checks, item counts, external calls, execution time, and total returned errors. A request eventually returning 4xx can still exhaust resources first.

Existence checks during validation must also obey permission scope. Never let a public validation API become an oracle to query every ID in the system.

### 10.2. Bulk requests and partial errors

If APIs accept multiple items, pick a contract: all-or-nothing atomic, or per-item results with managed partial mutations.

Specify per-item authorization, cross-item dependencies, ordering, rollbacks, retries, and quotas. One unauthorized item must not leak details about out-of-scope resources inside the error list.

If some items succeeded, responses must not imply the whole batch had zero effect. Idempotency and reconciliation need enough granularity to avoid recreating succeeded items.

### 10.3. Multiple channels must uphold the same invariants

Web UIs, mobile APIs, imports, and workers may format errors differently yet must protect the same core business rules. Never fix only a controller validator while letting imports write bad data straight through.

When one channel gets an explicit business exception, that exception needs clear authority and policy. Never let the label "internal job" become an excuse to skip checks by default.

## 11. Sample measurable requirements and verification matrix

### 11.1. Assumptions for the reservation service

The hypothetical project chooses:

- Accept only JSON matching published schema; unlisted fields rejected.
- Body at most 64 KiB after content decoding per endpoint config; parser caps depth at 8 and item counts per schema.
- `seatCount` is integer 1–4; `note` at most 300 Unicode characters under an agreed counting rule.
- At most 20 field errors returned; error responses at most 8 KiB UTF-8.
- Invalid-input failures create no reservations, holds, or out-of-contract business notices.
- Two concurrent requests for the final seat cannot both commit reservations exceeding capacity.
- Every public error class defines stable code, HTTP mapping, schema, and disclosure policy in the catalog.

**Numbers are illustrative assumptions, not mandatory limits from OWASP or HTTP.** For compressed content, proxies and parsers need limits to prevent resource exhaustion before post-decode bounds run.

### 11.2. Matrix of requirements and evidence

| ID | Risk | Concrete requirement | Acceptance evidence |
|---|---|---|---|
| VB-01 | Bypass checks by calling API directly | Server enforces schema and domains on all in-scope channels | Skip UI validation and send missing fields, bad types, boundary values; zero out-of-contract mutations |
| VB-02 | Exhaust resources before validators run | Bound body size, parser, item counts, and expensive checks | Requests over 64 KiB, excessive nesting, and huge lists handled at right layer limits |
| VB-03 | Grant rights via client data | Tenant, actor, and admin fields never sourced from self-asserted payloads | Injecting owner, tenant, or approval status grants no rights; schema enforces policy |
| VB-04 | Probe resources via business errors | Check scope before returning business details | External tenants cannot infer capacity, status, or bookers via specified test responses |
| VB-05 | Exceed capacity concurrently | Coordinate checks and writes to preserve invariant | Two valid users concurrently book final seat: at most one reservation succeeds; seat count and state match |
| VB-06 | Duplicate reservations | Enforce uniqueness suited to state and scope | Concurrent requests for same principal and session never exceed allowed active reservations |
| VB-07 | Partial effects on denial | Roll back or manage partial state per contract; coordinate out-of-transaction effects | Failure after seat hold leaves no bad data; emails/events never confirm uncommitted success |
| VB-08 | Technical errors disguised as input errors | Map only known cases; others route through safe technical branch | Database loss, schema bugs, and timeouts never return "invalid seatCount" or "already exists" |
| VB-09 | Input and internal detail leaks | Responses and telemetry carry only approved fields | Test data with secrets, HTML strings, and SQL-like text never reflected raw outside permitted scopes |
| VB-10 | Clients misinterpret errors | Consistent codes, HTTP statuses, and schemas; translations preserve machine meaning | Test mappings, locales, fallbacks, and unknown codes without parsing prose |
| VB-11 | Retries duplicate effects | Idempotency and `UNKNOWN` handling define contract, authz, and reconciliation | Lost post-commit response, same-key resend, and altered-body same-key create no out-of-rule effects |
| VB-12 | Bulk or imports bypass invariants | Channels keep shared rules; partial errors reflect exact effects | Induce fault on one bulk item and import rows; per-item state, rights, and outcomes match contract |

Each requirement must identify architectural enforcement points, owners, and retained evidence. Verifications must inspect both responses and business state.

### 11.3. Acceptance criteria for validation

```gherkin
Given a user permitted to access the session
When a syntactically valid JSON request has seatCount equal to 0
Then the API returns HTTP 422 per the example contract
And code is VALIDATION_FAILED
And the field error points to /seatCount with code OUT_OF_RANGE
And no reservation, hold, or success notice is created
And the response does not reflect raw payloads
```

### 11.4. Acceptance criteria for concurrency

```gherkin
Given the session is open with only 1 seat remaining
And two different bookers are both authorized
When two valid requests concurrently request 1 seat
Then at most 1 new reservation commits
And the unaccepted request receives a conflict result per contract
And remaining capacity never goes negative or exceeds limits
And zero success effects occur for the rejected request
```

These are criteria for building project tests, not claims that any real system passes them.

## 12. Change management and common specification mistakes

### 12.1. Testing meaningful boundary cases

Test data should cover missing fields, `null`, empty strings, boundary values, integer overflows, Unicode, duplicates, extra fields, cross-field rules, and oversized payloads.

Include state changes between read and write, duplicate requests, rollbacks, post-commit errors, dependency outages, and unauthorized users. Testing one bad request and one good request misses critical security properties.

Avoid storing real sensitive data in test logs or reports. Use synthetic marked values to verify leakage within scope.

### 12.2. Validation and error contracts must evolve by version

Changing domains, normalization rules, required fields, or business states can break previously valid clients. Assess compatibility and update schemas, docs, messages, and tests.

Shifting transaction boundaries can move an error previously meaning "no effect" to post-commit. Re-evaluate error mappings and retry guidance under the new reality.

Never silently change the meaning of an existing code. Clients need safe handling for unknown codes without inferring success or re-running side effects.

### 12.3. Specification phrases needing clarification

| Vague phrase | What to add |
|---|---|
| "Validate all inputs" | Schemas, domains, normalization, parser bounds, and trust boundaries |
| "Business errors return 400" | Per-case semantics, stable codes, statuses, and fix/reconciliation guidance |
| "Process if ID is valid" | Object permissions, tenant scope, and business preconditions |
| "Check remaining seats before writing" | Consistency mechanism and invariants under concurrent requests |
| "Catch DB error as already exists" | Known constraints, rollbacks, and unclassified technical error branch |
| "Retry if unsuccessful" | Effect state, idempotency, and indeterminate outcomes |
| "Return all field errors" | Error count limits, knowledge permissions, and reflection prohibitions |
| "Invalid data cannot hurt the system" | Business effects, parser resources, dependencies, logs, and copies |

A specification for validation and business errors must connect **input contract → access permissions → business rules and state → consistency protection → per-audience response → retries and reconciliation → test evidence**. This chain enables rejecting invalid conditions while preserving data integrity and security boundaries as required.
