# If-Match, 412, and Optimistic Concurrency Control

Two employees open the same order `ORD-682`. Both see status `PENDING`. Employee A changes it to `APPROVED` and saves successfully. Seconds later, employee B saves the stale copy edited to `CANCELLED`. If the server performs a naive last-write-wins `PUT`, A's update is silently overwritten without B knowing. This is a **lost update** — a classic bug when multiple HTTP clients concurrently modify the same resource.

HTTP provides a *conditional request* mechanism letting clients state **only update if the resource is still at the version I read**. The server issues an `ETag` when returning a representation; the client sends back that validator in the `If-Match` header. If the current version no longer matches, the server returns **`412 Precondition Failed`** without applying the change. This lesson explains how to use `If-Match`, `ETag`, and status 412 to control concurrent updates in reliable HTTP clients.

This lesson belongs to the **Cookies and Caching** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The broader module goal is designing HTTP clients across URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, observability, and network failure testing. Here, the focus is **optimistic concurrency control** at the HTTP boundary; cookie/session management and cache freshness are related mechanisms with distinct semantics.

> **Principle:** Read the resource and capture its `ETag`; when updating, resend the **strong ETag** in `If-Match`. The server must evaluate the precondition and write the data in **one atomic operation**. If the resource changed, return `412`; the client must re-read and resolve the conflict rather than retrying the stale request endlessly.

Examples use an Orders API, Java JDK `HttpClient`, Spring `RestClient`/`WebClient`, and SQL optimistic locking. Hostnames, IDs, and business payloads are illustrative.

## 1. Lost update: two clients overwriting each other

Suppose the server stores an order:

~~~json
{
  "id": "ORD-682",
  "status": "PENDING",
  "note": "Awaiting confirmation",
  "version": 7
}
~~~

Two clients read the same version `v7`:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant S as Orders API
    participant B as Client B
    A->>S: GET /orders/ORD-682
    S-->>A: 200 status=PENDING, ETag "v7"
    B->>S: GET /orders/ORD-682
    S-->>B: 200 status=PENDING, ETag "v7"
    A->>S: PUT status=APPROVED
    S->>S: Write version 8
    S-->>A: 200/204, ETag "v8"
    B->>S: PUT status=CANCELLED (from v7)
    S->>S: Overwrite version 8 with version 9
    S-->>B: 200/204
    Note over A,B: Client B overwrote Client A's change
~~~

B's request is syntactically valid, authenticated, and processed successfully by the server. Yet it relies on **a stale snapshot**. Whenever business logic needs to detect concurrent edits between read and write, the server needs a version condition.

### 1.1. Using `If-Match` to prevent lost updates

On GET, the server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v7"

{"id":"ORD-682","status":"PENDING","version":7}
~~~

Client A updates:

~~~http
PUT /orders/ORD-682 HTTP/1.1
If-Match: "v7"
Content-Type: application/json

{"status":"APPROVED"}
~~~

The server compares tag `"v7"` with the current validator. On match, it updates atomically and emits a new tag:

~~~http
HTTP/1.1 200 OK
ETag: "v8"
Content-Type: application/json

{"id":"ORD-682","status":"APPROVED","version":8}
~~~

Client B still holds `"v7"`. When B sends:

~~~http
PUT /orders/ORD-682 HTTP/1.1
If-Match: "v7"
Content-Type: application/json

{"status":"CANCELLED"}
~~~

the server observes current ETag is `"v8"`, no longer matching, and returns:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example/problems/precondition-failed",
  "title": "The order has changed",
  "status": 412,
  "detail": "Reload the order and resolve the update conflict."
}
~~~

`412` means **the request's precondition no longer holds**. Client B learns its update against version `v7` was rejected; the app can reload the latest version, display diffs, and let the user decide.

### 1.2. Invariant to preserve

~~~text
GET -> client receives representation R(v) and ETag(v)

UPDATE with If-Match: ETag(v)
    if current_version == v:
        atomically apply mutation
        current_version = v + 1
        return success + ETag(v + 1)
    else:
        do not mutate
        return 412 Precondition Failed
~~~

Two clients holding `ETag(v)` may race updates, yet **at most one update can win** when contending on the same version and the server executes atomic compare-and-swap.

## 2. What is ETag and how is it used?

`ETag` (*entity tag*) is an origin-generated validator identifying one version of a selected representation. Response header:

~~~http
ETag: "order-v7"
~~~

The tag is an **opaque quoted value**. Clients store and resend it; clients should not assume its contents are numbers, timestamps, hashes, or self-incrementable.

### 2.1. Strong ETag and weak ETag

| Form | Example | Comparison |
| --- | --- | --- |
| Strong entity-tag | `"order-v7"` | Strong comparison |
| Weak entity-tag | `W/"order-v7"` | Weak comparison |

Strong ETags have no `W/` prefix. Weak ETags indicate a validator suited for *weak* comparisons such as cache revalidation, where representation data need not be byte-for-byte identical. **`If-Match` uses strong comparison**; a weak ETag never matches an `If-Match` condition, even if the opaque strings appear identical.

Example:

~~~http
ETag: W/"v7"
~~~

If the client sends:

~~~http
If-Match: W/"v7"
~~~

the condition fails under strong comparison. APIs requiring optimistic concurrency via `If-Match` must emit **strong ETags** with fitting semantics; clients must never strip `W/` to force server acceptance.

### 2.2. Where can ETags come from?

Servers may derive them from:

- Database/resource version numbers serialized into opaque tags.
- Hashes of representation bytes.
- Revision IDs/commit IDs from a storage engine.
- Validators computed from multiple representation factors (e.g., version + content-negotiation variant).

The vital requirement is **the tag must change whenever representation data changes under strong validator semantics**, and the server must map the tag back to the revision being guarded on write. If tags rely on low-resolution timestamps, two rapid updates can share a validator and miss lost updates.

### 2.3. ETag is not an authorization token

Knowing `ETag: "v7"` never grants permission to edit an order. Every request must still:

1. Authenticate the caller.
2. Check access permissions for the right tenant/resource.
3. Validate business rules and allowed state transitions.
4. Evaluate `If-Match`.
5. Commit changes atomically if conditions hold.

ETags can be predictable or appear in logs; **never use them as secrets, session cookies, or access tokens**. An unauthorized attacker guessing the current tag must still receive 401/403 per policy.

## 3. Exact semantics of `If-Match`

