# 404 Due to Wrong Route, Context Path, or Post-Proxy Path

An API returning `404 Not Found` does not necessarily mean the target record has been deleted. The client might be sending the right ID with the wrong `/api` prefix; a Spring Boot application might be running under a `server.servlet.context-path` unknown to the gateway; or a reverse proxy might silently strip or prepend a path segment when forwarding. The exact same request can succeed when calling the service directly yet return 404 through the public domain.

In the **INTEGRATION_API_REST** module, learners design REST APIs based on resources, URIs, HTTP methods, status codes, and data contracts. The **Troubleshooting** chapter requires using that very contract to isolate faults, rather than randomly editing annotations or adding redirects. This lesson builds an investigation workflow for **404 due to wrong route, context path, or post-proxy path** using Java/Spring Boot 3, Spring MVC, Nginx, and Kubernetes Ingress. Examples can be adapted to WebFlux or other gateways, though each product's routing mechanics must be verified separately.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between a 404 caused by a **gateway/ingress failing to select an upstream**, a 404 caused by **Spring failing to match a handler**, and a 404 caused by a **non-existent business resource or intentional masking under security policy**.
2. Compute the actual request path through **public path → proxy rewrite → servlet context path → controller mapping**.
3. Identify misconfigurations involving `server.servlet.context-path`, `spring.mvc.servlet.path`, `@RequestMapping`, prefixes, versions, trailing slashes, and URI encoding rules.
4. Explain the difference between `proxy_pass` with and without a trailing `/` URI in Nginx, as well as the effect of ingress rewrites.
5. Use `curl`, logs, traces, Actuator mappings, and MockMvc/HTTP integration tests to identify the **first layer** where 404 occurs.
6. Fix the issue without accidentally altering the API contract, bypassing authentication/authorization, or creating dangerous redirects for write requests.

**Core principle:** do not conclude "the record is missing from the database" solely from a 404 status. First answer: **which layer generated the 404, and what path did that layer see?**

## 2. A URL Crosses Multiple Routing Boundaries

Suppose the client calls:

~~~http
GET /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

The internal application is deployed under the `/orders-service` context path, while the public contract only exposes the `/api` prefix. Expected path flow:

~~~mermaid
flowchart LR
    C["Client<br/>/api/v1/orders/42"] --> G["Gateway<br/>rewrite /api/..."]
    G -->|"URI /orders-service/api/v1/orders/42"| S["Servlet container<br/>context /orders-service"]
    S -->|"Handler path /api/v1/orders/42"| M["Spring MVC<br/>@RequestMapping"]
    M --> D["Service / Database"]
~~~

In the diagram, ID `42` is shortened for readability; the real example API uses a UUID. The path traversal can be broken down into five independent checks:

| Step | Component | Expected path | If wrong |
| --- | --- | --- | --- |
| 1 | Public client/gateway | `/api/v1/orders/{id}` | Client constructs wrong base URL, prefix, or version |
| 2 | Reverse proxy to backend | `/orders-service/api/v1/orders/{id}` | Wrong rewrite, prefix stripped/appended twice |
| 3 | Servlet container | Context path `/orders-service` | Request falls outside the context and never reaches the controller |
| 4 | Spring MVC handler | `/api/v1/orders/{id}` | Annotation/method/trailing slash mismatch |
| 5 | Business logic | Object `id` within visible scope | Business 404 or intentional 404 to hide resource existence |

There is no universal rule that every proxy must strip prefixes or every service must have a context path. **Pick one clear public contract and explicitly document the transformation to the internal path**. Then verify the transformation on actual requests instead of guessing from folder names or Kubernetes Service names.

### 2.1. Distinguishing URL, URI Path, Context Path, Servlet Path, and Handler Mapping

Suppose the configuration is:

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /orders-service
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderQueryService orders;

    public OrderController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> findById(
            @PathVariable UUID id,
            Authentication authentication) {
        return ResponseEntity.ok(
            orders.findVisible(authentication.getName(), id));
    }
}
~~~

`OrderQueryService` and `OrderView` are placeholder application components. The service must verify owner/tenant ownership and handle non-existent resource states. With this configuration, the URL when calling the internal port **directly** is:

~~~text
http://orders-api:8080/orders-service/api/v1/orders/{id}
~~~

The `/orders-service` segment is recognized by the servlet container; Spring MVC matches `@RequestMapping("/api/v1/orders")` and `@GetMapping("/{id}")` against the remaining path. Calling `http://orders-api:8080/api/v1/orders/{id}` directly can yield a 404 **before the controller ever runs**.

Another prefix is `spring.mvc.servlet.path`, for example `/internal`, which applies to Spring MVC's dispatcher servlet. If context path, servlet path, and controller mapping are used together, each segment must be concatenated accurately; they are not synonymous and may interact with path matching configuration depending on the Spring version. **Do not change all three to fix a single 404.** Start from the actual running configuration and the list of mappings registered by the framework.

### 2.2. Public Contract Differing from Internal URL Is Normal

