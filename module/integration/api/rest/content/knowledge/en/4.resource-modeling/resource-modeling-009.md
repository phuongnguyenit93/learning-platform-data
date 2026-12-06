# Computation, Report, and Query-Result Resources

## Lesson Objectives

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, this lesson explains how to design REST APIs for things that do not correspond directly to a database row: a computation, a report run, a saved query, or a result set generated from other data.

After this lesson, you will be able to:

- Distinguish computation definitions, execution requests, execution runs, and results.
- Choose between synchronous processing, job resources, and result sets with dedicated identities.
- Design URIs, HTTP methods, and responses for an asynchronously executed report.
- Specify contracts for data timestamps, pagination, caching, access permissions, and retention periods.
- Map those contracts to Java/Spring communication layers and key test scenarios.

The examples use a sales system: users request daily revenue aggregation for a date range. URI names, business error codes, and retention policies below are design choices of the illustrative system.

## 1. Resources Do Not Have to Be Database Records

A REST resource is a concept that can be identified and interacted with through a uniform interface. It can be a saved order, but also a revenue report, pricing calculation, shipping quote, or search result set.

Example:

~~~http
GET /shipping-quotes?origin=SGN&destination=HAN&weightGrams=1200
~~~

The server may calculate prices from multiple tables and an external shipping service. Not having a table named `shipping_quotes` does not disqualify the quote from being a resource. What matters is defining which representation the client is reading, whether the result stays fixed, and what may change when calling again.

Conversely, turning a verb into a noun does not automatically make an API clear:

~~~http
POST /calculations
~~~

If the request carries only an `operation` field with dozens of unrelated meanings and the response is always an untyped object without a concrete schema, clients still struggle to understand and test it. A resource must have clear business meaning, inputs, lifecycle, and representation.

### Four Concepts Often Lumped Together

| Concept | Question it answers | Example |
|---|---|---|
| Definition | What is computed, and by which rules? | Paid total revenue report, version 3 |
| Execution request | Which parameter set does the user want applied? | October revenue, time zone Asia/Ho_Chi_Minh |
| Execution run | How far has the job progressed? | Run `rpt_7f3a` is currently processing |
| Result | Which data or files were produced? | Aggregated rows and a CSV file |

Not every API needs separate URIs for all four layers. For very small computations, synchronous request and response suffice. Separating layers becomes valuable when tracking progress, rerunning, sharing, downloading files, paginating, or auditing is needed.

One definition can spawn many runs. Two runs with identical parameters may still yield different results if source data or rule versions changed in between.

## 2. Choosing the Model Based on Needed Behavior

| Scenario | Suitable model | Contract characteristics |
|---|---|---|
| Fast aggregation over current data | `GET /sales-summary?...` | Reads a computed representation; may change when data changes |
| Computation needing large structured input | `POST /shipping-quotes` | Body has clear schema; returns result immediately or creates quote with ID |
| Long-running report needing tracking | `POST /report-runs` | Creates a run; returns URI for tracking |
| Filters to save and reuse | `POST /saved-queries` | Saves query definition without necessarily executing it |
| Result set needing stability across reads | `POST /query-runs` then read results | Decouples execution time from per-page read time |

### GET Fits When Clients Only Request a Read

A small aggregation can be exposed as:

~~~http
GET /sales-summary?from=2026-10-01&to=2026-11-01&currency=VND
Accept: application/json
~~~

A successful response may be `200 OK` with total revenue and calculation timestamp.

GET must preserve safe semantics: the client is not requesting a business state change. The server may still log, populate internal caches, or collect operational metrics. Those incidental activities differ from GET implicitly enqueuing a business job, incurring charges, or emailing reports to others.

Computations via GET can still be resource-intensive. Limit date ranges, grouping counts, and query costs; safe semantics does not mean zero processing cost.

### POST Fits When Submitting Processing Commands or Creating Resources

