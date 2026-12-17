# Comparing proxy_pass With and Without a URI Using Verification Requests

Two Nginx configurations can differ by a single slash yet send requests to the backend with different URIs. **proxy_pass http://app_backend;** without a URI component preserves the request URI according to Nginx's rules; whereas **proxy_pass http://app_backend/;** includes a slash as a URI component, so Nginx replaces the part of the URI matching the location prefix with that slash.

Without verification, applications can receive duplicated prefixes like **/api/api/users**, lose a required backend prefix, or receive an unexpected URI. These bugs often appear after changing a location, adding a trailing slash to proxy_pass, or moving a route to another upstream.

This lab sets up a simple echo backend, configures three locations with three forms of proxy_pass, sends requests with paths and query strings, and compares the URIs actually received by the backend. Afterward, you test missing trailing slashes, rewritten URIs, and regex locations to understand the limits of the replacement rule.

## 1. Objectives and Prerequisites

After completing this lab, you will be able to:

- Explain the difference between proxy_pass with a URI and without a URI.
- Predict the upstream URI from a location/proxy_pass pair.
- Verify results using real requests and backend responses.
- Understand the role of trailing slashes in locations and proxy_pass.
- Distinguish the original request URI, normalized URI, and query string.
- Recognize how rewrites, regex locations, and named locations affect proxy_pass usage.
- Fix duplicated-prefix or stripped-prefix routing bugs without inadvertently altering query strings.
- Validate configuration with nginx -t before reloading.

Prerequisites: server blocks, location prefixes, upstreams, proxy_pass, curl, and reading Nginx configurations. The lesson uses internal HTTP to focus on URI transformations; when applying this to real systems, preserve the TLS, Host, and forwarded header settings of your deployment architecture.

## 2. Rules to Verify

### 2.1. proxy_pass Without a URI

When proxy_pass specifies only the scheme, hostname, and port/upstream without a URI part:

~~~nginx
location /api/ {
    proxy_pass http://app_backend;
}
~~~

With request:

~~~http
GET /api/users?id=7 HTTP/1.1
Host: app.example.com
~~~

Nginx forwards the request to the upstream with URI **/api/users?id=7** provided the URI was not modified earlier. The **/api/** prefix remains in the forwarded URI.

When handling an unaltered request, the URI is forwarded in the original form sent by the client. If the URI was changed during processing, the forwarding rule uses the normalized URI according to the corresponding rewrite behavior.

### 2.2. proxy_pass With a URI

When proxy_pass includes a URI part after the hostname/upstream:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/;
}
~~~

The part of the request URI matching the location prefix is replaced with the URI written in proxy_pass. For request **/api/users?id=7**, **/api/** is replaced with **/**, so the upstream receives:

~~~http
GET /users?id=7 HTTP/1.1
~~~

If using target URI **/internal/**:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/internal/;
}
~~~

then request **/api/users?id=7** is transformed into **/internal/users?id=7**.

### 2.3. Core Comparison Table

| Location | proxy_pass | Expected Upstream URI |
|---|---|---|
| /keep/ | http://app_backend | /keep/users?id=7 |
| /strip/ | http://app_backend/ | /users?id=7 |
| /map/ | http://app_backend/internal/ | /internal/users?id=7 |

Query string **id=7** is preserved in these examples because proxy_pass does not specify a new query string.

The URI part in proxy_pass replaces the URI portion matched by the location. It does not simply "prepend a prefix" to the entire request. To predict the result accurately, inspect both the location prefix and the target URI.

### 2.4. The Trailing Slash Is Part of the URI

The following configurations are not equivalent:

~~~nginx
location /api/ {
    proxy_pass http://app_backend;
}
~~~

and:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/;
}
~~~

