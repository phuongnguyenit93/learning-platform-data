# GET, PUT, DELETE, and the Scope of Method-Semantics Guarantees

An application sends **PUT /v1/profiles/u-17** to update a display name. The server writes the data successfully, but the connection drops before the client receives the response. The client retries the same request. If the API is designed with proper PUT semantics, retrying does not create an additional independent business update. However, the second response **may differ** from the first; logs may record another event; and if a competing update arrived from someone else, the result still needs careful inspection.

With **GET**, retrying is usually simpler because the requested operation is read-only. With **DELETE**, retrying can also be safe in terms of *intended effect* even if the first call returns 204 and the next returns 404. Yet if DELETE accidentally creates a **new refund request on every call**, or PUT sends payment notifications multiple times, the HTTP method code cannot fix that bug on its own.

This lesson belongs to the **Idempotency and Retries** chapter of the **INTEGRATION_API_REST** module. Learners will distinguish **safe**, **idempotent**, **cacheable**, and **exactly-once**, understand the scope of guarantees under HTTP Semantics (RFC 9110), practice designing REST APIs with Java/Spring, and test scenarios involving timeouts, retries, update conflicts, and external side effects.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain HTTP method **idempotency** in terms of *intended effect* on the server, rather than verbatim response comparison or request count reaching the server.
2. Distinguish **GET (safe + idempotent)**, **PUT (idempotent but not safe)**, and **DELETE (idempotent but not safe)**; recognize what is **not guaranteed**.
3. Design GET without mutating business state, PUT to set resource state, and DELETE to remove resource associations with predictable retry behavior.
4. Analyze undetermined outcomes when networks fail, gateways return 504, or clients time out after server commit.
5. Combine **ETag**, **If-Match**, **412/428** statuses, versioning, and atomic conditional updates to prevent lost updates across concurrent clients.
6. Control side effects across email, queues, ERPs, and payment gateways using deduplication/outbox/idempotency keys when needed.
7. Build bounded retry strategies with backoff, jitter, deadlines, observability, and end-to-end testing in Spring.

## 2. What Exactly Does Idempotent Semantics Mean?

According to **RFC 9110, §9.2.2**, a request method is **idempotent** when the **intended effect** on the server of multiple **identical** requests is the same as that of a single request. Standardized idempotent HTTP methods include **PUT, DELETE**, and all **safe** methods (such as GET, HEAD, OPTIONS, TRACE).

There are three key phrases to remember:

- **Identical request:** comparing multiple executions of a request with the same method, target resource, and data/condition intent. Changing payload, target URI, or preconditions can change the problem.
- **Intended effect:** the state or action requested by the client under the contract. Not all log bytes, received request counts, latencies, or internal observability tasks have to match.
- **On the server:** the question is whether repeated execution produces additional requested business effects. HTTP does not guarantee that an entire distributed system processes things exactly once.

An intuitive formula for a value-setting operation:

\[
f(f(S)) = f(S)
\]

Where \(S\) is the resource state and \(f\) is the requested operation. If \(f\) is "set profile display name to *An*", running it a second time with the same data does not change the name again. If \(f\) is "increment usage count by 1", running it twice produces a different effect from running it once.

**This models intent within a controlled state**, not a promise that all system state, clocks, logs, and response bytes remain immutable. The RFC allows servers to log each request, retain revision history, or perform certain side effects even when the method is defined as idempotent.

### 2.1. Safe, Idempotent, and Cacheable Are Not Synonymous

| Property | Question to Answer | Example |
|---|---|---|
| **Safe** | Is the client requesting any change to origin-managed state? | GET fetches a product; server may write an access log |
| **Idempotent** | Does repeating the **same request** have the same intended effect as sending it once? | PUT replaces profile; DELETE removes item |
| **Cacheable** | Can a response be stored and reused under HTTP caching? | GET catalog with appropriate Cache-Control |
| **Retryable in a given context** | Can the client resend **now** without exceeding risk, deadline, or business invariants? | GET with bounded retry; PUT with preconditions needing reconciliation |
| **Exactly-once** | Is the full effect genuinely executed once across multiple systems? | An HTTP method by itself **does not** provide this guarantee |

**Safe ⇒ idempotent** by HTTP method definition, but **idempotent ⇏ safe**. GET is safe/idempotent, whereas PUT and DELETE are idempotent yet intentionally mutate state.

### 2.2. Method Semantics Table

| Method | Safe | Idempotent | Request Content | Things to Watch |
|---|---|---|---|---|
| **GET** | Yes | Yes | No general semantics defined for GET body | Retrieves representation; do not use for business mutations |
| **HEAD** | Yes | Yes | No general semantics | Same as GET without response content |
| **PUT** | No | Yes | Representation requesting creation/replacement of target resource state | Keep intended effect stable when resending the same representation |
| **DELETE** | No | Yes | No general semantics defined for DELETE body | Removes target resource association; soft or physical delete per server |
| **POST** | No | **Not by default** | Processes representation per target resource semantics | Needs an explicit idempotency contract if retries are desired |
| **PATCH** | No | **Not by default** | Set of changes per chosen patch document | Specific operations can be designed idempotently, never assume by default |

Do not infer "idempotent method ⇒ identical responses every time", "safe method ⇒ zero logs or metrics change", or "GET ⇒ cached by every cache". Those statements conflate distinct layers of guarantees.

### 2.3. Why Does HTTP Define Idempotency?

Networks drop mid-flight. A client may **send a complete request yet never receive a response**, leaving it unsure whether the origin executed it. With an idempotent method, repeating the **same intent** is designed not to duplicate the intended effect, giving the client a basis to consider **retrying after a communication error**.

However, automatic retry eligibility does not mean retrying every error. Clients must decide based on deadlines, attempt limits, HTTP status codes, backend health, conflict likelihood, and external side effects.

## 3. GET: Safe and Idempotent, Yet Not Promising Identical Data

**GET** requests transfer of the current representation of the target resource. It is **safe**: under HTTP semantics, the client requests no change to application state managed by the origin.

~~~http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

First response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-v7"
Cache-Control: public, max-age=30

{"id":"p-42","price":1200000,"stock":12}
~~~

One second later, an administrator updates the price or another customer buys stock. The next GET may return a **different price/stock/ETag**. This **does not violate GET's idempotency**: the two GET requests themselves did not actively mutate business data just by being sent.

### 3.1. What Can Change Across Repeated GETs?

- **Response body:** data may have been updated by another actor.
- **HTTP status:** if the resource was deleted in between, the first GET returns 200 and the next returns 404.
- **Headers:** ETag, Date, Cache-Control, Age, trace IDs, and other metadata can vary.
- **Logs/metrics:** the origin and gateway may record additional access logs, latencies, request counts, or auxiliary internal effects.

What should not change is **business state triggered by the read intent itself**, such as deducting inventory, transitioning order state, or charging money.

### 3.2. Anti-Pattern: Using GET for Write Actions

Avoid:

~~~http
GET /v1/orders/o-918/cancel HTTP/1.1
GET /v1/wallets/w-7/withdraw?amount=100000 HTTP/1.1
GET /v1/emails/send-confirmation?orderId=o-918 HTTP/1.1
~~~

Problems:

1. Browsers, crawlers, link previews, prefetchers, and proxies can invoke GET without active user confirmation.
2. Because GET is safe, those components may automatically or repeatedly issue the request per their own policies.
3. Caches may serve a stored response without the origin ever seeing a new request, making "writes via GET" unpredictable.
4. Repeated GET attempts can duplicate payments, cancellations, or emails, breaking safe semantics.

Model actions as **resources/processes** and use appropriate methods: POST to create a cancellation request, PUT to set the state of an identified resource when the contract permits, or DELETE to remove a target resource. Verb-style URI naming does not determine semantics; the **method + resource contract** is what matters.

### 3.3. Logging, Analytics, and View Counters

The RFC does not forbid GET from modifying any byte on the server. Servers can write audit access logs, metrics, or statistics. However, if counting a view is a **billable/rewarded business event or triggers an authoritative action beyond reading**, be careful: a crawler or GET retry can inflate those numbers unexpectedly.

Side effects like logs must be separated from business invariants. If the real requirement is **recording a business-significant view**, consider using POST to create an event with event-ID idempotency rather than expecting a GET to be invoked exactly once.

### 3.4. GET, Caching, and Conditional GET

GET has the strongest cacheability in HTTP, though **cacheable** still depends on Cache-Control, status, Vary, authorization, and RFC 9111 rules. A GET response can return 304 Not Modified when the client sends:

~~~http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-v7"
~~~

If the selected representation matches the validator, the server may respond:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-v7"
Cache-Control: public, max-age=30

~~~