When inputs are complex, POST can carry an expression or parameter object in the body. Do not rely on a GET body to pass inputs because many intermediaries do not handle it the way clients expect.

POST does not have to write a new data row. It can ask the server to process the request payload. However, if the result needs to be re-read or referenced elsewhere, creating a resource with a URI usually makes the contract easier to use.

For long-running reports, instead of holding a connection open for minutes, the client creates a run and tracks status with GET.

## 3. End-to-End Revenue Report Model

Suppose the system needs to:

- Aggregate paid revenue by day.
- Run over a bounded time range.
- Allow users to close the page and return later to view results.
- Allow paginated reading and CSV download.
- Retain results for seven days.

A resource model could be:

| Resource | Illustrative URI | Responsibility |
|---|---|---|
| Report definition | `/report-definitions/revenue-summary` | Describes parameters, columns, and aggregation rules |
| Run collection | `/report-runs` | Accepts creation requests and lists visible runs |
| Single run | `/report-runs/rpt_7f3a` | Provides status, timestamps, definition version, and links |
| Run result | `/report-runs/rpt_7f3a/result` | Provides metadata and result rows |
| Result file | `/report-runs/rpt_7f3a/artifacts/art_csv1` | Serves generated CSV file content |

The result URI sits under a run to express ownership. There is no need to cram every filter into the path or create deep URIs mirroring source tables.

In this design, each run has at most one logical JSON result and can have multiple export artifacts. If the domain permits multiple result sets per run, the model can switch to a `/results` collection with separate IDs per set.

### Overall Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant W as Worker
    C->>A: POST /report-runs
    A-->>C: 202 Accepted + Location
    A->>W: Dispatch accepted job
    C->>A: GET /report-runs/rpt_7f3a
    A-->>C: 200, status=RUNNING
    W->>A: Publish result and SUCCEEDED status
    C->>A: GET /report-runs/rpt_7f3a
    A-->>C: 200, result link
    C->>A: GET /report-runs/rpt_7f3a/result
    A-->>C: 200, metadata and rows
~~~

The diagram depicts only the external contract and background processing roles. It does not require workers to call back into the API over HTTP; actual implementations can use databases, queues, or shared state stores.

## 4. Creating a Run and Expressing Acceptance

~~~http
POST /report-runs HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: revenue-oct-2026-request-01

{
  "reportDefinitionId": "revenue-summary",
  "parameters": {
    "fromInclusive": "2026-09-30T17:00:00Z",
    "toExclusive": "2026-10-31T17:00:00Z",
    "timeZone": "Asia/Ho_Chi_Minh",
    "currency": "VND",
    "groupBy": "DAY"
  }
}
~~~

The range above corresponds to the start of 2026-10-01 through the start of 2026-11-01 in the chosen time zone. The input convention is `[fromInclusive, toExclusive)`: include the start boundary, exclude the end boundary. Two consecutive periods therefore never double-count a transaction on the boundary.

The report definition's aggregation rules must also clarify: whether payment time or order-creation time is used, how refunds are treated, which statuses are excluded, and at which step rounding occurs. A pair of dates alone cannot define what the revenue figure means.

Example acceptance response:

~~~http
HTTP/1.1 202 Accepted
Location: /report-runs/rpt_7f3a
Content-Type: application/json
Cache-Control: no-store

{
  "id": "rpt_7f3a",
  "status": "QUEUED",
  "definitionVersion": 3,
  "submittedAt": "2026-11-02T02:00:00Z",
  "pollAfterSeconds": 3,
  "links": {
    "self": "/report-runs/rpt_7f3a"
  }
}
~~~

`202 Accepted` confirms only that the request was accepted for processing; it does not guarantee the report will succeed. `Location` in this contract points to the tracking resource. `pollAfterSeconds` is an API-specific hint helping clients avoid polling too aggressively.

### Distinguishing 200, 201, and 202

