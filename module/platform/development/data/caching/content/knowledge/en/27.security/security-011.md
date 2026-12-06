# Masking Sensitive Data in Logs, Traces, and Admin Pages

> **Module:** DATA_CACHING · **Chapter:** Security

A learning platform uses Spring Boot, Caffeine, and Redis to accelerate student profile queries. The engineering team sets the cache key to `profile:{email}`, logs every cache hit with `log.info("cache hit key={}", key)`, and lets support staff search Redis keys in an admin page. While debugging an error, they also attach the entire payload to an OpenTelemetry span. The cache system runs functionally well and achieves a very high hit ratio; however, **emails, tokens, learning progress, and private content** have been copied into centralized logs, tracing backends, CSV exports, and screens accessible to people who should never have permission to read the source data.

**Masking sensitive data** is not merely replacing a string with `***` in logs. It is an end-to-end design spanning **data source → cache keys/values → observability layer → log/trace storage → support/operations UI → export/audit**. The safest approach is **never putting sensitive data into these channels unnecessarily**; masking/redaction serves as a supplementary defense layer whenever data might still appear.

In the **DATA_CACHING** module, we design caches to reduce latency and source load while preserving correctness, freshness, and capacity: cache keys, TTL, eviction, invalidation, cache stampede prevention, Caffeine, Redis, and Spring Cache. This lesson focuses on **protecting sensitive data when observing and operating caches**, with Java/Spring, Redis, Micrometer/OpenTelemetry, admin UI, testing, and incident response examples.

## 1. Learning Outcomes

After this lesson, you can:

1. Identify where **PII, credentials, secrets, and sensitive business data** can appear along the caching path.
2. Distinguish **data minimization, masking, redaction, tokenization, pseudonymization, HMAC, and encryption**, and know each method's limits.
3. Design Redis/Caffeine cache keys **without raw emails, tokens, phone numbers, or sensitive parameters**.
4. Emit structured logs using a **field allowlist** rather than logging raw keys, values, requests, or exception contexts.
5. Protect trace spans, events, baggage, metric tags, exemplars, and observability collectors/backends.
6. Design cache admin UIs that return only **authorized metadata**, limit value exposure, and prevent accidental exports/screenshots.
7. Apply **RBAC/ABAC, auditing, time-limited access, TLS, retention**, and admin query controls.
8. Handle Redis, serialization, and invalidation errors safely while keeping the diagnostics needed.
9. Write automated tests that detect canary secrets/PII in logs, traces, and admin APIs.
10. Build a runbook for when data leaks into logs/traces and embed redaction into the release pipeline.

## 2. Why Caches Widen the Data Exposure Surface

Caches typically hold **copies** of source data while introducing new observability surfaces:

~~~mermaid
flowchart LR
    Request["HTTP request/session"] --> App["Spring use case"]
    App --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["Database/authority"]
    App --> Log["App logs"]
    L1 --> Trace["Trace spans"]
    L2 --> Metrics["Metrics/cardinality"]
    L2 --> Admin["Cache admin UI/API"]
    Log --> LogStore["Log platform/backups"]
    Trace --> TraceStore["Tracing collector/storage"]
    Admin --> Export["CSV, screenshot, browser cache"]
~~~

An account granted read access only to metrics/logs might lack permission to query the `student_profiles` table. If the app logs full cached JSON results, log-read access **becomes an indirect path to student profiles**. Likewise, an admin page meant "just for debugging Redis" can act as a full **data access API**.

### 2.1. Assets to Protect

| Category | Learning-platform examples | Consequence if leaked |
| --- | --- | --- |
| Personal identifiers | Email, phone, full name, address | Privacy breach, identity correlation |
| Session/authentication | Access token, refresh token, session cookie, OTP | Account/session hijacking |
| Infrastructure secrets | Redis password, TLS private key, DB URI with credentials | Lateral movement, broad data access |
| Private learning data | Grades, progress records, certificates, study history | Privacy violation |
| Financial data | Invoices, payment methods, per-user revenue | Business/financial exposure |
| Authorization decisions | User–resource permission mappings | Privilege inference, targeted attacks |
| Internal configuration | Feature flags, tenant tiers, rollout cohorts | Plan leakage, logic bypass |
| Operational metadata | Full cache keys, tenant IDs, resource IDs | Correlation, object enumeration |

**Sensitivity is context-dependent.** A public `courseId` may carry low sensitivity; that same `courseId` attached to `myProgress:user123:course735` reveals that a specific individual enrolled in a specific course. Never label a field "safe" solely from its field name.

### 2.2. Who Can View the Data

Consider the permissions of:

- Developers/QA reading application logs.
- SRE/operations viewing dashboards and Redis diagnostics.
- Support staff using the admin UI.
- Third-party logging/tracing/monitoring vendors.
- Users permitted to download CSV exports or access backup object storage.
- People with access to CI logs, exception trackers, support tickets, and screenshots.

Do not equate "authorized to operate the system" with "authorized to view all learner data." Every observability channel needs purpose-fit **least privilege**.

## 3. Classify Data Before Choosing How to Mask It

A straightforward policy:

| Classification | Examples | Default logs/traces | Admin UI |
| --- | --- | --- | --- |
| **Public** | Cache family name, operation, fixed status | Allowed if needed with bounded cardinality | Display |
| **Internal operational** | Tier, duration, payload bytes bucket, TTL range | Allowed under control | Display by role |
| **Sensitive identifier** | Subject ID, tenant ID, internal resource ID | Opaque/HMAC form only or policy-gated | Hide/coarsen by role |
| **Personal data** | Email, name, phone number, grades | **Never log raw** | Return only task-authorized fields |
| **Credential/secret** | Bearer token, Cookie, Redis password | **Never log, never export** | No "view raw" button |
| **Highly restricted** | Ultra-sensitive data, private keys | Excluded from general observability | Protected in dedicated systems |

This is an **illustrative technical classification framework**, not an exhaustive legal compliance matrix. Organizations must tailor classification and retention to applicable regulations alongside security/privacy owners and formal review workflows.

### 3.1. Classify Metadata Too

Strings like:

~~~text
enrollment:user=alice@example.test:course=735
tenant=enterprise-x:billing:2026-12
permission:subject=123:resource=private-course-735
~~~

can leak information inside the **key** itself, even if the cache value is encrypted. Redis keys frequently surface in command traces, debug logs, admin search screens, diagnostic exports, and alerts. Never protect only the value.

### 3.2. Tag Data at the Source

Metadata can be attached to DTOs/types:

~~~java
public record StudentProgress(
    String studentId,
    long courseId,
    int completionPercent,
    Instant lastActivityAt
) {}
~~~

Every field above becomes sensitive once tied to `studentId`. **Never use a record's `toString()`** as default log output. In Java, records automatically synthesize `toString()` containing every component; adding a new field later can silently leak more data without any change to the logging call site.

### 3.3. Aggregate Data Can Still Disclose Identity

If a metric label carries `userId=123` with value `courseCompletion=99`, it is no longer aggregate operational telemetry. Even student counts for a very small cohort can reveal identity when joined with external knowledge. Evaluate re-identification risk across logs, metrics, and exports alike.

## 4. Priority Order: Do Not Collect First, Mask Second

~~~text
Best:
  Never read or write unnecessary fields.

Next:
  Emit only allowlisted operational metadata.

When correlation is required:
  Use opaque internal references/HMAC within a bounded scope.

When personal data must be returned for a task:
  Verify purpose, permissions, transport security, and audit.

Unsafe:
  Log full objects and hope regex redactors catch everything.
~~~

### 4.1. Data Minimization

When debugging a cache miss, you usually only need:

~~~json
{
  "event": "cache_lookup",
  "family": "studentProgressV4",
  "tier": "redis",
  "outcome": "MISS",
  "durationMs": 12,
  "payloadBytesBucket": "none",
  "correlationId": "req-opaque-1"
}
~~~

No email, access token, full request URI, Redis value, or learner course list is needed. A minimal event **still diagnoses** slow Redis calls, elevated miss rates, and abnormal TTLs.

### 4.2. Allowlist Is Safer Than Denylist

If a logger serializes an entire object and strips `password` and `token`, tomorrow a new `apiCredential`, `billingAccount`, or nested `metadata.auth.bearer` field slips straight through. An **allowlist** outputs only approved fields; adding fields to a DTO never exposes them automatically in logs.

### 4.3. Defense in Depth

Combine:

1. Never pass raw sensitive data into logging/tracing APIs.
2. Encoder/collector redaction as a backstop against accidental leaks.
3. Restricting header/body capture in instrumentation.
4. RBAC, encryption, and retention on observability backends.
5. Canary tests, dashboard/export audits, and leak alerting.

Never trust a single regex filter to catch every encoding, nested JSON shape, or binary payload.

## 5. Execution Path and Potential Leak Points

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Spring API
    participant L1 as Caffeine
    participant Redis as Redis
    participant Obs as Logs/Trace
    participant Admin as Admin UI
    U->>API: GET /api/me/progress (Cookie)
    API->>L1: lookup(identity scope)
    L1->>Redis: GET opaque key
    Redis-->>L1: versioned private DTO
    API->>Obs: event cache_lookup, tier, outcome, duration
    Admin->>API: Query cache metadata (RBAC)
    API-->>Admin: family, TTL bucket, size bucket, masked key alias
    API-->>U: Authenticated response, private/no-store
~~~

The compliant flow intentionally **never sends** Cookies, raw identities, response bodies, or Redis values to observability or admin UIs.

### 5.1. Request Risks Before Reaching the Cache

An endpoint:

~~~http
GET /api/progress?studentEmail=learner@example.test HTTP/1.1
Authorization: Bearer [REDACTED]
~~~

can have its **full query string** recorded by web server/gateway access logs before the application logger even runs. Fixing logs inside Java is insufficient if a proxy, load balancer, CDN, or tracing agent already captured the raw URL. Normalize access paths, keep secrets/PII out of URLs, and configure redaction at **every** tier.

### 5.2. Risks from the Cache Client

Redis commands, pipeline diagnostics, transaction logs, and key/value `toString()` calls can surface when debug logging is turned on. You should normally avoid enabling broad debug logging on `org.springframework.data.redis` or Redis clients in production merely to inspect hit ratios; prefer scoped metrics and structured events.

