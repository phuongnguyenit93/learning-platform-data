# Absolute Paths, Relative Paths, and Base URLs

Suppose a documentation page is currently open at **https://docs.example.com/guide/http/intro.html**. Inside the page is a link **../urls.html**. When the user clicks the link, where will the browser go? If an API client is configured with base URL **https://api.example.com/v1** and then calls **books/42**, will the request go to **/v1/books/42**?

To answer accurately, you need to understand three concepts: **absolute URI/URL**, **relative URI reference**, and **base URL/base URI**. The exact same reference can point to different targets depending on the base. This rule directly affects website links, static files, HTTP redirects, API clients, HTTP request targets, caches, and routing bugs.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The content focuses on resource-location mechanisms so clients communicate with the right semantics in the HTTP request-response journey.

**Learning objectives**

- Distinguish **absolute URI**, **paths starting with /**, **relative paths**, **references starting with //**, query-only, and fragment-only references.
- Explain base URI and compute **resolution** results according to RFC 3986.
- Understand the role of a trailing **/** on the base, **.**, **..** segments, query, and fragment.
- Recognize how browsers, the HTTP redirect **Location** header, and Java handle relative references.
- Know how to avoid URL string-concatenation bugs, encoding the wrong component, unintended redirects, and access-control checks based on unnormalized paths.
- Calculate the target URL manually and then connect it to the actual HTTP request.

## 1. What are “absolute” and “relative” referring to?

In technical conversation, “absolute path” can mean an **absolute path** or an **absolute URL**, yet the two terms are not identical.

| Form | Example | Already has a scheme? | Needs a base to determine a full HTTP URL? |
|---|---|---|---|
| **Absolute URI/URL** | **https://api.example.com/v1/books/42** | Yes: https | **No** |
| **Path-absolute reference** | **/v1/books/42** | No | **Yes**, needs scheme and authority |
| **Path-relative reference** | **books/42**, **../books/42** | No | **Yes**, needs base position |
| **Network-path reference** | **//cdn.example.com/app.js** | No | **Yes**, needs scheme from base |
| **Query-only reference** | **?lang=vi** | No | **Yes**, keeps path from base |
| **Fragment-only reference** | **#examples** | No | **Yes**, keeps appropriate parts of base |

An **Absolute URI** begins with a scheme, such as **https:**. For HTTP(S), an absolute URL typically has the form:

~~~text
scheme://authority/path?query#fragment

https://api.example.com:8443/v1/books/42?lang=vi#details
~~~

A reference starting with **/** is only absolute **within the path space of a current authority**; it does not state whether to use HTTPS or HTTP, nor which hostname to contact.

~~~text
/v1/books/42
~~~

When the base is **https://api.example.com/docs/intro.html**, the reference above points to **https://api.example.com/v1/books/42**. When the base belongs to **https://other.example.net/**, it points to **https://other.example.net/v1/books/42**.

> **Distinction from a filesystem:** The path **/var/log/app.log** may be an absolute path on a Unix operating system, but in the URL **https://example.com/var/log/app.log**, the path is a name in a URI space decided by the server. You cannot infer that the server is using a corresponding physical file.

### The term URI reference in the standard

RFC 3986 uses the term **URI reference**, encompassing both **URI** and **relative reference**. An absolute URI has a scheme; a relative reference does not. Saying “relative URL” is very common in web development, though more precisely it should be understood as a **relative URI reference that can be resolved into a URL** once the base is known.

A URI like **urn:isbn:9780134685991** is an absolute URI because it has the **urn** scheme, yet it is not an HTTP URL with a host for an HTTP client to connect to. In this lesson, resolution examples primarily use **HTTP(S)** base URLs.

## 2. What is a base URI used for?

A **Base URI** is the complete address serving as context to resolve a relative reference. This computation is called **URI reference resolution**.

~~~text
Base URI:   https://docs.example.com/guide/http/intro.html
Reference:  ../urls.html
Result:     https://docs.example.com/guide/urls.html
~~~

