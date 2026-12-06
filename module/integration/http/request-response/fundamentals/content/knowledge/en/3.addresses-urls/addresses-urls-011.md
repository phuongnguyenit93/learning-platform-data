# URL Normalization, Trailing Slashes, and Case Sensitivity

Compare the following addresses:

~~~text
https://EXAMPLE.com:443/docs
https://example.com/docs
https://example.com/docs/
https://example.com/Docs
https://example.com/docs?sort=asc
~~~

In some situations, they may lead to similar-looking content. However, **there is no rule allowing arbitrary conversion of all URLs into a single string**. Scheme and hostname have their own comparison rules; default ports can be stripped in appropriate normalizations; trailing **/**, uppercase letters in path, and queries can change the target URI, route, cache key, or request signature.

**URL normalization** is the process of converting representations into a consistent form according to **well-grounded rules**. Done right, links and requests are handled consistently; overdone, it can hit the wrong endpoint, alter API semantics, or create vulnerabilities in access-control checks.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We will connect URL syntax with the HTTP request-response journey: the client parses the URL, selects scheme/host/port, sends the request target, the server routes, possibly redirects, and returns status/headers/body, while caches and gateways may also apply normalization rules.

After this lesson, you will be able to:

- Distinguish **syntactic equivalence**, **scheme-based equivalence**, and **application-defined equivalence**.
- Identify which components are case-insensitive and which **can** be case-sensitive.
- Explain how a trailing **/** affects target URI, API routing, directory/relative references, and redirects.
- Apply sound normalization rules for **scheme, host, default port, percent-encoding, and dot segments**.
- Avoid confusing **canonical URL**, HTTP redirects, origin, and HTTP cache keys.
- Use Java **URI**, HTTP requests, and inspection tools to detect inconsistent normalization.
- Prevent security flaws when proxy, router, and application interpret letter case, slashes, and decoded paths differently.

## 1. A URL is a structured string, not just a path

An HTTP(S) URL typically has the structure:

~~~text
scheme://authority/path?query#fragment
~~~

Example:

~~~text
https://Api.Example.com:8443/v1/Books/42/?lang=vi#overview

scheme    = https
host      = Api.Example.com
port      = 8443
path      = /v1/Books/42/
query     = lang=vi
fragment  = overview
~~~

| Component | Rule to remember | Consequence |
|---|---|---|
| **Scheme** | Scheme names are case-insensitive | **HTTPS** and **https** represent the same scheme |
| **DNS-style host** | DNS names are matched case-insensitively | **API.example.com** and **api.example.com** are the same DNS name |
| **Port** | Can be explicit or use scheme default | **https://x:443** has effective port 443 |
| **Path** | Typically case-sensitive in syntax | **/Books** may differ from **/books** |
| **Query** | String preserved by URI; parameter semantics defined by application | **id=A** is not guaranteed to match **id=a** |
| **Fragment** | Client-handled part, not in HTTP request target | **#top** and **#bottom** have the same HTTP target if other parts match |

**A URL path is not by default a filesystem path.** For **/books/42**, the server may query a database, call another service, or generate a dynamic response. You cannot infer whether a server runs Linux or Windows just because the path uses slashes.

### Identical content does not mean identical URI

Two URLs:

~~~text
https://example.com/books
https://example.com/books/
~~~

may return the same HTML if the server handles both or redirects, yet they remain **two distinct path spellings**. One routing framework may treat them identically while another does not. HTTP itself does not force servers to return identical status and body.

> Guiding principle: **Normalization must only be performed when you know the transformation does not change meaning in the layer under consideration**.

## 2. Three levels of equivalence to distinguish

Not every URL rule shares the same scope.

### 2.1. Syntax-based equivalence

RFC 3986 describes normalizations grounded in URI syntax, such as:

- Case normalization where permitted, especially **scheme** and **host**.
- Normalizing percent-escape hex digits, such as **%7e → %7E**.
- Decoding percent escapes of **unreserved** characters, such as **%7E → ~**, in appropriate comparisons.
- Removing **dot segments** like **.** and **..** in paths per the URI algorithm.

These differ from arbitrarily collapsing slashes, lowercasing the entire path, or sorting queries.

### 2.2. Scheme-based equivalence

Specific schemes define additional cases. For HTTP(S):

~~~text
http://example.com:80/a
http://example.com/a

https://example.com:443/a
https://example.com/a
~~~

Each pair has the same **effective port** under HTTP or HTTPS respectively, so omitting the default port can be valid in HTTP(S)-aware comparison/normalization.

Conversely:

~~~text
https://example.com:8443/a
https://example.com/a
~~~

are **not equivalent in connection port**: 8443 differs from 443. Likewise, **http://** and **https://** are neither the same scheme nor the same origin, even when a server redirects from HTTP to HTTPS.

### 2.3. Application-specific equivalence

An API may define:

~~~text
/Books/42       -> same resource as /books/42
/books/42/      -> redirect to /books/42
?tag=a&tag=b    -> same filter as ?tag=b&tag=a
~~~

However, these are strictly application choices. No general URI normalization is allowed to assume all of those relationships by default. Especially when queries carry multiple values or URIs are signed, altering order can change request meaning.

## 3. Case sensitivity by component

A common confusion: “Are URLs case-sensitive?” **The answer must be broken down by component.**

### 3.1. Scheme is case-insensitive

~~~text
HTTPS://example.com/path
https://example.com/path
~~~

Both strings use the same **https** scheme despite different casing. When serializing, libraries usually lowercase the scheme for consistency.

Do not apply this scheme rule to **path** or query.

### 3.2. DNS hostnames are case-insensitive

~~~text
https://API.Example.COM/books
https://api.example.com/books
~~~

**API.Example.COM** and **api.example.com** are the same DNS name during domain matching. Lowercasing the host is a common choice for HTTP(S) URIs.

