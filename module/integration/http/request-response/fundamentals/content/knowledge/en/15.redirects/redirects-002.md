# Relative URLs in Location and How to Determine the Target URL

A client calls:

~~~http
GET /docs/http/intro HTTP/1.1
Host: learn.example.com
Accept: text/html
~~~

The server returns:

~~~http
HTTP/1.1 302 Found
Location: ../advanced
Content-Length: 0
~~~

What is the address after the redirect? **Not** https://learn.example.com/advanced and **not** https://learn.example.com/docs/http/intro/../advanced. The client must use the **target URI of the original request** as the *base*, resolve the relative reference according to URI rules, and remove dot segments:

~~~text
Base URI:      https://learn.example.com/docs/http/intro
Location:      ../advanced
Target URL:    https://learn.example.com/docs/advanced
~~~

A trailing **/** character, a **?** sign, or two leading **/** characters in Location can completely change the target URL. Those changes affect paths/routers, hostnames and origins, HTTP methods, redirect chains, caching, authentication, and security.

This lesson belongs to the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the HTTP request-response journey—URL, method, status, headers, body, protocol version, and connection—**Location** is a crucial junction: the server returns an HTTP response, while the client decides whether to issue a new request and must determine the exact new target URI.

**Learning objectives:**

- Understand that the **Location** field can contain a **relative URI reference**, rather than necessarily a full URL.
- Identify the right **base URI** and resolve **/path**, **path**, **../path**, **?query**, **#fragment**, and **//authority** forms.
- Explain the impact of **trailing slashes**, dot segments, empty paths, queries, and percent-encoding.
- Distinguish **URI resolution rules** from **HTTP 3xx-specific fragment inheritance rules**.
- Follow multiple consecutive redirects without mistakenly using the initial URL or an upstream URL as the base.
- Avoid confusing **Location in 201 Created** or **Content-Location** with redirects.
- Use Java **URI**, **HttpClient**, JavaScript **URL**, Spring, and curl to create and inspect redirects.
- Prevent internal URL leaks, redirect loops, credential exposure, open redirects, and SSRF.

## 1. Location Is a URI Reference: Must Be Read Together with HTTP Status

The **Location** response field is defined by HTTP Semantics as a **URI reference**: it can specify a full target URI, or only provide components to combine with a base URI.

Example:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Cache-Control: max-age=3600
Content-Length: 0
~~~

**Status 301** indicates the server is moving the resource to a permanent address; **Location: /guides/http** is a reference to the target; **Cache-Control** can govern caching of the redirect response. This is still a **complete HTTP response**.

If the client chooses to follow the redirect, it creates a **new request**. It is not the case that the server silently rewrote the URL inside the previous request.

~~~text
Request A -> Server
               |
               v
         Response A (301 + Location)
               |
               v
      Client computes target URL from Location
               |
               v
         Request B -> Target server
                         |
                         v
                   Response B (200, 3xx, 4xx...)
~~~

### Not every 3xx is a redirect to another URI

| Status | Primary Meaning | When Reading Location |
|---|---|---|
| **301 Moved Permanently** | Permanent redirect | Read target URI reference |
| **302 Found** | Temporary redirect | Read target URI reference |
| **303 See Other** | See another resource to get the result | Read target URI reference, watch the new method |
| **307 Temporary Redirect** | Temporary, preserves method when followed | Read target URI reference |
| **308 Permanent Redirect** | Permanent, preserves method when followed | Read target URI reference |
| **300 Multiple Choices** | Multiple choices available | May have Location suggesting one choice |
| **304 Not Modified** | Validate cached representation | **Not** a redirect to a new URL |

**201 Created** can also include **Location**, but it identifies the primary newly created resource and **does not automatically trigger a redirect**. So never write logic like "whenever Location appears, always GET it", and do not treat all 3xx statuses as the same kind of redirect.

## 2. What Is the Base URI and Where Does It Come From?

To resolve a relative reference, two pieces of data are needed:

1. **Base URI** — the full URI serving as the foundation.
2. **Reference** — the URI reference value taken from Location.

In an HTTP redirect response, the base is the **target URI of the request that led to the response**. The client must know the full URL it sent, rather than only knowing a local request-target string like **/docs/http/intro**.

Example:

~~~text
Client just requested:
https://learn.example.com/docs/http/intro?lang=vi

Server returns:
Location: ../advanced

Client resolves:
https://learn.example.com/docs/advanced
~~~

The base URI consists of scheme, authority, path, and query. **Not every component is inherited**: how Location begins determines which components are replaced, preserved, or removed.

### Distinguishing the public URL from the upstream address

A system may be deployed as:

~~~text
Public URL:   https://api.example.com/v1/orders/42
Gateway ->:   http://orders-service:8080/orders/42
Response:     Location: /orders/43
~~~

An external Internet client will resolve:

~~~text
https://api.example.com/orders/43
~~~

**Not** http://orders-service:8080/orders/43. Even though the upstream URI has the path **/orders/42**, it is not the client's base. However, the Location above may **violate the contract** if the gateway only serves the API under **/v1/**. In that case, the server/proxy needs to return **Location: /v1/orders/43** or an appropriate reference.

### The base changes at every hop

~~~text
Request A: https://site.example.com/old
Response A: Location: /v2/page

Request B: https://site.example.com/v2/page
Response B: Location: next

Request C: https://site.example.com/v2/next
~~~

In **Response B**, the base for resolving **next** is the URI of **Request B**, not the /old URI of Request A. This is a common mistake when implementing a redirect client manually.

### The base is neither HTML `<base>` nor Content-Location

An HTML document can contain a **base** element used by browsers to resolve links within HTML. The **Content-Location** field can indicate a URI associated with the representation. **Do not use those two values to replace the request's target URI** when processing Location in an HTTP redirect response.

## 3. Types of Location: Just Looking at the First Character Reveals Major Differences

Suppose the original request is:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

These references produce **different URLs**:

| Location | Type | Target URL after resolution |
|---|---|---|
| **https://other.example.net/items/42** | Absolute URI | https://other.example.net/items/42 |
| **//cdn.example.net/files/42** | Network-path reference | https://cdn.example.net/files/42 |
| **/v2/orders/42** | Absolute-path reference | https://api.example.com/v2/orders/42 |
| **/orders/42** | Absolute-path reference | https://api.example.com/orders/42 |
| **43** | Relative-path reference | https://api.example.com/v1/orders/43 |
| **./43** | Relative-path reference | https://api.example.com/v1/orders/43 |
| **../43** | Relative-path reference | https://api.example.com/v1/43 |
| **?view=compact** | Query-only reference | https://api.example.com/v1/orders/42?view=compact |
| **#details** | Fragment-only reference | https://api.example.com/v1/orders/42?view=full#details |
| **/** | Root path | https://api.example.com/ |

The results are **URIs determined by syntactic resolution**. Whether the client actually sends the next HTTP request still depends on the status code, redirect policy, supported schemes, and other constraints.

### 3.1. Absolute URI

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.net/login
~~~

The reference supplies the **https** scheme, **accounts.example.net** authority, and **/login** path. The client does not combine it with the base hostname. If the hostname/port changes, this may be a **cross-origin** redirect and requires applying appropriate credentials/TLS policies.

### 3.2. Network-path reference: starts with //

~~~http
HTTP/1.1 302 Found
Location: //cdn.example.net/media/42
~~~

Two leading slashes mark a reference that **has an authority without specifying a scheme**. With an HTTPS base, the target URL is:

~~~text
https://cdn.example.net/media/42
~~~

If the base uses HTTP, the target URI will use **http** per resolution rules. **//cdn.example.net** is not a path with two slashes on the same hostname.

### 3.3. Absolute-path reference: starts with a single /

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
~~~

With base **https://learn.example.com/docs/old**, the target URL is **https://learn.example.com/guides/http**. A leading **/** starts the path from the **authority root**, not from the **/docs/** directory.

### 3.4. Relative-path reference: no leading slash

~~~http
HTTP/1.1 302 Found
Location: advanced
~~~

