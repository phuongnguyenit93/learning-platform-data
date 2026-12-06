# URI, Origin, Scheme, Host, Port, Path, and Query

## Objectives and Scope

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson explains how to read and construct an HTTP API URI: which part determines the origin, which part identifies the resource, which part carries parameters, and which part is never sent to the server.

The module focuses on REST API design based on resources, URIs, HTTP methods, and HTTP status codes, along with clear data contracts. Understanding URIs helps you set request targets accurately, design consistent pagination and filtering, choose proper cache keys, document OpenAPI specifications, and test APIs with Java/Spring or equivalent technologies. URIs do not replace authentication, authorization, or retry and idempotency contracts.

After this lesson, you will be able to:

- Separate the scheme, authority, host, port, path, query, and fragment of an HTTP(S) URI.
- Determine whether two addresses share the same origin.
- Distinguish path variables, query parameters, and data belonging in the body or headers.
- Explain percent-encoding, the `+` character, delimiters, and the risk of multiple decoding passes.
- Use Java's URI API and Spring's builders without double-encoding or unintentionally altering structure.

## 1. URI and URL in the Context of HTTP APIs

A **URI** (Uniform Resource Identifier) is an identifier following a structured syntax. **URL** is the term emphasizing the role of locating and accessing a resource. In this lesson, HTTP(S) addresses are URIs that applications use as URLs to send requests.

Not every URI has a host or port. For instance, URIs using other schemes can have different structures. The rules for origin and default ports presented here focus on HTTP and HTTPS; do not apply them mechanically to every scheme.

A URI does not by itself state which database table stores the resource, which physical machine runs it, or which Java class handles it. A single domain can route through a gateway and multiple instances while keeping resources identified by stable public URIs.

Running example throughout this lesson:

```text
https://api.example.test:8443/v1/orders/ord-123?include=items&lang=vi#summary
```

| Component | Value | Role |
| --- | --- | --- |
| Scheme | `https` | Specifies the access mechanism and associated rules |
| Authority | `api.example.test:8443` | The authority portion in this example, consisting of host and port |
| Host | `api.example.test` | Target hostname |
| Port | `8443` | Explicitly specified port |
| Path | `/v1/orders/ord-123` | Resource path within that URI namespace |
| Query | `include=items&lang=vi` | Query portion per the API contract |
| Fragment | `summary` | Sub-resource or client-side state identifier; not sent in the HTTP request target |

`?` introduces the query, and `#` introduces the fragment; those delimiters are not part of the query and fragment values shown in the table. Delimiters are part of URI syntax, not characters to add or omit arbitrarily.

## 2. Scheme, Host, Port, and Authority

### 2.1. Scheme

The scheme precedes the first colon in a URI that has a scheme:

```text
https://api.example.test/orders
^^^^^
```

For HTTP APIs:

- `http` and `https` are two distinct schemes.
- HTTPS uses HTTP over a TLS-protected channel according to the mechanisms of the relevant protocol version.
- Choosing `https` does not automatically authenticate users or authorize access to an order.
- The scheme is not the HTTP version. `https` does not mean HTTP/2, and URLs normally do not contain the negotiated HTTP version.

Scheme names are case-insensitive. Nevertheless, clients and documentation usually write them in lowercase for consistent representation.

### 2.2. Host Is Neither a Path Nor a Fixed IP

In:

```text
https://api.example.test/orders
```

`api.example.test` is the host; `/orders` is the path. DNS and infrastructure may map a host to different addresses depending on time or network location. Changing a DNS record does not automatically change the origin of the URL being used, because origin is based on the hostname in the URL, not whether two hosts resolve to the same IP.

A host may be a domain name or an IP address under the applicable syntax. For IPv6 inside an authority, the address is enclosed in square brackets to distinguish the address colons from the port separator:

```text
https://[2001:db8::10]:8443/orders
```

In this example, `8443` is the port; you must not split the authority on every colon as if they were independent fields.

For ordinary ASCII domain names, host comparison is case-insensitive. That rule does not permit lowercasing the entire path and query.

### 2.3. Port and Default Ports

The port is the service port accessed at that authority. Default ports within the scope of this lesson:

| Scheme | Default Port |
| --- | --- |
| `http` | `80` |
| `https` | `443` |

Therefore:

```text
https://api.example.test/orders
https://api.example.test:443/orders
```

have the same scheme, host, and effective port. By contrast, `https://api.example.test:8443/orders` uses a different port.

