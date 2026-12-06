# Common Misconceptions When Treating an API as Just an HTTP Path

## 1. From a URL to a Communication Contract

When starting to integrate two systems, you often receive an address like `https://api.example.com/v1/orders`. That address is important: it tells you **where** to send requests. However, knowing the address does not mean you know **how** to communicate, **when** an operation is valid, how **outcomes** are interpreted, or **what to do when errors occur**.

For example, the same path `/v1/orders` can support:

- `GET /v1/orders`: retrieve a list of orders, with pagination and filter criteria.
- `POST /v1/orders`: create a new order based on the payload and caller permissions.

Both calls share a path yet differ in **HTTP method**, **business meaning**, **data structure**, **access rights**, **response codes**, and **retry risk**. If you hand a partner only the URL, everything else has to be guessed. Guessing is especially dangerous when a request can create transactions, move money, or alter customer records.

**An API as a communication contract** is the set of commitments between provider and consumer: which operations are allowed, what valid requests look like, what responses mean, how errors are represented, how authentication and authorization work, operational limits, versioning policies, and guarantees both sides can rely on.

That is the foundation of module **INTEGRATION_API_FUNDAMENTALS**: designing APIs for integration must combine request–response models, data, HTTP, errors, versioning, compatibility, security, reliability, and performance.

## 2. Twelve Common Misconceptions

| Misconception | What Easily Gets Missed | Accurate Understanding |
| --- | --- | --- |
| **1. Having the URL is enough to integrate** | Methods, headers, schemas, permissions, business conditions | A URL only locates the endpoint; the contract defines how to use it |
| **2. An API means REST** | APIs can follow REST, RPC, GraphQL, events, or other styles | HTTP is a protocol; REST is an architectural style |
| **3. The server understands any JSON** | Data types, required fields, units, `null` rules | JSON is syntax; schemas and data semantics determine validity |
| **4. HTTP 200 means the transaction finished** | 202, 204, async processing, business state | Interpret by status code and the operation's specific contract |
| **5. Return 400 or 500 for every error** | Auth, permissions, conflicts, validation, rate limits | Return appropriate statuses with stable application error codes |
| **6. HTTPS alone is enough security** | Per-resource permissions, token lifecycle, logging, access limits | HTTPS protects transport; it does not replace access control |
| **7. Request timeout means nothing happened** | Server may have committed writes before response dropped | Outcome state may be unknown; requires lookup or idempotency |
| **8. Retrying a request is always harmless** | `POST` mutations can repeat side effects | Retries must weigh HTTP semantics, operation behavior, and API policy |
| **9. Same JSON means compatibility** | Changes to field meaning, status, ordering, defaults, or permissions | Compatibility covers behavior and client expectations, not only data shape |
| **10. Having `/v1` lets us change anything** | Older clients still depend on the released contract | Versioning does not exempt you from managing breaking changes |
| **11. Having OpenAPI docs means the API is right** | Implementation drifts from docs, undocumented errors | Need examples, contract tests, and runtime drift monitoring |
| **12. Working on my machine is enough** | Timeouts, heavy load, pagination, rate limits, incident tracing | Operational readiness is part of integration contract quality |

These misconceptions compound one another: unclear data definitions cause business errors; inconsistent error handling leads clients to retry incorrectly; bad retries amplify load or create duplicate transactions.

## 3. Misconceptions About Addresses, HTTP, and Operation Meaning

### 3.1. "An API Is a URL—Just Call the Right URL"

An HTTP request typically has at least a **method, target, and headers**, and sometimes a **body**. To use an API, clients need to know precisely:

| Element | Integrator's Questions |
| --- | --- |
| **Method + path** | Use `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`? What is the resource/operation? |
| **Query/path parameters** | Names, types, formats, limits, escaping rules, and default values? |
| **Headers** | Content type, authentication, tracing, conditional updates, or idempotency keys? |
| **Body/schema** | Required fields, valid types, quantities/units/semantics? |
| **Response** | Does success use 200, 201, 202, or 204? Is `Location` or a body included? |
| **Error contract** | What status, stable code, details, and handling guidance apply to each error? |
| **Operational contract** | Timeouts, rate limits, retries, pagination, availability? |

Example of a clear order-creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-from-partner-7842

{
  "externalOrderId": "partner-7842",
  "currency": "VND",
  "items": [
    { "sku": "BOOK-01", "quantity": 2, "unitPrice": 125000 }
  ]
}
~~~

