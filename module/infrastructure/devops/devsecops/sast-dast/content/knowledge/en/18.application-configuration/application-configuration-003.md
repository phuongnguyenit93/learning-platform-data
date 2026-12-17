# Detecting Exposed Debug Pages, Stack Traces, and Version Information

## 1. Why Can Diagnostic Information Become an Attack Surface?

When an API encounters an error, developers need to know which controller received the request, which statement failed, and where the exception occurred. In development environments, detailed error pages or stack traces help pinpoint root causes quickly. However, if those details appear in public responses, untrusted users can see **internal paths, package names, frameworks, libraries, queries, hostnames, configurations, or sensitive data**.

A debug page can also inadvertently expose operational capabilities: viewing environment variables, application configs, loggers, thread dumps, heap dumps, or restarting services. These endpoints are invaluable to operations teams when properly secured; if made public or over-permissive, they can become sources of data leakage and system control.

**Exposed version information** is another signal. `Server` or `X-Powered-By` headers, error banners, default pages, or build metadata can help identify products and versions. Disclosing a version does not automatically prove an exploitable vulnerability, yet it can help outsiders focus on known weaknesses. Real defense still lies in patching, reducing administrative surface, and withholding internal data from public output.

This lesson belongs to the **Application Configuration** chapter of module `DEVSECOPS_SAST_DAST`. It guides combining **SAST** (Semgrep, CodeQL) to scan source/config, **DAST** (OWASP ZAP) to observe live application responses, and integration testing to confirm real flaws. The goal is to detect debug pages, stack traces, and unnecessary fingerprinting; resolve false positives/false negatives; and integrate appropriate checks into CI/CD.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish debug mode, diagnostic endpoints, error pages, and version information.
2. Identify sensitive data inside stack traces, exception messages, HTTP headers, and build metadata.
3. Configure Spring Boot/Spring Security to return minimal public errors while retaining detailed diagnostics in internal logs.
4. Inventory and protect Spring Boot Actuator, DevTools, H2 console, and operational pages.
5. Inspect final responses through gateways/proxies rather than looking solely at source configuration.
6. Use ZAP, Semgrep, and CodeQL in their proper roles; classify findings and coverage gaps.
7. Design evidence-backed regression tests and CI/CD quality gates.

## 2. Distinguishing Concepts Commonly Lumped Together as "Debug"

| Concept | Meaning | Example | Risk if Exposed Externally |
| --- | --- | --- | --- |
| **Debug mode** | Configuration increasing diagnostic output or behavior for development/troubleshooting | Framework debug logging enabled, dev server | Overly verbose logs, dev features, or misconfigurations |
| **Debug page / error page** | HTML page showing errors and internal details | Whitelabel error page, debug toolbar | Stack traces, paths, versions, request data |
| **Stack trace** | Call chain leading to an exception | Package, class, method, line number | Exposes code structure and failure location, sometimes sensitive data |
| **Diagnostic/management endpoint** | API enabling runtime inspection or control | `/actuator/env`, `/actuator/loggers` | Leaks secrets, configs, topology, or alters service behavior |
| **Version fingerprinting** | Indicators identifying technology/version | `Server`, `X-Powered-By`, banners | Aids targeted searches for version-specific weaknesses |
| **Application logs** | Diagnostic data stored server-side | Logback/Log4j, backend traces | Leaks data if logs lack protection; should not be sent to clients |

**Not every `debug=true` setting creates a web page displaying stack traces.** For example, in Spring Boot, the `debug` flag primarily increases certain diagnostic logs, including the auto-configuration conditions report; it does not automatically enable all Actuator endpoints or expose a public debug console. You must verify the **specific behavior of your framework, dependencies, and deployed config**.

Conversely, an application without debug mode enabled can still leak stack traces if an exception handler returns raw exceptions or error response configs include traces in the body.

## 3. Information Leakage Surface Map

Before scanning, list places that may return content or metadata:

| Surface | Examples to Check | Questions |
| --- | --- | --- |
| HTML error pages | `/error`, 404/500 pages, default templates | Are class names, stack traces, paths, or exception messages present? |
| API error responses | Validation, DB, or parser error JSON | Are `trace`, `exception`, internal `message`, or SQL fields present? |
| HTTP response headers | `Server`, `X-Powered-By`, `X-AspNet-Version` | Is unnecessary product/version info exposed? |
| Diagnostic endpoints | `/actuator/*`, `/debug`, `/metrics`, `/admin` | Are sensitive endpoints public or missing authz? |
| API docs/metadata | `/v3/api-docs`, `/swagger-ui`, `/openapi.json` | Should it be public? Does it expose internal routes or sensitive schemas? |
| Static assets | Source maps `*.map`, build comments, package banners | Do they expose source, build paths, or dependency versions? |
| Config files | `.env`, backups, `application*.yml`, config exports | Are they directly downloadable from the web root? |
| Runtime consoles | H2 console, remote debug, DevTools | Reachable from unauthorized networks or users? |
| Logging/traces | Error responses, log viewers, tracing UI | Are secrets or PII present; are log permissions tight? |
| Infrastructure | Proxy error pages, load balancers, container dashboards | Do error responses reveal internal hostnames, IPs, or versions? |

Do not brute-force arbitrary paths against out-of-scope systems. Start from route inventories, application configs, and authorized deployment docs; then test identified URLs in staging.

### 3.1. Classifying Leaked Data by Impact

- **Structural info:** packages, classes, methods, line numbers, frameworks, server software.
- **Deployment info:** filesystem paths, container names, internal hostnames, IPs, buckets, database/schema names.
- **Configuration info:** environment variables, feature flags, connection strings, internal endpoints.
- **Authentication secrets:** access tokens, refresh tokens, cookies, API keys, passwords, signing secrets.
- **Personal/business data:** emails, student IDs, submissions, grades, request or response payloads.
- **Operational info:** logs, thread dumps, heap dumps, health details, dependency graphs.

