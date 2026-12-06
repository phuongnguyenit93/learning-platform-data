# HTTP-Level Success vs. Business Outcome in Response Data

Upon receiving `HTTP/1.1 200 OK`, many developers immediately conclude "the transaction succeeded." That conclusion only holds if **HTTP-level success** happens to coincide with the **business outcome the client is asking about**. In practice, an HTTP request can be processed completely validly by the server while the returned data states that the user **is ineligible for a loan**, **the item is out of stock**, **the order has not been delivered**, or **a background job failed**.

For example, a client asks whether enough inventory is available to sell:

```http
GET /v1/inventory/availability?sku=KB-42&quantity=2 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "sku": "KB-42",
  "requestedQuantity": 2,
  "available": false,
  "availableQuantity": 0
}
```

**There is no contradiction:** the inventory-check request was processed successfully, so the server returned `200`. The valid business answer is `available: false`. If client code only checks `status == 200` and enables an "Order succeeded" button, it has confused **the success of asking** with **the answer to what was asked**.

This lesson belongs to the **HTTP Responses** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The goal is to read request–response semantics accurately across URL, method, status, headers, and body, and then choose the right action for caching, redirects, content negotiation, asynchronous processing, and transport failures.

## 1. Three Outcome Layers to Distinguish

In client–server applications, three distinct questions must be asked:

| Observation layer | Question | Typical signals |
|---|---|---|
| **Transport / connection** | Did the client communicate and receive a complete HTTP response? | DNS, TLS, timeouts, I/O exceptions, framing, and body completion status |
| **HTTP semantics** | With what status code was the request answered, per method and HTTP rules? | `2xx`, `3xx`, `4xx`, `5xx` codes; headers like `Location`, `Retry-After` |
| **Business / domain data** | What does the specific result mean for the user or workflow? | `available=false`, `decision=DECLINED`, `jobState=FAILED` |

The three layers are related but not identical:

- Client **receives `409 Conflict`**: the response transfer succeeded, but the request could not be executed under HTTP semantics, e.g., due to an order state conflict.
- Client **receives `200 OK` with `eligible: false`**: the HTTP request succeeded, the business evaluation completed, and the evaluation result is "not eligible."
- Client **receives `202 Accepted`**: the request was accepted for processing, but you cannot conclude the business task has completed or succeeded.
- Client **times out before receiving a response**: there is no HTTP status code to evaluate; for write operations, you also cannot tell whether the server already applied the change.
- Client **receives `200` then loses connection mid-body**: the HTTP code was sent, yet the returned content may be truncated; you cannot trust that the full business outcome was read.

We can visualize how the client evaluates a message:

```mermaid
flowchart TD
    A["Send HTTP request"] --> B{"Received complete response?"}
    B -- "No" --> X["Transport error; outcome may be unknown"]
    B -- "Yes" --> C["Read status code and headers"]
    C --> D{"2xx code?"}
    D -- "No" --> E["Handle 3xx, 4xx, 5xx per HTTP semantics"]
    D -- "Yes" --> F{"Body expected?"}
    F -- "No" --> G["Handle 204 or method/status rules"]
    F -- "Yes" --> H["Validate Content-Type and parse body"]
    H --> I["Read business state/outcome per API contract"]
```

This diagram is generalized: a `304 Not Modified` response can enable reusing cached data despite not being `2xx`; `101 Switching Protocols` transitions to another protocol. What matters is **reading the status first, then applying the endpoint's contract to interpret the data**.

## 2. What Does "HTTP Success" Actually Mean?

Under HTTP semantics, the `2xx` class indicates that the request was **received, understood, and accepted/processed successfully according to the specific code's meaning**. This definition does not promise that every real-world user objective was achieved.

| Status | HTTP-level success | What is NOT automatically guaranteed |
|---|---|---|
| `200 OK` | Request succeeded per method; for `GET`, usually returns a representation | Data having `approved=true`, stock available, or background task success |
| `201 Created` | Request created one or more resources | Newly created resource having passed all subsequent business stages |
| `202 Accepted` | Request accepted for processing | Work having completed, guaranteed to complete, or guaranteed to succeed |
| `204 No Content` | Request succeeded with no response content | Client finding JSON or a `success` field in a body |
| `206 Partial Content` | Server satisfied a valid range request for part of the content | Entire file downloaded or complete results retrieved |