In the first example, proxy_pass has no URI. In the second, the target URI is **/**. One slash alters the URI transformation rule.

When a location prefix ends with a slash and the request is handled by proxy_pass or certain corresponding proxy directives, Nginx has special behavior: a request matching the exact prefix without the trailing slash typically receives a 301 redirect adding the trailing slash. For example, location **/api/** may redirect **/api** to **/api/**.

Do not arbitrarily add or remove trailing slashes to "make it look nice". Predict the upstream URI and test requests both with and without the trailing slash.

## 3. Preparing the Test Environment

The lab uses Docker Compose with two Nginx containers:

- **backend:** Nginx echoing back the URI it receives.
- **proxy:** front-facing Nginx with three locations using the three forms of proxy_pass.

Create a working directory:

~~~text
nginx-proxy-pass-lab/
  compose.yaml
  backend.conf
  proxy.conf
~~~

Do not mount configurations into a production Nginx system. Run the lab in a separate local or staging environment.

### 3.1. File compose.yaml

~~~yaml
services:
  backend:
    image: nginx:stable-alpine
    volumes:
      - ./backend.conf:/etc/nginx/conf.d/default.conf:ro
    expose:
      - "8080"

  proxy:
    image: nginx:stable-alpine
    depends_on:
      - backend
    ports:
      - "8080:80"
    volumes:
      - ./proxy.conf:/etc/nginx/conf.d/default.conf:ro
~~~

Compose creates an isolated network so the **proxy** service reaches backend via DNS service name **backend**. Host port 8080 maps to port 80 on proxy. Backend only exposes its port within the Compose network and does not publish directly to the host.

The **nginx:stable-alpine** tag makes the lab easy to run across machines, though it may change over time. When exact reproducibility is required, record the image digest or pin an image version approved by your QA/testing team.

### 3.2. File backend.conf

~~~nginx
server {
    listen 8080;
    server_name _;

    default_type text/plain;

    location / {
        return 200 "request_uri=$request_uri | uri=$uri | args=$args | host=$host";
    }
}
~~~

The backend performs no business logic. It returns these variables:

- **$request_uri:** the request URI received by the backend, including the query string.
- **$uri:** the current Nginx-normalized URI, excluding the query string.
- **$args:** the current query string.
- **$host:** the host seen by the backend.

This response directly reveals the path forwarded by the proxy. If needed, you can also check the backend's access log for cross-verification.

### 3.3. File proxy.conf

~~~nginx
upstream echo_backend {
    server backend:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;

    location /keep/ {
        proxy_pass http://echo_backend;
    }

    location /strip/ {
        proxy_pass http://echo_backend/;
    }

    location /map/ {
        proxy_pass http://echo_backend/internal/;
    }
}
~~~

The three locations share the same prefix structure, differing only in the URI part of proxy_pass:

- **/keep/** declares no target URI, so it keeps the prefix.
- **/strip/** declares target URI **/**, so it replaces the prefix with root.
- **/map/** declares target URI **/internal/**, so it replaces the prefix with the new path.

The **proxy_set_header Host $host** directive is placed in the server context so all three locations send the same Host to the backend. Do not declare extra per-location proxy_set_header directives in this lesson, as same-type directives in child contexts have inheritance rules that must be accounted for.

## 4. Starting Up and Checking Syntax

In the directory containing compose.yaml, run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Confirm both services are running. Validate the configuration inside each container:

~~~bash
docker compose exec backend nginx -t
docker compose exec proxy nginx -t
~~~

Check logs if containers fail to start:

~~~bash
docker compose logs backend
docker compose logs proxy
~~~

If Docker Compose cannot find the configuration files, check filenames, current working directory, and bind mounts. On Windows, mount paths and file permissions may depend on how Docker Desktop shares folders.

Do not proceed with request testing if the Nginx proxy has not started or nginx -t reports errors. Fix the errors first, then re-run the checks.

## 5. Experiment 1: proxy_pass Without a URI

Send a request to location **/keep/**:

~~~bash
curl -i "http://127.0.0.1:8080/keep/users?id=7"
~~~

Expected response body:

~~~text
request_uri=/keep/users?id=7 | uri=/keep/users | args=id=7 | host=127.0.0.1
~~~

The backend receives the full **/keep/** prefix. Query string **id=7** is also preserved.

Record the results:

| Field | Observed Value |
|---|---|
| Client-sent URI | /keep/users?id=7 |
| Selected location | /keep/ |
| Does proxy_pass have a URI? | No |
| Backend-received URI | /keep/users?id=7 |
| Query string | id=7 |

If the backend receives **/keep/users?id=7**, the outcome matches the rule for proxy_pass without a URI.

## 6. Experiment 2: proxy_pass With a Slash URI

