# Distinguishing Path Components from Query Parameters

A client sends requests to the following two URLs:

~~~text
https://api.example.com/v1/books/42
https://api.example.com/v1/books?category=java&page=2
~~~

Both point to the same API host, but they express the **request target** differently. The first URL puts **42** in the **path**; the second puts filtering and pagination information in the **query**. To communicate accurately over HTTP, you need to know which part is the routing path, which part is the additional parameter string, where the boundary between them lies, and how they affect the request-response exchange.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The content focuses on path and query in an HTTP(S) URL, connecting them to HTTP methods, status codes, headers, bodies, caches, redirects, and request handling in Java applications.

After this lesson, you will be able to:

- Accurately separate **path** and **query** of a URL, even when fragments or encoded characters are present.
- Distinguish **path segment**, **path variable**, and **query parameter**, while understanding the limits of calling everything a “parameter.”
- Explain when to represent resource identifiers with path and when to use query for filtering, pagination, and representation selection.
- Understand how path and query appear in HTTP/1.1, HTTP/2, and HTTP/3.
- Avoid errors in URL string concatenation, percent-encoding, duplicate parameters, and cache key changes.
- Read path/query in Java and receive them through a Spring HTTP endpoint.

## 1. Where are path and query located in a URL?

For HTTP(S), a common URL has the form:

~~~text
scheme://authority/path?query#fragment
~~~

Example:

~~~text
https://shop.example.com:8443/v1/products/42?lang=vi&include=stock#details

scheme    = https
authority = shop.example.com:8443
path      = /v1/products/42
query     = lang=vi&include=stock
fragment  = details
~~~

In this example:

| Component | Indicator | Content | Typical role |
|---|---|---|---|
| **Path** | After authority, before question mark or fragment | **/v1/products/42** | Points to the target within the routing space |
| **Query** | After **?**, before **#** | **lang=vi&include=stock** | Supplements information for the request target |
| **Fragment** | After **#** | **details** | Client-side reference; not sent in HTTP request target |

**The first question mark appearing in a URI delimiter position** marks the start of the query. The hash sign starts the fragment. The **?** and **#** delimiters themselves are not part of the path or query content.

Cases:

~~~text
https://example.com/books/42           path: /books/42; query: none
https://example.com/books/42?          path: /books/42; query: empty
https://example.com/books/42?page=2    path: /books/42; query: page=2
https://example.com/books/42#reviews   path: /books/42; query: none
https://example.com/?q=java            path: /; query: q=java
https://example.com                    path: empty; query: none
~~~

Syntactically in URIs, **no query** differs from an **empty query**. For HTTP(S), a URL with an empty path is usually represented as request target **/** when sent in HTTP/1.1 origin-form; that does not mean the original URI parser already had `/` in its path.

> **First rule:** To know which part is path and which part is query, parse according to URI syntax. Do not guess based on field names, numeric values, or slashes appearing in data.

## 2. Path: an identifying path in the resource space

**Path** is the hierarchical component of a URI. When a URL contains an authority, an HTTP(S) path normally starts with **/** or is empty. A path can be divided into **segments** by slashes.

~~~text
/v1/users/42/orders/987
 |   |   |     |    |
 v1 users 42  orders 987
~~~

In many REST APIs, paths represent resources or hierarchical relationships:

| Path | Meaning *possibly* defined by the API convention |
|---|---|
| **/v1/books** | Collection of books |
| **/v1/books/42** | Book with identifier 42 |
| **/v1/users/7/orders** | Collection of orders belonging to user 7 |
| **/v1/users/7/orders/987** | Order 987 within the scope of user 7 |
| **/health** | Service health-check endpoint |

These meanings are decided by the **application**; RFC 3986 does not require segment names to be table names, primary keys, controllers, or real file paths on the server.

### 2.1. Path segment and path variable are not identical