With base **https://learn.example.com/docs/intro**, the target is **https://learn.example.com/docs/advanced**. The final path segment **intro** is replaced, unless the base already ends with a slash.

### 3.5. Query-only reference: starts with ?

~~~http
HTTP/1.1 302 Found
Location: ?page=2
~~~

With base **https://api.example.com/books?tag=java&page=1**, the target is:

~~~text
https://api.example.com/books?page=2
~~~

The path is preserved, and **the new query replaces the old query**. Do not automatically merge **tag=java** just because the server did not mention it.

### 3.6. Fragment-only reference: starts with #

~~~http
HTTP/1.1 302 Found
Location: #examples
~~~

With base **https://learn.example.com/guide?lang=vi**, the resolved URI reference is:

~~~text
https://learn.example.com/guide?lang=vi#examples
~~~

Fragments are handled on the client and **are not automatically placed in the HTTP request target**. A redirect changing only the fragment may be handled by a user agent as fragment navigation without necessarily reloading the same resource; avoid creating unnecessary self-referential loops.

## 4. The RFC 3986 Resolution Algorithm: Understand Before Using Libraries

RFC 3986 (Section 5) describes how to transform a **URI reference** into a **target URI** given a base. It can be understood via the decision order below:

~~~text
Does Location have its own scheme?
  |
  +-- Yes -> use scheme/authority/path/query from Location,
  |          normalize path dot segments
  |
  +-- No -> Does Location have its own authority (starts with //)?
              |
              +-- Yes -> inherit base scheme,
              |          use Location's authority/path/query
              |
              +-- No -> Does Location have an empty path?
                          |
                          +-- Yes -> keep base path;
                          |          if Location has query, replace query,
                          |          otherwise keep base query
                          |
                          +-- No -> Does path start with /?
                                      |
                                      +-- Yes -> use path from root then
                                      |          remove dot segments
                                      |
                                      +-- No -> merge relative path with
                                                base path, then remove dot segments
~~~

Finally, the **fragment is taken from the reference if present** per URI resolution. Specifically for HTTP 3xx redirects, there is also a **fragment inheritance rule** when Location contains no fragment; this lesson covers it separately in a later section.

### 4.1. With a scheme: does not inherit the base host

~~~text
Base:     https://api.example.com/v1/items/42
Location: http://legacy.example.net/a
Resolved: http://legacy.example.net/a
~~~

Do not automatically change **http** to **https** just because the base is HTTPS. If the target is a disallowed downgrade, the client can **reject the redirect**; that is a **policy decision**, not URI resolution.

### 4.2. With an authority, no scheme: inherits only the scheme

~~~text
Base:     https://api.example.com/v1/items/42
Location: //media.example.net:8443/files/42
Resolved: https://media.example.net:8443/files/42
~~~

Hostname, port, and path of the target URI come from Location, not the base. Changing the effective port from 443 to 8443 changes the origin.

### 4.3. Empty path: pay attention to presence/absence of query

~~~text
Base:      https://example.com/docs/intro?lang=vi
Location:  ?lang=en
Resolved:  https://example.com/docs/intro?lang=en
~~~

There is no new path, so **/docs/intro** is kept. Because the reference has query **lang=en**, it replaces query **lang=vi**.

If Location is only **#chapter**, query **lang=vi** remains intact because the reference provides no new query.

### 4.4. Path starting with /: discards old directories

~~~text
Base:      https://example.com/docs/http/intro
Location:  /guides/new
Resolved:  https://example.com/guides/new
~~~

The new path starts at the root of the authority, without prepending **/docs/http/**.

### 4.5. Relative path: merge then process dot segments

~~~text
Base:      https://example.com/docs/http/intro
Location:  ../advanced
Merged:    /docs/http/../advanced
Resolved:  https://example.com/docs/advanced
~~~

Both the **merge step** and the **dot-segment removal step** matter. Do not use simple string concatenation between the base URL and Location.

## 5. Trailing Slash: A Single Character Can Change the Entire Target URL

Compare two base URIs:

~~~text
Base A: https://example.com/manual
Base B: https://example.com/manual/
~~~

With the same **Location: next.html**:

~~~text
Base A + next.html -> https://example.com/next.html
Base B + next.html -> https://example.com/manual/next.html
~~~

In Base A, **manual** is the final segment and gets replaced. In Base B, **manual/** indicates a path structure ending with a separator, so the relative path is appended after it.

This is a rule of **URI reference resolution**, **not** guessing which URL corresponds to an actual directory on the server's disk.

### 5.1. Practice table with path forms

| Base URI | Location | Target URL |
|---|---|---|
| https://x.example/a/b | **c** | https://x.example/a/c |
| https://x.example/a/b/ | **c** | https://x.example/a/b/c |
| https://x.example/a/b | **./c** | https://x.example/a/c |
| https://x.example/a/b/ | **./c** | https://x.example/a/b/c |
| https://x.example/a/b | **../c** | https://x.example/c |
| https://x.example/a/b/ | **../c** | https://x.example/a/c |
| https://x.example/a/b | **.** | https://x.example/a/ |
| https://x.example/a/b/ | **.** | https://x.example/a/b/ |
| https://x.example/a/b | **/c** | https://x.example/c |
| https://x.example/a/b/ | **/c** | https://x.example/c |

**A leading slash in Location eliminates dependence on the base path**; conversely, a trailing slash in the base is crucial for references not starting with a slash.

### 5.2. Empty base path case

~~~text
Base:      https://example.com
Location:  login
Resolved:  https://example.com/login
~~~

If the base has an authority but an empty path, RFC 3986's merge algorithm produces a path starting with **/** for an appropriate relative reference.

This does **not** mean any empty path or trailing slash can be arbitrarily stripped when signing URIs or doing byte comparisons.

### 5.3. Do not automatically normalize trailing slashes before resolving

Suppose a system has:

~~~text
https://example.com/api/v1
https://example.com/api/v1/
~~~

The client uses **Location: orders/42**. If a "normalize URL" helper automatically adds a slash before resolving, the result can change from **/api/orders/42** to **/api/v1/orders/42**.

That is a major bug when building an HTTP client with a configurable base URL or handling redirects behind a gateway. If an application intends to use a URL as a base directory, it must **design and explicitly specify the trailing slash** rather than altering every URL regardless of context.

## 6. Dot Segments, Path Normalization, and Segment Boundaries

Two special path segments:

- **.** represents the current position in resolution.
- **..** represents moving up one logical level in the path structure.

Example:

~~~text
Base:      https://example.com/a/b/c
Location:  ../d
Merged:    /a/b/../d
Resolved:  https://example.com/a/d
~~~

### 6.1. Remove dot segments algorithmically, not via arbitrary replace

| Path after merge or reference path | Path after dot-segment removal |
|---|---|
| **/a/./b** | **/a/b** |
| **/a/b/../c** | **/a/c** |
| **/a/b/..** | **/a/** |
| **/a/b/.** | **/a/b/** |
| **/a/b/../../c** | **/c** |

Never write an algorithm like "delete every dot and every double-dot sequence", because:

~~~text
/docs/v1.2/guide.md
~~~

contains no standalone **.** or **..** dot segments. **v1.2** and **guide.md** are normal path segments.

### 6.2. Relative references with dots require watching trailing slashes

~~~text
Base:      https://example.com/a/b/c
Location:  ..
Resolved:  https://example.com/a/

Base:      https://example.com/a/b/c/
Location:  ..
Resolved:  https://example.com/a/b/
~~~

The trailing slash in the target URL in these cases is part of the resolution result and should not be stripped automatically.

### 6.3. An encoded slash is not the same as a structural slash

Compare:

~~~text
Location: /files/a%2Fb
Location: /files/a/b
~~~

The sequence **%2F** represents the byte of a **/** character in percent-encoded form. You cannot assume replacing it with a raw slash preserves the same path structure. Routers, proxies, or frameworks may treat an encoded slash as data, decode it at another layer, or reject it.

### 6.4. Encoded dot segments and multiple decoding

~~~text
/public/../admin
/public/%2E%2E/admin
/public/%252E%252E/admin
~~~

These three raw paths may be handled differently by different layers depending on parsers/normalizers and decoding policies. This is one reason not to write a validator that checks a raw **/public/** prefix while letting another layer resolve/normalize inconsistently.

For automatic redirects from external URLs, you must inspect the **actual target URI** after valid parsing and normalization steps; do not decode repeatedly in a loop to "make the string look clean".

### 6.5. Consecutive slashes

~~~text
/a//b
/a/b
~~~

are different raw paths. Do not automatically collapse **//** inside a path as if they were the same resource. Notably, **Location: //host.example/a** is a **network-path reference with an authority**, completely different from **Location: /a//b**.

## 7. Query-Only Location, Empty ? Sign, and Encoded Data

The query part is not "inherited parameter by parameter". Resolution operates on the **entire query component**, with no default key/value merge algorithm.

### 7.1. New query replaces old query

~~~text
Base:      https://api.example.com/search?q=java&page=1
Location:  ?page=2
Resolved:  https://api.example.com/search?page=2
~~~

**q=java** is absent from the target URL. If the application wants to keep the filter, the server needs to return a reference containing the full desired query:

~~~http
HTTP/1.1 302 Found
Location: ?q=java&page=2
~~~

### 7.2. A trailing ? can represent an empty query

~~~text
Base:      https://example.com/search?q=java
Location:  ?
Resolved:  https://example.com/search?
~~~

The **?** reference has an **empty but present** query; the old query is gone. The URI string **/search?** may differ from **/search** at the representation, signature, or application-policy level even if many servers treat them similarly.

### 7.3. An = or & character can be data

~~~text
Location: ?q=C%23
Location: ?q=a%26b
Location: ?q=C%2B%2B
~~~

In APIs using form-style query parsing, these values can be interpreted respectively as **C#**, **a&b**, **C++**. If a server generates **?q=a&b** when intending a single value **a&b**, the parser can split it into two pairs because of the raw **&**.

**URI resolution is not responsible for decoding queries or understanding key=value.** It preserves the URI reference structure. Percent-decoding/form-decoding and parameter interpretation happen subsequently according to the application's contract.

### 7.4. Plus signs and spaces

~~~text
?q=java%20http
?q=java+http
~~~

These are two different raw queries. In **application/x-www-form-urlencoded**, **+** commonly represents a space; in URIs generally, the plus sign is a character with context-dependent semantics. Redirect clients should not automatically convert **%20** to **+** in signed Locations or where raw URIs must be preserved.

### 7.5. Repeated parameters are not automatically merged

~~~text
Base:      https://example.com/filter?tag=java&tag=http
Location:  ?tag=network
Resolved:  https://example.com/filter?tag=network
~~~

The two old **tag** parameters were replaced by the **new query**, not appended to become three tags. If list merging is needed, that is the job of server-side business logic before generating Location.

### 7.6. A relative Location can preserve the old query

~~~text
Base:      https://example.com/filter?tag=java
Location:  #results
Resolved:  https://example.com/filter?tag=java#results
~~~

Because Location provides neither a new query nor a new path, the old query is preserved during resolution. **Do not interpret every Location as always wiping out the query**; behavior depends on the reference type.

## 8. Location Fragments and Special Rules for HTTP 3xx Redirects

The fragment is the part after the **#** character, often used to indicate a client-side position or navigation state:

~~~text
https://docs.example.com/old#install
                            ^^^^^^^ fragment
~~~

**Fragments are not included in the HTTP request target.** The client sends:

~~~http
GET /old HTTP/1.1
Host: docs.example.com
~~~

The server does not know the user is at **#install** from this HTTP request alone.

### 8.1. Location without a fragment: inherits the old fragment

Suppose the user opens:

~~~text
https://docs.example.com/old#install
~~~

The server returns:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Content-Length: 0
~~~

According to HTTP redirect rules, if Location **has no fragment component**, the user agent handles the redirect as if Location **inherited the fragment** of the URI reference used to construct the request target, if any.

~~~text
Target URL on client: https://docs.example.com/new#install
Next HTTP request:    GET /new
~~~

Fragment inheritance is client behavior, not the server reading **#install**.

### 8.2. Location with a new fragment: replaces the old fragment

~~~http
HTTP/1.1 302 Found
Location: /new#examples
~~~

With original URL **/old#install**, the target URL is **/new#examples**. The fragment was explicitly specified in Location, so the old fragment is not inherited.

### 8.3. Location with a trailing #: explicit empty fragment

~~~text
Location: /new            -> no fragment; can inherit #install
Location: /new#           -> has empty fragment; does not inherit #install
Location: /new#examples   -> has fragment "examples"
~~~

Distinguishing an **absent fragment** from a **present empty fragment** is important when the server wants to reset the navigation position.

### 8.4. Query-only Location and old fragment

If the URL used for navigation is **https://example.com/search?q=java#result** and the server returns **Location: ?q=http**, then:

1. URI resolution replaces the query with **q=http**, keeping the path **/search**.
2. Because Location has no fragment, the redirect rule inherits **#result**.

Final navigation URL on the client:

~~~text
https://example.com/search?q=http#result
~~~

In the subsequent HTTP request, the client sends only the path/query, not **#result**.

### 8.5. Fragment inheritance can occur even across origins

Suppose:

~~~text
Initial URL: https://docs.example.com/old#section
Location:    https://other.example.net/new
~~~

Location has no fragment, so the user agent can go to:

~~~text
https://other.example.net/new#section
~~~

This is why **fragments should not hold secrets** under the assumption that the initial server never receives them. JavaScript on the target page can read the fragment at the new origin according to browser rules.

### 8.6. Avoid confusing fragments with paths and response statuses

If **/new#missing** points to no HTML element, the server can still return **200 OK** for **/new**. Locating the fragment happens client-side and does not generate a separate **404** status for a nonexistent HTML element.

## 9. A Correct Target URL Is Not Enough: Redirect Status Decides the New Method

A relative Location needs URI resolution, but **the new request also depends on the status**.

| Status | Meaning | Behavior when redirecting from POST |
|---|---|---|
| **301 Moved Permanently** | Permanent redirect | User agent may convert **POST → GET** for historical compatibility |
| **302 Found** | Temporary redirect | User agent may convert **POST → GET** for historical compatibility |
| **303 See Other** | See another resource to get the result | Usually produces **GET**, or HEAD when appropriate |
| **307 Temporary Redirect** | Temporary redirect, no method change | **Keeps POST** if client follows |
| **308 Permanent Redirect** | Permanent redirect, no method change | **Keeps POST** if client follows |

These behaviors apply when the client **agrees to follow the redirect**; the client may stop due to safety policies, hop limits, body types, or stream replay issues.

### 9.1. POST → 303 → GET with a relative Location

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42","quantity":1}
~~~

The server returns:

~~~http
HTTP/1.1 303 See Other
Location: orders/123/receipt
Content-Length: 0
~~~

Base target URI:

~~~text
https://shop.example.com/checkout
~~~

Client resolves Location:

~~~text
https://shop.example.com/orders/123/receipt
~~~

When following 303, the client can send:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

This is the **Post/Redirect/Get** pattern. There is no rule that the response after GET must be **200**: the target can return 2xx, 3xx, 4xx, or 5xx depending on the resource and system state.

### 9.2. PUT/POST via 307 or 308

~~~http
PUT /uploads/42 HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/uploads/42
Content-Length: 0
~~~

If following the redirect, the client must keep **PUT** when making the new request to **/storage/uploads/42**. However, if the body is a one-shot unreadable stream, the client may **not automatically replay**. Preserving the method **does not guarantee** that a write operation is safe to send twice.

For payments, order creation, or non-idempotent operations, the API may require an idempotency key or duplicate-request prevention.

### 9.3. Do not automatically issue GET upon reading Location

If you receive **308 Location: /new-endpoint** after a PUT, automatically issuing **GET /new-endpoint** violates 308's method-preservation semantics. If you receive 201 Location, that is **not a redirect**. Always evaluate **status + Location + original method + client policy** together.

## 10. Redirect Chains: Use the Current Hop's URI, Not the First URL

A real-world chain can look like:

~~~text
1. GET https://api.example.com/v1/legacy
    |
    | 301 Location: /v2/catalog/
    v
2. GET https://api.example.com/v2/catalog/
    |
    | 302 Location: item/42?view=summary
    v
3. GET https://api.example.com/v2/catalog/item/42?view=summary
    |
    | 307 Location: //cdn.example.net/items/42
    v
4. GET https://cdn.example.net/items/42
    |
    | 200 OK
    v
Final response
~~~

Step-by-step resolution:

| Hop | Base used for resolution | Location | Next URI |
|---|---|---|---|
| 1 | https://api.example.com/v1/legacy | **/v2/catalog/** | https://api.example.com/v2/catalog/ |
| 2 | https://api.example.com/v2/catalog/ | **item/42?view=summary** | https://api.example.com/v2/catalog/item/42?view=summary |
| 3 | https://api.example.com/v2/catalog/item/42?view=summary | **//cdn.example.net/items/42** | https://cdn.example.net/items/42 |

If you used hop 1's URI to resolve **item/42**, you would compute the wrong path. If you used hop 2's authority to resolve hop 3's reference, you would miss that the redirect **changed the hostname to cdn.example.net**.

### Redirect limits and loops

Example errors:

~~~text
/a  --302 Location: /b--> /b
/b  --302 Location: /a--> /a
~~~

Or:

~~~text
/docs/ --301 Location: /docs--> /docs
/docs  --301 Location: /docs/--> /docs/
~~~

Each individual reference can resolve validly, yet the chain forms a **loop**. Clients need to limit the number of redirects, total duration, check visited URLs, and enforce request replay policies.

**Not every chain returning to the same path is a loop:** if the method or query changes intentionally, it must be evaluated by request semantics. Still, a safe HTTP client must prevent infinite following.

### Encountering an invalid or missing Location

If a redirect-type response **has no valid Location**, the client cannot guess the target from the status code. A library might return the 3xx response to the application, raise an error, or not follow the redirect; check the specific policy/version rather than assuming a new request always occurs.

## 11. Cross-Origin, Scheme, and Port: Location Can Change the Connection

The **origin** of an HTTP(S) URL is evaluated by the tuple:

~~~text
(scheme, hostname, effective port)
~~~

Path and query do not determine origin. Different types of Location can keep or change this triple:

| Base | Location | Target origin |
|---|---|---|
| https://api.example.com/a | **/b** | (https, api.example.com, 443) |
| https://api.example.com/a | **../b** | (https, api.example.com, 443) |
| https://api.example.com/a | **//api.example.com:8443/b** | (https, api.example.com, 8443) |
| https://api.example.com/a | **//login.example.com/b** | (https, login.example.com, 443) |
| https://api.example.com/a | **http://api.example.com/b** | (http, api.example.com, 80) |

### 11.1. A network-path reference can change origin without stating a scheme

~~~http
Location: //login.example.com/session
~~~

Because of the leading **//**, the reference provides a new authority. With an HTTPS base, the target is **https://login.example.com/session**, not a relative path **/login.example.com/session** on the old hostname.

### 11.2. HTTP → HTTPS and HTTPS → HTTP

~~~text
Location: https://api.example.com/new   (from HTTP request)
Location: http://api.example.com/new    (from HTTPS request)
~~~

URI resolution accepts the reference's explicit scheme; **that does not mean the client must follow it**. Redirecting to HTTP from an HTTPS page poses a **downgrade** risk. Java and browsers have different policies on rejecting or upgrading connections per HSTS, Fetch, and client settings.

### 11.3. Authorization, Cookie, and credentials

If the first request has:

~~~http
Authorization: Bearer <token>
Cookie: session=<value>
~~~

then redirecting to a different hostname **does not mean** those credentials are allowed to be forwarded. Browsers decide cookies according to Domain/Path/Secure/SameSite and corresponding policies. HTTP clients must not copy Authorization or API keys to unauthorized origins.

An unsafe custom redirect implementation:

~~~text
for each Location:
    next = resolve(current, Location)
    send(next, allPreviousHeaders, allPreviousBody)
~~~

This design ignores origin changes, authentication state, new methods, body replay, and SSRF risks. Use an HTTP client with proper policies or implement explicit checks at every step.

### 11.4. CORS in the browser

JavaScript calling a cross-origin API is also subject to **Fetch redirect mode** and **CORS**. A valid HTTP Location does not guarantee JavaScript is permitted to read the post-redirect response. CORS errors can appear at the new hop or during preflight; cross-check the public origin, response headers, and browser policies.

## 12. Reverse Proxies: Why Relative Locations Can Still Be Wrong

Suppose the public API is:

~~~text
https://api.example.com/v1/orders/42
~~~

The gateway forwards upstream:

~~~text
http://orders-service:8080/orders/42
~~~

The Java application produces:

~~~http
HTTP/1.1 302 Found
Location: /orders/43
~~~

The public client resolves to:

~~~text
https://api.example.com/orders/43
~~~

This URL is on the **public hostname**, but may have the **wrong public path** because **/v1/** is missing. A relative Location does not automatically restore a prefix stripped by the gateway.

### 12.1. Fixing according to the contract

If the gateway only serves routes under **/v1**, an appropriate Location could be:

~~~http
Location: /v1/orders/43
~~~

Or the application/proxy reconstructs the exact target URL using a configured and validated **public base URL**:

~~~text
https://api.example.com/v1/orders/43
~~~

Do not return:

~~~http
Location: http://orders-service:8080/orders/43
~~~

to browsers on the Internet. The internal host may not be resolvable by external DNS, may be unreachable, and exposes deployment details.

### 12.2. Forwarded metadata and trust boundaries

A reverse proxy can pass:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Applications/frameworks can use metadata from a **trusted proxy** to reconstruct the public scheme/authority/prefix. However, **X-Forwarded-Prefix** is not handled identically by all frameworks, and client-sent forwarded headers can be spoofed if the proxy does not filter or overwrite them.

**Never treat an arbitrary Host, Forwarded, or X-Forwarded-Host header as an absolute source of truth** for building password-reset or callback links. Sensitive links typically require a configured public base URL or a hostname allowlist.

### 12.3. Redirect loop due to differing internal and external schemes

~~~text
Browser: HTTPS /account
       |
       v
Gateway terminates TLS, calls backend over HTTP
       |
       v
Backend sees HTTP -> Location: https://api.example.com/account
       |
       v
Browser calls HTTPS again -> gateway uses HTTP again -> ...
~~~

This loop occurs even when Location is **syntactically valid**. You need to distinguish the **public scheme** from the **upstream leg scheme**, designate the layer responsible for HTTP→HTTPS upgrades, and use trusted forwarded metadata.

## 13. Caching Redirect Responses and Relative Locations

HTTP caches can store **the redirect response itself**, not just the final representation.

~~~text
GET /old
   |
   | 301 Location: /new
   | Cache-Control: max-age=3600
   v
GET /new
   |
   | 200 OK + body
   v
Display content
~~~

The **301 response for /old** and the **200 response for /new** are **two distinct responses** with separate target URIs, headers, and caching policies.

### 13.1. Cached redirects still need the right base URI

Suppose a cache stores:

~~~http
HTTP/1.1 301 Moved Permanently
Location: ../guide
Cache-Control: max-age=300
~~~

for target:

~~~text
https://example.com/docs/http/old
~~~

When the response is validly reused, the client still must resolve **../guide** against the satisfied target URI, leading to:

~~~text
https://example.com/docs/guide
~~~

The cache cannot simply treat raw Location **../guide** as an absolute URL. **The 3xx response and its target URI** together form the resolution context.

### 13.2. 301/308 and 302/307 differ in caching behavior

301/308 codes are cacheable under HTTP semantics, including with heuristic freshness under suitable conditions. 302/307 can be cached when freshness metadata and applicable conditions permit.

**Not every permanent redirect is cached forever**, nor is every temporary redirect uncacheable. When seeing an old Location after fixing the server, check browser/proxy/CDN caches, **Cache-Control**, **Expires**, and the system's invalidation mechanism.

### 13.3. Queries affect the cache key

~~~text
https://example.com/docs?lang=vi
https://example.com/docs?lang=en
~~~

These are two different target URIs. The server can return Location **/vi/docs** and **/en/docs** respectively. A cache must not drop the query if doing so would conflate distinct responses.

The **Vary** header can also participate in response selection based on request headers, such as the server selecting Location by **Accept-Language**. Check query, method, cache directives, and Vary—not just the path.

### 13.4. Fragments are not part of the HTTP cache key

If two navigations differ only in **#intro** and **#advanced**, they can share the HTTP response for the same target URI because fragments are not sent. When Location specifies no fragment, the user agent applies **fragment inheritance separately** in each navigation.

## 14. Location in 201 Created and Content-Location Are Not Redirect URIs

The Location field can also appear in responses outside the 3xx group.

### 14.1. 201 Created uses Location to point to the new resource

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42"}
~~~

The server can return:

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"created"}
~~~

