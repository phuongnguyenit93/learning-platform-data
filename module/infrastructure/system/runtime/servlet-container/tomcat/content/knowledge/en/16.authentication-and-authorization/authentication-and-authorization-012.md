# Diagnosing 401 and 403 Responses by Responsibility Boundary

In a Java web system running Apache Tomcat, **401 Unauthorized** and **403 Forbidden** errors can originate from many places: CDN/WAF, reverse proxy, Connector, Catalina Valves, container authentication, security Filters/frameworks, or the Servlet/controller itself. Users see only a status code, while operators must determine **which component made the denial decision, which components merely forwarded the response**, and whether it reflects a misconfiguration or intended security policy.

For instance, the same `GET /admin` request might receive 401 from the BASIC Authenticator requesting login, 403 from a Realm omitting the `admin` role, 403 from `RemoteAddrValve` blocking an IP, 403 from a framework CSRF Filter, or 403 from a WAF before ever touching Tomcat. Editing `web.xml` or adding roles before isolating the originating layer often misses the root cause and risks unintentionally widening access.

This lesson belongs to the **Authentication and Authorization** chapter of the **`RUNTIME_SERVLET_CONTAINER_TOMCAT`** module, geared toward production operations and incident response. It emphasizes reading HTTP semantics accurately, isolating the responsible boundary, and gathering evidence safely. Examples use hypothetical hosts and applications rather than ready-to-paste production configs.

## 1. How do HTTP 401 and 403 differ?

| Status | Standard HTTP meaning | Typical next step |
|---|---|---|
| **401 Unauthorized** | Request lacks valid authentication credentials for the target resource | Re-authenticate, supply valid credentials, or handle expired session/token |
| **403 Forbidden** | Server understood the request yet refuses to authorize it per policy | Check permissions, roles/scopes, IP allowlists, policies, or other security controls |

Although 401 is named "Unauthorized," in HTTP semantics it pertains to **authentication** (proving identity). 403 generally relates to **authorization** (what you may do), yet do not infer 403 always means the user is logged in: a WAF or Valve can reject an unauthenticated client purely based on IP address or request pattern.

### WWW-Authenticate header and status 401

Per HTTP semantics, a server generating 401 must send at least one **`WWW-Authenticate`** challenge applicable to the protected resource. Example for BASIC authentication:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Operations"
Cache-Control: no-store
Content-Length: 0
~~~

Example for an API using Bearer tokens:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"unauthenticated"}
~~~

These are illustrative responses. Not every session/cookie system returns challenges like BASIC/Bearer APIs. With **FORM authentication**, the server typically redirects users to a login page with `302` rather than returning 401 on the initial request. Frameworks may also emit JSON 401, redirects, or other statuses per configuration.

If a 401 lacks `WWW-Authenticate` entirely, check whether a framework, reverse proxy, or application emitted a non-standard 401. Conversely, **seeing `WWW-Authenticate` does not prove Tomcat generated the response**: an upstream proxy or identity gateway can generate that header too.

### 403 and additional challenge details

403 does not require `WWW-Authenticate`. A Bearer API receiving a valid token that lacks a required scope may return 403 with a scope challenge per the Bearer token specification, such as:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

By contrast, 403 responses from `RemoteAddrValve` IP blocks, CSRF Filters, or WAF rules rarely carry challenges or uniform formats. Error bodies may be produced by Tomcat, a framework, a proxy, or a custom `error-page`; **error page HTML alone is not enough proof of who denied the request**.

### When do 404, 302, or TLS failures appear instead of 401/403?

- An application may deliberately return **404** to avoid revealing the existence of resources a client cannot access.
- FORM login or OIDC/SAML typically redirects (**302/303**) to a login page or identity provider before permitting the original request.
- When **mTLS** rejects a client certificate during the TLS handshake, no HTTP request exists yet, so no Servlet-generated 401/403 occurs.
- Browser-blocked CORS is not necessarily an HTTP 403; the browser may hide the response from JavaScript even when the network call returned 200. Conversely, an `OPTIONS` preflight can genuinely receive 401 or 403.

Capture **the entire redirect chain and auxiliary requests**, not just the final status shown by the UI.

## 2. Responsibility boundary map

~~~mermaid
flowchart TD
    CL["Browser / API client"] --> EDGE["CDN / WAF / API gateway"]
    EDGE --> LB["Ingress / reverse proxy / load balancer"]
    LB --> CON["Tomcat Connector / Coyote"]
    CON --> PIPE["Catalina Engine / Host / Context Pipeline"]
    PIPE --> VALVE["Valve: RemoteAddr / RemoteCIDR / Authenticator"]
    VALVE --> FILTER["Servlet Filter / framework security chain"]
    FILTER --> APP["Servlet / Controller / Application policy"]
    APP --> DEP["Identity provider / database / downstream"]
    EDGE -. "May return 401/403" .-> CL
    LB -. "May return 401/403" .-> CL
    VALVE -. "May deny" .-> CL
    FILTER -. "May deny" .-> CL
    APP -. "May deny" .-> CL
~~~

The diagram maps **where denial decisions can occur**, without implying every request traverses every box. With multiple proxies or service meshes, authentication layers may sit outside the JVM. When an app calls downstream services, it may also translate a downstream 401/403 into its own response; distinguish the **business failure source** from the **component emitting the client HTTP status**.

