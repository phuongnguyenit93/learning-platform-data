# Link Headers Under Web Linking

## 1. Why Do REST APIs Need Links Outside the JSON Body?

When a client calls a REST API, the response usually contains a resource representation: order ID, status, amount, or a list of records. However, the client also needs to know **which resource to navigate to next**, **the path to the next page**, **where schema documentation lives**, or **where an alternate representation of the same content exists**.

For instance, an admin application fetches paid orders:

~~~http
GET /orders?status=PAID&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
~~~

The server can return the data alongside a link to the next page:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </orders?status=PAID&limit=2&cursor=c2>; rel="next"
Cache-Control: private, no-store

{
  "items": [
    {"id": "ord-105", "status": "PAID"},
    {"id": "ord-104", "status": "PAID"}
  ]
}
~~~

The **Link** field provides a semantic hint: the URL inside angle brackets is the **link target**; the **rel="next"** parameter indicates the *next page* relationship relative to the response context. Clients understanding the relation can follow that URL instead of calculating offsets or reconstructing the full query string.

In **INTEGRATION_API_REST**, designing resources, URIs, methods, status codes, data contracts, pagination, caching, OpenAPI, authentication, authorization, and testing all tie back to one question: *how does the client know what to do after the current response?* This lesson, **Link Headers Under Web Linking**, part of the **Hypermedia** chapter, focuses on conveying link information using HTTP semantics.

After this lesson, you can:

- Explain **Web Linking** and the structure of the **Link** header per **RFC 8288**.
- Distinguish **link target**, **link context**, **relation type**, and **target attributes**.
- Use relations such as **next**, **prev**, **first**, **last**, **self**, **canonical**, **alternate**, and **describedby** accurately.
- Design cursor pagination via Link headers without exposing pagination internals to clients.
- Handle multiple Links, relative URIs, caching, authentication, and risks of untrusted links.
- Implement and test Link headers in Java/Spring and describe them in OpenAPI.

## 2. Web Linking Under RFC 8288

**RFC 8288 – Web Linking** defines a model for linking resources on the Web and serializing links in the **HTTP Link header field**. RFC 8288 supersedes the earlier Web Linking specification, **RFC 5988**.

A link is more than a URL string. It expresses a **typed relationship** between:

1. **Link context:** the resource being described or from which the link originates.
2. **Link relation type:** the meaning of the relationship between context and target.
3. **Link target:** the destination resource referenced by the link.
4. **Target attributes:** additional metadata about the link or target, such as expected language or media type.

~~~mermaid
flowchart LR
    A["Context: GET /orders?cursor=c1"] -->|"rel=next"| B["Target: /orders?cursor=c2"]
    A -->|"rel=describedby"| C["Target: schema docs"]
    A -->|"rel=help"| D["Target: usage guide"]
~~~

The **Link** header is one way to express that model in **HTTP response metadata**, rather than forcing every link inside JSON. The same Web Linking principles can appear in other hypermedia formats; do not confuse the *Web Linking model* with a specific JSON schema.

### 2.1. Minimal Syntax

~~~http
Link: </orders?cursor=eyJpZCI6MTA0fQ>; rel="next"
~~~

Components:

| Component | Example Value | Meaning |
| --- | --- | --- |
| Header name | **Link** | HTTP header field carrying one or more links. |
| Target in **< >** | **/orders?cursor=...** | URI-reference of the target resource. |
| Semicolon **;** | Separates target and parameters | Begins the link attribute declarations. |
| **rel** | **"next"** | Relation type: target resource represents the next slice. |
| Double quotes | **"next"** | Representation of the relation value; space-separated values must be quoted properly. |

The example above is only valid for clients to interpret as the **next page** when the server binds it to the right context and collection contract. A **cursor** string alone carries no "next page" meaning without the relation.

### 2.2. How Are Relative URIs Resolved?

In response to:

~~~http
GET https://api.example.com/orders?status=PAID&limit=20
~~~

the header:

~~~http
Link: </orders?status=PAID&limit=20&cursor=c2>; rel="next"
~~~

contains a **relative URI-reference**. The client resolves the target against the appropriate link context URI using URI-reference resolution rules; ordinarily the context is the URI of the requested resource. The resolved result here is:

~~~text
https://api.example.com/orders?status=PAID&limit=20&cursor=c2
~~~

URIs without a leading slash resolve relative to the current path segment, which breaks easily when moving an endpoint from **/orders** to **/v2/orders**. Use relative paths intentionally and always test target resolution. Never assemble URLs using naive string concatenation without URI semantics.

### 2.3. What Is the Context When a Response Includes Link?

In the common case, the context is the resource the response represents. For:

~~~http
GET /orders?status=PAID&limit=20
~~~

the Link describes the relationship of the *current collection page* to the next page.

RFC 8288 also defines the **anchor** parameter to state a different context:

~~~http
Link: </guides/orders>; rel="help"; anchor="/orders"
~~~

Here, the help link is anchored in the **/orders** context. Using **anchor** has specific semantics, and some clients may not support or apply links with overridden contexts. For ordinary REST APIs, prefer clear relations bound to the accessed resource, using anchor only when genuinely needed and verified with clients.

## 3. Link Header Grammar and Parsing Correctly

### 3.1. One Response Can Contain Multiple Links

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </orders?limit=20&cursor=c2>; rel="next"
Link: </orders?limit=20>; rel="first"
Link: <https://docs.example.com/orders>; rel="describedby"; type="text/html"
~~~

Multiple HTTP header fields with the same name can be represented or combined into a comma-separated list of link-values, for example:

~~~http
Link: </orders?cursor=c2>; rel="next", </orders>; rel="first"
~~~

In this syntax, **commas separate link-values**, while **semicolons separate parameters within a link-value**. However, valid values can contain commas inside quoted strings or inside URI-references enclosed in **< >**, so parsers **must never** blindly use **split(",")**.

### 3.2. One Target Can Have Multiple Relation Types

~~~http
Link: </orders>; rel="first canonical"
~~~

This example specifies **two relation types** for the same target: **first** and **canonical**. The list of relation types is space-separated inside **rel**. Clients must split each type after parsing the header syntax, not treat the entire string **"first canonical"** as one relation name.

An API is often easier to read when emitting each relation as its own link-value, especially when relations differ in attributes or targets. Nonetheless, clients must support valid space-separated relation lists per spec.

### 3.3. Target Attributes

~~~http
Link: <https://docs.example.com/orders.vi.html>; rel="help"; hreflang="vi"; type="text/html"; title="Order guide"
~~~

| Attribute | Role | Notes |
| --- | --- | --- |
| **rel** | Identifies the relationship between context and target. | Most important part for understanding link semantics. |
| **hreflang** | Hints at the target's language. | Descriptive metadata; does not prove the target will serve that language. |
| **type** | Hints at the target's media type. | Does not replace the actual Content-Type when fetching the target. |
| **title** | Human-readable label for the link. | Never use in programmatic logic since it may be translated or changed. |
| **title*** | Extended label supporting character sets/languages per extended parameter rules. | Requires a parser handling extended parameter syntax, not custom string slicing. |
| **anchor** | Indicates an alternate context for the link. | Must not be used to bypass permissions or alter semantics unknown to the client. |

The example uses **hreflang/type/title** purely as metadata; a URL appearing to point to HTML does not exempt the client from checking content types, CORS policies, or security when actually fetching it.

### 3.4. Do Not Confuse the Link Header with the HTML Link Element

HTML can contain:

~~~html
<link rel="canonical" href="https://example.com/products/42">
~~~

An HTTP response can contain:

~~~http
Link: <https://example.com/products/42>; rel="canonical"
~~~

The two syntaxes differ while expressing link relations. HTTP Link headers do not depend on whether the body is HTML or JSON. For JSON-returning APIs, Link headers allow publishing navigation metadata without inventing a new JSON field.

## 4. Relation Types: Meaning Is Driven by Relation

The **relation type** specifies how the target relates to the context. Never guess it solely from path names or query parameter names. Common relations include:

| Relation | Practical Meaning | Example |
| --- | --- | --- |
| **self** | A link to the resource identified as the context per the relation definition. | Current page/resource being described. |
| **next** | Next resource in an ordered series. | Next page of a collection. |
| **prev** | Previous resource in an ordered series. | Previous page of a collection. |
| **first** | First resource in an ordered series. | First page of a list. |
| **last** | Last resource in an ordered series. | Last page, if determinable by the server. |
| **canonical** | URI chosen as the preferred canonical identifier per relation semantics. | Canonical URL instead of URLs with tracking params. |
| **alternate** | Related alternative representation or version. | Version in another format/language. |
| **describedby** | Resource providing additional description of the context. | Schema/metadata document. |
| **help** | Help resource related to the context. | API or UI user guide. |

Not every relation fits every API. A relation type needs **clear semantic definition**, not just a random English word.

### 4.1. Registered Relations vs. Extension Relations

Under Web Linking, a relation type can be:

- **Registered relation type:** short name registered through the registry process, such as **next**, **prev**, **alternate**.
- **Extension relation type:** absolute URI identifying a custom relation type, for example:

~~~http
Link: </jobs/job-71>; rel="https://api.example.com/rels/job-status"
~~~

Here, **https://api.example.com/rels/job-status** is an API-defined URI signifying "resource tracking job status" and must be documented for clients. It **need not** be an endpoint that executes jobs, nor does it imply a specific HTTP method.

When custom relations are needed, avoid setting **rel="pay-now"** and treating it as a registered standard relation. Use a stable extension URI with documented semantics and compatibility planning; check the standard relation registry before inventing new ones.

### 4.2. Relations Do Not Fully Describe HTTP Operations

~~~http
Link: </orders/ord-123>; rel="self"
~~~

This header **does not state the client may POST, PATCH, or DELETE** the URL, nor does it assert the client has access permission. Clients must still follow the method, authentication, and authorization contracts of the target resource.

To advertise **actions** such as cancelling an order, paying, or updating by state, an API may need a hypermedia format supporting actions/methods/schemas or a separate contract. HTTP Link only describes typed relationships; it is not a complete *form* or *command*.

### 4.3. Why Are self and canonical Different?

A collection page might be fetched at a specific URI:

~~~http
GET /orders?status=PAID&limit=20&cursor=c2
~~~

The **self** relation typically points to that specific representation/page itself. **Canonical** indicates a URI considered authoritative per resource policy. For instance, a URL with marketing parameters may link to a canonical product URI, whereas a cursor-paginated page URI identifies that specific slice of results—making page 1 a questionable canonical target for all subsequent pages.

Avoid adding canonical pointing to the same target on every page just to let clients "go back to the start"; **first** expresses the first page accurately.

## 5. Classic Use Case: REST Pagination with Link Headers

### 5.1. First Page and Subsequent Pages

Suppose the orders API has a stable sort by **created_at DESC, id DESC**. With five paid orders, the order is:

~~~text
ord-105, ord-104, ord-103, ord-102, ord-101
~~~

First page, size 2:

~~~http
GET /orders?status=PAID&limit=2 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Link: </orders?status=PAID&limit=2&cursor=after104>; rel="next"
Link: </orders?status=PAID&limit=2>; rel="first"
Cache-Control: private, no-store

{"items":[{"id":"ord-105"},{"id":"ord-104"}]}
~~~

Second page:

~~~http
GET /orders?status=PAID&limit=2&cursor=after104 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Link: </orders?status=PAID&limit=2&cursor=after102>; rel="next"
Link: </orders?status=PAID&limit=2>; rel="first"
Link: </orders?status=PAID&limit=2>; rel="prev"

{"items":[{"id":"ord-103"},{"id":"ord-102"}]}
~~~

Final page:

~~~http
GET /orders?status=PAID&limit=2&cursor=after102 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Link: </orders?status=PAID&limit=2>; rel="first"
Link: </orders?status=PAID&limit=2&cursor=after104>; rel="prev"

{"items":[{"id":"ord-101"}]}
~~~

**The cursors after104/after102 are illustrative names**, not a secure token scheme. Production systems should use opaque integrity-verified tokens or server-side state. The **prev** value shown here is a known target for this traversal; supporting arbitrary backward pagination requires reverse-keyset logic or page history tracking on the server.

The final page **has no Link rel="next"** because no further items exist at the time the server computes results. Absence of next describes only the query result set and pagination contract; it does not prove new orders will never appear in the collection later.

### 5.2. How the Server Builds the next Link with Keyset Pagination

To return 2 rows, query 3 rows (**limit + 1**):

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
        :after_created_at IS NULL
        OR created_at < :after_created_at
        OR (created_at = :after_created_at AND id < :after_id)
      )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

This is an illustrative PostgreSQL query assuming non-NULL sort keys and that **after_created_at/after_id are either both supplied or both absent**. To ensure effective index usage, real implementations often use **two separate SQL queries** for the first page vs. subsequent pages instead of an OR covering missing cursors. Always bind the tenant filter from authenticated identity, never trusting client-supplied tenant values.

Workflow:

1. If the number of returned rows exceeds **limit**, another page exists.
2. Return only the first **limit** rows to the client.
3. Take the sort keys of the **last row actually returned** to build the next cursor.
4. Emit Link **next** including full filter/sort/limit and cursor per contract.
5. If no extra row exists, **do not emit next**.

If you build the cursor from the **extra limit + 1 row**, the client may skip that row on the next page. If you sort only by non-unique **created_at**, rows with identical timestamps can be skipped. A unique tie-breaker such as a non-NULL ID with stable comparison rules is required.

### 5.3. Preserving Full Query Context in Links

Wrong:

~~~http
GET /orders?status=PAID&sort=-createdAt&limit=20

Link: </orders?cursor=c2>; rel="next"
~~~

If the server neither encodes nor restores filter/sort/limit from the cursor, clients following the link could accidentally receive a **different result set**.

A clearer design:

~~~http
Link: </orders?status=PAID&sort=-createdAt&limit=20&cursor=c2>; rel="next"
~~~

Alternatively, the server can encode the entire context into the token and publish that only the cursor parameter is needed. Either way, **the server must bind the cursor to the original query**, validating limit, sort, filter, and permissions. A Link header does not make a cursor token trustworthy if its contents can be tampered with undetected.

### 5.4. When Should first, prev, and last Be Emitted?

| Relation | When to Emit | Considerations |
| --- | --- | --- |
| **first** | When the first page can be identified. | Must preserve filters and sorting. |
| **next** | When results follow the current page per contract. | Emit only when a next page actually exists. |
| **prev** | When the system can genuinely construct the previous page. | Reverse keyset needs proper comparisons/ORDER BY and handling of mutating rows. |
| **last** | When the server knows the exact last page and can construct a meaningful URI. | With cursor/keyset over large datasets, finding the last page can be expensive; emitting last is optional. |

Never emit a **last** URL just to have all four links. Jumping to the last page requires suitable algorithms, data, and consistency guarantees; many infinite-scroll APIs only emit **next** and **first**.

### 5.5. Link Headers Do Not Guarantee a Snapshot

A keyset cursor prevents duplicates caused by new inserts at the head of the list, yet if sort fields change, records are deleted, or filter membership changes between two GETs, results can still shift. Link **next** is a **continuation instruction for the next query**, not proof that pages belong to an immutable snapshot.

If the business requires reading an exact set of IDs as of a point in time, design snapshots, export jobs, or another model with a well-defined consistency watermark. Link headers can still navigate those results, but **consistency belongs to the data architecture**, not automatically to the **next** relation.

## 6. HTTP Link vs. Location, Allow, and Redirects

HTTP headers express **distinct** semantics:

| Header / Mechanism | Function | Example |
| --- | --- | --- |
| **Location** in **201 Created** | Identifies the created resource per response semantics. | Location: /orders/ord-123 |
| **Location** in applicable **3xx** | Specifies redirect target. | 303 See Other with Location: /jobs/job-71 |
| **Link** | Publishes typed relationships between context and target. | Link: </orders?page=2>; rel="next" |
| **Allow** | Lists methods permitted on the resource, especially with **405**. | Allow: GET, HEAD |
| **Content-Location** | Associates the payload representation with a URI per HTTP semantics. | Use appropriately for representations; does not replace Location. |

### 6.1. POST Creating a Resource

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"customerId":"cust-17"}