**304 carries no response content** and does not break GET idempotency. Clients/caches must already hold a matching stored representation to use 304. If GET contains personal data, caching must respect access control; **GET being safe does not mean public caching is safe**.

## 4. PUT: Setting Target Resource State with a Representation

**PUT** requests creating or replacing the state of the **target resource** with the state defined by the request representation, subject to server contract and constraints.

~~~http
PUT /v1/profiles/u-17 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "displayName": "An",
  "preferredLocale": "vi"
}
~~~

If the server accepts the representation as a state replacement for the profile, sending the **same PUT** twice aims to bring the resource to the same value. That is why PUT is specified by HTTP as **idempotent**, even though auxiliary logs, responses, and metadata may differ.

### 4.1. PUT Sets State; It Does Not Increment by Default

Poor design:

~~~http
PUT /v1/counters/c-1 HTTP/1.1
Content-Type: application/json

{"incrementBy":1}
~~~

If the server interprets this request as **increment counter by 1 each time**, calling it twice adds 2: this is **action semantics** incompatible with idempotent PUT intent.

Alternative design:

~~~http
PUT /v1/counters/c-1 HTTP/1.1
Content-Type: application/json

{"value":42}
~~~

If the contract is **set counter to 42**, repeating the same request converges on the same state. For relative updates or "increment by one" actions, use POST against a command/event resource with its own ID and deduplication.

### 4.2. PUT to Create vs. PUT to Update

If the target resource **does not yet exist** and the server allows PUT to create a resource at that URI, success may return **201 Created**. If the resource already exists and is replaced, the success response may be **200 OK** or **204 No Content** per contract.

~~~http
PUT /v1/preferences/u-17 HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/preferences/u-17
~~~

The next submission of the **same PUT** can return:

~~~http
HTTP/1.1 204 No Content
~~~

**201 followed by 204 does not violate idempotency.** The idempotency definition governs the intended effect, not requiring identical status codes or response bodies on every call.

### 4.3. Full Payload or Partial Update?

A well-designed PUT must specify **which representation properties are replaced**. If the contract defines required attributes, the server must validate them; do not silently turn missing fields into "keep the old value" without a documented rule.

Example:

~~~json
{
  "displayName": "An",
  "preferredLocale": "vi",
  "marketingConsent": false
}
~~~

When a client resends verbatim, both sides must be clear on how omitted attributes behave. If you only want to edit part of a resource, **PATCH** usually expresses intent better, though PATCH **is not idempotent by default**. A PATCH meaning "set theme to dark" can be idempotent; one meaning "add 10 to total" is not.

You do not need to expose every internal server field as a public PUT field. Server-assigned IDs, audit timestamps, versions, and security ownership can be managed separately and documented as immutable to clients.

### 4.4. Versions and Timestamps May Change on Retry

Servers may log each PUT or maintain revision history. Yet for frequently updated resources, consider avoiding **pointlessly bumping versions or emitting new business events** when the payload has not actually changed. If every retry triggers an email, invokes billing, or emits "profile-updated" with independent downstream consequences, the system can lose **business-level idempotency**, even though the final profile name remains "An".

A good pattern is checking state/version, distinguishing a **no-op** from an actual state change, emitting events only on valid transitions, or protecting consumers with deduplication. Never use the PUT method name to excuse uncontrolled repeated external effects.

## 5. DELETE: Same Resource-Removal Intent, Potentially Different Responses

**DELETE** requests that the origin **remove the association between the target resource and its current functionality**. HTTP does not require physically deleting a database row. The server may use soft deletes, tombstones, deactivation, or asynchronous deletion, provided the contract for the target resource and post-operation state is clear.

~~~http
DELETE /v1/carts/cart-42/items/item-7 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

If removal succeeds, the server may return:

~~~http
HTTP/1.1 204 No Content
~~~

After a lost response, the client resends the exact DELETE. `item-7` is no longer in the cart collection. The server may return **404 Not Found**, **410 Gone** if it has sufficient information and chooses to disclose it, or **204 No Content** if the contract treats "already absent" as success. Any of these choices can **all be compatible with idempotency**, as long as the intended effect remains that the item is no longer linked in the cart.

### 5.1. 204 and 404 Do Not Prove DELETE Is Non-Idempotent

| Attempt | Resource State Before Handling | Example Response | Intended Effect After Operation |
|---|---|---|---|
| Call 1 | Item exists in cart | 204 | Item no longer in cart |
| Call 2 | Item already absent | 404 | Item still not in cart |
| Call 3 | Item still absent | 404 | Item still not in cart |

Because the **target state after repeated submissions is equivalent**, differing responses do not strip the method of idempotency. You do not have to force every second DELETE to return 204 just to "satisfy idempotency".

### 5.2. Should DELETE Return 200, 202, or 204?

Under HTTP semantics:

- **204 No Content:** the deletion effect has been applied; no response content is needed.
- **200 OK:** the deletion effect has been applied, returning a representation describing status/result.
- **202 Accepted:** the deletion request has been accepted, but processing is not yet complete.

Asynchronous deletion example:

~~~http
DELETE /v1/exports/ex-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 202 Accepted
Location: /v1/deletion-jobs/dj-42
Content-Type: application/json

{"jobId":"dj-42","status":"QUEUED"}
~~~

To preserve an idempotent effect, retrying the same DELETE must not **spawn endless independent deletion jobs** causing duplicate effects. You can use a deterministic job ID per resource/operation or durable deduplication. A GET on the job resource lets the client observe progress; **202 does not guarantee the job has finished**.

### 5.3. DELETE Can Soft-Delete and Remain Idempotent

An application stores:

~~~text
document_id = doc-42
deleted = false
~~~

DELETE sets **deleted=true**. On a second call, seeing it already deleted, it becomes a no-op. If the system keeps a tombstone and policy prevents automatic restoration, the public state remains "non-existent". However, if every DELETE automatically cancels yet another resource or increments a business-significant "processed count", the API can trigger improper side effects.

**Soft delete** also does not excuse ignoring retention, audit, authorization, data protection, and recovery workflows. HTTP specifies method semantics, not storage engine behavior.

### 5.4. DELETE Bodies Have No General HTTP Semantics

Do not rely on a body such as:

~~~http
DELETE /v1/documents HTTP/1.1
Content-Type: application/json

{"ids":["doc-1","doc-2"]}
~~~

to specify **which resources to delete** in an interoperable API. Per RFC 9110, DELETE request content has no generally defined semantics and may not be handled consistently by intermediaries. Use an **explicit target URI** for one resource, or model **POST /v1/deletion-jobs** accepting an ID list and returning a job URI, with an idempotency key when needed.

### 5.5. What If DELETE Affects Related Data?

Deleting a resource may trigger cascade deletes, search-index events, attachment cleanup, notifications, and quota updates. The team must tabulate the **intended effects** across the business domain:

| Effect | When DELETE Is Repeated | How to Protect |
|---|---|---|
| Remove resource from collection | No further state change after the first call | Set stable deleted state / tombstone |
| Remove search-index document | Deleting the same ID again is harmless | Consumer handles removal idempotently |
| Emit `DocumentDeleted` event | Avoid emitting a new business event per retry when no transition occurred | Transactional outbox; event ID |
| Send deletion notification email | Do not send multiple emails for one logical delete if business disapproves | Unique notification job per deletion ID |
| Call payment service to issue refund | Never issue duplicate refunds | Payment/compensation operation ID + PSP idempotency and reconciliation |

The last point is crucial: **DELETE on an order resource must not implicitly mean refund once**. A refund is a distinct business workflow; model it with its own state, transaction ID, and cross-service idempotency.

## 6. Scope of Guarantees: Method Semantics Do Not Mean "Exactly Once"

An HTTP request traverses multiple layers:

~~~mermaid
flowchart LR
    C["Client"] --> G["CDN / API Gateway"]
    G --> A["Spring REST API"]
    A --> D[("Database")]
    A --> Q[("Outbox / Queue")]
    Q --> W["Worker"]
    W --> P["ERP / PSP / Email"]
    G -.->|"Timeout / reset / retry"| C
~~~

**Method idempotency** is a semantic contract for requests from a client to a target resource. It does not by itself promise:

1. The request passes through the gateway only once.
2. The controller is invoked only once.
3. The database transaction starts only once.
4. The queue holds only one event.
5. Email/PSP/ERP never receives duplicate messages.
6. Responses across all attempts are byte-for-byte identical.
7. No competing updates occur from other clients.
8. The client always knows whether the effect ran when the network fails.

### 6.1. Distinguishing At-Most-Once, At-Least-Once, and Idempotency

