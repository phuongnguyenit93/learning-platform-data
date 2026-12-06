# Modeling Commands as Request or Execution Resources

## 1. From a Business Action to a Lifecycle-Bearing Resource

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, this lesson addresses situations where an API must do more than read, create, or edit a record: requesting order cancellation, running reports, importing data, or reconciling payments.

Such tasks typically carry their own inputs, requester, acceptance timestamp, execution conditions, and eventual results. We can model the **business request** or the **job execution** itself as a resource with an identifier and URI.

For example, a customer wants to generate October's revenue report. Instead of receiving only a "command sent" message, they receive resource `ex-901`, allowing them to check progress, inspect errors, and fetch the result link upon completion.

Objectives after this lesson:

- Decide when a request resource is needed versus an execution resource.
- Design URIs, data representations, and state transitions aligned with the domain.
- Build contracts to create, track, retry, and request cancellation of jobs.
- Connect the model to Java/Spring, concurrency handling, authorization, and API testing.

Resources in this lesson are public API models; they do not have to map one-to-one with database tables, queue messages, or Java entity classes.

## 2. When Does a Command Need to Become a Resource?

Consider the "run report" action. An endpoint like this could trigger work:

```http
POST /runReport
Content-Type: application/json

{
  "reportId": "r-revenue",
  "month": "2026-10"
}
```

The endpoint name leaves critical questions unanswered: which job was just created, is it still running or failed, will retrying after timeout create duplicates, and which user owns the result?

An execution model captures those questions in an explicit object:

```http
POST /reports/r-revenue/executions
Content-Type: application/json

{
  "parameters": {
    "month": "2026-10",
    "format": "CSV"
  }
}
```

`r-revenue` identifies the configured report; each execution identifies a run with a specific set of parameters. The same report can have multiple valid runs.

Intermediate resources are useful when work:

- Lasts beyond normal HTTP request timeouts.
- Requires approval, queuing, multi-step orchestration, or calling other services.
- Requires history, result lookup, audit trails, or customer support.
- May be resent and requires recognizing the same intent.
- Needs cancellation, scheduling, or rerunning under dedicated rules.

For short operations that finish immediately and need no independent lifecycle, updating an existing resource can suffice. For instance, changing a report's display name does not require creating a "rename request." Base the choice on contract needs, not a mechanical rule forcing every verb into a noun.

## 3. Distinguishing Request Resources and Execution Resources

### 3.1. Request Resources: Recording Business Intent

A **request resource** records a wish or intent that the system needs to evaluate.

Example:

```http
POST /orders/o-204/cancellation-requests
Content-Type: application/json

{
  "reasonCode": "CUSTOMER_CHANGED_MIND",
  "comment": "Customer requested cancellation before delivery."
}
```

The created resource may hold `id`, `orderId`, reason, requester, submission time, and review status.

Creating a cancellation request does not mean the order is already cancelled. The order may need delivery-status checks, exception approval, or refund handling. An illustrative lifecycle for the request is `SUBMITTED → APPROVED` or `SUBMITTED → REJECTED`; order status follows a separate lifecycle.

If an execution step follows approval, the API must express the difference between "approved" and "order cancelled successfully." Never collapse both meanings into a single `success: true` field.

### 3.2. Execution Resources: Recording a Work Run

An **execution resource** records an identified run of work.

Example:

```text
Report r-revenue
├── Execution ex-901: October, CSV, SUCCEEDED
├── Execution ex-902: October, PDF, FAILED
└── Execution ex-903: November, CSV, RUNNING
```

An execution's inputs should be locked upon acceptance. Even if the report definition or permissions change later, the system can still explain which parameters and configuration version the execution ran under.

In this lesson, `execution` is a run at the business contract level. Internally, a worker may retry a step multiple times. Those technical retries are called `attempt`s; they do not automatically become new executions.

### 3.3. Choosing Based on What Clients Need to Know