Here **/orders/123** is a URI reference identifying the **primary newly created resource** under 201 semantics. The client can resolve it using the request's target URI, but **201 does not ask the client to automatically GET the new URL**.

### 14.2. Comparing the same Location with different statuses

| Response | Meaning |
|---|---|
| **201 Created + Location: /orders/123** | A resource was created; Location points to the primary newly created resource |
| **303 See Other + Location: /orders/123** | Can perform a retrieval request to another URI to view the result |
| **307 Temporary Redirect + Location: /orders/123** | Temporarily redirects the request; preserves method when followed |

Therefore, **you cannot decide the new method from the Location string alone**.

### 14.3. Content-Location serves a different purpose

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /orders/123?view=summary

{"id":123,"status":"created"}
~~~

**Content-Location** associates a URI with the **representation enclosed in the response** per HTTP rules. It is **not a redirect directive** and should not be fed through a redirect engine merely because it looks like a URI reference.

### 14.4. 304 Not Modified does not use Location to go to another URL

~~~http
GET /docs/guide HTTP/1.1
Host: example.com
If-None-Match: "guide-v3"
~~~

Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v3"
Cache-Control: max-age=60
~~~

The client/cache uses this information to update or reuse a stored representation per HTTP conditions. It does **not** mean "the next request is GET to Location", even though 304 is in the 3xx range.