An OpenAPI document may publish server `https://api.example.test` with resource path `/api/v1/orders/{id}` while the backend additionally uses `/orders-service`. The client **does not need to know** the service's private context path if the gateway maps it properly. Conversely, if a spec/client generator gets `servers.url` wrong or prepends `/api` twice, the client may send `/api/api/v1/orders` and receive a 404 even though the backend has no bug.

Example of inconsistent client configuration:

~~~text
base URL  = https://api.example.test/api
endpoint = /api/v1/orders
result   = https://api.example.test/api/api/v1/orders   (WRONG)
~~~

When investigating, record the **final URL actually sent**, not just the `baseUrl` config variable and annotation in isolation. Some HTTP clients handle a leading `/` on relative paths differently; for example, an RFC-compliant URI resolver may replace the base URL's path when the relative reference starts with `/`. Inspect the actual request on the wire or via a mock HTTP server.

## 3. A 404 Does Not Always Have the Same Root Cause

| Category | Example | Who can generate the 404? | Distinguishing signal |
| --- | --- | --- | --- |
| Public host/path has no route | Ingress has no rule for `api.example.test/api` | Gateway/default backend | No corresponding inbound request at the application |
| Wrong proxy rewrite | Public `/api/v1/orders` becomes `/v1/orders` | Spring backend or downstream proxy | Backend logs show a different path than expected |
| Missing/extra context path | Backend expects `/orders-service/...` but proxy sends `/api/...` | Servlet container | Controller does not run; direct URL with right context works |
| Missing controller mapping | Code maps `/v2/orders` while client calls `/v1/orders` | Spring MVC | Actuator mappings has no corresponding handler |
| Trailing slash/case/regex mismatch | `/orders/` differs from `/orders`; ID encoded incorrectly | Spring/router/container | One URL variant works, another does not |
| Business resource does not exist | Valid ID but no row in DB | Application service/advice | Handler matched, resource lookup ran |
| Resource hidden by permissions | ID belongs to another tenant and API intentionally returns 404 | Security/domain layer | Handler may have run; policy hides resource existence |
| Static asset/SPA fallback | `/api/...` rewritten to frontend page, or static handler catches request | Web server/static handler | HTML body, asset path, unexpected 200/404 status |
| Inconsistent rollout | Old replica does not yet have the new route | Subset of backend replicas | Results vary across instances/versions |
| Negative caching | CDN serves cached stale 404 | CDN/reverse proxy cache | `Age`/`Via`/cache metadata; direct backend already has the route |

**The HTTP status code is a clue, not sufficient proof.** `Server`, `Via`, `X-Cache`, or HTML error templates can hint at the 404 source, but proxies may alter headers and share error pages. Reliable evidence comes from **correlating traces/logs by request ID at each hop and inspecting the exact URI the application received**.

### 3.1. Distinguishing 404 from 400, 405, 406, 415, and 403

Do not blame every failed request on "wrong route":

- **404 Not Found:** target resource/route not found or existence intentionally hidden; must identify which layer generated it.
- **405 Method Not Allowed:** path is recognized for another HTTP method, e.g., route only allows `GET` but client sends `POST`. The framework may return `Allow`; middleware may alter behavior.
- **400 Bad Request:** malformed URI, path variable, or body (e.g., string fails to parse as UUID after the route matched). The container may also return 400 on invalid percent-encoding.
- **406 Not Acceptable:** route exists but cannot satisfy `Accept` during content negotiation.
- **415 Unsupported Media Type:** request content type is not accepted by the handler.
- **401/403:** unauthenticated or unauthorized. A security rule or custom exception handler may **intentionally return 404** to avoid leaking resource existence.

If `GET /api/v1/orders/{id}` expects a UUID and the client sends `/api/v1/orders/abc`, Spring may match the route and return `400` due to type conversion failure; it is **not required** to return 404. Do not modify mappings to turn input errors into 404 unless the public contract specifies it.

## 4. 404 Investigation Workflow: Isolate First, Fix Later

An effective workflow verifies the request path from the outside in:

~~~mermaid
flowchart TD
    A["Receive 404 from public URL"] --> B{"Did request reach gateway with right host/path?"}
    B -- "No" --> C["Check DNS, Host, ingress route, base URL"]
    B -- "Yes" --> D{"Did backend receive the request?"}
    D -- "No" --> E["Gateway path/rule, service endpoints, cache, other route"]
    D -- "Yes" --> F{"Did backend see the expected URI?"}
    F -- "No" --> G["Fix prefix rewrite/context path/encoding"]
    F -- "Yes" --> H{"Does Spring have a matching mapping?"}
    H -- "No" --> I["Check @RequestMapping, method, servlet path, version"]
    H -- "Yes" --> J["Check service, resource ID, tenant, auth policy"]
~~~

### Step 1 — Capture the Actual Request

Record minimal details:

~~~text
method: GET
scheme + host: https://api.example.test
path: /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f
query: (if any)
status: 404
timestamp / region / deployment version
request-id / trace-id: value obtained from the system
response content-type and a redacted body snippet
~~~