### 5.3. Risks from the Collector

Collectors may receive full request headers, span events, or exception stack traces and forward them to multiple backends (APM, error trackers, data lakes). Apply redaction **before data crosses the trust boundary** whenever possible; hiding fields in a dashboard UI masks display only without removing stored data.

## 6. Cache Keys Must Avoid Raw PII or Credentials

Anti-pattern:

~~~java
String key = "student-progress:" + studentEmail + ":" + courseId;
log.debug("Redis GET {}", key);
~~~

Here the email enters Redis, diagnostics, and logs. Likewise, avoid:

~~~text
session:Bearer eyJ...
user-token:refresh-secret...
cache:phone:+84...
invoice:person-name:...
~~~

Even when Redis connects over TLS, these keys still appear inside internal tools and observability systems.

### 6.1. Design Keys Around Audience and Scope

~~~text
student-progress:v4:tenantAlias=8f...:subjectAlias=5a...:course=735
~~~

Aliases should be opaque identifiers or **secret-keyed HMACs** (when stable derivation from guessable IDs is required), with proper domain separation and rotation. Expose `courseId` only if evaluated as non-sensitive within this namespace; never assume all IDs are public by default.

**Important:** HMAC-keyed entries still require **authorization, tenant isolation, TTL, invalidation, and RBAC**. HMAC does not make the cached value or read path public.

### 6.2. Plain Hashing of Emails or Phone Numbers Can Be Reversed

~~~text
SHA256("learner@example.test")
~~~

is not a safe default anonymization technique. Emails, phone numbers, and IDs belong to guessable domains; someone can hash a candidate list and match against log entries. **Plain hashing is weak pseudonymization for predictable inputs.**

### 6.3. Keyed HMAC for Stable Aliases

Java example:

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class KeyAlias {
    private final SecretKeySpec hmacKey;

    public KeyAlias(byte[] secretFromKmsOrSecretManager) {
        this.hmacKey = new SecretKeySpec(
            secretFromKmsOrSecretManager, "HmacSHA256");
    }

    public String forStudent(long tenantId, String studentId) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            String input = "student-progress:v4|tenant="
                + tenantId + "|subject=" + studentId;
            byte[] digest = mac.doFinal(
                input.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}
~~~

This illustrates a **keyed alias**; `secretFromKmsOrSecretManager` must have high entropy, tight access permissions, and managed rotation. Never embed the HMAC secret in Java source, public YAML, logs, or metrics. Instantiate a fresh `Mac` per call to avoid sharing non-thread-safe instances. When using aliases in Redis keys, plan **key versioning/rotation** so cache invalidation and lookups do not break across key rotations.

### 6.4. Never Reuse the Same HMAC Key Across Surfaces

If the exact same stable alias appears in Redis keys, access logs, traces, and support exports, anyone permitted to read multiple systems can **correlate a person's activity across them**. Separate purpose domains, HMAC keys/namespaces, and retention per surface:

~~~text
Redis internal subject alias:   HMAC(redis-key-domain, tenant|subject)
Support correlation alias:     HMAC(support-domain, tenant|subject)
Operational incident alias:    HMAC(incident-domain, tenant|subject|epoch)
~~~

This limits cross-system linking, though it does not turn aliases into anonymous data under every legal framework. Given sufficient auxiliary data, re-identification remains a risk.

### 6.5. Control Cardinality and Tenant IDs

A full HMAC digest inside a **cache key** can be acceptable where needed, yet **never** place a per-user alias in a metric label — cardinality still explodes even though the ID is masked. In metrics, emit cache family, operation, tier, status, and size buckets.

### 6.6. Key Version Migration

When rotating the HMAC secret:

~~~text
v4 keys (old HMAC key) -> bounded TTL, stop writing
v5 keys (new HMAC key) -> read/write from cutover onward
~~~

If dual-read is required to soften cold starts, enforce strict time bounds, permissions, and version compatibility; never keep v4 around indefinitely "to save misses" when rotation aims to retire an old secret. Never log old→new alias mappings for debugging.

## 7. Masking, Redaction, Tokenization, and Encryption Differ

| Control | Goal | Display example | Limitation |
| --- | --- | --- | --- |
| **Data minimization** | Avoid collecting surplus fields | Email omitted from log | Must be designed at call sites |
| **Redaction** | Strip fields completely in output | `[REDACTED]` | Original data may persist upstream or in backups |
| **Masking** | Reveal only an intentional subset | `***@example.test` | Email domain can still be sensitive |
| **Pseudonymization/HMAC** | Correlate via aliases | `sub_opaque_...` | Aliases remain linkable within scope |
| **Tokenization** | Replace value with controlled vault token | `tok_...` | Token vault/mapping becomes a sensitive asset |
| **Encryption** | Protect bytes at rest/in transit | Ciphertext | Key management and authorization must still be sound |
| **Access control** | Restrict who can read | Role-based response | Does not fix already-leaked logs |
| **Retention/deletion** | Shorten exposure lifespan | Log/trace TTL | Backups and copies still need lifecycle controls |

### 7.1. Masking Does Not Guarantee Anonymity

`ng***@company.example` may still uniquely identify someone inside a small organization. On support screens, masked emails make sense only once role, purpose, and permissions are verified; many diagnostic screens **do not need to display emails at all**.

### 7.2. Encrypting the Value Does Not Hide the Key Name

~~~text
Redis key: student:alice@example.test:grades
Redis value: ENC[AES-GCM...]
~~~

The value is encrypted, yet the key still leaks both email and data category. Design opaque keys, minimal metadata, and strict Redis/admin permissions; encryption never replaces data minimization.

### 7.3. Never Log Plaintext Before Encrypting

A serializer logging `objectMapper.writeValueAsString(value)` prior to AES-GCM encryption still leaks data to logs. Inspect step ordering across instrumentation and exception handlers, not just the final bytes in Redis.

### 7.4. Never Implement "Encryption" Using Base64

`Base64.encode` and URL encoding merely change representation; they provide zero confidentiality. Any log reader can decode them immediately. Likewise, unsalted/unkeyed hashing of guessable inputs cannot substitute for HMAC.

## 8. Structured Logging with an Allowlist

Instead of:

~~~java
log.info("Cache hit key={} value={}", cacheKey, cachedValue);
~~~

emit a structured operational event:

~~~java
log.atInfo()
    .addKeyValue("event", "cache_lookup")
    .addKeyValue("cacheFamily", "studentProgressV4")
    .addKeyValue("tier", "redis")
    .addKeyValue("outcome", "HIT")
    .addKeyValue("durationMs", durationMillis)
    .addKeyValue("sizeBucket", "1-4KiB")
    .log("Cache lookup completed");
~~~

This uses the **SLF4J fluent logging API** on supporting versions. The encoder must be configured to serialize key-value pairs per team standards; some setups drop or format them unexpectedly. This snippet logs no keys, result bodies, or credentials.

### 8.1. Logging Cache Errors

~~~java
log.atWarn()
    .addKeyValue("event", "cache_error")
    .addKeyValue("cacheFamily", cacheFamily)
    .addKeyValue("operation", "GET")
    .addKeyValue("errorClass", classify(exception))
    .addKeyValue("fallback", "SOURCE_WITH_BULKHEAD")
    .log("Cache operation failed");
~~~

`classify(exception)` returns only **an approved error-class enum**, such as `TIMEOUT` or `CONNECTION_REFUSED`, never the raw exception message. Raw messages can embed endpoints, keys, URIs with credentials, or serialized payloads.

### 8.2. Never Log Stack Traces into Default Events Unconditionally

~~~java
log.error("Failed cache key={} value={}", key, value, exception);
~~~

Stack traces are sometimes necessary for diagnostics, yet `exception.getMessage()` and nested cause chains can contain raw SQL bind params, Redis command arguments, or request URLs. Emit an error fingerprint, sanitized exception class, and trace ID to general logs; when full stack traces are necessary, route them to a **restricted channel** with redaction, sampling, and short retention.

### 8.3. Never Log DTO `toString()`

~~~java
log.debug("Cache result {}", studentProgress);
~~~

With Java records or Lombok `@Data`, `toString()` prints every field by default. `@ToString.Exclude` can mask sensitive fields as a **secondary safeguard**, not a replacement for allowlists. Adding a new field later can still change serialization/logging output unexpectedly.

### 8.4. Audit Events Differ from Debug Events

When an admin reads cache data for a support ticket, auditing should record **who, when, what action, which ticket/purpose, and which scope**, yet auditing **does not need sensitive cache values**. Never turn audit logs into copies of response bodies.

## 9. Protecting HTTP Logs Before Reaching Business Services

With caching, bugs are frequently debugged via request URLs, headers, and payloads — which are also prime leak paths:

~~~http
GET /api/cache/debug?key=student:learner@example.test HTTP/1.1
Authorization: Bearer [SECRET]
Cookie: SESSION=[SECRET]
X-Api-Key: [SECRET]
~~~

**Never log raw** `Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key`, credentials inside URLs, PII-bearing request bodies, or personal response bodies. Avoid building APIs that take raw Redis keys over query strings in the first place.

### 9.1. Log Route Templates Instead of Full URIs

~~~text
Log this:
  route=/api/tenants/{tenantId}/courses/{courseId}
  method=GET
  status=200
  durationMs=18

Avoid this:
  path=/api/tenants/17/courses/735?studentEmail=...&token=...
~~~

A route template is a logical representation. When the framework has no template for `404`/unmatched routes, **do not fall back automatically to the raw URL with query params**; emit an `unmatched` label or normalized route class.

### 9.2. Request Header Allowlist

Collect only headers proven safe, such as `Content-Type` in a restricted category, user-agent family if genuinely approved, or a validated opaque correlation ID. Even `User-Agent` and `Referer` can carry PII or malicious content; never log them wholesale. `Referer` frequently retains sensitive query parameters from previous pages.

### 9.3. Response Headers Also Contain Secrets

`Set-Cookie`, `Location` carrying signed URLs, CSP nonces, authentication challenges, and pre-signed download links can all expose sensitive state. Never dump all response headers after a cache error just to "see what the origin returned."

### 9.4. Gateway and Edge Layers

The application may log safely while an API gateway or reverse proxy still logs raw URIs. Inventory access logs across:

- Load balancers/CDNs.
- API gateways and service-mesh proxies.
- Spring server/access logs.
- Redis client instrumentation.
- APM/exception trackers.
- Job workers, queue consumers, and batch refreshers.

A logging policy is never complete if you inspect only a Java controller.

## 10. Correlation IDs, MDC, and Context Propagation

Linking logs across Caffeine L1, Redis L2, and the database requires a correlation ID. **Correlation does not require userId or email.**

~~~text
traceId=6db...     requestId=req-opaque-...    cacheFamily=coursePublicV4
  -> l1 HIT / MISS
  -> redis HIT / TIMEOUT
  -> db fallback
~~~

### 10.1. Generate and Validate IDs at the Trust Boundary

If a client sends `X-Request-Id`, never log the raw string blindly without validating length, allowed characters, and encoding. A header with newlines or control characters enables log injection/log forging. Prefer server-generated IDs or headers normalized by a trusted gateway.

### 10.2. MDC Can Leak Across Requests

SLF4J MDC relies on thread-local context in common implementations. With thread pools, failing to clean up causes leaks:

~~~java
MDC.put("requestId", safeRequestId);
try {
    handleRequest();
} finally {
    MDC.remove("requestId");
}
~~~

A reused worker thread can retain the previous request's `requestId` or tenant metadata if uncleaned. That example also does not cover async/reactive propagation; for `CompletableFuture`, Reactor, or virtual threads, use framework-supported context propagation and test context lifecycles rather than assuming MDC propagates cleanly.

### 10.3. Never Store PII in MDC

~~~java
// Anti-pattern:
MDC.put("email", principal.getEmail());
MDC.put("authorization", token);
~~~

MDC is automatically attached to **every** log event emitted on that thread. Putting one sensitive field there multiplies across thousands of log lines, even when cache loggers themselves use allowlists.

### 10.4. Thread Context Does Not Replace Authorization

A `tenantAlias` inside MDC is strictly for log correlation, not an authenticated tenant ID for access control. Business code must read trusted security principals/request contexts; never read MDC values back to authorize access to cached DTOs.

## 11. Spring Boot and Spring Security: Log Safely Right at the Boundary

In Spring Web MVC, a filter/interceptor can record **end-of-request metadata only**:

~~~java
@Component
public final class SafeRequestLogFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeRequestLogFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {
        long start = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
            log.atInfo()
                .addKeyValue("event", "http_completed")
                .addKeyValue("method", safeMethod(request.getMethod()))
                .addKeyValue("routeGroup", routeGroup(request))
                .addKeyValue("status", response.getStatus())
                .addKeyValue("durationMs", elapsedMs)
                .log("Request completed");
        }
    }
}
~~~

