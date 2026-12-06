# Redirect Responses and Interpreting the Location Field

A browser sends:

~~~http
GET /old-guide HTTP/1.1
Host: docs.example.com
Accept: text/html
~~~

The server returns:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Content-Length: 0
~~~

The browser can then make a new request:

~~~http
GET /guides/http HTTP/1.1
Host: docs.example.com
Accept: text/html
~~~

The user sees the final documentation page, but at the HTTP layer there have been **at least two separate request-response exchanges**. The first response is not the final content of the page; it informs the client that it should look at **another address**, indicated by the **Location** field.

In the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, this lesson focuses on **redirect responses and how to interpret the Location field**. The knowledge connects directly to the HTTP request-response journey through URLs, methods, status codes, headers, bodies, protocols, and connections; at the same time, it helps you accurately read redirects, caching, content negotiation, and transport errors during client-server communication.

**After this lesson, you will be able to:**

- Identify **3xx** responses and distinguish important redirect types from **304 Not Modified**.
- Understand that **Location** is a **URI reference**, which can be an absolute URL or a relative reference.
- Resolve **Location** against the **target URI of the original request**, avoiding confusion with slashes, paths, queries, and fragments.
- Explain why **301/302/303/307/308** have different rules regarding methods and request bodies.
- Analyze how fragments are **inherited** in certain redirects without the server needing to know the fragment.
- Distinguish **Location in 201 Created**, **Content-Location**, and Location in 3xx responses.
- Recognize the impact of redirects on HTTPS, origin, Authorization, cookies, caching, reverse proxies, and request signatures.
- Inspect redirect chains using curl, Java HttpClient, and Spring examples to troubleshoot real-world issues.

## 1. A Redirect Is a Response, Not an In-Place URL Replacement in the Same Request

HTTP exchanges follow this model:

~~~text
Client
  |
  | Request A to /old-guide
  v
Server
  |
  | Response A: 301 + Location: /guides/http
  v
Client decides whether to follow the redirect
  |
  | If following: create Request B to /guides/http
  v
Server
  |
  | Response B: 200 OK + representation
  v
Client uses Response B
~~~

**Response A** and **Response B** may come from two different servers, use two different connections, or be served through different caches. The client may choose not to follow the redirect automatically if configuration disallows it, if the redirect limit is exceeded, if the target scheme is unsupported, or if a security policy is applied.

### Distinguishing status, header, and body

In a redirect response:

| HTTP Component | Example | Meaning |
|---|---|---|
| **Status** | **301 Moved Permanently** | Type of redirect and associated semantics |
| **Location** | **/guides/http** | URI reference specified by the server as the target |
| **Cache-Control** | **max-age=300** | Caching rules for the response, if applicable |
| **Content-Type** | **text/html** | Media type of the response body, if present |
| **Body** | HTML page explaining/linking to the new URL | Auxiliary content for the client/user |

**Location is not the body**. A 3xx response can include a body explaining the reason for the redirect or containing a manual link; clients that automatically follow redirects rely primarily on the **status** and **Location** together with their own policies.

### How to read a redirect chain

~~~text
https://shop.example.com/products/42
         |
         | 301 Location: /catalog/42
         v
https://shop.example.com/catalog/42
         |
         | 307 Location: https://catalog.example.net/items/42
         v
https://catalog.example.net/items/42
         |
         | 200 OK
         v
      Final representation
~~~

The chain above consists of **three requests** if the client follows both redirects. The first 301 switches to a different path on the same origin; the following 307 switches to a different hostname. Changing origin makes cookies, Authorization, CORS policies, and TLS checks for the new connection critical.

## 2. Key 3xx Status Codes and the Role of Location

Not every **3xx** code has the same meaning, and not every 3xx response asks the client to make a new request to Location.

| Status | Name | Practical Interpretation | Relation to Location |
|---|---|---|---|
| **300** | Multiple Choices | The resource has multiple representations/target choices | Location may indicate a preferred choice if provided by the server |
| **301** | Moved Permanently | The target address has changed permanently | Location usually contains the new target URI |
| **302** | Found | Indicates a temporary address for the client to access | Location usually contains the temporary URI |
| **303** | See Other | See another resource, usually to retrieve the result via GET/HEAD | Location indicates the resource to view |
| **304** | Not Modified | Conditional request handling and cache validation | **Not** a redirect to fetch a different URI |
| **305** | Use Proxy | Legacy code, deprecated | Do not use for modern redirect design |
| **306** | (Unused) | Reserved, unused | Do not use |
| **307** | Temporary Redirect | Temporary redirect, **preserves method** when followed | Location indicates the new target |
| **308** | Permanent Redirect | Permanent redirect, **preserves method** when followed | Location indicates the new target |

### 2.1. 301 and 308: both permanent, but different method guarantees

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new-api
~~~

and:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /new-api
~~~

both suggest that the resource has been moved to a more permanent URI. However, with **301**, a user agent is permitted in certain situations to change **POST to GET** for historical compatibility; with **308**, when following the redirect, it **must not change the method** solely because of the redirect.

**Permanent** does not mean the old URL is guaranteed to be deleted immediately, nor does it guarantee that every client will automatically update its bookmarks. It is the semantics communicated by the server and a signal for clients/caches to handle according to the standard.

### 2.2. 302 and 307: both temporary, but different method guarantees

~~~http
HTTP/1.1 302 Found
Location: /temporary-target
~~~

With **302**, historical compatibility allows some user agents to handle POST with GET at the new target; with **307**, the redirect preserves the method semantically. Therefore, do not replace **307** with **302** if the application needs certainty that a POST/PUT request is forwarded with the same method.

**Temporary** does not mean a 302/307 response is strictly uncacheable: cacheability depends on HTTP rules and current metadata, even though many practical scenarios do not cache 302/307 when appropriate directives are absent.

### 2.3. 303: viewing another result after an operation

For example, a client creates an order:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42","quantity":1}
~~~

The server can return:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123
Content-Length: 0
~~~

When following the redirect, the client typically executes **GET /orders/123** to view the representation of the newly created order:

~~~http
GET /orders/123 HTTP/1.1
Host: shop.example.com
Accept: application/json
~~~

**303 does not mean the POST failed**. It can point to another resource to view the outcome of the operation. The **POST → 303 → GET** pattern is commonly called *Post/Redirect/Get*, which is useful for web applications to prevent users from accidentally resubmitting a form on refresh.

### 2.4. 304 Not Modified is not a redirect to another URL

For example, the client already has a cached representation and wants to validate it:

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
If-None-Match: "guide-v7"
~~~

The server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v7"
Cache-Control: max-age=60
~~~

**304** indicates that the request's condition was met according to cache validation semantics: the cache can use the stored representation and update appropriate metadata. It does **not** point to a new target URL and is not a case of automatically following **Location** like 301/302/303/307/308.