## 15. Security When a URI Reference Can Change the Target

### 15.1. A seemingly relative Location can still change the hostname

~~~http
Location: //untrusted.example.net/login
~~~

If you only check that Location **does not start with https://**, the system can miss network-path references. After resolution, the target still has a **different hostname** and may be cross-origin.

**Always parse + resolve before applying security policies**, rather than relying on an intuitive check of the leading slash.

### 15.2. Open redirect in the next parameter

An application may receive:

~~~text
/login?next=/dashboard
~~~

and redirect after login. If **next** is accepted from user input without validation, a value like **//other.example.net/** can escape the origin.

Prevention steps:

1. Decide whether the app only allows **relative paths on the same origin** or also permits external hosts.
2. Parse and resolve `next` against a **trusted base URI**.
3. Check the normalized scheme, hostname, effective port, and path against policy.
4. Do not use string matching like **contains("trusted.example")** to validate the hostname.
5. Only emit Location when the target is genuinely permitted; do not merely encode the parameter and assume it is safe.

### 15.3. Userinfo can fool hostname checks

~~~text
https://trusted.example@other.example/path
~~~

This URI has **userinfo** before the `@` sign; the actual host is **other.example**. Checks like **startsWith("https://trusted.example")** can mistakenly allow it.

### 15.4. SSRF via redirect chains