HTTP/1.1 201 Created
Location: /orders/ord-123
Content-Type: application/json

{"id":"ord-123","status":"PENDING"}
~~~

**Location** is the header carrying resource-creation semantics. A 201 response can also include **Link** headers with context-appropriate relations, such as documentation describing the resource; carefully determine the context per response semantics rather than assuming every **rel="self"** points to the created resource. Never replace Location with Link assuming all clients will understand how to retrieve the new resource, as many clients rely on **201 + Location** as a standard HTTP convention.

If the API does not need a Link pointing to the resource itself, omit it and keep Location. A Link header is not required for a REST API to return a valid **201**.

### 6.2. 202 Accepted: Linking to a Tracking Job

A report generation request may be accepted for background processing:

~~~http
POST /exports HTTP/1.1
Content-Type: application/json

{"format":"csv"}

HTTP/1.1 202 Accepted
Content-Type: application/json
Link: </jobs/job-71>; rel="https://api.example.com/rels/job-status"

{"jobId":"job-71","state":"QUEUED"}
~~~

Since **202** does not guarantee the job will succeed, the client needs to monitor the job status resource. Here the relation is an API-defined **extension relation**; Link only publishes the relationship and does not replace the **GET /jobs/job-71** contract.

Do not assume **rel="next"** fits a job-status link: "next" normally denotes the next element in a sequence, not an asynchronous operation awaiting completion.

### 6.3. Link Is Not a Redirect Directive

~~~http
HTTP/1.1 200 OK
Link: <https://docs.example.com/orders>; rel="help"
~~~

The client is **not instructed to automatically redirect to the documentation page**. It is a semantic link the client may follow if supported. To redirect an HTTP request, the server uses 3xx statuses and **Location** per standard semantics. Never return **200 + Link rel="next"** expecting a browser to navigate automatically to the next page.

## 7. Links in Headers vs. Links in the Body: Which to Choose?

Both approaches can coexist:

### 7.1. Links in HTTP Headers

~~~http
HTTP/1.1 200 OK
Link: </orders?cursor=c2>; rel="next"
Content-Type: application/json

{"items":[{"id":"ord-105"},{"id":"ord-104"}]}
~~~

**Pros:**

- Separates navigation metadata from the domain JSON structure.
- Publishes links on responses without depending on a specific payload media type.
- Clients or middleware inspecting HTTP headers can observe relations.
- Uses the Web Linking standard instead of each API inventing fields like **nextPageUrl**.

**Limitations:**

- Not every SDK or UI ships with a compliant Link header parser.
- Some gateways or CORS configurations may strip or block JavaScript from reading the header as expected.
- Hard to describe complex actions including methods, request schemas, or preconditions using Link alone.
- Some engineering teams prefer JSON envelopes, requiring clear standardization and documentation.

### 7.2. Links in the Body

~~~json
{
  "items": [
    {"id":"ord-105"},
    {"id":"ord-104"}
  ],
  "_links": {
    "next": {"href": "/orders?cursor=c2"},
    "first": {"href": "/orders"}
  }
}
~~~

This is an **illustrative hypermedia-style JSON structure**, not a direct serialization of RFC 8288. If adopting HAL or another hypermedia format, adhere to its media type, schema, and semantics; never assume any object with a **_links** field is automatically HAL-compliant.

### 7.3. Selection Matrix

| Criterion | Link Header | JSON Body Links |
| --- | --- | --- |
| Simple navigation metadata | Suitable. | Also suitable. |
| Attaching relations to the whole response | Very natural. | Must define placement inside an envelope. |
| Clients working strictly with JSON models | Needs parser/header access. | Easy access from parsed JSON objects. |
| Multiple media types for one resource | Reusable at the HTTP layer. | Each media type defines its own structure. |
| Forms/actions with methods and required fields | Insufficient with Link alone. | Requires an action-capable hypermedia format or additional contract. |
| Browser CORS | May require exposing the header. | Body data is governed by standard CORS response access. |

You do not have to choose exclusively one. If publishing next in both Link headers and body, guarantee **both values stay consistent** with identical filters, sorting, and cursors; avoid creating two conflicting sources of truth.

## 8. Server Design: Generating Safe, Stable Links

### 8.1. Do Not Concatenate URLs with Raw Strings

The pseudocode below is error-prone:

~~~text
link = "<" + "/orders?status=" + userStatus
       + "&cursor=" + rawCursor + ">; rel=\"next\""
~~~

If **userStatus** or **rawCursor** is not validated and encoded properly, `&`, spaces, `>`, newlines, or special characters can corrupt the URI or header syntax. Uncontrolled data must never inject extra headers or redirect clients to another host.

Link construction rules:

1. Construct URIs using a **URI builder** that encodes path segments and query parameters properly.
2. Restrict **sort/filter** to allowlists and bound page sizes.
3. Use **opaque cursors** that are authenticated/signed or backed by server-side state; never trust client-supplied IDs/tenants from untrusted tokens.
4. Build link targets from a **trusted base path/public origin**; when emitting absolute URLs behind a reverse proxy, configure trusted forwarded headers.
5. Preserve full query context per contract and never put sensitive access tokens in query strings.
6. Test header syntax, relative URI resolution, and visibility through gateways/CORS.

### 8.2. Java/Spring MVC Example

Example using Spring MVC and URI builder. Service/query models are stubbed interfaces to focus on building the HTTP response.

~~~java
import java.util.List;
import java.util.HashMap;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

record OrderView(String id, String status) {}
record OrderSlice(List<OrderView> items, String nextCursor) {}