Watch out for other cases:

- **www.example.com** and **example.com** are **two distinct hostnames**. They may point to the same IP, yet you must not strip **www.** automatically.
- A host with a **trailing dot** like **example.com.** has DNS significance corresponding to an FQDN, yet you should not strip the dot arbitrarily across all URL, cookie, origin, or certificate comparisons.
- Internationalized hosts require proper **IDNA** policy; do not use naive text lowercasing in place of full domain normalization.

### 3.3. Path can be case-sensitive

~~~text
/Users/42
/users/42
/users/42/
~~~

These are **three distinct paths as URI strings**. An application may configure a case-insensitive router or redirect between forms, yet a client should not automatically change:

~~~text
/Invoice/ABC123 -> /invoice/abc123
~~~

because uppercase letters in a resource ID can carry meaning. Product code **ABC123** is not necessarily the same code as **abc123**. Lowercasing an entire path can cause **404 Not Found**, return the wrong data, or break request signatures.

**Practical rule:** Only normalize path casing when the API contract, routes, and data identifiers **explicitly define** that the transformation preserves semantics.

### 3.4. Query and query values have no universal lowercase rule

~~~text
?sort=asc
?Sort=asc
?sort=ASC
?sort=asc&tag=Java
?sort=asc&tag=java
~~~

Their raw queries differ; the server may:

- distinguish **Sort** from **sort**;
- accept **asc** and **ASC** as the same enum;
- distinguish **Java** from **java** in exact searches;
- compare case-insensitively in a full-text filter.

This is a business/parser rule. **Do not lowercase query keys or values in shared URL normalization logic** without a matching contract.

### 3.5. Percent escapes: hex casing does not affect the byte

~~~text
%2f and %2F
%c3%a0 and %C3%A0
~~~

Hex digits inside a percent escape are **case-insensitive**; both spellings in each pair represent the exact same byte. Normalizing hex characters to uppercase is often convenient for logging or building canonical forms.

However:

~~~text
/a%2Fb
/a/b
~~~

**must not be substituted for each other just because %2F is a slash**. A decoded slash can alter path segment boundaries and routing.

### 3.6. HTTP methods and headers do not share the same URL rules

Other HTTP elements have their own rules:

- **HTTP method names** are case-sensitive per standard, e.g., **GET** is a standard method token distinct from **get**.
- **HTTP field names** are case-insensitive, e.g., **Content-Type** and **content-type** are the same field name.
- **Header values** have no single case-comparison rule across all headers; it depends on each field's definition.

Do not apply scheme/host normalization rules to the method, headers, and body of an HTTP request.

## 4. A trailing slash is part of the path

Compare:

~~~text
https://example.com/docs
https://example.com/docs/
~~~

The difference is a single **/** at the end of the path. The two URLs can yield different responses:

| Server behavior | **/docs** | **/docs/** |
|---|---|---|
| Two separate routes | Returns resource A | Returns resource B |
| Server prefers trailing slash | May redirect | Serves page or API |
| Server prefers no trailing slash | Serves page or API | May redirect |
| Router allows both | Same content or logic | Same content or logic |
| No matching route | May return 404 | May return 404 |

There is no universal rule that trailing slashes are “always merely decorative.” Proxies, frameworks, static hosting, and applications can behave differently.

### 4.1. Trailing slashes affect relative URL resolution

This is the most critical example:

~~~text
Base A:     https://example.com/guide
Reference:  next.html
Result:     https://example.com/next.html

Base B:     https://example.com/guide/
Reference:  next.html
Result:     https://example.com/guide/next.html
~~~

With Base A, **guide** is the final segment replaced when resolving the relative reference. With Base B, the path ends with a slash, so the reference is appended inside the **/guide/** directory.

A table to practice:

| Base URL | Relative reference | Resolved URL |
|---|---|---|
| https://example.com/a/b | **c** | https://example.com/a/c |
| https://example.com/a/b/ | **c** | https://example.com/a/b/c |
| https://example.com/a/b | **../c** | https://example.com/c |
| https://example.com/a/b/ | **../c** | https://example.com/a/c |
| https://example.com/a/b/ | **/c** | https://example.com/c |

**Never treat trailing-slash normalization as a safe no-op** when relative links, base URIs, CSS/JS paths, or URLs in Location headers are involved.

### 4.2. Root slash / and empty path

Compare:

~~~text
https://example.com
https://example.com/
~~~

For HTTP(S) URLs, an empty path and path **/** may be considered equivalent in certain scheme-based normalizations; when sending an HTTP/1.1 origin-form request, clients normally send **/** as the request target path:

~~~http
GET / HTTP/1.1
Host: example.com
~~~

However, **the original URI strings still differ**; do not infer from this that every parser, custom signature, or re-serialization treats the two raw strings as identical.

Do not extend this root rule to:

~~~text
/books   and /books/
~~~

because those are two non-empty paths with distinct structures.

### 4.3. Should consecutive slashes be collapsed?

~~~text
/api//books
/api/books
~~~

These are two different raw paths. Some frameworks collapse consecutive slashes, yet RFCs do not permit assuming by default that any number of raw slashes in a path represents the same resource.

Especially when proxy and backend have different policies, “collapsing all // to /” can alter routing or affect access checks.

## 5. Redirects creating canonical URLs differ from client-side self-normalization

A server may pick a **canonical URL** for content, such as wanting every documentation link to have a trailing slash:

~~~text
GET https://example.com/guide
      |
      v
HTTP 308 Permanent Redirect
Location: /guide/
      |
      v
GET https://example.com/guide/
~~~

An illustrative HTTP/1.1 response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /guide/
Content-Length: 0
~~~

**A redirect is an HTTP response**, with a status code and a **Location** header. The browser did not add a slash automatically just because URI standards required it; the server or middleware decided the route.

### 5.1. Are 301, 302, 303, 307, and 308 the same?

