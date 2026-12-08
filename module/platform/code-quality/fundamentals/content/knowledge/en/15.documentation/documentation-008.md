# Error Messages and Diagnostic Guides

In the `CODE_QUALITY_FUNDAMENTALS` module, code quality is viewed through properties that make software **reliable, understandable, and easy to change**. Within the **Documentation** chapter, error messages and diagnostic guides are part of that quality: when the system runs into trouble, users need to know what to do, API integrators need to know what the response means, and developers and operators need enough evidence to find the root cause without exposing sensitive data.

A message like "An error occurred" helps nobody decide the next step. Yet dumping raw `NullPointerException`, SQL statements, and stack traces to users is no solution either: it is confusing and can expose internal structure. Good design **separates action-oriented user messages from technical investigation data**, connecting them via stable error codes and correlation identifiers.

Consider a scenario where a user confirms an order yet the payment provider fails to respond before the timeout. The system **cannot tell for sure** whether the payment succeeded. Returning "Payment failed, please pay again" could cause the user to be charged twice. A better response is "Unable to confirm payment outcome yet. Please check your order status before trying again", paired with a reference ID for support lookup. In internal logs, the system records call timestamp, masked transaction ID, provider, timeout type, and reconciliation state.

After this lesson, you will be able to:

- Distinguish **user-facing messages**, **API error contracts**, **technical logs**, and **diagnostic runbooks**.
- Write messages stating the situation, impact, safe next action, and limits of what the system knows.
- Choose machine-processable error codes, HTTP statuses, and correlation IDs appropriately.
- Design logging with sufficient context without leaking secrets, personal data, or security internals.
- Create diagnostic guides containing verification steps, decision branches, stop conditions, and escalation paths.
- Test error messages and error documentation as part of the software quality contract.

## 1. Error Messages Have Multiple Audiences

One error may need different presentations depending on where it is encountered:

| Audience | What They Need to Know | Appropriate Form | What to Exclude |
| --- | --- | --- | --- |
| **End user** | What did not complete, whether data was saved, what to do next | Clear UI phrasing; support reference ID when needed | Stack traces, DB table names, framework errors |
| **Integrating API app** | Stable error category, actionable status, whether retryable | HTTP status, error code, structured detail fields, request ID | Dependence on localized display text |
| **Developer** | Execution path, relevant inputs, failed step, root exception | Structured logs, traces, metrics, code links | Secrets, redundant data, duplicate logs |
| **Operator / support** | Impact scope, where to check first, mitigation and escalation steps | Runbook with conditions and evidence to gather | Arbitrary instructions to retry side-effecting transactions |

**A single message does not need to serve all four audiences simultaneously.** Instead, have them share an *event identifier*, *error code*, and *behavioral contract*. Display wording can vary by language, while machine-readable error codes must remain stable enough for integrating programs to handle.

### Four Information Layers of an Incident

```mermaid
flowchart TD
    A["Business operation encounters issue"] --> B["Classify error per contract"]
    B --> C["User: message and guidance"]
    B --> D["API: status, code, requestId"]
    B --> E["Logs/traces: controlled technical context"]
    E --> F["Runbook: verify, mitigate, escalate"]
    D --> F
```

For instance, an "out of stock" error is usually an **expected business case**, not an infrastructure incident. Users see the suggested action "Reduce quantity or choose another product"; the API returns a code such as `INVENTORY_INSUFFICIENT`. Logs can record a business event at an appropriate level without a stack trace. Conversely, a DB access failure is a technical incident: users receive a safe message, the API returns its own error code, and operations need traces and root causes.

## 2. What Questions Must a Helpful Error Message Answer?

Good messages do not need to be long. For user-impacting behavior, check four factors:

1. **What happened?** Identify whether the operation failed, is pending confirmation, or only partial data is unavailable.
2. **What is the consequence or current state?** Was the order not created, was data saved as draft, or is payment outcome undetermined?
3. **What can the user safely do?** Fix an input field, check status, wait and look up, retry under allowed conditions, or contact support.
4. **How to reference the incident?** When support is needed, display a copyable correlation reference ID rather than asking users to remember exact timestamps or send sensitive info.

Not every error needs all four parts on one line. "Quantity must be greater than 0" is enough for a simple form input. For a payment transaction with an unknown result, users need safe guidance and a lookup ID.

