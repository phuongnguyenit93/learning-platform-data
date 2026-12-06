# Configuring app.baseUrl, backend.baseUrl, CORS, and Origins

## Learning Objectives

After this lesson in the **Configuration** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Distinguish the public frontend URL, the backend URL called by browsers, and the address the backend actually listens on.
2. Explain origins under the browser's same-origin policy and how CORS enables a frontend to call a cross-origin backend.
3. Properly configure **app.baseUrl**, **backend.baseUrl**, **backend.listen**, and **backend.cors.origin** for development, reverse proxy, and production environments.
4. Identify errors caused by mismatched hostnames, schemes, ports, proxy paths, preflight requests, or cookie credentials.
5. Verify configuration using Backstage CLI, browser DevTools, and HTTP requests while restricting CORS under the principle of least privilege.

## 1. Context: Why Does Backstage Need Multiple URLs?

A Backstage application typically consists of a frontend accessed by developers and a backend providing APIs for Catalog, Scaffolder, TechDocs, auth, and plugins. In development, the frontend usually runs on port 3000 while the backend runs on port 7007. In real deployments, users may see only a single hostname over HTTPS via a reverse proxy.

This creates three distinct addresses to tell apart:

- **Public frontend URL:** the address users type into the browser.
- **Public backend URL:** the address JavaScript in the browser uses to call Backstage APIs.
- **Backend listen address:** the interface and port the Node.js process binds to inside the machine or container.

Backstage represents these addresses across separate settings. Mistakenly leaving localhost, using HTTP when users connect over HTTPS, or configuring CORS with the wrong hostname can result in a portal that loads its UI but fails API calls, breaks sign-in, or breaks only when placed behind a reverse proxy.

This lesson focuses on four common configuration keys:

| Key | Answers the Question | Used By |
| --- | --- | --- |
| **app.baseUrl** | At what URL do users access the frontend? | Frontend, auth flows, and components needing the app's base URL |
| **backend.baseUrl** | Through what URL does the browser reach the backend? | Frontend and clients needing to discover backend APIs |
| **backend.listen** | Which interface/port does the backend bind to in its runtime environment? | Backend process |
| **backend.cors.origin** | Which frontend origins are allowed to call the backend from a browser? | Backend CORS middleware |

Values must be determined according to the **actual request path**, not internal service names in Docker Compose or Kubernetes. For example, http://backstage-backend:7007 may be the internal address a reverse proxy connects to, but it is not necessarily a URL reachable from users' browsers.

## 2. Understanding URLs, Origins, and the Same-Origin Policy

### 2.1. URL Structure

A web URL can take the form:

~~~text
https://portal.example.com:443/catalog/default/component/payment-api?view=overview
|      |                  |   |                                      |
scheme host               port path                                   query
~~~

Browsers determine an **origin** from three components:

\[
\text{origin} = (\text{scheme}, \text{host}, \text{port})
\]

Therefore:

| URL | Origin |
| --- | --- |
| https://portal.example.com/catalog | https://portal.example.com |
| https://portal.example.com/docs | https://portal.example.com |
| https://portal.example.com:8443 | https://portal.example.com:8443 |
| http://portal.example.com | http://portal.example.com |
| https://api.example.com | https://api.example.com |

An origin does not include path, query string, or fragment. A different scheme, hostname, or port creates a different origin. Default HTTP/HTTPS ports are typically normalized by URL rules, but when configuring, specify the exact origin the browser actually sends.

**Two URLs on the same domain do not necessarily share the same origin.** http://portal.example.com and https://portal.example.com differ in scheme; https://portal.example.com and https://portal.example.com:8443 differ in port.

### 2.2. Same-Origin Policy

Browsers enforce the same-origin policy to restrict how a web page accesses resources on another origin. For example:

- Frontend http://localhost:3000 calling API http://localhost:7007: different ports, therefore different origins.
- Frontend https://backstage.example.com calling an API via the same hostname and scheme: same origin if the effective port also matches.
- Frontend https://portal.example.com calling API https://api.example.com: different hostnames, therefore different origins.

When a frontend calls a cross-origin backend, the browser requires the backend to return appropriate CORS headers. CORS is the mechanism by which a server declares which origins are allowed to read responses inside the browser.

