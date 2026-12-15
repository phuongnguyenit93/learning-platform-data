# API logging minimization

In the **APIs and messaging** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **API logging minimization** is the design, enforcement, and verification ensuring systems **generate, transmit, store, and share only the log information strictly needed** for operations, security, and accountability—instead of logging full requests, responses, headers, messages, or business entities. The focus is not merely “logging fewer lines,” but **minimizing exact fields, granularity, duration, recipients, and access rights** across the entire lifecycle.

A delivery API receives recipient names, addresses, phone numbers, delivery notes, and auth tokens. When errors occur, developers may want to log “the request body for debugging.” Yet a single command logging full JSON can send personal data and credentials into **container stdout, sidecars, API gateways, log collectors, observability SaaS, SIEMs, backups, support tickets, or dev environments**. Even if the log backend later samples only 1% or dashboards mask phone numbers, raw bytes have already crossed trust boundaries and landed in copies.

This lesson ties directly to the module scope: **classifying data from inventories and sensitivity labels, defining processing purposes and sharing scopes, masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle**. Policy, label, retention, and code examples serve as technical illustrations; they do not replace legal mandates, approved organizational retention schedules, cloud/SaaS configurations, or formal risk assessments.

> **Guiding principle:** **Do not generate unneeded raw logs → emit only approved fields → normalize/bound values before serialization → restrict recipients and access → enforce retention, deletion, and drift monitoring.** Sampling, hashing, pipeline redaction, and dashboard masking are merely supplementary layers—they **never legitimize collecting out-of-purpose data upfront**. Mandatory security audits required by policy need dedicated reliable pipelines and separate minimal schemas rather than random sampling like debug logs.

## 1. Learning objectives

After this lesson, learners can:

1. Explain API logging minimization goals across **gateways, reverse proxies, service meshes, applications, middleware, HTTP clients, brokers, consumers, and monitoring**.
2. Distinguish **application diagnostics, request access logs, performance traces, security audits, business records, metrics, and incident evidence**.
3. Classify high-risk fields: **`Authorization`/`Cookie` headers, credentials, OTPs, raw bodies, URL queries/paths, PII, payment data, free text, file attachments, JWT claims, tracing `baggage`, and AI prompts**.
4. Design **allowlist-driven log schemas** with field names/types, purposes, classifications, provenance, max lengths, cardinality, and TTLs.
5. Compare **omitting at source, projection, normalization, truncation, redaction, masking, tokenization, hashing, aggregation, sampling, rate limiting, and retention**.
6. Implement safe logging in **Java/Spring Boot/SLF4J** using DTOs/enums, MDC, servlet filters, exception handlers, and controlled audits.
7. Distinguish **raw URLs from route templates**, trace IDs from user IDs, and prevent log injection and high-cardinality explosions.
8. Identify risks from **WAFs/gateways, APM agents, OpenTelemetry instrumentation/collectors, request/response captures, client retries, Kafka/DLQs, debug modes, and vendor exporters**.
9. Design **metadata-only observability**, privacy-first error categories, metrics, and structured logs.
10. Apply **retention/deletion/holds, backups, vendor sharing, exports, support attachments, restores, and replay gates**.
11. Author **YAML policies, JSON log events, operational SQL queries, pseudocode, Mermaid diagrams, and automated tests with synthetic canaries**.
12. Evaluate **logging coverage, field-policy drift, raw payload leaks, high cardinality, audit completeness, incident response, and operational trade-offs**.

## 2. Why are API logs especially sensitive?

APIs sit where data crosses trust boundaries: client → gateway → application → downstream services → brokers → vendors. Logging frequently occurs **before** authentication or validation, when systems cannot yet trust bodies/headers or verify caller authorization.

| Log source | Intended contents | High-risk fields easily leaked |
|---|---|---|
| API gateway access logs | Route, status, latency | Full URLs, raw headers, IPs, query strings |
| WAF/security inspection | Rule ID, action, risk category | Matched request bodies and tokens |
| Application controllers | Operation outcomes | JSON request/response DTOs |
| Exception loggers | Error codes, dependency states | Raw exception messages/stacks holding SQL values |
| HTTP clients/retries | Target services, statuses, attempts | `Authorization` headers, partner credentials |
| Database/ORM loggers | Query categories, durations | SQL bind parameters, raw statements |
| APM/distributed traces | Span routes, latencies | Attributes, URL queries, `baggage`, prompts |
| Message producers/consumers | Event types, processing outcomes | Full event bodies/headers |
| Load balancers/service meshes | Methods, routes, codes | Full URLs, client certs/identifiers |
| AI tool/RAG telemetry | Operation categories, token counts | Raw prompts, retrieved documents, tool outputs |
| Support/incident reports | Case refs, symptoms, resolutions | Screenshots, `curl` commands, downloaded payloads |
| Test/CI logs | Test categories, assertion results | Production-like fixtures holding credentials |

### 2.1. One sensitive field can multiply rapidly

A phone number in one request can replicate into ingress logs, exception logs, trace spans, DLQ payloads, and alert emails. **Copy counts** surge even when each individual store uses short retention.

### 2.2. Logs often grant broader visibility than source databases

Operations staff or external monitoring vendors can read logs across many services, whereas source databases enforce row-level security. Logging raw data partially defeats source access boundaries.

### 2.3. Know which copies already crossed boundaries

Having a collector drop an event after receiving it does not stop the application from having emitted it, queues from spooling it to disk, or SaaS endpoints from ingesting it. Evaluate trust boundaries before and after every pipeline stage.

## 3. Distinguish signal types before applying policy

| Signal | Purpose | Completeness to evaluate | Must not become |
|---|---|---|---|
| **Diagnostic application log** | Debug availability/performance | Can be bounded/sampled per policy | Store of raw business entities |
| **HTTP access log** | Traffic volume, latency, errors | Method/route/status/counters suffice for many tasks | Full URLs and bodies |
| **Distributed trace** | Locate dependencies and bottlenecks | Sampled per observability design | Attributes carrying credentials/PII |
| **Metric** | SLIs/SLOs and capacity | Aggregate counters/histograms | Customer IDs inside labels |
| **Security audit** | Record required actor/action/decision | Mandatory events need coverage/integrity | Uncontrolled random sampling |
| **Business record** | Transaction evidence | Governed by record-family schedule | Arbitrarily dumped to loggers |
| **Incident evidence** | Investigate authorized incidents | Scoped with retention/holds | Full traces pasted into broad tickets |
| **Temporary debug capture** | Diagnose specific faults | Timebound with approved fields | Unlimited 100% raw capture |

### 3.1. Never equate debug logs with mandatory audits

Permission changes or Restricted data access may require complete structured audits under policy. **Log minimization** removes **excess data inside each audit event**, never dropping mandatory audit events themselves.

### 3.2. Security is not an excuse to keep raw data forever

Security audits still require purpose, data minimization, access control, retention, holds, and lawful/policy-aligned deletion—never assume anything tagged “for security” stays indefinitely.

### 3.3. When is sampling appropriate?

Diagnostic logs and traces may be sampled or rate-limited after field minimization. Never use probabilistic sampling to replace security audits or metrics/alerts requiring exact total counts.

## 4. Design questions before adding any log statement

Every logging point must answer:

1. Which operational or business question does this solve?
2. Which signal fits best: counter, histogram, structured event, trace, or audit?
3. Do we need the **operation category** or the **detailed request values**?
4. Which minimal fields answer the question? Will route templates/statuses/error codes suffice?
5. Could any field hold PII, secrets, proprietary data, or untrusted user text?
6. Who produces, reads, exports, and ships these logs across which systems/vendors?
7. What data subject, tenant, legal purpose, or recipient limits apply?
8. When does TTL/retention start? Do holds or exceptions apply?
9. Do duplicate logs already exist at gateways, meshes, or downstream services?
10. Can automated tests prove **forbidden fields never appear**?
11. If this signal drops, what fallback error detection or audit path exists?
12. During incident mode, which guardrails hold regardless of sampling rate?

### 4.1. Design from the question, not from the object

To measure API latency, log `duration_ms`, route template, and status category—never the `Order` object or phone numbers. To diagnose business rule rejections, log `error.category` and `contractVersion`—never raw input.

### 4.2. Minimize data on error paths too

“Log more on errors” is an instinct that leaks sensitive data: malformed payloads frequently hold secrets, broken JWTs, or uploaded files. Error paths need the exact same omission policies and dedicated tests.

## 5. Classifying request, response, and header fields

| Field/source | Risk | Recommended operational output |
|---|---|---|
| `Authorization` header | Bearer credentials | **Do not log**; log auth outcome/code only |
| `Cookie`/`Set-Cookie` | Sessions and personal data | Do not log; log session decision category if needed |
| API keys/client secrets | Service access | Do not log; opaque `credentialRef` in restricted vaults if needed |
| Raw JWTs/claims | Tokens and personal attributes | Do not log JWTs; log scoped verified `actorRef` |
| Raw passwords/OTPs | Auth secrets | Never log on success or failure |
| Full HTTP body | PII, free text, payments, documents | Do not log; payload size/schema category if needed |
| Response body | Raw business data | Do not log; result category/size |
| URL query | Emails, phones, searches, API keys | Route template and approved query-key category |
| Literal URL path | IDs, usernames, tokens | Route template, never raw path |
| Source IP | Often personal data | Coarsen or isolate in scoped security channels |
| User-Agent | Fingerprinting / untrusted text | Bounded client family/category |
| Host/`Referer`/`Origin` | May hold sensitive URLs | Origin category / allowlisted host |
| `X-Forwarded-*` | Untrusted spoofable values | Trusted proxy only; do not log raw |
| Multipart files | Documents, images, ID scans | Content type/size/category, never bytes |
| SQL queries + bind values | Personal data/secrets | Sanitized query name/error category |
| Exception messages | May echo raw inputs | Safe code/class/category, never raw text |
| Trace `baggage` | Propagates widely | Allowlisted non-sensitive metadata |
| Prompts/retrieval/tool outputs | Personal/proprietary context | Operation category, token counts, latency |
| Event keys/headers/bodies | Linkability / copies | Approved `eventType`/`schemaVersion`/partition category |
| Credential rotation events | Security-sensitive | Minimal metadata audit, never raw secrets |

### 5.1. Enforce field allowlists at every log site

Denylists naming `password`, `phone`, and `token` miss new fields and encodings. **Emit strictly approved fields** and reject unknown properties inside structured logging APIs.

### 5.2. “Indirectly identifying” data can still be sensitive

`orderRef`, IP, `tenantRef`, `traceId`, coarse geolocation, or route+time combinations can link back to individuals. Never assume “anonymous” merely because emails became opaque IDs.

### 5.3. Free text and uploads

`supportNote`, chat inputs, and exception strings can hide any kind of data. Running regex “strip phones” fails against documents, tokens, images, encoded secrets, Unicode, and arbitrary prose.

## 6. How data minimization differs from masking, sampling, and retention

| Technique | What it constrains | What it fails to prove |
|---|---|---|
| Omit raw logs at source | Stops excess fields before creation | That adjacent libraries aren't logging too |
| Projection/allowlists | Selects permitted fields only | That remaining fields lack linkability |
| Normalization/enums | Maps arbitrary inputs to finite categories | That categories carry zero inference risk |
| Truncation | Caps string lengths | That prefixes don't leak tokens/PII |
| Redaction | Replaces/strips raw values | That raw wasn't captured upstream |
| Masking | Obscures parts of values | That values are non-identifying |
| Tokenization | Swaps values for tokens | That joins/lookups cannot reverse them |
| Hashing | Computes digests | Resistance to brute-force/linkage |
| Sampling | Keeps a subset of events | That kept events may contain raw PII |
| Rate limiting | Caps volume/spikes | Representative samples or full audits |
| Aggregation | Keeps totals/counters | Safety against small-group inference |
| Retention | Shortens storage lifespan | Justification for initial overcollection |
| Deletion | Disposes expired records/copies | Disappearance of unmanaged copies |
| Access control | Restricts log viewers | Justification for storing excess raw logs |