### 2.1. Status Must Be Read Together with the Request Method

The meaning of `200` for `GET /v1/checks/42` may be "retrieved check result." For `POST /v1/checks`, `200` may mean "performed the check and returned the result." Meanwhile, `201` after `POST /v1/orders` typically indicates **the order resource was created**; the order may still be in `PENDING_PAYMENT` state.

A successfully executed `DELETE` may return `204` with no JSON. The client must not try to parse an empty body and treat a parse error as server rejection.

`3xx`, `4xx`, and `5xx` codes are **final responses** for the current request, not part of the `2xx` HTTP success class. For instance, `302` may lead to another request; `304` says the cached representation remains usable; `409` typically indicates a state conflict; `503` may suggest retrying later. Never collapse all of these into a single generic `success` boolean.

### 2.2. HTTP Success Does Not Mean All Downstream Steps Are Done

An API may only be responsible for **accepting a command, creating a resource, reporting status, or running an evaluation**. Always ask: what does the endpoint promise?

- `POST /v1/reports` returning `202`: the system queued the report generation request. The report file may not exist yet.
- `POST /v1/orders` returning `201` with `orderState: "NEW"`: the order was created. You cannot conclude it is paid or shipped.
- `GET /v1/jobs/abc` returning `200` with `state: "FAILED"`: the job-status API worked normally; the job itself previously failed.

That is why a single system needs both **HTTP status** and **domain-state fields**.

## 3. Business Outcomes Represented in Data

An API should clearly document **field names, data types, and allowed values**. Example contract for an eligibility assessment:

```json
{
  "assessmentId": "asmt-482",
  "decision": "INELIGIBLE",
  "reasons": [
    {"code": "MINIMUM_AGE_NOT_MET", "message": "Minimum age requirement not met"}
  ],
  "evaluatedAt": "2026-11-29T09:00:00Z"
}
```

When `GET /v1/assessments/asmt-482` returns `200 OK`, the client **successfully retrieved the assessment result**. The decision `INELIGIBLE` is a valid business value, not a network error or HTTP error.

### 3.1. Distinguishing Evaluation Results from Action Execution

Compare these hypothetical endpoints:

| Request | Client intent | Illustrative outcome | Interpretation |
|---|---|---|---|
| `GET /v1/eligibility?product=P1` | Ask whether eligible | `200` + `{"eligible":false}` | Query succeeded; answer is "no" |
| `POST /v1/eligibility-checks` | Create a check record | `201` + `{"decision":"REJECTED"}` | Result record created; decision is rejected |
| `POST /v1/orders` | Request creating an order | `409` + error body when stock changed | Order could not be created due to state conflict |
| `GET /v1/jobs/7` | Read processing progress | `200` + `{"state":"FAILED"}` | Successfully read a failed job record |

If the action an endpoint commits to is **placing an order**, and the order cannot be created due to an inventory conflict, `409 Conflict` may reflect the semantics more accurately than `200 {"success":false}`. Conversely, when the action is **computing availability**, a valid `false` answer rightly pairs with `200`.

**Choose status codes based on endpoint semantics and the API contract**, not on whether the outcome feels "happy or sad" to the user.

### 3.2. Avoid an Ambiguous `success` Flag for Everything

Suppose an API returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Connection: close

{"success":false,"message":"Not eligible"}
```

This can be **reasonable** if `success` is explicitly defined as "meets business eligibility" on a dedicated check endpoint. However, on an execution-command endpoint, the same structure causes confusion because the HTTP status reports success while `success` reports failure without clarifying **which operation** failed.

Prefer explicit field names:

```json
{
  "evaluationCompleted": true,
  "eligible": false,
  "reasonCode": "INSUFFICIENT_BALANCE"
}
```

For multi-step workflows, use clear states like `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, or `CANCELLED` rather than a single boolean that obscures intermediate states.

An API can still use `success` if its contract defines it consistently. Clients must follow that contract while **never treating a body field as a replacement for the HTTP status code**.

## 4. Four Commonly Confused Real-World Scenarios

### Scenario A — A "No" Answer to a Successful Query

The client asks "does this account have enough balance to transfer 300 currency units?":

