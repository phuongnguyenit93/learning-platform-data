# Distinguishing URI, Path, Query String, and Served Resource

## 1. Why Distinguish These Four Concepts?

When a client sends a request to Nginx, the address the user sees, the path portion Nginx uses to select a **location**, the parameter string after the question mark, and the final object served are related concepts, yet they are **not identical**. Confusing them often leads to selecting the wrong location, reading the wrong file, forwarding an incorrect API path, generating an inappropriate cache key, or mishandling query parameters.

In the **NETWORK_PROXY_NGINX** module, distinguishing these concepts is especially important when configuring Nginx as a web server or reverse proxy, combining virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, and extended features such as caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

Consider the URL a user opens in a browser:

~~~text
https://shop.example.test:443/catalog/items/42?lang=vi&view=full#details
~~~

A typical HTTP/1.1 request to Nginx can be represented as follows:

~~~http
GET /catalog/items/42?lang=vi&view=full HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~

Parts to identify:

| Component | Value in Example | Role |
| --- | --- | --- |
| Scheme | **https** | Indicates the access protocol, here HTTPS. |
| Host and port | **shop.example.test:443** | Identifies the destination and contributes to selecting the virtual host on Nginx. |
| URI path | **/catalog/items/42** | Used for location matching and may map to a file or backend route. |
| Query string | **lang=vi&view=full** | Additional data for request processing; does not directly participate in location selection. |
| Fragment | **details** | Used by the browser on the client side; normally not sent in the HTTP request to Nginx. |
| Served resource | Not determined from the URL alone | May be a file, API response, cached content, redirect, or error. |

**Key takeaway:** the client requests a **URI**, while Nginx relies on configuration and actual state to decide how to handle it. You cannot take a URI path and assume by default that it is an absolute path to a file on the server.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish URL/URI, URI path, query string, file path, and served resource.
- Correctly use the variables **$request_uri**, **$uri**, **$args**, **$arg_name**, and **$request_filename**.
- Explain why the query string does not determine location selection yet still affects the returned content.
- Determine file paths with **root**, **alias**, **index**, and **try_files**.
- Predict the URI sent to an upstream with both forms of **proxy_pass** (with and without a URI part).
- Diagnose wrong-route requests, wrong files, 404s, redirects, backend errors, or unsuitable cache keys.

## 2. Definitions: URI, URL, Path, Query, and Resource

### 2.1. What Are URL and URI?

A **URI** (*Uniform Resource Identifier*) is a string used to identify a resource according to URI syntax. A **URL** (*Uniform Resource Locator*) is an identifier containing location information to access a resource, such as an HTTP/HTTPS URL.

Example:

~~~text
Full URL:
https://files.example.test:443/reports/2026/summary.pdf?download=1#page=2

Scheme:          https
Authority:       files.example.test:443
Path:            /reports/2026/summary.pdf
Query:           download=1
Fragment:        page=2
~~~

In a typical HTTP request to a web server, the client sends the **path + query** portion as the request target in origin-form:

~~~http
GET /reports/2026/summary.pdf?download=1 HTTP/1.1
Host: files.example.test
~~~

Nginx does not select a location based on the entire full URL string in the address bar. It selects a **virtual host** based on the listening socket and appropriate host information, and then processes the **URI path** to choose a location. In HTTP/2/HTTP/3, the components are represented by pseudo-headers instead of the HTTP/1.1 request line, but the distinction between path and query still applies.

A **fragment** such as **#page=2** usually does not reach Nginx; it is used by the browser or client application. Therefore, you cannot rely on locations or default access logs to handle client-side fragments.

### 2.2. A URI Path Is Not a Filesystem Path

Compare three strings:

~~~text
URI path requested by client:
  /images/logo.png

File path if using root /srv/www:
  /srv/www/images/logo.png

File path if using alias /srv/shared-images/ at location /images/:
  /srv/shared-images/logo.png
~~~

Both configurations can accept the **same URI path /images/logo.png** yet lead to **two different files**. If a location uses **proxy_pass**, it may not read any local file at all and instead forward the request to a backend.

The word "path" easily causes confusion because there are at least three kinds:

1. **URI path**: the path part in the request, such as **/images/logo.png**.
2. **Filesystem path**: the location on disk of the machine running Nginx, such as **/srv/www/images/logo.png**.
3. **Upstream path**: the path the backend receives after Nginx forwards the request, which may be **/api/users** or **/users** depending on **proxy_pass** and rewrites.

### 2.3. What Is a Query String?

The query is the part after **?** in the URL/request target:

~~~text
/products?category=books&sort=price
         |-------------------------|
                   query

URI path: /products
Query:    category=books&sort=price
~~~

In many applications, the query is interpreted as **key=value** parameters separated by **&**. This is a common usage, though the query itself is a string; parsing it into specific parameters depends on the application or module.

Two requests:

~~~http
GET /products?category=books HTTP/1.1
Host: shop.example.test
~~~

~~~http
GET /products?category=games HTTP/1.1
Host: shop.example.test
~~~

have the **same URI path /products**, so they typically select the same location; however, the backend can return two different product lists.

### 2.4. What Can the "Served Resource" Be?

A URI does not necessarily represent a file on Nginx's disk:

| Handling Method | Example | Source of Response |
| --- | --- | --- |
| Static file | **/assets/app.js** | File mapped by **root** or **alias**. |
| Index page | **/docs/** | May serve **index.html** from the matching directory. |
| Dynamic API | **/api/users?limit=10** | HTTP backend processes and returns JSON. |
| gRPC | A gRPC method over HTTP/2 | gRPC backend selected by **grpc_pass**. |
| WebSocket | **/ws/chat** after upgrade handshake | Application connection running through reverse proxy. |
| Direct response | **/health** | Nginx uses **return** to send content/status. |
| Redirect | **/old** | Nginx returns **301/302/308** with a Location header. |
| Cache hit | **/api/catalog** | Nginx may return a cached response. |
| Error | **/missing** | Nginx returns 404/403/502/504 or a configured error page. |

The **served resource** is the outcome of resolving the request; it is not determined solely by concatenating the URL path with a directory on the machine.

## 3. Steps Nginx Takes to Process a Request

~~~mermaid
flowchart TD
    A["Client sends request<br/>Host, path, and query"]
    B["Select virtual host<br/>listen and host name"]
    C["Normalize URI path<br/>for location matching"]
    D["Select matching location"]
    E{"How does the location handle it?"}
    F["root / alias / try_files<br/>look up file or directory"]
    G["proxy_pass / grpc_pass<br/>forward to upstream"]
    H["return / rewrite / error_page<br/>reply directly or transfer handling"]
    I["Send response, write log"]
    A --> B --> C --> D --> E
    E --> F --> I
    E --> G --> I
    E --> H
    H -->|direct response| I
    H -->|internal redirect| D
~~~

This is a conceptual diagram. A request can go through multiple location selections when there is an **internal redirect**, such as from **rewrite**, **try_files**, **index**, or **error_page**. The initially selected location is not necessarily where the final response is generated.

The decision layers have different responsibilities:

- **Virtual host:** selects the server configuration block by address/port, Host, and related mechanisms such as SNI when using TLS.
- **Location:** classifies the **URI path** and selects the processing rules.
- **Query:** forwarded to the application or referenced through Nginx variables; on its own, it does not change location selection order.
- **Handler:** retrieves a file, serves from cache, calls an upstream, sends an immediate response, or redirects.
- **Response:** the body, status, and headers actually received by the client.

## 4. Nginx Variables That Make the Differences Visible

Nginx provides variables directly related to the request URI:

| Variable | What It Contains | Key Point to Remember |
| --- | --- | --- |
| **$request_uri** | Original request URI, including path and query, as received by Nginx | Preserves the original URI; may differ from **$uri** after internal processing. |
| **$uri** | Current URI path normalized by Nginx | Does not contain query; can change on rewrite/internal redirect. |
| **$document_uri** | Equivalent to **$uri** | Another name for the current URI. |
| **$args** | Current query string, without **?** | Can change if configuration rewrites arguments. |
| **$query_string** | Equivalent to **$args** | Used when referencing the current query. |
| **$arg_name** | Value of the query parameter named **name**, if present | For example **$arg_lang**, **$arg_page**. |
| **$is_args** | **?** if the current query string is non-empty, otherwise an empty string | Useful when concatenating URI and query in certain directives. |
| **$request_filename** | Filesystem path Nginx computes for the request from **root/alias** and the current URI | Does not guarantee the response comes from that file, especially when proxying. |
| **$document_root** | Active root or alias value applied to the request | Not the client's URI path. |