**Tip:** When you see 3xx, you must **read the specific status code** first. Do not write code like "if status / 100 == 3 then always take Location and send GET".

### 2.5. What if Location is missing?

A redirect-type response such as 301/302/307/308 normally requires Location so the client knows the target. If Location is missing or invalid, the client may not redirect automatically; it does not mean the client guesses a new URL from the status code.

A 300 response may provide multiple choices via its representation; do not claim that all 3xx responses always contain a single Location. At the same time, **Location can also appear outside the 3xx group**, for example in a **201 Created** response.

## 3. Location Is a URI Reference, Not Necessarily an Absolute URL

According to HTTP Semantics, the **Location** field in a response has a value that is a **URI reference**. This allows the server to use:

- **Absolute URI**, for example **https://docs.example.com/guide**.
- **Absolute-path reference**, for example **/guide**.
- **Relative-path reference**, for example **guide** or **../guide**.
- **Query-only reference**, for example **?page=2**.
- **Fragment-only reference**, for example **#summary**, when there is a specific purpose.
- **Network-path reference**, for example **//cdn.example.net/files**.

These forms are **not equivalent** and must be resolved according to URI reference resolution rules.

### 3.1. Absolute URL

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.com/login
~~~

This URI has a scheme, hostname, and path. The client may need to connect to **another origin**; TLS, DNS, cookies, and Authorization on the next leg must be handled according to policy.

### 3.2. Path starting with /

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
~~~

This is a reference relative to the **root of the origin**. With the initial public request **https://docs.example.com/old-guide**, the target will be **https://docs.example.com/guides/http**. It is **not** a path relative to the **/old-guide** directory.

### 3.3. Relative path not starting with /

~~~http
HTTP/1.1 302 Found
Location: next
~~~

With the original URI **https://docs.example.com/chapters/one**, the target is **https://docs.example.com/chapters/next**.

But if the original URI is **https://docs.example.com/chapters/one/**, the target is **https://docs.example.com/chapters/one/next**. **A trailing slash on the base URI changes the resolution result**.

### 3.4. Query-only reference

~~~http
HTTP/1.1 302 Found
Location: ?page=2
~~~

With a request to **https://api.example.com/search?q=http&page=1**, the target is typically:

~~~text
https://api.example.com/search?page=2
~~~

**The new query replaces the old query** when resolving a reference of the form **?page=2**; it does not automatically merge **q=http** into the new request.

### 3.5. Network-path reference

~~~http
HTTP/1.1 302 Found
Location: //cdn.example.net/files
~~~

This is a reference **without a scheme but with an authority**. If the original request uses **https**, the target URI is:

~~~text
https://cdn.example.net/files
~~~

Do not treat **//cdn.example.net/files** as a "path with two slashes on the same origin". It switches the hostname to **cdn.example.net** when resolved according to RFC 3986.

### 3.6. Is the Location header case-sensitive?

The HTTP field name **Location** is case-insensitive:

~~~http
Location: /new
location: /new
LOCATION: /new
~~~

However, **the URI value** has case-sensitive components; for example, the path **/New** can differ from **/new**. Do not lowercase the entire Location value just because the header name is case-insensitive.

### 3.7. Location is not an arbitrary list of URIs

The **Location** field defines a single URI reference, **not a comma-separated list** for holding multiple targets. A server or proxy should not send multiple different Location fields and expect the client to pick one. When encountering conflicting values, multiple headers with the same name, or malformed syntax, client behavior can vary; that is a compatibility/security bug that should be fixed at the source.

## 4. How to Resolve Location: Use the Request Target URI as the Base

The **base URI** used to resolve Location is the **target URI associated with the request that led to the response**. It is not the internal upstream URL used by a reverse proxy, nor is it an arbitrary URL inside an HTML page.

Suppose the client calls:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

The following Location values produce these results:

| Location from response | Resolved target URL | Explanation |
|---|---|---|
| **https://other.example.net/items/42** | https://other.example.net/items/42 | Absolute URI, replaces scheme/authority/path |
| **/orders/42** | https://api.example.com/orders/42 | Path from the origin root |
| **/v2/orders/42** | https://api.example.com/v2/orders/42 | Path from the origin root |
| **43** | https://api.example.com/v1/orders/43 | Replaces the final path segment |
| **../43** | https://api.example.com/v1/43 | Goes up one level after merging the reference |
| **./42** | https://api.example.com/v1/orders/42 | Same directory as the base |
| **?view=compact** | https://api.example.com/v1/orders/42?view=compact | Keeps path, replaces query |
| **#summary** | https://api.example.com/v1/orders/42?view=full#summary | Keeps path/query, adds fragment |
| **//cdn.example.net/file** | https://cdn.example.net/file | Keeps scheme, replaces authority |

**Watch out for the ../43 trap:** from the path **/v1/orders/42**, the relative reference **../43** does not lead to **/v1/orders/43**; it leads to **/v1/43**. If the intent is to get the next order in the same directory, **43** is the more appropriate reference in this example.

### 4.1. Do not concatenate URI strings manually

Wrong:

~~~text
base = "https://api.example.com/v1/orders/42?view=full"
location = "../43"
result = base + location
~~~

This concatenation produces a nonsensical string. You must parse the URI and use an RFC 3986-compliant resolution algorithm or an appropriate URL library.

### 4.2. Trailing slashes on the base still matter

~~~text
Base A: https://example.com/docs
Location: next
Result A: https://example.com/next

Base B: https://example.com/docs/
Location: next
Result B: https://example.com/docs/next
~~~

The target of a server-returned redirect can change completely just because of a trailing slash. Therefore, do not add or remove slashes in paths arbitrarily without knowing the routing convention and URI resolution rules.

### 4.3. Resolve Location against the public URL when behind a reverse proxy

Suppose:

~~~text
Client calls:   https://api.example.com/v1/orders/42
Gateway calls:  http://orders-service:8080/orders/42
Backend returns: Location: /orders/43
~~~

The client will resolve Location to:

~~~text
https://api.example.com/orders/43
~~~

**Not** to **http://orders-service:8080/orders/43**. However, the resolved URL might be **missing the /v1 prefix**, causing the next request to return 404. The backend/proxy must construct Location with the correct public path or use appropriate forwarded prefix/base URL configuration.

## 5. Fragments in Location and Inheritance Rules During Redirects

A fragment starts after the **#** character:

~~~text
https://docs.example.com/old#install
                            ^^^^^^^ fragment
~~~

When a client constructs an HTTP request, the fragment is **not included in the request target**:

~~~http
GET /old HTTP/1.1
Host: docs.example.com
~~~

Therefore, the server **does not need to know** whether the client opened **#install** or **#examples** in order to return a redirect response.

### 5.1. Location without a fragment: can inherit the old fragment

Suppose:

~~~text
URL opened by user:
https://docs.example.com/old#install
~~~

