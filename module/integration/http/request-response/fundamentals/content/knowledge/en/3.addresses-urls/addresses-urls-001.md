# URI and URL: Resource Identification and Location Concepts

When an HTTP client calls an API, the first thing it usually needs is an address like **https://api.example.com/v1/books/42?lang=vi**. This address both indicates the resource the client wants to interact with and provides the information for the client to start connecting to the server. To read and construct HTTP requests correctly, we need to distinguish **URI** (resource identifier), **URL** (identifier bound to an access mechanism), the components of an address, and how that address appears on the HTTP wire.

After this lesson, you will be able to:

- Explain resources, URIs, URLs, URNs, and the relationships between them.
- Extract scheme, authority, host, port, path, query, and fragment from a URI.
- Distinguish absolute URIs from relative URI references and determine the resolved result against a base URI.
- Identify characters that need percent-encoding to avoid changing meaning when assembling URLs.
- Explain how a client uses a URL to construct an HTTP request, why fragments are not sent to the server, and why a URL is not identical to response content.
- Apply these principles when designing endpoints and writing HTTP clients in Java.

## 1. First, what is a “resource”?

In the context of the web and HTTP, a **resource** is anything identified by an identifier: a document, image, product, order, dataset, account, a search page, or even a concept. A resource does not necessarily have to be a physical file on disk.

For example, **https://api.example.com/v1/books/42** can identify “the book with ID 42” in a system. When the client performs **GET**, the server may return JSON describing the book. When the client performs **HEAD**, the server may return only metadata. With content negotiation, the same resource can be represented in JSON or XML. Thus:

- A **resource** is the identified target object.
- A **representation** is the concrete data and metadata the server sends in a response.
- The **URI** helps identify the resource; the **HTTP method, request headers, state, and server logic** determine the interaction and the representation received.

A URI exists syntactically even when the server is currently unreachable or returns **404 Not Found**. Do not equate “having an identifier” with “definitely having downloadable content.”

## 2. How do URI, URL, and URN differ?

### 2.1. URI: the general term for an identifier

A **URI (Uniform Resource Identifier)** is a sequence of characters used to **identify a resource** according to a standardized syntax. “Identifier” answers the question: *Which resource are we referring to?*

Illustrative URIs:

~~~text
https://example.com/articles/123
urn:isbn:9780134685991
mailto:support@example.com
~~~

A URI does not necessarily have a domain name, nor is it always an address to which an HTTP GET can be sent. Each **scheme** defines how the rest of the URI is interpreted.

### 2.2. URL: a URI that provides an access mechanism

A **URL (Uniform Resource Locator)** is a form of URI that identifies a resource via its **primary access mechanism** or “location.” For HTTP, a URL tells the client which protocol to use, which host to contact, which port to connect to (if specified), and which target to request on the server.

For example:

~~~text
https://store.example.com/products/42?currency=VND
~~~

This is a URI, and also a URL using the **https** scheme. A client can rely on the URL to establish a connection and build a request, though successful access also depends on the network, DNS, TLS, access permissions, and server state.

### 2.3. URN: identification by name

A **URN (Uniform Resource Name)** is a URI in the **urn:** namespace, aimed at naming a resource without requiring the name to directly indicate a network location. For example:

~~~text
urn:isbn:9780134685991
~~~

This URN uses the ISBN namespace. To retrieve information about the book over HTTP, an application typically needs a lookup mechanism or a separate service URL; this URN itself does not specify which HTTP host will serve the request.

| Concept | Focus | Example | Indicates an HTTP endpoint on its own? |
|---|---|---|---|
| **URI** | Resource identification | urn:isbn:9780134685991 | Not required |
| **URL** | Identification via access mechanism | https://api.example.com/books/42 | Yes, if using an HTTP(S) scheme |
| **URN** | Identification by name within a namespace | urn:isbn:9780134685991 | No |

**Relationship to remember:** A URL is a type of URI. A URN is also a URI. The URL/URN concepts emphasize the mode of identification; not every URI is an HTTP URL, and you should not treat every URI as a web address.

> **Terminology note:** In practical web development, people often say “the API’s URL” instead of “the API’s HTTP URI.” This phrasing is appropriate when the address is indeed an HTTP(S) URL. Standards still use the term URI to express general rules.

