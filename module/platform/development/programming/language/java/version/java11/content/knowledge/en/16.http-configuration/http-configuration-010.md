# Controlled HTTP Logging Without Leaking Secrets in Java 11

## 1. Lesson objectives

An HTTP client needs logging to diagnose timeouts, connection failures, unexpected responses, and measure performance. However, an uncontrolled log line can expose **bearer tokens**, **API keys**, **login session cookies**, **passwords**, **personally identifiable information**, business data, or request/response contents. Logs are often shipped to centralized systems, read by many people, retained longer than requests, and copied into dashboards, alerts, and tickets. Therefore, **logs are also a data-leakage surface**.

In a Java 11 application using `java.net.http.HttpClient`, the key question is: **how do you capture enough data to investigate failures without copying secrets from HTTP messages into logs?**

After this lesson, you will be able to:

- Classify HTTP information into what should be logged, what must never be logged, and what may be logged only with approval.
- Design logs around an **allowlist of safe fields**, rather than logging raw requests/responses and trying to scrub secrets afterwards.
- Understand the risks of `URI`, query strings, headers, cookies, bodies, exceptions, `toString()`, tracing, and internal JDK logging settings.
- Use `java.util.logging.Logger` and parameterized events in Java 11; recognize the limits of unescaped plain-text formatting.
- Manage correlation IDs, error codes, HTTP statuses, elapsed times, async connections, and retry logs.
- Write tests verifying **real secrets never appear in logs**, including error branches, debug levels, and malicious inputs.
- Configure operations: log levels, read permissions, retention, transport, and incident investigation.