The server returns:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Content-Length: 0
~~~

According to HTTP redirect semantics, if **Location in a 3xx response has no fragment component**, the user agent must process the redirect as if Location **inherited the fragment** of the URI reference used to form the request target, if any.

~~~text
Target URL on client:     https://docs.example.com/new#install
New HTTP request:         GET /new
~~~

The server never receives the string **install** in either the first request or the new request. Inheritance happens in the **user agent**, without requiring the backend to store fragments in a database.

### 5.2. Location with an explicit fragment: use the new fragment

~~~http
HTTP/1.1 302 Found
Location: /new#overview
~~~

With the original URL **/old#install**, the client gets the target URL **/new#overview**. The fragment in Location **overrides** the old fragment.

### 5.3. An explicit empty fragment differs from a missing fragment

~~~text
Location: /new           -> no fragment; inherits #install if present
Location: /new#          -> has an empty fragment; does not inherit #install
Location: /new#overview  -> fragment is overview
~~~

The only difference is the trailing **#** character, yet the navigation meaning can differ.

### 5.4. Fragments do not change the HTTP status of a representation

If the browser opens **/new#missing-section** but the HTML has no element with the corresponding id, the server can still return **200 OK** for **/new**. Finding/displaying the fragment target is handled by the client. There is no rule that a server must return HTTP 404 for a nonexistent HTML fragment.

### 5.5. Fragments and caching

Two URLs differing only in their fragment:

~~~text
https://docs.example.com/old#intro
https://docs.example.com/old#advanced
~~~

share the same HTTP target URI **https://docs.example.com/old**. An HTTP cache can reuse an eligible redirect response for that target URI; the user agent then applies fragment inheritance separately for each navigation according to the Location rules.

**Do not store a single navigation's fragment in the HTTP cache key of the request target**, because the fragment is not part of the target URI. However, JavaScript can actively call different APIs when the fragment changes.

## 6. Choosing Redirect Status by Method and Request Body

**Location specifies the target**, while the **status code and client policy** determine how the new request is constructed. A redirect does not mean by default "always send GET to Location".

### Key behavior table

| Status | Permanence | If original request is GET | If original request is POST |
|---|---|---|---|
| **301** | Permanent | Usually GET to new URI | User agent **may** change POST to GET for historical compatibility |
| **302** | Temporary | Usually GET to new URI | User agent **may** change POST to GET for historical compatibility |
| **303** | Points to another resource to view result | Retrieves representation at new URI | Usually GET to new URI to view result |
| **307** | Temporary | Keeps GET | **Keeps POST**, and body must be sent per new request semantics |
| **308** | Permanent | Keeps GET | **Keeps POST**, and body must be sent per new request semantics |

The descriptions above assume the user agent **agrees to follow the redirect**. It can still refuse due to scheme, origin, authentication, redirect limits, or because the request body cannot be replayed.

### 6.1. Why 307/308 matter for PUT and POST

Example:

~~~http
PUT /files/42 HTTP/1.1
Host: upload.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

The server can return:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/files/42
Content-Length: 0
~~~

If the client follows 307, the new request semantically remains **PUT** with the corresponding content, without automatically turning into GET. However, **whether the client can replay the body** depends on how the body is supplied: a one-shot stream, a broken connection, or client policy can prevent the redirect from being followed automatically.

### 6.2. Do not resend POST blindly

If a POST is used for payment or creating a non-idempotent task, automatically redirecting and replaying the request can lead to unintended behavior if the system handles it inconsistently.

**307/308 preserving the method does not mean it is safe to replay the request**. For critical operations:

- Design endpoints and redirects according to proper method semantics.
- Consider idempotency keys or deduplication mechanisms when needed.
- Check whether clients automatically follow redirects for POST/PUT.
- Verify that the body can actually be resent.
- Do not automatically forward sensitive data to a new origin just because Location is present.

### 6.3. 303 and the POST/Redirect/GET pattern

~~~text
POST /checkout
   |
   | 303 Location: /orders/123/receipt
   v
GET /orders/123/receipt
   |
   | 200 OK
   v
Display receipt
~~~

This is a clear way for the client to **view the result** via a retrieval request. If you want to preserve POST at the new target, **303 is not the right choice**.

### 6.4. HEAD and other methods

With HEAD, the new request to fetch representation information must follow HEAD semantics and the returned status; do not automatically turn every HEAD into GET and download the body just because Location is encountered. Other methods such as DELETE and PATCH also need to be evaluated against specific redirect rules and data replay capabilities.

**Key takeaway:** Read all three—**original request method**, **redirect status**, and **Location**; any single one of the three is not enough to predict the next request.

## 7. Location in 201 Created and Content-Location Are Not Redirects

The **Location** field does not only appear in 3xx responses.

### 7.1. 201 Created: Location typically identifies the newly created resource

Example:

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

{"id":123,"status":"new"}
~~~

Here **201 Created** states that the request created one or more resources. Location identifies the **primary newly created resource** according to the response semantics. It **does not require the client to automatically issue a new GET** just because the Location header is present.

The client can choose to send GET **/orders/123** if it needs an additional representation, but that is a separate decision.

### 7.2. 201 and 303 are different

| Response | Main message | Should client automatically follow? |
|---|---|---|
| **201 Created + Location: /orders/123** | Created successfully; points to primary newly created resource | Not a redirect |
| **303 See Other + Location: /orders/123** | See another resource to get the result | May make a retrieval request per redirect policy |
| **302 Found + Location: /orders/123** | Indicates a temporary target | May follow; pay attention to method behavior |

Do not write response-handling code like **"if Location is present, always redirect"**. You must read the status.

### 7.3. Content-Location serves a different purpose

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /orders/123?view=summary

{"id":123,"status":"new"}
~~~

The **Content-Location** field provides information related to the **representation enclosed in the response**, according to HTTP semantics. It is **not a client navigation directive** and is not synonymous with a redirect's Location.

In a response containing both Location and Content-Location, you must examine the definition of each field and the status. Do not substitute Content-Location for Location or vice versa just because both contain URLs.

## 8. Redirects, HTTPS, Origins, and Connections

A Location response can switch a request to a different **scheme**, **hostname**, or **port**. The consequence is not just changing a string in the address bar.

### 8.1. Same origin

~~~text
From: https://api.example.com/v1/old
To:   https://api.example.com/v2/new
~~~

Scheme, hostname, and effective port do not change; only the path changes. This is a **same-origin** redirect.

### 8.2. Cross-origin

~~~text
From: https://api.example.com/v1/old
To:   https://accounts.example.com/login
~~~

The hostname differs; the origin differs. The client needs to handle DNS/TLS, cookies, authentication, and browser rules applicable to the new request.

### 8.3. HTTP to HTTPS

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://example.com/account
~~~

