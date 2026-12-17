# Masking Tokens, Passwords, and Sensitive Data in Logs

## 1. A Single Log Line Can Become a Credential Leak

An HTTP client calls the Payment API and receives a 401 error. A developer turns on debug logging to find the cause:

```text
DEBUG outbound request:
  POST https://payments.example.com/v1/charges?customerEmail=...
  Authorization: Bearer eyJ...
  X-Api-Key: ...
  Cookie: session=...
  body: {"cardToken":"...","customerEmail":"..."}

DEBUG response:
  status=401
  body={"error":"invalid_token","debug":"..."}
```

Logs speed up troubleshooting, yet now the access token, API key, session cookie, customer details, and payment data may sit in:

- Log files on pods/VMs, stdout/stderr, and container runtimes.
- Log collectors, SIEM, APM, and distributed tracing backends.
- CI artifacts, crash dumps, support bundles, and ticket attachments.
- Developer laptops, terminal scrollback, chats, and screenshots.
- Backups, archives, replicas, and search systems with broad read permissions.

**Logs are a copy of data with their own lifecycle and audience.** Log read access is often wider than database or secret-store access; retention may outlive token lifetimes. A trustworthy HTTP client must therefore protect sensitive data **right at telemetry emission**, before information leaves the process.

This lesson belongs to the **Outbound Security** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module. The module teaches reliable HTTP client design from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing using JDK HttpClient, Spring RestClient/WebClient, and matching transports.

After this lesson, you will be able to:

1. Identify which data is permitted, restricted, or strictly forbidden in logs.
2. Mask/redact tokens, passwords, API keys, cookies, signatures, query parameters, and sensitive payloads.
3. Design **allowlist logging** and centralized redaction instead of trying to catch every secret with blacklists.
4. Safeguard logs from JDK HttpClient, Spring RestClient/WebClient, Apache HttpClient, OkHttp, and tracing instrumentation.
5. Log enough failure detail to diagnose problems without serializing requests/responses or secret-bearing exceptions.
6. Write automated tests using secret canaries, captured log events, and error/callback path verification.
7. Govern access permissions, retention, incident response, and rotation procedures when credentials leak.

> **Scope:** Examples use Java 17+, SLF4J/Logback, Spring Framework 6.x, Micrometer/Observation, and popular HTTP clients. Interceptor, filter, logging-level, and tracing-exporter APIs and behaviors can vary across versions. Examples use synthetic values and markers; no real credentials appear. This lesson focuses on **telemetry protection**; logging policies must align with organizational data classification, API contracts, and regulatory requirements.

## 2. Threat Model: Where Do Logs Travel?

An outbound request does not pass solely through the HTTP client. It can be observed by multiple components:

```mermaid
flowchart LR
    A["Application code"] --> B["HTTP client/interceptor"]
    B --> C["Proxy / gateway"]
    B --> D["Application logs"]
    B --> E["Metrics / tracing"]
    D --> F["Collector / agent"]
    E --> F
    F --> G["SIEM / APM / log storage"]
    G --> H["Search / dashboards / export"]
    G --> I["Backup / archive"]
    H --> J["Support / developer access"]
```

Risks:

- **Credential disclosure:** tokens, passwords, or API keys recorded verbatim.
- **Personal data exposure:** emails, phone numbers, addresses, user identifiers, IPs, or other identifying fields appearing in URLs/bodies.
- **Payment/health/regulated data:** payloads holding payment instruments, health records, or regulated data.
- **Cross-tenant leakage:** request A's log carries tenant B's data due to context mixups or shared mutable fields.
- **Replay:** still-valid tokens/cookies/sessions can be replayed by anyone with log read access.
- **Privilege escalation:** proxy credentials, signing keys, or service tokens exposed to people allowed to read logs but barred from secret stores.
- **Retention expansion:** even after a token expires, copies persist in archives/backups.
- **Secondary exposure:** logs get pasted into tickets, chats, emails, local files, or external telemetry vendors.

**DEBUG is not the only dangerous log level.** Exception messages, HTTP status handlers, access logs, trace attributes, metric exemplars, audit events, and proxy/sidecar logs can all carry sensitive data.

## 3. Classify Data Before Designing Logs

A practical policy classifies data by sensitivity and purpose:

| Category | Examples | Default in Logs |
| --- | --- | --- |
| Public/technical metadata | HTTP method, route template, status class, duration | Permitted after normalization |
| Operational identifiers | Service name, upstream alias, attempt count | Permitted under allowlist |
| Correlation identifiers | Validated trace ID, correlation ID | Generally permitted in controlled logs/traces |
| Internal identifiers | Order ID, tenant ID, account ID | Log only if policy permits; prefer pseudonymized/bounded |
| Personal data | Email, phone, address, IP, full name | Omit by default; require explicit purpose and policy |
| Authentication secrets | Bearer/access/refresh tokens, API keys, passwords | **Never log** |
| Session secrets | Cookies, session IDs, CSRF tokens | **Never log** |
| Cryptographic material | Private keys, HMAC secrets, client secrets | **Strictly never log** |
| Payment credentials | PAN, CVV, payment tokens, bank credentials | Never log; follow standards/contracts |
| Request/response body | JSON, XML, multipart, binary | Never log verbatim by default |
| Raw URL/query | Search terms, emails, access tokens, signed URLs | Never log verbatim by default |
| Error diagnostics | Exception class, sanitized category, safe code | Permitted when normalized |

Classification must be **defined by data owners and security/privacy policy**, not guessed from field names. For instance, `customerRef` may be a pseudonymous ID in one system yet still constitute personal data in another context.

### 3.1. Three Questions for Every Field

For each field that could enter logs, answer:

1. **Is it necessary?** If you can investigate without the field, omit it.
2. **Can it be normalized?** Use route templates, outcome enums, or status classes instead of raw values.
3. **If identification is needed, can it be pseudonymized?** Use keyed HMAC with managed keys, never an unkeyed hash over a small guessable domain.

Never log a field just because "it might be handy for debugging." Every field requires a clear use case, audience, retention, and access control.

## 4. Allowlist Logging: Record Only What Is Approved

**Allowlisting** is the safest approach for HTTP telemetry:

```text
PERMITTED (example):
  service = "order-api"
  upstream = "inventory"
  method = "GET"
  route = "/v1/stocks/{sku}"
  status = 200
  duration_ms = 84
  outcome = "SUCCESS"
  retry_count = 0
  trace_id = validated trace identifier

FORBIDDEN BY DEFAULT:
  Authorization / Proxy-Authorization
  Cookie / Set-Cookie
  X-Api-Key / client secret / password
  raw URL/query string
  raw request/response body
  exception messages containing URIs/headers/bodies
```

