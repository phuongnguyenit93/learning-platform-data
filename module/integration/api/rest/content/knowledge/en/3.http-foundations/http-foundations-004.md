# Request Target, Method, and Target Resource

## Lesson Objectives

The two requests `GET /orders/842` and `DELETE /orders/842` share the same path yet ask the server to perform different tasks. Conversely, two requests with the same path sent to two different servers do not necessarily point to the same resource.

To design REST APIs properly, you need to parse an HTTP request into its meaningful parts: the requested operation, the target of that operation, the authoritative server handling it, and the accompanying data.

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson explains the request target and its relationship with the HTTP method, URI, and target resource. This knowledge underpins resource design, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.

After this lesson, you will be able to:

- Read an HTTP/1.1 request-line and accurately separate the method, request target, and version.
- Recognize the four request-target forms in HTTP/1.1.
- Distinguish path, query, fragment, and authority.
- Explain why a path alone is insufficient to determine the operation or the full target URI.
- Relate methods to safe semantics, idempotent semantics, and fundamental responses.
- Map URIs into path variables, query parameters, and Spring controllers.
- Identify common routing, encoding, and authorization mistakes.

## 1. Reading an HTTP/1.1 Request

Consider an illustrative request:

```http
GET /orders/842?view=summary HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json

```

The first line is the **request-line**:

```text
method SP request-target SP HTTP-version
```

Here `SP` is the space character separating the components. On the HTTP/1.1 wire, lines terminate using CRLF; examples in this lesson are shown in plain text for readability.

| Component | Value in Example | Role |
| --- | --- | --- |
| Method | `GET` | States the operation semantics requested by the client |
| Request target | `/orders/842?view=summary` | Indicates the target of the request in one of the forms permitted by HTTP |
| HTTP version | `HTTP/1.1` | Protocol version of the message |

Subsequent lines are header fields. A blank line marks the end of the header section; request content may follow if used by the operation and contract.

Examples in this lesson omit certain transport details. When a body is present, determining length and message framing must still be performed properly by the client, server, or HTTP library.

### 1.1. Three Questions to Separate

When reading a request, ask:

1. **What does it want to do?** Check the method and published semantics.
2. **Which target is it acting on?** Check the request target together with the information that determines the target URI.
3. **As whom and with what data?** Check credentials, conditional headers, content type, and body.

Do not try to find answers to all three questions solely inside the URL or solely inside JSON.

Examples:

- `Authorization` provides authentication credentials; it does not replace an order identifier.
- `Accept` may influence the selected representation; it does not turn GET into a write operation.
- An order-creation body holds business data; it does not turn the request target from the order collection into an already existing order ID.

## 2. A Request Target Is Not Always Just a Path

In everyday APIs, you commonly see `/orders/842`. However, HTTP/1.1 defines four request-target forms for different situations.

| Form | Example | Typical Situation |
| --- | --- | --- |
| Origin-form | `/orders/842?view=summary` | Ordinary requests sent to an origin server or reverse proxy |
| Absolute-form | `http://api.example.com/orders/842` | Ordinary requests sent through a forward proxy |
| Authority-form | `api.example.com:443` | Standard CONNECT to establish a tunnel |
| Asterisk-form | `*` | OPTIONS inquiring about the server in general |

These are HTTP/1.1 forms. Do not carry the HTTP/1.1 request-line verbatim as the transport structure for HTTP/2 or HTTP/3.

### 2.1. Origin-form: Path and Query

Example:

```http
GET /orders/842?view=summary HTTP/1.1
Host: api.example.com
```

The request target is:

```text
/orders/842?view=summary
```

In this form:

- The path is `/orders/842`.
- The query is `view=summary`.
- Scheme and authority do not appear directly inside the request target.

If the URI has no path, the client uses `/` in origin-form. For instance, when accessing the server root:

```http
GET / HTTP/1.1
Host: api.example.com
```

If there is a query at the root, the request target can be `/?q=java`.

Origin-form is what you normally see when a browser or HTTP client calls a REST API. Having a reverse proxy in front of the backend does not force clients to use absolute-form.

### 2.2. Absolute-form: An Absolute URI

Example of a client sending an HTTP request through a forward proxy:

```http
GET http://api.example.com/orders/842?view=summary HTTP/1.1
Host: api.example.com
```

The request target contains an absolute URI, letting the proxy know which origin to forward to.

