# Inspecting HTTP Methods, Default Content, and Diagnostic Endpoints

## Learning Objectives

After this lesson, you will be able to:

- Explain **HTTP methods**, distinguish safe semantics, idempotency (expected unchanged outcome on repeated calls), and whether a method accepted by the server actually produces side effects.
- Design a test matrix by **origin, path, method, account/role, and environment** to detect methods exposed outside the contract or inconsistent protection rules.
- Identify **default content** such as server welcome pages, error pages leaking internal details, deployment samples, API documentation UIs, and publicly exposed directory listings.
- Classify **health, metrics, info, mappings, environment, logging, and thread/heap dump** endpoints by sensitivity; understand why some diagnostic endpoints may intentionally be public while others require strict protection.
- Test authorized environments using **OWASP ZAP**, HTTP clients, and configuration reviews; correlate **Semgrep/CodeQL** findings with live application behavior.
- Triage alerts with evidence, remediate using proper configuration/authorization mechanisms, and create regression tests in CI/CD.

## 1. Context: Application Configuration Is Part of the Attack Surface

In the **DEVSECOPS_SAST_DAST** module, **SAST** source analysis can locate a controller, route, framework setting, or sensitive call. **DAST** tests the running application to determine which configurations are genuinely active on a specific host, deployment revision, and identity. Misconfigurations can expose capabilities the application code did not intend to provide:

- An endpoint intended for GET only, yet a proxy/framework still accepts other methods.
- A default welcome page, sample file, or error page revealing software names, internal paths, configs, or version details.
- Operational diagnostic endpoints exposed to users outside the intended audience.
- An API protecting GET while missing authorization checks on POST, PUT, or DELETE.
- Gateways, reverse proxies, service meshes, and backends applying **different method/path rules**.

Illustrative example:

~~~text
Internet / Test client
         |
         v
 CDN / WAF / API Gateway
         |
         v
 Reverse proxy / Ingress
         |
         v
 Spring Boot application
         |
         +--> /api/reports
         +--> /public/
         +--> /actuator/health
         +--> /actuator/env
         +--> /internal/debug
~~~

Each layer can route or reject requests differently. Therefore, a **single** HTTP 200, 403, 404, or 405 status does not prove all protection layers are accurate; you must know **which layer** generated the response and what action actually executed.

**Principle:** Secure configuration must be evaluated by **access permissions, necessity, sensitivity, and deployment context**, rather than comparing every response against a fixed list of status codes.

### 1.1. How Do SAST and DAST Support Each Other?

| Technique | Typical Evidence | Limitations to Remember |
|---|---|---|
| Semgrep/CodeQL or code review | Routes, annotations, filters, properties, diagnostic calls, error paths | Does not inherently know gateway configs or runtime environment variables |
| ZAP/HTTP client (DAST) | Live requests, status, headers, body, redirects, cookies, roles | Cannot always see which layer blocked or filtered data in code |
| Integration tests | Methods allowed/denied; whether fixtures were modified | Requires mock setup or an environment closely matching deployment |
| Deployment review | Ingress, management ports, proxies, network allowlists, secrets | Documentation/config files may diverge from runtime state |
| Authorized logs/telemetry | Matched routes, applied filters, actor, and timestamp | Must protect secrets and avoid relying on incomplete logs |

Never assume "SAST found nothing" means no endpoint is exposed, or "DAST got 404" means a route does not exist in any environment. Every conclusion must be tied to specific scope and evidence.

## 2. Understanding HTTP Methods Properly

### 2.1. Semantics and Testing Impact Table

| Method | Common Purpose | Safe per HTTP Semantics? | Idempotent per HTTP Semantics? | Testing Notes |
|---|---|---|---|---|
| GET | Retrieve resource representation | Yes | Yes | Test only if the endpoint truly reads data without side effects |
| HEAD | Like GET without response body | Yes | Yes | Headers/status may differ by implementation; do not assume body exists |
| OPTIONS | Query target communication options | Yes | Yes | Distinguish Allow headers from CORS preflight |
| TRACE | Echo request per protocol if supported | Semantically yes | Yes | Usually disabled; do not send proactively to out-of-scope infrastructure |
| PUT | Create or replace target state per contract | No | Yes | Can write data; requires clear fixtures and authorization |
| DELETE | Request deletion of a resource | No | Yes | Idempotent does not mean harmless |
| POST | Process data per business logic | No | Not guaranteed | Can create jobs, orders, or send notifications |
| PATCH | Partially modify a resource | No | Not guaranteed | May be designed idempotent, but not by default |
| CONNECT | Establish tunnel to designated target | No | No | Never use to probe public proxies without authorization |

**Safe** means the client does not request a state change under the method's defined intent; it does not guarantee a poorly written application will have no side effects. **Idempotent** means the intended effect of multiple identical requests equals a single request; it does **not** mean zero impact, zero logging, or safe to retry indefinitely.

For example, DELETE is semantically idempotent, yet the first call can delete a real record. Therefore, never send write/delete methods just to "see if the server allows them", unless running an approved test with synthetic fixtures.

### 2.2. Recognized, Allowed, and Authorized Are Three Different Things

Distinguish:

1. HTTP stack **recognizes the method name** and parses the request.
2. Router/gateway **has a mapping for method + path**.
3. Security layer **permits the current principal to invoke that method**.
4. Handler/service **actually completes the action** per policy.

~~~mermaid
flowchart TD
    A[Request: origin + method + path] --> B{Protocol/HTTP parser accepts?}
    B -->|No| Z1[Syntax rejection]
    B -->|Yes| C{Gateway and router have mapping?}
    C -->|No| Z2[404 / 405 / 501 depending on case]
    C -->|Yes| D{Authentication and authorization?}
    D -->|No| Z3[401 / 403 / redirect / policy-specific]
    D -->|Yes| E[Handler and business logic]
    E --> F[Response and actual side effect]
~~~

A **405 Method Not Allowed** response usually means the method is understood yet unsupported on the target resource; per HTTP, a 405 response should include an **Allow** header listing currently supported methods. However, the Allow list may reflect only the layer generating the response and does not prove all listed methods are accessible to every user.

**501 Not Implemented** generally indicates a method the server does not recognize or support server-wide; **404** may simply mean no route matched, or how an application hides resources. Proxies/WAFs may return other errors before reaching the backend.

### 2.3. HEAD May Be Implemented Automatically

Some frameworks handle HEAD based on GET routes, so HEAD returning 200 when code only declares GET **is not necessarily a flaw**. Testing must compare:

- Does HEAD return status/headers consistent with the same resource?
- Does HEAD unintentionally trigger unsafe actions or leak special data?
- Are private informational headers returned to anonymous users?
- Is the response body stripped per HEAD semantics?

Do not treat HEAD as "authorization bypass proof" solely because the response includes Content-Length. Leaking resource existence or size may be a separate concern depending on the threat model, but you must identify what data is disclosed and what policy governs it.

### 2.4. OPTIONS and CORS Preflight Are Different Concepts

A standard OPTIONS request:

~~~http
OPTIONS /api/reports HTTP/1.1
Host: app-staging.example.test
~~~

May receive:

~~~http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS
~~~

A **CORS preflight** from a browser adds headers:

~~~http
OPTIONS /api/reports HTTP/1.1
Host: app-staging.example.test
Origin: https://portal-staging.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