A backend fetches a user-submitted URL itself:

~~~text
GET https://public.example.net/feed
  |
  | 302 Location: http://internal-service.local/admin
  v
GET http://internal-service.local/admin
~~~

If the HTTP client follows Location automatically without re-validating the target, it can access private network resources outside policy (**SSRF**). You must validate **every hop**, including scheme, host, port, and the **actual connection IP address** per network policy; limit redirects, timeouts, and handle DNS changes appropriately.

### 15.5. Do not forward credentials across origins arbitrarily

If the original request has Authorization or API keys, the client must not copy all headers to the post-Location URI without checking the origin. HTTP libraries have different policies on keeping/dropping credentials; when writing manual redirect code, this is a mandatory check.

### 15.6. Percent-encoding does not create a trust boundary

~~~text
Location: /files/a%2Fb
Location: /files/a/b
Location: /files/a%252Fb
~~~

These URIs can be parsed differently by backends/routers. Do not decode the full URL multiple times before checking routes or access permissions. When proxies, gateways, and backends disagree on decoding/normalization, a path that looks safe at one layer can be treated as a different resource by another.

### 15.7. Sensitive URIs and data in fragments

A fragment can be inherited across a redirect to another origin if Location does not specify a fragment. Although fragments are not sent in the HTTP request target, JavaScript on the target page can read the fragment. Do not use fragments to hold secrets just because "the initial server doesn't see it".

### 15.8. Choose a safe scheme policy

Do not allow automatically following arbitrary schemes just because the string parses as a URI reference:

~~~text
Location: file:///...
Location: data:...
Location: javascript:...
~~~

An HTTP client fetching resources should normally only allow **http/https** schemes within permitted scope. Browsers and client libraries may reject other schemes, but a secure design requires an explicit policy.

## 16. Java: java.net.URI.resolve() and Reading Location

Java has two common APIs:

- **java.net.URI** handles URI/URI-reference syntax, including resolve and normalize.
- **java.net.http.HttpClient** sends requests and can follow redirects according to policy.

These are **two distinct responsibilities**. A URI reference may resolve validly while the client is still forbidden from sending an HTTP request to the target.

### 16.1. Resolving path-absolute and path-relative references

~~~java
import java.net.URI;

public class ResolveLocationDemo {
    public static void main(String[] args) {
        URI requestUri = URI.create(
            "https://api.example.com/v1/orders/42?view=full"
        );

        System.out.println(requestUri.resolve("/v2/orders/42"));
        // https://api.example.com/v2/orders/42

        System.out.println(requestUri.resolve("43"));
        // https://api.example.com/v1/orders/43

        System.out.println(requestUri.resolve("./43"));
        // https://api.example.com/v1/orders/43

        System.out.println(requestUri.resolve("../43"));
        // https://api.example.com/v1/43

        System.out.println(
            requestUri.resolve("//cdn.example.net/items/42")
        );
        // https://cdn.example.net/items/42
    }
}
~~~

These operations are **in-memory processing**, making no network calls. They show why you must not concatenate **base.toString() + location**.

### 16.2. Why distinguish raw path, query, and fragment?

~~~java
import java.net.URI;

public class UriComponentsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://example.com/docs/a%2Fb?q=C%23#section"
        );

        System.out.println(uri.getRawPath());
        // /docs/a%2Fb

        System.out.println(uri.getPath());
        // /docs/a/b

        System.out.println(uri.getRawQuery());
        // q=C%23

        System.out.println(uri.getRawFragment());
        // section
    }
}
~~~

**getRawPath()** preserves percent escapes, whereas **getPath()** returns the decoded path per the Java API. Do not use the decoded path to determine raw segment boundaries when proxies or routers need to distinguish **%2F** from a raw slash.

### 16.3. Trailing slash in URI.resolve()

~~~java
import java.net.URI;

public class TrailingSlashDemo {
    public static void main(String[] args) {
        URI baseA = URI.create("https://example.com/manual");
        URI baseB = URI.create("https://example.com/manual/");

        System.out.println(baseA.resolve("next.html"));
        // https://example.com/next.html

        System.out.println(baseB.resolve("next.html"));
        // https://example.com/manual/next.html
    }
}
~~~

Use this example to decide right from the design phase whether a configured base URL acts as a *URI directory* or a terminal resource.

### 16.4. Query-only and fragment-only are edge cases to test