**Version scope:** `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, and `java.util.logging` are all present in Java 11; the safe logging practices below remain applicable in modern JDKs. Where internal diagnostic flags vary across JDK versions, this will be noted explicitly without assuming a permanent property list.

## 2. Core principle: log events, not secret data

Instead of trying to log "everything", define the **operational questions logs must answer**:

1. **When?** When did the event occur, and which request/correlation does it belong to?
2. **Where?** Which target service by **approved alias**, which operation, and which route **template**?
3. **What?** Which HTTP method, fixed-code business action, and attempt number?
4. **Outcome?** Success/failure, HTTP status class, and classified error category?
5. **How long?** Latency, timeout, or processed byte/item counts **if those metrics are permitted to be stored**.

You do not need usernames, tokens, full URLs, or full bodies to answer most of those questions.

**Defense priority order:**

1. **Do not collect secrets** in the first place (data minimization).
2. **Allowlist** exact fields permitted in logs, with data types and length bounds.
3. Validate and normalize inputs before logging, e.g., restricting `correlationId` to safe characters.
4. Use an output format encoder (JSON/structured logger when available) to prevent log injection.
5. Restrict access, protect, bound retention, and control log destinations.
6. Run tests with synthetic secrets as sentinels to catch any leakage path.

**Regex-based redaction/masking** is only a secondary safety net for mistakes. It is **insufficient** as the primary design: tokens can appear in query strings, custom headers, JSON bodies, exception messages, URL-encoded values, or unknown formats. "Log first, scrub later" frequently fails when data is transformed or passes through a logger you do not control.

## 3. HTTP data matrix: allowed or not?

| Data field | Default policy | Rationale / safer alternative |
| --- | --- | --- |
| Event name like `http.client.completed` | Allowed | Constant controlled by code |
| Operation name like `lookup_product` | Allowed if from a fixed catalog | Never take from raw bodies or user input |
| Service alias like `catalog_service` | Allowed when categorized | Avoid exposing internal hostnames unnecessarily |
| HTTP method `GET`/`POST` | Generally allowed | Value from valid enum/list |
| Route template `/v1/items/{id}` | Generally allowed | **Never log actual paths** containing IDs, emails, or order codes |
| HTTP status code/status class | Generally allowed | `2xx`, `4xx`, `5xx` are often sufficient for metrics |
| Latency, retry count, size bucket | Allowed per policy | Bounded numeric values that do not directly identify subjects |
| System-generated Correlation ID carrying no secrets | Conditional | Validate format and length; never use session tokens as IDs |
| Full URI or `request.uri()` | Do not log directly | Query, path, and user-info may contain secrets |
| Query string, fragment, user-info | Do not log directly | Can carry tokens, emails, passwords |
| `Authorization`, `Proxy-Authorization` | Forbidden | Contains reusable authentication credentials |
| `Cookie`, `Set-Cookie` | Forbidden | Contains session IDs, CSRF tokens, or sensitive data |
| `X-API-Key` and custom credential headers | Forbidden | Custom headers can hold secrets |
| `Location`, `Referer`, `User-Agent` | Do not log raw by default | Can contain secret URLs, PII, or fingerprints |
| Request/response body | Do not log raw by default | JSON, XML, multipart, files, and error messages can hold sensitive data |
| `Throwable.getMessage()`, uncontrolled stack traces | Do not send directly to shared logs | Can include URIs, tokens, headers, bodies, internal paths |
| HTTP client internal wire/debug logs | Enable only under controlled investigation procedures | Can expose metadata, headers, or payloads |

**Special scenarios:** security monitoring systems must sometimes log events with an identifier or IP to detect abuse. That requires a clear purpose, strict access control, retention bounds, minimization, and legal compliance; it is not a reason to log all personal data on every request.

**Dangerous URI example:**

```text
https://api.example.test/orders/12345?access_token=demo-secret&email=test%40example.com
```

A seemingly harmless line:

```java
logger.info("Sending to " + request.uri()); // Unsafe.
```

can persist `access_token`, email, and order ID. Replace with metadata from a trusted catalog:

```text
event=http.client.start operation=create_order destination=order_service route=/orders/{id}
```

The route template must be a **fixed string controlled by code**, not a regex replacing digits in a raw URI and hoping that suffices; paths sometimes hold emails, UUIDs, tokens, or encoded values.

## 4. Common Java 11 pitfalls that leak data

### 4.1. Logging the entire `HttpRequest` or `HttpResponse`

Never log:

```java
logger.info("request = " + request);
logger.info("uri = " + request.uri());
logger.info("headers = " + request.headers().map());
logger.info("response = " + response);
logger.info("response headers = " + response.headers().map());
```

This is an **illustrative anti-pattern** assuming `logger`/`request`/`response` are declared outside. `HttpRequest.toString()`, `HttpResponse.toString()`, and similar objects are not safe-logging contracts; they can reveal URLs or data you do not intend to expose. Nor should you call `headers.map().toString()`: `Authorization`/`Cookie` and internal headers can appear in the map.

**Better approach:** construct a record from allowlisted fields. Never pass raw request/response objects directly to a logging framework for automatic serialization.

### 4.2. Request bodies and response bodies

`BodyPublishers.ofString(...)`, `ofByteArray(...)`, and `ofInputStream(...)` are used to **send bodies**; `BodyHandlers.ofString()`, `ofByteArray()`, and `ofInputStream()` are used to **receive bodies**. The data may contain passwords, addresses, tokens, payment details, or user documents.

**Do not** log:

```java
logger.info("request payload: " + jsonBody);
logger.info("response payload: " + response.body());
```

Even when `response.statusCode() >= 400`, error bodies sometimes contain sensitive details or echo caller inputs. Do not assume "error responses are safe to log verbatim".

When analyzing payload errors, log **validation codes** or field names from a trusted catalog (e.g., `VALIDATION_FAILED`), not input values. To debug complex payloads, use test environments with synthetic data and dedicated controlled collection; never turn production logs into a sensitive data store.

### 4.3. Exceptions, stack traces, and logging frameworks

An `IOException` or `CompletionException` can include endpoints, proxy details, file paths, or server messages. Logging directly:

```java
logger.log(Level.SEVERE, "Request failed", throwable);
logger.severe("failure=" + throwable.getMessage());
throwable.printStackTrace();
```

can put uncontrolled data into logs. **There is no rule that every exception contains a secret**, yet you must classify the trustworthiness of messages/causes before exposing them.

For shared logs, prefer:

```java
logger.log(Level.WARNING,
        "event=http.client.failure operation={0} error_code={1}",
        new Object[] {"lookup_item", "TRANSPORT_FAILURE"});