Not all categories carry equal severity. A header exposing a server name may be low-risk fingerprinting; an `/actuator/env` page returning passwords or cloud credentials is a secret leak with much higher impact.

## 4. Exposed Stack Traces and Exception Messages

### 4.1. What Does a Stack Trace Reveal?

Example of an **insecure** error response:

```text
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

java.lang.IllegalStateException: Cannot load submission
    at com.example.learning.SubmissionService.load(SubmissionService.java:87)
    at com.example.learning.SubmissionController.get(SubmissionController.java:42)
    at org.springframework.web.servlet.FrameworkServlet...
Caused by: org.postgresql.util.PSQLException:
    relation "student_submissions" does not exist
```

This illustrative response discloses:

- Class/package names and module layout.
- Framework and database access libraries.
- Table/schema names.
- Source line numbers and relationships between classes.
- Internal root causes that help infer architecture.

In some scenarios, exception messages also contain SQL, parameter values, file paths, service URLs, usernames, or tokens. Stack traces **do not always contain secrets**, yet should never be returned verbatim to clients because you cannot guarantee every exception message is sanitized.

### 4.2. Common Leakage Sources

| Source | Symptom in Application | What to Review |
| --- | --- | --- |
| Framework error renderer | Default error page displays exception | Error attribute config, templates, and status mapping |
| `server.error.include-stacktrace=always` | Trace appears in Spring Boot responses | Change to `never` for production environments |
| Custom exception handler | `return ex.getMessage()` or serializing exception | Return stable error codes, not internal details |
| Debug middleware/toolbar | Error page shows request headers, locals, SQL | Install/enable only in development environments |
| Reverse proxy | Proxy-generated 502/503 page reveals version/path | Configure edge error pages/headers |
| GraphQL/JSON-RPC | Error extensions include stack or debug metadata | Disable debug responses and review error formatters |
| Template engine | Render error shows template path/line | Public error templates must be minimal |
| Client-side framework | Public source maps or debug bundles | Verify build outputs and asset access controls |

### 4.3. Internal Debug Logs Still Require Protection

Withholding stack traces from clients **does not mean deleting all diagnostics**. Developers still need sufficient logs to investigate issues, provided logs:

- Are accessible only to personnel authorized by role.
- Do not record passwords, bearer tokens, cookies, API keys, or sensitive file contents.
- Mask/redact sensitive headers and fields.
- Enforce retention, access auditing, and integrity protection.
- Include a correlation/request ID linking public responses to internal logs.
- Do not write raw user input to logs without controlling newlines or log injection.

A public response might look like:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "code": "INTERNAL_ERROR",
  "message": "An error occurred while processing the request.",
  "requestId": "req-7f31a9"
}
```

Operators use `requestId` to query access-controlled logs. The ID should be generated/controlled by the server or tracing middleware; if accepting a client-supplied ID, validate its format and never trust it for authorization decisions.

## 5. Designing Secure Error Handling

### 5.1. Public Error Contract

An API should return a stable error structure sufficient for client handling without exposing implementation details:

| Field | Should Contain | Avoid Containing |
| --- | --- | --- |
| `code` | Stable error code such as `INVALID_REQUEST`, `NOT_FOUND`, `INTERNAL_ERROR` | Exception/class names or internal SQLSTATE unless needed |
| `message` | Brief, user-appropriate message | Stack traces, raw exception messages, filesystem paths |
| `requestId` | Server-managed trace ID | Session IDs, tokens, or IDs usable as credentials |
| `fieldErrors` | Standardized field names and validation errors | Sensitive raw user inputs |
| `timestamp` | Timestamp if required by contract | Internal metadata not useful to clients |

Not every error requires the identical schema. Keep contracts clear and consistent; for authentication/authorization errors, avoid messages that reveal resource or account existence when policy requires hiding it.

### 5.2. Distinguishing Client Errors from Server Errors

| HTTP Status | Typical Meaning | What Should the Response Do? |
| --- | --- | --- |
| `400 Bad Request` | Malformed request or schema mismatch | Return standardized validation error codes |
| `401 Unauthorized` | Missing or invalid credentials | Do not reveal token verification internals |
| `403 Forbidden` | Authenticated yet lacks permission | Do not expose internal policies or sensitive resource details |
| `404 Not Found` | Not found or intentionally hiding unauthorized resource | Do not reveal SQL or paths |
| `409 Conflict` | Business state conflict | Return needed public status, do not dump entities |
| `413 Content Too Large` | Request exceeds size limit | Omit detailed internal limit configs unless needed |
| `415 Unsupported Media Type` | Unsupported media type | Return allowed types per contract |
| `429 Too Many Requests` | Exceeded rate limit | May return `Retry-After` per policy |
| `500 Internal Server Error` | Unexpected server failure | Generic message + request ID |
| `502/503/504` | Upstream gateway/service error or timeout | Concise response; omit upstream stack/hostname |

Do not convert all errors to `200 OK` to "prevent information leaks". Clients and monitoring systems rely on accurate statuses. **Hide sensitive details**, rather than breaking HTTP semantics.

### 5.3. Spring `@RestControllerAdvice`: Log Internally, Respond Minimally

Illustrative example:

```java
@RestControllerAdvice
class ApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ApiError> badRequest(
            IllegalArgumentException ex,
            HttpServletRequest request) {
        String requestId = requestIdFromTrustedContext(request);
        // Do not return ex.getMessage() as it may contain user input.
        return ResponseEntity.badRequest().body(
            new ApiError("INVALID_REQUEST",
                         "Invalid request.",
                         requestId)
        );
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> unexpected(
            Exception ex,
            HttpServletRequest request) {
        String requestId = requestIdFromTrustedContext(request);
        // Stack trace stays strictly in access-controlled internal logs.
        log.error("Unhandled request failure requestId={}",
                  requestId, ex);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new ApiError(
                "INTERNAL_ERROR",
                "An error occurred while processing the request.",
                requestId
            ));
    }

    private String requestIdFromTrustedContext(
            HttpServletRequest request) {
        Object value = request.getAttribute("requestId");
        return value instanceof String id ? id : "unavailable";
    }
}