Send a request to location **/strip/**:

~~~bash
curl -i "http://127.0.0.1:8080/strip/users?id=7"
~~~

Expected response body:

~~~text
request_uri=/users?id=7 | uri=/users | args=id=7 | host=127.0.0.1
~~~

The **/strip/** prefix is replaced by the **/** URI in proxy_pass. The backend receives only **/users?id=7**.

Record the results:

| Field | Observed Value |
|---|---|
| Client-sent URI | /strip/users?id=7 |
| Selected location | /strip/ |
| URI in proxy_pass | / |
| Backend-received URI | /users?id=7 |
| Query string | id=7 |

This pattern is commonly used when a public prefix at Nginx should be stripped before reaching the application. For example, the client calls **/api/users**, while the backend only exposes route **/users**.

## 7. Experiment 3: Replacing a Prefix With Another URI

Send a request to location **/map/**:

~~~bash
curl -i "http://127.0.0.1:8080/map/users?id=7"
~~~

Expected response body:

~~~text
request_uri=/internal/users?id=7 | uri=/internal/users | args=id=7 | host=127.0.0.1
~~~

The **/map/** prefix is replaced with **/internal/**. The backend receives **/internal/users?id=7**.

Record the results:

| Field | Observed Value |
|---|---|
| Client-sent URI | /map/users?id=7 |
| Selected location | /map/ |
| URI in proxy_pass | /internal/ |
| Backend-received URI | /internal/users?id=7 |
| Query string | id=7 |

This pattern is useful when the public route differs from the application's internal route. Align the mapping between Nginx and the backend so you do not create duplicate routes or forward to the wrong endpoint.

## 8. Comparing Results Across All Three Experiments

| Client Request | Location | proxy_pass | Backend Received |
|---|---|---|---|
| /keep/users?id=7 | /keep/ | http://echo_backend | /keep/users?id=7 |
| /strip/users?id=7 | /strip/ | http://echo_backend/ | /users?id=7 |
| /map/users?id=7 | /map/ | http://echo_backend/internal/ | /internal/users?id=7 |

Answer these questions:

1. Which case preserves the client-sent prefix?
2. Which case removes the prefix?
3. Which case replaces the prefix with another path?
4. Does the query string change?
5. If the backend only defines route **/users**, which location fits?
6. If the backend defines route **/internal/users**, which location fits?

Do not draw conclusions from the location name alone. The URI sent to the upstream depends on both location matching and the URI in proxy_pass.

## 9. Testing Location Trailing Slashes

Send a request without a trailing slash:

~~~bash
curl -i "http://127.0.0.1:8080/keep"
~~~

Because the config has prefix location **/keep/** and the request is handled by proxy_pass, Nginx may return **301** with a Location adding the trailing slash:

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://127.0.0.1:8080/keep/
~~~

Test similarly:

~~~bash
curl -i "http://127.0.0.1:8080/strip"
curl -i "http://127.0.0.1:8080/map"
~~~

Observe the status and Location. You can use the **-L** flag if you want curl to follow redirects automatically:

~~~bash
curl -i -L "http://127.0.0.1:8080/keep"
~~~

This redirect is special behavior for prefix locations ending in a slash when paired with proxy_pass and certain other proxy directives. If you need a specific policy for URIs without a trailing slash, declare a corresponding exact location instead of assuming the prefix location will behave as desired.

For instance, you can declare explicitly:

~~~nginx
location = /keep {
    return 301 /keep/;
}

location /keep/ {
    proxy_pass http://echo_backend;
}
~~~

With that, behavior for **/keep** is explicitly stated. Only add the exact location if this is your intended routing policy.

## 10. Testing Query Strings

Query strings do not participate in selecting prefix locations. They are usually preserved when proxy_pass replaces the path portion as in the examples above.

Test multiple parameters:

~~~bash
curl -i "http://127.0.0.1:8080/map/users?role=admin&page=2&sort=name"
~~~

The backend is expected to receive:

~~~text
request_uri=/internal/users?role=admin&page=2&sort=name | uri=/internal/users | args=role=admin&page=2&sort=name | host=127.0.0.1
~~~

Test a request without a query:

~~~bash
curl -i "http://127.0.0.1:8080/map/users"
~~~

The backend receives **/internal/users** and an empty **$args**.

In this lesson proxy_pass specifies no new query string, so the original parameters are kept. When proxy_pass has a URI with its own parameters or a rewrite rule alters args, rules may differ; check directive documentation and test with concrete requests instead of guessing.