A **forward proxy** acts on behalf of the client when accessing other servers. A **reverse proxy** stands in front of servers to accept and forward requests to backends. These two roles should not be conflated.

Simply "having a proxy" does not mean the request target is always an absolute URI. For HTTPS via a forward proxy using standard tunneling, the client typically establishes CONNECT first and then exchanges TLS-protected HTTP inside the tunnel.

In absolute-form, the authority is already inside the target. Never build contracts where target and Host contradict each other; HTTP components must resolve authority per protocol rules rather than each layer picking a different source.

### 2.3. Authority-form: CONNECT to Host and Port

Example:

```http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443
```

Here the request target is:

```text
api.example.com:443
```

That is the target authority—host and port—for the tunnel, not a resource path in a REST API. Standard CONNECT authority-form contains neither `https://` nor `/orders`.

A successful response may start like this:

```http
HTTP/1.1 200 Connection Established

```

Once the tunnel is established, the byte stream switches to the tunnel's payload. Do not interpret this response as the server having returned JSON for a resource.

CONNECT and related extensions have their own rules; in this lesson, authority-form is introduced for standard HTTP/1.1 tunneling.

### 2.4. Asterisk-form: OPTIONS for the Server as a Whole

Example:

```http
OPTIONS * HTTP/1.1
Host: api.example.com
```

The `*` does not mean "read every resource" or "match every path." It is used with OPTIONS to query capabilities of the server as a whole.

Distinguish it from:

```http
OPTIONS /orders/842 HTTP/1.1
Host: api.example.com
```

The second request targets a specific resource.

Also, not every OPTIONS request is a CORS preflight. Preflight is a specific use of OPTIONS with particular headers such as `Origin` and `Access-Control-Request-Method`.

## 3. From Request Target to the Target Resource's URI

Consider the URI used by a user or client:

```text
https://api.example.com:8443/orders/842?view=summary#payment
```

Each component has a distinct meaning:

| Component | Value | Role |
| --- | --- | --- |
| Scheme | `https` | Access mechanism |
| Authority | `api.example.com:8443` | Host and port |
| Path | `/orders/842` | Path component |
| Query | `view=summary` | Query component |
| Fragment | `payment` | Client-side reference into the document or representation |

In a standard origin-form request, what is sent to the server looks like:

```http
GET /orders/842?view=summary HTTP/1.1
Host: api.example.com:8443
```

The fragment `#payment` is not sent as part of the HTTP request target. If the backend needs a parameter for processing, do not place it in the fragment and expect the controller to read it.

### 3.1. Same Path Does Not Mean Same Resource

Two URIs:

```text
https://shop-a.example/orders/842
https://shop-b.example/orders/842
```

have the same path but different authorities. You cannot assume they identify the same order.

Similarly, scheme and port can alter the access context. When routing, generating links, checking caches, or enforcing host-based authorization, do not keep only the path and discard other necessary components.

A relative path only has full meaning within an appropriate URI context.

### 3.2. Host Is Not a Full URL

In HTTP/1.1, Host is mandatory per protocol rules. Valid forms look like:

```http
Host: api.example.com
```

or:

```http
Host: api.example.com:8443
```

Do not write:

```http
Host: https://api.example.com/orders
```

because scheme and path do not belong in the Host value.

A server may use the authority to select a virtual host or application. Still, client-supplied values must be validated and handled under trusted configuration; they do not prove the caller has permission on the data.

### 3.3. HTTPS Behind a Reverse Proxy Needs Clear Deployment Context

A client may call:

```text
https://api.example.com/api/orders/842
```

while the reverse proxy forwards to:

```text
http://orders-service:8080/orders/842
```

The scheme, authority, and path directly seen by the backend can differ from the public URI.

The system must clearly configure:

- Which path prefix is kept or stripped.
- Which public URI is used to build Location and links.
- Which proxies are trusted to supply forwarding headers.
- How logs correlate external requests with internal requests.

Never unconditionally trust forwarding headers sent by arbitrary clients. If an application uses Host or forwarded info to generate sensitive URLs, appropriate trusted host and proxy policies are required.

This is a coordinated responsibility across protocol, infrastructure, and application layers—not merely changing a controller annotation.

## 4. How Do HTTP/2 and HTTP/3 Represent This Information?

