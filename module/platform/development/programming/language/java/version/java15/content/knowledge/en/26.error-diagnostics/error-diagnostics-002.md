# Limiting Information in Program-Created Exceptions (Java 15+)

## 1. The Problem: Exceptions Are Diagnostic Tools, Not Public Responses

When creating and throwing an exception in Java, developers often want to know **what went wrong, where it happened, and how to fix it**. However, an exception can travel through handling layers, loggers, HTTP frameworks, message queues, or monitoring systems and become data visible to **untrusted users/parties**.

Information-security anti-example:

```java
// Anti-example, DO NOT use in production:
throw new IllegalArgumentException(
        "Could not authorize account=" + accountId
        + "; token=" + accessToken
        + "; databaseHost=" + internalHost);
```

Even if the exception is thrown only in an internal service, this string can leak if a caller invokes `ex.getMessage()`, returns `ex.toString()` over an API, prints the stack trace, or configures a logger that automatically includes the exception.

**Goals of this article in the "Error Diagnostics" section:**

- Restrict **what information is allowed inside an exception message** from the moment the error is created.
- Separate **client-facing messages** from **internal operational details**.
- Avoid leaking secrets in `message`, `cause`, `suppressed exceptions`, stack traces, or serialized objects.
- Still diagnose errors using **stable error codes, correlation/request IDs, access-controlled internal logs**, and observability tools.
- Handle errors without concealing dangerous behavior or turning security failures into successes.

These rules apply to `Exception`, `RuntimeException`, custom exceptions, and current `Throwable` mechanisms in Java 15+. This guide uses APIs **still supported in modern Java** rather than deprecated logging/exception mechanisms.

## 2. Why Can Information Inside an Exception Be Dangerous?

An exception contains more components than a single `message` string:

| Component | API | Risk if Exposed to Clients or Uncontrolled Logs |
| --- | --- | --- |
| **Detail message** | `Throwable.getMessage()` | Tokens, passwords, personal data, paths, SQL, raw requests |
| **Localized message** | `getLocalizedMessage()` | May return the same data as `getMessage()`; translation does not sanitize |
| **Exception type** | `getClass().getName()` / `toString()` | May expose classes/packages/frameworks and system structure |
| **Stack trace** | `getStackTrace()`, `printStackTrace()` | Exposes classes, methods, files, line numbers, execution paths |
| **Cause chain** | `getCause()` | Exposes messages/stacks of lower-layer errors, sometimes containing secrets |
| **Suppressed exceptions** | `getSuppressed()` | Exposes resource-closing errors or accompanying exceptions |
| **Custom exception fields** | Getters on custom exceptions | Exposes raw payloads, account IDs, credentials, queries, paths |
| **Automatic serialization** | Framework/serializer/observability agent | May capture the exception object and traverse message/cause/stack |

**Easy-to-miss point:** Changing the outer exception's message to `"Operation failed"` **does not erase** messages inside the underlying `cause` or suppressed exceptions. If a framework calls `logger.log(..., ex)` or directly serializes the exception, internal details can still appear.

Conversely, not all error information has to be secret: a **reviewed** message such as `"Quantity must be positive."` helps the user fix invalid input without exposing sensitive data.

## 3. Principle of Separating Three Information Layers

```text
  Failure in domain / adapter / database / remote service
                     |
                     v
          Internal exception (Throwable)
         code, safe message, optional cause
                     |
            Error boundary / mapper
            /                     \
           v                       v
    Public response            Internal telemetry
    - stable error code        - request ID
    - safe message             - error code / category
    - non-sensitive request ID - error type sufficient to investigate
    - appropriate HTTP status  - stack trace only if safe
    NO exception object        - access control / retention
```

The three layers serve different roles:

1. **Domain/application:** throws exceptions with the right type and semantics. Untrusted input data **must not** be concatenated into error messages automatically.
2. **Boundary/API adapter:** maps exceptions to a **dedicated response structure**; emits only allowlisted codes/messages and a server-controlled request ID.
3. **Operations/diagnostics:** records the minimum logs/traces/metrics needed for investigation, with access control and sensitive-data filtering.

Never use an exception directly as an HTTP response object. A `Throwable` is a diagnostic structure, not a public DTO.

### 3.1. Data to Avoid Putting in Errors