### 6.1. “We sample only 1%” is not a privacy exemption

If every sampled log still holds an access token, each retained sample leaks secrets. Sampling trims volume—it **never lowers classification** and never validates out-of-purpose logging.

### 6.2. Processing order matters critically

Omitting fields at the producer before serialization is strongest. If apps ship raw logs to collectors that scrub them later, data already crossed process/network boundaries; if the collector belongs to an external vendor, third-party sharing already happened.

### 6.3. Assume redaction can fail

Sanitizers miss encodings, multipart boundaries, nested JSON, or logs written upstream of the sanitizer. Combine source omission, allowlists, contract tests, egress reviews, and canary monitors.

## 7. Minimal structured log schema

Useful structured events have **fixed fields and bounded values**, never free-form strings dumping request contents.

| Field | Type/values | Purpose | Notes |
|---|---|---|---|
| `timestamp` | ISO 8601 UTC | Timeline | Clock skew possible |
| `event_type` | Bounded enum | Signal category | Never built from user input |
| `service_name` | Controlled name | Identify producer | Never embed raw tenant names |
| `environment` | Approved enum | Operational partitioning | Never log secret configs |
| `route_template` | Template | HTTP aggregation | Never full URL/path |
| `method` | Known HTTP enum | Operation | Never arbitrary strings |
| `status_code` | Integer | Outcome | Never echo bodies |
| `duration_ms` | Nonnegative number | Latency | Follows measurement spec |
| `error_category` | Safe enum/null | Diagnostics | Never raw exceptions |
| `request_ref` | Random opaque ref | Correlation | Matching TTL and access controls |
| `trace_ref` | Controlled trace ID | Correlation | Not authorization |
| `policy_version` | Controlled ref | Explainability | Never raw policy bodies |
| `outcome` | Bounded enum | Success/Denied/Error | No business payload |
| `tenant_scope_category` | Optional bounded category | Aggregate monitoring | Not raw tenant IDs by default |

### 7.1. Identifying a request is not identifying a user

Random `request_ref` or `traceId` values support correlation without phones, emails, or `customerRef`. Yet wherever external tables map them to individuals, protect them accordingly.

### 7.2. Cardinality and log costs

A fixed `route_template` like `/orders/{orderRef}/status` generates far fewer distinct values than `/orders/12345/status`. Raw URLs explode cardinality, drive up costs, and build personal-data search indexes.

### 7.3. Extra fields require formal review

Developers must never add `responsePayload`, `userEmail`, or `internalCustomerId` just because “debugging is easier.” Govern additions via field registries tracking owners, classifications, purposes, and tests.

## 8. Illustrative safe JSON API access event

~~~json
{
  "timestamp": "2026-11-30T09:15:00Z",
  "event_type": "HTTP_REQUEST_COMPLETED",
  "service_name": "order-api",
  "environment": "production",
  "method": "GET",
  "route_template": "/v1/orders/{orderRef}/status",
  "status_code": 200,
  "duration_ms": 37,
  "outcome": "SUCCESS",
  "error_category": null,
  "request_ref": "req-opaque-7x8y",
  "trace_ref": "trace-random-reference",
  "policy_version": "LOG-CONTRACT-V3"
}
~~~

This event omits specific order numbers, raw URLs, bodies, emails, phone numbers, auth headers, and SQL. Production systems must choose proper correlation IDs and never assume every “opaque” string is public.

### 8.1. Avoid generic catch-all metadata bags

An `arbitraryAttributes` object bypasses allowlists. If extensions are supported, enforce schemas, owners, purposes, and bounds instead of serializing raw maps.

### 8.2. Keep semantic categories clear

Returning HTTP 200 for business errors distorts telemetry; define `event_type`/`outcome` per service contracts rather than blindly equating HTTP 200 with business success.

### 8.3. Error requests share the same strict schema

When `status_code=500`, still exclude raw exception messages. Emit approved `error_category` values like `DEPENDENCY_TIMEOUT`, `VALIDATION_REJECTED`, or `INTERNAL_ERROR`.

## 9. Data-flow map: where do API requests generate logs?

~~~mermaid
flowchart TD
    A["Client/mobile/partner"] --> B["CDN, WAF and API Gateway"]
    B --> C["Ingress/service mesh"]
    C --> D["Spring Boot controller"]
    D --> E["Business service / DB / HTTP client"]
    E --> F["Message producer / outbox"]
    F --> G["Broker + consumers + DLQ"]
    B -. "access/security events" .-> H["Telemetry pipelines"]
    C -. "proxy logs" .-> H
    D -. "structured application logs" .-> H
    E -. "APM and dependency spans" .-> H
    G -. "consumer outcome logs" .-> H
    H --> I["Collectors, queues, exporters"]
    I --> J["Controlled observability storage"]
    J --> K["Dashboards, alerts, exports and backups"]
    L["Classification + purpose + field allowlist"] --> B
    L --> D
    L --> G
    L --> I
    M["Independent required security audit"] --> N["Audit backend with integrity controls"]
~~~

### 9.1. Logging once in the app does not mean one copy

Gateways, sidecars, and SDKs capture overlapping request details. Inventory producers, processors, exporters, and recipients to avoid redundant copies.

### 9.2. Every hop crosses a trust boundary

App → in-process logger → stdout/file → node agent → regional collector → SaaS vendor → ticket spans multiple boundaries. Track whether raw data appears before or after sanitizers.

### 9.3. Separate audits still omit excessive payloads

Policy-mandated audits may log `actorRef`, action, `resourceRef`, and decision, yet need zero passwords, tokens, or full customer records. Maintain separate access, retention, and completeness controls for audit pipelines.

## 10. URLs and query strings: the most common access log leak

A URL like `/users/alice@example.invalid/orders?token=abc` embeds both identifiers and credentials. Many default access logs dump full request targets verbatim.

### 10.1. Log route templates, never raw URLs

Log `/users/{userRef}/orders`, method, and status code. For unmatched routes, log `UNMATCHED_ROUTE` or bounded categories—never fall back to `request.getRequestURI()`.

### 10.2. Query parameter names can leak too

In search endpoints with keys like `medicalCondition` or `privateFilter`, even parameter names disclose context. Where filter analytics are genuinely needed, map to approved categories without logging raw values.

### 10.3. URL fragments are not sent over standard HTTP requests

Never rely on fragments for security secrets, though browsers omit them from HTTP requests; client-side analytics and crash reporters still capture full browser URLs—audit client SDKs independently.

### 10.4. Redirects and `Referer`

`Referer` and `Location` headers carry session tokens, query strings, and confidential IDs. Never log full redirect targets; emit destination categories and approved hosts if needed.

### 10.5. Route cardinality

When frameworks do not expose matched route templates, assign stable operation IDs on controllers; avoid naive digit-stripping regexes that miss structured secrets in paths.

## 11. Request/response body capture: off by default

### 11.1. Bodies carry the highest risk

JSON documents hold contacts, payment info, free text, file metadata, and nested objects. Logging bodies pre-validation stores untrusted payloads with unpredictable keys.

### 11.2. Do not enable `ContentCachingRequestWrapper` just to dump raw data

In Spring MVC, body-caching wrappers serve specific needs; enabling them purely to print bodies in filters creates duplicate raw copies in memory and logs. Keep them off by default.

### 11.3. Multipart and binary payloads

Never log file contents, base64 PDFs/images, or attachments. For operational needs, log approved content-type categories, byte sizes, validation outcomes, and opaque `uploadRef`s.

### 11.4. Error response bodies

HTTP 4xx/5xx payloads often echo invalid inputs, validation errors, or raw exceptions. Enforce safe error contracts and log codes/categories without serializing full `ErrorResponse` payloads holding raw inputs.

### 11.5. Middleware ordering

Request loggers running before auth can log `Authorization` headers even when controllers and DTOs stay clean. Audit every auto-logger and framework setting, not only explicit `logger.info` calls.

## 12. Headers, cookies, JWTs, and trace `baggage`

### 12.1. `Authorization` and credentials

Never log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, client secrets, or raw JWTs. Even “logging just the first 8 chars” weakens short tokens or joins with other sources—avoid it by default.

### 12.2. IPs and forwarded headers

Client IPs can constitute personal data and are spoofable via `X-Forwarded-For` absent trusted proxies. Operational monitoring often needs only coarse locations or rate categories; security audits needing IPs require scoped approval and retention.

### 12.3. Trace context

`traceparent`/`tracestate` and `baggage` help distributed tracing, yet never serve as auth proofs or PII carriers. Never put emails, phones, addresses, or access tokens into `baggage`.

### 12.4. JWT claims

Verified subjects/audiences may belong in security audits, yet never log full decoded claim maps. Keep `actorRef` scoped in security audits rather than spraying it into every debug log.

### 12.5. Newly introduced headers

SDK or vendor upgrades can auto-capture unreviewed headers. Enforce deny-by-default allowlists plus schema diff tests rather than static short denylists.

## 13. Exception handling, validation, and error codes

### 13.1. Never log `exception.getMessage()` blindly

Exception strings often contain full SQL statements, bind values, malformed JSON, hostnames with embedded credentials, or raw inputs. Third-party exception text is also untrusted.

### 13.2. Safe error taxonomy

Define bounded categories: `INVALID_INPUT`, `AUTH_REQUIRED`, `ACCESS_DENIED`, `RATE_LIMITED`, `DEPENDENCY_TIMEOUT`, `UPSTREAM_UNAVAILABLE`, `CONFLICT`, `INTERNAL_ERROR`. Keep raw business values out of enums.

### 13.3. Control stack traces

Stack traces help debugging yet leak resource names, SQL, and payloads via messages and causes. Restrict stack capture by environment and access policy rather than dumping full throwables on every error.

### 13.4. Validation errors

Never log `"phone must match pattern; got +84..."` or rejected objects. Log allowlisted `fieldRef`, `validationCode`, `requestRef`, and status—never echo offending values into responses or logs.

### 13.5. Error events vs. audit events

Access denials in security audits may require `actorRef`, action, `targetResourceRef`, and `decisionRef`. Diagnostic dashboards need only `AUTHZ_DENIED` counts per route. Keep them separate instead of blending for convenience.

## 14. Java/Spring Boot and SLF4J: log categories, not objects

Developers frequently pass raw requests or entities into loggers. Later, adding a sensitive column to the data model silently leaks it into logs without touching any log line.

~~~java
// DO NOT DO THIS: rawRequest / rawResponse can contain PII.
log.info("request={}", rawRequest);
log.error("order={} response={}", orderId, rawResponse);
log.debug("headers={}", headers);
~~~

### 14.1. Replace with bounded enum events

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class SafeOrderLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SafeOrderLogger.class);

    public enum Operation {
        ORDER_STATUS_LOOKUP, DELIVERY_STATUS_UPDATE
    }

    public enum Outcome {
        SUCCESS, NOT_FOUND, DENIED, VALIDATION_ERROR, FAILED
    }

    public void record(
        Operation operation,
        Outcome outcome,
        long durationMs
    ) {
        log.info(
            "api_operation_completed operation={} outcome={} duration_ms={}",
            operation.name(),
            outcome.name(),
            Math.max(0, durationMs)
        );
    }
}
~~~

