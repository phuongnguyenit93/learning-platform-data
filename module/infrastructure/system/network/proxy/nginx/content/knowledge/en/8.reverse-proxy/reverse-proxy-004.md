# Replacing the /api Prefix and Preserving Paths When Forwarding to Upstream

When Nginx sits in front of an application, the path **called by the browser** is not necessarily the path **received by the backend**. For example, a client sends **GET /api/orders/42**, while the backend may be designed to handle **/api/orders/42** or only **/orders/42**. Both architectures are valid; what matters is that the reverse proxy configuration forwards the exact URI the backend expects.

In Nginx, a single **/** at the end of **proxy_pass** can determine whether the **/api/** prefix is preserved or stripped. This is a common cause of API 404 errors, misrouted requests to other services, unexpected query string behavior, or access controls failing to apply as intended. This lesson belongs to the **Reverse proxy** chapter of the **NETWORK_PROXY_NGINX** module, focusing on **how to preserve or replace path prefixes when proxying to an upstream**. This knowledge also underpins implementing virtual hosts, locations, load balancing, HTTPS, caching, WebSocket, gRPC, rate limiting, logging, and troubleshooting in front of backends.

## 1. Two URIs to Distinguish

Suppose an e-commerce application has a public entry point:

~~~text
Client:   https://shop.example.test/api/orders/42?view=full
Nginx:    listen 443 ssl; location /api/ { ... }
Upstream: http://10.0.1.11:8080
~~~

There are two ways to organize the backend router:

| Design | URI Client Sends to Nginx | URI Backend Expects to Receive |
| --- | --- | --- |
| **Preserve public prefix** | /api/orders/42?view=full | /api/orders/42?view=full |
| **Strip prefix at proxy** | /api/orders/42?view=full | /orders/42?view=full |

In the first approach, the backend registers routes with the **/api** prefix. In the second approach, Nginx uses **/api/** to dispatch among multiple services, while the backend only knows the **/orders/42** route. Neither is universally right for every project: you must align the **path contract** between the API provider and the proxy configuration.

~~~mermaid
flowchart LR
    C["Client<br/>GET /api/orders/42"] --> N{"Nginx<br/>location /api/"}
    N -->|"proxy_pass without URI"| K["Backend receives<br/>/api/orders/42"]
    N -->|"proxy_pass ending with /"| B["Backend receives<br/>/orders/42"]
    K --> R1["Router with /api prefix"]
    B --> R2["Router without /api prefix"]
~~~

**proxy_pass is not an HTTP redirect.** When proxy_pass forwards a request to the backend, the URL displayed in the browser does not change just because Nginx alters the URI behind it. The client usually only sees the response Nginx returns. True HTTP redirects use status 301/302/307/308 with Location, asking the client to issue another request.

## 2. Core Principle of proxy_pass

Consider a standard **prefix location**, with no rewrite modifying the URI:

~~~nginx
upstream api_backend {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://api_backend;
    }
}
~~~

Here, **http://api_backend** specifies the scheme and upstream name, **with no URI part** after the hostname. Nginx sends the backend the original URI requested by the client, provided the request has not had its URI modified internally:

~~~text
Client:  /api/orders/42?view=full
Backend: /api/orders/42?view=full
~~~

If you change **just one line**:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Then the trailing **/** in **http://api_backend/** is the **URI part** of proxy_pass. With prefix location **/api/**, Nginx replaces the matched prefix on the normalized URI with the **/** URI of proxy_pass:

~~~text
Client:  /api/orders/42?view=full
Backend: /orders/42?view=full
~~~

These are two **mutually exclusive** configurations; do not declare two location /api/ blocks in one server block. Whenever API errors appear right after adding or removing a trailing slash on proxy_pass, compare the actual path at the backend before concluding the backend is broken.

### 2.1. Distinguishing "No URI" from "URI Equal to /"

