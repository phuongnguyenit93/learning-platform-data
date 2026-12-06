# Introducing application/problem+json to Represent Error Details

When an API returns `HTTP/1.1 422 Unprocessable Content`, the client knows the request could not be processed as submitted, yet it may not know **which field is wrong**, **what the business error code is**, or **what the user needs to fix**. Conversely, returning an ad-hoc JSON like `{"error":"Bad input"}` forces every API, SDK, and application to guess a custom error schema.

**`application/problem+json`** is the media type for structured error representation defined by **Problem Details for HTTP APIs — RFC 9457**. Instead of inventing a completely different error format per endpoint, a server can publish a **problem type**, a **human-readable description**, the **HTTP status code**, and application-specific extension fields.

Example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-92b4
Connection: close

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order validation failed",
  "status": 422,
  "detail": "Product quantity must be greater than 0.",
  "instance": "/problems/occurrences/req-92b4",
  "code": "INVALID_ORDER",
  "errors": [
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ],
  "requestId": "req-92b4"
}
```

The client processes two layers of information: **HTTP status `422`** tells it the request did not succeed, while **Problem Details** identifies the problem category and supplies extra data to correct input or contact support.

This lesson belongs to the **HTTP Responses** chapter in module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. It connects URLs, methods, statuses, headers, and bodies with how clients read responses, handle caching, content negotiation, redirects, and transport failures. Its focus is **how to read and use `application/problem+json` per contract**, not turning every business outcome into an error.

## 1. The Problem That Problem Details Solves

### 1.1. Status Codes Are Necessary but Not Detailed Enough

HTTP provides codes such as:

| Status | HTTP-level meaning | Additional info the client may need |
|---|---|---|
| `400 Bad Request` | Request has a defect preventing or blocking server processing | Which part of the request is invalid? |
| `401 Unauthorized` | Missing or invalid authentication credentials | Which authentication scheme must the client use? |
| `404 Not Found` | Target resource not found or server refuses to disclose it | Which resource type, and can it be looked up again? |
| `409 Conflict` | Request conflicts with current state of the resource | Which version or state is conflicting? |
| `422 Unprocessable Content` | Content type/syntax understood, yet instructions cannot be processed | Which field or business constraint was violated? |
| `429 Too Many Requests` | Rate limit exceeded | How long to wait, what quota remains? |
| `503 Service Unavailable` | Service temporarily unavailable | When to retry; which incident ID to report? |

The questions in the right-hand column cannot all fit into status codes. If servers invent non-standard HTTP codes per business case, HTTP clients, proxies, and observability tools cannot interpret them consistently.

### 1.2. A Structured Error Body Helps Two Audiences

In an error response, there are typically at least two consumers:

- **Machines / SDKs:** need **stable** error codes, failing field locations, and schema-compliant data to branch logic.
- **Humans:** need understandable explanations to fix forms, know when to retry, or pass a reference code to support.

Problem Details models both purposes without **requiring** servers to leak stack traces, SQL queries, internal file paths, or operational secrets into responses.

### 1.3. HTTP Status and Error Data Must Not Be Conflated

A purchase-eligibility check API might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Connection: close

{"eligible":false}
```

This can be a **valid result of a successful check**: the business answer is "not eligible." Conversely, if the client sends an order-creation command that the server cannot execute due to a state conflict, a `409` with Problem Details is more appropriate.

**Do not use `application/problem+json` merely because a data field is `false`.** Consider the endpoint's purpose and contract: is this a **normal evaluation outcome** or a **request-processing problem**?

## 2. What Does the `application/problem+json` Media Type Convey?

`Content-Type: application/problem+json` announces that **the HTTP response body is JSON structured as Problem Details**. It is a specific media type—**not merely** `application/json` renamed to look prettier.

Compare two responses:

```http
HTTP/1.1 400 Bad Request
Content-Type: text/plain; charset=utf-8

Invalid input data.
```

and:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
```

Both bodies explain an error, yet **only the second declares Problem Details**. The client must not parse the first as JSON, nor assume every arbitrary JSON error complies with RFC 9457.

### 2.1. Media Type and HTTP Code Serve Two Different Roles

| Location | Example | Role |
|---|---|---|
| HTTP/1.1 status line | `HTTP/1.1 409 Conflict` | HTTP request processing outcome |
| HTTP/2, HTTP/3 status pseudo-header | `:status: 409` | Same status semantics; no reason phrase on the wire |
| Response `Content-Type` | `application/problem+json` | How to interpret the body, if present |
| JSON member `type` | `https://api.example.test/problems/order-conflict` | Identity of the **specific problem category** |
| JSON member `status` | `409` | HTTP code recorded **advisory-style inside the representation**, not replacing the actual status |

