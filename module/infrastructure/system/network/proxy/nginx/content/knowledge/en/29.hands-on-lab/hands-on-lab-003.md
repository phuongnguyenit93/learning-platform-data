# Routing /api, Static Content, and SPA on the Same Domain

## 1. Lab Objectives

In this lab, you deploy a single Nginx instance as the sole entry point for a web application. Nginx distributes three groups of requests on the same hostname:

- **API:** requests with the `/api/` prefix are reverse-proxied to a Node.js backend.
- **Static content:** HTML, JavaScript, CSS, and image files are served directly from Nginx's filesystem.
- **SPA routes:** client-side URLs like `/about` or `/settings` fall back to `index.html` so browser-side JavaScript selects the view.

After the lab, the browser accesses only one origin, e.g., `http://localhost:8080`. The frontend calls the API via the relative path `/api/items`; users can load a deep link like `/about` directly without hitting a 404 from the web server.

This lesson belongs to the **Hands-on Lab** chapter of the **NETWORK_PROXY_NGINX** module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

**Expected Outcomes:**

1. Organize directories for the frontend, API, and Nginx configuration.
2. Configure upstream and reverse proxy rules for `/api/`.
3. Serve static files and return 404 when an asset does not exist.
4. Use `try_files` to support SPA deep links.
5. Keep failing API requests at the backend without accidentally falling back to `index.html`.
6. Verify routing with curl, a browser, access logs, and Nginx config checks.
7. Explain the effect of location ordering, `proxy_pass`, and cache headers.

## 2. Architecture and Request Flow

### 2.1. Topology

The lab uses Docker Compose to run Nginx and the API on the same internal network:

~~~text
Browser / curl
      |
      | http://localhost:8080
      v