- Passwords, API keys, session cookies, `Authorization` headers, bearer tokens, private keys, seeds.
- Personal data: full emails/phone numbers, government IDs, addresses, health/financial information.
- Raw request bodies, raw JWTs, OAuth authorization codes, full query strings containing tokens.
- Database connection strings, internal hostnames, private file paths, bucket names, SQL statements containing parameters.
- Authorization state or information enabling **user enumeration**: e.g., returning different responses for existing vs. non-existing accounts when that distinction is sensitive.
- Other tenants' record contents or IDs that allow guessing unauthorized resources.
- Stack traces, internal class/package names, and dependency versions in public responses.

**Not all IDs have the same sensitivity:** a random server-generated request ID used solely for correlation can typically be returned publicly; account IDs, session tokens, or predictable trace metadata require dedicated policies.

## 4. Designing Custom Exceptions with Stable Error Codes

A practical approach is to **disallow arbitrary dynamic messages in throwing code**, and instead define an `enum` containing error codes and approved public messages:

```java
enum ErrorCode {
    INVALID_QUANTITY("Quantity must be positive."),
    DEPENDENCY_UNAVAILABLE("Service temporarily unavailable."),
    INTERNAL_ERROR("Request could not be completed.");

    final String publicMessage;

    ErrorCode(String publicMessage) {
        this.publicMessage = publicMessage;
    }
}
```

Benefits of this model:

- Error codes are **stable**, suitable for monitoring and client handling.
- Messages do not directly interpolate tokens, raw inputs, or implementation details.
- Users still receive actionable feedback when an input error is safe to disclose.
- Messages can be localized using **reviewed templates**, not by exposing `ex.getLocalizedMessage()` directly to clients.
- Changing an internal dependency does not require breaking the public error contract.

In the custom exception class:

```java
static final class AppException extends RuntimeException {
    private final ErrorCode code;

    AppException(ErrorCode code) {
        super(code.publicMessage);
        this.code = code;
    }

    AppException(ErrorCode code, Throwable cause) {
        super(code.publicMessage, cause);
        this.code = code;
    }

    ErrorCode code() {
        return code;
    }
}
```

These are **illustrative declarations to place inside a Java class**, not a standalone runnable file. The complete program appears in Section 7.

**Important note:** The constructor taking `cause` is safe only when **exception lifecycles and log/serialization paths are controlled**. Even when the outer message is a safe string, `cause` can still hold sensitive data. **Do not automatically treat every `Throwable` from a lower-level library as safe to store or log.**

### 4.1. Checked or Unchecked Exceptions?

Java distinguishes `Exception` (checked, excluding `RuntimeException` subclasses) and `RuntimeException` (unchecked). Choosing checked vs. unchecked depends on **API calling contracts and recoverability**, **not** whether an exception leaks information.

- A domain error that cannot be recovered at the call site can be represented by a `RuntimeException` carrying an error code.
- A condition callers must explicitly handle (e.g., a file read failure declared via `IOException`) can use a checked exception.
- Both checked and unchecked exceptions can leak information if messages, causes, or logs are uncontrolled.
- Never use `Error` for normal business error cases.

Do not turn every error into a generic `RuntimeException` and lose classification codes; likewise, do not create hundreds of custom exception classes when a domain enum/mapping suffices.

## 5. Enforcing Limits Right Where Exceptions Are Thrown

### 5.1. During Input Validation

**Wrong**:

```java
// Anti-example: raw input may contain PII, tokens, or control characters.
throw new IllegalArgumentException("Invalid user value: " + rawInput);
```

**Better**:

```java
// Method snippet; AppException and ErrorCode are already defined.
throw new AppException(ErrorCode.INVALID_QUANTITY);
```

The message `Quantity must be positive.` lets the user fix their data without echoing back the raw input. If a field name must be included, use an **allowlisted field identifier** (e.g., `"quantity"`), never an arbitrary client-supplied field name.

Even `Objects.requireNonNull(value, "Missing token=" + secret)` risks leakage if the message is logged. **Self-constructed messages must always be treated as data that can cross the current boundary.**

### 5.2. During Dependency Failures

**Wrong**:

```java
// Anti-example:
throw new RuntimeException(
        "DB error: " + sql + "; username=" + dbUser
        + "; password=" + dbPassword, cause);
```

**Better**:

```java
// Method snippet; define/control cause carefully:
throw new AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, cause);
```

The public message is chosen from a fixed set. Still, you must **evaluate the cause**: a driver exception may contain SQL, connection URLs, or bound parameters; if `cause` holds secrets, do not automatically log or serialize the entire exception tree. In some designs, you must **drop the raw cause** on exceptions crossing broad layers or boundaries; instead, emit a **safe diagnostic event** and construct a sanitized exception.