Omitting the port means applying the scheme's default, not "whichever port the server happens to be listening on." If an application only listens on port `8080`, an `http` URI without a port still targets port `80`, unless appropriate forwarding infrastructure is in place.

### 2.4. Authority and User Information

In general URI syntax, an authority can contain components besides host and port, such as userinfo. However, you should not put passwords or access tokens into the authority of an API URL. HTTP contracts should use proper authentication mechanisms, typically via headers or published schemes.

The examples in this lesson only use authorities consisting of a host and an optional port. Never assume an authority can always be safely split using a single `split(":")` call.

## 3. Origin: The Tuple of Scheme, Host, and Effective Port

### 3.1. Origin Excludes Path and Query

For ordinary HTTP(S) URLs in this lesson, the origin is determined by:

```text
(scheme, host, effective port)
```

The origin of the running example URL is:

```text
https://api.example.test:8443
```

The path `/v1/orders/ord-123`, query, and fragment do not participate in this tuple. Two different resources can still belong to the same origin.

For example, using `https://api.example.test/orders` as the reference:

| Comparison URL | Same Origin? | Explanation |
| --- | --- | --- |
| `https://api.example.test/products` | Yes | Only the path differs |
| `https://api.example.test/orders?page=2` | Yes | Only the query differs |
| `https://API.EXAMPLE.TEST:443/orders` | Yes | Equivalent ASCII host and both have effective port 443 |
| `http://api.example.test/orders` | No | Different scheme |
| `https://api.example.test:8443/orders` | No | Different effective port |
| `https://admin.example.test/orders` | No | Different host |
| `https://example.test/orders` | No | Different host, even though domains are related |

`http://localhost:8080` and `http://127.0.0.1:8080` also have different origins. Reaching the same machine does not make the two host strings identical.

### 3.2. Origin in Browser Policies

Browsers use origin in mechanisms such as the same-origin policy and CORS. A page at `https://shop.example.test` calling an API at `https://api.example.test` is a cross-origin interaction, even though both hosts share `example.test`.

Key distinctions:

- Same origin does not mean a user is authorized to read every resource on that origin.
- Different origin does not prevent a Java HTTP client from sending a request.
- CORS primarily governs access behavior from browser environments; it does not replace authentication or authorization on the server.
- Same-site and same-origin are different concepts; do not infer origin solely from the root domain.

This lesson uses origin to clarify address boundaries. Detailed CORS configuration and browser policies are separate topics.

### 3.3. Origin, Host, and the Origin Header Serve Different Roles

Suppose a web page at `https://shop.example.test` sends a request to the API:

```http
GET /orders/ord-123 HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
```

In this example:

- `Host` is the target authority of the HTTP/1.1 request.
- `Origin` describes the initiator's origin per the client's relevant mechanism.
- The two headers do not have to carry the same value.
- Not every request includes an `Origin` header.

The `Origin` header contains neither a path nor a query in this typical form. Nor is it proof of identity: a non-browser client can forge headers, so the server must not rely on it alone to grant business permissions.

## 4. Path: Route Within the Resource Space

### 4.1. Segments Are Not Directories on Disk

```text
/v1/orders/ord-123/items
```

This path has segments `v1`, `orders`, `ord-123`, and `items`, separated by `/`. These segments are part of the identification contract; they do not force the server to have an `orders` directory or a database table of the same name.

In resource design:

- `/orders` may identify the collection of orders.
- `/orders/ord-123` may identify a single order.
- `/orders/ord-123/items` may identify the collection of line items for that order.

These are API modeling choices, not automatic meanings inherent to any similar path string. The HTTP method and contract indicate what interaction the request performs against that target.

### 4.2. Path Variables Are Documentation and Framework Notation

```text
/v1/orders/{orderId}
```

is a pattern in documentation or a router. An actual request typically looks like:

```text
/v1/orders/ord-123
```

The name `orderId` is not sent as separate metadata on the wire. The framework matches the pattern and supplies the corresponding value, for example via `@PathVariable("orderId")` in Spring.

### 4.3. Case Sensitivity, Trailing Slashes, and Normalization

Do not assume the following URIs are equivalent:

```text
/orders/ord-123
/Orders/ord-123
/orders/ord-123/
/orders//ord-123
```

Paths are generally treated as case-sensitive unless the application publishes another rule. Trailing or repeated slashes can also alter the path. A server may configure redirects or aliases, but that behavior must be aligned across routers, proxies, clients, and caches.

Do not automatically lowercase entire URLs, strip trailing slashes, or rewrite paths assuming it is merely formatting. Syntactic normalization does not tell you whether two resources share the same business meaning.

