# Rejecting Invalid Input Early — Early invalid-input rejection

## 1. "Early" must be anchored to a processing milestone

An API returning an error for bad data does not automatically protect the system properly. If it reads an entire huge body before checking size, memory has already been consumed. If it reserves inventory before discovering a negative quantity, warehouse state has already been mutated.

**Rejecting invalid input early** means detecting and halting bad data at the earliest point where enough information exists to decide, before that data incurs the costs or side effects the security requirement seeks to prevent.

No single location can perform every check:

- Actual size must be bounded while reading data.
- Structural depth must be bounded as the parser traverses the structure.
- Field value domains are checked after confirming type and representation.
- Object access control requires identity and target object context.
- Resource availability may need confirmation at state-update time.

Therefore, "validate right at the start of the request" is still too vague to implement. A verifiable requirement must state **what is checked, where, before which work, and what must stop upon failure**.

Compare:

> Vague: The system must reject invalid input as early as possible.

> Concrete: For inventory reservation requests, if `quantity` is not an integer from 1 to 100, the server must return an error before reading inventory data, creating a reservation, or emitting reservation events. The error outcome must neither decrement stock nor create a reservation.

The second phrasing establishes observable evidence: alongside the error response, dependency calls and state changes can be observed. It also separates field checks from business conditions checked later.

This lesson uses an inventory reservation service as an example. Endpoints, limits, requirement IDs, and error codes below are illustrative choices, not mandatory thresholds for every system.

## 2. Distinguish fail fast, fail closed, and fast response

Three ideas are often conflated:

| Concept | Core question | Example |
| --- | --- | --- |
| Fail fast | Once validity is known impossible, does downstream work stop? | Invalid quantity skips calling inventory |
| Fail closed | When security conditions cannot be confirmed, does the system refrain from granting the operation? | Cannot verify permission, so do not reserve |
| Fast response | Within what time budget does the caller receive a result? | Read deadlines on request reads and dependency calls |

A `return error` statement stops the current thread yet does not stop an already-launched parallel task. Nor does it undo an already-sent message.

Similarly, if the authorization service times out, the system must not assume "caller has permission." However, that also does not prove the caller's input is invalid. Stop the operation and classify the operational error accurately instead of turning every failure into `INVALID_INPUT`.

"Fast response" does not mean checking all data with superficial rules. A quick success response that skips authorization or business conditions fails fail-closed requirements.

In requirements documents, list all three goals separately: stopping point, prohibited continuation conditions, and time budget. They are related yet do not substitute for one another.

## 3. Identifying costs and side effects to protect against

To tell whether a check runs too late or early enough, first list what work should not happen for invalid input.

Suppose the service exposes `POST /inventory-reservations`, receiving:

~~~json
{
  "sku": "BOOK_101",
  "quantity": 2
}
~~~

Tenant and caller identity come from server-verified authentication context, not an arbitrary `tenantId` field in the body.

Milestones of concern include:

| Work | Cost or impact | Precondition required beforehand |
| --- | --- | --- |
| Body buffering | Consumes memory proportional to bytes read | Size limit enforced during reading |
| JSON parsing | Consumes CPU, memory, and stack depth per implementation | Bounded body; parser structural limits |
| Field mapping | Allocates objects and may coerce types | Schema and type policy defined |
| Catalog or stock read | Consumes connections, I/O, and dependency quota | Local field checks passed |
| Stock reservation | Mutates business resource | Identity, permissions, and business conditions ensured |
| Create reservation | Persists user-observable state | Required invariants enforced |
| Emit success event | Triggers processing in other systems | Business change succeeded per consistency design |

Not every write operation is a strictly forbidden side effect. Rate-limit counters, telemetry, or audits of rejected requests may still be recorded per policy. Requirements must distinguish them from business data writes.

For example, "no writes whatsoever" can conflict with audit requirements. More accurate phrasing is:

> Requests rejected for invalid input must not create reservations, decrement inventory, or emit reservation-succeeded events; security telemetry may be recorded per agreed policy.

## 4. Placing stopping points along the data path

An illustrative flow can be structured as follows:

~~~mermaid
flowchart TD
    A[Receive request] --> B[Enforce protocol controls and read budget]
    B --> C[Bounded body read]
    C --> D[Parse and validate structure]
    D --> E[Validate local values]
    E --> F[Verify permissions and data-dependent conditions]
    F --> G[Execute consistent business mutation]
    G --> H[Return success]
    B -->|Fail| R[Controlled rejection]
    C -->|Fail| R
    D -->|Fail| R
    E -->|Fail| R
    F -->|Fail| R