`application/problem+json` **does not choose the HTTP status code on its own**. The server must still return the right status code for the request; in the example above, when a conflict occurs, `409` is far better than emitting `200 OK` and forcing every infrastructure layer to inspect a `success:false` flag.

### 2.2. Problem Details Is Not Exclusive to One 4xx Group

Problem Details is normally used with `4xx` or `5xx` error responses. A `type` may describe situations under other HTTP statuses if the contract has a valid reason, yet the format is not an automatic rule turning "every response into a problem."

Responses **not allowed to carry content**—such as responses to `HEAD`, `204 No Content`, and `304 Not Modified`—cannot contain a Problem Details body. For those, clients must handle the outcome via **method and status**, even when detailed error info would be nice.

### 2.3. Focus on Content, Not Transport Mechanism

In HTTP/1.1, headers travel as text lines followed by the body; in HTTP/2 and HTTP/3, they are encoded and sent via frames/streams. **The media type retains the exact same meaning.**

Whether the body uses `Content-Length`, chunked encoding, or another stream framing does not change the Problem Details schema. When a client times out mid-transfer, it might already see `Content-Type: application/problem+json` without **receiving the full JSON**; never treat truncated content as a valid problem object.

## 3. The Five Standard Members of Problem Details

RFC 9457 defines five standard members. Each serves a distinct purpose:

| Member | JSON type | Role | Example |
|---|---|---|---|
| `type` | String containing URI reference | Identifies the **problem type** | `"https://api.example.test/problems/invalid-order"` |
| `title` | String | Short, human-readable summary of the problem type | `"Order validation failed"` |
| `status` | Integer Number | HTTP status described in the body | `422` |
| `detail` | String | Explanation specific to this occurrence of the problem | `"Quantity must be greater than 0."` |
| `instance` | String containing URI reference | Identifies a **specific occurrence** of the problem | `"/problems/occurrences/req-92b4"` |

**Not all members above are required to be present.** Clients must tolerate missing members, validate value types, and never assume arbitrary extensions are always sent.

### 3.1. type: Stable Identifier of the Problem Category

`type` is what a program inspects to identify **which category of error occurred**. Examples:

```text
https://api.example.test/problems/invalid-order
https://api.example.test/problems/order-state-conflict
https://api.example.test/problems/rate-limit
```

Each URI represents **a problem category**, not a specific transaction. Across repeated occurrences of the same error kind, `type` stays constant. This gives clients a stable contract.

Using an HTTPS URI pointing to explanatory documentation is useful because developers can open that page to understand trigger conditions and remediation. However, **clients do not have to dereference (GET) the `type` URI on every error**. Clients must never automatically fire requests to arbitrary URIs found in untrusted bodies.

Syntactically, `type` allows any **URI reference**, including relative values. In API design, stable absolute URIs are usually less ambiguous. If relative URIs are used, apply proper base-URI resolution rather than manual string concatenation.

### 3.2. title: Human-Readable Name of the Problem Type

`title` is a **short summary** of the problem type. It normally stays constant across occurrences, aside from localization/phrasing adjustments. For example, different invalid-order checks can share:

```json
{"title":"Order validation failed"}
```

Do not embed order IDs, emails, balances, or stack traces in `title`. Incident-specific details belong in `detail` or structured extensions when safe and appropriate.

### 3.3. status: HTTP Code Recorded in the Body