| Code | When appropriate |
|---|---|
| `200 OK` | Synchronous calculation completed and the body contains the result |
| `201 Created` | Request completed creating a new resource; `Location` identifies the created resource |
| `202 Accepted` | Request was accepted, yet requested processing is not yet complete |

If POST's contract is purely "create a run resource", `201` can still be appropriate even if that resource starts in a pending state. The running example picks `202` because the request is framed as an incomplete request to create and execute a report. Keep the choice consistent and documented; never assume every response with an ID must use `201`.

Before returning `202`, the system must persist the request durably enough to recover from process crashes. If writing data and enqueuing happen in two different systems, close the gap between them—for instance, using a transactional outbox. An ID held only in one process's memory is not a reliable tracking promise.

## 5. Run Statuses and HTTP Statuses

Basic lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> FAILED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

`FAILED` from the queue can happen when the system determines the job cannot start after its retry policy. If cancellation is supported, states like `CANCEL_REQUESTED` and `CANCELLED` can be added, provided accepting a stop request is clearly separated from the job actually stopping.

A succeeded run:

~~~json
{
  "id": "rpt_7f3a",
  "status": "SUCCEEDED",
  "definitionVersion": 3,
  "submittedAt": "2026-11-02T02:00:00Z",
  "startedAt": "2026-11-02T02:00:01Z",
  "completedAt": "2026-11-02T02:00:08Z",
  "snapshotId": "snap_86",
  "dataAsOf": "2026-11-02T01:59:00Z",
  "resultExpiresAt": "2026-11-09T02:00:08Z",
  "links": {
    "self": "/report-runs/rpt_7f3a",
    "result": "/report-runs/rpt_7f3a/result",
    "csv": "/report-runs/rpt_7f3a/artifacts/art_csv1"
  }
}
~~~

Publish `SUCCEEDED` only after the required results are ready to read. If CSV generation happens after JSON results, model CSV export as a separate resource or expose a separate file status; never treat a non-working link as an available file.

Percentage progress is optional. When total workload is unknown, a stage such as `READING_SOURCE` or `AGGREGATING` is more honest than a faked incrementing number. If progress is provided, state what work it measures and how it can change.

### A Failed Job Does Not Mean GET Should Return 500

~~~http
GET /report-runs/rpt_failed1 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "rpt_failed1",
  "status": "FAILED",
  "completedAt": "2026-11-02T02:00:06Z",
  "error": {
    "code": "SOURCE_TIMEOUT",
    "message": "Could not read data source within the allowed time.",
    "retryable": true
  },
  "links": {
    "self": "/report-runs/rpt_failed1"
  }
}
~~~

HTTP `200` here states that reading the run resource succeeded. The `status` field states that the internal business job failed. `500` is appropriate only when the HTTP read operation itself encounters a server error, not as a stand-in for every `FAILED` state.

If reruns are permitted, the client creates a new run. `retryOf` can link history; never erase failure traces by silently mutating the same ID into a new run.

## 6. Results Need Their Own Data Contract

Report results should not be just a contextless array of numbers. Clients need units, time ranges, grouping criteria, and data cutoff timestamps.

~~~http
GET /report-runs/rpt_7f3a/result?limit=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "rpt_7f3a-result-page1-v1"