HTTP/2 and HTTP/3 do not transmit a textual request-line like HTTP/1.1. For an ordinary request, the corresponding details are represented using pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /orders/842?view=summary
accept: application/json
```

This is a readable display, not an HTTP/1.1 request with extra colon-prefixed headers added.

The underlying meanings remain:

- The method states the operation.
- Scheme and authority help determine the target URI.
- `:path` for an ordinary request contains path and query.
- Other headers supply processing context.

Standard CONNECT uses pseudo-headers differently; do not assume from the GET example above that CONNECT must carry the exact same set of fields.

When coding with an HTTP library or framework, most message-encoding details are handled by the library. API designers still need to understand these components to read logs and diagnose bugs accurately.

## 5. Target Resource and Created Outcome Do Not Always Coincide

Consider:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "items": [
    {
      "productId": "book-1",
      "quantity": 2
    }
  ]
}
```

The request's target resource is the `/orders` collection. The server processes the data sent to the collection per contract and may create a new order.

```http
HTTP/1.1 201 Created
Location: /orders/842
Content-Type: application/json
Cache-Control: no-store

{
  "id": "842",
  "status": "PENDING_PAYMENT"
}
```

`Location` points to the URI of the newly created resource in the example. It does not retroactively turn the original request target into `/orders/842`.

IDs appearing in the body also have distinct roles:

- `productId` references the relevant product.
- Credentials identify the caller.
- The URI `/orders` identifies the resource receiving the creation request.

Separating these roles prevents designs where an arbitrary `id` inside JSON silently overrides the resource indicated in the URI.

### 5.1. Same Target, Different Methods

Example:

```text
GET    /orders/842
PUT    /orders/842
PATCH  /orders/842
DELETE /orders/842
```

A single resource can support multiple operations. The server routes not solely by path string, but also by method and applicable preconditions.

A framework may map these combinations to separate handler functions, yet the external contract remains HTTP interacting with the resource.

### 5.2. A Resource Does Not Have to Be a Database Table

The resource `/orders/842` can be aggregated from multiple tables or services. The path does not need to contain entity names, schema names, or Java method names.

A query like `?view=summary` can select a contract-defined variant; the Accept header can select the format. Resource, representation, and storage are related yet distinct concepts.

## 6. Methods Provide Semantics, Not Just Handler Selection

Typical methods in REST APIs:

| Method | Primary Interaction Meaning | Safe | Idempotent by Method Semantics |
| --- | --- | --- | --- |
| GET | Requests the current representation of the target resource | Yes | Yes |
| HEAD | Like GET, except the response sends no content | Yes | Yes |
| POST | Requests the target resource to process data per published semantics | No | Not guaranteed |
| PUT | Creates or replaces the state of the target resource with the sent representation | No | Yes |
| PATCH | Applies changes according to a patch document | No | Not guaranteed |
| DELETE | Requests removing the association between the target URI and the resource's current functionality | No | Yes |
| OPTIONS | Inquires about communication options for the resource or server | Yes | Yes |

CONNECT was introduced earlier with authority-form for its dedicated tunneling purpose. The table above is not an exhaustive list of every method the protocol may support.

### 6.1. Safe Describes What the Client Requests

GET must not be used to request marking an order as paid or deleting an order.

```text
GET /orders/842/delete
GET /orders/842/confirm-payment
```

Even if a router matches those paths, this design misuses GET semantics. Prefetchers, link checkers, or automated tools can invoke GET without intending to cause business mutations.

Servers may still write access logs or metrics when handling GET. Those internal side effects do not allow GET to become a client-requested business write command.

### 6.2. Idempotent Refers to Intended Effect

Multiple identical idempotent requests must have an intended effect equivalent to a single such request. It does not require every response to be identical.

For example, deleting a resource may return 204 on the first call and 404 on the next. Because the final state remains that the resource is no longer offered at that URI, differing responses do not violate idempotency.

Conversely, two POST calls to `/orders` with identical JSON can create two orders if the contract lacks deduplication. Same method and same target do not compel the server to treat them as the same intent.

Idempotency helps when designing retries, yet you must still account for update preconditions, timeouts, failures, and business contracts. Being stateless also does not guarantee an operation executes only once.

### 6.3. Methods Are Case-Sensitive

HTTP method names are case-sensitive tokens. Standard methods are written in uppercase such as `GET`, `POST`, `PUT`.

Do not write `get` and assume the protocol treats it identically to `GET`. Behavior for an unrecognized method depends on the server's capabilities and handling policy.

This differs from header field names, which are case-insensitive. Do not apply a single normalization rule across every HTTP component.