| Poor Message | Why Insufficient | Better Message |
| --- | --- | --- |
| "Error 500" | Fails to say what is affected | "Could not load orders right now. Please try again later. Reference ID: ..." |
| "Invalid input" | Omits field and rule | "Product quantity must be a whole number greater than 0." |
| "SQL constraint violation" | Leaks technical detail without guiding action | "This order ID is already in use. Please check existing orders before creating a new one." |
| "Payment failed. Click again now!" | Risks double charging when outcome is unclear | "Unable to confirm payment yet. Please check order status before retrying." |
| "You did it wrong" | Unnecessary blame and no guidance | "File exceeds the 10 MB limit. Please choose a smaller file." |
| "Request timed out at com.example..." | Leaks implementation; user cannot act on it | "Request is taking longer than expected. Please check status before resubmitting." |

### Expressing the Right Level of Certainty

Choose wording reflecting what the system *truly knows*:

- **Confirmed:** "Order was not created because quantity exceeds available stock."
- **Indeterminate:** "Cannot confirm yet whether the transaction completed."
- **In progress:** "Syncing data; new results may not appear yet."
- **Rejected by policy:** "Account lacks permission to perform this action."

Never claim "nothing was changed" if the operation might have committed before the connection dropped. Also never state "try again in 1 minute" without guaranteed recovery timing or policy backing it up.

### Messages Should Not Substitute for UI Structure

For form validation errors, place messages next to the offending field with clear labels, link from an error summary on long forms, and preserve user-entered values when safe. For screens awaiting async operations, display appropriate status and actions instead of showing a toast that disappears before users read it.

Messages must be accessible: do not rely solely on red color or icons; combine text, labels, and status announcements usable by assistive technologies. Wording should be consistent, avoiding internal jargon and implementation structure.

## 3. Stable Error Codes Are Part of the Contract

**Structured error codes** serve programs and lookup; **messages** serve humans. Never make clients branch by matching English or Vietnamese strings, because fixing typos or localizing languages will break integrations.

Illustrative error code examples:

| Code | Stable Meaning | Expected Handling |
| --- | --- | --- |
| `INVALID_QUANTITY` | Input quantity is invalid | Fix data; do not retry the same payload |
| `INVENTORY_INSUFFICIENT` | Not enough inventory to confirm request | Reduce quantity or choose another item |
| `ORDER_ALREADY_CONFIRMED` | Order already in a state disallowing repeat confirmation | Inspect existing status; do not blindly issue a new command |
| `PAYMENT_STATUS_UNKNOWN` | Outcome of payment operation cannot yet be determined | Look up/reconcile by ID before retrying |
| `CATALOG_TEMPORARILY_UNAVAILABLE` | Catalog source currently unavailable | Bounded retry if the operation is a safe read |
| `REQUEST_RATE_LIMITED` | Applicable request rate limit exceeded | Slow down; respect wait guidance if provided |

These codes are **design samples** for this lesson, not a mandatory standard list. When defining codes in a project, manage their lifecycle, exact semantics, changeability, and reference docs so clients do not have to guess.

### HTTP Status and Application Error Codes Answer Two Different Questions

An HTTP API usually needs two layers of information:

- **HTTP status:** indicates the outcome category at the HTTP protocol level (success, client request error, server error...).
- **Application error code:** states the application-meaningful cause and handling action under the specific contract.

Common mappings:

| Common HTTP Status | Illustrative Case | Considerations |
| --- | --- | --- |
| `400 Bad Request` | Invalid request syntax or parameter | For syntactically valid data failing semantic rules, some APIs choose `422`; stay consistent with API contract |
| `401 Unauthorized` | Lacks valid authentication credentials | Specify auth scheme; do not leak credential info |
| `403 Forbidden` | Authenticated but not permitted to act | May return `404` under policies hiding resource existence |
| `404 Not Found` | Requested resource not found | Do not expose resources outside the user's permitted scope |
| `409 Conflict` | Request conflicts with current state | Provide error code and way to re-read current state |
| `429 Too Many Requests` | Request rate exceeds limit | May provide `Retry-After` when determinable |
| `500 Internal Server Error` | Internal fault with no suitable public detail code | Never return stack traces; store cause in protected logs/traces |
| `503 Service Unavailable` | Service temporarily unavailable | Retry only for safe operations with limits |
| `504 Gateway Timeout` | Gateway/proxy did not get a timely upstream response | Do not assume the upstream operation failed to execute |