{
  "runId": "rpt_7f3a",
  "snapshotId": "snap_86",
  "definitionVersion": 3,
  "dataAsOf": "2026-11-02T01:59:00Z",
  "period": {
    "fromInclusive": "2026-09-30T17:00:00Z",
    "toExclusive": "2026-10-31T17:00:00Z",
    "timeZone": "Asia/Ho_Chi_Minh"
  },
  "currency": "VND",
  "groupBy": "DAY",
  "totals": {
    "paidOrderCount": 142,
    "revenue": "125000000"
  },
  "rows": [
    {
      "date": "2026-10-01",
      "paidOrderCount": 8,
      "revenue": "6000000"
    },
    {
      "date": "2026-10-02",
      "paidOrderCount": 10,
      "revenue": "8500000"
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-page-token-2"
  },
  "links": {
    "next": "/report-runs/rpt_7f3a/result?limit=2&cursor=opaque-page-token-2"
  }
}
~~~

In this example:

- `totals` is the total across the entire result, not the sum of the two rows on the current page.
- `revenue` is a decimal string in the declared currency. This contract decision prevents clients from converting into floating-point numbers and losing precision.
- `date` is a calendar date in `timeZone`; it is not a UTC timestamp stripped of its time component.
- The result includes one row per day in the period, even days with zero revenue. A system choosing to omit empty days must document that explicitly.
- This report sums only amounts in the same `currency`. If currency conversion exists, define conversion rules and exchange-rate timestamps rather than directly adding different currency units.

Java code should use `BigDecimal` for monetary math, following rounding rules set in the report definition. Serializing as strings or JSON numbers must be agreed upon with clients; changing types across responses breaks contracts.

### Three Timestamps That Cannot Substitute for Each Other

| Information | Meaning |
|---|---|
| `fromInclusive` to `toExclusive` range | Selects which business events belong to the period |
| `dataAsOf` | Point up to which source data was observed or frozen |
| `completedAt` | When the system finished processing |

For example, a late-entered refund on Nov 3 can change the October report when rerun on Nov 4. Both reports cover the same business period yet reflect different data cutoff times.

`dataAsOf` must reflect the actual source mechanism. In a lagged data warehouse, it may be the synced watermark. Simply writing the job start time into this field does not create snapshot consistency.

If reproducibility is needed, store definition version, normalized parameters, and source snapshot ID or data version. Saving only SQL and execution time is rarely enough to reproduce results after source data changes.

## 7. Live Query Results vs. Fixed Result Sets

### Reading a Live Query

~~~http
GET /orders?status=PAID&sort=paidAt,id&limit=50
~~~

This is usually a collection filtered at request time. Subsequent pages may be read after data has changed. The API must specify the consistency level clients can expect.

### Saving a Query Definition

~~~http
POST /saved-queries
Content-Type: application/json

{
  "name": "Paid orders",
  "entity": "orders",
  "filters": [
    {
      "field": "status",
      "operator": "EQ",
      "value": "PAID"
    }
  ],
  "sort": [
    { "field": "paidAt", "direction": "ASC" },
    { "field": "id", "direction": "ASC" }
  ]
}
~~~

This resource saves query intent. It is not a copy of data. Rerunning a saved query may return different orders if source data changed.

A query DSL must restrict allowed fields, operators, and complexity. Never accept arbitrary table names, column names, or SQL fragments for string concatenation.

### Creating a Query Run

~~~http
POST /query-runs
Content-Type: application/json

{
  "savedQueryId": "sq_paid_orders",
  "savedQueryVersion": 4
}
~~~

If the API promises stable results, the run must bind to a snapshot or a materialized result set. All pages of that run then read the same logical data.

Saved queries and query runs can have distinct lifecycles. Updating a saved query to version 5 must never silently alter conditions of a run locked at version 4.

### Pagination Must Preserve Query Meaning

In the revenue report, row order is ascending by date. For results where sort keys may tie, add a stable tie-breaker such as `paidAt, id`.

A cursor should bind to:

- The run or snapshot being read.
- Next read position and sort order.
- Filters and representation options affecting results.
- Expiration time, if set by the contract.

Cursors can be signed or point to server-side state to prevent tampering. Never put sensitive info into publicly decodable tokens and treat base64 encoding as security.

Cursors only mark position; they do not make source data immutable. If source rows update between requests, keyset pagination still may not deliver the snapshot the business expects.

With `limit=50`, an empty first page should return `200` with `rows: []` and no next-page link. That is a successful query for an empty set. `404` is for when the requested resource does not exist or is treated as non-existent under access control policies.

## 8. Retries and Idempotency When Creating Jobs

Typical scenario:

1. Client sends POST to create a report.
2. Server records `rpt_7f3a`.
3. Connection drops before client receives the response.
4. Client resends the same intent.

If every POST creates a new job, the user gets two reports and the server may spend twice the compute.

The illustrative system supports `Idempotency-Key` as a dedicated contract feature. The server stores the key scoped to tenant/caller and operation type, paired with a fingerprint of the normalized request:

| Case | Behavior to specify |
|---|---|
| New key and valid request | Record one run and map key to that run |
| Same key, same content, within retention | Return same run identity per published replay policy |
| Same key with different content | Reject, e.g., `409 Conflict` with code `IDEMPOTENCY_KEY_REUSED` |
| Expired key | May be treated as a new request; clients must know this limit |

Two concurrent requests with the same key must also create only one run. Guarantee this via atomic storage or uniqueness constraints, not just an in-memory "already exists?" check.

Document key retention duration and scope in API docs. This header is not a default guarantee understood by every POST endpoint or proxy.

Identical parameters do not always mean identical intent. Users may intentionally rerun a report after data updates; then they need a new key and a new run.

Furthermore, HTTP request deduplication differs from internal execution deduplication. Queues can redeliver messages. Workers must verify ownership, manage transitions, and publish results without duplicating side effects. If a job also sends emails or calls billing services, those effects need corresponding deduplication too.

## 9. Caching, Result Files, and Retention Periods

### Separate Caching Policies for Status and Results

Status resources change rapidly from `QUEUED` to `RUNNING` and terminal states. The example picks `Cache-Control: no-store` to reduce stale-status risk. Another API may use short caches or revalidation if the contract allows.

Completed, immutable results can use `ETag`:

~~~http
GET /report-runs/rpt_7f3a/result?limit=2 HTTP/1.1
If-None-Match: "rpt_7f3a-result-page1-v1"
~~~

If the representation remains valid and unchanged, the server can return `304 Not Modified` so the client reuses its cached body. Authentication and authorization must still execute per the resource's policy.

ETags must match the selected representation, accounting for page, parameters, and relevant variants. Never reuse the same strong ETag across different bodies merely because they belong to the same run.

`private` allows client-private caches while forbidding shared caches from storing per that directive. `no-store` is better when sensitive data should avoid cache storage. Random IDs or hard-to-guess URIs do not replace cache policies and authorization.

### Export Files Are Resources with Clear Metadata

A CSV artifact can be read directly:

~~~http
GET /report-runs/rpt_7f3a/artifacts/art_csv1 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=UTF-8
Content-Disposition: attachment; filename="revenue-2026-10.csv"
Cache-Control: private, max-age=60
ETag: "art_csv1-v1"

date,paidOrderCount,revenue,currency
2026-10-01,8,6000000,VND
2026-10-02,10,8500000,VND
~~~

The body above shows only the first two lines for illustration. The download contract must clarify whether the file holds full results or a partial subset; this example chooses full results.

If exported data contains user-entered strings that will open in spreadsheets, define a policy for cells that could be interpreted as formulas. Standard CSV escaping of commas and quotes does not mitigate formula injection risks.

When files reside in object storage, the API can check permissions and return `303 See Other` to a time-limited download URL. Treat signed URLs as capability credentials; avoid logging them publicly and never treat them as the artifact's permanent canonical URI.

### Result Expiration Does Not Necessarily Delete Run History

In the example, `resultExpiresAt` marks when the system stops serving results. Run metadata may stay for auditing:

- `GET /report-runs/rpt_7f3a` still returns `SUCCEEDED`, along with info that results expired.
- `GET /report-runs/rpt_7f3a/result` can return `410 Gone` when the server still knows results were intentionally purged.
- If no trace is kept or existence-hiding policy requires it, `404` may be more appropriate.

Never return an empty set in place of purged results; clients will mistakenly think the report truly had zero data.

Cache lifetimes should align with result-serving lifetimes. However, a downloaded or cached response cannot be reliably revoked merely by deleting the file on the server. The business must distinguish serving lifetime, internal storage retention, and client-side copy usage policy.

## 10. Authentication, Authorization, and Job Limits

Every run must bind to the tenant and principal from the authenticated context. Never trust a client-sent `tenantId` field as authorization proof.

Permission checks serve distinct purposes at multiple points:

| Checkpoint | Question to answer |
|---|---|
| Create run | May the caller use this definition and data scope? |
| Worker reads source | Does the job read only the assigned tenant, filters, and scope? |
| Read status | Is the current caller permitted to know this job exists? |
| Read results, download files | Does the current caller still have access to the aggregated data? |

Permission to view metadata does not imply permission to download detailed data. Policies must be applied uniformly across every read path, including artifacts and temporary download URLs.

If user permissions change while a job is running, specify whether the job continues and how permissions are checked upon download. Never let a single check at POST turn into perpetual read access.

Aggregated reports can still leak sensitive data. For instance, a group with only one customer can expose info even if the response omits names. Depending on the domain, restrict grouping dimensions, exportable columns, or granularity.

To prevent a report request from turning into unbounded work, the contract must cap date ranges, grouping dimensions, row counts, file sizes, and concurrent jobs. When callers exceed request/job quotas, return `429 Too Many Requests` per policy; when the system temporarily cannot accept work, return `503 Service Unavailable`. Return `202` only when work can genuinely be persisted and tracked.

## 11. Mapping to Java/Spring

The snippet below illustrates the HTTP layer for creating and reading runs. It is a communication skeleton, not a standalone runnable app: authentication config, service implementation, state store, worker, and error mapper are needed.

The example assumes a Java project supporting records, with Spring Web and Jakarta Bean Validation. DTOs below belong in separate Java files in a project layout; they are grouped here for readability.

~~~java
public record CreateRunRequest(
    @jakarta.validation.constraints.NotBlank
    String reportDefinitionId,

    @jakarta.validation.Valid
    @jakarta.validation.constraints.NotNull
    ReportParameters parameters
) {}

public record ReportParameters(
    @jakarta.validation.constraints.NotNull
    java.time.Instant fromInclusive,

    @jakarta.validation.constraints.NotNull
    java.time.Instant toExclusive,

    @jakarta.validation.constraints.NotBlank
    String timeZone,

    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Pattern(regexp = "[A-Z]{3}")
    String currency,

    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Pattern(regexp = "DAY")
    String groupBy
) {}

public enum RunStatus {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

public record RunError(
    String code,
    String message,
    boolean retryable
) {}

public record RunView(
    String id,
    RunStatus status,
    int definitionVersion,
    java.time.Instant submittedAt,
    java.time.Instant startedAt,
    java.time.Instant completedAt,
    String snapshotId,
    java.time.Instant dataAsOf,
    java.time.Instant resultExpiresAt,
    Integer pollAfterSeconds,
    RunError error,
    java.util.Map<String, String> links
) {}

public interface ReportRunService {
    RunView submit(
        String subject,
        String idempotencyKey,
        CreateRunRequest request
    );

    RunView findVisible(String subject, String runId);
}
~~~

`@Pattern` checks only syntactic format. Three uppercase letters do not prove the currency is supported by the system. The service must still validate date ranges, period length, time zone, report definition, permissions, and allowed business values.

~~~java
import java.net.URI;
import java.security.Principal;

import jakarta.validation.Valid;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/report-runs")
public class ReportRunController {

    private final ReportRunService service;

    public ReportRunController(ReportRunService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<RunView> create(
            @Valid @RequestBody CreateRunRequest request,
            @RequestHeader(
                value = "Idempotency-Key",
                required = false
            ) String idempotencyKey,
            Principal principal) {

        RunView run = service.submit(
            principal.getName(),
            idempotencyKey,
            request
        );

        return ResponseEntity.accepted()
            .location(URI.create("/report-runs/" + run.id()))
            .cacheControl(CacheControl.noStore())
            .body(run);
    }

    @GetMapping("/{runId}")
    public ResponseEntity<RunView> get(
            @PathVariable("runId") String runId,
            Principal principal) {

        RunView run = service.findVisible(
            principal.getName(),
            runId
        );

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(run);
    }
}
~~~

These endpoints must be configured to require authentication so `Principal` is available when controllers run. In multi-tenant systems, the service must resolve and verify tenant from trusted context alongside subject; username alone is not a complete authorization model.

`submit` handles validation, request normalization, idempotency, and durable job persistence before returning. This controller uses a replay policy returning `202` and the same ID for repeats within retention; status in the body may have progressed. If the API chooses a different replay policy, the HTTP layer must match it.

`findVisible` must verify permissions on the requested run itself. Never implement it by looking up the ID first and returning a raw entity with all internal fields.

Workers are triggered by background infrastructure, not by holding client connections in the controller. After aggregating using appropriate data types, the worker saves complete results and publishes the terminal status. Stuck runs need detection and recovery, such as time-bounded leases and retry caps.

For the result endpoint, the communication layer must also:

1. Check permissions and result retention status.
2. Distinguish not-ready, failed, and expired states.
3. Decode and validate the cursor against the exact run.
4. Return published result DTOs rather than re-running source queries per page.
5. Apply caching and conditional requests aligned with each representation.

Public DTOs should include only status, parameters, and links the caller is allowed to see. Never expose ORM entities, SQL queries, physical file paths, queue details, or stack traces.

## 12. Error Design and Describing the API Contract

The system needs a uniform error format with machine-readable codes and helpful user messages. The example below uses `application/problem+json`, with `code` as an API-defined extension field:

~~~http
GET /report-runs/rpt_7f3a/result HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "Run is not yet complete; read status at the tracking URI.",
  "instance": "/report-runs/rpt_7f3a/result",
  "code": "RESULT_NOT_READY"
}
~~~

`409` for unready results is a choice of the illustrative API. There is no single mandatory status code for every background-processing design. What must be preserved is letting clients distinguish job state from request errors and know the next step.

Reference contract table:

| Scenario | Response in this design |
|---|---|
| Malformed JSON, unreadable data types | `400 Bad Request` |
| Well-formed request with invalid report period | `422 Unprocessable Content` |
| Missing or invalid authentication credentials | `401 Unauthorized` per API auth mechanism |
| Authenticated yet not permitted to act | `403 Forbidden`, or `404` when policy hides resources |
| ID does not exist | `404 Not Found` |
| Run readable, including failed runs | `200 OK` with corresponding status |
| Read result while queued or running | `409`, code `RESULT_NOT_READY` |
| Read result of failed run | `409`, code `RUN_FAILED` and tracking link if permitted |
| Result purged, intentional trace retained | `410 Gone` |
| Caller quota exceeded | `429 Too Many Requests` |
| System temporarily unable to accept work | `503 Service Unavailable` |

Do not return internal data-source error details to clients. For example, timeout errors can include a correlation ID for operations lookup without leaking connection strings or internal info.

When documenting with OpenAPI, include:

- Request and response schemas, data types, status enums, and date-time formats.
- Required fields, nullable fields, and fields present only in certain states.
- `Location`, `ETag`, `Cache-Control`, cursor format, and idempotency policy.
- Chosen status codes and error schemas.
- How to fetch results, download artifacts, and serving retention periods.

For instance, `result` appears only after results are published; `completedAt` is absent while running. For the Java DTOs above, configure and document consistently whether null fields are omitted or returned as null. Never let JSON examples and schemas state conflicting contracts.

Documentation must also specify default sort order, page size limits, aggregation formulas, and the meaning of data timestamps. Such rules are hard to infer from `string` or `integer` schema types alone.

## 13. Scenarios Requiring Testing

The scenarios below help evaluate an implementation's contract; they do not require any specific testing framework.

| Group | Scenario and expected outcome |
|---|---|
| Acceptance | Valid POST returns `202`, readable `Location`, and durably persisted ID |
| Dates and times | Transaction at inclusive start included; at exclusive end excluded; days grouped in chosen time zone |
| Currency | Totals match rounding rules; different currencies never mixed |
| Status | Run transitions validly; `SUCCEEDED` never published before result is readable |
| Failure | GET on failed run returns `200` with `FAILED`; no internal error leaked |
| HTTP retries | Two requests with same key and body return same ID; test concurrently too |
| Key conflict | Same key with different body rejected per contract |
| Message redelivery | Worker reprocessing produces no duplicate results or side effects |
| Pagination | Reading all pages on same snapshot has no gaps/duplicates; cursor from another run rejected |
| Empty set | Valid result returns `200` with empty list or zero-value groups per published rules |
| Permissions | Another tenant cannot view status, result, or download artifacts |
| Permission changes | Permissions revoked before download handled per policy |
| Caching | ETag matches each representation; conditional GET never bypasses permission checks |
| Expiration | Expired result never turns into "report has no data" |
| Recovery | API/worker stopped after acceptance can still be tracked or recovered |

To test snapshots, read page one, mutate source data, then read page two. If the contract promises a fixed result set, that mutation must not shift remaining pages to new data.

To test durability, inject a failure at the boundary between persisting the job and dispatching to workers. Happy-path testing alone will never catch a request that returned `202` yet was never processed.

## 14. Common Mistakes

| Practice | Problem | Adjustment |
|---|---|---|
| GET silently spawns a billable report | Clients, caches, or prefetchers can accidentally trigger work | Use POST for create/run intent; GET for tracking and reading |
| Only renaming `/generateReport` to `/reports` | Name alone leaves inputs and lifecycle ambiguous | Define definition, run, and result clearly |
| Status resource without durable ID | Clients cannot resume tracking after connection drops | Persist job and issue a stable URI |
| Returning `202` while storing work only in memory | Restarts lose accepted requests | Use recoverable storage and handoff mechanisms |
| Each page GET reruns the source query | Pages and totals may reflect different timestamps | Freeze snapshot or publish actual consistency guarantees |
| Writing a timestamp and calling it a snapshot | A timestamp alone does not freeze the dataset | Use source-appropriate snapshotting/materialization |
| Returning `500` when the job failed | Clients cannot distinguish read errors from job failure | Return run representation with business status |
| Using hard-to-guess IDs as data protection | Anyone with the ID can access across tenants without checks | Enforce authorization on every resource and download path |
| Deleting results and returning an empty array | Misrepresents report meaning | Return expired or not-found responses per policy |
| Editing definition alters old results | Breaks historical auditability | Bind runs to versions and retain published results |

## 15. Practice Exercise

Design an "accounts receivable aging report by customer" API with three requirements: runs can take several minutes, results can be downloaded after closing the browser, and results must stay stable for seven days.

Write contracts for three operations:

1. Create a run with cutoff date and currency.
2. Read the status of a run.
3. Read result pages and download the export file.

For each operation, specify URI, method, request, response, HTTP codes, and authorization rules. Then answer:

- If the same request is sent twice due to a timeout, are two runs created?
- If payment data updates after reading page one, which data does page two reflect?
- If the job fails, where do clients see the error info?
- If results expired yet run history remains, what do both URIs return?
- If the report creator's permissions are revoked, who can still download the file?

A design meets requirements when clients can track jobs with a stable URI, understand exact data semantics, and handle retries, failures, and expirations without guessing server behavior.
