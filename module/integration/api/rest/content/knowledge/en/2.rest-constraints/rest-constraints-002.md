# Statelessness and the State Required in Each Request

## Lesson Objectives

An API can return JSON, use proper URIs, and run across multiple instances while still relying on an implicit session held on the server. When a request can only be processed because the server "remembers" what the user selected in a previous request, distributing requests, recovering from failures, and understanding system behavior all become harder.

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson explains the stateless constraint and how to design requests with sufficient context. The goal is to build clear REST API contracts using URIs, methods, headers, and payloads; examples relate to Java/Spring while remaining applicable to equivalent technologies.

After this lesson, you will be able to:

- Explain statelessness in the sense of REST interactions.
- Distinguish resource state, conversational state, authentication state, and transient request-scoped data.
- Determine which information belongs in the URI, headers, or body.
- Recognize dependencies on HTTP sessions, specific instances, or a "currently selected object."
- Design multi-step workflows with explicit business state while avoiding implicit conversations.
- Explain the relationship between statelessness and tokens, caching, retries, pagination, and scalability.

## 1. Statelessness Is About How a Request Is Understood

In REST, the **stateless** constraint requires that each request from a client contain the information needed for the server to understand and process that request. The server does not rely on client conversational context stored implicitly between requests.

You can self-check with the question:

> If this request arrives at another healthy instance with the same configuration and access to required data stores, can that instance understand what the caller wants to do without recovering the client's "previous conversation"?

This is a useful test, though not the sole proof. A system sharing an HTTP session in Redis can route requests across instances while still depending on conversational state on the server.

"Sufficient information" also does not mean the client must resend all data stored by the server. A request can identify the resource and send authentication credentials; the server uses current business data to check permissions and execute the operation.

For example:

```http
GET /orders/842 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The request makes clear:

- The operation is to retrieve a representation via GET.
- The target resource is order 842 on the specified host.
- Authentication credentials are sent via the Bearer scheme.
- The client wishes to receive JSON.

The server still needs to verify the token, check whether the caller has permission to read the order, and query the data. Those steps do not require the server to remember "which order this person selected on the previous screen."

### 1.1. Context Independence Does Not Mean Data Independence

A request to read an order naturally depends on whether that order exists. A payment request depends on the order and current business rules. A caller may also need to obtain a token before accessing a resource.

These conditions do not by themselves violate statelessness. The constraint targets dependence on implicitly held conversational context, not business relationships or data change history.

Likewise, statelessness does not guarantee that two concurrent requests will not conflict. They may act on the same resource simultaneously and require concurrency control.

## 2. What Kinds of State Exist?

The word "state" easily causes confusion because it can refer to several different things.

| Type of State | Example | Design Perspective |
| --- | --- | --- |
| Resource state | Order 842 is awaiting payment; shopping cart has three items | Server may persist and manage under explicit identifiers |
| Client navigation state | User is viewing page 2, which order is open | Client manages interaction progress and specifies target to act upon |
| Implicit conversational state | Session holds `selectedOrderId`; later endpoint reads it automatically | Dependency to avoid in stateless REST interactions |
| Authentication and authorization state | Account locked, token expired, or user permissions changed | Must be checked per security mechanism; cannot be inferred solely from token format |
| In-request processing state | Local variables, verified principal, active transaction | May exist during processing of a single request |
| Optimization data | Product cache, connection pool | Not equivalent to conversational session; correctness and staleness still need control |

The key point is that **the server is allowed to have state**. What must be avoided is maintaining a per-client conversation and relying on that conversation to interpret subsequent requests.

### 2.1. Resource State Remains on the Server

A shopping cart can be stored in a database:

```http
GET /carts/cart-7 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The server reads cart `cart-7` and checks the caller's permissions. There is no need to resend every line item on every GET.

The cart is a business resource with an identifier, not a "currently selected cart" variable that an endpoint silently pulls from an HTTP session.

