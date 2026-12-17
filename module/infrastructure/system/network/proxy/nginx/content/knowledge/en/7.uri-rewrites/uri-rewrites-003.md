# Choosing Redirect Status Codes: 301, 302, 307, and 308

When a URL address changes, Nginx can instruct a browser or HTTP client **to send a new request to another URL**. Such a response is called an **HTTP redirect**, typically carrying a 3xx status code and a **Location** header. However, the codes 301, 302, 307, and 308 **are not equivalent**. They differ on two critical questions: **whether the new path is a permanent or temporary replacement**, and **whether the client is allowed to change a POST method to GET when following the redirect**.

This difference becomes most visible when Nginx acts as a **web server and reverse proxy** for web interfaces, APIs, and upstream backends. Picking the wrong code can turn a data-submission request into a page-fetch request, drop an API request body, cause clients to keep hitting the old URL due to caching, or trigger HTTP/HTTPS loops. This lesson belongs to the **URI and rewrite** chapter of the **NETWORK_PROXY_NGINX** module; the focus is choosing the right redirect code, writing Nginx configurations, testing with curl, and diagnosing effects on the backend.

## 1. What does a redirect actually do?

Suppose a user visits an old URL:

~~~http
GET /old-products HTTP/1.1
Host: shop.example.test
~~~

Nginx may return:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://shop.example.test/products
Content-Length: 0
~~~

If the client decides to follow the redirect, **the client creates the next request** to the URL in `Location`:

~~~http
GET /products HTTP/1.1
Host: shop.example.test
~~~

The flow is illustrated below:

~~~mermaid
sequenceDiagram
    participant C as Browser / HTTP client
    participant N as Nginx
    participant A as Backend application
    C->>N: GET /old-products
    N-->>C: 301 + Location: /products
    Note over C: Decides whether to follow the redirect
    C->>N: GET /products
    N->>A: proxy_pass /products if configured
    A-->>N: 200 + content
    N-->>C: 200 + content
~~~

In the first step, Nginx can return 301 immediately without **sending a request to the backend**. Thus, the backend may never see the old URI. Redirects differ completely from the following two operations:

| Mechanism | Who creates the next request? | Does the browser URL change? | Example |
| --- | --- | --- | --- |
| **HTTP redirect 3xx + Location** | Client performs it if it agrees to follow | Usually yes | Old URL redirects to new URL |
| **Internal rewrite** using `last`/`break` | Nginx modifies the URI during processing | Not due to internal rewrite | `/old` handled as `/new` within the same Nginx |
| **Reverse proxy** using `proxy_pass` | Nginx sends a request to the backend on behalf of the client | Not solely due to `proxy_pass` | `/api/` forwarded to application upstream |

**A redirect does not transfer data internally at Nginx.** It asks the client to make another request. Whether the client automatically follows `Location` depends on the environment: browsers typically do so automatically, while curl by default does not follow redirects unless the appropriate option is enabled.

## 2. Decision table: permanence and method preservation axes

| Code | HTTP Meaning | Temporary / Permanent | Can POST change to GET? | Requires preserving method and body? | Typical scenario |
| --- | --- | --- | --- | --- | --- |
| **301** | Moved Permanently | **Permanent** | **Possibly**; many clients change POST to GET for historical compatibility | **Not guaranteed** | Web page URL permanently changed, canonical hostname |
| **302** | Found | **Temporary** | **Possibly**; many clients change POST to GET | **Not guaranteed** | Temporary redirect for GET to another page |
| **307** | Temporary Redirect | **Temporary** | **No** | **Yes**; clients automatically following must keep method and body | Temporarily moving an API that needs to preserve POST/PUT/PATCH |
| **308** | Permanent Redirect | **Permanent** | **No** | **Yes**; clients automatically following must keep method and body | Permanently moving an API endpoint or upgrading scheme where method must be kept |

Note on the phrasing **"may change POST to GET"**: for **301 and 302**, the HTTP specification permits user agents to change **POST to GET** when automatically following a redirect, for historical compatibility. This **does not mean every client must change it**, nor that all methods automatically turn into GET. For **307 and 308**, a client automatically following the redirect **must not change the method**; the request payload must be preserved according to the semantics of that redirection.

You can remember this with a two-dimensional matrix:

| | **May change POST to GET** | **Must preserve method** |
| --- | --- | --- |
| **Temporary** | 302 | **307** |
| **Permanent** | 301 | **308** |