No.

| Code | Key behavior | Notes |
|---|---|---|
| **301 Moved Permanently** | Permanent move | Historical clients may change POST to GET |
| **302 Found** | Temporary redirect | Historical clients may change POST to GET |
| **303 See Other** | Points to another resource to retrieve result, usually via GET | Commonly used after POST to redirect to a result page |
| **307 Temporary Redirect** | Temporary redirect preserving method | Must not change POST to GET due to redirect |
| **308 Permanent Redirect** | Permanent redirect preserving method | Useful when method must be preserved |

Choose a redirect code fitting the contract, especially for methods with bodies. Do not assume “adding a slash is just a URL cosmetic change” if it can cause a POST request to change how it is processed.

### 5.2. A redirect does not mean the two URIs are equal

If **/docs** redirects to **/docs/**, the client may ultimately receive the same document, yet it initially requested two distinct URIs. There can be an extra round trip, a 3xx response, Location handling, method-dependent redirect logic, cache policies, and a different outcome when a client does not follow redirects.

This matters especially for API clients because not every HTTP library follows redirects automatically in all configurations.

### 5.3. Canonical link is not synonymous with HTTP redirect

An HTML page can declare a canonical link to suggest a preferred address to metadata-consuming systems:

~~~html
<link rel="canonical" href="https://example.com/guide/">
~~~

This is **not** an HTTP 301/308 and does not force HTTP clients to send another request on its own. When actual redirection is needed, the server must return an appropriate redirect or the client must have separate navigation logic.

## 6. Normalizing scheme, host, and port: doing it right for HTTP(S)

### 6.1. Scheme and host are typically lowercased

~~~text
HTTPS://API.EXAMPLE.COM:443/Books
https://api.example.com:443/Books
~~~

Both URLs share the same scheme and host under HTTP(S) comparison rules. However, the path **/Books** must remain intact; lowercasing the **entire URL** is wrong.

### 6.2. Only remove the default port matching the scheme

| URL | Effective port | Remarks |
|---|---|---|
| **http://example.com/a** | 80 | Default HTTP port |
| **http://example.com:80/a** | 80 | Can drop **:80** in appropriate normalization |
| **https://example.com/a** | 443 | Default HTTPS port |
| **https://example.com:443/a** | 443 | Can drop **:443** in appropriate normalization |
| **https://example.com:8443/a** | 8443 | Must not be dropped automatically |
| **http://example.com:443/a** | 443 | Does not automatically become HTTPS |

**Same IP or same port does not merge two different schemes into one.** HTTP and HTTPS have different connection/security semantics, different origins, and are not automatically equivalent.

### 6.3. Switching HTTP to HTTPS is typically a redirect/upgrade policy

Examples:

~~~text
http://example.com/guide
https://example.com/guide
~~~

They are URIs with different schemes. A website may redirect HTTP to HTTPS, use HSTS, or apply client URL-upgrade rules, yet that operation should not be described as “lowercasing/normalizing the scheme.”

### 6.4. Different hostnames despite sharing an IP

~~~text
https://api.example.com/books
https://docs.example.com/books
~~~

Two hostnames can resolve to the same IP, yet their origins differ. A server can select a virtual host based on HTTP **Host** or **:authority**, and HTTPS also performs certificate verification against the hostname. Do not normalize URLs by replacing a hostname with an IP and treating the two addresses as equivalent.

## 7. Percent-encoding and normalization within the right scope

URIs can contain data bytes represented as **%HH**. Example:

~~~text
/search?q=c%C3%A0%20ph%C3%AA
~~~

### 7.1. Hex digit case can be unified

~~~text
%2f     -> %2F
%c3%a0  -> %C3%A0
~~~

Hexadecimal digits in percent escapes are case-insensitive. Normalizing to uppercase is a consistency step in representation; it does not call for decoding delimiters.

### 7.2. Unreserved characters can be decoded during URI normalization

The unreserved group consists of:

~~~text
A-Z a-z 0-9 - . _ ~
~~~

Examples:

~~~text
/%7Ealice   -> /~alice
/%41pi      -> /Api
~~~

**%7E** represents **~** and **%41** represents **A**, both unreserved. Note carefully: **/Api** is not **/api**. Normalizing percent-encoding of unreserved characters does not change the actual letter case of the path.

In URL-signing systems, byte normalizations may have to occur **before signing** and strictly per service documentation. Never alter the raw URI after computing a signature.

### 7.3. Do not arbitrarily decode reserved characters

~~~text
/files/a%2Fb    (slash inside encoded data of one segment)
/files/a/b      (raw slash separating segments)
~~~

