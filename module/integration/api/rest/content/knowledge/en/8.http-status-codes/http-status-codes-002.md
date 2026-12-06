# 200, 201, 202, 204 for Different Success Outcomes

## 1. Goal: Return a Success Code That Matches Resource State

In a **REST API**, HTTP codes in the **2xx** class all indicate that a request succeeded at some level, yet **200 OK**, **201 Created**, **202 Accepted**, and **204 No Content** do not carry the same meaning. Choosing the right code tells the client application whether a new resource exists, whether there is data to read, whether new work has been accepted for later processing, or whether the operation finished with no content to return.

This lesson belongs to the **Status Codes** chapter of the **INTEGRATION_API_REST** module. When designing APIs around resources, URIs, and HTTP methods, the status code is part of the **API contract**, alongside headers, response bodies, error formats, OpenAPI, authentication, authorization, caching, and retry/idempotency rules. Examples use Java/Spring MVC; the principles apply similarly across other stacks.

After this lesson, learners will be able to:

- Explain the **actual outcome** each of 200, 201, 202, and 204 commits to the client.
- Choose codes for GET, POST, PUT, PATCH, and DELETE based on the specific scenario rather than mechanically by method name.
- Design **Location**, **ETag**, **Cache-Control**, and **Retry-After** headers accurately when appropriate.
- Build an API contract for asynchronous tasks and status-tracking resources.
- Implement responses in Spring and test status, headers, body, and business side effects.
- Avoid common mistakes such as returning 200 for everything, returning 201 before a resource is created, or returning 204 with JSON.

**Scope limit:** this lesson analyzes only those four success codes. Other codes such as 400, 401, 403, 404, 409, 412, 422, 429, and 5xx remain essential when designing errors, but must not be used in place of success.

## 2. Quick Map of the Four Codes

| Code | Standard Name | Core Meaning | Response Body | Key Signals |
| --- | --- | --- | --- | --- |
| **200** | OK | The request **succeeded**; content meaning depends on the method | Usually returns a representation; for HEAD there is no response body | Does not implicitly assert a new resource was created |
| **201** | Created | The request **completed** and created **one or more new resources** | May contain a representation or creation details/result | **Location** should point to the primary new resource URI when appropriate |
| **202** | Accepted | The request **was accepted for processing**, but processing is **not yet complete** | Should explain current status and how to check progress | Does not guarantee the work will later succeed |
| **204** | No Content | The request **was processed successfully**, and the server **sends no response content** | **No body** | Fits when the client needs no representation back |

Two quick deciding questions:

1. **Has the request finished by the time the response is sent?** If it was just queued for later processing, consider **202**. If it has completed, consider **200 / 201 / 204**.
2. **If completed, is there a new resource, and does the client need a representation?** New resource created -> **201**. Success with result data -> **200**. Success with no content to return -> **204**.

These are guiding rules; HTTP semantics also depend on the method and specific resource contract. **A POST does not always return 201, and a DELETE does not always have to return 204.**

## 3. 200 OK: Success with a Result for the Client to Use

### 3.1. When to Use 200?

**200 OK** indicates that the request succeeded. In REST APIs, it is commonly used when:

- **GET** reads a single resource or a list successfully, including an empty list that still has a representation.
- **POST** performs an operation successfully without creating a new resource, or returns a completed processing result.
- **PUT/PATCH** updates an existing resource and wants to return the new representation.
- **DELETE** completes and returns result details per the designed contract (whereas **204** fits if returning no body).

Example reading an order:

~~~http
GET /orders/ord_123 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_123",
  "status": "confirmed",
  "totalAmount": 125000,
  "currency": "VND"
}
~~~

**Reason for choosing 200:** the resource already exists and the server returns its representation. Status **200** does not say that the server just created a new order.

Example of a list with no items yet:

~~~http
GET /orders?status=pending&page=0&size=20 HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": 0,
  "size": 20,
  "totalElements": 0
}
~~~

An empty list is not automatically a **404** error. The list endpoint can still be valid, and the filter simply matched no items. **204** here is not wrong in every design, but it forces clients to handle a different response shape instead of the same list schema; **200 with an empty array** is usually easier to consume for consistent pagination contracts.

### 3.2. 200 Does Not Mean the Response Must Be JSON