`If-Match` is a conditional request header defined in [RFC 9110 §13.1.1](https://www.rfc-editor.org/rfc/rfc9110#section-13.1.1).

### 3.1. Single tag

~~~http
If-Match: "order-v7"
~~~

The condition succeeds if a current selected representation of the target resource has a **strong entity-tag** equal to `"order-v7"`. If no current representation applies or none match, the condition fails.

### 3.2. Multiple tags: matching any one suffices

~~~http
If-Match: "order-v6", "order-v7", "order-v8"
~~~

A list means **if any one of the tags** strong-matches the current representation, the condition passes. This is NOT logical AND, nor does it mean "all read versions must still exist."

In optimistic locking, clients normally send **the single latest tag** obtained from GET. Send multiple tags only when the API contract explicitly accepts a set of versions.

### 3.3. `If-Match: *`

~~~http
If-Match: *
~~~

Wildcard means the condition passes if the target resource **currently has any representation**. It helps when a client wants to update/delete only if the resource exists, yet **does not protect against lost updates across versions**. If the client needs "write only if nobody edited since I read," send the specific strong ETag, never `*`.

Wildcard is a distinct grammar alternative for `If-Match`, not a tag inside a list. Never mix `*` with entity-tags in the same field value; for example, `If-Match: *, "v7"` is invalid syntax for "wildcard or v7."

### 3.4. Weak tags never strong-match

~~~http
If-Match: W/"order-v7"
~~~

Fails strong comparison under RFC 9110. Clients must never strip `W/`; servers must never equate weak tags with strong tags simply because the opaque substrings match.

### 3.5. Missing or malformed header

- If an API **does not require** preconditions, requests omitting `If-Match` may execute normally (risking lost updates).
- If an API mandates preconditions, the server may return `428 Precondition Required` when the header is missing.
- Malformed headers may be rejected by HTTP parsers/API validators with `400 Bad Request`.
- Valid headers that fail to match return `412 Precondition Failed`.

Never collapse all of these into one generic "version conflict" error, losing information clients need to react properly.

## 4. `412 Precondition Failed` and easily confused statuses

| Status | Meaning | How the client should interpret |
| --- | --- | --- |
| `200 OK` | Request succeeded with representation | Update succeeded; capture new ETag if present |
| `204 No Content` | Request succeeded with no body | Update succeeded; capture response ETag if returned |
| `304 Not Modified` | Conditional GET/HEAD cache validator confirming unchanged representation | Use cached body; not a write conflict |
| `400 Bad Request` | Malformed request/header | Fix request construction |
| `401 Unauthorized` | Missing/invalid authentication | Handle credentials |
| `403 Forbidden` | Caller lacks permissions | Never retry to bypass permissions |
| `404 Not Found` | Resource missing or hidden per policy | Handle missing resource |
| `409 Conflict` | Conflict under business rules/resource state | Resolve domain conflict |
| `412 Precondition Failed` | Precondition such as `If-Match` failed | Reload/rebase; request was not applied under that condition |
| `428 Precondition Required` | Server requires a conditional request yet client sent none | Fetch ETag and supply precondition |
| `429 Too Many Requests` | Rate limited | Back off per policy; do not alter ETag |
| `5xx` | Server/gateway error | Retry per method/idempotency and deadline |

### 4.1. `412` differs from `409`

`412` lives at the **HTTP precondition layer**: the server evaluated `If-Match` and the condition failed. `409` is an **application/business-level conflict**, e.g., an order cannot transition from `SHIPPED` back to `PENDING` even when the client sends the latest ETag.

One operation can encounter both:

- Stale ETag => `412`, before the business update runs.
- Fresh ETag yet invalid state transition => `409`.

The server must evaluate checks in proper order: normal request validation (authentication, authorization, resource visibility, and baseline errors) runs per the RFC; preconditions evaluate afterward in `If-Match`/conditional header order. Never return `412` in a way that reveals a resource exists to an unauthorized caller.

### 4.2. `428 Precondition Required`

[RFC 6585 §3](https://www.rfc-editor.org/rfc/rfc6585#section-3) defines `428` when servers require conditional requests. Suppose an API requires every `PUT`/`PATCH`/`DELETE` to include the current ETag:

~~~http
PUT /orders/ORD-682 HTTP/1.1
Content-Type: application/json

{"status":"APPROVED"}
~~~

Response:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Precondition required","status":428}
~~~

The client must GET the resource, obtain the ETag, and retry through a confirmed flow. `428` does not itself supply the new ETag; the server may provide guidance, yet must never force clients to guess versions.

### 4.3. `304` is caching, not concurrency update control

~~~http
GET /orders/ORD-682 HTTP/1.1
If-None-Match: "order-v7"
~~~

If the representation still matches the validator, the server may return `304 Not Modified` so the client uses its cached body. `If-None-Match` uses weak comparison in its semantics; `If-Match` uses strong comparison to guard writes. Never handle `304` as `412` or substitute `If-None-Match` for `If-Match` on PUTs.

## 5. `If-Match` in the GET -> UPDATE lifecycle

Clients must keep this pair together:

~~~text
Resource URI:   https://orders.example/api/orders/ORD-682
Representation: {"id":"ORD-682","status":"PENDING"}
Validator:      ETag: "order-v7"
~~~

When the user confirms the state change, the client sends the exact target resource alongside the validator:

~~~http
PUT /api/orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/json

{"status":"APPROVED"}
~~~

### 5.1. Never reuse ETags across resources

Never take an `ETag` from `GET /orders/ORD-682` and send it on `PUT /orders/ORD-683`; tags belong strictly to the target resource/selected representation. APIs may define aggregate/version tokens separately, yet the contract must state that explicitly. Clients never assume two resources share a version namespace.

### 5.2. Never drop or carry tags carelessly across redirects

Redirects can alter target origins/paths. Never auto-follow write requests; if an API requires redirects, establish clear semantics and credential/precondition scopes for the new target. An `If-Match` valid on Orders means nothing on a storage URL or another service.

### 5.3. Save the new ETag upon success

If the server returns `ETag: "order-v8"` after PUT/204, the client should update local state with that new tag. If the client keeps reusing `"order-v7"` on the next update, it will hit `412` even though its own prior update succeeded.

When the response is lost after the server commits, the client may lack the new tag. That is an **ambiguous outcome**; re-GET the resource or use idempotency/request IDs per API contract rather than assuming the update failed.

## 6. Related conditional headers and when to use them

| Header | Purpose | Comparison/behavior |
| --- | --- | --- |
| `ETag` | Server-returned validator | Strong or weak |
| `If-Match` | Execute method only if current representation matches tag | Strong comparison; mismatch => 412 |
| `If-None-Match` | Execute only if no tag matches; typically cache revalidation or create-if-absent | Weak comparison; GET/HEAD match => 304, other methods => 412 |
| `Last-Modified` | Timestamp validator | HTTP-date, normally 1-second resolution |
| `If-Unmodified-Since` | Execute only if representation unchanged since specified time | Date precondition, less precise |
| `If-Modified-Since` | Time-based cache revalidation | GET/HEAD match => 304 |
| `If-Range` | Return byte range only if validator still matches | Mismatch usually returns full representation |

### 6.1. `If-Unmodified-Since` is inferior to strong ETags for tight concurrency

~~~http
If-Unmodified-Since: Fri, 11 Dec 2026 10:00:00 GMT
~~~

HTTP dates normally have one-second granularity; two updates within the same second can go undistinguished. Clock skew/time normalization also introduce noise. For APIs protecting against lost updates, prefer **strong ETag + If-Match**. `If-Unmodified-Since` serves as a fallback when no entity tag exists per RFC semantics, yet never mix multiple validators without understanding evaluation precedence.

### 6.2. `If-None-Match: *` for create-if-absent

~~~http
PUT /documents/INV-682 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"title":"Invoice"}
~~~

This is the **create only if the resource does not yet exist** pattern, preventing overwriting existing resources in certain APIs. If the resource already exists, the method is skipped and the response is normally `412`. This is the inverse of `If-Match: *` (only if the resource currently exists). The two wildcards enforce opposite conditions.

## 7. Representations and ETag: nuances to watch for

ETags validate a **selected representation**, not an automatic version field present in every database. Factors like `Accept`, `Accept-Language`, content coding, and projections can produce distinct representations.

### 7.1. Content negotiation and `Vary`

A server may serve:

~~~http
GET /orders/ORD-682
Accept: application/json
Accept-Language: vi
~~~

while another client requests English:

~~~http
GET /orders/ORD-682
Accept: application/json
Accept-Language: en
~~~

When representation bytes differ, strong ETags should distinguish representations per semantics. `Vary: Accept-Language` or matching dimensions tell caches which request headers affect representations. For update concurrency, the server must consistently map the ETag issued for any specific representation back to the **resource's revision**; never let switching language/format break version enforcement.

### 7.2. Hash-based vs. revision-based ETags

**Representation hash**:

~~~text
ETag = '"' + SHA-256(representation bytes) + '"'
~~~

Pros: naturally a strong validator when computed directly over representation bytes. Cons: requires reading/hashing the entire representation, every variant produces a different tag, and does not map directly to a DB version if the representation omits fields involved in writes.

**Revision/version token**:

~~~text
ETag = '"' + opaque-resource-revision + '"'
~~~

Pros: maps cleanly to compare-and-swap in the database. Requirement: the revision must increment on every mutation affecting the selected representation, and tags must align consistently with variant semantics. If representation bytes differ by locale/projection, the server must define matching strong validators or separate update version tokens per API contract.

### 7.3. Never parse ETags into integers on the client

Clients must not strip and parse:

~~~java
long version = Long.parseLong(etag.replace("\"", ""));
String next = "\"" + (version + 1) + "\"";
~~~

Clients do not own the version sequence; servers can switch to hashes, UUIDs, composite revisions, or other opaque formats. **Store the header value verbatim and send it back**, without stripping quotes/weak prefixes or incrementing it yourself.

## 8. Client flow: store representation and validator together

Clients must manage a snapshot as an atomic unit:

~~~java
record VersionedOrder(
        OrderDto value,
        String etag) {}
~~~

Never store the body and ETag in two independent cache entries that can drift out of sync. If the body is `v7` while the tag got replaced by `v8` from another request, the client could overwrite with stale data under the new precondition—accidentally legitimizing a lost update.

### 8.1. Fetching the snapshot and validating ETag

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;

record OrderDto(String id, String status, String note) {}

VersionedOrder loadOrder(
        HttpClient http, URI orderUri)
        throws Exception {

    HttpRequest request = HttpRequest.newBuilder(orderUri)
            .header("Accept", "application/json")
            .GET()
            .build();

    HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "GET order failed: " + response.statusCode());
    }

    List<String> tags = response.headers().allValues("ETag");
    if (tags.size() != 1) {
        throw new IllegalStateException(
                "Expected exactly one ETag");
    }
    String etag = tags.get(0);
    if (etag.startsWith("W/")) {
        throw new IllegalStateException(
                "Strong ETag required for If-Match updates");
    }

    OrderDto order = parseOrder(response.body());
    return new VersionedOrder(order, etag);
}
~~~