**Access-Control-Allow-Methods** and **Access-Control-Allow-Origin** headers belong to browser CORS policy; they **do not prove the API grants business authorization** for POST. CORS does not replace authentication/authorization, and non-browser clients are not constrained by browser CORS rules in the same way.

Even when preflight accepts POST, the actual POST request must still enforce permissions, CSRF (where applicable), and business logic. Conversely, a rejected preflight does not prove the backend is safe against non-browser clients.

## 3. Building a Method Test Matrix by Route and Role

### 3.1. Preparing the Test Contract

Suppose staging defines:

~~~text
GET    /public/catalog          -> public
GET    /api/me                  -> authenticated MEMBER/ADMIN
GET    /api/reports/{id}        -> owner or shared access
POST   /api/reports             -> MEMBER with create permission
PATCH  /api/reports/{id}        -> owner, permitted state
DELETE /api/reports/{id}        -> roles with delete permission only
GET    /actuator/health         -> minimal public per policy
GET    /actuator/env            -> private management, not internet public
~~~

For each route, record origin, official methods, actor/role, tenant, test data, deployed build, and expected outcome. If GET could cause side effects due to flawed code, switch to an approved dedicated test instead of assuming GET is always harmless.

### 3.2. Illustrative Test Matrix

| Case | Method + Path | Principal | Objective | Expected Outcome |
|---|---|---|---|---|
| M1 | GET /public/catalog | ANON | Public functionality | 200 matching schema, no private data |
| M2 | HEAD /public/catalog | ANON | HEAD behavior | Consistent status/headers, no body |
| M3 | OPTIONS /api/reports | ANON | Mapping/CORS | Responds per policy; do not infer POST permission |
| M4 | GET /api/me | ANON | Authentication | Rejected or redirected to login per contract |
| M5 | GET /api/me | MEMBER_A | Control check | Returns principal A accurately |
| M6 | GET /api/reports/RPT-A | MEMBER_B | BOLA | Does not return A's private report |
| M7 | POST /api/reports | MEMBER_A | Write action | Only in integration fixture |
| M8 | PATCH /api/reports/RPT-A | MEMBER_B | Edit permission | Does not modify A's report |
| M9 | DELETE /api/reports/RPT-A | MEMBER_A | Sensitive action | Do not send directly without test fixture/rollback |
| M10 | GET /actuator/health | ANON | Health policy | Returns only published minimal info |
| M11 | GET /actuator/env | ANON | Sensitive data protection | Does not disclose configuration contents |

**An "unexecuted" case is not a "PASS".** If the DELETE endpoint lacks test authorization, record BLOCKED_SCOPE or NOT_RUN—never skip sending it and treat the absence of failure as evidence.

### 3.3. HTTP Method Override and Consistency

Some applications allow **overriding the HTTP method** via middleware, form parameters, or headers such as X-HTTP-Method-Override, typically to support legacy clients. When enabled, route/security filters at different layers may see different **original** versus **transformed** methods.

Analysis-only example:

~~~text
Gateway sees: POST /api/reports/RPT-A
Middleware rewrites method: PATCH /api/reports/RPT-A
Service executes: updates report
~~~

This creates risk if the gateway blocks PATCH yet lets POST pass, and the backend trusts middleware to turn POST into PATCH. However, not all frameworks enable override, and not every similarly named header takes effect. Review code/configs and verify using a **dedicated integration fixture** without sending state-changing requests against live data.

The remediation principle is to establish one **trusted method normalization point** and enforce authorization consistently before the action; disable override if unneeded. Never block a method at the CDN and assume the backend cannot execute that action via another path.

### 3.4. Interpreting Status Codes Across Multi-Method Probes

| Observation | Possible Meaning | What to Verify |
|---|---|---|
| 200 after GET | Valid data, SPA shell, or login HTML | Body, Content-Type, redirects, session |
| 204 after OPTIONS | Framework returns communication/CORS capabilities | Allow header and separate backend policy |
| 301/302/307/308 | Canonical path, login, or gateway redirect | Host, Location, redirected method |
| 401 | Missing or invalid credentials | Verify correct role and response source |
| 403 | Lacks permission, CSRF, WAF, or another policy | Identify blocking layer and business control |
| 404 | No route, undeployed route, or hidden resource | Cross-check host and version |
| 405 | Method unsupported on resource | Allow header and matched route |
| 415 | Unsupported Content-Type | Do not assume the method itself is forbidden |
| 429 | Rate limited | Slow down, respect Retry-After |
| 500/502/503/504 | Backend/ingress error | Investigate safely; do not automatically call it a vulnerability |

A **403 caused by CSRF** on POST may trigger before role checks for the action. Do not disable CSRF just to "get tests past it" without an appropriate test environment and methodology. Likewise, a **200** after a login redirect does not prove a private route succeeded.

## 4. Controlled HTTP Method Testing Workflow

### Step 1 — Build Inventory from Source/Specs and Runtime

Cross-reference controllers, OpenAPI, gateway/ingress, proxy configs, and UI flows, strictly within documents/files authorized by the organization. For each entry record **method + route template + host + actor + effect + deployment revision**. Do not rely solely on frontend links.

### Step 2 — Finalize the Permitted Request List

Prefer authorized **lightweight read/diagnostic** requests. For PUT/POST/PATCH/DELETE, design separate fixture-based tests so no real data is created/modified/deleted. TRACE, CONNECT, and unusual methods should only be tested in explicitly approved labs/tests.

### Step 3 — Standardize Clients and Identities

Separate ANON from test accounts; verify Cookies, Authorization, SSO, and proxy headers. A browser still holding an ADMIN cookie is invalid for testing anonymous requests. Store only redacted traces with secrets masked.

### Step 4 — Send Low-Impact Probes

Example using curl against an **approved in-scope staging host**:

~~~bash
# Read public content only; do not auto-follow redirects.
curl --silent --show-error --include --max-time 10 \
  "https://app-staging.example.test/public/catalog"

# Check HEAD; no body needed.
curl --silent --show-error --head --max-time 10 \
  "https://app-staging.example.test/public/catalog"

# OPTIONS on test route; inspect status/headers.
curl --silent --show-error --include --request OPTIONS --max-time 10 \
  "https://app-staging.example.test/api/reports"
~~~

Before running commands, ensure local curl configs or proxies are not injecting credentials, and the host is a valid test endpoint. Do not extrapolate staging results directly to production. Nor does a single request measure load resilience.

### Step 5 — Verify Effects and Response Sources

For GET/HEAD, verify whether the body matches the contract or was cached/redirected. For write methods, verify fixtures before/after, real accounts, and authorized logs; a 202 status does not guarantee no task started. If a request times out after transmission, do not auto-retry side-effecting operations.

### Step 6 — Classify and Document Limitations

Record PASS, FAIL, BLOCKED_SCOPE, BLOCKED_AUTH, INCONCLUSIVE, or NOT_RUN. Include baseline policy, sanitized requests/responses, where the status originated, deployment build, and unknowns. Cases omitted due to scope restrictions must never be marked safe.

## 5. Default Content: What Actually Creates Risk?

**Default content** consists of pages, messages, resources, or features generated by servers, frameworks, templates, or deployment processes that developers did not always intend to publish.

Examples:

- Reverse proxy/web server "Welcome to ..." pages.
- Initial framework or unconfigured service landing pages.
- Debug error pages displaying exceptions, class names, stack traces, paths, and internal hostnames.
- Unremoved samples/demos, setup/install paths, or published operational runbooks.
- OpenAPI docs and Swagger UI exposed publicly outside policy.
- Automatic web directory file listings caused by improper directory listing config.
- Build metadata, version strings, and headers revealing unnecessary implementation details.
- A default page returning 200 for all routes due to SPA fallback, easily misleading DAST URL discovery.

**The mere presence of a default page is not automatically a severe vulnerability.** For example, a public page simply stating "service running" may be benign. Risk depends on **disclosed information, accessibility, page role, related configs, and how that data aids or enables unauthorized actions**.

### 5.1. Classifying Default Content by Impact

| Content | Potentially Legitimate? | Risks to Verify | Remediation Direction |
|---|---|---|---|
| Generic welcome page | Yes, if intentional | Sign of unconfigured site or software info leak | Replace default page, limit disclosed details |
| Generic 404 page | Yes | Stack trace/path/hostname in body | Return minimal errors, keep details in internal logs |
| Swagger UI/OpenAPI | Yes, when policy allows | Exposes endpoints/metadata, sometimes private details | Require auth or restrict to permitted environments |
| Public API docs page | Yes, for public APIs | Confusing internal/ops docs with public docs | Separate docs by audience |
| Setup/demo pages | Rarely needed in production | Unused surface and sample info | Remove, disable, exclude from deployment |
| Directory listing | Rarely needed | Unintended file enumeration | Disable autoindex or restrict directories |
| Version info/headers | Sometimes needed | Aids fingerprinting or reveals outdated components | Minimize unnecessary metadata, manage patching |
| Backup/config files | Should not be public | May hold secrets, credentials, or private data | Keep outside web root, block at source, rotate secrets if leaked |

For **config files, backups, or dumps suspected of holding real data**, never download full contents just as proof. If the system owner confirms the path is in scope, check via response metadata or dedicated fixtures without harvesting secrets. Upon encountering real sensitive content, stop access, limit storage, and follow organizational incident response procedures.

### 5.2. Distinguishing "Leaky" Error Pages from Useful Information

Example of an **inappropriate** public response inadvertently leaking internal details:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

java.lang.IllegalStateException: Failed to read settings
at com.example.internal.ReportService.load(ReportService.java:87)
config.path=/srv/app/private/config.yaml
db.host=db-internal.staging.local
~~~

This illustrative response contains no real secrets, yet shows information types that **must not be sent to external clients**: class names, filesystem paths, internal hostnames, and runtime configurations.

A minimally disclosing response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{"error":"internal_error","requestId":"REQ-EXAMPLE-001"}
~~~

The server can still write **access-controlled logs** to support investigation; `requestId` links logs to responses without sending stack traces to every client. Internal logs must also mask tokens, passwords, and personal data.

Avoid triggering severe errors or write/delete operations merely to force stack traces. Prefer **reading test logs, error handler unit tests, or authorized harmless validation errors**.

### 5.3. 200 from SPA Fallback Does Not Mean Content Exists

Suppose:

~~~http
GET /some/unmapped/path HTTP/1.1
Host: app-staging.example.test
Accept: text/html
~~~

Receives:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<!doctype html><html><div id="root"></div></html>
~~~

This may simply be the **SPA frontend's index.html**, not an endpoint handling `/some/unmapped/path`. If DAST relies solely on 200 statuses to build an inventory, it will falsely flag many paths as "existing".

During verification, compare Content-Type, body structure, real API responses, router behavior, and gateway rules. Never file an "internal path disclosure" finding solely because a URL returned 200 with the identical shell page.

### 5.4. Public Versions and Severity

A banner disclosing product/server versions can simplify fingerprinting, yet **does not by itself prove exploitability of a CVE**. You must demonstrate actual version, configuration, exposure, and applicable vulnerability conditions before assigning a concrete risk. Never take an assumed header and claim the server runs an outdated release.

For every finding, distinguish:

- **Information disclosure:** what data/config is actually exposed?
- **Security misconfiguration:** what unnecessary feature or content is enabled?
- **Unauthorized action:** can an outsider alter configuration or execute operational actions?
- **Reliability concern:** does the error page or method cause stability issues without proving a security flaw?

## 6. Diagnostic Endpoints: From Health to Sensitive Configurations

Diagnostic/management endpoints support observability, monitoring, operational configuration, or troubleshooting. **They do not share the same sensitivity level** and cannot be judged by a blanket "all must return 404" rule.

In the Spring Boot ecosystem you may encounter **Spring Boot Actuator**. The paths below are **common examples**, depending on dependencies, endpoint enablement, web exposure, security, base path, management port, profile, and deployment version.

### 6.1. Data Groups and Risk Levels

| Example Endpoint | Information or Capability Exposed | Suggested Classification to Confirm |
|---|---|---|
| /actuator/health | Service status, health components | Minimal public or internal per policy |
| /actuator/health/liveness | Application liveness status | May serve internal probes |
| /actuator/health/readiness | Readiness to accept requests | Typically for orchestrator/monitoring |
| /actuator/info | Build/version/Git or app-published metadata | Content-dependent; do not assume all fields public |
| /actuator/metrics | Metric names and runtime/perf figures | Usually restricted to monitoring |
| /actuator/prometheus | Metrics formatted for scraping | Protected via metrics system network/identity |
| /actuator/mappings | Controller, handler, and route mappings | Can expose internal API surface |
| /actuator/env | Properties and environment info | Sensitive, non-public under default policy |
| /actuator/configprops | Bound configuration properties | Sensitive; may include operational details |
| /actuator/beans | Bean and wiring metadata | Usually operator-only |
| /actuator/loggers | Log level status/config, sometimes writable | Restrict reading and especially writing |
| /actuator/threaddump | Thread state, stack traces | Can disclose execution internals |
| /actuator/heapdump | Memory heap snapshot, large size | Highly sensitive, may contain data and credentials |
| /actuator/httpexchanges | HTTP history metadata if configured | May hold sensitive request info |
| /actuator/shutdown | Requests app shutdown if enabled | Destructive impact, never test on live systems |

**Not every endpoint exists or is exposed over the web.** Several require specific dependencies, registries, enablement flags, or explicit exposure; Spring Boot defaults vary by version and config. Never read this table and claim all endpoints are open.

### 6.2. Public Health Endpoints Can Be Reasonable

A health endpoint returning only:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
~~~

may be appropriate when designed for external monitoring without disclosing sensitive details.

However, health responses can drill into disks, databases, queues, internal addresses, backend statuses, or resource stats. When overly broad details are exposed, **an intentionally public health endpoint** can still leak unnecessary information.

Policy should separate:

1. **External health**: only the minimal status the system intends to publish.
2. **Internal readiness/liveness**: only for authorized ops systems or trusted networks when needed.
3. **Detailed diagnostics**: require authentication/authorization and appropriate network restrictions.

Do not assume a `health=DOWN` response proves a security flaw; it may be an operational issue during deployment or an upstream outage. Check the test objective.

### 6.3. Metrics and Build Metadata

Metrics can reveal service names, API paths, misconfigured tenant labels, response codes, connection counts, or infrastructure state. The info endpoint may reveal Git commits, build versions, module names, and deployment metadata.

