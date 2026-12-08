# Redacting Sensitive Data in URLs, Headers, and Error Messages

Logs are an essential data source for operating Apache Tomcat: identifying which requests failed, which applications have rising latency, whether Connectors are rejecting connections, and whether a WAR deployment encountered issues. However, **logs themselves can become a repository of secrets** when HTTP requests, responses, exceptions, or business data are recorded verbatim. A URL containing an account recovery token, an `Authorization` header, a session cookie, a database connection string, or a stack trace can persist across multiple log collection systems far longer than the credential's lifetime.

For the **Logging** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, this lesson focuses on **redacting, avoiding recording, and minimizing sensitive data in URLs, headers, and error messages** when building and operating Java applications running on Tomcat. The context spans Connectors, servlets, filters, classloaders, WARs, sessions/JNDI, TLS, and production monitoring tools. The goal is not merely finding a regular expression to replace the word "password", but designing safe data boundaries end-to-end along the request path.

**Priority rule:** *do not collect sensitive data unless genuinely necessary; if data is needed for investigation, keep only selected/normalized fields; if data has already leaked, treat it as a security incident.* Redacting in one access log line does not automatically make all reverse proxies, application logs, traces, exception trackers, and other log copies safe.

## 1. Learning Objectives

After completing this lesson, the reader will be able to:

1. Identify secrets and personal data that can appear in **URL paths, queries, HTTP headers, cookies, request bodies, and exceptions**.
2. Distinguish **data minimization, allowlisting, redaction, masking, pseudonymization**, and hashing.
3. Explain the behavior of common Tomcat `AccessLogValve` directives such as `%r`, `%U`, `%q`, `%{Header}i` and the risks of `combined` access logs.
4. Design minimal access logs that still capture **HTTP status, method, route, latency, and correlation ID** for incident handling.
5. Avoid directly writing `Authorization`, `Cookie`, `Set-Cookie`, API keys, tokens, session IDs, query strings, and sensitive payloads.
6. Use structured logging and an **allowlist**-based redaction layer in Java applications; prevent log injection/CRLF.
7. Configure Tomcat `ErrorReportValve` and error pages so stack traces, file paths, container versions, or database messages are not returned to clients.
8. Distinguish error content returned to users from data retained in internal logs.
9. Check for leaks across Tomcat, reverse proxies, frameworks, APM/tracing, log collectors, and centralized storage.
10. Respond when tokens/credentials appear in logs: revocation, controlled copy deletion, containment, and process improvement.

## 2. Threat Model: How Do Logs Leak?

A request traverses multiple layers and can be logged multiple times:

~~~mermaid
flowchart LR
    C[Browser / API client] --> P[WAF / reverse proxy]
    P --> T[Tomcat Connector]
    T --> F[Filter / Servlet / framework]
    F --> D[(DB / downstream services)]
    P --> LP[Proxy logs]
    T --> LT[Tomcat AccessLogValve / JULI]
    F --> LA[Application logs]
    F --> TR[Tracing / APM]
    LP --> COL[Log collector]
    LT --> COL
    LA --> COL
    TR --> COL
    COL --> SIEM[(SIEM / log storage)]
~~~

If a client sends:

~~~http
GET /reset?token=lab-secret-example&email=alice%40example.test HTTP/1.1
Host: app.example.test
Authorization: Bearer lab-token-example
Cookie: JSESSIONID=lab-session-example
Referer: https://portal.example.test/welcome?invite=lab-invite
User-Agent: ExampleClient/1.0
~~~

secrets may be written in multiple places:

| Location | Data Easily Leaking into Logs | Consequence |
|---|---|---|
| Reverse proxy access log | Request line with query, `Referer` | Tokens/invite codes exist outside Tomcat |
| Tomcat `AccessLogValve` | `%r`, `%q`, `%{Authorization}i`, `%{Cookie}i` | Secrets stored in access log files |
| Servlet/Filter logging | Dumping whole request/headers/body | Credentials, PII, and business payloads |
| Framework logs | Handler exceptions, SQL args, security debug | Exposes identity, inputs, SQL parameters |
| Tomcat JULI/Container | Exception messages, diagnostics at `DEBUG`/`FINE` | Paths, configurations, sensitive details |
| APM/tracing | `http.url`, span attributes, baggage | Queries, tokens, or user data shipped to SaaS |
| HTTP error response | Stack traces, exception text, server version | Clients receive sensitive metadata |
| Log shipping/storage | Raw logs or archive copies | Expands who/what systems can read secrets |

Even if Tomcat does not log request bodies, a custom application Filter or HTTP tracing middleware might still log them. From a defensive standpoint, audit **all log producers**, not just a single `localhost_access_log.*.txt` file.

### 2.1. Who Can Read Logs?

Groups to consider include operators, developers, observability vendors, support staff, security teams, automation with log query access, and any attacker who compromises the log store. A long-lived token remains active even if the original log is deleted while copies remain indexed or exported.

Log read access must be governed like production data access: role-based access, storage retention limits, encryption, access auditing, and breach-response procedures.

## 3. Classifying Which Data Needs Protection

| Data | Illustrative Example | Default Handling |
|---|---|---|
| Passwords, OTPs, recovery codes | `password=...`, `otp=...` | Never log; revoke/rotate if exposed |
| Access/refresh tokens | `Authorization: Bearer ...` | Never log verbatim |
| Session identifiers | `JSESSIONID` | Never log values; log safe session status/metadata only |
| API keys, client secrets | `X-API-Key`, OAuth `client_secret` | Never log; mask before every sink |
| Cookies | `Cookie`/`Set-Cookie` | Never log in full; omit by default |
| URL query parameters | `?token=...&email=...` | Avoid queries in request/access logs |
| URL path identifiers | `/users/alice@example.test`, `/download/secret...` | Use route templates instead of raw paths if sensitive |
| PII | Emails, phone numbers, customer identifiers | Minimize; pseudonymize when justified and needed |
| Payment and financial data | Card numbers, CVV, bank accounts | Never log card numbers/CVV; comply with applicable regulations |
| Database secrets | JDBC URLs with passwords, DB connection exceptions | Never write raw connection strings with credentials |
| Client-sent headers | `Referer`, `User-Agent`, `X-Forwarded-For` | Treat as untrusted; cap length and guard against injection |
| Request/response bodies | Login JSON, personal details | Do not enable body logging by default |
| Server internals | File paths, stack traces, class names/versions | Never return to clients; restrict in internal logs |

**You cannot rely solely on key names to determine safety.** Tokens can appear in query parameters named `code`, `state`, `ticket`, or `assertion`, or sit directly in the path. Stripping only `password=` leaves other locations exposed.

### 3.1. Distinguishing Data-Hiding Techniques

| Measure | Approach | Limitation |
|---|---|---|
| **Do not collect** | Omit sensitive queries, headers/bodies | Safest when the data is unnecessary |
| **Allowlist** | Log only method, route template, status, latency | Requires maintaining valid field lists |
| **Redaction** | Replace values with `[REDACTED]` | Must run before logs are emitted |
| **Masking** | Keep very few non-sensitive characters | Can still leak if tokens are short/guessable |
| **Pseudonymization** | Use an alias in place of user identifier | Requires managing mappings/reversibility |
| **Hashing** | Hash a value for stats/tracking | Not inherently anonymous; low-entropy data can be brute-forced |
| **HMAC** | HMAC with secret key for correlatable identifiers | Must protect key, manage rotation, and define purpose |

For instance, a SHA-256 hash of an email **does not automatically ensure privacy**: attackers can test common email lists to recover correlations. If you genuinely need to recognize records for the same user without storing emails, use HMAC with a protected key, scoped usage, and bounded retention; even then, the output may still count as personal data under policy.

### 3.2. Minimize Rather Than Redact After Storage

Log transformation:

~~~text
GET /reset?token=secret123 -> GET /reset?token=[REDACTED]
~~~

only reduces risk if redaction happens **before** the token hits any sink. If Tomcat's raw access log still contains `secret123` and only the SIEM masks copies at display time, the data was already collected and may sit in storage, indexes, and backups.

Prefer the design:

~~~text
HTTP request -> select safe fields -> structured log -> collector
~~~

over:

~~~text
HTTP request -> raw full dump -> collector -> redact in dashboard
~~~

## 4. Why Are URLs Especially Dangerous?

URLs routinely appear in:

- Access logs of browsers, proxies, gateways, CDNs, and Tomcat.
- Browser history, bookmarks, analytics, and crash reports.
- `Referer` headers sent to third parties depending on `Referrer-Policy` and navigation context.
- Tracing spans such as `url.full`, `http.url`, or similar fields.
- Error messages, reverse proxy diagnostics, and customer support tools.

Therefore, **never place passwords, Bearer tokens, API keys, OTPs, or refresh tokens in URLs**. Even over HTTPS, paths and queries can be logged at both ends of the connection and at TLS terminators. HTTPS protects data **in transit appropriately**, not from being logged unredacted at endpoints.

### 4.1. Query Strings with Tokens

Leaky design:

~~~http
GET /api/export?access_token=lab-token&customerEmail=alice@example.test HTTP/1.1
~~~

Better API design:

~~~http
GET /api/export HTTP/1.1
Authorization: Bearer lab-token
~~~

**Note:** moving tokens to `Authorization` does not mean that header may be logged. It merely eliminates exposure via URLs/history/`Referer`; loggers must still actively exclude authentication headers.

Some special flows (e.g., magic links or password reset links) still require sending a one-time code in a URL. In those cases:

1. Use short-lived, single-use tokens or tokens invalidated upon consumption.
2. Restrict token scope and protect against replay.
3. Never log request URLs/queries containing tokens at any hop.
4. Set an appropriate `Referrer-Policy` and avoid loading third-party resources on the token-receiving page.
5. After validating the token, redirect to a clean URL (without the token).
6. Maintain a revocation procedure if links/tokens leak.

### 4.2. Path Segments Can Also Be Sensitive

Examples:

~~~text
/customers/alice@example.test/invoices/2026
/download/one-time-secret-abc
/patients/0123456789/records
~~~

Simply removing `%q` from access logs **does not solve** these URLs, because paths still appear via `%U` or `%r`. When designing new APIs, use opaque meaningless IDs where appropriate, and prefer logging **route templates** like `/customers/{customerId}/invoices/{year}` instead of raw paths.

If storing raw paths is mandatory for investigations, apply data classification, specialized redaction tools, and restricted access/retention; never treat paths as public data.

### 4.3. Encoding and Double Encoding

A query may contain:

~~~text
token=a%2Bb%2Fc
token=a%252Bb%252Fc
email=alice%40example.test
~~~

If redaction relies on regexes matching literal `@` or `/`, URL-encoded data will slip past. Conversely, repeatedly decoding in a loop can trigger errors or unexpected mutations. The safer approach is **not logging raw queries**, or parsing once per standard, extracting only allowlisted keys, capping length, and avoiding arbitrary normalization.

## 5. What Can Tomcat `AccessLogValve` Record?

Tomcat provides `org.apache.catalina.valves.AccessLogValve` to write HTTP access logs. Patterns select fields from requests and responses. Key codes to remember:

| Directive | Typical Meaning | Risk |
|---|---|---|
| `%m` | HTTP method | Low sensitivity, still bound input |
| `%U` | Requested URL path, excluding query string | Path may still carry tokens/PII |
| `%q` | Query string, typically prefixed with `?` | Can contain credentials or personal data |
| `%r` | First line/request line | Usually contains **both path and query** |
| `%s` | HTTP response status | Usually safe |
| `%b` / `%B` | Response byte count | Usually safe; check policy |
| `%D` / `%T` | Processing duration in units defined by docs | Usually safe |
| `%a` | Client IP per request/proxy handling | Personal data in many contexts |
| `%h` | Remote host | Can identify clients |
| `%u` | Authenticated remote user | Sensitive identity |
| `%{Header}i` | Specific request header | Very dangerous if logging `Authorization`/`Cookie` |
| `%{Header}o` | Specific response header | Dangerous if logging `Set-Cookie`/`Location` |
| `%{name}c` | Specific request cookie | Can expose session identifiers |
| `%{name}r` | Specific request attribute | Depends on who sets it and whether it is sensitive |

These codes and suffixes belong to Tomcat `AccessLogValve`, **not** identical across every logging framework. Consult documentation for the exact Tomcat 9/10.1/11 version running.

### 5.1. `common`/`combined` Patterns and Risks

A typical `common` pattern expands to:

~~~text
%h %l %u %t "%r" %s %b
~~~

A `combined` pattern typically appends:

~~~text
"%{Referer}i" "%{User-Agent}i"
~~~

These patterns help traditional operations, yet **`%r` can log queries** and `Referer` can carry tokens/PII from prior pages. `User-Agent` is client-controlled data that can hold huge strings or log-polluting payloads.

Do not assume `pattern="combined"` is safe on password-reset endpoints, OAuth callbacks, or APIs passing personal data in queries. Never assume "Tomcat automatically strips queries" without verifying the active pattern.

### 5.2. Easily Exposed Header Fields

**Do not** add these directives to access logs:

~~~text
%{Authorization}i
%{Proxy-Authorization}i
%{Cookie}i
%{Set-Cookie}o
%{X-API-Key}i
%{X-Auth-Token}i
~~~

They can store tokens, cookies, or API keys in logs. For `Location` response headers, values can contain codes/tokens during unsafe redirects; never log verbatim without an explicit data policy.

### 5.3. Is Logging `%u` Necessary?

`%u` logs the container-authenticated remote username, not an "anonymous code." If the app uses its own security framework, this field may be empty or differ from the framework's identity. When tracking user actions is required, consider a **pseudonymous stable identifier** from an authenticated source, paired with retention/role controls, instead of always logging usernames/emails.

## 6. Configuring `AccessLogValve` by Data-Minimization Principles

For services handling sensitive data, start by avoiding raw URLs and queries. **Basic sample** in a `Host` in `server.xml`:

~~~xml
<Host name="localhost" appBase="webapps"
      unpackWARs="true" autoDeploy="false">
    <!-- Illustrates only the Valve; keep existing Host elements. -->
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="access_safe."
           suffix=".log"
           rotatable="true"
           pattern="%t %m %s %D %b" />
</Host>
~~~

Fields in the pattern:

~~~text
timestamp method status duration_ms response_bytes
~~~

They **contain no raw paths, queries, headers, cookies, or usernames**. This pattern helps track instance-wide trends; its drawback is not showing which route failed. You can add an **application-normalized route template** and request ID as shown below, instead of putting `%r` in logs.

Hypothetical output example:

~~~text
[28/Nov/2026:10:20:30 +0700] GET 200 15 842
[28/Nov/2026:10:20:31 +0700] POST 503 108 271
~~~

This is illustrative output; timestamp formats/values depend on pattern and actual configuration. In the current Tomcat version, `%D` is processing time in **milliseconds**; if you need a different resolution, consult the `AccessLogValve` documentation for your exact version rather than inferring from Apache HTTP Server syntax.

### 6.1. Do Not Replace the Whole Host or Add Two Uncontrolled `AccessLogValve`s

The XML above only shows where a Valve goes, not a complete `server.xml`. If the Host already has an `AccessLogValve` using `combined`, **edit or replace the active Valve**; adding a second safe Valve while the old Valve continues logging raw request lines **does not stop the leak**.

A system may have `AccessLogValve`s at Engine, Host, or Context, plus a reverse proxy's own access log. After changes, verify **all log records** emitted for a single request to ensure there isn't one safe copy and another copy still leaking tokens.

### 6.2. Using Application-Controlled Request Attributes

Tomcat `AccessLogValve` reads request attributes via `%{name}r`. An application can set safe attributes:

~~~text
safeRoute=orders.list
requestId=4e21c6a1-77d2-4d76-b5f1-233a7db4b5ab
~~~

and configure:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_safe."
       suffix=".log"
       pattern="%t %m %s %D %{safeRoute}r %{requestId}r" />
~~~

**Safety requirement:** these attributes must be generated by server-side code, bounded in characters/length, and never copied straight from client-controlled queries/headers. When unset, the logger writes a placeholder or empty marker per implementation. If a request is rejected before entering the Filter, attributes set by the Filter will be absent; that is normal behavior, not a reason to fall back to logging raw URLs.

### 6.3. Should `conditionIf`/`conditionUnless` Be Used to Skip Logs?

Some Tomcat versions let `AccessLogValve` skip requests based on a request-attribute condition. This **helps control volume**, yet for sensitive requests, skipping access logs altogether destroys the audit trail. Instead of dropping URLs containing credentials, log a minimal event (method/status/route ID) rather than suppressing every record of the request.

Never treat `conditionUnless` as a data-redaction mechanism: it decides **whether to write the whole entry**, not how to redact individual fields.

### 6.4. Fields That Can Still Be Sensitive in a Minimal Pattern

Timestamps and statuses can sometimes correlate to user actions; IPs, usernames, and request IDs can become personal data when joined with other systems. Thus **minimization does not mean complete anonymity**. Access controls, retention, and purpose limits still apply.

## 7. How to Log Routes Without Logging Path Parameters

In an API:

~~~text
GET /customers/alice@example.test/orders/42
~~~

the raw path exposes an email. A safer log:

~~~json
{
  "event": "http_request_completed",
  "method": "GET",
  "route": "/customers/{customerId}/orders/{orderId}",
  "status": 200,
  "duration_ms": 23,
  "request_id": "generated-server-id"
}
~~~

A route template is the **pattern name declared in the router**, not a raw path scrubbed afterward with a regex for emails. When the framework exposes route metadata (such as handler-mapping best-matching pattern), use it once routing completes. When unmatched, log a code such as `unknown_route` or `unmatched`—never fall back to the raw URL.

### 7.1. Simple Servlet Mapping

In plain Servlets, `HttpServletRequest.getHttpServletMapping()` (Servlet 4.0+) provides the mapping pattern, e.g. `/orders/*`:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletMapping;