You cannot know the exact target of **../urls.html** by looking at that string alone. You need a base because **..** means “move up one level in the path being used for resolution,” not “move up an arbitrary directory on a filesystem.”

### Which components does a base have?

Consider:

~~~text
https://docs.example.com/guide/http/intro.html?lang=vi#top
~~~

| Component | Value |
|---|---|
| Scheme | https |
| Authority/host | docs.example.com |
| Path | /guide/http/intro.html |
| Query | lang=vi |
| Fragment | top |

During resolution, the base's scheme and authority are typically inherited if the reference does not specify them. The new path is computed based on the reference form. The query is kept or replaced depending on the reference; **the base's fragment is not automatically inherited**.

If the reference has **its own scheme**, such as **https://api.example.net/books**, it is already an absolute URI and does not need the base's path or host “prepended.”

### Where does the base come from?

The base is not always written by a developer right next to the relative reference. It can come from:

- The **document address** currently open in the browser.
- An **HTML base** element declared by the page.
- The **request URI** to which a server returned a redirect with a relative **Location**.
- The **configured base URL** of an API client or router.
- The **base URI** argument passed directly to a resolution function in a library.

When a relative URL “goes to the wrong place,” the first question should be: **Which base URI is the software actually using?**

## 3. Classifying references by their first characters

Given base:

~~~text
https://docs.example.com/guide/http/intro.html?lang=vi#top
~~~

The following references have different meanings:

| Reference | Result after resolution | Interpretation |
|---|---|---|
| **headers.html** | https://docs.example.com/guide/http/headers.html | Replaces the last segment of the base path |
| **./headers.html** | https://docs.example.com/guide/http/headers.html | **.** refers to the current directory |
| **../urls.html** | https://docs.example.com/guide/urls.html | **..** moves up one level |
| **/assets/site.css** | https://docs.example.com/assets/site.css | Starts from the authority's root path |
| **//cdn.example.net/app.js** | https://cdn.example.net/app.js | Replaces authority, inherits scheme |
| **?lang=en** | https://docs.example.com/guide/http/intro.html?lang=en | Keeps path, replaces query |
| **#examples** | https://docs.example.com/guide/http/intro.html?lang=vi#examples | Keeps path/query, replaces fragment |
| **https://api.example.net/v2** | https://api.example.net/v2 | Absolute URI specifies its own target |

Observe three commonly confused prefixes:

- **/**: path-absolute, keeps scheme and authority.
- **//**: network-path reference, uses a new authority while **inheriting scheme**.
- **https://**: absolute URI, brings its own scheme and authority.

A reference like **//cdn.example.net/app.js** is sometimes called a *protocol-relative URL*; more accurate names are **network-path reference** or **scheme-relative reference**. Because it inherits the scheme, using it on an HTTP page can create an HTTP connection; it is usually better to write **https://** explicitly when a resource requires HTTPS.

## 4. Core rule when resolving relative paths

For a base with an authority, the common rule of thumb is: **replace the last segment of the base path with the relative reference, then remove dot segments according to the standard algorithm**.

Example:

~~~text
Base:      https://example.com/a/b/page.html
Reference: css/site.css

Directory portion of base: /a/b/
Merge reference:           /a/b/css/site.css
Result:                    https://example.com/a/b/css/site.css
~~~

Why isn't **page.html** kept? Because when the reference is a relative path not starting with **/**, the merge algorithm replaces the final segment of the base path. When the base is a URL with a trailing **/**, that final segment is empty and the reference is merged right after that **/**.

### 4.1. A trailing / on the base changes the result

This is a very common bug in API configuration:

~~~text
Base A:     https://api.example.com/v1/
Reference:  books/42
Result:     https://api.example.com/v1/books/42

Base B:     https://api.example.com/v1
Reference:  books/42
Result:     https://api.example.com/books/42
~~~

**Base A** ends with **/**, so **v1/** is treated as a directory path to which **books/42** is appended. **Base B** lacks a trailing **/**, so **v1** is the last segment and gets replaced when resolving the relative reference.

This is a **syntactic rule**; it does not inspect whether **/v1** “looks like a directory” or “looks like an API endpoint” in business logic.