**Path segment** is a URI syntax concept: a string lying between **/** delimiters. **Path variable** is a router/framework concept: a part of the path bound to a variable according to a route template.

Route example:

~~~text
Route template: /v1/books/{bookId}
Actual path:    /v1/books/42
Path variable:  bookId = "42"
~~~

In an actual URL, there is no special character signaling that **42** “is a variable.” It is simply data in a path segment. The framework uses the route template to extract the value.

Two patterns may accept similar paths depending on router rules:

~~~text
/v1/books/{bookId}
/v1/books/latest
~~~

If the server implements both, it must have clear route-selection rules. The path **/v1/books/latest** may be a fixed endpoint rather than **bookId = "latest"**.

### 2.2. Trailing / and letter case can matter

The following paths are syntactically distinct:

~~~text
/books/42
/books/42/
/Books/42
~~~

A server *may* be configured to treat them as equivalent or redirect, but there is no universal guarantee. When troubleshooting **404 Not Found**, inspect the exact path the HTTP client sent, including any trailing **/** and letter casing.

### 2.3. Dots and special segments

In URI references, **.** and **..** segments have special roles when resolving/normalizing paths:

~~~text
Base:      https://example.com/catalog/2026/page.html
Reference: ../books/42
Resolved:  https://example.com/catalog/books/42
~~~

Dot-segment rules are part of URI reference resolution and do not mean an API automatically grants filesystem access. Do not let proxy, router, and application layers decode/normalize paths in conflicting orders, especially when paths are used to select files or make access-control decisions.

## 3. Query: additional data for the request target

**Query** is the component after **?**. Example:

~~~text
GET /v1/books?category=java&page=2&sort=title HTTP/1.1
~~~

Many applications interpret queries in **key=value** form, with pairs separated by **&**:

| Key | Value | API-defined meaning |
|---|---|---|
| **category** | **java** | Filter by category |
| **page** | **2** | Select result page |
| **sort** | **title** | Select sort order |

This is a **common application convention**, not a mandatory rule of URI syntax. RFC 3986 allows a query to be a string with broader syntax; the server and framework decide whether that string is interpreted as parameters.

### 3.1. Query parameters can be optional, required, or repeated

All of these examples can be valid APIs if clearly defined by the server:

~~~text
/search?q=java
/search?q=
/search
/books?tag=java&tag=http
/books?fields=id,name
/books?include=author&include=publisher
~~~

Do not assume automatically that:

- Missing **q** is the same as **q=**.
- Two duplicate **tag** parameters always keep the first or last value.
- **fields=id,name** is always identical to **fields=id&fields=name**.
- Every query parameter is optional.
- Query parameter order never matters.

These depend on the **API contract** and the system's parser. With signed queries, cache keys, or multi-value selection mechanisms, changing parameter order or removing duplicates can alter behavior.

### 3.2. A query can carry many data types

Examples:

~~~text
/products?minPrice=100&maxPrice=500
/events?from=2026-11-01&to=2026-11-30
/articles?page=3&pageSize=20
/search?q=java%20http
/books?include=author,category
~~~

Query values inherently appear as character strings in the URI. The server parses, validates, and converts them into numbers, dates, enums, lists, or domain types per the API specification. Passing **page=abc** does not make it a DNS or TLS error; it is typically an application-layer parameter validation error.

### 3.3. Query is not the HTTP request body

The query is **part of the target URI**; the body is separate payload data in the HTTP message:

~~~http
POST /v1/books?dryRun=true HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"title":"HTTP Fundamentals","author":"An"}
~~~

In the example:

- **/v1/books** is the path.
- **dryRun=true** is an application-defined query.
- The JSON after the blank line is the **request body**.
- **POST** is the HTTP method, not part of the URL.

A query can appear in **GET, POST, PUT, PATCH, DELETE**, or other method requests per the API contract. There is no rule saying “GET has query while POST only has body.”

## 4. Path and query have different roles, yet both help define the target URI

In API design, a common guideline is:

- **Path** names the resource, resource collection, or route.
- **Query** supplies search, filter, pagination, sorting, or data-selection criteria.

Comparison examples:

| Need | Illustrative URL | How to read it |
|---|---|---|
| Get book with ID 42 | **/books/42** | Path holds the specific resource's ID |
| Get books by category | **/books?category=java** | Path selects book collection, query filters |
| Paginate books | **/books?page=2&size=20** | Query controls pagination |
| Details of order 987 | **/orders/987** | Path holds the order ID |
| Search orders by status | **/orders?status=paid** | Query filters the order collection |
| Choose returned fields | **/books/42?include=author** | Path selects book, query selects expanded data |
| Keyword search | **/search?q=java%20http** | Path is search endpoint, query holds keyword |

However, **HTTP does not mandate that IDs stay in path or filters stay in query**. An API can perfectly well support **/books?bookId=42** or **/search/java**. The application contract defines the meaning, while HTTP standards define communication semantics between client and server.

### A request target with a different query can be a different resource

Two URLs:

~~~text
https://api.example.com/books?category=java
https://api.example.com/books?category=network
~~~

share the **same path but have different target URIs**. Filter results, headers, bodies, or status codes may differ. Therefore, one should not say “the query is just decoration and not part of HTTP identification.”

Similarly:

~~~text
https://api.example.com/books/42?lang=vi
https://api.example.com/books/42?lang=en
~~~

can be treated by the server as two language versions of the same entity or two different processing targets depending on the API. Rely on the API contract rather than assuming path alone determines the entire response.

### Should filter data be put into the path?

There is no single answer. A few design suggestions:

1. Use clear, stable paths to describe core resources and relationships.
2. Use queries for flexible combinations of search, filter, sort, and pagination parameters.
3. Avoid using paths to encode too many independent options, which bloats routes and makes evolution harder.
4. Clearly define how missing, duplicate, empty, and invalid parameters as well as default values are handled.
5. When an API has complex search criteria, a request body can fit depending on the method and API design; do not force every long expression into the URL.

What matters is **consistency**, clear specification, and proper handling on the client side.

## 5. Delimiter characters and percent-encoding

When assembling path/query, characters used as **syntax** must be distinguished from characters meant as **data**. URIs allow percent-encoding via **%HH**, where **HH** is two hexadecimal digits representing a byte.

Example where a user searches for the exact string **a&b#c**:

~~~text
Raw concatenation (unintended):
https://example.com/search?q=a&b#c

Correct query per key=value convention:
https://example.com/search?q=a%26b%23c
~~~

In the raw URL, **&** is typically treated by the application's parser as a query parameter separator, and **#** starts a fragment so what follows does not enter the HTTP request target. With the encoded URL, the entire **a&b#c** can be decoded as the value of **q**.

| Data character | Typical percent-encoded form | Risk if left unencoded in delimiter position |
|---|---|---|
| Space | **%20** | Raw spaces are invalid in standard URIs |
| **#** | **%23** | Starts fragment |
| **&** in query value | **%26** | Many applications treat it as parameter separator |
| **=** in query value | **%3D** when preserving literal data | Many parsers use it to split key/value |
| **/** in a path segment | **%2F** when supported | Raw **/** separates segments |
| **?** when used as path data | **%3F** | Starts query |
| **%** as data | **%25** | Introduces **%HH** encoding |

### 5.1. Encoding varies by context

In general URIs, *reserved* characters can be valid in certain components. **/** or **?** can appear inside **query** under RFC 3986 syntax without ending the query; meanwhile, **#** marks the start of the fragment. Yet applications using key/value conventions may need to encode certain URI-allowed characters.

**Do not encode an entire URL as a single value**:

~~~text
Correct URL:
https://api.example.com/books/42?lang=vi

Wrong approach: encoding the scheme, path, and query delimiters too,
making the string no longer a valid HTTP(S) URL as intended.
~~~

Use a URI parser/builder and an appropriate encoder for the **path segment**, **query parameter value**, or specific component you are constructing.

### 5.2. Is + a space?

In the **application/x-www-form-urlencoded** convention, spaces are typically encoded as **+**. Example:

~~~text
User value:   java & http
Form-encoded: java+%26+http
Query:        q=java+%26+http
~~~

In general URI syntax, **+ is not by default a space**. Decoding depends on the application's convention. If a literal **+** is data in form encoding, it usually must be represented as **%2B**.

### 5.3. Unicode characters

Example keyword **cà phê**:

~~~text
https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Accented characters are encoded as UTF-8 bytes and percent-encoded, while the space in the example uses **%20**. In code, use URL-handling libraries that are explicit about UTF-8 and query conventions to avoid corrupting data.

### 5.4. Encoded slash is a sensitive case

~~~text
/files/a%2Fb
/files/a/b
~~~

These two paths differ in URI syntax. Some servers, proxies, or frameworks may decode **%2F** and treat it as **/**, while other systems reject it or keep it as-is. If a path variable value can contain slashes, know the router and gateway rules beforehand; do not assume encoding once suffices to pass arbitrary strings inside a segment.