public final class RouteLabel {
    private RouteLabel() {}

    public static String fromServletMapping(
            HttpServletRequest request) {
        HttpServletMapping mapping = request.getHttpServletMapping();
        return mapping == null
                ? "unmatched"
                : mapping.getPattern();
    }
}
~~~

This is a *Servlet-level mapping*, not necessarily a granular REST route. If one `DispatcherServlet` maps `/` for all Controllers, `getHttpServletMapping().getPattern()` returns only the generic pattern and cannot replace Spring MVC's route metadata. Use framework-appropriate mappings and **ensure they come from server configuration, never user URLs**.

### 7.2. 404s, Strange URLs, and Scanners

Unmatched requests are where attackers probe unusual URLs, long payloads, or dangerous encodings. Never log full URLs just to "see what scanners are probing" inside general production logs containing PII. Instead log:

~~~text
event=unmatched_route method=GET status=404 request_id=...
~~~

If security teams need specific payload investigation, design a **dedicated security telemetry channel with filtering, rate caps, strict access, and short retention**, rather than turning on raw URL logging system-wide.

## 8. Headers: Collect Only What Is Proven Safe

HTTP headers are controlled by multiple parties:

- Clients send `Authorization`, `Cookie`, `User-Agent`, `Referer`, and custom headers.
- Reverse proxies may add `X-Forwarded-*`, `Forwarded`, trace IDs, or identity headers.
- Apps/containers add response headers like `Set-Cookie`, `Location`, `WWW-Authenticate`.

A solid rule of thumb is **do not log request/response headers by default**. When debugging a specific header is necessary, add only the **approved header name** with type-normalized values—never enable "dump all headers."

### 8.1. Why Is `Authorization` Especially Dangerous?

Examples:

~~~http
Authorization: Bearer lab-access-token
Authorization: Basic bGFiOm9ubHktZXhhbXBsZQ==
Proxy-Authorization: Basic bGFiOnByb3h5
X-API-Key: lab-api-key
~~~

Bearer tokens and API keys grant access to anyone holding the string until expiration/revocation. `Basic` headers merely Base64-encode `username:password`—**not password encryption**. Never log full values, and never log them thinking Base64 is "encoded safely."

To analyze auth failures, log **outcome codes** from the authentication layer:

~~~text
event=auth_failure
reason=token_expired
scheme=bearer
request_id=...
~~~

Do not log token prefixes/suffixes by default. Even partial tokens can be sensitive depending on the system; logging JWT claims must consider personal data, scope, and correlation risks.

### 8.2. `Cookie` and `Set-Cookie`

~~~http
Cookie: JSESSIONID=lab-session-id; preference=light
Set-Cookie: JSESSIONID=lab-new-session-id; Path=/; Secure; HttpOnly
~~~

Tomcat and frameworks use cookies as session credentials. A valid `JSESSIONID` can be replayed to hijack a session until invalidated server-side. Therefore:

- Never use `%{JSESSIONID}c` or `%{Cookie}i` in access logs.
- Never log raw `Set-Cookie` response headers.
- To measure session activity, log flags like `session_present=true`, never the ID.
- For `logout`/session rotation debugging, log event names and request IDs, never old/new session identifiers.

### 8.3. `Referer` and `Location`

`Referer` contains the previous page's URL, which may include queries with login codes, searches, or personal data. `Location` can contain redirect URLs with queries. Exclude both from default logs; if traffic attribution is required, extract a **validated and canonicalized origin/hostname** or use a purpose-built attribution source.

### 8.4. `X-Forwarded-For` and Client IP

IP addresses can be personal data; `X-Forwarded-For` strings can also be forged by attackers. When logging IPs for security/rate limiting:

1. Define the reverse proxy chain of trust.
2. Let Tomcat/proxies resolve trusted client IPs using verified configuration.
3. Never log entire client-sent forwarded headers.
4. Consider pseudonymization or limited retention for analytics.

`RemoteIpValve` resolves IPs/protocols from trusted proxies; it is **not** a sensitive-data redaction tool.

### 8.5. `X-Request-ID` and Trace Headers

Do not trust client-supplied `X-Request-ID` strings to log verbatim. They can be overly long, include newlines, or carry identifying data. Instead:

- Generate a fresh request ID at the trusted ingress boundary.
- Accept an external ID only if it passes strict allowlisted format/length checks.
- Link upstream IDs to internal IDs in a separate validated field.

Headers like `traceparent`, `tracestate`, and `baggage` are not automatically harmless either. `baggage` is especially prone to carrying PII if developers insert emails/user IDs; never blindly forward it to logging/tracing.

## 9. Request/Response Bodies: Never Dump by Default

Payloads easily carry secrets:

~~~json
{
  "username": "alice",
  "password": "lab-password",
  "otp": "123456",
  "payment": {
    "card_number": "lab-only-number",
    "cvv": "000"
  }
}
~~~

A Filter doing `log.debug("requestBody={}", body)` is a massive leak source. Watch out for:

- URL-encoded forms, multipart uploads, JSON, XML, GraphQL variables, and binary bodies.
- Framework HTTP trace/debug modes that log bodies/headers automatically at high log levels.
- HTTP clients like `RestTemplate`/`WebClient`/`OkHttp`/`Feign` or downstream proxies with their own loggers.
- Body buffering/wrapping for logging increasing memory usage and breaking streaming, uploads, or nonblocking I/O.

Access/audit logs rarely **need request bodies**. If you need a business attribute, log selected fields from validated models:

~~~text
event=order_create_validation_failed
reason=quantity_out_of_range
route=orders.create
request_id=...
~~~

Never log `dto.toString()` or whole-object JSON serializations, since new sensitive fields added later to the model will silently leak into logs.

### 9.1. Response Bodies Can Also Be Sensitive

Responses returning customer profiles, tokens, or financial reports can leak just like request bodies. Never turn on body logging to debug 5xx errors in systems handling real data. Use synthetic data or controlled staging environments for reproduction.

### 9.2. `Content-Type` Does Not Prove Safety

An `application/json` payload can contain passwords; a `text/plain` payload can contain session tokens. Never use `Content-Type` alone as justification to log a body. Decide by **schema, endpoint, field classification, and processing purpose**.

## 10. Allowlist-Based Structured Logging

A safe entry does not need to replay the entire request; it needs to answer operational questions: *which request, which route, how long did it take, what was the outcome, and where are protected details if needed?*

Event example:

~~~json
{
  "timestamp": "2026-11-28T10:20:30Z",
  "service": "orders-api",
  "event": "http_request_completed",
  "route": "orders.read",
  "method": "GET",
  "status": 200,
  "duration_ms": 18,
  "request_id": "e633ed1b-13fb-4b16-b315-5f24da5ff214"
}
~~~

The JSON format is illustrative, not tied to one logging framework. Absent fields: query, raw path, email, raw user ID, request body, `Authorization`, `Cookie`, and response body.

### 10.1. Build Events from Safe Fields, Never Dump Objects

Java example using SLF4J (with app-configured formatter/encoder):

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuditEvents {
    private static final Logger LOG =
            LoggerFactory.getLogger(AuditEvents.class);

    private AuditEvents() {}

    public static void requestCompleted(String route,
                                        int status,
                                        long durationMillis,
                                        String requestId) {
        String safeRoute = switch (route) {
            case "orders.list", "orders.read", "orders.create" -> route;
            default -> "unclassified_route";
        };
        LOG.info("event=http_request_completed route={} status={} duration_ms={} request_id={}",
                safeRoute, status, durationMillis, requestId);
    }
}
~~~

This pattern assumes `requestId` is server-generated with a fixed format, not copied verbatim from headers. Use an **application-defined** route key instead of passing `request.getRequestURI()`. A strictly controlled route list prevents a Controller change from accidentally pulling PII into logs.

To supply a concrete route to `AccessLogValve`, a Servlet/Controller can set:

~~~java
request.setAttribute("safeRoute", "orders.read");
~~~

Then `%{safeRoute}r` reads that attribute. Never populate the attribute from a client-sent `route=...` query param.

### 10.2. Log Error Codes Instead of Raw Failing Data

Instead of:

~~~java
// Avoid:
logger.warn("Invalid request: " + request.getQueryString());
logger.error("Login failed, password=" + submittedPassword);
logger.error("Payment request rejected: {}", paymentDto);
~~~

log an event with a reason code:

~~~java
logger.warn("event=request_rejected reason={} route={} request_id={}",
            "INVALID_INPUT", "payments.submit", requestId);
~~~

Do not log `paymentDto.toString()`. A DTO may start with harmless fields and later gain passwords, identity documents, or card data while the old logger stays unchanged.

### 10.3. Never Log SQL Queries with Parameters

Unsafe example:

~~~text
Executing SQL: SELECT * FROM users WHERE email='alice@example.test'
Authorization failed for token=lab-token
~~~

Replace with:

~~~text
event=db_query_failed statement_id=users.find_by_email sqlstate_class=08 request_id=...
event=auth_failure reason=invalid_token route=users.read request_id=...
~~~