```http
GET /v1/accounts/17/transfer-eligibility?amount=300 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Connection: close

{
  "accountId": 17,
  "requestedAmount": 300,
  "eligible": false,
  "reasonCode": "INSUFFICIENT_FUNDS"
}
```

The check completed normally. The client should display "Insufficient balance," not "Server error." Even though the status is `200`, it **must not proceed with the transfer** because `eligible=false`. Since balances change, a successful check does not guarantee sufficient funds when the user actually initiates the transfer; the server must re-verify conditions during execution.

### Scenario B — Transaction Execution Request That Cannot Be Applied

The client submits a transfer command, but execution preconditions are not met:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-funds",
  "title": "Transfer cannot be completed",
  "status": 422,
  "detail": "Available balance is insufficient to transfer 300 units.",
  "code": "INSUFFICIENT_FUNDS"
}
```

Under this example's contract, the server understood the request content but **cannot carry out the business instruction**. `422` is an appropriate choice. If rejected due to a concurrent resource-state conflict, `409 Conflict` might fit better. Other APIs may choose different codes per their specific semantics; what matters is that **the HTTP code, body structure, and contract are consistent**.

The body follows **Problem Details** (`application/problem+json`). `type`, `title`, `status`, and `detail` describe the error; `code` is an API-defined extension allowing clients to branch programmatically. Do not force clients to match localized prose in `detail` to identify business error codes.

Contrast this with syntactically malformed JSON (`400 Bad Request`), unsupported `Content-Type` (`415 Unsupported Media Type`), or missing resource (`404 Not Found`). Not every "not allowed" outcome is `422`.

### Scenario C — Successfully Creating a Resource Whose Workflow Is Incomplete

```http
HTTP/1.1 201 Created
Location: /v1/orders/548
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "id": 548,
  "state": "PENDING_PAYMENT",
  "paymentReceived": false
}
```

Exact meaning:

1. `201 Created`: the HTTP request to **create the order** succeeded; the order resource was created.
2. `Location`: URI where the client can access the new resource per the contract.
3. `state: "PENDING_PAYMENT"`: the **payment** workflow is not finished.

The client can display "Order created, awaiting payment." It must not display "Payment succeeded" merely because HTTP returned `201`. If a separate endpoint `POST /v1/orders/548/payments` fails, that outcome belongs to a **different request** and does not alter the fact that the order resource was created in the previous request.

### Scenario D — Job Accepted Successfully, Then Background Task Fails

The client requests a long report export, and the server accepts the work:

```http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job-91
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "jobId": "job-91",
  "state": "QUEUED",
  "statusUrl": "/v1/export-jobs/job-91"
}
```

Later, the client polls progress:

```http
GET /v1/export-jobs/job-91 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "jobId": "job-91",
  "state": "FAILED",
  "errorCode": "DATA_SOURCE_UNAVAILABLE"
}
```

Do not misread `202` as "export finished" or the second `200` as "report succeeded." `202` reports **job accepted**; the second `GET`'s `200` reports **job status resource read successfully**; `state=FAILED` is the final outcome of the **report generation job**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    participant W as Background worker
    C->>A: POST /v1/export-jobs
    A-->>C: 202 Accepted + jobId
    A->>W: Dispatch job
    C->>A: GET /v1/export-jobs/job-91
    A-->>C: 200 OK + state=RUNNING
    W-->>A: Job failed
    C->>A: GET /v1/export-jobs/job-91
    A-->>C: 200 OK + state=FAILED
```

Production systems may offer webhooks, events, or notifications instead of polling. When using polling, clients must respect API guidance and enforce attempt limits and timeouts.

## 5. Choosing HTTP Status When the Business Outcome Is Unfavorable

There is no rule saying "if business fails, return `400`" or "if the server parsed the JSON, return `200`." Start from **the request's purpose and commitment**.