## 6. Where do path and query appear in an HTTP request?

Consider the URL:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi&include=author#reviews
~~~

### 6.1. HTTP/1.1 sent directly to an origin server

Example request:

~~~http
GET /v1/books/42?lang=vi&include=author HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

In HTTP/1.1 **origin-form**:

- The request target contains **path and query**.
- The **Host** header specifies the target authority, including host and port when needed.
- The **https** scheme is used for the connection mechanism; it does not sit at the start of an origin-form request target.
- The **#reviews** fragment is **not** sent to the origin server in the request target.

Certain scenarios such as forward proxies can use the **absolute-form** request target in HTTP/1.1; therefore, do not conclude that an HTTP/1.1 request line *always* omits the scheme.

### 6.2. HTTP/2 and HTTP/3

In HTTP/2, the information is typically conveyed in pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/books/42?lang=vi&include=author
accept: application/json
~~~

HTTP/3 uses pseudo-headers with the same HTTP-layer semantics even though its QUIC transport differs from HTTP/2. **:path** holds the target URI's path and query; the fragment is not sent in `:path`.

### 6.3. Changing path or query can yield a different response

~~~text
GET /v1/books/42?include=author
GET /v1/books/42?include=publisher
GET /v1/books/99?include=author
~~~

You cannot reliably deduce status code or body from the URL alone. In a typical API, the third request might fetch a different resource due to the changed path ID; the first two might receive different representations due to the changed query. The server still considers method, permissions, headers, resource state, and processing logic.

## 7. How do path and query relate to HTTP cache and redirect?

### 7.1. Cache

A typical HTTP cache uses **request method and target URI** in its primary key to look up cached responses; request headers can influence variant selection via **Vary** and other cache rules.

~~~text
GET /books?category=java
GET /books?category=network
~~~

These two requests have **different target URIs** and must not share a cache entry merely because they share a path. Conversely, if path and query match, other details such as **Vary**, Cache-Control, access permissions, and response freshness still apply.

Be cautious when normalizing queries yourself:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

The two strings may be interpreted identically or differently by the server. **RFC 3986 does not claim that reordering query parameters always preserves meaning**.

### 7.2. Redirect

A server may return:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/books/42?lang=vi
Content-Length: 0
~~~

**Location** contains a new URI reference. When following the redirect, the client resolves the target URL and sends the next request per status code rules and client policy. The new URL's path and query can differ completely from the original request. A redirect does not mean swapping the query client-side without making a new request.

A **Location** consisting only of **?page=2** keeps the request URI's path and replaces its query upon resolution. When debugging redirects, check the original URL, Location header, and final URL after resolution.

## 8. Reading path and query in Java

### 8.1. java.net.URI separates components

~~~java
import java.net.URI;

public class PathQueryDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/v1/books/42?lang=vi&include=author#reviews"
        );

        System.out.println("Path: " + uri.getPath());
        System.out.println("Raw path: " + uri.getRawPath());
        System.out.println("Query: " + uri.getQuery());
        System.out.println("Raw query: " + uri.getRawQuery());
        System.out.println("Fragment: " + uri.getFragment());
    }
}
~~~

Expected output:

~~~text
Path: /v1/books/42
Raw path: /v1/books/42
Query: lang=vi&include=author
Raw query: lang=vi&include=author
Fragment: reviews
~~~

