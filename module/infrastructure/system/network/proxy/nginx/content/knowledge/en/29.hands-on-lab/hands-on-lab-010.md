# Building a Proxy Cache Excluding Personalized Content

In this lab, you set up an Nginx reverse proxy in front of an HTTP backend, enable caching for public content, and exclude requests that may carry private data. You will directly observe cache MISS/HIT behavior, verify that query strings produce distinct cache keys, and then send requests for two simulated users to confirm personalized responses are always fetched from the backend.

This lesson belongs to the **Hands-on Lab** chapter of the **NETWORK_PROXY_NGINX** module. The lab uses Docker Compose, Nginx, and a small Node.js backend relying solely on the built-in HTTP library. Hostnames, cookies, and user markers are all simulated local data.

After completing this lab, you will be able to:
- Set up Nginx and a backend with Docker Compose.
- Create a cache zone and cache key containing scheme, method, host, and URI/query.
- Distinguish MISS, HIT, and BYPASS via response headers.
- Bypass cache lookup and prevent response storage when requests carry Authorization, session cookies, or identity markers.
- Exclude personalized endpoints by URI.
- Prevent caching responses with Set-Cookie and completely disable caching for login endpoints.
- Prove two users never receive each other's data.
- Validate config, read logs, troubleshoot, and clean up the lab.

## 1. Architecture and Principles

### 1.1. Request Flow

~~~text
curl / browser
      |
      | http://localhost:8080
      v
+---------------------------+
| Nginx reverse proxy       |
| - public cache zone       |
| - cache key               |
| - bypass/no-cache rules   |
| - cache status header     |
+---------------------------+
      |
      | Docker network: app:8080
      v
+---------------------------+
| Node.js test backend      |
| /catalog                  |
| /api/status               |
| /api/me                   |
| /auth/login               |
+---------------------------+
~~~

Nginx accepts requests on local port 8080 and forwards them to the backend on the Docker network. Cache data is stored in a named volume so it persists across container restarts. The backend includes simple counters so responses show how many times a route was called; this lets you see that a cache HIT prevents the backend from re-processing the request.

### 1.2. Lab Caching Rules

| Request | Policy | Expected Observation |
|---|---|---|
| `/catalog` | Public cache for 30 seconds | MISS first, HIT afterward |
| `/api/status` | Public cache for 10 seconds | MISS then HIT |
| `/api/me` | Always bypass lookup and do not store | BYPASS for every user |
| Request with Authorization | Bypass lookup and do not store | BYPASS |
| Request with `session` cookie | Bypass lookup and do not store | BYPASS |
| Request with `X-Test-User` | Bypass lookup and do not store | BYPASS |
| Upstream response with Set-Cookie | Do not store response | Creates no cache entry |
| `/auth/login` | Completely disable cache | `X-Cache-Status: OFF` |

`proxy_cache_bypass` controls whether a request reads an object from cache. `proxy_no_cache` controls whether an upstream response is stored. For personal data, both are usually required: using only `proxy_no_cache` may still read an already-cached object; using only `proxy_cache_bypass` may still store the private response just fetched from the backend.

Endpoints issuing session cookies are placed in a separate location with `proxy_cache off`. This also avoids reading a stale cached object before Nginx knows the backend will return Set-Cookie. The `$upstream_http_set_cookie` condition in `proxy_no_cache` serves as an extra safeguard after the upstream response arrives.

### 1.3. Security Boundaries of This Lab

`X-Test-User` and the `session` cookie in the lab are only markers to observe caching behavior. They do not authenticate users and do not prove a session is valid. In real applications, the backend or auth service must validate tokens/sessions before granting access.

Never cache personalized responses under a public cache key. If business requirements demand caching authenticated responses, a dedicated design is needed covering identity, tenant, permissions, logout/revocation, invalidation, and retention limits. This lesson chooses a safe, easily verifiable policy: personal requests skip cache lookup and are never stored.

## 2. Preparing the Lab Environment

### 2.1. Requirements

- Running Docker Engine/Desktop.
- Docker Compose v2 (`docker compose`).
- PowerShell, Windows Terminal, Bash, or equivalent shell.
- Local port `8080` unused by other applications.
- Ability to pull `nginx:1.27-alpine` and `node:22-alpine` images.