### 4.1. Why Blacklisting Is Insufficient

A blacklist may mask `Authorization`, yet miss:

- `X-Auth-Token`, `X-Api-Key`, `X-Amz-Security-Token`, and custom vendor headers.
- `access_token`, `refresh_token`, `client_secret`, and `password` in queries/forms/bodies.
- `Cookie`, `Set-Cookie`, `Proxy-Authorization`.
- JWTs placed inside unusual headers or nested JSON.
- Signed URLs, SAS tokens, presigned query parameters.
- Exception messages containing full URLs, redirect `Location`s, or bodies.
- New fields introduced when an API updates its schema.

**The allowlist decides what gets logged; redaction acts as defense in depth.** Never treat redaction as a license to turn on full-request wire logging.

### 4.2. Log Route Templates Instead of Raw URIs

```text
Avoid:
  GET https://inventory.example.com/v1/stocks/SKU-42?tenant=shop-a

Prefer:
  method=GET
  upstream=inventory
  route=/v1/stocks/{sku}
  status=200
```

A route template preserves investigative context without exposing identifiers or queries. To trace a specific operation, use a validated correlation/trace ID or an internal identifier pseudonymized per policy.

## 5. Common Locations Containing Secrets in HTTP

### 5.1. Request Headers

Headers that typically must be **redacted or excluded from logs**:

| Header | Data | Default Handling |
| --- | --- | --- |
| `Authorization` | Bearer, Basic, custom auth | Redact completely |
| `Proxy-Authorization` | Proxy username/password/token | Redact completely |
| `Cookie` | Session/authentication cookies | Redact completely |
| `Set-Cookie` | Session cookie, flags, and secrets | Redact completely |
| `X-Api-Key`, `Api-Key` | API credentials | Redact completely |
| `X-Auth-Token`, `X-Access-Token` | Access tokens | Redact completely |
| `X-CSRF-Token` | CSRF/session-bound secrets | Redact |
| `X-Amz-Security-Token` | Temporary cloud credentials | Redact |
| `Signature`, `X-Signature` | HMAC/request signatures | Redact |
| `X-Client-Secret` | Client secrets | Redact |
| `Traceparent`, `Tracestate` | Trace context | Log only per tracing policy; not auth tokens |
| `X-Correlation-Id` | Correlation identifier | Validate/cap length; never use as metric label |

**Never depend on capitalization.** HTTP header names are case-insensitive; `authorization`, `AUTHORIZATION`, and `Authorization` must all be handled identically.

### 5.2. URLs and Query Parameters

Secrets can appear in:

```text
https://api.example.com/callback
  ?access_token=...
  &api_key=...
  &sig=...
  &X-Amz-Credential=...
  &customerEmail=...
```

Never log raw URIs or `URI.toString()` inside exceptions when queries may hold sensitive values. Normalize to:

- Scheme/host/port per policy (consider logging an upstream alias rather than real host).
- Route template resolved from router/endpoint definitions.
- Query **omitted**, or logging only allowlisted parameter names without values.
- URI userinfo always stripped; never allow credentials inside URLs.
- Path segments may carry emails, phones, account IDs, or reset tokens—never assume paths are safe just because they are not in the query string.

### 5.3. Request and Response Bodies

JSON bodies can carry nested tokens, PII, or secrets:

```json
{
  "customer": {
    "email": "person@example.invalid",
    "phone": "+000000000",
    "address": "redacted"
  },
  "payment": {
    "cardToken": "CANARY_SECRET",
    "authorizationCode": "CANARY_SECRET"
  }
}
```

Multipart uploads, XML, GraphQL variables, protobuf, binary, and streaming bodies are even harder to inspect safely. **Never log raw bodies by default**, even from trusted upstreams. If a diagnostic use case is mandatory, build a **diagnostic projection** containing only approved fields, with byte limits, short retention, controlled access, and leak tests.

### 5.4. Exceptions and Stack Traces

Exception messages can embed:

- Full URLs and query strings.
- Header dumps or HTTP request objects.
- Server-returned response bodies.
- Proxy URIs with userinfo.
- SQL/connection strings or filesystem paths containing credentials.
- Token-endpoint responses or authorization error descriptions.

Stack traces help pinpoint failure types and code lines, yet exception messages are **not safe by default**. Log class name, error category, cause type, and stack trace per policy; sanitize or drop messages whenever uncertain.

## 6. Masking, Redaction, Hashing, and Pseudonymization

These techniques are not equivalent:

| Technique | Example | Goal | Limitations |
| --- | --- | --- | --- |
| Redaction | `Authorization=[REDACTED]` | Emit zero secret material | Loses ability to distinguish values |
| Masking | `email=a***@example.invalid` | Reduce partial exposure | Still identifiable/guessable |
| Truncation | `token=[OMITTED]` | Drop most characters | Token prefixes/suffixes may still aid abuse or correlation |
| Hash | `SHA-256(value)` | Stable fingerprint | Low-entropy data can be dictionary-reversed |
| Keyed HMAC | `HMAC(secretKey, normalizedId)` | Keyed pseudonymization | Still linkable data; requires key management |
| Aggregation | `status_class=4xx` | Preserve aggregate signal | Does not replace required audit records |

**Never log the first 4 or 8 characters of a token to "debug."** Prefixes can identify providers/keys, and suffixes can assist correlation or replay in some systems. Default to full redaction.

### 6.1. When Is Pseudonymization Appropriate?

Suppose you need to count requests per tenant in logs without recording the raw tenant ID. You can use HMAC-SHA-256 with an externally managed key:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public final class LogPseudonymizer {
    private final byte[] key;

    public LogPseudonymizer(byte[] key) {
        this.key = key.clone();
    }

    public String pseudonymizeTenant(String tenantId)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] digest = mac.doFinal(
                tenantId.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest, 0, 12);
    }
}
```

This is illustrative; production requires key versioning/rotation, keeping keys out of source and logs, and evaluating whether the output remains personal data under policy. **Never use unkeyed SHA-256** on low-entropy emails, phone numbers, or tenant IDs: attackers can run dictionary attacks.

### 6.2. Masking Does Not Replace Authorization

`a***@example.invalid` can still identify a user; `tenant-hmac=...` still links events together. Pseudonymized logs still require access controls, retention limits, and export governance matching sensitive data.

## 7. Design Safe Events Instead of Serializing HTTP Requests

A clean practice is creating a dedicated telemetry DTO containing no request objects or headers:

```java
public record OutboundHttpEvent(
        String upstream,
        String method,
        String route,
        Integer status,
        long durationMs,
        int attempt,
        String outcome,
        String errorCategory,
        String correlationId) {}