The key takeaway is that **URL permanence** and **method/body integrity** are two independent dimensions. Choose the code based on both, not merely on whether the redirect "works" in a browser.

## 3. 301 Moved Permanently — long-term address replacement

**301** announces that a resource has permanently moved to a new URL. It fits when changing a website's path structure, normalizing domain names, or moving a public page to a stable target URL.

Example in Nginx:

~~~nginx
server {
    listen 80;
    server_name old.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

Request **http://old.example.test/catalog?page=2** receives Location **https://shop.example.test/catalog?page=2**. The **$request_uri** variable preserves the path and query string as received by Nginx, so it can be used when preserving path/query during a redirect to the same URL structure on a new hostname.

Another case is moving a specific content page:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;

    location = /old-guide {
        return 301 https://shop.example.test/guides/nginx;
    }
}
~~~

In the second example, if you want to preserve the query string, you must append the corresponding part to the target, such as **$is_args$args**; do not assume every variant of `return` automatically reattaches the old query.

**When to choose 301:**

- An old path is no longer the official address of an HTML page.
- Normalizing **www** to the primary hostname or vice versa as a long-term decision.
- Normalizing slashes, paths, or domains for predominantly GET/HEAD traffic.
- Redirecting HTTP to HTTPS for a GET website once the URL policy is stable.

**Important limitation:** For POST requests, some clients convert POST to GET when following a 301, so the target backend may **not receive the body**. For APIs accepting POST/PUT/PATCH that must keep the method, usually choose **308** if the move is permanent, or **307** if temporary.

301 can also be cached under HTTP semantics unless prevented by cache directives. Browsers or intermediary caches can remember this redirect, making it harder to reverse the change. Therefore, do not use 301 to test an uncertain destination or only for short-term maintenance.

## 4. 302 Found — flexible temporary redirect

**302** indicates that the target address is only a **temporary** choice. Clients should continue treating the original URL as the address to use for future requests, rather than treating `Location` as a permanent replacement URL.

Example:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;

    location = /campaign {
        return 302 https://shop.example.test/campaigns/winter;
    }
}
~~~

Suitable when:

- A promotional page temporarily points to a different campaign page.
- A UI URL is redirected to a temporary display location during testing.
- You want to change the target briefly without declaring the new URL a permanent replacement.

For **POST**, 302 allows clients to convert POST to GET, so **do not rely on 302 to forward a POST payload intact to a new API**. If you want to redirect a POST to a result page via GET after the backend succeeds, the dedicated HTTP code is **303 See Other**; that is the Post/Redirect/Get pattern and differs from needing to preserve the original request.

302 is not treated as a permanent redirect and normally is not heuristically cached by default like 301/308. However, **302 can still be cached when appropriate cache headers are present or according to client policy**, so do not interpret "temporary" as guaranteeing every request will always return to the old server to check again.

## 5. 307 Temporary Redirect — temporary while preserving POST/body

**307** carries a temporary meaning like 302, but adds a clear rule: the client **must not change the method** when automatically following the redirect.

For example, a system is moving an API to a new endpoint during maintenance:

~~~nginx
server {
    listen 80;
    server_name api.example.test;

    location = /v1/submit {
        return 307 https://api.example.test/v2/submit;
    }
}
~~~

Suppose the client sends:

~~~http
POST /v1/submit HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":42}
~~~

Nginx returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.test/v2/submit
~~~

If the client follows 307, the next request remains **POST**, and the submitted content must still be preserved:

~~~http
POST /v2/submit HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":42}
~~~

307 is suitable when:

- An API is **temporarily moved** during maintenance, infrastructure migration, or testing a new flow.
- The client must keep **POST, PUT, PATCH, DELETE** and the body when following the redirect.
- The target changes briefly; the old URL remains the official URL.

A caveat: **preserving the method** does not mean **every client will definitely follow the redirect automatically**. Some HTTP libraries, non-replayable upload streams, or client security policies can prevent automatic redirect following. Replaying the body, especially with large files/streams, must be tested in actual clients.

**307 also does not make a request idempotent.** When performing operations with side effects, the backend needs mechanisms such as idempotency keys, data constraints, or transaction IDs to avoid duplicate processing if retries occur at other layers.

## 6. 308 Permanent Redirect — permanent and must not change method

**308** combines two properties:

1. The resource address has moved **permanently**.
2. When automatically following the redirect, the client **must not convert POST to GET** or drop the request body.

Example of migrating an API version:

~~~nginx
server {
    listen 80;
    server_name api.example.test;

    location = /v1/payments {
        return 308 https://api.example.test/v2/payments;
    }
}
~~~

If a client sends `POST /v1/payments` with a JSON body, 308 indicates that endpoint **/v2/payments** is the long-term destination and method/body must be kept when the client chooses to follow.

**When to choose 308:**

- Changing the URL of an API with write operations where the method must be preserved.
- Long-term path/host/scheme normalization when clients may send non-GET requests.
- Permanently replacing an endpoint with a new one while wanting the semantics of the original request maintained.

**Considerations:** 308 can be cached under HTTP semantics similarly to 301; choose it when you are confident the target is stable. Some older clients or intermediaries may not fully support 308, so check the deployment environment. Modern Nginx supports **return 308**; if running a very old version, verify 308 support and compatibility plans before release.

308 does not force a client to resend a request that the client cannot replay. Especially when redirecting POST across different hosts, clients may apply their own policies regarding `Authorization`, cookies, CORS, or network access permissions. **Guaranteeing the method does not change does not guarantee that sessions, tokens, or credentials are carried across every origin.**

## 7. Choosing a code based on real requirements

Simple decision process:

~~~mermaid
flowchart TD
    A["Need to redirect client to another URL?"] --> B{"Is the target a permanent replacement?"}
    B -->|"Yes"| C{"Need to preserve method/body?"}
    B -->|"No"| D{"Need to preserve method/body?"}
    C -->|"Yes"| E["308 Permanent Redirect"]
    C -->|"No; mainly GET/HEAD"| F["301 Moved Permanently"]
    D -->|"Yes"| G["307 Temporary Redirect"]
    D -->|"No; GET interface"| H["302 Found"]
~~~

| Scenario | Typically suitable code | Explanation |
| --- | --- | --- |
| Old article page permanently moves to new canonical URL | **301** | GET/HEAD, stable canonical target |
| Long-term domain change for content-reading website | **301** | Signals the new URL is the primary address |
| Testing a promo page at another URL for one week | **302** | Temporarily redirects page-fetch requests |
| Temporarily moving an API receiving POST between two endpoints | **307** | Keeps method/body, old URL stays valid long-term |
| Payment API permanently moving to a new path | **308** | Keeps method/body and expresses permanent destination |
| HTTP → HTTPS upgrade for API with POST/PUT/PATCH | **308**, when clients support it and policy is stable | Avoids risk of POST turning into GET during redirect |
| HTTP → HTTPS upgrade for GET/HEAD-only website | **301** or **308** depending on method preservation needs | Must check for redirect loops and canonical domain |
| POST succeeds then sends user to result page via GET | **303 See Other** | Intentionally switches to GET, unlike 307/308 |
| Backend failed or overloaded, no real replacement URL | Usually **do not use redirect** | May need 503/Retry-After or infrastructure handling |

If you cannot confirm the destination is permanent, a temporary redirect is easier to adjust after testing. If the system receives write requests, prioritize understanding the **specific client's behavior** before using 301/302.

## 8. Writing redirects in Nginx: `return` and `rewrite`

### 8.1. Use `return` for explicit redirects

Syntax:

~~~nginx
return <status-code> <destination-url>;
~~~

Examples of redirects tailored to each goal:

~~~nginx
# Old website redirecting to the official domain.
server {
    listen 80;
    server_name old.example.test;
    return 301 https://shop.example.test$request_uri;
}

# A GET path temporarily redirecting to a campaign page.
server {
    listen 80;
    server_name shop.example.test;
    location = /promo {
        return 302 https://shop.example.test/promotions/winter;
    }
}
~~~

Examples of 307 and 308 inside locations of an HTTPS server with proper TLS configuration:

~~~nginx
# Placed inside server { ... } receiving HTTPS requests for api.example.test.
location = /old-upload {
    return 307 https://api.example.test/new-upload;
}

location = /v1/orders {
    return 308 https://api.example.test/v2/orders;
}
~~~

The **return** command can be used inside `server` or `location` in appropriate contexts. For simple redirects, `return` is typically easier to read and less error-prone than `rewrite` with regular expressions.

### 8.2. Use `rewrite` when pattern-based path mapping is needed

Nginx provides the **permanent** and **redirect** flags on the `rewrite` directive:

~~~nginx
# Examples placed inside an appropriate server block.
rewrite ^/old-docs/(.*)$ /docs/$1 permanent;  # 301
rewrite ^/try/(.*)$ /preview/$1 redirect;     # 302
~~~

**permanent** returns **301**; **redirect** returns **302**. These two flags have no equivalents to request 307 or 308. To return 307/308, usually use **return** with the corresponding code; if dynamic path parts need to be preserved, combine **regex location/capture** or a clearly designed routing structure.

~~~nginx
# Inside the server block handling the specified hostname.
location ~ ^/v1/items/(.+)$ {
    return 308 https://api.example.test/v2/items/$1$is_args$args;
}
~~~

In this example, **$1** is the part captured by the regex location from the matched URI; **$is_args$args** preserves the current query string when present. Consider encoded characters in the URI and the actual path structure to avoid creating invalid URLs or redirecting unexpectedly. With rewrite variables, test paths containing encoded spaces, Unicode characters, question marks, and multiple slash segments in a real environment.

### 8.3. Distinguish external redirect from internal rewrite

~~~nginx
# Client receives 301 and must make a new HTTP request.
rewrite ^/old/(.*)$ /new/$1 permanent;

# Nginx changes URI internally and searches for location again.
rewrite ^/old/(.*)$ /new/$1 last;

# Nginx replaces URI and continues processing in current context.
rewrite ^/old/(.*)$ /new/$1 break;
~~~

The **last** and **break** directives in the examples do not generate a 3xx response just because a rewrite occurred. The final result depends on `location`, `proxy_pass`, and subsequent processing directives. If you want to **notify the client to use a new URL**, return an explicit redirect code; if you want to **keep the client URL while changing it inside Nginx**, use an internal rewrite or appropriate `proxy_pass`.

## 9. A lab to observe the method after redirection

The following example separates the redirect-issuing server and target server onto **two ports on localhost**. It only requires Nginx to listen on `127.0.0.1:8097` and `127.0.0.1:8098`; no DNS, HTTPS, or real backend is needed. Place the server blocks in the **http** context of Nginx in a test environment.

~~~nginx
server {
    listen 127.0.0.1:8097;
    server_name _;

    location = /old-301 {
        return 301 http://127.0.0.1:8098/destination;
    }

    location = /old-302 {
        return 302 http://127.0.0.1:8098/destination;
    }

    location = /old-307 {
        return 307 http://127.0.0.1:8098/destination;
    }

    location = /old-308 {
        return 308 http://127.0.0.1:8098/destination;
    }
}

server {
    listen 127.0.0.1:8098;
    server_name _;
    default_type text/plain;

    location = /destination {
        return 200 "destination-method=$request_method\n";
    }
}
~~~

Validate the file and apply it per the lab machine's Nginx management method:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Observe 3xx **without automatically following the redirect**:

~~~bash
curl -i http://127.0.0.1:8097/old-301
curl -i http://127.0.0.1:8097/old-302
curl -i http://127.0.0.1:8097/old-307
curl -i http://127.0.0.1:8097/old-308
~~~

You will see **Location: http://127.0.0.1:8098/destination** along with the corresponding status code. Next, use **-L** to instruct curl to follow the redirect, combined with **-d** to generate a POST:

~~~bash
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-301
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-302
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-307
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-308
~~~

With standard curl behavior, after following the redirect:

| Initial request | Method typically observed at `/destination` | Explanation |
| --- | --- | --- |
| POST to `/old-301` | **GET** | Curl may convert POST to GET when following 301 |
| POST to `/old-302` | **GET** | Curl may convert POST to GET when following 302 |
| POST to `/old-307` | **POST** | 307 requires preserving the method |
| POST to `/old-308` | **POST** | 308 requires preserving the method |

**Do not add `-X POST`** to the lab commands when trying to observe curl's automatic method selection: depending on usage, **-X** can force the method name sent and mislead you about redirect behavior. Meanwhile, **-I** generates a HEAD request, which is useful for inspecting the `Location` header but does not prove what happens with POST. To observe whether the body is also replayed, use a safe echo backend that logs both method and body; the Nginx config above only proves the method at the target.

If a specific client/library follows 301/302 using POST instead of GET, that is not necessarily a client bug: HTTP standards allow that historical compatibility behavior. Base decisions on real tests and system protocol requirements.