### 4.2. Relative references do not depend on filename semantics

~~~text
Base:      https://example.com/v1/users/42
Reference: orders
Result:     https://example.com/v1/users/orders
~~~

Even though **42** is a user ID in the API, the URI algorithm does not know that. It replaces **42** with **orders**, rather than defaulting to **/v1/users/42/orders**.

To create a path after the ID, choose a base with an appropriate trailing **/** or write the reference explicitly from root.

## 5. How are . and .. handled?

In paths, **.** and **..** are special **dot segments** during URI resolution:

- **.** points to the current path position.
- **..** moves up one level.
- Path normalization removes the corresponding dot segments.

Given base:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

| Reference | Result |
|---|---|
| **./headers.html** | https://docs.example.com/guide/http/headers.html |
| **../urls.html** | https://docs.example.com/guide/urls.html |
| **../../index.html** | https://docs.example.com/index.html |
| **./examples/../headers.html** | https://docs.example.com/guide/http/headers.html |
| **../../../home.html** | https://docs.example.com/home.html |

In the last example, going above the root does not move the path into a “parent directory of the hostname”; the dot-segment removal algorithm stops at the root of the authority.

### Do not confuse dot segments with ordinary data strings

The following examples are **not equivalent in every environment**:

~~~text
/a/b/../c
/a/c
/a/%2E%2E/c
~~~

The RFC defines normalization rules involving dot segments and percent-encoded characters. However, proxies, web servers, routers, applications, or access-control checks may decode at different stages. For security logic, **do not assume every encoded variant is interpreted identically**.

The **/** character is percent-encoded as **%2F** when needed as data inside a segment; decoding before routing can alter segment boundaries. Use a context-aware URI builder and a consistent canonicalization policy across layers.

### The query is not where dot-segment resolution applies

Consider:

~~~text
Base:      https://example.com/a/b/page
Reference: ../search?next=/x/../y
Result:     https://example.com/a/search?next=/x/../y
~~~

The **../** in the path reference is resolved. However, **/x/../y** inside the **query value** is not treated as path segments of the target; it is query data. If the application uses the **next** value as another URL, that is **a second URL-handling step** requiring its own rules.

## 6. Query-only, fragment-only, and empty references