~~~

The diagram depicts the payload's path. Caller authentication and some endpoint-level access checks can occur before reading the body or interleave per architecture. Never interpret the diagram as requiring identity checks only after parsing.

Several ordering principles help:

**Block before the cost you want to prevent.** Checking string length after buffering the whole body fails to protect body-buffering cost.

**Check only when sufficient context exists.** You cannot verify whether a caller may operate on a SKU solely from the SKU's regex.

**Prefer local conditions before expensive dependencies when safe.** For requests passing appropriate access policies, negative quantities can be rejected without calling catalog services.

**Do not leak information via error ordering.** Sensitive endpoints may require returning authentication or access errors before validation details. Ordering must follow security policy, not CPU cost alone.

**Re-check mutable state at the point of update.** Prior inventory reads do not guarantee stock remains available when executing the reservation.

OWASP recommends enforcing request limits before buffering or parsing, then validating values before business processing and storage. This separates parser-protecting controls from post-parser validation. [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

## 5. Input contract for the example

To operationalize "early," suppose the reservation API has this contract:

| Component | Illustrative rule |
| --- | --- |
| Media type | JSON body with endpoint-supported media type |
| Content encoding | Compressed bodies not supported on this endpoint |
| Body | Maximum 8,192 content bytes before parsing |
| String encoding | Valid UTF-8; do not silently substitute bad bytes with replacement chars |
| JSON root | Single object |
| JSON depth | Maximum 4 containers; root counts as level 1 |
| Field names | `sku` and `quantity` only; no duplicate field names |
| `sku` | ASCII string, length 1–64, full match `[A-Za-z0-9][A-Za-z0-9_-]{0,63}` |
| `quantity` | JSON integer token per parser policy, value `1–100` |
| Missing/null | Both fields required and reject `null` |
| Type coercion | Do not auto-convert strings, booleans, or decimals to quantity |

Under this contract, `"quantity": "2"` must be rejected. If a mapper auto-converts the string to `Integer` and the validator checks only `[1, 100]`, the system loses the evidence needed to enforce the source-type rule.

Extra fields like `tenantId` or `approved` must also be rejected at the structural layer. Never let them enter business objects and hope services ignore them properly.

If the body exceeds limits, do not continue parsing just to collect all field errors. If the body is within bounds yet has `quantity = 0`, the system must not call the inventory service to ask whether stock is sufficient.

The 8,192-byte limit does not replace request read deadlines. A very slow client can still tie up resources even with small payloads. The service needs time budgets or slow-connection policies at the HTTP layer.

OWASP REST Security also requires publishing supported media types, rejecting unsupported content types, and setting request size limits. [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

## 6. Limits must be enforced before dangerous work

### 6.1. Do not read everything before checking size

The following puts the right condition in the wrong place:

~~~java
byte[] bytes = body.readAllBytes();
if (bytes.length > MAX_BODY_BYTES) {
    throw new PayloadTooLarge();
}
~~~

Even if it eventually rejects, it lets the application read and allocate the entire content before applying the limit.

An illustrative Java helper can read at most `limit + 1` bytes to distinguish "at limit" from "over limit":

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class BoundedReservationBody {
    private static final int MAX_BODY_BYTES = 8192;

    public static byte[] read(InputStream body) throws IOException {
        Objects.requireNonNull(body, "body");

        byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
        if (bytes.length > MAX_BODY_BYTES) {
            throw new PayloadTooLarge();
        }

        return bytes;
    }

    public static final class PayloadTooLarge
            extends RuntimeException {
        public PayloadTooLarge() {
            super("PAYLOAD_TOO_LARGE");
        }
    }
}
~~~

This helper illustrates a small bounded-buffer body. It does not replace an HTTP server, JSON parser, or connection manager. The stream passed in must be the content stream of **exactly one request** managed by the HTTP layer, not a raw socket carrying multiple messages.

`readNBytes(n)` may block until reading `n` bytes, reaching EOF, or encountering an error. It does not enforce a read deadline or close streams on its own. `available()` is only an estimate of non-blocking readable bytes, not a reliable body length to use as a limit. [Java SE 21 — InputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html).

Therefore, pair the helper with I/O-layer timeouts. On rejection, the HTTP layer handles any remaining body or terminates the stream/connection per protocol rather than draining unbounded bytes just to reuse connections.

If the framework already buffered the whole request before calling the helper, the helper can no longer protect that buffering cost. Place limits at the component reading data initially.

### 6.2. Read actual bytes, do not trust headers alone

You can reject early based on declared size exceeding the limit, yet must still cap actual bytes read. A request may arrive via mechanisms that do not provide total length upfront before reading.

Processing layers must align on framing per the protocol used. Business validators should not re-implement framing-header logic or patch up ambiguous requests to keep going.

If an endpoint supports compression, bound resources at decompression as well—such as decompressed content size and processing budget. Checking only after full decompression completes is too late to protect that step. The current example disables compressed bodies to keep the contract simple.

### 6.3. Parser limits before field validation

An annotation on `quantity` runs only after the mapper constructs an object. It cannot protect the parser from excessive nesting depth or huge tokens.

Parser requirements must be configured where parsing starts: depth limits, token-length limits if needed, duplicate-field policies, and supported structures. Never turn parse errors into an empty object and let services fill defaults.

## 7. Halting the flow before business side effects

Consider an out-of-order flow:

~~~text
1. Read entire body.
2. Map request.
3. Create temporary reservation.
4. Call inventory service to reserve stock.
5. Check whether quantity is in [1, 100].
6. If invalid, return error.
~~~

This flow might return the right error response yet already created data and called dependencies. If rollback fails to cover the inventory service, the reservation hold may linger.

A better-bounded flow:

~~~text
1. Enforce protocol, access, and read-budget controls appropriately.
2. Read bounded body.
3. Strictly parse JSON and check structure.
4. Validate sku and quantity locally.
5. Verify resource permissions and current data conditions.
6. Reserve stock and create reservation per chosen consistency mechanism.
7. Emit success signal per transaction/event design.
~~~

This is ordering pseudocode, not a complete transactional implementation. Steps 5 and 6 must be designed to avoid gaps between state check and update.

In application code, watch for places that can cause unexpected side effects:

- Constructors or mappers calling repositories.
- Validators calling external services even when local conditions already failed.
- Filters emitting business events before controller decisions.
- Parallel tasks starting stock holds before validation finishes.
- Handlers catching exceptions yet continuing subsequent processing blocks.
- A "check" step that actually executes a mutating call in another system.

Naming a method `validate` does not guarantee it causes no mutations. Component contracts must state which calls are read-only and which perform mutations.

A helpful design constructs business commands only after local checks pass, then requires services to execute commands through necessary permission and state checks. Still, a command type name is no security guarantee if other call paths can construct invalid data.

## 8. Stopping early does not mean reporting only one error

There are two separate decisions:

1. Continue business work after knowing the request is invalid?
2. Collect a few more field errors to help the caller?

The system can stop business execution early while still returning multiple field errors within a small, safely parsed body.

For example:

~~~json
{
  "sku": "",
  "quantity": 0
}
~~~

Once body and structure pass limits, the validator can report both empty `sku` and out-of-range `quantity`. It still must not read inventory or create a reservation.

An illustrative policy:

| Error type | Behavior |
| --- | --- |
| Body or structure exceeds budget | Stop immediately, do not scan for all field errors |
| Unauthenticated or unauthorized at endpoint level | Follow access policy; omit sensitive validation details |
| Multiple local field errors in bounded body | Allow collecting up to two errors |
| Dependency check failure | Halt downstream dependency steps; classify error accurately |
| Request known unexecutable | Do not start business operations |

If collecting errors, both error count and work performed must be bounded. Never scan millions of items just to pack every error into the response.

Error ordering should also be deterministic if clients depend on it. However, returning the first error never proves unchecked fields are valid.

## 9. Input errors, permission errors, and dependency errors must be classified accurately

Suppose `quantity = 2` and `sku` has valid shape, yet the authorization service is unreachable. The system does not yet know whether the caller may perform the action. It must refrain from reserving stock, yet must not conclude the input is invalid.

A classification table for the example:

| Scenario | Classification | Primary behavior |
| --- | --- | --- |
| Malformed JSON or wrong field type/range | Invalid input | Return contract error; skip business operations |
| Body exceeds limit | Content exceeds ingestion policy | Stop reading/processing per HTTP mechanism |
| Unsupported media type | Unsupported representation | Do not try another parser to "guess" content |
| Caller unauthorized | Access denied | Do not execute; respond per disclosure policy |
| Insufficient stock at execution | Business state conflict | Do not create successful reservation |
| Required service temporarily unavailable | Dependency failure | Do not allow by default; return operational error |
| Unexpected programming bug | Server error | Controlled response, internal diagnostics |

In the illustrative API, the team might pick `400` for bad input, `413` for oversized bodies, `415` for unsupported representations, `409` for inventory conflicts, and `503` when essential dependencies are unavailable.

HTTP distinguishes bad requests, oversized content, unsupported representations, and server errors. Exact mappings must be locked in the API contract rather than collapsing everything into one error code. [RFC 9110 — HTTP Semantics, Section 15](https://www.rfc-editor.org/rfc/rfc9110.html).

If a request simultaneously has an oversized body and lacks authentication, response precedence should not be guessed from the table. The project must publish priority rules for blocking points, preserving resource limits while avoiding information leaks.

Responses must not include stack traces, class names, internal paths, or raw dependency errors. Diagnostic details stay server-side per logging policy. [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html).

## 10. Cases that cannot be fully checked at the start of the flow

### 10.1. Concurrently changing state

Reading 5 units remaining does not guarantee 5 units remain when the reservation executes. Two valid requests can contend on the same resource.

Early checks eliminate requests guaranteed to fail, yet the invariant "do not reserve past stock" must be protected at update time using an architecture-appropriate consistency mechanism.

Do not hold database transactions open longer than necessary merely to span slow request reads. Static checks should generally finish before holding transactional resources; dynamic state checks must still sit inside the operation-protection boundary.

### 10.2. Asynchronous processing

For messages, producer validation does not mean consumers can trust every message. Consumers need stopping points before their own side effects.

Permanently invalid messages should generally not retry infinitely like transient network errors. Design must define classification, quarantine or dead-letter handling, retry limits, and access controls for quarantine storage.

If storing payloads in quarantine, consider sensitive data, size caps, and retention periods. "Send to dead-letter queue" does not solve the security of retained data on its own.

If two processing branches run in parallel, a validation failure in one does not automatically cancel the other. Requirements must place barriers before branches are allowed to produce side effects; cancellation is a helper, not a rollback of completed operations.

### 10.3. Multi-line imports and streaming

For batch import files, pick one contract clearly:

| Contract | When a line near end of file fails |
| --- | --- |
| All or nothing | Earlier lines' business changes must not be published as complete |
| Partial acceptance | Valid lines can persist under explicit rules; results report which lines succeeded/failed |

If choosing all-or-nothing, bounded staging before apply may be needed. Staging must be separated from accepted business state and include cleanup workflows.

If choosing partial acceptance, never return a generic error making users think zero lines succeeded and re-import the whole file causing duplicates. Idempotency and per-line reporting must accompany the design.

The "reject early" principle still applies per work unit, yet cannot substitute for whole-batch atomicity boundary decisions.

## 11. Specifying as verifiable requirements

An illustrative requirement set:

| ID | Requirement | Stopping point and evidence |
| --- | --- | --- |
| EARLY-001 | Cap actual body at 8,192 bytes before parsing | Over-limit bodies never invoke the business parser |
| EARLY-002 | Enforce structural limits during parsing | Depth over 4 halts inside parser, before constructing DTOs |
| EARLY-003 | Reject invalid types and value ranges before reading inventory | `quantity = 0`, `101`, or strings yield zero inventory reads |
| EARLY-004 | Do not silently fix bad data to continue | Never default invalid quantities or truncate oversized SKUs |
| EARLY-005 | Rejected requests produce no business side effects | Zero reservations, zero stock decrements, zero reservation-succeeded events |
| EARLY-006 | Do not bypass permissions when verification fails | Auth dependency failure never results in a reservation |
| EARLY-007 | Halt downstream processing after rejection decision | No business write tasks launched from failure branches |
| EARLY-008 | Return bounded, accurately classified errors | Never turn dependency timeouts into success or generic input errors |
| EARLY-009 | Enforce request read time budgets independent of size | Small requests trickled past deadline trigger configured timeout |
| EARLY-010 | Emit telemetry pinpointing rejection stage | Logs/metrics record stage and rule ID from finite set, omitting full payloads |

EARLY-001 must be interpreted accurately: the example's parser runs after a bounded buffer helper, so oversized bodies never reach that parser. In a streaming parser architecture, the equivalent condition is that the parser consumes no bytes past budget and creates no side effects; do not mechanically copy call-count assertions from buffered designs.

For EARLY-003, "zero inventory reads" does not forbid necessary authentication calls beforehand. Requirements must name which business dependencies are protected rather than treating all I/O identically.

Deadline conditions must have concrete values chosen for load, deployment environment, and endpoint type before sign-off. Numbers must not be copied from a tiny example onto large uploads or long streams.

## 12. Evidence must cover what did not happen

A `400` response tells only that the client received an error. It does not prove the service blocked early.

For sign-off, observe:

- Which work ran before rejection.
- Which dependency calls were never executed.
- Which business state remained untouched.
- Whether pending or active tasks were controlled.
- Whether responses and telemetry matched the contract.

The matrix below is a test specification for the example, not executed results:

| Case | Condition | Required outcome and evidence |
| --- | --- | --- |
| T01 | Valid body, `quantity = 1` | Passes local validation; succeeds only if later checks pass |
| T02 | Validly structured body of exactly 8,192 bytes | Passes size limit |
| T03 | 8,193-byte body | Rejected; downstream parser after buffer never invoked |
| T04 | Total body length unknown upfront | Actual bytes-read limit still holds |
| T05 | Small body exceeding depth 4 | Parser stops at limit; no reservation created |
| T06 | Malformed JSON or duplicate field names | Controlled rejection; no valid DTO proceeds |
| T07 | `quantity = 0` or `101` | Zero inventory reads, zero holds |
| T08 | `quantity = "2"` or `null` | Type/null rejection, not coerced to valid value |
| T09 | SKU past length limit | No unnecessary deep regex/parsing, zero inventory reads |
| T10 | Inject `tenantId` or `approved` | Reject extra fields; never mapped to privileges or state |
| T11 | Authorization dependency times out | No hold created; classified as dependency/operational error |
| T12 | Caller unauthorized for SKU | No hold created; response follows access policy |
| T13 | Two requests race on last remaining stock | No oversell; state check protected at update operation |
| T14 | Validation fails in parallel processing flow | No branch allowed to produce side effects prior to barrier |
| T15 | Client disconnects mid-body | Do not create reservation from unconfirmed payload |
| T16 | Error occurs after operation commits | Never mislabel as pre-processing validation error; handle retry/idempotency per contract |
| T17 | Bad input contains sensitive data or control chars | Response/logs omit full input |
| T18 | Small request trickled past deadline | I/O timeout/cancellation occurs; business logic never runs |

To construct T02, JSON whitespace can pad up to exact byte count without changing object values. For T03, verify both the response and that the parser did not run in the illustrative buffered implementation.

In unit tests, test doubles or spies can assert zero business calls. In integration tests, inspect reservations, stock, and event emitters over a system-appropriate observation window.

Never use "event not immediately visible" as sole evidence in async systems. Provide traces or checkpoints showing no success work item was enqueued for emission.

An error discovered after commit cannot be renamed "rejected input early." That scenario requires separate consistency, recovery, and idempotency mechanisms.

## 13. Telemetry and anti-patterns to avoid

A rejection event may look like:

~~~json
{
  "event": "request_rejected",
  "route": "POST /inventory-reservations",
  "stage": "FIELD_VALIDATION",
  "ruleId": "EARLY-003",
  "reason": "QUANTITY_OUT_OF_RANGE",
  "requestId": "server-generated-id"
}
~~~

`stage` and `ruleId` pinpoint where data was stopped. There is no need to log full bodies or auth credentials to prove a quantity fell out of domain.

Metrics should use finite label sets like route, stage, and reason code. Avoid arbitrary SKUs or full exception messages as labels. Bound telemetry volume too so waves of invalid requests do not overload logging systems.

Common anti-patterns:

**Frontend-only validation.** Callers can send requests directly. Server-protecting stopping points must run server-side and across corresponding entry paths.

**Read everything then check.** Size conditions running after buffering are late observations, offering no protection to the buffering step.

**Create "temporary" records before asking if the request is valid.** Temporary data may already be read by other jobs or trigger events. If staging is required, enforce explicit boundaries and do not treat it as accepted business state.

**Catch all exceptions and return `INVALID_INPUT`.** This hides dependency failures or code bugs, causing retries and operations to misdiagnose root causes.

**Ignore errors to preserve availability.** If authorization cannot run, proceeding to reserve stock is not an availability strategy compliant with security requirements.

**Auto-fix and continue.** Turning negative quantities into `1`, truncating long data, or dropping extra fields is permitted only if published in the contract; never treat it as rejection.

**Launch writes in parallel with validation.** A fast error return cannot recall an operation already completed on another branch.

**Try to check everything upfront then skip protection at update time.** Early checks do not replace oversell constraints or dynamic state checks at execution time.

"Reject invalid input early" achieves value when each failure binds to a concrete stopping boundary. Designs must demonstrate bad data stops before protected costs, rejected operations cause no business side effects, and errors respond clearly without leaking unnecessary content.