### 5.3. Unknown Errors

Never return publicly:

```text
java.lang.NullPointerException: Cannot invoke ...
at com.internal.billing.SecretCredentialProvider.java:137
```

Map unexpected failures to `INTERNAL_ERROR` and a safe message such as `Request could not be completed.`. In internal logs, record only approved fields for investigation; this does not mean swallowing every exception and letting the system continue the transaction.

### 5.4. Limiting Length and Dynamic Data

Error codes and fixed templates prevent overly long content, yet in practice you should still verify:

- **Message length:** do not place raw payloads or stack traces in a short display field.
- **Newlines/control characters:** if external data appears in logs, apply proper structured logging/escaping to prevent log forging/injection.
- **Encoding:** avoid turning unvalidated bytes directly into Unicode messages.
- **Data classification:** PII/secrets must be handled under data-protection policies, not merely truncated with `substring`.

**Truncating a message containing a secret to 200 characters does not make it safe.** A better approach is to **select only data permitted for disclosure from the outset**, rather than dumping everything and redacting a portion afterward.

## 6. Distinguishing `message`, `cause`, `suppressed`, and Stack Traces

### 6.1. Current `Throwable` Mechanisms

In the Java API, `Throwable` provides:

```java
String message = ex.getMessage();
String localized = ex.getLocalizedMessage();
Throwable cause = ex.getCause();
Throwable[] suppressed = ex.getSuppressed();
StackTraceElement[] frames = ex.getStackTrace();
```

The illustrative snippet assumes a variable `ex` of type `Throwable` exists. The components differ:

| What Is Retrieved? | What It Actually Is | Risk |
| --- | --- | --- |
| `getMessage()` | Message attached to the current throwable | May contain developer-interpolated data |
| `getLocalizedMessage()` | Localized description, usually identical to message by default | Not an information filter |
| `getCause()` | Underlying/root-cause exception | May contain secrets, paths, SQL |
| `getSuppressed()` | Exceptions retained when another takes precedence, e.g., during cleanup | May contain logs/credentials from resources |
| `getStackTrace()` | Frames containing class/method/file/line | Exposes code structure |
| `printStackTrace()` | Prints stack, causes, and suppressed exceptions | **Never use in HTTP responses** |
| `toString()` | Class name + localized message if present | Unsuitable for returning to clients |

Do not treat `getLocalizedMessage()` as a way to strip PII: Java provides no default mechanism guaranteeing that.

### 6.2. The Trap of Constructors Accepting Only `cause`

`Throwable(Throwable cause)` creates a default message based on `cause.toString()`. If the cause holds information you do not want exposed, **even without calling `cause.getMessage()` directly**, the outer wrapper exception's message can still leak content from the cause.

Anti-pattern example:

```java
// Wrong if underlyingException has a sensitive message:
throw new RuntimeException(underlyingException);
```

Define an **explicit safe message** when wrapping:

```java
// Must ensure this exception is not exposed to clients or uncontrolled loggers:
throw new RuntimeException("Internal operation failed", underlyingException);
```

The second form only makes the **outer** message safer; the original cause remains inside. When a root cause carries secrets, the best fix is **not putting secrets into the message where the error originates**. If a library is outside your control, design a diagnostic zone governed by policy and never serialize/log the raw tree indiscriminately.

### 6.3. Suppressed Exceptions and try-with-resources

With `try-with-resources`, exceptions thrown while closing a resource can be added to the primary exception's `getSuppressed()`. Thus, a tool printing the full stack trace can output both **the primary failure and cleanup failures**.

Do not disable suppressed exceptions or strip stack traces system-wide just to "reduce leakage." That can cripple incident investigation. **The solution is to control response boundaries and log access permissions**, while preventing secrets from entering messages in the first place.

### 6.4. Do Not Disable Stack Traces as a "Security Measure"

`Throwable` has a specialized constructor controlling suppression and writable stack traces in suitable subclasses. Choosing `writableStackTrace=false`, however, **does not make messages or causes safe** and can make debugging much harder.

Consider disabling stack traces only for a specialized exception class after performance measurements, and still obey public/private data rules. Disabling stack traces broadly is not recommended, nor is calling `printStackTrace()` to send output to users.

## 7. Complete Java 17+ Example: Returning Safe Messages While Still Identifying Errors