Decoding **%2F → /** can alter the number of path segments. Similarly:

~~~text
Raw query: q=a%26b
Value of q after decoding per convention: a&b

Wrong if decoding whole query and re-parsing:
q=a&b
~~~

**%26** is literal ampersand data inside the value; raw **&** is commonly used by applications to separate query pairs. Decoding the whole raw query before splitting can corrupt data boundaries.

No general URI normalization permits replacing every reserved percent escape with its raw character while preserving semantics.

### 7.4. Double-encoding and double-decoding

~~~text
Initial data:       /
First encode:       %2F
Second encode:      %252F

First decode of %252F: %2F
Second decode:         /
~~~

**%25** is the percent-encoding of **%**. When an already-encoded URI is fed to a builder expecting unencoded data, it can be encoded again. On the other hand, there are cases of **nested URIs inside query values** where multiple layers are intentional. Do not treat every **%25** as a bug.

Principle: **each representation layer must be decoded at its exact boundary**, not decoded repeatedly until no percent signs remain.

## 8. Dot segments: . and .. are normalized differently from trailing slashes

Path segments **.** and **..** play a special role in the URI reference resolution algorithm:

~~~text
Base:      https://example.com/docs/http/intro.html
Reference: ../urls.html
Resolved:  https://example.com/docs/urls.html
~~~

Under RFC 3986 rules, removing dot segments can transform:

~~~text
/a/./b/../c   -> /a/c
/a/b/../../c  -> /c
~~~

Do not confuse them with file extensions:

~~~text
/docs/guide.md
~~~

**guide.md** is not a dot segment just because it contains a dot.

### 8.1. Trailing slashes can be preserved in normalization output

~~~text
/a/b/..   -> /a/
/a/b/.    -> /a/b/
~~~

Dot-segment handling must follow the standard algorithm; it must not be done by stripping every **.** or **..** in the string. It must also preserve appropriate path structure, including a trailing slash when called for.

### 8.2. Encoded dots and slashes require extra caution

Paths may contain:

~~~text
/public/a/../b
/public/a/%2E%2E/b
/public/a%2Fb
~~~

Decoding, normalizing, and routing in different orders can produce different targets across proxies, gateways, frameworks, and applications. **Do not treat encoded dot segments as harmless text**, and do not decode them multiple times.

When enforcing security checks, determine the **actual target after permitted parse/normalize steps**, rather than inspecting a raw string and handing it off to another layer that decodes inconsistently.

### 8.3. Unicode normalization is a different concept

Unicode can represent visually identical text with different code point sequences, such as precomposed **é** versus **e** with a combining acute accent. **NFC/NFD** handles Unicode text normalization; it is **not** a URI slash/dot-segment algorithm.

Do not blindly apply NFC to every path or query in APIs with signed requests, because raw percent-encoded bytes and signatures can change. If an application needs to compare Unicode resource names in a canonical form, specify it consistently on client and server.

## 9. Query: do not sort, lowercase, or drop parameters automatically

Consider:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

If the API applies tags as an **OR** set and ignores order, both requests may return the same data. Yet that does not automatically make the two URI strings equivalent in all comparisons.

| Transformation | Always preserves semantics? | Reason |
|---|---|---|
| **?Sort=asc → ?sort=asc** | No | Parameter names may be case-sensitive |
| **?q=Java → ?q=java** | No | Searches may be case-sensitive |
| Reordering **tag=a&tag=b** | No | Order may matter |
| Dropping duplicate **tag=a&tag=a** | No | An API may preserve occurrence count |
| **?q= → drop q** | No | Missing and empty can differ |
| **?debug → ?debug=** | Not by default | Bare key and empty value may differ in meaning |
| **%2B → +** in query value | No | Form decoders may read **+** as a space |

The query is part of the **target URI**, not decoration. With the same path:

~~~text
/books?page=1
/books?page=2
~~~

the server can return two different pages of data with distinct cache entries. A shared normalizer must not strip queries just because “the route is still /books.”

### Empty query vs. no query

~~~text
https://example.com/books
https://example.com/books?
~~~

One URL has no query, while the other has an **empty query**. The application may return the same response, yet the two URI strings are not identical, and signing/canonicalization must follow explicit rules.

### Fragments are not part of the HTTP request target

~~~text
https://example.com/books#intro
https://example.com/books#examples
~~~

For HTTP requests fetching the primary resource, both URLs have a target URI without the fragment:

~~~http
GET /books HTTP/1.1
Host: example.com
~~~

The fragment can affect browser-side navigation, yet it is not automatically placed in the request target by the client. Thus, HTTP caches do not need to distinguish responses based on the original URL's fragment. However, JavaScript can actively make separate API requests when the fragment changes.

## 10. How does URL normalization relate to origin?

In the web model, the origin of an HTTP(S) URL is determined from:

~~~text
(scheme, hostname, effective port)
~~~

Examples:

| URL | Origin | Relationship |
|---|---|---|
| https://EXAMPLE.com/a | (https, example.com, 443) | Origin A |
| https://example.com:443/b | (https, example.com, 443) | Same origin A |
| https://example.com:8443/a | (https, example.com, 8443) | Different from origin A |
| http://example.com/a | (http, example.com, 80) | Different from origin A |
| https://www.example.com/a | (https, www.example.com, 443) | Different from origin A |

**Same origin does not mean same resource.** Two URLs **/a** and **/b** can share an origin while having different target URIs. Conversely, sharing an IP is not enough to establish same origin if host, port, or scheme differs.

Policies such as CORS, cookies, or mixed content follow their own specific rules and cannot be deduced solely from two responses looking alike. Normalization must preserve a URL's security boundaries, especially scheme, hostname, and port.

## 11. How is a normalized URL sent in an HTTP request-response?

Suppose a client receives the URL:

~~~text
HTTPS://API.EXAMPLE.COM:443/v1/Books/42/?lang=vi#details
~~~

The client can normalize the spelling of scheme/host and handle the default port in the URL object. However, **uppercase path letters** and the **trailing slash** must not be altered unless an explicit policy applies.

An HTTP/1.1 request directly to the origin server can be:

~~~http
GET /v1/Books/42/?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

If the client retains the explicit default port in authority, the **Host** header may show **api.example.com:443** depending on appropriate serialization. The example above assumes the client stripped the default port. Fragment **#details** does not appear in the request target.

In HTTP/2:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/Books/42/?lang=vi
accept: application/json
~~~

HTTP/3 uses similar pseudo-header semantics. **Just because HTTP/2 or HTTP/3 is modern does not mean servers must treat /Books and /books as equivalent.**

### What do status codes tell us?

| Result | Interpretation |
|---|---|
| **200 OK** | Server successfully returned a response for the processed target |
| **301/308** | Server may be redirecting permanently to a canonical URL |
| **302/307** | Server may be redirecting temporarily |
| **404 Not Found** | Server or gateway did not find a resource/route during actual handling |
| **400 Bad Request** | Request or URI was rejected per syntax/validation/policy |
| **421 Misdirected Request** | Server cannot or will not serve the request for the target authority over the current connection in that scenario |

