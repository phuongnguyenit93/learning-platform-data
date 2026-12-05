# Limiting Data Stored in CSP Reports and Security Logs

## Objectives, Scope, and Practical Scenario

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** service, Spring Security provides HTTP and browser defenses via **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**. These layers emit crucial observational signals: CSP violations, CSRF denials, authentication/authorization denials, `RequestRejectedException`s, CORS errors, and cookie issues. Yet if full request/response logging is turned on and raw CSP reports are stored verbatim, the observability system itself can leak **tokens, session cookies, personal data, internal URLs, and business payloads**.

Hypothetical scenario: an SPA at **https://app.example.com** uses cookies to call an API at **https://api.example.com**. Operations tests a new CSP policy via **Content-Security-Policy-Report-Only** and receives report POSTs. Meanwhile, the Spring Security app writes audits on CSRF denials and the gateway writes access logs. A path might contain an email address or password-reset code; an inline script snippet might embed per-session data; a debug log might contain **`JSESSIONID`, `Authorization`, and `X-CSRF-TOKEN`**. If all of this flows into APM/SIEM, the exposure spreads before security even starts investigating.

This lesson answers: **What minimal information must we keep to detect, classify, and fix security issues without storing unnecessary raw data?** Scope covers both **Servlet and Reactive/WebFlux**, frontend browsers, gateways/CDNs, CSP collectors, metrics, logs, traces, tests, retention, and incident response.

After completing this lesson, you will be able to:

1. Describe the data fields emitted by the **CSP Reporting API** and **`report-uri`**, including URLs, policies, referrers, and script samples.
2. Distinguish **data needed for security aggregation** from **sensitive data that should not be collected or persisted**.
3. Define an **allowlist schema** contract that normalizes URLs into route groups and classifies directives/sources without persisting raw reports.
4. Defend the report-ingestion endpoint against **report forgery, spam, JSON bombs, log injection, and high-sensitivity data**.
5. Apply a **narrow CSRF exemption** for a sessionless collector while preserving protection across browser APIs, Servlet, and WebFlux.
6. Design bounded logs/metrics/traces using **privacy by design**, cardinality limits, retention, access control, and scrubbing pipelines.
7. Write **`MockMvc`, `WebTestClient`, and browser E2E tests** proving both CSP/reporting functionality and telemetry privacy.
8. Diagnose collector outages, report volume spikes, false positives, and incidents where secrets leaked into monitoring systems.

## 1. Foundational Principle: Collect Less Before Having to Delete More

### 1.1. Data Minimization at Every Collection Point

A telemetry pipeline typically spans multiple layers, each capable of persisting data:

~~~mermaid
flowchart LR
    A["Browser: CSP violation"] --> B["CDN / WAF / Gateway"]
    B --> C["Spring or standalone CSP collector"]
    C --> D["Validate + classify + sanitize in memory"]
    D --> E["Aggregate counters / bounded events"]
    E --> F["Access-controlled metrics / logs / SIEM"]
    F --> G["Dashboards / alerts / incident response"]
~~~

**The critical stop point is before durable storage or third-party transmission.** Once raw JSON lands in reverse-proxy access logs, APM request-body capture, or a message broker, scrubbing at the dashboard is too late.

The pipeline should:

1. **Avoid collecting** unneeded fields: disable request/response body capture, `Cookie`/`Authorization` header logging, and CSP script samples by default.
2. **Bound early** body size, reports per batch, nesting depth, request rate, and processing time.
3. **Extract values only for in-memory classification**; never write raw payloads to logs, disk, queues, or traces.
4. **Normalize into bounded categories**: trusted policy revision, directive category, route group, source class, disposition, and outcome.
5. **Persist the minimum** under approved retention and access controls; audit backups, replicas, and APM vendors.
6. **Delete per lifecycle** and maintain an incident workflow if sensitive data is captured unintentionally.

Data minimization does not mean discarding useful signals. The goal is preserving visibility to prove CSP works, catch CSRF/CORS regressions, and pinpoint rejecting layers **without retaining user identities or secrets**.

### 1.2. Four Data Categories to Distinguish

| Category | Examples | Default Handling |
| --- | --- | --- |
| **Bounded, low-sensitivity** | Server-determined policy revision, allowlisted directives, environment, release | Safe to aggregate by policy |
| **Indirectly identifying** | Very rare routes, specific URLs, exact timestamps, combined browser/region | Reduce granularity; review retention and permissions |
| **Risk of PII/secrets** | Document URL, referrer, blocked URL, script sample, exception message | Never persist raw; classify transiently in memory only |
| **Credentials or top-secret data** | `JSESSIONID`, JWT, refresh token, CSRF/XSRF token, `Authorization`, password | Never log, never use as metric labels or event fields |

A **hash does not automatically make data safe**: hashing tokens, emails, or URLs can still yield stable tracking identifiers, can be brute-forced across small input spaces, and sidesteps whether collection was needed at all. Prefer **not collecting** over replacing verbatim values with hashes.

### 1.3. Goal of a CSP Monitoring Event

From a raw report:

~~~text
document URL = per-session page
blocked URL  = asset or inline source
sample       = script/style snippet, may contain user data
original CSP = long policy that may differ from current revision
~~~

Persist only the classified form:

~~~text
event=csp.violation
policy_revision=csp-v7
route_group=checkout
effective_directive=script-src-elem
source_class=approved-payment-provider
disposition=report
browser_family=chromium
count=1
~~~

**`policy_revision` here comes from a trusted config/rollout source**, rather than trusting an `original-policy` string submitted by an arbitrary client.

## 2. CSP Report-Only, Enforce, and Two Report Formats

### 2.1. Report-Only Does Not Block Resources; Enforce Actively Blocks

~~~http
Reporting-Endpoints: csp="https://app.example.com/__security/csp-report"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-to csp; report-uri /__security/csp-report
~~~

Candidate policy example: the browser analyzes violations without **blocking solely due to Report-Only**. When using **`Content-Security-Policy`** instead of Report-Only, enforced directives block non-compliant sources. An HTML document can carry both an **active Enforce policy** and a **Report-Only candidate**; neither cancels the other out.

**CSP must sit on the HTML document response being protected.** CSP emitted by a JSON API on another origin does not protect the frontend HTML. If a CDN serves the HTML, the frontend/CDN itself must emit the header.

### 2.2. report-to and report-uri Do Not Send Identical Formats

| Component | Legacy `report-uri` | Reporting API `report-to` |
| --- | --- | --- |
| Target specification | CSP directive `report-uri` | CSP directive `report-to` referencing endpoint name |
| Endpoint mapping | URI directly in directive | `Reporting-Endpoints` header, HTTPS endpoint URL |
| Typical body | JSON object with `csp-report` key | JSON array of reports with `type: csp-violation` and `body` |
| Typical `Content-Type` | `application/csp-report` | `application/reports+json` |
| Violation fields | `document-uri`, `blocked-uri`, `effective-directive`... | `documentURL`, `blockedURL`, `effectiveDirective`... |
| Disposition | `enforce` or `report` | `enforce` or `report` |
| Untrusted input | Yes | Yes |

**`report-uri` is deprecated** yet remains useful as a fallback for older browsers. Browsers supporting `report-to` may ignore `report-uri` in the same CSP policy; **do not expect both collectors to always receive every violation**. Actual support varies by browser/version and privacy settings — test on target browsers.

Never treat a CSP `<meta>` tag as equivalent to HTTP header reporting; **Report-Only and certain directives require HTTP response headers**.

### 2.3. Legacy report-uri Example

~~~http
POST /__security/csp-report HTTP/1.1
Host: app.example.com
Content-Type: application/csp-report

{
  "csp-report": {
    "document-uri": "https://app.example.com/checkout?flow=example",
    "blocked-uri": "https://thirdparty.example.net/asset.js",
    "effective-directive": "script-src-elem",
    "violated-directive": "script-src-elem",
    "disposition": "report",
    "original-policy": "default-src 'self'; script-src 'self'; report-uri /__security/csp-report",
    "source-file": "https://app.example.com/app.js",
    "line-number": 22,
    "status-code": 200
  }
}
~~~

Data above is **synthetic illustration**, not a production payload. URLs/paths/queries, original policy, and source-file should not be stored verbatim. Fields may be omitted or vary across browser versions.

### 2.4. Reporting API Example

~~~http
POST /__security/csp-report HTTP/1.1
Host: app.example.com
Content-Type: application/reports+json