`status` is an **integer** corresponding to the HTTP status. It is **advisory** relative to the actual received HTTP status, helpful when a problem object is logged or passed outside the HTTP response context.

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Unprocessable Content","status":422}
```

Normally, `"status":422` matches the HTTP `422` status. If they diverge (for example, a gateway turns `500` into `502` without rewriting the body), the client **must rely on the actual received status for protocol handling**, log the discrepancy for diagnostics, and never let the body override the status line.

Do not put string business codes into `status`, like `"status":"OUT_OF_STOCK"`; if a custom code is needed, use a contract-defined extension.

### 3.4. detail: Explaining the Specific Error Occurrence

`detail` can describe the specific situation:

```json
{
  "detail": "Product KB-42 has 0 units in stock, insufficient for requested 2."
}
```

Yet servers must only disclose details **permitted to be exposed**. Real inventory counts, other users' IDs, anti-fraud thresholds, or private record contents may not belong in public messages.

**Never parse `detail` to drive business logic.** Wording can be translated, rephrased, or shortened; clients must rely on `type` and machine-readable extensions.

### 3.5. instance: Identifying a Single Occurrence

`instance` identifies not the **problem category**, but **this specific error occurrence**. Example:

```json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "instance": "/problems/occurrences/evt-8129"
}
```

Two requests can share `type` while having different `instance` values. An `instance` URI **does not require a public endpoint to query it**; if one exists, the system must still enforce authentication and authorization.

Do not treat `instance` as a bearer token granting log access. It should be an opaque identifier containing no passwords, emails, secrets, or sensitive personal data.

## 4. about:blank and Minimal Problem Details Usage

When `type` is omitted, RFC 9457 defaults the problem type to **`about:blank`**. It expresses that the problem **carries no additional semantics beyond the HTTP status code**.

Example:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Connection: close

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
```

This is a valid minimal Problem Details response. Not every error needs a custom `type` URI. If the client only needs to know a resource was not found and no special recovery applies, the minimal form suffices.

Notes:

- With `about:blank`, `title` should be the HTTP-recommended descriptive phrase for that status (optionally localized).
- `about:blank` does **not** mean an empty browser tab, empty body, or missing documentation.
- If the client must handle `ORDER_NOT_FOUND` differently from `USER_NOT_FOUND`, defining a **dedicated problem type** or a documented `code` extension is more useful than `about:blank`.

An object containing only `{"title":"Not Found"}` can still function as Problem Details when `Content-Type` and surrounding conditions fit; clients should write code **tolerant of missing members** and rely on the actual received HTTP status.

## 5. Step by Step: From Invalid HTTP Request to a 422 Response

Suppose a reservation API accepts JSON requiring `quantity > 0` and a valid `email`. The client sends a request that is **syntactically valid JSON yet violates constraints**:

```http
POST /v1/reservations HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json
Content-Length: 32

{"email":"invalid","quantity":0}
```

