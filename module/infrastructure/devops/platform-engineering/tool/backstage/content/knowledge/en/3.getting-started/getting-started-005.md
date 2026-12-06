# Determining Frontend URL, Backend URL, and Service Ports

## 1. Lesson Objectives

In the **Getting Started** phase of the **DEVOPS_BACKSTAGE** module, one small decision that affects nearly every feature is **which URL Backstage is accessed at and which ports each component listens on**. Misconfiguration can allow the home page to load while Software Catalog fails to load entities, Software Templates fail to create tasks, TechDocs reports errors, or login flows redirect to the wrong address.

Backstage acts as a **self-service developer portal**, connecting Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps tools. The frontend renders the experience; the backend provides APIs, handles integrations, and manages identity; databases and external systems have their own addresses. Therefore, you must define **the address browsers can open**, **the address where the backend can be called**, **the port the process actually listens on**, and **how proxies forward traffic**.

After this lesson, you will be able to:

1. Explain the meaning of `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and `backend.cors.origin`.
2. Sketch the Backstage port topology when running locally, inside containers, and behind a reverse proxy/Ingress.
3. Configure URLs for **local two-port**, **production single-domain**, and **production dual-domain** models.
4. Distinguish public HTTP paths from internal pod/container/database addresses.
5. Diagnose basic errors involving wrong host, wrong port, CORS, HTTPS, API routing, and login callbacks.

> **Scope:** Examples use ports commonly seen in Backstage projects: frontend development server `3000`, backend `7007`, and PostgreSQL `5432`. These are **illustrative/common values**, not mandatory requirements. Actual addresses depend on how the portal is built and deployed.

## 2. Distinguishing URL, Origin, Host, Port, and Path

An address such as:

```text
http://localhost:3000/catalog/default/component/payments-api
|__|   |_______| |__| |_____________________________________|
scheme    host   port                  path
```

consists of four parts to separate clearly:

| Component | Meaning | Example |
| --- | --- | --- |
| **Scheme** | Access protocol | `http` locally, `https` in production |
| **Host** | Domain name or network address resolved by the client | `localhost`, `portal.example.com` |
| **Port** | Target TCP port | `3000`, `7007`, `443` |
| **Path** | Resource path or route | `/catalog/default/component/payments-api`, `/api/catalog/entities` |
| **Origin** | Scheme + host + port tuple | `http://localhost:3000`; used in CORS policies |

**Two URLs on different ports are different origins**, even when both use `localhost`. For example, `http://localhost:3000` and `http://localhost:7007` are distinct origins. `https://portal.example.com` uses default port `443`, so `:443` is normally omitted in the URL.

You must also distinguish two perspectives:

- **Public/client-facing URL:** the address reachable by a **developer's browser** or third parties (such as an identity provider). Frontend/backend URL configs must reflect the actual public entry point of each component.
- **Internal service address:** an address valid only inside a container network, Kubernetes cluster, or VPC, such as `http://backstage-backend:7007`. Internal service names usually cannot be resolved from a user's machine, so they cannot directly replace the public backend URL.

A browser running on a laptop resolves `localhost` to **that laptop**, not a pod running on Kubernetes or a container on another host. This is a common reason a configuration "works inside the container" yet the UI fails to call the API.

## 3. Key Configuration Fields in Backstage

Backstage reads application configuration from config files matching how the project launches, usually including `app-config.yaml` and environment-specific overrides. The following fields serve distinct roles:

| Config Key | Question It Answers | Local Example |
| --- | --- | --- |
| `app.baseUrl` | At what URL do users open the **frontend**? | `http://localhost:3000` |
| `backend.baseUrl` | Through what base URL can clients call the **backend API**? | `http://localhost:7007` |
| `backend.listen.port` | Which port does the backend process actually **listen** on? | `7007` |
| `backend.listen.host` | Which network interface does the process bind to? | `0.0.0.0` when accepting connections across container networks |
| `backend.cors.origin` | Which frontend origins are allowed by the backend to make cross-origin requests? | `http://localhost:3000` |

### 3.1. `app.baseUrl`: The Portal URL

`app.baseUrl` is the base address of the **Backstage UI**. Locally it is typically `http://localhost:3000`; in production it might be `https://portal.example.com`.