| Concept | Meaning in a Processing Flow | Practical Implication |
|---|---|---|
| **At-most-once attempt** | Do not intentionally resend once outcome is uncertain | May drop work if the request never reached the server |
| **At-least-once delivery/retry** | Keep resending until an outcome is received | Duplicates can arrive; requires idempotency/dedupe |
| **Idempotent effect** | Repeatedly executing the same intent produces the same intended state as once | Safe in effect even with multiple attempts |
| **Exactly-once end-to-end** | Neither lost nor duplicated across all boundaries | Very difficult; requires specific protocols, durable state, transactions, and reconciliation |

In most practical REST APIs, the useful target is **at-least-once retry with idempotent business effects and lookup/reconciliation capabilities**. Never claim "exactly once" solely because an endpoint uses PUT/DELETE or accepts an Idempotency-Key header.

### 6.2. "Same Request" While Another Actor Modifies State

Consider:

~~~text
T1: Client A PUT /preferences/u-17  {"theme":"dark"}
T2: Client B PUT /preferences/u-17  {"theme":"light"}
T3: Client A retries old PUT        {"theme":"dark"}
~~~

A's PUT **remains an idempotent method when evaluating repeated identical intent**, yet the retry at T3 may **overwrite B's change**. That is a **lost update/race**, not a counterexample to the definition of idempotency.

If a client needs assurance against overwriting others' updates, add **preconditions/versioning** such as ETag/If-Match rather than relying solely on PUT's idempotency.

### 6.3. Intended Side Effects and External Systems

An API might set an order's status to **CANCELLED** via PUT and then trigger a refund. If each retry creates a new payment transaction, the order status remains CANCELLED while the **financial effect is non-idempotent**. In that case, the API's business contract is unsafe to retry.

The design must clarify:

- Which state is the client-requested **resource state**?
- Which effects **must occur once in business terms** (e.g., one refund per cancellation)?
- Which effects **can be safely repeated** (e.g., deleting the same search index ID again)?
- When a dependency times out, **how do we know if it already executed the effect**?
- Who is responsible for **reconciling** ambiguous states?

HTTP method idempotency is a **starting point** for design, not a substitute for data synchronization and distributed transaction mechanisms.

## 7. Retrying on Timeout: A Lost Response Does Not Prove Failure

A typical scenario:

~~~mermaid
sequenceDiagram
    autonumber
    actor C as REST Client
    participant G as Gateway
    participant A as Spring API
    participant D as Database
    C->>G: PUT /profiles/u-17 + representation R
    G->>A: PUT /profiles/u-17 + R
    A->>D: Commit state R
    D-->>A: Commit succeeded
    Note over G,A: Connection reset before response reaches client
    G--xC: No response / timeout
    C->>G: Retry same PUT and R
    G->>A: PUT /profiles/u-17 + R
    A->>D: Check / set state R
    A-->>C: Appropriate result after retry
~~~

The client does not know whether the first attempt executed. **Retrying an idempotent method can be a safer option** than retrying a POST with no deduplication mechanism. Even with PUT, however, pay attention to preconditions, concurrent updates by other actors, deadlines, and unwanted side effects.

### 7.1. What Do HTTP 502, 503, and 504 Mean?

| Situation | Observable Signal | What Cannot Be Concluded |
|---|---|---|
| Gateway received an invalid response from upstream | **502 Bad Gateway** | Cannot assume origin did not execute the business logic |
| Service temporarily unable to handle requests | **503 Service Unavailable**, possibly with Retry-After | Cannot assume the prior request did not commit |
| Gateway timed out waiting for upstream | **504 Gateway Timeout** | Cannot assume PUT/DELETE/POST failed |
| Client/key exceeded quota | **429 Too Many Requests** | Not a signal that immediate retries are healthy |
| Client did not send full request within allowed window | **408 Request Timeout** in appropriate contexts | Do not conflate with all gateway timeouts |
| DNS/TLS/connection reset on client | **Possibly no HTTP status** | Not an HTTP 500 if no response was received |

A 5xx code describes an **error condition at the hop returning the response**, not a transaction status record. Write operations require identifying ambiguous outcomes via **resource ID, request ID, or idempotency key**.

### 7.2. What Does RFC 9110 Say About Automatic Retries?

HTTP Semantics explains that a client **may** retry a request with an idempotent method when encountering a **communication failure prior to reading the response**. Proxies **should not** automatically retry non-idempotent methods; clients should not automatically retry non-idempotent requests without evidence/contracts ensuring safety.

This is not a mandate to "retry all GET/PUT/DELETE whenever 500/502/503/504 appears". Any received response, rate limits, Retry-After, changing preconditions, and the client's overall budget still govern whether retrying makes sense.

### 7.3. A Retry Policy Is an Operational Contract

A controlled retry policy typically defines:

- **Classification:** operation type, HTTP status, transport error, and ambiguous business outcomes.
- **Exponential backoff + jitter:** reduces synchronized retry spikes when many clients fail together.
- **Max attempts:** maximum retry count, accounting for automatic SDK/gateway retries where possible.
- **Overall deadline:** total allowed duration for the entire journey, not just per-call timeouts.
- **Retry budget:** caps extra load generated by retries, especially when upstream is overloaded.
- **Retry-After:** honors server hints if present and within the deadline.
- **Circuit breaker / load shedding:** reduces pressure on a failing service instead of holding requests indefinitely.
- **Observability:** distinguishes request attempts from **logical operations** and tracks duplicate suppression.

If a request is automatically retried at the **client, gateway, and internal service** layers, total attempts can multiply rapidly. Suppose each of three layers permits up to three calls including the initial one; in the worst case, downstream can receive up to \(3 \times 3 \times 3 = 27\) attempts for one logical operation. This is an illustrative upper bound, not a claim that every system always generates 27 requests.

### 7.4. Example Backoff with Jitter

~~~text
Initial call: timeout or classified retryable error
Retry 1: wait ~100–300 ms (jitter)
Retry 2: wait ~300–700 ms
Retry 3: send only if overall deadline and retry budget remain
Deadline exceeded: return unknown status or resource lookup guidance
~~~

Numbers are illustrative and must be tuned to actual latency/SLOs. **Never retry infinitely**, and never arbitrarily inflate timeouts to mask a stalled dependency.

### 7.5. Do Not Automatically Retry 409/412 Like Network Errors

**409 Conflict** usually signals a business-state conflict. **412 Precondition Failed** indicates an If-Match/If-Unmodified-Since precondition no longer holds. Retrying the **exact same unchanged request** rarely resolves the conflict; the client must read the current state and decide whether to merge, revise, or prompt the user.

Never blindly swap an old ETag for the new ETag and resend the same payload without checking whether that **overwrites someone else's work**.

## 8. ETag and If-Match: Protecting PUT/DELETE Under Concurrent Updates

**Idempotency** answers: "Does repeating the same intent duplicate the intended effect?". **Optimistic concurrency control** answers a different question: "Is the client writing against the **resource version** it actually read?". In multi-editor REST APIs, you need to understand both.

### 8.1. Lost Update Scenario

~~~text
10:00:00  A GET /profiles/u-17 -> version 7, displayName=An
10:00:01  B GET /profiles/u-17 -> version 7, displayName=An
10:00:02  B PUT -> version 8, displayName=An Nguyen
10:00:03  A PUT full stale copy -> displayName=An
~~~

If the server accepts A's PUT without checking version, B's change is overwritten. **Both PUT requests can be idempotent** when considered individually, yet the system still loses an update.

### 8.2. GET with ETag, PUT with If-Match

Client fetches representation and strong ETag:

~~~http
GET /v1/profiles/u-17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"
Cache-Control: no-store

{
  "id": "u-17",
  "displayName": "An",
  "preferredLocale": "vi"
}
~~~

After the user edits, client sends:

~~~http
PUT /v1/profiles/u-17 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v7"
Authorization: Bearer <access-token>

{
  "displayName": "An Nguyen",
  "preferredLocale": "vi"
}
~~~

**If-Match** instructs the server to apply the change only if the current representation satisfies **strong comparison** against the sent entity tag (aside from special conditions defined by the standard). When satisfied, it may respond:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
~~~

**Important specification note:** RFC 9110 allows sending a validator like ETag in a successful PUT response only when the request representation is stored **without transformation**, and the validator represents that new representation. In this example, GET includes a server-added `id` field, so the PUT response **omits ETag**; the client can re-GET to obtain the new representation's ETag. Never assume you can always return a validator on PUT when the server transforms or normalizes the representation.

If another writer already moved the resource to version 8 while the client sent `"profile-v7"`, the server typically returns:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/version-conflict",
  "title": "Resource version has changed",
  "status": 412,
  "code": "VERSION_CONFLICT",
  "detail": "Reload the resource before attempting an update."
}
~~~

The client must fetch the current representation, determine whether changes need merging, and only then submit a new update.