The request body is **32 ASCII/UTF-8 bytes**. The server understands the syntax and content type, yet cannot execute the instructions under endpoint rules. The illustrative API chooses `422 Unprocessable Content` and returns:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-71cd
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "Two fields are invalid.",
  "instance": "/problems/occurrences/req-71cd",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-71cd",
  "errors": [
    {"pointer": "/email", "code": "INVALID_EMAIL"},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

The client reads in order:

1. **Status:** `422` signals the request did not succeed under the chosen HTTP semantics.
2. **Content-Type:** `application/problem+json` allows parsing the body as Problem Details.
3. **type:** `.../input-validation` classifies the issue; the client knows input can be corrected.
4. **title/detail:** assist with explaining the error to the user.
5. **extensions:** `errors` pinpoints failing fields and codes; `requestId` aids log lookup.
6. **Action:** highlight both invalid fields and prompt the user to edit them; **do not retry identically in an infinite loop**.

### 5.1. Extension Members Are Not Mandatory Standard Fields

These three fields in the example are **extensions** defined by the API author:

| Extension | Illustrative contract | Benefit |
|---|---|---|
| `code` | Stable error code string | SDK branches without comparing `detail` |
| `errors` | Array of field errors with `pointer` and `code` | Binds errors to form inputs |
| `requestId` | Request correlation ID | Links client reports to server logs |

RFC 9457 permits extension members; it **does not standardize** `code`, `errors`, `requestId`, or any API-chosen extension name. An SDK must not require these fields when calling unrelated APIs that never published them.

### 5.2. JSON Pointer for Pinpointing Invalid Locations

In the illustrative contract, `pointer` can use **JSON Pointer (RFC 6901)** syntax:

```json
{
  "errors": [
    {"pointer": "/items/0/quantity", "code": "MUST_BE_POSITIVE"},
    {"pointer": "/customer/email", "code": "INVALID_EMAIL"}
  ]
}
```

`/items/0/quantity` points to the `quantity` field of the first item in the `items` array (0-based index). Within a token, `~` is escaped as `~0` and `/` as `~1`. If an API uses another pointer format or custom path notation, it must document it in the contract instead of leaving clients to guess.

Do not echo sensitive input values into `errors` just for debugging. Multiple failing fields can be reported in **one** problem object via the `errors` extension; there is no need for a separate HTTP response per field.

### 5.3. Not Every Validation Error Must Return 422

Common distinctions:

| Situation | Potentially appropriate code | Reason |
|---|---|---|
| Malformed JSON, unparseable | `400 Bad Request` | Request cannot be processed due to syntax error |
| Request sends `text/plain` to JSON-only API | `415 Unsupported Media Type` | Request content media type is unsupported |
| Valid JSON, yet `quantity=0` breaks processing rules | `422 Unprocessable Content` | Server understands content but cannot execute instructions |
| Updating a locked order, conflicting resource state | `409 Conflict` | Current state blocks the operation |
| Client sends `If-Match` and validator mismatches | `412 Precondition Failed` | HTTP precondition on the request failed |

These are **typical semantic choices**, not substitutes for an explicit API contract. An API may use `400` for validation errors by its own convention, as long as classification is consistent and documented. Likewise, never return `200 OK` for a failed command just to give all errors the same status.

## 6. Another Problem Category Example: Update Conflict

A client tries to edit an order already in `SHIPPED` state. The server can return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order cannot be modified",
  "status": 409,
  "detail": "The order has already been handed off for shipping.",
  "code": "ORDER_STATE_CONFLICT",
  "currentState": "SHIPPED"
}
```

Compared to the earlier `422` example:

- The Problem Details envelope **remains consistent**.
- `type` differs because the **problem category** differs.
- Both `status` and HTTP status are `409`.
- `currentState` is an extension specific to this problem type, not a required field on every Problem Details response.
- The client can offer to refresh the state or disable editing shipped orders.

When documenting `order-state-conflict`, the API docs can list valid `currentState` values like `PENDING`, `PAID`, and `SHIPPED`. If state information must not be disclosed to the caller, **do not include this extension** just to provide "more detail."

## 7. Designing a Stable Problem Type for an API

Problem Details does not make clients magically understand every error. **Contract documentation** defines what to do when encountering a specific type.

A problem type should specify:

1. **Stable `type` identifier.** Never embed per-request IDs or timestamps in the type URI.
2. **Exact meaning.** What conditions trigger this error; how it differs from similar ones.
3. **Applicable HTTP statuses.** Typically one primary code, documenting any endpoint exceptions.
4. **Supported extensions.** Names, types, presence rules, value domains, and sensitivity.
5. **How callers recover.** Fix input, reload resource, authenticate, contact support, or wait and retry.
6. **Compatibility commitment.** Optional fields can be added without breaking old clients; codes or type meanings do not silently change.

Example short specification for one type:

```text
Type: https://api.example.test/problems/input-validation
Typical HTTP status: 422
Meaning: Request body was understood, but data violates constraints.
Extension code: INPUT_VALIDATION_FAILED
Extension errors: [{pointer: string, code: string}]
Handling: display field errors; require fixing request before resending.
Note: no guarantee that every validation error is reported in a single pass.
```

**Never use `title` or `detail` as an identifying key.** Two different strings like "Số lượng phải dương" and "Quantity must be positive" can map to the exact same error code `MUST_BE_POSITIVE`.

## 8. How Clients Read `application/problem+json` in the Proper Order

A safe sequence for an HTTP client:

```mermaid
flowchart TD
    A["Send HTTP request"] --> B{"Received complete response?"}
    B -- "No" --> X["Handle network/stream error; HTTP status may be absent"]
    B -- "Yes" --> C["Read method, status, and headers"]
    C --> D{"Can have response content?"}
    D -- "No: HEAD/204/304/1xx" --> Y["Handle per method and status; do not parse body"]
    D -- "Yes" --> E{"Status indicates request/server error?"}
    E -- "No" --> Z["Handle response per normal contract"]
    E -- "Yes" --> F{"Content-Type = application/problem+json?"}
    F -- "No" --> G["HTTP error fallback; do not guess schema"]
    F -- "Yes" --> H["Parse JSON and validate object"]
    H --> I["Read type/status/title/detail/instance"]
    I --> J["Read documented extensions and act appropriately"]