Similarly, a saved order, an authorization request, or a report export job can have a lifecycle longer than a single request. Statelessness does not require deleting them after each response.

### 2.2. Transient Request State Is Not a Conversational Session

While processing a single request, the server may:

1. Read and verify authentication credentials.
2. Build a security context for the current request.
3. Read data and open a transaction.
4. Compute the representation.
5. Write appropriate logs and return a response.

Those variables and contexts serve the current request. They differ from writing `selectedOrderId` into a session so a later request does not have to specify the order.

For frameworks using thread-local storage or request contexts, lifecycle management and post-processing cleanup must be handled properly. Statelessness does not prevent context-leakage bugs caused by faulty implementation.

## 3. Comparing an Implicit-Conversation Flow with an Explicit-Context Flow

### 3.1. Flow Depending on "Selected Order"

Suppose the server provides:

```http
POST /order-selection HTTP/1.1
Host: api.example.com
Cookie: SESSION=<session-id>
Content-Type: application/json

{
  "orderId": "842"
}
```

The server stores in the session:

```text
selectedOrderId = "842"
```

Then the client sends:

```http
POST /cancel-selected-order HTTP/1.1
Host: api.example.com
Cookie: SESSION=<session-id>
```

The second request does not state which order to cancel. The server must restore the session and read the choice from the earlier interaction.

This design has concrete consequences:

- A new instance must have or reach the conversational session.
- When the session expires, the request no longer carries enough meaning.
- Two tabs sharing a session can overwrite each other's selection.
- Logs of the cancellation request do not show the target resource on their own without pulling info from the session.
- A retried request after the selection changes may affect a different order than originally intended.

Suppose tab A selects order 842, tab B selects order 915, and then tab A clicks cancel. If both share `selectedOrderId`, the operation may hit order 915. This is not only a multi-instance deployment issue; the contract lets the operation's target depend on state outside the request.

### 3.2. Flow Explicitly Specifying Resource and Intent

Another contract models cancellation requests as a sub-resource of the order:

```http
POST /orders/842/cancellations HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "reason": "CUSTOMER_REQUEST"
}
```

The request directly specifies:

- Target order is 842.
- Intent is to create a cancellation request per the `cancellations` resource contract.
- Reason is passed in the body.
- Authentication credentials are present in the request.

The server reads the order's status to decide whether cancellation is still valid. If the order has already shipped, the API can return a conflict error per contract; if the caller lacks permission, the server must reject it.

Having to read the order's status does not turn the request into a stateful session conversation. That is checking an explicitly identified business resource.

The example path only illustrates one modeling approach. Statelessness does not mandate a `cancellations` sub-resource in every API, nor does it automatically prevent duplicate cancellation requests.

### 3.3. Changing Where the Session Is Stored Does Not Change Its Nature

Moving `selectedOrderId` from instance memory to Redis lets instances share the same value. That may help failover or load balancing, yet the cancellation request still depends on the previous conversation.

Similarly:

- Enabling sticky sessions only pins a client to the same instance.
- Putting the session in a database only moves storage location.
- Renaming session to "context" does not change the interaction model.
- Packing all session data into a large token does not produce a good contract if the API remains vague about resources, permissions, and data lifecycles.

The dependency in the contract must be fixed, not just the storage technology.

## 4. What Information Does Each Request Need to Carry?

Required information depends on the operation. A simple GET needs no body, duplicate-prevention key, or update precondition. A write command may need more.