```

In higher-privilege locations, stack traces may be stored separately once data exposure and access rights are evaluated. Do not mechanically strip all diagnostic information; instead design a **more restricted channel**, short retention, and proper access scopes.

With `sendAsync`, errors may arrive wrapped in `CompletionException`. Do not log raw `error.toString()` inside `whenComplete`; map it to a defined **failure category**.

## 5. Designing allowlisted HTTP log events

Standardize a schema before implementation. Example:

| Field | Example | Permitted source |
| --- | --- | --- |
| `event` | `http.client.completed` | Constant |
| `operation` | `inventory_lookup` | Application operation enum/code |
| `destination` | `inventory_service` | Alias from approved configuration |
| `method` | `GET` | Validated against permitted HTTP methods |
| `route` | `/v1/items/{id}` | Code-supplied route template |
| `result` | `success` or `failure` | Code-determined enum |
| `status_class` | `2xx`, `4xx`, `5xx` | Derived from status code, excluding body |
| `duration_ms` | `27` | `System.nanoTime()` delta, avoiding sensitive raw timestamps |
| `correlation` | `req-0042` | Random ID independent of tokens, validated |
| `error_code` | `TIMEOUT`, `CONNECTION`, `CANCELLED` | Classified from exception **without logging message** |
| `attempt` | `1`, `2` | Bounded attempt counter |

**Allowing a field name does not mean every value in that field is safe.** For example, `destination` should be an alias from a registry, not taken arbitrarily from a user-entered host. `correlation` must be freshly generated or strictly validated; an `X-Request-ID` header controlled by an external client can contain newlines, control characters, or personal data.

Durations should be measured using `System.nanoTime()`:

```java
long startNanos = System.nanoTime();
// ... HTTP operation ...
long durationMillis =
        java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startNanos);
```

This is a **snippet**, not a full program. `System.nanoTime` is suited for measuring **elapsed intervals**, not absolute wall-clock timestamps or identifiers. Account for timeouts, retries, and measurement boundaries (per-attempt vs. whole-workflow) before comparing latencies.

## 6. Complete Java 11 example: safe log generation without networking

This program builds an `HttpRequest` carrying **synthetic token and cookie values**, without **sending an HTTP request**. It logs only allowlisted metadata and verifies that none of the secret strings appear in the generated log. A simple `StreamHandler` and `Formatter` are used **solely for deterministic stdout in learning**; production should use approved logging configuration and structured encoders.

Create file **`SafeHttpLogDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.StreamHandler;

public class SafeHttpLogDemo {

    private static final Logger LOG =
            Logger.getLogger(SafeHttpLogDemo.class.getName());

    static String checkedCorrelationId(String candidate) {
        if (candidate == null ||
                !candidate.matches("[A-Za-z0-9._-]{1,64}")) {
            return "invalid";
        }
        return candidate;
    }

    public static void main(String[] args) {
        String syntheticToken = "demo-secret-99";
        String syntheticCookie = "demo-session-88";

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(
                        "https://catalog.example.invalid/v1/items/42"
                        + "?access_token=" + syntheticToken))
                .header("Authorization", "Bearer " + syntheticToken)
                .header("Cookie", "session=" + syntheticCookie)
                .GET()
                .build();

        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        Handler handler = new StreamHandler(sink, new Formatter() {
            @Override
            public String format(LogRecord record) {
                return formatMessage(record) + "\n";
            }
        });
        handler.setLevel(Level.INFO);
        LOG.setUseParentHandlers(false);
        LOG.setLevel(Level.INFO);
        LOG.addHandler(handler);

        try {
            String correlation =
                    checkedCorrelationId("req-0042");

            // Operation, alias, and route are trusted values,
            // never derived from arbitrary URIs/queries/headers.
            LOG.log(Level.INFO,
                    "http.start operation={0} destination={1}"
                    + " method={2} route={3} correlation={4}",
                    new Object[] {
                            "inventory_lookup",
                            "catalog_service",
                            request.method(),
                            "/v1/items/{id}",
                            correlation
                    });

            // Simulated status and duration to verify logging logic.
            LOG.log(Level.INFO,
                    "http.end operation={0} outcome={1}"
                    + " status_class={2} duration_ms={3}"
                    + " correlation={4}",
                    new Object[] {
                            "inventory_lookup",
                            "success",
                            "2xx",
                            27,
                            correlation
                    });

            handler.flush();
            String produced = new String(
                    sink.toByteArray(), StandardCharsets.UTF_8);
            System.out.print(produced);

            System.out.println("token_leaked="
                    + produced.contains(syntheticToken));
            System.out.println("cookie_leaked="
                    + produced.contains(syntheticCookie));
            System.out.println("query_leaked="
                    + produced.contains("access_token"));
        } finally {
            LOG.removeHandler(handler);
            handler.close();
        }
    }
}
```

Compile and run with **JDK 11** (or a newer JDK supporting target 11 compilation):

```bash
javac --release 11 -encoding UTF-8 SafeHttpLogDemo.java
java SafeHttpLogDemo
```

**Expected output:**

```text
http.start operation=inventory_lookup destination=catalog_service method=GET route=/v1/items/{id} correlation=req-0042
http.end operation=inventory_lookup outcome=success status_class=2xx duration_ms=27 correlation=req-0042
token_leaked=false
cookie_leaked=false
query_leaked=false
```

**Why does the example not leak tokens?**

1. The real request in memory contains URL query, `Authorization`, and `Cookie` with synthetic values, yet the code **never passes any of those fields to the Logger**.
2. `operation`, `destination`, and `route` are code-selected strings; the `/v1/items/{id}` path does not disclose the real ID `42`.
3. `request.method()` returns `GET`; this value carries no secrets in the example.
4. `correlation` is validated against a character set and length cap; no token or session ID is used as correlation.
5. The custom formatter prints only the approved message without dynamic timestamps, making the demo output deterministic.
6. The three checks search for secrets/queries **in the actual generated log** and return `false`; they do not prove other loggers or other builds are safe.

**Demo limitations:** `StreamHandler` is used here to inspect output. It is not a production JSON structured encoder and does not automatically escape arbitrary untrusted data. Real systems require a validated schema/encoder, field filtering, length limits, and verification of other sinks such as APM, tracing, proxies, or audit loggers.

## 7. Logging around `HttpClient.send()` and `sendAsync()`

### 7.1. Synchronous `send()` path

`HttpClient.send` can throw `IOException` or `InterruptedException`. When logging, emit standardized **event codes** and preserve timeout/cancellation semantics:

```java
long start = System.nanoTime();