| Situation | Potentially suitable status | Why |
|---|---|---|
| `GET` retrieving assessment result where `DENIED` is valid data | `200 OK` | Query and computation succeeded |
| Creating a check record whose content indicates ineligibility | `201 Created` | Check result resource was created |
| Submitting work for later processing | `202 Accepted` | Server accepted; future outcome not yet determined |
| Update succeeded without needing a returned representation | `204 No Content` | Succeeded with no body |
| Malformed payload or request unprocessable due to syntax error | `400 Bad Request` | Request-level defect |
| Client lacks valid authentication for the resource | `401 Unauthorized` | Needs valid credentials and challenge |
| Server understood but refuses authorization | `403 Forbidden` | Permission denied |
| Target resource not found | `404 Not Found` | No resource available for URI/context |
| Update conflicts with current state | `409 Conflict` | E.g., data version changed |
| `If-Match` precondition not met | `412 Precondition Failed` | HTTP precondition of the request evaluated false |
| Valid content type/syntax, but instructions cannot be processed | `422 Unprocessable Content` | E.g., domain constraint per contract |
| Rate limit exceeded | `429 Too Many Requests` | May include `Retry-After` |
| Server cannot complete due to internal failure or overload | `500`/`503` | Requires server-side error handling and an appropriate retry plan |

The choices in the table are **reasonable design examples**, not a substitute for a specific API contract. A business constraint might be modeled as a **successful evaluation** in one endpoint and an **unexecutable command** in another. When authoring an API contract, define that boundary explicitly.

### 5.1. Designing New APIs: Protecting Both Outcome Layers

The design should clearly state:

1. **What is the endpoint's responsibility?** Answer a question, create a resource, or execute an action?
2. **What constitutes HTTP-level success?** If it promises creating a resource, `201` once created; if only accepting work, `202`; if returning data, typically `200`.
3. **What domain states exist?** E.g., `APPROVED`, `REJECTED`, `PENDING`, `FAILED`; state transitions and each state's meaning.
4. **How should errors be differentiated?** HTTP codes for error classes; error bodies with machine-readable codes, helpful descriptions, and correlation fields if needed.
5. **What follow-up action should the client take?** Follow `Location`, re-authenticate, poll job status, or ask the user to fix input.

Do not return `200` for every error—like missing auth, missing resources, or server downtime—just to "make parsing easier for clients." Doing so destroys HTTP semantics and breaks caches, proxies, monitoring, retries, and standard HTTP tooling.

### 5.2. Do Not Stuff Business Outcomes Into the Status Line

HTTP status codes have standardized meanings, not slots for internal codes like `PAYMENT_DECLINED` or `OUT_OF_STOCK`. The HTTP/1.1 reason phrases `OK`, `Bad Request`, or `Service Unavailable` only serve human readers and are not a channel for business error codes.

Domain-specific codes belong in the representation:

```json
{
  "code": "ORDER_STOCK_CONFLICT",
  "message": "Inventory has changed; please review your cart.",
  "itemId": "KB-42"
}
```

A response carrying this payload still needs an appropriate HTTP status, such as `409 Conflict` for a state-conflict update. Do not invent custom HTTP status codes that clients do not understand.

## 6. How Clients Read Both Outcome Layers

### 6.1. Java 11+ with `HttpClient` and JSON

The following example reads the assessment resource introduced in section 3 and branches on **HTTP status** before reading the **`decision` field**. JSON parsing uses Jackson (`com.fasterxml.jackson.databind.ObjectMapper`; the project must include the Jackson Databind dependency).

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Locale;

public class EligibilityClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/assessments/asmt-482"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        int httpStatus = response.statusCode();
        if (httpStatus < 200 || httpStatus >= 300) {
            System.out.println("HTTP request failed: " + httpStatus);
            // Can read error body per API Content-Type and schema.
            return;
        }

        if (httpStatus == 202) {
            System.out.println("Accepted; need to check processing status later.");
            return;
        }
        if (httpStatus == 204) {
            System.out.println("Succeeded, no content.");
            return;
        }
        if (httpStatus != 200) {
            System.out.println("Other 2xx, handle per contract: " + httpStatus);
            return;
        }

        String mediaType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!"application/json".equals(mediaType)) {
            throw new IllegalStateException("Content-Type is not JSON");
        }

        ObjectMapper mapper = new ObjectMapper();
        JsonNode root = mapper.readTree(response.body());
        if (root == null || !root.isObject()) {
            throw new IllegalStateException("Response JSON is not an object");
        }
        JsonNode decision = root.get("decision");
        if (decision == null || !decision.isTextual()) {
            throw new IllegalStateException("Missing valid decision");
        }

        switch (decision.asText()) {
            case "ELIGIBLE":
                System.out.println("Assessment succeeded: eligible.");
                break;
            case "INELIGIBLE":
                System.out.println("Assessment succeeded: ineligible.");
                break;
            default:
                throw new IllegalStateException(
                        "Unsupported decision value: " + decision.asText());
        }
    }
}
```

This code highlights three independent checks: (1) what HTTP status the request got, (2) whether the representation matches the expected format and schema, and (3) what the business decision is. Specifically, `200` + `INELIGIBLE` **does not enter the HTTP error branch**. In production, add timeouts, `IOException`/`InterruptedException` handling, specific error codes, authentication, and response size limits.

Java's `HttpClient.send()` normally **does not throw an exception just because the server returned `404` or `500`**; you must check `response.statusCode()`. By contrast, DNS, TLS, or connection-drop errors throw exceptions with no HTTP response to inspect. These are two distinct handling branches.

### 6.2. JavaScript `fetch`: Two Different Meanings of "ok"

```javascript
const response = await fetch("/v1/inventory/availability?sku=KB-42&quantity=2");