### 14.2. Parameterized logging is not sanitization

SLF4J placeholders defer string formatting when disabled, yet **never strip PII** if you pass raw objects. Pass strictly allowlisted values.

### 14.3. Never tie sensitivity classification to log levels

DEBUG never excuses holding secrets because it is usually off; ERROR never excuses dumping request bodies. Classification, purpose, and retention hold independent of severity.

### 14.4. Never dump full objects for incidents

Incidents sometimes require specifics, yet use controlled `caseRef`s, authorized queries, and scoped evidence stores rather than printing ORM entities to production stdout.

## 15. Spring Boot MVC: access log filter without reading raw requests

A servlet filter logging method, route template, status, and latency. Note this applies strictly to **Spring MVC Servlet**, not WebFlux. It reads zero bodies, headers, remote IPs, query strings, or raw URIs.

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

@Component
public final class MinimalApiAccessLogFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(MinimalApiAccessLogFilter.class);

    private static final Set<String> ALLOWED_ROUTES = Set.of(
        "/v1/orders/{orderRef}/status",
        "/v1/deliveries/{deliveryRef}"
    );

    private static final Set<String> ALLOWED_METHODS = Set.of(
        "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"
    );

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        long startedAt = System.nanoTime();
        String generatedRequestRef = UUID.randomUUID().toString();

        MDC.put("request_ref", generatedRequestRef);
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsed = Math.max(0L, System.nanoTime() - startedAt);
            long durationMs = elapsed / 1_000_000L;

            Object matched = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
            );

            String route = matched instanceof String pattern
                && ALLOWED_ROUTES.contains(pattern)
                ? pattern
                : "UNMATCHED_OR_UNAPPROVED_ROUTE";

            String rawMethod = request.getMethod();
            String method = ALLOWED_METHODS.contains(rawMethod)
                ? rawMethod
                : "OTHER_METHOD";

            log.info(
                "http_completed method={} route={} status_code={} duration_ms={}",
                method,
                route,
                response.getStatus(),
                durationMs
            );

            MDC.remove("request_ref");
        }
    }
}
~~~

### 15.1. Unmatched routes must never fall back to raw paths

404s, early security rejections, and filter failures lack `HandlerMapping` patterns. Emit `UNMATCHED`, never `request.getRequestURI()` containing IDs or tokens.

### 15.2. Status and duration may precede final async completion

In async Servlet flows or unresolved exceptions, `finally` may run before the final response commits. Hook lifecycle completion cleanly, ensure one log per request, and test async/error dispatches.

### 15.3. Clean up MDC

Thread-pool reuse leaks stale MDC across requests unless cleaned up. Remove only keys the filter manages; in Reactor/WebFlux, use framework-supported context propagation rather than thread-local MDC.

### 15.4. Client-supplied correlation IDs

Never log raw client request IDs/headers arbitrarily. If accepting upstream IDs, trust only authenticated proxies and validate format, length, and control characters. Random IDs are not credentials nor inherently anonymous when mapped.

### 15.5. Other loggers may still emit raw data

One clean filter covers one spot. Spring Security, embedded servers, access loggers, API gateways, WAFs, APM agents, and HTTP clients can independently log raw bodies and URLs.

## 16. Spring Boot: error handler with safe error codes

Exceptions carry raw SQL, inputs, or tokens inside `getMessage()` and stacks. Return safe codes/`correlationRef` and log bounded categories. Below illustrates unexpected errors—production needs full 4xx/5xx coverage.

~~~java
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

public record SafeProblem(String code, String correlationRef) {}

@RestControllerAdvice
public final class SafeApiExceptionAdvice {
    private static final Logger log =
        LoggerFactory.getLogger(SafeApiExceptionAdvice.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<SafeProblem> unexpected(Exception exception) {
        String errorRef = UUID.randomUUID().toString();

        // Never log exception.getMessage(), raw stack traces, or bodies.
        log.error(
            "api_failure category={} error_ref={}",
            "INTERNAL_ERROR",
            errorRef
        );

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new SafeProblem("INTERNAL_ERROR", errorRef));
    }
}
~~~

### 16.1. Preserve error semantics

Production needs dedicated handlers for auth, validation, not-found, and conflicts—avoid letting a catch-all turn every 4xx into 500 or suppress mandatory security audits.

### 16.2. Capture stack traces under policy, not unconditionally

Stacks aid debugging yet disclose SQL literals, messages, and paths. Capture them only in restricted diagnostic channels with narrow access, short retention, and verified sanitizers.

### 16.3. Default framework errors

JSON parse errors, filter rejections, 404s, and security exceptions often bypass `@RestControllerAdvice`. Integration-test pre-controller error paths too.

### 16.4. Keep user inputs out of `correlationRef`

Never derive `errorRef` from emails, phones, or raw URLs. Random IDs remain linkable via case tables, so guard lookup permissions.

## 17. WebFlux, async, and distributed contexts

### 17.1. Thread-locals do not automatically follow reactive requests

Reactor hops threads; thread-local MDC breaks across async boundaries. Use framework-native Reactor Context/observability bridges with allowlisted fields.

### 17.2. Async Servlets also need completion hooks

Filters invoked once may exit before async work completes, recording premature status/duration. Test async dispatches, error dispatches, duplicate logs, and context leaks.

### 17.3. Correlation across microservices

`traceRef`/`requestRef` cross gateways and brokers, yet never serve as auth tokens. Never inject phones, addresses, session tokens, or profiles into tracing `baggage`.

### 17.4. Thread-pool reuse and cross-tenant contamination

Leaking MDC across pooled threads stamps tenant A's identity onto tenant B's logs. Test isolation and avoid putting raw tenant/customer data into MDC by default.

## 18. HTTP clients and downstream retries

Your API may skip logging inbound bodies while HTTP client interceptors log full payment provider or CRM payloads outbound.

### 18.1. Surfaces to inspect

- Feign and HTTP wire-logging levels.
- Apache HttpClient, OkHttp, and Reactor Netty debug output.
- Vendor SDK auto-tracing.
- Proxy and service mesh outbound access logs.
- Retry interceptors, diagnostics, and exception causes.
- HTTP test fixtures, mock recordings, and cURL dumps.

### 18.2. Log operation categories instead of endpoints/payloads

Log `provider_category`, operation enum, HTTP status family, attempt count, and duration. Never log full target URLs holding secret query parameters, `Authorization` headers, or PII-bearing responses.

### 18.3. Retries and idempotency

Log retry counts, error categories, and opaque `operationRef`—never dump bodies into DLQs or logs. Idempotency and ordering never justify using raw user identities as log keys.

### 18.4. External APMs are recipients

Shipping HTTP captures to SaaS observability invokes data-sharing governance: approved providers, regions, subprocessors, access, and retention. TLS never authorizes shipping raw bodies.

## 19. Databases/ORMs: SQL and bind parameters

Your API might omit JSON bodies while Hibernate, JDBC, or DB profilers log SQL literals and bind parameters.

### 19.1. Common mistake

Turning on bind-parameter logging in debugging accidentally prints phones, addresses, payment refs, or tokens into stdout and CI logs.

### 19.2. Minimization steps

- Keep bind-parameter logging disabled in production on sensitive flows.
- Log only `queryRef`/category, `elapsedMs`, `affectedRows`, and safe DB error codes if needed.
- Avoid `entity.toString()` or logging result rows.
- Re-audit ORM/DB logger defaults on every version upgrade.
- Never log raw `SQLException` messages carrying statements or values.
- Use synthetic data when debugging query behavior.

### 19.3. Does not replace SQL injection defense or authz

Minimizing SQL logs does not replace prepared statements, bind params, tenant predicates, DB row-level security, or safe transactions. Each control serves its own role.

### 19.4. Query metadata can be sensitive too

Table names and literal SQL reveal internal design. Prefer approved `queryTemplateRef`s over literal SQL in broad log stores.

## 20. API gateways, ingress, service meshes, and WAFs

### 20.1. Gateways log before controllers run

CDNs, WAFs, and gateways log unauthenticated rejected requests too. If their default format writes raw URLs, queries, and headers, fixing Spring Boot loggers solves nothing.

### 20.2. Match formats to purpose

Monitoring usually needs verified route/category, method, status, latency, bounded error codes, and safe correlation IDs. Security workflows needing IPs or WAF evidence require separate purpose, ACLs, and retention.

### 20.3. WAF sampled request bodies

WAF rules often capture sample bodies on matches, leaking secrets and PII. Configure field/URI/body exclusions or source suppression where supported and inspect real exports.

### 20.4. Load balancer defaults

Default access logs print raw request lines. Inspect provider formats and suppression options rather than assuming service meshes log only status codes.

### 20.5. Regions and recipients

A gateway in region A shipping logs to SaaS monitoring in region B creates a cross-region transfer requiring inventory, recipient review, access limits, retention, and sharing checks.

## 21. OpenTelemetry/APM: span attributes, exceptions, and collectors

### 21.1. Inspect auto-instrumentation

APM/OTel SDKs capture HTTP targets, query strings, DB statements, queue destinations, gRPC metadata, exception messages, and trace `baggage`. Dependency upgrades shift default attributes—never assume “standard tracing” equals “zero sensitive data.”

### 21.2. Allow only safe attributes

Spans may carry `service.name`, approved `http.route`, `status_code`, duration, and `error.category`. Exclude phones, raw URLs, emails, `Authorization`, and bodies even when traces are sampled.

### 21.3. `recordException` often captures raw messages

Tracing SDKs frequently attach raw exception messages and stack traces; uncontrolled errors ship PII/credentials straight to exporters. Emit safe categories and verify actual span attributes—not just app text logs.

### 21.4. Collector redaction vs. trust boundaries

Collectors can scrub attributes pre-export, yet the collector already received them. If the collector runs under an external vendor or another region, data already crossed boundaries. Omit at the SDK/source first.

### 21.5. Sampling does not replace minimization

Head/tail sampling governs volume and coverage; tail samplers buffer spans in memory first, and the 1% retained still violates rules if holding raw PII.

### 21.6. Keep identity labels out of metrics

Use route templates and bounded method/status/error categories—never phones, emails, `orderRef`, IPs, or raw paths in metric labels due to cardinality, cost, and inference risk.

## 22. Messaging: producer, consumer, outbox, DLQ, and replay logs

### 22.1. Event metadata over event bodies

Log `eventType`, `schemaVersion`, outcome, attempt, `elapsedMs`, `consumerRef`, and opaque `eventRef`. Never dump full `DeliveryEvent` or `OrderEntity` holding contacts on publish or consumer errors.

### 22.2. Broker keys and headers are data too

Never put phones or emails in partition keys or correlation keys. Kafka headers, trace `baggage`, DLQ metadata, and broker audits undergo logging and retention independently.

### 22.3. Outboxes and DLQs are copies

Outboxes storing raw payloads land in DBs, WALs, and backups; DLQs holding PII bodies expose data to operators lacking source rights. Minimize event payloads upfront and enforce TTLs/holds/ACLs on outboxes and DLQs.

### 22.4. Consumer error logs

On deserialization failure, never print raw bytes or full message strings. Log `errorCategory=SCHEMA_INVALID`, safely parsed `schemaVersion`, verified `eventRef`, and bounded payload size.

### 22.5. Replays can resurrect deleted data