interface OrderQueryService {
    OrderSlice listForCurrentUser(String status, int limit, String cursor);
}

@RestController
@RequestMapping("/orders")
class OrdersController {
    private final OrderQueryService service;

    OrdersController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    ResponseEntity<List<OrderView>> list(
            @RequestParam(defaultValue = "PAID") String status,
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(required = false) String cursor) {

        // Illustrative contract: limit in [1, 100].
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid page size");
        }

        OrderSlice page = service.listForCurrentUser(status, limit, cursor);
        HttpHeaders headers = new HttpHeaders();
        headers.setCacheControl("private, no-store");

        String firstUri = ordersUri(status, limit, null);
        headers.add("Link", "<" + firstUri + ">; rel=\"first\"");

        if (page.nextCursor() != null) {
            String nextUri = ordersUri(status, limit, page.nextCursor());
            headers.add("Link", "<" + nextUri + ">; rel=\"next\"");
        }

        return ResponseEntity.ok()
                .headers(headers)
                .contentType(MediaType.APPLICATION_JSON)
                .body(page.items());
    }

    private static String ordersUri(
            String status, int limit, String cursor) {
        UriComponentsBuilder builder =
                UriComponentsBuilder.fromPath("/orders")
                        .queryParam("status", "{status}")
                        .queryParam("limit", limit);
        Map<String, Object> variables = new HashMap<>();
        variables.put("status", status);
        if (cursor != null) {
            builder.queryParam("cursor", "{cursor}");
            variables.put("cursor", cursor);
        }
        // Encode reserved characters inside query variable values as well.
        return builder.encode().buildAndExpand(variables).toUriString();
    }
}
~~~

**Assumptions to complete in a real system:**

- **OrderQueryService** must validate status/filters, principal data permissions, cursor signatures, expiry, and sort/limit bounds; the controller **does not guarantee** these on its own.
- If listForCurrentUser receives an invalid cursor, map it to **400 Bad Request** with appropriate Problem Details; the snippet omits exception handlers.
- **ordersUri** builds a relative URI starting with **/orders**, avoiding trusting caller-controlled Host headers. If the API runs under a prefix/public base path, configure and test that path.
- Emitting multiple **Link** header fields is valid; some gateways may combine them on forwarding. Clients must parse both forms.
- **first** is meaningful only if the endpoint truly supports fetching the first page with the same filters. This example carries a fixed status across requests.
- Never emit Links containing bearer tokens or personal user information.

The controller returns **200 OK** with an empty list when no records match, and **no next link** on the final page. Contracts can optionally return a JSON envelope with hasNext, though it is not required once clients use Link headers.

### 8.3. Checking Links Through a Gateway

In production, gateways may add route prefixes, terminate TLS from public HTTPS to internal HTTP, or serve multiple hosts. If an application constructs absolute URIs from untrusted **Host** or **X-Forwarded-Host** headers, attackers can manipulate Link or Location targets.

Use configured public base URLs and proper trusted proxy rules; verify schemes and hosts in actual post-gateway responses. Test with forged Host headers to confirm the server never emits Links pointing to attacker-chosen domains.

## 9. Client: Interpreting Links Correctly Without Following Blindly

### 9.1. How Clients Should Process Links

~~~mermaid
flowchart TD
    A[Receive HTTP response] --> B{Link header present?}
    B -->|No| C[Stop or use body contract]
    B -->|Yes| D[Parse Link header per spec]
    D --> E[Filter supported relation types]
    E --> F{Valid rel=next present?}
    F -->|No| C
    F -->|Yes| G[Resolve target URI]
    G --> H[Check scheme, origin, scope, and permissions]
    H --> I{Target allowed?}
    I -->|No| J[Reject / report error]
    I -->|Yes| K[GET next with safe authentication]
~~~

Important steps:

- **Do not parse by splitting on commas or semicolons**. Use a parser handling angle brackets, quoted-strings, escapes, and parameter syntax.
- **Select only understood relations**. Multiple links with the same or different relations may exist; define a policy when multiple targets share a rel.
- **Resolve URI-references** against the appropriate context; never assume every href is absolute.
- **Do not automatically forward Authorization to unknown hosts**. For cross-origin links, apply origin allowlists/trust boundaries or prompt accordingly.
- **Enforce bounds**: max page count, link cycles, cursor TTL, 429/5xx handling, timeouts, and cancellation.
- **Never treat URLs appearing in Link as privileged commands**. Relations only describe resources; permissions and methods are governed separately.

### 9.2. Client Pseudocode Example

~~~text
response = GET("/orders?status=PAID&limit=20")
consume(response.body.items)

visited = set()
while response.status == 200:
    nextTarget = parseLinkRelations(response.headers).first("next")
    if nextTarget is absent:
        break

    nextUrl = resolveRelativeUrl(response.url, nextTarget)
    require isAllowedApiTarget(nextUrl)
    require nextUrl not in visited
    visited.add(nextUrl)

    response = GET(nextUrl, boundedRetryPolicy)
    if response.status != 200:
        handleHttpError(response)
        break
    consume(response.body.items)
~~~

This is pseudocode, not a copy-pasteable Link parser library. In real applications, enforce total page/resource limits and avoid rendering duplicate records if retried responses replay items.