This code is an **illustrative skeleton** requiring imports plus `safeMethod` and `routeGroup` implementations backed by a predefined allowlisted route table; never fall back directly to `request.getRequestURI()` for `routeGroup`. Inside a filter, handler mapping attributes may not yet be populated for all requests; mapping against a **fixed allowlist** avoids logging raw paths.

### 11.1. Never Enable Blanket Body Logging

`CommonsRequestLoggingFilter`, body-reading wrappers, debug logging middleware, and HTTP client wire logs can capture incoming JSON containing credentials/PII. If required for auditing a specific endpoint, restrict **route, environment, sampling, schema allowlist, and retention**; disable capture in production unless explicitly approved.

### 11.2. Error Handlers Must Not Echo Request Bodies

~~~java
@RestControllerAdvice
final class ApiErrorHandler {
    @ExceptionHandler(SerializationException.class)
    ResponseEntity<ProblemDetail> handle(SerializationException ex) {
        ProblemDetail p = ProblemDetail.forStatus(502);
        p.setTitle("Cache data could not be decoded");
        p.setDetail("Temporary backend error");
        // Never expose ex.getMessage(), raw keys, or values in responses.
        return ResponseEntity.status(502).body(p);
    }
}
~~~

This snippet assumes `SerializationException` is defined and matches your Spring version. Never return stack traces or raw Redis commands in HTTP problem details or error pages. Server-side logs should emit a controlled **error class/fingerprint + `traceId`** to aid debugging.

### 11.3. Spring Cache Abstraction Does Not Make Logs Safe Automatically

`@Cacheable`, `@CacheEvict`, and `RedisCacheManager` handle caching semantics; they do not stop applications from logging SpEL keys or parameter DTOs. A key expression like `key="#email"` still writes raw emails into Redis. Review key generators, logging inside custom cache interceptors/wrappers, and serializers.

### 11.4. Exception Messages Can Embed Values

A Jackson failure can cite field names, nested paths, partial input slices, or extra app state; a Redis client exception can include the key/command. **Never assume exception messages are safe.** Detailed stack trace logging may belong in a restricted channel, yet should stay out of general logs — test what your exact library versions actually embed in exceptions.

### 11.5. Spring `CacheErrorHandler` Receives Sensitive Arguments Too

Spring's `CacheErrorHandler` invokes callbacks on errors during cache GET, PUT, EVICT, and CLEAR whose signatures pass `key`, `value`, and `RuntimeException`. A global handler like:

~~~java
// Anti-pattern: raw key may contain email, value is a personal DTO.
log.warn("Cache failed, key={}, value={}", key, value, exception);
~~~

can turn a Redis outage into a log leak. Instead, log an approved `cacheFamily`, `operation`, `errorClass`, `durationBucket`, and safe `traceId`. **Policies for swallowing GET/PUT errors vs. surfacing EVICT errors** must be designed around correctness and resilience; omitting raw keys/values from logs does not excuse ignoring invalidation failures that leave permissions stale.

## 12. Redis Diagnostics: Know Which Commands Can Reveal Data

Redis admin commands and debug tools carry elevated access. Reference table:

| Tool/command | Risk | Safer alternative |
| --- | --- | --- |
| `GET key`/`MGET` | Displays raw cache value | UI shows metadata only, never values |
| `SCAN` | Lists key names that may embed PII | Scan within namespace/ACL, cap results, return aliases |
| `KEYS pattern` | Scans huge keysets and blocks server | Avoid in production; use indexes/generations |
| `MONITOR` | Streams live Redis commands holding keys/values/secrets | Never enable casually in production |
| `SLOWLOG GET` | May capture command arguments and key names | Restrict access/retention; check redaction behavior |
| `CLIENT LIST` | Client/IP/name metadata can be sensitive | Ops-only with explicit purpose |
| `MEMORY USAGE key` | Requires key; name may reveal identity | Aggregate sizes by family/bucket |
| `TTL`/`PTTL` | Remaining TTL for a key | Use opaque key handles, never echo raw keys |
| `INFO` | Server metrics and metadata | Restrict permissions; avoid indiscriminate sharing |
| `DUMP`/backups/RDB/AOF | Contains raw bytes across datasets | Protect on par with source DB via encryption/retention |

This describes risk, not authorization to run these commands in production. What Redis/clients record in slowlogs or debug output varies by version; always verify your exact tooling.

### 12.1. `SCAN` Does Not Make Key Names Safe

`SCAN` is safer than `KEYS` for bounded iteration, yet **it still returns raw key names**. An admin page fetching `SCAN` output and masking middle characters with CSS has already sent raw keys across the network to the browser. **Mask/aggregate on the backend before serializing responses**, and better yet, avoid querying raw key names when only statistics are needed.

### 12.2. `MONITOR` Is Especially Sensitive

`MONITOR` streams active commands, degrades performance, and exposes command keys/values. Never turn it on for routine hit-ratio debugging. Restrict it to break-glass procedures with an owner, time limit, isolated scope, and tight access control when strictly unavoidable; prefer metrics and sanitized sampling.

### 12.3. AOF/RDB/Backups Retain Data Already Deleted from Live Cache

`DEL` or TTL expiry does not instantly erase prior backups, snapshots, or logs. If a cache ever stored raw PII, review retention, backup lifecycles, data-deletion workflows, and key rotation. Never promise "deleting from Redis erases every copy."

### 12.4. Key Prefixes Are Not Access Control

`tenant:17:profile:...` organizes namespaces; it does not stop unauthorized access to keys under that prefix. Redis ACLs, network isolation, and application authorization must guard read paths; Redis ACLs constrain commands/key patterns yet lack full business entitlement context.

## 13. Metrics: Never Put PII in Labels

Anti-pattern:

~~~java
Counter.builder("cache_hit_total")
    .tag("email", studentEmail)
    .tag("key", redisKey)
    .register(meterRegistry)
    .increment();
~~~

This spreads PII into metrics backends while **multiplying cardinality by users/keys**. Even HMAC-hashed emails create per-user cardinality — masking does not fix the metric cost.

### 13.1. Recommended Labels

~~~java
Counter.builder("cache_lookup_total")
    .description("Cache lookup outcomes")
    .tag("cache_family", "studentProgressV4")
    .tag("tier", "redis")
    .tag("outcome", "HIT")
    .register(meterRegistry)
    .increment();
~~~

`cache_family` must be an approved name, never built directly from tenant/customer input. You can add `operation`, `error_class`, `region_class`, or `size_bucket` from a **strictly bounded set**.

### 13.2. Enforce a Cardinality Policy

~~~text
Allowed:
  cache_family ∈ {coursePublic, studentProgress, catalog, queryPage}
  tier         ∈ {l1, l2}
  operation    ∈ {get, put, evict}
  outcome      ∈ {hit, miss, error, rejected}

Not allowed:
  raw cache key, email, access token, userId, courseId (per-event)
  query text, full URL, exception message as label
~~~

Even if `courseId` is public, slapping millions of distinct `courseId` values into metric labels creates severe cardinality issues; **both privacy and performance** criteria apply.

### 13.3. Histograms and Exemplars

Histogram buckets work well for Redis RTT, cache payload sizes, and fallback durations. Some systems attach **exemplars** linking metrics to trace IDs; traces must also be sanitized because users viewing metrics may click directly into linked traces. Safe metric labels do not imply safe linked traces.

