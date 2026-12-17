# Build a Profile-Reading Client and Error Mapper with JDK HttpClient

This exercise asks you to build a Java HTTP client that reads a **user profile** from an external service using `java.net.http.HttpClient`. This is not a trivial `GET then print JSON` example: the call must protect the URI and token, handle HTTP statuses semantically, avoid treating HTTP 404 as a network failure, enforce explicit timeouts, validate the returned JSON, and close the response stream. You will write an adapter testable against a local HTTP server, then verify abnormal network cases and deploy according to production criteria.

This lesson belongs to the **Hands-on Exercises** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients from URI/header/method/response handling to authentication, timeouts, retries, observability, and testing. The scope focuses on JDK HttpClient; Spring RestClient/WebClient are mentioned for comparison and **do not** replace the `java.net.http` hands-on requirement.

All URLs, tokens, IDs, and JSON below are **synthetic** data. Do not run failure scenarios against real accounts or production APIs. The exercise assumes **Java 17**, Maven or Gradle, Jackson 2.15+ for JSON decoding, and JUnit Jupiter 5 for testing. JDK HttpClient is a standard API since Java 11; Jackson/JUnit are separate dependencies. Spring is not required to complete this exercise.

## 1. Learning Outcomes and Deliverables

After this lesson, you will be able to:

1. Translate the Profile service HTTP contract into an ergonomic Java interface.
2. Create a shared `HttpClient`, per-call `HttpRequest`, and handle `HttpResponse`.
3. Validate `profileId` before constructing the URI, preventing input from controlling scheme/host.
4. Attach a properly scoped Bearer token without ever logging credentials.
5. Decode JSON using a library that supports Java records and validate required fields.
6. Map 400/401/403/404/429/5xx into typed domain/business errors with stable error codes.
7. Distinguish HTTP errors, request timeouts, connect timeouts, TLS, DNS, and truncated bodies.
8. Parse `Retry-After` without implementing unbounded automatic retries.
9. Use a size-bounded response stream to avoid loading oversized bodies into RAM.
10. Write tests for success/error cases and failure injection using a local server.
11. Record safe telemetry using operation/URI templates instead of dynamic URLs.
12. Evaluate the client before enabling real traffic: idempotency, resource ownership, SLOs, and rollback.

**Final deliverables** include a `Profile` DTO, a categorized `ProfileClientException`, a `ProfileClient` adapter, a suite of contract tests, a retry decision table, and a requirements-to-tests traceability report.

## 2. Business Problem: Profile API

An internal service needs to call a partner `Profile Directory` to read a profile's information. The application knows the `profileId` and an access token issued by a token provider. The demo API has the following contract:

~~~http
GET /v1/profiles/p_042 HTTP/1.1
Host: profiles.example.test
Accept: application/json
Authorization: Bearer <synthetic-token>
~~~

Success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":"p_042","displayName":"Nguyen An","active":true}
~~~

Not-found response:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"PROFILE_NOT_FOUND","message":"Profile not found"}
~~~

Rate-limited response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/json

{"code":"RATE_LIMITED","message":"Try later"}
~~~

This is a **synthetic contract for the exercise**; it is not a universal standard for all Profile APIs. Actual path names, statuses, and JSON in production must be verified with the provider.

### Functional Requirements

- Input: `profileId` and a Bearer token supplied by the authentication component.
- Output: a `Profile(id, displayName, active)` object when HTTP 200 with valid JSON is received.
- Valid `profileId` per contract: 1–64 characters from `A–Z`, `a–z`, `0–9`, `_`, `-`.
- Invalid ID: fail immediately on the client, **do not issue an HTTP request**.
- Non-200 status: do not return `null`, do not fabricate a fake Profile.
- Invalid JSON, missing required fields, or response ID mismatching the request: fail the contract.
- No auto-redirect; 3xx responses are reported as an unexpected status.
- No automatic retries in the initial version; the advanced exercise adds a retry policy.

### Non-Functional Requirements

- A single `HttpClient` is reused; do not create a new transport per request.
- Connect timeout and request timeout must be explicitly configured, with an overall bound per use case.
- For HTTP 200 responses, data is read **with a byte limit**; the response stream is closed.
- When an error occurs, exception classification is stable so callers can decide on fallback/retry.
- Never log tokens, bodies containing PII, expanded URLs with IDs, or raw exception messages.
- Tests must be independent of the Internet, use dynamic ports, and always stop fixtures.
- Never disable TLS validation or use a trust-all SSLContext to "fix" network errors.

## 3. HTTP Contract and Status Mapping Table

| Upstream outcome | Client outcome | Information to preserve |
| --- | --- | --- |
| 200 + valid JSON | `Profile` | ID, displayName, active |
| 200 + invalid JSON | `INVALID_RESPONSE` | Status 200, do not return a profile |
| 200 + mismatched ID | `INVALID_RESPONSE` | Indicator of contract drift/data mix-up |
| 200 + body exceeds limit | `BODY_TOO_LARGE` | Do not read unboundedly |
| 204 | `UNEXPECTED_STATUS` | Do not decode empty body into Profile |
| 301/302/307/308 | `UNEXPECTED_STATUS` | Do not auto-follow Location |
| 400 | `BAD_REQUEST` | HTTP status 400 |
| 401 | `UNAUTHENTICATED` | HTTP status 401, token handling |
| 403 | `FORBIDDEN` | HTTP status 403 |
| 404 | `NOT_FOUND` | HTTP status 404, do not retry |
| 408 | `UNEXPECTED_STATUS` | HTTP response received; do not fake TCP timeout |
| 409/412/422 | `UNEXPECTED_STATUS` | Check contract if dedicated mapping is needed |
| 429 | `RATE_LIMITED` | Status 429, optional `Retry-After` |
| 500–599 | `UPSTREAM_FAILURE` | Exact status, do not turn into IOException |
| Connection refused / DNS / TLS | `TRANSPORT_*` | No HTTP status |
| Connect timeout | `CONNECT_TIMEOUT` | No HTTP status |
| Request timeout | `REQUEST_TIMEOUT` | No HTTP status if response not received |
| EOF/reset while reading body | `INCOMPLETE_BODY` | May have already received status 200 |
| Caller interrupt | `InterruptedException` | Caller decides cancel/propagate |

**Core principle:** `HttpClient.send()` **does not automatically throw IOException** because the upstream returns 404 or 503. Those are valid HTTP responses and must be inspected via `response.statusCode()`. IOException represents I/O/transport errors; `InterruptedException` represents the calling thread being interrupted. Decoder errors are yet another category.

### Exact Status Check vs. All 2xx?

In this exercise, the API commits to HTTP **200** for a profile. Therefore, `201/202/204/206` are not treated as success. A `202 Accepted` does not prove a complete profile is present; `206 Partial Content` likewise does not contain a complete profile JSON per contract. If the real API supports other statuses, expand the contract and tests before relaxing the condition.

## 4. Data Design and Ownership

~~~text
Business use case
      |
      v
ProfileReader / ProfileClient
      |
      +---- TokenProvider (correctly scoped access token)
      |
      +---- Shared JDK HttpClient
      |          |
      |          +---- TCP/TLS/connection reuse
      |          +---- Proxy/Authenticator per policy
      |
      +---- ObjectMapper
      |
      +---- Typed error mapping
      |
      v
Profile or ProfileClientException
~~~

- `HttpClient` is created at startup per security boundary and injected into the adapter.
- `HttpRequest` is immutable after building; create a new builder per call.
- `ObjectMapper`, once configured, can be shared across threads; do not mutate configuration while processing requests.
- The token provider supplies tokens at the right time; do not retain user A's token and reuse it for user B.
- The response `InputStream` belongs to a single call and is closed in `try-with-resources`.
- Application orchestration owns retry/fallback/circuit breaker logic and the overall deadline.

### Why Not Put All Logic in the Controller?