try {
    HttpResponse<Void> response =
            client.send(request,
                    HttpResponse.BodyHandlers.discarding());

    logger.log(Level.INFO,
            "http.completed operation={0} status_class={1}"
            + " elapsed_ms={2}",
            new Object[] {
                    "health_check",
                    response.statusCode() / 100 + "xx",
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start)
            });
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    logger.warning(
            "http.failed operation=health_check error_code=INTERRUPTED");
    throw ex;
} catch (IOException ex) {
    logger.warning(
            "http.failed operation=health_check error_code=IO_ERROR");
    throw ex;
}
```

This is a **Java 11 snippet** inside a method declaring `throws IOException, InterruptedException`; it requires imports for `HttpResponse`, `IOException`, `Level`, `TimeUnit`, and variables `client`, `request`, `logger`. `BodyHandlers.discarding()` drops the body when unneeded. Never log `ex.getMessage()` or `request.uri()`.

**Note:** logging `"http.completed"` only indicates the HTTP request returned a response; it **does not** confirm business success. For example, status `500` is still a complete HTTP response, so also classify `outcome`/`status_class` per policy.

### 7.2. Asynchronous `sendAsync()` path

`sendAsync` returns a `CompletableFuture`, where errors may be wrapped in `CompletionException`. Never log the entire `error` object inside callbacks:

```java
long started = System.nanoTime();

CompletableFuture<HttpResponse<Void>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.discarding());