If sources deleted or updated records, replaying historical events can rehydrate stale data into caches/indexes. Consumers must check current deletion/correction/tombstone ledgers—logging replay success does not prove compliance.

### 22.6. Independent broker security audits

Topic ACL changes and retention edits require dedicated auditing—never subject security audits to debug sampling or shared quotas that drop evidence.

## 23. Log injection and client-controlled values

Allowing a header/field name does not make untrusted client strings safe inside logs.

### 23.1. Plaintext log injection

Requests carrying newlines, carriage returns, or ANSI escapes forge log lines and trick operators. Use structured serialization with length/type bounds rather than string concatenation.

### 23.2. Bounded categories over raw inputs

Never log raw `User-Agent` or error strings as metric dimensions. Map them to `client_family=APPROVED_CATEGORY` or `error_category=VALIDATION_REJECTED` to bound cardinality and content.

### 23.3. Truncation does not replace sanitization

Truncating to the first 100 characters of a URL/body still preserves leading tokens and phone numbers. Truncate only fields already permitted to be logged.

### 23.4. Hashing is not anonymization

Unsalted SHA-256 of emails/phones falls to brute force and links across systems. Where correlation is genuinely required, use controlled keyed pseudonymization and review linkability—never put keys/secrets in logs.

### 23.5. Escaping and JSON

Serialize approved fields using standard libraries rather than manual JSON concatenation to avoid control-character parsing mismatches. Escaping never makes forbidden PII safe to log.

## 24. Mandatory audits: full event coverage, minimal fields

### 24.1. Separate the pipelines

Diagnostic logs may sample or drop under load by design. Mandatory security audits require policy-defined coverage and durability, independent of trace sampling or DEBUG flags.

### 24.2. Minimal audit event

| Field | Purpose |
|---|---|
| `audit_event_ref` | Idempotency and referencing |
| `occurred_at` | Timeline |
| `verified_actor_ref` | Scoped attribution |
| `tenant_scope_ref` | Resource scope |
| `action` | `READ_SENSITIVE`, `GRANT`, `DELETE`... |
| `resource_ref` | Controlled target |
| `decision` | `ALLOW`, `DENY`, `FAILED` |
| `purpose_ref` | Approved purpose |
| `policy_version` | Explainability |
| `correlation_ref` | Link to diagnostic events |
| `evidence_ref` | Controlled evidence store |

Never log raw passwords, OTPs, bearer tokens, request bodies, or full customer contacts.

### 24.3. Coverage and completeness require dedicated checks

Disabling sampling does not stop audits from dropping when queues fill, exporters fail, or storage breaks. Monitor drops, durability, tamper resistance, and retention—with explicit fail-behavior rules when audit sinks go down.

### 24.4. Do not merge audits into diagnostics for query convenience

Operators viewing status/error counts should not automatically read actor-level sensitive audits. Separate access, retention, and consumers to prevent privilege creep.

### 24.5. Audits do not justify unlimited retention

Specific obligations depend on context. Capture required events with minimal fields and copies, governed by clear retention, holds, and deletion.

## 25. Data contracts and schema versions for log events

Treat logs as **contract-governed data products**, not free-form strings.

### 25.1. Minimum contract elements

- Event name/version, owner, and intended consumers.
- Allowed field paths + types, enums, ranges, and max lengths.
- Classification, purpose, and approved recipients/locations.
- Field provenance/trust levels and normalization rules.
- Retention schedule refs and copy/deletion rules.
- Access profiles, tenant isolation, and evidence rules.
- Unknown-field handling (fail/review) and change approvals.
- Contract test expectations and production drift checks.

### 25.2. Requirements when adding fields

An optional `rawCustomerEmail` field may pass JSON Schema compatibility yet fail **privacy compatibility**. Require producer, consumer, and data owner reviews beyond registry structural checks.

### 25.3. Semantics matter as much as types

Never change `duration_ms` to seconds while keeping its name; never log vendor exception subclass names holding dynamic values as `error_category`. Enforce schema versions plus semantic tests.

### 25.4. Deprecating fields and cleaning historical copies

Removing a field from code today does not erase it from log backends, long-term indexes, CSV exports, support tickets, or backups; govern historical lifecycles per policy.

## 26. YAML policy-as-code for API logging minimization

This is an **illustrative review schema**, not drop-in config for Spring Boot, Logback, OpenTelemetry Collector, or cloud vendors. Build and verify runtime enforcement separately.

~~~yaml
policy_id: API-LOG-MINIMIZATION-EXAMPLE
version: 3
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: API logging minimization

governance:
  producer_owner_role: api_platform_owner
  data_steward_role: data_protection_steward
  security_reviewer_role: application_security
  privacy_review: when_applicable
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  classification_ref: TRUSTED_DATA_CATALOG
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE

diagnostic_log:
  event_type: HTTP_REQUEST_COMPLETED
  allowed_fields:
    - timestamp
    - event_type
    - service_name
    - environment
    - method
    - route_template
    - status_code
    - duration_ms
    - outcome
    - error_category
    - request_ref
    - trace_ref
    - policy_version
  forbidden_fields:
    - raw_url
    - query_string
    - raw_path
    - authorization_header
    - cookie_header
    - api_key
    - full_jwt
    - password
    - otp
    - raw_request_body
    - raw_response_body
    - phone
    - full_address
    - payment_credential
    - raw_support_note
    - raw_exception_message
    - sql_bind_values
    - raw_prompt
  unknown_fields: REJECT_AND_REVIEW
  value_rules:
    route_template: approved_route_enum_or_unmatched
    method: bounded_http_method
    error_category: bounded_enum
    request_ref: server_generated_opaque
    duration_ms: nonnegative_integer
  default_body_capture: prohibited
  default_headers_capture: prohibited
  auto_instrumentation_review: required

required_audit:
  separate_pipeline: true
  sampled_randomly: false
  allowed_fields_ref: APPROVED_AUDIT_SCHEMA
  measure_delivery_gaps: true
  integrity_controls: approved_platform_baseline

messaging:
  producer_debug_body: prohibited
  consumer_debug_body: prohibited
  retry_error_category_only: true
  outbox_and_dlq_copy_inventory: required
  replay_obeys_current_deletion_policy: true

controls:
  source_field_omission: required
  deny_unreviewed_schema_extension: true
  tenant_isolation_in_backends: required
  export_and_external_recipient_review: required
  exception_message_capture: controlled_only
  route_and_status_dimensions: bounded
  synthetic_secret_canary_tests: required
  incident_higher_volume_never_enables_raw_payloads: true

lifecycle:
  diagnostic_log_schedule_ref: APPROVED_DIAGNOSTIC_LOG_RETENTION
  audit_schedule_ref: APPROVED_SECURITY_AUDIT_RETENTION
  collector_spool_schedule_ref: APPROVED_TELEMETRY_BUFFER_TTL
  backups_and_exports: included_in_copy_inventory
  active_legal_hold: scoped_and_verified
  deletion_and_restore_gate: required_when_applicable

monitoring:
  - forbidden_field_violations
  - unclassified_or_new_attributes
  - gateway_and_apm_source_drift
  - logger_config_changes
  - raw_payload_canary_findings
  - collector_exporter_drop_or_delay
  - audit_completeness
  - high_cardinality
  - retention_expired_not_disposed
  - unexpected_external_recipient
  - incident_mode_duration

review_triggers:
  - new_api_field_or_header
  - new_framework_or_apm_version
  - debug_mode_change
  - new_saas_exporter_or_region
  - new_partner_or_event_consumer
  - data_label_or_purpose_change
  - retention_or_deletion_event
  - privacy_or_security_incident
~~~

### 26.1. Unknown fields are not safe by default

If upgraded instrumentation emits raw HTTP body attributes, contracts must suppress/review them rather than letting them pass unlisted. Test production-like pipelines.

### 26.2. “Zero audit sampling” requires delivery reliability

A dedicated audit pipeline losing events on queue overflow still lacks completeness. Monitor drops, alert, and enforce approved failure modes.

### 26.3. TTL refs are pointers, not universal numbers

Each log class follows its own record family, purpose, and holds. Never invent one global day count or infer TTL automatically from Confidential labels.

## 27. JSON Schema for allowlisted log events

Schemas help producers, collectors, and CI detect out-of-contract fields. Illustrative JSON Schema 2020-12; verify parser behavior, `format` enforcement, and runtime serializers in production.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MinimalApiAccessEvent",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "timestamp",
    "event_type",
    "service_name",
    "route_template",
    "status_code",
    "duration_ms",
    "outcome"
  ],
  "properties": {
    "timestamp": {"type": "string", "format": "date-time"},
    "event_type": {
      "type": "string",
      "const": "HTTP_REQUEST_COMPLETED"
    },
    "service_name": {
      "type": "string",
      "enum": ["order-api", "delivery-api", "partner-gateway"]
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging", "production"]
    },
    "method": {
      "type": "string",
      "enum": ["GET", "POST", "PUT", "PATCH", "DELETE", "OTHER_METHOD"]
    },
    "route_template": {
      "type": "string",
      "enum": [
        "/v1/orders/{orderRef}/status",
        "/v1/deliveries/{deliveryRef}",
        "UNMATCHED_OR_UNAPPROVED_ROUTE"
      ]
    },
    "status_code": {
      "type": "integer",
      "minimum": 100,
      "maximum": 599
    },
    "duration_ms": {
      "type": "integer",
      "minimum": 0
    },
    "outcome": {
      "type": "string",
      "enum": ["SUCCESS", "DENIED", "FAILED", "UNKNOWN"]
    },
    "error_category": {
      "type": ["string", "null"],
      "enum": [
        "INVALID_INPUT",
        "ACCESS_DENIED",
        "DEPENDENCY_TIMEOUT",
        "INTERNAL_ERROR",
        null
      ]
    },
    "request_ref": {
      "type": "string",
      "maxLength": 128
    },
    "trace_ref": {
      "type": "string",
      "maxLength": 128
    },
    "policy_version": {
      "type": "string",
      "maxLength": 40
    }
  }
}
~~~

### 27.1. Validate `format` enforcement in your validator

`format` validation varies across JSON Schema validators and flags. Test actual timestamps, lengths, and unknown fields directly rather than trusting docs.

### 27.2. Manage enums cleanly as services evolve

Adding new routes requires updating contracts, reviewing purpose and endpoint security, and migrating producers/consumers—never relax enums into free text just to silence CI.

### 27.3. Schemas do not replace authorization

A schema-valid event may still belong to the wrong tenant or leave for an unauthorized recipient. Pair schemas with end-to-end policy and backend query grants.

## 28. SQL: minimal, retention-aware log storage

Illustrative PostgreSQL DDL, never meant to store full request payloads. Production requires provider-appropriate tenant isolation, indexes, partitioning, encryption, access control, audits, and retention.

~~~sql
CREATE TABLE governed_api_diagnostic_events (
    event_ref          TEXT PRIMARY KEY,
    occurred_at        TIMESTAMPTZ NOT NULL,
    service_name       TEXT NOT NULL,
    environment        TEXT NOT NULL,
    method_category    TEXT NOT NULL,
    route_template     TEXT NOT NULL,
    http_status_code   INTEGER NOT NULL,
    duration_ms        BIGINT NOT NULL,
    outcome_category   TEXT NOT NULL,
    error_category     TEXT,
    correlation_ref    TEXT,
    policy_version_ref TEXT NOT NULL,
    retention_rule_ref TEXT NOT NULL,
    CHECK (http_status_code BETWEEN 100 AND 599),
    CHECK (duration_ms >= 0)
);