Redirecting from HTTP to HTTPS can be a site policy, but **an initial request over HTTP is still HTTP** before receiving the redirect. For sensitive data, do not treat redirects as a substitute for accessing HTTPS from the start. HSTS and connection upgrade policies are related mechanisms, distinct from reading the Location field.

### 8.4. HTTPS down to HTTP

~~~http
HTTP/1.1 302 Found
Location: http://example.com/account
~~~

This is a redirect with a **downgrade** risk. Many clients/browsers may refuse or restrict it depending on policy; if the redirect is followed, data on the new connection may no longer be protected by TLS. For APIs requiring HTTPS, check for and prevent downgrades instead of trusting every Location.

### 8.5. A new port is part of the authority

~~~text
https://api.example.com/a        -> effective port 443
https://api.example.com:8443/b   -> port 8443
~~~

The two URLs have different effective ports and therefore different origins, despite sharing the same hostname and scheme. The client must make a connection appropriate for the target port; do not keep using the old port just because Location has the same host.

### 8.6. HTTP/1.1, HTTP/2, and HTTP/3 share the same Location semantics

A redirect response can arrive over HTTP/1.1, HTTP/2, or HTTP/3. The wire framing syntax differs, but the HTTP **Location** field still carries a URI reference under HTTP semantics.

For an HTTP/2 request at the new target:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v2/new
accept: application/json
~~~

The client creates a new request with the appropriate target, without copying the entire **Location** into **:path** if Location is an absolute URL with a different authority. HTTP/2/HTTP/3 connection selection, pooling, and TLS are handled according to protocol/client rules.

## 9. Redirects and HTTP Cache: Caching the Redirect Step Itself

When a cache or browser encounters:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Cache-Control: max-age=3600
~~~

the cache can store the **301 response** according to HTTP caching policy. The next time **/old-guide** is accessed, the client/cache can use the stored redirect instead of asking the origin for a fresh 301.

### 9.1. Caching a redirect is not caching the final content

~~~text
GET /old
   |
   | 301 + Location: /new
   |    (can be cached separately)
   v
GET /new
   |
   | 200 OK + body
   |    (can be cached under its own conditions)
   v
Representation
~~~

The **301 response for /old** and the **200 response for /new** are **two distinct HTTP objects** with separate target URIs and metadata. The freshness or reusability of one response does not automatically determine the other.

### 9.2. 301/308 and long-lived cached redirects

Status codes **301** and **308** belong to the group of statuses cacheable under HTTP rules, including certain cases where heuristic freshness calculation is permitted. This is why changing canonical URLs mistakenly with a permanent redirect can cause deployment headaches: browsers, proxies, and caches may continue remembering the old redirect path.

With **302/307**, do not assume "never cacheable"; a response can still be cached if appropriate freshness information is present and other conditions are satisfied. When debugging, look at **status, Cache-Control, Expires, Vary**, and cache behavior together.

### 9.3. Cache keys include path and query, not fragment

~~~text
https://example.com/old?lang=vi#intro
https://example.com/old?lang=vi#advanced
~~~

These two URLs share the same HTTP target URI **https://example.com/old?lang=vi** because fragments do not go into the request target. A cacheable redirect response can be used for both, and then the client applies fragment inheritance separately.

Conversely:

~~~text
/old?lang=vi
/old?lang=en
~~~

have different target URIs; the server may return two different Locations, such as redirecting to two different language pages. A cache **must not arbitrarily drop the query** from the cache key if the query can affect the response.

### 9.4. Vary and content negotiation

A server can use **Accept-Language** to choose the redirect URI:

~~~http
GET /docs HTTP/1.1
Host: docs.example.com
Accept-Language: vi
~~~

Illustrative response:

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

When deciding to cache a response that depends on request headers, **Vary** and caching conditions must be respected. **Location does not perform content negotiation by itself**: the server has already used the request headers to select the appropriate address.

## 10. Redirects Behind a Reverse Proxy and Public URLs

In real deployments, a backend may receive requests from a gateway:

~~~text
Client:  https://api.example.com/v1/orders/42
Proxy:   http://orders-service:8080/orders/42
~~~

If the backend constructs Location from the internal scheme/host, it might return:

~~~http
HTTP/1.1 302 Found
Location: http://orders-service:8080/login
~~~

This is usually an **unsuitable Location for a public client**. An Internet browser may be unable to resolve **orders-service**, or unable to connect to port 8080.

### 10.1. Do not confuse the base URI used for resolution

When a **public client** receives:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

it resolves based on the **public request target**, resulting in:

~~~text
https://api.example.com/login
~~~

It does not use the URL the proxy called upstream as the base. However, if the public API only exposes **/v1/login**, Location **/login** may still have the wrong path.

### 10.2. Forwarded metadata when the backend generates Location

A proxy can pass headers such as:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

A properly configured backend or framework can use metadata **coming from a trusted proxy** to build absolute URLs or redirects appropriate for external clients.

**Never trust Forwarded/X-Forwarded-* values sent directly by a client** if the proxy does not strip or overwrite them. A spoofed host header can cause the application to generate login or password-reset links pointing to a hostname controlled by someone else.

### 10.3. Redirect loop caused by TLS termination

~~~text
Browser (HTTPS)
    -> Gateway terminates TLS
    -> Backend receives HTTP
    -> Backend sees "http" so it returns 301 to HTTPS
    -> Browser calls HTTPS again
    -> Gateway forwards HTTP to backend again
    -> ...
~~~

This is one cause of a redirect loop. You need to determine which layer is responsible for **HTTP → HTTPS**, how the backend detects the public scheme, and the proxy's trust boundary.

**Do not fix this by disabling HTTPS on the client** or letting the backend trust every X-Forwarded-Proto. Fix it in the gateway/framework configuration.

### 10.4. Fixed public base URL when there is no request

A background job sending account verification emails has no public request from which to read Host. It needs a configured and validated public base URL:

~~~text
https://accounts.example.com/
~~~

Do not generate links using internal upstream addresses. An application may also serve multiple public hosts; in that case, it needs a policy to select the hostname by tenant/context or allowlist, rather than inferring it from a container name.

## 11. Impact on Authentication, Cookies, and Cross-Origin Policies

### 11.1. Authorization when redirecting to a different origin

Suppose an API client sends:

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

but receives:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/private
~~~

Do not automatically copy **Authorization**, API keys, manual cookies, or sensitive headers to every target URL. Modern HTTP clients have their own policies for redirects and keeping/dropping credentials; **verify your library's behavior**.

A redirect from a trusted origin to an untrusted origin can leak credentials if code blindly replays all headers. This is especially dangerous with custom-written HTTP clients like:

~~~text
Send new request to Location
  + copy all headers verbatim
  + copy body verbatim
~~~

Forwarding headers and bodies must account for **origin, method, credential type, client policy, and data permissions**.

### 11.2. Cookies are selected based on the target URL