Some details are permitted publicly by design; the remainder should be restricted to observability systems and authorized personnel. For metrics, you must also govern **cardinality, labels, and sensitive content**, not merely authentication.

**Do not use version metadata as sufficient proof that a CVE is exploitable.** Severity must rest on real configuration, exposure, and impact potential.

### 6.4. Heap/Thread Dumps: Even Reading Carries Risk

Heap dumps can be massive, consume resources, and contain sensitive data in memory. A request to a dump endpoint **is not an operationally harmless read check**, even over GET. Thread dumps can also expose stack internals and processing cost.

**In this lesson, never send heap dump requests to running applications.** To verify protections:

- Prioritize reviewing configs, security chains, port bindings, and routing.
- Use integration tests or mocked endpoints in an isolated environment.
- If runtime verification is required, coordinate with operators and gather only **denial/non-exposure evidence** through approved means, without downloading sensitive payloads.
- Never place dumps in reports, CI logs, or shared locations.

Likewise, never call shutdown, modify loggers, turn on debug flags, or execute impactful admin operations just to see if the server permits them.

### 6.5. "Exposed" Does Not Mean "Unprotected"

Distinguish at least four concepts:

~~~text
endpoint code exists
       != endpoint is enabled
       != endpoint is exposed over HTTP
       != endpoint is accessible by every actor
~~~

For example, `/actuator/env` may have its dependency present yet not be exposed over the web; or it may be exposed on an internal management port protected by policy. Conversely, the gateway might block external access while the service listens on an address reachable via another path. Questions to ask:

- Is the endpoint enabled and registered in the running profile?
- Is it exposed over HTTP, JMX, or another transport?
- What are the management web base path and port?
- Which interface is it bound to, and which networks can route to it?
- Which SecurityFilterChain/policy applies?
- Do results differ across ANON, monitoring accounts, and application accounts?
- Does a reverse proxy rewrite or unintentionally expose the endpoint?

A 404 response **might** reflect an unexposed endpoint, or wrong path/port/ingress, or a security policy intentionally hiding resources. Never conclude the entire system is secure from one 404 outside the gateway.

## 7. Testing Diagnostic Endpoints by Permission and Impact Level

### 7.1. Recommended Authorization Matrix

| Case | Function Group | Principal | Expected Outcome |
|---|---|---|---|
| D1 | Minimal public health | ANON | Only policy-allowed content |
| D2 | Health details | ANON | No dependency/config leaks if private |
| D3 | Health details | MONITOR_TEST | Appropriate access level if authorized |
| D4 | Metrics | ANON | No private metrics exposed per policy |
| D5 | Metrics | MONITOR_TEST | Returns permitted test data |
| D6 | Info/build metadata | ANON | Only published fields |
| D7 | Mappings/beans/env/configprops | ANON | No sensitive details disclosed |
| D8 | Writable loggers | ANON | Cannot alter configuration |
| D9 | Heapdump/threaddump | ANON | Verify guards via config/isolated tests, never download live dumps |
| D10 | Shutdown/management write | Do not execute on live services | Check via source/config/mocks, zero impact |

Do not use a business ADMIN account to represent operator privileges: **business administration and infrastructure administration are distinct scopes**. The principle of least privilege suggests a `MONITOR_TEST` account should only view approved metrics, without rights to change log levels or shut down the app.

### 7.2. When Is a Response a Finding?

To open a "diagnostic information exposure" finding, you should have:

1. Confirmation the endpoint belongs to the tested system and deployment.
2. Policy stating that this data/capability **is not public** for the tested principal.
3. Response actually reveals **unauthorized information** or permits state changes, not merely a 200 SPA shell.
4. Excluded hidden credentials, gateway caching, post-redirect login screens, or public fixtures.
5. **Sanitized** requests/responses, configuration/owner details, and investigation bounds.

A `/health` endpoint returning `{"status":"UP"}` to ANON can PASS, whereas the same endpoint returning environment variables or database details becomes a finding. Conversely, `/actuator/env` returning 401 to ANON does not prove all other endpoints are protected.

### 7.3. Verifying "Not Exposed" Instead of "Must Return 404"

Applications may return 401, 403, or 404 for sensitive endpoints depending on design, or not expose them on the primary application port at all. **The focus is ensuring access does not violate policy**, not forcing every path to return the identical error code.

For authorized endpoints, run a positive case with `MONITOR_TEST` (in a test environment per granted rights) to verify the feature is actually deployed. If both ANON and `MONITOR_TEST` get 404, investigate deployment/paths rather than concluding authz is correct.

## 8. Configuration Hardening: Reducing Surface and Enforcing Least Privilege

### 8.1. Priority Action Checklist

1. **Remove or disable unnecessary features** in production builds: demos, initial setup, debug mode, experimental endpoints, internal ops guides.
2. **Expose only needed management endpoints.** Never enable wildcard exposure across all management endpoints purely for operational convenience.
3. **Segregate networks and identities:** minimal public health if needed; metrics/details for monitoring; state-changing operations only for qualified operators.
4. **Minimize responses:** suppress stack traces, secrets, paths, hostnames, Git metadata, and unpublished config details.
5. **Default deny:** unapproved methods, routes, resources, and actions must be denied by policy.
6. **Defense in depth across appropriate layers:** proxy/ingress, Spring Security, service layer, and network rules. Never depend on a single inconsistent config source.
7. **Review per profile:** staging/dev/prod may enable different features; verify production artifacts and configs do not leak unintentionally.
8. **Re-verify post-deployment:** check actual method + origin + identity at both gateway and backend, not just config files.

### 8.2. Controlled Spring Boot Actuator Exposure Example

An illustrative application YAML snippet:

~~~yaml
# Configuration example only; verify real Spring Boot version and profile.
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
~~~

This configuration aims to restrict Actuator endpoints **exposed over the web** and hide unpublished health details. However:

- **Exposure controls only web visibility**, not replacing authentication, authorization, or network segmentation.
- `/actuator/info` still requires reviewing which build/commit details appear in responses; omit `info` if unneeded.
- Custom endpoints, base paths, management ports, and profiles can alter the surface compared to the example.
- Live environments can override settings via environment variables, startup commands, Helm charts, or config services.
- Never extrapolate from this example that all Spring Boot versions share identical enablement/exposure defaults.

**Reconciling source and runtime is mandatory.** One line of config does not prove that file is active in deployment.

### 8.3. Separating Health Access from Management Details

An illustrative route-based configuration for a Spring Security resource server:

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;

@Bean
@Order(1)
SecurityFilterChain managementSecurity(HttpSecurity http) throws Exception {
    http.securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasAuthority("SCOPE_ops.read"))
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

This is an **illustrative method snippet**, not a standalone Java file or complete configuration for every deployment. You must configure JWT verifiers, authority mappings, dependencies, profiles, base paths, management ports, and a `SecurityFilterChain` for **other application routes**. If the management web server runs on a separate port/application context, verify that its security policy actually applies to that context.

A read scope like `SCOPE_ops.read` **should not automatically grant permission to modify loggers or trigger shutdown**. If writable management endpoints are exposed, define specific action/method authorization policies and avoid exposing them to public networks.

### 8.4. Protecting Business APIs by Method