Verify:

~~~bash
docker version
docker compose version
~~~

If using PowerShell, invoke `curl.exe` to run the curl binary instead of PowerShell's `curl` alias. `docker compose` commands work identically on Windows, macOS, and Linux.

### 2.2. Create the Directory Structure

Create a lab directory, e.g., `nginx-cache-lab`, with this structure:

~~~text
nginx-cache-lab/
├── compose.yaml
├── nginx.conf
└── app/
    └── server.js
~~~

You will create the three files in order in the following sections. There is no need to install Nginx or Node.js directly on the host; both run inside containers.

### 2.3. Address Conventions

- Clients call Nginx at `http://localhost:8080`.
- Nginx calls the backend via Docker service name `app:8080`.
- Cache resides at `/var/cache/nginx` inside the Nginx container and is backed by named volume `nginx-cache`.
- Response counters are solely for testing and reset when the backend container is recreated.

If port 8080 is busy, change the left-hand port in the Compose mapping, e.g., `8081:80`, and update test URLs accordingly.

## 3. Creating the Node.js Backend for the Lab

Create `app/server.js` with the following content. The backend uses the built-in `node:http` module and requires no extra packages:

~~~javascript
'use strict';

const http = require('node:http');

let catalogHits = 0;
let statusHits = 0;
let personalHits = 0;
let cookieHits = 0;
let loginHits = 0;

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost').pathname;
  res.setHeader('Content-Type', 'text/plain; charset=utf-8');

  if (path === '/catalog') {
    catalogHits += 1;
    res.setHeader('Cache-Control', 'public, max-age=30');
    res.end('catalog=public\nbackend_hits=' + catalogHits + '\n');
    return;
  }

  if (path === '/api/status') {
    statusHits += 1;
    res.setHeader('Cache-Control', 'public, max-age=10');
    res.end('api_status=ok\nbackend_hits=' + statusHits + '\n');
    return;
  }

  if (path === '/api/me') {
    personalHits += 1;
    res.setHeader('Cache-Control', 'private, no-store');
    res.end(
      'personal_endpoint=true\n' +
      'user=' + (req.headers['x-test-user'] || 'anonymous') + '\n' +
      'cookie=' + (req.headers.cookie || '(none)') + '\n' +
      'backend_hits=' + personalHits + '\n'
    );
    return;
  }

  if (path === '/api/issue-cookie') {
    cookieHits += 1;
    res.setHeader('Set-Cookie', 'session=issued-by-api; HttpOnly; SameSite=Lax; Path=/');
    res.setHeader('Cache-Control', 'public, max-age=30');
    res.end('api_cookie_response\nbackend_hits=' + cookieHits + '\n');
    return;
  }

  if (path === '/auth/login') {
    loginHits += 1;
    res.setHeader('Set-Cookie', 'session=lab-session; HttpOnly; SameSite=Lax; Path=/');
    res.end('login_endpoint; session cookie issued\nbackend_hits=' + loginHits + '\n');
    return;
  }

  res.statusCode = 404;
  res.end('not_found\n');
});

server.listen(8080, '0.0.0.0', () => {
  console.log('lab backend listening on :8080');
});
~~~

Counters increment whenever the backend actually processes a request. On a cache HIT, `backend_hits` in the body stays unchanged. Route `/api/me` echoes user/cookie markers solely to illustrate data isolation; the route does not authenticate these markers. Route `/api/issue-cookie` intentionally returns Set-Cookie so you can test `proxy_no_cache`.

## 4. Creating Docker Compose

Create `compose.yaml` in the root directory:

~~~yaml
services:
  nginx:
    image: nginx:1.27-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - nginx-cache:/var/cache/nginx
    depends_on:
      - app

  app:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "server.js"]
    volumes:
      - ./app:/app:ro
    expose:
      - "8080"

volumes:
  nginx-cache:
~~~

Nginx and the backend share the default Docker Compose network. Nginx calls the backend via DNS service name `app`, not `localhost`, because `localhost` inside the Nginx container refers to the Nginx container itself.