`parseOrder` is an application JSON decoder (e.g., Jackson); do not hand-write JSON parsers. The `W/` check detects weak prefixes after the HTTP stack parses the header; ETag remains **verbatim** without stripping quotes. Production code requires response size caps and timeouts per API contract.

### 8.2. Updating with the read ETag

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

record UpdateOrder(String status, String note) {}

HttpResponse<String> updateOrder(
        HttpClient http,
        URI orderUri,
        VersionedOrder snapshot,
        UpdateOrder change) throws Exception {

    String json = serialize(change);
    HttpRequest request = HttpRequest.newBuilder(orderUri)
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("If-Match", snapshot.etag())
            .PUT(HttpRequest.BodyPublishers.ofString(
                    json, StandardCharsets.UTF_8))
            .build();

    return http.send(
            request, HttpResponse.BodyHandlers.ofString());
}
~~~

Caller branches cleanly:

~~~java
HttpResponse<String> response =
        updateOrder(http, orderUri, snapshot, change);

if (response.statusCode() == 412) {
    // Snapshot is stale. Re-GET and resolve conflict.
} else if (response.statusCode() == 200
        || response.statusCode() == 204) {
    // Success. Save new ETag if provided by response.
} else {
    // Authentication, validation, business conflict,
    // rate limit, or server error: handle per status/contract.
}
~~~

JDK `HttpClient.send` does not automatically throw on `412`; it returns an `HttpResponse`. Clients must **inspect status codes** rather than assuming every HTTP response succeeded. Also never assume a network exception guarantees the server didn't commit.

### 8.3. Saving the new ETag after a successful response

After `200` or `204`, the response may carry:

~~~http
ETag: "order-v8"
~~~

If the server emits a new ETag, update local state with it. If the server omits a new ETag, the client should re-GET before making another update—never auto-increment the old token. With bodyless `204`, response `ETag` can still deliver the new validator per API contract.

## 9. Spring RestClient: GET ETag and PUT If-Match

`RestClient` returns `ResponseEntity<T>` so clients receive both body and headers:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

record OrderDto(String id, String status, String note) {}
record UpdateOrder(String status, String note) {}
record VersionedOrder(OrderDto value, String etag) {}

public final class OrdersGateway {
    private final RestClient client;

    public OrdersGateway(RestClient client) {
        this.client = client;
    }

    public VersionedOrder get(String id) {
        ResponseEntity<OrderDto> response = client.get()
                .uri("/api/orders/{id}", id)
                .retrieve()
                .toEntity(OrderDto.class);

        if (response.getStatusCode().value() != 200) {
            throw new IllegalStateException("Unexpected GET status");
        }
        String etag = response.getHeaders().getETag();
        if (etag == null || etag.startsWith("W/")) {
            throw new IllegalStateException(
                    "Strong ETag required");
        }
        return new VersionedOrder(response.getBody(), etag);
    }

    public ResponseEntity<Void> update(
            String id, VersionedOrder snapshot,
            UpdateOrder change) {
        return client.put()
                .uri("/api/orders/{id}", id)
                .header("If-Match", snapshot.etag())
                .body(change)
                .retrieve()
                .toBodilessEntity();
    }
}
~~~

This snippet assumes Spring has a compatible JSON message converter. `retrieve()` converts 4xx/5xx statuses into exceptions by default; thus `412` surfaces as `HttpClientErrorException.PreconditionFailed` (or matching status exception), which callers catch to handle conflicts.

### 9.1. Catch 412 explicitly rather than treating it as a transport error

~~~java
import org.springframework.web.client.HttpClientErrorException;

try {
    gateway.update(id, snapshot, change);
} catch (HttpClientErrorException.PreconditionFailed conflict) {
    // Never retry the same snapshot.
    // GET latest, compute diff, or ask the user to resolve.
}
~~~

If reading the response body/problem details, extract the exception response body or use a controlled `exchange` flow. Never log full bodies if they hold sensitive data.

### 9.2. Using `exchange()` for explicit status inspection

~~~java
return client.put()
        .uri("/api/orders/{id}", id)
        .header("If-Match", snapshot.etag())
        .body(change)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            if (status == 412) {
                return UpdateOutcome.preconditionFailed();
            }
            if (status == 200 || status == 204) {
                return UpdateOutcome.updated(
                        response.getHeaders().getETag());
            }
            throw new IllegalStateException(
                    "Unexpected update status " + status);
        });
~~~

`UpdateOutcome` is an application-defined result type. With `exchange()`, Spring skips default status handlers; the callback handles statuses/bodies and **must never return the response stream past the callback** once the response lifecycle ends. Ensure responses are consumed/closed per API.

## 10. Spring WebClient: reactive conditional updates

With `WebClient`, capture body and ETag from the same response:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import org.springframework.http.ResponseEntity;

record VersionedOrder(OrderDto value, String etag) {}

Mono<VersionedOrder> getOrder(
        WebClient client, String id) {
    return client.get()
            .uri("/api/orders/{id}", id)
            .retrieve()
            .toEntity(OrderDto.class)
            .map(entity -> {
                String etag = entity.getHeaders().getETag();
                if (etag == null || etag.startsWith("W/")) {
                    throw new IllegalStateException(
                            "Strong ETag required");
                }
                return new VersionedOrder(
                        entity.getBody(), etag);
            });
}
~~~

Sending the update:

~~~java
Mono<ResponseEntity<Void>> updateOrder(
        WebClient client,
        String id,
        VersionedOrder snapshot,
        UpdateOrder change) {

    return client.put()
            .uri("/api/orders/{id}", id)
            .header("If-Match", snapshot.etag())
            .bodyValue(change)
            .retrieve()
            .toBodilessEntity();
}
~~~

Returning `ResponseEntity<Void>` lets callers read the new `ETag` from response headers after a successful PUT. Returning only `Mono<Void>` discards the validator needed for subsequent edits.

On `If-Match` mismatch, `retrieve()` emits `WebClientResponseException.PreconditionFailed`. Callers use `onErrorResume` or service-layer handling to produce a **conflict outcome**; never map `412` to an empty success.

### 10.1. Handling 412 with clear business outcomes

~~~java
return updateOrder(client, id, snapshot, change)
        .thenReturn(UpdateResult.updated())
        .onErrorResume(
                WebClientResponseException.PreconditionFailed.class,
                error -> Mono.just(
                        UpdateResult.conflict()));
~~~

`UpdateResult` is an application-defined domain type. To expose error details, parse `application/problem+json` from the exception body, yet never automatically replay the user's change onto the newer version without an explicit merge policy.

### 10.2. Avoid mutable ETag fields in singletons

Never store the current ETag in a mutable field:

~~~java
// ANTI-PATTERN: concurrent requests/tenants overwrite each other's tokens.
private String currentOrderEtag;
~~~

Keep validators inside `VersionedOrder` bound to the specific resource ID, tenant/principal, and snapshot. When caching snapshots, keys must include exact tenant/resource/representation dimensions; never keep one global ETag variable across orders.

## 11. Server side: checking and writing must be atomic

`If-Match` only works if the **server truly enforces the precondition**. Broken implementation:

~~~java
Order order = repository.findById(id).orElseThrow();
if (requestEtag.equals(etagOf(order))) {
    // TOCTOU window: another transaction can commit right here.
    order.setStatus(newStatus);
    repository.save(order);
}
~~~

Two requests can both read version 7, both pass `"v7"` matching, and both write. Checking in Java while issuing an unconditioned database update leaves a race open.

### 11.1. SQL compare-and-swap