Mappings must follow the API's design and contract. For instance, `PAYMENT_STATUS_UNKNOWN` might be modeled as a **pending business state** on a transaction resource rather than a plain 5xx error. Status choices must reflect the protocol and workflow accurately; no single mapping table fits every system.

### A Minimal JSON Error Contract

```json
{
  "code": "INVENTORY_INSUFFICIENT",
  "message": "Not enough stock to confirm the order. Please reduce quantity.",
  "requestId": "req-72c1",
  "retryable": false,
  "details": {
    "field": "quantity"
  }
}
```

In this example:

- `code` is for automated handling; preserve semantic stability.
- `message` is for display/reference and may be localized; **never** use it as a client branching key.
- `requestId` links error reports to matching technical events. The value above is illustrative and contains no personal data.
- `retryable` is only a **contract-specific hint**, not blanket permission to replay any operation. For writes, consider idempotency and commit state.
- `details` contains only safely public data; never put SQL, internal paths, or tokens in it.

Fields can be added or omitted per API, yet requiredness, types, stability, and meaning when absent must be documented. If clients read `details.field`, the contract must specify which error types include it.

## 4. Java: Separating Internal Causes From Public Responses

A practical rule is **never return raw `exception.getMessage()` directly** in API responses. Internal exception messages can hold SQL queries, hostnames, file paths, or third-party data. Instead:

1. Classify expected business failures using types or codes with stable meanings.
2. Translate those failures into public statuses and messages via an explicit mapping table.
3. For unclassified errors, return a safe message and generic code; keep technical causes in protected log/trace channels.
4. Include a system-generated or validated `requestId` in both the response and diagnostic events.

### 4.1. Declaring Error Codes and Response Types

The Java 17 example below uses JDK types with no HTTP framework dependencies. It illustrates **the error-mapping concept**; in a real app, controllers/handlers translate `HttpError.status` to HTTP status codes and serialize `ApiError` to JSON.

```java
import java.util.Objects;

enum ErrorCode {
    INVALID_QUANTITY,
    INVENTORY_INSUFFICIENT,
    ORDER_ALREADY_CONFIRMED,
    PAYMENT_STATUS_UNKNOWN,
    INTERNAL_ERROR
}

record ApiError(
        String code,
        String message,
        String requestId,
        boolean retryable) {
}

record HttpError(int status, ApiError body) {
}

final class BusinessFailure extends RuntimeException {
    private final ErrorCode code;

    BusinessFailure(ErrorCode code) {
        super(Objects.requireNonNull(code).name());
        this.code = code;
    }

    ErrorCode code() {
        return code;
    }
}
```

`BusinessFailure` only carries an **application-scoped stable code**. Do not stuff full order payloads or user-entered strings into exception messages. Specific behaviors may include controlled parameters, such as a valid field name for validation errors.

### 4.2. Mapping Codes According to Contract

```java
import java.util.Objects;

final class ErrorPresenter {
    static HttpError present(Throwable failure, String requestId) {
        Objects.requireNonNull(failure);
        Objects.requireNonNull(requestId);

        if (failure instanceof BusinessFailure business) {
            return switch (business.code()) {
                case INVALID_QUANTITY -> response(
                        400, business.code(),
                        "Quantity must be a whole number greater than 0.",
                        requestId, false);
                case INVENTORY_INSUFFICIENT -> response(
                        409, business.code(),
                        "Insufficient stock. Please reduce quantity or choose another product.",
                        requestId, false);
                case ORDER_ALREADY_CONFIRMED -> response(
                        409, business.code(),
                        "Order is already confirmed. Please check its current status.",
                        requestId, false);
                case PAYMENT_STATUS_UNKNOWN -> response(
                        409, business.code(),
                        "Unable to confirm payment. Please check order status before retrying.",
                        requestId, false);
                case INTERNAL_ERROR -> internalError(requestId);
            };
        }
        return internalError(requestId);
    }

    private static HttpError response(
            int status,
            ErrorCode code,
            String message,
            String requestId,
            boolean retryable) {
        return new HttpError(
                status,
                new ApiError(code.name(), message, requestId, retryable));
    }

    private static HttpError internalError(String requestId) {
        return response(
                500, ErrorCode.INTERNAL_ERROR,
                "Unable to complete request. Please contact support if the error persists.",
                requestId, false);
    }
}
```