Named volume `nginx-cache` preserves cached objects across container restarts. To reset the cache during the lab, delete this volume separately after stopping the stack; that deletes all cached objects in the lab.

## 5. Configuring the Nginx Reverse Proxy and Cache

### 5.1. Declare Cache Zone and Bypass Conditions

Create `nginx.conf` in the root directory. Declare `proxy_cache_path` and `map` inside the `http` context:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    proxy_cache_path /var/cache/nginx
        levels=1:2
        keys_zone=nginx_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    map $uri $is_private_uri {
        default 0;
        ~^/api/me(?:/|$) 1;
    }

    map $http_authorization $has_authorization {
        ""      0;
        default 1;
    }

    map $cookie_session $has_session {
        ""      0;
        default 1;
    }

    map $http_x_test_user $has_test_user {
        ""      0;
        default 1;
    }

    map "$is_private_uri:$has_authorization:$has_session:$has_test_user" $skip_cache {
        default 0;
        ~(^|:)1(:|$) 1;
    }

    upstream app_backend {
        server app:8080;
        keepalive 16;
    }

    log_format cache_lab
        'time=$time_iso8601 request="$request" status=$status '
        'cache=$upstream_cache_status skip=$skip_cache '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    server {
        listen 80;
        server_name _;
        access_log /var/log/nginx/access.log cache_lab;

        location = /catalog {
            proxy_cache nginx_cache;
            proxy_cache_key "$scheme|$request_method|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 30s;
            proxy_cache_lock on;
            proxy_cache_bypass $skip_cache;
            proxy_no_cache $skip_cache $upstream_http_set_cookie;
            add_header X-Cache-Status $upstream_cache_status always;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }

        location /api/ {
            proxy_cache nginx_cache;
            proxy_cache_key "$scheme|$request_method|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10s;
            proxy_cache_lock on;
            proxy_cache_bypass $skip_cache;
            proxy_no_cache $skip_cache $upstream_http_set_cookie;
            add_header X-Cache-Status $upstream_cache_status always;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header Authorization $http_authorization;
            proxy_set_header X-Test-User $http_x_test_user;
            proxy_pass http://app_backend;
        }
        location /auth/ {
            proxy_cache off;
            add_header X-Cache-Status OFF always;
            proxy_pass http://app_backend;
        }

        location / {
            return 404;
        }
    }
}
~~~

### 5.2. Server and Location Declarations

The server block serves port 80 on the Compose network. Location `= /catalog` matches only the exact catalog route; `/api/` catches API endpoints; `/auth/` is separated with caching off; all other paths return 404. The backend receives Host, Authorization, and user markers via Nginx-forwarded headers.

### 5.3. Understanding Bypass/No-Cache Conditions

- `proxy_cache_path` creates the object storage area on the filesystem and a shared memory zone named `nginx_cache`.
- `map $uri $is_private_uri` identifies the personal `/api/me` route, including subpaths. Using `$uri` matches the normalized path without query strings breaking the regex.
- The next three maps detect Authorization, the `session` cookie, and the `X-Test-User` marker header.
- The combined map sets `$skip_cache` to `1` if any condition evaluates to `1`.
- `upstream app_backend` points to the backend service in Compose.

The map uses regex `~(^|:)1(:|$)` to detect a `1` component in the colon-delimited flag string. Since each component is only `0` or `1`, this condition does not depend on flag order.

## 6. Starting Up and Verifying Configuration

### 6.1. Validate Compose and Nginx

From `nginx-cache-lab`, run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
~~~

`docker compose config` validates Compose syntax and renders the final config. `nginx -t` validates Nginx syntax and verifies required files can be opened. `nginx -T` prints the effective configuration, useful to confirm maps, cache zones, and locations are loaded.

If Nginx fails to start:
- Check YAML indentation errors and braces in nginx.conf.
- Confirm `nginx.conf` is mounted properly as a file and not a directory.
- Confirm the backend service is named `app` and listens on port 8080.
- View logs using `docker compose logs nginx app`.

### 6.2. Test the Backend and Proxy