### 9.3. Common Parsing Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Splitting directly on **,** | Breaks fields containing commas inside quotes or URI-references. | Use a Link-syntax-aware parser. |
| Treating **rel="next prev"** as a single relation | Fails to recognize next and prev. | Split space-separated relation lists. |
| Reading only the first Link header | Misses next if first or describedby comes first. | Process all valid link-values. |
| Treating relative URIs as absolute | Requests wrong host/path. | Resolve against the appropriate context. |
| Treating title as the relation type | Breaks when server localizes titles. | Use rel, never title, for program logic. |
| Following any link returned by the API | Risks sending requests to malicious domains. | Validate scheme, origin, permissions, and intent. |
| No cycle protection | Buggy server emitting next pointing to an earlier page causes infinite loop. | Track visited URLs/cursors and cap page count. |

## 10. Security, CORS, and Caching

### 10.1. Links Do Not Grant Access

A response header:

~~~http
Link: </admin/reports>; rel="related"
~~~

does not prove the signed-in user has permission for **GET /admin/reports**. When the client follows the link, the API must still enforce authentication, resource/tenant authorization, rate limits, and data policies. Servers should also emit only permission-appropriate links in capability-driven hypermedia contracts, yet **hiding links never substitutes for authorization at the target endpoint**.

If a cursor token belonging to tenant A appears in a Link, tenant B must not be able to use that token to read A's data. Re-verify current identity and permissions on every GET, even when cursors are signed.

### 10.2. Links and SSRF Risk

Server-side clients are sometimes programmed to automatically follow links in API responses. A Link pointing to an internal network, cloud metadata address, or spoofed domain can become a **server-side request forgery (SSRF)** vector if the client trusts every target.

Example untrusted target:

~~~http
Link: <http://127.0.0.1:8080/internal>; rel="next"
~~~

Clients **must not** automatically follow this link simply because rel is next. Validate schemes, origins, resolved IP/DNS addresses, disallow redirects to forbidden hosts, and protect credentials. For public API pagination, a sound policy is **accepting next only on the same origin or published allowlisted origins**.

### 10.3. Browser JavaScript and CORS

A frontend on a different origin calling the API with **fetch** can receive a successful response yet **fail to read the Link header** if the server does not expose it via CORS:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: Link
Link: </orders?cursor=c2>; rel="next"
~~~

**Access-Control-Expose-Headers** lets JavaScript read headers outside the CORS-safelisted defaults. CORS configuration must also satisfy other requirements such as credentials and allowed origins; adding that header alone is not sufficient in every case.

If the API serves user data, avoid overly permissive CORS rules. For credentialed requests, enforce explicit allowed origins instead of opening responses to all origins.

### 10.4. Caching

Link headers are **part of HTTP response metadata**, so design them alongside caching behavior:

- Public, rarely changing collection pages can be cached per policy with **Cache-Control** and suitable validators.
- Pages containing user/tenant-private data should use **private** or **no-store** based on sensitivity; prevent CDNs from caching and sharing Links containing private cursors across users.
- If responses are revalidated with ETag/Last-Modified, navigation metadata must remain consistent with the served representation and data state.
- Never assume **rel="next"** guarantees the target URI will always return fixed content on future GETs.

Cursor pagination over rapidly mutating collections requires caution around caching. If an application actively produces immutable snapshots, caching becomes easier, provided snapshot expiration and access permissions are clearly enforced.

### 10.5. Observability and Sensitive Data

APIs should monitor responses emitting next, invalid/expired cursor rates, deep-page latency, 429s, and incomplete traversals. However, Links may carry cursors and filters; access/gateway logs should avoid storing raw URLs/tokens containing sensitive values unnecessarily. Use route templates, request IDs, and properly redacted telemetry.

## 11. Describing Link Headers in OpenAPI 3.1

OpenAPI can document **Link** as a response header:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    get:
      summary: List orders with Link-based pagination
      parameters:
        - in: query
          name: status
          schema:
            type: string
            enum: [PAID, PENDING, CANCELLED]
            default: PAID
        - in: query
          name: limit
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: cursor
          description: Opaque cursor from previous page
          schema:
            type: string
      responses:
        '200':
          description: Data page. Link next is present only when more pages exist.
          headers:
            Link:
              description: >
                Per RFC 8288. May contain multiple link-values
                (next, first, prev, etc.) across one or more Link fields.
                Clients must parse relations and URI-references per spec.
              schema:
                type: string
              example: '</orders?status=PAID&limit=20&cursor=c2>; rel="next"'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderList'
        '400':
          description: Invalid filter, limit, or cursor
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Invalid or missing authentication
        '403':
          description: Forbidden from viewing collection
        '429':
          description: Too many requests
components:
  schemas:
    OrderList:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items:
            type: object
            properties:
              id: {type: string}
              status: {type: string}
    Problem:
      type: object
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
~~~

**Two easily confused uses of "Link":** OpenAPI also features a **Link Object** describing design-time links between operations. That **does not mean** the server actually emits an **HTTP Link header** at runtime. To document RFC 8288 headers, use **responses.headers.Link** as shown above.

The template models **Link** as a string because HTTP parsers receive potentially combined header fields; at runtime, values may hold multiple link-values, and not all client generators automatically emit compliant Web Linking parsers. Do not treat an OpenAPI header declaration as proof that SDKs handle relations properly.

## 12. Testing Link Headers at HTTP and Application Levels