### 13.4. Hit Ratio Must Distinguish Outcomes

~~~text
HIT    = valid cached data used
MISS   = lookup succeeded with no matching entry
ERROR  = cache GET failed
BYPASS = request intentionally skipped cache per policy
~~~

Never log raw keys to debug hit/miss counts; rely on family/tier/outcome plus opaque `traceId`. If a handler treats Redis failures as misses, still increment a distinct `error` counter.

## 14. Trace Spans: Observe Latency Without Observing Private Data

A well-formed trace:

~~~text
Span: http GET /api/me/progress
  attributes:
    http.request.method = GET
    http.route = /api/me/progress
    cache.family = studentProgressV4
    cache.tier = redis
    cache.operation = get
    cache.result = hit
    cache.duration_ms = 7
  child: redis GET (without raw key/value)
  child: source query (when fallback)
~~~

Attributes like `cache.family`, `cache.tier`, and `cache.result` are **illustrative application-defined names**, not universal OpenTelemetry semantic conventions across all languages/agents. Check your target semantic convention version during implementation.

### 14.1. Java OpenTelemetry Example

~~~java
Span span = Span.current();
span.setAttribute("cache.family", "studentProgressV4");
span.setAttribute("cache.tier", "redis");
span.setAttribute("cache.operation", "get");
span.setAttribute("cache.result", "miss");
span.setAttribute("cache.duration_ms", 7L);
~~~

This assumes `io.opentelemetry.api.trace.Span` is imported and an active span exists. Never set `redis.key`, `cache.value`, `student.email`, or `authorization.token` attributes. When tracking hot keys, rely on **operation-level metadata** first; use user-level correlation only with an approved purpose, tight scope, and a dedicated HMAC domain.

### 14.2. Auto-Instrumentation Captures More Than You Think

Java agents and APM libraries can automatically record:

- HTTP request URLs and selected headers.
- Database statement text or bind parameters depending on configuration.
- Redis command names/statements/arguments depending on client and version.
- Exception messages and stack traces.
- Messaging attributes/baggage.

Never assume from a few clean `span.setAttribute` calls that **every child span is clean**. Audit agent version/config, test with synthetic canary secrets, and inspect **exported traces** in the collector/backend.

### 14.3. Never Record SQL Bind Params in Spans

~~~text
Wrong:  db.statement = SELECT ... WHERE email='learner@example.test'
Better: db.operation=SELECT, db.query.name=loadStudentProgress
~~~

Even SQL templates with placeholders can disclose sensitive table/column names and internal design. In APMs, prefer **query fingerprints/names** over raw SQL text where appropriate. Keep sensitive SQL out of traces readable by broad audiences.

### 14.4. Span Events and Errors

~~~java
Span.current().addEvent("cache_fallback_started");
Span.current().setAttribute("cache.failure_class", "TIMEOUT");
~~~

Never emit event messages holding `exception.getMessage()` or raw Redis keys. `recordException(ex)` may capture exception messages/stack traces depending on instrumentation; use it only in reviewed/redacted scopes, or record a sanitized error classification instead.

### 14.5. Sampling Rates Are Not Security Controls

Dropping trace sampling from 100% to 1% still leaks personal data into 1% of traces. When a secret appears, **a single captured sample is already a leak**. Sampling cuts volume; it never replaces redaction.

## 15. Baggage, Context Propagation, and Trace-Linked Data

OpenTelemetry baggage can travel across trust boundaries via HTTP/messaging headers depending on propagators. Placing emails, tokens, or roles into baggage spreads them into downstream services, proxies, and logs.

### 15.1. Never Put Raw Identities in Baggage

~~~text
Bad baggage:
  student.email = learner@example.test
  authorization = Bearer ...

Better:
  no user fields, only necessary trace context
~~~

If routing/tracing genuinely requires a tenant cohort, pass only a **trusted, canonical, non-sensitive class** with clear propagation bounds. Never use baggage as an authorization input.

### 15.2. Trace IDs Are Correlation Handles, Not Secrets

A `traceId` links logs and spans; it is **neither a credential** nor a permission grant to view trace contents. Still, quoting a `traceId` in a support ticket can point someone to related telemetry; protect the tracing backend with RBAC and retention, and avoid posting public trace URLs.

### 15.3. Never Copy Client-Supplied Span Attributes Blindly

An HTTP header like `X-Debug-Note` sent by a client could carry PII, secrets, or control characters. Never copy arbitrary headers into span events, metric labels, or logs. For debug flags, accept only allowlisted enums backed by validation and authorization.

### 15.4. Span Links Do Not Replace Permission Maps

A message consumer handling `CacheInvalidated` may link back to the producer trace. That link aids propagation-latency analysis, yet viewers of the consumer trace must not automatically gain visibility into all producer data. Restrict span attributes to operation/version/outcome rather than embedding event payloads on links.

## 16. Collectors and Observability Backends Must Also Be Protected

~~~mermaid
flowchart TD
    App["Spring / Redis client / APM agent"] --> Sanitize["Sanitize at source"]
    Sanitize --> Collector["Collector processors: filter/transform"]
    Collector --> Storage["Trace/log/metrics storage"]
    Storage --> RBAC["RBAC dashboards/search/API"]
    RBAC --> Users["Ops / security / support"]
    Collector -.-> Alert["Leak detection & policy monitoring"]
~~~

**Redaction at the source** comes first. Collector filtering is a second line of defense because unredacted secrets would otherwise cross networks, buffers, and pipelines before filtering runs. A dashboard "hiding a field in the UI" never removes raw values from underlying indexes/storage.

### 16.1. Pipeline Defense Design

- Export only allowlisted attributes/fields.
- Disable default request/response body capture.
- Cap string lengths and sanitize control characters.
- Run regex/classifiers as a second line for secret-prone fields.
- Enforce transport TLS, encryption at rest, and exporter secret management.
- Restrict query/export permissions and block public share links.
- Set retention/backup/deletion policies matching data sensitivity and regulations.

### 16.2. Collector Redaction Does Not Fix Already-Exported Logs

Turning on a collector filter today affects future logs only — if an earlier release leaked emails over the past 7 days, plan remediation for **indexes, copies, exports, backups, object storage, and dashboard caches** already holding them.

### 16.3. Never Paste Raw Secrets in Tickets as Proof

An incident ticket saying "leaked token was eyJ..." spreads the secret across ticketing systems, email, and chat. Record approved fingerprints, timestamps, route families, `traceId`s, and leaked field descriptions; rotate/revoke exposed credentials per runbook without copying raw values.

### 16.4. Keep Error Reports Actionable

Sanitization does not mean "delete everything useful." Operational diagnostics still need:

~~~text
cache.family, tier, operation, outcome, duration bucket
connection pool status, Redis cluster error class
serializer schema version, payload-size bucket
opaque event ID, source revision, invalidation lag
traceId, request route template, service version
~~~

Combine allowlists with a clear error taxonomy to debug cleanly without raw keys or values.

## 17. Cache Admin Pages Are Data Access Interfaces

An `/admin/cache` dashboard provides genuine utility: hit/miss ratios, Redis latency, entry counts per family, TTLs, memory, and scoped invalidation controls. Yet the moment it displays **raw keys or values**, it becomes a **data access surface** exposing user data that support staff may lack authorization to inspect directly.

### 17.1. Progressive Visibility Levels

| Level | Permitted to display | Must NOT display |
| --- | --- | --- |
| Overview (default) | Cache family, tier, hit/miss, p95, error rate, memory | Specific keys/values |
| Group diagnostics | TTL buckets, payload size buckets, namespace revision, sample counts | PII/tokens/raw JSON |
| Controlled metadata query | Opaque handle, TTL, size, schema version, state | Raw key if containing identifiers |
| Special break-glass | Purpose-approved, time-limited fields only | Raw secrets/credentials by default |

A cache UI rarely needs a "View raw value" button at all. When support genuinely needs profile details, use the **authorized business application** with object-level permissions, auditing, and masking rather than dumping Redis bytes.

### 17.2. Designing a Metadata-Only Screen

~~~text
Cache diagnostics — tenant scope: [authorized tenant]

Family             Tier    Hit %   Errors   TTL buckets    Size buckets
studentProgressV4  Redis   92.3    0.1%     0-30s/30-60s   1-4KiB
coursePublicV4     Caff.   98.1    0.0%     0-10s/10-60s   <1KiB

Selected sample (opaque diagnostic handle):
  cacheFamily: studentProgressV4
  state: PRESENT
  ttlRemainingBucket: 30-60s
  payloadSizeBucket: 1-4KiB
  schemaVersion: 4
  sourceRevision: 43

No raw key or value displayed.
~~~

Numbers above are illustrative. A sample handle must never let the client reverse-engineer the raw cache key; generate handles server-side bound to the support session, short TTL, and authorized scope. Never ship the full Redis key into the DOM and hide it via CSS.

### 17.3. Metadata Itself Can Be Sensitive

A short remaining TTL on a specific permission key, invoice cache count for a tiny tenant, or timing of a token revocation can still reveal activity. Metadata pages must check **tenant/region scopes** and may return only **thresholded aggregates**, disallowing individual key enumeration without justified purpose.

## 18. RBAC/ABAC for Administrative Features

A single `ADMIN` role is almost always overly broad. Split capabilities:

| Capability | Example role | Permission |
| --- | --- | --- |
| `CACHE_METRICS_READ` | Tier-1 SRE/support | View non-PII aggregations |
| `CACHE_METADATA_READ` | Approved SRE | View metadata within authorized scope |
| `CACHE_INVALIDATE_SCOPED` | On-call with ticket | Invalidate a specific family/scope |
| `CACHE_EXPORT_AGGREGATES` | Operations analytics | Bounded aggregate exports |
| `CACHE_DEBUG_BREAK_GLASS` | Security+on-call approved | Special short-lived diagnostics |
| `CACHE_ADMIN_POLICY_EDIT` | Infra owner | Modify TTL/limits via change workflow |

Enforce permissions **at backend APIs**, not merely by hiding buttons in the frontend. Any caller can hit HTTP endpoints directly regardless of UI visibility.