**There is no dedicated status code meaning “missing trailing slash.”** The server can redirect, return 404, or handle it directly. Check **Location**, **Content-Type**, **Cache-Control**, response body, and logs.

## 12. Java: parsing, normalizing, resolving, and comparing URIs

**java.net.URI** provides tools to parse and manipulate URIs, yet **URI.normalize() is not a complete HTTP normalizer for every need**.

### 12.1. Distinguishing components and casing

~~~java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "HTTPS://API.Example.COM:443/v1/Books/42/?lang=VI#details"
        );

        System.out.println("Scheme: " + uri.getScheme());
        System.out.println("Host: " + uri.getHost());
        System.out.println("Port: " + uri.getPort());
        System.out.println("Raw path: " + uri.getRawPath());
        System.out.println("Raw query: " + uri.getRawQuery());
        System.out.println("Fragment: " + uri.getRawFragment());
    }
}
~~~

Output content:

~~~text
Scheme: HTTPS
Host: API.Example.COM
Port: 443
Raw path: /v1/Books/42/
Raw query: lang=VI
Fragment: details
~~~

**getScheme()** and **getHost()** return URI components as parsed; do not assume they are always lowercased in memory. **getRawPath()** preserves exact path casing. **getRawQuery()** retains the raw query without converting it into a key/value map.

### 12.2. URI.normalize() resolves dot segments, not the entire HTTP URL

~~~java
import java.net.URI;

public class DotSegmentDemo {
    public static void main(String[] args) {
        URI original = URI.create(
            "https://EXAMPLE.com/a/./b/../c?Sort=ASC"
        );

        URI normalized = original.normalize();

        System.out.println(original);
        // https://EXAMPLE.com/a/./b/../c?Sort=ASC

        System.out.println(normalized);
        // https://EXAMPLE.com/a/c?Sort=ASC
    }
}
~~~

Java URI's **normalize()** method removes **.** and **..** path components per URI class rules. It does **not** mean “lowercase path and query, strip default port, merge all slashes, and choose the server's canonical URL.” Exercise special caution when URIs are signed or when libraries/servers have different URL policies.

### 12.3. URI.equals is not a test of whether two URLs return the same response

~~~java
import java.net.URI;

public class UriComparisonDemo {
    public static void main(String[] args) {
        URI a = URI.create("https://EXAMPLE.com/docs");
        URI b = URI.create("https://example.com/docs");
        URI c = URI.create("https://example.com/Docs");
        URI d = URI.create("https://example.com/docs/");

        System.out.println(a.equals(b));
        // true: host is compared case-insensitively

        System.out.println(b.equals(c));
        // false: path differs in letter case

        System.out.println(b.equals(d));
        // false: differs in trailing slash
    }
}
~~~

**URI.equals()** per Java URI rules handles certain syntactic differences such as scheme/host casing and percent-escape hex digits, yet it is not an HTTP call asking the server whether URLs point to the same resource. Nor should **URI.equals()** be treated as a complete canonicalizer across all HTTP(S) rules.

### 12.4. Trailing slash when using URI.resolve()

~~~java
import java.net.URI;

public class BaseUriDemo {
    public static void main(String[] args) {
        URI baseA = URI.create("https://api.example.com/v1");
        URI baseB = URI.create("https://api.example.com/v1/");

        System.out.println(baseA.resolve("books/42"));
        // https://api.example.com/books/42

        System.out.println(baseB.resolve("books/42"));
        // https://api.example.com/v1/books/42
    }
}
~~~

**URI.resolve()** is a relative-reference syntax operation; it does not ask the server whether **/v1** is a directory, API version, or resource. Therefore, when configuring base URLs for HTTP clients, the trailing slash must be designed deliberately.

### 12.5. Computing effective port without altering the URI

~~~java
import java.net.URI;

public class EffectivePortDemo {
    static int effectivePort(URI uri) {
        if (uri.getPort() != -1) {
            return uri.getPort();
        }

        String scheme = uri.getScheme();
        if ("https".equalsIgnoreCase(scheme)) {
            return 443;
        }
        if ("http".equalsIgnoreCase(scheme)) {
            return 80;
        }

        throw new IllegalArgumentException("Unsupported scheme");
    }

    public static void main(String[] args) {
        URI a = URI.create("https://example.com/docs");
        URI b = URI.create("https://example.com:443/docs");

        System.out.println(a.getPort());       // -1
        System.out.println(effectivePort(a));   // 443
        System.out.println(effectivePort(b));   // 443
    }
}
~~~

**getPort() returns -1** when port is omitted, which does not mean HTTPS connects to port -1. Effective port is part of scheme/client rules. The example only supports **http** and **https**, without guessing default ports for other schemes.

### 12.6. HttpClient and redirects

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class RedirectInspectionDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/docs")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        response.headers()
            .firstValue("Location")
            .ifPresent(System.out::println);
    }
}
~~~

This code illustrates an **actual HTTP request** if executed in a networked environment. The URL **example.com** is not assumed to redirect at path **/docs**. Configuring **Redirect.NEVER** lets you observe any 3xx response and Location rather than following automatically; do not assert a specific status from the illustrative endpoint.

If your goal is to test **trailing slash** behavior, test **/docs** and **/docs/** against **your own API**, inspecting request URI, response status, and Location.

## 13. Browser JavaScript: URL object may canonicalize representation

Example using the WHATWG URL API:

~~~javascript
const url = new URL("HTTPS://EXAMPLE.COM:443/a/../Docs?Sort=ASC");

console.log(url.href);
// https://example.com/Docs?Sort=ASC

console.log(url.origin);
// https://example.com

console.log(url.pathname);
// /Docs

console.log(url.search);
// ?Sort=ASC
~~~

The browser's URL parser lowercases scheme/host, strips the default port, and processes dot segments. However, path **/Docs** and query **Sort=ASC** retain their casing and do not automatically become **/docs?sort=asc**.