In this example, `PAYMENT_STATUS_UNKNOWN` intentionally sets `retryable=false` to **discourage immediately resending a charge command**. HTTP `409` here is merely an illustrative choice for a hypothetical API when order state blocks further action; a real API might model the payment as `PENDING_RECONCILIATION` and return a different response. More important than the specific HTTP status is that **the contract for uncertain outcomes** is accurate and consistent.

Unclassified errors fall back to public `INTERNAL_ERROR`. That does not mean errors are swallowed: boundary handlers must **log the cause to the appropriate technical channel** before responding, without putting stack traces in public responses.

### 4.3. Testing Mapping With JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ErrorPresenterTest {
    @Test
    void insufficientStockHasActionablePublicMessage() {
        HttpError error = ErrorPresenter.present(
                new BusinessFailure(ErrorCode.INVENTORY_INSUFFICIENT),
                "req-test-1");

        assertEquals(409, error.status());
        assertEquals("INVENTORY_INSUFFICIENT", error.body().code());
        assertTrue(error.body().message().contains("reduce quantity"));
        assertEquals("req-test-1", error.body().requestId());
        assertFalse(error.body().retryable());
    }

    @Test
    void unexpectedExceptionNeverLeaksInternalDetail() {
        String secretDetail = "jdbc:internal-db/private_table";
        HttpError error = ErrorPresenter.present(
                new IllegalStateException(secretDetail),
                "req-test-2");

        assertEquals(500, error.status());
        assertEquals("INTERNAL_ERROR", error.body().code());
        assertFalse(error.body().message().contains(secretDetail));
        assertFalse(error.body().retryable());
    }

    @Test
    void unknownPaymentStateDoesNotRecommendBlindRetry() {
        HttpError error = ErrorPresenter.present(
                new BusinessFailure(ErrorCode.PAYMENT_STATUS_UNKNOWN),
                "req-test-3");

        assertEquals("PAYMENT_STATUS_UNKNOWN", error.body().code());
        assertFalse(error.body().retryable());
        assertTrue(error.body().message().contains("check order status"));
    }
}
```

These tests verify the **public contract**: codes, error categories, user guidance, and no leakage of internal details. In localized projects, you do not have to lock every wording with `assertEquals`; you can verify message keys, interpolated arguments, and representative strings per product criteria, while separate tests check language and readability.

These tests only verify `ErrorPresenter`. Proving the real API returns matching HTTP statuses, JSON schemas, headers, and request IDs requires adapter/controller and integration tests.

## 5. Diagnostic Logs Must Link to Error Responses

Public messages should be concise; technical logs need sufficient evidence. A structured diagnostic event typically includes:

| Field | Purpose | Notes |
| --- | --- | --- |
| `timestamp` with timezone | Align events and locate incident window | Use consistent format; do not assume clocks across machines are perfectly synced |
| `level` | Categorize severity per system convention | Do not log every validation error at critical severity |
| `service`, `operation` | Identify running service and operation | Use stable names; avoid embedding entire payloads in operation names |
| `errorCode` | Link to contracted error category | Does not replace technical root-cause descriptions |
| `requestId` or `traceId` | Correlate events along one request flow | Generate/control at trust boundary; never blindly trust client-sent values |
| `durationMs`, `attempt` | Investigate timeouts, retries, latency | Clarify exact measured interval and units |
| `dependency`, `status` | Locate where external calls failed | Never log credentials/URLs containing secrets |
| `commitState` | Distinguish committed, uncommitted, and indeterminate | Never infer from a timeout that the operation definitely did not commit |
| `exceptionClass`, `cause` | Identify technical root cause | Record sensitive details only in controlled storage when truly needed |

Example structured event with **illustrative** values:

```json
{
  "timestamp": "2027-03-04T09:00:00Z",
  "level": "ERROR",
  "service": "checkout",
  "operation": "confirm_payment",
  "errorCode": "PAYMENT_STATUS_UNKNOWN",
  "requestId": "req-72c1",
  "dependency": "payment-gateway",
  "attempt": 1,
  "durationMs": 3000,
  "failureKind": "READ_TIMEOUT",
  "commitState": "UNKNOWN"
}
```

This event enables searching by `requestId` and `errorCode`. However, `READ_TIMEOUT` only indicates reading the response timed out; it does **not** prove the payment gateway failed to process the request. To confirm, query status from the authoritative source using the transaction/idempotency identifier.

### Log Enough Context Without Redundant Duplication

An exception may traverse multiple layers. If every layer logs `ERROR` with a full stack trace and rethrows, a single failure produces multiple identical entries, creating diagnostic noise and driving up log costs. A sound approach is:

- Lower layers **preserve the cause** when wrapping/mapping errors, without logging every throw if an upper layer handles it.
- At the boundary possessing full operation and request context, record **one contextual event** at the proper level.
- Add metrics/tracing for high-frequency errors instead of relying solely on stack traces.
- For expected business rejections, log according to monitoring needs; do not turn every validation error into an operational page.

Never let a failed operation be **logged as a success** just because the handler returned a valid HTTP response. Conversely, returning HTTP 4xx does not mean there is a system outage requiring paging on-call.

### Protecting Information in Logs and Messages

Items that must never appear in public responses or broad logs include: passwords, tokens, API keys, payment card numbers, unnecessary personal identifiers, queries holding sensitive data, and internal details aiding exploitation.

Besides stripping/masking values, control:

- **Log injection:** request data may include newlines or control characters; use structured logging and proper encoding.
- **Access and retention:** restrict log read permissions, retention periods, encryption, and data governance policies.
- **Metrics cardinality:** never use `requestId`, email, or order ID as unbounded metric labels; put them in traces/logs when needed.
- **Security-sensitive info:** login failures must not inadvertently reveal whether an account exists when security policy forbids account enumeration.

Reference IDs must be generated or normalized within the trust boundary and lookable internally. They must never serve as proof that a user is authorized to access a resource.

## 6. Diagnostic Guides Differ From Listing Error Codes

A **runbook** is a practical guide enabling responsible responders to investigate, mitigate impact, and verify system health. A useful runbook does not merely say "check logs" or "restart service"; it must answer:

1. **When to use it?** Matching error codes, alerts, symptoms, and service scope.
2. **Who is impacted?** One user, one tenant, one region, or all requests?
3. **Where is the source of truth?** Transaction DB, provider status, queue system, or a potentially lagged replica?
4. **In what order to check?** What evidence confirms or rules out each hypothesis?
5. **What can be done safely?** Retry, re-read status, shed load, switch to fallback, or halt operations?
6. **When to stop and escalate?** Who is authorized to alter data, roll back, change config, or manually reconcile?
7. **How to confirm recovery?** Which metrics, test cases, or state conditions are required?

### A Reusable Runbook Template

| Section | Content to Write |
| --- | --- |
| Title and scope | Incident type, service, applicable versions, owning team |
| Trigger signals | Specific error codes, alerts, metrics, log/trace patterns |
| Impact | Which operations fail to complete, risk of data loss or double charging |
| Prerequisites | Access permissions, systems to inspect, data-protection guidelines |
| Evidence gathering | Request/trace IDs, timestamps, transaction IDs, deployed version, dependency state |
| Step-by-step checks | Check → possible outcomes → next step |
| Safe mitigation | Permitted actions, applicability conditions, risks, and rollback steps |
| Escalation | Escalation triggers, owning person/team, handoff details needed |
| Verification and closure | Invariants that must hold, error rate drop, reconciliation completed |

**A runbook must never prescribe destructive actions, direct DB edits, or replaying financial transactions as a default step.** Side-effecting actions require explicit scope, authorization, evidence, and verification; real systems may require formal operational approval workflows.

## 7. Example Runbook: Indeterminate Payment Outcome

**Trigger signal:** application logs `PAYMENT_STATUS_UNKNOWN` after timing out calling the payment gateway, or dashboards show an unusual spike in "pending reconciliation" transactions.

**Criticality:** never declare payment succeeded or failed without reliable evidence. Prioritize preventing **double charges**, avoiding confirming unpaid orders without proof, and avoiding leaving stuck transactions unmonitored.

### Step 1 — Gather Scope and Identifiers

Using the user-provided reference ID, look up the `requestId` and matching transaction record in an authorized system. Identify the app version, timeout timestamp, provider, request/idempotency key used, and current internal status.

Never ask users to send card details, passwords, or screenshots containing sensitive data for "diagnosis". Lookups must enforce role-appropriate support permissions.

### Step 2 — Identify the Authoritative Status Source

Check the application's transaction data store and the provider's official status-lookup API (if available). Do not conclude solely from checkout page cache or HTTP timeouts. If the two sources conflict, record timestamps and versions, and keep the status "needs reconciliation" until an evidence-backed resolution is made.

| Observed Outcome | Safe Action per Hypothetical Guide |
| --- | --- |
| Evidence transaction **succeeded** and linked to right order | Ensure internals do not create a new charge; check post-commit order confirmation/events |
| Evidence transaction was **declined** and no other attempt is pending | Display failed status; allow user to try another payment method per rules |
| Provider returns **processing / pending** | Retain pending status; poll periodically with bounds; show clear status to user |
| Lookup fails or response stays **indeterminate** | Do not resend charge without deduplication guarantees; escalate and flag for reconciliation |
| Multiple attempts detected for same intent | Block new actions, document impact, and route through duplicate-transaction policy |

Exact conditions depend on provider guarantees, transaction IDs, idempotency rules, and application data design. This table is a template framework, **not a substitute for a real approved payment procedure**.

### Step 3 — Investigate Why Status Got Stuck

Cross-reference traces chronologically: at which phase did the provider connection time out, did HTTP or app-layer retries occur, how many actual attempts were sent, did the DB transaction commit, are any events unconsumed?

If multiple transactions fail simultaneously, inspect upstream health, connection pools, queues, latencies, and recent config changes. Avoid blaming "provider outage" from a single exception: timeouts can also stem from DNS, internal networks, or overload inside your own service.

### Step 4 — Mitigate, Reconcile, and Confirm Resolution

Actions may include rate-limiting new payment attempts, shifting to pending status, enabling status polling, or triggering support workflows per policy. Only when clear evidence and reliable deduplication mechanisms exist should replaying side-effecting commands be considered.

The runbook concludes for a transaction once internal and authoritative statuses are reconciled, financial invariants are verified, the user is notified of the final result, and an audit trail records who/what made the decision. For widespread incidents, also verify stuck transaction counts return to acceptable levels, timeout rates normalize, and alerts stop firing.

### Explicit Escalation Triggers

Escalate to the payments/incident-command team if duplicate charges are detected, transaction records conflict, status cannot be queried within bounded time, or data loss is suspected. Handoff info includes reference IDs, time window, impact scope, checks performed, evidence, and **actions not yet authorized**.

## 8. Diagnostic Guides Need Evidence and Prioritization

You do not need a dedicated runbook for every JVM exception. Prioritize errors that:

- Occur frequently enough that support/ops handle them repeatedly.
- Risk corrupt data, lost records, double charging, or authorization failures.
- Are hard to diagnose from one log line or span multiple services.
- Have well-defined remediation steps requiring access control.
- Require distinguishing multiple hypotheses (slow DB, slow upstream, pool exhaustion, deadlock, invalid data...).

### A Verifiable Diagnostic Sequence

Example alert: "API response time increased":

| Hypothesis | Evidence to Measure | If Confirmed | If Ruled Out |
| --- | --- | --- | --- |
| Service CPU saturated | CPU utilization vs. quota, CPU profiling, throttling | Locate hot paths, algorithms, or load exceeding capacity | Check I/O, waits, and queues |
| Connection pool exhausted | Pool wait time, active connections, lease hold duration | Find slow queries, long transactions, and right-size pool | Check other wait sources |
| DB processing slowly | Query timings, SQL counts, execution plans, lock waits | Optimize queries, indexes, batching, or lock contention | Check network/app/upstream |
| Upstream timeouts | Outbound call traces, retries, error rates, and latency | Bound retries, monitor upstream, check allowed fallbacks | Check bottlenecks before/after call |
| App lock contention | Thread dumps, lock contention, lock hold durations | Inspect lock scope and I/O performed under locks | Do not infer deadlock from `WAITING` alone |

This table structures **hypothesis → measurement → decision branch**. Runbooks should not blindly prescribe "increase timeout" or "add more threads", as those actions can mask root causes or saturate resources further.

### Verify Stop and Rollback Conditions

Every mitigation must specify: owner, possible side effects, proof-of-effectiveness signals, when to stop trying, and how to revert if unintended effects occur. For example, temporarily disabling a feature may protect data while impacting users; that decision must be communicated and monitored, not left as a raw command in a runbook.

Post-incident, update **observed evidence**, **useful checks**, and **conditions that no longer hold**. Runbooks are not immutable: when architecture, APIs, or storage change, diagnostic guides must be re-verified.

## 9. Localization, Accessibility, and Documentation Stability

### 9.1. Separating Codes, Messages, and Variables

A multi-language design pattern:

```text
code: INVALID_QUANTITY
messageKey: error.quantity.positive
params: {min: 1}