Do not focus only on **../**. HTTP APIs and browsers frequently use references that only change query or fragment.

Given base:

~~~text
https://example.com/catalog/items?page=1#top
~~~

| Reference | Result | Reason |
|---|---|---|
| **?page=2** | https://example.com/catalog/items?page=2 | Keeps path, replaces query |
| **#details** | https://example.com/catalog/items?page=1#details | Keeps path and query, replaces fragment |
| **?page=2#results** | https://example.com/catalog/items?page=2#results | Replaces query and fragment |
| **items?page=2** | https://example.com/catalog/items?page=2 | Replaces last segment with **items** |
| **(empty reference)** | https://example.com/catalog/items?page=1 | Keeps path/query, does not inherit fragment |

In URI syntax, **no query** and an **empty query** are two distinct states. Similarly, no fragment differs from an empty fragment.

~~~text
https://example.com/catalog/items
https://example.com/catalog/items?
https://example.com/catalog/items#
~~~

These strings differ structurally even if an application handles them identically. Do not strip **?** or **#** from URLs during request signing, cache-key generation, or security comparisons without explicit rules.

### Fragment is not sent to the server

When a user opens:

~~~text
https://docs.example.com/guide/http.html#examples
~~~

an HTTP/1.1 request sent directly to the origin server typically has:

~~~http
GET /guide/http.html HTTP/1.1
Host: docs.example.com
~~~

**#examples** is for user-agent interpretation and is not included in the request target. If you want the server to receive **section=examples**, the application must put it in path, query, header, or body per the API contract, rather than using a fragment.

## 7. How do / and // references relate to origin?

A **root-relative path** like:

~~~text
/static/app.css
~~~

inherits scheme, host, and port from the base. Therefore, with base **https://docs.example.com/manual/page.html**, it points to **https://docs.example.com/static/app.css**.

However, a **network-path reference**:

~~~text
//cdn.example.net/static/app.css
~~~

inherits the scheme and uses the **new authority** **cdn.example.net**. With an HTTPS base, the result is **https://cdn.example.net/static/app.css**. This is a **different origin** because the host differs, even with the same scheme and port.

### How is origin computed?

For HTTP(S), origin is essentially the tuple:

~~~text
(scheme, host, effective port)
~~~

For example, **https://docs.example.com/guide/page** and **https://docs.example.com/assets/logo.png** share the same origin if both use effective port 443. However, **https://cdn.example.net/logo.png** has a different origin. When changing the base or using a network-path reference, browsers may apply policies such as CORS, CSP, or mixed content depending on the resource type.

**Do not assume every relative reference preserves the same origin.** A reference starting with **//** can change host; an absolute URI can change scheme, host, and port altogether.

## 8. Base URL in HTML: why can links go to the wrong place?

If an HTML page does not declare a different base, relative URLs are normally resolved against the document's URL:

~~~text
Document URL: https://docs.example.com/guide/http/intro.html
Link href:    headers.html
Destination:  https://docs.example.com/guide/http/headers.html
~~~

An HTML page can declare a **base** tag:

~~~html
<head>
  <base href="https://static.example.net/assets/">
</head>
<body>
  <img src="logo.svg" alt="Logo">
</body>
~~~

In this case, **logo.svg** resolves to **https://static.example.net/assets/logo.svg**, rather than using the document URL's directory.

Current HTML rules use the **first valid base href** to determine the document base URL for relevant references. The base tag affects many relative URLs in the document, so adding or changing it requires care.

### Common HTML mistakes

1. A page changes from **/guide/** to **/guide/page.html** while keeping the link **assets/site.css**, causing the path to resolve elsewhere.
2. The **base href** tag is configured differently in development and production.
3. A **//cdn.example.net/lib.js** reference inherits an older page's HTTP scheme, whereas the resource expects HTTPS.
4. A link containing **#section** still depends on the document base URL; if the base points to another document, the browser may trigger navigation to that document's URL.

When debugging in the browser, check **document URL**, **document.baseURI**, and the final URL after resolution; reading the **href** attribute alone is not enough.

## 9. Base URL in HTTP redirects

A redirect HTTP response may contain the **Location** header. According to HTTP semantics, **Location** can be a **URI reference**, including a relative reference. When needed, the client resolves it against the **target URI of the corresponding request**.

Example:

~~~text
Request URL:
https://api.example.com/v1/old/42
~~~

Server returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: ../books/42
Content-Length: 0
~~~

Resolution result:

~~~text
Base:       https://api.example.com/v1/old/42
Location:   ../books/42
Resolved:   https://api.example.com/v1/books/42
~~~

If the client is configured to follow redirects, it can send the next request to the resolved URL. **308 Permanent Redirect** preserves the method across the redirect. Codes **301**, **302**, **303**, **307**, and **308** have distinct rules regarding how clients handle methods and redirection; do not treat them as completely identical.

### Redirect differs from simple path appending

**Location: /v2/books/42** keeps the current scheme/authority and replaces the path from root. **Location: https://other.example.net/books/42** points to another absolute URL. **Location: //other.example.net/books/42** replaces the authority while keeping the request URI's scheme.

Not every redirect is safe to follow automatically. When target URLs can come from external data, check policies on scheme, host, port, and credential forwarding; do not send tokens by default to arbitrary origins in Location.

The **Content-Location** header does not carry the same navigation meaning as **Location**. It relates to the representation and must be handled according to its separate HTTP semantics.

## 10. Base URL in API clients and Java

HTTP integration applications commonly configure a base URL:

~~~text
https://api.example.com/v1/
~~~

and then use references such as:

~~~text
users/42
orders?page=2
/health
~~~

The difference between **users/42** and **/health** is crucial: the first follows the base path's directory, while the reference with leading **/** starts from the root path.

### 10.1. Resolving with java.net.URI

Java provides **java.net.URI** to represent URIs and the **resolve** method to resolve URI references. Java 11+ example:

~~~java
import java.net.URI;

public class BaseUriDemo {
    public static void main(String[] args) {
        URI base = URI.create("https://api.example.com/v1/");

        System.out.println(base.resolve("books/42"));
        // https://api.example.com/v1/books/42

        System.out.println(base.resolve("../health"));
        // https://api.example.com/health

        System.out.println(base.resolve("/status"));
        // https://api.example.com/status

        System.out.println(base.resolve("//cdn.example.net/app.js"));
        // https://cdn.example.net/app.js
    }
}
~~~

This snippet only performs URI operations; **it does not send any HTTP request**.

### 10.2. Trailing / on base in Java

~~~java
import java.net.URI;

URI withSlash = URI.create("https://api.example.com/v1/");
URI withoutSlash = URI.create("https://api.example.com/v1");

System.out.println(withSlash.resolve("books/42"));
// https://api.example.com/v1/books/42

System.out.println(withoutSlash.resolve("books/42"));
// https://api.example.com/books/42
~~~

This is why base URL configuration for an API client should explicitly specify whether it has a trailing **/**. If an application intends **/v1** to act as a directory, configure the base accordingly and verify the resolved output rather than concatenating strings by guesswork.

### 10.3. From resolved URI to HTTP request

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

The **GET** method and **Accept** header belong to the HTTP request, not the base URI's content. Resolving only creates the target URI; the client sending the request later produces an HTTP response and status code.

### 10.4. When the reference comes from user data

Suppose a user enters the keyword **java & http**. Concatenating the raw string into the query:

~~~text
/search?q=java & http
~~~

can break URL syntax or cause **&** to be interpreted as a parameter delimiter. An application using form-style query conventions can encode the **value** like this:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

URI base = URI.create("https://api.example.com/v1/");
String keyword = "java & http";
String q = URLEncoder.encode(keyword, StandardCharsets.UTF_8);
URI target = base.resolve("search?q=" + q);

System.out.println(target);
// https://api.example.com/v1/search?q=java+%26+http
~~~

In **application/x-www-form-urlencoded**, spaces typically become **+** and **&** in data becomes **%26**. This is the rule for form encoding; **URLEncoder is not a tool for encoding an entire URL or arbitrary path segments**. APIs with other query conventions must choose an appropriate encoder.

### Do not join base and reference with naive string addition

~~~text
base = "https://api.example.com/v1"
path = "books/42"

base + path -> "https://api.example.com/v1books/42"  (wrong)
~~~

Even if a developer manually inserts **/**, cases with **../**, **?query**, **#fragment**, **//other-host**, and absolute URLs still fail easily. Using a parse/resolve mechanism and clearly defining the “relative path” contract is better than ad-hoc string concatenation.

## 11. Resolved URL and HTTP request target

Once a reference is resolved into an HTTP(S) URL, the client can use it to establish a connection and build a request. Given:

~~~text
Base:      https://api.example.com/v1/
Reference: books/42?lang=vi#reviews
Resolved:  https://api.example.com/v1/books/42?lang=vi#reviews
~~~

If sending GET directly to the origin using HTTP/1.1, an illustration:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Only **path and query** enter the origin-form request target; **fragment** is not sent. The **https** scheme determines the secure connection mechanism. HTTP/2/3 convey target information via pseudo-headers such as **:scheme**, **:authority**, and **:path**.

### When the target changes, cache and content can change

Changing the reference from **books/42** to **/books/42** under base **https://api.example.com/v1/** produces two target URIs:

~~~text
https://api.example.com/v1/books/42
https://api.example.com/books/42
~~~

These may be two different API routes with different cache entries and status codes. You cannot conclude two requests are equivalent just because both end with **books/42**. Beyond the URI, an HTTP response also depends on method, headers like **Accept**/**Accept-Language**, **Vary**, server state, and authentication mechanisms.

## 12. Common pitfalls when designing URLs

### 12.1. Mixing up absolute path and absolute URL

If an API client uses base **https://api.example.com/v1/**, calling reference **/users** leads to **https://api.example.com/users**, not **https://api.example.com/v1/users**.

