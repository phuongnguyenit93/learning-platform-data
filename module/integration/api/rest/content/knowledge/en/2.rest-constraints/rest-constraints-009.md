# Layered System with Proxies, Gateways, and Intermediary Caches

## 1. Lesson Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson explains how an API can operate across multiple intermediary layers while clients still interact through a stable HTTP contract.

After this lesson, you should be able to:

- Explain the **layered system** constraint accurately and distinguish it from layering inside application source code.
- Distinguish the roles of forward proxies, reverse proxies, API gateways, and intermediary caches.
- Trace a request across layers, including when a response is returned from a cache without reaching the origin application.
- Identify how layers affect URIs, headers, caching, authentication, authorization, and error handling.
- Propose necessary integration tests with Java/Spring or equivalent technologies.

Examples center on a retail API: public product information can be cached; user-owned orders require different access and storage policies.

## 1. What Does Layered System Constrain?

In REST architecture, a **layered system** organizes components into layers so that a component does not need to see beyond the immediate layer it interacts with to know the full structure behind it.

A client calls a public API address. The component receiving the request directly may be a reverse proxy, a gateway, or a cache. The client does not need to know which application instance ultimately handles the request, or how many intermediary layers sit behind it.

For example:

~~~text
Client
  |
  | HTTPS: api.example.com
  v
Reverse proxy / edge cache
  |
  v
API gateway
  |
  v
API application
  |
  v
Data store
~~~

Responses travel back through the necessary layers. If a cache holds a reusable response, the path can end right at the cache without reaching the gateway and application.

This is an illustrative topology, not a mandatory layer count. A small system might use one reverse proxy in front of an application; another might use several layers. A single infrastructure product can also act simultaneously as proxy, gateway, load balancer, and cache.

### 1.1. Clients Depend on the Public Contract, Not Internal Topology

Clients need to know things such as:

- Public URIs of resources.
- Methods and payloads sent.
- Media types and schemas of received data.
- Status codes and error structures.
- Authentication mechanism and API usage conditions.

Clients should not have to know:

- Internal hostnames running the application.
- Port numbers of individual instances.
- Which deployment version a resource is currently routed to.
- Whether the cache sits before or after the gateway.
- How many active instances are running.

For instance, scaling from two instances to four should not force a mobile app to change the URL it calls.

However, "not needing to know" does not mean the system must hide every trace of infrastructure. Headers such as `Age`, trace info, or error responses may reveal intermediaries exist. The core point is that the client does not have to coordinate directly with the entire chain of components to complete a normal interaction.

### 1.2. Do Not Equate with Controller–Service–Repository

The structure:

~~~text
Controller → Service → Repository
~~~

is a way of organizing responsibilities inside application code. It is useful, yet by itself does not prove interactions among distributed components satisfy REST's layered system constraint.

Likewise, having many microservices does not automatically satisfy this constraint. If clients must discover internal services individually, pick instances, and orchestrate around deployment topology, independence between layers is weakened.

## 2. Common Intermediary Components

| Component | Primary Role | Who Usually Configures or Chooses It? |
|---|---|---|
| Forward proxy | Sends requests to external servers on behalf of clients | Client or client-side network |
| Reverse proxy | Represents server side, accepts public requests and forwards to backends | Service operator |
| API gateway | Enforces policies and routing at the API entry point | Platform/API provider |
| Shared cache | Stores and reuses responses for multiple clients when HTTP and policies allow | Service infrastructure or intermediaries |
| HTTP load balancer | Distributes requests across backends per policy | Service operator |

These names emphasize functions. They do not necessarily refer to separate machines or products.

In HTTP terminology, a gateway also has a technical meaning close to reverse proxy: it acts as a server on the receiving side and forwards requests to backend systems. "API gateway" in practice often refers additionally to API management capabilities such as authentication, rate limiting, and routing.

### 2.1. Forward Proxy

Example:

~~~text
Employee application
  → corporate proxy
  → api.example.com
~~~

The proxy sits on the outbound access side. It can enforce access policies, log connections, or forward requests.

With HTTPS, a forward proxy may establish a tunnel to carry encrypted traffic; that does not mean it can always read the method, headers, or JSON inside. Visibility or intervention depends on connection setup and TLS configuration.

### 2.2. Reverse Proxy

Example:

~~~text
Client → api.example.com → instance A or instance B
~~~

The client sees the public address; the reverse proxy picks a suitable backend.

Commonly combined capabilities include:

- Terminating public TLS connections.
- Routing by host or path.
- Load balancing and backend health checks.
- Limiting request size.
- Forwarding or normalizing certain headers.
- Caching responses when configured properly.

Terminating TLS at a reverse proxy describes only one network segment. If data needs protection between the proxy and the application, that leg must also be secured appropriately; never assume HTTPS at the public address covers the entire internal path.

### 2.3. API Gateway

Gateways commonly apply cross-cutting policies:

- Selecting backends by API and version.
- Authenticating caller credentials.
- Rate limiting or quota enforcement.
- Controlling request size and specific characteristics.
- Attaching trace metadata.
- Standardizing error responses at the entry point.

A gateway can reject a request before reaching the backend, for instance due to rate limits. In that case, the backend has no log of processing that request; investigation must examine gateway data.

A gateway should also not become the sole owner of all business rules if doing so forces every change through an overly complex central component.

### 2.4. Intermediary Cache

A shared cache can return a stored response to multiple clients, but only when storing and reusing comply with HTTP rules, configuration, and security requirements.

A CDN is an example of distributed infrastructure that can combine reverse proxying and caching across many locations. Not every response passing through a CDN is cached.

Distinguish:

- Private browser caches have private scope.
- Shared caches serve multiple callers.
- In-application caches store objects or query results under application-specific rules.

These three do not automatically share keys, lifetimes, or invalidation mechanisms. Clearing an in-application cache does not purge a response already stored in a proxy.

## 3. Benefits of Layering

### 3.1. Changing Deployment Behind a Stable Interface

An application can swap instances, upgrade, or change deployment layout while clients keep using the same public host and URI.

This independence holds only if the system avoids leaking internal addresses into elements clients must use, such as `Location`, pagination links, or result download URLs.

### 3.2. Centralizing Shared Policies

Gateways and reverse proxies can consistently enforce rate limits, request size limits, or traffic monitoring.

The benefit is reducing duplicated configuration across individual applications. The cost is clearly deciding which policies belong to infrastructure and which belong to the application.

### 3.3. Reducing Load When Caching Is Appropriate

A public product response can be reused by many clients, reducing requests and queries reaching the application.

Yet a cache hit is a benefit only when the response matches the right user, right variant, and is permitted to be reused. A fast response belonging to someone else is a severe bug.

### 3.4. Scaling or Protecting Individual Zones

Layers can scale and be hardened for their specific roles. For instance, a reverse proxy filters oversized requests before they consume application resources.

In return, each layer can add latency, configuration, network hops, and failure points. Layered system enables separation of responsibilities; it does not require adding layers just to make a diagram look complete.

## 4. Tracing a Request Through Proxy, Gateway, and Cache

Consider a public product resource whose representation is identical for all callers in this example:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

### 4.1. Cache Miss

A processing flow may look like:

1. Cache looks for a matching response, finding no copy allowed for reuse.
2. Request forwards to the gateway.
3. Gateway checks applicable policies and picks a backend.
4. Application reads the product and builds the response.
5. Response flows back through the layers.
6. Cache stores the response if eligible and returns it to the client.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"

{
  "id": 42,
  "name": "Thermos bottle",
  "price": 125000,
  "currency": "VND"
}
~~~

This example assumes price and all fields are public, independent of account, tenant, or private promotions.

`public` indicates the response may be stored by shared caches per applicable rules; it does not force every cache to store it. `max-age=60` establishes a 60-second freshness lifetime under this policy.

### 4.2. Cache Hit

Another client requests the same representation while the stored copy is still fresh. The cache can return the response without calling the application.

A response from a shared cache may include:

~~~http
Age: 18
~~~

`Age` states the estimated age of the response per HTTP caching rules, in seconds; it is not a cache-hit counter.

In this situation:

- The backend does not necessarily receive a new request.
- Backend logs do not reflect total client traffic.
- Cache hit/miss rates and traffic must be measured at intermediary layers.
- What the client sees is a copy permitted for reuse, not necessarily the latest database row.

### 4.3. Stored Copy Needs Revalidation

Once the response is no longer fresh, the cache can check with a validator:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-42-v7"
~~~

If the representation has not changed per the validator, the application can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=60
~~~

The `304` response has no body. The cache uses the received information to update metadata and reuse its stored body per HTTP rules.

Two exchanges must be distinguished:

- The cache may send a conditional request to the origin and receive `304`.
- If the original client sent no precondition, the cache can return `200` with its stored body to the client after revalidating.