Request example:

~~~http
GET /products/list?lang=vi&page=2 HTTP/1.1
Host: shop.example.test
~~~

Before any rewrite or internal redirect (and assuming no difference from path normalization), the corresponding variables are:

~~~text
$request_uri   = /products/list?lang=vi&page=2
$uri           = /products/list
$args          = lang=vi&page=2
$arg_lang      = vi
$arg_page      = 2
$is_args       = ?
~~~

**$request_uri** helps diagnose the original request string; **$uri** is used to understand the path currently being processed; **$args** represents the current query. A request can keep **$request_uri** unchanged while **$uri** changes after a rewrite.

Note: **$arg_name** is a documentation convention for a variable with a specific parameter name; to read the **lang** parameter, use **$arg_lang**, not **$arg_name** literally expecting Nginx to pick the parameter automatically.

### Logging Example for Observation

~~~nginx
http {
    log_format uri_debug
        'host="$host" request_uri="$request_uri" '
        'uri="$uri" args="$args" status=$status '
        'filename="$request_filename" upstream="$upstream_addr"';

    access_log /var/log/nginx/uri-debug.log uri_debug;

    server {
        listen 8080;
        server_name debug.example.test;

        location = /inspect {
            default_type text/plain;
            return 200 "uri=$uri\nargs=$args\nrequest_uri=$request_uri\n";
        }
    }
}
~~~

Test request:

~~~bash
curl -i -H 'Host: debug.example.test' \
  'http://127.0.0.1:8080/inspect?lang=vi&page=2'
~~~

The **= /inspect** location is still selected even though the request has a query string. The returned variable values reflect the request being processed. Endpoints that return request details should only be used in test environments; do not arbitrarily expose variables/headers that may contain private information.

## 5. Nginx Normalizes the URI Path Before Selecting a Location

Nginx performs location matching based on the **normalized URI path**, rather than literally matching every character of **$request_uri**.

The normalization steps involved include:

- Decoding certain percent-encoded **%XX** characters in the URI.
- Resolving **.** and **..** path segments according to URI rules.
- Merging consecutive **/** slashes if **merge_slashes** is enabled (typically on by default).

Examples to illustrate:

~~~text
Path in request:          /docs/./guides/../intro.html
Normalized path:          /docs/intro.html

Path in request:          /api//v1/users
With merge_slashes on:    /api/v1/users
~~~

Two initial path strings that look different may be processed by Nginx into the same normalized URI path. This matters for regex locations, authorization mechanisms, and file mapping. Do not build security rules merely by searching for raw strings in the URL while ignoring normalization.

**The query string does not participate in location selection.** The requests **/catalog?id=1** and **/catalog?id=2** share the same path **/catalog**. Nevertheless, query values can lead to different responses when handled by Nginx or the backend.

If you need to test exact cases with slashes and path encoding, use a request tool that can preserve the path as-is. For example, **curl --path-as-is** prevents curl from normalizing certain path segments before sending:

~~~bash
curl --path-as-is -i \
  'http://127.0.0.1:8080/docs/./guides/../intro.html'
~~~

Only test this in your test environment. The final outcome also depends on the Nginx configuration and filesystem.

## 6. Selecting a Location by Path, Not by Query

Below is a server illustrating the location types:

~~~nginx
server {
    listen 8080;
    server_name routes.example.test;

    location = /health {
        return 200 "health";
    }

    location ^~ /assets/ {
        return 200 "asset path";
    }

    location /api/ {
        return 200 "api path";
    }

    location ~* \.png$ {
        return 200 "image path";
    }

    location / {
        return 200 "default path";
    }
}
~~~

Nginx selects a location at the same level in this basic order:

1. If an **exact match** with **=** exists, use it immediately.
2. Otherwise, find the **longest prefix** matching the path.
3. If the longest prefix has **^~**, use that prefix without checking regexes at this level.
4. Otherwise, test regex locations in declaration order; the first matching regex is used.
5. If no regex matches, use the longest prefix.