If the controller knows about URIs, Bearer tokens, status 429, JSON exceptions, and retries, outbound integration logic gets mixed with inbound HTTP handling and becomes hard to test. The adapter decouples the outbound protocol from the domain service; the controller only sees `Profile` or a domain error.

## 5. Practice Project Structure

A Spring-independent layout:

~~~text
profile-client-lab/
  pom.xml or build.gradle
  src/main/java/example/profile/
    Profile.java
    ProfileClientException.java
    ProfileClient.java
  src/test/java/example/profile/
    ProfileClientTest.java
    ProfileFaultTest.java            # extension exercise
~~~

The code snippets below use package `example.profile` (keep the same package across files). Do not create extra files when not needed; the prompt only asks learners to design the project, and the current task only writes the **assigned Markdown documentation**.

### Sample Dependencies

~~~xml
<!-- Maven: replace versions with the project's pinned and approved versions. -->
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

The versions are **illustrative for a Java 17 baseline**, not an assertion that they are the latest or approved for the current project. Configure Maven Surefire/Gradle Test appropriately to run JUnit 5, using dependency locking and security updates per your process. `jdk.httpserver` used in tests is included in the JDK (module `jdk.httpserver`); if the project uses the module path, add the module dependency in the build configuration.

## 6. Initializing a Reusable HttpClient

~~~java
package example.profile;

import java.net.http.HttpClient;
import java.time.Duration;

public final class ProfileTransportFactory {
    private ProfileTransportFactory() {}