HTTP defines the content meaning of **200** by method. **GET** typically includes the resource's representation; **HEAD** returns the same metadata class as GET but **without a body**. Therefore, you must not make an absolute rule that "200 always has JSON." The API contract must specify the method, media type, and concrete body.

If a successful **GET** has a resource without optional fields, you can return **200** with an appropriate representation or **204** if the API intentionally returns no content. Choose consistently to avoid forcing clients to guess the structure.

### 3.3. 200 for Update Operations

~~~http
PATCH /profiles/u_42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"displayName":"Lan"}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{
  "id": "u_42",
  "displayName": "Lan",
  "version": 7
}
~~~

The API finished updating and provides the new state for the app to display. If there is no need to return a representation, **204** can be chosen instead of **200**, depending on the contract.

## 4. 201 Created: The Operation Finished Creating a Resource

### 4.1. Conditions for Using 201

**201 Created** means the request **has been fulfilled** and created one or more new resources. In REST APIs, the typical case is **POST** to a collection to create a resource:

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-create-8d1

{
  "productId": "sku_10",
  "quantity": 2
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /orders/ord_123
Content-Type: application/json
ETag: "order-v1"

{
  "id": "ord_123",
  "productId": "sku_10",
  "quantity": 2,
  "status": "created"
}
~~~

Contract message:

- The server has **finished creating the order resource** with ID **ord_123**.
- **Location: /orders/ord_123** gives the primary URI of the new resource, so the client can call GET when needed.
- The response body **may** contain a representation of the newly created resource. A body is not mandatory in every case; whether it is needed depends on the API.
- **201** confirms that creating the resource **has completed**; not every related business workflow (shipping, payment, sending email) has necessarily finished.

**Distinguish the resource from the business workflow:** You can finish creating an order in status **pending_payment** and return **201**, even though payment happens later. If the **order creation** itself is still queued and it is not yet certain the order exists, **202** may be more appropriate. What decides this is **what the server commits has completed**.

### 4.2. Location and Content-Location Are Not the Same

For **201**, **Location** identifies the URI of the primary newly created resource if the header is provided. Without Location, HTTP uses the request's target URI to identify the primary resource per message semantics, but with a **POST to a collection**, the target URI is the collection rather than the new resource. Thus, API practice should **explicitly return Location** when clients need to access the new resource.

**Content-Location** serves a different purpose: it identifies the representation enclosed in the body. Do not use Content-Location as a blind copy of Location without understanding its semantics.

The URI in **Location** can be relative (such as **/orders/ord_123**) or absolute (such as **https://api.example.test/orders/ord_123**) under HTTP. When deployed behind a reverse proxy, ensure the public hostname/scheme is accurate if generating absolute URIs from the request.

### 4.3. PUT Can Return 201

POST is not the only method that creates resources. If the client picks the URI and **PUT** succeeds when the resource did not previously exist, the appropriate result is **201**:

~~~http
PUT /user-preferences/u_42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"theme":"dark"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /user-preferences/u_42
~~~

If the resource already existed and was replaced/updated via PUT, the server can return **200** with a representation or **204** with no body. **PUT** is **idempotent** with respect to the desired state; repeating the same request can yield **201** the first time and **200/204** on subsequent calls without violating idempotency.

### 4.4. 201 Is Not "The Server Received the Request"

Merely putting a creation command onto a queue does not prove the resource was created. If the server returns **201** before the resource actually exists and the job later fails, the client received a false commitment. For asynchronous processing, clearly define **which resource is created synchronously** (if any) and which work remains unfinished; **202** with a status resource can be used.

## 5. 202 Accepted: Accepted for Processing, Final Success Not Confirmed

### 5.1. When to Use 202?

**202 Accepted** indicates that the server **has accepted the request for processing**, but **has not completed** the work. The action might run later, fail, or never execute if conditions change; thus status 202 **does not guarantee final success**.

Suitable for tasks such as:

- Generating large reports, exporting data, processing video or images.
- Importing a file with hundreds of thousands of rows.
- Starting a multi-step workflow with long wait times.
- Submitting background work via a queue with an explicit tracking ID.

Example report generation request:

~~~http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: report-2026-11-18-01

{
  "type": "sales",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-17"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op_900
Retry-After: 5
Cache-Control: no-store
Content-Type: application/json

{
  "operationId": "op_900",
  "status": "queued",
  "statusUrl": "/operations/op_900"
}
~~~

Here **Location** pointing to the status resource is a **useful API design convention**, not a mandatory requirement for every 202 response. **Retry-After: 5** hints at how long to wait before checking again; clients still need a bounded backoff strategy. The body should describe the current state and how to learn the final outcome.

### 5.2. Tracking Status via a Resource

After receiving 202, the client fetches the status:

~~~http
GET /operations/op_900 HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_900",
  "status": "running",
  "progressPercent": 45
}
~~~

When completed:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_900",
  "status": "succeeded",
  "resultUrl": "/reports/rpt_77"
}
~~~

Then:

~~~http
GET /reports/rpt_77 HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "rpt_77",
  "status": "ready",
  "downloadUrl": "/reports/rpt_77/file"
}
~~~