CREATE TABLE governed_log_delivery_health (
    observed_at       TIMESTAMPTZ NOT NULL,
    service_name      TEXT NOT NULL,
    event_family      TEXT NOT NULL,
    accepted_count    BIGINT NOT NULL,
    exported_count    BIGINT NOT NULL,
    dropped_by_policy BIGINT NOT NULL,
    dropped_by_error  BIGINT NOT NULL
);
~~~

### 28.1. Avoid unbounded JSON `data` columns

An arbitrary `JSONB` attributes bag lets schema drift push PII straight into log tables. Prefer fixed typed columns/profiles or strictly allowlisted validated `JSONB`.

### 28.2. `correlation_ref` remains linkable metadata

Restrict arbitrary `correlation_ref` queries; sharing IDs with customer records introduces inference risks.

### 28.3. Retention refs do not self-delete

`retention_rule_ref` points to policy; you still need verified deletion jobs, holds, partition drops, archive/backup cleanup, and restore gates rather than claiming expired rows vanish automatically.

### 28.4. Distinguish `dropped_by_policy` from `dropped_by_error`

Policy drops are intentional on diagnostics; exporter drops from overload represent observability gaps. Mandatory audits require separate completeness alerts.

## 29. SQL: route-template and error-category dashboard query

~~~sql
SELECT
    service_name,
    route_template,
    http_status_code / 100 AS status_family,
    COUNT(*) AS retained_diagnostic_events,
    AVG(duration_ms) AS avg_retained_duration_ms
FROM governed_api_diagnostic_events
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY
    service_name,
    route_template,
    http_status_code / 100
ORDER BY
    service_name,
    route_template,
    status_family;
~~~

### 29.1. Do not mistake retained sample counts for true request totals

When diagnostics are sampled, `COUNT(*)` measures **retained events**, not total traffic. Use full metric counters or explicitly weighted probabilities for SLOs. Biased error sampling also skews `AVG`.

### 29.2. Never group dashboards by raw identifiers

Grouping by `customerEmail`, phone, `orderRef`, or raw URI explodes cardinality and discloses user data.

### 29.3. Query security audits separately

Queries over `actorRef`/`resourceRef` demand stricter permissions, purpose, and retention than route-latency dashboards—keep them separate.

## 30. Preconditions before logging IPs, user/tenant refs, or `recordRef`

Security investigations sometimes require actor or origin attribution, yet that does not justify capturing them in every API log.

### 30.1. Data owner and purpose first

Separate operational diagnostics, fraud/security analysis, and mandatory audits. Pick the narrowest field answering the question, using coarse/risk categories wherever sufficient.

### 30.2. Access and storage separation

Where mandatory audits need `verifiedActorRef`, keep it in restricted audit stores rather than stamping `actorRef` onto general request dashboards. Client IPs follow local policy handling.

### 30.3. Distrust client-supplied claims

Client-sent `user-id` or `tenant-id` headers never replace verified auth—and logging them raw exposes systems to attacker spoofing and log injection.

### 30.4. Conditional pseudonymization

Deterministic per-user pseudonyms build long behavioral trails. Govern risk, rotation, retention, key custody, and scope instead of calling them anonymous.

## 31. SIEMs, observability SaaS, and external recipients

### 31.1. Vendors receive data before post-ingest scrubbers run

If SaaS collectors ingest raw logs before vendor-side redaction runs, third-party sharing already happened. Enforce allowlists and suppression prior to egress, checking buffers too.

### 31.2. Query and export permissions

Viewing aggregate charts does not grant raw log download rights. Enforce RBAC/ABAC, tenant compartments, and audits across log backends.

### 31.3. Saved dashboards, alerts, and emails

Alerts embedding raw exception messages push copies into email, pagers, and chat. Emit safe categories, counts, and `correlationRef` pointing to access-controlled details.

### 31.4. Providers, subprocessors, and regions

Switching exporters or adding SaaS alerting introduces new purposes, regions, subprocessors, access, and retention—never treat it as trivial ops wiring.

### 31.5. Unknown copies

When analysts download CSV log exports to laptops, server-side deletion never removes local files. Track copies, endpoint policies, and limitations in incident follow-ups.

## 32. Retention, backups, and deletion for persisted logs

### 32.1. Per-record-family schedules

Diagnostic logs, mandatory security audits, incident evidence, WAF logs, collector spools, and DLQs follow separate retention schedules—never compute days purely from Confidential labels.

### 32.2. Backups and replicas stay in scope

Deleting a search index entry does not clean object archives, snapshots, caches, SIEM exports, or vendor copies. Update copy inventories and per-target evidence.

### 32.3. Scoped legal holds

Investigations may hold specific subsets of logs rather than freezing all raw logs forever. Holds restrict disposal without widening read privileges.

### 32.4. Handling deletion and correction requests

When logs contain linkable personal data, review under authorized workflows, locate copies via governed lineage/correlation, enforce rights and retention exceptions, and report real outcomes plus unknowns—never create a raw phone index just to speed up searches.

### 32.5. Restores and replays

Before restoring log archives or replaying DLQs, apply current access, retention, and deletion state—never resurrect expired records simply because historical backups persist.

### 32.6. Turning off raw logging does not erase legacy copies

Code fixes stop new leaks, yet old exports, alerts, monitoring indexes, backups, and tickets remain. Remediation evidence requires both source fixes and legacy copy disposition.

## 33. Controlled incident mode and temporary diagnostics

### 33.1. Operational need

Rare bugs tempt teams to turn on DEBUG/TRACE or full request captures globally. Instead, scope tightly to exact operations, safe fields, protected environments, and strict time windows.

### 33.2. Procedure

1. Open an `incidentRef` with data owner/security approvals as required.
2. Define symptoms and strictly necessary metadata.
3. Select safe error categories, timings, dependency refs, and counters/traces.
4. Verify source allowlists and APM/gateway filters stay active.
5. Time-box increased sampling with strict quotas, buffers, and export caps.
6. Never automatically enable raw body, header, SQL bind, or AI prompt capture.
7. Verify providers, regions, recipients, and access.
8. Monitor high cardinality, unexpected fields, and secret canaries.
9. Close the window on schedule, revert configs, and verify.
10. Clean up temporary exports/buffers/tickets per retention and holds.

### 33.3. Higher sampling never authorizes raw logging

Retain more sanitized traces during incidents; never treat incident flags as exemptions from validation or credential exclusion.

### 33.4. Temporary debug artifacts need lifecycles too

Notebooks holding log excerpts become persistent copies governed by access, retention, deletion, and purpose.

## 34. Test data, synthetic canaries, and dev environments

### 34.1. Never test loggers with production secrets

Use non-functional fake phones, fake tokens, fake addresses, synthetic JWT-like strings, and synthetic document markers across encoded and nested inputs without cloning production records.

### 34.2. Test fixtures are data assets

Production DB snapshots copied to dev/test contain real PII even when named “sample.” Enforce synthetic/sanitized fixtures and artifact TTLs before running logging tests.

### 34.3. Limits of synthetic canaries

Canaries detect secret markers downstream yet cannot prove all PII types are eliminated. Pair canaries with field allowlists, config audits, data-flow mapping, and runtime tests.

### 34.4. CI outputs and test reports

Failed assertions frequently dump request/response objects, fixtures, or exception strings. Configure test reporters, artifact uploads, and permissions so privacy tests never leak data themselves.

### 34.5. Turning off all logs creates false passes

A system logging nothing passes “no PII found” while blinding operations and audits. Pair negative leak tests with positive tests proving safe fields and mandatory audits arrive intact.

## 35. Log access: RBAC, ABAC, tenant scoping, and field-level views

Even minimized logs contain linkable metadata or architectural clues, requiring strict query and export controls.

### 35.1. Roles to separate

| Actor | Legitimate need | Must not automatically hold |
|---|---|---|
| Application developer | Route/error stats and safe `eventRef`s | Bulk raw log downloads |
| SRE/on-call | Metrics, sanitized traces, incident dashboards | Broad access to all audit identities |
| Security analyst | Scoped security audits and incident indicators | Unscoped multi-tenant data exports |
| Data owner/steward | Field policies and contract drift | Raw payload access across all services |
| Privacy/compliance reviewer | Processing and deletion evidence | Write access or full business row reads |
| Auditor | Authorized read-only evidence | Altering/deleting logs or policies |
| Support agent | Case-specific safe metadata | All customers' raw logs/PII |
| External vendor | Contracted scoped telemetry | Blanket system-wide access |

### 35.2. RBAC lacks granularity without scoping

An `ObservabilityViewer` still requires tenant, project, and compartment scopes. For Confidential/Restricted classes, enforce ABAC, field filtering, authorized masking, and export gates.

### 35.3. Saved queries and links

Dashboard URLs carrying raw emails, phones, or tokens leak into browser histories, chat, and external logs. Use bounded filter refs and re-authorize on drill-down.

### 35.4. Treat exports as data-sharing actions

Chart viewing permission never grants bulk raw log downloads. Bind exports to actions, recipients, purposes, expiry, and copy ledgers—never post raw CSVs in broad incident channels.

### 35.5. Cross-tenant isolation

Centralized log backends serve multiple tenants. Enforce tenant scoping in query APIs/backends rather than hiding filters in UI alone. Write negative tests proving tenant A viewers cannot query tenant B metadata.

## 36. Honest sampling and log rate limiting

### 36.1. When sampling helps

Across millions of HTTP 2xx requests, sample sanitized access diagnostics while keeping full aggregate request/error counters for SLIs—cutting volume, CPU, network, and storage cost.

### 36.2. Error-biased samples

Keeping 100% of errors alongside 1% of successes skews retained error ratios upward. Never compute system error rates as `count(error logs) / count(all logs)`.

### 36.3. Probability of missing rare events

With $n$ independent rare events and Bernoulli sampling rate $p$:

\[
P(\text{zero events kept})=(1-p)^n
\]

Low sampling rates easily miss rare failures. Mandatory audits and critical metrics must never depend on debug sampler luck.

### 36.4. Adaptive sampling and drift

When sampling rates adapt dynamically, log `policy_version`, effective $p$, and time window safely. Dashboards must distinguish retained diagnostic events, extrapolated estimates, and exact full metrics.

### 36.5. Rate limiting does not give representative samples

A 100 logs/sec cap keeps the first burst and drops subsequent errors. Monitor `dropped_by_policy`, `dropped_by_overload`, and effective coverage per purpose.

### 36.6. Resource pressure and privacy

Under queue overload, never turn on raw captures to compensate for lost logs. Trim at source, measure backpressure, and protect durable audit pipelines.

## 37. Threat model for API logging minimization

### 37.1. Scenarios to address

- **Secrets in headers:** reverse proxies or SDKs log `Authorization`/`Cookie`.
- **PII in full URLs:** paths/queries hold phones, emails, or `customerRef`.
- **Raw body leaks:** debug filters or wire logs store payloads including multipart.
- **Exception leaks:** invalid input echoed into error logs and stacks.
- **Log injection:** attackers inject newlines to forge records.
- **Cross-tenant correlation:** MDC/session bleed across pooled threads.
- **Telemetry vendor egress:** raw attributes shipped outside approved SaaS/regions.
- **High-cardinality IDs:** metric labels build per-user behavioral indexes.
- **Replay/retention drift:** DLQs/archives retain or resurrect legacy data.
- **Misconfigured sampling:** raw payloads sampled despite bans.
- **Audit drops:** security audits share debug quotas and get dropped.
- **Incident overcapture:** ops leaves unlimited DEBUG/TRACE enabled indefinitely.
- **Log query exfiltration:** viewers export out-of-purpose data.
- **CI/test artifact leaks:** test failures print credential-bearing sample requests.
- **Prompt/tool leaks:** AI spans capture raw prompts, context, and retrieved chunks.
- **Policy-tampering privileges:** actors toggle raw logging via flags/configs.
- **Telemetry poisoning:** untrusted text corrupts parsers or skews metrics.
- **False deletion closure:** dashboards hide rows while backups/exports persist.