```

This diagram outlines the guiding flow. In execution, **the actual received HTTP status is always primary** at the HTTP layer; `Content-Type` picks the parser; and the body must still be valid JSON matching expected structure. When the body lacks the expected schema, the client still has the HTTP status to display a general error.

### 8.1. Java 11+ with HttpClient and Jackson

Example using `java.net.http.HttpClient` (Java 11+) and Jackson Databind to parse JSON. Add the `com.fasterxml.jackson.core:jackson-databind` dependency to your build configuration.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public class ReadProblemDetails {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/reservations/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());
            int httpStatus = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("")
                    .split(";", 2)[0].trim().toLowerCase(Locale.ROOT);

            if (httpStatus == 204 || httpStatus == 304) {
                System.out.println("Response has no body to parse.");
                return;
            }
            if (httpStatus < 400) {
                System.out.println("Not an HTTP 4xx/5xx error; handle per status.");
                return;
            }
            if (!"application/problem+json".equals(contentType)) {
                System.out.println("HTTP error " + httpStatus
                        + " without Problem Details media type.");
                return;
            }

            ObjectMapper mapper = new ObjectMapper();
            JsonNode problem = mapper.readTree(response.body());
            if (problem == null || !problem.isObject()) {
                System.out.println("HTTP error " + httpStatus
                        + ", but body is not a valid JSON object.");
                return;
            }

            String type = problem.path("type").asText("about:blank");
            String title = problem.path("title").asText("(no title)");
            String detail = problem.path("detail").asText("");
            String code = problem.path("code").asText("UNKNOWN");

            System.out.println("HTTP status: " + httpStatus);
            System.out.println("Problem type: " + type);
            System.out.println("Title: " + title);
            System.out.println("Detail: " + detail);
            System.out.println("Extension code: " + code);

            JsonNode advisoryStatus = problem.get("status");
            if (advisoryStatus != null && advisoryStatus.isInt()
                    && advisoryStatus.intValue() != httpStatus) {
                System.out.println("Warning: body.status differs from received HTTP status.");
            }

            JsonNode errors = problem.path("errors");
            if (errors.isArray()) {
                for (JsonNode error : errors) {
                    System.out.println("Field: "
                            + error.path("pointer").asText("(none)")
                            + ", code: " + error.path("code").asText("UNKNOWN"));
                }
            }
        } catch (IOException e) {
            System.err.println("Connection/body-read or JSON error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("HTTP request interrupted.");
        }
    }
}
```

This example illustrates reading **a complete HTTP error response**. Key points:

- Java `HttpClient.send()` does not throw exceptions solely for `400`, `404`, or `500`; inspect `response.statusCode()`.
- `type` and `code` are read separately: `code` is an illustrative extension, not a standard member of every response.
- `title`, `detail`, `status`, and `errors` are not guaranteed to exist. Clients need fallback paths.
- `IOException` can reflect network/body-read failures or JSON parse failures; this example catches them together for brevity, whereas production apps should distinguish error causes accurately.
- If a gateway returns an HTML error page, never parse it as Problem Details just because the origin server usually uses JSON.

This is **not** a complete production client: enforce response size bounds, JSON depth and array-item limits, validation of each member's format, redirect/cache handling per contract, protection of sensitive data, and retry controls. For `HEAD` requests, check the method and **never parse a body** even on error statuses.

### 8.2. JavaScript fetch and response.ok

`fetch` provides `response.ok` indicating **status between 200 and 299**. It does not guarantee the body is JSON or that business processing succeeded as desired.

```javascript
async function getOrder(id) {
  const response = await fetch("/v1/orders/" + encodeURIComponent(id), {
    headers: { "Accept": "application/json, application/problem+json" }
  });

  if (response.ok) {
    // HTTP 2xx branch only; this API is assumed to return JSON for 200.
    if (response.status === 204) return null;
    return await response.json();
  }

  const contentType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();

  if (contentType !== "application/problem+json") {
    throw new Error("HTTP " + response.status + ": No Problem Details");
  }

  const problem = await response.json();
  const problemType = typeof problem?.type === "string"
    ? problem.type : "about:blank";

  if (problemType === "https://api.example.test/problems/order-state-conflict") {
    return { kind: "conflict", problem };
  }

  throw new Error("HTTP " + response.status + ": "
    + (typeof problem?.title === "string" ? problem.title : "Request failed"));
}
```