## 10. Redirects and caching: why 301/308 are hard to undo

**301 and 308 carry permanent semantics** and are statuses that can be cached under HTTP policy, including under conditions allowing heuristic caching when no explicit expiration info is present. Browsers can continue going straight to the destination URL after previously receiving a permanent redirect.

A typical operational scenario:

1. Nginx returns 301 from `/old` to `/new`.
2. Browsers or caches store the redirect.
3. You edit the config so `/old` returns 200 or redirects to `/newer`.
4. Some clients keep going to `/new` using the cached redirect instead of asking Nginx again as you expected.

Therefore, before deploying 301/308 at scale, confirm the domain, scheme, path, and destination backend behavior are stable. During testing, use unique URLs per test run or a fresh client to reduce cache interference. **Clearing cache in one client does not clear cache across all clients/CDNs.**

Temporary redirects 302/307 **do not by default signify the new URL is permanent**, though they can be cached if the response includes appropriate headers. If you must restrict caching during a trial redirect period, review **Cache-Control** policy and check it across Nginx, CDN, and client. Do not rely solely on the status code to claim caching is completely disabled.

Example of a temporary redirect with a no-store response policy:

~~~nginx
location = /temporary-info {
    add_header Cache-Control "no-store" always;
    return 302 https://shop.example.test/announcements;
}
~~~

Do not apply this policy mechanically to every redirect: caching permanent redirects can be helpful to reduce requests and improve performance. The decision factors are **how likely the target is to change** and **how clients store redirect information**.

## 11. HTTP → HTTPS: choose 301 or 308?

Nginx is often used as the HTTPS entry point or behind a TLS termination layer. Redirecting HTTP to HTTPS is a major use case for redirects:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

For websites using mostly **GET/HEAD**, 301 is a common choice to standardize the HTTPS URL long-term. If the same endpoint receives **POST/PUT/PATCH** and clients must preserve the method when following the redirect, **308** expresses that requirement more explicitly:

~~~nginx
server {
    listen 80;
    server_name api.example.test;
    return 308 https://api.example.test$request_uri;
}
~~~

However, **an HTTPS redirect does not replace clients actively using HTTPS from the start**. If a client already sent a POST containing secrets to an **http://** URL, the initial request may have traversed an unencrypted network before Nginx returned the redirect. For accounts, tokens, or payments, design HTTPS URLs at the source, apply appropriate HSTS policies for browsers where suitable, and do not rely on redirects to protect data already sent over HTTP.

### 11.1. Loops when a CDN or load balancer sits in front

The topology may look like:

~~~text
Browser --HTTPS--> CDN/LB --internal HTTP--> Nginx --HTTP--> Backend
~~~

If Nginx always sees requests arriving via internal HTTP and unconditionally redirects to HTTPS, the browser can repeatedly be sent to the same HTTPS URL, travel through the CDN/LB to Nginx over HTTP again, and create a **redirect loop**. Identify the TLS termination point, HTTPS policy between layers, and trusted forwarding headers. Do not trust an arbitrary **X-Forwarded-Proto** sent directly by a client, as it can be spoofed.

Canonical redirect placement should be agreed upon across the CDN/LB, Nginx, and backend to prevent multiple layers from issuing conflicting redirects.

## 12. Safe redirects with Host, query, and cross-origin

### 12.1. Avoid constructing redirect URLs from uncontrolled client data

The following configuration is quite common:

~~~nginx
return 301 https://$host$request_uri;
~~~

However, **$host** is a name derived from the request or fallback per Nginx rules. When a system accepts many arbitrary Hosts, using it directly to build `Location` can yield unexpected results. If you want to route all traffic to **one canonical hostname**, explicitly configure the target:

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

The example above blocks Hosts not matching the intended virtual host and redirects the official Host. Apply similar checks for IPv6, HTTPS ports, and valid aliases of the system.

### 12.2. Do not turn a return URL parameter into an open redirect

Risky example:

~~~nginx
# Do not use directly with unverified parameters.
location = /go {
    return 302 $arg_next;
}
~~~

A client can pass **?next=https://untrusted.example/** and cause Nginx to return a `Location` pointing to an untrusted value. An **open redirect** can be used to spoof login flows or send users to malicious sites under the guise of a trusted domain.

The solution is to accept only target URLs from an allowlist or strictly validated relative paths, and consider handling complex rules in the backend. In Nginx, you can use `map` with fixed target values, but do not assume simple string checks suffice for arbitrary URLs.