According to RFC 3986:

~~~text
Base:      https://example.com/search?q=java
Location:  ?q=http
Expected:  https://example.com/search?q=http

Base:      https://example.com/search?q=java
Location:  #results
Expected:  https://example.com/search?q=java#results
~~~

URI/URL libraries can differ on some edge cases of URI resolution. When building a redirect engine serving diverse clients, test **query-only, fragment-only, empty query, trailing slash, and escaped characters** on your specific runtime version against RFC rules and target user-agent behavior.

In particular, the **HTTP 3xx fragment inheritance** rule is a separate step in redirect semantics; do not confuse it with a plain URI.resolve() call.

### 16.5. HttpClient without automatic redirect following

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        URI target = URI.create(
            "https://docs.example.com/old"
        );

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());

        response.headers()
            .firstValue("Location")
            .ifPresent(value -> {
                URI next = response.uri().resolve(value);
                System.out.println("Location: " + value);
                System.out.println("Resolved: " + next);
            });
    }
}
~~~

This code **sends a real request if executed**; the hostname in the example is illustrative and is not guaranteed to exist or return a redirect. Configuring **Redirect.NEVER** allows the code to inspect the first response's status/Location instead of following Location automatically.

**Note:** Printing the resolved URI **does not verify that the URL is safe**. Do not call the new URI before applying appropriate scheme/host/port/redirect policies. When Location is missing, there is no target URI to guess.

### 16.6. Allowing HttpClient to follow redirects under control

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class FollowRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old")
            )
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println(response.statusCode());
        System.out.println(response.uri());
        response.previousResponse().ifPresent(previous ->
            System.out.println(
                "Previous status: " + previous.statusCode()
            )
        );
    }
}
~~~

Java HttpClient policies:

| Mode | Meaning |
|---|---|
| **Redirect.NEVER** | Do not follow redirects automatically |
| **Redirect.NORMAL** | Follow permitted redirects, but do not switch from HTTPS to HTTP automatically |
| **Redirect.ALWAYS** | Allows a broader policy, still subject to client/protocol rules |

**response.uri()** indicates the URI associated with the received response; when the client followed redirects, it can be the final URL. **previousResponse()** helps trace the prior response if a redirect was followed.

Do not assume **ALWAYS** is safe for a backend fetching arbitrary URLs, and do not assume the library can replay every POST body stream. For requests carrying credentials, uploads, or write operations, study your specific client version's behavior and test it.

### 16.7. Java URI does not replace redirect policy

~~~java
URI current = URI.create(
    "https://api.example.com/v1/orders/42"
);
URI reference = URI.create("//untrusted.example.net/admin");
URI next = current.resolve(reference);
~~~

**next** resolves to **https://untrusted.example.net/admin**. This is a syntactically valid result, yet it may be **disallowed** under the application's security policy. URI.resolve does not check open redirects, SSRF, certificate pinning, Authorization, or CORS.

## 17. JavaScript: new URL(location, base) in the Web Environment

Browsers provide the **WHATWG URL API**, allowing relative parsing/resolution against a base URL:

~~~javascript
const base = "https://api.example.com/v1/orders/42?view=full";

console.log(new URL("43", base).href);
// https://api.example.com/v1/orders/43

console.log(new URL("../43", base).href);
// https://api.example.com/v1/43

console.log(new URL("/v2/orders/42", base).href);
// https://api.example.com/v2/orders/42

console.log(new URL("?view=compact", base).href);
// https://api.example.com/v1/orders/42?view=compact

console.log(new URL("#details", base).href);
// https://api.example.com/v1/orders/42?view=full#details

console.log(new URL("//cdn.example.net/files", base).href);
// https://cdn.example.net/files
~~~

**new URL(relative, base)** handles trailing slashes, query-only references, and network-path references according to web platform URL rules. Do not replace it with concatenation:

~~~javascript
// Wrong mindset:
const wrong = base + "../43";
~~~

### 17.1. Distinguishing resolution and fetch() redirects

~~~javascript
const response = await fetch(
  "https://api.example.com/v1/orders/42",
  { redirect: "follow" }
);

console.log(response.url);
console.log(response.redirected);
~~~

**fetch()** has its own redirect handling policy. **response.url** reports the URL associated with the final response if the request completes successfully per policy; **response.redirected** indicates whether the response arrived via a followed redirect. In browsers, Fetch and CORS can restrict the request or the ability to read the response.

### 17.2. redirect: "manual" does not guarantee reading Location

~~~javascript
const response = await fetch(
  "https://api.example.com/v1/orders/42",
  { redirect: "manual" }
);
~~~

In a browser, a manual redirect can be represented as an **opaqueredirect**; JavaScript code **cannot assume it can read Location** to handle it manually. This differs from a backend using Java HttpClient with Redirect.NEVER and reading response headers directly.

### 17.3. Do not rely on response.redirected as an initial security check

When fetch has automatically followed a redirect and **response.redirected** is true, the request to the new target may **already have been sent**. If the requirement is to prevent credentials/data from being sent to an unauthorized origin, you must use redirect policies and controls **before the request leaves the client**, not just check after receiving the final response.

## 18. Spring MVC: Generating Relative Location Intentionally

On the Java/Spring server side, **ResponseEntity** can set the status and Location explicitly.

### 18.1. Returning Location as an absolute path from the root

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GuideRedirectController {
    @GetMapping("/old-guide")
    public ResponseEntity<Void> oldGuide() {
        return ResponseEntity
            .status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/guides/http"))
            .build();
    }
}
~~~

When a public client calls **https://docs.example.com/old-guide**, the 301 Location **/guides/http** resolves to **https://docs.example.com/guides/http**.

### 18.2. Returning Location as a relative path

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RelativeGuideController {
    @GetMapping("/docs/http/intro")
    public ResponseEntity<Void> advanced() {
        return ResponseEntity
            .status(HttpStatus.FOUND)
            .location(URI.create("../advanced"))
            .build();
    }
}
~~~

If the client calls **https://docs.example.com/docs/http/intro**, the target URL is **https://docs.example.com/docs/advanced**. If the public path differs due to proxy rewriting, the result must also be calculated against the **public request target**, not the controller's internal route.

### 18.3. POST → 303 See Other

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Illustrative: assume business logic succeeded in creating order #123.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/orders/123/receipt"))
            .build();
    }
}
~~~

This is merely illustrative code for **generating a redirect**, excluding validation, authorization, or real transaction handling. A client following 303 can use GET to view the receipt; it does **not** preserve POST like 307/308.

### 18.4. If an absolute URL is needed

For a callback URL or email link requiring a fixed public hostname:

~~~java
import java.net.URI;

URI publicBase = URI.create(
    "https://api.example.com/v1/"
);
URI publicOrder = publicBase.resolve("orders/123");

System.out.println(publicOrder);
// https://api.example.com/v1/orders/123
~~~

**Do not generate an absolute Location using an internal hostname/port** or an unverified Host/X-Forwarded-Host value. When an app serves multiple public domains, select the base URL by contract/allowlist rather than inferring from the backend server.

### 18.5. Do not re-encode a URI that already contains percent escapes

~~~text
Location: /docs/c%C3%A0-ph%C3%AA
~~~

If code has already produced a valid raw URI, but passes it into an encoder expecting an unencoded path value, the **%** sign can turn into **%25**. The new redirect then points to a different path. Be explicit about whether a builder API expects a **raw value** or an **already encoded URI reference**.

## 19. Observing Location and Target URLs with curl

### 19.1. View the first redirect without following it

~~~bash
curl -v 'https://example.com/old'
~~~

When the server returns 3xx, verbose output can show the status and Location. This is a good way to see the **original raw Location value** before the client follows the redirect. Illustrative URLs are not guaranteed to actually return 3xx; run against an API/test server you manage.

### 19.2. Follow redirects and observe each hop

~~~bash
curl -L -v --max-redirs 5 'https://example.com/old'
~~~