Browsers handle cookies for the next request based on the target URL and cookie rules: Domain, Path, Secure, SameSite, etc. A redirect does not mean every cookie from the old origin is automatically sent to the new origin.

If Location switches to another host, host-only cookies from the old host are normally not sent to the new host. If a redirect goes from HTTPS down to HTTP, **Secure** cookies are not sent over the insecure connection according to cookie/browser rules.

### 11.3. CORS and redirects in the browser

When JavaScript uses **fetch()** for a cross-origin request, the browser still enforces CORS mechanisms and Fetch redirect policy. A response containing Location does not mean JavaScript code can freely read content from any target origin.

A redirect can lead to a new request, a preflight in applicable scenarios, or be blocked by policy. You must check **Origin**, CORS response headers, redirect mode, and target URL—not just look at the 302 status on the server.

### 11.4. Referrer and data in URLs

URLs often appear in history and logs, and can affect the **Referer** header depending on **Referrer-Policy**. Sensitive data placed in a query string can leak through various channels, even when requests use HTTPS.

Do not put access tokens, passwords, or secrets in queries or Location if a more appropriate authentication method is available. **Percent-encoding does not secure data**; it merely represents bytes in a URI.

## 12. Security Risks Related to Location

### 12.1. Open redirect

An endpoint designed like:

~~~text
GET /login?next=<url>
~~~

might use the **next** parameter to determine Location after login. If the backend accepts any external URL, it can redirect users to an unintended website while starting from a trusted domain URL.

Mitigation policies:

- Prefer redirecting to validated **internal paths**.
- If absolute URLs must be allowed, validate **scheme, host, port, and target URL** against an allowlist.
- Parse/resolve the URI before checking; do not merely check whether the string contains a trusted domain name.
- Disallow redirects to dangerous or unsupported schemes.
- Re-validate intermediate steps when the client/server follows a redirect chain itself.

Example of a parser trap:

~~~text
https://trusted.example@other.example/path
~~~

**The actual host is other.example**, while the part before **@** is userinfo. Checking with **startsWith("https://trusted.example")** is insufficient.

### 12.2. SSRF if the backend automatically follows Location

A backend that accepts a user-provided URL and uses an HTTP client to fetch the resource may encounter a redirect to an internal address:

~~~text
Initial URL: https://public.example.net/feed
Location:    http://internal-service.local/admin
~~~

If the backend follows automatically without re-validating the target, the request can reach network zones outside policy (**SSRF**).

To prevent this, validate **every post-redirect URL**, scheme/host/port, and connection address per policy, while limiting duration and hop count. Do not validate only the initial URL and then allow every subsequent Location.

### 12.3. Header injection and invalid Location

Do not concatenate unvalidated user input into the Location header via raw string concatenation. Newline characters or strings that are not valid URI references can cause header errors or unexpected behavior if handling layers are unsafe.

Use the framework's HTTP header/URI construction APIs, validate the target, and encode each component properly. Framework protection against newline injection does not replace **open redirect validation**.

### 12.4. Redirecting to unexpected schemes

~~~text
Location: javascript:...
Location: file:...
Location: data:...
~~~

These schemes are not normal HTTP(S). Browsers and HTTP clients may reject or handle them differently; clients/servers should not accept them if the application only permits HTTP(S). Never assume "every Location is HTTPS".

### 12.5. Fragment inheritance can have security implications

Because a fragment can be inherited by the user agent when a 3xx Location has no fragment, the client may retain a fragment containing navigation state or application data when transitioning to another page. Fragments are not automatically sent in HTTP request targets, but JavaScript on the target page can read the fragment.

**Do not store secrets in a fragment assuming it will never leave the client**. Redirects, target applications, and token storage must be designed under an appropriate security model.

## 13. Java: Resolving Location and Controlling Auto-Follow

**java.net.URI** helps parse/resolve URI references; **java.net.http.HttpClient** provides redirect-following policies. Distinguish two tasks:

1. **URI.resolve()** resolves a reference syntactically.
2. **HttpClient** can issue a new request if its redirect policy permits, along with rules for methods, credentials, connections, and bodies.

### 13.1. Resolving a relative Location with URI

~~~java
import java.net.URI;

public class LocationResolutionDemo {
    public static void main(String[] args) {
        URI requestUri = URI.create(
            "https://api.example.com/v1/orders/42?view=full"
        );

        URI absolutePath = requestUri.resolve("/v2/orders/42");
        URI sibling = requestUri.resolve("43");
        URI parentRelative = requestUri.resolve("../43");
        URI newHost = requestUri.resolve("//cdn.example.net/items/42");

        System.out.println(absolutePath);
        // https://api.example.com/v2/orders/42

        System.out.println(sibling);
        // https://api.example.com/v1/orders/43

        System.out.println(parentRelative);
        // https://api.example.com/v1/43

        System.out.println(newHost);
        // https://cdn.example.net/items/42
    }
}
~~~

These are **in-memory URI operations**, without network connections. For edge cases of relative resolution such as **query-only references**, check specific library behavior against RFC 3986/WHATWG URL if strict cross-client compatibility is required.

### 13.2. Disable auto-follow: inspect status and Location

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

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = request.uri().resolve(location);
                System.out.println("Next URI: " + next);
            });
    }
}
~~~

This code **will make a network call if executed**. **docs.example.com** is an illustrative hostname; do not assume this URL exists or returns 3xx. **Redirect.NEVER** mode lets you inspect the response directly instead of letting the client follow the redirect chain automatically.

**Note:** Any URI resolved from Location must be **validated against policy** before automatically issuing another request, especially if it comes from an uncontrolled server.

### 13.3. Automatic redirect following

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class AutomaticRedirectDemo {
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

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());

        response.previousResponse().ifPresent(previous -> {
            System.out.println("Previous status: "
                + previous.statusCode());
            System.out.println("Previous URI: " + previous.uri());
        });
    }
}
~~~

In Java HttpClient:

- **Redirect.NEVER** does not follow redirects automatically.
- **Redirect.NORMAL** allows following redirects per library policy, **never** following redirects from HTTPS down to HTTP.
- **Redirect.ALWAYS** allows a broader policy, but does not bypass all protocol or security constraints.
- **response.uri()** is the URI of the received response; when the client has followed redirects, it can be the final URI.
- **previousResponse()** lets you inspect previous responses in the chain if the library actually followed redirects.

Do not assume Java HttpClient will convert every POST to GET or replay every body stream. If using POST/PUT/PATCH, check the exact behavior of your Java version/client and test against real APIs.

### 13.4. What checks are needed for manual redirect following?

A manual implementation **should not simply** do:

~~~java
URI next = currentUri.resolve(locationHeader);
// Then call next and copy all headers/body!
~~~

Before sending the new request:

1. Confirm the status has redirect semantics that should be followed.
2. Check that Location is valid and resolve against the correct original URI.
3. Verify the scheme is allowed (usually only **http/https**) and restrict origin/host/port.
4. For backends fetching external URLs, check both the connection target and every hop to prevent SSRF.
5. Choose the method/body according to the status and replay capability.
6. Do not copy credentials to a new origin when unauthorized.
7. Limit redirect count, total duration, and response size, and detect loops.

**Do not build a custom HTTP redirect engine in production just to replace a library setting**, unless you genuinely need a specialized policy and have tested it thoroughly.

## 14. Spring MVC: Generating Location with the Right Status and URI

In Spring MVC, **ResponseEntity** helps produce clear status codes and Location headers.

### 14.1. 301 Moved Permanently for old documentation

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DocumentRedirectController {
    @GetMapping("/old-guide")
    public ResponseEntity<Void> oldGuide() {
        return ResponseEntity
            .status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/guides/http"))
            .build();
    }
}
~~~

The client receives a response similar to:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
~~~

This is a **relative Location starting with /**, resolved by the client against the origin of the public request. Avoid hard-coding internal hostnames if the application sits behind a gateway.

### 14.2. POST → 303 See Other

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutRedirectController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Assume the order has been processed successfully in the application.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/orders/123/receipt"))
            .build();
    }
}
~~~

**This is an example of generating a response**, not a real payment system. A real POST request must include validation, authorization, transaction logic, and error handling.

### 14.3. 201 Created instead of a redirect

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderCreationController {
    @PostMapping("/orders")
    public ResponseEntity<Map<String, Object>> createOrder() {
        // Assume the application has created an order with ID 123.
        return ResponseEntity
            .created(URI.create("/orders/123"))
            .body(Map.of("id", 123, "status", "new"));
    }
}
~~~

**ResponseEntity.created(...)** creates a **201 Created** response with Location. Do not replace it with a 303 just because both have a Location field: resource-creation semantics and redirect semantics are different.

### 14.4. When Location needs to contain a public hostname

If the application generates callbacks, links in emails, or links to another host, an absolute URI may be needed. Build it from a **configured/permitted public base URL**, rather than taking untrusted Host/X-Forwarded-Host headers or an internal scheme.

~~~java
import java.net.URI;

URI publicBase = URI.create("https://api.example.com/v1/");
URI result = publicBase.resolve("orders/123");

System.out.println(result);
// https://api.example.com/v1/orders/123
~~~

**The trailing slash on the base** matters. If the base is **https://api.example.com/v1** (without a trailing slash), resolving a relative path can replace the **v1** segment instead of appending underneath it.

## 15. Observing Redirects with curl and HTTP Logs

To inspect a redirect, distinguish:

- **The first response** returned by the server.
- **Whether the client follows the redirect**.
- **The new request's** method, URL, query, and headers.
- **The final response** after the redirect chain.

### 15.1. Viewing the first response

~~~bash
curl -v 'https://example.com/old'
~~~

By default, curl does not automatically follow every redirect just because it receives a Location. **-v** helps observe requests/responses and connection details; the output can show the 3xx status and Location if the server returns them.

Do not assume **example.com/old** actually returns a redirect; the address is illustrative. Test against APIs/domains you manage or a test environment.

### 15.2. Telling curl to follow redirects

~~~bash
curl -L -v --max-redirs 5 'https://example.com/old'
~~~

Key options:

| Option | Purpose |
|---|---|
| **-L** / **--location** | Follow redirects according to curl policy |
| **-v** / **--verbose** | Display connection info and HTTP requests/responses |
| **--max-redirs 5** | Limit the number of redirects followed |
| **-I** | Request headers only, usually via HTTP HEAD |
| **-i** | Display response headers alongside output |

**-I does not mean GET and discard the body**. It can generate a HEAD request, and the server may handle HEAD differently from GET. When debugging GET or POST redirects, do not rely on HEAD results as the sole evidence.

### 15.3. Be careful with POST and curl -L

~~~bash
curl -v -H 'Content-Type: application/json' \
  --data '{"sku":"BK-42"}' \
  'https://example.com/checkout'
~~~

The command above illustrates curl syntax in shells supporting **\** for line continuation. When adding **-L**, curl's redirect behavior with POST depends on the status and curl-specific flags; do not assume from **--data** in the command that every post-redirect request is POST.

In particular, do not use **-X POST** just to "force POST" when exploring redirect behavior: forcing the method with **-X** can produce confusing results if other rules expect conversion to GET on a leg. Read the request line at each hop.

On Windows PowerShell, you can invoke **curl.exe** to avoid confusion with the shell alias.

### 15.4. Illustrative trace example

~~~text
Request 1:
  GET https://docs.example.com/old
Response 1:
  301 Moved Permanently
  Location: /guides/http

Request 2:
  GET https://docs.example.com/guides/http
Response 2:
  302 Found
  Location: https://cdn.example.net/http-guide

Request 3:
  GET https://cdn.example.net/http-guide
Response 3:
  200 OK
  Content-Type: text/html
~~~

From this trace we can conclude:

1. There are **two redirect responses** and **one final 200 response**.
2. The second request stays on the same origin; the third request switches origin.
3. The first Location is a **path-absolute reference**; the second Location is an **absolute URI**.
4. A browser/API client completes this chain only if policy permits following both redirects.
5. You cannot conclude the 200 response has a specific body, is cacheable, or contains certain data without inspecting its headers/body.

### 15.5. What should logs record?

A useful technical trace:

~~~text
requestId     = 8d71...
hop           = 1
requestMethod = GET
requestUrl    = https://docs.example.com/old
status        = 301
location      = /guides/http
resolvedUrl   = https://docs.example.com/guides/http
~~~

For multi-hop chains, also log status, duration, and resolved URL at each hop. **Do not log raw Authorization, Cookie, tokens, or sensitive queries** to uncontrolled logs.

## 16. Common Mistakes When Interpreting Location

| Symptom | Misconception | Correct check |
|---|---|---|
| Received 301 but still on old URL | "The server didn't redirect" | Does the client have follow redirect enabled? Is there a valid Location? |
| Location is **/new** | "This is the backend's internal URL" | Resolve against the **client's request target URI**, not the upstream URL |
| Location is **new** | "Same as /new" | Check base directory and trailing slash |
| Location **?page=2** | "Preserves all old query parameters" | New query usually **replaces** old query during resolution |
| Location **//cdn.example.net/a** | "A path with two slashes" | This is a network-path reference, replacing authority |
| POST gets 302 then GET at target | "Client violated the protocol" | 301/302 has historical compatibility allowing POST→GET conversion |
| POST gets 307 and cannot follow | "307 forces every client to replay the body" | Client may refuse or be unable to replay a body stream |
| 304 Not Modified | "Must take Location to go to a new URL" | 304 is cache validation, not switching target |
| 201 has Location | "Browser must auto-navigate" | 201 indicates resource creation, not a redirect |
| Redirect loop | "URL does not exist" | Check Location chain, scheme/host, proxy TLS, and canonical routes |
| HTTPS switches to HTTP | "Just a URL string change" | This can be a downgrade; check security policy |
| Response Location points to **orders-service:8080** | "Client must use Docker hostname" | Internal URL leaked; need public base URL or proper prefix |
| Old fragment remains after redirect | "The server saw the fragment" | User agent may inherit fragment when Location lacks one |
| Browser reports CORS after redirect | "CORS is a type of 3xx status" | CORS is a Fetch/browser policy for origins/requests/responses |
| Redirect cached even after server fix | "Server still returns old Location" | Check 301/308 caching in browser/proxy/CDN |