    public static HttpClient create() {
        return HttpClient.newBuilder()
                // Start with H1 so fixtures/tests are easy to reproduce.
                // HTTP/2 can be measured separately once behavior is stable.
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
~~~

If you choose to add `ProfileTransportFactory`, the project has four main files instead of three; you can also place the builder configuration in startup/application configuration so no separate class is needed.

**Three important points:**

1. Do not create `HttpClient.newHttpClient()` inside `getProfile()` on every call; reusing it enables pooling and reduces sockets/TLS handshakes.
2. `connectTimeout` only applies when opening a new connection. When a connection is reused, a request can fail during write/receive without going through the connect phase.
3. `HttpClient.Version.HTTP_1_1` is the lab baseline; enabling HTTP/2 requires verifying actual `HttpResponse.version()`, TLS ALPN/peer support, and concurrency/stream settings.

### Java 17 and Java 21 Lifecycle Differences

Java 17 `HttpClient` does not have public `close()`/`shutdown()` methods like Java 21+. Do not copy JDK 21 code into Java 17. In a Java 17 application, use a long-lived client and manage any custom executor; on Java 21+, invoke the shutdown API at the proper owner and do not close a shared client while callers are still using it.

## 7. Validating profileId: Blocking Invalid URIs and Unnecessary Requests

In this exercise, IDs are only allowed to be **a single simple path segment**:

~~~java
private static final Pattern PROFILE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

static String requireValidId(String raw) {
    if (raw == null || !PROFILE_ID.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid profileId");
    }
    return raw;
}
~~~

Inputs that must be rejected before touching the network:

| Input | Expected | Reason |
| --- | --- | --- |
| `p_042` | Valid | Only allowed characters |
| `A-1` | Valid | Only allowed characters |
| Empty string | Invalid | Insufficient length |
| `../admin` | Invalid | Contains slash/dot traversal |
| `a/b` | Invalid | Slash alters the path |
| `abc?role=admin` | Invalid | Query injection |
| `x#fragment` | Invalid | URI fragment |
| `a b` | Invalid | Space not in regex |
| 65-character ID | Invalid | Exceeds length limit |
| `https://host/...` | Invalid | Must not alter scheme/host |

Do not use `URI.create(base + "/..." + userInput)` without validating or encoding the path segment. This is not a universal solution for every Profile API: if real IDs allow Unicode or dots, replace the validator and use a URI builder that encodes the **path segment** per RFC 3986, rather than loosening the regex and concatenating raw strings.

## 8. Designing Errors with Stable Codes and No PII

The business layer needs to distinguish `NOT_FOUND` from `RATE_LIMITED`, `TLS_FAILURE`, or `INVALID_RESPONSE`. One exception class suffices if it carries a `Kind` enum, an optional HTTP status, and an optional `Retry-After`.

~~~java
package example.profile;

import java.time.Duration;
import java.util.Optional;

public final class ProfileClientException extends RuntimeException {

    public enum Kind {
        BAD_REQUEST,
        UNAUTHENTICATED,
        FORBIDDEN,
        NOT_FOUND,
        RATE_LIMITED,
        UPSTREAM_FAILURE,
        UNEXPECTED_STATUS,
        INVALID_RESPONSE,
        BODY_TOO_LARGE,
        CONNECT_TIMEOUT,
        REQUEST_TIMEOUT,
        DNS_FAILURE,
        TLS_FAILURE,
        CONNECT_FAILURE,
        INCOMPLETE_BODY,
        TRANSPORT_FAILURE,
        CONFIGURATION_FAILURE
    }

    private final Kind kind;
    private final Integer httpStatus;
    private final Duration retryAfter;

    public ProfileClientException(
            Kind kind, Integer httpStatus,
            Duration retryAfter, Throwable cause) {

        // Never put error bodies, tokens, or full URLs into the message.
        super("profile_read_failed kind=" + kind
                + (httpStatus == null ? "" : " httpStatus=" + httpStatus),
                cause);
        this.kind = kind;
        this.httpStatus = httpStatus;
        this.retryAfter = retryAfter;
    }

    public Kind kind() { return kind; }

    // Null means no HTTP status was received.
    public Integer httpStatus() { return httpStatus; }

    public Optional<Duration> retryAfter() {
        return Optional.ofNullable(retryAfter);
    }
}
~~~

`httpStatus=null` does not mean `status=500`; it means **no HTTP status was received**. For `INCOMPLETE_BODY`, `httpStatus=200` is possible: headers were received, but the body did not finish. An API may choose `OptionalInt` instead of null to represent this state; the key rule is **never fabricate a status code**.

### Example Controller-Layer Responses

| `Kind` | Suggested business handling | What not to do |
| --- | --- | --- |
| `NOT_FOUND` | Return absent result/404 per internal contract | Retry indefinitely |
| `UNAUTHENTICATED` | Bounded token refresh/raise auth issue | Log the Bearer token |
| `FORBIDDEN` | Return access denied/reconcile permissions | Loop token refresh indefinitely |
| `RATE_LIMITED` | Budget/backoff per Retry-After | Retry immediately in a burst |
| `UPSTREAM_FAILURE` | Fallback/breaker if data semantics allow | Pretend an empty profile |
| `INVALID_RESPONSE` | Report contract drift | Ignore JSON schema |
| `CONNECT_TIMEOUT` | May retry GET within deadline | Wait unboundedly |
| `TLS_FAILURE` | Check trust/SAN/mTLS | Disable SSL verification |
| `CONFIGURATION_FAILURE` | Fix token/provider/endpoint | Continuously retry network |

Do not map these categories to inbound HTTP statuses using a rigid formula. An upstream 401 **does not necessarily** mean the end user sent an invalid request; the service-to-service credential may have expired. The inbound API needs its own safe policy that avoids reflecting partner details.

## 9. Profile DTO and JSON Verification Rules

~~~java
package example.profile;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record Profile(String id, String displayName, Boolean active) {}
~~~

Jackson supports Java records in recent versions; this exercise assumes Jackson 2.15+. The `ignoreUnknown=true` annotation allows new fields to be added without breaking the client. However, the client **still checks**:

- `id` is non-null and **matches the requested ID exactly**.
- `displayName` is non-null, non-blank, and within a reasonable length.
- The JSON response is a single valid document with no trailing tokens.
- `Content-Type` reflects JSON per contract.
- The body does not exceed the byte limit.
- `active` is a non-null `Boolean` per contract, distinguishing a valid `false` value from a missing field.

### Why Use Boolean Instead of Primitive boolean?

In some Jackson configurations, a missing `active` field can cause primitive `boolean` to take the default value `false`. That prevents the client from distinguishing "inactive user" from "contract-violating response". Using `Boolean` and checking `active() != null` after parsing catches the defect. The extension exercise asks you to evaluate cases where JSON contains wrong types (e.g., string instead of boolean) and enable the necessary deserialization features to avoid out-of-contract type coercion.

## 10. Retry-After Is a Signal, Not an Unbounded Sleep Command

HTTP 429 may send `Retry-After` as **delta-seconds** or an **HTTP-date**. The parser must handle malformed data, overflow, past dates, and clock skew.

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 11 Dec 2026 04:00:00 GMT
~~~

Example pedagogical parser supporting delta-seconds and common IMF-fixdate:

~~~java
static Optional<Duration> parseRetryAfter(
        java.net.http.HttpHeaders headers,
        java.time.Clock clock) {

    return headers.firstValue("Retry-After").flatMap(value -> {
        String raw = value.trim();

        try {
            long seconds = Long.parseLong(raw);
            return seconds < 0
                    ? Optional.empty()
                    : Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException notDeltaSeconds) {
            try {
                java.time.Instant future =
                        java.time.ZonedDateTime.parse(
                                raw,
                                java.time.format.DateTimeFormatter
                                        .RFC_1123_DATE_TIME)
                                .toInstant();

                Duration wait = Duration.between(
                        clock.instant(), future);
                return Optional.of(
                        wait.isNegative() ? Duration.ZERO : wait);
            } catch (java.time.format.DateTimeParseException
                     | ArithmeticException invalid) {
                return Optional.empty();
            }
        }
    });
}
~~~

This parser can be treated as a pedagogical version; it does not cover all header parsing/duplicate values/obsolete date formats in the HTTP spec. Never take `Retry-After: 86400` and sleep for a full day inside a request that has a 2-second deadline. **The initial version only returns `retryAfter` to the caller**; any retry policy (if added) must account for idempotency, attempt limits, jitter, and remaining operation budget.

## 11. Bounded Body Reading and Closing InputStream

Choose `BodyHandlers.ofInputStream()` to avoid holding a body of unverified size in memory:

~~~java
static byte[] readAtMost(InputStream body, int maxBytes)
        throws IOException {

    byte[] bytes = body.readNBytes(maxBytes + 1);
    if (bytes.length > maxBytes) {
        throw new ProfileClientException(
                ProfileClientException.Kind.BODY_TOO_LARGE,
                200, null, null);
    }
    return bytes;
}
~~~

The exercise sets `maxBytes` to 16 KiB for a profile response; bodies > 16 KiB are rejected. `InputStream.readNBytes` can block if the server neither sends enough bytes nor EOF: **a size limit is not equivalent to a total time limit**. For streaming bodies, `HttpRequest.timeout` may not cover the entire time the application holds the InputStream after `send` returns; an operation deadline/cancellation at the orchestration layer is required for production.

For non-200 statuses, the exercise **does not need to read the error body** to construct a safe exception. Closing the InputStream may prevent connection reuse, but it prevents response resources from being held. If you want to preserve reuse, you can drain a known-small error body **with a byte bound** and within the deadline; never drain an unbounded body.

## 12. Core Code: ProfileClient Using JDK HttpClient

The following code performs **a single HTTP GET**, checks token/ID, disables auto-redirect, inspects status, reads a bounded body, parses JSON, and maps IOException. The snippet assumes the same package and the `Profile` and `ProfileClientException` classes presented above.

~~~java
package example.profile;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;
import java.util.regex.Pattern;
import javax.net.ssl.SSLHandshakeException;

public final class ProfileClient {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final int MAX_BODY_BYTES = 16 * 1024;
    private static final int MAX_NAME_CHARS = 200;

    private final HttpClient http;
    private final URI origin;
    private final ObjectMapper json;
    private final Supplier<String> tokenSupplier;
    private final Clock clock;
    private final Duration requestTimeout;

    public ProfileClient(
            HttpClient http, URI origin,
            ObjectMapper json, Supplier<String> tokenSupplier,
            Clock clock, Duration requestTimeout) {

        this.http = Objects.requireNonNull(http);
        this.origin = requireTrustedOrigin(Objects.requireNonNull(origin));
        this.json = Objects.requireNonNull(json).copy()
                .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
        this.tokenSupplier = Objects.requireNonNull(tokenSupplier);
        this.clock = Objects.requireNonNull(clock);
        this.requestTimeout = Objects.requireNonNull(requestTimeout);

        if (requestTimeout.isZero() || requestTimeout.isNegative()) {
            throw new IllegalArgumentException("requestTimeout must be > 0");
        }
        if (http.followRedirects() != HttpClient.Redirect.NEVER) {
            throw new IllegalArgumentException(
                    "ProfileClient requires redirects disabled");
        }
    }

    public Profile getProfile(String requestedId)
            throws InterruptedException {

        String id = requireId(requestedId); // Fail before network
        String token = tokenSupplier.get();

        if (token == null || token.isBlank()
                || token.indexOf('\r') >= 0
                || token.indexOf('\n') >= 0) {
            throw failure(
                    ProfileClientException.Kind.CONFIGURATION_FAILURE,
                    null, null, null);
        }

        URI target = origin.resolve("/v1/profiles/" + id);
        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(requestTimeout)
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        Integer receivedStatus = null;
        try {
            HttpResponse<InputStream> response = http.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            receivedStatus = response.statusCode();

            // Body is always closed on status error, parse error, or return.
            try (InputStream body = response.body()) {
                if (receivedStatus != 200) {
                    throw mapStatus(
                            receivedStatus, response.headers(), clock);
                }

                String contentType = response.headers()
                        .firstValue("Content-Type")
                        .orElse("");
                String mediaType = contentType.split(";", 2)[0]
                        .trim().toLowerCase(Locale.ROOT);

                if (!mediaType.equals("application/json")) {
                    throw failure(
                            ProfileClientException.Kind.INVALID_RESPONSE,
                            200, null, null);
                }

                byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
                if (bytes.length > MAX_BODY_BYTES) {
                    throw failure(
                            ProfileClientException.Kind.BODY_TOO_LARGE,
                            200, null, null);
                }

                Profile value;
                try {
                    value = json.readValue(bytes, Profile.class);
                } catch (JsonProcessingException invalidJson) {
                    throw failure(
                            ProfileClientException.Kind.INVALID_RESPONSE,
                            200, null, invalidJson);
                }

                if (value == null
                        || !id.equals(value.id())
                        || value.displayName() == null
                        || value.displayName().isBlank()
                        || value.displayName().length() > MAX_NAME_CHARS
                        || value.active() == null) {
                    throw failure(
                            ProfileClientException.Kind.INVALID_RESPONSE,
                            200, null, null);
                }
                return value;
            }

        } catch (HttpConnectTimeoutException timeout) {
            throw failure(
                    ProfileClientException.Kind.CONNECT_TIMEOUT,
                    null, null, timeout);
        } catch (HttpTimeoutException timeout) {
            throw failure(
                    ProfileClientException.Kind.REQUEST_TIMEOUT,
                    receivedStatus, null, timeout);
        } catch (SSLHandshakeException tls) {
            throw failure(
                    ProfileClientException.Kind.TLS_FAILURE,
                    receivedStatus, null, tls);
        } catch (UnknownHostException dns) {
            throw failure(
                    ProfileClientException.Kind.DNS_FAILURE,
                    null, null, dns);
        } catch (ConnectException connection) {
            throw failure(
                    ProfileClientException.Kind.CONNECT_FAILURE,
                    null, null, connection);
        } catch (IOException io) {
            throw failure(
                    receivedStatus == null
                            ? ProfileClientException.Kind.TRANSPORT_FAILURE
                            : ProfileClientException.Kind.INCOMPLETE_BODY,
                    receivedStatus, null, io);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    private static String requireId(String id) {
        if (id == null || !ID.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid profileId");
        }
        return id;
    }

    private static URI requireTrustedOrigin(URI uri) {
        String host = uri.getHost();
        boolean https = "https".equalsIgnoreCase(uri.getScheme());
        boolean localTest = "http".equalsIgnoreCase(uri.getScheme())
                && "127.0.0.1".equals(host);

        String path = uri.getRawPath();
        boolean rootPath = path == null || path.isEmpty()
                || path.equals("/");

        if (host == null || !(https || localTest)
                || uri.getUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || !rootPath) {
            throw new IllegalArgumentException(
                    "Origin must be a trusted HTTP(S) authority");
        }
        // Origin allowlist from configuration is still required, never from input.
        return uri;
    }

    private static ProfileClientException mapStatus(
            int status, HttpHeaders headers, Clock clock) {

        ProfileClientException.Kind kind;
        Duration retryAfter = null;

        if (status == 400) {
            kind = ProfileClientException.Kind.BAD_REQUEST;
        } else if (status == 401) {
            kind = ProfileClientException.Kind.UNAUTHENTICATED;
        } else if (status == 403) {
            kind = ProfileClientException.Kind.FORBIDDEN;
        } else if (status == 404) {
            kind = ProfileClientException.Kind.NOT_FOUND;
        } else if (status == 429) {
            kind = ProfileClientException.Kind.RATE_LIMITED;
            retryAfter = parseRetryAfter(headers, clock).orElse(null);
        } else if (status >= 500 && status <= 599) {
            kind = ProfileClientException.Kind.UPSTREAM_FAILURE;
            if (status == 503) {
                retryAfter = parseRetryAfter(headers, clock).orElse(null);
            }
        } else {
            kind = ProfileClientException.Kind.UNEXPECTED_STATUS;
        }

        return failure(kind, status, retryAfter, null);
    }

    private static Optional<Duration> parseRetryAfter(
            HttpHeaders headers, Clock clock) {

        return headers.firstValue("Retry-After").flatMap(value -> {
            String raw = value.trim();
            try {
                long seconds = Long.parseLong(raw);
                return seconds >= 0
                        ? Optional.of(Duration.ofSeconds(seconds))
                        : Optional.empty();
            } catch (NumberFormatException notDelta) {
                try {
                    Instant at = ZonedDateTime.parse(
                            raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                            .toInstant();
                    Duration wait = Duration.between(
                            clock.instant(), at);
                    return Optional.of(wait.isNegative()
                            ? Duration.ZERO : wait);
                } catch (DateTimeParseException | ArithmeticException e) {
                    return Optional.empty();
                }
            }
        });
    }

    private static ProfileClientException failure(
            ProfileClientException.Kind kind,
            Integer status, Duration retryAfter, Throwable cause) {

        return new ProfileClientException(
                kind, status, retryAfter, cause);
    }
}
~~~

### Intentional Limitations

- No automatic retries or auto-redirect: the exercise wants learners to distinguish statuses/errors before adding policy.
- The `Retry-After` parser handles common delta-seconds and IMF-fixdate, not all historical HTTP-date formats or duplicate fields.
- `readNBytes(16KiB+1)` bounds memory, **not** overall time. Add a deadline/cancellation if the server slow-drips and the body is streamed after `send`.
- Production origins must come from a configuration allowlist; allowing `http://127.0.0.1` is solely for local test fixtures.
- Some IOExceptions may be wrapped depending on JDK, proxy, and TLS provider. The transport fallback group preserves the cause, but do not log raw exception messages.
- This version does not yet include Micrometer/OpenTelemetry instrumentation or resilience retries. The advanced section places them at their proper ownership boundaries.

## 13. Initializing and Using ProfileClient from a Service

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;

HttpClient shared = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_1_1)
        .build();

ProfileClient client = new ProfileClient(
        shared,
        URI.create("https://profiles.example.test"),
        new ObjectMapper(),
        () -> tokenProvider.currentAccessToken(),
        Clock.systemUTC(),
        Duration.ofSeconds(3));

Profile profile = client.getProfile("p_042");
System.out.println(profile.id() + " active=" + profile.active());
~~~

`tokenProvider` here is an authentication abstraction that the application must supply, not a built-in Java class. The example does not instruct printing `displayName`/tokens into logs; the ID is printed in the local console example, but production must not put user identifiers into metric tags or centralized logs unless permitted.

### When the Use-Case Layer Wants Optional

A use case may map only `NOT_FOUND` to `Optional.empty()` if the business contract allows it, while all remaining errors stay exceptions:

~~~java
import java.util.Optional;

public Optional<Profile> findProfile(ProfileClient client, String id)
        throws InterruptedException {

    try {
        return Optional.of(client.getProfile(id));
    } catch (ProfileClientException failure) {
        if (failure.kind()
                == ProfileClientException.Kind.NOT_FOUND) {
            return Optional.empty();
        }
        throw failure;
    }
}
~~~

Never turn `RATE_LIMITED`, `TLS_FAILURE`, or `INVALID_RESPONSE` into `Optional.empty`; unavailable data is different from a profile truly not existing.

## 14. Reading the Code in 15 Steps

| Step | Action | What to verify |
| --- | --- | --- |
| 1 | Validate ID | No request created on invalid ID |
| 2 | Token supplier | Do not attach wrong-scoped or blank token |
| 3 | Trusted origin | Reject arbitrary URLs/SSRF |
| 4 | Build GET | Correct method, URI, headers |
| 5 | Request timeout | Explicit per-request timeout |
| 6 | `http.send` | Handle IOException/InterruptedException |
| 7 | Save status | Distinguish HTTP responses from transport errors |
| 8 | try-with-resources | Body is always closed |
| 9 | Non-200 mapping | Do not parse errors into Profile |
| 10 | Check Content-Type | Only JSON per contract |
| 11 | Read max bytes | Do not buffer unbounded body |
| 12 | Parse JSON | Reject invalid syntax/trailing tokens |
| 13 | Validate fields | Matching ID, valid name and active |
| 14 | Return Profile | Success only after valid body |
| 15 | Map transport exceptions | Cause retained and stable error category |

### Why Are Content-Type and ID Matching Important?

A misrouted gateway can return HTTP 200 and JSON for an object with a **different ID**. If the client returns the Profile without verifying the ID, the business logic may use the wrong user's profile. An upstream may also return an HTML login/error page with status 200. You must validate the body contract, not just the status.

## 15. Timeline of an Exchange

~~~text
Caller getProfile("p_042")
    |
    +--- Invalid ID --------------------> IllegalArgumentException
    |
    +--- Missing token ----------------> CONFIGURATION_FAILURE
    |
    v
HttpRequest GET + Accept + Authorization
    |
    +--- DNS/TCP/TLS/timeout ----------> Transport categories
    |
    v
HTTP headers
    |
    +--- 401 --------------------------> UNAUTHENTICATED
    +--- 403 --------------------------> FORBIDDEN
    +--- 404 --------------------------> NOT_FOUND
    +--- 429 --------------------------> RATE_LIMITED (+ Retry-After)
    +--- 5xx --------------------------> UPSTREAM_FAILURE
    +--- 3xx/204/other ----------------> UNEXPECTED_STATUS
    |
    v
HTTP 200 + InputStream
    |
    +--- Invalid Content-Type ---------> INVALID_RESPONSE
    +--- >16 KiB ----------------------> BODY_TOO_LARGE
    +--- IOException/early EOF --------> INCOMPLETE_BODY
    +--- Bad JSON/ID/field ------------> INVALID_RESPONSE
    |
    v
Profile -> close body -> caller
~~~

**Receiving HTTP 200 does not mean the operation succeeded.** If the socket resets mid-body or JSON is truncated, the client must fail; if the body carries a different ID than requested, it must fail to protect data correctness and privacy.

## 16. Separating Retries, Caching, and Fallbacks

| Error | Application-layer handling |
| --- | --- |
| 404 | `Optional.empty` if business contract permits |
| 401 | Controlled single token refresh if policy allows |
| 403 | Stop, inspect permissions; do not retry aggressively |
| 429 | Read Retry-After, check remaining deadline |
| 503 | Bounded GET retry with backoff/jitter if transient |
| Connect timeout | May retry GET within budget |
| Invalid JSON | Report contract drift, do not retry indefinitely |
| TLS handshake/cert | Fail closed, do not disable validation |
| Caller cancel | Do not start new attempts; release body |
| Profile active=false | Profile still exists, do not turn into 404 |

**Do not let `ProfileClient` refresh tokens indefinitely or retry every `RuntimeException`.** Retrying can further overload an upstream already returning 429/503. When adding a circuit breaker, preserving error categories helps compute failure rates accurately: 404 should not trip the breaker by default.

## 17. Body Size Limit vs. Body Deadline

`MAX_BODY_BYTES` blocks oversized responses, yet `InputStream.readNBytes` can still wait on the network. For example, a server sending one byte every 900 ms can stretch total time to many minutes without exceeding max bytes. Because `BodyHandlers.ofInputStream()` lets the caller read the body **after** `send`, do not treat `HttpRequest.timeout` as the sole limit for the entire stream.

For production readiness, add:

- An overall deadline from when the caller starts until parsing/validation finishes.
- A cancellation owner, a way to cancel/close the InputStream, and a bound on concurrent callers.
- Separate connect timeout and response/overall budget per SLA.
- Soak tests for slow-drip, cancellation, and connection pool recovery.
- File downloads differ from Profile JSON: use streaming + checksum + temp file.

If you choose `BodyHandlers.ofByteArray()` because profile responses are small, test that responses actually have an upstream size limit; that handler buffers the body before the adapter knows its size, so it is unsuitable for untrusted sources.

## 18. Structured Logging and Bounded-Cardinality Metrics

~~~json
{
  "event": "outbound_profile_read_failed",
  "dependency": "profile-directory",
  "operation": "profile.read",
  "method": "GET",
  "uriTemplate": "/v1/profiles/{profileId}",
  "attempt": 1,
  "httpStatus": 429,
  "errorCategory": "RATE_LIMITED",
  "elapsedMs": 179,
  "traceId": "synthetic-example-trace-id"
}
~~~

Only use `dependency`, `operation`, `method`, `uriTemplate`, and `status`/`errorCategory` as metric tags. Never put `profileId`, tokens, displayName, email, full URLs, raw error bodies, or exception messages into general logs. `traceId` belongs in access-controlled logs/traces, **not** as a metric label.

Metrics should distinguish:

1. Duration of the **entire operation** (ending after the body is validated).
2. HTTP **attempt** (if retries are enabled).
3. Actual HTTP statuses vs. transport errors with no status.
4. `INVALID_RESPONSE` and `INCOMPLETE_BODY` states even when headers say 200.
5. In-flight requests, retry attempts, and timeouts per dependency.

## 19. Contract Tests with JUnit 5 + JDK HttpServer

Use `com.sun.net.httpserver.HttpServer` to run an HTTP/1.1 server **on loopback with a dynamic port**. Tests verify the actual request the client sends and real response classification; do not mock `HttpClient.send()`, do not call the Internet, and do not use production tokens.

~~~java
package example.profile;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ProfileClientTest {
    private HttpServer server;
    private URI baseUri;
    private final AtomicInteger requests = new AtomicInteger();
    private final AtomicReference<String> auth =
            new AtomicReference<>();
    private final AtomicReference<String> method =
            new AtomicReference<>();
    private final AtomicReference<String> path =
            new AtomicReference<>();

    private volatile int status = 200;
    private volatile String contentType = "application/json";
    private volatile String body =
            "{\"id\":\"p_042\",\"displayName\":\"An\",\"active\":true}";
    private volatile String retryAfter;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/profiles/", exchange -> {
            requests.incrementAndGet();
            method.set(exchange.getRequestMethod());
            path.set(exchange.getRequestURI().getPath());
            auth.set(exchange.getRequestHeaders()
                    .getFirst("Authorization"));

            byte[] payload = body.getBytes(StandardCharsets.UTF_8);
            try {
                if (contentType != null) {
                    exchange.getResponseHeaders()
                            .set("Content-Type", contentType);
                }
                if (retryAfter != null) {
                    exchange.getResponseHeaders()
                            .set("Retry-After", retryAfter);
                }
                exchange.sendResponseHeaders(status, payload.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(payload);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();
        baseUri = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort());
    }

    @AfterEach
    void stopServer() {
        if (server != null) server.stop(0);
    }

    private ProfileClient client() {
        HttpClient transport = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofMillis(500))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        return new ProfileClient(
                transport,
                baseUri,
                new ObjectMapper(),
                () -> "synthetic-test-token",
                Clock.fixed(
                        Instant.parse("2026-12-11T04:00:00Z"),
                        ZoneOffset.UTC),
                Duration.ofSeconds(2));
    }

    private ProfileClientException expect(
            ProfileClientException.Kind kind) {
        ProfileClientException error = assertThrows(
                ProfileClientException.class,
                () -> client().getProfile("p_042"));
        assertEquals(kind, error.kind());
        return error;
    }

    @Test
    void successMapsProfileAndSendsCorrectRequest()
            throws Exception {
        Profile p = client().getProfile("p_042");

        assertEquals("p_042", p.id());
        assertEquals("An", p.displayName());
        assertEquals(Boolean.TRUE, p.active());
        assertEquals("GET", method.get());
        assertEquals("/v1/profiles/p_042", path.get());
        assertEquals("Bearer synthetic-test-token", auth.get());
        assertEquals(1, requests.get());
    }

    @Test
    void notFoundMaps404() {
        status = 404;
        body = "{\"code\":\"PROFILE_NOT_FOUND\"}";
        var e = expect(ProfileClientException.Kind.NOT_FOUND);
        assertEquals(Integer.valueOf(404), e.httpStatus());
        assertEquals(1, requests.get());
    }

    @Test
    void unauthenticatedMaps401() {
        status = 401;
        assertEquals(Integer.valueOf(401),
                expect(ProfileClientException.Kind.UNAUTHENTICATED)
                        .httpStatus());
    }

    @Test
    void forbiddenMaps403() {
        status = 403;
        expect(ProfileClientException.Kind.FORBIDDEN);
    }

    @Test
    void rateLimitParsesRetryAfter() {
        status = 429;
        retryAfter = "3";
        var e = expect(ProfileClientException.Kind.RATE_LIMITED);

        assertEquals(Duration.ofSeconds(3),
                e.retryAfter().orElseThrow());
        assertEquals(1, requests.get()); // No auto retry.
    }

    @Test
    void httpDateRetryAfterUsesInjectedClock() {
        status = 503;
        retryAfter = "Fri, 11 Dec 2026 04:00:05 GMT";

        var e = expect(ProfileClientException.Kind.UPSTREAM_FAILURE);
        assertEquals(Duration.ofSeconds(5),
                e.retryAfter().orElseThrow());
    }

    @Test
    void invalidJsonDoesNotBecomeProfile() {
        body = "{\"id\":\"p_042\",";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void differentIdIsRejected() {
        body = "{\"id\":\"other\","
                + "\"displayName\":\"An\",\"active\":true}";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void missingActiveIsRejected() {
        body = "{\"id\":\"p_042\",\"displayName\":\"An\"}";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void htmlWithStatus200IsRejected() {
        contentType = "text/html";
        body = "<html>login</html>";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void bodyOver16KiBIsRejected() {
        body = "x".repeat(17 * 1024);
        expect(ProfileClientException.Kind.BODY_TOO_LARGE);
    }

    @Test
    void unsafeIdIsRejectedBeforeNetwork() {
        assertThrows(IllegalArgumentException.class,
                () -> client().getProfile("../admin"));
        assertEquals(0, requests.get());
    }

    @Test
    void errorMessageNeverEchoesResponseOrToken() {
        status = 500;
        body = "upstream-secret-sentinel";

        var e = expect(ProfileClientException.Kind.UPSTREAM_FAILURE);
        assertFalse(e.getMessage().contains("upstream-secret-sentinel"));
        assertFalse(e.getMessage().contains("synthetic-test-token"));
    }
}
~~~

### Reading Assertions Against Requirements

| Test | What it proves |
| --- | --- |
| 200 and GET | Correct JSON, method/path/header, and single request |
| 404 | `NOT_FOUND` not confused with `IOException` |
| 401/403 | Authentication distinct from authorization |
| 429 | Parses `Retry-After`, no automatic retry |
| 503 + HTTP-date | Clock injection enables deterministic testing |
| Invalid JSON | Status 200 does not guarantee valid payload |
| ID mismatch | Does not mistakenly accept another user's profile |
| Missing active | Required field is verified |
| HTML 200 | Wrong `Content-Type` is rejected |
| Body >16 KiB | Byte limit enforced before parser |
| ID `../admin` | Fails fast without touching the network |
| Error message | Never echoes tokens or error bodies |

**Test scope:** this fixture is HTTP/1.1 without TLS, without proxy, and without HTTP/2. Advanced network tests require dedicated fixtures; do not infer from 200/404 tests that timeouts, connection pooling, and TLS are verified.

## 20. Fault Tests: Slow Responses, Connection Errors, and Truncated Bodies

Contract tests do not replace network testing. For example, a real HTTP server can return 404 properly, yet TCP connect may still be refused, TLS handshake may fail, or the connection may close mid-JSON. These faults occur **before or after receiving an HTTP status**, so they need dedicated tests.

### Slow Headers: TCP Connected Without an HTTP Response

The fixture below uses `ServerSocket` to accept TCP and then stay silent for one second. The client has a 200 ms request timeout, so it must fail **before receiving a status**:

~~~java
// Illustrative test snippet; use the same package example.profile.
try (var listener = new java.net.ServerSocket(
        0, 1, java.net.InetAddress.getByName("127.0.0.1"))) {

    listener.setSoTimeout(3000);
    var worker = java.util.concurrent.Executors
            .newSingleThreadExecutor();

    try {
        var accepted = worker.submit(() -> {
            try (var peer = listener.accept()) {
                Thread.sleep(1000);
                // Do not send any HTTP status or headers.
            } catch (Exception ignored) {
                // Fixture teardown or caller timeout/cancel.
            }
        });

        URI uri = URI.create(
                "http://127.0.0.1:" + listener.getLocalPort());
        ProfileClient slowClient = new ProfileClient(
                HttpClient.newBuilder()
                        .version(HttpClient.Version.HTTP_1_1)
                        .connectTimeout(Duration.ofMillis(500))
                        .followRedirects(HttpClient.Redirect.NEVER)
                        .build(),
                uri, new ObjectMapper(),
                () -> "synthetic-test-token",
                Clock.systemUTC(), Duration.ofMillis(200));

        var error = assertThrows(
                ProfileClientException.class,
                () -> slowClient.getProfile("p_042"));

        assertEquals(ProfileClientException.Kind.REQUEST_TIMEOUT,
                error.kind());

        accepted.get(3, java.util.concurrent.TimeUnit.SECONDS);
    } finally {
        worker.shutdownNow();
    }
}
~~~

**This is not a connect timeout.** The TCP connection was accepted successfully, while response headers did not arrive in time. To test a true `CONNECT_TIMEOUT`, use controlled SYN drop via a supported network sandbox/proxy; do not use a "non-existent" public IP because firewalls/VPNs may return refused/unreachable.

### Connection Refused

Picking a loopback port with no active listener usually triggers `ConnectException`, though grabbing a dynamic port and closing the listener before calling has a small race (another process could bind the port). For cross-platform CI, assert the **transport failure category and absence of HTTP status**, avoiding assertions on the exact string "Connection refused".

### Truncated Body After HTTP 200

A raw TCP fixture should send a response like the following and then close the socket:

~~~text
HTTP/1.1 200 OK\r\n
Content-Type: application/json\r\n
Content-Length: 1000\r\n
Connection: close\r\n
\r\n
{"id":"p_042"
~~~

The application receives only a few bytes, even though headers declare 1000. The JDK parser may throw `IOException` when the stream ends prematurely, in which case the adapter maps `INCOMPLETE_BODY`; if the transport returns short bytes without throwing, the JSON parser must detect `INVALID_RESPONSE`. **Durable assertion:** no `Profile` is published from an incomplete body, and the `InputStream` is not leaked.

### "Enough Bytes" Body That Violates the Contract

A 200 response with matching `Content-Length` and valid JSON can still belong to a different profile ID:

~~~json
{"id":"p_999","displayName":"Other","active":true}
~~~

The test in section 19 protects against this by comparing `value.id()` against `requestedId`. For sensitive data, this integrity check matters more than merely inspecting the HTTP status.

### Invalid TLS Certificate

Use a local HTTPS server with an appropriate test certificate/SAN/CA. Include both a valid-trust case and an invalid-trust case; the latter must fail closed. Never use a trust-all TrustManager or disable hostname verification to turn a TLS failure into a pass. If the SSL exception is wrapped, it may map to `TRANSPORT_FAILURE`, but the cause chain must be preserved for operational diagnostics.

## 21. Comprehensive Test Matrix and CI Prioritization

| ID | Scenario | Expected |
| --- | --- | --- |
| C01 | `p_042` + 200 JSON | Correct `Profile` |
| C02 | ID `../admin`, `?` | Fail before network |
| C03 | Missing/blank token | `CONFIGURATION_FAILURE`, 0 requests |
| C04 | 400 | `BAD_REQUEST` |
| C05 | 401 | `UNAUTHENTICATED` |
| C06 | 403 | `FORBIDDEN` |
| C07 | 404 | `NOT_FOUND` |
| C08 | 429 + Retry-After seconds | `RATE_LIMITED` + Duration |
| C09 | 429 + HTTP-date | `RATE_LIMITED` + Clock-derived duration |
| C10 | 429 invalid Retry-After | `RATE_LIMITED`, `Optional.empty` |
| C11 | 500/503/504 | `UPSTREAM_FAILURE` + actual status |
| C12 | 204/302/307 | `UNEXPECTED_STATUS`; do not follow |
| C13 | 200 + HTML | `INVALID_RESPONSE` |
| C14 | 200 + malformed JSON | `INVALID_RESPONSE` |
| C15 | 200 + trailing JSON tokens | `INVALID_RESPONSE` |
| C16 | 200 + mismatched ID | `INVALID_RESPONSE` |
| C17 | 200 missing `active` | `INVALID_RESPONSE` |
| C18 | 200 + `active=false` | Success, not treated as not found |
| C19 | 200 + 17 KiB body | `BODY_TOO_LARGE` |
| C20 | 200 + truncated Content-Length | `INCOMPLETE_BODY` or `INVALID_RESPONSE` |
| C21 | Slow headers | `REQUEST_TIMEOUT` |
| C22 | DNS failure | `DNS_FAILURE`/`TRANSPORT_FAILURE` |
| C23 | TCP refused | `CONNECT_FAILURE`/`TRANSPORT_FAILURE` |
| C24 | Controlled TCP connect blackhole | `CONNECT_TIMEOUT` |
| C25 | Invalid TLS cert | `TLS_FAILURE`/`TRANSPORT_FAILURE`, fail closed |
| C26 | Caller interrupt | `InterruptedException` preserves semantics |
| C27 | 100 concurrent requests | No ID/token cross-talk |
| C28 | Cancel mid-body | No stream/connection leak |
| C29 | 503 then 200, no retry policy | Single attempt only, returns 503 failure |
| C30 | Proxy returns 407 | Proxy-classified, not treated as origin 401 |

**Tiering:** C01–C19 can run quickly on every PR; C20–C30 run in a controlled integration suite or CI with network fixtures. Never claim C24 passes using a slow-headers test: those two timeouts belong to different phases.

## 22. Design Exercise: Adding Retries Without Breaking the Contract

The initial version does not auto-retry. In the advanced part, create `ProfileReaderWithRetry` wrapping `ProfileClient`, with an illustrative policy:

- Only retry safe profile-reading GETs within a single overall operation.
- Max attempts 2 or 3 (per SLO); enforce a retry budget to avoid amplification.
- Retry connect/request timeouts, HTTP 502/503/504, or 429 per approved policy.
- Never retry 400/401/403/404, `INVALID_RESPONSE`, `BODY_TOO_LARGE`, `TLS_FAILURE`, or cancellation.
- If `Retry-After` exceeds the remaining deadline, stop; never sleep past the deadline.
- Use exponential backoff with jitter, without ignoring the server-requested wait time.
- Record attempt-level metrics and operation-level results separately.
- Ensure the previous response is closed before the next attempt.

~~~text
overall deadline
     |
     v
Attempt 1 -> HTTP 503 + Retry-After: 1
     |
     v
remaining deadline >= server wait + next attempt budget ?
     |
     +-- No --> fail with UPSTREAM_FAILURE
     |
     +-- Yes -> bounded wait -> Attempt 2
                                    |
                                    +--> 200/Profile -> success
                                    +--> fail -> stop/budget decision
~~~

### Example Stopping Condition

An operation has 800 ms remaining, while the server returns `Retry-After: 3`. Do not sleep for 3 seconds and retry. Return `RATE_LIMITED` so the caller can decide UX/queue/backoff outside the synchronous operation. **Do not place token refresh and 429 retries across adapter, gateway, and controller simultaneously**, causing one logical call to trigger uncontrolled requests.

## 23. Security Exercise: Authentication, Redirects, and SSRF

Verify these additional requirements:

1. `ProfileClient` rejects any origin supplied directly by an inbound HTTP caller.
2. Base origins containing userinfo, query, fragment, or an out-of-contract path prefix must be rejected.
3. Plaintext HTTP origins are allowed only on `127.0.0.1` as lab fixtures.
4. All redirects (301/302/307/308) must not be followed automatically.
5. The Authorization header carries a Bearer token with the right scope for the call.
6. Tokens with CR/LF, blank, or missing must fail before touching the network.
7. Logs/traces must not contain tokens, raw profile bodies, user IDs, or signed URLs.
8. Invalid TLS server certificates must fail closed.
9. If a proxy is needed, configure `ProxySelector`/`Authenticator` explicitly and do not confuse proxy 407 with origin 401.
10. If the application serves multiple users, the token supplier must fetch the token matching the caller/context; never share mutable token state across requests.

### Why Is Redirect NEVER Reasonable Here?

Profile-reading GET requests carry a Bearer token. Auto-redirecting to another host can risk credential forwarding or data exfiltration if uncontrolled. To make status mapping clear first, the initial version uses `NEVER`. If a partner requires internal redirects, introduce an explicit policy that follows only allowlisted destinations, never downgrades HTTPS → HTTP, and has contract tests.

## 24. Concurrency and Connection Reuse Exercise

A service may handle 100 concurrent profile lookups. Never create 100 `HttpClient` instances or share a single mutable token field. In tests:

1. Start a local fixture serving multiple profile IDs.
2. Create **one** `HttpClient` and **one** `ProfileClient`.
3. Run concurrent requests for different IDs using a bounded executor.
4. Have the server record paths and request count, never logging real Bearer tokens.
5. Assert every response `id` matches its requested ID, with no data mix-up.
6. Measure p95/p99 latency, errors, and in-flight operations.
7. Observe connection reuse via server/OS metrics where applicable.
8. If HTTP/2 is enabled, measure actual `response.version()` and active streams; do not assume from the builder.

### Concurrent Call Pattern with ExecutorService

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

var pool = Executors.newFixedThreadPool(8);
try {
    List<Callable<Profile>> jobs = new ArrayList<>();

    for (int n = 0; n < 32; n++) {
        final String id = "p_" + n;
        jobs.add(() -> client.getProfile(id));
    }

    List<Future<Profile>> futures = pool.invokeAll(jobs);
    for (int n = 0; n < futures.size(); n++) {
        Profile p = futures.get(n).get();
        assertEquals("p_" + n, p.id());
    }
} finally {
    pool.shutdownNow();
}
~~~

This snippet is a test skeleton assuming `client` is an initialized `ProfileClient` backed by a fixture returning the requested ID for every call. Do not run against partner production. In Java 17, the pool is shut down because the test owns it; in a real application, use a bounded executor/caller concurrency policy and do not create a pool per request.

## 25. Grading Rubric and Acceptance Criteria

| Criterion | Weight | Passing bar |
| --- | ---: | --- |
| Request contract | 15% | GET with exact URI/path/headers; valid Bearer token |
| HTTP status mapping | 20% | Correctly distinguishes 400/401/403/404/429/5xx/3xx |
| JSON validation | 15% | Correct parsing, detects ID mismatch/missing fields/invalid body |
| Transport error handling | 15% | Timeout/DNS/TLS/IO never turned into fake HTTP statuses |
| Resource & timeout | 10% | Reuses HttpClient, closes InputStream, bounded body |
| Security | 10% | Allowlisted origin, validated ID, no token/PII leaks, TLS fail-closed |
| Tests & reproducibility | 10% | JUnit local server, deterministic CI, mock cleanup |
| Observability & explanation | 5% | Safe categories, operation/URI template, tradeoff analysis |
| **Total** | **100%** | Complete across all criteria |

**Mandatory acceptance gates:** no credential leaks, never return a profile with a mismatched ID, never treat a truncated/invalid body as success, never auto-retry or auto-redirect outside policy, and never disable TLS verification. A high-scoring submission that violates any of these gates must be fixed before application integration.

### Failing Mistakes

- Returning `null` for any non-200 status.
- `catch (Exception)` and fabricating an empty Profile "so it doesn't crash".
- Writing full URLs, tokens, or JSON containing PII to logs.
- Using `BodyHandlers.ofString()` on unbounded bodies without policy.
- Failing to close `InputStream` on 404 or invalid JSON.
- Parsing HTTP 500 as `NOT_FOUND`.
- Blindly retrying 429 in a tight loop, ignoring `Retry-After`.
- Accepting `../../admin` or arbitrary user-supplied URLs.
- Using trust-all TLS to bypass certificate validation.
- Pointing tests at production URLs instead of loopback fixtures.

## 26. Self-Guided Lab Workflow in One Session

The exercise is broken into small turns so learners prove each step rather than copying all code and hoping it works.

### Turn 1: Read the Contract Before Writing Network Calls

Document the GET method, path template, request headers, 200 payload, and error statuses. Answer: if the upstream returns `404`, did the client lose network connectivity? If `200` is returned with a different ID than requested, may the data be used? If `Retry-After=30` while the caller only waits 2 seconds, what should happen?

**Deliverable:** request/response contract table and error mapping table, explaining why status, transport, and decode are three separate groups.

### Turn 2: Set Up Configuration and DTOs

Create `Profile.java`, `ProfileClientException.java`, and configure one shared `HttpClient` with timeouts and `Redirect.NEVER`. Ensure the project builds on Java 17 and Jackson 2.15+, with zero hardcoded production tokens.

**Deliverable:** resource ownership description and rationale for `Boolean active` to catch missing fields.

### Turn 3: Implement getProfile

Validate the ID before network, build the URI from a trusted origin, attach the Bearer token, issue GET, and read status and body. Guard `Content-Type`, JSON, size, and ID matching. Close `InputStream` even on errors.

**Deliverable:** profile-reading implementation and unit/integration tests for 200, 404, 429, and invalid JSON.

### Turn 4: Fault Injection

Simulate slow headers, TCP refused, and truncated bodies. Distinguish errors before receiving an HTTP status from errors after headers. Avoid falsely claiming that a server accepting a connection and staying silent is a connect timeout.

**Deliverable:** test report listing failure category, whether status was received, whether data was published, and cleanup evidence.

### Turn 5: Security Review

Use a sentinel token, `../admin` input, URLs with queries, and a fake 302 Location. Verify tokens are not logged, IDs cannot alter paths, and the client does not follow redirects outside policy.

**Deliverable:** threat checklist and at least three security assertions.

### Turn 6: Observability and Reporting

Record metric/log categories for 200, 404, 429, 503, `INVALID_RESPONSE`, and `NETWORK_FAILURE`. Set max concurrent calls and an overall deadline per synthetic SLO; do not enable real retries until policy and test budgets are in place.

**Deliverable:** summary answering "What checkpoint confirms success?" and "How do we detect regressions during migration/lab changes?"

### Suggested Commands for the Learner's Project

~~~bash
# Requires JDK 17+ and a Maven project configured with JUnit 5.
java -version
mvn test

# Optionally run just the exercise test class, depending on Maven Surefire:
mvn -Dtest=ProfileClientTest test
~~~

These commands are for learners in their lab project, **not** steps already executed to validate this document. If using Gradle, enable `useJUnitPlatform()` and run `./gradlew test` in the corresponding environment.

## 27. Knowledge Check Questions

1. Is `HttpClient` created once or per request? Why?
2. Is `HttpRequest` mutable after `build()`?
3. Why must the ID be validated before appending to the URI?
4. Why does an ID containing `/` or `?` cause bugs if concatenated raw?
5. Does `HttpClient.send()` throw automatically on HTTP 404?
6. Does an upstream HTTP 401 always mean the application's end user is not logged in?
7. In observable data, how does 404 differ from TCP refused?
8. Why is HTTP 200 alone insufficient to guarantee a valid Profile?
9. How are `Content-Type=text/html` and HTTP 200 handled?
10. Why must the response `id` be compared against the requested ID?
11. Why does the DTO use `Boolean active` instead of primitive `boolean`?
12. If the body is > 16 KiB, what should the client return?
13. Does the 16 KiB limit automatically prevent prolonged slow-drip responses?
14. Can `ofInputStream()` return before the body finishes reading?
15. Who owns the `InputStream` and when must it be closed?
16. How are `HttpConnectTimeoutException` and `HttpTimeoutException` related?
17. Can an invalid TLS certificate be fixed by disabling verification?
18. What formats can a `Retry-After` parser receive?
19. Can GET be auto-retried on every `RuntimeException`?
20. Why not retry 404?
21. Why avoid writing full URLs or Bearer tokens to logs?
22. Does a status-200 test prove proxy/TLS correctness?
23. How do you test that an invalid ID never sends a request?
24. Why can `curl` on a laptop behave differently from Java inside a Pod?
25. If HTTP/2 is requested, how do you verify the actual protocol used?
26. When a fixture returns 503 then 200, what should a client without retry policy do?
27. How should caller interruption be handled?
28. When is it acceptable to map `NOT_FOUND` to `Optional.empty`?
29. Why is an overall deadline needed beyond request timeout when streaming bodies?
30. Which conditions require rejecting a submission even if other unit tests pass?

**Suggested answers:** (1) One client reused to enable connection reuse. (2) No, requests are immutable after build. (3) Prevents path/query manipulation and invalid requests. (4) Slashes/queries alter URI structure. (5) No; status is in `HttpResponse`. (6) No, it could be a service token. (7) 404 has an HTTP status; refused does not. (8) Body/JSON/ID may be wrong or truncated. (9) `INVALID_RESPONSE`. (10) Protects profile data integrity. (11) Distinguishes `false` from `null` caused by omission. (12) `BODY_TOO_LARGE`. (13) No; size is not a deadline. (14) Yes. (15) Caller of the response stream; always close it. (16) `ConnectTimeout` is a subtype of `HttpTimeout`. (17) No; fix CA/SAN/SNI/mTLS. (18) Delta-seconds and HTTP-date. (19) No. (20) Usually indicates permanent absence per contract. (21) Security, privacy, and cardinality. (22) No; HTTP loopback fixtures do not test TLS/proxy. (23) Assert the server request counter equals 0. (24) Different network paths/proxies/truststores. (25) `HttpResponse.version()` and ALPN/server metrics. (26) Return `UPSTREAM_FAILURE` on the first attempt. (27) Preserve interrupt semantics and clean up. (28) When the domain contract allows it. (29) Streaming can continue after `send` returns headers. (30) Credential leak, wrong profile, invalid/truncated body treated as success, unauthorized retry/redirect, or disabled TLS.

## 28. Self-Assessment and Upgrade Path

### Basic Completion Level

Learners pass when:

- Java 17 code with JDK HttpClient compiles in a dependency-configured project.
- 200 test returns the expected Profile.
- 404 is received as a status and mapped to `NOT_FOUND`.
- 429 parses `Retry-After`; 503 maps to `UPSTREAM_FAILURE`.
- Invalid ID fails before touching the network.
- Invalid JSON, ID mismatch, and oversized body all fail.
- Tokens are not logged; response `InputStream` is closed.

### Operational Level

Add tests for timeouts, transport failures, TLS trust, slow-drip, cancellation, and concurrent calls. Measure error categories and overall duration. Prove no retries are emitted without policy, and when retries are added, the deadline is still respected.

### Production-Ready Level

Add an application-level deadline spanning body reads, bounded concurrency/bulkheads, optional bounded token refresh, Micrometer/OpenTelemetry instrumentation, environment-specific certificate/proxy policies, strict contract validation (type coercion/schema), canary/rollback, and an operational runbook. This requires integration tests on a real connector/runtime and testing under load; unit mocks alone are insufficient.

### Learner Report Template

~~~text
Exercise: Build a Profile-Reading Client and Error Mapper with JDK HttpClient

Environment:
  Java version:
  Jackson/JUnit version:
  HTTP fixture:
  Test runtime:
  TLS/proxy test scope:

HTTP contract:
  Base origin policy:
  GET URI template:
  Headers:
  Successful Profile fields:
  Status-to-error mapping:

Implementation:
  Client lifetime/ownership:
  Response body lifetime/limit:
  Connect/request/overall timeout:
  Retry policy:
  Logging/redaction policy:

Validation:
  Tests passed:
  HTTP status cases:
  Network fault cases:
  Invalid data cases:
  Security assertions:
  Resource cleanup:
  Known gaps and follow-up:

Conclusion:
  Ready for lab demonstration / needs changes:
~~~

## 29. Official References

- [Oracle JDK 17 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): builder, send, sendAsync, connectTimeout, redirect policy.
- [Oracle JDK 17 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): method, URI, headers, per-request timeout.
- [Oracle JDK 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofInputStream/ofString/ofFile.
- [Oracle JDK 17 — HttpResponse](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.html): statusCode, headers, body, version.
- [Oracle JDK 17 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): connect timeout classification.
- [Oracle JDK 17 — jdk.httpserver module](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/module-summary.html): local HTTP fixture.
- [Jackson — FasterXML jackson-databind](https://github.com/FasterXML/jackson-databind): ObjectMapper and Java record support.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): assertions, lifecycle, timeouts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, methods, and Retry-After.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, Content-Length, and incomplete bodies.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, framing, and flow control when scaling the client.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): blocking untrusted URLs/hosts.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): telemetry and consistent error categories.

**Remember:** A reliable profile-reading client does more than send GET and parse JSON. It must know **when an HTTP response exists**, map 404/401/429/5xx accurately, reject mismatched IDs or incomplete data, keep tokens and URIs safe, bound the body, manage timeouts/streams, and have Internet-independent tests. A `Profile` is returned only after the entire response is read and validated; every other failure must carry a clear category so the application layer can decide how to respond.