### 2.3. CORS Is Not Authentication or Authorization

CORS is often mistaken for an API security layer. In reality:

- CORS is enforced by browsers when a web page calls a cross-origin resource.
- curl, backend-to-backend scripts, or non-browser clients are not governed by browser same-origin policy.
- CORS does not prove who the caller is and does not decide whether a user is authorized to deploy or read sensitive data.
- The backend must still authenticate credentials and check permissions on every API.

For instance, allowing only https://portal.example.com via CORS still permits an external non-browser script to send requests to the backend. The backend itself must reject requests lacking valid credentials or proper permissions.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backstage Frontend
    participant API as Backstage Backend
    B->>F: Open https://portal.example.com
    F->>API: GET API with Origin
    API-->>F: Response + Access-Control-Allow-Origin
    F-->>B: Display data if response is valid
    Note over B,API: CORS only controls response readability in the browser
    Note over API: Authentication and authorization must still be enforced on the backend
~~~

## 3. Role of Each Configuration Setting

### 3.1. app.baseUrl: Frontend Base Address

**app.baseUrl** is the base URL at which the Backstage frontend application is served to users. Its value must reflect the address users see in the browser address bar.

~~~yaml
app:
  baseUrl: https://backstage.example.com
~~~

In local development, the frontend typically runs at http://localhost:3000:

~~~yaml
app:
  baseUrl: http://localhost:3000
~~~

This value matters in flows that validate the frontend's origin, including popup-based sign-in steps. If a user visits via a hostname different from app.baseUrl, the auth flow may report an disallowed origin or the popup may fail to post results back to the parent window.

**Practical rule:** choose one canonical hostname for the portal and configure app.baseUrl to match that URL. If domain aliases exist, prefer redirecting aliases to the canonical hostname. Only maintain multiple origins when there is a clear product requirement and the entire sign-in, cookie, callback, and CORS flow has been verified.

### 3.2. backend.baseUrl: Backend Address Accessed by Clients

**backend.baseUrl** is the public base URL used by the frontend and related clients to call the Backstage backend. In a standard dev setup, the frontend runs on port 3000 while the backend runs on port 7007:

~~~yaml
backend:
  baseUrl: http://localhost:7007
~~~

In production, this value must be a URL **reachable by browsers**. Do not put internal Kubernetes DNS addresses or hostnames resolvable only inside containers if the frontend runs on users' machines.

Examples of two deployment patterns:

- Frontend and backend are published under the same hostname, with a reverse proxy routing API paths to the backend.
- Frontend and backend have separate hostnames, such as https://portal.example.com and https://api.example.com.

Do not confuse backend.baseUrl with internal pod-to-pod URLs. A reverse proxy might connect to http://backstage-backend:7007, whereas user clients must call https://api.example.com.

### 3.3. backend.listen: Process Bind Address

**backend.listen** controls the address and port the backend actually listens on. Example:

~~~yaml
backend:
  listen:
    host: 0.0.0.0
    port: 7007
~~~

- host 0.0.0.0 allows the process to accept connections across the container/host's network interfaces.
- port 7007 is the internal port the server binds to.

In local development, loopback may be used depending on how it is launched. In containers, if a reverse proxy or another pod must reach the backend, binding to an appropriate interface such as 0.0.0.0 is typically required.

**backend.listen is not the address the frontend uses to call APIs.** It can be 0.0.0.0:7007 while backend.baseUrl is https://backstage.example.com.

### 3.4. backend.cors.origin: Origins Allowed from Browsers

**backend.cors.origin** is the value or list of origins the backend accepts when handling cross-origin requests. With a single frontend:

~~~yaml
backend:
  cors:
    origin: https://portal.example.com
~~~

In development, the frontend origin may be http://localhost:3000:

~~~yaml
backend:
  cors:
    origin: http://localhost:3000
~~~

If multiple frontend origins genuinely need support, configure an allowlist per your Backstage version's schema. List-form example:

~~~yaml
backend:
  cors:
    origin:
      - https://portal.example.com
      - https://portal-staging.example.com
~~~

Origins never include a path. For example, https://portal.example.com/backstage still has the origin https://portal.example.com; do not include /backstage in the CORS origin value.