Suppose the strong `ETag` maps to an Orders row version number. Atomic update:

~~~sql
UPDATE orders
SET status = :new_status,
    note = :new_note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

Outcome:

| Rows updated | Meaning | HTTP response |
| ---: | --- | --- |
| 1 | Right resource, right tenant, and version still current | Success; emit ETag for new version |
| 0 | Either nonexistent/not visible, or version already changed | Distinguish by authorization/resource visibility; stale precondition => 412 |

Crucially, the **version predicate lives inside the UPDATE statement itself**. The database performs comparison and mutation atomically. Never SELECT the version and then run an unconditioned UPDATE.

### 11.2. Distinguishing 404 from 412 without leaking resources

When UPDATE affects zero rows, the server must not blindly return `412`, as that could reveal another tenant's resource exists. Inside the transaction/authorization model:

1. Authenticate the principal and resolve tenant/scope.
2. Check whether the target is visible/accessible per policy.
3. If invisible, return `404`/`403` per API contract.
4. If visible yet version differs, return `412`.
5. If updated, return success and the new ETag.

Systems can use stored procedures/locking/transactions within the same boundary. **Never drop the tenant condition from SQL** just to simplify status mapping.

### 11.3. Deriving ETag from revision

A server might map revisions like:

~~~java
String etagFor(long version) {
    return "\"order-v" + version + "\"";
}
~~~

This is a simple illustration; production code should treat tags as opaque and ensure every mutation affecting the selected representation increments the version. Across multi-tenant/variant/resource setups, tags may include opaque components or signatures to prevent cross-resource confusion. **Never treat ETag as an authorization grant**, even if it carries an HMAC.

### 11.4. Emit the new ETag only after commit

Correct server flow:

~~~text
Parse request + validate body
    ↓
Authenticate + authorize resource
    ↓
Resolve If-Match validator
    ↓
Atomic UPDATE ... WHERE version = expected
    ↓
Commit transaction
    ↓
Generate ETag for committed representation
    ↓
Return 200/204 + ETag
~~~

Never return `ETag: "v8"` before the transaction commits cleanly. If the transaction rolls back, the client must never receive a validator for a nonexistent state.

## 12. Spring/JPA optimistic locking and mapping to HTTP

JPA supports `@Version` to guard updates:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
class OrderEntity {
    @Id
    private String id;

    private String tenantId;
    private String status;
    private String note;

    @Version
    private long version;
}
~~~

When two transactions both load version 7 and attempt updates, the ORM emits a version predicate. One transaction wins and increments the version; the other hits an optimistic locking failure at flush/commit.

### 12.1. Connecting If-Match to JPA version

A service transaction can:

1. Load the order within the authorized tenant scope.
2. Compute the current strong ETag from the entity version/selected representation.
3. Evaluate `If-Match` under strong comparison semantics.
4. If mismatched, return `412` without mutating.
5. If matched, apply domain changes and flush so JPA enforces `@Version`.
6. If a competing transaction wins mid-flight, catch the optimistic locking exception, roll back, and map the conflict per API contract.
7. After commit succeeds, generate the new ETag.

**Never check ETag in Java while bypassing `@Version`/DB predicates.** Checking at transaction start does not stop another transaction from committing moments later. ORM/database optimistic locking provides the final atomic guard.

### 12.2. Mapping exceptions accurately

- `If-Match` provided and version stale => `412 Precondition Failed`.
- Missing `If-Match` on precondition-required API => `428 Precondition Required`.
- Business conflict despite fresh version => `409 Conflict`.
- Unauthorized access => `403` or `404` per anti-enumeration policy.
- Unique constraint/domain invariant violations are not always stale ETags; never map every `DataIntegrityViolationException` to 412.

ORM exceptions may throw at flush or commit. Exception handlers must sit outside the rolled-back transaction; never catch an exception and keep using a broken persistence context.

## 13. HTTP precondition evaluation order

RFC 9110 §13.2.2 defines the evaluation order when a request carries multiple conditional headers. Key rules:

1. `If-Match` is evaluated first.
2. `If-Unmodified-Since` is evaluated only when `If-Match` is absent.
3. `If-None-Match` is evaluated after those conditions.
4. `If-Modified-Since` applies to GET/HEAD only when `If-None-Match` is absent.
5. `If-Range` applies to conditional range requests.

For optimistic update APIs, keep contracts **simple: one strong ETag in `If-Match`**. Avoid inventing custom date/tag comparison logic per controller.

### 13.1. `If-Match` overrides `If-Unmodified-Since`

A request may carry both:

~~~http
PUT /orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
If-Unmodified-Since: Fri, 11 Dec 2026 10:00:00 GMT
~~~

When `If-Match` is present, `If-Unmodified-Since` must not replace or negate its outcome. Never write server code AND-ing both headers against RFC semantics.

### 13.2. Standard checks run before preconditions

Preconditions never bypass validation/authentication. The server first determines whether the request is valid and the caller is authorized on the target. If the request would already fail for reasons other than success/412, return that normal error status; preconditions must not mask appropriate statuses or leak resource existence.

Examples:

- Malformed JSON body => `400` per contract, even if `If-Match` is stale.
- Unauthorized caller => `403`/`404` per policy, never `412` leaking the ETag.
- Valid request, visible resource, mismatched `If-Match` => `412`.

### 13.3. `If-Match` across PUT, PATCH, and DELETE

~~~http
PATCH /orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"note":"Customer confirmed"}
~~~

~~~http
DELETE /orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
~~~

Version preconditions prevent PATCHing a stale snapshot or DELETing a resource modified by another client. The server must enforce the precondition on the **exact target resource** within an atomic delete/update transaction.

### 13.4. If-Match and external side effects outside the database

If updating an Order also publishes to a message broker or calls Payment:

- Execute compare-and-swap and commit resource state before publishing events.
- Use a transactional outbox or post-commit publishing so events are never emitted on rolled-back transactions.
- For external side effects outside the database transaction, add idempotency/deduplication and sagas/compensation where needed.
- Never call Payment before knowing the `If-Match` update won; if the DB returns 412 afterward, payment side effects may have already fired.

Conditional requests prevent lost updates on the guarded resource; they **do not create distributed transactions** across your whole system.

## 14. Client receives 412: reload, merge, or prompt the user

A `412` response is not a transient network glitch. It means **the client's snapshot is no longer current**. The client must handle it per business rules.

### 14.1. Conflict resolution flow

~~~mermaid
flowchart TD
    A["PUT/PATCH/DELETE + If-Match ETag(v)"] --> B{"HTTP response"}
    B -->|2xx| C["Save result + new ETag"]
    B -->|412| D["GET latest representation + ETag"]
    B -->|428| E["Missing precondition: GET + build If-Match"]
    B -->|409| F["Domain conflict: handle business rule"]
    D --> G{"Safe merge policy exists?"}
    G -->|Yes| H["Rebase intent onto latest snapshot"]
    H --> I["Send update with new ETag\nbounded retry"]
    G -->|No| J["Show diff / ask user to choose"]
    E --> I
~~~

### 14.2. Never resend the exact same request with the same ETag

Example:

~~~http
PUT /orders/ORD-682
If-Match: "order-v7"
~~~

The server is already at `v8`. Resending the identical request keeps getting `412`. A retry loop keeping the stale snapshot can never turn a false precondition true—it only adds load and creates error loops.

### 14.3. Rebase intent instead of replaying old bodies

Suppose Client A edits `note`, while Client B changes `status`. If the domain confirms both fields are independent and B altered no shared invariant, server/client can merge:

~~~text
Snapshot v7:
  status = PENDING
  note   = "Awaiting confirmation"

Client A intent:
  note = "Customer called"

Latest v8 after Client B:
  status = APPROVED
  note   = "Awaiting confirmation"