## 3. Structure of a URI

RFC 3986 describes the general form:

~~~text
URI = scheme ":" hier-part [ "?" query ] [ "#" fragment ]

A very common form of an HTTP(S) URL:
scheme://authority/path?query#fragment
~~~

Consider the address:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi&include=author#reviews
└─┬─┘   └────────┬────────┘└──────┬──────┘ └────────────┬───────────┘ └──┬──┘
scheme       authority           path                query             fragment
~~~

| Component | Value in example | Meaning |
|---|---|---|
| **scheme** | https | Mechanism for accessing/interpreting the URI; for HTTPS, HTTP over a secure TLS connection |
| **authority** | api.example.com:8443 | Authority declaration part, usually containing host and port |
| **host** | api.example.com | Hostname to contact or IP address |
| **port** | 8443 | Explicitly specified connection port |
| **path** | /v1/books/42 | Path identifying the target within the server's URI space |
| **query** | lang=vi&include=author | Additional information string after **?** |
| **fragment** | reviews | Identifier within or related to a resource representation, after **#** |

### 3.1. Scheme

The scheme precedes the colon. Examples: **http**, **https**, **mailto**, **urn**. Schemes are case-insensitive; **HTTPS** and **https** denote the same scheme.

**Not every URI has a //authority structure.** For example, **mailto:support@example.com** and **urn:isbn:9780134685991** are completely valid but have no HTTP host. Only apply HTTP-style “host/path/query” splitting to URIs of the appropriate type.

### 3.2. Authority, host, and port

In an HTTP(S) URL, the authority is normally **host** or **host:port**:

~~~text
https://example.com/items
https://example.com:8443/items
https://[2001:db8::1]:8443/items
~~~

The third example uses an IPv6 address: square brackets distinguish colons inside the IPv6 address from the colon introducing the port. If the port is omitted, HTTP defaults to **80** and HTTPS defaults to **443**.

According to URI syntax, authority may also contain **userinfo@host:port**. Do not put a username, password, or token in userinfo: the address can easily leak via history, logs, clipboards, and monitoring tools. In modern HTTP, credentials are usually passed via dedicated mechanisms, such as the **Authorization** header.

A hostname and IP address are information for finding the connection endpoint; they are not a “unique ID of the resource.” One host can serve many resources, and a domain name can resolve to different IPs over time.

### 3.3. Path

**Path** is usually organized into segments separated by **/**:

~~~text
/v1/books/42
/articles/http/intro
/files/report.pdf
~~~

The meaning of a path is defined by the application/server. **/books/42** does not necessarily correspond to a **books** directory and a **42** file on the server; a framework may map it to a dynamic route.

Ordinarily, **/books** and **/books/** are two syntactically distinct paths. A server may choose to treat them identically or redirect between them, but clients should not assume so automatically.

### 3.4. Query

**Query** starts after **?** and ends before **#** if present:

~~~text
GET /books?category=java&page=2
GET /search?q=http&sort=relevance
~~~

A common web application convention is **key=value** pairs separated by **&**. However, **RFC 3986 does not require every query to be a set of key-value pairs**; actual syntax and semantics are defined by the server/application.

In many APIs, the query is used for filtering, searching, pagination, or choosing how results are displayed. A URL with a different query can represent a different request target and produce a different cache entry. **Do not arbitrarily reorder, remove duplicate parameters, decode, or sort query parameters** without knowing the application's rules or request-signing scheme.

### 3.5. Fragment

**Fragment** starts after **#**:

~~~text
https://docs.example.com/http/uri#percent-encoding
~~~

The fragment helps a user agent or representation-processing software locate a part, such as a section in an HTML page. How a fragment is interpreted depends on the representation type. In normal HTTP exchanges, **the fragment is not sent to the server in the request target**.

Therefore, these two addresses:

~~~text
https://docs.example.com/http/uri#intro
https://docs.example.com/http/uri#examples
~~~

typically generate network requests to the same **/http/uri**, and the browser handles the fragment differently on the client side. If you want the server to filter data by a value, use path, query, or an appropriate request component—**do not use fragment**.

## 4. Absolute URIs and relative URI references

An **absolute URI** has a scheme, for example:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