record ApiError(String code, String message, String requestId) {}
```

This is a structural example. `requestId` should be created by a trusted filter/tracing middleware; if absent, a new ID can be generated in the exception handler. Add specific handlers for known business exceptions, permission checks, and logging policies. **Never log raw bodies, cookies, tokens, or entire request objects** merely to troubleshoot exceptions.

A catch-all handler must not mask meaningful business errors or accidentally turn an authentication failure into a 500. Map known exceptions to their proper statuses; reserve generic messages for unexpected failures.

### 5.4. Never Serialize Exceptions Directly

Avoid patterns like:

```java
return ResponseEntity.internalServerError().body(ex);
```

```java
return Map.of(
    "exception", ex.getClass().getName(),
    "message", ex.getMessage(),
    "trace", ExceptionUtils.getStackTrace(ex)
);
```

Serializing an exception can expose classes, causes, stack traces, and library internals. Switch to a **well-defined error DTO** containing strictly public fields.

## 6. Configuring Spring Boot for Production

### 6.1. Error Attributes

In Spring Boot, common error configuration properties include:

```yaml
server:
  error:
    include-stacktrace: never
    include-message: never
    include-binding-errors: never
    include-exception: false
```

Meaning:

- `include-stacktrace: never`: omit stack traces from default error responses.
- `include-message: never`: omit exception messages from default responses.
- `include-binding-errors: never`: omit internal binding error details from default responses.
- `include-exception: false`: omit exception class names from default responses.

Verify exact property values and behavior against your **Spring Boot version**. These apply to default error handling; custom `@ControllerAdvice`, filters, gateways, or GraphQL libraries may generate different responses. Always test live responses.

`server.error.whitelabel.enabled=false` only disables the default Whitelabel page where applicable; it **does not automatically secure** all errors. When disabling the default page, supply a replacement error controller/template returning minimal content.

### 6.2. Dedicated Production Profile

Example `application-prod.yml`:

```yaml
server:
  error:
    include-stacktrace: never
    include-message: never
    include-binding-errors: never
    include-exception: false

logging:
  level:
    root: INFO
    org.springframework: INFO

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

This is an **illustrative starting point**, not a complete config for all services. Verify that the production profile is truly active, check whether environment variables/secret managers override it, and confirm the health endpoint does not reveal excessive info. If the app needs extra management endpoints, place them on a **dedicated management network/port or isolated authentication/authorization**, rather than exposing them broadly.

### 6.3. `debug=true` and Logging Levels

In Spring Boot, the `debug` property or `--debug` flag mainly turns on certain diagnostic logging, such as the conditions evaluation report. It **does not imply** that all error responses will include stack traces or that all Actuator endpoints become public.

Nevertheless, avoid leaving broad debug logging enabled in production without a concrete operational need:

- Audit `debug`, `trace`, and package/framework logging levels.
- Never log authorization headers, cookies, passwords, or uploaded payloads.
- Do not enable SQL bind-value logging if parameters hold sensitive data.
- When raising log verbosity during incident response, enforce scope, time limits, approvals, and automatic rollback.
- Verify access control, masking, and retention on log sinks, dashboards, and exports.

### 6.4. Profiles Are Not the Sole Security Boundary

Common mistakes:

- A dev profile is accidentally activated in a production container.
- `application-prod.yml` is overridden by environment variables or command-line flags.
- CI build artifacts include `spring-boot-devtools` or test configs.
- One cluster instance uses stale config while another updated.
- A gateway serves its own error page bypassing Spring configuration.

Verify **artifacts, runtime profiles, effective configuration, and final responses**. Never read a YAML file alone and assume the running app uses it unchanged.

## 7. Spring Boot Actuator and Diagnostic Endpoints

### 7.1. Actuator Is Useful, Yet Exposure Must Be Restricted

Spring Boot Actuator provides operational/observability endpoints such as health, info, metrics, env, configprops, loggers, mappings, beans, conditions, threaddump, or heapdump depending on version, dependencies, and config. **Not every endpoint is exposed over HTTP by default**; exposure settings govern which endpoints appear on the web.

A cautious starting point:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

If metrics are needed for monitoring systems, consider exposing them on a separate management interface or over a secured network/identity. Never set `include: "*"` merely for debugging convenience.

### 7.2. Sensitive Endpoints to Inventory

| Endpoint (if present in version/config) | Data or Capability | Required Protection |
| --- | --- | --- |
| `/actuator/env` | Environment/config properties; may contain secrets or sensitive values | Non-public; restrict endpoint and access permissions |
| `/actuator/configprops` | Bean-bound configuration properties | Restricted to authorized ops teams; mask sensitive values |
| `/actuator/heapdump` | Heap dump potentially holding tokens, passwords, user data | Never expose publicly; restrict access and storage |
| `/actuator/threaddump` | Threads, stacks, and runtime info | Management-only, restrict permissions and retention |
| `/actuator/loggers` | View/modify logging levels | Can alter runtime behavior; ops admins only |
| `/actuator/mappings` | Route/controller mappings | Non-public unless needed |
| `/actuator/beans` | Bean info and application wiring | Restricted to operators |
| `/actuator/conditions` | Auto-configuration conditions report | Can reveal structure and configuration |
| `/actuator/shutdown` | Can request app shutdown if supported/enabled | Never expose publicly; disabled by default |
| `/actuator/health` | Component health status | Keep response minimal; restrict details to authorized groups |
| `/actuator/info` | Build/git/custom metadata | Exclude secrets and unnecessary internal content |

Endpoint names, capabilities, and activation rules change by version/module. Check version-accurate docs, actual endpoint lists, and runtime configs; never extrapolate solely from a sample URL.

### 7.3. Health Endpoints and Readiness