Rebased result:
  status = APPROVED         (preserve latest change)
  note   = "Customer called" (apply A's intent)
~~~

Client A GETs `v8`, merges per domain rules, and sends the new body with `If-Match: "v8"`. Not all fields auto-merge: competing edits to `status`, account balances, inventory quantities, or approval states generally require user/workflow resolution.

### 14.4. Bounded retries after rebasing

When auto-merge is supported by the domain:

- Allow only a small attempt cap per API/SLA.
- Each attempt must use the **latest ETag** just read.
- Enforce an overall deadline and backoff/jitter under high contention.
- If `412` persists, stop and surface the conflict to the caller.
- Never use rebasing to bypass validation or state machines.

Never blindly "GET latest and replay the old body" on arbitrary resources; doing so silently overwrites the exact concurrent edit `If-Match` just caught.

## 15. `If-Match` does not replace idempotency

Optimistic concurrency and idempotency answer two distinct questions:

| Mechanism | Question |
| --- | --- |
| `If-Match` | Is the resource still at the version I read? |
| Idempotency key (API-specific) | Was this exact logical operation already processed earlier? |
| HTTP method idempotency | Does repeating identical request semantics create extra side effects per HTTP contract? |

### 15.1. Ambiguous outcome after timeout

Client sends:

~~~http
PUT /orders/ORD-682
If-Match: "v7"
~~~

The server commits `v8`, yet the response drops on the network. The client times out not knowing whether:

- The server never received the request.
- The server received it yet didn't commit.
- The server committed yet the response vanished.

If the client retries with the same `If-Match: "v7"`, the server returns `412` because the client's own first request bumped the version. **A 412 on retry does not necessarily mean the original operation failed.**

### 15.2. Resolving ambiguous outcomes

1. GET the latest resource from origin / revalidate caches.
2. Compare current state against the intended change and operation metadata.
3. If state matches the intended outcome, conclude the logical operation succeeded per business contract.
4. Otherwise, handle conflict/compensation or prompt the caller.
5. If the API supports idempotency keys, send the same key for the **same logical operation** per contract; the server deduplicates and returns the stored outcome.

Idempotency keys require defined scopes, retention windows, request fingerprinting, and mismatch handling when reused with different bodies. This is an API-specific contract; never assume servers support it automatically.

### 15.3. PUT is idempotent, yet conditional retries can still return 412

HTTP defines `PUT` as idempotent in intended effect. Yet the second attempt's status code can differ from the first because the precondition changed after the first succeeded. **Idempotency does not guarantee identical status codes across repeats**, nor does it replace mechanisms verifying logical operation outcomes.

## 16. Cache revalidation vs. optimistic concurrency: two different goals

`ETag` participates in both cache validation and concurrent updates, yet **the conditional header dictates semantics**:

| Use case | Request header | Result when validator matches |
| --- | --- | --- |
| Cache GET body | `If-None-Match` | `304 Not Modified`; reuse cached body |
| Conditional update | `If-Match` | Method executes if strong match |
| Create-if-absent | `If-None-Match: *` | Create only if resource does not exist |
| Conditional range | `If-Range` | Return byte range if validator matches, else full body |

### 16.1. `Cache-Control: no-cache` when reloading after 412

If the client uses a cache or passes through intermediaries, a GET after `412` must avoid receiving a stale unvalidated representation. Send:

~~~http
GET /orders/ORD-682 HTTP/1.1
Cache-Control: no-cache
Accept: application/json
~~~

`no-cache` instructs caches to revalidate before reusing stored responses; it does **not** mean "do not cache." `no-store` has distinct semantics barring storage altogether. Sensitive data APIs may return `Cache-Control: private, no-store`, while privately cacheable APIs rely on validators. Choose per data sensitivity and architecture.

### 16.2. Stale cache must never supply an ETag for writes

If a cache serves `v7` while origin moved to `v8`, sending `If-Match: "v7"` gets safely rejected with 412. Clients must never strip `If-Match` to "push the update through." Revalidate/re-GET and merge cleanly.

### 16.3. `Vary`, private data, and ETag

Representations may differ across users/tenants. If caches fail to isolate request dimensions, one user can receive another's body/ETag. For responses tied to authorization/cookies:

- Choose `Cache-Control: private` or `no-store` per threat model.
- Configure `Vary` accurately when request headers alter representations; avoid careless `Vary: Cookie` if it causes bad cardinality/behavior.
- Never treat ETag as a permission boundary; servers still authorize every GET/PUT.
- Never allow shared caches to serve one tenant's private representation to another.

## 17. Cookies, CSRF, and CORS: never confuse with If-Match

Cookies carry state/credentials browsers automatically send under domain/path/SameSite rules. ETags are representation validators. Both can appear on the same request yet **never substitute for one another**.

### 17.1. Cookies are not version tokens

~~~http
Cookie: SESSION=...
If-Match: "order-v7"
~~~

Cookies identify sessions under the authentication model; `If-Match` guards resources against stale-snapshot writes. Never store ETags in session cookies expecting automatic optimistic concurrency. Conversely, knowing an ETag proves zero session ownership.

### 17.2. If-Match is not CSRF protection

When browsers automatically attach session cookies on state-changing requests, CSRF threats still require:

- Appropriate `SameSite` cookie policies.
- CSRF tokens / Origin validation per architecture.
- Accurate CORS configuration.
- Authentication/authorization and content-type/request-shape verification.

`If-Match` adds an extra precondition, yet attackers may still read ETags via GET in certain contexts or exploit endpoints lacking token checks. **Never use ETag instead of CSRF tokens.**

### 17.3. Browser JavaScript reading ETag and sending If-Match

When a browser app calls a cross-origin API:

~~~http
Access-Control-Expose-Headers: ETag
Access-Control-Allow-Headers: If-Match, Content-Type
~~~

The server must expose `ETag` for JavaScript to read the response header and allow `If-Match` in CORS preflight. Headers above are illustrative; origin allowlists, credentials mode, methods, and preflight responses must align with security policy. Never use `Access-Control-Allow-Origin: *` alongside credentials.

## 18. Observability: tracking conflicts without triggering retry storms

Rising `412` counts can mean high concurrent editing, UIs holding stale snapshots too long, clients forgetting to update ETags after success, or unstable server ETags.

### 18.1. Recommended metrics

| Metric | Suggested labels | Purpose |
| --- | --- | --- |
| `http.client.precondition_failed` | dependency, operation, route template | Measures stale update rate |
| `http.client.precondition_required` | dependency, operation | Detects client paths missing `If-Match` |
| `http.client.update.success` | dependency, operation | Tracks success rate |
| `http.client.update.conflict_resolution` | outcome=merged/manual/abandoned | Tracks UX and contention |
| `http.client.etag.missing` | dependency, operation | Flags responses omitting validators |
| `http.client.etag.weak` | dependency, operation | Flags APIs emitting weak tags on writes |
| `http.client.update.ambiguous` | dependency, operation | Timeouts/resets after sending writes |
| `http.client.update.retry` | reason, attempt bucket | Detects retry amplification |
| `http.client.update.latency` | dependency, operation | Tracks update latency |

Never place raw ETags, resource IDs, tenant IDs, or user IDs into metric labels; high cardinality leaks metadata. Use route templates and dependency aliases.

### 18.2. Safe structured log

~~~json
{
  "event": "conditional_update_rejected",
  "dependency": "orders",
  "operation": "updateOrder",
  "route": "/api/orders/{id}",
  "reason": "PRECONDITION_FAILED",
  "expectedValidatorPresent": true,
  "responseStatus": 412,
  "policyVersion": "orders-api-v3",
  "traceId": "trace-example-682"
}
~~~

Never log full request bodies containing PII or raw cookies/auth tokens. Raw ETags are normally non-secret, yet logging whether a validator existed and whether it was weak usually suffices.

### 18.3. Alerts and investigation

- 412 spike after client deploy => check whether clients save new ETags alongside matching bodies.
- 428 spike => a client path omitted preconditions or API policy changed.
- 412 spike on one hot tenant/resource => real contention; consider batching/locking/UX changes.
- Weak ETag spike => inspect representation negotiation/ETag generator.
- Update timeouts followed by 412 => prior requests likely committed while responses dropped; inspect ambiguous outcomes.
- High 412 plus rising retries => break retry loops and fix conflict resolution.

Never crank up retry counts to "reduce 412s"; that usually worsens contention.

## 19. Parsing entity-tags per HTTP syntax

Entity-tags are not freeform strings handled safely by `split(",")` or `replace("\"", "")`. HTTP syntax allows characters inside opaque tags that naive parsers misread; header lists can mix multiple tags or wildcards.

### 19.1. Valid forms to distinguish

~~~http
If-Match: "v7"
If-Match: "v6", "v7", "v8"
If-Match: *
If-Match: W/"v7"
~~~

| Form | Interpretation |
| --- | --- |
| `"v7"` | One strong entity-tag |
| `"v6", "v7"` | List; matching any single tag satisfies strong match |
| `*` | Resource has a current representation |
| `W/"v7"` | Weak tag; never strong-matches for `If-Match` |
| Empty/malformed list | Reject via HTTP parser/API validation |

### 19.2. Why manual comma splitting breaks

Opaque tags permit commas inside quoted values under entity-tag grammar. Thus:

~~~http
ETag: "revision,blue"
~~~

must never be split into two tags by a naive parser. HTTP frameworks/servlet containers parse header fields at the transport layer, yet applications must still use entity-tag-grammar-aware parsers to evaluate conditions rather than applying simple regexes to raw strings.

### 19.3. Preserve quoted values verbatim

Client:

- Store ETag exactly as returned in the response header.
- Never add or strip quotes.
- Never strip `W/`.
- Never percent-decode or parse opaque values into numbers unless specified by contract.
- Send the validator only for the matching target resource.

Server:

- Compare strong entity-tags per RFC 9110.
- Weak tags never strong-match.
- List semantics are OR.
- Wildcard semantics check existence.
- Malformed syntax must never silently degrade into a weaker check.

## 20. Reference server algorithm for PUT with If-Match

An order update API can follow this state machine:

~~~text
1. Parse request line, headers, content type and body
2. Authenticate principal
3. Resolve target resource within caller's tenant scope
4. Authorize operation on that resource
5. Validate domain command/body
6. Read and parse If-Match according to HTTP entity-tag grammar
7. If API requires it and header is absent -> 428
8. Evaluate strong comparison / wildcard existence
9. If precondition is false -> 412, no mutation
10. Apply mutation with atomic database version predicate
11. Commit
12. Build selected representation and strong ETag for new state
13. Return 200/204 with ETag
~~~

Steps 8–10 must connect through an **atomic compare-and-swap**. If the server compares ETag at step 8 yet omits the version predicate at step 10, another transaction can mutate the resource in between.

### 20.1. Example response on successful update

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v8"
Cache-Control: private, no-cache

{"id":"ORD-682","status":"APPROVED","version":8}
~~~

### 20.2. Example response on stale precondition

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/stale-version",
  "title": "The resource has changed",
  "status": 412,
  "detail": "Fetch the current representation before updating."
}
~~~