A **relative reference** does not contain a scheme and needs a **base URI** to determine the target. In RFC 3986, the broader term is **URI reference**, which includes both URIs and relative references; therefore, the colloquial phrase “relative URL” does not mean it is already an absolute URI.

Given the base URI:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

| Reference | URI after resolving against base |
|---|---|
| **../urls.html** | https://docs.example.com/guide/urls.html |
| **./headers.html** | https://docs.example.com/guide/http/headers.html |
| **/assets/logo.svg** | https://docs.example.com/assets/logo.svg |
| **?lang=vi** | https://docs.example.com/guide/http/intro.html?lang=vi |
| **#examples** | https://docs.example.com/guide/http/intro.html#examples |
| **//cdn.example.com/lib.js** | https://cdn.example.com/lib.js |

Common rules:

1. A reference starting with **/** replaces the path from the root of the current authority.
2. A reference starting with **//** replaces the authority and keeps the scheme of the base.
3. A reference like **../urls.html** is merged with the directory containing the base path, then **.** and **..** segments are processed.
4. A reference with only **?query** keeps the current path and replaces the query.
5. A reference with only **#fragment** keeps the base URI and replaces the fragment.

**Note the trailing / on the base:** **https://example.com/api/v1/** is treated as a “directory” when resolving relatively, whereas **https://example.com/api/v1** is treated as a path whose last segment **v1** gets replaced. These two bases can produce different results when resolving **books/42**.

## 5. Percent-encoding: addresses must preserve their meaning

URIs under RFC 3986 use an allowed character set together with characters that act as delimiters. When data contains characters outside the allowed set or contains delimiter characters meant as *data*, you need to **percent-encode** them in the form **%HH** (two hexadecimal digits per byte).

Example of a search phrase:

~~~text
User keyword: cà phê
Encoded query value: c%C3%A0%20ph%C3%AA
URL: https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

The letters **à** and **ê** are represented as UTF-8 bytes and then percent-encoded; spaces become **%20**.

| Data to represent | Percent-encoded form | Why |
|---|---|---|
| Space | **%20** | Raw whitespace is not written in standard URIs |
| **#** character inside a value | **%23** | Raw **#** starts a fragment |
| **&** character inside a query value | **%26** | Many applications use **&** to separate parameters |
| **/** character inside a path segment | **%2F** | Raw **/** typically separates segments |
| **%** character as data | **%25** | Raw **%** introduces a percent-encoding sequence |

The characters **A–Z, a–z, 0–9, -, ., _, ~** belong to the *unreserved* set. Certain characters like **/:?#[]@!$&'()*+,;=** have special roles or are allowed in specific parts of a URI (*reserved*). **Encode per component** (path segment, query parameter, etc.); do not encode an entire URL as a single data string.

**Note on the + sign:** In **application/x-www-form-urlencoded** form encoding, spaces are commonly represented by **+**. That is a convention of form/query encoders, **not** a general rule that **+** is always a space in every URI. The **+** sign can also be literal data and must be handled by the corresponding encoder/decoder.

**Do not arbitrarily decode and reassemble.** For example, a server, reverse proxy, and application may handle **%2F**, **/**, or double-encoded sequences differently. Multiple decoding passes or incorrect normalization can cause routing errors, request-signature mismatches, and even access-control bypasses.

### URIs and Unicode characters

Domain names or paths visible to users may contain Unicode. **IRI (Internationalized Resource Identifier)** extends the representation to be convenient for Unicode; when used in places requiring ASCII URIs, the internationalized domain part is typically mapped via IDNA, while non-ASCII characters in the path/query are UTF-8 percent-encoded according to the appropriate rules. Do not concatenate accented strings directly into an HTTP request bypassing a URI/URL processor.

## 6. From URL to actual HTTP request

Suppose a user opens:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi#reviews
~~~

Abridged journey:

1. The client parses the URL: **https** is the scheme, **api.example.com** is the host, **8443** is the port, and **/v1/books/42?lang=vi** is the path and query.
2. The client determines the network address to connect to the host (usually via DNS), opens a connection to the specified port, and performs TLS for HTTPS.
3. The client sends the HTTP message. The path and query help the server determine the request target; host/authority helps identify the virtual host.
4. The server processes the method, target, headers, and related details, then returns an HTTP response, such as status **200**, header **Content-Type**, and a JSON body.
5. The browser may process **#reviews** after receiving the representation. The fragment does not need to be sent to the server.