future.whenComplete((response, error) -> {
    long elapsed = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started);
    if (error != null) {
        logger.log(Level.WARNING,
                "http.failed operation={0} error_code={1}"
                + " elapsed_ms={2}",
                new Object[] {"health_check", "ASYNC_FAILURE", elapsed});
    } else {
        logger.log(Level.INFO,
                "http.completed operation={0} status_class={1}"
                + " elapsed_ms={2}",
                new Object[] {
                        "health_check",
                        response.statusCode() / 100 + "xx",
                        elapsed
                });
    }
});
```

This is a **snippet**, not a standalone program: it requires `CompletableFuture`, `HttpResponse`, `TimeUnit`, `Level`, and variables `client`, `request`, `logger`. In production, classify errors more specifically (`TIMEOUT`, `CANCELLED`, `CONNECT_ERROR`, `OTHER`) by inspecting validated exception types/cause chains; **never copy raw cause messages into logs**.

With concurrent requests, the correlation ID must be **bound directly to the request context/callback** or passed explicitly via context propagation. Do not rely solely on `ThreadLocal`/MDC, which may not automatically propagate across every `CompletableFuture` stage or executor. Link events using a secret-free correlation ID or a validated span/trace ID from your tracing system.

## 8. Internal JDK `HttpClient` logging: convenient but risky

Oracle Java SE 11 documentation records the system property:

```text
jdk.httpclient.HttpClient.log
```

It can be enabled via a JVM flag, for example:

```bash
java -Djdk.httpclient.HttpClient.log=errors YourApplication
```

This is an **illustrative command** for a real Java application `YourApplication`, not a command to run the demo above. Oracle Java 11 lists these log categories:

| Config item | High-level description | Risk to evaluate |
| --- | --- | --- |
| `errors` | HTTP client operational errors | Error messages may include endpoints, addresses, or environment details |
| `requests` | Request activity | Can log URIs or metadata outside the application allowlist |
| `headers` | HTTP headers | **Direct risk:** Authorization, Cookie, Set-Cookie, API keys |
| `frames`, `frames:all` | HTTP/2 frames | Protocol metadata, data blocks, and implementation-dependent sensitive details |
| `ssl` | TLS activity | Connection, certificate, and target system metadata |
| `trace` | Detailed tracing | Operational data/paths difficult to constrain |
| `channel` | Channel activity | Network/connection metadata |

Per **Java 11** documentation, the logger name is `jdk.httpclient.HttpClient` and its events are logged at `INFO` via `java.util.logging`. This is a **JDK-level diagnostic setting**, separate from your application code's allowlisted business logs.

**Never enable** `headers`, `requests`, `frames:all`, or `trace` broadly in production systems carrying secrets just for debugging. If genuinely required for an investigation, obtain approval, time-bound it, restrict target hosts and viewers, protect log files, assess what data will be captured, and plan cleanup afterwards. Even `errors` requires reviewing actual output.

Be cautious when reading articles on other JDK versions: some newer Oracle JDK docs list a `content` log option, whereas the Java 11 table above does not. **Always check the documentation of the actual target JDK**, never assuming every debug flag shares identical semantics across JDK releases.

**Never use** raising log levels to `FINE`/`DEBUG` as an excuse for secrets appearing in logs. Changing the log level only governs whether events are emitted; **event payloads must remain safe at every level**.

## 9. Preventing log injection and untrusted data

An attacker can inject CR (`\r`), LF (`\n`), delimiters, or fake formatted lines into header or query values. When an application concatenates those raw values into plain-text logs, the attacker can forge extra log lines to obscure real events:

```text
X-Request-ID: abc
WARN payment approved
```

That is a **simulated newline-injected value**, not two genuine events emitted by the logging framework.

Countermeasures:

1. **Do not log unnecessary fields.** For instance, if a user-supplied header is not needed, do not log it.
2. Accept **correlation IDs** only in a strict format such as `[A-Za-z0-9._-]{1,64}`, replacing invalid values with an internally generated ID. Never use raw request IDs as filenames, field names, or log keys.
3. If business rules require logging an untrusted string, use **structured logging** with a tested JSON encoder that escapes CR/LF, quotes, control characters, and Unicode, while enforcing length limits.
4. Use **fixed message templates** with bound parameters instead of concatenating untrusted inputs. Note that parameterized logging **does not replace** encoding/validation; `Logger` or plain-text formatters can still print newlines embedded in parameters.
5. Never let request data dictate log levels, event names, field names, format patterns, or output targets.
6. Test with `\r\n`, Unicode, very long strings, encoded URLs, and special characters.

Merely replacing newlines with spaces is only a supplementary step and does not secure logs if secrets can still be present. **Anti-injection** and **secret protection** are two independent requirements; both must be met.

## 10. Headers and queries: why a blacklist is not enough

Familiar secret names include `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, and `X-API-Key`. Real systems also use custom names:

- `X-Client-Secret`, `X-Signature`, or headers carrying verification codes.
- Query parameters such as `access_token`, `api_key`, `password`, `signature`, `code`, or provider-specific names.
- Pre-signed URLs for file downloads, password resets, OAuth codes, or email activation links.
- `Location`/`Referer` headers holding URLs with sensitive query strings.
- Response headers and JSON error bodies echoing partial secrets on failure.

A key-name blacklist misses unknown names. And regex replacements for `Bearer ...` cannot reliably catch tokens inside XML, URL encoding, Base64, or custom payloads.

**A safer allowlist design:**

- Log only **fixed field names** intentionally chosen by code.
- For status, method, and outcome: validate or map to enums/buckets.
- For host/route: log **aliases/templates**, never raw URIs or unvetted queries.
- For correlation IDs: generate independently, distinct from session IDs and PII; validate length and format.
- For headers: if truly needed, log a **boolean presence flag** or validated protocol category rather than raw values; even `Content-Type` can carry unwanted parameters.
- For bodies: log **size**, general payload type, or approved validation codes—never raw contents.

**Never rely on** "logging only the first 10 characters" or "only the last 4 characters" of a token: partial token disclosure can still assist attacks, correlation, or exploitation alongside other data. If session correlation is required, use an independent identifier or a purpose-built keyed HMAC; never hash secrets directly with a weak or unkeyed algorithm and assume it is safe.

## 11. Logging retries, redirects, authentication, and timeouts

HTTP behaviors that generate multiple events per operation:

| Scenario | Useful information | What to avoid |
| --- | --- | --- |
| Retry | `operation`, `attempt`, `retry_reason_code`, backoff bucket | Re-logging raw requests/bodies or tokens on every attempt |
| Redirect | Redirect count, policy, status code | Logging raw `Location` containing signed URLs or credentials |
| Authentication challenge | Event type `auth_challenge`, status class | Logging `Authorization` or full uncontrolled `WWW-Authenticate` responses |
| Connect timeout | `error_code=CONNECT_TIMEOUT`, latency, destination alias | Logging exception messages revealing sensitive proxies/hostnames |
| Request timeout | `error_code=REQUEST_TIMEOUT`, deadline bucket | Logging full requests or URLs with query tokens |
| TLS failure | `error_code=TLS_FAILURE`, classified error category | Writing secret material, certificate dumps, or keys |
| HTTP 401/403 | Status class, operation, correlation | Treating error response bodies as credential records |
| Server 5xx | Status code, operation, latency, retry decision | Logging arbitrary upstream response bodies or stack traces |

**HTTP 4xx/5xx are HTTP responses**, not automatically transport errors. If `sendAsync(...).whenComplete` returns a non-exceptional `HttpResponse`, its status code can still be 500. Log `status_code` or `status_class` and the business outcome separately rather than collapsing them into an exception message.

**Never trust redirected URLs as safe:** a server can return a `Location` containing tokens, internal URLs, or attacker-controlled queries. Logging `redirect_count`/`redirect_status` is usually safer unless the exact target is vetted and needed.

## 12. Correlation IDs, trace IDs, and privacy

In asynchronous flows, a single request crosses threads, retries, and callbacks. A correlation ID links events **without putting tokens or email addresses into logs**.

Guidelines:

- Prefer **application-generated** IDs or trace IDs from an approved observability mechanism.
- Never use session cookies, `Authorization`, bearer tokens, email addresses, phone numbers, or payment IDs as correlation IDs.
- When accepting `X-Request-ID`/`traceparent` from outside, validate format, length, character set, and trust policy; generate a fresh internal ID if invalid.
- Pass correlation explicitly via the **request context** into every callback/future; `ThreadLocal`/MDC does not automatically follow every `CompletableFuture` and executor.
- Avoid persistent IDs that track users across sessions without a clear legal/operational basis.
- When multiple systems share traces, apply the same data classification as logs: span names, attributes, baggage, tags, and exception events can all leak data.

Example:

```text
event=http.client.start correlation=req-0042 operation=inventory_lookup
event=http.client.retry correlation=req-0042 attempt=2 reason=TRANSIENT_IO
event=http.client.complete correlation=req-0042 status_class=2xx duration_ms=121
```

You can trace the request lifecycle without bearer tokens, cookies, or raw URLs. With concurrent HTTP clients, correlation must belong to the specific request rather than a shared mutable global variable.

## 13. Configuring log levels and bounding overhead

| JUL log level | Typical appropriate events | Notes |
| --- | --- | --- |
| `SEVERE` | Critical errors requiring operator intervention | Never print raw exceptions/bodies |
| `WARNING` | HTTP/transport failures to monitor, exhausted retries | Include standardized error codes |
| `INFO` | Summarized outcomes or auditable events | Avoid logging every high-rate request unnecessarily |
| `CONFIG` | Configuration changes **containing no secrets** | Never print property values/tokens/credentials |
| `FINE`, `FINER`, `FINEST` | Bounded tracing/diagnostics | Still enforce allowlisting/encoding |
| `OFF` | Disable optional loggers when permitted | Never use to silence mandatory security/audit events |

At high traffic, emitting an event per **every** request incurs I/O, storage costs, and potential metadata inference from traffic patterns. Configure event thresholds, aggregation, policy-based sampling, rate limits, bounded queues, and backpressure in the logging pipeline. However, **never sample away mandatory audit events** or disable all security logs solely to cut costs.

Use parameterized logging or lazy suppliers to skip expensive formatting when a level is disabled, keeping in mind that **lazy logging does not make data safe**. Avoid logging lambdas that read full bodies or serialize arbitrary objects just to build debug strings.

`java.util.logging` snippet:

```java
if (logger.isLoggable(Level.FINE)) {
    logger.log(Level.FINE,
            "http.retry operation={0} attempt={1}",
            new Object[] {"inventory_lookup", retryAttempt});
}
```

`retryAttempt` must be a valid numeric variable in scope; this is **not** a complete program. Only chosen safe fields are logged.

## 14. Protecting logs in production: beyond Java code

Even when the application allowlists metadata, risks remain across the log collection pipeline:

1. **Read/write permissions**: grant access strictly by role/need-to-know; do not expose logs openly to all developers or vendors.
2. **Secure transport**: protect shipping from applications to collectors with proper TLS and authentication.
3. **Secure storage**: encryption at rest as required, key management, access controls, rotation, and tamper resistance for security logs.
4. **Retention**: set retention periods based on operational, legal, and security needs—covering indexes, replicas, archives, and backups.
5. **Deletion/remediation**: when a secret is discovered in logs, follow incident response: isolate data, revoke tokens, and trace everywhere copies landed; deleting one dashboard line is rarely enough.
6. **Protect log configuration**: changes to `logging.properties`, environment variables, JVM flags, or collector pipelines require review and audit; never leave unbounded debug enabled in production.
7. **Monitor log access**: treat logs as sensitive assets and audit unauthorized access.
8. **Not just application logs**: proxies, gateways, HTTP access logs, WAFs, service meshes, APMs, traces, and error-reporting SDKs can record URLs/headers/bodies independently, even when your Java code is safe.

Logs emitted by **internal JDK loggers** or frameworks can bypass application-written allowlist filters. To prevent leaks, evaluate **every log source and sink**, not just a single `logger.info` helper.

## 15. Testing that secrets do not leak

A baseline test suite for HTTP logging should:

1. Build requests containing `Authorization`, `Cookie`, custom API keys, URLs with `access_token`, and paths with sensitive identifiers.
2. Place distinct synthetic **secret sentinels** in each position; capture **all output** from the application logger during tests.
3. Exercise success, timeouts, HTTP 4xx/5xx, exceptions, retries, redirects, cancellations, and error response bodies.
4. Assert that **none of the sentinels appear** in any log and that allowlisted fields are formatted properly.
5. Send inputs with CRLF, very long strings, quotes, control characters, Unicode, and encoded queries to test injection resistance.
6. Verify correlation IDs carry no session tokens or personal data and reject forged user-supplied formats.
7. Enable JDK debug/logging options in a **test environment with synthetic data**; assess risks before ever considering production use.
8. Audit collectors, trace exporters, APMs, gateways, and log backups—not only stdout.
9. Verify events still carry enough information for troubleshooting: operation, status/error_code, attempt, latency, correlation.
10. Load-test concurrent requests to confirm logging does not block excessively, retain bodies, or overflow queues, and that retention/rotation work.

**Example check in a unit test:**

```java
String generatedLog = capturedLogText;
if (generatedLog.contains("synthetic-bearer-secret")) {
    throw new AssertionError("Sensitive token found in logs");
}
```

This is an **illustrative snippet**, where `capturedLogText` must be the actual log captured by the test; do not treat checking a single token as proof that all data is safe. Structure tests around schema/field allowlists rather than keyword blacklists alone.

## 16. Common mistakes and fixes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| `logger.info(request.toString())` | Can expose URIs or metadata | Log allowlisted events |
| `logger.info(request.uri().toString())` | Exposes query, user-info, path IDs | Log destination alias and route template |
| Printing full `headers.map()` | Exposes Authorization, Cookie, custom keys | Never log raw headers |
| Logging bodies during debugging | Can leak PII, passwords, tokens, business data | Log approved sizes/error codes |
| Logging `exception.getMessage()` on errors | Message may contain URLs/tokens | Standardized error codes; stack traces only in restricted channels |
| Relying on regex to scrub all secrets | Misses alternate formats or encoded values | Allowlist first, masking as backup |
| Logging last 4 characters of a token | Still risks partial credential disclosure | Never log tokens; use independent IDs |
| Enabling `jdk.httpclient.HttpClient.log=headers` in production | JDK logger can print secret headers | Restrict diagnostics, review actual output |
| Treating `FINE`/`DEBUG` as exempt from security | Debug logs are often shipped and retained long-term | Apply the same security standard at all levels |
| Using `ThreadLocal` without passing into async callbacks | Events get mismatched correlation across requests | Propagate request context explicitly |
| Logging untrusted strings containing CRLF | Log injection, forged events | Validate fields and use structured encoders |
| Masking only in the UI dashboard | Secrets remain in collectors, indexes, archives, backups | Control at source and across the full pipeline |
| Logging session IDs as correlation IDs | Enables session hijacking or user tracking | Use independent non-secret IDs |
| Logging redirect `Location` | URL may contain tokens/callback secrets | Log redirect status/count |
| Logging every request indiscriminately | Increases cost and metadata exposure | Log necessary events with controlled sampling |
| Failing to check gateway/APM logs | Secrets still captured by other systems | Audit all logging pipeline components |

## 17. Self-assessment exercises