| Configuration | Upstream Part Declared | Has URI Part in proxy_pass? | Result for /api/orders |
| --- | --- | --- | --- |
| proxy_pass http://api_backend; | scheme + upstream | **No** | /api/orders |
| proxy_pass http://api_backend/; | scheme + upstream + **/** | **Yes** | /orders |
| proxy_pass http://api_backend/api/; | scheme + upstream + **/api/** | **Yes** | /api/orders |
| proxy_pass http://api_backend/v2/; | scheme + upstream + **/v2/** | **Yes** | /v2/orders |

The three rows with a URI part follow the rule of **replacing the /api/ prefix** with the new URI. For instance, **/v2/** replaces **/api/** so a client calling **/api/orders** sends **/v2/orders** to the backend.

This rule applies to **normal prefix locations** when Nginx can determine the URI portion to replace. It has important exceptions in **regex locations, named locations, rewrite ... break, and variable-based proxy_pass**, covered later.

### 2.2. Formula When a URI Part Is Present

With prefix location **/api/** and proxy_pass with URI **/v2/**:

~~~text
Normalized URI before proxy:
    /api/orders/42

Matched location prefix:
    /api/

Remaining part:
    orders/42

proxy_pass URI:
    /v2/

URI sent to backend:
    /v2/orders/42
~~~

Nginx does not arbitrarily "chop four characters `/api`" and concatenate strings. It replaces the **URI portion matching the location** with the **URI specified in proxy_pass**. That is why trailing slashes in both location and proxy_pass matter so much.

## 3. Path and Query String Comparison Table

Suppose all four configurations below are used **one at a time**, not duplicated in the same server block:

~~~nginx
# A — Preserve client URI, no URI part in proxy_pass.
location /api/ {
    proxy_pass http://api_backend;
}

# B — Strip /api/ prefix using URI /.
location /api/ {
    proxy_pass http://api_backend/;
}

# C — Keep prefix via replacement of /api/ with /api/.
location /api/ {
    proxy_pass http://api_backend/api/;
}

# D — Change /api/ prefix to /service/v1/.
location /api/ {
    proxy_pass http://api_backend/service/v1/;
}
~~~

| Request to Nginx | A: no URI | B: URI / | C: URI /api/ | D: URI /service/v1/ |
| --- | --- | --- | --- | --- |
| /api/orders | /api/orders | /orders | /api/orders | /service/v1/orders |
| /api/orders/42 | /api/orders/42 | /orders/42 | /api/orders/42 | /service/v1/orders/42 |
| /api/ | /api/ | / | /api/ | /service/v1/ |
| /api/orders?limit=10 | /api/orders?limit=10 | /orders?limit=10 | /api/orders?limit=10 | /service/v1/orders?limit=10 |
| /api/v1/items/7?lang=vi&page=2 | /api/v1/items/7?lang=vi&page=2 | /v1/items/7?lang=vi&page=2 | /api/v1/items/7?lang=vi&page=2 | /service/v1/v1/items/7?lang=vi&page=2 |

The table assumes standard URIs without rewrites, unusual character encoding, or slashes needing normalization. In those cases, URI forwarding when proxy_pass has a URI part can differ from forwarding the client's raw URI.

**Query strings** are not matched by location. With standard proxy_pass configurations like those above, Nginx forwards parameters such as **?limit=10** or **?lang=vi&page=2** to the upstream by default. If you explicitly construct a URI with a query or use rewrites that modify args, review the additional rules rather than applying the table mechanically.

## 4. Distinguishing /api and /api/ at the Prefix Boundary

A subtle mistake occurs when a client calls **/api** (without a trailing slash after the prefix), while the location is declared as **/api/**:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

As a string match, **/api/** is not a prefix of **/api**. However, Nginx has a special rule: when a prefix location ends with **/** and is handled by **proxy_pass** (as well as certain similar upstream directives), a request to the exact path **missing the trailing slash** typically receives a **301** redirect to the path with the slash. Therefore:

~~~text
GET /api       -> may return 301 Location: /api/
GET /api/      -> backend receives / when using proxy_pass http://api_backend/
GET /api/users -> backend receives /users
~~~

To define the URL contract explicitly, add an **exact location**:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://api_backend/;
}
~~~

In this example, the exact location enforces **/api → /api/** normalization with **308**, allowing clients to follow the redirect without changing the method. This can help APIs receiving POSTs; however, clients must support following 308 and replaying the body if needed. Alternatively, you can handle /api directly or return an explicit 404 depending on design.

**Do not use location /api as a drop-in replacement for location /api/** without checking prefix boundaries. A **location /api** block also matches paths like **/apiv2** and **/apiary** since they begin with the string **/api**, potentially routing unintended requests to the API.