| Design question | Request resource | Execution resource |
| --- | --- | --- |
| What does it represent? | Intent awaiting acceptance or decision | A single run of work |
| Typical statuses | SUBMITTED, APPROVED, REJECTED | QUEUED, RUNNING, SUCCEEDED, FAILED |
| What do clients care about most? | Was it approved, and why rejected? | Has it finished, and where is the result? |
| Can it exist before running? | Yes, awaiting review | Yes, waiting for a worker to pick it up |
| Relationship between the two | May trigger one or more executions | May reference the originating request |
| Examples | Order cancellation request, refund request | Report export run, data sync run |

You do not always need both types. A simple report-export API may expose only executions. A refund workflow requiring approval may have a `refund-request` linking to payment-processing executions.

## 4. Designing the Resource Set and URIs

For the reporting problem, we choose the following illustrative contract:

| Method and URI | Meaning |
| --- | --- |
| `POST /reports/{reportId}/executions` | Accept a report run |
| `GET /reports/{reportId}/executions` | List runs the caller is permitted to view |
| `GET /report-executions/{executionId}` | Read the status of a run |
| `GET /report-executions/{executionId}/result` | Download the result of a succeeded run |
| `POST /report-executions/{executionId}/cancellation-requests` | Submit a request to stop the run |
| `GET /execution-cancellation-requests/{requestId}` | Track processing of the stop request |

The creation collection sits under the report to show input context. Each execution gets an independent URI so clients can track it by unique ID. This is the example's design choice; full nested URIs can also be used with a consistent contract.

Return `self` and result links in representations so clients do not have to assemble every URI manually. JSON containing these links is a convention of this example, not an implication that the `links` field name is a mandatory standard.

Avoid a generic collection like `/commands` holding only `type` and an arbitrary `payload` object when commands have vastly different permissions, schemas, and lifecycles. It makes documenting schemas, checking permissions, and interpreting errors harder. A generic collection helps only when the domain truly has a unified job concept.

## 5. Data Contract and Execution Lifecycle

### 5.1. Separating Client Inputs from Server-Managed Data

Clients may submit business parameters:

```json
{
  "parameters": {
    "month": "2026-10",
    "format": "CSV"
  }
}
```

The server determines ID, owner, acceptance timestamp, and status:

```json
{
  "id": "ex-901",
  "reportId": "r-revenue",
  "status": "QUEUED",
  "parameters": {
    "month": "2026-10",
    "format": "CSV"
  },
  "requestedAt": "2026-11-17T02:00:00Z",
  "startedAt": null,
  "finishedAt": null,
  "result": null,
  "error": null,
  "links": {
    "self": "/report-executions/ex-901"
  }
}
```

`requestedBy` and tenant are derived from the authenticated identity; never trust an arbitrary `userId` or `tenantId` in the body. The API may return those fields when the reader is authorized, without letting clients impersonate others.

Data conventions in the example:

| Field | Rule |
| --- | --- |
| `parameters` | Preserves the accepted input set |
| `status` | Updated by the server via valid state transitions |
| `startedAt` | Populated once execution actually begins |
| `finishedAt` | Populated once execution ends |
| `result` | Populated when SUCCEEDED; describes the result resource |
| `error` | Holds error code and safe info when FAILED |
| `progress`, if present | Informational only; does not replace status |

If reliable progress cannot be measured, omit `progress` or allow `null`. A 100% value must not be interpreted by clients as success before `SUCCEEDED` appears.

### 5.2. Define Transitions Before Writing Controllers

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker picks up job
    QUEUED --> FAILED: unable to start
    QUEUED --> CANCELLED: stopped before running
    RUNNING --> SUCCEEDED: result completed
    RUNNING --> FAILED: ended with error
    RUNNING --> CANCELLED: stop confirmed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

In this contract, `SUCCEEDED`, `FAILED`, and `CANCELLED` are terminal states and cannot revert to `RUNNING`.

To rerun a `FAILED` execution, the user creates a new execution. For traceability, the new execution can store `retryOf: "ex-902"`. Internal retries prior to termination still belong to the current execution.

Setting a "cancellation requested" flag does not make the execution `CANCELLED`. The server announces `CANCELLED` only after confirming work stopped per business commitments. For steps that caused external side effects, clarify whether stopping retains those effects or triggers compensation.