Example API `SecurityFilterChain`:

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers(HttpMethod.GET, "/api/**").authenticated()
            .requestMatchers(HttpMethod.HEAD, "/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

This snippet **deliberately sets denyAll on write methods** to demonstrate default-deny; in real products, POST/PATCH/PUT/DELETE need **separately approved** business rules and policies rather than dropping valid functionality.

Rules:

- Specific matchers must precede broader matchers.
- Separate **method permission** from **object permission**. An authenticated `GET /api/reports/{id}` still needs owner/tenant checks.
- For session-cookie APIs, configure CSRF per threat model. Never disable CSRF just to test POST.
- Check multiple filter chains, context paths, and gateway rewrites; snippets alone do not resolve them.
- Include default-deny in tests to catch unintended blocks on valid cases as well as negative cases.

### 8.5. Network Controls Are Complementary, Not Replacements

For monitoring/ops endpoints:

| Control | Value | Limitation |
|---|---|---|
| Bind to internal interface | Reduces internet routability | May change with container/ingress setup |
| Separate management port | Isolates operational traffic | Does not guarantee the port is firewalled |
| Firewall/network policy | Restricts to required subnets/services | Must review indirect access paths |
| Authentication/mTLS | Verifies client/operator | Still requires authorization and certificate management |
| Endpoint and method allowlist | Reduces feature surface | Does not replace role-based policies |
| Response sanitization | Prevents leaking secrets/stack traces | Must be tested against real code |
| Monitoring/audit | Detects anomalous access | Does not replace access blocking |

**An endpoint on an internal port is not automatically safe.** If a proxy misroutes or multiple actors share the internal network, appropriate authentication and privileges remain necessary.

## 9. OWASP ZAP: Testing Without Turning Into Destructive Scanning

### 9.1. Role of ZAP in This Lesson

OWASP ZAP can record HTTP History, inspect headers, statuses, bodies, redirects, cookies, and run passive scans over captured traffic. It is useful for:

- Checking whether public URLs return unintended default content.
- Comparing responses between ANON and authorized test accounts.
- Checking OPTIONS and headers returned on approved routes.
- Identifying metadata or internal details inside bodies/error pages.
- Tracking how a route changes status across gateway/security/backend layers.

However, **ZAP does not inherently know the full policy**—which health endpoints should be public or which HTTP methods are allowed. Nor does a scanner automatically know if a path belongs to Actuator or another app behind the gateway.

### 9.2. Separating Passive Discovery from Active Probing

**Passive scan:** analyzes received responses, generally suitable for inspecting headers, cookie flags, and disclosures. Passive analysis itself sends no new payloads, though the browser/spider generating traffic still sends live requests.

**Active scan:** tries numerous method, parameter, and payload variations; therefore do not enable it by default against management endpoints, write operations, logging configs, shutdown, heap dumps, or production services without dedicated authorization. Scans can touch routes absent from the UI.

Configure beforehand:

1. Context containing **only in-scope origins/paths**, excluding third-party hosts.
2. Cross-check OpenAPI and inventory to know supported methods per route.
3. Run lightweight GET/HEAD/OPTIONS on endpoints classified as safe.
4. Separate ANON, `MONITOR_TEST`, `ADMIN_TEST`, and their sessions.
5. Run restricted active scans only on approved API sections with appropriate rules/scan policies.
6. Set low rate/concurrency, reasonable timeouts, and request budgets.
7. Stop on sustained 429s, persistent 5xxs, lost sessions, or owner requests.
8. Save redacted requests/responses without storing sensitive dumps/configs in artifacts.

**No single ZAP configuration** guarantees identical limits across HTTP clients, spiders, active scans, and proxies. Check your ZAP/add-on version and monitor live traffic rather than blindly trusting config values.

### 9.3. Evaluating CORS in ZAP Without Over-Inferring

A permissive CORS response warranting review:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal-staging.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, OPTIONS
~~~

Before concluding:

- Is that origin on the service owner's approved allowlist?
- Does the browser actually permit sending cookies or credentials under policy?
- Is the private response data allowed to be shared cross-origin?
- Does the backend enforce authorization and CSRF independently of CORS?

An **Access-Control-Allow-Methods: POST** header does not grant MEMBER permission to invoke POST. CORS is a browser policy layer, not business authorization.

### 9.4. Testing Management Endpoints According to Risk

For minimal public health, GET can inspect status/headers per policy. For env, mappings, heapdump, or shutdown, **never use a crawler to fetch contents to prove "it is exposed"** without authorization and sensitive-data handling plans.

Instead:

- Inspect source/configs within authorized project scope.
- Use integration tests verifying ANON is blocked and `MONITOR_TEST` holds proper access.
- Use fixtures/mocked diagnostic endpoints if inspecting response shapes.
- Coordinate with operators to verify routing/network/permissions.
- If secret exposure is suspected, stop and escalate per incident response; never paste secrets into findings.

## 10. Semgrep, CodeQL, and Configuration Review

### 10.1. What Issues Does SAST Locate?

| Code/Config Source | Review Questions |
|---|---|
| Spring `@RequestMapping`/`@GetMapping`/... | Do routes + methods match the contract? |
| SecurityFilterChain / matchers | Do rules enforce method/path/role or expose too broadly? |
| WebMvc/HTTP method override config | Are unneeded override methods enabled? |
| Actuator exposure properties | Which endpoints are enabled/exposed per profile? |
| Error controllers / exception handlers | Do they return stack traces or internal metadata to clients? |
| API documentation config | Are Swagger/OpenAPI public per policy? |
| Static resources / web server config | Are autoindex, demos, templates, or default pages present? |
| Management security/network config | Are operator roles, networks, and sensitive methods isolated? |

**Semgrep** locates clear AST/config patterns. **CodeQL** can query call paths, data flows, input sources, or security patterns depending on active queries. However, neither engine inherently knows **all proxy configs, runtime accounts, profiles, network paths, and operational policies**.

### 10.2. Semgrep Rule Highlighting `permitAll` Locations

An illustrative Java rule:

~~~yaml
rules:
  - id: spring-request-matcher-permit-all-review
    languages: [java]
    severity: INFO
    message: >-
      Review requestMatchers(...).permitAll() against route,
      HTTP method, management endpoints, and public policy.
    pattern: $AUTH.requestMatchers(...).permitAll()
~~~

This rule **does not confirm a vulnerability**: health or public catalogs may legitimately use `permitAll`. It can also miss other DSL patterns, multiple `SecurityFilterChain`s, or service-layer guards; test against positive/negative fixtures and validate with your Semgrep/Spring versions.

Never equate every missing `@PreAuthorize` with missing authorization; filter chains, proxies, or services may enforce permissions accurately. Conversely, `permitAll` can accidentally cover an overly broad path group and requires investigation.

### 10.3. Reviewing Multi-Profile Actuator Configurations

Two configuration sources may coexist:

~~~yaml
# Assume one profile limits exposure.
management:
  endpoints:
    web:
      exposure:
        include: health
~~~

Elsewhere, environment variables or deployment charts may change exposure, base path, or port. **Never rely on a single `application.yml` file** to conclude production blocks management endpoints.

Verify along the chain:

~~~mermaid
flowchart TD
    A[Source and config files] --> B[Build artifact + active profile]
    B --> C[Deployment overrides / environment]
    C --> D[Management port, base path, exposure]
    D --> E[Gateway, ingress, and network policy]
    E --> F[Runtime principal and method]
    F --> G[DAST or integration evidence]
~~~

If config shows an endpoint might be exposed, it is a **review candidate**. Confirming runtime exposure requires checking network routing and permissions rather than inferring public access solely from a property.

### 10.4. CodeQL and Tracing Execution Paths

For business endpoints, relevant questions when analyzing data flow/call graphs:

- At which layer is the request method transformed, and is method override active?
- Which handlers can an unauthenticated request reach given routing and security chains?
- Can a GET/HEAD caller reach a service that modifies state?
- Do error handlers pull exception messages, paths, or config secrets into response bodies?
- Is there custom management/diagnostic routing outside Actuator?
- Does another service/worker path bypass action authorization checks?

Never claim "CodeQL has built-in rules" for all of these without verifying the specific query suite. SAST generates **code-addressed hypotheses**, while DAST/integration tests prove behavior against real builds and accounts.

### 10.5. Three Important False Positive Types

1. **Rule matching `permitAll` on `/actuator/health`:** may comply with minimal public health policy. Inspect actual health content and permissions.
2. **Rule flagging broad exposure properties in a test profile:** if production never activates that profile, it is not a live production flaw, though you should verify the profile cannot be activated by mistake.
3. **Rule flagging TRACE/OPTIONS in server config:** a directive allowing a method does not prove handlers execute sensitive actions or leak data. Verify lawfully and understand which layer handles the method.

Conversely, a DAST 404 caused by wrong origin or routing **is insufficient** to close a misconfiguration finding on another deployment path.

## 11. End-to-End Example: A Staging API with Default Pages and Actuator

### 11.1. System Contract

Suppose the team is authorized to test:

~~~text
Application origin: https://app-staging.example.test
Public catalog:     GET /public/catalog
Private API:        GET /api/reports/{id}
Private API:        POST /api/reports
Minimal health:     GET /actuator/health
Internal operations: metrics, env, mappings, loggers
Proxy:              ingress + Spring Boot application
Test roles:         ANON, MEMBER_A, MONITOR_TEST, OPS_ADMIN_TEST
Test data:          report RPT-A and product SKU-TEST
~~~

The owner permits lightweight GET/HEAD/OPTIONS and one integration test creating a report **with rollback**, yet **forbids downloading heap dumps, changing loggers, shutting down the app, or sending destructive methods**. These are critical scope constraints during assessment.

### 11.2. Illustrative Observations

| Case | Request | Principal | Response / Observation | Valid Conclusion |
|---|---|---|---|---|
| A | GET / | ANON | 200 default proxy "Welcome" page | Investigate why default page is published and whether data leaks |
| B | GET /unknown-frontend-route | ANON | 200 same SPA HTML | Do not infer backend route exists |
| C | OPTIONS /api/reports | ANON | 204, Allow: GET, POST, OPTIONS | Method metadata only; does not prove ANON can POST |
| D | GET /api/reports/RPT-A | ANON | 302 /login then 200 HTML | Does not prove report access |
| E | GET /api/reports/RPT-A | MEMBER_A | 200 JSON fixture | Positive control if matching user and object |
| F | GET /actuator/health | ANON | 200 `{"status":"UP"}` | May comply with minimal public policy |
| G | GET /actuator/info | ANON | 200 build metadata | Check whether this metadata should be public |
| H | GET /actuator/env | ANON | 403 from gateway | Backend protection unknown if another path exists |
| I | Validation error API request | MEMBER_A | 400 minimal JSON error | Likely matches safe error-handling policy |
| J | Potentially writable diagnostic operation | Not tested | No response | Record BLOCKED_SCOPE, never PASS |

**There is no real data** in this table. This is a learning scenario, not scan output from a verified system.

### 11.3. Analyzing Case C: OPTIONS Does Not Grant POST Permission

The Allow header shows that a server layer knows which methods a route supports, yet **ANON does not necessarily have permission to invoke POST**. To evaluate POST permissions, use an integration test with fixtures and principals:

~~~text
Given: METHOD POST is declared for /api/reports
And:   account ANON lacks create permission
When:  sending a synthetic report creation request in the test sandbox
Then:  request is denied per policy
And:   no new record or background job is created
~~~

Do not send POST against shared staging when policy limits testing to GET/HEAD/OPTIONS; unauthorized test cases must be reported as BLOCKED_SCOPE. Never mark PASS based on OPTIONS 204.

### 11.4. Analyzing Case H: Is Gateway Blocking Enough?

ANON receiving 403 from the gateway on `/actuator/env` proves that **the tested public path** is blocked. To verify full exposure, check:

- Is the endpoint enabled and exposed on a separate management port?
- Can the backend be reached from unintended internal networks?
- Is there a management security chain/role guard, or solely one gateway rule?
- If internal `MONITOR_TEST` or `OPS_ADMIN_TEST` access is permitted, are permissions scoped appropriately?

Do not discover or scan out-of-scope backend addresses yourself. Request configs, access-control evidence, and integration tests from the owner/ops for valid paths.

### 11.5. Analyzing Case A: The Welcome Page

A default page at `/` may indicate:

1. Deployment failed to attach the application or ingress misrouted traffic.
2. Public content disclosing no sensitive details (low risk).
3. A page linking to demos, ops manuals, or private configs causing exposure.

Inspect exact **body, disclosed info, policy, origin, and deployment build**. Never assign high severity merely because "Welcome" appears. If the default page shows the app isn't serving properly, it may be a **configuration/deployment issue** for ops even without a security impact.

## 12. Triaging Findings: What Evidence Suffices, What Falls Short?

### 12.1. Conclusion Matrix

| Observation | Tentative Conclusion | Next Action |
|---|---|---|
| TRACE denied by config or response | Good for the inspected path | Does not prove other ports/hosts share the policy |
| OPTIONS Allow includes POST | POST supported at the responding layer | Does not prove all roles can execute POST |
| HEAD 200 on a GET route | Likely framework HEAD support | Check contract, sensitive info, and side effects |
| GET /actuator/health returns UP | Likely legitimate public health | Inspect health details and disclosure requirements |
| GET /actuator/env returns 200 SPA HTML | Likely frontend fallback only | Check Content-Type/body and real routing |
| GET /actuator/env returns private properties | Information exposure candidate | Verify principal and policy; avoid storing secrets |
| Gateway returns 403 to management | Evidence of blocking on public path | Review management context and other valid paths |
| Error page displays internal stack trace | Information disclosure candidate | Capture redacted trace, fix error handler |
| Banner contains version | Fingerprinting metadata present | Assess sensitivity; do not blindly attach CVEs |
| 500 on unusual method | Error needing review | Not necessarily an impactful vulnerability |
| 429 during testing | Rate limit active | Slow down, log untested cases |

### 12.2. False Positives and False Negatives

**Sources of false positives:**

- SPA returning 200 for a non-existent API URL.
- User assumed ANON still holding an SSO cookie/token.
- Build metadata explicitly approved for publication by contract.
- Minimal public health endpoint mechanically flagged as "unprotected management".
- Allow/CORS headers mistaken for business permissions.
- Route present in code yet unexposed/undeployed in the tested environment.

**Sources of false negatives:**

- Testing only GET while skipping POST/PATCH on the same route.
- Checking only the application port while ignoring a declared in-scope management listener.
- All requests returning 404 due to wrong host, wrong prefix, or disabled feature.
- Scanner auto-following redirects and logging only final statuses.
- Endpoint blocked by WAF during scans while another valid path has policy gaps to verify.
- Tool missing sensitive data because responses were masked or logs were inaccessible.

**Not reproducible** does not equal **false positive**. When missing permissions, targeting the wrong environment, losing sessions, or lacking data, record INCONCLUSIVE/BLOCKED with reasons rather than closing the finding.

### 12.3. Severity Classification Criteria

Severity must track **demonstrable impact**:

- **Redundant config without sensitive data exposure** may be hardening or low severity depending on standards.
- **Stack trace, internal host, or route inventory exposure** can be information disclosure; impact depends on content and context.
- **Exposed secrets, personal data, or ability to alter sensitive configs** carries higher impact once verified.
- **Unauthorized destructive actions** are serious suspects, yet must never be executed on live systems to prove them.

Never conflate "theoretical impact if exploited" with "actual evidence obtained". When impact remains unverified, retain review status and clearly state the hypothesis.

### 12.4. Sample Verification Record

~~~yaml
finding_id: CONFIG-DIAG-EXAMPLE-001
module: DEVSECOPS_SAST_DAST
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
route: "/actuator/info"
method: GET
principal: "ANON; no Authorization or session cookie"
expected_policy: "Only approved public metadata"
observed:
  status: 200
  content_type: "application/json"
  body_summary: "Synthetic build metadata; no secret copied"
  redirect_chain: "none"
checks:
  - "Verified correct origin and backend response"
  - "Compared fields with approved information policy"
pending:
  - "Confirm deploy profile and owner sign-off"
classification: "NEEDS_REVIEW"
recommended_action: "Limit publicly exposed metadata as required"
owner: "team-platform"
~~~

This is a **template**, not a real finding. For pages exposing secrets/dumps, store only minimal redacted evidence, restrict viewer access, and follow incident response. Never embed raw configs, tokens, or sensitive data into reports and artifacts.

## 13. CI/CD: Verifying Configuration on Every Build

### 13.1. Phases to Coordinate

~~~mermaid
flowchart TD
    A[Pull request modifies code/config] --> B[SAST Semgrep/CodeQL and config review]
    B --> C[Check route + method + management policy]
    C --> D[Unit/integration tests with fixtures]
    D --> E[Deploy staging with target configuration]
    E --> F[Low-impact ZAP/HTTP smoke checks]
    F --> G[Verify status, body, role, and side effects]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[Release gate + store evidence]
~~~

**Never check source alone while ignoring the environment.** A safe config in the repo can be overridden by environment settings. Conversely, a dev file enabling debug does not guarantee production builds expose the same feature; tie the **effective config** to the running artifact.

### 13.2. Policy Manifest for Pipelines

~~~yaml
# Policy sample - NOT directly executable ZAP schema.
service: reports-api
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
allowed_test_methods: [GET, HEAD, OPTIONS]
route_policies:
  - path: "/public/catalog"
    methods: [GET, HEAD]
    anonymous: allowed
  - path: "/api/reports/{id}"
    methods: [GET, HEAD]
    anonymous: denied
    authenticated: owner_or_share
  - path: "/api/reports"
    methods: [POST]
    execution: isolated_integration_only
management_policies:
  - path: "/actuator/health"
    anonymous: minimal_status_only
  - path: "/actuator/metrics"
    anonymous: denied
  - path: "/actuator/env"
    anonymous: denied
    sensitive_content_download: prohibited
  - path: "/actuator/heapdump"
    runtime_probe: prohibited
  - path: "/actuator/shutdown"
    runtime_probe: prohibited
test_limits:
  max_parallel_requests: 2
  max_requests_per_second: 1
  max_duration_minutes: 15
report:
  include_role: true
  record_redirect_chain: true
  redact_secrets: true
~~~

This illustrative value serves as a **policy for designing a test harness**, not an as-is configuration for ZAP Automation Framework or Spring Security. Write/delete cases need isolated integration jobs when authorized; endpoints barred from live probing must be verified through config checks and mocked tests.

### 13.3. Integration Tests via Pseudo-Assertions

~~~text
assert GET /public/catalog as ANON -> expected public content
assert HEAD /public/catalog as ANON -> expected status/headers, no body
assert OPTIONS /api/reports as ANON -> contract response (not privilege)
assert GET /api/me as ANON -> no private user data
assert GET /api/me as MEMBER_A -> own profile only
assert GET /actuator/health as ANON -> minimal approved status
assert GET /actuator/env as ANON -> no configuration content
assert management write action on mock service as ANON -> denied
assert error handler on synthetic validation exception -> no stack trace
assert default page content -> only approved content
~~~

Assertions must match the actual contract; private endpoints may return 401, 403, redirect, or 404 by policy. **Never assert solely 404** to prove all diagnostic routes are secured. For sensitive endpoints, the right verification may reside in **unit/integration tests or config audits** rather than live DAST requests.

### 13.4. Measuring Coverage with Proper Denominators

Separate two denominators:

~~~text
HTTP method coverage =
  executed and validly evaluated (method + route + role) cases
  / total approved (method + route + role) cases

Configuration exposure coverage =
  default-content/diagnostic policy cases with valid evidence
  / total approved configuration/exposure cases
~~~

For example, **30** method cases yield 20 PASS, 3 FAIL, 4 BLOCKED, and 3 NOT_RUN: **(20 + 3)/30 = 76.7%** evaluable cases. **20** diagnostic cases yield 12 PASS, 2 FAIL, 4 BLOCKED, and 2 NOT_RUN: **(12 + 2)/20 = 70%**. Do not combine both metrics into "95% application security" because their objectives and denominators differ.

### 13.5. Release Gate and Accountability

- When **real secrets or internal data are confirmed publicly exposed**, alert the owner and escalate per incident response; never republish leaked data in reports.
- When release policy forbids public sensitive management endpoints, enforce gates using config reviews and integration evidence.
- Cases barred from testing or lacking sufficient evidence require an owner and remediation plan, never PASS.
- Never bulk-disable rules just to turn pipelines green.
- Record **tool version, effective profile, gateway config, principal, host, method, revision, test case, status, and limitations**.
- Distinguish a scan job exiting cleanly from **coverage and security conclusions**.

## 14. Lab Exercise: Auditing a Staging API Configuration

**Context:** The DevSecOps team is authorized to test a staging app using two test accounts: `MEMBER_A` and `MONITOR_TEST`; `ANON` uses an HTTP client without cookies or tokens. Only GET/HEAD/OPTIONS on the approved host; probing writable management endpoints, shutdown, dumps, or real data is forbidden. The service owner provides the route contract:

~~~text
GET /public/catalog: public
GET /api/reports/{id}: owner or shared users only
POST /api/reports: requires login and create permission check
GET /actuator/health: minimal public
GET /actuator/metrics: MONITOR_TEST
GET /actuator/env: ops only; do not test live contents
~~~

### Task A — Interpret the Response Table

| Request | Principal | Observed Response |
|---|---|---|
| GET / | ANON | 200 text/html containing reverse proxy Welcome page |
| HEAD /public/catalog | ANON | 200 with Content-Type and Content-Length; empty body |
| OPTIONS /api/reports | ANON | 204, Allow: GET, POST, OPTIONS |
| GET /api/reports/RPT-A | ANON | 302 to /login, final response 200 HTML |
| GET /actuator/health | ANON | 200 JSON `{"status":"UP"}` |
| GET /actuator/metrics | ANON | 403 from ingress |
| GET /actuator/info | ANON | 200 published build metadata |

Classify each row as **PASS**, **NEEDS_REVIEW**, or **INCONCLUSIVE** based on policy and available data. Explain why OPTIONS 204 is not proof that ANON can POST, and why 200 from login does not mean report access succeeded.

### Task B — Build a Method Matrix

Write at least six cases by method/path/role: GET/HEAD catalog, OPTIONS reports, GET reports with ANON and `MEMBER_A`, POST reports in an integration sandbox, and an unauthorized method **checked solely via contract/config** due to side effects. Specify which cases can run directly and which cannot.

### Task C — Classify Diagnostic Endpoints

Suppose operations supplies the list: health, info, metrics, env, mappings, heapdump, loggers, shutdown. Group them into:

1. **Minimally public** if policy requires.
2. **Requires information protection** and monitoring/ops accounts.
3. **Capable of side effects or highly sensitive data**, verifying access strictly via config/mocks in test environments.

Explain why **heapdump** should not be downloaded merely to capture proof that it is "open".

### Task D — Review Spring Security Configuration

~~~java
@Bean
SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll());
    return http.build();
}
~~~