**getRawPath()** and **getRawQuery()** preserve percent-encoded strings; the methods without the **Raw** prefix return values decoded per the URI API. Note: **getQuery()** only returns a single query string; it does not automatically build a **key/value** parameter map for the application. If the query contains **q=a%26b**, **getQuery()** may return **q=a&b**; splitting the decoded string on **&** destroys the original data boundary. Use a parameter parser conforming to the proper convention, working from the raw query if necessary.

### 8.2. Building query values with the right encoder

Example for an API accepting queries per the HTML form convention:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class QueryValueDemo {
    public static void main(String[] args) {
        String keyword = "java & http";
        String encoded = URLEncoder.encode(
            keyword,
            StandardCharsets.UTF_8
        );

        URI target = URI.create(
            "https://api.example.com/search?q=" + encoded
        );

        System.out.println(target);
        // https://api.example.com/search?q=java+%26+http
    }
}
~~~

**URLEncoder** is designed for **application/x-www-form-urlencoded**, so spaces become **+**. Do not use this encoder for an entire URL or a path segment and assume the result is valid in every API. When building complex URLs, prefer a URI builder that separates path segments and query values.

### 8.3. Avoiding mistakes when resolving relative paths onto a base URI

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("books/42?page=2");

System.out.println(target);
// https://api.example.com/v1/books/42?page=2
~~~

If the base is changed to **https://api.example.com/v1** (without a trailing slash), Java URI resolution produces **https://api.example.com/books/42?page=2**. That is a relative-reference rule, not a query bug or router bug.

## 9. Path variables and query parameters in Spring Boot

In Java applications using Spring Web, the two concepts commonly map as follows:

- **@PathVariable** extracts values from positions defined in the **route template**.
- **@RequestParam** binds parameters from request parameters, usually including data from the **query string**. Depending on the framework and request type, request parameters may also include form data; do not equate this annotation with every HTTP body type.

Minimal controller example:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookController {

    @GetMapping("/books/{bookId}")
    public String readBook(
        @PathVariable("bookId") long bookId,
        @RequestParam(name = "lang", defaultValue = "vi") String lang,
        @RequestParam(name = "include", required = false) String include
    ) {
        return "bookId=" + bookId
             + ", lang=" + lang
             + ", include=" + include;
    }
}
~~~

For the request:

~~~http
GET /books/42?lang=en&include=author HTTP/1.1
Host: localhost:8080
~~~

the framework binds:

| Java value | Source in HTTP URL | Result |
|---|---|---|
| **bookId** | Segment matched by route template **/books/{bookId}** | **42** |
| **lang** | Query parameter **lang=en** | **en** |
| **include** | Query parameter **include=author** | **author** |

If calling **/books/42** without parameters, **lang** takes the default **vi** and **include** receives **null** in this example. If **bookId** cannot be converted to **long**, Spring may return HTTP 400 per default handling or application configuration.

**Distinction:** Braces **{bookId}** appear in the **code's route template**, not as “special” syntax sent literally in real URLs.

### Parameter location is part of the API contract

If a controller is defined as **/books/{bookId}**, the request:

~~~text
/books?bookId=42
~~~

does not match the route **/books/42** by default. Only if the server has a corresponding separate route or mapping mechanism will it handle that request. Passing the right name **bookId** in the query instead of the path can still produce **404** or another outcome.

## 10. When to use path vs. when to use query

To design intuitive APIs, you can use the following guide table:

| Scenario | Typical choice | Example |
|---|---|---|
| Identifying a single resource | Path | **/books/42** |
| Parent - child relationship | Path | **/users/7/orders/987** |
| Resource collection | Path | **/orders** |
| Filtering a collection by multiple criteria | Query | **/orders?status=paid&year=2026** |
| Pagination | Query | **/orders?page=3&size=20** |
| Sorting | Query | **/orders?sort=createdAt,desc** |
| Selecting expanded fields/representation | Query, or header per contract | **/books/42?include=author** |
| Search | Query with search endpoint, or specialized API | **/search?q=java** |