### 4.1. Prefix Locations Can Be Bypassed by Regex

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}

location ~* \.(js|css|json)$ {
    root /srv/www;
}
~~~

A request to **/api/orders.json** can match the static-file regex instead of the **/api/** prefix, causing Nginx to look for a file in **/srv/www** and return 404. If the requirement is that every **/api/** request be proxied, consider using:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}
~~~

**^~** takes effect when this is the **longest matching prefix** during location selection; if a longer prefix exists with different configuration, review the full location algorithm. Selecting the wrong location is a 404 root cause independent of proxy_pass prefix replacement.

## 5. Lab: Two Proxy Ports and One Echo Backend

To observe firsthand which path the backend actually receives, you can use **Nginx itself as a simulated backend**: one server returns the method and URI it receives, while two others proxy to it with different proxy_pass configurations.

This lab only requires a running Nginx instance in a **practice environment** permitted to open localhost ports **18080**, **18081**, and **18082**. The following server blocks and upstream are placed **directly in the http context** (such as a configuration file included inside http). Do not nest an extra http { ... } block inside a file already included in http.

~~~nginx
# Lab upstream group, pointing to the echo server.
upstream lab_echo {
    server 127.0.0.1:18081;
}

# Simulated backend: reports what it received from Nginx.
server {
    listen 127.0.0.1:18081;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "method=$request_method\nrequest_uri=$request_uri\nuri=$uri\nargs=$args\n";
    }
}

# Proxy A: no URI part in proxy_pass => preserves original URI.
server {
    listen 127.0.0.1:18080;
    server_name _;

    location /api/ {
        proxy_pass http://lab_echo;
    }
}

# Proxy B: URI part / => replaces /api/ prefix with /.
server {
    listen 127.0.0.1:18082;
    server_name _;

    location /api/ {
        proxy_pass http://lab_echo/;
    }
}
~~~

After saving the configuration in a file actually loaded by Nginx, validate and reload the proper instance:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

If Nginx is managed by systemd and the unit supports reload, you can use **sudo systemctl reload nginx** instead of sending a direct signal. **nginx -t** only checks syntax and resources Nginx validates; it does not prove lab ports are unblocked or the backend can receive requests.

### 5.1. Same URL Path, Different Ports to Compare

~~~bash
# No URI in proxy_pass: keeps prefix.
curl -i 'http://127.0.0.1:18080/api/orders/42?view=full'

# URI / in proxy_pass: strips prefix.
curl -i 'http://127.0.0.1:18082/api/orders/42?view=full'
~~~

Expected output in the body returned by the echo server:

~~~text
# Port 18080:
method=GET
request_uri=/api/orders/42?view=full
uri=/api/orders/42
args=view=full

# Port 18082:
method=GET
request_uri=/orders/42?view=full
uri=/orders/42
args=view=full
~~~

**Observation:** the client requests **/api/orders/42** on both ports, yet the echo server receives two different URIs. On Proxy B, the prefix replacement occurs inside Nginx; there is no HTTP 3xx merely because proxy_pass has a trailing slash.

### 5.2. Testing POST with Body

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -d '{"id":42}' \
  'http://127.0.0.1:18080/api/orders?source=app'

curl -i -X POST \
  -H 'Content-Type: application/json' \
  -d '{"id":42}' \
  'http://127.0.0.1:18082/api/orders?source=app'
~~~

The echo server shows both requests still use **POST**; only the path changes from **/api/orders** to **/orders** on Proxy B. The lab mock does not read and print the body content, but with normal proxy_pass, the request body is forwarded by Nginx to the upstream unless other directives alter or block it. A 404 caused by replacing the path incorrectly does not mean POST turned into GET.