## 11. Testing Rewritten URIs

When a request URI is modified by rewrite inside a location using the **break** flag, proxy_pass handling differs from standard prefix replacement.

Add an experimental location to the proxy server block:

~~~nginx
location /rewrite/ {
    rewrite ^/rewrite/(.*)$ /v2/$1 break;
    proxy_pass http://echo_backend/ignored/;
}
~~~

Validate syntax and reload:

~~~bash
docker compose exec proxy nginx -t
docker compose exec proxy nginx -s reload
~~~

Send a request:

~~~bash
curl -i "http://127.0.0.1:8080/rewrite/users?id=7"
~~~

Because rewrite changed the URI to **/v2/users** with **break**, the URI written in proxy_pass is ignored; Nginx forwards the modified URI to the upstream. The backend is expected to receive:

~~~text
request_uri=/v2/users?id=7 | uri=/v2/users | args=id=7 | host=127.0.0.1
~~~

This is an important exception: do not assume every proxy_pass with a URI always replaces the location prefix the same way. When rewriting URIs with break, check the final URI after rewrite.

If the **last** flag is used, Nginx re-runs location matching with the new URI. Behavior then depends on the newly selected location and its proxy_pass. Create a separate test if your system uses rewrite last.

## 12. Regex Locations and Named Locations

Inside regex locations or named locations, Nginx cannot always determine the URI prefix to replace the same way it does with prefix locations. Therefore, when using these locations, **proxy_pass should be declared without a URI**.

Example regex location:

~~~nginx
location ~ ^/files/(.*)$ {
    proxy_pass http://echo_backend;
}
~~~

Do not use the replacement-URI form like this inside a regex location:

~~~nginx
location ~ ^/files/(.*)$ {
    proxy_pass http://echo_backend/archive/;
}
~~~

The second form is incompatible with proxy_pass replacement-URI rules in regex locations because there is no fixed prefix to determine what to replace. If URI mapping is needed, use a controlled rewrite followed by proxy_pass without a URI, or switch to a suitable prefix location.

Named locations also require care:

~~~nginx
location @fallback {
    proxy_pass http://echo_backend;
}
~~~

Do not include a URI in proxy_pass within a named location. Ensure the target URI is already set before jumping to the named location.

## 13. Testing Common Bugs: Duplicated Prefixes or Missing Routes

Suppose the backend defines route **/api/users**, while Nginx has:

~~~nginx
location /api/ {
    proxy_pass http://echo_backend/api/;
}
~~~

Request **/api/users** has prefix **/api/** replaced by **/api/**, so the backend receives **/api/users**. In this case the mapping keeps the same path.

If the configuration accidentally reads:

~~~nginx
location /api/ {
    proxy_pass http://echo_backend/api/api/;
}
~~~

the backend receives **/api/api/users**. If the backend only defines **/api/users**, the application may return 404.

Conversely, if the backend expects **/api/users** but the config is:

~~~nginx
location /api/ {
    proxy_pass http://echo_backend/;
}
~~~

the backend only receives **/users** and may return 404 because the required prefix was stripped.

How to investigate:

1. Send a request with a representative path.
2. Check **$request_uri** or backend access logs.
3. Compare the client-sent URI with the upstream-received URI.
4. Cross-check the routes actually declared by the backend.
5. Choose one of the three options: keep the prefix, strip the prefix, or replace it with another prefix.
6. Fix exactly one transformation and resend the request.
7. Check query strings, trailing slashes, and adjacent routes.

Do not fix a 404 by adding rewrite or proxy_redirect when the root cause is the wrong upstream URI. **proxy_redirect** modifies Location headers in responses; it does not alter the request URI sent to the backend.

## 14. Verification Procedure Before Deploying a Configuration

For each proxy location, document a mapping table:

| Item | What to Record |
|---|---|
| Client path | URI called by the client |
| Location | Selected Nginx block |
| Rewrite | Whether the URI is modified before proxying |
| proxy_pass | Whether it has a target URI, and what that URI is |
| Upstream path | URI actually received by the backend |
| Query string | Preserved, replaced, or dropped |
| Expected backend route | Backend route that should handle it |
| Observed result | Actual URI and status |

Verification steps:

1. Run **nginx -t** inside the exact container or host.
2. Use **nginx -T** to confirm the active location and proxy_pass.
3. Send a request with a simple path to each location.
4. Send a request with a query string.
5. Send requests with and without a trailing slash.
6. Test a nested path and a non-matching path.
7. If rewrites exist, verify the post-rewrite URI.
8. If regex/named locations exist, verify proxy_pass has no URI.
9. Compare the backend-received URI against application routes.
10. Inspect status, access log, and error log.
11. Repeat after reload to confirm the new configuration took effect.
12. Record the mapping in deployment documentation so others can verify it.

When running in Kubernetes or container orchestration, perform checks inside the actual image and Pod/container. Host configurations may differ from the workload's mounted files.

## 15. Extension Exercises

### Exercise A: Map Public Prefix /v1/ to Backend Root

The backend only has routes **/users** and **/orders**. Create the location:

~~~nginx
location /v1/ {
    # Complete proxy_pass to strip the /v1/ prefix
}
~~~

Requirements:

- **/v1/users** reaches the backend as **/users**.
- **/v1/orders?page=2** reaches the backend as **/orders?page=2**.
- **/v1** is handled with a clear slash policy.
- Include verification requests for both routes.

### Exercise B: Preserve the Public Prefix

The backend also declares route **/api/users**. Create a location so that request **/api/users?id=9** is sent to the backend with the exact same URI.

Explain why proxy_pass without a URI fits this case.

### Exercise C: Map to an Internal Prefix

Clients call **/public/catalog/items**, while the backend only has route **/internal/catalog/items**.

Choose the location and proxy_pass to replace prefix **/public/** with **/internal/**. Also test query strings and nested paths.

### Exercise D: Investigate a 404 Route

A deployment change caused the backend to receive **/service/service/orders** instead of **/service/orders**.

Tasks:

- Locate the location and proxy_pass producing the duplicated prefix.
- Identify the original client request.
- Predict the upstream URI before fixing.
- Edit a single configuration.
- Resend the request and record the URI received by the backend.
- Explain why adding proxy_redirect cannot fix this bug.

## 16. Completion Criteria

- Set up the echo backend and Nginx proxy in the test environment.
- Validate the configuration using nginx -t.
- Demonstrate that proxy_pass without a URI keeps the location prefix in normal cases.
- Demonstrate that proxy_pass with a URI replaces the location prefix with the target URI.
- Explain the difference between **location /api/** with **proxy_pass http://backend** and **proxy_pass http://backend/**.
- Confirm query strings are preserved across the examples.
- Test requests missing a trailing slash.
- Explain behavior when rewriting a URI with break.
- Know why regex/named locations should use proxy_pass without a URI.
- Diagnose duplicated-prefix or stripped-prefix bugs using the actual backend-received URI.
- Produce a client-path-to-upstream-path mapping table for deployed routes.

## 17. Self-Check Questions

1. How does proxy_pass without a URI part differ from proxy_pass with a URI?
2. With **location /api/** and **proxy_pass http://backend/**, what URI does request **/api/users?id=7** reach the backend as?
3. With the same location but **proxy_pass http://backend**, what URI does the backend receive?
4. Why can a trailing slash in proxy_pass change routing?
5. How are query strings handled in the lesson's three examples?
6. Why might request **/api** receive a 301 redirect when the location is **/api/**?
7. When rewriting a URI with break, how is the URI part in proxy_pass handled?
8. Why are regex locations unsuitable for proxy_pass with a replacement URI?
9. How do you determine which URI the backend actually received?
10. Why can't proxy_redirect fix a request path with a duplicated prefix?
11. Which cases should be tested before deploying a proxy_pass change?
12. Why must you check URI, query string, and response status together?

When configuring proxy_pass, clearly determine what URI the backend expects and verify with real requests. Whether proxy_pass includes a URI part dictates how Nginx transforms the path across a location; slashes, rewrites, and location types can all alter the outcome. A mapping table from client path to upstream path paired with backend echo responses helps catch missing prefixes, duplicated prefixes, and broken query strings early.

## 18. Cleaning Up the Test Environment

After completing and saving your results table, stop the lab containers:

~~~bash
docker compose down
~~~

This command stops and removes the containers and network created by Compose for the project. Your compose.yaml, backend.conf, and proxy.conf files in the working directory remain intact so you can re-run the lab anytime.