Illustration of the HTTP/1.1 request at step 3:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

**Observation:** There is no **https://** in the origin-form *request target*, and no **#reviews** in the request line. The scheme is used for the connection mechanism; the host appears in the **Host** header. In special cases such as requests to a forward proxy, HTTP/1.1 can use the absolute-form request target; the example above illustrates the common case of accessing an origin server.

With HTTP/2, the same routing information is conveyed via pseudo-headers, for example:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/books/42?lang=vi
accept: application/json
~~~

There is no fragment in **:path**. HTTP/3 also uses semantically similar pseudo-headers, although its wire transport differs from HTTP/1.1 and HTTP/2.

### 6.1. A URL does not determine the HTTP method

The same URL can be used with **GET**, **HEAD**, **POST**, **PUT**, **PATCH**, or **DELETE** depending on the API:

~~~http
GET /v1/books/42 HTTP/1.1
Host: api.example.com
~~~

~~~http
DELETE /v1/books/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

The two requests share the same target but have different semantics because the **method** differs. A path does not turn a request into a read, create, or delete operation on its own; the server must adhere to the API contract and method semantics.

### 6.2. One URL can lead to multiple representations

For the same **https://api.example.com/v1/books/42**, the server may return different JSON depending on permissions, language, time, or content negotiation headers:

~~~http
GET /v1/books/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

Therefore, **a URL identifies a resource or access target**, not a guaranteed fixed byte stream response. HTTP caches also need to consider method, relevant headers (e.g., **Vary**), cache directives, and other rules; looking at the URL alone is usually not enough to conclude two responses are interchangeable.

### 6.3. Redirect: the target address is in the Location header

A server may return:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/books/42
Content-Length: 0
~~~

**Location** can contain a relative URI reference like in the example above. The client resolves it against the original request's URI to obtain the new URL and then handles the redirect according to the status code semantics. Do not confuse **Location** with **Content-Location**: the latter describes the identifier associated with the returned representation and is not automatically a navigation directive.

## 7. Practical example in Java

In Java, **java.net.URI** is suitable for representing and manipulating URIs; **java.net.http.HttpRequest** uses a URI to specify the request target. An example that only parses a string without sending network traffic:

~~~java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com:8443/v1/books/42?lang=vi#reviews"
        );

        System.out.println(uri.getScheme());    // https
        System.out.println(uri.getAuthority()); // api.example.com:8443
        System.out.println(uri.getHost());      // api.example.com
        System.out.println(uri.getPort());      // 8443
        System.out.println(uri.getPath());      // /v1/books/42
        System.out.println(uri.getQuery());     // lang=vi
        System.out.println(uri.getFragment());  // reviews
    }
}
~~~

When you need to preserve percent-encoded strings, you can use **getRawPath()**, **getRawQuery()**, or **getRawFragment()** instead of the decoded forms. This is especially useful when inspecting logs, signatures, or input data.

Example building a target from a base URI with a trailing **/**:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("books/42?lang=vi");

HttpRequest request = HttpRequest.newBuilder(target)
    .header("Accept", "application/json")
    .GET()
    .build();

System.out.println(request.uri());
// https://api.example.com/v1/books/42?lang=vi
~~~

The code above only builds the request; it has not sent it yet. If query values come from user input, **encode each value according to context** before assembling or use a URI builder library with clear rules. **java.net.URLEncoder** is designed for HTML form encoding, so it can turn spaces into **+**; do not mechanically use it to encode an entire URL or every path segment.

## 8. URI normalization and comparison: boundaries to know

Certain transformations may be used when normalizing URIs:

- **Scheme** and **host** are case-insensitive; **HTTPS://EXAMPLE.COM/a** and **https://example.com/a** do not differ in these two components.
- Percent-encoding with uppercase or lowercase hex digits is byte-equivalent: **%7E** and **%7e**.
- Percent-encoded *unreserved* characters may be normalized to their corresponding characters where appropriate, e.g., **%7E** to **~**.
- **.** and **..** segments in the path have removal rules when processing URI references.

However, do not infer that **every** transformation is safe:

- **/Products/42** and **/products/42** may be treated by the server as two distinct paths.
- **?a=1&b=2** and **?b=2&a=1** may yield different results if the server, gateway, or request-signing mechanism depends on parameter order.
- **/a%2Fb** and **/a/b** may be routed differently.
- Two different HTTP URLs can point to the same resource, or the same URL can return different representations. There is no guarantee of a one-to-one mapping between URL and content.