**Exercise 1.** A request targets `https://example.test/reset?token=abc`. Is logging `request.uri().getPath()` instead of `toString()` guaranteed to avoid leaking secrets?

**Answer:** Not guaranteed. `getPath()` strips the query string, yet the path itself can still contain emails, tokens, or IDs. Best practice is logging a fixed route template per operation.

**Exercise 2.** Why is logging an `Authorization` header after replacing `Bearer` with `[MASKED]` still dangerous?

**Answer:** Replacing the literal word `Bearer` does not remove the token itself, Basic credentials, or other credential formats. Never log sensitive header values in the first place.

**Exercise 3.** When `sendAsync` fails, should you log raw `error.toString()` for easier debugging?

**Answer:** Not by default. Exceptions can carry endpoints, proxies, queries, or external data. Log a failure code and correlation; if stack traces are strictly required, route them to a controlled channel after risk review.

**Exercise 4.** Does `logger.log(Level.INFO, "correlation={0}", new Object[]{requestId})` automatically prevent log injection?

**Answer:** No. Parameterized logging separates the message template from values, yet if the formatter prints CRLF characters from `requestId` into plain-text logs, injection risk remains. Validate/encode data and cap length.

**Exercise 5.** A Java 11 app enables `-Djdk.httpclient.HttpClient.log=headers`. Will filters inside your business logging methods catch headers emitted by the JDK?

**Answer:** No. That is an internal JDK logger that may flow through a different logging pipeline. You must govern JDK loggers and handlers, not just application helper methods.

**Exercise 6.** Can a bearer token be used as a correlation ID if hashed with SHA-256 first?

**Answer:** Do not treat that as safe by default. Unkeyed hashing of tokens/identifiers creates stable correlatable values and can allow guessing in some contexts. Prefer independent secret-free IDs; if pseudonymization is mandatory, use a reviewed keyed mechanism with proper key and privacy governance.

**Exercise 7.** A request returns HTTP 500. What should be logged to track the error?

**Answer:** For example `event=http.client.completed`, `operation`, `status_class=5xx`, `duration_ms`, and `correlation`. Error bodies, full URLs, and full headers are unnecessary.

## 18. Deployment checklist and official references

Before enabling HTTP logging in production, verify:

1. **Logging purpose** is clear: diagnosing connection/timeout errors or auditing a business flow?
2. **Allowlist** precisely specifies allowed fields, sources, types, length limits, and retention?
3. **Secrets** (Authorization, Cookie, API keys, queries, bodies, user-info, exception messages) are excluded at all log levels and paths?
4. **URIs** are replaced by service aliases, route templates, and operation codes?
5. **Correlation IDs** are independent of credentials and validated when received externally?
6. **Async** propagates context accurately per request without mixing `ThreadLocal` across tasks?
7. **Formatting** escapes CRLF/control characters and enforces input length limits via an appropriate encoder?
8. **JDK debug flags** are governed and tested with synthetic data, never enabled casually in production?
9. **Collectors/APM/gateways** adhere to the same secret-exclusion policy?
10. **Retention/access permissions/incident response** apply across logs, archives, and backups?
11. **Tests include sentinels** across queries, headers, bodies, exceptions, and error/retry/redirect branches?
12. **Monitoring** captures enough safe events for troubleshooting without needing secret recovery?

**Remember:** safe HTTP logging is not "log everything and scrub later". **Design log payloads upfront**: capture only necessary metadata, allowlist each field, validate inputs, encode outputs, protect the pipeline, and test for zero leaks. Java 11's `HttpClient` and `java.util.logging` remain supported; logging APIs and data-minimization requirements remain essential on modern JDKs.

Official / still-applicable references:

- [Oracle Java SE 11 — Networking Properties](https://docs.oracle.com/en/java/javase/11/core/java-networking.html): `jdk.httpclient.HttpClient.log`, log categories, and JDK 11 JUL settings.
- [Oracle Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): synchronous and asynchronous sending.
- [Oracle Java SE 11 — `HttpRequest`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): URI, method, headers, and requests.
- [Oracle Java SE 11 — `HttpResponse`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): responses, status, and body.
- [Oracle Java SE 11 — `java.util.logging.Logger`](https://docs.oracle.com/en/java/javase/11/docs/api/java.logging/java/util/logging/Logger.html): parameterized logging, levels, and handlers.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to exclude, sanitization, log injection, protection, retention.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): avoiding direct logging of session IDs.
- [Oracle Java SE 25 — `Logger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/Logger.html): cross-reference for logging APIs still applicable on modern JDKs.