| Information Group | Common Location | Example | Needed on Every Request? |
| --- | --- | --- | --- |
| Request target | HTTP URI and authority | `/orders/842` on `api.example.com` | Yes, a target exists, though identification style depends on API |
| Operation semantics | HTTP method | GET, POST, PUT, PATCH, DELETE | Yes |
| Query variants | Query parameters | `?status=CONFIRMED&limit=20` | Only when needed by the operation |
| Authentication credentials | Header or agreed auth mechanism | `Authorization: Bearer ...` | For resources requiring authentication |
| Sent payload format | `Content-Type` | `application/json` | When sending content requiring type description |
| Desired representation | `Accept` | `application/json` | Per the API's content negotiation capability |
| Operation data | Body | Order creation or cancellation fields | Depends on operation |
| Version precondition | Conditional header | `If-Match: "order-842-r3"` | When the contract requires version control |
| Write-intent identity | API-defined header | `Idempotency-Key: cancel-f91` | When the operation supports deduplication |
| Trace context | Tracing headers per mechanism used | Trace context | Useful operationally, not a defining condition of statelessness |

The aim is to identify **necessary context**, not to stuff every header into every request.

### 4.1. URI and Query Indicate the Target and Query Scope

Compare:

```text
GET /orders/842
GET /orders?status=CONFIRMED&limit=20
```

The first request fetches a specific order. The second fetches a filtered, bounded collection.

If the system allows switching tenants, tenant context must be established by contract, such as via path or authentication credentials. The server must verify the caller has permissions within that tenant.

A client-sent `X-Tenant-Id` header is merely input data. By itself it does not prove the caller belongs to the specified tenant.

### 4.2. Not All Information Needs Repeating in Multiple Forms

If the server already derives the caller from a verified token, the body does not necessarily need an extra `userId`. Accepting `userId` from the body and trusting it as the logged-in user creates a spoofing risk.

Conversely, if an administrator is permitted to act on behalf of another user, the target user's identifier is a distinct business parameter and still needs to be specified with appropriate permission checks.

Distinguish the **acting subject** from the **target entity**.

### 4.3. Update Preconditions Express What the Client Relied On

A client may send:

```http
PUT /orders/842/shipping-address HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "shipping-842-r3"

{
  "recipient": "Nguyen An",
  "city": "Da Nang",
  "street": "12 Duong Vi Du"
}
```

In this example contract, this replaces the shipping address resource. The ETag in `If-Match` must be a valid validator for this target resource, not arbitrarily taken from another resource.

The server still checks permissions, order status, and version. If the version does not match, it can return `412 Precondition Failed`. Checking and writing must be coordinated atomically to prevent lost updates.

The conditional header does not need to come from a session tracking "the version the user just viewed"; the client explicitly sends the condition based on the representation it received.

### 4.4. Default Values Can Still Exist

An API can publish that when `limit` is omitted, the server uses a default page size. A self-contained request does not have to spell out every possible option.

The difference is that the default comes from an explicit contract or configuration, rather than a "value chosen in the previous request" kept implicitly per client.

Similarly, `GET /me` does not automatically violate statelessness: a resource can be defined relative to the authenticated caller within the request itself. Semantics and permission checks must be clearly documented, rather than judging solely by whether a URI contains an ID.

## 5. Authentication: Stateless Does Not Mean JWT

The stateless constraint governs interaction style. JWT is a token format capable of carrying claims; a cookie is an HTTP transport mechanism for data; an opaque token is a token whose contents the client does not interpret.

None of these keywords alone proves an architecture is stateless.

### 5.1. Even with JWT, an API Can Depend on Implicit Conversations

For example, a client sends a valid JWT, yet the server looks up `selectedOrderId` in an HTTP session to decide which order to cancel. Authentication is in the request, while business intent remains incomplete.

Another variant is a controller holding the "user's most recent order" in memory and using it for the next endpoint. A token cannot fix that dependency.

JWT does not guarantee security on its own either. The verifier must check signature, expiration, issuer, audience, and any relevant conditions of the security contract.

### 5.2. Token Lookup Does Not Mean Remembering a Conversation

An opaque access token may need verification via a token store or introspection mechanism. User permissions may also reside in a database and change over time.

Two questions must be separated:

1. Does the server need to verify the caller and current permission status?
2. Does the server need to restore client conversational choices to know what the request intends to act upon?

Looking up identity or permissions is not the same as remembering "the recently selected order." However, a token or cookie used as a key to load an entire application session can still create session-dependent interactions.