### 8.3. Replaying a PUT with If-Match Can Return 412

A subtle distinction:

~~~text
Call 1: PUT + If-Match:"profile-v7" -> server updates to v8
        204 response is lost on the network.
Call 2: Retry PUT + If-Match:"profile-v7"
        Condition no longer holds; typically receives 412.
~~~

This **does not mean PUT is non-idempotent**. The precondition prevents overwriting after the resource changed, and the client's state needs **reconciliation**. Receiving 412 after a timeout could mean the first attempt succeeded, or that someone else modified the resource. **412 alone does not distinguish the two causes.**

Useful rules:

1. Re-fetch the resource via GET if permitted.
2. Compare against the desired state and read the new version.
3. If the state already matches, the logical operation may have completed, though **do not assume secondary side effects succeeded** without reconciliation.
4. If the state differs, run conflict resolution; never "drop If-Match for convenience".

RFC 9110 permits returning **2xx in certain cases when the server verifies the requested change has already been applied**, though strict conditions apply. Do not write clients assuming they will always receive the same 204 on a retry with a stale precondition.

### 8.4. When to Return 428 Precondition Required?

If the API mandates conditional updates on all writes to prevent lost updates:

~~~http
PUT /v1/profiles/u-17 HTTP/1.1
Content-Type: application/json

{"displayName":"An Nguyen","preferredLocale":"vi"}
~~~

the server can return **428 Precondition Required** when the required conditional header is missing per policy. By contrast, **412** states that a precondition **was supplied but failed**. **409 Conflict** handles business conflicts not necessarily tied to HTTP preconditions.

Do not confuse these codes with **429 Too Many Requests** or transient retryable errors. Never automatically retry a 428 request by guessing an ETag.

### 8.5. If-Match for DELETE

To delete a document only if its version is still v4:

~~~http
DELETE /v1/documents/doc-42 HTTP/1.1
Host: api.example.test
If-Match: "document-v4"
Authorization: Bearer <access-token>
~~~

If someone else already updated the document to v5, the server can return **412** without deleting. If the document is already deleted, the status may be **404/410** per contract. When retrying DELETE with a stale precondition, the client must not assume "404 = not deleted"; distinguish non-existence, hidden authorization failures, and ambiguous system states.

### 8.6. Precondition Checks Must Be Bound to the Commit

An anti-pattern:

~~~text
1. SELECT current_version FROM profile WHERE id = ?
2. If version matches, call multiple services and wait.
3. UPDATE profile SET ... WHERE id = ?   (no version check)
~~~

Between steps 1 and 3, another client can commit a write. Checking version in the controller **is insufficient**. Use transactions/optimistic locking or atomic compare-and-update in the data layer, conceptually like:

~~~sql
UPDATE profiles
SET display_name = :display_name,
    preferred_locale = :preferred_locale,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

If zero rows are updated, distinguish between absent resource, unauthorized access, and version mismatch per API policy. **Never return 204 success** if no update was applied when the contract required state replacement.

For conditional DELETE, use a similar atomic delete/mark-deleted operation on ID + version, then emit events through a lossless post-commit mechanism (such as a transactional outbox).

### 8.7. If-None-Match: * and Resource Creation

Beyond If-Match, a client can use **If-None-Match: \*** to request creating a resource **only if no current representation exists** at that URI, per HTTP conditional rules:

~~~http
PUT /v1/user-settings/u-17 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"theme":"dark"}
~~~

If a resource already exists, the precondition fails and the server can return 412. This is a useful way to prevent a creation request from overwriting an existing resource, though it **does not replace** validation and authorization.

## 9. Side Effects, Events, and External Integrations: Where Does Idempotency Live?

A PUT/DELETE may execute "one state transition" in the database while still triggering unwanted side effects when requests repeat or workers redeliver events.

### 9.1. Distinguishing Business Transitions from Request Attempts

Suppose PUT changes an alert configuration:

~~~http
PUT /v1/alerts/a-19 HTTP/1.1
Content-Type: application/json

{"enabled":true}
~~~

Reliable design:

- If the alert is currently disabled, the transaction transitions it to enabled and creates **one `AlertEnabled` event** with a stable ID.
- If the alert is already enabled with the same data, do not emit another independent business transition.
- Request logs may record two attempts; that is a separate observation from a business event.
- If the event passes through a queue, consumers process it idempotently by `eventId`/`transitionId`.

Fragile design:

~~~text
On every PUT enabled=true
  -> send email "Alert was enabled"
  -> create an invoice fee
  -> update external CRM via an "increment" command
~~~

These relative or billable effects can fire multiple times even though the resource stays **enabled=true**. Use operation IDs, downstream idempotency, or split actions into dedicated stateful resources.

### 9.2. Transactional Outbox for Post-Commit Events

One way to mitigate "database committed but forgot to publish event" is writing **resource state + outbox event** in the same transaction:

~~~mermaid
sequenceDiagram
    participant A as Spring API
    participant D as Database
    participant W as Outbox Publisher
    participant Q as Queue
    participant C as Consumer
    A->>D: BEGIN
    A->>D: UPDATE resource with version/transition
    A->>D: INSERT outbox(eventId, resourceId, eventType)
    A->>D: COMMIT
    D-->>A: Commit succeeded
    W->>D: Read unpublished outbox rows
    W->>Q: Publish(eventId)
    Q->>C: Deliver eventId
    C->>C: Dedupe + apply effect
    Note over W,Q: Publish may repeat on retry
~~~

An outbox does not guarantee **exactly-once delivery**: the publisher may resend if an ACK is lost after publishing. Consumers need **idempotent effects** or an inbox/deduplication table. If the effect is transferring money or sending notifications, add target-system idempotency rules and reconciliation.

### 9.3. Idempotency-Key Is a Different Contract

Some APIs define the header:

~~~http
Idempotency-Key: operation-6f0d
~~~

to identify a **logical operation**, especially useful for resource-creating POSTs or financially impactful actions. However, this header **does nothing automatically** unless the server implements:

- Scoped uniqueness (user/tenant/route/operation).
- Payload fingerprinting to catch key reuse with different content.
- States such as **IN_PROGRESS / COMPLETED / FAILED / UNKNOWN** or an equivalent model.
- Durable storage of the key, outcome, and link to the resource/transaction.
- TTL, retention, concurrency handling, and duplicate-request responses.
- Reconciliation with PSP/ERP when upstream times out.

You do not need to require `Idempotency-Key` on every GET: GET is already safe/idempotent by method, and adding the header can unnecessarily complicate cache keys and observability. On PUT/DELETE, a key can still be useful **to preserve business outcomes or guard side effects** in systems needing stronger control than method semantics alone.

### 9.4. Do Not Use "5-Minute Dedupe" and Claim Permanent Guarantees

If a client loses connectivity for 10 minutes and retries while the idempotency key expired after 5 minutes, the server may treat it as a brand-new operation. TTL is part of the **contract**; size it for retry windows, customer flows, transaction durations, and business constraints. Payments typically require **durable business transaction IDs and reconciliation**, not merely a short-lived cache key.

### 9.5. Idempotency Extends to External Systems

| Boundary | Retry Scenario | Mitigation |
|---|---|---|
| **REST API → DB** | Lost response after commit | Versioning/unique constraint/transaction |
| **DB → event bus** | Publisher loses ACK | Transactional outbox + eventId |
| **Event bus → worker** | Event redelivered | Inbox/dedupe + durable processing state |
| **Worker → ERP** | Inventory reservation call times out | Stable reservation ID + query/reconciliation |
| **Worker → PSP** | Refund request times out after funds moved | Payment/refund ID, PSP idempotency, and reconciliation |
| **Worker → email provider** | Missing ACK | Notification ID or status marker; define acceptable duplicate tolerance |

These techniques are **design patterns**, not automatic guarantees if a provider lacks support or deduplication lives only in one instance's RAM.

## 10. Java/Spring: Implementing GET, PUT, and DELETE with Explicit Contracts

**Spring MVC** provides **@GetMapping, @PutMapping, @DeleteMapping** to map HTTP methods. However, the framework **cannot enforce business idempotency on its own**. Controllers must select the right method and delegate to a service enforcing invariants: permission checks, atomic version checks, and preventing duplicate side effects.

The following example illustrates a **profile** API using Java 17, Spring Framework 6, and assumed service interfaces; we avoid putting fake database/authorization logic directly in the controller just to make a snippet look like a complete app.

### 10.1. DTOs and Service Contract

~~~java
import jakarta.validation.constraints.NotBlank;

record ProfileView(
        String id,
        String displayName,
        String preferredLocale,
        long version) {}

record ProfileReplacement(
        @NotBlank String displayName,
        @NotBlank String preferredLocale) {}

