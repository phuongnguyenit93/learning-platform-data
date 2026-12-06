# URL Structure: Scheme, Host, Port, Path, Query, and Fragment

A URL may look like just a string of characters, but each of its parts plays a distinct role in the HTTP request-response journey. The client needs to know **which protocol to use**, **which server to contact**, **via which port**, **which resource to request**, and **what parameters to carry**. A browser can also use part of a URL to navigate within a page without sending that part to the server.

Consider the URL:

~~~text
https://shop.example.com:8443/products/books/42?lang=vi&view=full#reviews
~~~

This lesson dissects an HTTP(S) URL from left to right, explaining the meaning of each component on the wire, how to read and assemble URLs safely, and how to inspect them in Java. This is the foundation for accurately reading the request line, headers, responses, redirects, caches, and communication errors between client and server.

**Learning objectives**

- Identify and accurately extract **scheme**, **host**, **port**, **path**, **query**, and **fragment**.
- Distinguish **authority** from **host**; understand the role of domain names, default ports, and HTTPS.
- Understand which parts of a URL are present in an HTTP request and which parts are handled on the client.
- Distinguish delimiter characters from data that requires percent-encoding.
- Read and build URLs in Java; explain commonly confused cases when debugging APIs.

## 1. Structural map of an HTTP(S) URL

For a typical HTTP(S) URL, the general form is:

~~~text
scheme://authority/path?query#fragment
~~~

In which authority typically has the form:

~~~text
[userinfo@]host[:port]
~~~

The **userinfo** part exists in URI syntax but should be avoided when building HTTP URLs because it easily leaks credentials and causes confusion over the host. For HTTP(S), the host component is critical; port may be omitted.

Applying this to the example URL:

| Component | Value | Syntax boundary | Role |
|---|---|---|---|
| **scheme** | `https` | Before `:` | Indicates HTTP mechanism over TLS |
| **authority** | `shop.example.com:8443` | After `//`, before the first `/` of path, `?`, or `#` | Information identifying the access endpoint |
| **host** | `shop.example.com` | Inside authority | Target hostname |
| **port** | `8443` | After the `:` separating port in authority | Target network port |
| **path** | `/products/books/42` | After authority, before `?` or `#` | Identifies the target path |
| **query** | `lang=vi&view=full` | After `?`, before `#` | Additional information for the target |
| **fragment** | `reviews` | After `#` | Reference part handled by the client |

The delimiters **:**, **//**, **?**, and **#** in their structural positions act as separators. They themselves are not component data. The leading **/** of the path separates authority from path and is also a character within the path.

Some valid URLs may omit optional parts:

~~~text
https://example.com
https://example.com/
https://example.com/search?q=http
https://example.com/manual#install
https://example.com:9443/api/v1
~~~

**Note:** An HTTP(S) URL is a specific case of a URI. Do not apply a `//host` formula to every scheme, such as `mailto:help@example.com` or `urn:isbn:9780134685991`.

## 2. Scheme: which access mechanism will the client use?

The **scheme** precedes the colon. For HTTP request-response, the two most important schemes are:

| Scheme | Typical mechanism | Default port |
|---|---|---|
| `http` | HTTP without direct TLS protection | **80** |
| `https` | HTTP over a secure TLS connection | **443** |

For example:

~~~text
http://api.example.com/v1/items
https://api.example.com/v1/items
~~~

These two URLs have **different schemes**, so they are not considered the same origin. HTTPS requires establishing a secure connection and verifying certificates according to the corresponding TLS mechanism. Changing `http` to `https` in a string does not guarantee that the server actually supports HTTPS at that address.

Scheme names are **case-insensitive**. However, lowercase should be used when representing URLs for consistency.

### A scheme is not an HTTP method

The scheme answers “**by what mechanism to access?**”; methods like **GET**, **POST**, **PUT**, and **DELETE** answer “**what HTTP operation to perform?**” The same HTTPS URL can appear in many requests with different methods depending on the API contract.

~~~http
GET /v1/items/42 HTTP/1.1
Host: api.example.com
~~~

~~~http
DELETE /v1/items/42 HTTP/1.1
Host: api.example.com
~~~