In browsers, `fetch` can **reject** on network errors or access policies, yet does not reject by default on HTTP `404`. HTTP error branching must still happen after receiving a response. Production apps should verify parsed JSON is a valid object, handle `304`/redirects in cache context, and never display unescaped content to users.

## 9. How Should Servers Produce Problem Details?

An error handler can proceed in this order:

1. **Classify the application error.** E.g., constraint violation, state conflict, missing auth, or infrastructure failure.
2. **Select the right HTTP status.** E.g., `422` for syntactically valid content violating rules, `409` for resource conflicts.
3. **Determine a stable problem type.** Do not generate per-request type URIs.
4. **Prepare safe `title`/`detail`.** Help callers understand without leaking internal details.
5. **Attach documented extensions.** E.g., `code`, `errors`, and `requestId`.
6. **Send status, `Content-Type: application/problem+json`, and other headers properly.**
7. **Write technical logs to a separate access-controlled channel**, linked by correlation ID.

An application-level mapping table keeps the contract consistent:

| Application error | HTTP status | Problem type | Extension code |
|---|---|---|---|
| Data constraint violation | `422` | `/problems/input-validation` | `INPUT_VALIDATION_FAILED` |
| Order state forbids modification | `409` | `/problems/order-state-conflict` | `ORDER_STATE_CONFLICT` |
| Resource inaccessible/not found | `404` | `/problems/order-not-found` | `ORDER_NOT_FOUND` |
| Rate limit exceeded | `429` | `/problems/rate-limit` | `RATE_LIMIT_EXCEEDED` |
| Unexpected failure | `500` | `/problems/internal-error` | `INTERNAL_ERROR` |

The `type` values in this table are shortened path examples; in real implementations you can choose corresponding **absolute URIs** per contract, such as `https://api.example.test/problems/input-validation`.

Never let raw exception messages become `detail`. Exceptions carry SQL strings, hostnames, file paths, or tokens. Handlers should map exceptions to controlled public codes/messages while internal logs retain permitted diagnostic details.

## 10. Headers Accompanying Problem Details

A JSON body does not replace HTTP header semantics:

| Header | Scenario | What to know |
|---|---|---|
| `Content-Type: application/problem+json` | When body is truly Problem Details JSON | Selects the parser; never guess schema blindly |
| `WWW-Authenticate` | On `401 Unauthorized` responses | Supplies protocol authentication challenge |
| `Allow` | On `405 Method Not Allowed` | Lists supported methods |
| `Retry-After` | May appear on `429`/`503` when appropriate | Suggests wait duration; does not guarantee retry success |
| `Cache-Control` | When restricting storage/caching of error bodies | Mind privacy and sensitive data |
| `Vary` | When error representations vary by `Accept`/language... | Helps caches pick the right variant |
| `X-Request-ID` | System convention | Links support/logs; not a mandatory HTTP header |

### 10.1. Authentication and 401 Errors

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"about:blank","title":"Unauthorized","status":401}
```

`WWW-Authenticate` must not be omitted merely because the body already has `title` or `detail`. Conversely, a `401` can have **no body** while still sending a valid challenge. Clients must read headers, not just JSON.

### 10.2. Retry-After and Temporary Error Categories

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Request rate limit exceeded.",
  "code": "RATE_LIMIT_EXCEEDED"
}
```

`Retry-After: 30` suggests waiting **30 seconds**; the header value can also be a valid HTTP-date. Clients need **retry limits and backoff**, never retrying infinitely. For operations like payments, if no response arrives due to timeout, **it is unknown whether the operation executed**: Problem Details cannot help when no response arrived. Use idempotency/status lookup per API contract.

## 11. Content Negotiation, Caching, and Gateways

### 11.1. Reading Accept and Content-Type in the Right Direction

A client can send:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json, application/problem+json
Accept-Language: vi

```

The server may return:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Language: vi
Vary: Accept, Accept-Language
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng theo mã đã cung cấp.",
  "code": "ORDER_NOT_FOUND"
}
```

`Accept` and `Accept-Language` reflect **request preferences/capabilities**. `Content-Type` and `Content-Language` describe the **actually received representation**. Even when titles are translated into Vietnamese, `type`/`code` should remain invariant for application branching.