**Solution:** Define clearly which base each API method resolves relative paths against. When an endpoint fixed from root is intended, use a root-relative path deliberately.

### 12.2. Colon : in the first segment of a relative path

According to URI grammar, a string starting with **g:h** is parsed as a URI with scheme **g**, not a relative path with a colon in the first segment.

~~~text
g:h       -> looks like scheme:path
./g:h     -> relative path with segment "g:h"
~~~

When a path genuinely needs a colon in its first segment, **./** can be used to avoid being interpreted as a scheme.

### 12.3. Self-normalization altering path semantics

Collapsing **//**, lowercasing the entire path, decoding **%2F**, stripping trailing **/**, or reordering query parameters can route the request differently or cause request signatures to fail.

For example, a server may handle:

~~~text
/Users/42
/users/42
/users/42/
~~~

in three different ways. RFCs allow certain forms of URI normalization, but there is no universal rule that paths differing in letter case or trailing **/** are equivalent.

### 12.4. Path traversal and decode/normalize order

A path containing **../** or percent-encoded forms may pass through multiple layers: reverse proxy, router, static file server, and application. If access control checks the unnormalized string and another layer decodes/normalizes it afterward, the result can escape the permitted directory or route.

When serving files from user-supplied paths, verify the canonical path against filesystem policy after safe resolution, and keep behavior consistent across layers. **URI.resolve() is only a URI syntax operation; it is not a path-traversal protection feature.**

### 12.5. Network-path reference changing the host unexpectedly

If an arbitrary redirect URI is resolved against an internal base, a reference like **//attacker.example/path** can redirect the target to another hostname. When receiving external relative references, validate the **final URL after resolution**, including scheme, authority, host, port, and connection address according to application policy.

This risk also arises when a backend is asked to fetch resources from user-supplied URLs: defenses against **open redirect** or **server-side request forgery (SSRF)** are needed depending on the feature.

### 12.6. Query containing the URL of another request

Example:

~~~text
https://example.com/login?next=%2Fdashboard%3Fview%3Dfull
~~~

At the outer URL level, all of **next=...** is query data. If the application decodes this value to **/dashboard?view=full** and resolves it as another URL, it is performing **a second resolution**. Re-validate the target URL after this step, especially when used for redirects or server-side HTTP requests.

## 13. Quick reference table of scenarios

Given base **https://example.com/a/b/page.html?theme=dark#intro**:

| Reference | Target URL |
|---|---|
| **next.html** | https://example.com/a/b/next.html |
| **./next.html** | https://example.com/a/b/next.html |
| **../next.html** | https://example.com/a/next.html |
| **../../next.html** | https://example.com/next.html |
| **/next.html** | https://example.com/next.html |
| **//cdn.example.net/next.html** | https://cdn.example.net/next.html |
| **?theme=light** | https://example.com/a/b/page.html?theme=light |
| **#advanced** | https://example.com/a/b/page.html?theme=dark#advanced |
| **page.html?theme=light#advanced** | https://example.com/a/b/page.html?theme=light#advanced |

Looking at the table, you can identify what is inherited and what is replaced:

1. Reference has a **scheme**: uses the new scheme along with its declared components.
2. Reference starts with **//**: uses a new authority and inherits scheme.
3. Reference starts with **/**: uses a new path from the current authority's root.
4. Reference has a relative path: merges with the base's directory path and processes dot segments.
5. Reference has only a query: keeps path and replaces query.
6. Reference has only a fragment: keeps path/query and replaces fragment.

This is a handy mental model. When implementing a resolver for all edge cases, follow the exact RFC 3986 algorithm rather than writing ad-hoc string concatenations.

## 14. Practice and answers

### Exercise 1 — Relative link in documentation

The base is **https://docs.example.com/java/http/intro.html**, and the reference is **../uri.html**. What is the final URL?

**Answer:** **https://docs.example.com/java/uri.html**. The base directory **/java/http/** moves up to **/java/** before appending **uri.html**.

### Exercise 2 — Absolute path in a URL

Base **https://api.example.com/v2/books/42**; reference **/health**. Does the result keep **/v2/**?

**Answer:** **https://api.example.com/health**. The leading **/** on the reference means the path starts from the authority's root; it does not keep the **/v2/** directory.