Disabling every health check is unnecessary. Orchestrators and load balancers rely on liveness/readiness checks to operate. Distinguish:

- **Liveness:** is the process still running as defined by the application?
- **Readiness:** is the instance ready to receive traffic?
- **Health details:** which dependencies, DBs, queues, storage, or internal details are returned?

You can retain minimal endpoints for internal probes while **withholding dependency details, hostnames, or exceptions** from public callers. Set network policies, authentication, and `show-details` according to real needs.

### 7.4. Dedicated Management Ports/Networks

Some applications use `management.server.port` or a separate interface to isolate management traffic. This helps, yet **does not automatically secure endpoints** if the port remains internet-reachable or firewall/security group rules are misconfigured. Verify:

1. Is the management port/interface reachable strictly from authorized ops networks?
2. Does a security chain protect sensitive endpoints?
3. Which users/roles can view and modify settings?
4. Are accesses and logging level changes audited?
5. Could a reverse proxy accidentally forward management routes onto public hosts?

## 8. DevTools, H2 Console, and Development Utilities

### 8.1. Spring Boot DevTools

`spring-boot-devtools` supports fast restarts and development utilities. It is intended primarily for development; never bundle or enable remote development features in production unless there is a separately assessed, secured use case.

Verify:

- Does the build configuration exclude the dependency from production artifacts?
- Are remote restart/remote debug features or related secrets configured?
- Is live reload or debug integration listening on a public interface?
- Do profiles or container images embed dev dependencies and configs?

Do not mistake a dependency listed in build files for proof that remote endpoints are open. Check runtime dependencies, active configs, and listening ports.

### 8.2. H2 Console and Database Consoles

The H2 console or similar tools aid local development, yet if exposed publicly can offer direct database interaction. For production:

- Disable the console unless explicitly approved.
- Never bind the console to a public interface.
- Avoid weak passwords or default database credentials.
- If an admin tool is required, place it behind VPN/management networks with strong authentication and auditing.
- Exclude connection strings/credentials from error pages or metadata.

Example configuration when an app **does not need the H2 console**:

```yaml
spring:
  h2:
    console:
      enabled: false
```

Disabling a property only works if the app uses that auto-configuration and the profile is active; custom endpoints or other database consoles still require separate verification.

### 8.3. Debuggers and Remote Management

Remote debuggers, JMX, admin consoles, profilers, and log UIs can grant broad privileges. Check port bindings, firewalls, authentication, network policies, certificates, and auditing. **Never attempt connections or state changes against out-of-scope systems**; test only using owner-approved configs and test environments.

## 9. Version Information and Fingerprinting

### 9.1. Where Versions Can Leak

| Source | Example | How to Check |
| --- | --- | --- |
| HTTP headers | `Server: nginx/1.x`, `X-Powered-By: ...` | Inspect final edge and origin responses in staging |
| Default error pages | Server/framework names, banners | Send authorized invalid requests in scope |
| HTML source | Build comments, framework banners, generator tags | View source and inspect assets |
| Static bundles/source maps | `*.js.map`, package names and source paths | Check public artifacts and build config |
| API/version endpoints | `/version`, `/build-info`, `/actuator/info` | Verify contents and access permissions |
| Documentation | Swagger/OpenAPI UI, schemas, server metadata | Evaluate public need and internal details |
| TLS/certificates | Subject/SAN, chain, certificate metadata | Only one fingerprinting signal, not a version conclusion |
| Package metadata | Manifests, dependency locks, build info | Inspect artifacts and published info |

### 9.2. Is Version Disclosure Always a Vulnerability?

Not always:

- `Server: nginx` without a specific version may simply be generic info.
- A page displaying `Spring Boot 3.x` helps fingerprinting yet does not prove the runtime is exploitable.
- If the real version is end-of-life or carries applicable CVEs, that is a signal to verify against **actual artifacts, dependencies, and configurations**.
- Spoofing a fake version in headers does not patch vulnerabilities and can complicate operations/incident response.

Prioritize **patching and upgrading**, removing unused dependencies, restricting management endpoints, and trimming unnecessary banners. Hiding versions reduces reconnaissance signals, not a substitute for vulnerability management.

### 9.3. Reducing Unnecessary Headers/Banners

Reverse proxies or servers can be configured to strip or minimize headers disclosing product/version info when functionally unneeded. However:

- Headers generated by CDNs, load balancers, proxies, and applications can differ.
- Stripping a header in Spring fails if an upstream proxy re-adds it later.
- Some headers aid internal debugging/observability; strip them from public responses rather than deleting them everywhere.
- Never spoof versions to disguise unpatched software.

Inspect responses **from the client's perspective**, and check the origin separately when authorized to determine which layer adds each header.

### 9.4. Source Maps and Debug Bundles

JavaScript source maps aid production debugging, yet can also expose original source code, directory paths, module names, and comments. Client-side code is already downloadable and analyzable; source maps simply make that easier and may reveal unreleased details.

Product decisions:

- If public source maps are unnecessary, exclude them from public artifacts or upload them to access-controlled error-tracking systems.
- When uploading source maps to monitoring services, avoid unauthenticated public URLs.
- Never embed secrets in frontend bundles/source maps; anything sent to browsers is public.
- Match source maps strictly to the exact deployed build artifact.

## 10. Matrix-Based Testing for Errors and Debug Exposure

Do not check only a single `/error` page. Trigger **controlled error requests** in staging using synthetic data with zero side effects.