if (!response.ok) {
  // response.ok only indicates status is in the 200..299 range.
  throw new Error("HTTP status " + response.status);
}

const contentType = response.headers.get("content-type") ?? "";
if (!contentType.includes("application/json")) {
  throw new Error("Response is not JSON per contract");
}

const data = await response.json();
if (typeof data.available !== "boolean") {
  throw new Error("Response missing available field");
}

if (data.available) {
  console.log("Can proceed to order placement.");
} else {
  console.log("Currently out of stock.");
}
```

In `fetch`, `response.ok` means **the HTTP status is in `2xx`**. It has no direct relationship with `available`, `approved`, or `success` fields in JSON. Furthermore, `fetch` does not automatically reject the Promise merely for receiving `404` or `500`, though it can reject on network errors. Calling `response.json()` can also fail if the response is not valid JSON or has no body.

This snippet assumes the endpoint always returns `200` with JSON on a successful inventory check; for other APIs, handle `202`, `204`, or other `2xx` codes separately.

## 7. How Caching, Redirects, and Content Negotiation Interact

Distinguishing HTTP outcomes from business data also clarifies how HTTP infrastructure behaves.

### 7.1. Caches Can Store "Ineligible" Results

A `200` response containing `available: false` is **not an HTTP error**. If cacheable, it can be stored and reused. For inventory, pricing, permissions, or personalized results, APIs must design `Cache-Control`, `Vary`, validators (`ETag`), and cache keys carefully so stale or another user's data is never served.

`Cache-Control: no-store` directs caches not to store the response per HTTP caching rules. `private` restricts storage in shared caches but does not automatically mean "never stored anywhere." The balance-check example above uses `no-store` because the result is sensitive and rapidly changing; that is a design choice for the scenario.

If a cache revalidates a representation using `If-None-Match` and receives `304 Not Modified`, the `304` response **has no new body**; the client may use the cached content per rules. Never mistake `304` for a "business failure" simply because it is not in `2xx`.

### 7.2. Redirects Only Direct Where to Send the Next Request

`302 Found` or `307 Temporary Redirect` may provide another URI in `Location`. This is the **HTTP outcome of the current request**, not confirmation that a business transaction succeeded. If the client follows the redirect automatically, it may see `200` from the subsequent request; always track which request each `200` belongs to.

For requests with side effects, the difference between `303` and `307`/`308` affects which method is used when following redirects. Never carelessly replay `POST` or forward credentials to unintended destinations.

### 7.3. Content Negotiation Determines How Data Is Read

A client may send `Accept: application/json` and receive `Content-Type: application/json`. Yet an error response might use `application/problem+json`; a proxy might return an HTML error page; or the server might return `406 Not Acceptable` if negotiation fails.

Clients must verify `Content-Type` and status before parsing the body. **HTTP `200` with content violating the schema** is an application-level communication/contract failure despite the `200` status. Nor should anyone assume "business succeeded" solely because valid JSON parsed cleanly.

## 8. Transport Errors, Retries, and Duplicate Execution Risks

When a client sends `POST /v1/orders` and times out, there are at least two possibilities:

1. The server never received/processed the request: the order was not created.
2. The server created the order, but the response was lost: the client does not know the outcome and might accidentally resend.

This is an **indeterminate operation outcome**, not an HTTP status code. Blindly displaying "failed" and clicking retry immediately can create two orders.

When supported by the API, clients should use an **idempotency key** for operations with side effects, or look up status using a stable transaction identifier before retrying. Evaluate method semantics, retry policy, attempt limits, backoff, and `Retry-After` if present.

Conversely, with `200` + `{"state":"FAILED"}` from a job-status query, retrying the **GET to re-read** may be reasonable per contract, but it will not restart the failed job. An API-supported job-creation or retry command is required.

## 9. Advanced Cases Commonly Conflated

### 9.1. A Single Response Containing Outcomes for Multiple Items

A batch request may succeed at the HTTP level while each item has a different outcome:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Connection: close

{
  "results": [
    {"itemId": "A", "outcome": "UPDATED"},
    {"itemId": "B", "outcome": "REJECTED", "code": "LOCKED"}
  ]
}
```