### 12.1. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| L01 | First page with more records than limit | **200**; Link includes **rel="next"** pointing to next page with matching filter/limit. |
| L02 | Final page or empty collection | **200**; **no rel=next**; valid body. |
| L03 | Multiple rows sharing timestamp key | Cursor advances without skips/duplicates thanks to unique tie-breaker. |
| L04 | Two Link fields with same header name | Client receives and parses all relations. |
| L05 | Single Link header with comma-separated link-values | Parser extracts next, first, and describedby. |
| L06 | Title containing commas or quoted strings | Link-values are not split incorrectly. |
| L07 | rel containing multiple relation types | Client recognizes each relation from rel value. |
| L08 | Relative target URI | Client resolves origin and path accurately. |
| L09 | Tampered/expired cursor or altered filter | Server rejects per contract; no cross-tenant data leaked. |
| L10 | Client holds token of another tenant | Every page enforces authorization; no out-of-scope data returned. |
| L11 | Header points to untrusted host/IP | Client neither follows automatically nor sends Authorization. |
| L12 | API called via gateway/reverse proxy | Link scheme, host, and prefix reflect public origin. |
| L13 | Cross-origin web frontend | Can read **Link** when CORS exposes it properly; permissions not overly broad. |
| L14 | Per-user/tenant cached responses | Next cursors and data never shared across users. |
| L15 | POST creating resource | **201 + Location** accurate; any Link header does not conflict. |
| L16 | 202 Accepted with job link | Extension relation documented; client does not assume job finished. |
| L17 | next link loops back to current page | Client detects loop or hits safety cap. |

### 12.2. curl Examples

~~~bash
# -i shows status line, response headers, and body.
curl -i \
  -H 'Authorization: Bearer <access-token>' \
  'https://api.example.com/orders?status=PAID&limit=2'

# -I sends HEAD: observes relevant metadata if the endpoint supports it.
curl -I \
  -H 'Authorization: Bearer <access-token>' \
  'https://api.example.com/orders?status=PAID&limit=2'
~~~

For **HEAD**, the server should return metadata consistent with the corresponding GET per HTTP semantics, without a response body; exact Link presence depends on endpoint design. **Never treat HEAD as proof** that list contents are returned properly without testing actual GET.

### 12.3. Spring MockMvc Example

Assuming the repository/service in Section 8 returns two orders and a next cursor:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