## 5. Query: Structure Interpreted by the API Contract

### 5.1. Query Begins After the Question Mark

```text
/v1/orders?status=PENDING&page=0&size=20
```

In this common parameter representation, the query consists of name–value pairs separated by `&`:

| Name | Textual Value | Meaning per Example Contract |
| --- | --- | --- |
| `status` | `PENDING` | Filter orders by status |
| `page` | `0` | Retrieve the first page, since this API is 0-indexed |
| `size` | `20` | Requested page size |

HTTP and URI syntax do not prescribe that an API must paginate by page number, start at 0, or use specific parameter names. Another API might use cursors and different names.

The query is part of the URI, not optional metadata that can be arbitrarily dropped. Two URIs with different queries can produce different datasets, ordering, or representations and usually must be distinguished in caches.

### 5.2. Queries Are Not Always a Simple Map

The contract needs to specify the following cases:

| Query Shape | Question to Answer |
| --- | --- |
| `tag=java&tag=spring` | Does a repeated key form a list, take the first value, take the last value, or get rejected? |
| `sort=createdAt&sort=id` | Does the order of values determine sort priority? |
| `q=` | Is an empty string valid? |
| Missing `q` | How does an omitted parameter differ from an empty string? |
| `active=false` | Which boolean representations are accepted? |
| `size=-1` | Is this a type error or an out-of-range value? |

A parser that turns a query into a single-value map can silently drop data when keys repeat. Conversely, sorting all query pairs to "normalize" them can change meaning if order matters under the contract.

For queries with only independent filters, an application may specify that pair order does not affect results. But that cannot be assumed for every URI or every request-signing mechanism.

### 5.3. Path, Query, Headers, and Body Are Not Arbitrarily Interchangeable

| Need in Example | Appropriate Location per Contract |
| --- | --- |
| Select order `ord-123` | Path `/orders/ord-123` |
| Filter order collection or paginate | Query parameters such as `status`, `page`, `size` |
| Submit list of items to create an order | Request body per schema |
| Specify desired response media type | `Accept` header |
| Send Bearer authentication credentials | `Authorization` header |

These are choices for a concrete contract, not a claim that every identifier must live in the path. What matters is that client and server agree on each data source and its meaning.

Do not use the query string as the default place for passwords or tokens. URIs frequently appear in logs and diagnostic tools; authentication credentials should be designed at the proper contract boundary. Placing values in headers also does not replace proper protection and log sanitization.

## 6. Fragment: Never Sent in the Request Target

In:

```text
https://api.example.test/orders/ord-123?include=items#summary
```

the fragment is `summary`. When sending a standard HTTP/1.1 direct request, the client sends:

```http
GET /orders/ord-123?include=items HTTP/1.1
Host: api.example.test
```

`#summary` is absent from the request target. A server cannot use the fragment as a filter simply by waiting for its router to read it.

Browsers or applications may use the fragment to navigate within a document, express UI state, or perform resource-type-specific actions. Only if client code explicitly reads the fragment and places it into a query, body, or separate request does the server receive that data through the transmitted part.

Thus:

```text
/products?q=C#
/products?q=C%23
```

do not have the same structure. In the first line, `#` starts a fragment and the query contains only `q=C`. In the second line, `%23` represents a literal `#` inside the query value, such as when searching for the C# language.

## 7. Percent-Encoding: Encoding Data Inside Structure

### 7.1. Encoding Bytes Without Destroying Delimiters

Percent-encoding uses `%HH` to represent a byte. For non-ASCII characters, characters are typically encoded as UTF-8 bytes first and then percent-encoded according to position and applicable rules.

For example, the search term:

```text
Bàn phím
```

can be represented in a query value as:

```text
B%C3%A0n%20ph%C3%ADm
```

`%C3%A0` and `%C3%AD` represent the UTF-8 bytes of the accented characters; `%20` represents a space.

Characters requiring attention:

| Data Character | Percent-Encoded Form | Meaning Preserved |
| --- | --- | --- |
| Space | `%20` | A literal space in data |
| `+` | `%2B` | A literal plus sign |
| `&` | `%26` | Data, not a query pair delimiter |
| `=` | `%3D` | Data, not a parameter name–value separator |
| `#` | `%23` | Data, not the start of a fragment |
| `%` | `%25` | A literal percent sign |
| `/` | `%2F` | Encoded slash; acceptance and handling in paths require a clear contract |