This is a **hypothetical** example. The `Idempotency-Key` header and the meaning of `unitPrice` only apply if the API publishes corresponding policies. Some systems express prices as integer minor units, some use decimal strings, and some reject client-supplied prices altogether. None of those rules can be deduced from field names or paths alone.

A successful response might be:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord-982

{
  "id": "ord-982",
  "externalOrderId": "partner-7842",
  "status": "PENDING",
  "createdAt": "2026-11-27T08:30:00Z"
}
~~~

**201 Created** states the resource was created; `Location` points to the new resource. Yet `status: "PENDING"` is the order's **business status**: it may still need approval or payment. Protocol-level success does not mean every business workflow step is complete.

### 3.2. "Every HTTP API Is REST"

HTTP is the transport foundation for requests and responses; REST is an architectural style with specific constraints. A system calling `POST /rpc/calculateShipping` can still be a useful HTTP API even though it does not model operations around REST resources. Similarly, GraphQL commonly runs over HTTP while using its own query and error model.

What is practical is **identifying and documenting the communication style in use**. Do not assume every HTTP API follows the same naming conventions or behaviors as an idealized REST API. A consistent, understandable contract aligned with integration needs matters more than arbitrary labels.

### 3.3. "Methods Are Just Ways to Pass Data"

HTTP methods carry semantics that clients, proxies, and retry mechanisms rely on:

| Method | Common Semantics | Key Property |
| --- | --- | --- |
| `GET` | Read a resource representation | **Safe** per HTTP semantics: client requests no state change |
| `POST` | Submit data for resource processing; often creates or triggers an operation | **Not inherently idempotent** |
| `PUT` | Create or replace the target resource's representation | **Idempotent** in requested effect |
| `PATCH` | Apply partial modifications | **Not inherently idempotent**; depends on patch definition |
| `DELETE` | Request deletion of link/resource | **Idempotent** in requested effect |

**Idempotent** means executing the same request multiple times produces the same **intended effect on the server** as executing it once, not that every response's status/body must be identical. For instance, the first `DELETE` might return 204 and the next return 404, yet the resource remains nonexistent. Meanwhile, `GET` may write access logs or metrics and still remain safe because those side effects are not the client's intended action.

Therefore, never use `GET /transfer-money?amount=1000` to create a transaction. Sending a request prone to caching, prefetching, or automatic retries can cause unintended side effects.

## 4. Misconceptions About JSON: Syntax Is Not Semantics

### 4.1. "A Valid JSON Body Means a Valid Request"

Both JSON documents below are syntactically valid:

~~~json
{ "quantity": 2, "currency": "VND" }
~~~

~~~json
{ "quantity": -2, "currency": 17 }
~~~

Yet the second body can violate the contract because `quantity` must not be negative and `currency` must be a string currency code. To settle this, the provider must define **schemas** and **business domain constraints**:

- Is a field **required** or **optional**? Does omitting a field differ from setting it to `null`?
- Does `number` allow decimals? Which unit? Min/max limits?
- Do dates use `date` or `date-time`? Are timezones included or always UTC?
- Is `status` a fixed set of values? How should clients handle unknown values?
- Are there cross-field input rules, such as `startDate <= endDate`?
- Are unknown fields permitted? How are unsupported fields handled?

In financial integrations, ambiguity in `price` between "VND" and "thousands of VND" can be worse than a JSON parse error. A solid contract documents **units, precision, and rounding rules**, not just field names.

### 4.2. "Just Agreeing on Field Names Is Enough"

Consider `customerId`: it has type `string`, yet it could be an internal ID, a partner ID, or a display code. A client sending the wrong kind of ID still passes syntax validation yet matches the wrong customer. Thus the API must explain each identifier's **origin, scope, and uniqueness**.

Another design flaw is using `status: "1"` without defining whether `1` means created, processing, or completed. Values must carry published semantics for safe client handling. Data contracts must also explain which fields are mutable, which are server-assigned, and post-write consistency guarantees.

## 5. Misconceptions About Responses and Errors

### 5.1. "Every Success Is 200, Every Error Is 500"

HTTP status codes tell communicating components the outcome before reading the body:

| Status | Typical Example | Accurate Understanding |
| --- | --- | --- |
| **200 OK** | Read data or completed operation with returned representation | Request succeeded per operation semantics |
| **201 Created** | New resource created | Creation operation succeeded |
| **202 Accepted** | Job queued for later processing | Background work is not yet guaranteed complete |
| **204 No Content** | Delete or update succeeded with no body needed | No response body to parse |
| **400 Bad Request** | Unreadable JSON or request violates specified format | Client must fix the request |
| **401 Unauthorized** | Missing or invalid authentication credentials | Must authenticate via granted mechanism |
| **403 Forbidden** | Authenticated but lacks permission to act | Needs proper permissions; refreshing tokens alone will not help |
| **404 Not Found** | Resource missing or hidden for security | Check ID, permissions, and resource state |
| **409 Conflict** | Current state conflicts with requested operation | Reread state, adjust workflow |
| **422 Unprocessable Content** | Syntactically valid data failing semantic validation | Fix business values/conditions |
| **429 Too Many Requests** | Rate limit exceeded | Slow down; follow `Retry-After` if present |
| **503 Service Unavailable** | Service temporarily overloaded/unavailable | Can be retried safely with bounds |

There is no rule saying "each error category has only one HTTP status." For validation, one API may use 400 for all invalid requests while another uses 422 for syntactically valid payloads violating semantics; **publish the boundary and stay consistent**.

### 5.2. "Returning a Message String Is Enough for Error Handling"

Humans need readable messages, whereas programs need **structured, stable data**. A common approach is using **Problem Details** per RFC 9457:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-3f89

{
  "type": "https://api.example.com/problems/invalid-order-input",
  "title": "Invalid order input",
  "status": 422,
  "detail": "Product quantity must be greater than 0.",
  "code": "INVALID_ORDER_INPUT",
  "requestId": "req-3f89",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than 0."
    }
  ]
}
~~~

In this example, `type`, `title`, `status`, and `detail` are members defined by RFC 9457. `code`, `requestId`, and `errors` are **extension fields defined by this API**. `pointer` is a JSON Pointer path indicating the invalid location in the request body.

Clients can inspect `status` and `code` to decide how to react, then display `detail` or `message`. Do not branch on exact wording such as `detail == "Product quantity must be greater than 0."`, because phrasing may be edited or translated into another language.

**Note:** `status` in the body must match the actual HTTP response status. Never return `200 OK` with `"code": "INVALID_ORDER_INPUT"` and expect clients to infer failure, since gateways and monitoring tools will misclassify the outcome.

### 5.3. "HTTP 202 Means the Business Operation Succeeded"

For long-running tasks like generating reports, an API can accept the request and enqueue it:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/job-507

{
  "jobId": "job-507",
  "status": "QUEUED",
  "statusUrl": "/v1/jobs/job-507"
}
~~~

The contract must state **how to fetch status**, which terminal statuses mean success/failure, how long results are retained, and what happens if the job is cancelled. Otherwise, clients may confuse "accepted" with "finished processing."

## 6. Misconceptions About Security: HTTPS Is Only One Layer

HTTPS protects confidentiality and integrity in transit when configured properly. It does not answer **who is calling the API** or **what they are permitted to do**.

An integrated system must address:

1. **Authentication:** identify callers using an agreed mechanism such as OAuth 2.0, bearer tokens, or API keys.
2. **Authorization:** check permissions on the **exact resource, action, and tenant**; holding a valid token is not enough to edit another organization's orders.
3. **Secrets and logs:** never write tokens, API keys, passwords, or sensitive personal data into URLs, logs, or error messages.
4. **Input validation:** do not trust client data; validate both schemas and business rules, and protect data access.
5. **Abuse control:** cap traffic rates, request sizes, access scopes, and use least privilege to mitigate abuse.

For example, `GET /v1/orders/ord-982` may use HTTPS and a valid token, yet the server must still verify that `ord-982` belongs within the caller's authorized scope. Checking only token validity while skipping object-level authorization can expose data simply by changing IDs in the URL.

Do not treat 401 and 403 as interchangeable: **401** relates to missing or invalid authentication credentials, whereas **403** typically means authenticated yet lacking permission. In some cases, returning **404** instead of 403 is a deliberate security choice to conceal a resource's existence.

## 7. Misconceptions About Timeouts, Retries, and Reliability

### 7.1. "No Response Means the Server Never Processed It"

A common scenario:

~~~text
Client                    API                    Database
  |                        |                         |
  |---- POST /orders ----->|                         |
  |                        |---- INSERT order ------>|
  |                        |<--- COMMIT succeeded ---|
  |    connection drops    |                         |
  X<--- 201 Created -------|                         |
  |                        |                         |
  |--- retry POST -------> |  May create a 2nd order |