| ID | Scenario | Public Expectation | What to Verify |
| --- | --- | --- | --- |
| **ERR-01** | Call nonexistent route | Concise 404, no stack trace | HTML/JSON error renderer |
| **ERR-02** | Send invalid-schema JSON | 400 with standardized field errors | No internal class/validator leaks |
| **ERR-03** | Send unsupported Content-Type | 415 per contract | No parser stack leaks |
| **ERR-04** | Send syntactically valid yet missing ID | 404/contract response | No SQL/schema leaks |
| **ERR-05** | Access unauthorized resource | 403 or 404 per policy | Does not leak resource existence/owner |
| **ERR-06** | Business conflict error | 409 and stable business code | Does not dump entities or internal exceptions |
| **ERR-07** | Simulated upstream dependency error | Concise 502/503/500 | No upstream host/credential leaks |
| **ERR-08** | Unexpected exception in test harness | Generic 500 + request ID | Stack trace strictly in access-controlled logs |
| **ERR-09** | Exceed request size policy | 413 per contract | No temp paths or server config leaks |
| **ERR-10** | Upload/parser error in fixture | Standardized public error | No file paths or stack traces |
| **DBG-01** | Access known in-scope debug pages | 404/403 or absent | No public console |
| **DBG-02** | Inspect Actuator env/configprops | Blocked or management identity only | No secrets/config leaks |
| **DBG-03** | Inspect heapdump/threaddump/loggers | Non-public | No sensitive runtime data |
| **DBG-04** | Check H2 console/devtools if present | Disabled in production | No public dev UI |
| **VER-01** | Read response headers | No unnecessary versions/banners | Inspect edge and origin |
| **VER-02** | Check HTML errors/static bundles | No sensitive build metadata | Source maps/comments/bundles |
| **VER-03** | Check build/info endpoints | Only approved data or restricted | No unauthorized secrets/internal commits |

Specific paths must come from the system's inventory. Never probe out-of-scope admin endpoints; for sensitive endpoints, rely on config reviews and staging permission tests rather than disruptive requests.

### 10.1. What Should Safe Responses Be Checked For?

- Absent of `trace`, `stackTrace`, `exception`, `cause`, `sql`, `debug`, or internal metadata outside the contract.
- Absent of filesystem paths, internal hostnames, database/schema names, buckets, or container IDs.
- Absent of passwords, cookies, bearer tokens, API keys, or PII.
- Absent of HTML stack traces inside 404/500 responses or API JSON errors.
- Semantically accurate status codes—never turning errors into 200.
- Presence of a request/correlation ID for ops tracing without exposing secrets.
- Not publicly cached if the error response holds user- or session-specific data.

Do not simply grep every response for `Exception` and draw conclusions. An API might define a public `exceptionCode` field; evaluate the schema, values, and real impact.

## 11. Practical Testing with HTTP Clients

### 11.1. Inspecting Response Headers and Bodies

In an authorized staging environment:

```bash
curl -sS -D response-headers.txt \
  -o response-body.txt \
  https://staging.learning.example.test/nonexistent-route
```

This stores headers and body in two local files. Protect those files if responses contain sensitive data; never attach raw captures to public tickets. If a route requires login, use test accounts and team-approved credential mechanisms; **never save real tokens in shell history or reports**.

### 11.2. Triggering Controlled Errors

Example malformed JSON test request:

```http
POST /api/test-validation HTTP/1.1
Host: staging.learning.example.test
Content-Type: application/json

{"pageSize":"not-a-number"}
```

`/api/test-validation` is an **illustrative route**. In real systems, choose an authorized test endpoint or validation case; never send payloads that create transactions, lock accounts, or mutate data.

### 11.3. Checking Final Responses After Redirects

An initial response may be `302 Found`, while the final HTML page exposes a stack trace or banner. When checking redirects, record:

- URL/host at each step and final origin.
- Status of each response.
- Headers/body of the final document.
- Whether it lands on a login page, WAF block, or proxy error.
- Changes in origin and credential/cookie policies.

Never use `curl -I`/HEAD as sole evidence: servers can process HEAD differently from GET. For HTML pages, verify actual GET responses in an authorized environment.

## 12. DAST with OWASP ZAP

### 12.1. What Can ZAP Help Detect?

ZAP can:

- Collect responses from spiders, API imports, and authenticated contexts.
- Passively analyze error responses, headers, cookies, and leakage indicators.
- Flag responses containing stack traces or technology/version markers within matching rules.
- Preserve requests/responses as triage evidence.
- Run baseline scans on staging without launching full active attacks.

However, ZAP **does not automatically know** internal debug endpoints, active profiles, required Actuator permissions, or whether a published version remains supported. Cross-check configurations and version-specific docs.

### 12.2. Baseline/Passive vs. Active Scans

| Scan Type | Fit for This Topic | Limitations |
| --- | --- | --- |
| Passive scan | Headers, error responses, cookies, basic fingerprints | Analyzes only observed responses; does not induce all errors |
| Spider/AJAX spider | Discovering public routes and UI | Does not guarantee seeing management/authenticated routes |
| OpenAPI import | Discovering declared API operations | Misses undocumented endpoints |
| Authenticated scan | Accessing post-login pages per context | Misconfigured auth scripts may only scan login pages |
| Active scan | Testing additional runtime issues on permitted targets | Can cause load/side effects; unnecessary for finding all debug pages |

Never run active scans in production without explicit approval and an impact plan. For management endpoints, use **config review and staging permission tests**; never invoke shutdown, alter logging levels, or download heap dumps on live systems merely to prove an endpoint exists.

### 12.3. Triaging ZAP Alerts

| Alert / Observation | What to Verify | Initial Classification |
| --- | --- | --- |
| Response contains stack trace | Is it truly a public response? Is it a debug page? | Confirm if internal traces leak to unauthorized users |
| `Server` header contains product name | Specific version present? Forbidden by policy? Matching CVE? | Fingerprinting; evaluate actual impact |
| `X-Powered-By` header | Added by proxy or app? Needed? | Typically info minimization, not an exploit by itself |
| ZAP flags CSP/other headers | Directly related to debug/version? | Do not conflate unrelated topics |
| Zero alerts | Were authenticated routes and error responses scanned? | No alerts within executed coverage |
| Response returns `302` to login | What headers appear on the post-login target? | Does not prove sensitive pages are protected |