Call the backend directly from the Nginx container to confirm internal networking:

~~~bash
docker compose exec nginx wget -qO- http://app:8080/catalog
~~~

Then call through Nginx:

~~~bash
curl -i "http://localhost:8080/catalog?smoke=1"
~~~

The response should contain `catalog=public`. The `X-Cache-Status` header appears from Nginx. With the new `smoke=1` cache key, the first call is expected to be `MISS`; subsequent calls within TTL will be `HIT`.

### 6.3. Prove Cache MISS Then HIT

Send the same request twice:

~~~bash
curl -si http://localhost:8080/catalog
curl -si http://localhost:8080/catalog
~~~

Expected results:

| Call | X-Cache-Status | Body |
|---|---|---|
| First | MISS | `backend_hits=1` |
| Second | HIT | Still `backend_hits=1` |

The body counter does not increment on HIT because Nginx serves the response from cache without the backend processing the second request. The `X-Cache-Status` header added by Nginx lets you observe status without guessing from latency.

If the first request is already HIT, the cache volume may hold data from an earlier run. Use a new query string to generate a fresh key, for example:

~~~bash
curl -si "http://localhost:8080/catalog?lab_run=first"
curl -si "http://localhost:8080/catalog?lab_run=first"
~~~

### 6.4. Verify Query Strings Are Part of the Cache Key

Send two distinct queries:

~~~bash
curl -si "http://localhost:8080/catalog?category=books"
curl -si "http://localhost:8080/catalog?category=games"
curl -si "http://localhost:8080/catalog?category=books"
~~~

The first two queries should create distinct cache keys and generally both MISS; the second books request should HIT. If you ran the lab previously and the cache volume still contains objects, substitute two fresh query values. The body currently does not reflect the category, yet the backend counter shows Nginx called the backend for each distinct key. In real applications, exclude a query parameter from the cache key only if you are certain that parameter never alters the response.

### 6.5. Verify TTL Expiration

Catalog TTL is 30 seconds. After getting a HIT, wait more than 30 seconds and call again:

~~~bash
sleep 31
curl -si http://localhost:8080/catalog
~~~

On PowerShell, use:

~~~powershell
Start-Sleep -Seconds 31
curl.exe -si http://localhost:8080/catalog
~~~

The post-TTL request is expected to be EXPIRED or MISS depending on cache state and when Nginx evaluates the object; the backend will be called again and the counter increments. Call once more to confirm HIT for the new object.

## 7. Excluding Personalized Content

### 7.1. Test Public API Endpoint

Call `/api/status` twice consecutively without sending cookies, Authorization, or user headers:

~~~bash
curl -si http://localhost:8080/api/status
curl -si http://localhost:8080/api/status
~~~

Expect MISS first, then HIT within 10 seconds. If the cache volume retains objects from a prior run, add a fresh query parameter to the URL to create a new key. This confirms `/api/` caching works when requests carry no personal data signals.

Test the personal route without cookies or Authorization:

~~~bash
curl -si http://localhost:8080/api/me
~~~

The response must still be BYPASS because the map identifies URI `/api/me` independently of authentication details. Body must show `user=anonymous` and `cookie=(none)`.

### 7.2. Test Two Users on the Same URI

Send requests for Alice and Bob to the same URI `/api/me` with different markers:

~~~bash
curl -si \
  -H "X-Test-User: alice" \
  -H "Cookie: session=alice-session" \
  http://localhost:8080/api/me

curl -si \
  -H "X-Test-User: bob" \
  -H "Cookie: session=bob-session" \
  http://localhost:8080/api/me
~~~

On PowerShell, run two single-line commands:

~~~powershell
curl.exe -si -H "X-Test-User: alice" -H "Cookie: session=alice-session" http://localhost:8080/api/me
curl.exe -si -H "X-Test-User: bob" -H "Cookie: session=bob-session" http://localhost:8080/api/me
~~~

Expected outcome:
- Both responses have `X-Cache-Status: BYPASS`.
- Alice's body shows `user=alice` and Alice's cookie.
- Bob's body shows `user=bob` and Bob's cookie.
- `backend_hits` increments on every request because both reach the backend.