This example simulates an order-creation service:

- Valid request: no exception.
- Invalid quantity: throws `AppException` with a safe code/message.
- Dependency failure: wraps a cause containing a **fake sensitive test string**; *deliberately demonstrates that dangerous data can sit inside a cause*.
- Unexpected failure: falls into `INTERNAL_ERROR`.
- Response layer maps only to `PublicError`, **never** returning the `Throwable` object externally.
- Audit layer prints only **error type** and whether a cause exists, without printing messages, raw causes, or stack traces.

**Note:** `DUMMY_SECRET_NOT_REAL` is a **fake marker, not a real credential**; it appears only in this test program to prove the response does not leak it. **Do not construct and retain causes containing real secrets like this in production**, because auto-logging/APM agents may automatically capture the exception chain.

Create **`SafeExceptionDemo.java`**:

```java
public class SafeExceptionDemo {
    enum ErrorCode {
        INVALID_QUANTITY("Quantity must be positive."),
        DEPENDENCY_UNAVAILABLE("Service temporarily unavailable."),
        INTERNAL_ERROR("Request could not be completed.");

        final String publicMessage;

        ErrorCode(String publicMessage) {
            this.publicMessage = publicMessage;
        }
    }

    static final class AppException extends RuntimeException {
        private final ErrorCode code;

        AppException(ErrorCode code) {
            super(code.publicMessage);
            this.code = code;
        }

        AppException(ErrorCode code, Throwable cause) {
            super(code.publicMessage, cause);
            this.code = code;
        }

        ErrorCode code() {
            return code;
        }
    }

    record PublicError(String code, String message, String requestId) {}

    static PublicError toPublicError(RuntimeException failure, String requestId) {
        ErrorCode code = failure instanceof AppException app
                ? app.code() : ErrorCode.INTERNAL_ERROR;
        return new PublicError(code.name(), code.publicMessage, requestId);
    }

    static void createOrder(int quantity, boolean dependencyFails) {
        if (quantity <= 0) {
            throw new AppException(ErrorCode.INVALID_QUANTITY);
        }
        if (dependencyFails) {
            // Deliberately unsafe cause in this TEST ONLY.
            RuntimeException unsafeCause =
                    new IllegalStateException("credential=DUMMY_SECRET_NOT_REAL");
            throw new AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, unsafeCause);
        }
    }

    static void run(String scenario) {
        String requestId = "req-demo-001";
        try {
            switch (scenario) {
                case "valid" -> createOrder(2, false);
                case "invalid" -> createOrder(0, false);
                case "dependency" -> createOrder(2, true);
                case "unknown" -> throw new IllegalStateException(
                        "internal path=/srv/private; credential=DUMMY_SECRET_NOT_REAL");
                default -> throw new IllegalArgumentException("unknown scenario");
            }
            System.out.println(scenario + " client=OK");
        } catch (RuntimeException failure) {
            PublicError response = toPublicError(failure, requestId);
            String publicText = response.code() + " | " + response.message()
                    + " | " + response.requestId();
            if (publicText.contains("DUMMY_SECRET_NOT_REAL")
                    || publicText.contains("/srv/private")) {
                throw new AssertionError("Sensitive data leaked to client");
            }
            System.out.println(scenario + " client=" + publicText);
            // Demonstration of an internal-only audit with no raw messages:
            String causeType = failure.getCause() == null ? "none"
                    : failure.getCause().getClass().getSimpleName();
            System.out.println(scenario + " audit=type:"
                    + failure.getClass().getSimpleName() + ",cause:" + causeType);
        }
    }

    public static void main(String[] args) {
        run("valid");
        run("invalid");
        run("dependency");
        run("unknown");
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac --release 17 SafeExceptionDemo.java
java SafeExceptionDemo
```

**Exact stdout**, compiled for Java 17 and run on JDK 24:

```text
valid client=OK
invalid client=INVALID_QUANTITY | Quantity must be positive. | req-demo-001
invalid audit=type:AppException,cause:none
dependency client=DEPENDENCY_UNAVAILABLE | Service temporarily unavailable. | req-demo-001
dependency audit=type:AppException,cause:IllegalStateException
unknown client=INTERNAL_ERROR | Request could not be completed. | req-demo-001
unknown audit=type:IllegalStateException,cause:none
```

### 7.1. Exact Explanation