```

This DTO omits `HttpRequest`, `ClientRequest`, `HttpHeaders`, body, token, raw URI, and exception messages. Thus the logging layer cannot accidentally serialize the whole request.

```java
import java.util.regex.Pattern;

public final class SafeLogValues {
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,80}");

    private SafeLogValues() {}

    public static String correlationId(String value) {
        if (value == null || !SAFE_ID.matcher(value).matches()) {
            return "unavailable";
        }
        return value;
    }
}
```

This pattern illustrates an internal format; update it if valid correlation IDs differ. Never write raw input containing newlines or control characters into logs, which enables **log injection/forged entries**. Prefer generating correlation IDs at trust boundaries and validating/bounding length before use.

### 7.1. Emitting Events with Structured Fields

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OutboundLogger {
    private static final Logger log =
            LoggerFactory.getLogger(OutboundLogger.class);

    public void completed(OutboundHttpEvent event) {
        log.info(
                "outbound_http upstream={} method={} route={} "
                + "status={} duration_ms={} attempt={} outcome={} "
                + "error_category={} correlation_id={}",
                event.upstream(), event.method(), event.route(),
                event.status(), event.durationMs(), event.attempt(),
                event.outcome(), event.errorCategory(),
                SafeLogValues.correlationId(event.correlationId()));
    }
}
```

SLF4J placeholders avoid unnecessary string concatenation when a log level is disabled; to emit true JSON, use an appropriate structured-logging encoder/layout. **Never log request objects via `toString()`**: implementations may include URLs, headers, or bodies.

## 8. Header Redaction: Canonicalize and Allowlist

If diagnostics require logging a few request headers, select only approved safe headers:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class SafeHeaderProjection {
    private static final Set<String> ALLOWED =
            Set.of("accept", "content-type");

    private SafeHeaderProjection() {}

    public static Map<String, String> project(
            Map<String, ? extends Iterable<String>> headers) {
        Map<String, String> safe = new TreeMap<>();
        headers.forEach((name, values) -> {
            String normalized = name.toLowerCase(Locale.ROOT);
            if (!ALLOWED.contains(normalized)) {
                return;
            }
            var iterator = values.iterator();
            String value = iterator.hasNext() ? iterator.next() : "";
            safe.put(normalized, sanitize(value));
        });
        return Map.copyOf(safe);
    }

    private static String sanitize(String value) {
        if (value == null) return "";
        String singleLine = value.replaceAll("[\\r\\n\\p{Cntrl}]", " ");
        return singleLine.length() > 160
                ? singleLine.substring(0, 160) : singleLine;
    }
}
```

This allowlist is intentionally tiny. Even `Content-Type` can carry sensitive metadata in some systems; evaluate against your contract. This helper takes only the first value and caps length—it is not a full parser for every header.

### 8.1. Denylisting Is Defense in Depth, Not Permission to Log Every Header

```java
import java.util.Locale;
import java.util.Set;

public final class HeaderRedactor {
    private static final Set<String> ALWAYS_REDACT = Set.of(
            "authorization", "proxy-authorization",
            "cookie", "set-cookie", "x-api-key", "api-key",
            "x-auth-token", "x-access-token", "x-csrf-token",
            "x-amz-security-token", "x-client-secret",
            "signature", "x-signature");

    private HeaderRedactor() {}

    public static String safeValue(String name, String value) {
        String key = name.toLowerCase(Locale.ROOT);
        return ALWAYS_REDACT.contains(key) ? "[REDACTED]" : value;
    }
}
```

A denylist cannot anticipate every custom secret header. HTTP header names are case-insensitive; normalize before matching. **Allowlisting remains the primary control**, with redaction as a backup.

### 8.2. Never Blindly Join Multiple Header Values

Some headers repeat with distinct syntax. Joining all values can confuse parsers while exposing cookies or auth challenges. Without an approved use case, omit the header from logs altogether.

## 9. URI Logging: Strip Queries and Userinfo

Avoid:

```java
log.info("Calling {}", request.uri());
```

URIs can contain userinfo, sensitive path segments, and query secrets. Prefer logging upstream alias, method, and route template:

```java
public record SafeTarget(
        String upstream, String method, String routeTemplate) {}

SafeTarget target = new SafeTarget(
        "inventory", "GET", "/v1/stocks/{sku}");
```

When scheme/host are needed, normalize from approved config. Never log query values even if today's query carries no tokens; future API updates can add sensitive params. Path segments can also hold emails, phones, account IDs, or reset tokens.

### 9.1. When Query Parameter Names Must Be Retained

Log only allowlisted parameter names, never values:

```text
query_keys = ["page", "sort"]
query_values = [OMITTED]
```

Even parameter names can reveal operations; signed/presigned object-storage URLs can embed signatures in both paths and queries. An exception like `ResourceAccessException` may wrap the request URI; never log `exception.getMessage()` unsanitized.

## 10. Body Logging: Do Not Consume Streams Just to Debug

An HTTP body can be:

- Readable only once (`InputStream`/`Flux<DataBuffer>`).
- Huge or lacking an explicit cap.
- Packed with nested, encoded, or compressed secrets/PII.
- Signed, encrypted, or binary.
- Attacker-controlled data, including log-injection payloads.

An interceptor trying to log bodies can **exhaust the stream**, starving the client of the request body or leaving responses un-released. In WebFlux, joining `DataBuffer`s to log can trigger memory spikes and break backpressure/cancellation.

**Never log raw bodies by default.** If diagnostics are strictly mandatory:

1. Define a schema and field projection for that exact endpoint.
2. Serialize only approved fields; never dump a full DTO and regex-replace afterward.
3. Cap bytes and processing time.
4. Redact on the parsed structure; if parsing fails, **never dump the raw payload**.
5. Never log multipart/binary/streaming bodies.
6. Enforce sampling, short retention, access approval, and audits.
7. Test secret canaries inside nested arrays, escaped strings, and malformed bodies.

### 10.1. Typed Diagnostic Projection

```java
public record SafePaymentDiagnostic(
        String operationType,
        String currency,
        String paymentProvider,
        String outcomeCategory) {}

SafePaymentDiagnostic projection =
        new SafePaymentDiagnostic(
                "AUTHORIZE", "VND", "provider-a", "DECLINED");