| Option | Meaning |
|---|---|
| **-L**, **--location** | Follow Location when curl permits |
| **-v**, **--verbose** | Display connection info, requests, and responses |
| **--max-redirs 5** | Limit number of redirects followed |
| **-I** | Usually sends HEAD to fetch headers, different from GET |
| **-i** | Include response headers in output |

**Do not use -I as the sole evidence** for GET/POST redirects. HEAD can be handled differently by the server. With PowerShell, you can call **curl.exe** to avoid confusion with another command/alias of the same name.

### 19.3. Be careful when testing POST

~~~bash
curl -v -H 'Content-Type: application/json' \
  --data '{"sku":"BK-42"}' \
  'https://example.com/checkout'
~~~

Adding **-L** can make curl follow redirects according to the tool's policy. Method-switching behavior depends on the status and curl flags. Do not arbitrarily use **-X POST** to "ensure it's always POST": it can produce confusing results when a redirect semantically requires converting to GET.

Inspect the **actual method of each request** in the trace rather than relying solely on the initial command.

### 19.4. Preserve raw paths when investigating normalization

Some HTTP clients/tools normalize dot segments automatically before sending. In curl, the **--path-as-is** option can be used when observing how a server/proxy handles paths containing **.** and **..** that curl would normally collapse. Test only on systems you are authorized to test; this is a diagnostic tool, not a way to bypass server policies.

### 19.5. Logging per hop

A sample trace table, with sensitive data removed:

| Hop | Method | Request URL | Status | Raw Location | Resolved URL |
|---|---|---|---|---|---|
| 1 | GET | https://example.com/old | 301 | **/docs/** | https://example.com/docs/ |
| 2 | GET | https://example.com/docs/ | 302 | **next** | https://example.com/docs/next |
| 3 | GET | https://example.com/docs/next | 200 | — | — |

Log timestamps, request/correlation IDs, upstream status, and permitted response headers. **Do not log Authorization, Cookie, tokens, or full sensitive queries** into uncontrolled logs.

## 20. Diagnostic Table for Relative Location Errors

| Symptom | Hypothesis to Check | How to Verify |
|---|---|---|
| Redirects to wrong directory | Base trailing slash differs from expected | Compare **/docs** and **/docs/** before resolving |
| Location **next** gives wrong target | Confused relative-path with root-path | Check base directory and URI resolution |
| Location **/next** loses **/v1** prefix | Gateway rewrites path but backend emits internal root path | Inspect public path, upstream path, and X-Forwarded-Prefix/config |
| Location **?page=2** loses old filters | New query replaces entire old query | Check whether Location includes all parameters to keep |
| Location **//cdn...** switches hostname | Confused network-path reference with normal path | Resolve to determine new authority |
| Post-redirect URL retains **#fragment** | HTTP 3xx fragment inheritance | Check whether Location has a fragment |
| Location **/new#** does not keep fragment | Explicit empty fragment | Distinguish missing **#** from trailing **#** |
| 404 after redirect despite valid 302 | Target URL or route does not exist | Call the resolved URI directly, check status and path |
| Too many redirects | Loop due to slash/scheme/prefix/proxy | Log status and Location at each hop |
| POST turns into GET unexpectedly | Used 301/302/303 or client policy differs from expectation | Compare status and actual method of the new request |
| POST body fails to replay | Non-replayable stream over 307/308 | Check body publisher/client behavior |
| Redirect cached too long | 301/308 and cache policy | Check browser/CDN/proxy cache and Cache-Control |
| TLS error after redirect | Target host/port/scheme differs | Check certificate, DNS, and connection of the new hop |
| CORS error after redirect | Target origin and Fetch policy | Check preflight, Origin, response headers |
| Token leaked to another host | Copied Authorization/headers cross-origin | Inspect redirect-following logic and credential policy |
| Internal backend URL appears | App constructs Location from upstream host | Check public base URL and trusted forwarded metadata |

### 8-step inspection checklist

1. **Read the status first:** is it 301, 302, 303, 307, 308, or a non-redirect like 304/201?
2. **Take the public target URI of that exact request:** scheme, host, port, raw path/query—do not use the upstream URI as the base.
3. **Read Location verbatim:** absolute URI, **//authority**, **/path**, **path**, **?query**, **#fragment**, or another edge case?
4. **Resolve the URI using the proper algorithm:** merge paths, handle trailing slashes/dot segments, preserve/replace query per reference.
5. **Apply HTTP 3xx fragment inheritance** if Location lacks a fragment and the original URI reference had one.
6. **Check policies:** scheme/host/port, credentials, CORS, body replay, SSRF, redirect limit.
7. **Follow hop by hop if permitted:** record method, status, raw Location, and resolved URL for each response.
8. **Inspect the final response and cache:** do not stop just because the URL looks right; check headers/body, redirect loops, and caching.

## 21. Practice Exercises with Answers

The following exercises primarily ask you to **compute the target URL** before thinking about the new request. For those with 3xx statuses, assume the client follows the redirect when permitted. Example domains are illustrative names.

### Exercise 1 — Location starting with /

The base URI is **https://docs.example.com/old/guide**. The server returns **Location: /new/guide**. What is the target URL?

**Answer:** **https://docs.example.com/new/guide**. The leading **/** starts the path from the root of the same scheme/authority.

### Exercise 2 — Location without a leading slash

The base URI is **https://docs.example.com/old/guide**. The server returns **Location: new**. What is the target URL?

**Answer:** **https://docs.example.com/old/new**. Reference **new** replaces the final segment **guide** in the base path.

### Exercise 3 — Base trailing slash

Compare two cases with the same **Location: next**:

~~~text
A. https://example.com/docs
B. https://example.com/docs/
~~~

**Answer:** A → **https://example.com/next**. B → **https://example.com/docs/next**. The trailing slash changes the base directory.

### Exercise 4 — One level of ..

Base **https://example.com/a/b/c**, Location **../d**. Target URL?

**Answer:** **https://example.com/a/d**. Merge **/a/b/../d**, then remove dot segments.

### Exercise 5 — Two levels of ..

Base **https://example.com/a/b/c**, Location **../../d**. Target URL?

**Answer:** **https://example.com/d**. Merge **/a/b/../../d**, then remove two logical levels **b** and **a**.

### Exercise 6 — Single dot

Base **https://example.com/a/b/c**, Location **.**. Target URL after URI resolution?

**Answer:** **https://example.com/a/b/**. Reference **.** denotes the logical directory of the base, with the path ending in a slash.

### Exercise 7 — Dot segments are not every dot

Base **https://example.com/docs/v1.2/guide.md**, Location **../intro.md**. Should the **v1.2** segment be deleted just because it contains a dot?

**Answer:** **No.** **v1.2** is a normal path segment. The target URL after merging/dot-segment removal is **https://example.com/docs/intro.md** because the **..** reference moves up one level, not because of the dot in v1.2.

### Exercise 8 — Network-path reference

Base **https://api.example.com/a**, Location **//cdn.example.net/files/42**. Target URL?

**Answer:** **https://cdn.example.net/files/42**. The HTTPS scheme is inherited, while the authority/host switches to **cdn.example.net**.

### Exercise 9 — Network-path with port

Base **https://api.example.com/a**, Location **//api.example.com:8443/b**. Does the target URL share the same origin?

**Answer:** Target is **https://api.example.com:8443/b**. **Not same-origin** with the base because the effective port changes from 443 to 8443.

### Exercise 10 — New query replaces old query

Base **https://api.example.com/books?tag=java&page=1**, Location **?page=2**. Target URL?

**Answer:** **https://api.example.com/books?page=2**. The new query replaces the entire old query; **tag=java** is not kept automatically.

### Exercise 11 — Empty query

Base **https://api.example.com/books?tag=java**, Location is just **?**. Result?

**Answer:** **https://api.example.com/books?**. An empty yet present query replaced the old query; do not assume **tag=java** is kept.

### Exercise 12 — Fragment only

Base **https://docs.example.com/guide?lang=vi**, Location **#examples**. Resolved URI?

**Answer:** **https://docs.example.com/guide?lang=vi#examples**. Path/query are preserved, and the fragment is set to **examples**.