### 6.4. HEAD Has No Response Content

Example:

```http
HEAD /orders/842 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

The server processes it with semantics matching GET, without sending response content. HEAD can still return useful metadata such as Content-Type or validators.

If a HEAD response carries a Content-Length matching the content length GET would return, do not infer the server must send that many body bytes for HEAD. HEAD's no-body rule still applies.

HEAD is not a way to bypass GET authentication or authorization.

### 6.5. A Body Does Not Replace the Request Target

A body inside a GET request has no universal HTTP-defined semantics to alter the request's meaning or target. Do not design a GET where required filters live only in the body and expect every client, proxy, and cache to interpret it like your application.

For simple queries, query parameters are usually clearer. If a complex query needs POST, publish the target resource, schema, outcomes, and caching or retry behavior of that operation.

Likewise, a `method` field inside JSON does not change the HTTP method on the wire. If a system uses an application-level method-override convention, that is an additional convention that must be explicitly recognized and controlled.

## 7. What Data Should Path, Query, and Headers Carry?

A generally clear organization:

| Location | Common Role | Example |
| --- | --- | --- |
| Path | Resource identity and hierarchical relationships | `/orders/842/items/item-2` |
| Query | Filtering, sorting, pagination, or contract-defined selection | `?status=CONFIRMED&limit=20` |
| Header | Metadata and protocol processing conditions | `Accept`, `Authorization`, `If-Match` |
| Body | Representation or operation payload | Line items when creating an order |

This is a design guideline, not a strict rule requiring every ID in the path and every other value in the query.

### 7.1. Query Still Belongs to the URI

Two request targets:

```text
/orders?status=CONFIRMED
/orders?status=CANCELLED
```

are two URIs accessing the collection under different contract conditions.

Because the query belongs to the URI, it affects routing, logs, caching, and links. Do not drop the query when building cache keys for responses whose content changes with filters.

An HTTP cache must also consider method, target URI, and response-selection factors such as Vary under caching rules. Keying caches solely by path across all hosts, queries, and users can serve wrong data.

### 7.2. Query Parameters Are Conventions That Must Be Defined

The `name=value&name2=value2` syntax is widespread, yet HTTP itself defines no business meaning for individual pairs.

You need to publish:

- Supported parameter names.
- Data types and bounds.
- Default values.
- Difference between an omitted parameter and an empty value.
- Whether repeated parameters are permitted.
- Behavior for unsupported parameters.

Example:

```text
/orders?limit=20&limit=1000
```

If a gateway takes the first value while the application takes the last, two layers interpret the same request differently. For single-valued parameters, a clear policy may reject duplicates; for multi-valued parameters, specify how values combine.

Do not assume every query parameter ordering or repetition form is equivalent.

### 7.3. Protocol Context Is Not Access Permission

```http
GET /tenants/tenant-a/orders/842 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

The path indicates which tenant's resource the caller wants to access. It does not prove the caller belongs to that tenant.

The server still must verify identity and check permissions on both the tenant and the order. Likewise, hard-to-guess IDs only reduce guessability; they do not replace authorization.

If an ID in the path and an ID in the body describe the same entity, the contract must clarify whether both are allowed and how mismatches are handled. Do not let different layers pick different sources.

## 8. URI Encoding: Delimiters Differ from Data

Request targets are parsed under URI syntax. Characters such as `/`, `?`, `&`, or `#` play different roles depending on position and convention.

### 8.1. Encode Values, Do Not Concatenate Strings Arbitrarily

Suppose you want to search for books matching:

```text
Java & Spring
```

An appropriate request target is:

```text
/books?q=Java%20%26%20Spring
```

Here:

- `%20` represents a space in the data.
- `%26` represents `&` inside the search value.
- `?` separates path and query.

Directly concatenating `q=Java & Spring` produces spaces and delimiters that can invalidate the target or alter parsing.

Use a URI builder API or your HTTP client's parameter-encoding feature. Do not encode the entire URI as a single value and destroy structural delimiters.

Illustrative command on Windows:

```powershell
curl.exe --get "https://api.example.com/books" --data-urlencode "q=Java & Spring" --data-urlencode "limit=20"
```

This lets the tool encode query values rather than assembling percent signs by hand. The domain in this example illustrates the contract and assumes no live service.

### 8.2. The Plus Sign Has No Single Universal Meaning Across All URIs