Two requests share the same host and path but have different semantics because their methods differ.

## 3. Authority and host: which machine name does the client contact?

In an HTTP(S) URL:

~~~text
https://api.example.com:8443/orders
        └─────────── authority ──┘
        host = api.example.com
        port = 8443
~~~

**Authority** is the broader part, potentially including `userinfo`, `host`, and `port`; **host** is a component inside authority. Therefore, when parsing a URL with a port, do not treat the entire `api.example.com:8443` as the host.

A host can be:

- **Domain name:** `api.example.com`.
- **IPv4 address:** `192.0.2.15`.
- **IPv6 address:** `[2001:db8::15]` in URL syntax.
- **Local hostname:** `localhost` when testing on a development machine.

~~~text
http://localhost:8080/health
http://192.0.2.15:8080/health
https://[2001:db8::15]:9443/health
~~~

In an IPv6 URL, square brackets enclose the IP address containing multiple `:` characters. The `:` after the closing bracket marks the port. The ranges `192.0.2.0/24` and `2001:db8::/32` are example ranges reserved for documentation; the URLs above illustrate syntax.

### How does host affect the request journey?

Normally, the client resolves the domain name to find a network address, then opens a connection to the appropriate endpoint. However, one IP can serve multiple domain names or websites; in HTTP, the host/authority information helps the server and reverse proxy select the target application (*virtual hosting*).

In HTTP/1.1, a request sent directly to an origin server typically includes:

~~~http
GET /orders HTTP/1.1
Host: api.example.com:8443
~~~

In HTTP/2 and HTTP/3, authority is typically carried by the **:authority** pseudo-header. Host matters even when the client already knows the IP to connect to.

### Domain names and trust boundaries

The host should not be determined by checking whether the URL string merely contains the expected domain name:

~~~text
https://trusted.example@untrusted.example/path
~~~

Here, **untrusted.example** is the actual host. **trusted.example** is userinfo, not the domain to connect to. For applications that accept external URLs (to call APIs or redirect), parse the URL into components and validate scheme, host, and port according to application policy.

A host can also contain internationalized domain names. Depending on the software layer, Unicode display names may need conversion via **IDNA** rules to form a network-compatible domain name. Do not guess the host by splitting strings around dots or colons.

## 4. Port: which port does the client connect through?

**Port** is the number inside authority, following the host and a `:` separator; except for IPv6 hosts which use square brackets for clear delineation:

~~~text
https://api.example.com:9443/v1/items
https://[2001:db8::5]:9443/v1/items
~~~

The port specifies the service port on the target connection endpoint. TCP/UDP port numbers range from **0 to 65535**; whether a given port can be used also depends on the operating system and service. The port configured in the URL may differ from the application's internal port if there is a proxy or gateway in front.

If no port is specified, the client uses the **scheme's default port**:

~~~text
http://example.com/items        -> typically port 80
https://example.com/items       -> typically port 443
https://example.com:8443/items  -> port 8443
~~~

When determining the **origin** in the web security model, the three key elements are **scheme + host + port**. Therefore:

~~~text
https://example.com/items
https://example.com:443/items
~~~

are normally equivalent in **origin** because the default HTTPS port is 443, even though the two URL strings are not identical. However:

~~~text
https://example.com:8443/items
https://example.com:9443/items
~~~

are **two different origins** because their ports differ. Sharing a domain name does not mean sharing the same service or the same access permissions.

**Common mistake:** the backend runs on `localhost:8080`, while the client calls `http://localhost` (implicitly using port 80), leading to a connection error or hitting the wrong service. When debugging, check scheme, host, and port together.

## 5. Path: the specific target in the server's address space

**Path** comes after authority and before query/fragment:

~~~text
https://api.example.com/v1/users/42/orders
                       └────── path ──────┘
~~~

In APIs, paths often encode resource hierarchy:

~~~text
/v1/users
/v1/users/42
/v1/users/42/orders
/v1/users/42/orders/987
~~~

The meaning of a path is defined by the server/router. `/v1/users/42` does not necessarily correspond to a physical directory and file on disk.