### Short diagnostic workflow

1. **Read the original status:** confirm 301, 302, 303, 307, 308, or 304/201.
2. **Read Location accurately:** absolute URI, /path, path, ?query, #fragment, or //authority?
3. **Resolve against the public request target URI** of the request that produced the response, not the backend upstream.
4. **Predict the method/body** of the next request from the status and client policy.
5. **Check whether origin/scheme/port changed;** from there evaluate credentials, cookies, TLS, CORS, and SSRF.
6. **Follow each hop** until reaching a non-redirect response, error, loop, or limit.
7. **Check caches and proxies** if behavior does not match the current server.
8. **Read the final response** including status, headers, and body; do not treat a 3xx response as the final business outcome.

## 17. Practice Exercises with Answers

### Exercise 1 — Reading a simple redirect response

The client calls **GET https://docs.example.com/old** and receives:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
~~~

If the client follows the redirect, what is the target URI?

**Answer:** **https://docs.example.com/new**. Location is a path starting with **/**, resolved against the origin of the original target URI. The client can issue a new GET request to **/new**.

### Exercise 2 — 3xx does not always mean redirect

The client sends a conditional GET and receives **304 Not Modified**. Should 304 be treated as a directive to navigate to another URI?

**Answer:** **No.** 304 serves cache validation; it is not a redirect to a new URI. Do not write logic that "all 3xx must follow Location".

### Exercise 3 — Absolute-path and relative-path Location

Given request URI **https://example.com/a/b**. Distinguish:

~~~text
Location: /c
Location: c
~~~

**Answer:** **/c** is a path from the root, producing **https://example.com/c**; **c** is a relative path, replacing the final segment **b**, producing **https://example.com/a/c**.

### Exercise 4 — Base trailing slash

With **Location: next**, resolve against:

~~~text
A. https://example.com/docs
B. https://example.com/docs/
~~~

**Answer:** A → **https://example.com/next**; B → **https://example.com/docs/next**. Relative references depend on the trailing slash.

### Exercise 5 — ../43 is not 43

The base URI is **https://api.example.com/v1/orders/42**. Where does Location **../43** lead?

**Answer:** **https://api.example.com/v1/43**, not **/v1/orders/43**. To reach a sibling in the **/v1/orders/** directory, use the relative reference **43** in this example.

### Exercise 6 — Query-only Location

The client calls **https://api.example.com/search?q=http&page=1**. The server returns **Location: ?page=2**. What is the target URL?

**Answer:** **https://api.example.com/search?page=2**. The reference's query replaces the original query; **q=http** is not automatically preserved.

### Exercise 7 — Scheme-relative Location

The client calls **https://shop.example.com/a** and receives **Location: //cdn.example.net/b**. What scheme and host does the target URI have?

**Answer:** **https://cdn.example.net/b**. The **https** scheme is inherited from the base; the authority/host changes to **cdn.example.net**.

### Exercise 8 — Inherited fragment

The browser opens **https://docs.example.com/old#setup**. The server returns **301 Location: /new**. What is the post-redirect URL on the browser side?

**Answer:** **https://docs.example.com/new#setup**, per fragment inheritance rules when a 3xx Location lacks a fragment. The new HTTP request target remains **/new**.

### Exercise 9 — New fragment overrides old fragment

Keep the original URL from Exercise 8, but the response returns **Location: /new#overview**. Which fragment does the browser use?

**Answer:** **overview**, because Location has an explicit fragment. The target URL is **https://docs.example.com/new#overview**.

### Exercise 10 — Does an empty fragment differ from a missing fragment?

Compare **Location: /new** and **Location: /new#** when the original URL ends with **#setup**.

**Answer:** **/new** has no fragment, so redirect rules can inherit **#setup**; **/new#** has an empty fragment, so it **does not inherit** the previous fragment.

### Exercise 11 — Does the server see the fragment?

The browser opens **https://example.com/old#install**, receives 302, and finally displays **https://example.com/new#install**. Is there evidence that the server read **install**?

**Answer:** **No.** Fragments are not automatically sent in the HTTP request target; the browser can inherit the fragment under 3xx semantics.

### Exercise 12 — 301 and 308 for POST

A client sends a POST with a body; the server wants to move the endpoint permanently and requires the client **not to change the method** when following the redirect. Is 301 or 308 more appropriate?

**Answer:** **308 Permanent Redirect**, because this status preserves the method when redirecting. With 301, some user agents may convert POST to GET for historical compatibility. You must also check body replay capability and operation safety.

### Exercise 13 — 302 and 307 for PUT

An API receives PUT and wants a temporary redirect while preserving the method. Is 302 or 307 more appropriate?

**Answer:** **307 Temporary Redirect**. It indicates a temporary target without allowing method changes due to redirecting. Whether the client can resend the body still needs to be considered.

### Exercise 14 — POST/Redirect/GET

After successfully receiving a POST that creates an order, the server wants the browser to send a GET to view the receipt. Which redirect response type expresses this intent clearly?

**Answer:** **303 See Other** with Location pointing to the receipt's URI. Clients following the redirect typically perform a retrieval request, separating the write operation from the view operation.

### Exercise 15 — 201 Created differs from 303

~~~http
HTTP/1.1 201 Created
Location: /orders/123
~~~

Should the client treat this as a redirect and automatically send GET to **/orders/123**?

**Answer:** **No.** 201 indicates resource creation; Location identifies the primary newly created resource without turning the response into a 3xx. The client may choose to make a separate GET.

### Exercise 16 — Content-Location

A 200 response has **Content-Location: /orders/123?view=summary**. Is it the same as **302 Location: ...**?

**Answer:** **No.** Content-Location relates to the URI of the representation in the response per HTTP semantics; it is not a redirect directive.

### Exercise 17 — Multi-step redirect

Received chain: **301** from **/old** to **/new**, then **302** from **/new** to **https://cdn.example.net/page**, then **200 OK**. If the entire chain is followed, how many requests are there?

**Answer:** **Three HTTP requests** (excluding any auxiliary requests): one to **/old**, one to **/new**, and one to the URI on the CDN. The first two responses are redirects; the final response is 200.

### Exercise 18 — Redirecting to another origin and Authorization