**Why does GET status return 200 instead of continuing to return 202?** Because the GET request **succeeded in reading the current status resource**, even though the job described by that resource is still running. An API may choose another convention per contract, but the approach above cleanly separates the **status of the current HTTP request** from the **business status of the job**.

HTTP has no mechanism to retroactively change a 202 response's status to 201 or 500 after the response has been sent. The client must query the status, receive an authenticated webhook, or use a separately defined update mechanism.

### 5.3. Terminal States Must Include Failure

For example, the job can transition to **failed**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_900",
  "status": "failed",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to read the data source to generate the report."
  }
}
~~~

Here **GET /operations/op_900** still succeeds (**200**) because the client successfully read the status resource. The **internal job error** is represented via **status: failed** and error details; it does not have to be an HTTP 500 for a GET request that succeeded.

The contract should include at least **queued**, **running**, **succeeded**, and **failed**, and may add **cancelled**, creation/update timestamps, result, error, and job retention period. Authorization is required so user A cannot read user B's jobs.

### 5.4. When Should You Not Return 202?

If you can immediately determine that the request is invalid or the caller lacks permission, return the appropriate error code (**400 / 401 / 403 / 422**, depending on the case) instead of hiding a guaranteed failure behind **202**. Accepting a job should be tied to **durably persisting the received request** per system requirements, rather than calling an enqueue method and returning 202 without knowing whether the command was retained.

If the backend has already completed the operation and the new resource exists, **201** expresses that more accurately. If the result was computed without creating a resource, **200** may fit.

## 6. 204 No Content: Done, with No Response Body

### 6.1. When to Use 204?

**204 No Content** means the server successfully processed the request and **has no additional content to send in the response body**. Commonly used when:

- **DELETE** finished deleting a resource and the client does not need a representation.
- **PUT/PATCH** finished updating, and the client already knows the state to display.
- A POST operation completed, created no new resource, and has no data to return, when the contract permits.

Example deleting a resource:

~~~http
DELETE /bookmarks/bm_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 204 No Content
~~~

The response ends right after the headers, **with no empty JSON, no string, and no body**. If the deletion is **not yet complete** and was only queued, consider **202**.

Example updating without needing a representation:

~~~http
PATCH /profiles/u_42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"displayName":"Mai"}
~~~

~~~http
HTTP/1.1 204 No Content
ETag: "profile-v8"
~~~

**ETag** can tell the client the version after updating even though the response has no representation. The client can perform a separate GET when it needs the full copy.

### 6.2. Things You Must Not Do with 204

- **Do not send JSON** such as empty braces **{}**, an empty array, or a "success" message.
- Do not configure the response as if JSON content needs parsing; clients are allowed to treat the body as **non-existent**.
- Do not assume **204 means the resource does not exist**; it is a **success** code, not **404 Not Found**.
- Do not use 204 to hide an **in-progress** job if the client needs to know when it actually completes.

If the client needs **deletedAt**, the count of processed records, a new version, or other business info, **200 with a body** may be more suitable.

### 6.3. DELETE and Idempotency

DELETE is defined as **idempotent** with respect to its **intended effect on the server**, which does not mean every call must return the same status. The first deletion can return **204**; the second time, once the resource is gone, the API can return **404** or **204** according to its contract and information-disclosure policy. What matters is that repeated calls do not cause unwanted side effects, such as charging fees or sending duplicate notifications.

## 7. Code Selection Matrix by Method and Outcome