The server may include the current ETag/representation in the error payload if policy allows and the caller is authorized. Clients should still confirm via GET when full data is needed; never assume every 412 includes the current ETag.

### 20.3. Missing If-Match header: 428 per API contract

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/precondition-required",
  "title": "An If-Match header is required",
  "status": 428
}
~~~

`428` does not mean clients should slap on `If-Match: *` to bypass it. Clients must fetch the representation and send a concrete validator when preventing lost updates.

### 20.4. Wildcard If-Match means something else

~~~http
DELETE /orders/ORD-682 HTTP/1.1
If-Match: *
~~~

This condition only ensures the target resource has a current representation at evaluation time. If another client updated the resource's contents yet it still exists, wildcard still matches. When business rules require deleting strictly the revision you read, send the exact strong ETag.

## 21. Concurrency testing: two clients, one ETag

Unit tests asserting string headers do not prove database updates are atomic. You need integration tests hitting a **real server + database in a test environment** (or matching database container) so two genuine requests race on the same version.

### 21.1. Two-client concurrent read scenario

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Orders API + DB
    A->>S: GET /orders/ORD-682
    S-->>A: ETag "v7"
    B->>S: GET /orders/ORD-682
    S-->>B: ETag "v7"
    par Concurrent updates
        A->>S: PUT If-Match "v7" status=APPROVED
        B->>S: PUT If-Match "v7" status=CANCELLED
    end
    S-->>A: 200/204 + ETag "v8"
    S-->>B: 412 Precondition Failed
    Note over S: Only one mutation commits
~~~

Response order between A and B can flip. Assertions needed:

- Both initial GETs receive the same strong ETag.
- Both updates send that exact ETag.
- **Exactly one** update succeeds.
- **Exactly one** update receives `412`.
- Database version increments strictly once.
- Final state matches the winner's mutation completely; zero field mixing from the loser.
- Zero external side effects (events/payments) from the loser.

### 21.2. JUnit precondition logic test

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderPreconditionTest {
    @Test
    void sameVersionAllowsOneCompareAndSwap() {
        VersionedStore store = new VersionedStore(
                "ORD-682", "PENDING", 7);

        boolean first = store.compareAndSet(
                7, "APPROVED");
        boolean second = store.compareAndSet(
                7, "CANCELLED");

        assertTrue(first);
        assertFalse(second);
        assertEquals("APPROVED", store.status());
        assertEquals(8, store.version());
    }
}
~~~

`VersionedStore` is a fake/in-memory model demonstrating compare-and-swap; this unit test **does not replace integration tests** against a real database/transaction. It checks expected-version logic, not SQL/JPA isolation or HTTP status mapping.

### 21.3. Barrier-based concurrent integration test

JUnit pseudocode:

~~~java
var a = gateway.get("ORD-682");
var b = gateway.get("ORD-682");
assertEquals(a.etag(), b.etag());

var start = new CountDownLatch(1);
var pool = Executors.newFixedThreadPool(2);

var futureA = pool.submit(() -> {
    start.await();
    return gateway.update("ORD-682", a,
            new UpdateOrder("APPROVED", "A"));
});
var futureB = pool.submit(() -> {
    start.await();
    return gateway.update("ORD-682", b,
            new UpdateOrder("CANCELLED", "B"));
});

start.countDown();
var resultA = futureA.get();
var resultB = futureB.get();

assertEquals(1, countSuccess(resultA, resultB));
assertEquals(1, countPreconditionFailed(resultA, resultB));
assertEquals(8, repository.findVersion("ORD-682"));
~~~

This is **pseudocode**: `gateway.update` must return an outcome capturing both 2xx and 412 rather than throwing on 412; the executor must be shut down in `finally`/try-with-resources per Java version; the repository query reads the version after both futures finish. Tests must use a barrier so both clients contend simultaneously instead of running sequentially and pretending contention occurred.

### 21.4. Negative and boundary test matrix

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | GET returns strong ETag | Client stores exact raw tag |
| 2 | GET returns weak ETag; update needs `If-Match` | Client refuses to treat weak token as strong |
| 3 | `If-Match` matches single strong tag | Update succeeds |
| 4 | `If-Match` stale tag | 412, DB unchanged |
| 5 | `If-Match` list with one matching tag | Condition succeeds per OR |
| 6 | `If-Match` list with zero matching tags | 412 |
| 7 | `If-Match` weak tag | Never strong-matches; 412 |
| 8 | `If-Match` wildcard, resource exists | Existence condition passes |
| 9 | `If-Match` wildcard, resource missing | Condition fails; normal resource visibility semantics apply |
| 10 | Missing `If-Match` when required by API | 428 |
| 11 | Malformed `If-Match` | 400 per parser/API contract |
| 12 | `If-Match` valid yet domain transition forbidden | 409 |
| 13 | Unauthorized caller guessing valid tag | 403/404 per policy; never leaks ETag |
| 14 | Conflicting `If-Match` + `If-Unmodified-Since` | `If-Match` takes precedence |
| 15 | PUT succeeds with new ETag | Client updates snapshot and tag together |
| 16 | PUT commits yet response drops | Client GETs/resolves ambiguous outcome |
| 17 | Retry with old ETag after commit | May receive 412; never conclude original op failed |
| 18 | Two clients update concurrently with same tag | One succeeds, one 412 |
| 19 | DELETE with stale ETag | 412, resource remains |
| 20 | PATCH with stale ETag | 412, no mutation |
| 21 | GET with matching `If-None-Match` | 304, not 412 |
| 22 | Cache serves stale body/tag | Origin rejects write; client revalidates |
| 23 | ETag differs across language variants | Cache/representation semantics stay accurate |
| 24 | Client forgets to update ETag after success | Test catches subsequent update failing stale |
| 25 | Update emits event then DB rolls back | Zero invalid external side effects |

### 21.5. Verifying database atomicity

Never assert only HTTP statuses. After two competing requests complete, query in a fresh transaction:

- Version rose from `7` to `8`, never `9`.
- Exactly one event/outbox row exists.
- Fields were not clobbered by the loser.
- Audit logs record which request committed and which hit precondition failure.
- With tenant isolation, another tenant's row cannot be updated by guessing IDs/ETags.