Therefore, do not conclude "doing a lookup means not stateless," nor conclude "using a token means stateless." Examine what role stored data plays in understanding and executing the request.

### 5.3. Cookies Must Be Evaluated by How They Are Used

A cookie can carry authentication credentials, display preferences, or a session key. Simply seeing a `Cookie` header does not reveal full server behavior.

If the cookie points to an HTTP session containing the selected order, current screen step, or previous call's filter, the API relies on an implicit conversation.

If credentials are sent automatically by browsers, security design must also consider CSRF and appropriate cookie policies. Labeling something stateless does not remove that need; neither does CORS replace authentication or authorization.

Sensitive information like access tokens should not be placed in query strings to "give the request enough data," because URLs can appear in logs, browser history, or unintended places.

### 5.4. Authorization Must Be Checked on Every Request

A user permitted to read order 842 yesterday is not necessarily permitted today. Tokens may expire, accounts may be locked, or permissions may be revoked.

For every protected request, the caller must be identified and permissions checked against policy. If using permission caches or self-contained claim tokens, understand revocation latency and acceptable bounds.

Statelessness does not require ignoring recent security changes. Choosing between local verification, lookups, and caching is a separate part of security and operational design.

## 6. Designing Multi-Step Workflows Without Implicit Conversations

A registration, ordering, or report-export workflow often cannot finish in a single operation. Statelessness does not forbid multi-step workflows; it requires interactions to specify the necessary resources and data explicitly.

### 6.1. Modeling a Draft as a Business Resource

Example of a draft-order workflow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Data Store
    C->>A: POST /order-drafts + initial data + credentials
    A->>D: Save draft-73
    A-->>C: 201 Created, Location: /order-drafts/draft-73
    C->>A: PUT /order-drafts/draft-73/shipping-address + data + credentials
    A->>D: Check permissions and update address
    A-->>C: Response per contract
    C->>A: POST /orders + draftId + credentials
    A->>D: Validate draft and create order
    A-->>C: 201 Created, Location: /orders/842
```

Each step specifies the relevant resource. The server persists the draft as business data and checks permissions on every operation.

The design must define:

- Who owns the draft and who may edit it.
- Which fields are required when converting it into an official order.
- Whether the draft expires.
- How concurrent updates are handled.
- Whether one draft can produce multiple orders or only one.
- How to retry order creation when the client does not know the outcome.

Merely calling an object a "resource" is not enough. If endpoints still silently pull "the current draft" from the client's session, conversational coupling remains. A resource needs a clear identifier and lifecycle contract; requests must identify their targets.

### 6.2. Client Holds Interaction Progress, Server Holds Business Rules

The client may track whether the user is on the address step or payment confirmation step. However, the server must never trust that because the client passed through a screen, the data is guaranteed valid.

When receiving a request to create an order from a draft, the server must still check current business conditions. A caller may send requests directly, bypass the UI, or use an older application version.

A state-transition model might be:

```text
DRAFT → READY → SUBMITTED
   ↓       ↓
 EXPIRED  EXPIRED
```

These are states of the draft resource, not proof that the user clicked through specific screens. The server decides which state transitions are valid based on data and permissions.

Hypermedia controls, such as a "submit" link appearing only when the draft is ready, can help the client know suggested next steps. They do not replace server-side validation when the request actually arrives.

### 6.3. Long-Running Jobs Have Their Own Tracking Resource

For report exports, the client can create a job and then read its status:

```text
POST /report-jobs
GET  /report-jobs/job-73
GET  /report-jobs/job-73/result
```

If the API returns `202 Accepted` because work is unfinished, the response should indicate how to track it per contract. Subsequent reads must include credentials and specify which job to read.

The server is allowed to store states `QUEUED`, `RUNNING`, `SUCCEEDED`, or `FAILED`. It does not need to store "the session's most recent job" to understand a GET.

## 7. Do Pagination and Caching Conflict with Statelessness?

### 7.1. Pagination Needs to Specify How to Continue

A conversation-dependent design might store on the server:

```text
session.currentPage = 2
session.currentFilter = "CONFIRMED"
```

and then let the client call `GET /orders/next` without any continuation info outside the session. When two tabs use different filters, reading positions collide.

A clearer contract puts continuation info in the request:

```http
GET /orders?status=CONFIRMED&limit=20&cursor=cur-abc HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