Comparison:

| Request Target | Path Used for Location Selection | Winning Location | Why? |
| --- | --- | --- | --- |
| **/health?verbose=1** | **/health** | **= /health** | Exact match still holds when a query is present. |
| **/assets/logo.png?v=2** | **/assets/logo.png** | **^~ /assets/** | Priority prefix skips image regex. |
| **/api/users?role=admin** | **/api/users** | **/api/** | Longest prefix; query does not change location. |
| **/api/avatar.png?size=64** | **/api/avatar.png** | **~* \.png$** | Image regex matches and /api/ does not use ^~. |
| **/unknown?x=1** | **/unknown** | **/** | Fallback prefix. |

This is the algorithm for locations at the same level. Nginx also supports limited nested locations and named locations like **@backend** for internal redirects, which have additional rules. You do not need to use those features to understand the difference between path and query.

### Common Confusion: /api and /api/

**location /api/** only matches URI paths with the prefix **/api/**, not every string starting with **/api** such as **/apix**. In particular, with certain forwarding directives like **proxy_pass** inside a prefix location ending with **/**, Nginx can automatically redirect a request for **/api** to **/api/** with status 301. If you need separate handling for **/api**, declare an explicit exact location:

~~~nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Writing it explicitly helps configuration readers understand the intent and makes testing easier.

## 7. root and alias: Same URI Path, Different File Paths

When Nginx serves static content, a location can use **root** or **alias** to map a URI path to a path on disk.

### 7.1. root: Appends the Entire URI Path to root

~~~nginx
server {
    listen 8080;
    server_name files.example.test;

    root /srv/www;

    location /docs/ {
        try_files $uri $uri/ =404;
    }
}
~~~

With the request:

~~~text
GET /docs/guide.pdf?download=1
~~~

Nginx uses the path **/docs/guide.pdf** to look up the file:

~~~text
root:             /srv/www
URI path:         /docs/guide.pdf
Expected file:    /srv/www/docs/guide.pdf
Query:            download=1
~~~

**The query is not appended to the filename.** Nginx does not look for a file named **guide.pdf?download=1**. The query can affect the response through other rules, but in this **root + try_files** example it does not change the file location looked up.

If the file does not exist, **try_files** ends with **=404**. If the path matches a directory and index handling applies, the response may be the index page; if there is no index and directory listing is disallowed, you may receive 403. Do not assume every URI ending in **/** is a file.

### 7.2. alias: Replaces the Location Prefix with Another Path

~~~nginx
server {
    listen 8080;
    server_name files.example.test;

    location /downloads/ {
        alias /srv/release-files/;
    }
}
~~~

With the request **/downloads/manual.pdf?lang=vi**:

~~~text
Location prefix:  /downloads/
alias:            /srv/release-files/
Remainder:        manual.pdf
Expected file:    /srv/release-files/manual.pdf
Query:            lang=vi
~~~

**alias** replaces the URI path prefix matched by the location, whereas **root** appends the entire URI path to the root directory. This is the source of many 404 errors when moving data directories while forgetting to adjust the mapping method.

| Configuration | Request Path | File Path Computed by Nginx |
| --- | --- | --- |
| **location /images/ { root /srv/www; }** | /images/logo.png | /srv/www/images/logo.png |
| **location /images/ { alias /srv/shared/; }** | /images/logo.png | /srv/shared/logo.png |
| **location /reports/ { root /data; }** | /reports/2026.pdf | /data/reports/2026.pdf |
| **location /reports/ { alias /data/archive/; }** | /reports/2026.pdf | /data/archive/2026.pdf |

For a prefix location ending with **/**, set the directory **alias** to also end with **/** as in the example to avoid unintended path concatenation. When using **alias** inside a regex location, you must follow specific capture rules. Do not construct alias paths from arbitrary client input.

### 7.3. index and try_files Can Change the URI Being Processed