| Boundary | Typical actors | Priority investigation clues |
|---|---|---|
| Client/browser | Cookies, `Authorization` header, CORS preflight, redirects | Network timeline, request method, cookie/path, challenge |
| CDN/WAF/gateway | IP rules, bot scores, access policy, token validation | Edge request ID, rule/action logs, whether upstream was called |
| Reverse proxy/ingress | Basic auth, IP allow/deny, `auth_request`, route/Host | Proxy access/error logs, `upstream_status`, `upstream_addr` |
| Connector/Coyote | HTTP parsing, header limits, TLS/port, protocol limits | Connector logs, status code, packet/TLS diagnostics |
| Catalina Valve | `RemoteAddrValve`, `RemoteCIDRValve`, Authenticator | Valve/Authenticator config, real client IP, Realm, logs |
| Container security | `web.xml` `security-constraint`, Servlet security annotations, role mapping | URL/method constraints, principal and roles, Realm |
| Filter/framework | Spring Security, CSRF/CORS, token/session checks | Filter chain match, `AuthenticationEntryPoint`, `AccessDeniedHandler` |
| Controller/application | Business permissions, tenant, resource owner | Application audit events, request ID, business policy |
| Downstream | Identity provider, sibling APIs, database policies | Trace spans, upstream/downstream status mapping |

**Key principle:** a request must pass upper layers to reach lower layers. If a WAF returns 403 without forwarding, Tomcat will have no matching access log entry. If Tomcat's access log records the request, that proves it reached Tomcat—**not that a Filter or controller ran**.

## 3. Outside-in diagnostic workflow

First capture a **reproducible** request without leaking credentials:

1. Record UTC timestamp, host, path, method, query, and environment.
2. Record status, `WWW-Authenticate`, `Location` (if redirected), content type, request/trace ID, and cache headers.
3. Check for multi-step redirects; distinguish initial `GET`/`POST` requests from login callbacks.
4. Confirm the request hit the expected domain, virtual Host, context path, and backend.
5. Locate the matching entry in edge/proxy access logs, then Tomcat access logs, using the request ID or timestamp/method/URI.
6. When 401/403 appears at a layer, check whether that layer generated the response or proxied it from upstream.
7. Only after pinpointing the source should you analyze the corresponding permission, Realm, Filter, or controller configuration.

### Command to inspect responses without sending secrets

~~~bash
curl --silent --show-error --dump-header - \
  --output /dev/null \
  https://app.example.com/orders/admin
~~~

This uses `GET` and discards the body to inspect headers. Never default to `curl -I` in place of `GET`: `HEAD` can hit different mappings or policies than `GET`, and endpoints not supporting `HEAD` behave differently.

To observe statuses along a redirect chain in an authorized test environment:

~~~bash
curl --silent --show-error --location \
  --max-redirs 5 --dump-header - \
  --output /dev/null \
  https://app.example.com/orders/admin
~~~

Never output real `Authorization` headers or cookies to public logs. Follow redirects only against trusted hosts; verify which identity provider redirects target before automating. Use a test harness with safe credential management to compare anonymous, authenticated, and authorized calls.

### Capturing a minimal evidence set

| Field | What to record | Purpose |
|---|---|---|
| Client request | Method, path, `Host`, TLS scheme, timestamp | Pinpoints exact route and HTTP method |
| Client response | Status, `WWW-Authenticate`, `Location`, response ID | Identifies failure shape and redirects |
| Proxy | Status sent to client, upstream status, upstream address | Separates proxy denials from upstream denials |
| Tomcat | Whether request appears in access log; logged status | Confirms request reached the container |
| Security component | Which rule/Valve/Filter/Authenticator denied | Provides verifiable root cause |
| Principal/roles | Authenticated or not; holds required role/scope | Separates missing identity from missing permission |
| Deploy/config | WAR version, Host/Context, proxy config, policy | Avoids confusing stale and new configs |

Never put `Session ID`/`JSESSIONID`, passwords, tokens, or raw `Authorization` headers as evidence in tickets. Record header presence/absence, scheme, and correlation IDs designed without secrets.

## 4. CDN, WAF, and reverse proxy boundaries

In production systems, many 401/403 responses occur **before requests reach Tomcat**:

- CDN/WAF denies by IP, geolocation, bot score, rate limit, method, URI, managed rules, or anomalous request signatures.
- API gateway validates JWTs/API keys or enforces scopes.
- Nginx/Apache HTTP Server enforces Basic auth, allow/deny rules, `auth_request`, or network controls.
- Ingress/service mesh performs external authorization via a policy service.

A 403 from a WAF does not prove Tomcat's Realm authenticated a user and rejected their role. A 401 from a gateway does not prove the app's HTTP session expired.

### Evidence from proxy and upstream

When proxies forward requests, distinguish **status sent to client** from **status received from upstream**. In Nginx, variables like `status`, `upstream_status`, and `upstream_addr` can be included in approved access log formats.

Two illustrative cases:

~~~text
time=2026-11-28T09:10:00Z request_id=req-a status=403 upstream_status=- upstream_addr=-
time=2026-11-28T09:11:00Z request_id=req-b status=403 upstream_status=403 upstream_addr=10.0.1.12:8080
~~~