Never record bearer tokens, session cookies, URLs containing tokens, customer PII, or full sensitive request bodies in tickets/logs. For paths with IDs, use dedicated test IDs or apply masking per policy. Match the exact **HTTP method**: calling `GET` in a browser will not reproduce a `POST`/`PATCH` failure that a real client is hitting.

### Step 2 — Replay the Public Endpoint Under Controlled Conditions

~~~bash
curl -i -sS \
  -H "Accept: application/json" \
  -H "X-Request-ID: diag-route-001" \
  -H "Authorization: Bearer <test-access-token>" \
  "https://api.example.test/api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"
~~~

Use valid test credentials and avoid saving commands containing secrets into shared shell history. `-i` prints response headers, `-sS` suppresses progress output while still showing curl errors. If you need to inspect redirects/routing, use `-v` in a controlled environment and **never dump tokens/cookies into logs**. Do not use `-k/--insecure` to "fix a 404": it skips TLS verification, does not verify correct routing, and can mask certificate errors.

If you suspect the client normalized the URL incorrectly, you can use:

~~~bash
curl --path-as-is -i \
  "https://api.example.test/api/v1/orders/%2Fspecial"
~~~

This command is strictly for **diagnosing how the path traverses layers**, not a recommendation to use encoded slashes as IDs. Proxies/containers may reject or handle `%2F` differently; do not rush to disable encoded-slash protections just to make an unusual route work.

### Step 3 — Compare Direct Backend vs. Public Proxy

Suppose the backend requires context `/orders-service`:

~~~bash
# Run from a test environment authorized to access the internal network.
curl -i \
  -H "Authorization: Bearer <test-access-token>" \
  "http://orders-api:8080/orders-service/api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"
~~~

Interpret the results:

| Public URL | Direct backend with right context | Investigation direction |
| --- | --- | --- |
| 404 | 200 | Gateway/ingress rewrite, routing, cache, or auth differences along the path |
| 404 | 404 | Check context path, controller mapping, ID/tenant, and response origin |
| 200 | 404 | Public may hit a **different backend**, proxy serves cache, or direct URL is wrong |
| Intermittent 404 | 200 per pod/instance | Deployment version, canary, routing, per-replica configuration |
| 403 public | 200 direct | Gateway auth/WAF policy or different credentials; not the same 404 |

Do not deduce root cause solely from the table; ensure both tests use the same method, principal, tenant, equivalent path, and valid data. Calling the backend directly may bypass TLS termination, gateway auth, or tenant identification headers; **do not treat a direct 200 as justification to remove gateway protections**.

With Kubernetes, you can use `kubectl port-forward` in an authorized environment:

~~~bash
kubectl -n api port-forward svc/orders-service 18080:8080

# In another terminal, keep the context path the application expects:
curl -i \
  -H "Authorization: Bearer <test-access-token>" \
  "http://127.0.0.1:18080/orders-service/api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"
~~~

`port-forward` only bypasses part of the ingress network to isolate the layer; it does not replace E2E testing through the gateway. Service port/namespace are examples and must be checked against the running manifests.

### Step 4 — Verify Registered Routes in Spring

An expected route may **not be registered** because the controller is outside component scan, a profile/condition disabled the bean, an old build started up, or the endpoint changed version. You can check startup logs or use **Spring Boot Actuator mappings** in a protected environment:

~~~text
GET /orders-service/actuator/mappings
~~~

That path assumes Actuator shares the **same application port/context path** and default `/actuator` base path. If the management server has a separate port, base path, or context, the URL will differ. The `mappings` endpoint is not always web-exposed by default; if enabled for diagnostics, restrict access to the admin network with proper authentication/authorization, then close it per policy. It can expose the list of internal endpoints.

Temporary logging for test environments:

~~~yaml
logging:
  level:
    org.springframework.web.servlet.DispatcherServlet: DEBUG
    org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping: TRACE
~~~

These loggers are illustrative; verbosity and messages vary by Spring version. Enable only long enough to diagnose; avoid logging sensitive request headers/bodies in production. **Not every 404 produces `NoHandlerFoundException`**: how Spring Boot/Spring MVC reports missing handlers or static resources depends on version and configuration. In Spring Framework 6.1+, the static resource handler can also raise `NoResourceFoundException`; that exception does not mean a controller was invoked.

### Step 5 — Verify Business Logic Once the Route Actually Matches

If the handler is registered and the service was invoked, a `404` may mean:

- Valid ID with no matching row.
- Row exists but is soft-deleted/archived and excluded by the API.
- Principal lacks permission to see another tenant's object; the API intentionally returns `404` instead of `403`.
- Query has an overly restrictive tenant/status filter.
- Read replica lags behind a newly committed transaction; read-after-write sees stale data under the consistency model.
- Cache or data access layer holds a stale negative result.

Preserve security policy: **never change `404` to `200` or remove a tenant filter just to make the error go away**. Verify the service/query with authorized test data, inspect traces/masked SQL parameters, and distinguish "resource does not exist" from "request never reached handler".

## 5. Nginx: Trailing Slashes in proxy_pass Are a Critical Decision