This address must match the **route users actually visit**. If users access the portal via HTTPS while config still uses HTTP, links, redirects, or authentication flows may break. If the app is served under a path prefix other than `/`, also cross-check build and routing settings for serving the frontend.

### 3.2. `backend.baseUrl`: Public API Base URL

`backend.baseUrl` specifies the base URL the frontend uses to reach APIs exposed by the Backstage backend. In standard layouts, APIs are mounted under `/api/<plugin-id>`. For example:

```text
http://localhost:7007/api/catalog/entities
http://localhost:7007/api/scaffolder/...
http://localhost:7007/api/techdocs/...
http://localhost:7007/api/auth/...
```

`backend.baseUrl` is typically `http://localhost:7007`, **without appending `/api`** at the end. Clients and plugins automatically append the API routes they call. When hosting the portal on a single domain behind a proxy, `backend.baseUrl` can equal `app.baseUrl`; when splitting API domains, it points to the corresponding API domain.

The backend URL can also affect callbacks/redirects for authentication integrations. Thus, this address must be compatible with public access paths reachable by identity providers or browsers, not just internal links between two containers.

### 3.3. `backend.listen`: Internal Process Listen Port

`backend.listen.port` determines which port the **Node.js process** opens a socket on to receive requests. For instance, the backend listens on port `7007`. When using Docker/Kubernetes, ensure the app binds to the appropriate network interface; binding only to loopback `127.0.0.1` inside a container prevents other containers/pods from reaching that port.

`backend.baseUrl` and `backend.listen.port` **can have different ports** because a reverse proxy or load balancer sits in front.

Production example:

```text
Browser: https://portal.example.com/api/catalog/entities
         ↓ HTTPS :443 (Ingress / reverse proxy)
Internal network: http://backstage-backend:7007/api/catalog/entities
         ↓ HTTP :7007 (Node.js process)
Backstage backend
```

Here `backend.baseUrl` is `https://portal.example.com`, while `backend.listen.port` remains `7007`. The backend does not need to bind port `443` directly when TLS is terminated at the reverse proxy.

### 3.4. `backend.cors.origin`: Allowed Frontend Origin

When the frontend `http://localhost:3000` calls the backend `http://localhost:7007`, browsers treat this as a **cross-origin request**. The backend must configure CORS accordingly:

```yaml
backend:
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

`origin` must match the exact scheme, host, and port of the frontend. For example, `http://127.0.0.1:3000` is **different** from `http://localhost:3000`. When changing the frontend domain, update the CORS configuration if the backend lives on another origin.

CORS is a mechanism **enforced by browsers**, not user authentication and not a substitute for permission policies. Returning valid CORS headers does not grant permission to call Catalog, Scaffolder, or custom APIs.

## 4. Diagram and Configuration for Local Environments

A local Backstage project typically runs a frontend development server and a Node.js backend on two ports:

```mermaid
flowchart LR
    B["Browser"] -->|"http://localhost:3000"| F["Frontend dev server<br/>:3000"]
    F -->|"http://localhost:7007/api/*"| E["Backstage backend<br/>:7007"]
    E -->|"TCP :5432"| P[("PostgreSQL<br/>(if used)")]
    E -->|"HTTPS APIs"| X["Git/CI/CD/Cloud<br/>IdP"]
```

Illustrative config file:

```yaml
# app-config.yaml — example for local development on a personal machine
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen:
    port: 7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Access table:

| Component | Address/Port | Which User or Service Accesses It? |
| --- | --- | --- |
| Local frontend | `http://localhost:3000` | Browser |
| Local backend | `http://localhost:7007` | Frontend, API testing tools, and authorized clients |
| Catalog API | `http://localhost:7007/api/catalog/entities` | Catalog frontend, authorized clients |
| Scaffolder API | Prefix `http://localhost:7007/api/scaffolder` | Software Templates frontend |
| TechDocs API | Prefix `http://localhost:7007/api/techdocs` | TechDocs frontend |
| Auth API | Prefix `http://localhost:7007/api/auth` | Authentication flows with configured providers |
| PostgreSQL | `localhost:5432` or internal DB hostname | **Backend**; browsers never connect directly to the database |