An alert can be a true positive for **information disclosure** without proving further exploitation. Conversely, a server name header may be low-risk fingerprinting rather than critical merely because it includes a version string.

## 13. SAST: Locating Code Paths That May Leak Exceptions or Debug Data

### 13.1. Patterns to Audit

| Code Indicator | Review Questions | Why Context Matters |
| --- | --- | --- |
| `ex.getMessage()` in responses | Could the message contain internal details or untrusted input? | May be a standardized business message |
| `printStackTrace()` | Are traces printed to uncontrolled console/logs? | May exist solely in test code; prod logging should be structured |
| Direct `Exception` serialization | Could DTOs expose cause/stack? | Trace serializer and live responses |
| `include-stacktrace=always` | Does it apply to production profiles? | Configs may be overridden |
| Debug routes/controllers | Are authn/authz and network limits enforced? | May be a protected internal route |
| Actuator exposure `*` | Which endpoints are exposed and which security chain guards them? | May use an isolated management interface |
| Writing version headers in responses | Is it truly needed and minimized? | Some headers come from proxies |
| Error handler returning `ex`/`cause` | Can clients serialize internal objects? | Inspect framework converters |

### 13.2. Semgrep: Review Rule for `getMessage()` in Responses

Example narrow rule to **locate code needing review**:

```yaml
rules:
  - id: java.exception-message-in-response-review
    languages: [java]
    severity: WARNING
    message: >-
      Review whether exception details are exposed to an HTTP client.
      Prefer a stable public error code and keep diagnostics in protected logs.
    metadata:
      category: security
      technology: [java, spring]
    pattern: |
      return ResponseEntity.$METHOD(..., $EX.getMessage(), ...);
```

This illustrative rule may miss overloads or alternative response types, and may trigger false positives when exception messages are sanitized and non-sensitive. Conversely, it misses exceptions serialized inside DTOs, maps, or helper functions. Before promoting it to a gate, check syntax against your Semgrep version, build positive/negative fixtures, and tune to your codebase.

An exploratory command after saving the rule in the repository:

```bash
semgrep scan --config rules/java-error-disclosure.yml \
  --json --output semgrep-error-review.json .
```

`rules/java-error-disclosure.yml` is an illustrative team-created path. Never treat every match as a confirmed vulnerability.

### 13.3. Semgrep: Finding Stack Trace Configurations

A review rule searching YAML/properties for risky configurations:

```yaml
rules:
  - id: spring-boot-stacktrace-always-review
    languages: [generic]
    severity: WARNING
    message: >-
      Review server.error.include-stacktrace=always and ensure
      this setting is not active for externally reachable production services.
    paths:
      include:
        - "**/*.yml"
        - "**/*.yaml"
        - "**/*.properties"
    pattern-regex: "(?i)server\\.error\\.include-stacktrace\\s*[:=]\\s*always"
```

This is a simple config-string check: it cannot detect values injected via environment variables, config servers, command-line args, or profile overrides, and it may trigger on test/dev files. Always verify **effective runtime config** and final responses.

### 13.4. CodeQL and Source-to-Sink Analysis

CodeQL can trace data from exceptions or requests to response writers/serializers if queries and framework models support it. You can inspect:

- Exception messages/stack traces flowing into response bodies or template renderers.
- Untrusted input flowing into HTML error pages.
- Debug/admin controllers returning environment/configuration details.
- APIs accepting requests that produce errors reflecting sensitive data.
- In-source configurations audited via built-in or custom queries.

However, CodeQL does not inherently know **which production profile is active**, which headers proxies add, or whether Actuator is firewalled. The database must capture the proper modules and builds, and query suites must align. Runtime configs, ZAP, and HTTP integration tests remain necessary.

### 13.5. Do Not Confuse SQL Injection with Information Disclosure

An SQL error can expose DB structure, yet:

- **SQL injection** is the ability to manipulate query structure unexpectedly.
- **Verbose SQL error disclosure** is internal database details returned to clients.

Both issues may coexist, yet require distinct findings and remediations. A safe prepared-statement query can still throw detailed SQL exceptions; a sanitized error response does not prove queries are immune to injection.

## 14. Distinguishing True Positives, False Positives, and Coverage Gaps

| Observation | Appropriate Initial Classification | Required Evidence |
| --- | --- | --- |
| Unauthorized user receives stack trace with filesystem path | **True positive** if public response verified | Sanitized request/response, route, role |
| ZAP flags `X-Powered-By`, yet header is absent in final response | **False positive or stale evidence** | Reproduce on exact build/host and inspect raw response |
| ZAP reports no Actuator, yet route lacked authenticated scan | **Coverage gap** | Context/auth config and route inventory |
| Semgrep flags `getMessage()`, yet message is a standardized code | Possible **rule false positive** | Code path and live response |
| Semgrep stays silent, yet handler serializes exception object | Possible **rule false negative** if rule aimed to cover that pattern | Rule tests and response |
| `Server` reveals proxy name with version hidden | **Fingerprinting** needing evaluation | Policy, actual version, exposure, matching CVEs |
| `/actuator/health` returns `UP` plus internal component names | **Information disclosure** if exceeding contract | Health details config and access permissions |
| Stack trace stays in protected logs, response returns generic code | Usually **correct behavior** | Check log ACLs/masking and response |
| Error page contains only request ID, no internal details | Usually **correct behavior** | Request ID traces internally without acting as a credential |

**False negative** should only apply to a rule/method expected to catch that bug class within executed scope. If ZAP could not reach an admin route, that is first a **not tested/coverage gap**, not proof that ZAP rules missed it.

### 14.1. Triage Workflow

1. Link the finding to the exact build/commit, environment, hostname, route, and timestamp.
2. Verify the final response reaching the client actually contains the flagged info.
3. Identify the layer generating the response: Spring, gateway, reverse proxy, CDN, or another service.
4. Classify exposed data: generic version, paths, configs, secrets, PII, or runtime control capabilities.
5. Inspect code/configs and effective runtime profiles; never infer solely from one config file.
6. Assess who can access it: public, authenticated user, low-privilege role, or management identity.
7. Verify impact and scope; redact sensitive data in evidence.
8. Conclude `confirmed`, `false_positive`, `needs_investigation`, `coverage_gap`, or `fixed_and_retested`.
9. Add regression tests and close findings only after retesting the fixed build.