interface ProfilesService {
    // Throw appropriate error when absent or unauthorized to read.
    ProfileView getVisible(String id);

    // Enforce authorization + If-Match + atomic version in storage layer.
    void replaceIfCurrent(
            String id, ProfileReplacement replacement, String ifMatch);

    // Delete only the matching target resource/version; do not duplicate side effects.
    void deleteIfCurrent(String id, String ifMatch);
}
~~~

**ProfileReplacement** must represent **all fields the client is allowed to replace** under the contract. Server-managed fields such as ID, owner, and audit metadata must not be modifiable through the request body.

### 10.2. Controller

~~~java
import jakarta.validation.Valid;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/v1/profiles")
class ProfilesController {
    private final ProfilesService service;

    ProfilesController(ProfilesService service) {
        this.service = service;
    }

    @GetMapping(
            value = "/{id}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ProfileView> get(@PathVariable String id) {

        ProfileView current = service.getVisible(id);
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .eTag("\"profile-v" + current.version() + "\"")
                .body(current);
    }

    @PutMapping(
            value = "/{id}",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> replace(
            @PathVariable String id,
            @Valid @RequestBody ProfileReplacement replacement,
            @RequestHeader(
                value = HttpHeaders.IF_MATCH,
                required = false
            ) String ifMatch) {

        requirePrecondition(ifMatch);
        service.replaceIfCurrent(id, replacement, ifMatch);
        return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore())
                .build();
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(
            @PathVariable String id,
            @RequestHeader(
                value = HttpHeaders.IF_MATCH,
                required = false
            ) String ifMatch) {

        requirePrecondition(ifMatch);
        service.deleteIfCurrent(id, ifMatch);
        return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore())
                .build();
    }

    private static void requirePrecondition(String ifMatch) {
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.PRECONDITION_REQUIRED,
                    "If-Match header is required");
        }
    }
}
~~~

In this example:

- **GET** only queries authorized data, returning an ETag for subsequent updates. No profile-mutating business action occurs.
- **PUT** requires the replacement representation for writable fields; **DELETE** requests deleting the target resource.
- Both write methods require **If-Match** to reduce lost updates; if omitted, return **428**.
- The **service** verifies permissions, ETag format, strong comparison, and atomic updates; on mismatch, it returns **412** per contract.
- **no-store** fits personal profiles; the API does not rely on HTTP caching to preserve version state.
- Successful PUT/DELETE responses return **204**; never attach a JSON body to 204.

**Do not simply compare two header strings with `equals`** when implementing the service: If-Match syntax allows multiple entity tags, wildcards, and weak tags; evaluate conditions per HTTP semantics, or explicitly restrict/validate supported header syntax while returning clear errors. Because **ETag** here is version-based, ensure the version changes whenever any protected byte of the representation changes; if representations vary by locale, permissions, or encoding, design the validator accordingly.

**Note:** these snippets show only the API boundary. Running them requires repositories, authentication, authorization, validation/error handlers, test data, and service implementations. Never execute multi-step non-transactional database writes directly in a controller.

### 10.3. How Should the Service Handle No-Ops and Contention?

Pseudo-flow for PUT:

~~~text
1. Authenticate principal, verify WRITE permission on profile ID.
2. Parse and evaluate If-Match via strong comparison.
3. Transaction:
     - Load profile and current version within authorized scope.
     - If precondition fails: 412 (or special response where RFC permits).
     - If representation already matches requested values: optionally no-op.
     - If different: conditional versioned update (CAS).
     - Only on a real transition, write outbox event if needed.
4. Commit, return 204 on success.
~~~

Pseudo-flow for DELETE:

~~~text
1. Authenticate principal, verify DELETE permission.
2. Check whether resource still exists and If-Match is satisfied.
3. Inside transaction, conditional soft/hard delete by version.
4. On a fresh transition to "deleted", write outbox event once.
5. Commit and return 204; retries on absent resource may return 404/410.
~~~

When encountering contention on update, the service should map **404/403/412** according to the approved security contract. Some APIs intentionally return **404 instead of 403** to avoid disclosing resources owned by others; do not let version checks leak the existence of confidential data.

### 10.4. Illustrative Conditional SQL Update Showing Atomicity

~~~sql
UPDATE profiles
   SET display_name = :name,
       preferred_locale = :locale,
       version = version + 1
 WHERE id = :profile_id
   AND tenant_id = :authorized_tenant_id
   AND version = :expected_version
   AND deleted = FALSE;
~~~

If **affected_rows = 1**, this versioned update won inside a database with proper transaction support. If 0, determine whether it was **not found, forbidden, deleted, or version mismatch** per policy; never default to returning 204.

A database **optimistic-lock version** must stay consistent with the ETag returned to clients. If the server builds ETags across multiple tables or locale variants, comparing a single row's version may be insufficient.

### 10.5. Do `@Transactional` and `@Version` Solve Everything Automatically?

**@Transactional** establishes database commit/rollback boundaries, and JPA's **@Version** provides optimistic locking for managed entities. They help, yet they do not automatically:

- Translate optimistic lock exceptions into HTTP **412** matching an If-Match contract.
- Enforce resource authorization in every path.
- Span transactions across a non-transactional PSP/ERP HTTP call.
- Deduplicate queued events or guarantee emails send exactly once.
- Distinguish a lost response from an unexecuted command.

Use them as **part** of the design, then verify external effects and reconciliation paths.

## 11. When to Use POST or PATCH Instead of PUT/DELETE?

To grasp the boundaries of GET/PUT/DELETE, you must recognize cases where those three methods **do not fit**.

### 11.1. Creating Resources at Server-Assigned URIs

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-70

{"cartId":"cart-70"}
~~~

The server selects the new order ID and returns **201 Created + Location**. POST is **not idempotent by default**: if the client retries without server key support or other constraints, two orders may be created. Document the idempotency key, status lookup, and reconciliation capabilities.

If the client is permitted to define the resource URI and the request expresses the **desired state** of that resource, **PUT** may fit better:

~~~http
PUT /v1/user-settings/u-17 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"theme":"dark"}
~~~

### 11.2. Partial Updates with PATCH

~~~http
PATCH /v1/profiles/u-17 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "profile-v7"

{"preferredLocale":"en"}
~~~

A patch that **sets explicit values** can be designed idempotently, yet HTTP **does not specify all PATCH requests as idempotent**. With JSON Patch, operations like **add** at an array index or move may be unsafe to replay without preconditions. Clients must understand the exact **patch format and contract**.

### 11.3. Relative Actions and Command Resources

If an operation **adds points, deducts funds, resends a notification, issues a refund, or increments inventory**, do not place it under GET or disguise it as PUT with an **incrementBy** payload.

You can model an action resource:

~~~http
POST /v1/refund-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: refund-order-918-v1

{
  "orderId": "o-918",
  "amount": 120000,
  "currency": "VND"
}
~~~

The server creates a **refund request** with a durable ID/status and duplicate protection. The client polls **GET /v1/refund-requests/{id}** for the result, even if the initial request timed out.

### 11.4. Method Selection Table by Intent

| Need | Typically Suitable Method | Rationale and Retry Notes |
|---|---|---|
| Read current resource | **GET** | Safe/idempotent; response may vary over time |
| Read metadata without downloading body | **HEAD** | Safe/idempotent; no response content |
| Replace target resource state | **PUT** | Idempotent in intent; watch If-Match and side effects |
| Remove target resource | **DELETE** | Idempotent in intent; handle soft deletes, 404/410, and duplicate events |
| Create resource with server-assigned ID | **POST** | Not idempotent by default; needs a key when retries are risky |
| Partial update via patch document | **PATCH** | Depends on patch semantics; If-Match is often helpful |
| Create refund request, send email | **POST** to action/job resource | Model job state and deduplicate logical operation |

**HATEOAS** can provide link relations to subsequent actions, yet a HAL link alone does not state the method or payload. Clients still need clear relation documentation or affordances to know when to use POST, PUT, or DELETE.

## 12. Retries in Java Clients: Evaluating Method, Deadline, and Response

When using Java `HttpClient`, `RestClient`, or `WebClient`, SDKs may configure retry policies. **Never enable blind retries across all methods and statuses.** First write explicit rules:

1. Determine whether the request **is retry-safe with respect to business effects**.
2. Distinguish **transport failures** (no HTTP response) from received **HTTP 5xx** responses.
3. On **412/409**, do not retry—resolve the conflict instead.
4. On **429/503** with Retry-After, honor the hint within the overall deadline.
5. Cap attempts, apply backoff with jitter, and preserve trace/correlation IDs.
6. On PUT/DELETE with If-Match, a timeout or 412 on retry requires **GET reconciliation**, never dropping the precondition.