When checking cache keys, request signatures, authorization, or canonical URLs, follow the **specific rules of the application/protocol**. Do not arbitrarily lowercase the entire URI, decode everything before comparing, or drop the query.

## 9. Common mistakes when using HTTP addresses

| Mistake | Why it is wrong | How to handle it |
|---|---|---|
| Treating any URI as a web-accessible URL | **urn:** or **mailto:** does not provide an HTTP endpoint | Check the scheme and supported mechanisms |
| Sending **#section** for an API to read as a parameter | Fragment is not sent in the HTTP request target | Use query, path, or body appropriately |
| Concatenating user values directly into a URL | Characters like **&**, **#**, **/** can alter URI structure | Encode each component properly |
| Encoding an entire URL as one string | Can encode **:**, **/**, and **?**, breaking the structure | Parse/build each component |
| Assuming path is a real filesystem path | Path is usually handled logically by a router | Check the API routing contract |
| Using query to hold secret passwords/tokens | Query can appear in logs, browser history, monitoring records | Use an authentication mechanism designed for security |
| Trusting text that looks like a valid domain | A URL can contain userinfo or a spoofed domain | Parse and validate host, scheme, and port explicitly |

A deceptive example:

~~~text
https://trusted.example@attacker.example/path
~~~

In authority syntax, the part before **@** is *userinfo*; the **actual host** is **attacker.example**, not **trusted.example**. When building redirect systems, calling external URLs, or letting clients input endpoints, validate host/scheme using a URI parser and an appropriate allowlist policy; do not trust that the string simply “contains” the expected domain name.

## 10. Self-check

**Exercise 1.** For the following URI, identify the scheme, host, port, path, query, and fragment:

~~~text
https://shop.example.com:9443/orders/202?view=full#payment
~~~

**Exercise 2.** Do these two addresses produce different HTTP request targets?

~~~text
https://docs.example.com/guide#intro
https://docs.example.com/guide#summary
~~~

**Exercise 3.** Given base **https://api.example.com/v1/catalog/items/**, resolve **../42?lang=vi**.

**Exercise 4.** A user searches for the keyword **a&b**. If the application uses the query convention **q=value**, why does **/search?q=a&b** fail to reliably represent the intended keyword? Write the correct form.

**Exercise 5.** Is **urn:isbn:9780134685991** a URI? Can this string be used directly as an HTTP URL for a client to connect to an origin server on its own?

### Answers and explanations

1. Scheme **https**; host **shop.example.com**; port **9443**; path **/orders/202**; query **view=full**; fragment **payment**.
2. **No**, in standard HTTP both have the request target **/guide** (assuming other request components are identical). The fragment is processed on the client side.
3. **https://api.example.com/v1/catalog/42?lang=vi**: **..** moves the path up to the **catalog/** directory before appending **42**.
4. A raw **&** can be interpreted by a parser as a parameter delimiter, leaving **b** outside the value of **q**. Correct form: **/search?q=a%26b**.
5. **Yes**, it is a URI under the **urn** scheme. **No**, it does not provide a host or HTTP(S) mechanism on its own; a separate service or resolution rule is needed to find an access URL.

## 11. Takeaways when designing and calling APIs

When reading an HTTP URL, break it down in the order **scheme → authority/host/port → path → query → fragment**. Scheme and authority tell the client how to contact the service; path and query define the request target; fragment is handled by the user agent and is not placed in the HTTP request target. The HTTP method and headers further determine the semantics of interacting with the resource.

When constructing URIs in code, prefer a URI parser/builder, clearly establish the base when resolving relative references, encode each data value individually, and follow the server's normalization rules. Do not use string slicing or raw string comparison to implement security logic.

### Standard references

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): defines URI, structure, relative reference, percent-encoding, and normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, representation, content negotiation, and redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) and [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): request target and the fields used to convey addressing information in each protocol version.