1. **`valid client=OK`:** the success path needs no exception.
2. **`invalid`:** only the public code `INVALID_QUANTITY` and approved message are returned; raw input is not printed.
3. **`dependency`:** the outer exception holds a cause, but the public response shows only `DEPENDENCY_UNAVAILABLE`. This does not prove the cause is safe to log; it proves only that **the boundary mapper does not leak the cause**.
4. **`unknown`:** the unexpected `IllegalStateException` is mapped to `INTERNAL_ERROR`, avoiding exposing the internal path/marker.
5. **`audit`:** the demonstration prints the exception type and cause type without printing messages or stack traces. In production, this must go to an internal logging system with appropriate access control, retention, and alerting, not into the HTTP response.
6. **Anti-leakage assertion:** if the public string contains the fake marker or `/srv/private`, the example throws `AssertionError` so the check fails.

**Output across different runs remains identical** because the program uses a fixed fake request ID and no random timestamps. In production, request/correlation IDs should be generated or normalized by trusted infrastructure rather than accepting arbitrary client-supplied strings verbatim.

### 7.2. What the Example Does Not Guarantee on Its Own

The example simulates only the mapping layer; it is **not an HTTP server**. It does not configure TLS, authorization, a structured logging framework, or sanitization across all libraries.

`System.out.println` is used to make the lesson easy to verify. **Do not treat stdout containing audit records as a secure channel** if it can be viewed by clients or shared consoles. In production, use a properly configured logger with access control and data classification.

In particular, the `dependency` and `unknown` branches **deliberately construct dangerous cause messages** to verify they do not leak into the response. Do not reuse the pattern of placing credentials in exceptions in real implementations; avoid putting secrets into messages at the source.

## 8. The Boundary Layer: Mapping Exceptions to Safe API Responses

In an HTTP API, instead of returning:

```json
{
  "exception": "java.sql.SQLException",
  "message": "password=...; sql=...; host=...",
  "stackTrace": ["com.internal.module.Service.java:123"]
}
```