Do not assume the server can always honor the requested media type/language; when negotiation fails, `406 Not Acceptable` can occur under HTTP semantics.

### 11.2. Not All Errors Are Uncacheable by Default

Certain error responses, such as `404`, **can be cached** under HTTP rules. For Problem Details carrying user data or support metadata, servers should consider `Cache-Control: no-store` or an appropriate policy. `Vary` also matters if error variants differ by language or media type.

Never accidentally serve one account's error message containing private data to another account. Choosing cache keys, access rules, and cache directives is part of secure response design.

### 11.3. Gateways Can Return Non-Schema Bodies

Even when the origin API uses Problem Details, a CDN, WAF, or gateway failing before reaching the app may return:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Temporary gateway error</body></html>
```

The client must **preserve HTTP status `502`** and take its fallback path. Never try to parse HTML as Problem Details, and never fabricate `"type":".../internal-error"` and claim the origin server produced that error.

When redirects like `302` or `307` occur, the request to the target URI may return its own Problem Details. Track **request and status per hop**, without confusing a follow-up request's error body with the initial redirect response.

## 12. Security: Diagnostic Info Is Not All Internal Info

Problem Details is **public data sent to callers**, so it cannot serve as a dumping ground for all debug data.

A body to avoid:

```json
{
  "title": "Database query failed",
  "detail": "SQL error on db-prod-03 with token=secret",
  "stackTrace": "com.example.internal.DatabaseException ...",
  "sql": "SELECT * FROM users WHERE email='person@example.test'"
}
```

A safer body:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-a18c
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Unable to complete request",
  "status": 500,
  "detail": "The system could not complete the request.",
  "requestId": "req-a18c"
}
```

The server can record full logs in an access-controlled logging system linked to `req-a18c`. `requestId` is an **extension**, not permission to read logs. Never use emails, access tokens, or card numbers as correlation IDs.

Security practices:

- Never echo raw user input into `detail` without checking for sensitive data and injection risks.
- Never leak stack traces, database names, deployment paths, internal URLs, or credentials.
- Never leak sensitive resource IDs or states to unauthorized callers, even via distinguishable error codes.
- Escape messages when rendering inside HTML; `title` and `detail` are **plain text**, not trusted HTML.
- Limit error body length, `errors` array count, and error generation rates to avoid resource abuse.
- When clients log errors, strip tokens, cookies, and personal data; never share unsanitized `curl -v` logs.
- Treat URIs in `type`/`instance` as **data**, never fetching them automatically without checking scheme, host, and SSRF risks.

## 13. Practicing with curl

The URLs below are examples and do not imply live endpoints exist. Substitute a test API you control.

```bash
# Send a request with validation errors; observe status/Content-Type/body.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  --data '{"email":"invalid","quantity":0}' \
  https://api.example.test/v1/reservations

# Inspect a 404 response on an illustrative endpoint.
curl --http1.1 -i \
  -H 'Accept: application/problem+json' \
  https://api.example.test/v1/orders/not-found

# View detailed HTTP exchange; logs may contain cookies/tokens.
curl --http1.1 -v \
  https://api.example.test/v1/orders/not-found

# Print only the HTTP status received by curl.
curl --http1.1 -sS -o /dev/null -w '%{http_code}\n' \
  https://api.example.test/v1/orders/not-found
```

When inspecting:

1. Check the **actual status** first, not just the JSON.
2. Confirm whether `Content-Type` is `application/problem+json`.
3. Look for `type`, `title`, `status`, `detail`, `instance`, and present extensions.
4. Compare `status` in the body against the actual received status if present.
5. Note correlation IDs when contacting support; never expose `Authorization` and `Cookie`.
6. If the request used `HEAD`, there is no body; `curl -I` is not suitable for checking Problem Details JSON.

## 14. Common Mistakes