~~~

The client received no response, so it **cannot be sure** whether the prior request succeeded. Immediately resending an unprotected `POST` can insert duplicate orders or charge twice.

One or more suitable mechanisms must be designed:

- **Idempotency key:** client sends a unique key for a single transaction creation intent; server records and handles retries per published policy. This mechanism **must be supported and explicitly documented by the API**; you cannot simply add a header and expect it to work.
- **Caller-supplied business identifier:** e.g., `externalOrderId` with a per-partner uniqueness constraint, enabling lookup and detection of already-created transactions.
- **Status lookup API:** after a timeout, the client uses a request ID or business ID to determine the outcome before retrying.
- **Bounded retries:** use proper timeouts, exponential backoff with jitter, max attempt caps, and overall deadline caps.

Some operations encounter transient failures (503, 429), yet **retries must still account for request side effects**. With `GET`, retries generally carry low risk; with `POST` creating transactions, deduplication safeguards must come first.

### 7.2. "If the API Runs Fast Once, That Is Enough"

Integration APIs operate under real load, over networks, and across multiple dependencies. Contracts and docs must help clients predict:

- **Pagination:** page size limits, `cursor` or `page` rules, sort order, and whether data can shift between reads.
- **Rate limits:** return 429 when exceeded, potentially with `Retry-After`, preventing clients from hammering the server.
- **Timeouts:** both client and server need limits matching business goals; long tasks should consider async patterns.
- **Caching/conditional requests:** where appropriate, `ETag` and `If-None-Match` reduce traffic; specify cacheability and restrict sensitive data.
- **Observability:** `requestId` or `traceId` supports log correlation and tracing; metrics should distinguish client-integration 4xx from system 5xx.

Not every performance metric needs to become a public SLA. However, limits shaping how clients **issue requests and recover from errors** must be documented clearly; targets like latency or availability only become commitments when expressly agreed upon.

## 8. Misconceptions About Versioning and Compatibility

### 8.1. "If We Change the API While Keeping the Old URL, Nobody Will Notice"

A change can break clients even while routes and schemas stay untouched:

- Previously `amount` was in VND, and now silently switches to thousands of VND.
- Previously `status` only had `PENDING` and `DONE`; adding `REVIEW` crashes a client `switch` lacking a fallback branch.
- Previously updating an order returned 200; now returning 202 fools clients into thinking updates finished.
- Previously a field was optional; now the server requires it.
- Previously pagination had a stable order; changing the default causes clients to skip or duplicate items.

These are **behavioral contract changes**, not merely JSON differences.

### 8.2. "Adding Fields Is Always Backward-Compatible"

Adding an optional response field is **usually** safe for clients built to ignore unknown fields. Yet clients using strict parsers may reject it. Adding a request field and forcing old clients to supply it is a breaking change. Adding enum values can also break old clients if code assumes a closed set of values.

Therefore, clarify extensibility rules in the contract:

| Change | Common Impact | What to Verify |
| --- | --- | --- |
| Add optional response field | Usually low risk | Do old clients ignore unknown fields? |
| Rename or remove field | High risk | Are any clients reading that field? |
| Change field type/unit/semantics | High risk | Will data be silently misinterpreted? |
| Add enum value | May break clients | Do clients have default handling for unknown values? |
| Add new endpoint | Usually low risk | Does it affect shared quotas or permissions? |
| Change HTTP status or error code | May break error-handling branches | Do client retry, auth, or validation paths depend on it? |

Versioning via URL (`/v1`, `/v2`), headers, or other schemes is an architectural choice. **Having version numbers does not make every in-version change safe.** API teams must publish compatibility policies, change notices, and migration windows for breaking changes.

### 8.3. "API Documentation Doesn't Matter Once Code Works"

Partners typically integrate without access to server source code. Thus contracts must be captured in shareable, verifiable documentation such as **OpenAPI**:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      responses:
        "201":
          description: Order created
        "422":
          description: Order data invalid
        "409":
          description: Order identifier or state conflict
        "503":
          description: Service temporarily unavailable
~~~

This is an **illustrative snippet**; a complete contract must also describe request bodies/schemas, security schemes, response bodies, headers, errors, and examples. OpenAPI is valuable when docs align with **actual implementation behavior**. Contract testing catches cases where the server returns 500 instead of 409 or alters JSON structures partners depend on.