With JPA `@Version`, tests must commit real transactions; running methods inside a single test transaction may defer optimistic lock checks until flush/commit.

## 22. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| PUT/PATCH/DELETE lacking version preconditions | Silent lost updates | Strong ETag + `If-Match` or equivalent versioning |
| Sending weak ETag in `If-Match` | Fails strong comparison | API emits strong validators for writes |
| Stripping `W/` or quotes before sending | Alters semantics/opaque tags | Preserve raw ETag |
| Parsing ETag into integer and incrementing | Client assumes format/version rules | Server issues new tag after commit |
| Using `If-Match: *` instead of exact version | Checks existence only | Send exact tag obtained from GET |
| Splitting entity-tag list via `split(",")` | Breaks quoted opaque values | HTTP parser/grammar-aware implementation |
| Sending resource A's ETag for resource B | Precondition targets wrong resource | Bind snapshot/tag to resource URI and tenant |
| Taking body from cached v7 and tag from v8 | Legitimizes stale snapshot | Store body and validator in one snapshot |
| Dropping `If-Match` after receiving 412 | Overwrites concurrent updates | GET latest, rebase, or prompt user |
| Retrying identical request and ETag endlessly | Endless 412 retry storm | Stop; re-read and merge within bounds |
| Mapping all 409/412 to one error | Loses HTTP vs. business conflict distinction | Separate precondition failures from domain conflicts |
| Mapping every optimistic-lock exception to 412 | Confuses DB/business conflicts | Map only genuine stale `If-Match` cases |
| Checking ETag in Java before unconditioned UPDATE | TOCTOU race | SQL compare-and-swap / JPA `@Version` |
| Committing DB and firing event pre-commit | Side effects leak on rollback | Transactional outbox / after-commit hooks |
| Returning new ETag before commit | Client gets validator for uncommitted state | Emit only after commit succeeds |
| Returning 412 to unauthorized caller | Resource enumeration/ETag leak | Run auth/visibility checks before preconditions |
| Responding 428 and client sending `If-Match: *` | Fails version protection | GET current representation and obtain strong ETag |
| Treating 304 as 412 | Broken cache handling | 304 reuses cached body; 412 fails write precondition |
| Treating ETag as cookie/session/authorization | Bypasses access control | Independent authentication/authorization |
| Treating `If-Match` as CSRF defense | Browser sessions remain CSRF-vulnerable | CSRF tokens/Origin/SameSite/CORS policies |
| Shared cache keying without tenant variants | Leaks representations and validators across tenants | `private`/`no-store`/`Vary`/proper cache keys |
| Forwarding `If-Match` across foreign-origin redirects | Validator/credentials hit wrong resource | Explicit redirect policy; never auto-follow writes |
| Forgetting to update ETag after 200/204 | Next request fails stale | Save new ETag or re-GET |
| Treating timeout as guaranteed uncommitted | Duplicate/confusing retries | Handle ambiguous outcome via idempotency/read-after-write |
| 1-second `Last-Modified` for high concurrency | Misses sub-second updates | Strong ETag/revision |
| Hash-based ETag ignoring variants | Validator mismatches selected representation | Consistent ETag + `Vary`/variant policy |
| Logging raw cookies/tokens/bodies to debug 412 | Information disclosure | Log route, status, reason, correlation metadata |
| Running sequential calls and calling it a concurrency test | Fails to trigger real races | Barriers + concurrent requests + DB assertions |
| Asserting only HTTP 412 in tests | DB could still have mutated before erroring | Assert final version/row/events unchanged |

### 22.1. Client code-review checklist

- [ ] Does GET retrieve body and ETag from the **same response/snapshot**?
- [ ] Does the API emit strong ETags for operations requiring `If-Match`?
- [ ] Does the client preserve tags verbatim without stripping quotes/weak prefixes or incrementing?
- [ ] Are ETags bound strictly to resource URI, tenant, and representation?
- [ ] Do PUT/PATCH/DELETE send `If-Match` per contract?
- [ ] Is `412` distinguished from `409`, `428`, `304`, `401/403`, and network exceptions?
- [ ] After success, does the client update its ETag or re-GET?
- [ ] After `412`, does the client avoid retrying the same request with the stale tag?
- [ ] Does conflict resolution have an explicit merge policy or user prompt?
- [ ] Are timeouts after write submission handled as ambiguous outcomes?
- [ ] Do retries enforce bounded attempts/deadlines without stripping conditional headers?
- [ ] Does cache revalidation guarantee a fresh snapshot before rebasing?
- [ ] Are cookies/authentication handled independently of ETag/`If-Match`?
- [ ] Are redirects on write requests tightly restricted?
- [ ] Are logs free of raw cookies, credentials, and sensitive payloads?

### 22.2. Server code-review checklist

- [ ] Does ETag accurately validate the selected representation and change whenever relevant state changes?
- [ ] Are strong/weak semantics preserved with `If-Match` using strong comparison?
- [ ] Does `If-Match` list use OR, and wildcard check existence only?
- [ ] Does header parsing honor entity-tag grammar rather than arbitrary string splitting?
- [ ] Are preconditions evaluated in RFC order?
- [ ] Are authentication, authorization, and resource visibility never bypassed or leaked?
- [ ] Do precondition-mandated APIs return `428` when missing?
- [ ] Do stale preconditions return `412` with **zero mutation**?
- [ ] Does compare-and-swap live inside an atomic DB update or JPA `@Version`?
- [ ] Is the new ETag emitted only after commit?
- [ ] Do external side effects use outbox/idempotency/compensation appropriately?
- [ ] Are `409` domain conflicts kept distinct from `412` precondition failures?
- [ ] Are `304` cache revalidations never confused with write conflicts?
- [ ] Does CORS expose `ETag` and allow `If-Match` for approved origins?
- [ ] Does a concurrency integration test prove strictly one concurrent update wins?

## 23. Hands-on lab: protecting Order updates from lost updates

**Task:** build an Orders API client and a test server with optimistic locking. Two users can concurrently read/edit an order; the system must detect stale snapshots and prevent one update from silently overwriting the other.

### 23.1. HTTP contract

~~~text
GET /api/orders/{id}
  200 application/json
  ETag: strong entity-tag

PUT /api/orders/{id}
  If-Match: strong ETag from the GET response
  200 or 204 + new ETag on success
  412 if the validator is stale
  428 if If-Match is required but absent
  409 if domain state transition is invalid

DELETE /api/orders/{id}
  If-Match: strong ETag from the current representation
  204 on success
  412 if resource has changed
~~~

This is the lab contract; not every REST API must return identical response bodies or mandate `If-Match` on every method. Servers must clearly document which operations require preconditions.

### 23.2. Schema and ETag policy

~~~sql
CREATE TABLE orders (
    id          VARCHAR(64) PRIMARY KEY,
    tenant_id   VARCHAR(64) NOT NULL,
    status      VARCHAR(32) NOT NULL,
    note        VARCHAR(500),
    version     BIGINT NOT NULL,
    updated_at  TIMESTAMP NOT NULL
);
~~~

Illustrative policy:

- GET generates an opaque strong ETag from the row's revision, e.g., `"order-v7"`.
- Every mutation changing the selected representation increments `version`.
- PUT requires `If-Match` and runs `UPDATE ... WHERE version = expected`.
- Updating one row emits the new ETag.
- Zero rows: distinguish missing/unauthorized from stale version within tenant scope.

If the representation varies by locale/projection/`Accept`, add variant semantics or pin a fixed representation for the update API.

### 23.3. Stage A — Client fetches snapshot

1. Call GET via JDK `HttpClient`, `RestClient`, or `WebClient`.
2. Parse DTO.
3. Extract ETag from that exact response.
4. Reject if ETag is missing or weak on an API requiring strong validators.
5. Store `VersionedOrder(dto, etag)` scoped by resource/tenant.

**Verification:** `version=7` body travels with `ETag: "order-v7"`; never pair request A's body with request B's tag.

### 23.4. Stage B — Conditional update

1. User modifies `status`/`note` on the snapshot.
2. Send PUT/PATCH with the captured `If-Match`.
3. On success, update snapshot/tag.
4. On `412`, surface conflict or GET latest and merge per domain policy.
5. On `428`, inspect which client path skipped GET/ETag.
6. On `409`, display domain state error without mistaking it for a stale validator.