vi: "Số lượng phải từ {min} trở lên."
en: "Quantity must be at least {min}."
```

`code` serves integrating programs; `messageKey` and `params` serve display. Translators must not alter error-code meanings; rendering layers must properly format numbers, dates, currencies, and phrasing per locale. Never interpolate raw user input without appropriate escaping.

### 9.2. Do Not Mix Error Codes With Access Permissions

When returning authentication or authorization errors, differences in message text or response timing can sometimes disclose whether an account or resource exists. Follow security policy: inform legitimate users enough to proceed without giving signals to unauthorized callers.

`requestId` is not an authorization token, and links to internal runbooks must not appear in public responses if runbooks contain sensitive security info. If customer-facing docs and operational docs share an error code, define clearly what is public.

### 9.3. Versioning the Error Contract

Once clients use an API:

- Never arbitrarily change the **semantics** of an existing error code.
- Never force clients to parse `message` strings to make decisions.
- If adding JSON fields, check whether existing clients ignore unknown fields.
- Changing field types or retry semantics can be a breaking change requiring a version-transition plan.
- Keep error code tables and runbooks aligned with the actual behavioral version.

For instance, changing `PAYMENT_STATUS_UNKNOWN` from "do not blindly retry charge commands" today to "always retry immediately" tomorrow without updating the contract poses severe risks to clients. Such changes must be managed as business changes, not mere prose edits.

### 9.4. Accessibility Checks

For UI surfaces:

- Place validation errors close to the related field with clear labels.
- Provide an error summary on long forms allowing users to jump back to the field.
- Never use color or icons alone to convey errors.
- When state updates asynchronously, use status-announcement mechanisms readable by assistive tech.
- Offer clear next actions instead of vanishing toasts.

Good messages are both technically accurate and tailored to how real users interact, especially since they lack internal system context.

## 10. Testing and Reviewing Error Messages Like Source Code

Error documentation can also be **wrong** or **outdated**. Changes to business rules, retry flows, or external service outcomes can invalidate messages and runbooks.

### 10.1. Test Matrix by Error Type

| Scenario | API / UI to Prove | Logs / Runbook to Prove |
| --- | --- | --- |
| Quantity entered as 0 or negative | Offending field identified; user knows how to fix; code `INVALID_QUANTITY` | No critical stack traces logged for expected input error |
| Insufficient inventory | Cannot confirm beyond stock; code `INVENTORY_INSUFFICIENT` and fitting guidance | Data distinguishes valid rejection from update failure |
| Order already confirmed | Confirmation is not repeated | Reference ID and verified order state available |
| Unexpected DB error | Safe response, no SQL/secrets leaked; code `INTERNAL_ERROR` | Root exception and sufficient investigation context kept in protected channel |
| Payment timeout after dispatch | Does not assert failure with certainty; does not advise blind retry | Logs `UNKNOWN` status; lookup/reconciliation path exists |
| Rate limit | Error code and throttling guidance; `Retry-After` if available | Threshold metrics and impact data available for tuning |
| Language switch | Error code unchanged; message displayed in target language | Logs retain error code field for cross-language search |

### 10.2. Testing Runbook Usability

Read the runbook as someone **who is not the author**. Using a simulated event or sanitized dataset:

1. From the error code or alert, can the tester locate the right runbook?
2. Do commands and queries in the guide match the current system version?
3. Can the tester identify the source of truth and required permissions?
4. If check outputs differ from expectations, does the runbook offer next branches or escalation rules?
5. Could any step accidentally mutate data or replay side effects?
6. After remediation, does the tester know which invariants and metrics to verify?

Incident drills (*game days*) or cross-reviews of runbooks catch vague advice like "check the system" or "restart if needed" before they fail during a real outage.

### 10.3. Checklist When Reviewing Code Changes

When a PR adds new error-handling paths, reviewers can ask:

- Does the error code have stable semantics matching the exact business case?
- Does the message clarify what happened, what the user knows for sure, and safe next steps?
- Are timeouts, retries, partial successes, or indeterminate states addressed?
- Could the response leak implementation details or sensitive data?
- Do logs include request/trace IDs and needed causes without duplicate logging or high-cardinality metric labels?
- Do tests guard HTTP status, code, schema, data safety, and boundary cases?
- Do error docs and runbooks need updates to match the new behavior?

You do not need dozens of exception classes just to look "structured": a clear set of error codes, centralized mapping, and reference docs can be far more useful than a deep, hard-to-trace class hierarchy.

## 11. Practice Exercises

### Exercise 1 — Rewriting Messages

Given three messages: `Unknown error`, `java.sql.SQLException`, and `Failed payment, retry immediately`. Rewrite them for three contexts: input validation error, unavailable external service, and payment with indeterminate outcome. For each message, state what the user can know for sure and which action is safe.

### Exercise 2 — Separating User Messages From API Contracts

Design a response when a cart requests 5 items while stock only has 2. Pick a contracted HTTP status, application error code, user-facing message, and `requestId`. Explain why clients should rely on the error code instead of matching the phrase "insufficient stock".

### Exercise 3 — Protecting Internal Errors

A handler returns raw `exception.getMessage()` in responses. Exceptions can contain table names, internal URLs, and query fragments. Rewrite the handler to return a safe public error while retaining the technical cause in controlled logs. Add tests proving sensitive content never appears in JSON.

### Exercise 4 — Choosing Between Retry and Status Lookup

A payment creation command times out after the client sends the request. Distinguish the evidence "no response received" from the conclusion "payment failed". Design the error code, user guidance, where `idempotency key` is stored, how status is queried, and conditions permitting retries.

### Exercise 5 — Writing a Concise Runbook

Write a runbook for `CATALOG_TEMPORARILY_UNAVAILABLE`: trigger signals, data to collect, verification sources, how to distinguish DB/HTTP/upstream faults, bounded mitigation, escalation triggers, and recovery verification criteria. Distinguish safe read operations from side-effecting writes.

### Exercise 6 — Diagnosing Without Jumping to Conclusions

An endpoint shows rising p99 latency and logs reveal many threads in `WAITING` state. List at least three distinct hypotheses (pool, lock, I/O), metrics to measure for each, and criteria sufficient to begin remediation. Explain why `WAITING` alone does not prove a deadlock.

### Exercise 7 — Localizing While Preserving Contracts

Translate `INVALID_QUANTITY` into Vietnamese and English messages with a minimum-limit parameter. Identify which parts are stable for machines, which parts are translatable, and how to test that changing display wording does not break clients.

### Exercise 8 — Auditing Stale Error Documentation

An old runbook states "if timeout occurs, replay the charge command"; the current release shifted to a reconciliation state and only allows status lookup. Create a plan to update the runbook, verify API compatibility, add tests, brief on-call responders, and detect other docs or dashboards still holding the old procedure.

**Self-assessment criteria:** every solution must identify **audience**, **knowns and unknowns**, **stable error code**, **safe action**, **diagnostic evidence**, **data-leakage risks**, and **how to verify the guidance remains accurate**.

## Takeaways

**Good error messages are part of a reliable contract, and good diagnostic guides are part of operability and maintainability.** For users, messages must clarify what happened and safe handling; for APIs, error codes and schemas must stay stable; for developers and operators, logs/traces must carry enough context while protecting data. Runbooks must guide responders from symptoms to checks, decisions, mitigation, and outcome verification, **never** encouraging blind actions. When error documentation is tested, kept current, and tied to real system behavior, it makes source code easier to understand, incidents more reliably handled, and changes safer.