return a purpose-built, stable DTO, for example:

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "message": "Service temporarily unavailable.",
  "requestId": "req-demo-001"
}
```

**The first JSON block is an anti-example**, not real data to log. The second contains a reviewed message and an example request ID.

If the system adopts **Problem Details for HTTP APIs**, the current standard is **RFC 9457** (`application/problem+json`), which replaced RFC 7807. You can represent it safely:

```json
{
  "type": "https://api.example.org/problems/service-unavailable",
  "title": "Service unavailable",
  "status": 503,
  "detail": "Request could not be completed at this time.",
  "instance": "/problems/req-demo-001"
}
```

This is a **protocol illustration**, not a live URI. Choose HTTP status, `type`, `detail`, and `instance` according to your API contract. **Do not put stack traces, SQL, secrets, or cause chains into Problem Details**: RFC 9457 is a client error description format, not a transport for debug data.

### 8.1. Mappings Must Be Consistent with HTTP Statuses and Permissions

| Failure Category | Public Error Code | Illustrative HTTP Status | Public Information |
| --- | --- | --- | --- |
| Invalid quantity | `INVALID_QUANTITY` | `400 Bad Request` or `422 Unprocessable Content` per contract | Allowlisted field name and public rule |
| Dependency temporarily failing | `DEPENDENCY_UNAVAILABLE` | `503 Service Unavailable` when appropriate | "Service temporarily unavailable." |
| Unclassified internal error | `INTERNAL_ERROR` | `500 Internal Server Error` | Generic message and request ID |
| Unauthorized to view resource | Auth-policy code | `403` or `404` per policy | Do not reveal resource existence if sensitive |
| Signature/token verification failed | Appropriate authn/authz code | Deny access | Do not bypass; do not reveal credentials |

The HTTP codes are illustrative only. Do not use `500` for every input error when the API contract can return helpful validation feedback; equally, do not provide information revealing account or resource existence that the client should not know.

### 8.2. Do Not Serialize Exception Objects

A framework may automatically serialize the getters of a returned object. **Never return `Throwable` or a custom exception directly** hoping the framework will hide `getMessage()`, `getCause()`, and `getStackTrace()`.

Use a DTO **containing only allowlisted fields**:

```java
record PublicError(String code, String message, String requestId) {}
```

This construct is a current Java record (Java 16+), compatible with the Java 17+ example. It holds no reference to `Throwable`, leaving no path to accidentally serialize the entire exception chain. Even so, ensure **the string values** come from trusted/reviewed sources.

## 9. Logging and Diagnostics Without Leaking Data

### 9.1. Separating User Information from Operational Information

Public responses should prioritize:

- A stable `errorCode` or `type`.
- A short message helping the user fix the error **if disclosure is permitted**.
- A random or server-normalized `requestId`/correlation ID.
- An HTTP status matching handling rules.

Internal logs can additionally include:

- Service/component, timestamp, environment, event ID.
- Error code/classification and controlled exception **type**.
- Operation name/phase (predefined static value).
- Dependency category, retry count, latency, correlation ID.
- Stack trace/cause chain **only when its contents have been reviewed and permitted**.

**Never log under any circumstances:** passwords, access tokens, session cookies, sensitive identification numbers, raw request bodies/headers, and untrusted raw exception messages.

### 9.2. Watch Out for Loggers That Automatically Print Throwables

Many logging frameworks provide overloads accepting `Throwable`; when passing an exception argument, they can log the stack trace and **the entire cause chain/suppressed exceptions**:

```java
// Anti-example if the exception has not been vetted:
logger.log(java.util.logging.Level.SEVERE, "Operation failed", exception);
```

This statement is a snippet assuming `logger` and `exception` exist. The overload itself is **not deprecated** and is very useful when causes are safe. The risk is that **it can print sensitive data placed into the exception by application or library code**.

Ways to reduce risk:

1. Avoid placing secrets into exceptions at their origin.
2. Use error codes and reviewed metadata for routine telemetry.
3. Log full stack traces only to channels with appropriate permissions/retention and after assessing data sources.
4. Configure tested redaction, but **do not rely solely on regex** to mask every possible secret.
5. Never use raw external input as a message template or structured-log key.
6. Rate-limit and bound log volume to prevent spam/DoS from clients sending many bad requests.

**Specifically:** if a low-level library creates an exception containing credentials, logging `ex.getClass().getSimpleName()` **omits the original message**, but do not assume every APM auto-capture mechanism ignores the message/cause. Review the entire logging/tracing pipeline configuration.

## 10. Correlation Identifiers and Safe Data

Using a request/correlation ID lets users report errors without sending stack traces:

```text
Client: Request failed. Reference: req-demo-001.
Support: Search internal events with the same requestId and errorCode.
```

Practical rules:

- IDs should be hard to guess if used to look up sensitive data; enforce authorization when allowing incident lookups.
- Never reuse a **session token** as a request ID.
- If accepting `X-Request-ID` from clients, validate length limits, allowed characters, provenance, and replacement/normalization policy.
- Never treat a request ID as proof the user is authorized to view all logs for that trace.
- Use a consistent format without embedding personal data or secrets in the ID.
- A correlation ID is a **support pointer**, not a security layer replacing authentication or authorization.

In the example, a fixed ID serves only to produce reproducible stdout. In real services, trusted middleware or tracing components typically manage this value.

## 11. Do Not Turn Errors into Bypasses or Wrong Outcomes

Limiting information does not mean **swallowing all exceptions**:

```java
// WRONG: Never apply in handling requests requiring mandatory verification.
try {
    verifySignature();
} catch (RuntimeException ex) {
    return true; // Failure is turned into permission.
}
```

The snippet above is only an anti-example inside a hypothetical method. When signature verification fails, you must **deny** or report an error per contract; never return success just to avoid leaking exception details.

Similarly:

- Never return `200 OK` when an operation failed.
- Never persist data or commit a transaction after an error that forbids proceeding.
- Never retry infinitely on an error with non-idempotent side effects.
- Never use `catch (Throwable)` to swallow JVM errors such as `OutOfMemoryError` or `StackOverflowError`. Severe errors require dedicated recovery/monitoring strategies.
- Never catch overly broadly and erase the reason needed for investigation; still record safe metadata on internal channels.
- When using `try-with-resources`, ensure resources are still cleaned up properly even when the public response is minimal.

**Information security and system correctness go hand in hand**: a terse response cannot compensate for broken verification or continuing execution when state is no longer trustworthy.

## 12. Automated Testing for Leakage Points

A solid test suite should verify **responses**, **logs/telemetry**, and **framework configuration**.

| Test Case | Input / Setup | PASS Condition |
| --- | --- | --- |
| Invalid input | `quantity <= 0` | Returns `INVALID_QUANTITY`, does not echo raw request |
| Dependency failure | Adapter failure with internal cause | Returns safe code/message, does not leak cause |
| Unknown runtime exception | `IllegalStateException` | Maps to `INTERNAL_ERROR` with appropriate status |
| Cause with fake marker | `DUMMY_SECRET_NOT_REAL` | Marker does not appear in JSON/HTML response |
| Suppressed with fake marker | Resource cleanup exception | Does not appear in responses or public logs |
| Stack trace | Error thrown through internal classes | No class/method/file/line in client payload |
| SQL/connection details | Simulated driver exception | Does not leak URL/password/query params |
| PII | Raw user fields | Does not leak email/phone/unauthorized account details |
| Error mapping | Unknown error code | Safe fallback, does not pass `getMessage()` to client |
| Request ID | Long header, newline characters | ID normalized/regenerated; no log injection |
| User enumeration | Existing vs. non-existing account | Behavior/response does not leak sensitive state |
| Auth failure | Verification failure or exception | Rejects, does not bypass |
| Serialization | Framework serializes Error DTO | No `cause`, `stackTrace`, or `suppressed` fields |
| Production diagnostics | Tracing/APM enabled | Does not auto-capture raw exceptions holding sensitive data |

**Do not assert only that a custom exception's `getMessage()` is safe.** Test the actual HTTP responses and logging/tracing pipeline, because a serializer can inadvertently traverse `cause` or the stack trace even when the error mapper is written properly.

### 12.1. Security Assertion Example

In the Section 7 program:

```java
if (publicText.contains("DUMMY_SECRET_NOT_REAL")
        || publicText.contains("/srv/private")) {
    throw new AssertionError("Sensitive data leaked to client");
}
```

This is a basic check, not a complete redaction system. In real automated tests, add sensitive patterns and inspect headers, JSON fields, HTML error pages, tracing spans, and log appenders. When integrating a framework, test the **default error handler** under production-like configuration, not just a pure Java `toPublicError()` helper.

### 12.2. Test Design Principles

- Use **fake secret markers** for testing, never real credentials.
- Assert exact error codes and statuses, not just "response contains no stack trace."
- Assert all public fields come from an allowlist, not from `Throwable.toString()`.
- Test multiple levels of nested causes and suppressed exceptions.
- Test inputs with newlines, Unicode, and very long strings to catch log injection.
- Test both unauthenticated clients and clients with varying permissions.
- Test scenarios where a framework's debug mode might be misconfigured in production-equivalent checks.
- Never mix safe audit events and raw debug logs into a channel readable by clients.

## 13. The Line Between "Too Little" and "Too Much" Information

An error with **too little information** harms usability: returning `"Something went wrong"` for every normal input problem gives users no way to fix their request. Conversely, **too much information** such as raw SQL, stack traces, or credentials creates risk.

How to balance:

| Error Type | Safe Public Message | Should Not Be Public |
| --- | --- | --- |
| Validation | Allowlisted field name + validity rule | Entire raw sensitive user input |
| Missing resource | Description aligned with authorization policy | Confirmation that another tenant's data exists |
| Duplicate request | Approved error code/retry guidance | Transaction contents or unauthorized internal IDs |
| Database failure | `"Service temporarily unavailable."` | SQL, DB username/password, hostname, schema |
| Unexpected exception | `"Request could not be completed."` | Class name, stack trace, line number, path |
| Rate limit | Permitted retry state/condition | Anti-abuse algorithm internals meant to stay private |
| Authentication failure | Uniform message per policy | Specific invalid account/token/key details |

For expected input errors, **helpful details** can be given if that information is permitted for disclosure. For example, `"quantity must be between 1 and 10"` is a static validation rule. By contrast, `"user john@example.net is blocked in tenant X"` may inadvertently disclose unnecessary information.

### 13.1. Internationalizing Messages

If the application is multilingual, use a stable **error code or message key** to look up reviewed translations. Do not treat `getLocalizedMessage()` on an exception from a database/provider as a string "sanitized for public display." Translation must never turn an internal string into client-facing output.

## 14. Common Mistakes

1. **Concatenating raw input into `new IllegalArgumentException(...)`:** can leak tokens/PII through logs and responses.
2. **Changing only the outer exception message while keeping the raw cause and logging everything:** `cause` can still leak secrets.
3. **Using `new RuntimeException(cause)` and exposing `getMessage()`:** the message can be built from `cause.toString()`.
4. **Returning `ex.toString()` to the client:** leaks the class name and message.
5. **Returning `printStackTrace()`/stackTrace in HTML/JSON:** exposes implementation details.
6. **Directly serializing custom exceptions:** serializers may traverse `cause`, `suppressed`, and `stackTrace`.
7. **Treating `getLocalizedMessage()` as a secret filter:** it has no sanitization contract.
8. **Truncating a sensitive error string and assuming it is safe:** the prefix can still hold secrets.
9. **Logging every exception object at INFO/WARN for untrusted requests:** creates a sensitive-data store and wastes resources.
10. **Using regex redaction without tests:** misses token variants, encodings, or nested structures.
11. **Setting request ID from unvalidated raw input:** invites log injection or data leakage.
12. **Displaying default framework error pages in production:** can expose stacks and framework versions.
13. **Using distinct messages that reveal user/resource existence:** enumeration risk.
14. **Swallowing exceptions and returning success:** breaks correctness and can bypass security.
15. **Disabling stack traces system-wide to prevent leaks:** degrades diagnostics without fixing the cause.
16. **Sending all errors to external APM without data-policy review:** may ship secrets to third-party systems.
17. **Ignoring suppressed exceptions:** cleanup paths can leak information.
18. **Catching `Throwable` indiscriminately:** can hide severe JVM failures.
19. **Returning HTTP 200 for real errors:** clients can misinterpret the outcome.
20. **Lacking correlation IDs:** forces users to send raw stacks/logs for support, increasing leakage risk.

## 15. Pre-Deployment Checklist

- [ ] Do custom exceptions use **error codes** and reviewed messages without interpolating tokens/PII/raw payloads?
- [ ] Are exception constructors taking `cause` used only when the **cause chain has a controlled policy**?
- [ ] Is `new RuntimeException(cause)` never exposed as a public response?
- [ ] Does the response mapper build only an **allowlisted DTO**, without serializing `Throwable`?
- [ ] Are unexpected errors mapped to a generic message with an appropriate status?
- [ ] Do validation errors give just enough guidance to fix input without echoing sensitive data?
- [ ] Are `getMessage()`, `getLocalizedMessage()`, `toString()`, `getCause()`, `getSuppressed()`, and stack traces classified properly?
- [ ] Do logs/tracing/APM avoid automatically capturing sensitive data or routing it to unauthorized channels?
- [ ] Are request/correlation IDs free of tokens/PII and validated/normalized if supplied by clients?
- [ ] Do authentication/authorization error branches **fail closed**?
- [ ] Are resource cleanup and transaction state still correct when exceptions occur?
- [ ] Have responses, headers, logs, error pages, and serialization been tested under production configuration?
- [ ] Have nested causes, suppressed exceptions, SQL messages, user enumeration, and Unicode/control characters been tested?
- [ ] Are log levels, access permissions, retention, and alerts operated per policy?
- [ ] Is disabling stack traces or merely masking messages never treated as a substitute for controlling data at the source?

**Conclusion:** Limiting information in program-created exceptions begins **at the throw site**: use stable error codes, fixed/reviewed public messages, and never embed raw input or secrets in messages. At API boundaries, **convert `Throwable` into an allowlisted DTO** without returning causes or stacks; in operations, retain just enough diagnostic information under strict access control. Remember that **a safe outer message does not automatically make causes, suppressed exceptions, or logging safe**. This is the proper, still-applicable approach to exception handling in modern Java.

## 16. Official Documentation and Current Standards

- [Oracle Java SE 26 — Throwable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html): `getMessage()`, `getCause()`, `getSuppressed()`, `getStackTrace()`, `printStackTrace()`, constructors, and exception chaining.
- [Oracle Java SE 26 — RuntimeException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/RuntimeException.html): unchecked exceptions and constructors.
- [Oracle Java SE 26 — try-with-resources / AutoCloseable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): resource management and suppressed exceptions during cleanup.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): omitting stack traces and backend details from error responses.
- [OWASP Developer Guide — Handle Errors and Exceptions](https://devguide.owasp.org/en/04-design/02-web-app-checklist/10-handle-errors-exceptions/): centralized handling, non-leaky responses, safe auditing, deny by default.
- [MITRE CWE-209 — Generation of Error Message Containing Sensitive Information](https://cwe.mitre.org/data/definitions/209.html): description of information exposure in error messages and mitigations.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): current `application/problem+json` format replacing RFC 7807; the `detail` field is for clients, not for debugging internals.

This lesson uses only currently applicable exception mechanisms and error-handling standards, avoiding legacy or insecure logging/exception patterns.