### 37.2. Defense in depth

- Never capture forbidden fields at producers.
- Bounded structured log events.
- Trusted classification and purpose metadata.
- Gateway, SDK, and collector config audits.
- Runtime schema checks plus synthetic canaries.
- Role, tenant, and purpose-scoped query grants.
- Retention, backup, deletion, and restore policies.
- Independent audit completeness tracking.
- Incident response and rollback ownership.

### 37.3. Never overclaim for sanitizers

Regex sanitizers miss nested payloads, encodings, Unicode, binaries, custom headers, and adversarial inputs. Document coverage and false negatives, prioritize omission, and never claim “100% PII-free” from pattern tests alone.

## 38. Ownership and log schema approval duties

| Role | Decisions | Evidence |
|---|---|---|
| API product/service owner | Which operations need logs? | Purpose + event contracts |
| Data owner | Needed fields, labels, obligations? | Field approvals / label versions |
| Platform/observability owner | Collection, export, storage, cost? | Pipeline/recipient inventories |
| Security reviewer | Injection, secrets, audits, access? | Threat models + negative tests |
| Privacy/legal reviewer (as applicable) | Valid purpose, recipients, retention? | Approved processing obligations |
| SRE/on-call | Diagnostic utility, SLOs/counters? | Coverage, incident runbooks |
| Event/broker owner | Message, DLQ, replay copies? | Topic/consumer/retention controls |
| Vendor/partner sponsor | External telemetry recipients? | Contracts, scopes, expiry |
| Auditor | Controls operating effectively? | Immutable scoped evidence |
| Data deletion operator | Per-copy disposal, holds, restores? | Observed outcome evidence |

### 38.1. Reviewers must inspect exact fields

Approving “log order info” is too vague. Require exact field paths, types/categories, classifications, raw/masked formats, and target stores.

### 38.2. Separation of duties

An engineer must never self-approve broad logging of Restricted fields, self-grant backend viewer rights, and self-certify cleanup. High-risk exceptions need independent reviewers.

### 38.3. Long-term policy ownership

When services change teams, transfer log contracts, gateway configs, vendor exporters, and retention jobs alongside code—never let deprecated APIs leak raw logs unmaintained.

## 39. Change management: when to re-review logging?

### 39.1. Typical triggers

- New HTTP APIs, routes, headers, or body fields.
- New event schemas, topics, consumers, or webhooks.
- Sensitive fields added to ORM entities.
- SDK, APM, gateway, WAF, or framework upgrades.
- New vendors, collector regions, or SIEM exporters.
- New exception types or error response changes.
- New AI tools, RAG workflows, or LLM providers.
- Changes to log levels, samplers, or feature flags.
- Updated data classifications, purposes, or recipients.
- Retention, hold, or deletion policy changes.
- Security/privacy incidents or synthetic canary alerts.
- Backup, restore, or CI artifact logging changes.
- New log query or export access grants.

### 39.2. Diff fields, not just code lines

A PR changing one serializer annotation can expose raw fields; a collector YAML tweak can turn on HTTP header capture. Review field sets, transforms, egress boundaries, classifications, and retention in diffs.

### 39.3. Compatible does not mean shareable

Adding an optional field to JSON logs may keep parsers working while exposing new data to legacy consumers. Owner and recipient reviews remain mandatory.

### 39.4. Decommissioning sources does not clean historical copies

Shutting down a logger or pipeline leaves old log indexes, tickets, exports, and backups intact. Include copy disposition and evidence in deprecation plans.

## 40. CI/CD gates for API logging minimization

~~~mermaid
flowchart TD
    A["API/SDK/config or log schema change"] --> B["Inventory fields, sources and recipients"]
    B --> C["Data classification and purpose review"]
    C --> D["Static forbidden field and logger checks"]
    D --> E["Unit tests for enum/route/schema"]
    E --> F["Integration synthetic request tests"]
    F --> G["Inspect app/gateway/APM/broker outputs"]
    G --> H["Sensitive canary + log injection tests"]
    H --> I["Security audit positive coverage tests"]
    I --> J{"Policy/contract gates pass?"}
    J -->|No| K["Block or approved limited exception"]
    J -->|Yes| L["Staged rollout + runtime drift detection"]
    L --> M["Retention/export/backups monitoring"]
~~~

### 40.1. Static scanning helps but is insufficient

Grepping for `log(request)` misses reflection, HTTP wire logging, ORM bind logs, and vendor APM agents. Pair static checks with runtime inspection under production-like configs.

### 40.2. Both negative and positive tests

Verify not only that phones/tokens stay absent, but also that routes, statuses, error categories, and mandatory security audits emit completely.

### 40.3. Never dump raw data on test failures

CI runners and test frameworks often print failing request bodies. Emit safe summaries and synthetic markers, with scoped access and TTLs on CI artifacts.

### 40.4. Test exact dependency and product versions

Spring Boot, Logback, Jackson, OpenTelemetry, gateways, and collectors vary across versions. Test your exact deployed versions rather than assuming public blog behavior.

### 40.5. Runtime drift post-deployment

Production gateways often diverge from staging configs. Run synthetic probes with fake markers, inspect all sinks, watch for unknown attributes, and verify emergency rollback paths.

## 41. Java/JUnit: testing log events omit sensitive synthetic values

Unit test for Section 14's logger using **Logback** (an SLF4J implementation). Demonstrates checking formatted messages; production also needs integration tests covering gateways, APMs, audits, and brokers.

~~~java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class SafeOrderLoggerTest {
    @Test
    void outputContainsOnlyApprovedCategories() {
        Logger backingLogger = (Logger) LoggerFactory.getLogger(
            SafeOrderLogger.class
        );

        ListAppender<ILoggingEvent> events = new ListAppender<>();
        events.start();
        backingLogger.addAppender(events);
        try {
            new SafeOrderLogger().record(
                SafeOrderLogger.Operation.ORDER_STATUS_LOOKUP,
                SafeOrderLogger.Outcome.DENIED,
                42
            );

            List<String> messages = events.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .toList();

            assertTrue(messages.stream().anyMatch(
                value -> value.contains("ORDER_STATUS_LOOKUP")
                    && value.contains("DENIED")
            ));

            String joined = String.join("\n", messages);
            assertFalse(joined.contains("test-secret-canary"));
            assertFalse(joined.contains("fake.person@example.invalid"));
            assertFalse(joined.contains("raw_request_body"));
        } finally {
            backingLogger.detachAppender(events);
            events.stop();
        }
    }
}
~~~

### 41.1. Scope limited to the tested call

Because the logger takes enums directly, HTTP canaries never actually entered this method. It verifies the enum schema; an **integration test** must send fake phones/tokens over HTTP and scan all connected collector outputs.

### 41.2. Test logger configurations can diverge from production

Scope Logback appenders cleanly for test isolation and thread safety. This snippet assumes Logback behind SLF4J; adapt capture hooks for other backends.

### 41.3. Never print captured secrets on test failures

Use synthetic canaries only—never production credentials. On failure, print only safe marker names and categories.

## 42. E2E test: synthetic PII across every layer

End-to-end tests send synthetic API requests containing secret-like markers across headers, bodies, URL queries, invalid JSON, and downstream events, then scan all **observable authorized log sinks**.

### 42.1. Test setup

- Isolated environment matching app, gateway, APM, broker/consumers, and exporters.
- Unique synthetic phone/email/token markers per test case.
- Non-production test accounts/tenants.
- Explicit specs for allowed fields and mandatory audit events.
- Read grants across every target sink—missing access yields UNKNOWN, never fake PASS.

### 42.2. Minimum test matrix

1. Happy-path GET/POST omits raw bodies, headers, and paths.
2. Auth failures with fake Bearer tokens never expose tokens.
3. Validation errors with fake emails/phones never echo raw inputs.
4. Query markers never appear in gateway or CDN logs.
5. Downstream HTTP 5xx never logs external provider response bodies.
6. ORM errors omit SQL bind values and literals.
7. Event deserialization failures omit full payloads from DLQ logs.
8. APM spans exclude sensitive `baggage` and exception strings.
9. Metric labels contain bounded categories only.
10. Mandatory security audits emit intact per approved schema.
11. Log injection payloads cannot forge log records.
12. Collector/vendor exports and buffers hold zero forbidden markers.
13. CI/report artifacts exclude fake secrets outside controlled scopes.

### 42.3. Scope all test conclusions

Report scan coverage, sinks, connector versions, observed schemas, allowlist violations, audit counts, and unknowns. Never extrapolate “marker absent” into “all personal data impossible to log.”

### 42.4. Keep test cost practical

You do not need image OCR or raw binary dumps to prove field omission. Use synthetic descriptors and approved markers; for PDF/upload paths, verify metadata-only logging and copy policies.

## 43. Monitoring, quality metrics, and operational dashboards

Sound logging minimization ensures **zero forbidden fields** while preserving **sufficient signal** for SLOs, security audits, and triage.

| Metric/KPI | Question answered |
|---|---|
| % API operations with approved log contracts | Contract coverage |
| % fields with classification/purpose reviews | Metadata governance |
| Forbidden field violations | Are raw forbidden fields leaking? |
| Unknown attributes post-SDK upgrade | Schema/config drift |
| Endpoints/layers with raw body capture on | Sensitive collection points |
| Gateway/APM config drift | Did any layer bypass allowlists? |
| Log injection/invalid parse counts | Are inputs breaking parsers? |
| High-cardinality dimension violations | Are labels holding raw IDs? |
| Synthetic secret canary hits | Which paths leaked to which sinks? |
| Collector buffer/retry queue age | How long do raw/queued copies live? |
| Policy-sampled vs. overload-dropped counts | Intentional drops vs. telemetry loss? |
| Full request/error metric coverage | Are SLIs trustworthy? |
| Mandatory security audit coverage | Are required events missing? |
| Exporter/vendor/region drift | Where is telemetry flowing? |
| Expired-not-deleted logs/copies | Retention enforcement |
| Open deletion/hold findings | Lifecycle backlog |
| Unreviewed debug/TRACE windows | Did temporary diagnostics roll back? |
| Cross-tenant log query violations | Query isolation |
| Privileged log exports/downloads | Secondary copies created |
| Time from leak detection to source fix | Response speed |
| Time to verify historical copy cleanup | End-to-end remediation |
| Unscanned connectors/API blind spots | Verification confidence |

### 43.1. Never certify privacy solely by “log volume reduced”

Cutting log bytes by 90% still fails if the remaining 10% holds tokens. Measure **volume, privacy enforcement, audit completeness, and copy lifecycles** independently.

### 43.2. Never turn dashboards into secondary leaks

Metrics carrying raw emails, phones, or `orderRef` turn monitoring into a personal-data index. Broad dashboards show categories and aggregates, gating drill-downs behind authorization.

### 43.3. Separate compliance from observation coverage

When scanners cannot access vendor exports or collector spools, report UNKNOWN/NOT_OBSERVED rather than PASS. “Zero findings” applies strictly to inspected sinks and windows.