In this example, the API is designed to **return a batch outcome report**; the client must inspect each element. Never infer that every item is `UPDATED` from `200` alone. Some protocol extensions like WebDAV define `207 Multi-Status` to represent multiple statuses in one response, though it should not be forced onto arbitrary JSON APIs unless specified by the contract.

### 9.2. GraphQL and APIs Carrying Multiple Errors in Data

In certain cases, GraphQL may return HTTP `200` alongside an `errors` object—or even alongside `data`—to express partial results. In those cases, follow the **protocol/endpoint contract** rather than relying solely on `response.ok`. Conversely, do not blindly apply GraphQL conventions to a separate REST API.

### 9.3. Missing or Undecodable Data

HTTP status `200` does not guarantee that the body is schema-valid, byte-complete, or consistent. Suppose a client expects `decision` and receives `{}`: HTTP reports success, yet the application **lacks the required data to determine the business outcome**. Record this as a contract/decoding error rather than defaulting to `decision=APPROVED`.

If the connection drops after headers, you may know the HTTP status without having read the complete body. Separate **status received** from **reliable data received**.

## 10. A Process for Reading Responses Without Confusing Outcomes

When implementing or debugging an API, follow this order:

1. **Confirm whether an HTTP response arrived or a connection error occurred.** Never assign `500`/`504` when the client only encountered a timeout exception.
2. **Inspect the original request.** URL, method, headers, body, endpoint intent, and contract determine what "success" means.
3. **Read the actual status code.** Note `201` creates a resource, `202` accepts for processing, `204` has no body, and `3xx` is the current request's outcome.
4. **Read control headers.** `Location`, `Content-Type`, `Cache-Control`, `ETag`, `Retry-After`, `WWW-Authenticate`, etc., as applicable.
5. **Read and validate the body when permitted/needed.** Check format, required fields, enums, versions, and potential incompleteness.
6. **Interpret the business outcome per contract.** `eligible=false`, `state=PENDING`, and `decision=DECLINED` do not automatically equal HTTP errors.
7. **Choose actions based on both layers.** Show an appropriate message, wait for the job, let the user adjust input, redirect, or perform controlled retries.

### Self-Check

| Observed response | How is HTTP handled? | What business outcome can be concluded? |
|---|---|---|
| `200` + `{"available":false}` from inventory check endpoint | Query succeeded | Currently insufficient stock per returned data |
| `201` + `{"orderState":"PENDING_PAYMENT"}` | Order creation succeeded | Order is not yet paid |
| `202` + `{"state":"QUEUED"}` | Server accepted the work | Job outcome not yet known |
| `200` + `{"state":"FAILED"}` when `GET`ting job status | Fetching job status succeeded | Job failed |
| `422` + Problem Details `INSUFFICIENT_FUNDS` | Request could not be processed per contract | Cannot transfer; read business error code |
| `204` with no body | Request succeeded, no content | Do not parse JSON; interpret operation per method |
| Timeout before response when placing an order | No confirming HTTP status | Unknown whether the order was created |

**Core principle:** a `2xx` status indicates **the request succeeded under specific HTTP semantics**; the body may tell a different story about **the business object, decision, or workflow**. Handling it properly means reading status, headers, and body in light of the request and API contract, while keeping HTTP errors, unfavorable business outcomes, and transport failures distinct.