A cursor can encode a position or reference a server-stored query snapshot. Every cursor is not forced to embed all data inline.

Things to control include:

- The request specifies which query continuation to resume, instead of relying on "current page" in session.
- The cursor never grants access beyond the caller's permissions.
- The cursor is properly scoped to tenant, caller, or filters when required by contract.
- Ordering, expiration, and behavior under data mutations are documented.
- Resent filters must be compatible with the cursor, or the cursor must fully represent the query per contract.

A query snapshot with a clear identifier and lifecycle can be a server resource. Storing a snapshot does not automatically make an interaction an implicit conversational session; evaluate how the client identifies and uses it.

### 7.2. Caching Stores Data, Not Conversations

A server may cache product information. Another instance without that cache still queries the data source and handles the same request per contract.

That is storage for performance, unlike a setup where only the previous instance knows which order the user intends to act upon.

For personal data, cache policies must prevent serving one user's representation to another. Never use a cache key consisting solely of `/me` and return the same data to every caller.

Headers like `Cache-Control: private` or `no-store` play distinct roles in response caching policies. Statelessness does not by itself make a response safe to cache publicly.

## 8. Retries and Idempotency: Operation History Still Matters

Suppose a client sends an order-creation request with complete URI, body, and credentials. The server creates the order successfully, but the response is lost. That request may have complete context, yet the client still does not know the outcome.

```text
Client sends POST
    → Server saves order
    → Response lost
    → Client times out
```

**Statelessness does not guarantee an operation occurs only once.**

Resending a POST without a suitable mechanism can create duplicate orders. For APIs supporting idempotency, the request can attach a key for the same business intent:

```http
POST /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-a8c3

{
  "draftId": "draft-73"
}
```

The server may persist a deduplication record linking the key to the request payload and outcome. This is operation-processing state and business-integrity data; storing it does not have to be forbidden to achieve statelessness.

The request still explicitly specifies target, intent, and key. The server does not have to remember an implicit client selection step to understand that POST.

A deduplication contract also needs to define:

- Key scoping by caller or tenant and operation.
- Behavior when the same key is sent with a different body.
- Handling concurrent requests sharing the same key.
- Record retention duration and behavior after expiration.
- Coordination between recording the key and business state changes to avoid duplicates when a process fails.

Generating a new key on every retry usually fails to represent the same intent in this mechanism. Conversely, reusing a key from a previous purchase for a new purchase can also produce wrong results.

Keeping deduplication state illustrates why statelessness should not be misunderstood as "the server may never remember anything." What must be eliminated is hidden conversational context, not data ensuring correctness.

## 9. Java/Spring Implementation: Explicit Requests, Controllers Hold No Selections

The snippet below illustrates an order-reading endpoint. Assume the application configures security so only authenticated users may call the endpoint, and the principal is built from the request's own credentials.

```java
import java.security.Principal;
import java.util.Optional;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQuery orderQuery;

    public OrderController(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }

    @GetMapping(value = "/{orderId}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> getOrder(
            @PathVariable("orderId") String orderId,
            Principal principal) {

        OrderView order = orderQuery
                .findVisibleTo(principal.getName(), orderId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Order not found"));

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(order);
    }

    public record OrderView(String id, String status) {
    }

    public interface OrderQuery {
        Optional<OrderView> findVisibleTo(String subject, String orderId);
    }
}
```

This is an illustrative snippet in a Spring application, not a standalone runnable project. You must supply a bean implementing `OrderQuery`, JSON configuration, error handling, and appropriate authentication configuration.