A client has an **Authorization: Bearer ...** header when calling **api.example.com**, then receives a Location to **other.example.net**. Should the Authorization header be copied verbatim to the new target?

**Answer:** **No.** Cross-origin redirects must follow the client's credentials policy. Blindly copying can leak the token to an untrusted host.

### Exercise 19 — HTTPS down to HTTP

A client is at **https://api.example.com/account** and receives **Location: http://api.example.com/account**. What is the risk?

**Answer:** This switches to a connection not protected by TLS if followed, which may be blocked by client policy and carries a downgrade risk. For APIs requiring HTTPS, reject or handle according to policy.

### Exercise 20 — Cached redirect

The server previously returned **308** for **/old → /new**. The server has been fixed, but the browser still goes straight to **/new**. What should be checked?

**Answer:** The possibility that the redirect was **cached** in the browser, proxy, or CDN under HTTP policy. Inspect cache headers, freshness duration, and actual requests—not just the server's new code.

### Exercise 21 — Location from an internal proxy

The client calls **https://api.example.com/v1/orders/42**; the backend returns **Location: /orders/43**. What URL does the client resolve this to, and what could be the problem?

**Answer:** **https://api.example.com/orders/43**. If the public gateway only exposes the API under **/v1**, the redirect may lack the prefix and return 404. The client does not use the upstream URL as the base.

### Exercise 22 — Multiple Location fields

A response sends two fields:

~~~http
HTTP/1.1 302 Found
Location: /a
Location: /b
~~~

Do clients have a standard rule to "pick the last URL"?

**Answer:** **No.** Location holds a single URI reference, not an arbitrary list of targets. A response with multiple conflicting values is poorly designed; client behavior can vary and must be fixed at the server/proxy.

### Exercise 23 — Open redirect and userinfo

A backend wants to restrict Location to the host **trusted.example**, but only checks that the URL string starts with **https://trusted.example**. Is the URI **https://trusted.example@other.example/a** safe under that check?

**Answer:** **No.** The actual host is **other.example**; the **trusted.example** part before `@` is userinfo. You must parse the URI, check the actual host/scheme/port, and allowlist targets.

### Exercise 24 — SSRF via redirects

A backend allows fetching public URLs, but a response redirects to an internal network URL. Is checking the first URL sufficient?

**Answer:** **Not yet.** You must check **every post-redirect hop** and the connection address per policy; otherwise, automatic following can lead to SSRF.

### Exercise 25 — Java HttpClient Redirect.NEVER

With **HttpClient.Redirect.NEVER**, a GET receives a 302 with Location. Will the library automatically send a GET to Location?

**Answer:** **No**, when using the NEVER policy. The application receives the 302 response and can read Location; if it wants to follow, it must apply its own policy and create a new request.

### Exercise 26 — CORS and redirects

A browser fetch to a cross-origin API receives a 302 to another origin. Can we conclude that as long as status 302 and Location are valid, JavaScript can read the final response?

**Answer:** **No.** The browser also applies redirect mode, CORS, and related policies. An HTTP-valid redirect can still be rejected by Fetch/browser or prevent code from reading the response.

### Exercise 27 — curl -I

Why is **curl -I** not a reliable test for the redirect behavior of GET or POST?

**Answer:** **-I** usually sends an HTTP HEAD request; the server may handle HEAD differently from GET/POST, and method-specific redirect policies may differ. Check the actual method and request line at each hop.

### Exercise 28 — HTTPS loop behind a proxy

The browser called HTTPS, but the gateway forwarded HTTP to the backend. The backend keeps redirecting to the same HTTPS URL. Explain the bug.

**Answer:** The backend fails to recognize the public scheme properly, always assuming the client used HTTP and returning a redirect even though the browser already called HTTPS. Configure where HTTPS redirects are enforced and pass forwarded metadata from a trusted proxy.

### Exercise 29 — Both Status and Location matter

One server returns **201 Created** with a Location, and another returns **303 See Other** with the same Location. Why must an HTTP client not handle them identically?

**Answer:** 201 is the result of creating a resource and does not require following; 303 asks to consider a retrieval request to another URI. **Status determines semantics**, while Location specifies the related URI.

### Exercise 30 — Choosing design principles

An API needs to move a GET from **/old-guide** to **/new-guide** permanently and has a fixed public URL path. What conditions make a 308 appropriate?

**Answer:** The server should return **308 Permanent Redirect** with a valid Location URI reference pointing to **/new-guide** or a verified public URL; ensure the target route exists, creates no loops, handles queries/fragments properly, sets an appropriate cache policy, and considers whether clients follow the redirect. If only redirecting a simple GET, 301 can also work; **308 specifically guarantees no method change**.

## 18. Summary

~~~text
HTTP Request A
    |
    v
3xx Response (appropriate redirect type)
    |
    +-- Status: 301 / 302 / 303 / 307 / 308
    |
    +-- Location: URI reference
    |       |
    |       +-- Absolute URI: https://other.example/new
    |       +-- Root path:    /new
    |       +-- Relative:     ../new
    |       +-- Query:        ?page=2
    |       +-- Fragment:     #intro
    |
    v
Client resolves Location based on the request target URI
    |
    v
Check redirect policy, scheme, origin, credentials,
method/body, cache, and redirect limit
    |
    v
HTTP Request B (if client accepts following)
    |
    v
HTTP Response B (could be another 3xx, or 2xx/4xx/5xx)
~~~

**Location is a URI reference**, not necessarily an absolute URL. For a redirect, the client must resolve it against the **target URI of the request that received the response**, not simply concatenate it with the old URL or an internal upstream URL. A Location starting with **/** differs from a relative path without a slash; **?query** can replace the old query; fragments can be overridden or inherited per 3xx rules.

**Status determines the meaning of the redirect operation.** 301/302 have historical compatibility with POST→GET; 303 points to another resource to view; 307/308 guarantee preserving the method when followed. **304** serves cache validation, while **201 Created + Location** is not a redirect.

When implementing HTTP client-server communication, always inspect the **actual redirect chain**, including every status, Location, method, headers, body, scheme/host/port, cache, and proxy. Do not copy credentials to unknown origins, do not trust Host/Forwarded headers from unauthenticated sources, and do not automatically follow URLs outside policy. These principles ensure accurate redirects, prevent loops, avoid exposing internal addresses, and protect data.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx group, individual statuses 300–308, **Location** field, **Content-Location**, redirect methods, and fragment inheritance.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, resolution, and path/query/fragment resolution.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching redirects, freshness, and Vary.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and HTTP/1.1 message syntax.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and HTTP/2 semantics.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): scheme/host information through reverse proxies.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and resolution in the web environment.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect handling and Fetch/browser policies.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parsing and resolving URI references.
- [Java SE API — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect-following policies.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): creating statuses, Location, and responses in Spring MVC.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--max-redirs**, **--verbose** options.