Therefore, never forward every `304` from origin to every client mechanically. Client request conditions and what representation the client already holds must be handled accurately.

## 5. Cache Keys and Response Variants

Caches must identify which requests may share a representation. The baseline is typically method and target URI, combined with variants indicated by `Vary` or configuration policies.

Consider these requests:

~~~text
GET /products?page=1&size=20
GET /products?page=2&size=20
GET /products?page=1&size=50
~~~

They do not share the same URI and can carry different pages of data. If cache configuration strips meaningful query parameters, clients may receive the wrong page.

Likewise, identical paths under two hosts or two tenants must never be treated arbitrarily as the same resource.

### 5.1. Vary Indicates Which Headers Affect the Representation

If the API localizes content by language:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept-Language: vi
~~~

The response might include:

~~~http
Content-Language: vi
Vary: Accept-Language
~~~

Caches must consider the header values named in `Vary` when selecting stored entries. If the response also varies by `Accept`, design media-type differentiation accordingly.

`Vary` does not replace the full cache policy and cannot fix a misconfigured custom cache key. Both the application and infrastructure must agree on which factors change representations.

In particular, `Vary` is not an authorization mechanism. Adding `Vary: Authorization` is not enough to prove personal data is safe for a shared cache to store.

### 5.2. Do Not Assume Every Header or Cookie Is Automatically Keyed

An application might compute per-account pricing while caching solely by URI. Two users calling the same URI would then risk receiving each other's inappropriate response.

Conversely, keying blindly on every header causes variants to explode and lowers cache effectiveness.

Clarify explicitly:

1. Is this resource public?
2. Which factors genuinely change the content?
3. May a shared cache store this response?
4. Does the reuse policy satisfy authorization and freshness requirements?

HTTP imposes specific restrictions on shared caches when requests carry `Authorization`, along with explicit directives enabling storage under specific conditions. Do not replace those rules with assumptions like "having a token means caches never store" or "returning 200 means cacheable."

## 6. Security Boundaries When Cache Sits in Front of Gateway

In the diagram at the start of this lesson, the cache sits in front of the gateway. This has an important consequence: a cache hit may bypass authentication or rate limiting at the gateway.

For a strictly public catalog, that may be deliberate. For personal orders, a different design or policy preventing storage and cross-user serving is required.

Example order response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": 42,
  "status": "CONFIRMED"
}
~~~

An easily controlled option for sensitive routes is:

- Configure shared caches to bypass that route.
- Have the application emit a non-storing directive such as `no-store`.
- Ensure requests still reach the point performing authentication and authorization.
- Verify enforcement in real deployment.

`private` means something different: it stops shared caches from storing the response while still allowing private caches to store under applicable rules. `no-cache` also does not mean "do not store"; it requires revalidation before reuse per applicable rules.

Do not treat moving the cache behind the gateway as a complete fix for all cases. If user A's response is cached and served to user B due to missing isolation and checks, the bug remains.

Routes transitioning from public to private must also address previously cached copies. Simply changing headers at the origin does not guarantee every cache holding a fresh copy learns the new policy immediately.

## 7. Public URIs, Forwarding, and Trusted Headers

### 7.1. Preserve URIs Clients Can Actually Reach

Suppose the path is:

~~~text
Client:
https://api.example.com/v1/orders

Gateway forwards to:
http://order-service:8080/orders
~~~

The application creates an order successfully. Responses returned to the client should reference the appropriate public address:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.com/v1/orders/42
Content-Type: application/json

{
  "id": 42,
  "status": "PENDING"
}
~~~

If `Location` points to `http://order-service:8080/orders/42`, the client may be unable to reach it, and the address leaks internal deployment details.

All of the following must be handled consistently:

- `https` scheme.
- Public host.
- Path prefixes such as `/v1`.
- Pagination links, resource links, and redirects.

You can use configured public base URIs or infrastructure-verified forwarding metadata. Either approach must ensure arbitrary caller-supplied data is never used to construct trusted URLs.

### 7.2. Forwarded Headers Are Not Automatically Trustworthy

Headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Forwarded-Host` are commonly used to pass information about the original request.

Illustrative example:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example.com
~~~

The IP address in the example is an illustrative value. In reality, clients can send headers with those exact same names themselves.

A clear trust boundary must be established:

1. The outermost edge strips or replaces externally supplied forwarding headers per policy.
2. Trusted proxies append information under consistent conventions.
3. The application interprets values only across trusted proxy hops.
4. Direct access paths to backends are restricted so this boundary cannot be bypassed.

Never blindly take the first element of `X-Forwarded-For` as grounds for authorization or rate limits. Understand how infrastructure constructs and validates the address chain.

Similarly, if an application trusts any `X-Forwarded-Host`, a caller could influence URLs generated by the application. This is a trust-configuration concern, not something REST prevents automatically.

### 7.3. Do Not Forward Every Header Mechanically

Some fields belong to the hop-by-hop connection between two adjacent components, not end-to-end metadata. HTTP proxies must handle hop-by-hop fields properly, including those listed in `Connection`.

Conversely, contract-meaningful metadata such as `If-Match` preconditions, `ETag` validators, or cache directives should not be stripped without reason.

If a layer transforms the body, it must keep related metadata—such as media type, encoding, content length, or validators—consistent. Never alter JSON while leaving intact a strong ETag generated for the old representation.

## 8. Gateways Do Not Replace Business Authorization

A gateway can validate tokens and identify the caller. The application must still enforce permissions on specific resources.

For example:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

A valid token does not tell whether the caller may read order 42. The application typically needs ownership, organization, or business-role data to decide.

If the gateway passes identity via an internal header:

~~~http
X-Authenticated-User: user-15
~~~

that header must be produced by a trusted component and protected against spoofing. Never accept the same header sent directly by a client as proof of identity.

Likewise, if requests hit a cache before authorization checks, ensure no cache-hit path bypasses required permission enforcement.

One division of responsibilities:

| Layer | Example Responsibilities |
|---|---|
| Reverse proxy | Connection management, body size limits, basic routing |
| Gateway | Authentication, coarse access policies, contract rate limits |
| Application | Resource- and field-level authorization, business validation |
| Cache | Store and serve only permitted responses with accurate keys and variants |

This is an illustrative split. Wherever implemented, maintain clear ownership and avoid gaps between layers.

## 9. Resource Updates and Invalidation

Suppose these responses were cached:

~~~text
/products/42
/products?page=1&size=20
/products?category=bottles
/homepage/highlights
~~~

Later, product 42's price changes. You cannot assume every related response is automatically cleared just because one update request succeeded.

HTTP invalidation rules apply to specific URIs and conditions; they do not automatically infer all business relationships among a product resource, list pages, and featured pages.

Teams must select a strategy, such as:

- Tolerating stale data within an agreed TTL.
- Revalidating with validators.
- Actively invalidating affected keys.
- Using versioned URIs for immutable resources when appropriate.

Each option has trade-offs. Active invalidation requires knowing which entries are affected and handling purge failures. Short TTLs raise revalidation traffic. Long TTLs expose stale data longer.

When the user performing an update must see the new state immediately, design the read-after-write path explicitly. Caches and backing stores can introduce different sources of staleness.

## 10. Errors, Timeouts, and Retries Across Layers

With multiple layers, error responses do not always originate from the application.

| Common Code | Meaning in an Intermediary Context |
|---|---|
| `502 Bad Gateway` | Gateway/proxy received an invalid response from upstream |
| `503 Service Unavailable` | Responding component cannot handle the request right now (e.g., overload or maintenance) |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely response from the required upstream |

Do not assume every backend error must become `502`; if upstream returns a valid HTTP response, such as a contract `404`, proxies typically preserve its meaning.

Error contracts should also account for infrastructure-generated errors. If the API promises JSON errors while the gateway returns a default HTML page, clients need safe fallback handling and the team should review contract consistency.

### 10.1. Multiple Timeouts May Exist

A single request can face:

- Client timeout.
- Gateway timeout.
- Application-to-downstream-service timeout.
- Database query or lock timeout.

Allocate timeouts sensibly so errors have a chance to be handled and returned before outer layers expire. A client or gateway giving up does not guarantee backend work stopped or writes did not occur.

### 10.2. Retries Can Multiply

Suppose three different layers each allow up to three attempts for an operation. Under nested retry configurations, a single initial request could produce up to:

~~~text
3 × 3 × 3 = 27 attempts at the final layer
~~~

This is an illustrative model, not default proxy or gateway behavior.

Decide where retries live, total retry budgets, timeouts, and backoff delays. For write operations like creating orders, configuring retries alone cannot prevent duplicate effects; a properly implemented idempotency mechanism is required.

Layered systems clarify interaction boundaries, yet do not automatically resolve business side effects when responses are lost.

## 11. Connection to Java/Spring

A controller can declare cache metadata, while proxies decide whether to store based on rules and their configuration.

The minimal snippet below assumes Java with `record` support and a Spring MVC app with an appropriate JSON converter:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    @GetMapping(value = "/products/42", produces = "application/json")
    public ResponseEntity<ProductView> getProduct() {
        ProductView product =
            new ProductView(42, "Thermos bottle", 125000, "VND");

        return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(60, TimeUnit.SECONDS).cachePublic()
            )
            .eTag("\"product-42-v7\"")
            .body(product);
    }

    public record ProductView(
        long id,
        String name,
        long price,
        String currency
    ) {
    }
}
~~~

Endpoint and data are fixed to illustrate a public response. A hardcoded ETag fits only this example's static representation; when data changes in real systems, generate validators dynamically.

This code alone does not create a shared cache, configure a gateway, or prove forwarded-header trust boundaries are right.

In real deployments, coordinate:

- Application emitting accurate cache headers and validators.
- Infrastructure honoring policies and separating variants.
- Public URI construction compatible with proxies.
- Forwarded-header handling matching the trusted proxy chain.
- Ensuring private routes are never stored or served to the wrong user.
- Aligning timeouts and retries across layers without conflict.

Never copy a "trust all proxies" setting just to quickly patch `http`/internal-address URL bugs. Configuration must accurately reflect where the application receives traffic and which components are authorized to emit forwarding metadata.

## 12. Testing Interactions Across Layers

Direct controller tests are useful, yet insufficient to verify behavior passing through proxies, gateways, and caches. You need a test environment including relevant components or accurately simulating the boundaries under test.

| Scenario | Observable Outcome |
|---|---|
| First product request | Cache miss; application receives request; response has expected headers |
| Repeat request while fresh | Possible cache hit; accurate body; backend not necessarily called |
| Cached copy needing revalidation | Validator forwarded accurately; `304` and stored body handled properly |
| Calling two different pagination pages | Does not return the same page by ignoring query params |
| Calling different languages or media types | Representations do not leak across variants |
| Users A and B calling personal routes | No cross-user leakage; all permission checks enforced |
| Creating resource via public address | `Location` and links use public scheme, host, and prefix |
| Client spoofing identity/forwarded headers | Cannot cross trust boundary or spoof identity |
| Slow or unavailable backend | Error status, timeout behavior, and body match contract |
| Lost response after write operation | Retry creates no duplicate effects beyond idempotency contract |
| Updating product price | Freshness/invalidation behavior matches committed policy |

When verifying cache hits, do not look solely at faster response times. Origin request counters, cache logs, or appropriate metrics may be needed.

When testing error flows, identify which layer produced the response. Trace/correlation IDs help link logs, though never log tokens or personal data as a substitute for proper tracing design.

## 13. Self-Check

### Questions

1. Does adding controller, service, and repository suffice to say a system satisfies REST's layered system constraint?
2. A client gets a response, yet the backend has no new request log. Is this always a bug?
3. If a cache sits in front of a gateway, what happens to gateway authentication on a cache hit?
4. Why can a cache ignoring query parameters break pagination?
5. Does `Vary: Authorization` automatically keep personal responses safe in a shared cache?
6. Why should an application not trust an `X-Forwarded-Host` sent by an arbitrary client?
7. The origin returns `304` to the cache. Must the cache always return `304` to the original client?
8. A client gets `504` after creating an order. Can it conclude for certain that the order was not created?

### Suggested Answers

1. No. That is source-code layering; the REST constraint examines how components interact across layers in a distributed system.
2. No. The response may have been served by a cache or another intermediary. Inspect the actual request-receiving layer.
3. The request may never reach the gateway. Therefore routes, access permissions, and cache policies must be designed so required checks are never bypassed.
4. Pages with different URIs can collapse into the same cache key, causing clients to receive wrong data.
5. No. HTTP rules, access permissions, and storage/reuse policies must be respected; `Vary` does not replace authorization.
6. Because the value can be spoofed and corrupt generated URLs or application decisions. Interpret forwarding metadata only within a configured trust boundary.
7. No. Check the client's request conditions; the cache may use its stored body to return `200` after revalidation.
8. No. The backend may have completed the write even though the response failed to reach the gateway in time. Reconcile outcome or retry under a designed idempotency mechanism.

A good layered system design allows backend infrastructure to evolve while clients keep using the same public contract. Achieving that requires clear responsibilities at every layer and preserving the semantics of URIs, methods, status codes, headers, representations, and access permissions.