### 14.2. Never Put Secrets in Evidence

If a response accidentally includes tokens/passwords, **never copy those values into tickets/chats/new logs**. Secure the original artifact per incident procedures, revoke/rotate credentials if needed, and create a redacted copy for analysis. Heapdump/config dump paths must be treated as sensitive artifacts because they may hold far more data than scanners display.

## 15. Automated Testing with Spring MockMvc

### 15.1. Verifying Error Responses Contain No Traces

Illustrative example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ErrorDisclosureTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    void unknownRouteDoesNotExposeStackTrace() throws Exception {
        mockMvc.perform(get("/route-that-does-not-exist"))
            .andExpect(status().isNotFound())
            .andExpect(content().string(
                not(containsString("at com.example."))
            ))
            .andExpect(content().string(
                not(containsString("java.lang."))
            ));
    }
}
```

This is a **smoke test example**, not comprehensive coverage. It assumes the app returns 404 with a readable body; if error pages follow another format, use appropriate JSONPath/HTML assertions. String searches do not catch every leak form; test the error schema and known sensitive fields.

### 15.2. Testing the API Error Contract

If the app defines `ApiError(code, message, requestId)`:

```java
@Test
void internalErrorReturnsSafePublicContract() throws Exception {
    mockMvc.perform(get("/api/test/trigger-controlled-error"))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
        .andExpect(jsonPath("$.requestId").isNotEmpty())
        .andExpect(jsonPath("$.trace").doesNotExist())
        .andExpect(jsonPath("$.exception").doesNotExist());
}
```

`/api/test/trigger-controlled-error` is a hypothetical test route that should exist only inside a test harness or under strict protection. Never add a public error-triggering endpoint to production for testing. To test controller advice, invoke a test fixture directly instead of adding routes.

### 15.3. Testing Headers and Management Exposure

Headers and health endpoints can be tested similarly:

```java
@Test
void sensitiveManagementEndpointsAreNotPublic() throws Exception {
    mockMvc.perform(get("/actuator/env"))
        .andExpect(status().isForbidden());
}
```

Expected status may be 404 or 403 depending on configuration and unexposed endpoints. If endpoints run on a **separate management port**, MockMvc on the application port does not prove the separate port is closed; verify deployment/network integration separately.

Do not insist on one specific status code if policy hides endpoints behind 404; the core criterion is **preventing unauthorized access and sensitive leaks**.

## 16. Integrating Checks into CI/CD

### 16.1. Layering Where Detection Works Best

| Stage | Checks | Objective |
| --- | --- | --- |
| **Pull request** | Semgrep/CodeQL scanning exception responses, debug configs, admin routes | Catch source patterns early |
| **Unit tests** | Error handlers, DTOs, status mappings, config parsing | Ensure safe response contracts |
| **Integration tests** | Spring Security, Actuator, management ports, production profile | Verify effective configuration in the app |
| **Staging DAST** | ZAP baseline/passive on authenticated routes and error scenarios | Observe live responses through proxies |
| **Deployment validation** | HTTP header/banner/error smoke tests on deployed build | Catch source-vs-runtime drift |
| **Scheduled** | Review endpoint inventory, dependency versions, source maps, management exposure | Catch configuration drift |
| **Post-remediation** | Reproduce finding and rerun regression tests | Prove root cause fix |

### 16.2. Separating Execution Health, Coverage, and Findings

| State | Meaning | CI Decision |
| --- | --- | --- |
| Scanner/tests completed, adequate route coverage, no policy-violating findings | Expected scope verified | Can pass within declared scope |
| Scanner completed yet failed to reach authenticated routes | Coverage incomplete | Never treat `0 alerts` as system-wide pass |
| ZAP/runner errored or was canceled | Unreliable results for unexecuted parts | Report tool error/canceled, handle per policy |
| Verified stack trace/secret in public response | Security finding | Gate by severity and release policy |
| Version header exposed with no clear impact | Fingerprinting/low-risk candidate | Triage per policy, avoid inflating |
| Error handler tests fail | Application regression | Block merge/deploy per quality gate |

### 16.3. Sample Report Metadata

```yaml
assessment_id: "APP-CONFIG-STAGING-EXAMPLE-003"
service: "learning-web-example"
environment: "staging"
build: "commit-under-test"
scope:
  routes:
    - "/login"
    - "/teacher/grades"
    - "/api/reports"
    - "/actuator/health"
  authenticated_roles:
    - "student-test"
    - "teacher-test"
execution:
  sast: "completed"
  dast: "completed"
  runtime_config_check: "completed"
coverage:
  public_error_responses: "verified"
  authenticated_error_responses: "verified"
  management_endpoints: "partial"
  proxy_generated_errors: "not_tested"
findings:
  confirmed: 0
  suspected: 1
  false_positive: 1