In the first line, the proxy logged no upstream response for this request—suggesting the edge/proxy handled it, though matching rules and logs must still be checked. In the second line, upstream returned 403 and the proxy forwarded it to the client; investigate Tomcat/the app rather than blaming the proxy. Log formats, retries, multiple upstreams, and `upstream_status` behavior vary by config; never draw conclusions from a single log field alone.

### Checking wrong Host or route

Tomcat's Engine selects a virtual Host from the incoming `Host` header, while reverse proxies may rewrite paths or pick the wrong upstream. Consequently, a request thought to target `/orders/admin` may actually hit a different app/Context with another policy.

From an authorized administrative network, you can test the backend directly while preserving `Host`:

~~~bash
curl --silent --show-error --dump-header - \
  --output /dev/null \
  -H 'Host: app.example.com' \
  http://10.0.1.12:8080/orders/admin
~~~

Addresses and hosts are illustrative. If the backend uses TLS, supply proper hostname/SNI and valid certificates; never disable TLS verification as a workaround. If the public path returns 403 while direct backend access succeeds, that narrows where the difference occurs—**without proving the proxy is broken**, since bypassing the proxy also changes source IP, headers, scheme, and authentication context.

### Remote IP and forwarded headers

Behind a proxy, Tomcat sees the proxy's IP as the TCP peer address. When a Valve restricts by IP, verify whether `RemoteIpValve` is present, where it sits, and which proxies it trusts. Misconfigured `Forwarded`/`X-Forwarded-For` handling can cause `RemoteAddrValve` to block all users or, worse, trust client-forged IPs.

Never "fix" a 403 by trusting `X-Forwarded-For` from everyone. Configure `internalProxies`/`trustedProxies` to match real topology, make proxies sanitize client-sent headers, and block direct access to the Tomcat backend.

## 5. Connector, Valve, and Tomcat container security boundaries

### Connector is not the entire authentication layer

Connector/Coyote handles HTTP/TLS parsing and hands requests to Catalina. Protocol errors like malformed HTTP requests, oversized headers, or TLS handshake failures produce other statuses (such as 400/431), connection resets, or transport errors—**not application authorization 401/403s**.

Client certificate checks on the Connector can reject clients during the TLS handshake before any HTTP request exists. If clients report TLS errors rather than HTTP statuses, inspect handshakes, truststores, certificate chains, and TLS termination first rather than searching Servlet Filters.

### Valves can short-circuit before Servlets

Several Valves enforce address-based access control:

- `RemoteAddrValve`: regex allow/deny on IP addresses.
- `RemoteCIDRValve`: CIDR network rules.
- `RemoteHostValve`: decisions by remote hostname, if enabled.
- Authenticator Valve: coordinates Catalina authentication with Realms and security constraints.

A Valve can deny a request **without invoking subsequent Valves**. Neither Servlet Filters, controllers, nor app-level loggers run. When app logs show nothing while Tomcat's access log shows 403, a Valve is a prime suspect, though other early-stopping components must still be checked.

Illustrative Host-level allowlist example:

~~~xml
<Host name="app.example.com" appBase="webapps">
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="10.20.0.0/16,192.0.2.0/24" />
</Host>
~~~

These networks are placeholders. This is a **Host-level policy**; deploying it verbatim on a public site will return 403 to most clients. Match the Engine/Host/Context scope, reverse proxy topology, and trusted IP ranges carefully.

Some Valves support custom status codes and denial logic per version. Do not assume every custom Valve returns 403: custom implementations can emit different codes. Inspect exact `className`, `allow`/`deny` attributes, Pipeline order, and related logs.

### Tomcat Authenticator, Realm, and role decisions

Tomcat implements container-managed security via `web.xml`, Servlet security annotations, Authenticator Valves, and Realms. Each part's responsibility:

| Component | Responsibility |
|---|---|
| Security constraint | Defines which URLs and HTTP methods require auth or which roles are allowed |
| Login config | Selects `BASIC`, `DIGEST`, `FORM`, or `CLIENT-CERT` per supported setup |
| Authenticator | Handles challenges, logins, sessions/principals per container mechanism |
| Realm | Verifies identity and role/credential data from the configured source |
| Authorization check | Determines whether the user holds the role demanded by the constraint |

Example BASIC authentication configuration for `/admin/*` in `web.xml`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Operations area</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>operator</role-name>
    </auth-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Operations</realm-name>
</login-config>

<security-role>
    <role-name>operator</role-name>
</security-role>
~~~

In this model:

1. Sending no valid credentials to `/admin/*` typically yields **401** with `WWW-Authenticate: Basic`.
2. Valid credentials where the Realm does not map the user to `operator` typically yield **403** on role-restricted resources.
3. Users holding `operator` pass through, though Filters/controllers may still deny per app policy.

This illustrates **one specific auth mechanism**, not a promise every Tomcat app emits this exact status pair. FORM auth redirects to a login page; client certificates can fail at TLS; framework auth may handle responses itself.

### Very common mistakes in web.xml