### 23.5. Stage C — Trigger real contention

1. Seed an Order at version 7.
2. Both Client A and B GET before updating; verify both receive `"order-v7"`.
3. Use a barrier to fire two concurrent PUTs carrying the same `If-Match`.
4. A sends `status=APPROVED`; B sends `status=CANCELLED`.
5. Assert one request succeeds and one returns `412`.
6. Query DB after both transactions finish: version is 8, final state matches winner.
7. Verify outbox/events contain strictly one event from the winner.

Do not assume A always wins; the scheduler/database may pick B. Tests should assert only **one success + one 412**.

### 23.6. Stage D — Conflict resolution

Test two cases:

- **Disjoint fields:** A edits note, B edits status. If permitted by domain, A GETs latest, merges note intent, and sends with the new ETag.
- **Same field:** A and B both edit status to conflicting values. Never auto-merge; return conflict for user/workflow resolution.

Repeat contention multiple times; cap rebase attempts and total deadline. If `412` persists, stop.

### 23.7. Stage E — Cache, cookies, and ambiguous outcomes

- Send GET with `If-None-Match` to verify 304 and ensure the client uses the right cached body.
- After `412`, send GET with `Cache-Control: no-cache` to revalidate.
- If a browser uses session cookies, keep CSRF protections; never treat `If-Match` as a CSRF token.
- Simulate server committing while resetting the response; client re-GETs to determine state rather than assuming timeout means rollback.
- If the API supports idempotency keys, repeat with identical key and body; then retry same key with different body to verify server rejection per contract.

### 23.8. Acceptance report

| Item | Result |
| --- | --- |
| GET returns strong ETag | PASS/FAIL |
| Client retains body + ETag in same snapshot | PASS/FAIL |
| PUT with valid `If-Match` | PASS/FAIL |
| Stale PUT returns 412 with zero mutation | PASS/FAIL |
| Missing `If-Match` returns 428 if policy requires | PASS/FAIL |
| Weak ETag rejected for updates | PASS/FAIL |
| Wildcard/list semantics | PASS/FAIL |
| SQL/JPA atomic version check | PASS/FAIL |
| Two clients sharing tag: one succeeds, one 412 | PASS/FAIL |
| DB version increments strictly once | PASS/FAIL |
| Side effects emitted solely from winner | PASS/FAIL |
| 412 reloads/rebases or prompts manual conflict | PASS/FAIL |
| Timeout ambiguous outcome handled | PASS/FAIL |
| 304 cache revalidation kept distinct from 412 update | PASS/FAIL |
| Cookie/CSRF/CORS policies maintained | PASS/FAIL |
| Logs/metrics expose zero secrets | PASS/FAIL |

**Pass criteria:** real-database concurrency tests prove zero lost updates; clients send matching-snapshot strong ETags, handle 412 semantically, and never drop preconditions to "make it pass."

## 24. Self-check questions

1. What is a lost update, and why can a PUT returning 200 still silently destroy another client's edit?
2. What condition does a conditional request express before the server executes the method?
3. What is an ETag, and why should clients treat opaque tags as uninterpreted values?
4. Distinguish strong ETags and weak ETags via the `W/` syntax.
5. Why does `If-Match` use strong comparison?
6. Can a weak ETag strong-match a strong ETag sharing the same opaque value?
7. Why must clients never manually strip `W/` or quotes?
8. What does `If-Match` with a single tag mean?
9. Does `If-Match` with multiple tags use AND or OR semantics?
10. What does `If-Match: *` protect, and what does it fail to protect?
11. Why does wildcard never replace a specific strong ETag in optimistic locking?
12. If `If-Match` fails to match, what is the standard status code?
13. At which semantic layer does `412` differ from `409`?
14. When is `428` used, and which RFC defines it?
15. How does `304 Not Modified` differ from `412 Precondition Failed`?
16. Does `If-None-Match` use weak or strong comparison?
17. Why is `If-None-Match: *` useful for create-if-absent?
18. What is the precedence order between `If-Match` and `If-Unmodified-Since`?
19. Why can `Last-Modified`/`If-Unmodified-Since` miss two updates occurring within the same second?
20. Can resource A's ETag be used to update resource B?
21. Why must body and ETag reside in the same snapshot/versioned object?
22. After a successful PUT, how should the client handle the new ETag?
23. If a success response drops after the server commits, why can't the client conclude the update failed?
24. Why can retrying the same request with the old ETag return 412 after the first attempt already committed?
25. Does an idempotent PUT mean every repeat receives the exact same status code?
26. Which two distinct problems do idempotency keys and `If-Match` solve?
27. After 412, when is auto-merging fields safe vs. requiring user resolution?
28. Why shouldn't clients automatically GET latest and replay the entire old body?
29. Which `Cache-Control` directive can a client send to force cache revalidation when reloading after 412?
30. How does `no-cache` differ from `no-store`?
31. Can ETag serve both cache validation and concurrent updates? Which header chooses the semantics?
32. How does `Vary` relate to ETag when representations differ by `Accept-Language`?
33. Why must shared caches never serve one tenant's body/ETag to another tenant?
34. How do cookies and ETags differ in purpose?
35. Why is ETag neither a session cookie nor an authorization token?
36. Why does `If-Match` not replace CSRF tokens?
37. Which CORS response header does browser JavaScript need to read `ETag`?
38. Which request header must CORS preflight allow for clients to send conditional updates?
39. Why must `Access-Control-Allow-Origin: *` never be used with credentials?
40. Why does checking ETag in Java before updating the DB fail to prevent TOCTOU races?
41. How does SQL `UPDATE ... WHERE version = :expected_version` guard concurrency?
42. When a SQL update affects zero rows, why must the server distinguish stale version from missing/unauthorized resources?
43. How does JPA `@Version` enforce optimistic locking, and how can conflicts surface at flush/commit?
44. When should an optimistic lock failure map to 412 vs. 409 per API contract?
45. Why should new ETags be emitted only after transaction commit?
46. If updating an Order also emits events/calls Payment, why are transactional outboxes or after-commit hooks required?
47. Why must servers parse entity-tag lists per grammar rather than `split(",")`?
48. If two clients read `"v7"` and update concurrently, what must the integration test assert?
49. Why does a unit test using a fake compare-and-swap not prove real SQL/JPA transactions are atomic?
50. Which scenarios warrant returning 428, 412, 409, 304, or 401/403 instead of collapsing into one generic error?

## 25. Official references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method semantics, ETag (`8.8.3`), conditional requests (`13`), If-Match (`13.1.1`), precondition evaluation (`13.2`), 412, and related statuses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, validators, conditional revalidation, and shared/private cache behavior.
- [RFC 6585 §3 — 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585#section-3): status 428 requiring conditional requests to prevent lost updates.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie semantics; distinguishing cookies from ETag/conditional request validators.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error responses such as 412/428 for APIs.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): building clients, send/sendAsync, redirects, and response lifecycles.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status codes, response headers, body handlers.
- [JDK 21 — HttpHeaders](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpHeaders.html): reading ETag/If-Match-related header values.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, ResponseEntity, retrieve/exchange, and status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client, retrieve/exchangeToMono, and response handling.
- [Spring Framework — HttpHeaders Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpHeaders.html): `getETag`, header constants, and entity metadata.
- [Spring Framework — HttpClientErrorException Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/HttpClientErrorException.html): typed client exceptions for 4xx responses.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `@Version` and optimistic locking semantics inside persistence contexts/transactions.
- [Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): browser preflight, allowed request headers, and exposed response headers.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, authorization, caching, and protecting state-changing API operations.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, SameSite, and Origin-based defenses.

**Conclusion:** `If-Match` is an HTTP precondition ensuring the server performs updates/deletes only when the selected representation still matches the **strong ETag** read by the client. On mismatch, `412 Precondition Failed` tells the client to reload and resolve the conflict; when an API requires preconditions yet none is sent, `428 Precondition Required` can be returned. This guarantee holds only when the server executes **atomic compare-and-swap** in the database and withholds external side effects until commit. Clients must keep body and ETag together as one snapshot, update tags after success, treat timeouts as ambiguous outcomes, and avoid blindly retrying stale versions. ETag/cache validators, cookies/sessions, and CSRF can coexist, yet each serves a distinct goal; **`If-Match` never replaces authorization, idempotency, or CSRF protection**.