### Segments and slashes

The pieces between `/` characters are called **path segments**. For example, `/v1/users/42` has segments `v1`, `users`, and `42`. The `/` character is usually significant in routing systems.

Distinguish between:

~~~text
/users/42
/users/42/
/Users/42
~~~

These are syntactically different paths. A server may actively map them to the same resource or return a redirect, but a client must not assume the three URLs are always equivalent. Case sensitivity in paths can matter.

### Empty path and root path

~~~text
https://example.com
https://example.com/
~~~

The first URL has an empty path; the second has path `/`. For standard HTTP origin access, the client sends request target `/` in both cases if no other path/query is present. Still, when handling URI strings or comparing at other layers, note that an empty path and `/` are two distinct syntactic forms.

### Path and parameters are not necessarily like query

In APIs, `/orders/42` typically identifies a specific order while `/orders?status=paid` typically identifies a query over the collection of orders. This is an **application design convention**, not a mandatory rule of the HTTP protocol: the server decides the meaning.

## 6. Query: additional information after the question mark

**Query** is the part after the first `?` in a URL (if present) and before `#`:

~~~text
https://api.example.com/books?category=java&page=2&sort=title
                              └───────── query ─────────┘
~~~

A common convention is `key=value` using `&` to separate pairs, for example:

| Key | Value | Application-defined meaning |
|---|---|---|
| `category` | `java` | Filter category |
| `page` | `2` | Pagination |
| `sort` | `title` | Sorting |

However, **URI syntax does not require a query to be a list of key-value pairs**. A URL can have:

~~~text
https://example.com/search?q=http
https://example.com/filter?tag=java&tag=network
https://example.com/options?debug&empty=
https://example.com/resource?
~~~

Notes:

- A query can have **duplicate keys** (`tag=java&tag=network`). The server decides whether to process one or multiple values.
- `debug` and `empty=` may be interpreted differently by the application.
- A trailing `?` at the end of a URL indicates an **empty query**, syntactically different from having no query component.
- The query is part of the target address; caches, proxies, or request-signing mechanisms may care about the query and parameter order.

**Query is not synonymous with HTTP body.** The query resides in the URL; the body is separate payload data in the request message. A POST request can still contain a query, and a GET request does not have to have a query.

### Query and sensitive content

Information in the query easily appears in server logs, browser history, monitoring tools, and other records. Avoid placing passwords, access tokens, or secrets in URLs. Use appropriate authentication mechanisms such as the **Authorization** header and apply proper data protection policies.

### How does the query affect caching and content negotiation?

For HTTP caches, two URLs with different queries are usually treated as two different targets. However, **having the same URL does not guarantee always receiving the same response**: method, **Accept** and **Accept-Language** headers, access permissions, time, cache metadata like **Vary**, and server state can also change the result.

~~~http
GET /books/42?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

In the example, `lang=vi` belongs to the query; `Accept: application/json` belongs to the **request header**. They may both influence the response representation, yet belong to two different parts of the request.

## 7. Fragment: the part after the hash sign for the client

**Fragment** is the part after the first `#` character in a URL:

~~~text
https://docs.example.com/http/urls#percent-encoding
                                  └── fragment ──┘
~~~

For HTML, the fragment usually locates an element with a matching `id`. Actual fragment interpretation depends on the resource type and processing software; not every fragment means an HTML section.

Core takeaway when learning HTTP: **fragments are not included in the HTTP request target**. For example, opening these two URLs:

~~~text
https://docs.example.com/http/urls#intro
https://docs.example.com/http/urls#examples
~~~

the client normally sends the same request target:

~~~http
GET /http/urls HTTP/1.1
Host: docs.example.com
~~~

The browser can jump to two different positions within the content after processing the response. If an application wants the server to receive a `section` parameter, it must put it in the path, query, or a designated request field—it cannot rely on the fragment.

### What if # is a data character?

If you need to search for the exact string `a#b`, you cannot concatenate it directly:

~~~text
https://example.com/search?q=a#b
~~~

In that case `q=a` becomes the query and `b` becomes the fragment. The way to represent the data `a#b` in the query is:

~~~text
https://example.com/search?q=a%23b
~~~

That is why you must understand **delimiter characters** before assembling data into a URL.

## 8. Percent-encoding: preserving the boundary between data and syntax

In a URI, certain characters are delimiters with special meaning. When a character needs to be used as **data** rather than a delimiter, or when data contains characters outside the allowed character set, it must be properly encoded in the form **%HH** (hex of each byte).

Examples:

| Data | Percent-encoded form | Reason |
|---|---|---|
| Space | `%20` | Raw spaces are not written in standard URIs |
| `#` in query | `%23` | Raw `#` starts the fragment |
| `&` in a key-value query value | `%26` | `&` usually separates parameters |
| `/` inside a path segment | `%2F` | Raw `/` separates segments |
| `%` as data | `%25` | `%` introduces percent-encoding syntax |

Example with Vietnamese text:

~~~text
User keyword: cà phê
Query value: c%C3%A0%20ph%C3%AA
URL: https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Accented characters are converted to UTF-8 bytes and then percent-encoded. For internationalized domain names, the process may also require converting the hostname via IDNA; handling domain names is **different** from encoding path/query.

**Distinguishing `+` and `%20`:** in `application/x-www-form-urlencoded`, spaces are often encoded as `+`. However, in general URI syntax, `+` does not automatically mean a space; decoding depends on the data format and application conventions.

**Do not encode the entire URL as a single value.** Doing so can encode `https://`, the `/` dividing paths, or the `?` opening the query. Instead, identify the exact component being built (host, path segment, query value, etc.), and encode according to that component's context. When working with external URLs, avoid decoding multiple times or blindly normalizing `%2F` to `/` as it can alter routing and break request signatures.

## 9. How is a URL turned into an HTTP message?

Consider:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi#details
~~~

A typical journey includes:

1. **Parse the URL:** identify scheme `https`, host `api.example.com`, port `8443`, path `/v1/books/42`, query `lang=vi`, fragment `details`.
2. **Establish connection:** the client determines the appropriate connection address, connects to the corresponding port, and performs TLS for HTTPS.
3. **Build the HTTP request:** method, request target, and headers are constructed from the application's request. The fragment is not placed in the request target.
4. **Receive the HTTP response:** the server returns status code, headers, and possibly a body; the client processes the received representation and fragment as needed.

### HTTP/1.1

When calling an origin server directly, a request might look like:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

In this typical case:

- Path and query form the **request target** in *origin-form*.
- Host and port are placed in the **Host** header.
- The scheme is used to choose the connection mechanism but is not written at the start of an origin-form request target.
- The fragment **#details** does not appear in the outgoing request.

HTTP/1.1 also has other request target forms depending on the scenario (such as absolute-form with certain proxies). One should not assert that the HTTP/1.1 request line *always* omits the scheme.

### HTTP/2 and HTTP/3

In HTTP/2, the corresponding information is usually conveyed via pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/books/42?lang=vi
accept: application/json
~~~

HTTP/3 uses pseudo-headers with similar semantics even though its message transport differs from HTTP/2. The `#` and fragment are not included in `:path`.

### URL and HTTP mapping table

| Information | Where it appears in URL | When sending HTTP |
|---|---|---|
| Scheme | `https` | Determines connection type; HTTP/2+ has `:scheme` |
| Host + port | Authority | HTTP/1.1 `Host`; HTTP/2+ `:authority` |
| Path | `/v1/books/42` | Request target or `:path` |
| Query | `lang=vi` | Accompanies path in request target or `:path` |
| Fragment | `details` | Not sent in request target |
| Method | Not part of the URL | `GET`, `POST`, `DELETE`... |
| Status code | Not part of the URL | Belongs to the HTTP response |

## 10. Relative URLs and resolution against a base

In HTML, API clients, or path configurations, you often encounter a relative **URI reference** rather than a full URL.

Given base:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