### Exercise 13 — Fragment inheritance when Location has no #

The user opens **https://docs.example.com/old#install**, and the server returns **301 Location: /new**. What is the navigation URL on the user agent?

**Answer:** **https://docs.example.com/new#install** per HTTP 3xx fragment inheritance. The new HTTP request does not send **#install**.

### Exercise 14 — New fragment overrides

Same original URL as Exercise 13, but the server returns **Location: /new#overview**. Navigation URL?

**Answer:** **https://docs.example.com/new#overview**. Location has an explicit fragment, so **#install** is not inherited.

### Exercise 15 — Empty fragment

Same original URL **/old#install**, server returns **Location: /new#**. Is **install** inherited?

**Answer:** **No.** Location has an explicit empty fragment; unlike Location **/new** which has no fragment.

### Exercise 16 — Query and fragment together

The user opens **https://example.com/search?q=java#results**. The server returns **302 Location: ?q=http**. Navigation URL?

**Answer:** **https://example.com/search?q=http#results**. The new query replaces the old query; because Location contains no fragment, 3xx inherits **#results**.

### Exercise 17 — Fragment across origins

The user opens **https://a.example/old#section**, and the server returns **Location: https://b.example/new**. Can the fragment be dropped?

**Answer:** Under HTTP 3xx fragment inheritance, because Location lacks a fragment, the user agent treats it as **https://b.example/new#section**. Note that the fragment can be read on the new origin by JavaScript.

### Exercise 18 — Location with percent-encoded characters

Compare **Location: /files/a%2Fb** with **Location: /files/a/b**. Can they automatically be treated as identical?

**Answer:** **No.** **%2F** can represent a slash as data, whereas raw slashes separate segments. Routers and proxies can process them differently.

### Exercise 19 — & as query data

A server wants Location to specify a single parameter **q** with value **a&b** in a form-style query. Should it use **?q=a&b** or **?q=a%26b**?

**Answer:** **?q=a%26b**. **%26** preserves the ampersand as data rather than a pair separator in parsers using **&**.

### Exercise 20 — Method of 303

The client sends POST to **/checkout**, receiving **303 Location: /orders/123**. Which method does the redirect-following request usually use?

**Answer:** Typically **GET** to view the result at the new URI (or HEAD in appropriate situations), instead of replaying POST. This is part of the Post/Redirect/Get pattern.

### Exercise 21 — Method of 307

The client sends PUT with a body and receives **307 Location: ../new-target**. Can it automatically change PUT to GET?

**Answer:** **No.** 307 requires preserving the method when followed. However, the client may decline to follow automatically if the body cannot be replayed or policy disallows it.

### Exercise 22 — 301 vs 308

An API wants to permanently redirect a POST and ensure the method does not change. Which status is more appropriate?

**Answer:** **308 Permanent Redirect**; 301 can result in converting POST to GET in some user agents due to historical compatibility behavior. Body replay and idempotency still need to be handled.

### Exercise 23 — 201 Location is not a redirect

The server returns **201 Created** with **Location: /orders/123**. Should the client treat that as a command to GET **/orders/123**?

**Answer:** **No.** 201 indicates a resource was created, and Location identifies the primary newly created resource; the client may decide to GET separately, not as a 3xx redirect.

### Exercise 24 — 304 Not Modified

A response has status **304 Not Modified**. Why can't you just take Location and redirect?

**Answer:** 304 belongs to conditional request/cache validation mechanisms, not redirecting to another URI. You must read the specific status instead of lumping all 3xx together.

### Exercise 25 — Which base should the next hop use?

The first request **https://example.com/old** receives **Location: /docs/**. The second request **https://example.com/docs/** receives **Location: next**. What is the third URI?

**Answer:** **https://example.com/docs/next**. Location **next** is resolved against the URI of the **second request**, not the **/old** URL of the first request.

### Exercise 26 — Public prefix and upstream

The client calls **https://api.example.com/v1/orders/42**; the gateway sends upstream **http://orders-service:8080/orders/42**. The backend returns **Location: /orders/43**. What URI does the client compute?

**Answer:** **https://api.example.com/orders/43**. That URI may lack the public prefix **/v1**, yet the client does not use the internal service name to resolve. Location must be fixed at the server/proxy.

### Exercise 27 — Open redirect via //

An application only blocks Locations starting with **http://** or **https://**, but allows **//untrusted.example.net/**. Why is this still unsafe?

**Answer:** **//untrusted.example.net/** is a network-path reference; it changes the hostname after URI resolution even without stating a scheme. You must parse/resolve and then verify the actual origin/host.

### Exercise 28 — Do not copy credentials across new origins

The first request has **Authorization: Bearer ...**. The server returns **302 Location: //other.example.net/next**. Should Authorization be copied verbatim to the new request?

**Answer:** **No.** Redirects to another origin must obey the client's credentials policy. Blindly copying sensitive headers can leak tokens.

### Exercise 29 — Browser manual redirect

JavaScript code uses **fetch(..., {redirect:"manual"})**. Can we assume **response.headers.get("Location")** always returns a value?

**Answer:** **No.** In browsers, manual redirects can produce an **opaqueredirect**, preventing code from reading Location. This does not behave identically to backend Java HttpClient with Redirect.NEVER.

### Exercise 30 — Cache and loop scenario

The browser still redirects **/old → /new** even though the server was fixed, then **/new → /old** and hits a loop. What needs to be checked?

**Answer:** Trace the entire chain and any 301/308 responses that may have been cached by the browser/CDN/proxy; inspect Location/status/cache headers at each hop, resolved URLs, and invalidation mechanisms. Do not inspect only the current response of a single endpoint.

## 22. Summary

~~~text
HTTP request to TARGET URI A
            |
            v
Response 301/302/303/307/308 + Location
            |
            v
Classify Location:
  - Absolute URI          https://other.example/path
  - Network-path          //cdn.example/path
  - Root path             /new
  - Relative path         ../new
  - Query-only            ?page=2
  - Fragment-only         #details
            |
            v
Resolve against the request URI at the CURRENT HOP:
  scheme / authority / path merge / dot segments / query
            |
            v
If Location lacks a fragment:
  apply HTTP 3xx fragment inheritance when appropriate
            |
            v
Check method/body, origin, scheme, port,
credentials, cookies, cache, CORS, and redirect policy
            |
            v
Next HTTP request (if client agrees to follow)
            |
            v
New response -> continue redirecting or finish
~~~

**Five key principles:**

1. **Location is a URI reference**, not always a full URL. A leading **/**, **?**, or **#** character can alter how the target URL is resolved.
2. **The base URI is the target URI of the request that just received the response**, not the URI of the first hop in the entire chain, and not the reverse proxy's internal upstream address.
3. **Path resolution is not string concatenation:** trailing slashes, **.**, **..**, authority, empty queries, and percent-encoding all have specific rules.
4. **URI resolution and HTTP redirects are two related but distinct steps:** status determines the new method, and 3xx also has **fragment inheritance** when Location contains no fragment. 201 Location and 304 are not redirect directives.
5. **Follow the target URL only if policy permits:** inspect scheme, origin, port, credentials, body replay, cache, internal networks, and redirect limits. A syntactically valid Location can still be dangerous or lead to the wrong route.

Accurately understanding the two inputs **base URI + Location**, and placing them in the right **status/method and HTTP context**, is the key to analyzing redirect chains, targeting the right resources, avoiding redirect loops, and protecting client-server communication.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): **Location** field, meaning of 3xx responses, method changes, fragment inheritance, and **201 Created**.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): Section 4 (URI reference) and Section 5 (reference resolution/dot segments).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching of redirect responses, cache keys, and freshness.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and Host in HTTP/1.1.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and target URI in HTTP/2.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): scheme/host through reverse proxies.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and resolution in web environments.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect modes and policies in browser fetch.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): **resolve()**, **normalize()**, raw components.
- [Java SE API — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): **Redirect.NEVER/NORMAL/ALWAYS**.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): creating responses with status and Location.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--max-redirs**, **--path-as-is**, and **--verbose**.