Port `3000` only exists as a separate frontend process when running a development server. In many production deployments, the frontend is built into static assets and served via the backend or a web server/CDN; in that case, there is not necessarily a separate frontend service listening on port `3000`.

### 4.1. Verifying via Browser and Terminal

Once the application is running, try:

```bash
# Frontend should serve HTML or return a valid redirect.
curl -i http://localhost:3000/

# API will return JSON or a structured auth/permission error.
curl -i http://localhost:7007/api/catalog/entities

# Test CORS preflight when two ports have different origins.
curl -i -X OPTIONS \
  -H 'Origin: http://localhost:3000' \
  -H 'Access-Control-Request-Method: GET' \
  http://localhost:7007/api/catalog/entities
```

`curl` commands only let you observe HTTP responses; some APIs require tokens and may return `401 Unauthorized` or `403 Forbidden` even when the router works properly. Conversely, `connection refused` indicates the host/port is unreachable—check the process/backend before troubleshooting permissions. On Windows PowerShell, use `curl.exe` to ensure you invoke the actual curl binary.

Open DevTools → **Network** in your browser, load the Catalog page, and inspect the actual request URL for `/api/catalog/entities`. Compare that URL against the expected `backend.baseUrl`; this is the fastest way to catch the frontend calling the API on the wrong domain or port.

## 5. Choosing a URL Model for Production

URL planning should start from the **desired access experience**, then map onto internal ports. Both models below can be used with Backstage.

### 5.1. Single Domain for Frontend and Backend

Users visit `https://portal.example.com`. A reverse proxy/Ingress serves the UI at `/` and routes API traffic at `/api/*`.

```mermaid
flowchart TB
    U["Browser / Identity Provider"]
    U -->|"HTTPS :443<br/>portal.example.com"| I["Reverse proxy / Ingress"]
    I -->|"GET /, /catalog, assets..."| F["Frontend static assets<br/>or app served by backend"]
    I -->|"GET/POST /api/*"| B["Backstage backend<br/>HTTP :7007"]
    B -->|"Internal TCP :5432"| DB[("PostgreSQL")]
```

Backstage configuration:

```yaml
# app-config.production.yaml — sample public URLs
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
```

**Why are both `baseUrl` values identical?** Because one public domain can serve both frontend and API by **path**; backend plugins still expose routes under `/api/*`. On the internal network, Ingress forwards API traffic to port `7007`. If the backend also serves the built assets, the proxy can forward all traffic to the backend; if assets live on a CDN/web server, only `/api/*` routes go to the backend.

The advantage of same-origin is reducing cross-domain CORS and cookie complexity. However, you still must complete authentication/authorization, TLS, and appropriate HTTP header configuration.

### 5.2. Separate Domains for Frontend and Backend

In some systems, a frontend team deploys at `https://portal.example.com` while a platform team operates the API at `https://api.portal.example.com`:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Connection map:

```text
Browser ── HTTPS :443 ──► portal.example.com       (frontend)
   │
   └────── HTTPS :443 ──► api.portal.example.com   (reverse proxy)
                              │
                              └── HTTP :7007 ──► Backstage backend
```

Here the browser sends **cross-origin** requests, so CORS, cookies/credentials, DNS, TLS certificates, and login provider redirect URIs must align. If an `https` frontend tries to call an `http` backend, browsers may block it as **mixed content**. Thus, production should use HTTPS for both public URLs even if internal proxy-to-pod traffic uses HTTP.

Never set `backend.baseUrl: http://backstage-backend:7007` in a frontend served to laptops outside the cluster unless that hostname truly resolves and is reachable from laptops. Internal service addresses belong in server-side proxy/routing configuration.

### 5.3. Quick Comparison

| Attribute | Local Two-Port | Production Single-Domain | Production Dual-Domain |
| --- | --- | --- | --- |
| `app.baseUrl` | `http://localhost:3000` | `https://portal.example.com` | `https://portal.example.com` |
| `backend.baseUrl` | `http://localhost:7007` | `https://portal.example.com` | `https://api.portal.example.com` |
| `backend.listen.port` | `7007` | `7007` (internal) | `7007` (internal) |
| CORS | Needed due to different ports | Same origin as frontend | Needed due to different hosts |
| User-facing ports | `3000` and `7007` | `443` | `443` on two domains |
| PostgreSQL port | `5432`, internal | `5432`, internal | `5432`, internal |