### 43.4. Avoid logs stripped of diagnostic value

Over-stripping until outages turn invisible is broken too. Aim for **minimal yet sufficient**: route templates, statuses, error categories, full counters, and governed audits—never turning back to raw bodies under pressure.

## 44. Incident runbook: raw tokens or PII found in API logs

### 44.1. Triggers

Synthetic canaries or DLP scanners spot an `Authorization` token, `recipientPhone`, or `supportNote` in gateway logs or APM traces. Scope **every hop the data traversed**, not solely where the detector alerted.

### 44.2. Step-by-step response

1. **Verify findings:** channel, field, category, `eventRef`, timestamp, scope, detector confidence—never paste raw tokens/PII into chat.
2. **Contain at source:** disable or constrain exact raw body/header/exception capture under approval while keeping mandatory audits intact.
3. **Protect credentials:** if real secrets leaked, engage credential/incident authorities to revoke/rotate—never paste tokens into tickets for comparison.
4. **Map data flows:** app loggers, ingress, WAF, sidecars, APM, collectors, SIEM, dashboards, exports, alert emails, provider regions, backups.
5. **Assess classification/purpose:** reconcile against data inventories, operations, tenant/record scopes, affected subjects, and obligations.
6. **Preserve authorized evidence:** log metadata-only incident records; store needed raw artifacts in isolated, hold/TTL/ACL-governed vaults.
7. **Locate derived copies:** indexes, cold storage, retry spools, DLQs, archives, tickets, local downloads—identify verifiable copies.
8. **Remediate persisted data:** delete, restrict, mask, or reindex per permissions, retention, and holds; notify vendors/recipients where warranted.
9. **Verify actual deletion:** distinguish vendor acknowledgments from verified outcomes; record Pending/Held/Unknown without claiming unverified total deletion.
10. **Fix source instrumentation:** replace entity serialization with allowlists; fix gateway/APM/ORM configs and add regression tests for the exact leak path.
11. **Run regressions:** test happy and error paths with synthetic canaries across backends, collectors, exports, and mandatory audits.
12. **Postmortem:** document root cause, policy/version drift, sharing scope, impact, cleanup evidence, owners, and prevention milestones.

### 44.3. Never worsen leaks via incident mode

During active leaks, never enable 100% raw body DEBUG logging to investigate. Rely on controlled metadata, counters, and authorized workflows.

### 44.4. Preserve records under active holds

Forensic or legal obligations may protect specific logs from disposal. Segregate held evidence from broad operational log stores and verify holds before deleting.

### 44.5. Bound closure claims

State accurately: “source-side capture disabled; in-scope vendor index verified deleted.” Never assert “nobody accessed it” or “all local/external devices erased” absent supporting logs and attestations.

## 45. Case study: log minimization in a Spring Boot delivery system

### 45.1. Hypothetical architecture

Order Service (Spring Boot), Payment Adapter, Delivery Service, API Gateway, WAF, PostgreSQL, Kafka, consumers, Data Warehouse, Support SaaS, APM vendor, and SIEM. Source fields:

~~~text
Order:
  orderRef              INTERNAL / linkable
  tenantRef             INTERNAL / scope
  status                INTERNAL
  estimatedDeliveryAt   INTERNAL
  recipientPhone        CONFIDENTIAL
  shippingAddress       CONFIDENTIAL
  supportNote           UNKNOWN_UNSTRUCTURED
  paymentCredentialRef  RESTRICTED
  externalPartnerRef    CONTROLLED_RECIPIENT
~~~

Labels are illustrative; live policy evaluates per field, tenant, and purpose.

### 45.2. Initial flaws

- Gateway logs raw request lines, `Authorization` headers, and `X-Forwarded-For`.
- Controllers run `log.info` on full `OrderRequest` whenever POST fails.
- Spring HTTP client debug logs capture raw payment responses.
- ORM logger emits SQL bind parameters in production.
- APM spans call `recordException` carrying raw SQL and phones.
- Kafka consumers dump full message bodies on deserialization failures.
- Tail sampler retains 5%, leading the team to assume it is “minimized.”
- SIEM exports weekly CSVs to all ops users.
- Support tickets include `curl` commands holding live access tokens.
- Retention lacks copy inventories covering DLQs, backups, and object versions.

### 45.3. Risk matrix

| Flaw | Impact | Mitigation |
|---|---|---|
| Gateway raw URL/headers | Credential/identifier egress | Format allowlists, source exclusion |
| Controller raw requests | Contacts/addresses in stdout | Safe DTO/enum logger |
| Payment client wire logs | Credentials and financial data | Disable raw client wire tracing |
| ORM bind logging | Phones and payment refs | `queryRef` + duration, no values |
| APM raw exceptions | Spans leak to vendor | Safe categories, early instrumentation control |
| Kafka full payload errors | PII lands in DLQs/support | Event metadata, schema validation |
| 5% sampling treated as exemption | 5% still holds raw PII | Field omission pre-sampling |
| Broad SIEM CSV exports | Uncontrolled secondary copies | Access/export policies + copy ledger |
| `curl` tokens in tickets | Credential compromise | Metadata-only evidence, secret rotation |
| Unmanaged backups | Legacy raw logs persist | Retention/hold/deletion gates |

### 45.4. Improved design

1. Data owners and platform approve `HTTP_REQUEST_COMPLETED` and `DELIVERY_EVENT_PROCESSED` contracts.
2. Gateways log route templates, methods, statuses, durations, and error categories—zero raw URLs/bodies/tokens.
3. Spring Boot logs safe `Operation`/`Outcome` enums and server `requestRef`s—never serializing `OrderEntity`.
4. Error handlers emit codes and `correlationRef`s without echoing raw inputs or PII-laden throwables.
5. HTTP clients, ORMs, and APMs disable payload capture, bind values, and raw exception strings.
6. Kafka consumers log `eventType`, `schemaVersion`, outcome, and attempt—never dumping bodies on failures.
7. Route/status counters and histograms measure SLIs independently of sampled diagnostic logs.
8. Mandatory security audits run on dedicated pipelines with bounded fields and gap alerts.
9. Collectors/OTel/SIEM ingest strictly approved schemas across reviewed exporters, regions, and recipients.
10. Log queries enforce tenant/purpose/role scoping and gated export actions.
11. Copy lifecycles govern log stores, alert emails, DLQs/outboxes, vendor tiers, and backups.
12. Synthetic canary suites run across error paths, gateways, and APM pre-release.
13. Incident mode raises trace sampling inside tight time windows without turning on raw payloads.
14. Past violations track per-copy remediation rather than stopping at code PRs.

### 45.5. Target flow

~~~mermaid
flowchart LR
    A["Client request with business payload"] --> B["Gateway: route/status only"]
    B --> C["Spring Boot: auth + minimal DTO"]
    C --> D["Business DB/service"]
    D --> E["Event with approved fields"]
    E --> F["Broker and authorized consumers"]
    B -. "safe gateway event" .-> G["Approved structured telemetry"]
    C -. "safe enum event" .-> G
    F -. "safe processing outcome" .-> G
    G --> H["Controlled collector and backend"]
    H --> I["Scoped dashboards and export"]
    J["Full aggregate metrics"] --> K["SLI/SLO monitoring"]
    L["Required security audit"] --> M["Separate durable audit sink"]
    N["Data labels + purpose + retention"] --> C
    N --> E
    N --> H
~~~

### 45.6. Observed results

- Across tested sinks, zero synthetic phone/token canaries appeared in logs, gateways, APM, or DB traces.
- APIs retained operation/status/error categories, route latencies, and metrics for operations.
- Policy-mandated audits maintained tracked coverage.
- Log access/exports narrowed and copy inventories received owners/retention.
- Legacy raw copies received distinct Verified/Pending/Held/Unknown disposition tracking.

### 45.7. Never claim beyond observed evidence

Zero canary hits in one trace never proves all PII types are blocked across every request. An accepted vendor deletion request never proves instant physical erasure—explicitly document unobserved local or external copies.

## 46. Test matrix for API logging minimization

| Case | Expected outcome |
|---|---|
| Normal HTTP GET | Safe method/route/status/duration |
| Path carries raw customer ID | Logs route template only |
| Query carries fake phone/token | Absent across gateway/app/APM |
| `Authorization` header | Never logged raw |
| `Cookie`/`Set-Cookie` | Never logged raw |
| Client-spoofed `X-Forwarded-For` | Never trusted as identity |
| `User-Agent` with newlines | Never logged raw or injecting fake lines |
| `Referer` holding token | Never logs full URL |
| Body holding fake phone/address | Never captured |
| Response holding raw PII | Body never captured |
| Multipart file upload | Logs size/type category only, zero bytes |
| Invalid JSON holding fake token | Safe validation category only |
| Unknown field in request | Never logged raw |
| Spring controller exception | Zero raw messages/stacks in default logs |
| Pre-controller framework error | Safe default error path |
| 404 unmatched route | `UNMATCHED` category, zero raw URI |
| 500 after filter exception | Status/duration coverage maintained |
| Async servlet completion | Single event reflecting final status if designed |
| Reactor thread switch | Zero MDC/context bleed |
| Thread reused tenant A → tenant B | Zero stale MDC |
| Client correlation ID injects newlines | Rejected/normalized |
| Safe logger enums | Emits expected operation/outcome |
| Placeholder called with raw entity | Tests catch forbidden fields |
| ORM bind parameter logging enabled | Privacy gate fails |
| DB exception holds SQL literals | Emits safe error category |
| HTTP client wire debug enabled | Privacy gate fails |
| WAF sampled request holds PII | Source suppression/exception reviewed |
| API gateway logs full URL by default | Config drift caught |
| APM span exception holds token | Canary check fails |
| Trace `baggage` carries email | Schema check fails |
| Collector scrubs after external receiver | Boundary risk flagged |
| 1% tail sample still contains raw phone | Fails privacy despite tiny volume |
| Metric label holds `orderRef` | Cardinality/PII check fails |
| Structured JSON field outside schema | Rejected/reviewed |
| Log injection with CRLF | Zero forged lines |
| Log values with ANSI escapes | Escaped/bounded or omitted |
| Hashed phone labeled Anonymous | Risk review fails |
| Kafka consumer dumps payloads | Fails |
| Kafka key holds phone | Fails |
| DLQ lacks retention schedule | Lifecycle finding raised |
| DLQ replays deleted record | Restore/replay gate blocks |
| Security audit hit by diagnostic sampling | Completeness fails |
| Security audit omits tokens/raw bodies | Passes with minimal fields |
| Audit queue overflows | Gap metrics/alerts fire per policy |
| SIEM viewer queries across tenants | Denied |
| Ops viewer downloads raw logs | Denied absent export authorization |
| Saved dashboard URL carries email | Privacy finding raised |
| Alert email contains raw exception | Fails |
| Exporter switches to new region | Recipient review triggered |
| CI test failures print fake tokens | Safe summary only |
| Scanner gets HTTP 403 | Marked UNKNOWN, never PASS |
| Entirely empty log output | Positive observability/audit check fails |
| Search index TTL expires while backups remain | Never claim global erasure |
| Legal hold covers log subset | Scoped hold respected |
| Partner downloaded unverified copy | Marked pending external copy |
| Incident mode captures 100% raw bodies | Guardrail fails |
| Incident mode boosts sanitized traces | Timeboxed and approved |
| SDK upgrade adds new field to logs | Contract drift gate catches |
| Unauthorized `correlation` lookup | Denied |
| Client retries duplicate logs | Bounded `eventRef`/dedup handled |
| SLIs calculated from error-biased logs | Flagged as invalid inference |
| Credentials pasted in support tickets | Incident/rotation/copy cleanup triggered |
| Backup restore revives disposed logs | Restore/deletion gate blocks |
| CI tests use production customer data | Test-data policy fails |
| Vendor claims deletion unverified | Marked pending/vendor-reported |