Repeat Alice after Bob. The response must still be Alice and the status still BYPASS. This is a critical test: sharing the same cache key/URI must never cause the previous user's personalized response to be returned to the next user.

### 7.3. Test Bypass via Authorization

Send a request with a simulated Authorization header to the API:

~~~bash
curl -si -H "Authorization: Bearer lab-token" http://localhost:8080/api/status
~~~

Expected response is BYPASS. The token in this example is not a valid credential and the lab backend does not verify it; the goal is solely to verify Nginx does not use shared cache when the Authorization header is present.

### 7.4. Test Responses Containing Set-Cookie

Route `/api/issue-cookie` returns Set-Cookie and public Cache-Control to test the `proxy_no_cache` response-header layer:

~~~bash
curl -si http://localhost:8080/api/issue-cookie
curl -si http://localhost:8080/api/issue-cookie
~~~

Each response must include Set-Cookie; cache status is expected to be MISS both times and `backend_hits` increments. Nginx by default does not cache responses with Set-Cookie; `proxy_no_cache $upstream_http_set_cookie` states this policy explicitly in the config to avoid inadvertently storing session responses if cache policies change.

Important distinction: `proxy_no_cache` evaluates the response after calling the upstream, so it prevents storing that response but does not prevent cache lookup before calling the upstream. If an endpoint can issue/rotate session cookies, place it in a dedicated location with `proxy_cache off` like `/auth/` in the lab.

### 7.5. Test Non-Cached Login Endpoint

Call the login route twice:

~~~bash
curl -si http://localhost:8080/auth/login
curl -si http://localhost:8080/auth/login
~~~

Each response has Set-Cookie and `X-Cache-Status: OFF`. The login counter increments on each request. `proxy_cache off` ensures Nginx neither reads stale cache nor writes login responses into cache.

### 7.6. Test Each Bypass Signal Independently

Send requests to a cacheable endpoint adding only one signal at a time:

~~~bash
curl -si -H "Cookie: session=lab-session" http://localhost:8080/api/status
curl -si -H "X-Test-User: alice" http://localhost:8080/api/status
curl -si -H "Authorization: Bearer lab-token" http://localhost:8080/api/status
~~~

All three requests must have `X-Cache-Status: BYPASS`. This test confirms each individual map is wired into `$skip_cache`. Afterward, call `/api/status` again without those headers/cookies; the response may HIT the earlier public object, and the body must not contain user data.

| Condition | Detection Variable | Effect |
|---|---|---|
| Personal route | `$is_private_uri` | Bypasses lookup and does not store |
| Authorization | `$has_authorization` | Bypasses lookup and does not store |
| Session cookie | `$has_session` | Bypasses lookup and does not store |
| Lab user marker | `$has_test_user` | Bypasses lookup and does not store |
| Upstream returns Set-Cookie | `$upstream_http_set_cookie` | Does not store upstream response |

## 8. Checking Logs and Troubleshooting

### 8.1. Read Access Logs

Inspect Nginx and backend logs:

~~~bash
docker compose logs --tail=100 nginx app
docker compose exec nginx tail -n 30 /var/log/nginx/access.log
~~~

The `cache_lab` format records request, status, cache status, bypass flag, upstream address/status, and timing. When investigating, correlate the same request via the `X-Cache-Status` header, access log, and `backend_hits` in the body.

### 8.2. Troubleshooting Matrix

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Nginx returns 502 | Backend not running, wrong service/port, or Compose network error | `docker compose ps`, logs, and run `wget http://app:8080/catalog` from Nginx |
| Nginx fails to start | Bad braces, directive in wrong context, or inaccessible cache path | `docker compose exec nginx nginx -t`, check error log |
| Cache is always MISS | Key changes per request, upstream response uncacheable, TTL expired, or request carries bypass signal | Check `$skip_cache`, Cache-Control, Set-Cookie, and cache status |
| Cache is always HIT | Cache volume holds objects from prior run or testing repeated same key | Use a fresh query, inspect body counter and TTL duration |
| User request does not BYPASS | Map fails to match URI/header/cookie or Nginx didn't load new config | Check `$uri`, cookie name, `nginx -T`, and response header |
| X-Cache-Status missing | Request didn't enter cached location or header omitted in another location | Check location match and `add_header` |
| Backend counter doesn't increment | Nginx served a HIT response | Check cache status; this is expected behavior for public cache |