### 18.1. Tenant, Region, Purpose, and Time Window

Beyond roles, enforce ABAC conditions:

~~~text
allow(action, actor, target):
  actor authenticated
  AND actor has specific capability
  AND target.tenant belongs to actor.authorizedTenants
  AND target.region is permitted
  AND purpose/ticket is approved where required
  AND temporary access has not expired
~~~

This is **policy pseudocode**, not a full rule engine. Never pull `target.tenant` from a query string and trust the caller owns it. Verify scope from the authenticated principal and entitlement authority.

### 18.2. Broad Access During Incidents Must Remain Exceptional

Break-glass controls:

- Require an incident ticket, explicit justification, approver, and expiration.
- Support MFA/step-up authentication where appropriate.
- Audit every action **without recording viewed raw secrets**.
- Expire automatically and undergo post-incident review.
- Never grant `GET any key` by default simply because an engineer is an SRE.

Never abuse break-glass access to bypass consent/retention rules or read data outside job scope.

## 19. Spring Security for Cache Admin APIs

Example endpoint returning **aggregates only**:

~~~java
@RestController
@RequestMapping("/admin/cache")
public final class CacheAdminController {
    private final CacheOpsQueryService queryService;

    public CacheAdminController(CacheOpsQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/summary")
    @PreAuthorize("hasAuthority('CACHE_METRICS_READ')")
    public ResponseEntity<CacheSummaryDto> summary(
            Authentication authentication) {
        CacheSummaryDto dto =
            queryService.summaryForAuthorizedScope(authentication);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(dto);
    }
}
~~~

`CacheOpsQueryService` and `CacheSummaryDto` must be defined by the app and must never embed raw keys or values. `@PreAuthorize` requires Spring Method Security to be properly enabled; if method interception is inactive, the annotation provides zero protection. Test endpoints through the real security filter chain and API gateway.

### 19.1. Per-Request Object-Level Authorization

Capability-level `@PreAuthorize` alone does not prove permission to inspect **tenant 17**. When adding `/admin/cache/tenants/{tenantId}`, verify tenant-level authorization, region, and purpose in the service. Never fetch the Redis key first and check access afterward; that can leak key existence via timing or status codes.

### 19.2. HTTP Cache Headers Protecting Admin Pages

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
~~~

`private, no-store` prevents storage in compliant HTTP caches. It **does not automatically purge** Service Worker Cache Storage, frontend memory state, screenshots, or exported files; manage those separately. Never put `public, max-age` on admin responses simply because they use GET.

### 19.3. Invalidation Must Use Protected POST/DELETE Endpoints

Never create a GET `/admin/cache/clearAll` endpoint with side effects. Cookie-authenticated admin UIs require CSRF protection, authentication/authorization, rate limits, confirmation, and auditing. Never accept arbitrary `*` patterns to wipe all of Redis.

### 19.4. Never Return Stack Traces to Callers

On Redis timeouts or key decode errors, return a sanitized problem response carrying a request/incident reference — never PII-bearing key names, internal Redis hosts/ports, or serialized payloads. Detailed diagnostics for SREs belong in access-controlled observability channels.

## 20. Safe Metadata API Patterns and What to Avoid

A clean DTO:

~~~java
public record CacheEntryMetadataDto(
    String diagnosticHandle,
    String cacheFamily,
    String tier,
    String state,
    String ttlBucket,
    String payloadSizeBucket,
    int schemaVersion
) {}
~~~

Notice there is no `String rawKey`, `Object rawValue`, or `String serializedJson`. **The DTO is the allowlist.**

### 20.1. Diagnostic Handles: Neither Passwords Nor Public IDs

~~~text
server:
  handle = unpredictable random token
  map handle -> authorized cache operation context
  TTL = short, bound to actor/session/ticket

client:
  receives handle and metadata only
  cannot convert handle to arbitrary Redis key
~~~

If a handle permits reading metadata or deleting entries, it is a **capability-like reference** that must be protected from leakage and replay. Never place it in URL query strings logged by access logs, and never treat the handle as sole authorization: **verify actor and scope on every use**.

### 20.2. Never Accept Raw Redis Keys from Clients

Anti-pattern:

~~~java
@GetMapping("/entry")
public String get(@RequestParam String redisKey) {
    return stringRedisTemplate.opsForValue().get(redisKey);
}
~~~

This allows arbitrary key enumeration/cache dumping and cross-tenant leaks. Even adding `@PreAuthorize("hasRole('ADMIN')")` is **insufficient** if admins are not permitted to view personal data. Never expose generic lookup endpoints like this to support.

### 20.3. Server-Side Mapping Avoids Returning Raw Keys

Instead:

~~~text
Client: selects "studentProgressV4" and authorized tenant
Server: verifies capability, enforces scope
Server: queries bounded aggregate Redis/client metrics
Server: issues opaque handle if sampling a single entry
Server: returns metadata DTO, never raw value
~~~

Without a safe index, never run `SCAN MATCH *` on every page load. Cache admin UIs should be engineered to serve metadata without introducing dangerous Redis workloads.

### 20.4. Key-Prefix Queries Do Not Replace Access Control

Support staff cleared for tenant A must not query `tenant=B` to scan keys. The API must derive scope from server-side policy/entitlements rather than trusting client-supplied prefixes. Even returning only "exists / not exists" can reveal account existence.

## 21. XSS, Browser State, and Exports from Admin Pages

Admin UIs transform Redis metadata into **HTML**, CSV, or JSON downloads, introducing attack and leak paths beyond backend permissions.

### 21.1. Never Render Raw Keys/Values with `innerHTML`

A cache key or value might hold user-controlled strings:

~~~text
<img src=x onerror=alert(1)>
~~~

This is an **illustrative XSS payload string**, not code to execute. Unescaped DOM injection executes scripts inside the admin session. **Server-side allowlists/metadata-only DTOs + auto-escaping frontends + CSP** form defense in depth. Never pass untrusted data to `dangerouslySetInnerHTML`.

### 21.2. Content Security Policy Does Not Replace Escaping

CSP softens impact for certain XSS vectors, yet never makes raw HTML injection safe. Use context-appropriate escaping (text, attributes, URLs, JS), avoid rendering Redis values in the DOM, and forbid arbitrary cached HTML on admin screens.

### 21.3. CSV Formula Injection

If an exported raw key starts with `=`, `+`, `-`, or `@`, spreadsheet tools may evaluate it as a formula in some contexts. For permitted exports, apply **CSV injection mitigation**, field allowlists, output encoding, and viewer testing. Safer still: **export aggregates only**, never raw keys or values.

### 21.4. Screenshots, Clipboards, and Browser Autofill

A "Copy raw value" button leaks personal data straight into clipboards, tickets, email, and chat. Avoid adding it merely for convenience; any truly approved use must be governed as an **audited, scoped, retention-bounded data export**. Never stash tokens or PII in `localStorage` just so support tabs reload smoothly.

### 21.5. Service Worker / Offline Caches

An admin PWA caching all GET responses cache-first can keep Admin A's responses in Cache Storage and show them to Admin B after an account switch. Disable generic offline caching for admin APIs, clear frontend caches/state on logout/account switch, and enforce backend authorization on every request.

## 22. Auditing: Record Actions, Never Payloads

An audit event structure:

~~~json
{
  "event": "cache_admin_metadata_viewed",
  "actorRef": "staff-opaque-42",
  "capability": "CACHE_METADATA_READ",
  "cacheFamily": "studentProgressV4",
  "scopeClass": "approved-tenant",
  "purposeRef": "INC-2026-0007",
  "outcome": "ALLOW",
  "occurredAt": "2026-12-05T09:00:00Z"
}
~~~

`actorRef` should be an access-controlled internal staff identifier or audit-domain alias; audits may need to trace back to the acting staff member under organizational policy. Never log raw Redis values, PII-bearing keys, or API tokens.

### 22.1. Log Denials and Mutations Alike

~~~text
cache_admin_access_denied
cache_admin_metadata_viewed
cache_admin_scoped_invalidation_requested
cache_admin_scoped_invalidation_completed
cache_admin_export_approved
cache_admin_export_denied
cache_admin_break_glass_started
cache_admin_break_glass_expired
~~~

Depending on your threat model, avoid logging rejected parameters that might carry sensitive raw keys. Log normalized error classes and scopes rather than cloning whole HTTP requests into audits.

### 22.2. Audit Tamper Resistance and Retention

Audit logs require segregated write/delete permissions, synchronized clocks, tamper detection, appropriate retention, and security/compliance access workflows. Viewing metrics must not grant authority to delete administrative history.

### 22.3. Avoid Self-Leaking Through Excessive Audit Detail

An audit line reading "Staff X viewed record email=learner@example.test" leaks that email to everyone cleared to read audit logs. Record the purpose and an opaque object reference, allowing authorized investigators to resolve source details only when necessary.

## 23. Governing Invalidation Without Exposing Raw Keys

A cache admin UI can still invalidate by **business intent** instead of demanding raw Redis keys:

~~~text
POST /admin/cache/invalidate-course-public
body: { "tenantScopeId": "authorized-scope-handle",
        "courseId": 735,
        "reasonCode": "PUBLISH_CORRECTION" }
~~~

The endpoint must enforce:

- Admin authentication and tenant/course/action authorization.
- Strict input validation and scope bounds, rejecting arbitrary wildcards.
- Idempotency on retries.
- Operation auditing with reason code and ticket.
- After-commit/outbox ordering when tied to DB mutations.
- Rate limits and load shedding to avoid invalidation storms.

Never return raw Redis keys or values to the browser just to issue `DEL`. The backend resolves namespaces/keys via a **reviewed key factory**.

### 23.1. Previews Before Invalidating

When operators ask "how many entries will this drop," return an **estimated count bucket or scope summary** rather than dumping every key. Wildcard invalidations spanning multiple tenants or session keys must be blocked by policy; never offer "clear all Redis" for routine cache issues.

### 23.2. Watch for Races and Stale Fills

Even after `DEL` succeeds, a concurrent loader reading stale source data can `PUT` the old value back; enforce version/generation fencing. Security does not end at hiding raw keys — stale cached permissions can re-enable revoked access.

### 23.3. Honest Status Reporting

Never tell the UI "Cleared across the entire system" when only Redis L2 deleted the key while Caffeine L1 across other JVMs hasn't received the event. Report queued/applied/propagating status honestly based on actual tier measurements, and maintain a failure runbook.

## 24. Retention, Third-Party Access, and Copy Lifecycles

A 120-second cache TTL **does not give logs or traces storing that value a 120-second TTL**. Logs live for months; snapshots and exports sit even longer in object storage. Once a token enters a log event, observability retention becomes a distinct security problem.

### 24.1. Separate Retention by Surface

| Surface | What to specify | Risk |
| --- | --- | --- |
| Redis data cache | TTL/eviction, backups | PII persisting inside snapshots |
| Caffeine | Heap/GC, core dumps | Memory dumps holding private DTOs |
| Application logs | Event retention, indexes, exports | Raw tokens/PII on misconfiguration |
| Tracing | Span retention/sampling, exception attrs | Traces correlating accounts |
| Metrics | Label retention, exemplars | High-cardinality identifiers |
| Admin exports | Ownership, expiry, download ACLs | Out-of-scope data inside CSVs |
| Support tickets | Attachment retention | Pasted screenshots and log snippets |
| Backups/archives | Restore tests, deletion/rotation | Old copies surviving live deletion |

Set retention by purpose, legal/compliance rules, and data-subject rights; never conflate cache TTL with observability storage retention.

### 24.2. Once Emitted Outside, Data Is Hard to Claw Back

Deleting a log event from the live index rarely wipes earlier exports, backups, vendor copies, or screenshots. Therefore **not emitting raw secrets in the first place** gives far more leverage than trying to "scrub everything" after an incident.

### 24.3. Vendor Boundaries

When shipping logs/traces to APM or observability vendors, verify storage region, processing permissions, transport encryption, access policies, retention, deletion/export controls, and data processing agreements where required. Never assume "this is just telemetry" so personal data rules do not apply.

### 24.4. Core Dumps and Profiling

Heap dumps can retain **Caffeine cached DTOs**, tokens, and runtime secrets. Protect them with ACLs, encryption, short retention, and strict external-sharing bans. Never attach production heap dumps to public tickets. Profiling/diagnostic captures also warrant review since stack/allocation frames can capture identifiers.

## 25. Testing "No Data Leaks" Against Actual Outputs

A unit test checking `redact(email)` returns `***` is insufficient. Data can escape **before redaction runs** or through another logger/agent entirely. Use **synthetic, unique, harmless canary values** and inspect outputs across every supported sink.

### 25.1. Canary Identifiers

~~~text
FAKE_EMAIL = canary-learner-27@example.invalid
FAKE_ACCESS_TOKEN = FAKE_BEARER_TOKEN_NO_PRIVILEGE_27_XYZ
FAKE_PHONE = +999000000000
FAKE_CACHE_VALUE = PRIVATE_PROGRESS_CANARY_27
FAKE_TENANT = sample-tenant-27
~~~

These strings are **not real credentials**; `.example.invalid` illustrates non-routable test domains. When testing live staging environments, use authorized synthetic users and fixtures rather than copying any real production account as a canary.

### 25.2. Output Sinks to Capture and Assert

~~~mermaid
flowchart TD
    Test["Synthetic cache operation"] --> App["Spring app"]
    App --> Logs["Capture application logs"]
    App --> Traces["In-memory tracing exporter"]
    App --> Metrics["MeterRegistry test"]
    App --> Admin["MockMvc/API test"]
    App --> Redis["Test Redis/diagnostics"]
    Logs --> Scan["Assert: no forbidden canaries"]
    Traces --> Scan
    Metrics --> Scan
    Admin --> Scan
    Redis --> Scan
~~~

Do not **automatically dump Redis values** in production tests; isolated test suites can verify key shapes and ciphertext schemas safely. The goal is verifying sensitive data never reaches sinks where it is forbidden.

### 25.3. Raw Substring Matching Alone Is Insufficient

A canary can appear URL-encoded, Base64-encoded, JSON-escaped, hex-encoded, case-folded, or wrapped inside a nested exception. Combine:

- **Schema allowlist** checks on logs, spans, and admin DTOs.
- Scanning test outputs for raw canaries plus common encodings.
- Reviewing newly introduced sinks/agents upon dependency upgrades.
- Inspecting collector pipelines post-transformation.
- Exercising success, miss, timeout, decode failure, and exception paths.

Never claim a single regex proves zero leaks. Combine static review, schema enforcement, and end-to-end tests.

## 26. Java/Spring Testing Examples

### 26.1. Allowlist Projection Test

A helper retaining only approved fields:

~~~java
public final class SafeCacheTelemetry {
    private static final Set<String> ALLOWED = Set.of(
        "event", "cacheFamily", "tier",
        "operation", "outcome", "durationMs", "sizeBucket");