### 46.1. Negative and positive tests

Omitting raw data is essential, yet systems must still record latency, status, error categories, and mandatory audits. Passing solely by turning off all logs breaks observability and accountability.

### 46.2. Test across layers

Spring unit tests miss gateway formats, WAF samples, telemetry vendors, and Kafka DLQs. E2E suites must inspect approved sinks and declare unobservable gaps explicitly.

### 46.3. Test data provenance

Use synthetic phones, emails, tokens, and approved mock records only. Failed tests must never upload raw request/response artifacts.

## 47. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Log raw `HttpServletRequest` | Exposes bodies, headers, URIs | Allowlisted schemas |
| Log entity JSON “for debugging” | New fields silently leak | Operation DTOs/enums |
| Hide body only in dashboards | Raw data persists in backend | Omit at source |
| Scrub only at external vendor | Raw crossed trust boundary | Suppress pre-egress |
| “1% sampling satisfies privacy” | Samples still leak PII | Field minimization |
| Truncate raw bodies | Leading secrets survive | Never capture bodies |
| Hash phone/email and call Anonymous | Brute-force/linkability persists | Risk controls / governed tokenization |
| Log raw URLs on 404 | Exposes IDs/queries | `UNMATCHED` route category |
| Log `X-Forwarded-For` as trusted ID | Spoofing and PII leaks | Trusted proxy rules |
| Put user emails in MDC | Bleeds across logs/threads | Random `requestRef`, clean up MDC |
| Log full throwables on all ERRORs | Leaks messages, SQL, payloads | Safe codes + scoped diagnostics |
| Enable SQL bind logging by default | PII dumped to console | Disable raw bind logging |
| Wire-log payment HTTP clients | Leaks secrets and provider data | Minimal operation telemetry |
| Kafka consumers log full events | Copies PII into DLQs/logs | `eventRef`/error categories |
| Log bodies pre-authorization | Collects untrusted PII | Metadata only |
| Drop audits to minimize logs | Loses accountability | Separate minimal audits |
| Put full request bodies in audits | Massive overcollection | Approved minimal audit schemas |
| Equate HTTP 200 with business success | Corrupted metrics | Explicit outcome semantics |
| Put raw `orderId` in metric labels | Cardinality and identity index | Route/status/category labels |
| Ignore gateways and WAFs | Source leaks continue | End-to-end data maps |
| Auto-accept unknown fields | Schema drift leaks | Deny/review extensions |
| CI finds zero PII = 100% clean | Misses blind spots | Report coverage and unknowns |
| Use prod tokens in tests | Direct secret leak | Synthetic canaries |
| Leave DEBUG enabled indefinitely | Overcollection and retention leaks | Timeboxed incident windows |
| Paste raw logs into incident chat | Uncontrolled secondary copies | `evidenceRef`s and secure cases |
| Delete search index = all erased | Backups/exports linger | Copy inventory and verification |
| Apply one TTL across all signals | Breaks purposes and holds | Per-family schedules |
| Grant SIEM Viewer across tenants | Cross-tenant leakage | RBAC/ABAC/tenant scoping |
| IaC commits re-enable raw capture | Silent regressions | Desired-state controls |
| Query SIEM by raw phone | Creates new identity indexes | Controlled lookups/refs |
| Sample away error logs | Misses rare incidents | Exact counters + prioritized diagnostics |

## 48. Scenario exercises

### A — `GET /status` logs phone numbers in URL query parameters

**Question:** Can we leave it as-is and just shorten TTL?

**Hint:** Shorter TTL shrinks lifespan without stopping overcollection. Fix API/client usage and log route templates without query values.

### B — Spring Boot `log.error` prints raw exception

PostgreSQL exception embeds a bind value containing a fake phone number.

**Question:** Is changing `ERROR` to `DEBUG` enough?

**Hint:** No. Sensitive data still leaks whenever debug runs; emit safe error categories and keep raw traces inside tightly scoped channels.

### C — Gateway WAF samples 1% of flagged payloads

**Question:** Does a privacy risk remain?

**Hint:** Yes. Sampled payloads with PII still crossed the WAF/collector; check source suppression, recipients, and backups.

### D — Kafka consumer deserialization fails

Consumer prints full JSON events to logs for developers.

**Question:** How do we preserve diagnostic value safely?

**Hint:** Log `eventType`, `schemaVersion`, controlled `eventRef`, bounded parse error category, and retry state—zero raw payloads.

### E — Metric labels include `customerRef`

**Question:** Why is this more than a cardinality cost problem?

**Hint:** Metric backends turn into personal behavior indexes; narrow labels to approved aggregate categories.

### F — Restricted access audit dropped by trace sampling

**Question:** Is this acceptable?

**Hint:** Not where policy requires completeness; route minimal audit schemas down separate durable pipelines.

### G — APM vendor scrubs raw phone numbers after ingestion

**Question:** Can we say data was never shared?

**Hint:** No. Raw data already crossed the trust boundary; omit at source/edge and address vendor copies.

### H — Mobile app caches JSON offline

Server deleted log bodies and blocked raw exports.

**Question:** Are all copies controlled?

**Hint:** Not yet. Mobile caches/downloads follow separate lifecycles and permissions; coordinate consumer contracts and deletion propagation.

### I — Logging the first 8 characters of JWTs

**Question:** Should this be allowed by default?

**Hint:** No. Avoid logging tokens altogether; put verified `credentialRef` in scoped audits only if genuinely required.

### J — Incident mode raises trace sampling from 5% to 100%

**Question:** When is this acceptable?

**Hint:** Only with pre-sanitized attributes, strict quotas/TTLs/time windows, and proper approval—never enabling raw body capture.

### K — Log scanner loses read permissions

CI reports zero violations.

**Question:** Is this a PASS?

**Hint:** No—report `UNKNOWN_COVERAGE`, fix scanner permissions, and state unverified scope.

### L — Support ticket holds `curl` with `Authorization`

**Question:** Does fixing the app logger fix the old ticket?

**Hint:** No. Follow credential response/rotation and ticket copy cleanup workflows.

### M — Zero error logs for 24 hours

A collector outage lasted all day while dashboards reported zero service errors.

**Question:** What went wrong?

**Hint:** Missing signals are not zero errors; pair logs with independent full counters and exporter health monitors.

### N — Logback `ListAppender` unit test PASSES

Meanwhile, the API gateway logs raw URLs.

**Question:** Why are unit tests insufficient?

**Hint:** Unit tests inspect one in-process logger; E2E verification must cover gateways, WAFs, APMs, and export sinks.

### O — User requests erasure and DB row is deleted

An old DLQ message still holds contact info.

**Question:** What actions are needed?

**Hint:** Check scope, holds, retention, downstream copies, DLQ cleanup/replay gates, and capture concrete evidence.

### P — A new API route ships to production

The pattern is missing from the filter allowlist, so logs print `UNMATCHED`.

**Question:** Should we fall back to logging the raw URL?

**Hint:** No. Update the approved route contract/tests, keep emitting `UNMATCHED`, and alert on schema drift.

## 49. API logging minimization implementation checklist

### 49.1. Inventory and design

- [ ] Mapped gateways, WAFs, meshes, apps, DBs, clients, APMs, brokers, exporters, and log backups.
- [ ] Defined owners, purposes, classifications, and recipients for every log signal.
- [ ] Separated diagnostics from mandatory security audits and business records.
- [ ] Enforced per-field allowlists with types, bounded values, and max lengths.
- [ ] Disabled default capture of raw request/response bodies, headers, `Authorization`, `Cookie`, and query strings.
- [ ] Replaced raw URLs/paths with route templates or operation IDs.
- [ ] Excluded raw exception messages, SQL bind values, and external provider responses.
- [ ] Excluded personal identifiers from metric labels and correlation IDs.
- [ ] Unknown fields and new framework attributes are denied/reviewed by default.

### 49.2. Java/Spring Boot and messaging

- [ ] Loggers accept enums/safe categories only, never serializing entities or sensitive DTOs.
- [ ] Servlet/WebFlux request lifecycles and MDC/context cleanups verified.
- [ ] 404/unmatched/error paths never fall back to raw URIs or bodies.
- [ ] Error handlers return safe problem codes and `correlationRef`.
- [ ] HTTP client wire logging and ORM bind logs audited per library version.
- [ ] Auto-instrumentation spans and exception events verified.
- [ ] Kafka, outbox, and DLQ logs record minimal metadata only.
- [ ] Replays enforce current deletion, correction, and hold policies.
- [ ] Mandatory audits run independently of diagnostic samplers.

### 49.3. Transmission, storage, and access

- [ ] Sanitization/omission occurs prior to external trust boundaries.
- [ ] Collector queues, disk spools, and retry buffers enforce bounded sizes, TTLs, and ACLs.
- [ ] SIEM, SaaS, providers, regions, and partners documented in data maps.
- [ ] Log backends enforce RBAC/ABAC and tenant/compartment isolation.
- [ ] Exports/downloads require explicit permissions and generate audits.
- [ ] Alerts, dashboards, saved queries, and tickets hold zero raw PII or secrets.
- [ ] Retention schedules approved across diagnostic, audit, incident, buffer, and DLQ logs.
- [ ] Backups, immutable object versions, and restores follow policy.
- [ ] Holds are tightly scoped and never grant broad read access.
- [ ] Deletion outcomes distinguish Verified, Pending, Held, and Unknown.

### 49.4. Testing, monitoring, and incidents

- [ ] Log schema and JSON field tests enforce strict allowlists.
- [ ] Synthetic secret/PII canaries run across both happy and error paths.
- [ ] Tests cover gateways, WAFs, APMs, HTTP clients, ORMs, brokers, and collector sinks.
- [ ] Tests cover CRLF/Unicode/ANSI log injection and value bounds.
- [ ] Tests cover missing routes, async contexts, and reused thread pools across tenants.
- [ ] Positive tests confirm observability utility and mandatory audit coverage.
- [ ] CI/CD and IaC monitor for raw-capture configuration drift.
- [ ] Dashboards track unknown scan coverage, exporter drops, backlogs, and retention drift.
- [ ] High-sampling incident modes never bypass field omission.
- [ ] Runbooks cover source fixes, credential rotation, copy inventories, and cleanup.
- [ ] Zero production PII or tokens appear in test artifacts.
- [ ] Reports state results strictly within observed scope without universal absence claims.

---

**Key takeaway:** **API logging minimization** ensures logs serve legitimate purposes through **minimal fields, bounded values, authorized recipients, explicit retention, and clear copy lifecycles**. **Omit raw bodies, queries, credentials, exception details, and PII right at log emission**, rather than waiting for collectors, dashboards, or sampling to fix them later. Logging **route templates, statuses, latencies, safe error categories, and opaque correlation refs** suffices for most operational needs; mandatory security audits maintain separate schemas and completeness tracking. Spring Boot, gateways, WAFs, HTTP clients, ORMs, APMs, brokers, DLQs, SIEMs, exports, and AI/tool telemetry are all sources and copies requiring review. **Fixing emission sources never erases historical log copies; access, retention, deletion, holds, and restore gates require real evidence.** Verification results apply strictly to observed paths and sinks, with Unknown/Pending states reported honestly.