Domains in the table are **examples**. When applying this, use your organization's actual domains, certificates, routing, and DNS environment.

## 6. Docker, Kubernetes, and Mapped Ports

In containers, three concepts must be kept distinct:

1. **Application listen port:** the port the Backstage process listens on, e.g., `7007`.
2. **Container/Service port:** the port exposed by the container runtime or Kubernetes Service to internal network peers.
3. **Public port:** the port clients access via Ingress/load balancer, typically `443` for HTTPS.

Docker development example showing `hostPort:containerPort` mapping:

```yaml
# Partial illustrative Docker Compose configuration
services:
  backstage-backend:
    image: example/backstage-backend:dev
    ports:
      - "7007:7007"
    # backend.listen.host must accept connections from outside the container
```

This mapping lets the host machine call `http://localhost:7007`; the process inside the container itself must still listen on port `7007` on the proper interface. In production, usually only the proxy/Ingress needs access to the backend; port `7007` does not need to be exposed to the Internet.

Internal Kubernetes Service example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage-backend
spec:
  type: ClusterIP
  selector:
    app: backstage-backend
  ports:
    - name: http
      port: 80
      targetPort: 7007
```

This snippet **only creates the Service**, assuming a Deployment already exists with pods labeled `app: backstage-backend`, the container actually listens on `7007`, and Ingress is configured separately. Inside the cluster, the proxy can call `http://backstage-backend:80`; externally, users call `https://portal.example.com`. `backend.baseUrl` must reflect the public URL, **not the ClusterIP or service port 80 directly**.

For PostgreSQL:

- The backend connects using the internal PostgreSQL hostname and port `5432` or the actual DB port.
- The frontend does not open database connections and does not need to know the PostgreSQL hostname/port.
- Secrets and DB connection details are supplied to the backend via proper config/secret mechanisms, never embedded into the frontend JavaScript bundle.
- If using managed PostgreSQL, ports or TLS requirements may differ, but the principle of restricting access strictly to the backend still holds.

## 7. How URLs Affect Catalog, Templates, TechDocs, and Login

### 7.1. Software Catalog and Ownership Metadata

The Catalog frontend calls the backend Catalog API to retrieve entities, ownership relationships, and metadata. For instance, when rendering `payments-api`, the client may request:

```text
GET {backend.baseUrl}/api/catalog/entities?filter=kind=component
```

If `backend.baseUrl` is wrong, the Catalog UI cannot fetch entities even when PostgreSQL and `catalog-info.yaml` sources are completely healthy. Inspect the requested endpoint in DevTools before modifying metadata or Catalog sync pipelines.

### 7.2. Software Templates (Scaffolder)

The Software Templates frontend uses the Scaffolder API to list templates, start tasks, and poll task status. A URL error lets the form display, yet task creation fails immediately upon submission or when polling task status. Once URLs and routes are confirmed, then check permissions, template actions, Git credentials, and integrations needed by the task.

### 7.3. TechDocs

The TechDocs frontend displays content through the TechDocs/backend API or its configured serving mechanism. If the backend URL is wrong, the Reader UI fails to load documentation even if CI built and published docs to object storage cleanly. Distinguish **API routing errors** from **missing artifact errors** in storage.

### 7.4. Identity Providers and Redirects/Callbacks

A login flow typically traverses the frontend, backend auth endpoints, and an identity provider (IdP). The public backend URL can form part of the provider's callback URL depending on integration and auth configuration.

Logical flow diagram:

```mermaid
sequenceDiagram
    actor User as Developer
    participant Web as Frontend
    participant Auth as Backend Auth API
    participant IdP as Identity Provider

    User->>Web: Open portal.example.com
    Web->>Auth: Call sign-in endpoint
    Auth-->>Web: Start authentication flow
    Web->>IdP: Redirect / display login page
    IdP->>Auth: Callback to registered URL
    Auth-->>Web: Return session/identity result per flow
```