| Request | Scenario | Appropriate Code | Reason |
| --- | --- | --- | --- |
| **GET /orders/123** | Order read successfully | **200** | Resource representation returned |
| **GET /orders?status=paid** | Valid list, empty | **200** | Collection still has an empty representation |
| **POST /orders** | New order created | **201** | New resource has a URI |
| **POST /orders** | Order creation command accepted for later processing | **202** | Creation completion not yet committed |
| **POST /orders/123/price-check** | Calculation finished and returns estimated price; no resource created | **200** | Processing result present |
| **POST /reports** | Report export job running in background | **202** | Can return a status resource |
| **PUT /settings/u42** | URI did not exist, created successfully | **201** | New resource was created |
| **PUT /settings/u42** | Replaced existing resource content, returning new copy | **200** | Completed, has body |
| **PUT /settings/u42** | Replaced, no body returned | **204** | Completed, no body |
| **PATCH /profiles/u42** | Updated, returning new copy | **200** | Client needs post-update state |
| **PATCH /profiles/u42** | Updated, no body returned | **204** | No representation to send |
| **DELETE /bookmarks/123** | Deleted completely, no body returned | **204** | Success, no content |
| **DELETE /exports/123** | Deletion request accepted, data cleanup in background | **202** | Work not yet complete |

Do not treat this matrix as a rule without exceptions. The API contract must state clearly **what resource exists after the request**, **what has completed**, and **which body/headers the client can expect**.

## 8. Decision Flow in API Design

~~~mermaid
flowchart TD
    A[Request passed validation and was contractually accepted] --> B{Processing completed?}
    B -->|No| C[202 Accepted: return status / job tracking path]
    B -->|Yes| D{Was a new resource created?}
    D -->|Yes| E[201 Created: new resource URI, optional body]
    D -->|No| F{Is there a result / representation to return?}
    F -->|Yes| G[200 OK: representation or result]
    F -->|No| H[204 No Content: no body]
~~~

This diagram applies to common CRUD and job examples and does not replace understanding per-method semantics. For example, a successful **HEAD** can be **200** even without a body because that is the method's rule, not because every bodyless response must use **204**.

When designing, write a **commitment statement** for each response:

- **200:** "This request succeeded; here is the current result."
- **201:** "This resource has been created; it can be accessed via this URI."
- **202:** "We accepted the work; here is how to track it."
- **204:** "This operation has completed; there is no additional content."

## 9. Related Headers, Caching, and Idempotency

### 9.1. Location

- Especially useful with **201** so clients can find the new resource.
- With **202**, can point to an **operation/status resource** by API convention.
- Do not treat Location as proof that a job completed; **202** and **201** make different commitments.

### 9.2. ETag and Conditional Updates

**ETag** identifies a representation version and can help prevent overwrites when two clients update the same resource. Example:

~~~http
GET /profiles/u_42 HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"id":"u_42","displayName":"Lan"}
~~~

The client sends a conditional update:

~~~http
PATCH /profiles/u_42 HTTP/1.1
Host: api.example.test
If-Match: "profile-v7"
Content-Type: application/merge-patch+json

{"displayName":"Mai"}
~~~

If the ETag still matches and the server finishes updating, return **200** or **204**. If the ETag does not match and the precondition fails, the appropriate code is **412 Precondition Failed**. Therefore 2xx codes must go hand in hand with concurrency control policies, not just clean JSON design.

### 9.3. Cache-Control

Do not assume every **200** response should be cached. HTTP caches follow specific rules regarding methods, codes, and metadata; some success responses, especially **200** and **204**, can be cached heuristically if conditions allow.

For personal data, tokens, operation status, or rapidly changing info, design explicit cache directives, such as:

~~~http
Cache-Control: private, no-store
~~~

For public, rarely changing data, use **Cache-Control**, **ETag**, and conditional GET per contract. Do not choose caching solely because a response is 200 or 204; assess sensitivity, user scope, freshness, and invalidation strategy.

### 9.4. Idempotency on Client Retries

A timeout leaves the client unsure whether the initial POST was processed. If it resends and the server creates a new order again, duplicates occur. For APIs that create resources or important jobs, you can support **Idempotency-Key** as part of the application contract:

1. The client generates a stable key for one **business intent**.
2. The server stores the key, user scope, and request fingerprint along with the processing outcome per designed policy.
3. If the client retries with the same key and valid payload, the server returns the corresponding outcome or lets it track the same operation, avoiding duplicate side effects.
4. If the same key is sent with a different payload, the server returns a conflict error per contract; key TTL/lifecycle and security constraints are required when storing keys.