Do not encode an entire URL as if every character were raw data. If `:`, `/`, `?`, and `&` serve structural roles, encoding the whole string breaks the intended target structure.

### 7.2. The Plus Sign Does Not Always Mean Space

In `application/x-www-form-urlencoded` form encoding, `+` commonly represents a space. Many query parameter libraries follow this convention as well.

However, `+` does not universally mean space across all URI components. If the search value is:

```text
C++
```

a clear way to transmit literal plus signs in a query is:

```text
q=C%2B%2B
```

If you send `q=C++` to a parser applying form rules, the received value may become `C` followed by two spaces. Client and server must share the same encoding contract.

`java.net.URLEncoder` produces data according to form-encoding rules, not as a tool for encoding full URIs or arbitrary path segments. It may suit a form-convention query value, but must not be applied to an entire URL expecting structure to remain intact.

### 7.3. Never Decode the Entire Query Before Splitting Parameter Boundaries

Consider the raw query:

```text
q=A%26B&sort=name
```

Under standard name–value conventions, there are two parameters:

```text
q    = A&B
sort = name
```

If you decode the entire query first into `q=A&B&sort=name` and then split on `&`, a literal `&` in the data turns into a delimiter. The right approach is to use a structure-aware parser that decodes each component according to the corresponding rules.

Similarly, multiple decoding passes can alter structure:

```text
%252F  -- decode once -->  %2F
%2F    -- decode again --> /
```

These are not states that can be treated as arbitrarily equivalent. Avoid having client, proxy, and application repeatedly decode without a clear convention.

### 7.4. Encoded Slashes in Paths Require Separate Consideration

An ID containing a slash does not automatically become a safe single path segment just because a client replaces `/` with `%2F`. Servers, proxies, and routers may reject, preserve, or decode encoded slashes under different rules.

The contract should define the allowed character domain for IDs and how they are passed. Restricting IDs to letters, digits, and clear characters like hyphens simplifies routing considerably. Do not expand the ID character set arbitrarily merely because a URI builder accepts any input string.

## 8. URI References and Resolving Relative Addresses

### 8.1. With Scheme vs. Without Scheme

A URI reference can be a URI with a scheme:

```text
https://api.example.test/v1/orders/ord-123
```

or a relative reference requiring a base URI:

```text
ord-123
../products/prd-10
/v1/orders/ord-123
```

A reference starting with `//` supplies a new authority and inherits the scheme from the base. It is not the same case as a path starting with a single `/`.

### 8.2. The Base URI Determines the Result

Given the base:

```text
https://api.example.test/v1/orders/
```

relative references resolve as follows:

| Reference | Resolved Result |
| --- | --- |
| `ord-123` | `https://api.example.test/v1/orders/ord-123` |
| `../products/prd-10` | `https://api.example.test/v1/products/prd-10` |
| `/health` | `https://api.example.test/health` |
| `//files.example.test/report.pdf` | `https://files.example.test/report.pdf` |
| `https://partner.example.test/orders` | `https://partner.example.test/orders` |

A trailing slash in the base matters greatly:

```text
Base:   https://api.example.test/v1/orders/
Ref:    ord-123
Result: https://api.example.test/v1/orders/ord-123

Base:   https://api.example.test/v1/orders
Ref:    ord-123
Result: https://api.example.test/v1/ord-123
```

In the second case, the final segment of the base path is replaced when resolving the relative path. You cannot replace standard resolution algorithms by blindly appending `/` to every string.

### 8.3. Links in APIs

`Location` headers after resource creation or links inside bodies can contain URI references. Clients must know which base URI applies and whether cross-origin targets are permitted under the contract.

A link starting with `/` preserves the scheme and authority when resolved against a typical base, but resolves from the path root. If an API is published under a `/api` prefix, `Location: /orders/ord-123` may omit that prefix. Links should be constructed against the public address, not solely against internal application routes.

## 9. Working with URIs in Java

### 9.1. Reading Individual Components with java.net.URI

```java
URI target = URI.create(
        "https://api.example.test:8443/v1/orders/ord-123"
        + "?include=items&lang=vi#summary");

System.out.println(target.getScheme());
System.out.println(target.getHost());
System.out.println(target.getPort());
System.out.println(target.getRawPath());
System.out.println(target.getRawQuery());
System.out.println(target.getRawFragment());
```

`URI` belongs to `java.net`. Corresponding output:

```text
https
api.example.test
8443
/v1/orders/ord-123
include=items&lang=vi
summary
```