### 12.3. Redirecting to another origin can affect authentication

When `Location` points to a different hostname or scheme:

- Clients may omit cookies due to domain/path scope or `SameSite`.
- HTTP libraries may not forward the `Authorization` header to the new origin.
- JavaScript `fetch` or browsers may encounter **CORS**, preflight, or credential mode constraints.
- Redirecting POST to an untrusted origin can leak the body if the client follows automatically.

Therefore, 307/308 preserve **method/body**, but **do not promise to keep every security header** and do not guarantee a cross-origin request will be accepted by the client.

## 13. Redirects in APIs: be careful with retries and request bodies

For write APIs, distinguish three operations:

| Operation | Who decides? | Risk to manage |
| --- | --- | --- |
| **307/308 Redirect** | Nginx or backend returns `Location`; client chooses whether to follow | Client sends method/body to target URL; stream may not be replayable |
| **Retry on timeout/error** | Client, proxy, or library depending on config | May repeat an operation with side effects |
| **Idempotency** | Backend and data layer | Ensures the same logical request does not create duplicate business outcomes |

For example, in payments, a POST may have reached backend A and been processed even if the client lost connection before receiving a response. If the client retries after a timeout or redirect, preserving POST does not prevent double-charging. The backend needs **idempotency keys**, unique constraints, transaction status checks, and proper recovery mechanisms.

If you must relocate an API endpoint, test with:

1. **Real clients** (browsers, mobile apps, CLIs, HTTP SDKs).
2. **Real methods**: POST, PUT, PATCH, and requests with bodies.
3. **Large/streaming bodies** that clients might be unable to replay.
4. **Authentication and CORS** when switching to another origin.
5. **Multi-hop redirect chains**: avoid 307 → 302 where method preservation is lost in a later step.

For WebSocket, gRPC, or streaming protocols, do not infer from standard HTTP curl experiments that every client will automatically follow 3xx like a browser. Nginx needs appropriate proxy/upgrade or `grpc_pass` configurations; redirecting these streams depends on protocol and specific client support.

## 14. Debugging redirects in Nginx

Common symptoms:

| Symptom | Possibility | Verification step |
| --- | --- | --- |
| API POST arrives at target as GET | 301/302 was used and client chose to convert POST to GET | Inspect intermediate 3xx status, check method at backend |
| New URL was only for testing but clients keep going there | 301/308 was cached | Check client/CDN cache, `Location`, and cache policy |
| Client does not follow 307/308 | Client disabled auto-follow, lacks support, or body is not replayable | Inspect HTTP library config, `Location` response, and client errors |
| Redirect repeats continuously | HTTP↔HTTPS or multiple conflicting redirect layers | Use `curl -v -L --max-redirs` and inspect the `Location` chain |
| URL loses query string | `return`/`rewrite` constructed target without carrying query | Check `$request_uri`, `$is_args$args`, and generated URL |
| Client lands on unfamiliar domain | Used `$host` or unvalidated target parameter | Check `Host` and `Location` configuration |
| HTTP becomes HTTPS but token already leaked on first hop | Client sent sensitive info over initial HTTP | Fix URL at source, HTTPS/HSTS, and secret policy |
| 404 after redirect | Target missing, wrong route, or incorrect slash handling | Call the URL in `Location` directly; check `server_name`/`location`/`upstream` |
| 502 after redirect | New request reaches the right host but target backend fails | Check access/error logs, upstream, and backend |
| API works when called directly but fails through redirect | Body/method/headers or CORS changed across one or more hops | Compare initial request with request reaching target backend |

### 14.1. View the 3xx response before following

~~~bash
curl -i http://127.0.0.1:8097/old-308
~~~

Observe **status** and **Location**. This curl command does not automatically follow redirects.

### 14.2. View the full redirect chain

~~~bash
curl -v -L --max-redirs 10 https://shop.example.test/old-path
~~~

Correlate each 3xx response with the subsequent URL. If the chain spans multiple layers (CDN, Nginx, backend), identify which layer returned which code and `Location`. **-v** may print sensitive headers to the terminal; redact `Authorization`, cookies, and personal data before sharing logs.

### 14.3. Log essential routing information

Example in the **http** context:

~~~nginx
log_format redirect_trace
    '"$request" status=$status host="$host" '
    'request_uri="$request_uri" sent_location="$sent_http_location" '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';