+-------------------------------+
| Nginx container :80           |
|                               |
|  /api       -> redirect /api/ |
|  /api/*     -> api:3000       |
|  /assets/*  -> static files   |
|  /about     -> /index.html    |
|  /settings  -> /index.html    |
+-------------------------------+
       |                  |
       |                  +--> /usr/share/nginx/html
       |                       index.html, assets/*
       |
       +---- Docker network ----> API container :3000
                                  /api/health
                                  /api/items
~~~

Nginx is the only service publishing a port to the host. The API only exposes port 3000 inside the Docker network, so the browser never calls the API container directly.

### 2.2. One Hostname, Multiple Handling Rules

| Request | Handled By | Expected Result |
|---|---|---|
| `/` | Nginx static + SPA | `index.html` |
| `/assets/app.js` | Nginx static | JavaScript file |
| `/assets/missing.js` | Nginx static | 404 |
| `/api` | Nginx redirect | 308 to `/api/` |
| `/api/health` | API upstream | JSON health response |
| `/api/items?category=network` | API upstream | JSON item list |
| `/api/unknown` | API upstream | JSON 404 |
| `/about` | Nginx SPA fallback | `index.html`, then frontend renders About |
| `/settings/profile` | Nginx SPA fallback | `index.html`, then frontend renders Settings |

The critical boundary is the `/api/` prefix. When a request starts with `/api/`, Nginx must forward it to the backend. A nonexistent API route must receive a 404 from the backend; it must never return HTML `index.html` as if it were an SPA page.

### 2.3. Why Use the Same Origin?

An origin consists of scheme, hostname, and port. If the frontend loads from `http://localhost:8080` and calls the API via `/api/items`, the browser sends requests to the same origin. This simplifies CORS and cookie policies.

If the frontend called `http://localhost:3000` directly, the origin would have a different port and require appropriate CORS configuration. In the lab, Nginx acts as the single entry point so the frontend does not need to know the hostname or port of the API container.

## 3. Preparing the Environment and Directory Structure

### 3.1. Prerequisites

Required:
- Running Docker Engine or Docker Desktop.
- Docker Compose plugin (`docker compose` command).
- Terminal with curl.
- A modern browser.

Verify:

~~~bash
docker version
docker compose version
curl --version
~~~

Commands are written for Linux/macOS shells or compatible terminals. On Windows, PowerShell can be used; Docker Compose syntax and test URLs remain the same.

### 3.2. Create the Directory Tree

Create a working directory, such as `nginx-spa-lab`:

~~~text
nginx-spa-lab/
├── compose.yaml
├── nginx/
│   └── default.conf
├── api/
│   └── server.js
└── web/
    ├── index.html
    └── assets/
        └── app.js
~~~

Each part has a specific responsibility:
- `compose.yaml` creates the network and two containers.
- `nginx/default.conf` defines the upstream, locations, and fallback.
- `api/server.js` is the demo backend.
- `web/` contains frontend assets served directly by Nginx.

Create the directories before saving contents in the following sections.

## 4. Creating the Backend API

### 4.1. File api/server.js

The backend uses Node.js's built-in HTTP module with no external packages required:

~~~javascript
const http = require('node:http');
const { URL } = require('node:url');

const items = [
  { id: 1, name: 'Nginx reverse proxy', category: 'network' },
  { id: 2, name: 'SPA routing', category: 'frontend' },
  { id: 3, name: 'Upstream health check', category: 'network' }
];

const server = http.createServer((req, res) => {
  const requestUrl = new URL(req.url, 'http://api.internal');

  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');

  if (req.method === 'GET' && requestUrl.pathname === '/api/health') {
    res.writeHead(200);
    res.end(JSON.stringify({
      status: 'ok',
      service: 'demo-api'
    }));
    return;
  }

  if (req.method === 'GET' && requestUrl.pathname === '/api/') {
    res.writeHead(200);
    res.end(JSON.stringify({
      status: 'ok',
      routes: ['/api/health', '/api/items']
    }));
    return;
  }

  if (req.method === 'GET' && requestUrl.pathname === '/api/items') {
    const category = requestUrl.searchParams.get('category');
    const filtered = category
      ? items.filter((item) => item.category === category)
      : items;

    res.writeHead(200);
    res.end(JSON.stringify({
      count: filtered.length,
      items: filtered
    }));
    return;
  }

  res.writeHead(404);
  res.end(JSON.stringify({
    error: 'API route not found',
    path: requestUrl.pathname
  }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log('Demo API listening on port 3000');
});
~~~

### 4.2. Why Does the Backend Bind to 0.0.0.0?

Containers have their own network namespaces. If Node.js only binds to 127.0.0.1, it accepts connections solely on that container's loopback. Another Nginx container cannot connect to that loopback address.

Binding `0.0.0.0:3000` allows containers on the same network to reach the API via service name `api` and port 3000. There is no need to publish the API port to the host.

### 4.3. API Contract

The backend has three routes:
- `GET /api/health` returns the service status.
- `GET /api/` returns the list of supported API routes; this endpoint receives requests after a redirect from `/api`.
- `GET /api/items` reads the `category` query parameter and filters the list.

Other routes return a JSON 404. This is intentional in the lab: when calling `/api/unknown`, Nginx must keep the request on the API path and let the backend return a JSON error. If `index.html` is returned, the SPA fallback config is erroneously capturing API requests.

## 5. Creating the SPA Frontend and Static Files

### 5.1. File web/index.html

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nginx SPA Routing Lab</title>
</head>
<body>
  <header>
    <h1>Nginx SPA Routing Lab</h1>
    <nav>
      <a href="/" data-route>Home</a>
      <a href="/about" data-route>About</a>
      <a href="/settings/profile" data-route>Settings</a>
    </nav>
  </header>

  <main>
    <h2 id="page-title">Loading...</h2>
    <p id="page-description"></p>
    <button id="load-items" type="button">Load API Data</button>
    <pre id="api-output"></pre>
  </main>

  <script src="/assets/app.js" defer></script>
</body>
</html>
~~~

### 5.2. File web/assets/app.js

~~~javascript
const title = document.getElementById('page-title');
const description = document.getElementById('page-description');
const output = document.getElementById('api-output');

function renderRoute() {
  const path = window.location.pathname;

  if (path === '/') {
    title.textContent = 'Home';
    description.textContent = 'This page is served by Nginx from index.html.';
    return;
  }

  if (path === '/about') {
    title.textContent = 'About';
    description.textContent = 'This is the SPA route /about.';
    return;
  }

  if (path === '/settings/profile') {
    title.textContent = 'Profile Settings';
    description.textContent = 'Deep link fallen back to index.html by Nginx.';
    return;
  }

  title.textContent = 'Page not found';
  description.textContent = 'Frontend does not define route ' + path;
}

document.querySelectorAll('[data-route]').forEach((link) => {
  link.addEventListener('click', (event) => {
    event.preventDefault();
    window.history.pushState({}, '', link.getAttribute('href'));
    renderRoute();
  });
});

window.addEventListener('popstate', renderRoute);

document.getElementById('load-items').addEventListener('click', async () => {
  output.textContent = 'Calling API...';

  try {
    const response = await fetch('/api/items?category=network');

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    const data = await response.json();
    output.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    output.textContent = 'API error: ' + error.message;
  }
});

renderRoute();
~~~

### 5.3. Distinguishing Static Assets from SPA Routes

- `/assets/app.js` is a physical file. If the file does not exist, the server must return 404.
- `/about` is not a physical file. Nginx returns `index.html` so the SPA router renders the corresponding view.
- `/api/items` is an API route. Nginx forwards the request to the backend and does not return `index.html`.

All three cases need distinct policies. Grouping everything into a single fallback location can cause missing JS files or invalid API routes to receive 200 HTML; the error only surfaces in the browser when JavaScript tries to parse the response.

## 6. Configuring Docker Compose

### 6.1. File compose.yaml

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "server.js"]
    volumes:
      - ./api/server.js:/app/server.js:ro
    expose:
      - "3000"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/api/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 2s
      retries: 10

  nginx:
    image: nginx:1.28-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./web:/usr/share/nginx/html:ro
    depends_on:
      api:
        condition: service_healthy
~~~

The API only declares `expose 3000` with no `ports` mapping. Nginx publishes port 8080 on the host and forwards internal requests to `api:3000`.

The health check makes Compose wait for the API to be ready before starting Nginx. If you change the Node version or how the backend runs, make sure the health check remains valid.

## 7. Configuring Nginx to Route Three Request Groups

### 7.1. File nginx/default.conf

~~~nginx
upstream api_backend {
    server api:3000;
    keepalive 16;
}

server {
    listen 80 default_server;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    access_log /var/log/nginx/access.log;
    error_log  /var/log/nginx/error.log warn;

    # Normalize the root API endpoint and preserve the query string.
    location = /api {
        return 308 /api/$is_args$args;
    }

    # API always goes to the backend, even when the route does not exist.
    location ^~ /api/ {
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;

        # No URI component: keep /api/ prefix when forwarding.
        proxy_pass http://api_backend;
    }

    # Asset files must exist; do not fall back to index.html.
    location ^~ /assets/ {
        try_files $uri =404;
        expires 5m;
    }

    # HTML entry point needs frequent checks for new versions.
    location = /index.html {
        add_header Cache-Control "no-cache";
    }

    # Client-side SPA routes fall back to index.html.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

### 7.2. Analyzing Location Order

Nginx selects a location based on the normalized URI path. In the lab config:
- `location = /api` matches path /api exactly and returns a redirect.
- `location ^~ /api/` preserves the entire API prefix and prevents other regex locations from capturing the request.
- `location ^~ /assets/` serves only asset files in the assets directory.
- `location = /index.html` applies the cache policy to the HTML entry point.
- `location /` handles existing files or SPA fallback.

Exact locations are evaluated with highest priority. The longest prefix is selected; `^~` tells Nginx to skip regex evaluation after that prefix is chosen. Even without regex locations in the lab, `^~` establishes clear boundaries for API and assets as configurations grow.

### 7.3. Why Must the API Location Be Separate?

If you only used:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

then `/api/unknown` would fall back to `index.html` when no matching file exists. The browser would receive 200 text/html instead of a JSON 404. This masks routing bugs and causes the frontend to report JSON parsing errors.

Location `^~ /api/` guarantees all requests under the API prefix are proxied to the backend. The backend is responsible for returning 404 for nonexistent API routes.

### 7.4. Understanding proxy_pass With and Without a URI Component

The lab uses:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}
~~~

`proxy_pass` has no URI component after the upstream name, so the request URI is forwarded to the backend with the `/api/` prefix intact. The Node.js backend therefore receives `/api/health` and `/api/items`.

If changed to:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}
~~~

the URI prefix matching the location is replaced by the slash in proxy_pass's URI. Request `/api/items?category=network` is forwarded to the backend as `/items?category=network`. The backend would then have to change its routes to `/items`.

Pick one consistent contract:
- Keep the `/api/` prefix on the backend: use `proxy_pass http://api_backend;`.
- Strip the prefix before reaching the backend: use `proxy_pass http://api_backend/;` and define backend routes accordingly.

Never add or remove a trailing slash after an upstream out of habit; this is a routing change that can cause APIs to return 404.

### 7.5. Cache Policy for SPAs

`index.html` is usually the entry point referencing asset bundle filenames. HTML should be revalidated frequently so users receive the latest manifest/bundle after deployment.

Assets with content-hashed filenames, such as `app.4f92a1.js`, can be cached long-term with `Cache-Control: public, max-age=31536000, immutable`. The lab uses un-fingerprinted `app.js`, so it sets a short 5-minute cache; `expires 5m` generates `Cache-Control: max-age=300`.

In production, you should:
- Use fingerprinted filenames for assets.
- Only set immutable on files whose URL changes when content changes.
- Keep `no-cache` or an appropriate revalidation policy on `index.html`.
- Do not cache API responses containing personal data without an explicit policy.

## 8. Starting Up and Verifying Configuration

### 8.1. Validate Nginx Config

Start the containers:

~~~bash
docker compose up -d
~~~

Check status:

~~~bash
docker compose ps
~~~

Verify Nginx syntax inside the container:

~~~bash
docker compose exec nginx nginx -t
~~~

If Nginx fails to run, read the logs:

~~~bash
docker compose logs --tail=100 nginx
docker compose logs --tail=100 api
~~~

Nginx needs to mount `default.conf` and the `web` directory. The API must start successfully and its health check must transition to healthy.

### 8.2. Test the Home Page and Static Files

~~~bash
curl -i http://localhost:8080/
curl -i http://localhost:8080/index.html
curl -i http://localhost:8080/assets/app.js
~~~

Expect:
- Home page returns 200 and Content-Type HTML.
- `index.html` has Cache-Control no-cache.
- `app.js` returns 200 with a JavaScript content type.
- Assets have short cache headers per configuration.

Test a missing asset:

~~~bash
curl -i http://localhost:8080/assets/missing.js
~~~

Expect 404. The response must not contain the SPA's HTML.

### 8.3. Test the API

~~~bash
curl -i http://localhost:8080/api/health
curl -i 'http://localhost:8080/api/items?category=network'
curl -i http://localhost:8080/api/unknown
~~~

Expect:
- `/api/health` returns 200 JSON.
- `/api/items` returns JSON containing only items with category network.
- `/api/unknown` returns a JSON 404 generated by the backend.

Test `/api` without a trailing slash:

~~~bash
curl -i 'http://localhost:8080/api?source=lab'
~~~

Expect 308 with Location pointing to `/api/?source=lab`. Check both the initial response and the post-redirect request:

~~~bash
curl -i -L 'http://localhost:8080/api?source=lab'
~~~

### 8.4. Test SPA Deep Links

~~~bash
curl -i http://localhost:8080/about
curl -i http://localhost:8080/settings/profile
~~~

Both requests return 200 HTML from `index.html`. Open these URLs directly in a browser:
- `http://localhost:8080/about`
- `http://localhost:8080/settings/profile`

Frontend JavaScript should render the correct titles. Try refreshing the browser at `/about`; Nginx still returns `index.html` instead of 404.

### 8.5. Verify Same-Origin in the Browser

Open `http://localhost:8080`, click **Load API Data**, and inspect Developer Tools → Network:
- The document is loaded from localhost:8080.
- JavaScript is loaded from localhost:8080/assets/app.js.
- Fetch calls localhost:8080/api/items?category=network.
- The API response has Content-Type application/json.
- No direct requests go to port 3000.

Because the frontend and API share the same origin, the lab requires no CORS configuration for this request.

## 9. Observing Logs and Verifying Routing

### 9.1. View Access Logs

~~~bash
docker compose logs -f nginx
~~~

Or read the log file inside the container:

~~~bash
docker compose exec nginx sh -c 'tail -f /var/log/nginx/access.log'
~~~

Observe statuses:
- `/assets/app.js` and `/about` return 200.
- `/assets/missing.js` returns 404.
- `/api/health` returns the status from the backend.
- `/api/unknown` returns 404 from the backend.
- `/api` returns 308.

The default access log records request URI and status, though not upstream timing yet. You can add `log_format` in the http context of nginx.conf if deeper investigation is needed. Do not log tokens, cookies, or sensitive queries in production logs.

### 9.2. View Error Logs

~~~bash
docker compose exec nginx sh -c 'tail -n 100 /var/log/nginx/error.log'
~~~

If the API returns 502, check:
- Is the API container healthy?
- Is the service name really `api`?
- Is the backend listening on `0.0.0.0:3000`?
- Are Nginx and the API on the same Docker network?
- Is the upstream port 3000?

If Nginx fails to start, run `nginx -t` and read the error line to identify the file and line number.

### 9.3. Check Response Content-Type

~~~bash
curl -sS -D - -o /dev/null http://localhost:8080/about
curl -sS -D - -o /dev/null http://localhost:8080/assets/app.js
curl -sS -D - -o /dev/null http://localhost:8080/api/health
~~~

SPA fallback must return HTML; static JS must return JavaScript; API must return JSON. If `/api/unknown` returns text/html, check location matching and fallbacks. If `/assets/missing.js` returns HTML, the asset location is not blocking fallback or the request is hitting another virtual host.

## 10. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check/Fix |
|---|---|---|
| `/api/health` returns 502 | API not running, wrong service/port, or Nginx cannot resolve upstream | `docker compose ps`, API logs, check upstream api:3000 |
| `/api/unknown` returns index.html | API mistakenly caught by SPA fallback | Create separate `^~ /api/` location before fallback |
| `/assets/missing.js` returns 200 HTML | Static assets share SPA fallback | Use `try_files $uri =404` in `/assets/` |
| Refreshing `/about` returns 404 | Missing SPA fallback | Use `try_files $uri $uri/ /index.html` |
| `/api/items` returns 404 | proxy_pass stripped prefix while backend expects /api/items, or vice versa | Compare backend-received URI and proxy_pass URI component |
| `/api` redirects wrong query | Redirect drops args or client handles redirect unexpectedly | Use `/api/$is_args$args`, check Location header |
| Browser reports CORS | Frontend calls API on a different hostname/port | Use relative URL `/api/...` or configure intentional CORS |
| Stale assets after deploy | Cache policy or un-fingerprinted filenames | Revalidate index.html, fingerprint assets |
| Nginx fails after API recreate | Upstream hostname resolved at config load time and container IP changed | Recreate/reload Nginx with API or configure appropriate dynamic DNS resolver |
| API healthy but Nginx returns 502 | Containers on different networks or wrong upstream name | Check Compose project/network and effective config |

### 10.1. Upstream DNS in Docker Compose

When Nginx uses static upstream `server api:3000`, the service hostname is resolved when Nginx loads the configuration. If the API container is recreated and receives a different IP, Nginx may continue using the previously resolved address until reloaded/restarted or configured with an appropriate dynamic DNS resolver.

In the lab, after recreating the API, you can restart Nginx:

~~~bash
docker compose up -d --force-recreate api nginx
~~~

In production with service discovery/dynamic DNS, choose a resolver and upstream update mechanism suitable for your Nginx version. Do not treat `depends_on` as a continuous health check or an automatic upstream address updater.

## 11. Extension: TLS, Hosts, and Production Deployment

The lab uses HTTP on localhost to focus on routing. When moving to real environments:
- Replace `server_name _` with managed hostnames.
- Configure TLS certificates, private keys, and HTTP-to-HTTPS redirects.
- Validate Host headers and SNI when multiple virtual hosts exist.
- Restrict API/admin access via backend authentication and authorization.
- Do not publish backend ports if only Nginx needs access.
- Set security headers appropriate for the application.
- Apply API rate limiting by identity/IP per defined policy.
- Configure access/error logs, request IDs, and upstream timing.
- Check health/readiness endpoints before adding nodes to a load balancer.
- Use immutable assets and content-hash-based cache policies.
- Maintain rollout/rollback processes for frontend bundles, APIs, and Nginx configs.

If Nginx sits behind a load balancer, only trust forwarded headers from trusted proxies. Do not arbitrarily extract X-Forwarded-For from clients for authorization or rate-limit identity decisions.

## 12. Hands-on Exercises

### Exercise 1 — Strip the API Prefix

Change `proxy_pass http://api_backend;` to `proxy_pass http://api_backend/;`. Call `/api/items`.

**Question:** Why does the backend return 404?

**Hint:** The `/` URI component replaces the `/api/` location prefix, so the backend receives `/items`. Update the backend route or restore proxy_pass without a URI component.

### Exercise 2 — Missing API Route Returns index.html

Temporarily remove the `/api/` location, then call `/api/unknown`.

**Question:** Why can the status be 200 yet the frontend fails to parse JSON?

**Hint:** The SPA fallback returns `index.html`. Restore the dedicated API location so the backend returns a JSON 404.

### Exercise 3 — Missing Asset Returns 404

Delete or rename `app.js` and reload the page.

**Question:** What should the response for `/assets/app.js` be?

**Hint:** 404 from `try_files $uri =404`, not `index.html`.

### Exercise 4 — Deep Link

Open `/settings/profile` directly and refresh.

**Question:** Why must the server still return `index.html`?

**Hint:** Routes are managed by the browser-side SPA router; Nginx needs to fall back for application paths that do not correspond to physical files.

### Exercise 5 — Query String on Redirect

Call `/api?source=mobile`.

**Question:** What information must the Location header preserve?

**Hint:** `/api/?source=mobile`. Use `$is_args$args` in the redirect URI and verify with curl -i.

### Exercise 6 — Check Same-Origin API

Open Developer Tools and click load data.

**Question:** Does the API request require CORS?

**Hint:** Not in this lab because the document and API share the same scheme, host, and port. If the frontend changes origin, evaluate CORS separately.

### Exercise 7 — Asset Caching

Modify `app.js` content while keeping the filename unchanged.

**Question:** Why might the browser use the old version?

**Hint:** The cache is still valid. In production, fingerprint filenames and cache immutable assets long-term; HTML entry points need revalidation.

### Exercise 8 — Backend Recreate

Recreate the API container and call `/api/health` again.

**Question:** Why might reloading Nginx be necessary?

**Hint:** Static upstream hostnames may have been resolved when Nginx loaded the configuration. Reloading re-resolves the hostname in this lab model.

## 13. Completion Checklist

- [ ] Docker Compose starts both API and Nginx.
- [ ] Only Nginx publishes a port to the host.
- [ ] `nginx -t` succeeds.
- [ ] `/` returns index.html.
- [ ] `/assets/app.js` returns JavaScript.
- [ ] `/assets/missing.js` returns 404.
- [ ] `/api/health` returns 200 JSON.
- [ ] `/api/items?category=network` returns filtered data.
- [ ] `/api/unknown` returns JSON 404, not index.html.
- [ ] `/api` redirects 308 to `/api/` and preserves query parameters.
- [ ] `/about` and `/settings/profile` load when opened directly or refreshed.
- [ ] Frontend calls the API using a same-origin relative URL.
- [ ] Browser Network panel shows no direct calls to API port 3000.
- [ ] Access/error logs allow identifying routes and upstream errors.
- [ ] Understand the difference between `proxy_pass` with and without a URI component.

## 14. Summary

This lab built a single Nginx entry point for APIs, static files, and an SPA. Each request group has a clear policy:
- `/api/` is proxied to the upstream, preserving or replacing the prefix per the `proxy_pass` contract.
- `/assets/` serves only existing files and returns 404 if missing.
- SPA routes fall back to `index.html`, enabling deep links and page refreshes.
- `/api` is canonicalized via a redirect to `/api/`.
- The frontend calls the API via relative URLs, keeping it same-origin and avoiding CORS in the lab topology.

In real-world deployments, combine this with TLS, virtual hosts, cache policies, access control, rate limiting, health checks, and observability. Most importantly, API routes must not be masked by SPA fallback, missing assets must not return 200 HTML, and backends should only be exposed through Nginx per defined network policies.

**Official References:**

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Location matching](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx — try_files directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files)
- [Nginx — Proxy module and proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Docker Compose — Services and depends_on](https://docs.docker.com/compose/how-tos/startup-order/)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