For a completed order-creation POST, the retry can receive the same **201**, **Location**, and body per the API's idempotency policy; for an accepted job, it can receive the same **202** and operation ID. Never assume idempotency is a default property of POST.

### 9.5. Retry-After for Background Work

**Retry-After** can be used when returning **202** to suggest when to check status, though it is not a promise that the job will finish by that exact time. Clients should cap polling attempts, increase wait intervals as needed, and respect API rate limits.

## 10. Illustrative Implementation with Java and Spring MVC

The snippets below focus on the **HTTP contract and returning statuses**. Services, interfaces, and DTOs are examples; validation, authorization, transactions, idempotency key persistence, and exception handling must be completed in a real application.

### 10.1. Creating, Reading, Updating, and Deleting Orders

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    // New resource created and persisted successfully => 201
    @PostMapping
    public ResponseEntity<OrderDto> create(@Valid @RequestBody CreateOrderRequest request) {
        OrderDto created = service.create(request);
        URI location = URI.create("/orders/" + created.id());
        return ResponseEntity.created(location).body(created);
    }

    // Read existing resource => 200
    @GetMapping("/{id}")
    public ResponseEntity<OrderDto> get(@PathVariable String id) {
        return ResponseEntity.ok(service.get(id));
    }

    // Updated and returning the new state => 200
    @PatchMapping("/{id}")
    public ResponseEntity<OrderDto> update(
            @PathVariable String id,
            @Valid @RequestBody UpdateOrderRequest request) {
        OrderDto updated = service.update(id, request);
        return ResponseEntity.ok(updated);
    }

    // Deleted with no content to return => 204
    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.delete(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

**Constraints to add in a real implementation:** authentication and per-order authorization; validating quantities and data types; handling missing resources; transactions on creation; idempotency policies; conditional updates when needed; mapping business errors to appropriate 4xx/5xx statuses. Naming a method **create** does not by itself make **201** right: the service must actually create the resource before returning.

**Note on creating with PUT:** if using a PUT endpoint for a client-identified resource, the service must report whether the resource was **newly created** or **already existed** so the controller chooses **201** or **200/204** with accurate semantics.

### 10.2. Accepting a Report Generation Request for Background Processing

~~~java
@RestController
@RequestMapping("/reports")
public class ReportController {
    private final ReportJobService service;

    public ReportController(ReportJobService service) {
        this.service = service;
    }

    // Job durably recorded; main processing happens later => 202
    @PostMapping
    public ResponseEntity<OperationAcceptedDto> requestReport(
            @Valid @RequestBody CreateReportRequest request) {
        OperationDto operation = service.enqueue(request);
        URI statusUri = URI.create("/operations/" + operation.id());

        return ResponseEntity.accepted()
                .location(statusUri)
                .header(HttpHeaders.RETRY_AFTER, "5")
                .body(new OperationAcceptedDto(operation.id(), "queued", statusUri.toString()));
    }
}
~~~

Status resource at a separate endpoint:

~~~java
@RestController
@RequestMapping("/operations")
public class OperationController {
    private final ReportJobService service;

    public OperationController(ReportJobService service) {
        this.service = service;
    }

    // GET current job state succeeded => 200,
    // even if job is still queued/running or has failed.
    @GetMapping("/{id}")
    public ResponseEntity<OperationDto> getStatus(@PathVariable String id) {
        return ResponseEntity.ok(service.getOperation(id));
    }
}
~~~

The line **service.enqueue(request)** must create/save enough state for the client to track the job; never return **202** if acceptance itself failed. A job can end up **failed** in business terms, and the client observes that via GET on the operation.

### 10.3. Illustrative DTOs and Service Contracts

~~~java
public record CreateOrderRequest(String productId, int quantity) {}
public record UpdateOrderRequest(String status) {}
public record OrderDto(String id, String status) {}

public interface OrderService {
    OrderDto create(CreateOrderRequest request);
    OrderDto get(String id);
    OrderDto update(String id, UpdateOrderRequest request);
    void delete(String id);
}

public record CreateReportRequest(String type, String fromDate, String toDate) {}
public record OperationAcceptedDto(String operationId, String status, String statusUrl) {}
public record OperationDto(String id, String status, String resultUrl) {}

public interface ReportJobService {
    OperationDto enqueue(CreateReportRequest request);
    OperationDto getOperation(String id);
}
~~~

These minimal records **do not reflect full validation, security, and state machines**. If a service returns an uncreated/non-existent resource or has a race condition between the queue and database, the controller has the right status on paper while the API contract remains broken.

## 11. Testing the HTTP Contract

Merely asserting "the request throws no exception" is not enough. Verify **status**, **headers**, **body**, and **side effects**. With Spring, you can use MockMvc for controllers and integration tests for transactions, databases, and queues.

### 11.1. Minimum Tests

| Scenario | Expected Status | What to Verify |
| --- | --- | --- |
| GET valid order | **200** | Content-Type and body match resource/ID |
| GET empty list | **200** | Pagination schema, items = [] |
| POST order creation complete | **201** | Correct Location, resource retrievable, no duplication on retry with same idempotency key |
| PUT creating new resource at specific URI | **201** | Resource created and Location accurate if provided |
| PUT/PATCH updating and returning representation | **200** | Body reflects persisted state |
| DELETE complete, no body | **204** | Response has no body; resource gone per contract |
| PATCH update complete, no body | **204** | Empty body; ETag updated if used by contract |
| POST background report processing | **202** | Valid operation ID and status URL; job durably persisted |
| GET status of running job | **200** | Body has status = running; read permission enforced |
| Job processing failed | GET operation **200** | Body has status = failed and clear error |
| Update using stale ETag | **412** | New data not overwritten |
| Malformed payload or unauthorized token | Corresponding **4xx** | Does not return a bogus 202/201 |

### 11.2. MockMvc Assertion Examples

~~~java
// Illustrates assertions once mockMvc and services are configured for each test.

mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"productId\":\"sku_10\",\"quantity\":2}"))
    .andExpect(status().isCreated())
    .andExpect(header().string("Location", "/orders/ord_123"))
    .andExpect(jsonPath("$.id").value("ord_123"));