access_log /var/log/nginx/redirect-trace.log redirect_trace;
~~~

**$sent_http_location** is the actual `Location` Nginx sent in the response (if any); **$upstream_addr** may be empty if Nginx directly returned 3xx without calling a backend. If the backend returned 3xx through the proxy, also inspect **$upstream_status**. This distinguishes **redirects generated by Nginx** from **redirects generated by the backend**.

For configuration changes, verify with **nginx -t** then **reload**, and test from a client with a clean cache state. Nginx may log a successful redirect while the client declines to follow due to policy, or the target backend may still return an error: inspect all hops completely.

## 15. Code-selection exercises and practice

### Scenario A — Move an article to a new URL

The path **/articles/nginx-intro** will be permanently replaced by **/guides/nginx-intro**, serving a public HTML page. Propose a redirect code, write an Nginx location, and explain the impact of caching for users who previously visited the old URL.

**Hint:** **301**, because the GET content URI changes permanently. Configuration can use **location =** with **return 301** to the new URL. After release, rollback may be affected by cached redirects.

### Scenario B — UI using a temporary promotional page

For one week, the URL **/promo** redirects to **/winter-sale**; after that week, `/promo` will display the old content again. Users visit via GET. Which code do you choose? Why not use 301 just because it also shows the right page?

**Hint:** **302** expresses a temporary target. For a target that may change quickly, also review the appropriate cache policy.

### Scenario C — Temporarily move a data import API

A mobile app sends **POST /api/v1/import** with a large JSON payload. During server migration, the new endpoint **/api/v2/import** is only temporary. The app must preserve POST and the body. Which code do you choose and what needs testing in the SDK?

**Hint:** **307**. Beyond the method, test whether the body stream is replayable, whether authentication remains valid at the destination, and whether the client follows redirects automatically.

### Scenario D — Permanently migrate an order placement API

**POST /v1/orders** is permanently replaced by **POST /v2/orders**. Clients follow redirects automatically and the backend must receive the exact method and payload. Which code do you choose? If the client loses connectivity after the backend processes the request but before receiving the response, what mechanism prevents duplicate orders?

**Hint:** **308**; the backend still needs **idempotency** and data protection mechanisms, because redirects do not solve business-level retry issues.

### Scenario E — HTTPS and a front proxy

Clients connect over HTTPS to a CDN; the CDN uses internal HTTP to call Nginx. Nginx has a rule that always redirects to **https://shop.example.test$request_uri**. Users hit a redirect loop.

Draw the path through CDN/Nginx and propose where canonical HTTPS should be handled, how to detect the external scheme via a trusted proxy, and why an arbitrary `X-Forwarded-Proto` should not be trusted.

### Scenario F — Testing with curl

Using the lab in Section 9, predict the final method when sending POST to `/old-301`, `/old-302`, `/old-307`, and `/old-308`. Then test each with **curl -i -L -d**. Why can **-X POST** produce misleading test results?

### Self-check questions

1. What are the two independent dimensions when choosing among 301, 302, 307, and 308?
2. Which code indicates a permanent redirect while preserving POST/body?
3. Which code fits a temporary redirect for an API accepting PATCH?
4. Why can a POST via 301/302 arrive at the backend as GET?
5. Which redirects can be cached and how does this affect rollbacks?
6. Distinguish **return 301** from **rewrite ... last** and **proxy_pass**.
7. Which status codes do the **permanent** and **redirect** flags in `rewrite` correspond to?
8. Why should you not use **return 302 $arg_next** directly with user-supplied parameters?
9. Do 307/308 guarantee that `Authorization`/cookies are carried across origins?
10. Why does an HTTP-to-HTTPS redirect not protect a POST body already sent on the initial HTTP connection?
11. When curl reports a final 200, how do you know whether an earlier redirect occurred and whether the body/method may have changed?
12. In a system with a CDN, what should you check if clients are stuck in a 301/308 loop?

When configuring Nginx, determine beforehand **whether the destination URL is a permanent replacement** and **whether the client is allowed to convert POST to GET**. From there choose **301 = permanent, may convert POST; 302 = temporary, may convert POST; 307 = temporary, keep method; 308 = permanent, keep method**. After declaring `return` or `rewrite`, always check `Location`, the redirect chain, the method at the backend, caching behavior, and TLS termination points so URL changes do not alter business semantics unexpectedly.