    public static Map<String, Object> project(
            Map<String, Object> candidate) {
        Map<String, Object> out = new LinkedHashMap<>();
        ALLOWED.forEach(k -> {
            if (candidate.containsKey(k)) {
                out.put(k, candidate.get(k));
            }
        });
        return Map.copyOf(out);
    }
}
~~~

This is a **field-name filter**, insufficient on its own without validating **types and allowed value sets** for retained fields. For instance, raw input passed into `cacheFamily` or an exception message passed into `outcome` would still slip through. Production code should use typed enums/DTOs and constraints rather than passing arbitrary maps to `project`.

### 26.2. Typed Events Are Safer Than Arbitrary Maps

~~~java
public record CacheLookupEvent(
    CacheFamily family,
    CacheTier tier,
    CacheOutcome outcome,
    long durationMillis,
    PayloadSizeBucket sizeBucket
) {}

public enum CacheTier { L1, L2 }
public enum CacheOutcome { HIT, MISS, ERROR, BYPASS }
public enum PayloadSizeBucket { NONE, SMALL, MEDIUM, LARGE }
public enum CacheFamily {
    COURSE_PUBLIC_V4,
    STUDENT_PROGRESS_V4,
    CATEGORY_TREE_V4
}
~~~

Enums bound cardinality and make passing raw keys or PII into events much harder. When a JSON encoder serializes records, verify **field names** and confirm no sensitive request context/MDC is injected automatically elsewhere.

### 26.3. JUnit Projection Test

~~~java
@Test
void neverExportsUnknownFields() {
    Map<String, Object> candidate = Map.of(
        "event", "cache_lookup",
        "cacheFamily", "studentProgressV4",
        "tier", "redis",
        "outcome", "HIT",
        "email", "canary-learner-27@example.invalid",
        "redisKey", "student:canary-learner-27@example.invalid",
        "cacheValue", "PRIVATE_PROGRESS_CANARY_27");

    Map<String, Object> safe = SafeCacheTelemetry.project(candidate);

    assertEquals("HIT", safe.get("outcome"));
    assertFalse(safe.containsKey("email"));
    assertFalse(safe.containsKey("redisKey"));
    assertFalse(safe.containsKey("cacheValue"));
}
~~~

This assumes JUnit 5 imports and the helper above. It proves field filtering **within the helper**, not across HTTP access logs, Redis command traces, or tracing agents.

### 26.4. Log Appender Integration Test

In Spring/Logback tests, attach a temporary `ListAppender` to target loggers while running use cases with synthetic PII:

~~~text
1. Attach test appender to cache adapter logger.
2. Execute cache GET with synthetic user and synthetic value.
3. Collect formatted messages, structured key-value pairs, MDC,
   and throwable output produced by the real encoder.
4. Assert no canary strings appear.
5. Detach appender in finally block to avoid polluting other tests.
~~~

Checking only `ILoggingEvent.getFormattedMessage()` can miss `getKeyValuePairs()` or exception proxies added by JSON encoders. Test the **final serialized event** produced by a production-like encoder config.

### 26.5. OpenTelemetry In-Memory Exporter Test

Tracing tests can wire `InMemorySpanExporter`, exercise cache adapters, and inspect finished spans:

~~~text
Inspect:
  span name
  attributes
  events (event name + attributes)
  status/exception info
  links if present

Forbidden:
  raw user email
  raw Redis key/value
  Authorization/Cookie/Set-Cookie
  full query string with PII
~~~

Testing manual spans **is incomplete** if production runs a Java auto-instrumentation agent disabled in unit tests. Add E2E smoke tests in a production-like environment using the same agent, exporters, and collector processors with synthetic canaries.

### 26.6. `MockMvc` Test for Admin APIs

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CacheAdminSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void metadataSummaryRequiresCapability() throws Exception {
        mvc.perform(get("/admin/cache/summary")
                .with(user("operator")
                    .authorities(new SimpleGrantedAuthority(
                        "CACHE_METRICS_READ"))))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")))
            .andExpect(jsonPath("$.rawKey").doesNotExist())
            .andExpect(jsonPath("$.rawValue").doesNotExist());
    }
}
~~~

This example requires Spring Security Test, JUnit 5, Hamcrest, JSONPath, and appropriate bean fixtures. Real tests must **assert the entire allowlisted JSON schema** rather than checking only `rawKey`/`rawValue` field names, since a developer could rename them to `key`, `serialized`, or `payload`. Add tests verifying unauthorized users get `403`/redirect per contract, alongside cross-tenant and cross-region checks.

### 26.7. Testing HTML/CSV Exports

Frontend and API tests should confirm:

- Raw Redis keys never appear in HTML source, DOM attributes, network payloads, or hydration state.
- Masking is never purely CSS `display:none`.
- CSV contains strictly allowlisted fields, zero raw tokens/user IDs, and formula-injection protection.
- Admin APIs return `Cache-Control: private, no-store`.
- Service Workers never cache admin responses.
- Logout/account switches purge frontend state and block viewing prior admin data.

## 27. End-to-End Leak Testing Matrix Across the Pipeline