For providers using redirect URIs, you must register the **exact callback URL required by Backstage/provider config**, including scheme, hostname, port (if non-default), and path. Do not guess callbacks by appending a generic suffix across every provider; each provider/plugin has its own path and flow. Mismatched URLs cause `redirect_uri_mismatch` or login redirect loops. Details like cookies, SameSite, Secure, and CORS must align with dual-domain topologies if used.

## 8. Process for Defining URLs and Ports Before Launch

For each environment (`local`, `staging`, `production`), record values in a design checklist table:

| Question | Single-Domain Production Example |
| --- | --- |
| Where do browsers open the portal? | `https://portal.example.com` |
| Where do browsers call Backstage APIs? | `https://portal.example.com/api/*` |
| Where does public DNS resolve? | Ingress IP / load balancer |
| What terminates TLS on port 443? | Reverse proxy or Ingress |
| Which port does the backend process listen on? | `7007` |
| Where does the proxy route `/api/*`? | `backstage-backend:7007` or corresponding Service |
| How is the frontend served? | Static assets via backend or web server/CDN |
| Where does the DB connection originate? | Backend to internal PostgreSQL `5432` |
| Are requests cross-origin? | No, if frontend and API share scheme/host/port |
| Where do login callbacks point? | The actual URL required by the provider on the public backend domain |

A practical decision sequence:

1. **Choose public URLs** for the portal and backend. Verify DNS and TLS certificates.
2. **Choose the topology**: same-origin or cross-origin; where frontend static assets live.
3. **Configure Backstage**: `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and CORS.
4. **Configure networking**: local port mappings, Services, Ingress, path forwarding, firewalls.
5. **Configure auth and integrations**: callback redirects, allowed origins, external endpoints, and secrets.
6. **Verify end-to-end**: open UI in a real browser, call APIs, test Catalog/Templates/TechDocs, and log in.

When running behind a reverse proxy, forward appropriate host/protocol headers so redirects and request origin detection work accurately. Verify trusted proxy/forwarded-header settings for your infrastructure, especially when TLS terminates at the proxy while the backend receives HTTP.

## 9. Verifying and Troubleshooting by Symptom

### 9.1. Outside-In Troubleshooting Steps

**Step 1 — Frontend URL:** Open `app.baseUrl` in a browser. If it fails to load, inspect DNS, TLS, public ports, and web/static asset routes.

**Step 2 — Backend:** Open or call a public API endpoint via `backend.baseUrl`. Note that endpoints may return `401/403` when login is required; that is completely different from network `ECONNREFUSED` or DNS errors.

**Step 3 — Network panel:** In DevTools, inspect request URL, status, and response. Check whether the frontend is mistakenly calling `localhost`, an unexposed `7007` port, or a duplicated/missing `/api` path.

**Step 4 — CORS/HTTPS:** If the browser reports CORS errors, compare exact origins (scheme + host + port) and response headers. If it reports mixed content, switch to the public HTTPS API URL.

**Step 5 — Router/plugin:** If the API connects but returns `404`, check `/api/*` proxy routes, whether the backend plugin is registered, exact request paths, and unwanted path rewrites.

**Step 6 — Auth and dependencies:** Once requests reach the API, inspect `401/403`, tokens, permissions, PostgreSQL, SCM, TechDocs publishers, and task logs.

### 9.2. Common Errors Table

| Symptom | URL/Port-Related Cause | Resolution |
| --- | --- | --- |
| Frontend runs, but Catalog only shows data load errors | `backend.baseUrl` points to an unreachable host/port | Check Request URL in Network and public API URL |
| Browser calls `http://localhost:7007` when portal is in the cloud | `localhost` resolves to the user's machine | Use a backend domain reachable from the browser |
| `ECONNREFUSED` to backend | Process not running, bound to wrong interface, wrong port mapping | Check `backend.listen`, container port, Service, and proxy |
| `404` on `/api/catalog/entities` | Ingress not routing `/api`, wrong path rewrite, or Catalog backend unregistered | Check route mapping and plugin registration |
| CORS error when frontend `:3000` calls backend `:7007` | `backend.cors.origin` differs from actual frontend origin | Fix scheme/host/port; check preflight and credentials |
| Browser reports "Mixed Content" | HTTPS frontend calling an HTTP API | Access backend over public HTTPS |
| Login reports `redirect_uri_mismatch` | Callback registered at IdP differs from actual URL | Compare provider config, backend URL, and callback |
| Backend healthy, but TechDocs unreadable | Either wrong API URL **or** missing artifacts | Verify API routing first, then check build/publisher/storage |
| `502 Bad Gateway` via Ingress | Proxy cannot reach upstream, confused `port`/`targetPort` | Check Service target and container listen port |
| Local uses `127.0.0.1`, while CORS allows `localhost` | Two hostnames are two different origins | Pick one consistent hostname or configure allowed origins |

Note: Do not disable CORS protection in browsers or set wildcard origins arbitrarily to "fix" issues. Align configuration to the proper public URLs and allowed origins while preserving authentication and authorization controls.

## 10. Hands-On Lab: Designing and Proving the Port Map

### Scenario A — Local Developer Portal

You need to open Catalog on your laptop with the backend on port `7007`.

- Configure `app.baseUrl = http://localhost:3000`.
- Configure `backend.baseUrl = http://localhost:7007`, `backend.listen.port = 7007`.
- Configure `backend.cors.origin = http://localhost:3000`.
- Open the frontend; inspect Network when visiting Catalog; confirm requests hit `localhost:7007/api/catalog/...`.
- Try changing the frontend URL to `http://127.0.0.1:3000` while CORS remains `localhost`. Observe the origin difference and restore consistent config.

**Expected Result:** You can explain why two processes use two ports and why CORS is required even when running on the same laptop.

### Scenario B — Production via Ingress

The enterprise provides the portal at `https://portal.example.com`. Frontend assets and the Backstage API share the same domain; the backend container runs on `7007`.

- Set both `app.baseUrl` and `backend.baseUrl` to `https://portal.example.com`.
- Keep the backend listening on `0.0.0.0:7007` inside the container.
- Expose HTTPS `443` via Ingress; route `/api/*` to the backend service and `/` to where the frontend is served.
- Verify in DevTools that API URLs are `https://portal.example.com/api/...`, with no `:7007` and no internal hostnames.
- Try opening Catalog, TechDocs, and starting a Software Template; trace the corresponding API routes.

**Expected Result:** Browsers only need to know the public domain; internal backend ports and database ports are never exposed to the Internet.

### Scenario C — Finding Errors After an Environment Change

Originally the frontend was at `https://portal.example.com`, and the API moved to `https://api.portal.example.com`, but operators updated only DNS/Ingress without updating Backstage.

Identify the settings that must be verified: `backend.baseUrl` must point to the new API domain; `backend.cors.origin` must still permit the frontend origin; auth callbacks/redirects and cookies must be checked; the Network panel must show API traffic hitting the new hostname. Do not try to fix this by changing `backend.listen.port` to `443` if the proxy still forwards traffic into the container on `7007`.

**Pass Criteria:** You can draw the path `browser → public URL → proxy/Ingress → backend port → plugin API → database/external system`, distinguish network routing errors from permission errors, and explain where each configuration lives.

## 11. Key Takeaways When Initializing Backstage

- `app.baseUrl` is the **frontend URL opened by users**; `backend.baseUrl` is the **API URL reachable by browsers/clients**.
- `backend.listen.port` is the **backend process port**. Public HTTPS ports via Ingress/reverse proxy can be completely different.
- When frontend and backend are on different origins, `backend.cors.origin` must match the frontend origin. CORS only governs cross-origin browser requests; it does not replace login or authorization.
- Frontend may use `3000` in development; backend typically uses `7007`; databases such as PostgreSQL typically run on `5432` **on a private network**. Keeping sample ports is optional if your organization follows different conventions.
- Backstage integrates Catalog, Scaffolder, TechDocs, and identity providers through backend APIs, so URL/domain changes must be verified alongside **API routing, redirects/callbacks, TLS, DNS, and network config**.

## References

- [Backstage — Configuration](https://backstage.io/docs/conf/): configuration system and applying environment-specific config.
- [Backstage — Deployment](https://backstage.io/docs/deployment/): deploying Backstage beyond local environments.
- [Backstage — Architecture Overview](https://backstage.io/docs/overview/architecture-overview/): frontend, backend, plugins, and database.
- [Backstage — Authentication](https://backstage.io/docs/auth/): provider configuration and authentication flows.