release_gate: "coverage_incomplete"
owner: "application-security-team"
follow_up: "verify management network and proxy error pages"
```

This data is **illustrative**. `management_endpoints: partial` cannot be declared complete simply because ZAP raised zero alerts. Real reports should include tool/ruleset versions, timestamps, profile configs, and accessible artifacts—never storing raw stack traces containing secrets in published reports.

### 16.4. Quality Gates Rely on More Than Alert Counts

A trustworthy gate answers:

1. **Right build?** SAST, DAST, and runtime configs must align on the same commit/artifact or explicitly note differences.
2. **Right routes?** Error pages, authenticated APIs, and management routes must be inventoried.
3. **Final response checked?** Proxies/CDNs can add or alter headers and error pages.
4. **Verified findings?** Distinguish stack traces/secrets from generic fingerprinting.
5. **Any gaps?** Auth failures, unreachable routes, tool errors, and skipped tests must be clearly visible.
6. **Any exceptions?** Owner, justification, expiration, and compensating controls require approval.

## 17. Case Study: Stack Trace Leaked via API but Not Homepage

### 17.1. Hypothetical Context

The homepage `/` returns minimal HTML with no errors. When `/api/submissions/{id}` receives an invalid ID, it returns JSON containing:

```json
{
  "error": "org.springframework.dao.InvalidDataAccessApiUsageException",
  "message": "could not execute query ...",
  "trace": "at com.example.learning.SubmissionRepository..."
}
```

ZAP passive scan only crawled the homepage and raised zero alerts. Developers initially assumed error pages were safely configured.

### 17.2. Scoped Analysis

| Observation | What Can Be Concluded | What Remains Unproven |
| --- | --- | --- |
| Homepage leaks no trace | Route `/` returns trace-free responses | Whether authenticated APIs leak |
| ZAP shows no alerts | Observed responses had no alerts | Whether API error paths were tested |
| API returns `trace` field | Indicator of information disclosure | Who can access it and real data exposure |
| Stack trace shows package/repository | Internal structure disclosed | Code execution exploitability |

### 17.3. Verification and Remediation

1. Use an authorized test account to call the API with an invalid fixture ID.
2. Confirm the final response actually includes `trace`, exception class, or SQL details.
3. Identify where the JSON originated: custom exception handler, framework converter, or gateway.
4. Fix the API error DTO to return only a generic error code and request ID.
5. Log stack traces server-side inside access-controlled, masked logging systems.
6. Add MockMvc regression tests for error responses across 400/404/500.
7. Run an authenticated ZAP scan or API tests on the target routes.
8. Verify other management/error routes do not share the bug and inspect deployment configs.

You do not need to exploit a stack trace to prove information disclosure. When public responses expose unnecessary internal details, it is a directly verifiable finding; impact depends on exposed content, reachability, and context.

## 18. Practice Exercises

### Scenario A: Stack Trace Configuration

```yaml
server:
  error:
    include-stacktrace: always
```

**Question:** Does this guarantee every response exposes stack traces?

**Guidance:** Not necessarily. You must check active profiles/runtime config, error renderer types, and custom handlers. However, `always` is risky for public applications and needs remediation/review.

### Scenario B: Debug Flag

```properties
debug=true
```

**Question:** Does this mean Actuator `/env` is public?

**Guidance:** No. Spring Boot's `debug` flag primarily governs diagnostic logging; Actuator exposure and network/security settings are configured separately. Still check log levels and exposed endpoints.

### Scenario C: Health Endpoint Only

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

**Question:** Is this enough to guarantee all management endpoints are secure?

**Guidance:** This is a cautious exposure config, yet you must verify runtime profiles, custom endpoints, management port/network rules, and live responses.

### Scenario D: ZAP Flags `Server` Header

**Question:** Should it immediately be rated Critical?

**Guidance:** No. Check whether a specific version is present, whether matching CVEs affect the software, whether the header is public, and actual impact. Prioritize patching; banner minimization is supplementary.

### Scenario E: SAST Misses `getMessage()`

**Question:** Can we conclude exceptions are never exposed?

**Guidance:** No. Code may serialize exception objects directly, use maps/helpers, or rely on framework error attributes. Verify live responses and rule/query coverage.

## 19. Pre-Handoff Checklist

- [ ] Built an inventory of HTML/API/error/management routes distinguishing public vs. authenticated.
- [ ] Error responses exclude stack traces, exception classes, SQL, filesystem paths, hostnames, and secrets.
- [ ] Error contract uses stable codes, user-safe messages, and secure request IDs.
- [ ] Detailed exceptions log only to internal systems with ACLs, masking, retention, and auditing.
- [ ] Never serialize `Exception`, `Throwable`, or debug objects directly over HTTP.
- [ ] Spring Boot `server.error.*` configured appropriately for production profiles.
- [ ] Production profile is confirmed active; environment/CLI/config server overrides do not re-enable exposure.
- [ ] Debug/trace logging is restricted; tokens, cookies, passwords, and sensitive bodies are never logged.
- [ ] Actuator exposure uses an allowlist; sensitive endpoints are non-public with security/network controls.
- [ ] Health/readiness returns minimal required info without leaking components/hostnames/credentials.
- [ ] DevTools, H2 console, remote debuggers, and admin consoles are not publicly enabled in production unless approved.
- [ ] Management ports/networks are independently secured; never rely on separate ports alone for safety.
- [ ] `Server`, `X-Powered-By`, banners, and build metadata reviewed; never spoof versions instead of patching.
- [ ] Source maps and debug bundles governed by policy and contain no secrets.
- [ ] Final responses verified across CDN/proxies, redirects, and infrastructure-generated error pages.
- [ ] ZAP achieves proper authenticated coverage; login/blocked routes are never counted as tested.
- [ ] Semgrep/CodeQL scanned the right modules; findings verified via source paths and live responses.
- [ ] MockMvc/integration tests cover validation errors, 404, 403, 500, and management exposure.
- [ ] False positives, rule-specific false negatives, coverage gaps, and risk acceptances clearly classified.
- [ ] CI/CD distinguishes incomplete scans/tool errors from security findings; never passes merely on `0 alerts`.
- [ ] Report includes build, environment, routes, owners, and sanitized evidence.

**Key takeaway:** Debug and diagnostic information help engineering teams run applications, yet must never become public data. Return a **minimal error contract** to clients, keep stack traces in protected logs, restrict Actuator/consoles, and trim unnecessary version banners. SAST locates code paths that might leak details; DAST/ZAP observes live responses; integration tests and config audits prove profiles, proxies, and management networks are truly protected. Combining these evidences enables CI/CD quality gates to catch real flaws without mistaking fingerprinting or coverage gaps for confirmed vulnerabilities.