mockMvc.perform(get("/orders/ord_123"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value("ord_123"));

mockMvc.perform(delete("/orders/ord_123"))
    .andExpect(status().isNoContent())
    .andExpect(content().string(""));

mockMvc.perform(post("/reports")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"type\":\"sales\",\"fromDate\":\"2026-11-01\","
                + "\"toDate\":\"2026-11-17\"}"))
    .andExpect(status().isAccepted())
    .andExpect(header().string("Location", "/operations/op_900"))
    .andExpect(jsonPath("$.status").value("queued"));
~~~

These controller tests verify the **HTTP response structure** with mocked services. Proving real behavior requires integration tests: after **201** the resource can be retrieved via GET, after **202** the job exists and transitions states, retries do not duplicate, and after **204** the result was persisted and the response has no content.

### 11.3. OpenAPI 3 Example

A resource-creation endpoint and a job-acceptance endpoint should have **different** response contracts:

~~~yaml
paths:
  /orders:
    post:
      summary: Create order synchronously
      responses:
        "201":
          description: Order was created
          headers:
            Location:
              description: URI of the new order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Invalid payload
  /reports:
    post:
      summary: Request asynchronous report generation
      responses:
        "202":
          description: Job was accepted, not yet completed
          headers:
            Location:
              description: URI to track the operation
              schema:
                type: string
            Retry-After:
              description: Suggested seconds before checking again
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OperationAccepted"
~~~

When declaring a **204** response in OpenAPI, **do not declare body content** for that status. For **200**, choose the schema matching the actual representation. Beyond 2xx, the contract must declare key errors with a uniform error format, such as **Problem Details for HTTP APIs** when appropriate.

## 12. Common Design Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Always returning **200** for all successes | Client cannot tell if a resource is new or a job is still running | Distinguish completed, newly created, accepted for processing, and no body |
| Returning **201** right when enqueuing creation | Resource may not exist yet; client GET on Location fails | Use **202** with an operation if creation is not yet complete |
| Returning **202** to hide auth or payload errors | Client believes the job was accepted despite guaranteed invalidity | Validate/authorize first, return appropriate 4xx |
| Returning **204** then sending body **{}** | Violates No Content semantics; clients/proxies may behave differently | Write no body; use 200 if returning a representation |
| Returning **201** without a stable URI for the new resource | Hard for clients to retrieve or verify the resource | Design clear resource IDs and Location |
| Using **200** with body status = "error" when the request failed | Clients cannot rely on HTTP semantics to detect errors | Use real error codes for failed requests; separately understand job status as a resource |
| Returning **202** with no tracking mechanism | Client cannot know when it finishes or fails | Provide operation ID, status URL, states, and expiration |
| Using **204** for a merely queued DELETE | Client assumes deletion already completed | Use 202 when queued; 204 when completed |
| No idempotency on critical POSTs | Timeouts + retries can create duplicates | Design idempotency keys, transactions, and test retries |
| Setting arbitrary Cache-Control on personal resources | Sensitive data gets inappropriately cached | Choose cache policies based on sensitivity, access control, and freshness |