CORS configuration must match the Origin header sent by browsers. If the frontend and backend sit behind a reverse proxy on the same origin, requests are same-origin and do not need CORS for the browser to read responses. Even then, app.baseUrl and backend.baseUrl must still be accurate for routing and auth.

## 4. Relationship Between the Four Keys

Consider dev frontend on port 3000 and backend on port 7007:

~~~mermaid
flowchart LR
    U["Browser<br/>http://localhost:3000"] --> F["Frontend<br/>app.baseUrl"]
    F -->|"API request"| B["Backend public URL<br/>backend.baseUrl"]
    B -->|"Reverse proxy / network"| L["Backend process<br/>backend.listen"]
    F -. "Origin header" .-> C["CORS allowlist<br/>backend.cors.origin"]
    C -. "Allows matching origin" .-> L
~~~

| Setting | Dev Value | Meaning |
| --- | --- | --- |
| app.baseUrl | http://localhost:3000 | Users open the frontend here |
| backend.baseUrl | http://localhost:7007 | Browsers call the backend here |
| backend.listen.host | 0.0.0.0 or 127.0.0.1 | Backend bind interface |
| backend.listen.port | 7007 | Backend bind port |
| backend.cors.origin | http://localhost:3000 | Backend allows this frontend origin to make cross-origin calls |

Remember the chain:

1. Users open app.baseUrl.
2. Frontend calls APIs at backend.baseUrl.
3. Network/reverse proxy forwards requests to the process bound on backend.listen.
4. If the request is cross-origin, the backend checks CORS against backend.cors.origin.
5. After CORS, the backend continues authenticating and authorizing requests as normal.

## 5. Sample Configuration for Development

A typical local configuration:

~~~yaml
app:
  title: Engineering Portal
  baseUrl: http://localhost:3000

organization:
  name: Example Engineering

backend:
  baseUrl: http://localhost:7007
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: http://localhost:3000
    methods:
      - GET
      - HEAD
      - PATCH
      - POST
      - PUT
      - DELETE
~~~

In this configuration:

- Frontend develops at localhost:3000.
- Backend runs at localhost:7007.
- Browsers send requests from origin http://localhost:3000.
- Backend allows that origin to execute the listed methods.

Do not copy the frontend port into backend.baseUrl if the backend still runs on 7007. Likewise, do not put http://localhost:7007 into backend.cors.origin when the frontend actually runs on 3000.

### 5.1. When Are Credentials Needed?

Some authentication flows rely on cookies. When the frontend and backend are on different origins, browsers may need to send cookies alongside requests; in that case CORS must allow credentials and clients must send requests with the appropriate credentials mode.

Example configuration:

~~~yaml
backend:
  cors:
    origin: http://localhost:3000
    credentials: true
~~~

Only enable credentials: true when the auth/session flow truly requires it. When allowing credentials, do not use wildcard * for the allowed origin. The backend must respond with a specific origin and the allow-credentials header; browsers also require cookies to have appropriate SameSite, Secure, domain, and path attributes.

CORS credentials do not replace tokens or permission checks. Cookies may be sent, yet the backend must still validate the user's session and permissions.

### 5.2. Methods and Headers

CORS preflight requests occur when a request uses a method or header outside the browser's simple-request group. The browser sends an OPTIONS request prior to the actual request to ask whether the backend accepts the method/header.

If customization is needed, configure:

~~~yaml
backend:
  cors:
    origin: http://localhost:3000
    methods:
      - GET
      - HEAD
      - PATCH
      - POST
      - PUT
      - DELETE
    allowedHeaders:
      - Authorization
      - Content-Type
      - Accept
      - X-Requested-With
    credentials: true
~~~

Only declare allowedHeaders when there is a clear requirement; the list must include the actual headers sent by clients. If configured too narrowly, preflight requests can fail even when the origin matches. Inspect requests in DevTools before adding headers.

## 6. Production Deployment Behind a Reverse Proxy

### 6.1. Single-Hostname Model

This model is typically easier to operate: users visit only https://backstage.example.com. The reverse proxy serves the frontend and forwards API requests to the internal backend.