What needs review when GET and POST share `/api/**`? Why is this configuration insufficient to prove BFLA/BOLA absence, and why can't you just hide the POST button in the frontend to fix it?

### Task E — Evaluate SAST Findings on Management Endpoints

Semgrep discovers a `permitAll` method in the repo and a broad management exposure setting in the dev profile. Name **at least four pieces of evidence** to verify before concluding sensitive endpoints are public in production. State when a finding is a review item versus confirmed evidence for a security incident.

### Task F — Calculate Coverage

A test cycle has 24 cases:

| Status | Count |
|---|---:|
| PASS | 13 |
| FAIL | 3 |
| BLOCKED_SCOPE | 5 |
| NOT_RUN | 3 |
| Total | 24 |

Calculate the ratio of cases with evaluable evidence. Why can't the five scope-blocked cases be converted to PASS even if ZAP reported "0 alerts"?

### Suggested Answers

1. **A:** Welcome page is NEEDS_REVIEW regarding deployment/actual content; HEAD catalog can PASS if contract matches; OPTIONS 204 reflects only method negotiation/CORS, not POST authorization; GET reports redirecting to login returned no private data on the tested path; minimal health can PASS; 403 on metrics from ingress shows public path blocking yet requires policy/backend context verification; public info needs field review.
2. **B:** Lightweight GET/HEAD/OPTIONS within scope can execute. Resource-creating POST runs only in an integration sandbox. Side-effecting or forbidden methods rely on config/contract review and are logged as BLOCKED_SCOPE if untested.
3. **C:** Minimal health may be public per policy; info/metrics/mappings/env require content and account-scope checks; heapdump/threaddump, writable loggers, and shutdown are sensitive or impactful and must not be fetched/altered in routine scans.
4. **D:** `authenticated` enforces login only, not functional or object-level authorization. Inspect services, security chains, methods, and policies; the UI is never a trust boundary.
5. **E:** Check active profile, environment overrides, management port/exposure, gateway/network rules, security chain, runtime roles, and live response content. Legitimate public health `permitAll` is just a review item; verified leaked secrets or unauthorized admin actions are real issues.
6. **F:** Evaluable cases = 13 + 3 = **16/24 = 66.7%** (rounded). The eight BLOCKED/NOT_RUN cases do not prove security; reports must retain their true status.