### 5.3. Testing /api Without a Slash

~~~bash
curl -i http://127.0.0.1:18080/api
curl -i http://127.0.0.1:18082/api
~~~

Observe the status and **Location** header in the response, then call **/api/**. Prefix locations with a trailing slash and proxy_pass typically cause Nginx to return a **301** redirect from **/api** to **/api/**, as explained in Section 4. To avoid unexpected redirects, declare an exact location and define an explicit policy.

### 5.4. Testing URI Encoding and Normalization

In an additional test, you can compare URIs such as **/api/a%2Fb**, **/api//orders**, or **/api/./orders**. In Nginx, proxy_pass **without a URI part and without rewrites** usually forwards the original URI to the upstream, whereas **with a URI part** it uses the URI already normalized by Nginx before replacing the prefix. Results can therefore differ not only in /api/ but also in how encoded characters are represented.

~~~bash
curl -i --path-as-is 'http://127.0.0.1:18080/api//orders'
curl -i --path-as-is 'http://127.0.0.1:18082/api//orders'
~~~

**--path-as-is** prevents curl from normalizing certain path components before sending; it does not disable URI processing inside Nginx. Output depends on **merge_slashes** and active URI normalization rules. Never design an API contract around unusual URL forms without verifying both proxy and backend.

## 6. How Does Nginx Handle Original URI, Normalized URI, and Query?

Two variables are critical when debugging:

| Variable | Meaning |
| --- | --- |
| **$request_uri** | Original URI sent by the client to Nginx, including query string; typically unchanged by internal rewrites |
| **$uri** | Nginx's **current normalized** URI; may change during rewrite, index, or internal redirect |
| **$args** | Current query string; may be modified by rewrites or other directives |
| **$is_args** | **?** when $args is non-empty, otherwise empty |

Example client request:

~~~text
/api/products/42?lang=vi&detail=full
~~~

Under normal conditions:

~~~text
$request_uri = /api/products/42?lang=vi&detail=full
$uri         = /api/products/42
$args        = lang=vi&detail=full
$is_args     = ?
~~~

**Location matching** evaluates the normalized URI, not the query string. With a prefix location and a URI-bearing proxy_pass, prefix replacement is also performed on the **normalized URI**, followed by forwarding the corresponding args. With a no-URI proxy_pass, Nginx normally forwards the URI as sent by the client, **if the request has not had its URI modified during processing**.

### 6.1. "Preserving the Path" Has Multiple Levels

In practice, operators may say "keep the path intact" in three different senses:

1. **Preserve route structure:** the backend still receives **/api/orders** instead of **/orders**.
2. **Preserve the query string too:** the backend still receives **?lang=vi&detail=full**.
3. **Preserve raw URI representation:** matters for encodings like **%2F**, repeated slashes, or escape sequence casing.

**proxy_pass http://api_backend** is usually the right choice to keep the client's **original URI** when there are no rewrites. **proxy_pass http://api_backend/api/** can preserve the **/api/** route structure, yet still performs prefix replacement on the normalized URI, so it must not be assumed to always be **byte-for-byte identical** to omitting the URI.

If backend and proxy normalize differently, align encode/decode conventions, test special paths, and never rely on URI alteration to bypass authentication/authorization. Nginx may perform steps such as decoding escapes, resolving **.**, **..**, and collapsing repeated slashes when **merge_slashes on** (the default).

### 6.2. Query Strings Are Not Part of Location

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Two requests:

~~~text
/api/search?q=nginx&page=1
/api/search?q=proxy&page=2
~~~

both match **location /api/** and the backend receives, respectively:

~~~text
/search?q=nginx&page=1
/search?q=proxy&page=2
~~~

Do not arbitrarily append **$args** to proxy_pass when Nginx already forwards queries by default, as doing so can produce invalid queries or duplicate parameters when combined with other variables. If you need to change the query, clarify the rewrite rule, query in the target URI, and test each case.

## 7. Rewrites Can Alter Normal proxy_pass Rules

Consider the location:

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 break;
    proxy_pass http://api_backend;
}
~~~

For **/api/orders/42?view=full**, **rewrite ... break** changes the current URI to **/internal/orders/42**, then continues processing inside the current location. Because proxy_pass **has no URI part**, Nginx forwards the **modified URI** to the backend:

~~~text
Client:  /api/orders/42?view=full
Rewrite: /internal/orders/42
Backend: /internal/orders/42?view=full
~~~

If a rewrite modifies the URI with **break** and request processing continues in the same proxied location, any URI declared in proxy_pass (if present) **is ignored** under Nginx's special rule. Therefore, it is best to use **proxy_pass without a URI part** in this pattern and verify the URI actually sent.

### 7.1. Distinguishing last from break

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 last;
}

location /internal/ {
    proxy_pass http://api_backend;
}
~~~

**last** restarts the location lookup with the new URI **/internal/...**. The request may be handled inside **location /internal/** instead of location /api/. Any regex locations or access/rate-limit policies on /internal/ can also take effect. **break** stops the rewrite loop and continues processing in the current context without triggering a new location lookup from that rewrite directive.

This is why you cannot look at a single proxy_pass line alone to conclude with certainty which URI the backend receives when a configuration contains rewrite, try_files, error_page, or internal redirects.

### 7.2. Query Strings During Rewrite

Example:

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /v2/$1 break;
    proxy_pass http://api_backend;
}
~~~

Request **/api/items?limit=10** normally translates to **/v2/items?limit=10**, because the original query string is kept when the rewrite replacement does not specify a new query. If the replacement adds new parameters, the old query may be appended; if you intentionally end the replacement with **?**, Nginx drops the old query per rewrite syntax. Thoroughly test query cases before changing production API routes.

## 8. Regex Locations, Named Locations, and Variable-Based proxy_pass

Not every location has a fixed prefix for Nginx to know which URI segment to replace.

### 8.1. Regex Location

~~~nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://api_backend;
}
~~~

Here, **location** is a regex, so Nginx has no fixed URI prefix segment to replace under the URI-bearing **proxy_pass http://api_backend/** rule. Therefore, inside a regex location, you must normally use **proxy_pass without a URI part**. Writing **proxy_pass http://api_backend/** with a trailing slash in this case may be rejected by Nginx because it cannot determine the portion to replace.

To preserve or change an API prefix inside a regex location, carefully review URI rewriting with no-URI proxy_pass, or restructure into explicit prefix locations if possible.

### 8.2. Named Location

~~~nginx
upstream api_backend {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8090;
    root /srv/site;

    location / {
        try_files $uri @backend;
    }

    location @backend {
        proxy_pass http://api_backend;
    }
}
~~~

**@backend** is a named location invoked only by internal routing, not a prefix matched directly from a user URL. Because no replaceable prefix can be determined in the usual prefix sense, **proxy_pass** inside a named location also normally uses the **no-URI** form.

### 8.3. proxy_pass with Variables

Example using a variable to pick a target, placing directives inside a valid **location**:

~~~nginx
# Syntax illustration only; in real environments DNS/allowlist management is required.
location /dynamic/ {
    set $dynamic_target "http://127.0.0.1:9000";
    proxy_pass $dynamic_target;
}
~~~

When variables are used in **proxy_pass**, URI rules differ: if a URI is specified in the variable-expanded proxy_pass value, that URI can be passed **verbatim instead of the original URI**, rather than performing standard location prefix replacement. Do not extrapolate from the simple **proxy_pass http://api_backend/** example to every variable-constructed proxy_pass.

With dynamic DNS targets, Nginx may require configuring a resolver and appropriate upstream selection policies. Never let client parameters arbitrarily dictate backend hostnames or URLs, as that can lead to unintended internal network access (SSRF). In this learning module, prefer **static upstreams** and clear prefix locations for initial lessons.

## 9. Coordinating with Virtual Hosts, Upstreams, and Headers

The path of a request to an API typically looks like:

~~~mermaid
flowchart LR
    C["Client<br/>/api/orders/42"] --> S["Nginx server block<br/>shop.example.test"]
    S --> L["location ^~ /api/"]
    L -->|"proxy_pass http://api_backend/"| U["upstream api_backend"]
    U --> B1["Backend A<br/>/orders/42"]
    U --> B2["Backend B<br/>/orders/42"]
    B1 --> D[("Database")]
    B2 --> D
~~~

Here is a fuller illustrative configuration, placing upstream in the **http** context and locations inside **server**:

~~~nginx
upstream api_backend {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop.crt;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;

    location ^~ /api/ {
        # Backend routes from /orders, /users ...; strip /api/ at the proxy.
        proxy_pass http://api_backend/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

**Separated responsibilities:**

- **server_name/listen/TLS** decide where and by what protocol Nginx receives requests.
- **location ^~ /api/** selects the API branch and prevents static regexes from overriding the prefix when it is the longest prefix.
- **proxy_pass http://api_backend/** decides to **strip /api/** from the URI sent to the backend.
- **upstream api_backend** decides the pool of instances receiving requests, separate from URI replacement rules.
- **proxy_set_header** passes domain, IP, and scheme context; these headers **do not alter the URI** the way a URI-bearing proxy_pass does.

If the backend needs to keep **/api/**, change only one line to **proxy_pass http://api_backend;**, while ensuring the backend actually defines the corresponding routes. The backend should not guess routes from Host or X-Forwarded-Proto to mask path configuration mismatches.

### 9.1. URI Part and Host Are Not Directly Coupled

If Nginx does not set Host when proxying, the Host sent upstream may default based on **$proxy_host**. In the configuration above, **proxy_set_header Host $host** explicitly passes the domain the client used to reach Nginx (as Nginx resolves that variable). This is needed when the backend routes or builds absolute URLs using the public hostname, but **does not control whether /api/ is stripped**.

X-Forwarded-For and client-supplied headers may contain untrustworthy information. Backends should only trust client/proxy metadata when intermediate proxies are known and protected; never treat headers as proof of user authentication.

### 9.2. Frontend HTTPS and Backend HTTPS

**proxy_pass http://api_backend/** uses HTTP on the Nginx → backend hop, even when clients reach Nginx via HTTPS. If the downstream hop requires TLS security, design and configure **HTTPS to upstream**, verifying certificates under an appropriate policy. Choosing HTTP or HTTPS upstream **does not change URI prefix replacement rules**.

If Nginx sits behind a TLS-terminating CDN/load balancer, Nginx may see scheme **http** on the internal hop. When forwarding X-Forwarded-Proto, identify the trusted proxy layer and external scheme clearly to prevent the backend from generating wrong redirects or HTTPS loops.

## 10. Caution Around Locations, Security, and Caching

A routing error can go far beyond "the API returns 404":

| Scenario | Risk | How to Avoid |
| --- | --- | --- |
| /api/admin/users rewritten to /admin/users | Backend router hits a different route than expected | Align API prefixes, test authorization on every route |
| location /api bypassed by regex \.json$ | Request enters static files or unintended cache branch | Verify location algorithm; use ^~ where appropriate |
| /api instead of /api/ | Unexpected 301 redirect; POST may change to GET depending on client | Use exact location and 307/308 policy or handle /api explicitly |
| Proxy cache enabled on /api/ for private data | May store and replay another user's data if cache key/policy is wrong | Configure caching based on data type, permissions, and proper headers |
| Proxy and backend normalize URIs differently | Auth or path checks across two layers may disagree | Test encoding, slashes, dot-segments, and protected routes |
| External URI allowed to reach arbitrary backends | Can expose internal services or unauthorized destinations | Restrict dynamic proxy_pass, keep allowlists, block direct backend access |

**Nginx handles HTTP routing; the backend handles authentication, authorization, and business data validation.** Even if a client sends the right path, the backend must still verify the user is permitted to access that record. Changing a prefix in Nginx never substitutes for backend resource checks.

Reverse proxy caching, rate limiting, logging, and WebSocket settings are typically configured inside locations. If a different location wins the match, those directives may not apply as intended. Before debugging proxy_pass, confirm the request actually entered the desired location.

For WebSocket, forwarded requests also require proper Upgrade/Connection headers. For gRPC, Nginx uses **grpc_pass** with the corresponding protocol; **do not mechanically apply standard HTTP proxy_pass trailing-slash habits to grpc_pass**.

## 11. Diagnosing: Which Path Did the Backend Actually Receive?

When 404s occur or requests reach the wrong backend, investigate in this order:

1. **Which URL did the client call?** Record method, Host, raw path, query string, and scheme.
2. **Did it hit the right server block?** Check listen/Host and any upstream proxies/CDNs in front.
3. **Did it hit the right location?** Check exact match, longest prefix, ^~, and regexes that could override it.
4. **Does proxy_pass have a URI part?** Compare **http://backend** with **http://backend/**.
5. **Are there rewrite/try_files/internal redirects?** They can modify the current URI or pick a different location.
6. **Which URI did the backend actually receive?** Check backend router/access logs or run the echo lab.
7. **Only then examine business logic:** routes, authorization, database, application, or upstream errors.

### 11.1. Nginx Logs and Backend Logs Complement Each Other

An Nginx log format can be placed in the **http** context:

~~~nginx
log_format proxy_path
    '"$request" request_uri="$request_uri" uri="$uri" '
    'host="$host" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_id="$request_id"';

access_log /var/log/nginx/proxy-path.log proxy_path;
~~~

**$request_uri** shows the original client-sent URI, **$uri** is Nginx's current URI, **$upstream_addr** shows which upstream was contacted, and **$upstream_status** shows the HTTP code from upstream (if any). Nginx **has no standard universal $upstream_uri variable** displaying the exact URI sent upstream in all cases. To be sure of the path string received by the backend, log it on the backend or use an echo service like in the lab.

You can add a request ID:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
    proxy_set_header X-Request-ID $request_id;
}
~~~

The backend logs X-Request-ID alongside request path and method to correlate logs. Avoid writing cookies, Authorization headers, personal data, or secret-bearing request bodies into access logs.

### 11.2. Using curl to Compare URLs and Methods

~~~bash
# Test the proxy entry point directly, using the environment's domain/address.
curl -i 'https://shop.example.test/api/orders/42?view=full'

# Test a POST request, verifying the backend receives POST at the target route.
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -d '{"orderId":42}' \
  'https://shop.example.test/api/orders'

# Inspect Location if there is a redirect /api -> /api/.
curl -i 'https://shop.example.test/api'
~~~

The domain **shop.example.test** here is illustrative. Only run curl when the environment has DNS/certificates configured; never skip TLS verification to hide errors. With a backend reachable inside a test network, compare requests through Nginx against direct requests at the exact path the backend is designed to accept.

### 11.3. Interpreting Common Errors

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| **404** only for /api/orders.json | Static-file regex location captured the request | Trace location match, check regex and ^~ |
| **404** for all /api/... while backend is running | proxy_pass unintentionally added or stripped /api/ | Echo URI/backend access log, check trailing / |
| **301** for /api, while /api/ works | Prefix proxy auto-trailing-slash rule | Check exact location and Location header |
| **405** at backend | Route exists but wrong method, or hit wrong route | Compare method, path, and redirects in the chain |
| **502 Bad Gateway** | Nginx failed to connect upstream or received invalid upstream response | Error log, port/backend, don't just tweak URI |
| **504 Gateway Timeout** | Nginx waited on upstream past the timeout | Timeouts, backend latency, and DB queries |
| Query lost or duplicated | Rewrite or variable-based proxy_pass misassembled query | Check $request_uri, $args, URL received by backend |
| Images/static files sent to backend | Wrong location prefix/regex or try_files | URI matching, root/alias, proxy_pass |
| Private route behaves strangely via differently encoded URIs | Proxy and backend apply different normalization | Inspect path/encoding, backend auth |

A request does not automatically turn into GET just because Nginx translates **/api/orders** to **/orders** via proxy_pass. If the method changes, investigate **301/302 redirects** or client behavior, rewrites, or other middleware instead of blaming proxy_pass's trailing slash.

## 12. Practice Exercises

### Scenario A — Backend Only Has `/orders`

Clients must call **https://shop.example.test/api/orders**. The backend only provides **GET /orders** and **POST /orders**.

**Task:** write an Nginx location forwarding to upstream **api_backend** so the backend receives **/orders** for both methods. Explain the meaning of the trailing slash and predict the path when calling **/api/orders/42?view=full**.

Suggested configuration:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}
~~~

The backend receives **/orders** and **/orders/42?view=full**; Nginx does not turn POST into GET during normal proxying.

### Scenario B — Backend Already Has `/api` Prefix

The backend API has routes **/api/users** and **/api/orders**. After adding **proxy_pass http://api_backend/**, every browser request to /api/... returns 404.

**Task:** fix one configuration line to preserve the client URI when there is no rewrite. Explain why **proxy_pass http://api_backend** has a different meaning from **proxy_pass http://api_backend/**.

### Scenario C — Client Calls `/api` Without Trailing Slash

The application has an endpoint handling **POST /api/**. A browser sends **POST /api**, Nginx returns **301**, and a client follows the redirect with GET, causing the backend to return **405**.

**Task:** write **location = /api** to handle the slashless URL explicitly. If redirecting while preserving method/body for a permanent URL change, which 3xx code is appropriate? What capability must the client have when following the redirect?

Hint: use **308** when the canonical URL is a permanent replacement and you want to preserve the method. You can also design /api to be handled directly if the API contract requires avoiding redirects.

### Scenario D — Only `.json` Routes Return 404

Nginx has **location /api/** proxying to the app and **location ~* \.json$** using root for static files. **/api/orders** works, but **/api/orders.json** returns 404.

**Task:** explain the location selection algorithm, test with **^~ /api/**, and explain why changing the trailing slash in proxy_pass will not fix this error.

### Scenario E — Rewrite Stripping Prefix

Requirement: client calls **/api/v1/orders**, while backend receives **/internal/v2/orders**. Write a location using **rewrite ... break** and **proxy_pass without a URI part**. Predict the result when the client sends **?page=2**, then contrast the effect of **last** when jumping to another location.

### Scenario F — Lab Comparing Encoding/Normalization

Run the two proxies from Section 5 lab with URIs **/api//orders**, **/api/a%2Fb**, and a query string. Observe **request_uri** and **uri** at the echo backend. Explain why preserving route structure does not mean preserving the raw URI representation.

### Self-Check Questions

1. With **location /api/**, what URI does the backend receive when using **proxy_pass http://backend**?
2. With the same location, what URI does the backend receive when changed to **proxy_pass http://backend/**?
3. Why does **proxy_pass http://backend/api/** differ from **proxy_pass http://backend** even though both can yield the same path in normal cases?
4. If the location is **/api/** and proxy_pass has URI **/v2/**, and the client calls **/api/orders/42**, what does the backend receive?
5. Why must **/api** and **/api/** be handled explicitly in some APIs that accept POST?
6. Does the query string participate in location matching? How is it normally handled during standard proxy_pass?
7. How does **$request_uri** differ from **$uri** after an internal rewrite?
8. When a rewrite uses **break** inside the same proxied location, how is the URI part of proxy_pass handled?
9. Why must regex locations normally use proxy_pass **without a URI part**?
10. How can you verify with certainty which URI the upstream received if Nginx has no universal $upstream_uri variable?
11. How can a static-file regex alter routing outcomes for /api/...?
12. If standard proxying turns POST /api/orders into POST /orders, does proxy_pass itself change the HTTP method?

When configuring a reverse proxy, start from **the routes the backend actually accepts**, then define the public URI you want to expose. With prefix location **/api/**, **proxy_pass http://backend** usually preserves the original URI, whereas **proxy_pass http://backend/** replaces **/api/** with **/**. Then verify slashless URLs, query strings, rewrites, regex locations, and URI normalization; finally cross-check with logs or a backend echo. Doing so ensures accurate prefix replacement, protects the API contract, and significantly reduces troubleshooting time in front of upstreams.