[
  {
    "type": "csp-violation",
    "age": 45,
    "url": "https://app.example.com/checkout",
    "body": {
      "documentURL": "https://app.example.com/checkout",
      "effectiveDirective": "script-src-elem",
      "blockedURL": "inline",
      "disposition": "enforce",
      "sourceFile": "https://app.example.com/app.js",
      "lineNumber": 14,
      "sample": "/* synthetic example */",
      "originalPolicy": "default-src 'self'; script-src 'self'"
    }
  }
]
~~~

The Reporting API can batch **multiple reports in one POST** alongside extra metadata (e.g., `age`, `user_agent`), so the parser must **cap batch entries** rather than assuming one event per request.

### 2.5. Fields Carrying Sensitive-Data Risks

| Legacy / Reporting API Field | Risk |
| --- | --- |
| `document-uri` / `documentURL` | Queries carrying emails, reset codes, order IDs, personal paths |
| `blocked-uri` / `blockedURL` | Resource URLs, queries, internal endpoints, or `inline`/`eval` literals |
| `referrer` | Previous page URL containing identifiers and customer data |
| `source-file` / `sourceFile` | Code paths, queries, build/private CDN details |
| `script-sample` / `sample` | Leading snippet of inline script/style/handler potentially holding rendered user data |
| `original-policy` / `originalPolicy` | Trusted config requires governance, yet inside a report it is **untrusted input** |
| `user_agent` | Fingerprinting/tracking, high cardinality |
| `line`/`column` | Useful when debugging, yet combined with route/version/source context can be identifying |
| `age`, `status-code`, `disposition` | Usable after validation/range bounds; never trust blindly |

Browsers apply some **cross-origin blocked-URL truncation rules**, yet never rely on browser truncation as collector-side data protection. Payloads can be forged by arbitrary clients, and same-origin URLs can still contain private data.

## 3. Why Is report-sample a Sensitive-Data Decision?

### 3.1. report-sample Can Embed Code Content in Reports

CSP example:

~~~http
Content-Security-Policy-Report-Only: script-src 'self' 'report-sample'; report-uri /__security/csp-report
~~~

In supporting browsers, when an inline script or style violates CSP, the report can carry **a short sample** of the offending content. Even a short snippet can contain:

- JWT/token values or passwords mistakenly embedded into HTML.
- Emails, names, order numbers, customer names, or partial account details.
- Internal frontend configuration data or sensitive code fragments.
- Attacker-controlled payloads causing log injection if rendered unescaped.

**Default recommendation:** Do not enable **`report-sample`** without a data risk analysis and clear diagnostic need. Even if enabled, the collector **should not persist samples verbatim**. When debugging, use staging with synthetic data and protected source maps instead of production script snippets.

### 3.2. Data Limits Apply Beyond the Collector

A pipeline may keep samples out of its database yet still leak them via:

- Nginx/Ingress HTTP body logging.
- WAF request inspection logs or packet captures.
- Spring MVC/WebFlux request logging filters.
- APM automatic request-body capture.
- Unhandled exception logs when JSON parsing fails.
- Kafka dead-letter queues holding raw bodies.
- Distributed trace attributes/baggage.
- Object storage snapshots/backups and vendor exports.
- Frontend console/bug reports or publicly shared screenshots.

Build a **sink inventory** before rollout. A policy saying "the DB stores no PII" fails if raw bodies still land in APM or SIEM.

### 3.3. When You Need to Debug a Violation on a Specific Line

Instead of storing script samples, keep **directive, route group, frontend build revision, and source class**. Use private source maps or reproducible builds to pinpoint lines in a **test environment**. If deeper production capture is temporarily necessary for an incident, enforce an owner, strict permissions, expiry, minimal scope, access auditing, and deletion procedures.

## 4. Classifying Spring Security Logs Before Persisting

### 4.1. Events Typically Worth Retaining

| Control / Layer | Example Events | Minimal Useful Metadata |
| --- | --- | --- |
| **Servlet/Reactive CSRF** | Unsafe request missing/invalid token | Reason category, method class, route group, release, denied |
| **Authorization** | `AccessDeniedException` | `control=authorization`, bounded policy/role category, route group |
| **Authentication** | Login failed, session expired | Auth flow stage, outcome, client class, release |
| **Servlet HTTP firewall** | `RequestRejectedException` | `layer=spring-servlet-firewall`, reason category, method class |
| **WAF/gateway** | Edge rule rejected | WAF rule class, host group, route group, decision |
| **CORS** | Trusted preflight failed | `OPTIONS`, origin class/trusted flag, requested header class |
| **CSP** | Violation report | Disposition, effective directive, source class, frontend revision |
| **Session/cookie** | Cookie blocked/renewed | Cookie name category, policy outcome; zero cookie values |
| **HSTS/headers** | Public HTTPS policy drift | Header contract ID, expected revision, PASS/FAIL |

**Never equate HTTP 400/403 with confirmed CSRF or firewall rejections.** A WAF HTTP 403 does not prove `CsrfFilter` ran; keep events source-aware.

### 4.2. Content Never to Write in Logs

~~~text
Cookie: JSESSIONID=...
Authorization: Bearer ...
X-CSRF-TOKEN: ...
X-XSRF-TOKEN: ...
POST /login body password=...
GET /reset?token=...
CSP report sample="window.userSecret=..."
RequestRejectedException message with raw URI...
~~~

Often **`exception.getMessage()`** contains client-controlled raw request data, especially from HTTP firewalls. Never dump full stacks or headers simply because DEBUG logging is enabled. Disable **request/response body capture** in APM and logging middleware.

### 4.3. Suggested Audit Event

~~~json
{
  "event": "http.security.decision",
  "control": "csrf",
  "decision": "denied",
  "reason": "invalid_or_missing_actual",
  "httpMethod": "POST",
  "routeGroup": "orders",
  "statusClass": "4xx",
  "service": "protection-api",
  "release": "r42",
  "requestId": "req-8ae2"
}
~~~

This is a **project-defined schema**, not a built-in Spring Security format. `requestId` should be an independent sanitized ID in access-controlled logs; **never** use it as a metric label. Never store `username`, `userId`, or `sessionId` by default solely to know a request received 403.

## 5. Storage Contract: Raw Input Exists Only Transiently

### 5.1. Normalized Data Model

A minimized CSP event ready for storage or aggregation:

~~~json
{
  "eventType": "csp-violation",
  "policyRevision": "csp-v7",
  "frontendRevision": "web-r42",
  "routeGroup": "checkout",
  "directive": "script-src-elem",
  "sourceClass": "approved-payment-provider",
  "disposition": "report",
  "environment": "prod"
}
~~~

**`policyRevision`/`frontendRevision` must come from a trusted release source**, never from client-submitted `original-policy`, `documentURL`, or client-controlled fields. If multiple policies are rolling out and the revision cannot be confirmed, use **`unknown`**; never embed session IDs or secrets into reporting URLs for correlation.

For most operational needs, **aggregate counters by directive/source/route/revision** suffice. Storing individual report records is rarely necessary.

### 5.2. Keep-or-Drop Decision per Field

| Field in Report | Transient In-Memory Use | Final Stored Data |
| --- | --- | --- |
| `type` | Accept only `csp-violation` | Bounded event type |
| `effectiveDirective` | Identify directive | Enum or `other` |
| `disposition` | Separate `report`/`enforce` | `report`/`enforce`/`unknown` |
| `documentURL` | Parse route | `checkout`/`login`/`admin`/`other` |
| `blockedURL` | Classify source | `inline`/`eval`/`self`/`approved`/`external-other` |
| `originalPolicy` | Usually unneeded | Trusted policy revision from release |
| `sourceFile` and `line`/`column` | Unneeded for routine analytics | Drop; scoped debugging only |
| `sample`/`script-sample` | Unneeded | **Never persist** |
| `referrer` | Unneeded | **Never persist** |
| `user_agent` | Quick classification if needed | Bounded browser family or drop |
| `age`, `statusCode` | Validate if used | Drop or bounded status class |
| IP/`Cookie`/`Authorization` | Unneeded | **Never persist** |
| Report count | After batch limits | Aggregate counter |

**Hashing is not automatic anonymization.** Hashing URLs, emails, tokens, or session IDs creates long-lived tracking keys or allows dictionary guessing. Prefer dropping over hashing raw secrets.

### 5.3. Converting URLs into Route Groups

Never put raw URLs in metric labels:

~~~text
DO NOT:
route=https://app.example.com/users/84392/checkout?email=...

DO:
route_group=checkout
~~~

Workflow:

1. Cap URL length before parsing.
2. Parse the URI in memory; invalid input maps to `invalid`/`other`.
3. Accept only approved canonical HTTPS origins, matching ports, and zero userinfo.
4. Map paths via exact match or **slash-bounded** prefix to a fixed group.
5. Never store specific paths, queries, fragments, or unknown hosts.
6. Map out-of-scope sources to `other`; never fall back to raw values.
7. Never feed reports into CSP allowlists or authorization decisions.

Paths containing IDs can still be personal data even after stripping queries. **Raw paths do not belong in default audits.**

### 5.4. Bounded Directive/Source Categories

~~~text
directive:
  script-src | script-src-elem | script-src-attr
  style-src | style-src-elem | style-src-attr
  connect-src | img-src | font-src | frame-src
  frame-ancestors | worker-src | form-action | other

source_class:
  inline | eval | self | approved-static-cdn
  approved-payment-provider | browser-extension-unverified
  external-other | invalid
~~~

`approved-payment-provider` **only means the URL string matched a known host**; it does not prove the report came from a real browser. Never auto-add unknown sources to CSP when report volume spikes.

## 6. Collectors Must Bound Data Before Persisting

### 6.1. Ingestion Flow

A CSP collector can be hit by browsers, bots, or arbitrary clients. It is an **internet-facing telemetry endpoint**, not an identity-authenticated business API.

~~~mermaid
flowchart TD
    A["Browser or arbitrary client"] --> B["TLS edge: rate/body limits"]
    B --> C["Parser: content type, JSON size/depth"]
    C --> D{"Legacy object or Reporting API batch?"}
    D -->|Valid| E["Validate type + max batch entries"]
    D -->|Invalid| F["Reject/drop without echoing input"]
    E --> G["Reduce URL/directive/source into enums"]
    G --> H["Only reduced DTOs reach metrics/queue"]
    H --> I["Retention + access controls"]
~~~

### 6.2. Layered Limits

| Layer | Controls |
| --- | --- |
| Gateway/ingress | Max body size, request rate, and concurrent connections |
| Servlet/Reactive HTTP server | Header/line limits, timeouts, early rejection |
| JSON parser | Max bytes, nesting depth, and string length |
| Reporting batch | Max reports per POST |
| Schema | Only approved CSP formats and types |
| Normalizer | Enums / known hosts / route templates |
| Metrics | Cardinality budget and sampling/drop policies |
| Queue | Bounded capacity; zero raw payloads in dead-letter queues |
| Persistent storage | TTL, encryption, least privilege |
| Logging/APM | No request-body or secret capture |

**Do not check string length only inside the controller after the framework deserializes the body**: memory has already been allocated by then. Enforce limits at the edge/server **and** while reading the payload.

### 6.3. CSP Endpoint Is Not a Business Mutation

Example ingestion target:

~~~text
POST https://app.example.com/__security/csp-report
~~~

Never put session IDs, user IDs, emails, CSRF tokens, or policy secrets in reporting URLs. Browsers may attach cookies per cookie policy; the backend collector **must never depend on cookies or log `Cookie` headers**.

If the collector shares a Spring app with cookie-authenticated APIs, you may need a CSRF exemption for **that exact POST method and collector path**. Never exempt CSRF across `/api/**` or `/__security/**`. When feasible, host the collector on a separate service without session/business state.

### 6.4. Payloads Are Not Verified Evidence

`type`, `documentURL`, `originalPolicy`, `disposition`, `user_agent`, and even `Origin`/`Referer` can all be spoofed. Therefore:

- Treat reports as **low-trust telemetry**.
- Guard against rate abuse and metric poisoning; never treat report counts as attack counts.
- Never lock out users or auto-allowlist external scripts from a report.
- Cross-check browser E2E, CSP headers on the HTML origin, frontend errors, and business SLOs.
- Send synthetic canary reports in staging to verify ingestion; **0 reports does not mean the system is safe**.
- Never echo raw reports inside 400/413/429 responses.

## 7. Java Normalizer: Emit Only Enums, Retain Zero Raw Input

### 7.1. Reduced Event Type

~~~java
record ReducedCspReport(
    String routeGroup,
    String directive,
    String sourceClass,
    String disposition
) {}
~~~

**Zero `documentURL`, `blockedURL`, `originalPolicy`, `sample`, or `referrer` fields** exist in the DTO sent to metrics/storage.

### 7.2. Illustrative Normalizer for Jackson JsonNode

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;

final class CspReportNormalizer {
    static final int MAX_BATCH = 10;
    static final int MAX_URL_CHARS = 2048;

    List<ReducedCspReport> reduce(JsonNode root) {
        List<ReducedCspReport> events = new ArrayList<>();

        if (root.isObject() && root.path("csp-report").isObject()) {
            JsonNode b = root.path("csp-report");
            events.add(reduced(
                b.path("document-uri").asText(""),
                b.path("blocked-uri").asText(""),
                b.path("effective-directive").asText(
                    b.path("violated-directive").asText("")),
                b.path("disposition").asText("unknown")));
            return events;
        }

        if (!root.isArray() || root.size() > MAX_BATCH) {
            return List.of();
        }

        for (JsonNode r : root) {
            if (!"csp-violation".equals(
                    r.path("type").asText(""))) continue;
            JsonNode b = r.path("body");
            if (!b.isObject()) continue;

            events.add(reduced(
                b.path("documentURL").asText(""),
                b.path("blockedURL").asText(""),
                b.path("effectiveDirective").asText(""),
                b.path("disposition").asText("unknown")));
        }
        return events;
    }

    private ReducedCspReport reduced(
            String document, String blocked,
            String directive, String disposition) {

        return new ReducedCspReport(
            routeGroup(document), directiveClass(directive),
            sourceClass(blocked), dispositionClass(disposition));
    }

    private String directiveClass(String s) {
        return switch (s) {
            case "script-src", "script-src-elem", "script-src-attr",
                 "style-src", "style-src-elem", "style-src-attr",
                 "connect-src", "img-src", "font-src",
                 "frame-src", "frame-ancestors", "worker-src",
                 "form-action", "object-src", "base-uri" -> s;
            default -> "other";
        };
    }

    private String dispositionClass(String s) {
        return switch (s) {
            case "report", "enforce" -> s;
            default -> "unknown";
        };
    }

    private String routeGroup(String raw) {
        URI u = safeHttps(raw);
        if (u == null || !"app.example.com".equalsIgnoreCase(
                u.getHost())) return "external-or-invalid";

        String path = u.getRawPath();
        if (path == null) return "other";
        if (path.equals("/checkout") ||
                path.startsWith("/checkout/")) return "checkout";
        if (path.equals("/login") ||
                path.startsWith("/login/")) return "login";
        if (path.equals("/admin") ||
                path.startsWith("/admin/")) return "admin";
        return "other";
    }

    private String sourceClass(String raw) {
        if ("inline".equals(raw)) return "inline";
        if ("eval".equals(raw)) return "eval";
        if (raw != null && raw.startsWith("chrome-extension:")) {
            return "browser-extension-unverified";
        }
        URI u = safeHttps(raw);
        if (u == null) return "invalid";
        String host = u.getHost();
        if ("app.example.com".equalsIgnoreCase(host)) {
            return "self";
        }
        if ("static.example.com".equalsIgnoreCase(host)) {
            return "approved-static-cdn";
        }
        if ("pay.example.net".equalsIgnoreCase(host)) {
            return "approved-payment-provider";
        }
        return "external-other";
    }

    private URI safeHttps(String raw) {
        if (raw == null || raw.length() > MAX_URL_CHARS) {
            return null;
        }
        try {
            URI u = URI.create(raw);
            if (!"https".equalsIgnoreCase(u.getScheme())
                    || u.getRawUserInfo() != null
                    || u.getHost() == null
                    || (u.getPort() != -1 && u.getPort() != 443)) {
                return null;
            }
            return u;
        } catch (IllegalArgumentException ignored) {
            return null;
        }
    }
}
~~~

**This is an illustrative normalizer**, not a full CSP parser. Hostnames, categories, URL rules, and size constraints must be reviewed for your actual system. The JSON parser must also cap nesting depth, string length, and entry count. Enum values are derived from **untrusted strings**, not authenticated reports.

### 7.3. Fields Intentionally Excluded from Output

- `sample`/`script-sample`, `originalPolicy`, `referrer`.
- `sourceFile`, `line`/`column`, `user_agent`.
- `documentURL`, `blockedURL`, queries/fragments.
- IP, `Cookie`, `Authorization`, CSRF token, session ID.