Crucially, `URI` parses syntax; it does not prove that a server exists or that a resource is reachable. A URI reference may also be relative, in which case components like scheme and host can be absent.

### 9.2. Omitted Ports Are Not Filled In by getPort

```java
URI target = URI.create("https://api.example.test/orders");
System.out.println(target.getPort());
```

The result is `-1`, indicating no explicit port was specified. When computing an HTTP(S) origin, the application must use the effective port `443` for `https` or `80` for `http`, rather than treating `-1` as an actual network port.

`URI.equals()` is also not a same-origin check. Comparing URIs and determining origin are two separate problems; origin considers only scheme, host, and effective port under the applicable rules.

### 9.3. Raw Components Differ from Decoded Components

```java
URI target = URI.create(
        "https://api.example.test/products?q=A%26B");

System.out.println(target.getRawQuery());
System.out.println(target.getQuery());
```

Output:

```text
q=A%26B
q=A&B
```

`getQuery()` does not return a parameter map. It returns the query component decoded according to `URI`'s mechanism. If you take that result and split it on `&`, you break data boundaries as analyzed earlier.

Use your framework's parameter parser or a library aligned with your query contract. Likewise, do not manually decode a value again if the router or request parser has already decoded it.

### 9.4. Resolving References with resolve

```java
URI base = URI.create("https://api.example.test/v1/orders/");
URI detail = base.resolve("ord-123");

System.out.println(detail);
```

Output:

```text
https://api.example.test/v1/orders/ord-123
```

`resolve` resolves a reference relative to a base; it does not guarantee every input keeps the same origin. A reference providing a new scheme or authority can change the target as shown in earlier examples.

`normalize()` can normalize syntactic components supported by that API, such as resolving dot segments in a path. It knows nothing about business rules, does not determine resource equivalence, and does not replace validating whether the target matches the contract.

URI and URL parsers across different environments also do not necessarily share identical input-handling rules. Do not rely on a browser accepting a string to conclude `java.net.URI` will parse it identically, or vice versa.

## 10. Building URIs and Receiving Parameters in Spring

### 10.1. Passing Raw Data into the Builder in the Right Mode

This example uses Spring Web and `Map.of` from JDK 9+. Template variables are encoded after expansion according to the builder's configuration:

```java
URI target = UriComponentsBuilder
        .fromUriString("https://api.example.test")
        .pathSegment("v1", "products")
        .queryParam("q", "{q}")
        .queryParam("page", 0)
        .queryParam("size", 20)
        .encode()
        .buildAndExpand(Map.of("q", "C++ & Java"))
        .toUri();

System.out.println(target);
```

`URI` is in `java.net`, `Map` is in `java.util`, and `UriComponentsBuilder` is in `org.springframework.web.util`.

Output:

```text
https://api.example.test/v1/products?q=C%2B%2B%20%26%20Java&page=0&size=20
```

Here, `q` is declared as a URI variable. Calling `encode()` before expanding variables ensures data values are strictly encoded, including characters that can carry structural meaning like plus signs or `&` in this context.

The input is the raw string `C++ & Java`, not a pre-encoded string. If you pass an already encoded `%2B` into a flow that encodes `%` again, the result can become `%252B`: different data after one decode pass.

Do not assume every builder call chain in every order behaves identically. Distinguish raw data, already-encoded URIs, and template variables, and use the API matching the state of your input.

### 10.2. Receiving Queries in a Controller

Assume a configured controller with a `catalog` service:

```java
@GetMapping("/v1/products")
public ProductPage searchProducts(
        @RequestParam("q") String query,
        @RequestParam(name = "page", defaultValue = "0") int page,
        @RequestParam(name = "size", defaultValue = "20") int size) {
    return catalog.search(query, page, size);
}
```

The `ProductPage` DTO, controller configuration, imports, and service implementation are omitted. Annotations belong to Spring MVC. In this example, `GET` request parameters come from the query string according to the defined contract.

With the URI built above, the service must receive the keyword `C++ & Java`, not a string still containing `%2B`, nor `C` followed by two spaces.

Framework type conversion for `page` and `size` does not make every value valid. The contract still needs to define the starting page, minimum and maximum sizes, and error responses. Do not manually call `URLDecoder` on `query` merely because the data was percent-encoded on the wire.

If an API supports repeated keys to form a list, parameter types and binding rules must reflect that; do not bind to a single `String` and silently discard extra values.

### 10.3. Path Variables Follow the Same Contract

A mapping such as:

```java
@GetMapping("/v1/orders/{orderId}")
public OrderView getOrder(
        @PathVariable("orderId") String orderId) {
    return orders.getRequired(orderId);
}
```

reads the identifier from the path, not from a query parameter that also happens to be named `orderId`. The examples assume the service performs proper validation and authorization checks. Knowing an order's URI does not grant permission to access it.

## 11. Public Addresses vs. Addresses Behind a Proxy

A public request may use:

```text
https://api.example.test/api/v1/orders
```

while the gateway forwards it to the application as:

```text
http://orders-service:8080/v1/orders
```

These are two addresses on two different hops. The origin and prefix visible to users differ from the application's internal connection address.

When generating `Location`, pagination links, OpenAPI server URIs, or redirects, the API needs the appropriate public address information. Taking all values straight from the internal connection can cause responses to point to internal hosts or drop the `/api` prefix.

Infrastructure can pass original details via `Forwarded` or conventional headers like `X-Forwarded-*`. Applications should only interpret them according to trusted proxy configuration and deployment rules; never treat header values sent by arbitrary external requests as authoritative public addresses.

Verify generated links through the actual access path, including gateways and path rewrites, rather than testing the controller solely against its internal port.

## 12. How Do URIs Connect to Other Parts of a REST API?

| Topic | Connection to URIs |
| --- | --- |
| Resource | URIs identify interaction targets; paths need not mirror database tables |
| HTTP methods | The same URI can support different operations per method under the contract |
| Pagination and filtering | Queries or next-page references must have clear rules |
| Caching | Queries and target components can alter cache keys; matching path alone does not identify the same response |
| Content negotiation | The same URI can serve multiple representations selected via headers; include metadata like `Vary` when appropriate |
| Idempotency | A stable URI does not make a `POST` operation idempotent |
| Authentication, authorization | Knowing a URI is not authorization; origin is not user identity either |
| OpenAPI | Must document server URLs, path templates, and parameters matching public addresses |
| Testing | Must verify parsing, encoding, binding, links, and proxy behavior |

An important example: `/orders?page=0` and `/orders?page=1` may share the same origin, yet they are two distinct URIs serving two slices of data. Same origin does not mean same resource or same cache entry.

Conversely, two URLs with different origins might reach the same underlying business data. That does not erase browser origin boundaries or turn them into a single public address.

## 13. Cases Worth Verifying During Implementation

| Case | Expectation to Verify |
| --- | --- |
| HTTPS without port vs. HTTPS with `443` | Recognized as same origin by effective port despite different URI text |
| HTTPS changed to `8443` | Recognized as different origin |
| Changing `/orders` to `/orders/` | Exhibits published behavior rather than relying on accidental aliases at one layer |
| Queries containing `C++`, `A&B`, or accented text | Values reach the service with original meaning preserved after parsing and decoding |
| Repeated query keys | No silent data loss or unexpected reordering outside the contract |
| IDs containing encoded slashes | Behavior matches the ID character domain and supported routing layers |
| URI with fragment | Server does not receive the fragment as an automatic HTTP parameter |
| Base with vs. without trailing slash | Relative references resolve to the intended target |
| API running behind a gateway prefix | `Location` and links preserve the public origin and path prefix |
| Two accounts calling the same URI | Authorization is still enforced rather than relying on knowing the ID |

These checks test the URI contract, not just whether a string parses. A syntactically valid URI can still point to the wrong origin, select the wrong page, or carry corrupted data values.

## 14. Reading a URI Before Sending a Request

When encountering a new API address, answer these questions in order:

1. **Which scheme is used?** What are the access mechanism and default port?
2. **What is the authority?** Where are host and explicit port; are there components requiring special parser handling?
3. **What is the origin?** Compare the tuple of scheme, host, and effective port against relevant origins.
4. **What does the path identify?** Which segments are fixed, and which represent data per the contract?
5. **What structure does the query have?** How are data types, repeated keys, empty values, and order defined?
6. **Is there a fragment?** Which data is actually transmitted to the server?
7. **Are values already encoded?** Is there a risk of double encoding or multiple decoding passes?
8. **If it is a relative reference, what is the base?** Does the resolved result preserve the expected origin and prefix?

For `https://api.example.test:8443/v1/orders/ord-123?include=items&lang=vi#summary`, the appropriate reading is that the request targets the HTTPS origin on port 8443, the path identifies the order per contract, the query requests additional data and language, and the fragment does not enter the request target. HTTP method, headers, access permissions, and response schema must still be checked to understand the full resource interaction.