~~~mermaid
flowchart TB
    B["Browser<br/>https://backstage.example.com"] --> RP["Ingress / Reverse Proxy<br/>TLS termination"]
    RP -->|"UI / static assets"| FE["Frontend assets"]
    RP -->|"/api/*"| BE["Backstage backend<br/>internal:7007"]
    BE --> DB["Database / integrations"]
~~~

Illustrative configuration:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
~~~

In this model, the reverse proxy must forward the exact API paths Backstage uses to the backend. If frontend assets are also served by the backend, proxy configuration may be simpler depending on the deployment model. Because the browser sees frontend and API on the same origin, CORS does not need to be opened to another hostname.

The internal upstream address, such as http://backstage-backend:7007, is configured in the reverse proxy or service discovery. Do not put that hostname into backend.baseUrl if browsers cannot resolve/reach it.

### 6.2. Separate Frontend and Backend Hostname Model

An organization may separate frontend and backend:

- Frontend: https://portal.example.com
- Backend: https://api.backstage.example.com

Illustrative configuration:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods:
      - GET
      - HEAD
      - PATCH
      - POST
      - PUT
      - DELETE
~~~

In this case:

- Browsers load the app from portal.example.com.
- Clients call APIs at api.backstage.example.com.
- Because the two hostnames differ, browsers send CORS requests.
- The backend permits only the designated frontend origin.

Both hostnames need proper DNS, TLS certificates, ingress, and routing. If auth providers are configured, provider callback/redirect URLs must also match the configured public addresses.

### 6.3. Reverse Proxies Must Preserve Scheme, Host, and Paths

TLS usually terminates at the ingress or load balancer. The backend may receive HTTP requests from the proxy even though users connect over HTTPS. Configure the proxy to forward host/protocol information appropriate to your deployment model, typically via headers such as Host, X-Forwarded-Host, and X-Forwarded-Proto.

If the application or middleware needs to trust forwarded headers, enable trust-proxy settings only for trusted proxies per deployment guidance. Never trust forwarded headers sent directly by Internet clients.

Common proxy mistakes:

- Proxy routes /api to the wrong upstream, causing Catalog/Auth endpoints to return 404.
- Proxy strips prefixes so backend.baseUrl and routes no longer align.
- Proxy reports HTTP scheme to the backend even though browsers access HTTPS, causing incorrect redirects or callbacks.
- Proxy overwrites Host improperly, making auth callbacks or generated URLs point to internal hostnames.
- WebSockets or long-request timeouts are misconfigured when plugins rely on those connections.

Trace a request's path from browser to backend before tweaking CORS. CORS cannot fix a misrouted reverse proxy.

## 7. Multi-Environment Configuration

Typically, keep base configuration in app-config.yaml and use environment files to override values that vary across local, staging, and production.

Example:

~~~yaml
# app-config.yaml
app:
  title: Engineering Portal

backend:
  listen:
    host: 0.0.0.0
    port: 7007
~~~

~~~yaml
# app-config.development.yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
~~~

~~~yaml
# app-config.production.yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  cors:
    origin: https://backstage.example.com
~~~

Backstage can merge multiple configuration files; later-loaded files take higher precedence. With the BACKSTAGE_ENV mechanism, verify the actual file order and note that local files can override environment configs. Configuration can also be passed via --config flags.

Environment variables can be used to reuse an image across environments:

~~~yaml
app:
  baseUrl: ${BACKSTAGE_APP_URL}

backend:
  baseUrl: ${BACKSTAGE_BACKEND_URL}
  cors:
    origin: ${BACKSTAGE_CORS_ORIGIN}
~~~

Backstage supports environment variable substitution using `${VARIABLE}` syntax inside configuration files. Variables must exist when loading configuration; if missing, values may not resolve as expected and the app may fail to start.

In addition, individual values can be overridden with environment variables prefixed with APP_CONFIG_, such as APP_CONFIG_app_baseUrl. Use this mechanism selectively; environment configuration files are generally easier to review and track when multiple related keys exist.

**Do not store secrets in frontend config.** app-config.yaml is shared between frontend and backend, yet only configs with appropriate visibility are permitted in the frontend. Use Backstage's schema/visibility, secret managers, and environment variables for sensitive credentials.