In common form encoding, decoders may treat `+` as a space. However, do not apply a rule that "every plus sign in every URI is a space."

A query value needing a literal plus sign must be encoded and decoded according to the shared convention between client and server. URI libraries and form libraries can have different semantics.

### 8.3. Encoded Slashes Can Expose Differences Across Layers

Compare:

```text
/files/a/b
/files/a%2Fb
```

A literal slash separates path segments. For encoded slashes, gateways, servers, and frameworks can have differing policies on accepting, rejecting, or decoding them.

Do not assume they always identify the same resource or always differ consistently across every deployment. Define the allowed character set for IDs and keep parsing consistent.

A string like `%252F` can also become `%2F` after one decode pass and then `/` after a second pass. Uncontrolled repeated decoding can alter resource resolution.

The takeaway is never to write ad-hoc multi-pass decoders, never base authorization checks on uncanonicalized strings, and always test behavior end-to-end from proxy to application per contract.

### 8.4. Do Not Normalize All Components with the Same Rule

Scheme and host follow different comparison rules from path or query. Do not blindly lowercase entire URLs, strip trailing slashes, or sort all query parameters assuming meaning stays unchanged.

For example, an API may handle `/orders` and `/orders/` via the same route, via redirect, or with two distinct behaviors. That must be explicit in the contract and configuration.

Sensitive values such as access tokens should not be placed in query strings. HTTPS protects the wire, yet does not automatically scrub URLs from logs, browser history, or monitoring stores.

## 9. Responses That Distinguish Target Errors from Method Errors

A failing request can fail at different layers.

| Situation | Response That May Be Used | Key Takeaway |
| --- | --- | --- |
| Invalid request syntax or parameter | 400 Bad Request | Input could not be processed per protocol or contract requirements |
| Resource does not exist or is not exposed | 404 Not Found | Not necessarily the wrong method |
| Method is known to the server but disallowed for the target resource | 405 Method Not Allowed | Response must include Allow |
| Server lacks the functionality needed, typically unrecognized or unimplemented method | 501 Not Implemented | Distinct from a known method forbidden specifically on that resource |
| Caller is not permitted to perform the action | 403 Forbidden, or 404 per published policy | Method existing does not mean caller has permission |
| Request content type unsupported | 415 Unsupported Media Type | Pertains to submitted representation |
| Cannot provide an acceptable representation under negotiation | 406 Not Acceptable | Pertains to response selection |

Example of a read-only resource:

```http
POST /orders/842 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{}
```

A possible response:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
Content-Type: application/json