### 8.3. Verify the Running Configuration

After editing files, validate and recreate/reload Nginx:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
docker compose restart nginx
~~~

Restarting here is for lab use only. In real systems, follow controlled reload/deployment procedures and verify each replica. If a bind-mounted file edit isn't picked up as expected inside the container, inspect logs and the config printed by `nginx -T`.

## 9. Completion Criteria and Cleaning Up the Environment

### 9.1. Lab Acceptance Table

| Check | Passing Result |
|---|---|
| Nginx config | `nginx -t` succeeds |
| Public catalog | MISS first, HIT afterward within TTL |
| Cache key | Different queries create distinct cache entries |
| TTL | Request after 30 seconds fetches fresh response from backend |
| Public API status | MISS then HIT within 10-second TTL |
| Personal URI | `/api/me` always BYPASS, even without cookies |
| User isolation | Alice and Bob always receive their own markers; backend hits increase |
| Authorization/cookie/user marker | Each individual signal triggers BYPASS |
| Upstream Set-Cookie | Response not stored; backend called again |
| Login endpoint | Cache OFF; every request hits backend |
| Logs | Access log shows cache status, bypass, and upstream |

The lab passes when every check has evidence from responses and backend counters/logs. If any check fails, fix the config and re-run both public and private test groups to catch regressions.

### 9.2. Stop the Lab

Stop containers while keeping the cache volume:

~~~bash
docker compose down
~~~

Remove both containers and the cache volume to completely reset the lab:

~~~bash
docker compose down -v
~~~

`down -v` deletes the `nginx-cache` named volume and all lab cache entries. Run this only inside this lab directory when you intend to reset; never run volume-deletion commands in environments with data you need to keep.

## 10. Extension Exercises and Self-Check

1. If `$host` is removed from the cache key, under what scenario could two virtual hosts receive each other's content?
2. Why does `$request_uri` separate cache entries by query string?
3. Change catalog TTL from 30 seconds to 5 minutes; re-verify when the cache expires.
4. Add a personal route `/api/orders` to the `$is_private_uri` map; prove that route BYPASSes even without cookies.
5. Send only the session cookie without `X-Test-User`; check whether the cookie map triggers bypass independently.
6. Send only the `X-Test-User` header without cookies; check that the response still BYPASSes.
7. Remove `$has_authorization` from the combined map in the lab and observe how the Authorization test fails; then restore the config.
8. Try removing `proxy_cache_bypass` while keeping `proxy_no_cache`; explain why that does not guarantee private requests won't read stale cache.
9. Try removing `proxy_no_cache` while keeping `proxy_cache_bypass`; explain the risk of private responses being stored.
10. Add an endpoint with Set-Cookie to a cacheable location; prove why session-issuing endpoints should have a dedicated `proxy_cache off` location.
11. Vary the backend response based on a request header; determine whether that header needs to be in the cache key or handled with Vary.
12. Inspect the access log and explain the difference between MISS, HIT, and BYPASS for the same request URI.
13. Create two cache keys using different query strings, then confirm each key has independent HITs.
14. Design a test ensuring the public cache never serves private data after user logout or session revocation.
15. Write a test plan for a multi-tenant application: identify public routes, private routes, identity signals, and PASS criteria for each group.

Once finished, save your Nginx config, Compose file, curl results, cache status, body counters, and access logs. The most important piece of evidence is that two different users' responses are never shared via cache, while public responses can still transition from MISS to HIT.

## 11. References

- [NGINX proxy module — proxy_cache, proxy_cache_bypass, proxy_no_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX beginner's guide](https://nginx.org/en/docs/beginners_guide.html)
- [Docker Compose documentation](https://docs.docker.com/compose/)
- [Docker Compose services reference](https://docs.docker.com/reference/compose-file/services/)
- [Node.js HTTP module](https://nodejs.org/api/http.html)