Nginx replaces the URI portion matching `location` whenever `proxy_pass` **includes a URI part**. For a simple prefix location without special rewrites, the following two configs are **not equivalent**.

### 5.1. Trailing `/` in proxy_pass: Strip and Replace Prefix

~~~nginx
location /api/ {
    proxy_pass http://orders-api:8080/;
}
~~~

In a simple prefix location scenario:

~~~text
Client:    /api/v1/orders/42
Upstream:  /v1/orders/42
~~~

The `/api/` prefix is replaced with `/`. If the backend controller maps `/api/v1/orders/{id}` at the context root, it will not match. This is a very common 404 cause when operations teams assume Nginx "just forwards the path as-is".

### 5.2. No URI Part in proxy_pass: Usually Preserves Request URI

~~~nginx
location /api/ {
    proxy_pass http://orders-api:8080;
}
~~~

For a normal request without special prior rewrites:

~~~text
Client:    /api/v1/orders/42
Upstream:  /api/v1/orders/42
~~~

These two examples differ specifically by the presence of a URI part in `proxy_pass`. Behavior also depends on regex `location`s, variables in `proxy_pass`, prior rewrites, and normalized URIs; **do not apply this rule mechanically** to every Nginx configuration.

### 5.3. Matching Spring Boot's Context Path

In this lesson's backend, the service runs under `/orders-service`, while the public route remains `/api/v1/orders/{id}`. Example mapping:

~~~nginx
upstream orders_backend {
    server orders-api:8080;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    # ssl_certificate / ssl_certificate_key configured securely.

    location /api/ {
        proxy_pass http://orders_backend/orders-service/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

With this prefix location:

~~~text
Public path:  /api/v1/orders/42
Rewritten:    /orders-service/api/v1/orders/42
Spring MVC:   /api/v1/orders/42 after stripping context path
~~~

This is an **illustrative** config, not a complete production virtual host: you still need real TLS certificates, host validation, rate limiting, body/timeout limits, logging, and network policies. If an outer proxy already prepends a prefix, calculate **the entire proxy chain** rather than adding another rewrite "just in case".

### 5.4. Inspecting Paths Before and After Rewrite via Logs

In permitted environments, you can configure Nginx access logs to record route and upstream status using bounded, sanitized fields:

~~~nginx
log_format api_route_diag
  'rid=$request_id host=$host '
  'request="$request" uri="$uri" '
  'status=$status upstream_status=$upstream_status '
  'upstream_addr=$upstream_addr';
~~~

`$request` contains the method and original URI, **which may include query strings or sensitive data in the URL**. Do not use this format in production without redaction, retention, and access controls. `$uri` is the normalized URI in Nginx's processing context and is not always the **final URI sent upstream**, especially when rewrites occur; verify the upstream URI using downstream application logs or traces. `$upstream_status` is empty if Nginx did not contact an upstream, helping distinguish proxy-generated errors from downstream errors, though cache, subrequests, and retries must also be considered.

Do not tune `proxy_pass` by trial-and-error in production. Write an expected mapping table, test on staging/canary, and check edge URLs like `/api`, `/api/`, `/api/v1/orders`, and `/api/v1/orders/{id}`.

## 6. Kubernetes Ingress and API Gateway: Rewrites Are Product-Specific

Kubernetes `Ingress` selects a backend by host/path; path rewriting depends on the **Ingress controller**, and not all annotations are standardized by Kubernetes. Below is an example specific to **ingress-nginx** for a backend with context `/orders-service`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-api
  annotations:
    nginx.ingress.kubernetes.io/use-regex: "true"
    nginx.ingress.kubernetes.io/rewrite-target: /orders-service/api/$2
spec:
  ingressClassName: nginx
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /api(/|$)(.*)
            pathType: ImplementationSpecific
            backend:
              service:
                name: orders-service
                port:
                  number: 8080
~~~

With this rule, `/api/v1/orders/42` matches, capturing `$2` as `v1/orders/42` and rewriting to `/orders-service/api/v1/orders/42`. This is an **ingress-nginx rule example**—do not copy it to another controller or Gateway API assuming it will work out of the box. Regex usage, location ordering, shared hosts across multiple Ingresses, and controller versions can affect route matching. TLS and other manifest fields are omitted.

### 6.1. Common Ingress Mismatches

| Config / symptom | Consequence | How to verify |
| --- | --- | --- |
| `host` does not match request | Hits default backend or another host rule | `curl` with exact public hostname; inspect host/SNI and Ingress rule |
| Wrong `path`/`pathType` | `/api` matches but `/api/v1` does not, or vice versa | Check Prefix/Exact/ImplementationSpecific |
| `rewrite-target` missing capture | Drops `/v1/orders` or builds wrong prefix | Check backend-received URI and capture groups |
| Prefix added twice | Backend sees `/api/api/v1/...` | Trace ingress → service → container |
| Annotation from wrong controller | Rewrite is ignored | Check `ingressClassName` and active controller |
| Wrong Service port/targetPort | Usually 502/503/timeout rather than 404, but can hit wrong app | Inspect Service, EndpointSlice, and upstream address |
| Multiple Ingresses/rules on same host | Another rule takes precedence | Inspect generated Nginx config and match order |
| Canary/rolling update | One replica receives old path, another receives new path | Tag version/instance in traces/logs |

Routing observation commands, to be run only with authorized cluster access:

~~~bash
kubectl -n api get ingress
kubectl -n api describe ingress orders-api
kubectl -n api get svc orders-service
kubectl -n api get endpointslices
kubectl -n api get pods -l app=orders-api
~~~

The output describes Kubernetes state and **does not by itself prove** the active Nginx config applies the right URI to a given request. Correlate ingress/controller access logs with application inbound logs sharing the same request ID. Never run public debug commands that leak secrets or grant cluster-admin permissions just to troubleshoot a 404.

### 6.2. Forwarded Headers Do Not Rewrite Routes

Proxies often send:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Forwarded-Prefix: /api
~~~

Depending on configuration and implementation, these help frameworks construct absolute URLs, redirects, or links using the public scheme/host/prefix. **Never assume that adding `X-Forwarded-Prefix` will make a mismatched `@GetMapping` start matching.** In this example, the proxy must still forward the exact URI expected by Spring/the container.

A Spring Boot configuration that may be used:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

This setting requires a **proper trust boundary**: the gateway must strip or overwrite externally supplied forwarded headers so the backend never trusts spoofed client headers. Across multiple proxies, verify the full chain and environment-specific settings. Spoofed headers can generate links/redirects to wrong hosts, bypass scheme-based decisions, or create security risks. Never enable forwarded header trust blindly to fix a 404 route.

## 7. Spring MVC: Why Controller Mappings Fail to Match

### 7.1. Annotation Concatenation Differs Between Code and Client

~~~java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    @GetMapping("/{id}")
    OrderView get(@PathVariable UUID id) {
        return orderService.get(id);
    }
}
~~~

At the root context, this handles `GET /api/v1/orders/{id}`, not `GET /v1/orders/{id}`. Under context `/orders-service`, the direct HTTP path becomes `/orders-service/api/v1/orders/{id}`. If the client uses `POST` or passes an ID format that fails conversion, read the corresponding `405`/`400` rather than assuming the mapping is missing.

Do not infer routes from **class/file names**: Spring only registers beans/controllers picked up by component scan or explicit configuration. A controller outside the scanned package, disabled via `@Profile`/`@Conditional`, or absent from the built/deployed artifact will register no mapping. Check the deployed build version and actual mappings of the failing replica.

### 7.2. Trailing Slash and Case Sensitivity

In typical Spring Framework 6/Spring Boot 3 configurations, **lenient trailing-slash matching is no longer enabled by default as in many older setups**. Therefore:

~~~text
/api/v1/orders
/api/v1/orders/
~~~

can be two distinct paths. Likewise, `/Orders` and `/orders` are typically not interchangeable when routing is case-sensitive. Define canonical URIs in OpenAPI, frontend code, and tests, and enforce them consistently. If legacy aliases must be supported, declare explicit mappings or intentional redirects and test them.

**Be careful with redirects:** `301`/`302` historically caused some clients to change `POST` to `GET`; `307`/`308` preserve method/body per spec, but still have implications for authentication, retries, caching, and unsupported clients. Never auto-redirect write requests just to work around a trailing slash.

### 7.3. URL Encoding and Path Separators

In path variables, `/` acts as a path segment separator; an ID containing slashes requires a dedicated URI design or switching to a query parameter or appropriate opaque identifier. `%2F` may be rejected or normalized differently by proxies, WAFs, or servlet containers. `..`, `//`, non-standard percent-encoding, Unicode normalization, and `;` (matrix parameters) can also produce unexpected URLs or 400/404 responses.

**Never relax path-traversal or encoded-slash protections** just to make one sample request pass. First verify what ID format the contract allows; with UUIDs, valid IDs never require slash characters. Test exact client encoding and backend path handling.

### 7.4. CORS Preflight and Authentication Can Mask Symptoms

Browsers may send an `OPTIONS` preflight before requests carrying custom headers or certain content types. If `OPTIONS` is misrouted by the proxy, the frontend may report a "network/CORS error" instead of surfacing an API 404. When debugging, inspect **both the OPTIONS preflight and the actual request**:

~~~http
OPTIONS /api/v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,authorization
~~~

Never fix CORS with `Access-Control-Allow-Origin: *` for credentialed requests. CORS does not replace authentication, authorization, or CSRF protection for cookie-based APIs. Only adjust route/response policies after identifying which request actually received the 404.

## 8. Automated Verification with Java/Spring and HTTP Integration Tests

### 8.1. Controller Test Verifying Handler Path

Assume Spring MVC has `OrderController` and a read service:

~~~java
public record OrderView(UUID id, String status) {}

@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    private final OrderQueryService query;

    OrderController(OrderQueryService query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    OrderView one(@PathVariable UUID id) {
        return query.findById(id);
    }
}
~~~

Unit/slice test without proxy:

~~~java
@WebMvcTest(OrderController.class)
@AutoConfigureMockMvc(addFilters = false)
class OrderRouteTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderQueryService query;

    private static final UUID ID =
        UUID.fromString("8c9b4ca4-2211-4cd0-a949-d176bcb8e35f");

    @Test
    void registeredGetRouteWorks() throws Exception {
        when(query.findById(ID))
            .thenReturn(new OrderView(ID, "PENDING"));

        mvc.perform(get("/api/v1/orders/" + ID))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("PENDING"));
    }

    @Test
    void nonExistingRouteDoesNotMatch() throws Exception {
        mvc.perform(get("/v1/orders/" + ID))
            .andExpect(status().isNotFound());
        verifyNoInteractions(query);
    }
}
~~~