| Misconception | Why is it wrong? | Correct practice |
|---|---|---|
| "Any JSON error is Problem Details." | Arbitrary JSON lacks the media-type contract | Use `Content-Type: application/problem+json` and RFC 9457 schema |
| "Problem Details must have all five fields." | Standard members can be omitted | Handle missing fields; `type` defaults to `about:blank` |
| "`code` and `errors` are standard fields." | They are API-defined extensions | Document schema and optionality |
| "Compare `detail` to branch error handling." | Messages can be translated or changed | Use `type` and documented error codes |
| "Body `status` dictates the HTTP code." | The actual received HTTP status governs protocol semantics | Read HTTP status first; `body.status` is advisory |
| "The Type URI is an endpoint to GET immediately." | `type` identifies a problem category | Do not auto-fetch untrusted URIs |
| "Mint a new type for each occurrence." | Breaks stable classification | Shared `type`, distinct `instance` |
| "Every `422` can be auto-retried." | Input normally needs fixing | Decide based on error type and contract |
| "Getting `404` guarantees JSON arrives." | `HEAD` has no body; gateways can send other formats | Check method, status, and `Content-Type` |
| "Problem Details permits exposing stack traces." | Leaks system internals and secrets | Keep technical details in access-controlled logs |
| "Timeout after POST equals HTTP `500`." | No HTTP response may have arrived | Handle transport errors and idempotency |

## 15. Self-Check Exercises

**Scenario A — Minimal Problem Details**

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Connection: close

{"title":"Not Found","status":404}
```

Question: If `type` is absent, how is the problem type interpreted? Are `detail` and `instance` required?

**Scenario B — Error with extension fields**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "errors": [{"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}]
}
```

Question: Which parts are standard members, and which are extensions? What should the client prompt the user to do?

**Scenario C — Gateway returns HTML**

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html
Connection: close

<html><body>Gateway error</body></html>
```

Question: Should you parse Problem Details JSON? What else does the client know?

**Scenario D — Rate limited**

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Connection: close

{"type":"about:blank","title":"Too Many Requests","status":429}
```

Question: Which header should the client read to pace retries? Is success guaranteed after exactly 30 seconds?

**Scenario E — Body status differs from HTTP status**

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Connection: close

{"type":"about:blank","title":"Service Unavailable","status":500}
```

Question: At the HTTP layer, which code must the client use? What does the discrepancy indicate?

**Answers and explanations:**

1. **A:** The default problem type is `about:blank`. `detail`/`instance` are not mandatory; `404` with a minimal body is valid.
2. **B:** `type`, `title`, and `status` are standard members; `code` and `errors` are contract extensions. The client should highlight the `quantity` field and ask for a positive value.
3. **C:** No. `Content-Type` is HTML, not `application/problem+json`. The client still knows the actual status is `502` and can display a generic gateway error.
4. **D:** Read `Retry-After: 30` and enforce retry limits. It is a suggestion to wait 30 seconds, **not a guarantee** that the subsequent request will succeed.
5. **E:** Use the actual received **`503`** for HTTP handling; `status:500` in the body is advisory and mismatched, so log it for diagnostics.

## 16. Checklist When Creating or Reading Problem Details

1. **Identify request and HTTP status:** method, URI, endpoint intent, and actual received status code.
2. **Check whether a body exists:** `HEAD`, `204`, and `304` carry no response content to parse.
3. **Verify the media type:** treat the body as Problem Details only when contract and `Content-Type` match.
4. **Understand standard members:** `type` identifies the category; `title` summarizes; `status` is advisory; `detail` explains; `instance` identifies the occurrence.
5. **Tolerate missing fields:** `type` defaults to `about:blank`; never assume any extension always exists.
6. **Branch on type/status/stable codes:** never parse `detail` or `title` strings to drive logic.
7. **Handle contracted extensions:** `errors`/`code`/`requestId` must be explicitly defined and have fallbacks.
8. **Read other headers:** `WWW-Authenticate`, `Retry-After`, `Cache-Control`, `Vary`, etc., in context.
9. **Avoid leaking information:** never emit stack traces, passwords, SQL, internal URLs, or personal data.
10. **Separate transport errors:** timeouts/dropped connections cannot be solved by parsing an incomplete body.
11. **Stay compatible across proxies and HTTP versions:** gateways can emit HTML or alter status; HTTP/2/3 carry status via `:status`.
12. **Publish and maintain the contract:** problem types and extensions need documentation and client compatibility policies.

**Remember:** `application/problem+json` is a **standardized JSON format for describing a problem encountered while processing an HTTP request**. It **supplements**—rather than replaces—HTTP status codes and headers. Clients understand errors using **actual received status + media type + problem type + contracted extensions**, displaying safe messages and choosing the right next step instead of relying on an ambiguous error string.