This table is a **design guide**, not an HTTP constraint. Resources can be identified by both path and query. There is no single right approach for every API; what matters is a consistent, tested, and evolvable contract.

### 10.1. Questions an API specification should answer

1. Does the path require a trailing **/**? Are routes case-sensitive?
2. Which query parameters are required, and which have defaults? How are **missing**, **empty**, or **duplicate** parameters handled?
3. Are parameter names/values case-sensitive? Are multiple values supported?
4. How are special characters and Unicode encoded? Is form encoding used?
5. How do query values affect the result set, order, pagination, or representation format?
6. What error statuses are documented for unmatched paths, missing resources, or invalid query parameters?
7. How do caches, proxies, and request signing handle ordering, duplicate parameters, and normalization?

Putting these rules into the API contract helps clients avoid routing bugs and avoid guessing from isolated URL examples.

## 11. Common errors and how to diagnose them

| Symptom | Possibly related to | How to check |
|---|---|---|
| **404 Not Found** | Wrong route path, wrong letter case, trailing **/** difference, resource does not exist | Log request target and route mapping |
| **400 Bad Request** | Invalid query, malformed path variable, invalid percent-encoding | Check parser/validation error and API contract |
| Wrong filter results | Wrong query parameter name, empty value, duplicates, ordering, or encoding | Log/inspect selectively raw query and parsed values |
| Duplicate or missing pagination items | Inconsistent **page**, **size**, **sort** queries | Check indexing, defaults, stable sort order |
| Cache returns unexpected data | Cache key ignores query differences or ignores **Vary** | Check target URI and cache directives |
| Wrong route when ID contains a slash | Inconsistent path segment encoding/decoding | Check proxy, container, and router |
| Parameter turns into fragment | Value contains unencoded **#** | Use **%23** in data |
| Wrong request after redirect | Relative **Location** replaces path/query against unexpected base | Resolve Location and inspect final target URI |

**Do not infer the root cause from status code alone**: 404 may come from the application, a gateway, or an authorization policy; 400 may reflect various input errors. Inspect the response body, headers, and server logs where permitted.

### 11.1. Workflow for inspecting a failing URL

1. Capture the exact URL built on the client, including **path** and **query**; strip secrets before sharing.
2. Parse with a URI tool rather than slicing strings manually. Check scheme, authority, raw path, raw query, and fragment.
3. Verify that the path matches the route template and dynamic segments.
4. Verify the query against the contract: names, values, repetition, defaults, encoding, and parsing rules.
5. If a reverse proxy or gateway is present, check how each layer decodes and normalizes path/query.
6. Once the request reaches the server, compare status code and response against method, headers, body, and cache/redirect policies.

### 11.2. Sensitive information in URLs

Putting passwords, access tokens, or secret data in the query can expose them in logs, browser history, monitoring tools, or wherever URLs are forwarded. **The path is also part of the URL and can be logged**; moving secrets from query to path is not a security measure. Use HTTPS with properly designed API authentication and sensitive-data transport mechanisms.

## 12. Self-check exercises

### Exercise 1 — Separating path and query

Given the URL:

~~~text
https://api.example.com:9443/users/7/orders?status=paid&page=2#recent
~~~

Identify path, query, and fragment. Which component does not enter the HTTP request target?

**Answer:** Path **/users/7/orders**; query **status=paid&page=2**; fragment **recent**. The fragment is not sent in the HTTP request target.

### Exercise 2 — Path and query parameters

Given route template **/books/{bookId}** and query **lang=vi**. For URL **/books/42?lang=vi**, what are the values of **bookId** and **lang**?

**Answer:** **bookId=42** is extracted from the segment per the route template; **lang=vi** resides in the query string.

### Exercise 3 — Does the same path guarantee the same target URI?

Compare:

~~~text
/books?tag=java
/books?tag=http
~~~

**Answer:** No. Both requests have the same path **/books** but different queries, so their target URIs differ. The server may return different data and cache entries.

### Exercise 4 — Encoding special characters

A user searches for keyword **a&b#c**. The application uses query **q=value**; which URL represents the full keyword?