This example uses Spring Boot 3, JUnit, Mockito, MockMvc, and `@MockitoBean` (Spring Framework 6.2/Spring Boot 3.4+); older Boot 3 versions typically use `@MockBean`. `addFilters = false` only isolates routing in **this test**; it **does not test Spring Security** and must not be treated as proof that auth works. Write separate security tests with the real filter chain, and use real controller/service logic to verify intentional 404s for unauthorized access.

### 8.2. MockMvc and Context Path: Construct the Request Accurately

MockMvc does not open an HTTP socket through Nginx, and mock requests may need the context path set explicitly. For our backend with context `/orders-service`:

~~~java
mvc.perform(get("/orders-service/api/v1/orders/" + ID)
        .contextPath("/orders-service"))
    .andExpect(status().isOk());
~~~

`contextPath("/orders-service")` leaves `/api/v1/orders/{id}` as the handler path when the default servlet path matches. This tests Spring MVC request mapping **in a mock model**; it does not prove Boot's embedded server actually listens under that context or that Ingress rewrites correctly. To verify `server.servlet.context-path` and the real network stack, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an HTTP client.

A controller test can still pass when gateway rewrites are broken. That is why contract tests against the **public ingress URL** belong in deploy/smoke pipelines, not only PR unit tests.

### 8.3. Testing the Real Backend Socket

Skeleton integration test running the embedded server:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "server.servlet.context-path=/orders-service")
class OrderContextPathIT {
    @LocalServerPort int port;
    @Autowired TestRestTemplate http;

    @Test
    void internalRequestMustIncludeContextPath() {
        String root = "http://localhost:" + port;
        ResponseEntity<String> missingPrefix = http.getForEntity(
            root + "/api/v1/orders", String.class);

        // May be 404 if no mapping exists outside the context;
        // valid path checks require proper fixtures/credentials.
        assertThat(missingPrefix.getStatusCode().value()).isEqualTo(404);
    }
}
~~~

This skeleton lacks full auth/fixtures and does not imply `/orders-service/api/v1/orders` returns 200 if the app has no collection GET handler. Add tests with valid IDs, test principals, or dedicated public endpoints, and assert expected status/body. In Boot 3, `@LocalServerPort` is in package `org.springframework.boot.test.web.server`; adjust imports/dependencies to match the project.

To prove end-to-end public routing, run external tests through the **gateway using staging's real host/TLS**, asserting HTTP status, media type, version, and resource. Never bypass auth in production for tests.

### 8.4. Path Matrix Contract Tests

| URL / method | Assumed path through proxy | Expected result |
| --- | --- | --- |
| `GET /api/v1/orders/{validId}` | `/orders-service/api/v1/orders/{id}` | `200` if resource is visible |
| `GET /api/v1/orders/{missingId}` | Same route, missing ID | Business `404` |
| `GET /v1/orders/{id}` | No public rule | `404` at ingress/proxy |
| `GET /api/api/v1/orders/{id}` | Doubled prefix | `404`; test catches client bug |
| `GET /api/v1/orders/{badUuid}` | Route matches, conversion fails | Usually `400` for UUID path variable |
| `POST /api/v1/orders/{id}` | GET-only route | Usually `405` if security allows and route exists |
| `GET /api/v1/orders/` | Depends on controller mapping/route | May be `404` under trailing slash policy |
| `OPTIONS /api/v1/orders` | Preflight if needed | Per CORS policy, not mis-rewritten |
| `GET /api/v2/orders/{id}` | v2 not yet supported | `404` or published version policy |

"Usually" statuses can change if auth middleware runs first, resources are hidden, CORS filters trigger, fallback routes match, or custom handlers apply. Real tests must pin the **intended contract** with matching auth preconditions rather than hardcoding expectations unconfirmed by API policy.

## 9. Edge Cases Easy to Miss When 404 Only Appears in Production

### 9.1. OpenAPI Specs, Swagger UI, and Client Generators

Check `servers` in OpenAPI:

~~~yaml
openapi: 3.0.3
info:
  title: Orders API
  version: "1.0"
servers:
  - url: https://api.example.test
paths:
  /api/v1/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Order found
        "404":
          description: Not found or not permitted to view
~~~

If `servers.url` already ends in `/api` **and** `paths` also start with `/api/v1/...`, client generators may call `/api/api/v1/...`. OpenAPI paths start with `/` and are concatenated per spec rules, so always verify the actual generated URLs. API documentation endpoints can also have context-path mismatches; Swagger UI loading does not guarantee its "Try it out" button targets the right domain/prefix.