Notable design points:

- `orderId` is taken from the request's URI.
- Caller identity comes from the verified principal, not an arbitrary `userId` in the body.
- `findVisibleTo` must perform proper authorization checks when querying the resource.
- In this illustrative contract, either a non-existent order or one not exposed to the caller may return 404.
- The controller has no `selectedOrderId` and reads no HTTP session to find out which order is selected.
- The externally exposed DTO is separated from the storage model.

This controller code alone does not prove the entire application is stateless. One must check whether the security chain restores an HTTP session, whether services rely on hidden conversational context, and whether other endpoints follow the same principles.

### 9.1. Do Not Use Controller Fields to Store Per-Client Data

A shared controller with a mutable per-request field creates risk:

```java
// Example to avoid in a shared controller:
private String selectedOrderId;
```

If one request assigns the ID and a later request reads it, data can mix across users. This breaks request independence, causes concurrency bugs, and leaks data.

Conversely, a `final` field holding a reference to a thread-safe service is not a client conversational session.

Data serving a single request belongs in parameters, local variables, or a properly scoped request context. Business resources needing longer lifetimes are persisted under explicit identifiers in the appropriate layer.

### 9.2. Disabling Session Creation Is Worth Checking, Not the Whole Solution

With Spring Security, choose a session management strategy matching the API's authentication mechanism and verify actual behavior. Simply removing `HttpSession` parameters from controllers is not enough to conclude session dependence is gone.

Nor should the absence of `Set-Cookie` in responses be taken as sole proof:

- The server might be using an earlier cookie.
- A session might live in another component.
- A service might keep per-user context in its own store.
- Conversely, a cookie might not be used to load a conversational session.

Trace the data flow: what the request supplies, what the server looks up, and whether that looked-up data plays a business role or a conversational role.

## 10. Practical Benefits and Limitations

### 10.1. More Flexible Request Distribution

When there is no need to restore a conversational session on a specific instance, a load balancer can route requests to other instances with matching capabilities.

Common benefits:

- Reduces need for sticky sessions caused by conversational state.
- Simplifies replacing instances during deployments or process failures.
- Reduces session synchronization work across machines.
- Makes requests easier to reproduce given valid credentials and needed data.

Instances still need access to the right data stores, configuration, verification keys, and dependencies. Statelessness does not automatically make databases or authentication services highly available.

### 10.2. Clearer Messages, Easier Observability

A request that explicitly specifies resource, caller, and conditions simplifies behavior analysis. When failures occur, operations teams can see which action was requested with less need to reconstruct conversation history.

However, full credentials or sensitive data must not be logged for replayability. Trace IDs only assist tracing; they do not prove identity or authorization.

### 10.3. Repeated Costs and Trade-offs

Each request may need to carry credentials plus metadata, be re-verified, and undergo authorization checks. Oversized tokens increase bandwidth; frequent remote verification calls add latency and dependencies.

Design token sizes, safe caching policies, and reasonable lifetimes carefully. Turning an HTTP session into a JWT holding an entire profile, cart, and UI selections can make data stale quickly, raise exposure risks, and complicate revocation.

Statelessness also does not solve:

| Issue | Mechanism Still Needed |
| --- | --- |
| Two users updating a resource simultaneously | Version preconditions, locking, or proper concurrency control |
| Timeout after an operation completed | Outcome lookup, idempotency, and retry policies |
| Stale replica data | Consistency guarantees and read policies |
| User accessing another user's order | Resource-level authorization |
| External dependency outage | Timeouts, load shedding, recovery, or asynchronous processing |
| Multi-service operations | Coordination mechanisms and data consistency guarantees |

A stateful API can be a deliberate choice in a specific context. When describing it, state the session dependency and its trade-offs clearly rather than calling every HTTP API stateless REST by default.

## 11. Verifying Contract and Behavior