A `statement_id` or query fingerprint lets investigators locate the exact SQL in source without logging PII parameters. Some JDBC proxies/ORMs with `show_sql` or parameter-binding trace enabled can bypass application log wrappers; manage those loggers separately.

## 11. Correlation IDs and MDC Without Leaking Requests

A random request ID joins logs across proxy, Tomcat, application, and downstream services without writing raw URLs/tokens.

### 11.1. Filter Generating Server-Side Request IDs

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import java.io.IOException;
import java.util.UUID;

@WebFilter("/*")
public class RequestIdFilter implements Filter {
    @Override
    public void doFilter(ServletRequest servletRequest,
                         ServletResponse servletResponse,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request =
                (HttpServletRequest) servletRequest;
        HttpServletResponse response =
                (HttpServletResponse) servletResponse;

        String id = UUID.randomUUID().toString();
        request.setAttribute("requestId", id);
        response.setHeader("X-Request-ID", id);

        MDC.put("requestId", id);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

Design notes:

- `UUID.randomUUID()` produces an ID with safe format/length for correlation without putting user-controlled input into log IDs.
- `request.setAttribute()` gives `AccessLogValve` and downstream Servlets a shared ID.
- `MDC.remove()` in `finally` prevents a prior request's ID from remaining in the thread pool and leaking into the next request.
- The `X-Request-ID` response header lets users provide a support reference code without exposing private data.

This example covers **synchronous Servlet dispatch** only: with `AsyncContext`, completion may happen on another thread, and MDC is `ThreadLocal` so it **does not automatically propagate**. Use framework-supported context propagation, clean up in async/completion callbacks, and test `ERROR`/`ASYNC` dispatches too. Filters do not run on failures occurring before Servlets (e.g., TLS handshake failures); proxies/containers need separate correlation at those layers.

### 11.2. Request ID Headers from Upstream

If the app sits behind a trusted proxy and needs to accept the gateway's request ID, the gateway must validate format, cap length, and **overwrite** invalid client-supplied IDs. An attacker could otherwise send another request's ID to confuse audits or inject newlines into logs.

If preserving an external request ID, store it separately:

~~~text
internal_request_id = server-generated UUID
upstream_request_id = validated bounded token from trusted gateway
~~~

Never use `X-Forwarded-For`, `User-Agent`, or any raw header as the internal correlation ID.

### 11.3. `ThreadLocal`, Sessions, and Cross-Context Contamination

Tomcat reuses worker threads across requests. If logging context (MDC, `ThreadLocal`, thread name) is not cleaned up, user B's request logs can carry user A's ID/user. That is both an observability bug and a cross-session data leak.

In `finally`, clear all MDC keys added by the request, not just `requestId`. With custom Executors or `CompletableFuture`, propagate context explicitly and **never retain full `HttpServletRequest`/`HttpSession` objects** in long-lived background tasks.

## 12. Redaction Utility: Example and Limitations

If a component genuinely must sanitize a fixed field set, use an **allowlist** rather than scanning arbitrary strings with regexes:

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class SafeLogFields {
    private static final Set<String> SAFE_METHODS =
            Set.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");
    private static final Set<String> SAFE_ROUTES =
            Set.of("orders.list", "orders.read", "orders.create");

    private SafeLogFields() {}

    public static String method(String value) {
        if (value == null) return "UNKNOWN";
        String normalized = value.toUpperCase(Locale.ROOT);
        return SAFE_METHODS.contains(normalized) ? normalized : "OTHER";
    }

    public static String route(String value) {
        return SAFE_ROUTES.contains(value) ? value : "unclassified_route";
    }

    public static Map<String, Object> event(
            String method, String route, int status, long elapsedMillis) {
        return Map.of(
                "event", "http_request_completed",
                "method", method(method),
                "route", route(route),
                "status", status,
                "duration_ms", Math.max(0L, elapsedMillis));
    }
}
~~~

Here, the only loggable values are enums, route codes, and numeric fields. There is no `sanitize(anyObject)` function called blindly on passwords, JSON bodies, or `Throwable`s. On Java 11 or earlier, replace the earlier `switch` expression with compatible syntax; this class uses Java 9+ `Set.of`/`Map.of`.

### 12.1. When You Truly Must Accept a Free-Form String

Occasionally you must log a non-enum value, such as a partner workflow code. You can restrict characters and length with an allowlist, though **this is not a general sensitive-data protection mechanism**.

~~~java
public static String boundedCode(String input) {
    if (input == null) return "missing";
    if (input.length() > 64) return "invalid";
    if (!input.matches("[A-Za-z0-9._-]{1,64}")) return "invalid";
    return input;
}
~~~

This blocks newlines/control characters, not a secret token that **happens** to consist only of letters, digits, dots, and hyphens. Therefore, use it strictly for fields already classified as non-sensitive—never to "clean" an `Authorization` token for logging.

### 12.2. Why Not Rely on a Single Secret Regex?

All of the following strings can carry the same password:

~~~text
password=lab-secret
PASSWORD = "lab-secret"
pwd: lab-secret
%70%61%73%73%77%6F%72%64=lab-secret
{"credentials":{"secret":"lab-secret"}}
~~~

A log-scanning regex struggles to cover JSON/XML nesting, Unicode, URL encoding, multiline stack traces, and every framework field name. Regexes also produce false positives that break debugging or false negatives that lull operators into thinking logs are clean.

Key-based redaction remains useful as a **secondary defense layer** in log collectors, never as an excuse to dump full HTTP requests into the logging pipeline.

### 12.3. Log Injection and Newline Characters

An attacker may send:

~~~text
User-Agent: ExampleClient
AUTH_SUCCESS user=admin
~~~

If raw headers are concatenated into multiline text logs, an attacker can forge **fake log entries** and mislead investigators into thinking authentication succeeded. Beyond CR/LF, account for tabs, ANSI escape sequences, Unicode line separators, and oversized inputs.

Mitigations:

- Do not log raw headers/paths/queries unless needed.
- Use structured logging encoders that escape inputs properly.
- Cap field lengths and attribute/tag counts.
- Never let clients choose field names in structured events.
- Test control characters, encoded payloads, and multiline inputs.

## 13. What Can Exception Messages and Stack Traces Expose?

When a request fails, frameworks/Servlets typically hold a `Throwable` with a message, cause chain, and stack trace. While useful in technical logs, this data **should never be sent straight to clients** and is not always safe to copy verbatim into centralized logs.

Examples of data exceptions can carry:

| Error Source | Data Potentially Exposed |
|---|---|
| JDBC/driver | JDBC URL, database hostname, schema, SQL statement, bind parameters |
| Authentication/OIDC | Tokens/redirect URIs, claims, sessions, usernames, provider details |
| Servlet validation | Raw inputs, emails, path/query, and body values |
| File upload | Temporary file paths, filenames, tenant names |
| File/classloader | `CATALINA_BASE`, app/JAR paths, internal class names |
| HTTP client | Full upstream URLs, `Authorization` headers, or response bodies |
| Template engine | Rendered parameters, full model/object data |
| JSON binding | Request field values or errors quoting body text |

### 13.1. Separating Client Responses from Internal Diagnostic Logs

**Response to client:** include only HTTP status, a stable error code, a non-leaking message, and a request ID.

**Internal log:** include error type, safe code, service/route, request ID, safe dependency identifier, and latency; full stack traces only after risk evaluation and into a properly protected sink.

Response example:

~~~json
{
  "error": "INTERNAL_ERROR",
  "message": "Unable to process request.",
  "request_id": "e633ed1b-13fb-4b16-b315-5f24da5ff214"
}
~~~

Never put `exception.getMessage()`, `exception.toString()`, `stackTrace`, or full request URLs into JSON errors returned to clients.

### 13.2. Logging a `Throwable` Can Also Leak Data

Example:

~~~java
// Evaluate carefully before using with real data.
logger.error("Request failed", exception);
~~~

SLF4J/logging backends print cause chains and exception messages. If a JDBC driver embeds a password-bearing JDBC URL inside its exception message, the call above exposes it even though the developer never printed `password` directly.

Minimal logging sample:

~~~java
logger.error(
        "event=internal_error route={} error_type={} request_id={}",
        "orders.read",
        exception.getClass().getSimpleName(),
        requestId);
~~~

For errors needing stack traces to diagnose, consider a **dedicated diagnostic channel with strict access controls**, reviewed exception classes and field redaction, and short retention; do not assume every log aggregator may store raw stack traces. Avoid stripping so much detail that serious incidents become undiagnosable; tier data by audience and purpose.

### 13.3. Never Log the Same Exception Repeatedly Across Layers

If the repository logs `SQLException`, the service logs the same `Throwable`, the Controller logs it again, and Tomcat logs an uncaught exception, the same secret can appear four times in different logs. Designate one layer as primary logger, attach a request ID, and propagate exceptions cleanly without leaking data.

For example, the repository throws a classified exception, the service attaches an error code, and the Controller/central exception handler logs **one** safe event and returns a generic response. JVM/container errors outside the webapp need separate JULI policies.

## 14. `ErrorReportValve`: Preventing Tomcat from Returning Detailed Error Pages

Tomcat uses `org.apache.catalina.valves.ErrorReportValve` to generate an error report when a request fails and the response has not yet been handled properly. If detailed reports are enabled, clients can receive stack traces, exception messages, and server version/configuration details.

Example Host configuration:

~~~xml
<Host name="localhost" appBase="webapps"
      unpackWARs="true" autoDeploy="false">
    <!-- Keep existing Host/Valve configs and adjust ErrorReportValve directly. -->
    <Valve className="org.apache.catalina.valves.ErrorReportValve"
           showReport="false"
           showServerInfo="false" />
</Host>
~~~

Meaning:

- `showReport="false"`: suppresses `ErrorReportValve`'s default detailed error report to clients.
- `showServerInfo="false"`: omits server version info normally rendered by `ErrorReportValve`.

Verify classes, attributes, and defaults for your deployed **Tomcat version**. An `ErrorReportValve` may already exist in Host or inherited config; **do not blindly add a duplicate**. This snippet is also an excerpt: never replace an entire `server.xml` or create duplicate Hosts in real environments.

### 14.1. `ErrorReportValve` Does Not Hide Every Application Error

Cases where data can still leak:

1. A Servlet manually calls `response.getWriter().println(exception.getMessage())`.
2. Spring MVC/JAX-RS frameworks serialize `Throwable` or enable detailed error messages.
3. A reverse proxy generates 502/503/504 pages containing host/backend details.
4. A Filter writes a stack trace into the response before Tomcat builds an error report.
5. A debug/test endpoint is accidentally deployed to production.

**Therefore, `ErrorReportValve` is the container's last line of defense, not a substitute for centralized exception handling in the application.**

### 14.2. `ErrorReportValve` Does Not Disable the `Server` Header Everywhere

Hiding server info on HTML error pages **does not mean** every `Server` response header is removed, that Tomcat Connectors won't reveal version details elsewhere, or that proxies/CDNs won't add their own headers. Fingerprinting protection must be checked separately across Connectors, proxies, HTTP headers, and error pages; do not equate `showServerInfo` with full HTTP header hardening.

### 14.3. Errors Occurring Before Reaching a Servlet

Errors like overly long request lines, invalid HTTP headers, TLS handshake failures, or Host routing failures occur **before** an app is selected and before `web.xml` error pages run. Thus configuring WAR error handlers alone does not protect every response. Check error handling at Tomcat Connectors/Hosts and reverse proxies as well.

### 14.4. Already-Committed Error Responses

If a Servlet writes part of the body so the response commits and an exception occurs afterward, the container cannot always replace the response with a clean error page. Avoid streaming sensitive data before validating conditions, handle exceptions early, and respect response-commit semantics.

## 15. Configuring `error-page` in `WEB-INF/web.xml`

The Servlet specification supports custom error pages so users see consistent responses instead of stack traces. Example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <error-page>
        <error-code>404</error-code>
        <location>/errors/not-found</location>
    </error-page>

    <error-page>
        <error-code>500</error-code>
        <location>/errors/server</location>
    </error-page>
</web-app>
~~~

Example Servlet handling a generic 500 error:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/errors/server")
public class SafeServerErrorServlet extends HttpServlet {
    @Override
    protected void service(HttpServletRequest request,
                           HttpServletResponse response) throws IOException {
        response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
        response.setContentType("application/problem+json; charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
                "{\"type\":\"about:blank\",\"title\":\"Internal Server Error\","
                + "\"status\":500,\"detail\":\"Unable to process request.\"}");
    }
}
~~~

This uses a **fixed error body with no `Throwable`**, illustrating how to avoid leaking stack traces. In real apps, error pages should support browser/API content negotiation, proper HTTP methods/dispatches, and a safely generated request ID if clients need a ticket reference. Test errors across `POST`, async dispatches, error dispatches, and committed responses.

### 15.1. Even 404s Can Leak Data

Some apps echo the request path in messages:

~~~text
Not found: /reset/one-time-token-abc
~~~

If the path holds a token/identifier, echoing it exposes sensitive data. Return a generic message like `Resource not found`, and log a route ID/error code instead of echoing raw URLs.

### 15.2. 400 and 401

**400 Bad Request:** never embed raw malformed headers/request targets in error responses. Parser errors may be handled by the container/proxy before reaching the WAR, so harden the right layers.

**401 Unauthorized:** `WWW-Authenticate` may be needed per auth scheme, yet never return Bearer tokens, passwords, or session contents. Specific reasons like revoked token or invalid signature belong as safe error codes in audits, not full validation exceptions sent to clients.

### 15.3. 403 and 500

**403 Forbidden:** avoid explaining internal rules such as other tenant names or all required roles.

**500 Internal Server Error:** never return `SQLException`, stack traces, filesystem paths, classloader info, or database hostnames. Return a request ID and a generic message.

### 15.4. Never Let Error Pages Trigger New Errors

Error handlers should not query the same failing database, call unreliable downstream services, or render complex views requiring many dependencies. Overly complex error pages fail when the system is already degraded. Under severe failure, simple static HTML/JSON is far more reliable.

## 16. Tomcat JULI and Application Logging: Two Separate Layers

Tomcat's logging infrastructure uses Java Util Logging and **JULI** (`org.apache.juli`), typically configured via:

~~~text
$CATALINA_BASE/conf/logging.properties
~~~

A WAR may use SLF4J + Logback, Log4j 2, `java.util.logging`, or another framework. Changing the app's log level does not necessarily alter Tomcat JULI; conversely, editing Tomcat's `logging.properties` does not turn off logging interceptors inside WAR libraries.

### 16.1. Log Levels Are Not a Redaction Tool

Common levels:

| Level | Purpose | Risk |
|---|---|---|
| `ERROR`/`SEVERE` | Actionable errors | `Throwable` messages can expose secrets |
| `WARN`/`WARNING` | Degradation/abnormal config | Can log full URLs or identities |
| `INFO` | Normal operational events | Audits inadvertently recording PII |
| `DEBUG`/`FINE` | Diagnostic details | Easily leaks headers, bodies, SQL bindings |
| `TRACE`/`FINEST` | Deep step-by-step detail | High leak risk, huge volume and overhead |

**Lowering `DEBUG` to `INFO` reduces volume, yet does not guarantee `INFO` contains no tokens.** Redaction belongs in field and message design, independent of severity level.

### 16.2. Tomcat Connector and Protocol Debugging

Enabling verbose logging on HTTP or TLS classes can capture request/response details, parse failures, or connection metadata depending on version and logger. Never leave `FINEST`/`TRACE` enabled long-term in production to chase a single bug. Instead:

1. Reproduce the error in staging with synthetic data.
2. If verbose production logging is unavoidable, use a short window, narrow node/logger scope, approval, and monitoring.
3. Verify output sinks and retention before enabling.
4. Afterward, restore baseline levels and audit whether secrets were captured.

### 16.3. Application Logging Is Configured in the Framework

Spring Boot/Logback/Log4j offer many ways to set logger levels, appenders, and encoders. Some libraries feature **automatic HTTP request/response logging**; when enabling debug, check security, OAuth/OIDC, JDBC, ORM, REST client, and tracing libraries separately.

Never assume a Logback redaction rule automatically scrubs Tomcat JULI, proxy access logs, and APM telemetry.

### 16.4. Editing `logging.properties` Does Not Erase Old Logs

Pattern/level changes apply only to **new log lines** after the config takes effect. Old files, rotated files, compressed archives, backups, and SIEM copies may still contain secrets. During an incident, remediate existing copies and revoke credentials per procedure rather than merely editing config files.

## 17. Reverse Proxies, CDNs, WAFs, and Ingresses Must Also Be Redacted

A request may terminate TLS at NGINX, HAProxy, Apache HTTP Server, a cloud load balancer, or an ingress controller before reaching Tomcat. Each component has independent access logs, error logs, and debug facilities.

### 17.1. NGINX: Avoid Raw Requests

A common configuration:

~~~nginx
log_format combined_unsafe '$remote_addr - $remote_user [$time_local] '
                           '"$request" $status $body_bytes_sent '
                           '"$http_referer" "$http_user_agent"';
~~~

`$request` can include queries; `$http_referer` can carry URLs with tokens. Minimal format example:

~~~nginx
log_format minimized 'status=$status method=$request_method '
                     'duration=$request_time bytes=$body_bytes_sent';

access_log /var/log/nginx/access_minimized.log minimized;
~~~

This is an **illustrative snippet**, not a full NGINX config. Add safe route IDs or trusted request IDs per architecture. For security IP analytics, apply a separate policy with tight access and retention.

Fixing Tomcat `AccessLogValve` alone achieves nothing if NGINX still logs `$request_uri` or `$request`. Audit every `log_format` across all servers/locations as well as WAF/CDN logging.

### 17.2. HAProxy: Use Controlled Formats

HAProxy HTTP logging can record HTTP request lines, captured headers/fields, or variables declared in `log-format`. Before enabling custom formats, review usage of request URIs, captured headers, cookies, query variables, and error snapshots.

A minimal configuration logs only status, method, and processing time using variables supported by your exact HAProxy version. Never blindly copy Apache/Tomcat patterns into HAProxy since syntax differs.

### 17.3. Apache HTTP Server Access Logs

In Apache HTTP Server, patterns using `%r` record the request line (including queries), and `%{Referer}i` reads the request header. Never assume `LogFormat combined` is safe for URLs carrying tokens. Pick allowlisted fields so both the proxy and Tomcat enforce minimization.

### 17.4. Proxy Error Pages

Even when Tomcat returns safe errors, reverse proxies can emit 502/503/504 pages exposing upstream hostnames, paths, or diagnostic details depending on configuration. Design uniform proxy error pages omitting raw request targets and internal addresses. Test responses when **backend Tomcat is unreachable**, since Servlet error handlers do not execute at all then.

### 17.5. When Is a Separate Security Log Needed?

WAFs and IDSs sometimes need detailed request metadata to investigate abuse. That does not mean all developers should read raw WAF logs. When security telemetry must retain sensitive inputs:

- Define clear purpose and legal basis.
- Cap fields, sampling, lengths, and retention duration.
- Enforce restricted access/dual control on sensitive fields.
- Encrypt, audit reads, and purge per lifecycle.
- Add guardrails against logging passwords, cookies, tokens, and payment data where supported.

Even security channels should favor safe metadata/indicators; raw payloads must be the exception, not the default.

## 18. APM, OpenTelemetry, Distributed Tracing, and Error Trackers

Tomcat apps may automatically emit spans/metrics/logs via the OpenTelemetry Java agent, SDK, or third-party APMs. These systems aid cross-service troubleshooting yet frequently capture URLs, request/response headers, SQL, and exceptions.

### 18.1. Never Use Raw URLs as Span Names

Bad example:

~~~text
Span name = GET /customers/alice@example.test/orders/42?token=lab-secret
~~~

The span name leaks sensitive data and creates **high cardinality**, inflating volume and hurting aggregation.

Better choice:

~~~text
Span name = GET /customers/{customerId}/orders/{orderId}
Span attributes:
  http.request.method = GET
  http.route = /customers/{customerId}/orders/{orderId}
  http.response.status_code = 200
~~~

Attribute names and usage vary by **OpenTelemetry Semantic Conventions** version. Older instrumentation may emit `http.url`; newer conventions split `url.full`, `url.path`, `url.query`, and `http.route`. Look beyond span names: audit **all span attributes** and baggage, as raw URLs can appear under other keys.

### 18.2. Baggage and User Identity

OpenTelemetry baggage propagates across services with requests. If a developer sets:

~~~text
baggage: user.email=alice@example.test,session=lab-session-id
~~~

that data spreads across downstream systems and surfaces unexpectedly in debug/traces. **Never put passwords, tokens, session IDs, or raw PII in baggage.** For tenant or service correlation, use scoped pseudonymous identifiers per policy and propagate only approved fields.

### 18.3. Sampling Is Not Redaction

Sampling 10% of traces can still capture a high-value token if that request is sampled. Sampling reduces volume/cost; **it provides zero guarantee against recording secrets**. Redaction/minimization must run **before** sampling/exporters transmit data.

### 18.4. Exception Events and Stacktrace Attributes

Tracing instrumentation can emit exception events carrying `exception.message`, `exception.stacktrace`, or equivalent fields. A centralized application exception handler does not guarantee the APM hid them. Check:

- Does auto-instrumentation capture exception messages/stacks?
- Which HTTP request/response headers are captured?
- Do URL attributes include queries/raw paths?
- Does DB instrumentation log statement text and bind parameters?
- Do exporters/processors filter attributes **before shipping externally**?

### 18.5. Is a User ID Field Necessary?

To analyze errors by tenant/user, establish clear purpose and access control. If an external APM does not need user identities, **do not send** that field. When account correlation is required, use an identifier reviewed for linkability and retention, never email addresses by default.

## 19. Storage, Access Control, and Log Lifecycle

Even minimized logs require protection because they reveal usage patterns and access history. Any raw data accidentally captured requires even tighter restriction.

### 19.1. Common Storage Tiers

~~~mermaid
flowchart TD
    A[Tomcat / proxy / application]
    A --> B[Local log file or stdout]
    B --> C[Collector / agent]
    C --> D[Stream / indexing pipeline]
    D --> E[(Central log store)]
    E --> F[Dashboards / queries / exports]
    E --> G[(Backups / snapshots / archive)]
~~~

If logs contain secrets, deleting local files on Tomcat **does not** erase copies already shipped to collectors, indexers, cached dashboard results, or backups. Data may also linger in debug artifacts or support tickets.

### 19.2. Operational Policies

| Control | Why Needed |
|---|---|
| Data inventory | Know which logs contain PII/secrets and where they live |
| Least privilege | Developers/operators read only needed services, envs, and log classes |
| Encryption in transit | Prevents interception between collectors and storage |
| Encryption at rest | Limits exposure if storage media is accessed |
| Retention | Never keep sensitive logs longer than operational and legal needs |
| Audit queries/exports | Track who viewed or exported data |
| Redaction at source | Reduces creation of raw sensitive copies |
| Backup/snapshot policy | Prevents permanent retention after primary logs expire |
| Incident process | Handles credentials/PII found in any sink |

No single retention period fits every service. Base it on forensic needs, data protection policy, industry regulations, and practical deletion/revocation capabilities.

### 19.3. File Permissions on Tomcat Hosts

Log files, rotated backups, and logging configs under `$CATALINA_BASE` need permissions limited to the Tomcat runtime account and authorized operators. Ensure log directories are never served publicly by `DefaultServlet` or static mappings. Log rotation must apply proper permissions to newly created files; never copy logs into the webroot for convenient downloading.

### 19.4. Rotation and Retention Are Not Redaction

Tomcat `AccessLogValve` and JULI handlers support rotation in their own ways; WAR logging frameworks and proxies follow separate rotation policies. Rotation manages disk space, **not whether tokens were written initially**. Rotated files sitting in archives still hold secrets.

### 19.5. Splitting Log Channels by Sensitivity

One architecture divides logs into:

- **Operational access events:** status, route, duration, request ID; broader operator read access.
- **Security audit events:** auth outcomes, pseudonymous actor ID, policy reason; narrow permissions and policy retention.
- **Restricted diagnostics:** stack traces or potentially sensitive context; emitted only when needed, short-lived, tightly access-controlled.

Splitting sinks works only with **real access boundaries**. If every sink funnels into one dashboard readable by everyone, those boundaries vanish.

## 20. Testing for Leaks Using Recognizable Dummy Canaries

You do not need real passwords or tokens to test masking. Create completely inert, unique **synthetic canaries**:

~~~text
LOG_CANARY_URL_20261128_X1
LOG_CANARY_HEADER_20261128_X2
LOG_CANARY_BODY_20261128_X3
LOG_CANARY_EXCEPTION_20261128_X4
~~~

These strings are strictly for testing and are not valid credentials. Before running tests, confirm lab/staging scope and read access to all target log sinks.

### 20.1. URL/Query Test

Suppose a test app exposes `/test/echo`:

~~~bash
curl --silent --show-error \
  'https://staging.example.test/test/echo?token=LOG_CANARY_URL_20261128_X1'
~~~

Then inspect every potential log sink: proxy, Tomcat access log, framework, APM, and collector. Under a safe pattern, zero canaries appear in stored logs.

**Never run this test with real tokens.** Commands can remain in shell history; inert dummy strings reduce risk, yet never use customer payloads either.

### 20.2. Header Test

~~~bash
curl --silent --show-error \
  -H 'Authorization: Bearer LOG_CANARY_HEADER_20261128_X2' \
  'https://staging.example.test/test/echo'
~~~

The goal is verifying logs do not record the canary from `Authorization`. Returning 401 is normal; the test **does not require** bypassing authentication.

### 20.3. Body Test

Against a staging endpoint designed to accept dummy JSON:

~~~bash
curl --silent --show-error \
  -X POST \
  -H 'Content-Type: application/json' \
  --data '{"password":"LOG_CANARY_BODY_20261128_X3"}' \
  'https://staging.example.test/test/validate'
~~~

Check request logs, validation exceptions, APM spans, and HTTP error bodies. The canary must not appear in unauthorized logs, traces, or responses.

### 20.4. Exception Test

In a test harness **with zero real data**, throw an exception message containing a canary:

~~~java
throw new IllegalStateException(
        "Synthetic failure: LOG_CANARY_EXCEPTION_20261128_X4");
~~~

If the app or APM logs raw `Throwable`s automatically, the canary will surface. Use findings to harden handlers/diagnostic sinks without going to the extreme of "swallowing all errors" and blinding incident response.

### 20.5. Recording Results per Sink

| Sink | URL Canary | Header Canary | Body Canary | Exception Canary |
|---|---|---|---|---|
| Tomcat `AccessLogValve` | Must be absent | Must be absent | Must be absent | Must be absent from access entry |
| Tomcat JULI | Verify | Verify | Verify | Per restricted diagnostic policy |
| Application logs | Absent from normal logs | Must be absent | Must be absent | Absent from normal logs |
| Reverse proxy access/error | Must be absent | Must be absent | Must be absent | N/A or check if forwarded |
| APM/traces | Absent from URL attrs | Must be absent | Must be absent | Per exporter policy |
| Central log store | Must be absent | Must be absent | Must be absent | Per sensitivity and policy |
| HTTP error response | Must be absent | Must be absent | Must be absent | Must be absent |

Any diagnostic-log exception must be documented, classified, and approved; do not treat a canary appearing in a restricted sink as automatically acceptable if policy **forbids** raw exception messages.

### 20.6. Commonly Missed Test Paths

- Successful 200 requests and 400/401/403/404/500 error requests.
- URLs with `?`, markers in path segments, URL-encoded queries, and double-encoded markers.
- Headers with unusual/multiline characters or exceeding length limits.
- POST JSON, form-urlencoded, multipart, and bodies rejected by parsers.
- OAuth2 redirects/callbacks and password-reset pages.
- Traffic through the public proxy vs. direct Tomcat on lab networks.
- Async Servlets, error dispatches, timeouts, and client disconnects.
- HTTP/1.1 vs. HTTP/2 (watch pseudo-headers and proxy translation).
- Requests targeting nonexistent Hosts/Contexts rejected by Tomcat before reaching apps.
- Logging behavior after WAR redeploys or logger level changes.

After running tests, search for canaries across **all copies** within your access scope, not just `tail`ing one Tomcat file. Collectors can take seconds/minutes to index; account for ingestion lag before declaring a clean bill of health.

## 21. Runbook When Tokens, Passwords, or PII Appear in Logs

Finding a token in an access log is not merely "a bug to scrub a string." Treat it as a **data incident**, because secrets may already be replicated into log stores, backups, or caches.

### 21.1. Contain and Stop Further Exposure

1. **Identify the data type:** password, access token, refresh token, session ID, API key, PII, payment data, or infrastructure metadata.
2. **Assess access exposure:** which people, service accounts, vendors, and exported datasets could have viewed the data?
3. **Shut off unsafe collection:** change Tomcat `AccessLogValve` `%r` to a safe pattern, disable Filter header/body dumps, fix proxy log formats and exporters/tracers.
4. **Never paste secrets into tickets/chats:** reference secret type, an approved fingerprint, or incident ID; protect evidence per procedure.
5. **Determine timeframe and sources:** identify start/end window, affected services/instances, and all sinks/backups.

If updating logging configs requires restarts/redeploys, follow safe procedures to minimize downtime. While deploying fixes, temporarily tighten log read/shipping access or block the leaking endpoint with approval—never blindly destroy critical forensic evidence.

### 21.2. Revoke Credentials Promptly When Needed

For still-valid credentials, prioritize reducing exploitation risk:

| Data Type | Action |
|---|---|
| Access token | Revoke if supported; evaluate remaining TTL, scope, and owner |
| Refresh token | Revoke refresh token/session and re-issue securely |
| Session cookie | Invalidate affected sessions; require users to re-authenticate |
| Password | Reset/rotate credentials; evaluate reuse and MFA |
| API key/client secret | Revoke and issue new keys; update legitimate consumers |
| DB password | Rotate database service account credentials with zero-downtime plan |
| One-time token | Invalidate token; check whether already consumed or replayed |
| Non-credential PII | Follow privacy incident procedures and applicable notification rules |

Never delay rotating an active secret just because every log copy hasn't been purged yet. **Revoking/rotating neutralizes the leaked secret's value**, while storage remediation proceeds in parallel.

### 21.3. Remediate Copies and Storage

Locate all copies:

~~~mermaid
flowchart TD
    S[Source service and time window] --> A[Local logs and rotated files]
    S --> B[Proxy / WAF / ingress]
    S --> C[Application / JULI]
    S --> D[APM / tracing]
    A --> E[Collectors and indexes]
    B --> E
    C --> E
    D --> E
    E --> F[Exports, snapshots and backups]
    F --> G[Retention / purging / legal hold review]
~~~

Do not "wipe everything immediately" if your organization requires preserving incident evidence or legal holds; coordinate with security/privacy/legal to preserve necessary artifacts, restrict access, and purge unneeded copies per policy. Deleting a local Tomcat log never substitutes for auditing indexes and backups.

### 21.4. Verify Remediation

After fixing:

- Re-run Section 20 synthetic canaries against the exact leaking fields.
- Verify patterns on every instance, Host/Context, and backend proxy.
- Verify error responses across 4xx/5xx and pre-Servlet errors.
- Monitor log shipping/indexing in the post-fix window.
- Confirm old credentials are invalidated.
- Add regression tests so Tomcat/proxy/framework upgrades do not re-enable raw logging.

### 21.5. Post-Incident Report

A postmortem should answer:

1. Why was the token placed in the URL or why were headers/bodies logged?
2. What was the first collection point: app, Tomcat, proxy, or APM?
3. How many sinks/copies existed and what were their retention windows?
4. Is there evidence of unauthorized token usage or unauthorized log queries?
5. How were credentials revoked/rotated?
6. What guardrails prevent recurrence: secure-by-default log formats, review rules, canary tests, CI checks, or privacy reviews?

Never conclude "no compromise occurred" simply because operators saw no access logs of abuse. Assess strictly based on facts and actual observability coverage.

## 22. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Query token still appears after removing `%q` | `%r` still logs the request line | Check active `AccessLogValve` pattern |
| Removed `%r` but email still leaks | Email is in URL path; `%U` still logged | Switch to route templates or omit raw paths |
| Tomcat is clean, SIEM still shows tokens | Proxy/WAF/APM still collecting, or old records | Check timestamps, index source, and log provenance |
| Access log still leaks tokens after adding new Valve | Old `combined` Valve still active | Find all Valves on Engine/Host/Context |
| 500 response contains stack trace | App writes `Throwable` or default framework error handler | Check `ErrorReportValve`, `web.xml` error pages, framework handlers |
| 400 response exposes ugly URL | Parser/proxy generates error before Servlet | Inspect Connector/Host/proxy error responses |
| `ErrorReportValve` disabled report, stack still shows | App already committed message or returned JSON exception | Trace response origin |
| Token appears in SQL logs | ORM/JDBC logger prints bind parameters | Disable parameter/body debug; use statement IDs |
| Token appears in distributed traces | Auto-instrumentation exports raw URLs/headers/exceptions | Check OTel processors/filters and capture config |
| Session ID still appears | Logging `Cookie`/`Set-Cookie`/`%{JSESSIONID}c` | Remove that field across all sinks |
| Request ID has newlines/weird strings | Trusting client `X-Request-ID` directly | Mint internal IDs; validate format/length |
| User B's logs hold user A's context | Uncleaned MDC/`ThreadLocal` | `finally`, async context propagation, thread pools |
| Cannot trace routes after dropping raw URLs | Route ID missing from structured events | Server-side route templates and correlation IDs |
| Logs show suspicious fake entries | CRLF/log injection via headers/paths | Never log raw fields; structured encoding and bounded inputs |
| Leaks persist after restarting one node | Inconsistent config across instances | Config drift, proxy replicas, WAR versions |
| `INFO` logs still leak secrets | Exception message or `INFO` event includes secrets | Redact at callsites; never rely on log level |
| Client sees Tomcat version in header despite clean error page | Separate HTTP `Server` header/proxy metadata | Audit Connector/proxy headers separately |
| Scanner 404s print full paths | Framework logs unmatched URLs | Use `unmatched_route` and optional restricted security telemetry |

### 22.1. Diagnosing Hop-by-Hop with Request IDs

Suppose a 500 traverses:

~~~text
Client -> NGINX -> Tomcat Connector -> orders.war -> PostgreSQL
~~~

Instead of turning on raw logging everywhere:

1. Use a request ID generated and validated by the gateway or Tomcat.
2. Check timestamp and status at NGINX.
3. Check Tomcat `AccessLogValve` for the matching request ID and duration.
4. Check app `internal_error` event for error type, route, and request ID.
5. Check related database metrics/`statement_id` without logging parameters.
6. Investigate root cause inside approved restricted diagnostics.

This preserves investigative power without storing full `Authorization` headers or raw request bodies.

### 22.2. When Raw URLs Are Disabled but Abuse Analysis Is Needed

Distinguish **security detection** from **operational access logging**. Detecting brute-force attacks usually needs route, pseudonymous principal, source network, auth outcome, rate-limit decision, and timestamp—not full URLs or tokens.

For attack payload patterns (SQL injection, path traversal, scanners), WAFs can emit safe classifications/reason codes. If capturing raw requests is mandatory for forensics, enforce a clear restricted-capture policy rather than turning on `%r` for all users.

## 23. Lab Exercises

Exercises are for **Tomcat lab or staging** using synthetic data only. Never use valid tokens, real database passwords, or customer records. Never alter production logging outside approved change processes.

### Exercise 1: Comparing Combined vs. Minimal Patterns

Create a small WAR with `/hello`. In the lab, configure sequentially:

~~~text
Pattern A: %h %l %u %t "%r" %s %b
Pattern B: %t %m %s %D %b
~~~

Send a URL with `LOG_CANARY_URL_20261128_X1` in the query, inspect logs for each pattern, and answer:

- Which pattern can capture queries?
- Does Pattern B still provide status, method, and latency?
- If the marker moves into the URL path, is `%U` safe?

The goal is proving **not logging queries/raw paths**, not learning a regex to patch tokens after logging.

### Exercise 2: Logging Route Templates and Request IDs

Create a `@WebFilter` that generates a server-side UUID and sets attribute `requestId`. Have the Controller/Servlet set `safeRoute` to an allowlisted name. Configure `AccessLogValve`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       pattern="%t %m %s %D %{safeRoute}r %{requestId}r" />
~~~

Send requests to two URLs with different path parameters matching the same route. Expected logs show **the same route name** with distinct request IDs and zero path parameter values.

### Exercise 3: Testing Header and Body Redaction

Send synthetic canaries in `Authorization`, `Cookie`, `Referer`, and a JSON body. Enable only normal application loggers (no raw request dumps). Search for markers in local logs, proxy logs, and APM. If found, record which source captured them, fix at the source, and re-test.

### Exercise 4: `ErrorReportValve` and `web.xml` `error-page`

In the lab, create a Servlet intentionally throwing an `IllegalStateException` containing a marker:

~~~java
throw new IllegalStateException(
        "Synthetic failure: LOG_CANARY_EXCEPTION_20261128_X4");
~~~

Compare HTTP responses before and after enabling `showReport="false"` / `showServerInfo="false"` and configuring a generic error page. Conclude:

1. Does the client still receive the exception message/stack trace?
2. Does Tomcat JULI or the app logger still record the marker?
3. Does the error page preserve status 500 without leaking internal metadata?

### Exercise 5: Testing Pre-Servlet Errors

From a lab client, send a request rejected by Tomcat/parser due to an invalid request target or header. Observe the 400 response, error page, and proxy logs. Use only inert strings and controlled tests—**never** malicious payloads or heavy load.

Goal: verify WAR-level error pages are not the only defense layer when requests never reach Servlets.

### Exercise 6: Hunting Data in Distributed Tracing

In a staging environment with APM/OTel, call an endpoint with a query canary. Search for the marker in:

- Span names.
- URL attributes (`url.full`, `url.query`, `http.url` if present).
- Exception events.
- Baggage.
- Exported logs.

Remove raw URL capture or configure proper processors/attribute filtering and re-verify. Never treat sampling as redaction.

### Exercise 7: Proving MDC Cleanup

Run multiple requests through the same Servlet worker pool with distinct correlation IDs. On synchronous paths, verify logs never carry a prior request's ID. Then test `AsyncContext` or an Executor, analyzing when MDC stops propagating automatically and how framework context propagation helps.

### Exercise 8: Synthetic API Key Leak Drill

In the lab, assume `LOG_CANARY_HEADER_20261128_X2` was logged by the proxy. Draft an incident report: source, timeframe, indexed sinks, accounts/roles with access, simulated revocation/rotation, policy-based purge, and regression tests. The goal is practicing the workflow without using real credentials.

### Exercise 9: Reviewing a Logging Pull Request

A developer proposes:

~~~java
logger.info("request {}", request.getRequestURL());
logger.debug("headers {}", allHeaders);
logger.error("database failed", exception);
~~~

Review each line: what fields might leak, whether logging is necessary, what safe event should replace it, and where stack traces belong if needed. Note that `getRequestURL()` normally omits queries; **do not conclude from that** that logging raw paths or other fields is safe. `getQueryString()` and reverse proxy logs may still capture queries.

## 24. Production Checklist

- [ ] Data classification exists for URLs, headers, cookies, bodies, exceptions, and identities.
- [ ] Passwords/API keys/refresh tokens are never passed in URLs in normal API designs.
- [ ] Flows requiring URL tokens use short-lived, single-use tokens, `Referrer-Policy`, and clean post-use redirects.
- [ ] Tomcat `AccessLogValve` omits `%r`/`%q` whenever URLs/queries may contain secrets.
- [ ] If logging `%U`, paths are audited for PII/tokens; route templates are preferred.
- [ ] Zero directives log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API keys, or session IDs.
- [ ] `Referer`, `User-Agent`, `Location`, and arbitrary request attributes are not logged by default.
- [ ] Effective access log patterns are audited across Engine/Host/Context; no leftover Valve logs raw requests.
- [ ] Reverse proxy/CDN/WAF/ingress log formats are audited independently from Tomcat.
- [ ] Structured application logs include only allowlisted fields; whole DTOs/requests are never serialized.
- [ ] Route names come from server-side mappings, never raw client paths.
- [ ] Internal request IDs are minted/validated with bounded format and length.
- [ ] MDC/`ThreadLocal` are cleared in `finally`; async paths have explicit context propagation.
- [ ] Unclassified exception messages/stack traces are not sent to broad-access sinks.
- [ ] SQL/ORM/JDBC logs omit bind values and credential-bearing connection strings.
- [ ] `ErrorReportValve` and error pages omit stack traces, server info, and raw requests from HTTP responses.
- [ ] Tested 400/401/403/404/500 error responses, including pre-Servlet and behind-proxy errors.
- [ ] `Server` headers/fingerprinting are assessed separately; `showServerInfo` is not treated as total hardening.
- [ ] `DEBUG`/`TRACE` logging has guardrails, deadlines, node scoping, and approvals.
- [ ] OpenTelemetry/APM does not export raw `url.full`/`url.query`, token headers, PII baggage, or unreviewed exception data.
- [ ] Log injection/CRLF, Unicode control chars, and oversized inputs are tested.
- [ ] Log storage enforces least privilege, encryption, auditing, retention, and clear backup policies.
- [ ] Canary tests verify all sinks are redacted **before** export/ingestion.
- [ ] Incident runbooks exist for credentials found in logs: containment, revocation, rotation, storage remediation, follow-up.
- [ ] Regression tests ensure Tomcat/proxy/framework upgrades do not reintroduce raw logging.
- [ ] Privacy/security reviews inspect new log fields prior to release.

## 25. Key Takeaways

**Safe logging begins with deciding not to record sensitive data.** On Tomcat, `AccessLogValve` can inadvertently capture tokens/PII via `%r`, `%q`, `%U`, request/response headers, and cookie directives. A minimal pattern with method, status, duration, and request ID paired with an application-generated route template usually diagnoses most issues without keeping raw URLs.

**A system has many log writers:** Tomcat JULI, access logs, Servlets/frameworks, JDBC/ORM, reverse proxies, WAFs, APMs, and central storage. Redacting in one sink does not keep other sinks clean. Use allowlist structured logging, server-generated correlation IDs, disciplined MDC/async handling, and avoid dumping bodies, headers, or unreviewed `Throwable`s.

**Client-facing error messages must be concise and reveal no internals.** Tomcat's `ErrorReportValve` and `web.xml` `<error-page>` are separate defense layers; pre-Servlet and proxy errors must be tested independently. Never return `exception.getMessage()`, stack traces, database URLs, or user data from raw paths.

Ultimately, **canary testing and incident response** decide whether paper policies actually hold in practice. Test 4xx/5xx errors, raw URLs/queries, headers, bodies, exceptions, proxies, and traces; if a credential is ever logged, **revoke/rotate first**, audit all copies, tighten access, and add regression tests rather than merely deleting one log line.

## References

- [Apache Tomcat – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `AccessLogValve`, pattern directives, `ErrorReportValve`, and related attributes.
- [Apache Tomcat – Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html): JULI, `logging.properties`, and container/application logging.
- [Apache Tomcat – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): production hardening and minimizing sensitive disclosures.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): error pages, HTTP request APIs, dispatching, and Servlet lifecycle.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): what not to log, injection, access controls, and testing.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): preventing stack trace and internal error exposure.
- [OWASP Information Exposure Through an Error Message](https://owasp.org/www-community/Improper_Error_Handling): risks of verbose error details.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): HTTP routes, URL fields, exception events, and tracing metadata.
- [NGINX HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format` and proxy-side `access_log`.
- [Apache HTTP Server mod_log_config](https://httpd.apache.org/docs/2.4/mod/mod_log_config.html): request line, headers, and access log formatting.

Examples use Jakarta Servlet on modern Tomcat; Tomcat 9 uses `javax.servlet.*` rather than `jakarta.servlet.*`. Before applying, verify **Tomcat/JDK versions, logging backends, frameworks, reverse proxies, and OpenTelemetry instrumentation**; do not assume attributes, defaults, or field names match across versions. Tokens, addresses, emails, and markers in this article are synthetic study data, not real credentials.