### 9.2. SPA Catch-All and Reverse Proxy Serving Static Content

A frontend config may include a catch-all returning `index.html` for all paths. If `location /` precedence is wrong or the backend route is missing, `/api/v1/orders` may return **`200 text/html`** instead of a JSON 404. Clients will report a JSON parse error even though the root cause is an unforwarded API route. Always check `Content-Type` and the start of the body—never rely on status alone.

Conversely, `/api` requests may hit a static server and return a branded frontend HTML 404 page. Separate `/api/` routes from SPA fallbacks explicitly, and test both frontend deep links and API resources.

### 9.3. CDN Caching Stale 404s or Redirects

Some CDNs/reverse proxies perform **negative caching** for 404s or cache errors/redirects per config. After deploying a new route, requests may keep getting 404 from the edge until TTL expires or cache is invalidated. Inspect `Age`, `Via`, `X-Cache`/provider headers if present, HTTP cache policies, and differences across PoPs/regions.

Do not add random query strings as a permanent workaround: it increases cache cardinality, defeats caching controls, or masks origin bugs. Verify with controlled cache-bypass and adjust cache/invalidation policy per contract.

### 9.4. Canary/Rolling Deployments and Version Skew

If a route only exists in version N+1 while 30% of traffic still hits N, you will see **intermittent 404s**. Group traces/logs by `deployment.version` and replica; compare registered mappings across N and N+1. Route only to backends that already have the feature or perform backwards-compatible rollouts. Never enable infinite retries on 404: clients may keep hitting old instances and hide rollout bugs.

### 9.5. Host, SNI, HTTPS, and Multiple Virtual Hosts

With TLS, selecting the virtual host/certificate can depend on SNI; HTTP routing uses `Host`/`:authority` and path. To target a specific IP while preserving hostname/TLS validation, `curl --resolve` can help:

~~~bash
curl --resolve api.example.test:443:203.0.113.10 -i \
  "https://api.example.test/api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"
~~~

`203.0.113.10` is a documentation example address, **not a real IP to call**. `--resolve` connects to a chosen IP while keeping the hostname in the URL for SNI/Host, unlike `-H 'Host: ...'` against a literal HTTPS IP. Use only on authorized systems and test permissions. If results vary by edge IP, investigate rollout/DNS/virtual-host config rather than disabling certificate verification.

## 10. Diagnosing 404 Without Breaking Security

Route fixes must respect existing boundaries:

1. Never set `authorizeHttpRequests(...).anyRequest().permitAll()` just to stop a URL from returning 404. The 404 may be an intentional security policy hiding resources.
2. Never return cross-tenant record IDs or existence status through a public API for "investigation".
3. Never expose Actuator mappings or debug logs containing header/body tokens on the public Internet.
4. Never blindly trust `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Forwarded-Prefix` from external clients; proxies must sanitize them.
5. Never enable unsafe path normalization or encoded slashes on servlet containers without evaluating traversal/WAF/auth impact.
6. Never redirect `POST` to a new path without checking method/body preservation, idempotency, and client retry behavior.
7. Never let an SPA static handler or fallback proxy return fake success content for a failed API route.
8. Keep request-id/trace-id consistent between proxy and app, without using sensitive IDs as metric labels.

For domain resources, returning 404 vs. 403 is a **security decision**: some APIs intentionally return 404 when the principal is not permitted to know whether the resource exists. Tests must verify zero data leakage and zero unwanted side effects, rather than blindly converting everything to 403.

## 11. Runbook for 404 Incidents in Practice

| Phase | Action | Outcome |
| --- | --- | --- |
| **Triage** | Capture method, full masked public URL, status, trace ID, timestamp, version | Issue is reproducible |
| **Provenance** | Correlate ingress/proxy logs and app logs by request ID | Identify which layer generated the 404 |
| **Path mapping** | Write out public → rewritten URI → context → handler path table | Pinpoint missing/extra/wrong prefix |
| **Application route** | Inspect Spring mappings, annotations, component scan, method, trailing slash | Confirm whether route is registered |
| **Business/resource** | If handler matched: ID, tenant, permissions, DB/read replica/cache | Distinguish business 404 |
| **Mitigation** | Adjust in one place: client base URL, proxy rewrite, or app mapping | Restore routing without doubling prefixes |
| **Validation** | Test direct + public, GET/POST/OPTIONS, existing/missing resource, auth | Preserve contract and security |
| **Follow-up** | Add contract/smoke tests, dashboard/path logging, rollback plan | Prevent recurrence |

Concise incident report template:

~~~text
Symptom:
  GET https://api.example.test/api/v1/orders/{id} -> 404 (from ingress)

Evidence:
  Direct backend call /orders-service/api/v1/orders/{id} -> 200
  Ingress logs show no upstream hit for that request
  Current rule only matches /order/ (missing s)

Root cause:
  Ingress path rule does not match public contract /api/...

Remediation:
  Fix path rule and verify rewrite against the mapping table