~~~text
A. /search?q=a&b#c
B. /search?q=a%26b%23c
~~~

**Answer:** **B**. **%26** represents literal **&** data; **%23** represents literal **#** data. In A, they can be parsed as a parameter delimiter and fragment delimiter.

### Exercise 5 — Query is not required to be key=value

Is the string **https://example.com/options?debug** syntactically valid as a URI even without an **=** sign?

**Answer:** **Yes.** The query part of a URI does not have to be a list of key=value pairs. The server decides whether to interpret **debug** as a flag, an empty parameter, or something else.

### Exercise 6 — Can POST have a query?

A client sends **POST /orders?dryRun=true** with a JSON body. Does **dryRun** belong to the query or the body?

**Answer:** **dryRun=true** belongs to the **query** in the target URI. JSON is the separate request body. A POST request can certainly contain both a query and a body.

### Exercise 7 — Duplicate query parameters

Compare **?tag=java&tag=http** with **?tag=java,http**. Can we assert the two forms are always equivalent?

**Answer:** **No.** The API's syntax and parser determine whether it supports repeated keys, comma-separated lists, or keeps a single value.

### Exercise 8 — Path segment containing /

An application wants to pass an ID containing **a/b** as **one path segment**. Does writing **/files/a/b** preserve the intended ID?

**Answer:** Not reliably. A raw **/** separates two segments. Encoding **/** as **%2F** may be needed, though you must verify whether the router/proxy preserves and handles encoded slashes properly. Some APIs should choose another parameter design to pass such IDs.

### Exercise 9 — Query and cache

Can a cache treat **GET /books?page=1** and **GET /books?page=2** as the same request just because the path matches?

**Answer:** It should not. The target URI includes the query; these are two distinct URIs. Caching mechanisms must obey rules regarding method, target URI, Vary, and relevant cache directives.

### Exercise 10 — Writing an HTTP/1.1 request line

Input URL:

~~~text
https://api.example.com/v1/books/42?include=author#summary
~~~

Write the request line and Host header for a GET directly to the origin server.

**Answer:**

~~~http
GET /v1/books/42?include=author HTTP/1.1
Host: api.example.com
~~~

The **#summary** fragment is not sent.

### Exercise 11 — Distinguishing missing query and empty query

Are **https://example.com/books** and **https://example.com/books?** identical URI strings?

**Answer:** No. The first URL has no query component; the second has an empty query component. An application may choose to handle them the same way, but do not assume they are always equivalent in comparisons, signatures, or caches.

### Exercise 12 — Path changed after URI resolution

Base **https://api.example.com/v1/**, reference **books?page=2**. After resolution, what are the path and query?

**Answer:** URL **https://api.example.com/v1/books?page=2**; path is **/v1/books**, query is **page=2**. Base resolution affects the final URL's path without turning **page=2** into a path segment.

## 13. Things to remember

~~~text
https://api.example.com/v1/books/42?lang=vi&include=author#reviews
                         |              |                       |
                         |              |                       +-- Fragment
                         |              +-------------------------- Query
                         +----------------------------------------- Path

HTTP request target (origin-form): /v1/books/42?lang=vi&include=author
~~~

**Path** is the hierarchical component of a URI, typically used by frameworks to select routes or identify resources. **Query** is the part after **?**, usually interpreted by APIs as filtering, searching, pagination, or representation-selection parameters. Yet both **path and query** are components of the **target URI**; looking at the path alone is not enough to understand every request.

When writing an HTTP client, build URLs using a parser/builder and component-specific encoders, respect the contract on empty/duplicate parameters, and be careful with encoded slashes. When the server returns an error, check path and query before analyzing method, status, headers, body, cache, or redirects further. This is a foundational skill for executing the HTTP request-response journey properly.

### References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): path/query structure, percent-encoding, URI reference, and normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, response status, and semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, Host, and request target forms.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and the `:path` field.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): primary cache key, Vary, and caching rules.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parsing, raw path/query, resolution.
- [Spring Framework — @PathVariable](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/uri-templates.html) and [@RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html): how path variables and request parameters are mapped.