## 9. Scenario: Order Creation Integration Between Two Companies

Suppose **partner A's sales system** sends requests to **system B's order service**. Team A receives `POST /v1/orders` and is asked to integrate within one week.

Given only the path, Team A has to guess: what currency unit are prices in, is `externalOrderId` unique, does the token need `orders:create`, may they retry on overload, how do they look up created orders after a timeout, and does returning 202 mean accepted or queued?

A **minimal actionable contract** must clarify:

| Aspect | Illustrative Decision for Order Creation API |
| --- | --- |
| Endpoint | `POST /v1/orders` |
| Auth and permissions | Valid Bearer token; requires `orders:create` scope within the right tenant |
| Request | JSON matching published schema; `externalOrderId`, `currency`, `items`; quantities are positive integers |
| Currency unit | `unitPrice` uses integer VND in this example; server validates unit and valid pricing |
| Success | `201 Created` with `id`, `status`, and `Location`; `status` reflects next business step |
| Error handling | 400 syntax, 401/403 auth, 409 duplicate/conflict, 422 invalid data, 429/503 limits or outage |
| Retries | Client supplies `Idempotency-Key`; server defines key scope, retention window, and payload-mismatch behavior |
| Lookup | `GET /v1/orders/{id}` or lookup by `externalOrderId` per access rights to check outcome |
| Operations | Pagination on list endpoints, `X-Request-Id` header, documented rate limits and timeouts |
| Compatibility | Advance notice for schema/semantic breaking changes; examples and contract tests |

These are **example design decisions**, not defaults for every order API. Some systems forbid client-supplied prices, use API keys, or choose async processing. Business needs and integration risks dictate the right contract.

### Self-Check on Three Scenarios

**Scenario 1:** A client sends a valid `POST /v1/orders`. The server saves the order, then the connection drops before returning 201. Should the client resend immediately as a fresh request?

**Answer:** Safe resending cannot be assumed by default. Use the published idempotency policy or look up the order by known identifier to avoid duplicates.

**Scenario 2:** The server adds `status: "UNDER_REVIEW"` to returned statuses, while clients only know `PENDING` and `DONE`. Is this harmless because the data type is still a string?

**Answer:** Not guaranteed. Clients may crash or render incorrectly if they do not handle unknown values. The contract must clarify whether the enum is extensible and specify client fallback behavior.

**Scenario 3:** The API uses HTTPS and token authentication, yet a user changes `/orders/123` to `/orders/124` to read another organization's order. Is checking token validity enough?

**Answer:** No. The server must verify **access rights to that specific resource** and organization on every request; HTTPS and tokens address only part of security.

## 10. Pre-Publish API Checklist

When reviewing a new API, ask these questions:

1. **Resources and operations:** do HTTP methods and paths reflect real behavior? Are side effects documented?
2. **Inputs:** are schemas, required fields, `null`, data types, units, limits, and validation rules clear?
3. **Outputs:** are success statuses, response bodies, async handling, and data consistency documented?
4. **Errors:** does every major scenario have an HTTP status, stable error code, and remediation guidance?
5. **Security:** are authentication, per-resource/tenant authorization, least privilege, and sensitive data addressed?
6. **Reliability:** do clients know how to handle timeouts, retries, and duplicate prevention per API policy?
7. **Performance:** are pagination, rate limits, caching, or payload caps documented where needed?
8. **Operations:** are request IDs, logging/tracing, and incident troubleshooting coordination clear?
9. **Evolution:** are versioning mechanisms, compatibility policies, and change notices defined?
10. **Verification:** do examples, OpenAPI, and contract tests reflect actual implementation behavior?

If an API consists only of URLs and a few `curl` examples, this checklist exposes **decisions not yet captured in the contract**. Clarifying those decisions reduces misunderstandings and change costs for both providers and integrators.

## 11. Key Takeaways

**A URL specifies the destination; an API contract specifies how two systems coordinate.** A contract encompasses operation semantics, schemas, status codes, errors, authentication, authorization, retries, operational limits, and upgrade compatibility. The more systems depend on an API, the more **explicit, stable, and testable** these details must be. Good design enables clients not only to succeed on happy paths, but also to behave properly when data is invalid, permissions are lacking, networks fail, traffic spikes, or servers evolve over time.

**References:** RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details for HTTP APIs), RFC 6585 (Additional HTTP Status Codes), OpenAPI Specification 3.1.