### 12.1. Conditional Retry Pseudocode

~~~text
function executeWithPolicy(request, overallDeadline):
    if request.method is POST/PATCH and no operation-level idempotency:
        return sendOnce(request)

    attempt = 0
    while now < overallDeadline and attempt < maxAttempts:
        attempt += 1
        try:
            response = send(request, remainingDeadline)
        catch networkErrorBeforeResponse:
            if not safeToRetry(request):
                return UNKNOWN_OUTCOME
            if not hasRetryBudget():
                return UNKNOWN_OUTCOME
            sleep(backoffWithJitter(attempt))
            continue

        if response.status in [409, 412, 428]:
            return NEEDS_RECONCILIATION_OR_NEW_PRECONDITION

        if response.status is success:
            return response

        if response.status in [429, 502, 503, 504]
           and safeToRetry(request) and hasRetryBudget():
            delay = honorRetryAfterOrBackoff(response, attempt)
            if delay > remainingDeadline:
                return response
            sleep(delay)
            continue

        return response

    return UNKNOWN_OR_FAILED_AS_DEFINED_BY_CONTRACT
~~~

This is **policy pseudocode**, not copy-paste Java production code. Classifying 502/503/504 as *retry candidates* does not mean always retrying them. `safeToRetry(request)` must check external side effects, body replayability, idempotency keys, If-Match conditions, and route policies.

### 12.2. Is the Request Body Replayable?

Some HTTP clients use **single-read** body streams. Even with PUT, if a retry sends an exhausted stream or altered bytes, it is **no longer the same request**. Ensure body publishers/streams can regenerate the exact same representation or buffer safely within memory/size limits.

For large uploads, PUT may transfer hundreds of MBs; retrying from scratch can be costly or exceed deadlines. Consider resumable uploads/part resources, checksums, ETags, and service-appropriate upload protocols rather than a default full retry.

### 12.3. Do Not Treat 412 After a Timeout as a Transient Network Error

If the initial PUT succeeded but the response was lost, retrying with the **same stale If-Match** can return 412. Clients must not repeatedly retry 412. Instead:

~~~text
PUT with If-Match v7 -> timeout
Retry PUT with same If-Match v7 -> 412
Re-GET resource -> observes desired state at v8
=> Can verify current state matches target.
=> If business logic has external effects (payment, email), verify by operation ID.
~~~

If re-GET shows state **different** from desired, surface the conflict, merge changes, or prompt the user. Never overwrite the newer version to "force PUT to succeed".

### 12.4. Retry-After Is a Hint, Not a Guarantee

The server may send:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Cache-Control: no-store
~~~

or Retry-After as an HTTP-date. If the client only has **5 seconds** left in its deadline, waiting 30 seconds and hanging the UI makes no sense. End the synchronous flow and provide status checking or a queued state. Chosen retry waits must fit within the **overall budget**, never summing unbounded timeouts across layers.

### 12.5. Notes on Gateway and SDK Retries

An SDK might retry PUT on connection drops. The API gateway might also retry against a new target, while a backend HTTP client retries ERP calls. Without knowing how many layers retry:

- One user click can trigger a cascade of attempts.
- Overloaded systems can suffer retry storms.
- Multi-layer logs make it hard to distinguish the original request from replays.
- Non-idempotent downstream operations can get duplicated.

Designate **one or a small number of controlled layers** as retry owners, sharing deadlines/trace metadata and testing maximum total attempts.

## 13. OpenAPI: Documenting Methods, Preconditions, and Retry Responses

OpenAPI tells SDKs the methods and schemas, yet **cannot by itself prove the backend is idempotent**. Document If-Match, ETag, 412/428 responses, and behavior when resources no longer exist.

Condensed OpenAPI 3.0.3 example:

~~~yaml
openapi: 3.0.3
info:
  title: Profile API
  version: 1.0.0
paths:
  /v1/profiles/{id}:
    parameters:
      - in: path
        name: id
        required: true
        schema:
          type: string
    get:
      summary: Read the current profile representation
      responses:
        '200':
          description: Profile representation
          headers:
            ETag:
              description: Strong validator for the selected representation
              schema:
                type: string
                example: '"profile-v7"'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProfileView'
        '404':
          description: Profile not found or not disclosed
    put:
      summary: Replace the writable profile fields if version matches
      description: >
        PUT is idempotent as to its intended effect. If the response is
        lost, retry may yield 412 because a previous attempt succeeded.
        Clients should fetch the current resource to reconcile.
      parameters:
        - in: header
          name: If-Match
          required: true
          schema:
            type: string
            example: '"profile-v7"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProfileReplacement'
      responses:
        '204':
          description: Replacement completed, no response content
        '412':
          description: ETag precondition not satisfied
        '428':
          description: If-Match precondition required by policy
        '404':
          description: Profile not found or not disclosed
    delete:
      summary: Delete the profile resource if version matches
      parameters:
        - in: header
          name: If-Match
          required: true
          schema:
            type: string
      responses:
        '204':
          description: Target resource was deleted
        '404':
          description: Resource absent or not disclosed
        '412':
          description: If-Match failed
        '428':
          description: If-Match required
components:
  schemas:
    ProfileReplacement:
      type: object
      required: [displayName, preferredLocale]
      properties:
        displayName:
          type: string
          minLength: 1
        preferredLocale:
          type: string
          example: vi
    ProfileView:
      allOf:
        - $ref: '#/components/schemas/ProfileReplacement'
        - type: object
          required: [id, version]
          properties:
            id:
              type: string
            version:
              type: integer
              format: int64
~~~

Real APIs must also document **security schemes**, 400/401/403, Problem Details errors, field constraints, storage rules, and authorization mappings. For 204, **never** declare response content. For GETs carrying private data, document appropriate Cache-Control; **ETag does not implicitly authorize shared caching**.

### 13.1. Idempotency Documentation Must Include Retry Examples

Do not merely write "PUT is idempotent" and stop. Publish:

- Which fields PUT replaces and which are server-managed?
- What code is returned for the same body with a stale `If-Match` after a successful write?
- How does a client look up state if the response is lost after commit?
- Does a second DELETE return 204 or 404/410 per contract?
- Which operations require an `Idempotency-Key` even when using PUT/DELETE?
- Which downstream actions/cascades/workers need deduplication or reconciliation?
- Are there retry limits, `Retry-After` headers, or provider-imposed rate limits?

Only when these answers are clear can clients retry **according to business semantics**, rather than blindly by method name.

## 14. Testing: Proving Idempotent Effects, Not Just Counting Status Codes

Effective tests compare **state and effects after one call** against **state and effects after multiple calls of the same logical request**. Never assert only "the second response is also 204" and declare idempotency proven.

### 14.1. Recommended Test Matrix

| Scenario | Execution | Expected Evidence |
|---|---|---|
| **Repeated GET** | GET resource 10 times | No business write triggered by GET; responses may vary with external updates |
| **GET via crawler/prefetch** | Crawler follows GET link to resource | Does not create orders, deduct inventory, or send emails |
| **Conditional GET** | GET with matching If-None-Match | May return 304 with no body; mutates no data |
| **Unconditional repeated PUT** | PUT same target/body twice where permitted | Final desired state equals one call; side effects not duplicated |
| **PUT creation** | PUT same URI/body twice when server permits creation | May return 201 then 200/204; only one logical resource |
| **PUT stale If-Match** | Client B updates after A's GET; A sends stale version | 412; B's update is not overwritten |
| **PUT timeout after commit** | Drop response after DB commit, then retry with same If-Match | Retry may get 412; GET reconciles properly; no duplicate external effects |
| **Repeated DELETE** | DELETE same target multiple times | Resource absent; subsequent calls return 404/410/204 per contract |
| **DELETE stale If-Match** | Resource version advances before DELETE | 412; resource is not wrongly deleted |
| **Missing precondition** | PUT/DELETE without If-Match when required by policy | 428; resource untouched |
| **Invalid data** | Invalid PUT payload | 400/422 per contract; no partial write |
| **Authorization** | GET/PUT/DELETE another tenant's resource | No data leak or mutation allowed; no improper shared caching |
| **Duplicate side effects** | Retry PUT/DELETE after event committed | Does not trigger multiple refunds/emails for the same transition |
| **Outbox replay** | Publisher resends same eventId | Consumer does not duplicate effect |
| **ERP/PSP timeout** | Upstream completes but ACK lost | Query/reconcile by operation ID; no duplicate transaction |
| **Retry storm** | Many clients retry on 503 | Backoff/jitter/rate limits prevent collapsing the system further |
| **Concurrent PUT** | Multiple clients write with the same version | At most one update succeeds at that version; others handle conflict |