When extra fields are required for a specific incident, use a **scoped, retention-bounded, approved collection workflow** rather than loosening the production-wide DTO.

## 8. Servlet: Byte-Bounded Collector Without Raw Body Logging

Examples use **Spring Boot 3.x, Spring Security 6.x, Java 17+**. Parsing uses Jackson; metrics use Micrometer. This is a **scoped architectural sample** and does not replace reverse-proxy limits, JSON stream constraints, anti-abuse monitoring, and retention policies.

### 8.1. Servlet Receiver Reading at Most a Fixed Byte Count

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class ServletCspReportController {

    private static final int MAX_BYTES = 16 * 1024;
    private final ObjectMapper mapper;
    private final MeterRegistry meters;
    private final CspReportNormalizer normalizer =
        new CspReportNormalizer();

    ServletCspReportController(
            ObjectMapper mapper, MeterRegistry meters) {
        this.mapper = mapper;
        this.meters = meters;
    }

    @PostMapping(
        path = "/__security/csp-report",
        consumes = {
            "application/csp-report",
            "application/reports+json"
        }
    )
    ResponseEntity<Void> accept(
            HttpServletRequest request) throws IOException {

        // Do not use @RequestBody String: memory may already be
        // allocated before the controller checks length.
        byte[] bytes = request.getInputStream()
            .readNBytes(MAX_BYTES + 1);

        if (bytes.length > MAX_BYTES) {
            return ResponseEntity.status(
                HttpStatus.PAYLOAD_TOO_LARGE).build();
        }

        JsonNode root;
        try {
            root = mapper.readTree(bytes);
        } catch (JsonProcessingException invalidJson) {
            // Do not log exception message or JSON.
            return ResponseEntity.badRequest().build();
        }

        if (root == null) {
            return ResponseEntity.badRequest().build();
        }

        List<ReducedCspReport> events =
            normalizer.reduce(root);

        for (ReducedCspReport event : events) {
            meters.counter(
                "csp_reports_ingested_total",
                "route_group", event.routeGroup(),
                "directive", event.directive(),
                "source_class", event.sourceClass(),
                "disposition", event.disposition()
            ).increment();
        }

        // Do not echo payload, token, URL, or report count.
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

**Understand the example's limits:**

- `readNBytes(MAX_BYTES + 1)` bounds bytes **read by the controller**, yet the server/proxy still needs request body limits and read timeouts against slowloris/slow clients.
- Jackson must configure **stream read constraints** for JSON depth, string length, and resource bounds; byte limits alone do not stop every parsing attack.
- The normalizer drops malformed reports and caps batch elements. You can increment a **generic drop counter** without logging raw data.
- Under high report volume, add quotas/batching. Even bounded label combinations can strain monitoring without rate limits.
- Never use an `ObjectMapper` or exception resolver configured to log raw bodies on invalid JSON.
- When returning 413 on oversized payloads, align **gateway/body limits and response semantics** without echoing payload details in error reasons.
- If reports arrive with a **content type outside `consumes`**, Spring returns 415; test against real target browser versions and contracts.
- Never store raw JSON in databases/queues for later re-classification; only `ReducedCspReport` leaves request handling.

### 8.2. Ultra-Narrow CSRF Exemption on Servlet

If the collector shares a Spring MVC app with session-cookie authentication, sample config:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain browserSecurity(HttpSecurity http)
        throws Exception {

    return http
        .cors(Customizer.withDefaults())
        .csrf(csrf -> csrf.ignoringRequestMatchers(request ->
            "POST".equals(request.getMethod())
                && "/__security/csp-report".equals(
                    request.getServletPath())))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.POST, "/__security/csp-report").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .build();
}
~~~

**Never use `csrf.disable()`**, and never exempt CSRF on `/api/**`. The exemption here covers **only the collector POST**, because browser reports do not carry the business app's CSRF header by contract. CSRF for login/logout/unsafe APIs must remain enforced.

With a Servlet context path or proxy rewrites, **`getServletPath()` may not match the public URL**. Integration tests must prove the exemption hits only the exact endpoint and cannot widen via matcher bugs. This snippet is part of a `SecurityFilterChain`; authentication providers, login/logout, CORS sources, and headers must be integrated per your real app.

### 8.3. Avoid Accidentally Creating Sessions for Every CSP Report

The collector must never call `getSession()` to log users or establish authentication. If other middleware auto-creates sessions for anonymous reports:

- Review session creation policies and security chains.
- Never use CSP reports as a trigger to issue `JSESSIONID`.
- Never infer authenticated browsers from `Cookie` headers on reports.
- Consider moving the collector to a separate subdomain/origin without business session cookies.
- Still test CORS/report delivery in real browsers; Reporting API requests differ from regular Fetch calls.

### 8.4. Interaction with HTTP Firewalls and Exception Logging

A report carrying a malformed path or header may be blocked by **`StrictHttpFirewall`** or the Servlet container before reaching the controller. Do not expect the collector's `ControllerAdvice` to catch all HTTP 400s. Never turn on `exception.getMessage()` logging for `RequestRejectedException` to hunt for "missing" reports; that risks logging untrusted URLs/headers.

**HTTP 400s from controller JSON parsing** and **firewall `RequestRejectedException`s** are distinct sources. Emit `control=firewall` only on confirmed events from the `HttpFirewall` path.

## 9. Reactive/WebFlux: Bounding Bodies Without Blocking the Event Loop

Reactive apps use **`ServerHttpSecurity`, `SecurityWebFilterChain`, `ServerWebExchange`**, an HTTP server (typically Reactor Netty), and **`WebSession`**. Never copy `HttpServletRequest` or Servlet `HttpFirewall` into WebFlux.

### 9.1. WebFlux Collector with Bounded DataBufferUtils.join

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import java.io.IOException;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
final class ReactiveCspReportController {

    private static final int MAX_BYTES = 16 * 1024;
    private final ObjectMapper mapper;
    private final MeterRegistry meters;
    private final CspReportNormalizer normalizer =
        new CspReportNormalizer();

    ReactiveCspReportController(
            ObjectMapper mapper, MeterRegistry meters) {
        this.mapper = mapper;
        this.meters = meters;
    }

    @PostMapping(
        path = "/__security/csp-report",
        consumes = {
            "application/csp-report",
            "application/reports+json"
        }
    )
    Mono<ResponseEntity<Void>> accept(
            ServerWebExchange exchange) {

        return DataBufferUtils.join(
                exchange.getRequest().getBody(), MAX_BYTES)
            .map(buffer -> {
                try {
                    byte[] bytes =
                        new byte[buffer.readableByteCount()];
                    buffer.read(bytes);

                    JsonNode root = mapper.readTree(bytes);
                    if (root == null) {
                        return ResponseEntity.badRequest()
                            .<Void>build();
                    }

                    for (ReducedCspReport event :
                            normalizer.reduce(root)) {
                        meters.counter(
                            "csp_reports_ingested_total",
                            "route_group", event.routeGroup(),
                            "directive", event.directive(),
                            "source_class", event.sourceClass(),
                            "disposition", event.disposition()
                        ).increment();
                    }

                    return ResponseEntity.noContent()
                        .<Void>build();
                } catch (IOException invalidJson) {
                    // Do not log buffer or raw exception message.
                    return ResponseEntity.badRequest()
                        .<Void>build();
                } finally {
                    DataBufferUtils.release(buffer);
                }
            })
            .switchIfEmpty(Mono.just(
                ResponseEntity.badRequest().<Void>build()))
            .onErrorResume(
                DataBufferLimitException.class,
                err -> Mono.just(ResponseEntity
                    .status(HttpStatus.PAYLOAD_TOO_LARGE)
                    .<Void>build()));
    }
}
~~~

**Why bound before parsing?** `DataBufferUtils.join` with **`maxByteCount`** prevents aggregating an unbounded request body into one joined buffer; exceeding the limit fails the pipeline. On the normal path, always **release `DataBuffer`**. Still configure body limits, timeouts, and rate limits at ingress/Netty/gateway, and enforce JSON depth/string constraints.

This snippet parses a small payload **on the event loop**; keep only lightweight CPU work there and never perform blocking DB, network, or filesystem IO. For complex queueing/aggregation, use a capacity-bounded async boundary passing only **reduced events**, never raw bodies.

### 9.2. Reactive CSRF Exemption Must Still Be Narrow

If the collector sits inside the Reactive browser app, use `ServerWebExchangeMatcher` to exclude **only the exact POST report endpoint** from the default CSRF matcher:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.util.matcher.AndServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.NegatedServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
SecurityWebFilterChain browserReactiveChain(
        ServerHttpSecurity http) {

    return http
        .csrf(csrf -> csrf.requireCsrfProtectionMatcher(
            new AndServerWebExchangeMatcher(
                CsrfWebFilter.DEFAULT_CSRF_MATCHER,
                new NegatedServerWebExchangeMatcher(
                    ServerWebExchangeMatchers.pathMatchers(
                        HttpMethod.POST,
                        "/__security/csp-report"
                    ))
            )))
        .authorizeExchange(auth -> auth
            .pathMatchers(
                HttpMethod.POST, "/__security/csp-report").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .build();
}
~~~

This targets **Spring Security 6.x Reactive** and must be verified with `WebTestClient` against your project's version/BOM. Never use Servlet `RequestMatcher` here. Keep CSRF protection active for every unsafe browser API not explicitly exempted.

**Verify in tests that tokenless `POST /__security/csp-report` is accepted while tokenless `POST /api/orders` is blocked.** If routing or proxy rewrites widen the matcher beyond intent, fix before deploying.

### 9.3. When the Collector Is a Standalone Service

A cleaner separation:

~~~text
app.example.com HTML  -> Reporting-Endpoints: collector.example.com
collector.example.com  -> no login session, no business API
api.example.com         -> Cookie/CSRF/CORS/authentication
~~~

Hosting the collector on a separate origin **does not automatically guarantee report delivery**: test Reporting API support, HTTPS, browser reporting restrictions, network permissions, and header syntax. The collector still ingests untrusted data and needs full body/rate/retention limits.

### 9.4. Where Servlet and Reactive Differ

| Responsibility | Servlet | Reactive |
| --- | --- | --- |
| HTTP request | `HttpServletRequest` | `ServerWebExchange` |
| Bounded body read | `InputStream` with max bytes | `DataBufferUtils.join(..., maxByteCount)` |
| Security DSL | `HttpSecurity` | `ServerHttpSecurity` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Exception matcher | Servlet `RequestMatcher` | `ServerWebExchangeMatcher` |
| Session | `HttpSession` | `WebSession` |
| Integration test | `MockMvc` | `WebTestClient` |
| HTTP parser | Servlet container | Reactor Netty/Reactive adapter |
| Stored data | Reduced event/metric | Same reduced schema, different pipeline |

**Same privacy contract, different implementation.** Never assume a system is safe simply because one stack's controller limits raw data.

## 10. Security Logs Beyond CSP: Keep Signals, Drop Credentials

### 10.1. Bounded control and reason Labels

A Spring Security audit schema might look like:

~~~json
{
  "event": "http.security.denial",
  "control": "csrf",
  "reason": "invalid_or_missing_actual",
  "decision": "denied",
  "methodClass": "UNSAFE",
  "routeGroup": "orders",
  "statusClass": "4xx",
  "release": "r42",
  "requestId": "req-3f1a"
}
~~~

`control` values should come from **`csrf`, `authentication`, `authorization`, `firewall`, `cors`, `edge-waf`, `other`**. Never label `csrf` merely from `status=403`: gateway WAFs, authorization, and HTTP firewalls can also emit 403. Likewise, Servlet firewall `RequestRejectedException`s often fire **before MVC**, leaving route templates unresolved; use static path groups or `unknown`.

### 10.2. What to Log on CSRF Denials

Retain:

- Normalized request method and route group.
- Confirmed reason from `CsrfFilter`/`CsrfWebFilter` when the handler actually catches the exception.
- Whether a CSRF header was present as a boolean **if needed**, never the token value.
- `release`/version, app/edge layer, outcome.
- Independent controlled correlation ID when needed for incident tracing.

Never retain expected tokens, actual tokens, raw/XOR representations, `JSESSIONID`, request bodies, queries, or raw exception messages. **`MissingCsrfTokenException` does not automatically prove the frontend omitted the header**; it reflects the expected-token path. Test categories on your exact version.

### 10.3. What to Log on HTTP Firewall Rejections

Retain **`layer=spring-servlet-firewall`**, method class, rejection category, and policy revision **only when `RequestRejectedHandler` actually handles `RequestRejectedException`**. Never log `exception.getMessage()`, `request.getRequestURI()`, or full headers by default; URLs can carry sensitive data and control characters causing log injection.

WebFlux does not use Servlet `StrictHttpFirewall`. An HTTP 400 from Netty/Reactive parsers must never automatically become a `spring-servlet-firewall` event; gateways/servers need separate source-aware telemetry.

### 10.4. CORS, HSTS, CSP, and Sessions

- **CORS:** Record trusted/untrusted origin **class**, requested header class, and preflight outcome; never store arbitrary `Origin` strings.
- **HSTS:** Record policy version and public HTTPS header check PASS/FAIL; no user identity needed.
- **CSP:** Directive, source class, route group, and policy version; zero script samples.
- **Cookie/session:** Record cookie attribute outcomes and `sessionPresent` boolean; zero `Cookie`/`Set-Cookie` values.
- **Authentication:** Record login success/failure category and flow stage; zero passwords/JWTs/refresh tokens.
- **Authorization:** Record denied policy group; zero raw principals/emails/subjects.
- **Rate limit/WAF:** Record rule group/status class; never dump raw request-targets.

These events normally suffice to catch post-deploy regressions and distinguish working defenses from integration failures.

## 11. Testing: Proving Raw Data Never Escapes the Boundary

A test returning HTTP 204 proves only that the endpoint accepted the request; **it does not prove URLs/tokens were stripped before entering logs, metrics, queues, and APM**. Your test suite needs both **privacy assertions** and **negative security tests**.

### 11.1. Unit Testing the Normalizer with Synthetic Sensitive Data

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;

class CspReportNormalizerTests {
    private final ObjectMapper mapper = new ObjectMapper();
    private final CspReportNormalizer normalizer =
        new CspReportNormalizer();

    @Test
    void rawUrlAndSampleAreNotRetained() throws Exception {
        String payload = """
            {
              "csp-report": {
                "document-uri":
                  "https://app.example.com/checkout/123?token=CANARY_SECRET",
                "blocked-uri":
                  "https://pay.example.net/js?v=CANARY_SECRET",
                "effective-directive": "script-src-elem",
                "disposition": "report",
                "script-sample": "CANARY_SECRET",
                "original-policy": "not-trusted"
              }
            }
            """;

        JsonNode parsed = mapper.readTree(payload);
        List<ReducedCspReport> reduced =
            normalizer.reduce(parsed);

        assertEquals(1, reduced.size());
        assertEquals("checkout", reduced.get(0).routeGroup());
        assertEquals("script-src-elem",
            reduced.get(0).directive());
        assertEquals("approved-payment-provider",
            reduced.get(0).sourceClass());

        assertFalse(reduced.toString().contains(
            "CANARY_SECRET"));
    }
}
~~~

**`CANARY_SECRET` is a test-generated dummy string**, not a real JWT/CSRF token. This tests the **output DTO**, yet you must still inspect log capture, trace exporters, metrics, ingress access logs, and DLQs. An exception handler outside the reducer can still log raw input.

### 11.2. Testing Malformed Shapes, Batches, and Origins

| Input | Expected Behavior |
| --- | --- |
| Reporting API `type` other than `csp-violation` | Ignored, nothing persisted raw |
| Legacy missing valid `csp-report` object | Dropped per contract |
| JSON array exceeding `MAX_BATCH` | Rejected/dropped before iterating entries |
| `documentURL` with email/query/ID | Reduced strictly to bounded route group |
| `documentURL` with wrong host, HTTP, or userinfo | `external-or-invalid` |
| `blockedURL` is `inline` | `source_class=inline` |
| `blockedURL` from arbitrary unlisted host | `external-other` |
| `effectiveDirective` is arbitrary string | `directive=other` |
| `disposition` unknown or missing | `unknown` |
| `sample` contains canary secret | Never reaches metrics/logs |
| Oversized URL field, URI parse failure | Returns `invalid`/`other`, never logs exception message |
| Deeply nested JSON or oversized body | Parser/body limits reject |
| `Cookie`/`Authorization` on request | Never persisted into stored events |

Tests must **verify final sinks hold zero raw data**, not just assert an in-memory Java object was scrubbed.

### 11.3. MockMvc Test: Report Endpoint Works While Business CSRF Stays Active

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CspReportServletIntegrationTests {

    @Autowired MockMvc mvc;

    @Test
    void reportWithoutCsrfHeaderIsAccepted() throws Exception {
        mvc.perform(post("/__security/csp-report")
                .contentType("application/csp-report")
                .content("""
                    {"csp-report":{
                      "document-uri":"https://app.example.com/login",
                      "effective-directive":"script-src-elem",
                      "blocked-uri":"inline",
                      "disposition":"report"
                    }}
                    """))
            .andExpect(status().isNoContent());
    }

    @Test
    void unsafeBusinessPostStillRequiresCsrf()
            throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void oversizedReportDoesNotGetParsed()
            throws Exception {
        mvc.perform(post("/__security/csp-report")
                .contentType("application/csp-report")
                .content("x".repeat(17 * 1024)))
            .andExpect(status().isPayloadTooLarge());
    }
}
~~~

**Note:** These tests assume routes/security chains match section 8.2. With custom response policies or middleware, status codes may vary per contract; assert the exact approved outcomes. To confirm CSRF is intact, **assert the database does not change** when an unsafe business POST lacks a token.

Never enable MockMvc **`print()`** or HTTP trace dumps in CI on requests/responses carrying real tokens. Payloads above are synthetic.

### 11.4. WebTestClient for the Reactive Collector

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import org.springframework.http.MediaType;

// In a WebFlux integration test context:
webTestClient.post()
    .uri("/__security/csp-report")
    .contentType(MediaType.parseMediaType(
        "application/csp-report"))
    .bodyValue("""
        {"csp-report":{
          "document-uri":"https://app.example.com/login",
          "effective-directive":"script-src-elem",
          "blocked-uri":"inline",
          "disposition":"report"
        }}
        """)
    .exchange()
    .expectStatus().isNoContent();

webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(java.util.Map.of("sku", "P100"))
    .exchange()
    .expectStatus().isForbidden();
~~~

`WebTestClient` alone does not verify **Reactor Netty/gateway** body limits or real browser HTTP reporting delivery. Add tests for **exceeding `MAX_BYTES`**, invalid JSON, timeouts, **`DataBuffer` release**, and report payloads from target browsers.

### 11.5. Browser E2E for Reporting API and Fallback

In staging:

1. Serve an HTML document with **`Content-Security-Policy-Report-Only`** plus `report-to`/`report-uri` per contract.
2. Include an **un-nonced/un-hashed inline script** to intentionally trigger a violation without using real data.
3. Verify the browser still runs the script under Report-Only if no other Enforce baseline blocks it.
4. Verify the collector receives **`csp-violation`** via the browser-supported mechanism.
5. Test a separate **Enforce** policy: the unauthorized script is blocked and `disposition` is recorded when reported to the collector.
6. Confirm the collector stores only **reduced metrics**, zero raw document URLs/queries or script samples.
7. If a browser suppresses reports due to privacy settings/version/network, record **`report delivery unsupported/unknown`** rather than concluding zero violations occurred.
8. Verify CDN/gateway behavior on the real HTML origin, not only headers on JSON APIs.

**When both Enforce and Report-Only headers exist together**, verify which policy is enforcing. A report-only header never supersedes an existing Enforce baseline.

### 11.6. Synthetic Canary to Verify Both Data Redaction and Pipeline Health

Send a dummy report request in a **test environment** carrying strings like:

~~~text
test_canary=DO_NOT_PERSIST_006
documentURL=https://app.example.com/checkout/123?secret=DO_NOT_PERSIST_006
sample=DO_NOT_PERSIST_006
~~~

Then scan **metrics, app logs, traces, queues, DLQs, ingress/WAF logs, APM, and object backups** within authorized test boundaries:

- Collector accepts/bounds requests per contract.
- Reduced events carry only `route_group`/`directive`/`source_class`/`disposition`.
- Zero occurrences of the canary string exist in persisted data.
- No request IDs or metric labels are derived from the canary string.
- On exceptions, error responses never echo the body.
- Where retention/deletion applies, test actual time-to-delete.

Never use canaries to scan real production data or intentionally inject real credentials into logs.

## 12. Logs, Metrics, and Distributed Tracing: Enforce Allowlists at Every Sink

### 12.1. Low-Cardinality Metrics

The metric names below are **suggestions**, not built-in Spring Security metrics:

~~~text
csp_reports_ingested_total{
  environment="prod",
  policy_revision="csp-v7",
  route_group="checkout",
  directive="script-src-elem",
  source_class="approved-payment-provider",
  disposition="report"
}

csp_reports_dropped_total{
  environment="prod",
  reason="invalid_json",
  collector_revision="r42"
}

security_denials_total{
  environment="prod",
  control="csrf",
  reason="invalid_or_missing_actual",
  route_group="orders"
}
~~~

**`policy_revision` must come from trusted config/telemetry**, never from client-POSTed `originalPolicy`. Any new label must have a **strictly bounded value space**. Never create time series keyed by full URL, `Host`, referrer, IP, or User-Agent.

### 12.2. Audit Logs and Traces

An approved audit log entry:

~~~text
timestamp=...
event=http.security.denied
control=csrf
reason=invalid_or_missing_actual
route_group=orders
status=403
release=r42
request_id=req-8ae2
~~~

`request_id` correlates layers inside **access-controlled logs**, never as a metric label. It must be an independent ID, never derived from Cookies, tokens, or raw queries. If accepting client request IDs, enforce length/character limits against log injection; trusted gateways can generate their own IDs.

Never place raw reports into:

- Span attributes or span events in distributed tracing.
- OpenTelemetry baggage propagated across services.
- Error breadcrumbs carrying URLs/queries.
- HTTP client instrumentation auto-recording `Cookie`/`Authorization`.
- Serialized application events forwarded to third parties.
- Metric exemplars containing off-policy identifying details.

A trace showing status 403 **does not prove a CSRF denial**; classification must come from the right security handler. CORS, HTTP firewall, WAF, and authorization are distinct controls.

### 12.3. Bounding Logging When Enabling DEBUG or TRACE

DEBUG/TRACE modes in Spring Security, HTTP clients/servers, or gateways can log far more request properties than intended. In production:

1. Enable only with **narrow scope and approved expiry**.
2. Verify loggers/appenders do not write credentials, raw paths/queries, or report bodies.
3. Enforce redaction at the **log-emission source**, not only in dashboards.
4. Never enable wire dumps / network payload logging on the CSP report route.
5. Never let exception handlers print raw parser/URL errors containing raw inputs.
6. After investigation, turn off verbose logging and audit where logs were stored.

### 12.4. Dashboard Design Better Than a Raw Reports Table

| Dashboard | Needed Fields | Fields Not Needed |
| --- | --- | --- |
| CSP rollout | Policy version, disposition, directive, source class, route group | `documentURL`, script sample |
| Frontend regressions | Release, browser family, JS error rate, route group | Full User-Agent, `userId` |
| Security denials | Control, reason, status class, release | CSRF token, Cookie, JWT |
| Collector health | Received/drop rate, 400/413/415/429, latency | Raw POST body |
| Privacy guardrail | Canary leak test PASS/FAIL, redaction version | Leaked sensitive values |
| Drift | HTML CSP header revision by region/host group | User navigation history |

When report counts climb, cross-check **browser E2E and user flows**; an attacker can spam the collector with bogus reports. Never assume report volume equals blocked XSS attempts.

## 13. Retention, Access Control, and Deletion Procedures

### 13.1. Data Lifecycle by Category, Not One TTL for Everything

Example **reference matrix for organizational approval**, not universal legal advice:

| Data | Suggested Retention for Discussion | Owner |
| --- | --- | --- |
| Raw CSP request bodies | **Do not persist** | Collector/security engineering |
| Raw Cookies/JWTs/CSRF tokens | **Do not persist** | All services/observability |
| Detailed reduced CSP events | Short, e.g., max 7 days if truly needed | Security/observability |
| CSP aggregate counters | Per trend needs, e.g., 30–90 days | SRE/security |
| Scrubbed security denial logs | Per dedicated incident/SOC policy | Security operations |
| Synthetic canary results | Per release/QA policy, secret-free | QA/SRE |
| Approved incident evidence | Case-specific retention and legal obligations | Incident owner/legal/privacy |

**Retention periods above are illustrative.** Storage, deletion, backups, personal-data handling, and privacy safeguards must follow organizational policy and applicable law. Do not treat this table as legal advice.

### 13.2. Least-Privilege Access by Role

- **App/collector:** Write-only counters or reduced data, no read access to full security log stores.
- **SRE:** View ingestion health, rates, drops, latency, and policy drift.
- **Security:** View denial categories and canary/incident data per approved privileges.
- **Developers:** View aggregated data to fix CSP/frontend flows; no raw user trace access needed.
- **External APM/SIEM vendors:** Receive only scrubbed data under reviewed scope and retention.
- **Auditors/incident responders:** Justified, time-boxed access with full audit trails.

Enforce encryption at rest and in transit, key management, rotation, backups, and dashboard/export permission audits. **Encryption does not replace data minimization**: unnecessary data remains exposed if too many principals hold decryption access.

### 13.3. Deleting One Record Rarely Deletes Every Copy

If the collector previously wrote raw payloads to queues or APM, inventory all copies:

1. Application/database logs.
2. CDN/WAF/gateway access logs and request sampling.
3. Traces, metric exemplars, and error event attachments.
4. Message queues, retry/dead-letter topics.
5. Object storage exports and dashboards.
6. Snapshots, backups, and replicated regions.
7. Third-party monitoring vendors.
8. Local developer captures, HAR files, and support tickets.

Never declare data completely purged simply because a row was deleted from the primary database. Deletion/retention processes require verification and completion timelines per policy.

### 13.4. When Deeper Investigation Details Are Required

Never turn on system-wide raw logging. Establish an **exception workflow**:

- Verified purpose and incident classification.
- Owner, approver, and bounded route/system scope.
- Minimum data scope, avoiding credentials wherever possible.
- Time-limited access with reader audit logging.
- Storage limits, deletion procedure, and end timestamp.
- Test with synthetic data before capturing any production traffic.

Use only collection methods approved by organizational security and legal policies.

## 14. Operational Runbooks, Alerts, and Incident Response for Misstored Data

### 14.1. Runbook A — CSP Reports Spike After Frontend Deploy

**Symptoms:** CSP report metrics spike by route group or source class right after enabling Report-Only/Enforce.

1. Correlate the spike timestamp with **frontend build, CSP policy revision, CDN/gateway config**, and browser family.
2. Separate **`report` disposition** from `enforce`; a Report-Only policy may emit warnings without blocking scripts.
3. Inspect reduced directive category, route group, and source class; **never dump `originalPolicy`/`documentURL`/script samples**.
4. Compare against browser E2E, client JavaScript error rates, and login/checkout/profile flows.
5. Confirm whether blocked sources are reviewed dependencies; browser extensions and bot reports generate noise.
6. If legitimate flows are blocked by CSP Enforce, halt canary or roll back policy/artifact per procedure.
7. If reports come only from unknown sources, never blindly add wildcards/`unsafe-inline` to CSP.
8. Check whether collector availability or rate limiters are skewing telemetry.
9. After remediation, confirm the collector still persists zero raw input and canary reports still arrive.

**A CSP spike alone does not prove real XSS or an attack rate.** Reports are low-trust telemetry and can be forged.

### 14.2. Runbook B — Reports Are Zero Yet Browser Shows CSP Violations

**Symptoms:** DevTools logs CSP blocks/reports while collector metrics remain flat.

1. Verify the HTML document actually emits valid `Reporting-Endpoints`, `report-to`, and/or `report-uri`.
2. Distinguish CSP Enforce from Report-Only; check on the HTML origin, not just the JSON API.
3. Check browser versions, privacy settings, and Reporting API support.
4. Trigger a synthetic violation in staging against the HTTPS endpoint without real credentials.
5. Check 400/413/415/429 responses from the gateway/collector and drop counters.
6. Confirm the reporting endpoint resolves on the right hostname/path with valid TLS.
7. Check whether WAF/ingress or client networks block reporting requests.
8. Check whether the collector drops reports due to parser format mismatches or `MAX_BATCH` limits.
9. Conclude **`telemetry unavailable/insufficient evidence`** until verified rather than claiming zero violations.

### 14.3. Runbook C — Tokens, Cookies, or Personal Data Appear in SIEM/APM

**Symptoms:** A log query or alert spots strings resembling JWT/`JSESSIONID`, reset links, CSRF tokens, or emails inside CSP reports or HTTP debug logs.

1. **Halt or restrict the leaking capture source** and lock down access to affected sinks.
2. Never paste raw payloads into issues/chats/emails; reference scrubbed request IDs and data categories.
3. Classify whether the exposure involves credentials, standalone CSRF tokens, PII, or business secrets; assess context.
4. Map full blast radius: ingress/WAF, app logs, traces, queues, metrics, DLQs, backups, and vendor exports.
5. If session/refresh/JWT credentials leaked, execute **revocation/rotation** per incident policy; do not equate every standalone token leak with session hijacking.
6. Fix at the emission source using **allowlist schemas and disabling body/header capture**, not merely hiding fields in dashboards.
7. Coordinate with data owners/privacy/legal on retention, cleanup, and reporting obligations if applicable.
8. Re-run synthetic canaries across Servlet/Reactive/edge to verify capture has stopped.
9. Write a postmortem covering owners, policy revisions, sink coverage, and recurrence prevention.

**Never declare cleanup complete** while copies remain in object storage, backups, or external APM vendors outside your control.

### 14.4. Runbook D — CSP Collector Flooded or Hit by Malformed JSON

**Symptoms:** Rising CPU, growing latency/queue backlogs, bursts of oversized or malformed report POSTs.

1. Inspect rate/size/latency metrics and 2xx/4xx/413/415/429 status classes without logging raw requests.
2. Enforce reviewed gateway/body size limits and rate limits while shielding normal traffic from false positives.
3. Verify the parser bounds max bytes, nesting depth, string length, and batch entries.
4. Verify memory/GC and ensure the Reactive event loop neither blocks nor buffers unboundedly.
5. Confirm bounded queue capacity and zero raw bodies in DLQs/retries.
6. Use quota/drop counters instead of writing a warning log for every malformed report.
7. Never disable CSP Enforce simply because the collector is overloaded; CSP enforcement and reporting availability are separate concerns.
8. To shed load, prefer controlled **sampling/dropping of reporting telemetry** rather than weakening browser policies.
9. After recovery, test synthetic normal and oversized cases and check business SLOs.

### 14.5. Runbook E — Unexpected Prometheus/Metric Cardinality Surge

**Symptoms:** Time-series counts spike rapidly after adding `blocked-uri`, `path`, or `User-Agent` to labels.

1. Stop emitting dynamic labels in instrumentation; keep only approved finite labels.
2. Collapse full URLs into `source_class` and `route_group`.
3. Check whether Metrics/Observation filters capture raw exception messages.
4. Estimate impact on metric storage, dashboards, and retention.
5. Fix the schema and revert to the prior policy revision; do not try "hashing URLs" while still creating one series per URL.
6. Confirm security incident signals remain visible in aggregate counters without accidentally dropping all visibility.
7. Load-test with 1,000 distinct synthetic URLs: new series must **not grow linearly with URLs**.

### 14.6. Runbook F — CSP Reporting Exemption Accidentally Drops CSRF on Another API

**Symptoms:** After deploying the collector, tokenless business POSTs unexpectedly return 2xx or mutate state.

1. **Halt rollout/traffic** per severity and treat as a critical CSRF protection failure.
2. Inspect the CSRF exemption matcher on Servlet/Reactive: is it ignoring a broad path prefix?
3. Check whether gateway rewrites or context paths skew matcher evaluation.
4. Inspect multiple `SecurityFilterChain`/`ServerHttpSecurity` chains and chain ordering.
5. Run negative tests on tokenless `POST /api/orders` and verify zero state mutation.
6. Restore tight matchers scoped solely to the collector POST while keeping authorization intact for other APIs.
7. Re-run browser/login/logout, CORS preflight, and collector ingestion tests.
8. Add a permanent regression test and re-verify canary rollout before expanding.

**Disabling CSRF globally is never the solution for CSP reporting.** An anonymous telemetry collector does not alter the security boundary of browser business endpoints.

### 14.7. Runbook G — Discrepancies Across Servlet, Reactive, and Gateways After Migration

**Symptoms:** Given the same CSP report format, one service returns 204 while another returns 415/413 or logs raw bodies.

1. Identify whether each service runs **Servlet or WebFlux**, along with versions/binders/body readers.
2. Compare `Content-Type` support for `application/csp-report` and `application/reports+json`.
3. Compare max bytes, max batch, rate limits, error handling, and JSON depth constraints.
4. Confirm Servlet `InputStream` and Reactive `DataBuffer` both bound and release resources properly.
5. Compare logger/APM instrumentation per service; never copy Servlet filters into WebFlux.
6. Test identical synthetic inputs through edge → service A/B and verify final metric outputs.
7. Standardize the **reduced data schema**, even if parser implementations differ.
8. Canary migrations by region/release with a fallback/rollback that preserves CSP protection.

### 14.8. Runbook H — Missing Details Make Security Investigation Harder

Do not respond by leaving raw logs open indefinitely. Instead:

- Clarify the **investigative question**: which route is CSP-blocked, is token bootstrap failing, or did the WAF reject?
- Check **already-available fields**: directive, source class, release, route group, disposition, independent request ID.
- Reproduce using test accounts and synthetic inputs in staging.
- Need another field? Complete a **privacy review, data classification, new schema test, TTL, and access approval**.
- If production details are genuinely required, use an approved controlled incident-evidence workflow rather than altering system-wide defaults.

### 14.9. Decision Tree on Detecting a CSP/HTTP Security Anomaly

~~~mermaid
flowchart TD
    A["CSP report/security log anomaly"] --> B{"Has sensitive data been persisted?"}
    B -->|Yes| C["Contain source, access, and retention incident"]
    B -->|No| D{"Is reporting pipeline working?"}
    D -->|No| E["Check browser support, endpoint, size/rate limits"]
    D -->|Yes| F{"Is business flow impacted?"}
    F -->|Yes| G["Triage CSP/CORS/CSRF/JS, rollback if needed"]
    F -->|No| H["Classify reports + security review"]
    C --> I["Fix allowlist, scrub, canary retest"]
    E --> I
    G --> I
    H --> I
~~~

An incident can have multiple concurrent causes: bots spamming the collector while real frontends have payment scripts blocked by CSP Enforce. Gather **multi-layer evidence** before deciding.

## 15. Hands-On Exercises

**Exercise A — Map Sensitive Data:** Trace a CSP report from the browser through CDN/WAF, Spring collector, metrics, logs, tracing, queues, and dashboards. Mark every place raw fields could be persisted.

**Exercise B — Two CSP Formats:** Craft synthetic `report-uri` (`application/csp-report`) and Reporting API (`application/reports+json`) payloads. Write a parser reducing both to one bounded DTO without relying on `sample`/`referrer`.

**Exercise C — URL Classification:** Test URLs carrying emails/queries/IDs, external origins, malformed URLs, and oversized URLs. Prove only static route groups are stored.

**Exercise D — Prevent Cardinality Explosion:** Send 1,000 distinct synthetic blocked URLs into the normalizer. Confirm total metric label combinations remain bounded.

**Exercise E — `report-sample`:** Enable `report-sample` in staging with synthetic data and inspect the payload. Explain why samples must not be persisted in production and how source maps replace them.

**Exercise F — Servlet Collector:** Implement a byte-bounded `InputStream` receiver, parse JSON with constraints, emit only reduced events, and log zero request bodies.

**Exercise G — Reactive Collector:** Use `DataBufferUtils.join` with `maxByteCount`, release buffers, avoid blocking IO, and test overflow and malformed JSON using `WebTestClient`.

**Exercise H — Narrow CSRF Exemption:** Test that tokenless collector POSTs succeed while tokenless cookie-auth business POSTs return 403 with zero side effects, across both Servlet and Reactive.

**Exercise I — APM Redaction:** Inject a dummy canary secret into `documentURL`, `sample`, a test `Cookie`, and an error payload in staging. Confirm APM/traces/logs/DLQs contain zero occurrences.

**Exercise J — Collector Abuse:** Send oversized batches, deeply nested JSON, and bursts of malformed requests. Prove rate/body limits shed load without impacting CSP Enforce.

**Exercise K — Reporting Support:** Test a modern browser and an older-support browser, comparing `report-to` and `report-uri`; never treat zero reports as proof of zero bugs.

**Exercise L — Retention:** Build a data inventory and test deleting a synthetic item across databases, queues, metrics, object exports, backups, and APM vendors per policy.

**Exercise M — Incident Tabletop:** Suppose after a release the CSP reporter begins logging `JSESSIONID` and PII-bearing `script-sample`s. Order containment, access restriction, rotation where needed, deletion, and verification tests.

**Exercise N — Rollout Gate:** Design a CI/CD gate combining a browser CSP fixture, collector availability, canary redaction tests, and negative CSRF tests, blocking rollout whenever a critical gate fails.

## 16. Deployment Checklist and Principles to Remember

### 16.1. Checklist Before Marking PASS

| Item | PASS Criteria |
| --- | --- |
| **Scope** | Know which HTML origin emits CSP and where reports are received |
| **Policy** | Report-Only/Enforce attached properly, no unintended duplicate Enforce |
| **Report mechanisms** | `report-to`/`Reporting-Endpoints` and `report-uri` fallback tested across browsers |
| **Data inventory** | Browser, edge, WAF, Spring, APM, queues, metrics, and backups inventoried |
| **Allowlist schema** | Retain only bounded `route_group`/`directive`/`source_class`/`disposition`/revision |
| **URL/privacy** | `documentURL`/`blockedURL`/`referrer`/queries/raw paths never persisted |
| **Sample** | `script-sample` never persisted; `report-sample` restricted unless reviewed |
| **Credentials** | Zero Cookies, JWTs, refresh tokens, CSRF/XSRF tokens, or passwords in logs/traces |
| **Input limits** | Max bytes, JSON depth/string length, batch count, rate limits, and timeouts |
| **Collector output** | Never echoes payloads, stack traces, or raw exception messages |
| **Servlet** | Bounded reads, ultra-narrow `HttpSecurity` exception matcher |
| **Reactive** | Bounded `DataBuffer`s, proper release, exact `ServerHttpSecurity` matcher |
| **Business CSRF** | Tokenless business POSTs blocked with zero side effects |
| **CORS/cookies** | Trusted browser flows work, sessions never exposed |
| **Metrics** | Low-cardinality labels; zero URLs/IPs/request IDs as metric labels |
| **Tracing** | Zero request/response bodies, tokens, or raw reports in spans/baggage |
| **Logging** | Allowlisted before sink; DEBUG/TRACE strictly controlled |
| **Retention** | Approved TTLs and permissions; backups/vendor exports inventoried |
| **QA** | `MockMvc`/`WebTestClient`, browser fixture, and synthetic redaction canary PASS |
| **Monitoring** | Collector drop/ingest rates, data-leak tests, and frontend SLOs |
| **Incident** | Runbooks ready for contamination/DoS/CSRF-bypass with clear rollback owners |

### 16.2. Twelve Core Principles

1. **CSP reports are untrusted input**, not authenticated proof from browsers.
2. **Report-Only and Enforce are different**; reporting never replaces CSP enforcement.
3. **URLs, referrers, and script samples can carry secrets/PII**, even when browsers truncate cross-origin details.
4. **Collecting less up front** beats persisting raw data and only masking it in dashboards.
5. **Allowlist output fields and finite enums**; map unknown URLs/hosts to `other`, never raw fallbacks.
6. **Never default to hashing as a substitute for data minimization** on tokens, user IDs, or URLs.
7. **Bound bodies, JSON parsers, batches, and rates before persistence**, at both gateway/server and application layers.
8. **Collectors may need a narrow CSRF exemption**, while business POSTs remain protected by `CsrfFilter`/`CsrfWebFilter`.
9. **Servlet and Reactive have distinct body-reading pipelines**, yet enforce the same privacy contract.
10. **Security logs require source-aware classification**; never treat every 400/403 as firewall/CSRF.
11. **Metrics, traces, APM, queues, and backups are data stores too**, not only databases.
12. **Retention, access controls, and incident response must be designed before rollout**, verified by synthetic canaries.

**Conclusion:** Limiting data in CSP reports and security logs is not stripping a few fields at the end of a pipeline. It is designing **browser policy → bounded ingestion → in-memory reduction → finite schema emission → access/retention control → continuous redaction testing**. Done right, operations teams maintain visibility into CSP violations, CSRF/CORS failures, HTTP firewall rejections, and session regressions without turning logs and metrics into vaults of user credentials and private data.

## Official References and Supplementary Material

- [MDN — Content Security Policy and Reporting](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only)
- [MDN — `report-uri` Directive and Payload/Field Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/report-uri)
- [MDN — `report-to` Directive and Reporting API Payload](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/report-to)
- [MDN — `Reporting-Endpoints` Header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Reporting-Endpoints)
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/)
- [Spring Security 6.5 — Servlet Security Headers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — Reactive Security Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — HTTP Firewall](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