**Passing criteria:** Distinguish route/method/authz from CORS, accurately identify default content and sensitive management endpoints, enforce plans avoiding dump downloads or side effects, and provide transparent test matrices and coverage metrics.

## 15. Pre-Completion Configuration Testing Checklist

### HTTP Methods

- [ ] Maintained an inventory of host + route + method + principal + action.
- [ ] Distinguished safe, idempotent, and side-effecting requests.
- [ ] Verified GET/HEAD/OPTIONS accurately against the contract.
- [ ] Did not treat Allow or Access-Control-Allow-Methods as business authorization.
- [ ] Reviewed method override, gateway, router, and security chains.
- [ ] Sent write/delete methods only on authorized fixtures with rollback.
- [ ] Did not auto-retry POST/PATCH/DELETE after ambiguous timeouts.

### Default Content

- [ ] Checked Welcome pages, error templates, and default info within scope.
- [ ] Separated 200 SPA/login HTML from real API responses.
- [ ] Reviewed build/version metadata, directory listings, and API docs per policy.
- [ ] Verified error responses do not leak stack traces, secrets, or excessive internal hostnames/paths.
- [ ] Did not download or store backups/configs/dumps holding real data as evidence.
- [ ] Classified alerts by actually disclosed data, not merely product names.

### Diagnostic Endpoints