## 13. Practical Exercise

Design a REST API for an e-library system with resources **books**, **bookmarks**, and **exports**. The following cases may require different statuses:

1. GET list of books with a filter, yielding zero results.
2. POST creating a new book, saved in DB and assigned an ID.
3. POST requesting a borrowing-history data export, taking about 2 minutes to process.
4. GET export status while the job is still running.
5. GET export status when the job failed due to missing input data.
6. PATCH changing a book's title, returning the updated representation.
7. PATCH changing a book's title, without wanting to return a body.
8. DELETE bookmark completed immediately.
9. DELETE old export, with only the deletion request queued so far.
10. PUT setting reading preferences at a client-chosen URI: first time the resource does not exist, second time it already exists.

### Output Requirements

For each scenario, write:

- Method and resource-based URI.
- Appropriate **200 / 201 / 202 / 204** status, along with an explanation of **what the server committed to**; if there is a failure case, choose the corresponding error code.
- Required headers, especially Location, ETag, Retry-After, and Cache-Control when applicable.
- Example response body, or explicitly state **no body**.
- One test verifying status, headers, payload, and server-side behavior.

For the async export endpoint, describe the **queued -> running -> succeeded/failed** lifecycle, status resource, client polling/backoff behavior, retention lifetime, and per-user operation read authorization. For POST creating a book, describe retries when the client disconnects after the server created the resource and how **Idempotency-Key** is used.

### Suggested Code Answers

| Scenario | Primary Code | Brief Explanation |
| --- | --- | --- |
| 1 | **200** | Valid collection returning an empty list |
| 2 | **201** | New book resource created, with Location |
| 3 | **202** | Export work accepted, processed later |
| 4 | **200** | Operation resource read successfully, even while job runs |
| 5 | **200** for GET operation | Business state failed is inside body; distinct from HTTP error on the GET itself |
| 6 | **200** | Update finished, returns representation |
| 7 | **204** | Update finished, no body returned |
| 8 | **204** | Deletion finished, no body returned |
| 9 | **202** | Deletion request only accepted, not yet complete |
| 10 | **201** on creation, **200/204** on replacement | PUT can create or update depending on whether the resource already exists |

**Passing criteria:** Do not conflate **HTTP request** success with **async job** success; never return **201** when the resource has not been created; never send a body on **204**; and include tests for idempotency/re-reading resources in scenarios needing state verification.

## 14. Review Checklist and References

Before approving an endpoint with 2xx responses, ask:

1. **Which resource** is being read, created, updated, deleted, or started?
2. At response time, is that work **finished or merely accepted**?
3. If there is a new resource, does **201 + Location** point to the right resource URI?
4. If background processing remains, does **202** provide an operation ID, status URL, states, and tracking mechanism?
5. If returning **204**, does the response truly have **no body**?
6. If returning **200**, do the representation/schema and media type match the contract?
7. Does the system handle **retries**, disconnects, idempotency, race conditions, and concurrency?
8. Are **authorization**, sensitive data, and caching checked before letting clients access the resource/job?
9. Does OpenAPI accurately declare statuses, headers, schemas, and errors?
10. Do tests check **actual server-side state**, not only the HTTP status?

To verify standard semantics, consult **RFC 9110 (HTTP Semantics)**: the sections defining **200 OK**, **201 Created**, **202 Accepted**, and **204 No Content**; also cross-check your OpenAPI contract and Spring Framework documentation for your version.

Bottom line: **200** says "succeeded and here is the result"; **201** says "created a new resource"; **202** says "accepted for processing, not yet complete"; **204** says "completed, nothing to return." Choose codes by **what the server actually commits**, so clients can react accurately without guessing.