```

No card numbers, CVVs, payment tokens, authorization codes, customer emails, or raw response bodies appear. Never use full domain DTOs as log events, because adding a new field later can silently leak sensitive data.

### 10.2. Error Response Bodies Are Still Untrusted Data

Upstream error bodies can echo requests, contain stack traces, SQL fragments, account details, or attacker input. Never log the full body simply because status is 400 or 500. Emit only validated, bounded error codes and categories.

## 11. Exception Handling: Preserve Causes, Strip Secrets from Messages

Unsafe pattern:

```java
catch (Exception error) {
    log.error("Outbound call failed: {}", error.getMessage());
    throw new IllegalStateException(
            "Call failed: " + error.getMessage(), error);
}
```

If `error.getMessage()` holds raw URLs, queries, headers, or bodies, it enters logs and may leak through error handlers. Use categorized errors and safe codes:

```java
public enum OutboundErrorCategory {
    PROXY_AUTH,
    ORIGIN_AUTH,
    FORBIDDEN,
    RATE_LIMITED,
    CONNECT_TIMEOUT,
    TLS_VALIDATION,
    UPSTREAM_5XX,
    RESPONSE_DECODE,
    UNKNOWN
}

public record SafeOutboundFailure(
        String upstream,
        String route,
        OutboundErrorCategory category,
        Integer httpStatus,
        String correlationId) {}