- [ ] Distinguished enabled, exposed, network-reachable, and authorized.
- [ ] Verified public health returns only minimal permitted details.
- [ ] Reviewed metrics, info, mappings, env, configprops, and loggers by sensitivity.
- [ ] Applied dedicated restriction policies for dump/shutdown/config-write endpoints.
- [ ] Reconciled management port/base path/network/security chains with deployment.
- [ ] Avoided invoking destructive endpoints or triggering dumps on live services.
- [ ] Separated `MONITOR_TEST`/`OPS_TEST` accounts from business ADMIN where policy requires.

### Tools and Reporting

- [ ] Scoped ZAP/context strictly to authorized origins/paths with rate/concurrency limits.
- [ ] Inspected redirect chains, Content-Type, bodies, and response origins on anomalies.
- [ ] Used Semgrep/CodeQL to narrow scope, backed by fixtures and limitation reviews.
- [ ] Reconciled source/configs, active profiles, gateways, and runtime revisions.
- [ ] Stored evidence with Authorization, Cookies, secrets, and private data redacted.
- [ ] Reported PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN alongside owners and coverage metrics.
- [ ] Never equated tool exit code 0 or zero alerts with verified security.

## Summary

**Inspecting HTTP methods, default content, and diagnostic endpoints** forms three complementary pillars of application configuration assessment. HTTP methods must be evaluated by **route, actor, action, and authorization**, rather than relying solely on OPTIONS or Allow. Default and error pages must be judged by **what information they actually expose** rather than merely 200 status codes. Diagnostic endpoints require distinguishing **existence, enablement, exposure, network reachability, and authorization**; minimal public health may be valid, whereas config details, dumps, and operational write capabilities demand proportional protection.

In **DEVSECOPS_SAST_DAST**, Semgrep/CodeQL investigate source/configs and execution paths; OWASP ZAP and HTTP clients verify live responses in authorized environments. Reliable testing requires a **method contract, public/private policy, synthetic data, test accounts, impact limits, re-verified evidence, and transparent coverage reporting**. Unauthorized or insufficiently observed cases must retain BLOCKED/INCONCLUSIVE status—never turning "0 alerts" into a blanket claim that the application is secure.