### Do not let serialization break signatures

~~~javascript
const url = new URL("https://example.com/search?b=2&a=1");

url.searchParams.sort();
console.log(url.search);
// ?a=1&b=2
~~~

Sorting can be useful when an API explicitly specifies a canonical query. However, **never assume** sorting preserves semantics and signatures for every API. URLSearchParams may also serialize spaces and other characters using form-encoding rules, producing a new raw query.

If you are building signed URLs, follow the service's exact canonicalization rules **before signing and before sending**, without switching encoders or sorting afterward.

## 14. Caching, redirects, and canonicalization can interact

HTTP caches usually use **method and target URI** as the core of the lookup key, alongside other conditions like **Vary** for variant selection.

~~~text
GET /books
GET /books/
GET /Books
GET /books?page=2
~~~

There is no general basis for collapsing these four target URIs into a single cache entry. A backend might treat some forms as equivalent, yet the cache or CDN needs **normalization rules aligned accurately with backend semantics**.

### 14.1. Redirects can be cached under HTTP conditions

A 301/308 response can be cached under applicable HTTP rules. When changing a canonical path strategy (e.g., switching **/docs → /docs/**), previously cached redirects can affect testing or rollout.

Therefore, beyond checking the final HTTP 200, inspect the **redirect chain** and each response's **Cache-Control** header, especially when changing canonical scheme/host/slash rules.

### 14.2. Cache and backend must agree on casing

Suppose a backend genuinely distinguishes:

~~~text
/Products/ABC   -> resource A
/products/abc   -> resource B
~~~

If a CDN lowercases paths for cache keys while the origin distinguishes them, the cache can return the wrong resource's response. Conversely, when a backend intentionally treats paths case-insensitively, failing to normalize can produce duplicate cache entries.

**Compatibility between cache normalization and origin semantics is what matters**, not a rule like “the more lowercase, the better.”

### 14.3. URL and Content-Location are not identical to redirect

HTTP **Location** in a 3xx response indicates the URI reference used for redirection. **Content-Location**, if present, describes a URI associated with the representation per HTTP semantics; it is not by default an instruction for the client to navigate there.

Similarly, a **canonical link** in HTML is metadata and does not behave like a 301/308 response.

### 14.4. Be careful with pre-signed URLs

Services using signed URLs or canonical requests may depend on:

- Scheme/host per how the canonical target is built.
- Raw path, trailing slash, and percent-encoding.
- Multiplicity and ordering of query parameters.
- Handling of default ports, empty queries, or fragments.
- Headers included in the signature.

Do not normalize a URI **after signing**, as the server may verify against a different representation. Normalization rules must come from service documentation and be applied consistently across all components.

## 15. Security: differing normalizers can create vulnerabilities

A real-world system often has a chain:

~~~text
Client
  |
  v
CDN / Reverse proxy
  |
  v
API gateway
  |
  v
Router / Framework
  |
  v
Application / File server
~~~

If each layer uses a different path normalization strategy, the same raw URL can be interpreted as two different resources.

### 15.1. Risk when checking permissions on uncanonicalized paths

Illustrative example:

~~~text
Raw path:             /public/../admin
After dot-segments:   /admin
~~~

In practice, access policy must be enforced on the **destination path that the final application actually handles**, not just on the **/public/** prefix in the raw path. A check like “raw string startsWith('/public/')” is not enough to guarantee requests always stay in the public resource area.

Likewise, encoded slashes and encoded dot segments may be decoded across multiple layers in different orders. Clearly define how normalization, routing, and authorization relate.

### 15.2. Case-insensitive gateway vs. case-sensitive backend

Suppose a gateway blocks the route **/admin** while the backend has case-insensitive path mapping rules. If one layer checks letter case differently from the actual handler, the security policy may fail to protect the intended resource.

This is why **route/canonicalization rules must be aligned where permissions are checked and where requests are handled**. Do not use lowercasing as a quick fix without analyzing the full chain.

### 15.3. Encoded slash and double decoding

~~~text
Raw:             /files/a%2Fb
After decode:    /files/a/b

Raw:             /files/a%252Fb
After decode 1:  /files/a%2Fb
After decode 2:  /files/a/b
~~~

If a gateway inspects the raw path while the framework decodes deeper, layers can disagree on segment boundaries. **Do not decode until no % signs remain**; each data layer must be decoded exactly once at its defined boundary.

### 15.4. User-supplied URLs: avoid naive string matching

A backend that accepts a URL and fetches a resource must check scheme, authority, host, port, destination IP, and redirects against policy. Checking only whether the raw string contains a trusted hostname is not enough.

For example, a URI can contain userinfo:

~~~text
https://trusted.example@other.example/path
~~~

The target hostname is **other.example**, not **trusted.example**. Parse and normalize according to appropriate rules before making trust decisions, and block redirects to out-of-policy endpoints.

### 15.5. URLs can also carry secret information

Percent-encoding does not conceal tokens. Both paths and queries can appear in logs, browser history, or telemetry. Changing letter case, slashes, or percent-encoding is not a security measure for sensitive data. Use HTTPS and properly designed authentication with appropriate logging policies.

**Security takeaway:** Reverse proxy, gateway, cache, router, and authorization layers must share the same understanding of the **parsed/normalized request target**. Disagreement between them is a greater risk than URLs looking slightly non-uniform.

## 16. Workflow for debugging a URL that looks “the same” yet behaves differently

When facing **404** responses, redirect loops, wrong filters, or signature errors, do not rush to add a slash or lowercase the whole URL. Analyze systematically.

### Step 1 — Record the original URL and the final URI sent by the client

~~~text
User entered:    HTTPS://API.EXAMPLE.COM:443/Docs/?Page=2
Parsed URI:      https://api.example.com/Docs/?Page=2
~~~

Differences between display strings and serialized strings may come from the URL parser. Explicitly check whether path **/Docs/** and query **Page=2** preserved their casing and trailing slash.

### Step 2 — Inspect components separately without changing everything at once

Compare in order:

1. **Scheme:** http or https? Uppercase or lowercase?
2. **Authority:** hostname, userinfo if any, explicit port, effective port.
3. **Raw path:** trailing slash, consecutive slashes, letter case, dot segments, percent-encoding.
4. **Raw query:** parameter names, ordering, duplicate keys, bare/empty, percent escapes.
5. **Fragment:** does not participate in HTTP request target, yet can affect client logic.

### Step 3 — Inspect the actual request target

Use HTTP logs scrubbed of sensitive data or verbose tool output:

~~~bash
curl -v 'https://example.com/docs'
curl -v 'https://example.com/docs/'
curl -v 'https://example.com/Docs'
~~~

The tool shows connection details and some HTTP details. Output from **example.com** does not represent your API; to verify real routing, test against a system you are authorized to inspect.

**Do not use ping or DNS lookups to prove two URL paths return the same response.** DNS resolves hostnames to addresses; it does not inspect HTTP request paths or queries.

### Step 4 — Check redirects step by step

~~~bash
curl -I 'https://example.com/docs'
curl -L -v 'https://example.com/docs'
~~~

**-I** requests headers via HEAD per curl's behavior; that can differ from GET responses if the server handles HEAD and GET differently. **-L** tells curl to follow redirects per the tool's policy. When testing APIs with non-GET methods, understand how the client handles 301/302/303/307/308.

Observe status and **Location** header at each hop. Distinguish a redirect **/docs → /docs/** from direct content handling at **/docs**.

### Step 5 — Check server/router and intermediary layers

Questions to ask:

- Does the reverse proxy automatically normalize **//**, encoded slashes, dot segments, or path case?
- Does the framework enforce **strict trailing slash** or auto-redirect per router conventions?
- Does route **/v1/Books/{id}** exist and differ from **/v1/books/{id}**?
- Is a static file server, SPA fallback, or path rewrite rule intervening?
- In what form does authorization inspect the URI compared to the actual route handled?
- Does the cache key distinguish case/slash/query consistently with the backend?

If the same URL behaves differently across environments, compare **configuration at every layer**, not just handler source code.

### Step 6 — Check response and data policies

| Observation | What to inspect |
|---|---|
| **301/308** with Location | Canonical redirect, method policy, and caching |
| **302/307** with Location | Temporary redirect, new path/query |
| **200 OK** with different body | Route, query, representation, negotiation, permissions |
| **404 Not Found** only when case/slash changes | Router, static host, identifier, or canonicalization |
| **403 Forbidden** only on one spelling | Authorization check and normalization mismatch between gateway/backend |
| Signed-request API errors | Raw path/query canonicalized wrongly or after signing |
| Cache/CDN serves wrong content | Cache key, Vary, URL normalization, invalidation |

This sequence locates whether the bug stems from **URL construction**, **URI resolution**, **HTTP redirect**, **server routing**, **HTTP cache**, or **application logic**, instead of patching URLs with ungrounded string edits.

## 17. Self-check exercises with answers

### Exercise 1 — Scheme and host

Do these two URLs:

~~~text
HTTPS://API.EXAMPLE.COM/books
https://api.example.com/books
~~~

have the same scheme and hostname under HTTP(S) rules?

**Answer:** **Yes.** Scheme and DNS hostnames are case-insensitive. The path portion in this example matches.

### Exercise 2 — Path casing

Compare:

~~~text
https://example.com/Books/42
https://example.com/books/42
~~~

Can we be certain they always return the same resource?

**Answer:** **No.** Paths can be case-sensitive; the application decides whether to support aliases or redirect between the two paths.

### Exercise 3 — Query casing

Are **?Sort=ASC** and **?sort=asc** equivalent by default?

**Answer:** **No.** Both key names and values may be handled case-sensitively by the application.

### Exercise 4 — Default port

Do **https://example.com:443/a** and **https://example.com/a** have different effective ports?

**Answer:** **No.** Both use effective port **443** under HTTPS. Dropping **:443** is a valid normalization when comparing HTTP(S) URIs appropriately.

### Exercise 5 — Non-default port

Is **https://example.com:8443/a** equivalent by default to **https://example.com/a**?

**Answer:** **No.** Their effective ports are 8443 and 443 respectively. They can be two different services or two different origins.

### Exercise 6 — HTTP vs. HTTPS

If **http://example.com/a** redirects to **https://example.com/a**, do the two URLs share the same origin?

**Answer:** **No.** They differ in scheme and effective port; redirection is server/client behavior and does not merge two origins into one.

### Exercise 7 — Trailing slash

Must **/docs** and **/docs/** return the same status and body?

**Answer:** **No.** A server may have two routes, redirect one form to the other, accept both, or return 404 for one form.

### Exercise 8 — Relative reference against base

Resolve reference **next.html** against:

~~~text
A. https://example.com/guide
B. https://example.com/guide/
~~~

**Answer:** A → **https://example.com/next.html**; B → **https://example.com/guide/next.html**. The trailing slash changes the base directory.

### Exercise 9 — Empty path and root

For HTTP(S), which origin-form GET request target path can **https://example.com** and **https://example.com/** both send?

**Answer:** Typically both send path **/**. Yet the original URI strings differ, and you cannot generalize this to freely strip slashes on other URL parts.

### Exercise 10 — Multiple slashes

Do **/api//books** and **/api/books** always hit the same route?

**Answer:** **No.** The path strings differ; proxies/frameworks may collapse or preserve slashes according to their own configuration.

### Exercise 11 — Percent hex

Do **%2f** and **%2F** represent the same byte? From that, can **%2F** be replaced freely with a raw slash?

**Answer:** **Same byte**, yet **you must not replace it with a raw /** because a raw slash can change path segment boundaries and routing semantics.

### Exercise 12 — Unreserved normalization

Does normalizing **/%7Ealice** to **/~alice** have a basis in RFC 3986?

**Answer:** **Yes**, because **~** is unreserved. However, request-signing systems must follow the service's canonicalization policy and never alter the raw URI after signing.

### Exercise 13 — Uppercase A and lowercase a in path

**/%41pi** can be normalized to **/Api**. Can it continue to **/api** solely by the unreserved rule?

**Answer:** **No.** Percent escape **%41** represents uppercase **A**, not lowercase **a**.

### Exercise 14 — Dot segments

After processing dot segments per URI syntax, what does path **/a/./b/../c** become?

**Answer:** **/a/c**. Segments **.** and **b/..** are removed per the URI algorithm.

### Exercise 15 — Slashes in encoded paths

Can you be certain **/files/a%2Fb** and **/files/a/b** are routed identically by every server?

**Answer:** **No.** The raw paths differ; some layers preserve, decode, or reject encoded slashes. Check proxy/router and application rules.

### Exercise 16 — Query order

Must **?tag=a&tag=b** and **?tag=b&tag=a** always be equivalent?

**Answer:** **No.** Order can matter to the application, parser, cache key, or signature.

### Exercise 17 — Fragment

Do **https://example.com/docs#one** and **https://example.com/docs#two** send the fragment in a standard HTTP request target?

**Answer:** **No.** Fragments are handled by the client; the GET request target for the primary resource may be **/docs** in both cases.

### Exercise 18 — Redirect and slash

Server returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /docs/
Content-Length: 0
~~~

What does status 308 mean when a client follows the redirect?

**Answer:** **308** indicates a permanent redirect and requires preserving the method when following the redirect, rather than switching POST to GET like some historical 301/302 behavior.

### Exercise 19 — Canonical link

An HTML document contains **rel="canonical"** pointing to **/docs/**. Does that automatically generate an HTTP 308?

**Answer:** **No.** A canonical link is metadata; an HTTP redirect must be expressed by a response with status and Location or other navigation logic.

### Exercise 20 — Java URI.normalize

Java snippet:

~~~java
URI uri = URI.create(
    "https://example.com/a/./b/../c"
);
System.out.println(uri.normalize());
~~~

What is the resulting path? Does it lowercase the whole URL?

**Answer:** The path becomes **/a/c**. **URI.normalize()** is not a whole-URL lowercaser; it does not strip uppercase from arbitrary queries or paths.

### Exercise 21 — Cache rules

A CDN automatically lowercases paths in cache keys, while the origin distinguishes **/Products/ABC** from **/products/abc**. Is this safe?

**Answer:** **Not necessarily.** The cache may merge two targets that the origin treats as two resources. Cache normalization must align with origin semantics.

### Exercise 22 — Risk of prefix checks

A middleware only checks that the raw path starts with **/public/**. Why is that insufficient if another layer later resolves **..**?

**Answer:** Raw path **/public/../admin** has prefix **/public/** yet dot-segment normalization leads to **/admin**. Permission checks must run on the actual destination handled by the final application.

### Exercise 23 — URIs with ports on the same hostname

Do **https://api.example.com:443/books** and **https://api.example.com:8443/books** share the same origin?

**Answer:** **No.** Effective ports differ: 443 versus 8443.

### Exercise 24 — Comparing after normalization

An API accepts both **/books** and **/books/**, returning the same JSON. Can you conclude from this that every API allows freely stripping trailing slashes?

**Answer:** **No.** That is a choice of one specific API. On another API, trailing slashes can affect routing, redirects, relative resolution, and signatures.

## 18. Summary

**URL normalization** is not “erasing all visible differences.” You must clearly separate **general URI syntax rules** from **conventions decided by HTTP(S), browsers, or applications**.

| Grounded in general/appropriate context normalization | Must not assume equivalent automatically |
|---|---|
| Lowercase **scheme** | Lowercase **entire path/query** |
| Lowercase **DNS hostname** per appropriate rules | Strip **www.** or swap hostname for IP |
| Unify hex case **%2f/%2F** | Decode **%2F** to raw slash in path |
| Decode percent escapes of **unreserved** when appropriate | Decode all reserved characters |
| Remove dot segments per URI algorithm | Collapse all consecutive slashes |
| Strip default HTTP(S) port when appropriate | Drop non-default ports |
| Normalize empty/root path per appropriate HTTP(S) rules | Add/strip trailing slashes on every path |

A diagram to remember:

~~~text
User URL / URI reference
            |
            v
Parse into scheme, authority, path, query, fragment
            |
            v
Apply normalization rules of the relevant layer
            |
            v
Determine HTTP target URI (excluding fragment)
            |
            v
Connect -> TLS if HTTPS -> Send method/target/headers/body
            |
            v
Server/gateway route -> Response status/headers/body
                         |
                         +-> May redirect via Location
                         +-> May cache per HTTP semantics
~~~

**Three practical rules:**

1. **Preserve parts that may carry resource meaning:** path casing, trailing slashes, raw queries, parameter order/values, reserved percent escapes. Modify only when an explicit, verified rule permits it.
2. **Do not equate canonical URL, same-origin, and identical HTTP response:** hostname, scheme, port, path, query, and server behavior each have distinct comparison scopes.
3. **Align normalization across client → proxy → cache → router → authorization:** discrepancies between layers can cause 404s, redirect loops, bad cache hits, signature mismatches, or security flaws.

### References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI syntax, relative references, dot-segment removal, comparison, and normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, authority, method, status, and redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and the `:path` field.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, response selection, and Vary.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing/serialization and browser normalizations.
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL): manipulating URLs in JavaScript.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): normalize, resolve, equals, raw components.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client configuration and redirects.