~~~nginx
server {
    listen 8080;
    root /srv/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

The request **/docs/** can read **/srv/site/docs/index.html** if the directory and index file exist. Selecting an index file can trigger an **internal redirect** to the URI **/docs/index.html**, from which Nginx may search for a location again. When no matching index exists and directory listing is disallowed, the response is typically 403.

A common pattern for a Single Page Application:

~~~nginx
server {
    listen 8080;
    root /srv/spa;

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

When **/dashboard/settings** does not correspond to an existing file or directory, Nginx can internally redirect to **/index.html** to serve the SPA file. The client can still see the URL **/dashboard/settings** in the address bar because this is an **internal redirect**, not an HTTP 301/302 sent to the browser.

Sample configurations need adjustments depending on the application: if there is no index file, if there is a dedicated location for **/index.html**, or if the frontend/router handles it differently, the result also differs.

## 8. Reverse Proxy: The URI the Client Calls May Differ from the URI the Backend Receives

When using **proxy_pass**, the "served resource" can be determined by the backend, while Nginx mainly selects the backend, forwards the request, and returns the response.

Consider an upstream group and two locations:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name api.example.test;

        # A: proxy_pass does NOT contain a trailing URI part.
        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool;
        }

        # B: proxy_pass HAS a trailing "/" URI part.
        location /gateway/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool/;
        }
    }
}
~~~

Compare with ordinary requests without rewrites or variables in proxy_pass:

| URI Requested by Client | Location | proxy_pass Form | URI Backend Typically Receives |
| --- | --- | --- | --- |
| **/api/users?active=1** | /api/ | Without trailing URI | **/api/users?active=1** |
| **/api/orders/7** | /api/ | Without trailing URI | **/api/orders/7** |
| **/gateway/users?active=1** | /gateway/ | With URI **/** | **/users?active=1** |
| **/gateway/orders/7** | /gateway/ | With URI **/** | **/orders/7** |

With **proxy_pass http://api_pool;**, Nginx typically forwards the original request URI if the URI has not been modified. With **proxy_pass http://api_pool/;** in a prefix location, Nginx replaces the normalized URI portion matching the location with **/**, so **/gateway/users** becomes **/users**. The original query is preserved in the typical scenarios in the table.

This is why an application API defining route **/users** can return 404 if Nginx sends **/api/users** because the proxy_pass configuration is missing a trailing **/**, or vice versa. Both forms are valid; the right choice depends on the backend routes.

**Note on exceptions:** when there are rewrites, variables in **proxy_pass**, regex locations, or named locations, the forwarded URI rules may differ. For such configurations, check the appropriate handling and test real requests rather than inferring solely from the **/**.

### Common Error Example

The backend defines the route **GET /users**, but Nginx is configured as:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

When a client calls **GET /api/users**, the backend receives **GET /api/users**, which does not match the route. If the goal is to strip the **/api/** prefix, you can fix it:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
~~~

This case helps distinguish the **public URI**, the **internal URI at the backend**, and the **resource route that the application actually provides**.

## 9. Rewrite and Internal Redirect: $request_uri Differs from $uri

**rewrite** can change the URI being processed by Nginx. Example:

~~~nginx
server {
    listen 8080;
    root /srv/www;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /new/$1 last;
    }

    location /new/ {
        try_files $uri =404;
    }
}
~~~

The client calls:

~~~http
GET /legacy/help.html?lang=vi HTTP/1.1
Host: docs.example.test
~~~

Typical sequence:

1. Nginx receives **$request_uri = /legacy/help.html?lang=vi**.
2. It selects location **/legacy/** by path.
3. **rewrite ... last** changes the URI being processed to **/new/help.html** and restarts location selection.
4. Location **/new/** is selected.
5. With **root /srv/www**, the expected file path is **/srv/www/new/help.html**.
6. Query **lang=vi** is usually preserved if the rewrite does not specify a new query or request stripping the query.

After the rewrite, **$uri** can be **/new/help.html**, while **$request_uri** still records the original URI sent by the client. This distinction is very useful when reading logs to determine which steps a request went through.

**rewrite ... last** usually starts a new location search pass; **rewrite ... break** continues processing inside the current location according to rewrite module rules. Choosing the wrong flag can cause Nginx to use an unexpected set of file/proxy rules.

Another example with **try_files**:

~~~nginx
server {
    listen 8080;
    root /srv/www;

    location / {
        try_files $uri @application;
    }

    location @application {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

If there is no physical file matching **$uri**, Nginx transfers internally to the named location **@application**. The browser never requested a URL containing **@application**: this is an internal handling point name in the configuration, not part of the URI sent by the client.

## 10. How Does the Query String Affect the Resource?

The query string **does not determine the location**, yet it can directly affect the returned result:

| Request | Selected Location | How Might the Resource/Response Differ? |
| --- | --- | --- |
| **/search?q=nginx** | /search | Backend searches for keyword nginx. |
| **/search?q=linux** | /search | Backend searches for keyword linux. |
| **/products?sort=price** | /products | Backend sorts by price. |
| **/products?sort=created_at** | /products | Backend sorts by creation time. |
| **/assets/app.js?v=1** | /assets/ | Usually reads the same app.js file, though caches/CDNs may handle queries differently. |
| **/assets/app.js?v=2** | /assets/ | Same physical file unless other rules apply; may be a different cache key. |

For a reverse proxy, the query is usually forwarded along with the URI the backend receives, unless Nginx is configured to change or strip the query. For static files, the query is not by default part of the filename. Nevertheless, applications, Nginx cache, and CDN layers can treat two URLs with different queries as two separate cache objects.

Nginx provides **$arg_q**, **$arg_page**, and **$arg_parameter_name** variables to access parameters at the configuration level when needed. A logging example in a test environment:

~~~nginx
http {
    log_format search_debug
        'path="$uri" q="$arg_q" args="$args" status=$status';

    server {
        listen 8080;
        access_log /var/log/nginx/search-debug.log search_debug;

        location = /search {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Do not log every query indiscriminately to long-term logging systems. Queries can contain private information, session tokens, or sensitive values; logging must be designed according to the system's data policy.

### Query and Cache Key

An HTTP cache needs a **cache key** that reflects the factors changing the response content. For example, if an API uses the **lang** parameter to choose the language, sharing a cache across all queries can result in returning the wrong language.

When using **proxy_cache**, you need to understand the default key and any custom **proxy_cache_key** configuration; in many standard configurations, the key takes the request URI including the query into account. If you build a key from **$uri** alone, requests **/products?lang=vi** and **/products?lang=en** can use the same key despite different responses. Beyond the query, factors such as authentication, cookies, headers, and cache bypass policies must also be considered.

Only apply caching to appropriate data; do not let a user's private response leak to others because of an overly broad key or policy.

## 11. Comprehensive Hands-On Exercise

Suppose the Nginx machine has the following file structure:

~~~text
/srv/www/
└── docs/
    └── guide.html

/srv/releases/
└── app.zip
~~~

An HTTP backend is listening at **127.0.0.1:3000** and supports the **/users** route.

Test configuration:

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format route_debug
        'request="$request" request_uri="$request_uri" '
        'uri="$uri" args="$args" upstream="$upstream_addr" '
        'status=$status';

    server {
        listen 8080;
        server_name lab.example.test;

        root /srv/www;
        access_log /var/log/nginx/route-debug.log route_debug;

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        location /docs/ {
            try_files $uri =404;
        }

        location /downloads/ {
            alias /srv/releases/;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://127.0.0.1:3000/;
        }

        location / {
            return 404;
        }
    }
}
~~~

### 11.1. Predict Results Before Testing

| Request Target | Location | Processing Target | Expected Outcome |
| --- | --- | --- | --- |
| **/health?details=1** | = /health | Nginx directly | HTTP 200, content **ok**. |
| **/docs/guide.html?lang=vi** | /docs/ | /srv/www/docs/guide.html | Serves file if it exists and is readable. |
| **/docs/missing.html?lang=vi** | /docs/ | /srv/www/docs/missing.html | 404 from **try_files**. |
| **/downloads/app.zip?mirror=1** | /downloads/ | /srv/releases/app.zip | Serves file via alias if it exists. |
| **/api/users?active=1** | /api/ | Backend /users?active=1 | Backend returns the corresponding response. |
| **/unknown?x=1** | / | Nginx directly | HTTP 404. |

Note that the table assumes the backend and described files exist, Nginx has successfully loaded the configuration, and there are no other locations or additional access rules. The backend can still return its own errors or different data.

### 11.2. Testing with curl

~~~bash
# Check syntax before applying changes.
sudo nginx -t

# Send requests via the same IP but with the appropriate Host.
curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/health?details=1'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/docs/guide.html?lang=vi'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/downloads/app.zip?mirror=1'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/api/users?active=1'
~~~

For the executed requests, read the access log to compare **$request_uri**, **$uri**, **$args**, and **$upstream_addr**. On static paths, upstream usually has no value; on API paths, upstream shows which backend was used.

To verify the mapping without a backend or files, you can temporarily test just the **/health** and **/unknown** requests; the remaining branches require provisioning the proper resources in the lab environment.

### 11.3. Self-Explanation Exercises

1. Why does **/health?details=1** still enter the **= /health** location?
2. If you replace **alias /srv/releases/** with **root /srv/releases**, what path will the request **/downloads/app.zip** map to?
3. Why does the query **?lang=vi** not become part of the filename **guide.html**?
4. If you change **proxy_pass http://127.0.0.1:3000/** to **proxy_pass http://127.0.0.1:3000**, what URI will the backend receive for **/api/users?active=1**?
5. After **rewrite ... last**, why can **$uri** and **$request_uri** differ?
6. If a cached page depends on **lang**, what happens when setting the cache key manually using only **$uri**?
7. Why can a 404 status from Nginx have a different cause than a 404 status from the backend?

## 12. Real-World Troubleshooting

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| URIs with different queries always select the same location | Location matches **path**, not query | Compare **$uri** and **$args** in logs. |
| File exists but Nginx returns 404 | Confusing **root** and **alias**, or file path differs from expected | Check mapping against **$request_filename**, file permissions, and error log. |
| Accessing a directory returns 403 | No matching index and directory listing disallowed; could also be permissions | Check **index**, existing files, directory permissions, and error log. |
| API returns 404 even though backend is running | Nginx forwards URI with or without prefix unexpectedly | Compare the two **proxy_pass** forms; observe the request at the backend. |
| **/api** gets redirected to **/api/** | Slash-appending behavior for forwarding prefix locations ending with **/** | Inspect location configuration, status, and Location header. |
| Request is handled by an unexpected location | Regex, **^~**, exact match, URI normalization, or internal redirect | Read all locations in the server and test each request. |
| After rewrite, log shows a different URI from original request | **$uri** changed while **$request_uri** stayed intact | Log both variables simultaneously. |
| Cache returns wrong variant by query | Cache key or cache policy does not consider parameters affecting response | Inspect **proxy_cache_key**, bypass, and cache headers. |
| 502/504 on API path | Backend unavailable, wrong protocol/port, or timeout | Check **$upstream_addr**, **$upstream_status**, error log, and test backend directly. |
| Request has **#fragment** but log does not record fragment | Fragment is client-side only, not sent in ordinary HTTP requests | Inspect actual request in browser network tools. |

Useful commands for environments with Nginx installed:

~~~bash
# Print effective configuration and included parts.
sudo nginx -T

# Check syntax and certain configuration load conditions.
sudo nginx -t

# Observe errors and request paths (paths vary by installation).
sudo tail -f /var/log/nginx/error.log
sudo tail -f /var/log/nginx/route-debug.log
~~~

**nginx -T** can display sensitive configuration data; only share reviewed output. Nginx running in a container may write logs to stdout/stderr instead of files. You do not need to enable logging of all sensitive queries in production just to diagnose a single issue.

## 13. Principles to Remember

- **URI path** is used to select a location; **query string** does not participate in the location matching algorithm, though it can change the application response or caching behavior.
- **$request_uri** represents the original request URI (path and query); **$uri** is the current processed/normalized URI path; **$args** is the current query.
- **A URI path is not a filesystem path.** With **root**, Nginx joins root with the URI path; with **alias**, Nginx replaces the location prefix with the alias path.
- **The served resource is not necessarily a file**: it can come from a backend, cache, direct response, redirect, or error handler.
- **proxy_pass** with or without a trailing URI part can cause the backend to receive different paths. Explicitly verify the route prefix the backend expects.
- **rewrite**, **try_files**, **index**, and **error_page** can cause internal redirects and change the current location/URI without changing the URL in the browser.
- When troubleshooting, inspect in order: **Host → actual path → selected location → URI after rewrite → file or upstream mapping → status/logs**.