API documentation should describe the data each operation requires: resource identifiers, security requirements, conditional headers, bodies, and responses. OpenAPI helps express much of this contract, though it cannot detect every session dependency hidden in implementation.

A useful test-case checklist:

| Scenario | What to Observe |
| --- | --- |
| Reading an order directly with a valid request without calling a selection screen first | Handled via URI and credentials without requiring implicit selection setup |
| Sending the same request to another instance with identical data and config | Does not fail merely due to missing local conversational session |
| Two tabs operating on two different orders | Target of one operation is not overwritten by the other tab's selection |
| Sending an unauthenticated request to a protected resource | Rejected per contract; if returning 401, includes appropriate challenge |
| Another user reading an order outside their permissions | Rejected per policy without leaking data |
| Submitting an unauthorized tenant | Cannot change data scope merely via client input |
| Updating based on an old version | Handled as conflict per contract, e.g., 412 with If-Match |
| Resending a write operation with the same deduplication key | Preserves idempotency guarantee within published scope |
| Using an expired or out-of-scope cursor | Clear response per contract without silently falling back to a "remembered page" |

Instance-switching tests only prove part of the picture. If two instances both read a shared session store for `selectedOrderId`, they can still run even though the interaction is not stateless.

## 12. Process for Refactoring a Session-Dependent Endpoint

Suppose an endpoint cancels "the currently selected order." It can be improved in sequence:

1. **List the data currently pulled from the session.** For example: selected order, tenant, version read, and cancellation reason.
2. **Classify each piece of data.** Identity comes from authentication; target order is a resource identifier; version is an update precondition; reason is business data.
3. **Move needed context into the request contract.** Choose appropriate URI, method, headers, and body.
4. **Persist long-lived data as business resources when needed.** For example, drafts with clear identifiers and permissions.
5. **Re-verify permissions and business conditions.** Do not shift blind trust from the session to self-reported client fields.
6. **Remove reads of the old conversational selection.** Avoid keeping a hidden fallback branch that keeps the endpoint session-dependent.
7. **Test multi-tab, multi-instance, and retry scenarios.** Also verify old clients migrate under a compatibility plan.

Changing contracts can impact active clients. Statelessness is a design goal, not an excuse to silently break published behavior.

## 13. Self-Check Exercises

### Questions

1. The server stores orders in PostgreSQL. Can we conclude the API is not stateless?
2. The API uses JWT, yet the cancel endpoint pulls `selectedOrderId` from a Redis session. What is missing from the request?
3. An opaque token requires remote verification. Is this fact alone enough to conclude the API depends on a conversation?
4. A client calls `GET /me` with a valid access token. Why can a URI without an ID still carry sufficient context?
5. A pagination cursor references a time-limited snapshot on the server. Is it mandatory to transfer the entire snapshot to the client?
6. A well-contextualized POST times out. Why should it not be retried by default as a fresh creation intent?
7. Two instances share an HTTP session store so requests succeed on either instance. Does that prove REST statelessness?
8. A controller has no mutable fields, yet the service reads "selected tenant" from a session. Where must statelessness be checked?

### Suggested Answers

1. No. Order data is resource state; one must examine whether interactions rely on an implicit conversation.
2. The request fails to specify the target order. A JWT authenticates the caller but does not replace identifying the resource to act upon.
3. No. Distinguish verifying identity and permissions from restoring conversational choices to understand the operation.
4. The contract can define a resource relative to the verified identity within the request itself.
5. No. A snapshot resource can be referenced by an explicit identifier, paired with appropriate permission, expiration, and consistency policies.
6. The server may have already created the resource even though the response was lost. Check the outcome or retry under an idempotency contract.
7. Not yet. Instance failover does not eliminate dependence on a shared session.
8. Inspect the full processing path and contract, including security, controller, services, and related context stores.

When reviewing an endpoint, identify the resource, operation intent, identity, and preconditions provided by the request. Then note what data the server must read to execute it. If the server must restore "what the client just chose" to understand the request, that is where the contract needs clarification.