```

At the boundary, log only approved fields:

```java
catch (Exception error) {
    log.warn(
            "outbound_failed upstream={} route={} "
            + "category={} exception_type={} correlation_id={}",
            "inventory", "/v1/stocks/{sku}", classify(error),
            error.getClass().getSimpleName(),
            SafeLogValues.correlationId(correlationId));
    throw new InventoryUnavailableException(
            "Inventory temporarily unavailable", error);
}
```

`classify(error)` is normalized classification logic; the exception is preserved as the cause for authorized code, yet **never auto-serialized into public responses**. If another framework layer logs stack traces/causes, enforce redaction policy there too.

### 11.1. Stack Traces May Be Permitted; Messages Are Not by Default

Stack traces pinpoint code paths and exception types, whereas messages can carry URLs, headers, and bodies. Stack traces can be logged per policy, yet test actual log output: loggers may print the full cause chain even when your statement logs only the exception.

### 11.2. Never Blindly Return Upstream Error Bodies to Callers

If the Order API echoes raw error bodies from Payment or Inventory, it can expose internal topology and sensitive payloads. Map failures to approved problem codes/descriptions while keeping a correlation ID so operators can inspect controlled logs.

## 12. Spring `RestClient`: Interceptor Logging Safe Metadata Only

A `ClientHttpRequestInterceptor` can measure duration and log method/status without reading headers, bodies, or URIs:

```java
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class SafeRestClientLogging
        implements ClientHttpRequestInterceptor {
    private static final Logger log =
            LoggerFactory.getLogger(SafeRestClientLogging.class);

    @Override
    public ClientHttpResponse intercept(
            org.springframework.http.HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {
        long started = System.nanoTime();
        try {
            ClientHttpResponse response =
                    execution.execute(request, body);
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000;
            log.info(
                    "outbound_http method={} status={} duration_ms={}",
                    request.getMethod(),
                    response.getStatusCode().value(),
                    elapsedMs);
            return response;
        } catch (IOException error) {
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000;
            log.warn(
                    "outbound_http_failed method={} duration_ms={} "
                    + "exception_type={}",
                    request.getMethod(), elapsedMs,
                    error.getClass().getSimpleName());
            throw error;
        }
    }
}
```

Registering on the client:

```java
RestClient client = RestClient.builder()
        .requestInterceptor(new SafeRestClientLogging())
        .build();
```

This sample logs only method/status/duration. In production, add **upstream alias and route template from configuration/adapter** rather than raw `request.getURI()`. Never call `request.getHeaders().toSingleValueMap()` to dump all headers, and never serialize `body`. For non-`IOException` failures (such as runtime decoding errors in another layer), enforce logging policy at that boundary.

## 13. Spring `WebClient`: Filter Without Reading Bodies

An `ExchangeFilterFunction` can observe request/response metadata. Store the route template in a request attribute controlled by the adapter:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.reactive.function.client.*;
import reactor.core.publisher.Mono;

public final class SafeWebClientLogging {
    private static final Logger log =
            LoggerFactory.getLogger(SafeWebClientLogging.class);

    public static ExchangeFilterFunction filter() {
        return (request, next) -> {
            String route = request.attribute("safe.route")
                    .map(Object::toString)
                    .filter(value -> value.matches(
                            "[A-Za-z0-9_./{}:-]{1,160}"))
                    .orElse("unknown");
            long started = System.nanoTime();

            return next.exchange(request)
                    .doOnNext(response -> {
                        long elapsedMs =
                                (System.nanoTime() - started) / 1_000_000;
                        log.info(
                                "outbound_http method={} route={} "
                                + "status={} duration_ms={}",
                                request.method(), route,
                                response.statusCode().value(), elapsedMs);
                    })
                    .doOnError(error -> log.warn(
                            "outbound_http_failed method={} route={} "
                            + "exception_type={}",
                            request.method(), route,
                            error.getClass().getSimpleName()));
        };
    }
}
```

The adapter sets the attribute:

```java
Mono<Stock> result = webClient.get()
        .uri("/v1/stocks/{sku}", sku)
        .attribute("safe.route", "/v1/stocks/{sku}")
        .retrieve()
        .bodyToMono(Stock.class);
```

The filter **never reads the response body**, logs full URLs, or retains request objects in events. `safe.route` must be populated by trusted code, never copied from a caller header. `doOnError` logs only the exception type; if adapters or global handlers also log errors, prevent duplicate logs containing raw messages.

### 13.1. Never Use `ExchangeFilterFunction` to Consume Bodies Multiple Times

A filter calling `response.bodyToMono(String.class)` to log consumes the body before downstream decoders read it. Caching bodies or copying buffers adds memory/lifecycle risks and retains sensitive payloads. **Never perform body logging in a generic filter**; if a diagnostic projection exists, place it inside an adapter that understands schema and policy.

## 14. JDK `HttpClient`: JDK-Emitted Logs Must Also Be Controlled

JDK `HttpClient` does not require applications to log wire traffic. Certain JDK builds expose internal logging controlled via system property `jdk.httpclient.HttpClient.log`; categories can include requests, headers, frames, SSL, or protocol traces depending on version.

Example of deep logging that can leak headers/metadata:

```text
-Djdk.httpclient.HttpClient.log=errors,requests,headers,frames,ssl,trace
```

**Never enable verbose trace/wire logging in production by default.** Exact categories and content vary by JDK release; consult your runtime docs and test output with secret canaries before enabling in an isolated environment. When diagnostics are required, bound duration and scope, protect log destinations, and verify zero secrets appear.

At the application layer, log method, route, status, duration, and outcome as safe events; never log raw `HttpRequest`, `HttpHeaders`, or `HttpResponse.body()`.

## 15. Apache HttpClient and Wire Logging

Apache HttpClient supports internal/wire logging. Wire logs help debug framing, proxies, TLS-adjacent issues, and headers, yet **can expose live HTTP contents**.

Rules:

- Separate operational loggers (route/status/duration/pool) from wire loggers.
- Never enable wire logging by default in production.
- When wire diagnostics are needed, test with synthetic data and secret canaries.
- Never ship wire logs containing `Authorization`/`Cookie`/`Proxy-Authorization` into shared SIEMs.
- Redact **before** events are serialized/exported; never rely on dashboards masking text after storage.
- Verify HTTP/1.1, HTTP/2, `CONNECT`, and streaming-body error paths.

`PoolingHttpClientConnectionManager` metrics (leased, available, pending, max) usually answer pool-exhaustion questions without dumping wire payloads.

## 16. OkHttp: `HttpLoggingInterceptor` Is Not a Safe Default Logger

`HttpLoggingInterceptor` offers `NONE`, `BASIC`, `HEADERS`, and `BODY`. `BODY` logs payloads; `HEADERS` logs credentials unless redacted; `BASIC` logs URLs/request lines including query strings.

An example **defense-in-depth** setup—not permission to log arbitrary payloads:

```java
import okhttp3.logging.HttpLoggingInterceptor;

HttpLoggingInterceptor wireLogger =
        new HttpLoggingInterceptor(
                message -> applicationLogger.debug("okhttp {}", message));

wireLogger.redactHeader("Authorization");
wireLogger.redactHeader("Proxy-Authorization");
wireLogger.redactHeader("Cookie");
wireLogger.redactHeader("Set-Cookie");
wireLogger.redactHeader("X-Api-Key");
wireLogger.redactQueryParams(
        "access_token", "api_key", "sig", "token");

// Use ONLY in test environments with synthetic data.
wireLogger.setLevel(HttpLoggingInterceptor.Level.HEADERS);
```

Even with redaction, `HEADERS` can leak undeclared custom secret headers and `BASIC` can print unmasked URLs/paths/queries. Production should use `NONE` or an application-controlled metadata-only interceptor. Verify your exact `logging-interceptor` API and version.

### 16.1. Redacting Headers Does Not Protect JSON Bodies

`redactHeader` and `redactQueryParams` do not inspect tokens inside JSON bodies, XML, multipart forms, GraphQL variables, or text responses. Never enable `BODY` logging on sensitive production traffic merely because you invoked those two redaction methods.

## 17. Tracing and Metrics Are Outputs Requiring Protection Too

A common mistake is redacting application logs while OpenTelemetry/Micrometer continues exporting:

- `url.full` containing queries with tokens or emails.
- Captured HTTP request/response headers per instrumentation config.
- Baggage containing tenants, users, emails, or tokens.
- Exception events holding raw error messages or stack data.
- Span attributes carrying raw paths, body-derived fields, or custom tags.
- Metric labels holding user IDs, tenant IDs, raw URIs, or token fingerprints.

### 17.1. Capture Only Allowlisted HTTP Headers

With automatic instrumentation, check the agent/SDK's **captured request/response headers** settings. Never enable wildcard capture. Minimum baseline:

```text
KEEP (if approved):
  content-type
  accept
  x-correlation-id (validated, if needed)

DO NOT CAPTURE:
  authorization
  proxy-authorization
  cookie
  set-cookie
  x-api-key
  x-auth-token
  any custom secret headers
```

Exact property names depend on the OpenTelemetry agent, Spring/Micrometer instrumentation, and version. Check docs for your running exporter/agent; **never assume all instrumentation defaults are safe or capture headers identically**.

### 17.2. Audit URL Semantic Attributes

Some tracing conventions record full URL attributes. When queries hold signed tokens or PII, configure instrumentation to **sanitize before export**, or emit only approved scheme/host/route templates. Never attempt to scrub data after spans have already shipped to a tracing backend.

### 17.3. Baggage Is Not a Secret Store

W3C baggage propagates across downstream services and vendors. Never store access tokens, refresh tokens, passwords, emails, or personal data in baggage. Keep baggage small, allowlisted, size-bounded, and governed across trust boundaries.

### 17.4. Metrics Are Not for Correlation IDs

Metric labels require bounded cardinality: upstream alias, route template, method, status class, error category. Never put request IDs, user IDs, emails, raw URLs, or token hashes into labels. To inspect an individual operation, search access-controlled logs/traces by ID rather than minting a new time series per request.

## 18. MDC Carries Only Validated Correlation Metadata

MDC helps attach correlation IDs to log events, yet is no place for secrets:

```java
import org.slf4j.MDC;

public void handle(String trustedCorrelationId) {
    try {
        MDC.put("correlation_id",
                SafeLogValues.correlationId(trustedCorrelationId));
        callInventory();
    } finally {
        MDC.remove("correlation_id");
    }
}
```

Never put into MDC:

- Access tokens, refresh tokens, passwords, API keys, or proxy credentials.
- Cookies/session IDs/CSRF tokens.
- Full request bodies, raw URLs/queries, or signed URLs.
- Private keys, client secrets, HMAC keys, or credential provider responses.
- Full `SecurityContext` objects or permission objects.

**MDC is typically thread-bound.** With executors, callbacks, or Reactor, propagate context strictly per lifecycle; storing secrets in MDC spreads leakage risk across thread pools, callbacks, async appenders, and tracing bridges.

### 18.1. Caller-Supplied Correlation IDs Remain Untrusted Input

A caller can send `X-Correlation-Id` containing newlines, oversized strings, or personal data. Options:

- Generate an internal ID if the header is missing or invalid.
- Restrict charset and length per contract.
- Never let the ID break JSON/log-line structure.
- Never use correlation IDs for authorization decisions or metric labels.
- When preserving an inbound ID for cross-system tracing, isolate the **validated value** and apply trust-boundary policy.

## 19. Log Levels and Environment Configuration

Log level is not a security boundary. Requests can still be logged by a `DEBUG` interceptor, `TRACE` framework logs, proxy access logs, or independent APM auto-instrumentation.

| Environment | Suggested Configuration |
| --- | --- |
| Unit tests | Capture logs; inject secret canaries and assert zero leaks |
| Local development | Metadata-only; wire logs solely with synthetic data |
| CI | Disable body/header wire logs; keep artifacts under short retention |
| Staging | Production-like; temporary diagnostics require approval and redaction |
| Production | Safe structured events; zero default wire/body/header dumps |
| Incident response | Enable diagnostics scoped by service/route/time, audited by operator, auto-expiring |

### 19.1. Spring Boot Logging Properties

Example:

```yaml
logging:
  level:
    root: INFO
    org.springframework.web.client: WARN
    org.springframework.web.reactive.function.client: WARN
    reactor.netty.http.client: WARN
```

Logger names are illustrative. Framework/transport versions may use different categories; verify against your exact stack. **Never treat setting `WARN` as proof zero secret logs exist**: app loggers, gateways, sidecars, agents, and custom appenders can still emit events.

### 19.2. Enable Wire Logging Strictly via Time-Bounded Process

When forced to enable it:

1. Pinpoint the exact logger/category recording headers/bodies.
2. Prefer reproducing in an isolated environment with synthetic data.
3. If production is unavoidable, assign an incident owner, scope service/instance/route, and set an expiration.
4. Inspect sample output before forwarding to shared log storage.
5. Restrict read access, never paste into tickets/chats, and purge/expire per incident policy.
6. Disable afterward and verify the running config.

Never turn logging down on one pod while forgetting a sibling replica or sidecar agent is still wire-logging.

## 20. Log Collectors and Storage: Protecting Events After Leaving the App

Application redaction is vital, yet the entire pipeline needs controls:

| Layer | Controls Required |
| --- | --- |
| stdout/stderr/container runtime | Never dump env/secrets; restrict node/container log read permissions |
| Agent/collector | TLS to backend; limit local spooling; never enrich with secrets |
| Transport | Dedicated auth for collector; never log collector credentials |
| Storage | Encryption at rest, RBAC, tenant isolation, search/export auditing |
| Search/dashboards | Field masking, least privilege, never display raw secrets |
| Exports/tickets | Approval, redaction, short retention, auditing where appropriate |
| Backups/archives | Retention/expiry and access controls matching sensitive data |
| Deletion | Deletion workflow covering replicas, indexes, archives, and backup policy |

**You cannot "revoke" a leaked token merely by deleting one log line in a dashboard** while copies remain in collector queues, replicas, snapshots, or exports. Once a secret enters logs, treat it as a credential incident.

### 20.1. Log Read Access Must Follow Least Privilege

Developers needing status/duration may not need raw request metadata. Support needing correlation IDs may not need emails or tenant IDs. Security teams need audit trails. Design dashboards and roles by **job function**, never granting search access to every field for everyone.

### 20.2. Retention Depends on Data Type and Purpose

No single retention period fits every log. Set retention per legal/compliance rules, investigative need, SLOs, and data class; omitting sensitive fields **at emission time** beats storing them and waiting for TTL expiry.

## 21. Automated Tests: Secret Canaries Must Not Appear in Any Sink

Good tests inject unique synthetic markers:

```text
CANARY_BEARER_7F3A
CANARY_PROXY_PASSWORD_9C21
CANARY_API_KEY_2D44
CANARY_SESSION_COOKIE_5A18
CANARY_CUSTOM_SECRET_8B71
CANARY_PRIVATE_DATA_6E10
```

Place markers across **synthetic inputs** in multiple positions:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- Custom auth headers and API key headers.
- URL userinfo, query parameters, and path segments.
- Nested JSON objects/arrays, XML, multipart metadata.
- Fake server exception messages and response bodies.
- Trace baggage/span attributes and MDC.

After running requests and all error branches, assert markers **appear nowhere** in application logs, wire logs, trace exports, test artifacts, or error responses. Inspect both formatted messages and throwables/structured fields.

### 21.1. JUnit + Logback `ListAppender`

Example checking a safe-event logger:

```java
import static org.junit.jupiter.api.Assertions.*;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class SafeOutboundLoggingTest {
    @Test
    void eventDoesNotContainSecretCanary() {
        Logger logger = (Logger) LoggerFactory.getLogger(
                OutboundLogger.class);
        ListAppender<ILoggingEvent> appender =
                new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            OutboundLogger outboundLogger = new OutboundLogger();
            outboundLogger.completed(new OutboundHttpEvent(
                    "inventory", "GET", "/v1/stocks/{sku}",
                    401, 34, 1, "AUTH_REJECTED",
                    "INVALID_TOKEN", "req-test-42"));

            assertEquals(1, appender.list.size());
            String message =
                    appender.list.get(0).getFormattedMessage();
            assertFalse(message.contains("CANARY_BEARER_7F3A"));
            assertFalse(message.contains("Authorization"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

This test proves the safe DTO/logger keeps markers out of the message; it **does not yet** prove every HTTP client/framework logger is clean. Production test suites must drive real requests through the configured client/filter/wire loggers and capture every relevant appender.

### 21.2. Checking Only the Formatted Message Is Insufficient

A logging event can hold:

- Argument arrays or structured key/value pairs.
- Throwable proxies and stack traces.
- MDC properties.
- Markers, custom fields, or serialized JSON.

Assert across all fields and throwable representations. With JSON encoders, inspect actual output bytes; with async appenders, flush via harness APIs rather than arbitrary sleeps.

### 21.3. Test Case-Insensitive Header Redaction

Test variants:

```text
Authorization
authorization
AUTHORIZATION
Proxy-Authorization
proxy-authorization
X-Api-Key
x-api-key
X-Custom-Session
```

Policy-defined secret headers must be omitted/masked regardless of capitalization. `X-Custom-Session` must be governed by the allowlist/secret registry per contract; this test reminds us why blacklists miss custom fields.

## 22. HTTP Integration Tests: Check Both Request and Response Logging

Use MockWebServer/WireMock or a real test HTTP server:

1. Send requests with canaries in `Authorization`, `Cookie`, API keys, and queries.
2. Have the server return 200 with canaries in response headers/body.
3. Have the server return 401/403/429/500 with error bodies containing canaries.
4. Have the server reset the connection to trigger an exception carrying a URI.
5. Trigger caller cancel/timeout mid-stream on a response body.
6. Exercise retry attempts and redirects.
7. Capture logs/trace exports and assert **zero markers** appear.

### 22.1. Test Body Streaming Separately

Test large and single-use streaming bodies:

- Request bodies still transmit intact with safe logging active.
- Downstream still reads all response body bytes.
- Cancellation/timeouts release `DataBuffer`s, responses, and connections.
- Logging memory does not grow proportionally to payload size.
- Secret canaries in middle/trailing chunks never surface.

Never test solely with tiny bodies and assume production streaming is safe.

### 22.2. Check Loggers Outside Application Code Too

Run integration tests with the deployment's active logger categories, agent instrumentation, and HTTP transports enabled. Frameworks can log secrets even when custom interceptors redact cleanly. If external sinks cannot be captured directly in CI, audit deployment/agent configs and run security smoke tests in an isolated staging environment.

## 23. CI and Code Review: Prevent Unsafe Logging Regressions

A redaction fix can be undone in the next PR when a developer writes:

```java
log.debug("request={}", request);
log.debug("headers={}", headers);
log.debug("body={}", objectMapper.writeValueAsString(dto));
log.error("upstream failed: {}", exception.getMessage());
```

Use multiple layers of control:

- **Static search/lint:** flag patterns logging request/response/headers/bodies or token/password/secret fields.
- **Secret scanning:** scan source, test fixtures, generated artifacts, and accidental credential commits.
- **Code review checklist:** every new log statement must state which fields are logged, why needed, and the policy owner.
- **Unit tests:** safe DTO/projection, casing-independent redaction, log injection.
- **Integration tests:** captured appenders, HTTP servers, trace exporters, and error responses.
- **Configuration checks:** ensure wire logging/body capture is off in production outside approved workflows.
- **Runtime detection:** secret-canary or DLP scanning in test/staging, never sending raw secrets to unauthorized external scanners.

### 23.1. Static Search Does Not Replace Security Tests

Searching for `Authorization` in source catches naive logs, yet misses:

- DTO serializers dumping nested secrets.
- Framework/agent wire logging.
- Exception messages from third-party libraries.
- Unusual custom header names.
- URLs/queries logged via tracing attributes.
- Log collector enrichments or proxy access logs.

Pair static analysis with **canary tests running through real paths**.

### 23.2. Review Rules for Every Log Statement

Reviewers should ask:

1. Which operational question does this event answer?
2. Can a route template/status/error category replace raw data?
3. Could this field carry credentials/PII on another request?
4. Is caller- or upstream-controlled data validated and bounded?
5. Does another layer already log the same event?
6. Which vendors/backends receive this event, and who can read it?
7. Which test proves markers cannot leak?

## 24. Secret Found in Logs: Treat as a Credential Incident

When an access token, refresh token, API key, password, or session cookie appears in logs, **deleting the log line is not enough**. Exact steps follow organizational policy and credential type, typically covering:

1. **Containment:** disable the leaking logger/feature, restrict search/export, and preserve required incident evidence per policy.
2. **Identify scope:** determine which secrets, timestamps, services/replicas, collectors, indexes, archives, and exports received the data.
3. **Revoke/rotate:** invalidate or rotate affected credentials per type; do not wait for expiry while risk remains high.
4. **Invalidate sessions:** if cookies/sessions/refresh tokens leaked, revoke the affected sessions or refresh grants.
5. **Assess access:** check who searched, exported, or downloaded logs, and look for replay or anomalous usage.
6. **Remediate storage:** handle log copies, replicas, backups/archives per retention/deletion and legal-hold rules.
7. **Fix source:** deploy allowlist/redaction at the emitter, plus updated tests and configs.
8. **Verify:** run canary tests, inspect sinks post-rollout, and confirm zero new leaks.
9. **Document:** record scope, impact, rotation/revocation decisions, and follow-up actions.

### 24.1. Never Paste Leaked Secrets into Tickets as Proof

In incident reports, record credential type, owner, timestamps, and an approved secret reference/version or fingerprint—**never paste raw tokens or passwords**. If evidence is required, store it in a restricted incident-evidence vault rather than regular chats, emails, or tickets.

### 24.2. Log Deletion May Face Retention or Legal-Hold Constraints

Never arbitrarily wipe all logs or backups when investigative or legal retention duties apply. Coordinate with security/privacy/legal owners to balance containment and rotation with compliant copy handling. Above all, **credentials must be revoked/rotated** even when log copies cannot be purged instantaneously.

## 25. Token Rotation and Secret Lifecycles

Credentials in outbound HTTP have different lifecycles:

| Secret | Action on Leak | Notes |
| --- | --- | --- |
| Short-lived access token | Revoke if supported; obtain new token | Never rely solely on expiry |
| Refresh token | Revoke grant/session and re-issue | Can mint future access tokens |
| API key | Rotate/revoke key at provider | Controlled consumer rollout |
| Basic username/password | Rotate password/service credential | Check proxy and origin scopes |
| Session cookie | Invalidate session | Identify user/device/session |
| Client secret | Rotate OAuth client secret | Verify all replicas/consumers |
| Private key | Revoke/rotate cert/keypair, verify trust | May need JWKS/truststore updates |
| HMAC signing key | Rotate by key version and check overlap policy | Audit signed requests already issued |

**Never log old or new secret values in rotation events.** Log secret references, key versions, principal aliases, timestamps, and rollout outcomes if approved.

### 25.1. Secret Managers and Log Redaction Have Different Responsibilities

Secret managers provision, store, and rotate credentials; redaction stops credentials from entering telemetry. Using Vault/KMS/secret volumes **provides zero protection** if code logs the fetched value afterward. Conversely, thorough redaction never excuses hardcoding secrets in source.

### 25.2. Keep Tokens Out of Exceptions and Debug DTOs

Avoid putting raw tokens inside:

- Exception constructor messages.
- `toString()` on DTOs/client configurations.
- Lombok-generated `@Data`/`@ToString` on credential-holding classes.
- Record/bean debug dumps or JSON serialization.
- MDC, Reactor Context, baggage, or metric labels.

When runtime objects must hold credentials, exclude those fields from `toString`, serializers, and debug/logging projections, managing visibility and lifecycles explicitly.

## 26. Structured Logging and Log Injection

Structured logging reduces parsing ambiguity yet does not automatically remove sensitive data. A JSON event with an `authorization` field is still a secret leak. Meanwhile, plain-text logs face log injection if user-controlled strings carry newlines, tabs, or escape sequences.

Principles:

- Use logger placeholders/structured arguments rather than concatenating raw input.
- Normalize/validate caller- and upstream-controlled values.
- Cap lengths and strip control characters from permitted fields.
- Never serialize arbitrary objects.
- Never log raw exception messages, bodies, or URIs.
- Version log schemas and enforce field allowlists.
- Verify encoder escaping and final serialized output, not merely pre-serialization objects.

### 26.1. Sample Structured JSON

```json
{
  "event": "outbound_http",
  "service": "order-api",
  "upstream": "inventory",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "status": 200,
  "duration_ms": 84,
  "attempt": 1,
  "outcome": "SUCCESS",
  "correlation_id": "req-test-42"
}
```

No raw URI, query, headers, body, tokens, or customer identifiers appear. If tenant attribution is required, use an approved pseudonym aligned with cardinality and privacy rules.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Only DEBUG can leak secrets." | Exceptions, access logs, traces, metrics, audit events, and proxy logs can all leak. |
| "Redacting `Authorization` is enough." | Cookies, API keys, proxy auth, custom headers, URLs/bodies/errors also hold secrets. |
| "Blacklists catch every token." | New custom fields slip through; prefer allowlist logging. |
| "Masking a few start/end chars is safe." | Prefixes/suffixes can still be sensitive or aid correlation/replay. |
| "Unkeyed SHA-256 of emails anonymizes them." | Subject to dictionary attacks; keyed HMAC remains pseudonymous data. |
| "MDC is convenient for storing tokens." | MDC spreads across logs/callbacks/threads; keep only non-sensitive metadata. |
| "Logging raw URLs is fine for GETs." | Queries/paths can carry tokens, emails, signed URLs, or identifiers. |
| "Small request bodies are safe to log." | Small payloads still carry passwords/payment/PII; streaming adds lifecycle risks. |
| "Redacting headers makes body logging safe." | Header redaction does not parse nested JSON/XML/multipart. |
| "Exception messages are always safe." | Messages can embed URLs, headers, bodies, and upstream diagnostics. |
| "Structured JSON is automatically secure." | JSON can still serialize raw secrets; schemas must allowlist. |
| "Dashboard masking fixes log leaks." | Secrets were already stored/exported before reaching the dashboard. |
| "Wire logging can stay on in production." | Enable only with incident scope, approval, expiry, and testing. |
| "OpenTelemetry never captures headers." | Capture depends on agent/SDK/config; URL/baggage/exception attributes remain sensitive. |
| "Correlation IDs make great metric labels." | High cardinality; keep them in logs/traces, not per-request metric labels. |
| "Secret managers keep tokens out of logs." | Code can still log values after fetching them from a secret manager. |
| "Deleting a log line resolves a token leak." | Must revoke/rotate and check collectors, archives, exports, and access history. |
| "Testing the logger class alone suffices." | Must test framework/transport logs, trace exporters, and all real sinks. |
| "Regex redaction covers all JSON." | Encodings/nesting/schema drift bypass regexes; use typed projections. |
| "No canary in formatted message means no leak." | Can still hide in throwables, MDC, structured fields, or serialized output. |

## 28. Production Checklist

1. **Data classification:** Are tokens, PII, payment data, identifiers, and diagnostics formally classified?
2. **Allowlist:** Do log events include only approved fields without serializing request/response objects?
3. **Headers:** Are `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API keys, and custom secret headers excluded/redacted?
4. **URIs:** Are raw queries/userinfo/sensitive path segments omitted in favor of route templates?
5. **Bodies:** Are raw request/response bodies omitted; do diagnostic projections enforce schemas, byte caps, sampling, and approval?
6. **Exceptions:** Are messages/causes/bodies sanitized; are raw upstream errors withheld from callers?
7. **Structured fields:** Is user input validated/escaped against log injection?
8. **MDC/context:** Does MDC hold only correlation metadata without tokens/PII, cleaned up per lifecycle?
9. **HTTP stack:** Are JDK/RestClient/WebClient/Apache/OkHttp log levels governed per environment?
10. **Tracing:** Are header capture, URL attributes, baggage, and exception events allowlisted/sanitized?
11. **Metrics:** Are tokens, request IDs, emails, raw URIs, and dynamic tenant IDs kept out of labels?
12. **Collectors/storage:** Are TLS, RBAC, encryption, auditing, retention, export, and deletion policies clear?
13. **Wire logging:** Is it off by default; when enabled, does it have an owner, scope, expiry, and evidence redaction?
14. **Secrets:** Are credentials absent from URLs, DTO `toString()`, exceptions, logs, and config dumps?
15. **Tests:** Do secret canaries run across success/error/timeout/cancel/retry/redirect/streaming?
16. **Sinks:** Are app logs, wire logs, trace exporters, JSON encoders, and error responses all captured and checked?
17. **Incident response:** Are revoke/rotate, containment, access review, and copy-remediation playbooks ready?
18. **Review:** Does every new log entry have a documented purpose, field list, owner, and test?

## 29. Practical Exercise

**Scenario:** The Order API calls Inventory with a Bearer token, Payment with an API key, and a forward proxy using Basic credentials. A payment POST hits a timeout; operators enable wire logging and discover canary markers inside trace exports, exception messages, and the log collector. The system runs 8 replicas, each shipping logs via async appenders and an OpenTelemetry exporter.

**Tasks:**

1. List all positions in requests/responses that can hold secrets.
2. Design an `OutboundHttpEvent` containing zero raw requests/responses.
3. Pick which fields to log for Payment POST and which to exclude.
4. Write a header allowlist plus complementary case-insensitive denylist.
5. Explain why query strings and exception messages can leak credentials even with headers redacted.
6. Describe how to lock down OpenTelemetry URL attributes, header capture, and baggage.
7. Design secret-canary integration tests covering success, 401, 500, timeout, redirect, and streaming bodies.
8. Explain why a `ListAppender`-only unit test is insufficient.
9. Once tokens/API keys reach collectors and archives, what actions are required?
10. Propose a policy for enabling temporary wire logging without leaking credentials to the shared SIEM.

**Answer Hints:**

- Use allowlisted metadata: upstream alias, method, route template, status, duration, attempt, outcome, error category, and validated correlation ID.
- Strip `Authorization`, `Proxy-Authorization`, `Cookie`, API keys, Basic proxy credentials, raw URI/query, bodies, raw exception messages, and tokens in trace attributes/baggage.
- Never log Payment POST bodies; emit an outcome projection omitting payment tokens, cards, and customer identifiers.
- Capture HTTP logs using fake servers and canary markers; assert across formatted messages, throwables, MDC, structured JSON, trace exporters, and collector output.
- On secret leaks: containment, revoke/rotate, access review, handle copies per retention/legal policy, fix source, and verify post-rollout.
- Enable wire logging strictly with scoped targets and time limits, synthetic data if possible, restricted access, and verified pre-export redaction.

## 30. Summary

**Masking tokens, passwords, and sensitive data in logs begins with event design, not waiting until dashboards display data.**

- **Allowlist logging** records only purposeful metadata: upstream, method, route template, status, duration, outcome, and validated correlation IDs.
- **Never log by default:** `Authorization`, `Proxy-Authorization`, `Cookie`, API keys, passwords, raw URLs/queries, request/response bodies, or unsanitized exception messages.
- **Redaction is defense in depth**; blacklists cannot predict every custom header or field. Never rely on naive masking/hashing for a false sense of security.
- **Every HTTP stack has its own log emitters:** RestClient interceptors, WebClient filters, JDK diagnostics, Apache wire logs, OkHttp `HttpLoggingInterceptor`, and tracing instrumentation must all be governed.
- **MDC/tracing/metrics are outputs too:** keep secrets out of context/baggage and avoid raw URLs or high-cardinality labels.
- **Test with secret canaries** across success, error, retry, timeout, cancel, redirect, and streaming; capture every sink, not just one logger.
- **Log storage carries independent access, retention, and backup lifecycles.** When secrets leak, revoke/rotate and investigate all copies/exports rather than deleting one log line.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, a reliable HTTP client must both handle requests/responses accurately and protect data across the entire telemetry pipeline. Log enough to diagnose issues, recording only what is genuinely needed and approved.