Regression checks:
  Same request via gateway -> 200
  Non-existent resource -> business 404
  Invalid token -> 401/403 per policy; no data leakage
~~~

This is an illustrative example report. If ingress access logs show `upstream_status=404`, the request likely reached the backend; verify the exact path the backend received before blaming ingress.

## 12. Practice Exercises

**Exercise 1 — Calculate Path Through Nginx.** Backend maps `GET /api/v1/orders/{id}` at the root context. Given two configs inside `location /api/`: `proxy_pass http://backend:8080;` and `proxy_pass http://backend:8080/;`. Write the upstream URI when the client calls `/api/v1/orders/42`, identify which config fits, and explain why the difference comes from the **URI part** of `proxy_pass` rather than just the upstream port.

**Exercise 2 — Context Path and Annotations.** Spring Boot sets `server.servlet.context-path=/orders-service`, controller has `@RequestMapping("/api/v1/orders")`, and method has `@GetMapping("/{id}")`. Call the backend directly with `/api/v1/orders/42` and `/orders-service/api/v1/orders/42`. Explain which layer can return 404; write a MockMvc test with `contextPath` and an HTTP integration test on a real port.

**Exercise 3 — Ingress Rewrite.** Public URL is `/api/v1/orders/42`, backend expects `/orders-service/api/v1/orders/42`. Write or adjust ingress-nginx annotations/rules so the URI rewrites properly. Test edge cases `/api`, `/api/`, `/api/v1/orders`, and an ID with encoded characters; verify it neither creates `/api/api` nor drops `/v1`. Explain why this annotation should not be copied blindly to another controller without verification.

**Exercise 4 — Identify the 404 Source.** Four responses arrive: (a) gateway HTML 404 with no app trace; (b) app logs `/v1/orders/42` while mapping is `/api/v1/orders/{id}`; (c) handler runs, repository finds no UUID; (d) handler finds tenant B's record while caller is tenant A. Identify each root cause, appropriate HTTP response, and data that must not be leaked.

**Exercise 5 — OpenAPI and Client URLs.** OpenAPI `servers.url` is `https://api.example.test/api` while `paths` has `/api/v1/orders/{id}`. The client generator calls `/api/api/v1/orders/42`. Pick one way to fix the contract without duplicating the prefix, write controller/contract tests and a public-URL smoke test. Also test an unimplemented `/v2` path.

**Exercise 6 — Intermittent 404 After Deploy.** Version N lacks `GET /api/v1/orders/{id}` while N+1 has it; the load balancer sends traffic to both. Propose how to prove this via version/trace IDs, a compatible rollout strategy, and regression tests. Contrast this with CDN negative caching or read replica lag.

**Exercise 7 — Runbook and Security.** Write a 404 investigation runbook for an API using Spring Security and CORS. Include valid GET, POST, and OPTIONS requests; describe how to inspect forwarded headers, Actuator mappings, and ingress logs without exposing tokens/PII. Prove that fixing the route does not disable object-level authorization or CSRF for cookie authentication.

### Evaluation Criteria

Solutions pass when they (1) prove which layer produced the 404 with evidence; (2) accurately compute public URI → upstream URI → context/servlet path → handler mapping; (3) distinguish 404 from 400/405/403 and business 404s; (4) apply the minimal fix at the right boundary; (5) verify with both direct/backend and public/gateway tests; and (6) preserve the contract, security, and rollout correctness.

## 13. Pre-Closure Checklist for Fixing a 404

- [ ] Verified actual request Method, Host, scheme, port, public path, and query.
- [ ] Determined whether the proxy/gateway forwarded the request or returned 404 at the edge.
- [ ] Documented the path mapping table from client through every proxy to servlet context and Spring handler.
- [ ] Checked Nginx `location`/`proxy_pass` (with/without `/` URI) or Ingress rewrite against the exact controller/version.
- [ ] Verified `server.servlet.context-path`, servlet path, and `@RequestMapping` against actually registered routes.
- [ ] Confirmed trailing slashes, case, percent-encoding, and OpenAPI base URL/`servers` do not alter the contract URI.
- [ ] If the route matched, checked ID, tenant, auth, soft delete, and read replica/cache before calling it a "routing bug".
- [ ] Avoided `-k`, public Actuator exposure, disabling filters/auth, or permitting encoded slashes arbitrarily to mask the issue.
- [ ] Tested both public and direct URLs under the same permissions, covering `200`/`404`/`401`/`403` per policy.
- [ ] Added tests for `POST`/`OPTIONS`, versioned paths, N/N+1 deployments, and gateway traversal.
- [ ] Confirmed dashboards/logs/traces separate gateway vs. backend status with request IDs and no credentials/PII.

**Conclusion:** A 404 in a REST API is **the outcome of a routing chain and a business decision**, not merely "no record found". The most effective investigation walks from the client URL hop by hop, recording each path transformation and verifying where the response originates. Once you know whether the fault lies in the proxy, context path, controller, or business query, fix that exact boundary, test through the public endpoint, and preserve both security and the HTTP contract.