## 8. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| UI loads but API reports CORS error | backend.cors.origin does not match browser origin | Inspect Origin request header and Access-Control-Allow-Origin response |
| API requests go to localhost:7007 on user machines | backend.baseUrl set to localhost in production | Inspect request URLs in Network tab |
| Backend starts but proxy cannot connect | Bound to loopback or wrong backend.listen/port | Check container port, service targetPort, and listen host |
| Sign-in reports origin not allowed | app.baseUrl differs from the origin the user visits | Compare address bar with app configuration |
| Popup login opens but fails to finish | Domain alias, scheme, or callback URL mismatch | Trace popup redirects and origins |
| Preflight returns 403/405 or lacks expected headers | Method/header excluded from CORS policy or proxy blocks OPTIONS | Inspect OPTIONS request, requested method, and requested headers |
| Request carries cookies but backend ignores them | credentials, SameSite/Secure, or cookie domain incorrect | Inspect cookies in browser and request credentials |
| /api/... endpoints return 404 | Incorrect proxy rewrite/strip prefix or wrong backend URL | Check request paths at proxy and backend |
| Redirect produces HTTP URL while public URL is HTTPS | Forwarded protocol/host not passed properly or not trusted in config | Check response Location header and proxy headers |

### 8.1. Origin Errors in Auth

A common error looks like:

~~~text
Login failed; caused by NotAllowedError:
Origin 'https://portal.example.com' is not allowed
~~~

Check:

1. Which URL are users actually opening the portal with?
2. Does app.baseUrl in backend config have that exact same origin?
3. Is the backend loading the right production config file?
4. Does the reverse proxy redirect aliases to the canonical hostname?
5. Do auth provider callback/redirect URLs match the public backend URL?

Backstage documents auth.experimentalExtraAllowedOrigins for certain multi-origin scenarios, though this is an experimental configuration. Do not use it to mask a wrong hostname in app.baseUrl. If your organization genuinely needs multiple origins, test behavior against your Backstage version, auth providers, and complete popup flows before deploying to production.

### 8.2. CORS Preflight Errors

A preflight is an OPTIONS request the browser sends before the actual request in certain cases, such as when the frontend sends Authorization or Content-Type: application/json in a cross-origin request.

The browser may send:

~~~http
OPTIONS /api/catalog/entities HTTP/1.1
Host: api.backstage.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization,content-type
~~~

The backend must respond with headers allowing the appropriate origin, method, and headers. If a proxy blocks OPTIONS or CORS middleware is not applied at the right layer, the actual request may never be sent.

Do not solve this by opening all origins and methods. Identify the exact origin, methods, and headers clients require.

## 9. Configuration Verification Workflow

### Step 1 — Validate Loaded Configuration

From the Backstage app root directory, run:

~~~bash
yarn backstage-cli config:check
~~~

This checks configuration against schemas of installed packages. If the project has multiple config files or uses --config flags, run the check with the exact same file set used at startup.

You can generate the current configuration schema documentation:

~~~bash
yarn backstage-cli config:docs
~~~

This helps verify which keys are actually supported by installed packages and which keys can be exposed to the frontend.

### Step 2 — Cross-Check URLs in the Browser

Open DevTools → Network:

- Note the frontend page URL in the address bar.
- Find an API request such as /api/catalog/entities.
- Inspect Request URL and Origin.
- Inspect response headers, especially Access-Control-Allow-Origin, Access-Control-Allow-Credentials, and status.
- If OPTIONS appears, inspect the preflight request/response before the actual request.

Do not inspect only YAML files; inspect the **actual resolved values after merging configuration**.

### Step 3 — Test Preflight with curl

Example with frontend https://portal.example.com and backend https://api.backstage.example.com:

~~~bash
curl -i -X OPTIONS "https://api.backstage.example.com/api/catalog/entities" \
  -H "Origin: https://portal.example.com" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: authorization,content-type"
~~~

Read the response headers:

- Access-Control-Allow-Origin must match the allowed origin.
- Access-Control-Allow-Methods must include the method requested by the browser.
- Access-Control-Allow-Headers must include the requested headers.
- If credentials are used, the response must allow credentials and the origin must be specific, not a wildcard.