| Reference | Resolved result |
|---|---|
| `headers.html` | `https://docs.example.com/guide/http/headers.html` |
| `../urls.html` | `https://docs.example.com/guide/urls.html` |
| `/assets/logo.svg` | `https://docs.example.com/assets/logo.svg` |
| `?lang=vi` | `https://docs.example.com/guide/http/intro.html?lang=vi` |
| `#examples` | `https://docs.example.com/guide/http/intro.html#examples` |
| `//cdn.example.com/app.js` | `https://cdn.example.com/app.js` |

A reference with `//` replaces authority while keeping scheme from base. A reference starting with `/` replaces path from the authority's root. `../` goes up one level per the resolution algorithm; `#` only replaces the fragment.

**The trailing `/` on the base is critical:**

~~~text
Base A: https://api.example.com/v1/
Resolve "books/42" -> https://api.example.com/v1/books/42

Base B: https://api.example.com/v1
Resolve "books/42" -> https://api.example.com/books/42
~~~

In base B, the `v1` segment is treated as the final element name to be replaced when resolving a relative reference. This is a common bug when configuring API base URLs.

## 11. Reading URL structure in Java

Java provides **java.net.URI** to parse and manipulate URIs; the **java.net.http.HttpRequest** class uses a URI when building requests.

Example parsing each component **without sending a network request**:

~~~java
import java.net.URI;

public class UrlStructureDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://shop.example.com:8443/products/books/42"
            + "?lang=vi&view=full#reviews"
        );

        System.out.println("Scheme   : " + uri.getScheme());
        System.out.println("Authority: " + uri.getRawAuthority());
        System.out.println("Host     : " + uri.getHost());
        System.out.println("Port     : " + uri.getPort());
        System.out.println("Path     : " + uri.getRawPath());
        System.out.println("Query    : " + uri.getRawQuery());
        System.out.println("Fragment : " + uri.getRawFragment());
    }
}
~~~

Output:

~~~text
Scheme   : https
Authority: shop.example.com:8443
Host     : shop.example.com
Port     : 8443
Path     : /products/books/42
Query    : lang=vi&view=full
Fragment : reviews
~~~

**API explanation:**

- `getPort()` returns `-1` if the URL does not explicitly specify a port; it **does not automatically return 443** just because the scheme is `https`.
- `getRawPath()`, `getRawQuery()`, and `getRawFragment()` preserve percent-encoded strings; `getPath()`, `getQuery()`, and `getFragment()` return the corresponding decoded parts.
- `getHost()` can be `null` if the URI does not have a host in a form Java recognizes; check the value when an application requires a valid HTTP(S) URL.
- `java.net.URI` is a syntactic URI model and does not verify whether the URL points to an active server.

### Resolving relative URLs in Java

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("books/42?page=2");

System.out.println(target);
// https://api.example.com/v1/books/42?page=2
~~~

### User data in the query

Suppose the input keyword is `java & http`. Concatenating directly onto `?q=` would turn `&` into a parameter delimiter. For an application using form-style query conventions, you can encode the **value** as follows:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String keyword = "java & http";
String encoded = URLEncoder.encode(keyword, StandardCharsets.UTF_8);
URI target = URI.create("https://example.com/search?q=" + encoded);

System.out.println(target);
// https://example.com/search?q=java+%26+http
~~~

This example uses **application/x-www-form-urlencoded**: spaces become `+`, and `&` as data becomes `%26`. The server must decode using the same convention. **URLEncoder is not a universal encoder for all URLs**: do not use it on a full `https://...` string, host, or arbitrary path segments. For other API conventions, use a URI builder or context-appropriate encoder.

## 12. Diagnosing URL errors by component

When an HTTP request fails, an effective analysis approach is to break down the URL first and map each part to the layer most likely to cause the error.

| Symptom | Component to check | Example causes |
|---|---|---|
| Cannot connect | Scheme, host, port | Wrong port; service not listening; DNS not resolving |
| TLS/certificate error | Scheme, host, connection | HTTPS not properly configured; certificate invalid for host |
| `404 Not Found` | Path, router, query if used by API | Wrong `/v1` version; missing segment; router distinguishes trailing `/` |
| API filters incorrectly or returns no data | Query and encoding | Wrong parameter name, duplicate parameters, unencoded `&` |
| URL opens but does not jump to section | Fragment, returned content | Missing matching element, fragment unsuitable for representation |
| Redirect goes to unexpected URL | `Location` and base URI | Relative reference resolved against base unexpectedly |
| Cache returns unexpected content | Target URI, headers, cache directives | Query or variant-related header handled differently than expected |