Run these cases in a **controlled test environment**, using stubs/fault injection for gateways, queues, and PSPs. Never assume controller unit tests prove transaction, database, or cross-service effects.

### 14.2. How to Verify "Same Effect"

Define what to measure:

- **Resource state:** field values and deletion status after each attempt.
- **Entity count:** actual profiles/orders/jobs created; no unexpected growth.
- **Business events:** unique transition events, not total event deliveries.
- **External transactions:** payments/refunds confirmed by the PSP, not just HTTP call count.
- **Audit/observability:** separate **attempt count** from **logical operation count**.
- **Concurrency:** zero lost updates when If-Match is enforced atomically.

A system can record **3 access logs** for 3 retries and remain idempotent; if it also creates **3 refund transactions**, it is no longer safe in business effect.

### 14.3. Checking the HTTP Contract with MockMvc

Assuming the application has `ProfilesController`, a `ProfilesService` enforcing `If-Match`, and a fixture profile `u-17` for the test user:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProfileHttpSemanticsTest {
    @Autowired
    MockMvc mvc;

    @Test
    void getReturnsAValidatorForTheResource() throws Exception {
        mvc.perform(get("/v1/profiles/u-17"))
                .andExpect(status().isOk())
                .andExpect(header().exists("ETag"));
    }

    @Test
    void putWithoutRequiredIfMatchIsRejected() throws Exception {
        mvc.perform(put("/v1/profiles/u-17")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"displayName":"An","preferredLocale":"vi"}
                    """))
                .andExpect(status().isPreconditionRequired());
    }

    @Test
    void deleteWithoutRequiredIfMatchIsRejected() throws Exception {
        mvc.perform(delete("/v1/profiles/u-17"))
                .andExpect(status().isPreconditionRequired());
    }
}
~~~

This is an **integration template**, not a standalone runnable test suite: it requires security/principal configuration, fixtures, an in-memory/test database, or suitable service beans. Repeated PUT/DELETE, lost updates, post-commit timeouts, and event deduplication require dedicated **transactional tests** and **fault injection**.

If Spring Security or a filter returns 401/403 before reaching the controller, configure a valid principal in the test to exercise the 428 branch. Never disable all authorization in tests and assume production logic is proven.

### 14.4. Concurrency Testing with Two Clients

~~~text
Arrange:
  Resource profile/u-17 has ETag "profile-v7"

Client A:
  GET -> v7
Client B:
  GET -> v7

Concurrent actions:
  A PUT If-Match: v7 -> displayName: "An"
  B PUT If-Match: v7 -> displayName: "Binh"

Assert:
  Only one operation transitions state from v7 to v8.
  The other operation is rejected with 412 per contract.
  Final resource holds the winning operation's data.
  No two independent business events exist for version v7.
~~~

If the server uses **SELECT version then unconditional UPDATE** without proper locking, both requests may read v7 and overwrite each other. Concurrency tests must catch that race; sequential unit tests rarely find it.

### 14.5. Testing Lost Response After Commit

A high-value test:

1. Client sends PUT with a request ID/`If-Match`.
2. Test proxy lets the request through; server commits successfully, then **intentionally drops the response**.
3. Client observes only a timeout and cannot "peek" at DB state before deciding.
4. Client retries per policy and may receive 412.
5. Client GETs the resource to verify state, then checks counts of related events/emails/refunds.
6. Assert **no duplicate business effects**, and that unknown outcomes have a clear reconciliation path.

Note: do not simulate this by having the controller throw an exception **before** the transaction; that fails to exercise the hardest risk window: **commit followed by lost response**.

### 14.6. Testing with Gateways and Service Meshes

A direct HTTP client calling Spring may send one request, whereas a gateway might retry on resets or 502/503. Measure:

- **Attempt count at each hop** for the same operation ID.
- Whether retries preserve method, URI, body, `If-Match`, and idempotency metadata.
- Whether any layer strips `If-Match`, mutates the request body, automatically retries unsafe POSTs, or replays broken streams.
- Whether write endpoints pass through different caches/proxies between staging and production.
- Whether overall deadlines and retry budgets hold when multiple components fail together.

A good trace carries a **logical operation ID** to group attempts of one intent and a separate **attempt ID** per transmission. Never put raw `orderId`/`userId` into high-cardinality metric labels.

## 15. Case Exercise: Cart, Profile, and Refund

An enterprise proposes four endpoints:

~~~text
A. GET    /v1/loyalty-points/u-17/add?points=5
B. PUT    /v1/profiles/u-17
          Body: {"displayName":"An","preferredLocale":"vi"}
C. DELETE /v1/carts/cart-42/items/item-7
D. DELETE /v1/orders/o-918
          Side effect: refund full order amount
~~~

Mobile clients operate on flaky networks; the gateway may time out after 10 seconds while the database or PSP continues processing. Two staff members occasionally edit the same profile.

### 15.1. Questions to Answer

1. Which semantics does endpoint **A** violate? Why can crawlers, prefetchers, or GET retries inflate points unexpectedly?
2. Is endpoint **B** idempotent in intent? If two editors modify the profile concurrently, does PUT alone prevent lost updates?
3. Can endpoint **C** return **204 first and 404 second** while remaining idempotent? If DELETE sends a notification, what must be handled?
4. Does endpoint **D** guarantee refunding only once merely by using DELETE? Propose a better resource/contract.
5. If B returns 204 but the response is lost, and the client retries with a **stale If-Match** getting 412, what should the client do?
6. For D, the PSP completed the refund, yet the API timed out. Is the client allowed to send a new refund request with a new key?
7. Propose three metrics distinguishing **request attempts**, **logical operations**, and **successful refunds**.
8. Write at least six tests proving the effects of A–D under retries or concurrency.

### 15.2. Suggested Solutions

**A — inappropriate GET:** The API uses GET to **add points**, meaning the client requests a state change. This violates **safe semantics**; calling it twice also adds points twice, so it is non-idempotent. Model **POST /v1/loyalty-adjustments** or a transaction resource with `adjustmentId`/idempotency key, authorization, and duplicate protection.

**B — state-setting PUT:** if the server treats the payload as replacing writable fields, repeating the same PUT has the same intended effect as one call. Still, two clients can overwrite each other. Return ETag on GET; require **If-Match** on PUT; compare version atomically in a transaction; return **412** when stale.

**C — DELETE resource:** 204 on the first call and 404/410 on the second per contract **does not violate idempotency**; the item remains absent from the cart. If `ItemRemoved` must be emitted once, emit on real transitions and deduplicate in consumers. Access logs may record multiple attempts.

**D — refund is not automatically safe:** DELETE on the order resource can be repeated, yet **refund** is an independent financial side effect. Use **POST /v1/refund-requests** creating a refund operation with an ID, state, amount, idempotency key, unique business constraint, and status query; clients must never generate a new key just because a response was lost.

**B retrying with stale If-Match:** 412 may occur because the initial PUT succeeded or because another actor wrote. The client GETs to reconcile state and ETag, never dropping the precondition to "force" an update. Any secondary workflow must be tracked via an operation ID.

**PSP timeout:** query the transaction/refund ID via the PSP or reconciliation system; reuse the agreed key if the PSP supports safe retries—never submit a new refund with a new key when the old outcome is unknown.

**Suggested metrics:** total HTTP request attempts by route/method/status, total logical operations by operation ID, and total unique refund transactions confirmed/reconciled by the PSP. Avoid placing personal data strings into metric labels.

### 15.3. Changing an Assumption

Suppose endpoint B updates the profile and every PUT also sends a "Profile updated" email. When the client retries after a timeout, the profile still matches the original intent, yet two emails are sent. Analyze:

- Is this a flaw in **resource semantics**, **business side effects**, or both?
- Can you check for **actual state change** and send the email once?
- If the event passes through a queue that may redeliver, what key should the consumer deduplicate on?
- If the email provider has no idempotent API, what duplication tolerance must the team accept and what process mitigates risk?

The goal is not mechanically swapping PUT for POST, but **identifying the logical operation and which effects must remain stable across retries**.

## 16. Common Misconceptions and Anti-Patterns

### 16.1. "Idempotent Means Responses Must Be Identical"

**Wrong:** A resource-creating PUT may return 201 first and 204 later; DELETE may return 204 then 404. GET may return 200 then 404 because another actor deleted the resource.

**Right:** Compare the **intended effect** of multiple executions of the same request against one execution, not just status/body bytes.

### 16.2. "GET Must Not Write Any Byte on the Server"

**Wrong:** Servers may record access logs, metrics, and auxiliary telemetry on GET. However, GET must not be used to request business state transitions for which the client is responsible.

**Right:** Keep GET **safe with respect to client intent**; unintended side effects such as charging, cancelling orders, or awarding business points must never trigger merely from reading.

### 16.3. "PUT Always Has an Exactly-Once Effect"

**Wrong:** There may be multiple service invocations, HTTP retries, multiple log entries, duplicate worker messages, or replayed side effects. PUT only carries **idempotent intended-effect** semantics.

**Right:** Design outboxes, dedupe, transactions, business IDs, and reconciliation when guarantees are needed across non-HTTP boundaries.

### 16.4. "DELETE Returning 404 the Second Time Breaks Idempotency"

**Wrong:** After the first deletion, the resource no longer exists; returning 404 on retry still yields the same final effect.

**Right:** Document the response policy and guide clients on how to verify deletion, especially if the prior request timed out.

### 16.5. "With If-Match, Retries Will Always Succeed"

**Wrong:** After the first PUT succeeds, the old ETag no longer matches, so a retry can return 412 even though the first attempt committed.

**Right:** `If-Match` guards against **concurrent updates**, while retrying after a timeout requires **state reconciliation** or an operation ID when other side effects are involved.

### 16.6. "If Using PUT, Just Drop If-Match to Avoid 412"

**Wrong:** Dropping preconditions allows overwriting others' changes. A retry occurring after Client B modified the resource turns "idempotent for one request" into a **lost update** in real workflows.

**Right:** Re-GET and resolve conflicts; issue a new update only with proper business justification.

### 16.7. "Gateway Timeout Means the Server Did Nothing"

**Wrong:** The backend may commit before or after the gateway returns 504. With a PSP, funds may already be processed even though the client sees an error.

**Right:** Treat the outcome as **undetermined** until corroborated by resource state, transaction logs, and dependent systems.

### 16.8. "Seeing a 5xx Code Is Enough to Retry"

**Wrong:** 500 may stem from a bug that retries cannot cure; 503 from overload worsens if every client retries immediately; 409/412 require conflict resolution.

**Right:** Combine **method semantics + operation contract + specific error + deadline + retry budget**, using backoff/jitter and honoring `Retry-After`.

### 16.9. "`@PutMapping`/`@DeleteMapping` Automatically Guarantee Correctness"

**Wrong:** Spring only routes requests to handlers; handler/service code can still increment counters, email on every call, write non-atomically, or omit authorization checks.

**Right:** Test state and side effects under concurrent requests, timeouts, and gateway retries.

### 16.10. "An In-Memory Idempotency Key Is Enough"

**Wrong:** Process restarts, scaling across instances, or cache eviction can erase knowledge of already-processed logical operations.

**Right:** Use durable storage, enforced unique keys, transactions/unique constraints, and external-system reconciliation; TTL is part of the contract.

### 16.11. "PUT Is Just a Renamed POST"

**Wrong:** PUT semantics concern the **target resource** and setting its representation to a new state, whereas POST asks the target to process a representation under its own semantics. Incrementing a counter or spawning multiple jobs does not become idempotent merely by using PUT.

**Right:** Choose methods by intent and resource model. If an action does not replace or delete resource state, consider POST with deduplication.

### 16.12. "Clients Can Retry Any Body Stream"

**Wrong:** A request body may be a non-replayable stream, or a retry might regenerate a different payload due to changing timestamps/nonces. It is then no longer the same request for idempotency reasoning.

**Right:** Ensure retryable representations are deterministically replayable, or use an appropriate upload/job protocol.

## 17. Checklist for Designing Retry-Safe REST APIs

- [ ] Methods accurately reflect **resource intent**: GET reads, PUT sets/replaces state, DELETE removes target.
- [ ] Architecture docs clearly separate **safe**, **idempotent**, **cacheable**, and **exactly-once**.
- [ ] GET/HEAD have no state-mutating business side effects triggered by reading.
- [ ] PUT clearly defines which fields the representation replaces, validation rules, and client permissions.
- [ ] DELETE specifies target resource, soft/physical deletion, 200/202/204 responses, and retry behavior.
- [ ] Neither DELETE nor GET relies on request bodies having general semantics to select resources.
- [ ] **Intended effects** and all external non-DB side effects for PUT/DELETE are cataloged.
- [ ] If clients can write concurrently, ETag/If-Match or suitable concurrency controls exist.
- [ ] Version checks and updates/deletes are **atomic** in storage, not just in controllers.
- [ ] Clients understand **412/428** and neither drop preconditions nor blindly retry conflicts.
- [ ] Clients do not infer from 502/503/504 that a transaction definitely failed.
- [ ] Post-timeout outcome verification exists: GET resource, operation ID, idempotency key, and reconciliation.
- [ ] PSP/ERP/refund/email commands carry durable IDs, deduplication, and duplicate-delivery handling where needed.
- [ ] Retries enforce max attempts, timeouts, overall deadlines, exponential backoff/jitter, and retry budgets.
- [ ] `Retry-After` and load-shedding policies avoid worsening overload.
- [ ] SDK/gateway/service retries are coordinated to prevent multi-tier attempt amplification.
- [ ] Retryable request bodies can be resent without changing semantics or losing data.
- [ ] OpenAPI documents 201/200/204, 409/412/428, preconditions, and accurate retry examples.
- [ ] Tests cover GET safety, repeated PUT, repeated DELETE, timeout-after-commit, concurrent writes, and event replay.
- [ ] Logs/traces separate **attempt ID** and **logical operation ID** without leaking PII.

## 18. Summary Table: Executed Once or Multiple Times?

| Case | Result When Repeated | Idempotent in Semantics? | Key Note |
|---|---|---|---|
| GET fetching product | Re-reads current data | **Yes** | Response may differ if resource changed |
| GET adding loyalty points | Adds points repeatedly | **Violates safe GET contract** | Must change method/action model |
| PUT setting `theme=dark` | Theme remains dark | **Yes** if state-setting contract | Still guard side effects and concurrent writes |
| PUT `incrementBy=1` | Total increases each call | **Incompatible with PUT idempotency** | Consider POST command resource |
| PUT with `If-Match v7` | Call 1 may return 204, Call 2 returns 412 | **Still yes** in intended effect | 412 requires reconciliation; does not mean Call 1 failed |
| DELETE cart item | Call 1 returns 204, Call 2 returns 404 | **Yes** | Final state: item absent |
| DELETE triggering unprotected refund | Refunds twice | **Business-unsafe** | Needs refund resource, operation ID, and PSP dedupe |
| POST creating order with guarded key | Returns same logical order per contract | **Idempotent at application level** | POST is not HTTP-idempotent by default |
| PATCH setting `theme=dark` | Can preserve result when repeated | **Possible** | Depends on patch format/operation; not automatic |
| PATCH incrementing points by 1 | Increments multiple times | **No** without dedupe/precondition | Do not auto-retry |

What distinguishes a strong API is not how many methods carry the idempotent label, but its clarity on **when a request repeats, what final state is permitted, which side effects need deduplication, and how the client verifies the outcome**.

## 19. Reference Standards

- **RFC 9110 — HTTP Semantics, §9.2.1 and §9.2.2**: definitions of safe and idempotent; https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9110 — GET, PUT, DELETE**: method definitions, representations, and target resource semantics; https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3
- **RFC 9110 — Conditional Requests**: `If-Match`, `If-None-Match`, `ETag`, and preconditions; https://www.rfc-editor.org/rfc/rfc9110.html#section-13
- **RFC 6585 — Additional HTTP Status Codes**: `428 Precondition Required` and `429 Too Many Requests`; https://www.rfc-editor.org/rfc/rfc6585.html
- **RFC 9111 — HTTP Caching**: caching and revalidation with GET; https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 5789 — PATCH Method for HTTP**: PATCH semantics and dependence on patch document format; https://www.rfc-editor.org/rfc/rfc5789.html
- **RFC 9457 — Problem Details for HTTP APIs**: structured error responses such as 409/412/428; https://www.rfc-editor.org/rfc/rfc9457.html
- **Spring Framework — Spring MVC annotated controllers**: `@GetMapping`, `@PutMapping`, `@DeleteMapping`, and `ResponseEntity` support; https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html
- **Spring Framework — ETag and conditional requests**: HTTP preconditions, cache validation, and response headers; https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html
- **OpenAPI Specification**: documenting operations, `requestBody`, headers, and status codes; https://spec.openapis.org/oas/latest.html

**Conclusion:** **GET** is safe and idempotent because the client requests only a read; **PUT** is idempotent when setting/replacing target resource state; **DELETE** is idempotent because repeatedly requesting removal of the same resource does not change the intended effect compared to a single call. Yet HTTP **does not promise identical responses, does not promise exactly-once execution, and does not automatically prevent concurrent updates or duplicate side effects**. Designing retry-safe REST APIs requires combining **method semantics, atomic preconditions, operation identity, reconciliation, retry budgets, and fault-injection testing**.