## 6. Creating and Tracking a Run over HTTP

### 6.1. Accepting Work

In the example API, the POST contract emphasizes accepting asynchronous execution, so the initial response is:

```http
POST /reports/r-revenue/executions HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: revenue-2026-10-csv-01

{
  "parameters": {
    "month": "2026-10",
    "format": "CSV"
  }
}
```

```http
HTTP/1.1 202 Accepted
Location: /report-executions/ex-901
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ex-901",
  "reportId": "r-revenue",
  "status": "QUEUED",
  "links": {
    "self": "/report-executions/ex-901"
  }
}
```

`202 Accepted` indicates processing was accepted without promising completion. `201 Created` indicates a resource was created. Choose the code based on what POST promises; finishing creating a request resource can use 201 even if the business decision is pending. [RFC 9110, Sections 15.3.2–15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2).

Thus, there is no rule saying "background processing mandates 202." If the API commits to creating an execution as an independent record, 201 can be appropriate. In this lesson, 202 and `Location` are the chosen contract for accepting a run; clients use Location for tracking.

Before returning 202, the example application durably persists the execution and guarantees delivery to a worker. An in-memory message inside a web process is insufficient for this commitment.

Clients may send `Prefer: respond-async` if the API supports choosing response modes. This is a client preference; the server may decline it. Only emit `Preference-Applied: respond-async` when actually applied. [RFC 7240, Section 4.1](https://www.rfc-editor.org/rfc/rfc7240.html#section-4.1).

### 6.2. Reading Status

```http
GET /report-executions/ex-901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ex-901",
  "reportId": "r-revenue",
  "status": "RUNNING",
  "startedAt": "2026-11-17T02:00:02Z",
  "finishedAt": null,
  "result": null,
  "error": null,
  "links": {
    "self": "/report-executions/ex-901"
  }
}
```

Upon success, the same URI returns:

```json
{
  "id": "ex-901",
  "reportId": "r-revenue",
  "status": "SUCCEEDED",
  "startedAt": "2026-11-17T02:00:02Z",
  "finishedAt": "2026-11-17T02:00:25Z",
  "result": {
    "href": "/report-executions/ex-901/result",
    "mediaType": "text/csv",
    "expiresAt": "2026-11-24T02:00:25Z"
  },
  "error": null,
  "links": {
    "self": "/report-executions/ex-901"
  }
}
```

`result.href` is only published once data is ready to download. Execution metadata and the result file may have different retention periods.

If the execution fails, GET on it can still return 200 with `status: "FAILED"`: the server successfully read the resource; the work the resource describes failed. Clients must handle these two outcomes separately.

### 6.3. Polling and Downloading Results

Clients should increase polling intervals per contract—for example, 1, 2, 4, up to 10 seconds—plus slight random jitter to avoid thundering herds. Stop polling upon reaching a terminal state or exceeding the UI's wait timeout.

A UI timeout does not automatically cancel the execution on the server. Users returning later must still be able to look up the existing run.

For `GET .../result`, the example adopts these rules:

- SUCCEEDED and file still retained: return 200 with CSV content.
- QUEUED or RUNNING: return 409 with application code `RESULT_NOT_READY`.
- FAILED or CANCELLED: return 409 with code `RESULT_UNAVAILABLE`.
- File expired and the system still retains this record: return 410 with code `RESULT_EXPIRED`.

These are contract choices of the sample API; documentation must clarify them so clients do not treat every failed download as a network error to retry infinitely. Downloading results must still enforce access checks just like reading execution status.

## 7. Retrying After Timeout: Recognizing the Same Intent

### 7.1. Having an ID Is Not Enough to Prevent Duplicates

A common scenario:

1. Client sends POST to create an execution.
2. Server persists `ex-901`.
3. Connection drops before client receives the response.
4. Client resends the exact same payload.

If every POST generates a new ID, the server might create `ex-902` and run the same report again. Turning the endpoint into a noun does not solve this problem by itself.

POST carries no built-in idempotency guarantee. Idempotency governs the intended effect of repetition, without requiring every response to be identical. [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

### 7.2. A Concrete Idempotency Key Contract

In the example, `Idempotency-Key` is an API-supported convention with these rules:

| Scenario | Chosen handling |
| --- | --- |
| New key, valid data | Create one execution and store mapping between key and execution |
| Same key, same input, same scope | Return 202 and the same stored Location; do not create another execution |
| Same key with different input | Return 409 with code `IDEMPOTENCY_KEY_REUSED` |
| Two concurrent requests with same key | Only one request wins creating the new record; the other uses that record |
| User intentionally wants to rerun | Use a new key to create a new execution |

Keys must be scoped, such as `tenantId + actorId + operation + reportId + key`. Input fingerprints are computed from normalized data; never compare raw JSON strings when property order is insignificant.

In the example, the server retains key mappings for at least 48 hours and longer if the execution has not finished. Once the mapping expires, reusing the key may create a new execution; clients need to know this limit.

The server may store the initial acceptance response for replay. If the execution has already `SUCCEEDED`, replay still returns the stored acceptance response and same URI; the client uses GET to read current status. The contract could alternatively return current status, provided that choice is clearly documented.

Note: two different keys can still represent two duplicate business intents. If a period may only be settled once, add a domain constraint on the settlement period; HTTP idempotency keys do not replace domain constraints.

### 7.3. If Clients Supply Identifiers

Another design lets clients pick the URI:

```http
PUT /report-executions/client-run-2026-10-01
Content-Type: application/json

{
  "reportId": "r-revenue",
  "parameters": {
    "month": "2026-10",
    "format": "CSV"
  }
}
```

To support this, the server must define that the same URI and same input resolve to the same execution; changing inputs on an already-created execution is rejected. Never implement PUT as "launch another job on every call." ID assignment permissions, content conflicts, and status-immutability policies must all be designed upfront.

This lesson continues using POST with an idempotency key to keep the running flow consistent.

## 8. Public Resources Must Be Backed by Execution Guarantees

### 8.1. Accepting and Dispatching Work to Workers

A practical intake flow might consist of:

1. Authenticate caller and check permission to run the report in the current tenant.
2. Validate parameters, usage quotas, and idempotency key.
3. Within one transaction, write the `QUEUED` execution, key mapping, and an outbox event.
4. Commit the transaction, then return the acceptance response.
5. An outbox relay publishes the event to a queue; a worker picks up the job and updates the execution.

An outbox is an event record saved in the same transaction as the execution. It avoids the situation where the database holds the execution yet the queue message is lost between two separate operations.

Without a queue, a worker polling `QUEUED` executions directly is also an option. Either way, public documentation does not need to expose queue names, partition counts, or internal table structures.

### 8.2. Idempotency Keys Must Be Persisted Atomically

A "SELECT to check if key exists, if not then INSERT" pattern can be bypassed by two concurrent requests. Use a uniqueness constraint in the data store matching the key scope, then handle conflicts by reading the already-created execution.

Key records and executions must remain consistently linked. Never leave a reserved key with no execution, or create an execution with a forgotten key after a mid-way error.

Storing only an old HTTP status code is not enough: replay must still respect caller permissions and never return a `Location` belonging to another tenant.

### 8.3. Workers Can Also Receive the Same Job Multiple Times

Queues may redeliver messages when acknowledgments are missed. Thus, workers need to:

- Claim ownership of the execution via conditional update or a lease mechanism.
- Never overwrite an already-decided terminal status.
- Verify job ownership when updating results; a worker whose lease expired must not complete on behalf of a new worker.
- For external side effects, use stable operation IDs, deduplication on the receiving service, or reconciliation steps.

A database-level conditional update might follow this idea:

```sql
UPDATE report_execution
SET status = 'RUNNING',
    version = version + 1
WHERE id = :executionId
  AND status = 'QUEUED'
  AND version = :expectedVersion;
```

The worker proceeds only if exactly one row was updated. This illustrates claiming work; leases, dead-worker recovery, and external side-effect handling require additional mechanisms.

Tricky case: a payment service refunded money, yet the worker crashed before writing `SUCCEEDED`. Checking only the execution table cannot tell whether to refund again. Send a stable business key to the payment service or reconcile outcomes before retrying.

Resource models help observe and coordinate work; they do not automatically guarantee "every side effect happens once" in a distributed system.

## 9. Cancelling a Job Is a Request That Can Be Rejected

### 9.1. Distinguish Three Actions Often Loosely Called "Cancel"

- **Cancel an order**: a business action on the order.
- **Stop an execution**: a request to halt queued or running work.
- **Delete an execution record**: changes history retention and lookup visibility.

These three can have different permissions and consequences. In the sample API, DELETE on an execution is not used to implicitly ask a worker to stop, because the contract still needs to retain history and report whether stopping succeeded.

### 9.2. Submitting a Stop Request

```http
POST /report-executions/ex-901/cancellation-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: stop-ex-901-01

{
  "reason": "User no longer needs the report."
}
```

```http
HTTP/1.1 201 Created
Location: /execution-cancellation-requests/cr-31
Content-Type: application/json
Cache-Control: no-store

{
  "id": "cr-31",
  "executionId": "ex-901",
  "status": "REQUESTED",
  "reason": "User no longer needs the report.",
  "links": {
    "self": "/execution-cancellation-requests/cr-31",
    "execution": "/report-executions/ex-901"
  }
}
```

Here POST commits to creating a stop-request record, so the example uses 201. Whether the worker has stopped is reflected across both resources:

| Stop request | Execution | Interpretation |
| --- | --- | --- |
| REQUESTED | QUEUED or RUNNING | Request recorded, stop not yet confirmed |
| APPLIED | CANCELLED | Stopped per contract |
| REJECTED | SUCCEEDED or FAILED | Stop request can no longer be applied |
| REJECTED | RUNNING | Job passed the cancellable point |

`REQUESTED`, `APPLIED`, and `REJECTED` are statuses defined by the sample API.

### 9.3. Handling the Race Between Completion and Stopping

If the execution already terminated before the server processed the POST, return e.g. 409 `EXECUTION_ALREADY_TERMINAL` and create no new stop request.

If the execution was still `RUNNING` when the request was accepted yet finished before the worker processed the stop, the created request can transition to `REJECTED`. That is a valid business outcome, not a reason to rewrite the execution from `SUCCEEDED` to `CANCELLED`.

Decide the winner via atomic state transitions, locks, or equivalent mechanisms. Once a terminal state is locked in, the losing side must observe that outcome.

For multi-step jobs, the server must define safe cancellation checkpoints. If irreversible side effects already occurred, reject cancellation or open a separate compensation flow. Never describe `CANCELLED` as guaranteeing every prior effect was undone.

## 10. Illustrating the HTTP Layer with Java/Spring

The snippet below shows DTOs and a controller for the two main endpoints. It assumes the application configures authentication before reaching the controller, Bean Validation, and an application-implemented `ExecutionService`. This illustrates the contract, not a complete application.

Types are placed in the same package; they can be split into separate Java files in a real project. Do not return persistence entities directly to the API.

```java
import java.net.URI;
import java.security.Principal;
import java.time.Instant;
import java.util.Map;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

enum OutputFormat {
    CSV, PDF
}

enum ExecutionState {
    QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED
}

record ReportParameters(
    @NotNull
    @Pattern(regexp = "[0-9]{4}-(0[1-9]|1[0-2])")
    String month,

    @NotNull
    OutputFormat format
) {}

record CreateExecutionRequest(
    @NotNull @Valid ReportParameters parameters
) {}

record ResultView(
    String href,
    String mediaType,
    Instant expiresAt
) {}

record ExecutionError(
    String code,
    String message,
    boolean retryable
) {}

record ExecutionView(
    String id,
    String reportId,
    ExecutionState status,
    ReportParameters parameters,
    Instant requestedAt,
    Instant startedAt,
    Instant finishedAt,
    ResultView result,
    ExecutionError error,
    Map<String, String> links
) {}

interface ExecutionService {
    ExecutionView accept(
        String actorName,
        String reportId,
        String idempotencyKey,
        CreateExecutionRequest request
    );

    ExecutionView getVisible(
        String actorName,
        String executionId
    );
}

@RestController
public class ReportExecutionController {
    private final ExecutionService service;

    public ReportExecutionController(ExecutionService service) {
        this.service = service;
    }

    @PostMapping("/reports/{reportId}/executions")
    public ResponseEntity<ExecutionView> create(
        @PathVariable("reportId") String reportId,
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @Valid @RequestBody CreateExecutionRequest request,
        Principal principal
    ) {
        ExecutionView accepted = service.accept(
            principal.getName(),
            reportId,
            idempotencyKey,
            request
        );

        URI location = URI.create(
            "/report-executions/" + accepted.id()
        );

        return ResponseEntity.accepted()
            .location(location)
            .header("Cache-Control", "no-store")
            .body(accepted);
    }

    @GetMapping("/report-executions/{executionId}")
    public ResponseEntity<ExecutionView> get(
        @PathVariable("executionId") String executionId,
        Principal principal
    ) {
        ExecutionView view = service.getVisible(
            principal.getName(),
            executionId
        );

        return ResponseEntity.ok()
            .header("Cache-Control", "no-store")
            .body(view);
    }
}
```

`ResponseEntity` lets controllers specify response status, headers, and body. [Spring Framework documentation on ResponseEntity](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html).

Key responsibilities live in the service:

- Resolve tenant from trusted identity context; verify permissions on the report and execution.
- Validate non-blank keys, length limits, business-valid reporting periods, and resource quotas.
- Accept atomically by key; on replay, return the acceptance snapshot per chosen contract.
- Persist execution and outbox before returning; workers execute afterward.
- Read only executions within the caller's permitted scope.
- Translate domain errors into documented HTTP codes and error bodies.

The month regex in the DTO checks only year-month formatting. Whether future periods, unclosed periods, or overly old ranges are allowed is a business check.

The controller must not spawn a thread to run the report itself and return 202. Threads inside a web process vanish on redeployment; the execution model requires the persistence and recovery mechanisms described above.

Also never let clients PATCH `status` directly to `SUCCEEDED` or `CANCELLED`. Clients submit intent; the server confirms outcomes based on actual execution.

## 11. Authorization, History, Caching, and Contract Documentation

### 11.1. Creation Permission and Read Permission Are Two Separate Checks

Having permission to create an execution does not imply permission to view every execution of that report. The API may authorize by tenant, group, owner, and data sensitivity.

Authorization checks must appear on create, read, list, cancel, and result-download endpoints. An unpredictable ID does not replace authorization. Idempotency keys and result URLs are not authentication credentials either.

This example chooses 404 for an execution that does not exist or falls outside the caller's permitted visibility. That is a consistently applied existence-hiding policy; other permission failures may use 403 if the contract permits disclosing resource existence.

Avoid putting stack traces, SQL statements, tokens, or unnecessary personal data in `error.message`, client-facing logs, or request comments.

### 11.2. Bounded History Listings

A history collection can support:

```http
GET /reports/r-revenue/executions?status=FAILED&limit=20
```

```json
{
  "items": [
    {
      "id": "ex-902",
      "reportId": "r-revenue",
      "status": "FAILED",
      "requestedAt": "2026-11-17T02:03:00Z"
    }
  ],
  "nextCursor": "opaque-cursor"
}
```

List DTOs can be compact representations. Cursors must bind to a stable sort order, such as `requestedAt` then `id`, and to the applied filters. The server caps `limit` and filters by permission before returning data.

Documentation must clarify the currency of the list. Do not promise a consistent snapshot across multiple pages if the system only serves live changing lists.

### 11.3. Intentional Caching Policies

Examples use `Cache-Control: no-store` for job status and acceptance responses to keep the initial contract simple.

If polling volume is high, conditional reads with ETags can be designed under a different caching policy. ETags must reflect actual representation versions; they must never stay unchanged when status, results, or displayed errors change.

Result files have their own policy. If using time-limited signed URLs, control lifetime, shareability, and log exposure. URL restrictions must align with product access guarantees.

### 11.4. Documenting Clearly in OpenAPI

API contract documentation should include:

- Execution creation schema separated from response schema; ID, status, and timestamps are read-only fields.
- Status enum values and meaning of each terminal state.
- Rules for `null` or omission on `result`, `error`, and timestamps.
- `202` response on run endpoint and `201` on stop-request endpoint.
- Location header, authentication requirements, and idempotency key rules.
- Intake errors, result-read errors, and post-acceptance execution errors.
- Polling policy, metadata retention period, file retention period, and key retention period.

If retention is finite, document whether clients can distinguish "expired" from "never existed" after expiration. The server should return expired info only while enough metadata remains to determine it accurately.

## 12. Separating Intake Errors from Execution Errors

### 12.1. Errors Before Work Is Accepted

In the sample API, no execution is created on these errors:

| Scenario | Chosen HTTP | Illustrative app code |
| --- | --- | --- |
| Invalid JSON or missing required field | 400 | INVALID_REQUEST |
| Unauthenticated | 401 | AUTHENTICATION_REQUIRED |
| Not permitted to run report | 403 or 404 per visibility policy | REPORT_ACCESS_DENIED |
| Report not found within permitted scope | 404 | REPORT_NOT_FOUND |
| Same key with different input | 409 | IDEMPOTENCY_KEY_REUSED |
| Well-formed input but unsupported report period | 422 | UNSUPPORTED_REPORT_PERIOD |
| Caller quota exceeded | 429 | EXECUTION_QUOTA_EXCEEDED |

Choices between 400 and 422 must align with the application's error standards; this table does not replace a global API convention.

### 12.2. Errors After Acceptance

Suppose the report data source is temporarily unavailable. Once the system exhausts retries for this execution, the resource can become:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ex-902",
  "reportId": "r-revenue",
  "status": "FAILED",
  "finishedAt": "2026-11-17T02:04:00Z",
  "result": null,
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to retrieve data to generate report.",
    "retryable": true
  },
  "links": {
    "self": "/report-executions/ex-902"
  }
}
```

`retryable: true` in the example indicates callers may consider creating a new run; it does not assert that a `FAILED` execution will automatically revert to `RUNNING`. Permissions, quotas, and data-source readiness are still checked when accepting a new run.

If the GET endpoint itself hits a database read error, the server can return 5xx. In that case, the client failed to read execution status and must not assume the execution `FAILED`.

## 13. Scenarios to Verify During Implementation

Tests should target public behavior and critical constraints:

| Scenario | Outcome to observe |
| --- | --- |
| Create valid execution | Receive Location; GET returns same ID; inputs preserved accurately |
| Retry same key after lost response | Same execution; no extra business run triggered |
| Two concurrent POSTs with same key | Only one execution created; both responses resolve to same URI |
| Same key with different month or format | Conflict; old execution inputs unaltered |
| Worker redelivers same message | No duplicate business side effects beyond contract |
| Another tenant reads, lists, or downloads file | Cannot receive target tenant's data |
| Stop requested then job finishes first | Execution retains valid outcome; stop request reflects rejection |
| Worker dies after claiming work | Detection and recovery mechanism exists; never stuck in RUNNING forever |
| Result expired | Matches documented expiration behavior |
| Successful GET on FAILED execution | Client shows job failure, not API read failure |

HTTP tests can use MockMvc or equivalents to verify status, Location header, body, and authorization. Concurrency, uniqueness constraints, transactions, and outbox guarantees require a proper integration environment; mocked services cannot prove those guarantees.

For external effects like payments or notifications, also test the window where a worker crashes between performing the external effect and recording the result. That gap is often missed when testing only successful HTTP paths.

A complete model lets callers clearly answer: **which intent did I submit, which run is the system processing, what confirmed state is it in, and what should I do next?** That lifecycle and contract are what make request or execution resources valuable.