{
  "code": "METHOD_NOT_ALLOWED"
}
```

The Allow header describes the methods supported by the resource per this response. It does not grant caller permissions and does not replace security checks.

In real systems, a gateway or security filter may handle requests before the controller. Therefore, do not inspect a status code alone and assume which layer emitted it; verify against logs and configuration.

### 9.1. A Matching Route Does Not Guarantee the Resource Exists

A framework can match `/orders/{orderId}` for any syntactically matching ID. That only selects the handler function.

If the service cannot find the order, the response can still be 404. Separate:

- No matching route.
- Matching route, but no resource exists.
- Resource exists, but caller is not allowed to see it.
- Resource exists, but method is not supported.

### 9.2. OPTIONS Does Not Replace Business Checks

An illustrative CORS preflight:

```http
OPTIONS /orders/842 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: DELETE
```

The browser is asking about sending a cross-origin request. A permissive CORS response does not mean the subsequent DELETE skips authentication, authorization, or order-state checks.

CORS governs how browsers allow cross-origin access; it is not a resource authorization system for arbitrary HTTP clients.

## 10. How Does Java/Spring Map These Components?

The web server and framework process HTTP syntax before invoking the controller. At the application layer, annotations extract the parsed components.

Example controller:

```java
import java.security.Principal;
import java.util.List;
import java.util.Optional;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQuery query;

    public OrderController(OrderQuery query) {
        this.query = query;
    }

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<List<OrderView>> list(
            @RequestParam(value = "status", required = false) String status,
            @RequestParam(value = "limit", defaultValue = "20") int limit,
            Principal principal) {

        if (limit < 1 || limit > 100) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "limit must be between 1 and 100");
        }

        List<OrderView> orders = query.listVisibleTo(
                principal.getName(), status, limit);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(orders);
    }

    @GetMapping(value = "/{orderId}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> get(
            @PathVariable("orderId") String orderId,
            Principal principal) {

        OrderView order = query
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
        List<OrderView> listVisibleTo(String subject, String status, int limit);

        Optional<OrderView> findVisibleTo(String subject, String orderId);
    }
}
```

This snippet assumes a Spring application configured with JSON support and security requiring an authenticated caller. You must supply a bean implementing OrderQuery, authorization checks, and error handling per your contract.

With the request:

```text
GET /orders?status=CONFIRMED&limit=20
```

the `list` method receives status and limit from the query.

With:

```text
GET /orders/842
```

the `get` method receives orderId from the path.

Key reminders:

- Query parameters do not automatically become path variables.
- Principal must come from authentication, never arbitrarily from a query parameter.
- A matching route does not mean the caller may view the order.
- The service must scope data by permissions and validate allowed status values.
- The snippet only demonstrates a count limit; it does not define a full pagination contract or handle repeated-parameter edge cases.
- `produces` helps determine the response media type; it does not change the resource ID.

A controller with accurate annotations can still sit behind a proxy rewriting paths incorrectly or misconfiguring authority. Always inspect the full request path.

## 11. Reading and Checking Requests in a Clear Order

When troubleshooting a failing request, check step by step:

1. **Identify version and message format.** Are you reading an HTTP/1.1 request-line or a pseudo-header display?
2. **Separate method and target.** Is the target in the right form for this situation?
3. **Determine the target URI.** Where do scheme, authority, path, and query come from?
4. **Trace through proxies.** Were prefix, host, port, or scheme changed?
5. **Check encoding.** Are you viewing the raw string or decoded data? Was it decoded multiple times?
6. **Check routing.** Is the method + path combination supported?
7. **Check resource and permissions.** Does the record exist and lie within the caller's scope?
8. **Check representation.** Do Content-Type, Accept, body, and preconditions match the contract?
9. **Read the response.** What do status code, Allow, Location, or the error payload say?

These questions separate routing issues from data issues, and method errors from permission errors. There is no need to randomly change methods or tweak URLs until a 200 appears.

When logging, record enough to correlate external requests with backend requests, method, route, and status code. Avoid putting credentials or sensitive payloads into logs; a trace ID only links steps together and is not a security identity.

## 12. Self-Check Exercises

### Questions

1. For the URI `https://api.example.com/orders/842?view=summary#payment`, what is the origin-form request target?
2. Which method and purpose does the request target `api.example.com:443` typically belong to?
3. Does `OPTIONS *` mean retrieving all orders?
4. Does `GET /orders/842` against two different Hosts automatically read the same resource?
5. A client sends POST to `/orders` and receives Location `/orders/842`. Was the original request target the collection or order 842?
6. Why is putting cancellation into `GET /orders/842/cancel` problematic even if the route works?
7. A resource only supports GET yet receives POST. Which header must accompany a 405 response?
8. The route `/orders/{orderId}` matches, yet the database has no such ID. Can the server return 404?
9. To search for `Java & Spring`, why shouldn't you concatenate it unencoded into the query string?
10. An API returns JSON based on filters inside a GET body. Why shouldn't you expect all caches to understand those filters?
11. The backend sees HTTP and a path without a prefix while the client called HTTPS with a prefix. Is that enough to conclude the client sent the wrong request?
12. Are a valid token and an order ID enough to guarantee the caller can read that order?

### Answer Key

1. `/orders/842?view=summary`. The fragment is not part of the request target sent to the server.
2. Authority-form for a standard CONNECT request to establish a tunnel to that host and port.
3. No. That is OPTIONS for the server in general, not a wildcard read of all resources.
4. No. Authority is part of determining the target URI.
5. The original target was `/orders`; Location indicates the newly created resource in the response.
6. GET has safe semantics; automated tools may call it without intending business side effects.
7. Allow, listing the methods supported by the resource per response rules.
8. Yes. Route matching and resource existence are two distinct things.
9. Spaces and delimiters can invalidate the target or alter parsing. Values must be encoded per URI component rules.
10. A GET body has no universal semantics to alter the target; caches do not automatically include that body in cache keys.
11. No. A reverse proxy can terminate TLS and rewrite paths. Check configuration and trusted forwarding metadata.
12. No. The server still must enforce authorization on the target resource.

When reading an API call, name the method, target form, and target URI before looking at the Java handler executed. That habit keeps contracts and diagnostics grounded in what HTTP actually transmits.