var response = mockMvc.perform(get("/orders")
        .param("status", "PAID")
        .param("limit", "2"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$[0].id").value("ord-105"))
    .andReturn()
    .getResponse();

// Do not assume the response has only a single Link header field.
assertThat(response.getHeaders("Link"))
    .anyMatch(value -> value.contains("rel=\"next\""));
~~~

The snippet assumes the test environment emits a **Link** header containing next. When responses emit **multiple Link fields**, inspect **getHeaders("Link")** with a proper Link parser to assert each relation rather than assuming a single value. If Spring Security is enabled, tests require an authorized identity and representative seed data.

### 12.4. Test Syntax and Traversal, Not Just Substring Matching

A thorough test should:

1. Collect all **Link** header values in the response.
2. Parse per Web Linking syntax and extract relation type **next**.
3. Resolve the target to an absolute URI against the context.
4. Verify path, filters, limit, and target origin policy.
5. Use that resolved target to GET the next page.
6. Verify zero duplicates/omissions on static data and proper final-page handling.
7. Repeat through the gateway and CORS frontend when used in production.

Tests checking only **rel="next"** substrings can pass even if the target URL drops filters or emits broken cursors, so test end-to-end by following server-issued links.

## 13. Common Anti-Patterns

| Anti-Pattern | Why Is It Risky or Hard to Use? | Better Design |
| --- | --- | --- |
| Naming every target URL **next** | Loses relation semantics; clients cannot tell what each link is for. | Use proper registered relations or documented extension URIs. |
| Using **Link** instead of **Location** on resource creation POST | HTTP clients miss clear 201/Location semantics. | Keep Location; Link serves only as supplementary metadata. |
| Using **Link** to imply POST/PATCH without a contract | Link alone conveys no HTTP method, body schema, or permissions. | Use operation contracts or action-capable hypermedia formats. |
| Emitting next as **?cursor=...** while dropping filters | Clients receive a different result set. | Preserve filter/sort/limit or bind all of them inside the cursor. |
| Emitting next on the final page | Clients may poll endlessly or see duplicate data. | Emit next only when more data exists per contract. |
| Parsing Link by splitting on commas | Fails on quoted strings or complex URI syntax. | Use an RFC 8288-compliant parser. |
| Using unsigned Base64 as cursor | Clients can tamper with IDs, tenants, or filters. | Sign/MAC or use opaque server-state tokens; enforce permissions per request. |
| Building absolute Links from untrusted Host headers | Host poisoning, links pointing to unintended domains. | Configured public base URL / trusted forwarded header policy. |
| Following every Link automatically with Authorization | Risks leaking tokens to unknown hosts / SSRF. | Origin/scheme allowlist and isolated per-audience authentication. |
| JSON body says next=A while Link header says next=B | Conflicting contracts cause inconsistent client behavior. | Pick one navigation source or generate both from the same result. |
| Enabling shared caching on private responses | One tenant's cursors/data can leak to another tenant. | Cache-Control tailored to sensitivity and auth policy. |
| Emitting **last** arbitrarily on huge mutating collections | Computing last page can be costly or lack stable meaning. | Emit only relations the server can genuinely determine. |

## 14. Case Study Exercise: Orders API for Dashboard and Mobile App

### 14.1. Context

A commerce platform provides a REST API **GET /orders** serving a web dashboard and mobile app. Data grows by roughly **100,000 orders/day** with continuous updates. The API filters by **status**, sorts **createdAt DESC, id DESC**, and uses cursor pagination. The dashboard runs at **https://dashboard.example.com**; the API sits at **https://api.example.com** behind a reverse proxy. Each tenant may view only its own orders.

The backend team wants to use the **Link** header to publish the next page. The frontend team discovers **fetch** cannot read Link. An integration app also automatically follows every URL from Link and may forward bearer tokens to other hosts.

### 14.2. Tasks

1. Design responses for the first page and final page using **rel="next"** and **rel="first"** appropriately.
2. Specify what data the cursor or URL must retain so subsequent pages do not alter filters/sort.
3. Choose the minimal CORS configuration allowing the frontend to read Link.
4. Identify the risk if the backend builds absolute Links from client-supplied **Host** headers.
5. Propose safe link-following rules for clients; may bearer tokens be sent to other hosts?
6. Design a test proving no duplicated or skipped orders occur when multiple orders share timestamps.
7. Explain how the Link header differs from **Location** when creating an order via POST.

### 14.3. Reference Solution

**First page**, assuming more data exists:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Access-Control-Allow-Origin: https://dashboard.example.com
Access-Control-Expose-Headers: Link
Link: </orders?status=PAID&limit=20&cursor=signed-c2>; rel="next"
Link: </orders?status=PAID&limit=20>; rel="first"

{"items":[{"id":"ord-105"},{"id":"ord-104"}]}
~~~

**Final page:** omit **next**, optionally keep **first**. The server must return **200** with an empty collection if a valid page contains zero rows; 404 is not the default code for an empty collection.

**Cursor:** must retain seek keys **(createdAt, id)**, sort, filter, limit, tenant or permission scope, version, and expiration; protect with an authenticating signature or opaque state. The backend still checks current permissions and applies the tenant filter on every request.

**CORS:** expose **Link** and restrict allowed origins matching credential policies; never use CORS as a substitute for API authorization.

**Host header:** if untrusted Host values are used to construct absolute URLs, a request with a spoofed Host can cause responses to point to malicious domains. Emit relative URIs or use a trusted configured public origin.

**Client:** follow only needed relations, resolve targets, verify schemes and origin allowlists; **never automatically forward bearer tokens to other hosts**. Enforce cycle limits, page caps, and bounded retries.

**Testing:** seed orders with identical createdAt timestamps, use limit=2 across three pages, compare ID sets and order; follow exact URLs from Link for subsequent requests without fabricating cursors. Test changing filters, tenants, tampered tokens, and running through the proxy.

**Location:** synchronous order creation POST should return **201 + Location: /orders/{id}**. Link can add self or other relations, but never replaces Location semantics.

### 14.4. Follow-Up Questions

- If multiple translations of API documentation exist, which relation and attribute tell clients which language a link leads to?
- If a misconfigured response contains two next relations, should a client pick one arbitrarily or treat the contract as ambiguous and fail?
- If a client needs to cancel an order only when status is PENDING, is a plain Link header sufficient to describe the method and precondition?
- If an application adds Link to a 304 Not Modified response, can clients assume the 304 body contains JSON items?

**Hints:** **hreflang** hints at language; duplicate/ambiguous relations need clear rules or error reporting rather than arbitrary selection; Link alone does not express action forms; **304 has no body**, and clients reuse cached representations per HTTP semantics and updated metadata.

## 15. Web Linking Implementation Checklist for Link Headers

- [ ] Understand **Link** headers as relationship metadata, not raw URLs or HTTP commands.
- [ ] Each link has a **target URI-reference**, semantically accurate **rel**, and defined context.
- [ ] Use standard relations when appropriate; extension relations use stable, documented **URIs**.
- [ ] When multiple Links exist, serialize/parse lists accurately; never use naive comma splitting.
- [ ] Parsers handle URIs in **< >**, quoted-strings, and space-separated relation lists.
- [ ] Relative targets resolve accurately against context and public API base path.
- [ ] Exercise caution with **anchor**; do not override context when clients lack support.
- [ ] Pagination links **next/prev/first/last** are emitted only when meaningful targets exist.
- [ ] next links carry full filter/sort/limit/cursor context or recover context reliably from tokens.
- [ ] Keyset sorting has a unique tie-breaker; next cursor is derived from the last row **actually returned**.
- [ ] Cursors are checked for signature/state, expiration, scope, and authorization on every request.
- [ ] Never confuse **Link rel="next"** with an immutable snapshot or a promise to return next forever.
- [ ] **Location** retains HTTP 201/3xx semantics; Link conveys separate information.
- [ ] CORS exposes **Link** if cross-origin JavaScript reads it; auth/CORS follow proper policies.
- [ ] Never construct URIs from untrusted Host/forwarded headers or embed sensitive tokens in Links.
- [ ] Clients do not automatically follow unknown-origin links, do not leak bearer tokens, and enforce loop caps.
- [ ] Cache-Control matches user/tenant sensitivity; private cursors are never shared.
- [ ] Spring/controllers build Links with proper URI-builder encoding; gateways preserve scheme/host/prefix.
- [ ] OpenAPI documents **responses.headers.Link**, presence conditions, and supported relations.
- [ ] Test parsing, actual next URIs, final pages, permissions, CORS, proxy behavior, external links, and duplicate Links.

**Core takeaway:** **RFC 8288** standardizes how to state "how this resource relates to another resource" via **Link headers**, target URIs, and relation types. For REST APIs, Link is especially handy for advertising **next/prev/first** in pagination as well as description/help links. However, Link does not dictate HTTP methods, grant permissions, guarantee snapshots, or replace status codes or Location. Reliable designs combine **semantically sound relations, safe URIs/cursors, authorization, caching, OpenAPI, and end-to-end testing**.