- URL pattern mismatches the Context path: patterns in `web.xml` are relative to the Context, excluding the context path.
- Restricting only one HTTP method while forgetting others: constraining `GET` does not protect `POST`/`PUT`/`DELETE` without matching constraints.
- Role names in `auth-constraint` differ from roles actually returned by the Realm, including case sensitivity.
- A `security-constraint` with an **empty `auth-constraint`**: per Servlet semantics this means deny-all for matching requests, not "no role required."
- Omitting `auth-constraint` altogether is a different state: having only `web-resource-collection` does not require a role.
- Annotations and `web.xml` interact under Servlet spec rules; never guess from partial config.

When using container-managed security, `request.getUserPrincipal()` and `request.isUserInRole(...)` inspect container-authenticated identity and mapped roles. If the app uses a custom authenticator storing data only in a framework `SecurityContext`, those Servlet APIs may not reflect framework login state; inspect the active auth mechanism directly.

## 6. Servlet Filter and security framework boundaries

After requests pass Valves and route into a Context/Wrapper, Servlet Filters can enforce authentication and authorization before controllers. In frameworks like Spring Security, equivalent components include:

- Authentication filter: extracts sessions/tokens, verifies credentials, or builds security contexts.
- `AuthenticationEntryPoint`: chooses the response when authentication is required (typically 401 for APIs or login redirect for browsers).
- `AccessDeniedHandler`: handles authenticated requests lacking sufficient permissions (typically 403).
- CSRF filter: rejects state-changing requests missing or carrying invalid CSRF tokens; typically 403 by default in many frameworks.
- CORS filter: handles `Origin` and `OPTIONS` preflight; invalid CORS requests may be blocked.

Exact class names and behaviors vary by framework version. **Never assume using Spring Security means 401 always stems from a bad JWT and 403 always means a missing role**: custom Filters may return other codes, endpoints may match unexpected chains, and exception handlers can transform responses.

### Illustrative scenarios

| Scenario | Possible observed outcome | What to investigate |
|---|---|---|
| Missing Bearer token on protected API | 401 with Bearer challenge | Token extraction, endpoint matcher, entry point |
| Expired Bearer token or bad signature | 401 | Issuer, audience, clock skew, key rotation, validation logs |
| Valid token lacking scope | 403 | Scope/authority mapping, policy |
| Browser has session yet `POST` lacks CSRF token | 403 | CSRF filter and token flow; do not blindly add roles |
| `GET` succeeds, `OPTIONS` gets 401 | 401 before real request is sent | Whether preflight hits auth chain or proxy blocks `OPTIONS` |
| Browser reports CORS on API while curl returns 200 | Browser blocks reading response | `Access-Control-Allow-Origin`, credentials, preflight; do not confuse with server 403 |
| Logged-in user denied on admin endpoint | 403 or custom status | Role/tenant/resource ownership |

To analyze Filters, log internal audit fields capturing the **matched filter chain**, policy/decision name, and request ID. Never log sensitive credentials/claims—especially raw JWTs, Cookies, or CSRF tokens—just for debugging.

## 7. Sessions, cookies, and SSO: why do users say they logged in yet still get 401?

A request the user believes is "logged in" can still arrive at Tomcat **without a valid session**. Possibilities include:

- `JSESSIONID` cookie expired or session was invalidated via timeout, logout, or redeploy.
- Cookie carries `Secure` while the browser hits plain HTTP; browsers withhold `Secure` cookies over HTTP.
- Cookie `Path`/`Domain` mismatches API path/host; browser sends cookie to UI pages but omits it on backend API URLs.
- `SameSite` rejects cookies on cross-site redirects/callbacks in SSO flows.
- Multiple `JSESSIONID` cookies exist with differing `Path`/`Domain`; server reads an unexpected one.
- Load balancer routes to a node lacking that session without replication/shared store or working sticky sessions.
- Authentication token expired, has wrong audience/issuer, or was revoked at the IdP; this differs from a missing role.

With Tomcat FORM auth, missing sessions typically trigger a **302 back to the login page** rather than 401. With cookie/session APIs using custom Filters, the symptom may be JSON 401. Never diagnose solely from "I already logged in" or status code alone.

### Inspecting sessions without exposing values

1. In DevTools, check whether the browser **actually sent the Cookie** on the failing request (never copy the raw ID).
2. Inspect cookie name, `Path`, `Domain`, `Secure`, `SameSite`, and expiration.
3. Confirm the exact Context, virtual Host, and instance handling the request.
4. Check session timeouts, logout/invalidation events, and post-login session ID rotation.
5. In clusters, verify sticky routing or session replication across nodes.
6. With SSO/OIDC, inspect login redirects/callbacks, IdP session state, and how the app establishes internal sessions.

**Note:** cached HTML pages or frontend shells can keep rendering a "logged-in" UI even after the backend session expires. Inspect the failing API call itself rather than trusting the UI state.

## 8. Roles, scopes, and per-resource permissions: why do valid users still get 403?

After authentication, authorization can evaluate multiple layers:

| Permission type | Example | Responsible component |
|---|---|---|
| Container role | `operator`, `admin` | Realm and `security-constraint` |
| Framework authority/scope | `orders:read`, `orders:write` | Security filter/method interceptor |
| Per-object permission | Users view only their own orders | Service/controller and business layer |
| Per-tenant permission | Tenant A user cannot view Tenant B data | Application policy/authorization service |
| Network permission | Only admin subnet may call `/admin` | WAF/proxy/Valve |
| Device/context permission | Sensitive actions require recent MFA | Identity gateway, framework, or app |