| Scenario | Test data | Expectation |
| --- | --- | --- |
| Redis key generated from email | Synthetic email | Key holds only opaque alias/valid scope |
| Plain hash of guessable ID | Email dictionary | Never treat SHA256(email) as anonymous |
| HMAC rotation | Old/new HMAC keys | No key mix-up; mapping never logged |
| Cache GET HIT | Private synthetic DTO | Log events contain no DTO/`toString()` |
| Cache MISS | Source query by student ID | Logs expose no raw ID or SQL bind params |
| Redis timeout | Exception carrying key/host | Safe error class only, no raw message |
| Jackson decode error | Synthetic payload with PII | Never dump input JSON to logs/traces |
| `@Cacheable` SpEL key | Email parameter | Never generates raw-email Redis key |
| Cache evict failure | Old/new tenant scope | Audit action without raw key |
| MDC cleanup | Two requests on same worker thread | Zero tenant/email/context carryover |
| Async propagation | `CompletableFuture`/Reactor | No unintended sensitive MDC propagation |
| HTTP access log | URL with fake email | Gateway/app strips/omits full query |
| Auth headers | Fake `Authorization`/`Cookie` | Appears in zero observability sinks |
| Response headers | Fake `Set-Cookie`/signed `Location` | Absent from traces/error payloads |
| Micrometer labels | Million simulated subjects | Strictly bounded family/tier/outcome labels |
| Trace Redis command | GET synthetic private key | Span omits key and value |
| OpenTelemetry baggage | Client-sent fake credential | Never propagated in baggage |
| Auto-instrumentation | Java agent active | Collector retains no raw bodies/keys |
| Exception recording | Error message containing canary | Raw exception details never exported |
| Admin unauthorized | Support role missing capability | Rejected by backend |
| Admin cross-tenant | Operator A requests tenant B | No sensitive enumeration/counts leaked |
| Admin metadata response | Summary/handle query | Strictly approved DTO fields |
| Admin HTML | Key containing HTML payload | Zero DOM XSS |
| Admin export | Key starting with formula prefix | No formula injection or raw key |
| Admin CSRF | Cross-site POST invalidate | Blocked by CSRF controls |
| Cache clear operation | Broad wildcard request | Validated/scoped/rate-limited |
| Browser cache | Admin `200` response | `private, no-store`; zero shared cache |
| Service Worker | Offline/admin GET | Admin responses never cached |
| Break-glass | Approved ticket with expiry | Audited and auto-expiring |
| Log vendor | Forwarding pipeline | TLS/RBAC, compliant region and retention |
| Retention change | Expired log/trace exports | Copies/backups handled per policy |
| Heap dump | Cached private DTO | Never shared via support tickets |

### 27.1. Test Against Contracts, Not String Search Alone

If tests search only for raw email strings, Base64-encoded tokens or JSON-escaped payloads slip right past. Combine **schema tests**, multi-encoding canary variants, and instrumentation audits — especially whenever upgrading Spring Boot, Redis clients, Logback encoders, Micrometer, or OpenTelemetry Java agents/collectors.

### 27.2. Role Checks Without Object Scope Are Insufficient

A `hasRole('ADMIN')` check allowing page access does not prove the operator belongs to the right tenant or region. Verify:

~~~text
Operator A scoped to tenant 17.
A inspects tenant 17 -> allowed metadata only.
A inspects tenant 18 -> DENIED, without leaking existence or size.
Unauthenticated -> DENIED.
Expired break-glass -> DENIED.
~~~

### 27.3. Never Use Production Secrets in Tests

Canary tokens must be **synthetic and inert**; production-like tests must use authorized test tenants and accounts. Never paste real access tokens into tickets, test scripts, CI logs, or screenshots just to prove a redactor works.

## 28. Responding Once PII/Tokens Are Found in Logs or Traces

Suppose synthetic monitoring flags Bearer-token-like strings inside traces for `/api/me/progress`. You have two duties: **stop further spread** and **address existing copies**.

### 28.1. Detect and Contain

~~~text
1. Notify security/privacy/incident owners.
2. Confirm leaked field categories via safe metadata;
   NEVER copy raw tokens into tickets or chat.
3. Trace the source:
   cache key, structured logs, exceptions, APM agent, admin export?
4. Identify affected sinks, forwarders, and retention windows.
5. Apply temporary access restrictions on logs/traces if needed.
~~~

### 28.2. Stop the Leak Source

- Disable faulty payload/body/command capture via configuration immediately.
- Deploy allowlisted logging/tracing and verify with canary tests.
- Disable raw-value/debug admin endpoints if they are leaking data.
- Cut forwarding/exports to unapproved sinks if necessary.
- Avoid wiping essential audit evidence before aligning with the incident owner.

### 28.3. Handle Credentials Differently from PII

When **live credentials** land in uncontrolled stores, assess and execute **revocation/rotation** per runbook; wiping logs without rotating exposed credentials leaves risk active. For PII, perform privacy impact assessments and follow applicable notification/deletion/retention obligations rather than assuming identical procedures apply to every case.

### 28.4. Clean Up Existing Copies

~~~text
Log indexes and object storage
Trace storage / APM / error trackers
Collector queues and retry buffers
Saved searches/dashboards/alerts
CSV exports, emailed reports, support attachments
Backups subject to lifecycle and legal-hold rules
Managed browser/admin caches and screenshots
~~~

Deletion/recovery must follow authorized processes; never promise all copies vanish instantaneously. Where legal holds or evidence-preservation orders exist, coordinate with owners rather than unilaterally deleting records.

### 28.5. Close Incidents Through Tests and Prevention

Post-fix:

1. Reproduce with **synthetic canaries**, never real data.
2. Verify live application logs and exported spans/metrics are clean.
3. Verify admin HTTP responses, DOM, and exports contain zero raw identifiers.
4. Review and tighten retention, RBAC, and dashboards.
5. Add CI/CD regression tests covering future library upgrades.
6. Write the postmortem/root-cause analysis and update data inventories.

Never mark an incident closed simply because logs on one pod stopped showing tokens; verify all other sinks and historical copies.

## 29. Safe Rollout Process for Observable Cache Systems

### Phase A — Inventory

List all cache families:

~~~text
coursePublicV4
studentProgressV4
tenantConfigV3
permissionDecision
sessionState
queryPageV4
~~~

For each family, document **owner, data/scope, key schema, serializer, TTL, authorization, log/trace instrumentation, admin exposure, and retention**. Public data caches need different observability boundaries than permission or session state.

### Phase B — Design Schemas and Policies

1. Cache only authorized data; omit unnecessary secrets from values.
2. Keys carry tenant/projection/schema and opaque aliases for sensitive identifiers.
3. Log/trace schemas use typed enums and allowlists; never pass raw keys/values.
4. Admin APIs return metadata and aggregates only, gated by capability + scope.
5. Enforce retention, RBAC, and transport protection across collectors, backends, and exports.

### Phase C — Pre-Rollout Testing

1. Run unit tests for sanitizers and typed telemetry events.
2. Run integration tests for Redis GET, timeouts, decode errors, and invalidation.
3. Capture app logs via the real encoder and traces via auto-agent settings.
4. Test `MockMvc`/security and E2E admin UIs per role.
5. Inspect logs/traces at the **final backend**, not stdout alone.
6. Inject synthetic credentials/PII across requests, cache values, and exceptions.

### Phase D — Canary and Rollback

Canary one synthetic tenant/route with sampling and capped log levels; monitor latency, cardinality, parse errors, `RedactionFailed` alerts, and leak checks. Keep fast switches to turn off debug capture or diagnostic endpoints immediately on error. Code rollbacks must never silently re-enable prior raw-logging pipelines; keep security configs independently owned.

### Phase E — Periodic Reviews

Whenever adding a cache family, DTO field, admin capability, Redis client upgrade, Logback encoder, or OpenTelemetry agent, review **where new data could surface** instead of checking cache hit ratio alone. Observability security is ongoing engineering work, not a one-off checklist.

## 30. Case Study: A Redis Debug Page Exposes Student Profiles

An online learning platform runs:

- 12 Spring Boot instances, Caffeine L1 30s TTL, Redis Cluster L2 120s TTL.
- `studentProgressV4` holds keys per user and course; `coursePublicV4` holds public data.
- `StudentProgress` includes email, course ID, completion percent, and last active timestamp.
- Previously, keys were `progress:{email}:{courseId}` storing JSON values.
- Redis client debug logging was turned on in production to investigate timeouts.
- `log.info("cache miss key={} value={}", key, progressDto)` ran inside a service.
- Auto-instrumentation captured query strings and exception messages.
- A Micrometer tag `userId` tracked per-learner hit ratios.
- `/admin/cache/entries?pattern=*` called Redis `SCAN` and returned keys + values.
- The frontend hid emails with CSS while the JSON API still returned raw emails.
- Role `SUPPORT` could open the cache admin page for **every tenant**.
- An employee exported keys to CSV and attached the file to a support ticket.
- After discovery, the team edited only the CSS and changed the log message to `"cache failed"` while still passing the exception object.

Security review found synthetic emails and fake tokens across Redis command traces, logs, trace backends, metric tags, admin HTTP responses, and CSV exports.

### 30.1. Questions

1. Name at least **eight distinct leak paths** in this architecture.
2. Why does hiding text via CSS fail to protect data from DevTools or API clients?
3. Why is `SHA256(email)` inside keys still insufficient for guessable identifiers?
4. How should `studentProgressV5` keys separate tenant/user/course/schema without storing raw emails?
5. Does `HMAC(email)` make keys public and allow skipping authorization?
6. Design a log event for Redis GET timeouts emitting no keys, values, or exception messages.
7. Which fields belong in Micrometer labels, and which must be excluded?
8. What auto-instrumentation captures should be disabled or reconfigured in OpenTelemetry?
9. Why does dropping trace sampling to 1% fail to resolve the incident?
10. What DTO should the cache admin UI return, and should support access be scoped by tenant/purpose?
11. When support needs to invalidate an entry, must the browser submit the raw Redis key?
12. Why is `Cache-Control: private, no-store` helpful yet insufficient to safeguard frontend state or CSVs?
13. What steps are required for logs/traces already holding data and potentially active tokens?
14. Propose at least **ten test cases**, **eight operational signals**, and a rollback plan.

### 30.2. Suggested Answers