curl does not enforce the same-origin policy, so this command only tests HTTP responses. A successful curl result does not prove browsers will accept the request; you still must verify with DevTools and real cookies.

### Step 4 — Check Routing and Backend

If CORS headers are right yet APIs still fail:

- Check reverse proxy upstreams.
- Verify the backend binds to the proper interface/port.
- Verify whether /api/<plugin-id> paths are preserved or rewritten properly.
- Read backend logs to distinguish 401, 403, 404, 5xx, and timeouts.
- Confirm requests reach the right instance/environment.

### Step 5 — Verify Auth End-to-End

Test a fresh sign-in session from the canonical hostname:

1. Open the portal using the production URL.
2. Sign in with the configured provider.
3. Verify redirect/callback.
4. Reload the page to test session refresh.
5. Call an authenticated API.
6. Confirm unauthorized users still receive appropriate 403/401 responses.

If domain aliases exist, test alias redirects and confirm the final URL matches app.baseUrl.

## 10. Pre-Production Configuration Checklist

- [ ] app.baseUrl is the public URL users actually visit.
- [ ] backend.baseUrl is a backend URL reachable by browsers.
- [ ] backend.listen binds to the right interface and port inside the container/host.
- [ ] backend.cors.origin allows only required frontend origins.
- [ ] CORS origins contain no paths or query strings.
- [ ] If multiple origins exist, each is explicitly defined and tested against the current version's schema.
- [ ] credentials is enabled only when auth/session flows require cross-origin cookies.
- [ ] Wildcard origins are never combined with credentials.
- [ ] Reverse proxy routes API paths accurately and forwards appropriate scheme/host headers.
- [ ] Auth callback/redirect URLs match public URLs.
- [ ] HTTPS is used in production.
- [ ] APIs still authenticate and authorize independently of CORS.
- [ ] Configuration is validated with CLI tools and verified via the browser Network tab.

## 11. Hands-On Exercise

A platform team has the following configuration:

~~~yaml
app:
  baseUrl: https://portal.company.example

backend:
  baseUrl: http://backstage-backend:7007
  listen:
    host: 127.0.0.1
    port: 7007
  cors:
    origin: http://localhost:3000
~~~

Users visit https://portal.company.example. The frontend renders the home page, but Catalog fails to load; sign-in occasionally reports an disallowed origin.

Answer:

1. What is wrong with backend.baseUrl if the hostname backstage-backend resolves only inside the cluster?
2. Is backend.listen.host appropriate if the backend must accept connections from a proxy in another container/network?
3. Does backend.cors.origin match the origin browsers send?
4. Does app.baseUrl match the hostname users are opening?
5. How should the configuration and reverse proxy be redesigned if you want only a single public hostname?

**Reference hints:** use a public hostname or same-origin proxy URL for backend.baseUrl; bind the backend to an interface reachable by the proxy; set CORS origin to the actual frontend origin if frontend/backend are cross-origin. app.baseUrl must match the canonical URL users see. Verify both /api routes and auth redirects after fixing.

## 12. Key Takeaways

- **app.baseUrl** describes the frontend base URL users access.
- **backend.baseUrl** describes the backend URL clients use; it can differ from internal addresses.
- **backend.listen** is the interface and port of the backend process.
- **backend.cors.origin** is the origin allowlist for browser cross-origin requests; an origin includes only scheme, host, and port.
- CORS does not replace authentication/authorization and does not protect APIs from non-browser clients.
- When running behind a reverse proxy, check public URLs, upstreams, forwarded headers, and path routing as one unified flow.

## References

1. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — structure of app-config.yaml, app.baseUrl, backend.baseUrl, multi-file configs, and environment variables.
2. [Backstage — Static Configuration](https://backstage.io/docs/conf/) — configuration load order, schemas, and validation commands.
3. [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/) — errors when origins do not match app.baseUrl and how to investigate auth.
4. [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/) — examples of public URLs, backend listen, and CORS in deployments.
5. [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/) — backend HTTP routing, auth policies, and trust proxy.
6. [MDN — Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin) — origin definition by scheme, host, and port.
7. [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS) — preflight, credentials, and CORS response headers.