A **404** response alone is not enough to conclude the path is wrong; the server may deliberately return 404 based on application logic or security. Similarly, changing the URL is not the only way to fix an error: inspect method, status code, headers, and body to fully understand the request-response.

### Four important misconceptions

1. **Host is not authority:** `example.com:8443` includes host and port; IPv6 needs square brackets.
2. **Query is not fragment:** `?page=2` travels with the HTTP target; `#intro` is not sent in the request target.
3. **Path is not a file path:** it is an identification/routing space controlled by the server.
4. **URL is not the entire request:** method, headers, body, and server policy also determine the outcome.

## 13. Practice and answers

### Question 1 — Splitting a URL

Given:

~~~text
https://media.example.com:9443/videos/2026/intro.mp4?quality=hd&lang=vi#chapter-2
~~~

Write down the scheme, host, port, path, query, and fragment. Which part is not sent in the HTTP request target?

**Answer:** scheme `https`; host `media.example.com`; port `9443`; path `/videos/2026/intro.mp4`; query `quality=hd&lang=vi`; fragment `chapter-2`. The fragment is not sent in the request target.

### Question 2 — Default port

Do these URLs have the same origin?

~~~text
A. https://example.com/items
B. https://example.com:443/items
C. https://example.com:8443/items
D. http://example.com/items
~~~

**Answer:** A and B share the same origin by scheme, host, and effective port. C has a different port; D has a different scheme (and default port).

### Question 3 — Delimiter characters in query

A user enters the keyword `a&b#c`. The application wants to pass **that entire string** as the value of parameter `q`. Which approach is right?

~~~text
A. /search?q=a&b#c
B. /search?q=a%26b%23c
~~~

**Answer:** B. In A, `&` is typically processed as a parameter delimiter and `#` starts the fragment.

### Question 4 — From URL to HTTP request

Given:

~~~text
https://api.example.com:8443/orders/42?detail=true#history
~~~

Write the request line and **Host** header for HTTP/1.1, assuming the client accesses the origin server using GET.

**Answer:**

~~~http
GET /orders/42?detail=true HTTP/1.1
Host: api.example.com:8443
~~~

Do not include `#history` in the request line.

### Question 5 — Resolving a base URL

Given base `https://api.example.com/v2/products/`. When resolving `../orders/42?page=1`, what is the resulting URL?

**Answer:** `https://api.example.com/v2/orders/42?page=1`. `../` moves the path up from `products/` to `v2/`.

### Question 6 — Distinguishing request and response parts

A client sends GET to `/books/42?lang=vi` with header `Accept: application/json` and receives **200 OK** with a JSON body. Which items belong to the URL, request header, response status, and response body?

**Answer:** `/books/42` is path; `lang=vi` is query, both belonging to URL/request target; `Accept: application/json` is a request header; `200 OK` is the response status; JSON is the response body. A URL by itself does not dictate status code or body format.

## 14. Structural summary to remember

When reading any HTTP(S) URL, follow the order:

~~~text
scheme://host:port/path?query#fragment
  |       |    |    |     |      |
  |       |    |    |     |      +-- Fragment: client-handled
  |       |    |    |     +--------- Query: target parameters
  |       |    |    +--------------- Path: resource/route
  |       |    +-------------------- Port: connection port
  |       +------------------------- Host: machine name/IP address
  +--------------------------------- Scheme: access mechanism
~~~

In practice, **host and port reside inside authority**; scheme + host + port determine origin in the web model. **Path and query** are used to build the request target; **fragment** is normally handled only on the client side. When encountering an error, first split the URL components accurately, then examine method, headers, body, status code, and HTTP connection mechanisms.

### References

- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI syntax, components, percent-encoding, and resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, representation, content negotiation, and redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers `:scheme`, `:authority`, `:path`.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parsing, extracting components, and resolving.