**1.** Raw emails in Redis keys; `toString()`/JSON results in logs; Redis command debug/SLOWLOG/diagnostics; full URI queries in access logs/traces; exception messages in spans/logs; `userId` metric tags; admin JSON API returning raw keys/values; CSV exports and support tickets; browser state/Service Workers; and backups/tracing vendors are all active exposure channels. Data spreads broadly without any database authorization bug.

**2.** CSS changes visual **presentation** only, never the bytes sent by the server. Browser DevTools, proxies, view-source, JS runtime state, and saved responses still carry the email. Strip sensitive fields in backend serializers/DTOs and authorize callers before fetching metadata.

**3.** Emails and phone numbers are vulnerable to dictionary guesses. Plain SHA256 lacks a secret key, letting attackers hash candidate lists and match log entries. Keyed HMAC with domain separation reduces this risk, though linked aliases still do not equate to complete anonymization.

**4.** For example, `student-progress:v5:tenantAlias=HMAC_T(tenant):subjectAlias=HMAC_S(tenant|student):courseAlias=opaqueId:rev=43`. Enforce normalization, versioning, HMAC key rotation, source versions/invalidation, and proper business scopes; if `courseId` itself can reveal privacy details, encode it into a purpose-scoped opaque alias too.

**5.** No. HMAC provides a safer key alias only. The cached value remains personal data; authorized Redis clients/admins could still inspect values; and the application must enforce tenant, user, course access, freshness, and revocation checks on every cache hit path.

**6.** Emit `event=cache_error`, `cacheFamily=studentProgressV4`, `tier=redis`, `operation=GET`, `errorClass=TIMEOUT`, `durationBucket=10-20ms`, `fallback=BOUNDED_SOURCE`, and an opaque `traceId`. Omit raw keys, payloads, emails, tokens, and arbitrary exception messages.

**7.** Limit labels to cache family, tier, operation, outcome, error class, region class, and size bucket. Never attach `userId`, email, Redis keys, or per-trace IDs as labels; even HMAC `userId` blows up per-user cardinality. Trace exemplars are safe only once linked traces are sanitized.

**8.** Audit Java agent capture of HTTP headers/URL queries, Redis statements/arguments, SQL binds, exception messages, baggage, and bodies. Use route templates, operation names, sanitized error classes, and field allowlists; verify traces **after the collector**, not just in Java source.

**9.** 1% still exposes tokens inside sampled traces. Sampling lowers telemetry cost; it is not security. Stop recording tokens prior to sampling and clean up already-exported copies.

**10.** Default admin views should return `cacheFamily`, tier, operation counts, TTL/size buckets, schema version, and opaque handles. Support roles must be scoped by tenant, region, ticket, and purpose, with time-limited break-glass access for approved exceptions — all enforced in the backend.

**11.** No. The UI can submit a business intent like `invalidateCoursePublic(tenantScope, courseId, reason)` and let a backend key factory derive scope, evict, and advance generations. If a per-entry handle is needed, make it opaque, short-lived, actor-scoped, and authorized on every request.

**12.** The header tells compliant HTTP caches not to store responses; it does not wipe frontend memory, Service Worker Cache Storage, `localStorage`, screenshots, or exported CSVs. Manage every copy's lifecycle explicitly alongside login/logout/account switching.

**13.** Notify security/privacy owners, lock down sink permissions, disable leaking capture paths, assess and revoke/rotate potentially active credentials, identify impacted indexes/exports/backups/vendors, execute retention/deletion/legal workflows without copying raw secrets into tickets, and add canary regression tests.

**14.** Tests: raw key aliases, dictionary attacks on plain hashes, HMAC rotation, log hit/miss/error paths, exception sanitization, URI/header capture, MDC cleanup, bounded Micrometer labels, tracing exporters/collectors, unauthorized admin access, cross-tenant admin queries, DOM/network inspection, CSV formula injection, Service Worker/cache clearing, break-glass expiry, and retention compliance. Signals: redaction violations, telemetry schema rejections, forbidden trace attributes, metric cardinality spikes, admin access denials, export attempt rates, debug Redis logging enabled, collector queue/export anomalies, authz changes, key namespace migrations, and data-access audits. Rollback: turn off debug/unsafe admin features immediately while keeping allowlisted logging code active, validate via canaries, and roll back features only along a security-approved release path.

## 31. Pre-Enablement Checklist for Logs, Traces, and Cache Admin UIs

~~~text
DATA CLASSIFICATION
Does this cache family hold PII, permission decisions, session state, or secrets?
Are owner, observability purpose, and sensitivity of both keys and values documented?
Have Redis keys, prefixes, TTL metadata, payloads, and exceptions all been audited?
Could aggregated telemetry disclose tiny cohorts or individual activity?

CACHE KEYS AND VALUES
Do Redis keys contain raw emails, phone numbers, tokens, addresses, or names?
Are plain hashes of predictable inputs mistaken for anonymization?
If using HMAC aliases, are secrets strong, managed, and domain-separated?
Does HMAC rotation plan namespace migration, expiry, and suppress old->new mapping logs?
Do keys capture tenant, locale, projection, and schema/version to prevent cross-scope leaks?
Could Caffeine DTOs log accidentally via record/Lombok toString()?
Could Redis serializer errors dump PII-bearing JSON input?
Could encrypted cache values leak via plaintext logs prior to encryption?
Are backups, snapshots, heap dumps, and Redis persistence accounted for?

APPLICATION LOGGING
Do log events use allowlisted typed fields instead of full objects?
Are cache keys/values ever passed to Logger at any log level?
Could exception messages/stack traces expose keys, URLs, SQL binds, or secrets?
Do sanitized error classifications replace raw exception messages in general logs?
Do gateway/proxy/server access logs omit PII-bearing query strings?
Are Authorization, Cookie, Set-Cookie, signed Location, and X-Api-Key kept out of logs?
Are log fields bounded in characters/length and hardened against log injection?
Does MDC hold safe context only and get cleared before threads return to pools?
Is async/Reactor/CompletableFuture context propagation tested against user cross-talk?
Do audit logs record actions without copying raw payloads?

METRICS AND TRACES
Are Micrometer labels free of userId, email, Redis key, and full URLs?
Are label values bounded enums/cache families rather than arbitrary user input?
Would HMAC aliases still cause per-user metric cardinality?
Could exemplars link viewers to traces holding sensitive data?
Do OpenTelemetry spans omit raw Redis command arguments, keys, and values?
Do HTTP route templates replace raw URL queries in spans?
Are SQL text/binds managed per risk on the actual agent version in use?
Do exceptions recorded on spans omit sensitive messages or stack traces?
Is baggage free of emails, tokens, roles, and untrusted client input?
Is sampling ever mistaken for redaction?
Does the source still apply allowlists even when collector filters exist?
Have logs/traces/metrics been verified at the final backend?

ADMIN UI AND API
Does the admin page return aggregates/metadata by default instead of raw keys/values?
Does the admin DTO enforce a schema allowlist with no rawKey/rawValue/serializedJson?
Does the backend enforce RBAC/ABAC by capability, tenant, region, and purpose?
Does break-glass require approval, MFA when warranted, time expiry, and auditing?
Are opaque handles treated strictly as identifiers rather than replacing per-call actor checks?
Does the admin UI avoid arbitrary GET key and wildcard SCAN?
Is CSS-only masking banned whenever raw data remains in the DOM or network payload?
Does content rendering enforce context escaping, CSP, and ban unsafe HTML injection?
Are POST invalidations protected by CSRF, rate limits, scope validation, and auditing?
Does invalidation use generation/fencing against stale loader refills?
Do CSV exports enforce field allowlists, omit raw PII, and block formula injection?
Do admin APIs return Cache-Control: private, no-store and bypass shared CDNs?
Do Service Workers and browser local stores avoid retaining admin responses?
Does logout/account switching wipe admin/sensitive frontend state?

OPERATIONS AND RETENTION
Are Redis MONITOR/SLOWLOG/debug logs governed by runbooks and tight access?
Do Redis ACLs/TLS narrow storage exposure without replacing app authorization?
Do log/trace vendors comply with access, encryption, retention, and data-region rules?
Do backups, object storage, and exported tickets have explicit retention/deletion policies?
Are heap dumps/profiling artifacts protected as sensitive data copies?
Is a credential revoke/rotate workflow ready if secrets ever hit logs/traces?
Is pasting raw tokens/emails into incident tickets or chat banned?
Are admin queries, exports, and break-glass sessions audited minimally and clearly?
Is a cleanup/retention workflow defined for legacy copies created before fixes?

TESTING AND RELEASE
Are tests exercising synthetic canary emails, fake tokens, and fake private payloads?
Are logs tested across HIT, MISS, PUT/DEL errors, timeouts, and decode failures?
Are formatted messages, structured attributes, MDC, and throwables all inspected?
Is tracing tested with production-equivalent agents and collectors?
Are metric cardinality and exemplars tested against unsafe trace exposure?
Are admin routes tested unauthenticated, wrong-role, wrong-tenant, and expired break-glass?
Are JSON responses, HTML DOM/network payloads, CSVs, and browser caching tested?
Are leaks re-tested on Spring/Redis client/Logback/OpenTelemetry upgrades?
Does rollout include canaries, leak detection, kill switches, and a security review owner?
Has the incident runbook been proven able to stop capture and locate affected sinks?
~~~

## 32. Conclusion

The key takeaway is that **logs, traces, and cache admin UIs are data-processing systems**, not harmless diagnostic utilities. A Redis key carrying an email, an exception embedding a token, or a span holding a raw payload can turn diagnostic access into profile-read access the business application would never allow.

Design must start with **data classification and data minimization**, followed by **allowlisted log/trace/metric schemas**, managed opaque/HMAC keys, controlled Redis diagnostics, and **metadata-only admin APIs with RBAC/ABAC**, auditing, and retention. Masking, encryption, and redaction reduce exposure, yet never substitute for source sanitization, authorization, or managing copies already created.

When running Caffeine, Redis, and Spring Cache, verify not only **cache hits, TTLs, invalidation, and p95/p99**, but also **which bytes enter logs, traces, and admin HTTP responses and who can read them**. Use synthetic canaries, inspect final collector/backend stores, and monitor exports and incident flows so observing caches **never creates a new data leak path**.