"Fixing" a 403 by granting every role to users or removing constraints is dangerous. Check **intended permissions**, actual granted permissions, which specific policy matched, and recent configuration changes.

### Example distinguishing container vs. business permissions

Suppose a Servlet requires role `operator`, and internally verifies ownership:

~~~java
if (!request.isUserInRole("operator")) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}

if (!orderService.canAccess(request.getUserPrincipal(), orderId)) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}

orderService.renderOrder(orderId, response);
~~~

This is an abbreviated example, not complete production code. A request can pass the `operator` role check yet still receive 403 because `orderId` belongs to another account/tenant. Conversely, a 403 occurring **before** the controller executes cannot come from `canAccess` inside that controller.

If a framework does not synchronize principals to `HttpServletRequest`, use the framework's identity API instead of assuming `getUserPrincipal()` is always valid. For multi-tenant resources, never treat a URL ID as proof of ownership; verify permissions against server-side data.

## 9. HTTP methods, CSRF, and CORS: same URL, different error

A frequent issue is `GET /orders/123` working while `POST /orders/123` returns 403. This is not necessarily a role error:

- CSRF Filters typically enforce tokens on state-changing methods; `GET` passes without a token while `POST` is denied.
- Method-specific `security-constraint` rules protect methods differently.
- API gateways enforce method allowlists and reject before Tomcat.
- Controllers/services allow actions only in certain resource states—for example, locked orders cannot be edited.

### Distinguishing CORS from a true 403

Browsers send an **`OPTIONS` preflight** before certain cross-origin requests. If `OPTIONS` demands authentication or is denied by a proxy/Filter, the browser reports a CORS error and never sends the real `POST`/`PUT`.

When investigating:

1. Check the Network tab for an `OPTIONS` call preceding the actual request.
2. Check the status **of `OPTIONS` specifically** alongside `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.
3. Verify whether preflight is handled by proxy/`CorsFilter` ahead of authentication checks.
4. For cross-origin requests with credentials, never combine `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`.
5. If the real request actually went out and returned 403, investigate authorization/CSRF on that real request.

CORS governs browser response reading; it is **not an authentication mechanism**. Opening all Origins to "fix a 403" risks data leaks, especially with credentials.

### HTTP transport guarantees

A `security-constraint` can specify `CONFIDENTIAL` to require HTTPS. When requests hit an HTTP Connector, Tomcat may redirect to HTTPS via `redirectPort` if configured; if transport requirements cannot be satisfied, it can deny with 403 depending on case and version. Here, the cause is **transport policy**, not a missing user role.

When TLS terminates at a reverse proxy, verify whether Tomcat learns the original HTTPS scheme via proxy config/trusted forwarded headers. Never blindly trust `X-Forwarded-Proto` from external clients.

## 10. Error pages and exception handlers can mask the true source

Tomcat can dispatch to a configured error page when an earlier component calls `sendError` or throws an error. Example:

~~~xml
<error-page>
    <error-code>403</error-code>
    <location>/errors/forbidden</location>
</error-page>
~~~

In this case, the response body may display branded application HTML even though an Authenticator Valve or constraint emitted the 403 before the business controller ran. Framework exception handlers can likewise turn `AccessDeniedException` into JSON 403.

Points to verify:

- Which component **set the status first**, and why?
- Did an error dispatch happen after the initial status was set?
- Was the error body replaced by Tomcat, `error-page`, a framework, or a reverse proxy?
- On Filters, was the dispatcher type `REQUEST` or `ERROR`? Which Filter mappings applied?
- Did the proxy intercept errors, rewrite statuses, or replace bodies?

**Never rely on the visual style of a 403 page as conclusive proof.** A branded error page does not prove the controller ran; a default Tomcat error page does not prove the container denied it, since app code can call `response.sendError(403)`.

## 11. Establishing observability at the right boundaries

Attach a unique correlation ID to each request and propagate it across layers:

~~~text
Client
  -> Edge request ID
  -> Proxy request ID / upstream node
  -> Tomcat access log
  -> Authenticator/Filter security event
  -> Application audit event
  -> Downstream trace (if any)
~~~

If clients supply `X-Request-ID`, proxies should validate/overwrite or separate sources to prevent log spoofing/collisions. Correlation IDs must never act as bearer tokens or expose user details.

### Tomcat AccessLogValve

Example Host-level declaration capturing essential investigation fields:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%t %a &quot;%r&quot; %s %D %{X-Request-ID}i" />
~~~

Key pattern fields:

- `%a`: remote IP as seen by the request/active Valve (note `RemoteIpValve` order).
- `%r`: request line with method and URL; query strings may contain sensitive data.
- `%s`: final HTTP status recorded by the Valve.
- `%D`: request processing duration in milliseconds in Tomcat `AccessLogValve`.
- `%{X-Request-ID}i`: correlation ID header passed by proxy/application.

If URLs ever carry tokens in query strings, strip/mask them when designing logging; the illustrative pattern above does not scrub secrets automatically. Never log raw Cookies, `Authorization` headers, passwords, or access tokens. Also verify whether requests even reach `AccessLogValve`: if an earlier Valve short-circuits ahead of `AccessLogValve`, subsequent Valves may not record that request.

### Safe security audit events

A useful audit event for permission failures typically records:

~~~text
timestamp=2026-11-28T09:12:00Z
request_id=req-47f62c
component=application-authz
decision=DENY
reason=missing_scope
required_scope=orders:write
principal_ref=user-opaque-id
http_status=403
~~~

Never log raw tokens, `JSESSIONID`, passwords, policy secrets, or sensitive user attributes. Log only enough to identify the policy and trace the request. Avoid returning detailed internal role/scope lists in public error responses, which can leak your authorization model.

### Evidence confidence by source

| Evidence | Can conclude | Cannot conclude yet |
|---|---|---|
| Browser sees 403 | Request/response was denied along client path | Whether Tomcat or proxy originated it |
| Proxy logs `status=403`, upstream empty | Proxy recorded no upstream response | Which rule denied, or whether backends were healthy |
| Proxy logs `upstream_status=403` | Upstream returned 403 to proxy | Whether Authenticator, Filter, or controller denied |
| Tomcat access log `status=403` | Tomcat observed request and returned 403 | Whether controller ran |
| Authenticator log denies | Container auth is a direct candidate | That all 403s come from Authenticator |
| Filter security event `DENY` | Security filter evaluated and denied | Framework-side cause if reason is missing |
| Controller audit event `DENY` | Controller/service business policy denied | Whether proxy also enforces other policies |

**Do not rely solely on the `Server` header**, as proxies often alter or strip it. Similarly, low response times, JSON/HTML bodies, or organization-specific headers are not definitive proof of origin.

## 12. Decision tree for isolating 401/403

~~~mermaid
flowchart TD
    A["Client reports error"] --> B{"Real HTTP response received?"}
    B -->|No| TLS["Check TLS, mTLS, DNS, network"]
    B -->|Yes| C["Record status, method, Host, path, request ID"]
    C --> D{"Proxy log shows upstream response?"}
    D -->|No| E["Investigate CDN/WAF/ingress policy"]
    D -->|Yes| F{"Tomcat logged matching request?"}
    F -->|No| G["Check other upstream, routing, log gaps"]
    F -->|Yes| H{"Did Security Filter/controller run?"}
    H -->|No| I["Check Valve, Authenticator, constraints"]
    H -->|Yes| J["Check AuthenticationEntryPoint, CSRF, roles, policy"]
    I --> K["Identify rule and compare principal/roles"]
    J --> K
    K --> L["Fix right layer; test all states"]
~~~

This tree is a **practical diagnostic workflow**, not a mathematical proof. Logs can be missing due to sampling, clock skew, retention, or disabled access logging; never equate "missing log" with "request definitely never arrived." When evidence is incomplete, add controlled tracing/metrics before altering policies.

### Questions to ask by status code

**If 401:**

1. Which component issued the challenge, and with which scheme?
2. Did the request carry valid credentials or a session?
3. Are credentials missing, expired, badly signed, mismatched in audience/issuer, or routed to the wrong backend?
4. Did an IdP redirect/callback/response fail before reaching the target resource?
5. If 403 was expected instead, is there an auth/authz mapping bug in the framework?

**If 403:**

1. Did a WAF/Valve/IP allowlist deny before authentication?
2. Is the user authenticated inside the deciding system?
3. Is the required permission a container role, token scope, tenant, or per-object check?
4. Was a `POST`/`PUT`/`DELETE` blocked by CSRF, or an `OPTIONS` preflight denied?
5. Does a `security-constraint` have an empty `auth-constraint`, wrong method, or `transport-guarantee`?
6. Is this an intended policy `DENY`, or a regression from a recent deploy/config change?

## 13. Minimum test matrix

Instead of testing only with an admin account, build a matrix in an authorized test environment:

| Caller | GET public resource | GET login-required resource | GET role-required resource | POST mutating data |
|---|---|---|---|---|
| Anonymous | Succeeds if public | Challenge or login redirect | Challenge or redirect per auth | Must not cause unauthorized changes |
| Authenticated, lacks role | Succeeds | Succeeds within allowed scope | 403 or equivalent denial | Requires permission + CSRF |
| Authenticated, holds role | Succeeds | Succeeds | Succeeds if object policy allows | Requires permission, CSRF, and validation |
| Expired or forged token/cookie | Does not break public resources unless policy says so | 401/redirect/deny per stack | Must not be treated as authenticated | Must not modify data |
| Valid role, wrong tenant | Succeeds | Per permission | 403/404 if wrong tenant per policy | Must not touch other tenant's data |

Exact statuses must follow your **API contract**, rather than treating the table as rigid codes across every framework. What never changes is that under-privileged callers must remain blocked from protected resources.

Run the matrix across two paths:

- **Public path:** browser/API client → proxy/WAF → Tomcat; verifies end-to-end policy.
- **Backend path:** from an admin network directly to the target Tomcat instance/Host; isolates proxy/WAF effects.

In clusters, repeat on every traffic-serving node. Note that expired sessions or differing sticky routing can produce node-dependent results for the same user. Never use backend bypass as a way to expose admin endpoints publicly; test backends directly only inside authorized admin networks.

## 14. Case 1: unauthenticated gets 401, logged-in gets 403

An administrative API uses Tomcat BASIC authentication. Operators observe:

~~~text
GET /orders/admin/report, anonymous
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Operations"

GET /orders/admin/report, valid operator-less user
HTTP/1.1 403 Forbidden
~~~

**Proper interpretation:** the first 401 is the authentication challenge. The second 403 shows credentials were accepted, yet constraint permissions were insufficient. Check:

1. Which URL path and HTTP methods does `security-constraint` cover?
2. Did the Realm authenticate the right user and which roles did it return?
3. Does `auth-constraint` require `operator` or another role?
4. Does any app or framework role mapping alter the outcome?
5. Did a controller/Filter issue an extra 403 after the container passed the request?

The proper fix may be updating an approved **user–role mapping** or fixing a wrong constraint—never making every user an admin. If roles are missing due to identity provider sync lag, fix the source claim/role mapping rather than hardcoding roles in Tomcat to make tests pass.

## 15. Case 2: 403 appears immediately after putting the app behind a reverse proxy

Previously, internal users accessed Tomcat directly without issue. After introducing a reverse proxy, every request to `/admin` returns 403, and the controller logs nothing.

### Hypotheses to test

- `RemoteAddrValve` at Host/Context allows only an IP range Tomcat no longer sees.
- The new proxy/WAF enforces a different allowlist and returns 403 before forwarding.
- `RemoteIpValve` is misconfigured, identifying client addresses inaccurately.
- The reverse proxy rewrites `Host`/path, routing requests into a Context with a different policy.

### Investigation order

1. Check proxy access logs for `upstream_status` and `upstream_addr`.
2. If the proxy hit upstream, compare Tomcat access logs and the remote IP seen by Tomcat.
3. Check the Pipeline order of `RemoteIpValve` vs. `RemoteAddrValve`/`RemoteCIDRValve`.
4. Check whether the proxy strips client-supplied forwarded headers and which proxies Tomcat trusts.
5. Inspect the `Host` header passed from proxy to Tomcat alongside actual context mappings.
6. Fix the allowlist, proxy trust, and topology; test from both allowed and denied networks.

**Never use `allow=".*"` or disable Valves in production** just to get 200 back: that removes critical access restrictions. Test hypotheses in a staging environment or with tightly scoped, rollback-ready changes.

## 16. Case 3: POST returns 403 while GET on the same path succeeds

A client calls `GET /orders/profile` successfully, yet `POST /orders/profile` always returns 403 from browser AJAX calls.

Likely causes in priority order:

- CSRF token missing or stale after login rotated the session ID.
- `OPTIONS` preflight failed; the actual `POST` **was never sent**.
- Token/session cookie excluded on cross-site calls due to `SameSite`/`Secure`/CORS credentials settings.
- `POST` blocked by proxy, `security-constraint`, or method security.
- App allows viewing profiles but denies edits or the user lacks write permission.

Inspect the Network timeline: if only `OPTIONS` returned 401/403, debug preflight and routing first. If `POST` reached Tomcat and Filter logs show `MissingCsrfToken`/`InvalidCsrfToken`, fix token issuance/submission. If the controller ran and the service denied update rights, check business policies.

Never "solve" this by disabling CSRF globally or allowing every origin. Pure Bearer-token APIs not using cookies have a different CSRF threat model than cookie-session apps, so base decisions on real authentication mechanics and threat models.

## 17. Case 4: intermittent 401 after a rolling deployment

Two Tomcat nodes serve traffic. Node A was just deployed while Node B still runs the previous version. A browser logs in on A, then an API call hits B and gets 401.

Possibilities to rule out:

- Local sessions without sticky routing or replication; B has no record of sessions created on A.
- Cookie `Path`/`Domain` changed between app versions.
- Token-signing/verification keys differ across nodes; tokens valid on A fail on B.
- Node B runs a different Realm or security filter configuration than A.
- Parallel deployment leaves an older Context version holding sessions; proxy routes unexpectedly.

To diagnose, compare instance IDs, build IDs, context versions, test-account auth results (never log raw IDs/tokens), and per-upstream traces. With shared session stores, check connectivity, serialization, and key consistency. Never extend session timeouts or skip token signature verification as a workaround.

During rollouts, verify consistent builds/configs across all backends and canary-test login, logout, session renewal, `POST` with CSRF, and node switching. "Health endpoint 200" does not prove identical authentication behavior across nodes.

## 18. Case 5: WAF returns 403, backend receives no request

After enabling a new WAF rule, legitimate API requests start getting 403. Neither proxy nor Tomcat access logs show the request ID, while WAF logs record `action=block`.

This is strong evidence the WAF denied the request ahead of the backend. Remediation steps:

1. Inspect the rule ID, request type, match reason, and triggering threshold/context.
2. Compare blocked legitimate requests against malicious requests the rule targets.
3. For false positives, narrow the rule or add a scoped path/method exception approved by security.
4. Re-test both valid traffic and negative cases to avoid opening gaps.
5. Document the policy change with request IDs and post-change verification results.

Do not rule out backend issues on other requests solely because one request hit a WAF 403; track each request by ID. One endpoint can suffer WAF blocks and application authorization denials under different conditions.

## 19. Safe remediation principles in production

Troubleshooting permission errors is not just about getting 200 back; it is about restoring the **intended security behavior**.

| Firefighting mistake | Why it is dangerous | Right approach |
|---|---|---|
| Removing `auth-constraint` to stop 403s | Exposes sensitive resources anonymously | Verify roles/constraints and fix approved mappings |
| Granting `admin` to every failing user | Over-privileging accounts | Fix claim/role mapping, permission data, or policy |
| Allowing all IPs in Valve/WAF | Removes network protection on admin endpoints | Fix allowlists for real topology and trusted proxies |
| Disabling CSRF app-wide | Opens cookie-authenticated apps to forged requests | Fix token lifecycle and form/AJAX integration |
| Skipping TLS or token signature checks | Allows forged identities | Fix certificate chains, key rotation, issuer/audience/clock |
| Disabling logging to hide 401/403s | Blinds incident investigation and attack detection | Keep audit logs while masking sensitive fields |
| Returning 200 with error JSON instead of 401/403 | Breaks HTTP contracts for clients/proxies | Preserve accurate statuses and consistent error schemas |
| Applying one cache policy to all responses | Caches private data or auth errors | Set `no-store` appropriately on sensitive responses and check CDN |

### During an incident

1. Scope the impact: single user, role group, tenant, subnet, or all traffic.
2. Classify the denial as **expected policy** vs. regression after a change.
3. Preserve minimal evidence: request IDs, config versions, deny logs, deploy timestamps, upstream mappings.
4. Roll back recent config/code changes if they caused the regression and rollback remains secure.
5. If hotfixing, keep scope tight and obtain access-policy approval.
6. Test valid and invalid cases across every layer—not just one happy path.
7. Monitor 401/403 rates by route, rule, node, role, and client type post-fix while preserving privacy in metrics.
8. Record root cause and add regression tests to prevent recurrence.

### Questions to answer before concluding

- Are you certain requests actually reached the Tomcat instance under investigation?
- Was the status emitted by the origin, or rewritten by a proxy/framework?
- Is the failure missing **identity**, missing **permission**, or a non-identity policy (IP, CSRF, TLS, WAF)?
- Do you have evidence pinpointing which rule/security component made the decision?
- Did verification confirm valid users succeed while under-privileged users stay blocked?

## 20. 401/403 diagnostic checklist

1. Capture a reproducible request with UTC timestamp, method, `Host`, URL, and request ID.
2. Record status, `WWW-Authenticate`, `Location`, response headers, and redirect chain.
3. Check whether the browser sends cookies/tokens without storing real credentials.
4. Check CDN/WAF access and rule/action logs.
5. Check reverse proxy `status`, `upstream_status`, and `upstream_addr`.
6. Confirm which Tomcat instance, Connector, Host, and Context path handled the request.
7. Check Valves capable of denying ahead of the app and trusted-proxy configuration.
8. For container-managed auth, verify Authenticator, Realm, `security-constraint`, and role mapping.
9. For framework auth, verify Filter chain, authentication entry point, access denied handler, and CSRF/CORS.
10. Separate HTTP methods, `OPTIONS` preflight, and HTTPS `transport-guarantee`.
11. For logged-in users, check session validity, cookie `Path`/`Domain`/`SameSite`/`Secure`, sticky sessions, and token claims.
12. When controllers execute, check business policies such as resource ownership or tenant boundaries.
13. When downstream calls exist, trace downstream statuses and app-level status mapping.
14. Confirm error pages do not mask the true origin; check original statuses in logs.
15. Test anonymous, authenticated under-privileged, and authenticated authorized requests across both public and backend paths.
16. Change configuration only for confirmed root causes, review security impact, and re-measure.

## 21. References

- HTTP Semantics — RFC 9110, 401 Unauthorized and 403 Forbidden: https://www.rfc-editor.org/rfc/rfc9110
- OAuth 2.0 Bearer Token Usage — RFC 6750 (`invalid_token` and `insufficient_scope`): https://www.rfc-editor.org/rfc/rfc6750
- Apache Tomcat 10.1 — Realm Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html
- Apache Tomcat 10.1 — Valve Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat 10.1 — Access Log Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP Authentication Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html

When working with Tomcat 9, 10.1, or 11, check the documentation for your exact branch/version and actual configurations. Tomcat 9 uses the `javax.servlet` namespace; Tomcat 10+ uses `jakarta.servlet`. Policies enforced by Spring Security, a WAF, or an API gateway must be checked against each component's own versioned documentation rather than inferred from Tomcat docs.

## Conclusion

**401** usually indicates a request lacks valid authentication; **403** indicates the request was denied by policy, though not necessarily for an already-authenticated user. The hardest part in Tomcat operations is not telling the two HTTP codes apart, but pinpointing **who actually made the decision** along the path from browser, CDN/WAF, and proxy to Connector, Valve, Authenticator/Realm, Filter, and Servlet/controller. Gather request IDs, challenges, proxy upstream statuses, Tomcat access logs, and security audit events to isolate the boundary, then fix the exact responsible layer. A fix is complete only when legitimate requests work as expected **and unauthorized requests remain blocked**.