### Exercise 3 — Missing trailing / on base

Resolve **users/1** against two bases:

~~~text
A. https://api.example.com/v1/
B. https://api.example.com/v1
~~~

**Answer:** A → **https://api.example.com/v1/users/1**. B → **https://api.example.com/users/1**, because B treats **v1** as the last segment to be replaced.

### Exercise 4 — Replacing only query and fragment

Base **https://example.com/list?page=1#top**. Compute the results for **?page=2** and **#bottom**.

**Answer:** **?page=2** → **https://example.com/list?page=2**. **#bottom** → **https://example.com/list?page=1#bottom**.

### Exercise 5 — Reference that changes origin

Base **https://docs.example.com/a/page.html**. Which URL does **//cdn.example.net/lib.js** produce? Does it share the same origin as the base?

**Answer:** **https://cdn.example.net/lib.js**, since it inherits the **https** scheme while switching host to **cdn.example.net**; **different origin**.

### Exercise 6 — Dot segments and query

Base **https://example.com/a/b/page.html**, reference **../search?next=/x/../y**. What is the result?

**Answer:** **https://example.com/a/search?next=/x/../y**. The **../** before **search** is resolved in the path; **/x/../y** remains a query value in the outer URL syntax.

### Exercise 7 — HTTP redirect with relative Location

Client sends GET **https://api.example.com/v1/old/42** and receives **308 Permanent Redirect**, **Location: ../books/42**. What is the resolved target URL?

**Answer:** **https://api.example.com/v1/books/42**. The redirect location is a relative reference resolved against the corresponding request URI.

### Exercise 8 — Request target and fragment

Base **https://api.example.com/v1/**, reference **books/42?lang=vi#reviews**. Write the HTTP/1.1 GET request line when calling the origin directly.

**Answer:**

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com
~~~

The **#reviews** fragment is not sent in the request target.

### Exercise 9 — What happens if you encode the entire URL?

A developer percent-encodes the entire **https://api.example.com/v1/books** as a single data string, causing delimiter **:** and **/** characters to be encoded. What can happen?

**Answer:** The resulting string no longer retains valid HTTP(S) absolute URL structure for a client to parse as intended. You must distinguish URL delimiter characters from data that needs encoding inside components.

### Exercise 10 — Proving why base URL matters

On two pages **https://example.com/blog/2026/post.html** and **https://example.com/blog/**, does the same link **images/cover.png** point to the same URL?

**Answer:** **No.** With base **https://example.com/blog/2026/post.html**, the result is **https://example.com/blog/2026/images/cover.png**; with base **https://example.com/blog/**, the result is **https://example.com/blog/images/cover.png**. The directory paths of the two bases differ. If the second base changed to **https://example.com/blog/2026/**, the result would match the first case.

## 15. Summary

An absolute URL like **https://api.example.com/v1/books/42** has a scheme and enough context to identify an HTTP endpoint. A reference **/v1/books/42** is path-absolute but needs the base's scheme/authority; a reference **books/42** also needs the base's directory path position. A reference **//other.example** can change the authority; query-only and fragment-only references replace the corresponding parts.

The most practical rule is: **determine the base accurately, resolve using the URI algorithm, and only then parse the final URL to connect and send the HTTP request**. For APIs, watch the trailing **/** on the base; for browsers, check the **document base URI**; for redirects, inspect **Location** after resolution; for user-supplied data, validate scheme/host/port/path and encode in the proper context. These steps help requests hit the right route and prevent HTTP 404 errors, wrong redirects, unexpected caching, and path-related security flaws.

### References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), especially Section 4.2 on relative references and Section 5 on reference resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), sections on target URI and Location in responses.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and relative URL handling in web environments.
- [HTML Living Standard — The base element](https://html.spec.whatwg.org/multipage/semantics.html#the-base-element): how HTML defines the document base URL.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parsing, resolving, and normalizing URIs in Java.
