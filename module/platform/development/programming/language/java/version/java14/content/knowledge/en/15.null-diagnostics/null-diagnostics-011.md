# Controlling Internal Information When Null Diagnostic Errors Leave the Application

## 1. Context: Helpful NullPointerExceptions Are Useful, Yet Have a Security Boundary

When Java encounters an operation using `null` such as calling a method, reading an instance field, or accessing an array element, the JVM can throw a `NullPointerException` (NPE). Starting with **Java 14, JEP 358 — Helpful NullPointerExceptions**, the message of a JVM-generated NPE can specifically describe **which operation failed** and **which expression led to the null reference**, instead of just a generic `java.lang.NullPointerException` line.

For example, a bytecode/JDK-dependent message might look like:

```text
Cannot read field "email" because "order.customer" is null
```

This message is **useful in a controlled diagnostic environment**. However, if an application sends `exception.getMessage()`, `exception.toString()`, or a stack trace directly in an HTTP response, error screen, webhook, or user-facing notification, external parties can see field names, types, methods, packages, access structures, and even private details from other exceptions.

**Security objective:** keep diagnostic information in **internal channels with proper access control and protection policies**, while users and API clients receive only **stable error codes, appropriate status codes, approved messages, and non-sensitive reference IDs**. Do not turn debug messages into an API contract.

**Special Note on current applicability:** JEP 358 was introduced in Java 14 and **is still used in modern Java**. Since **JDK 15**, the `ShowCodeDetailsInExceptionMessages` option has been enabled by default on HotSpot; therefore when running Java 17+, assume VM-generated NPEs **may include details**. This lesson uses **Java 17+** syntax and libraries, without introducing preview features or deprecated APIs.

After this lesson, you will:

1. Understand why Helpful NPEs can expose internal information across application boundaries.
2. Distinguish `getMessage()`, `toString()`, and stack traces, along with the limitations of the related JVM flag.
3. Build an **error boundary** to map exceptions into safe public responses.
4. Use error codes, HTTP status codes, and correlation/reference IDs without leaking implementation details.
5. Keep internal logs useful while avoiding storing passwords, tokens, PII, or sensitive request bodies.
6. Verify behavior with compilable/runnable Java 17+ examples and tests against information disclosure.

## 2. What Does an Exception Reveal?

### 2.1. `Throwable.getMessage()`

`exception.getMessage()` is the exception's description string. For JVM-generated NPEs with Helpful NPE enabled, it **can** carry bytecode-analyzed info about the path to `null`. For explicitly constructed exceptions such as `new NullPointerException("missing config.key")`, the code-supplied string can contain **whatever data the author placed in it**, including sensitive content.

Examples of metadata that can be exposed:

- Field names: `customer`, `credentials`, `profile`, `email`, `tokenProvider`.
- Method or type names, such as DTO, mapper, service, or helper names.
- Access chain shape: which part is currently null in the object graph.
- Information from other exceptions such as file paths, SQL queries, internal endpoints, or input data when code/libraries embed them into messages.

**Do not claim that Helpful NPE automatically prints password values or entire objects.** JEP 358 primarily describes **operations and access paths**; the exact level of detail depends on bytecode, JVM, debug metadata, and failure conditions. Nevertheless, *internal names* themselves can already help someone probing the system; and copying **other exception types** verbatim carries an even higher risk of direct data exposure.

### 2.2. `exception.toString()`

Per `Throwable`'s behavior, `toString()` normally includes **the exception class name** and `getMessage()` if non-null. Hence:

```java
String message = exception.toString();
```

is **no safer** than sending `getMessage()` externally. It also adds the error type name such as `java.lang.NullPointerException` or an internal exception class. The snippet above is a **code fragment**; `exception` is a `Throwable` variable inside a method.

### 2.3. Stack Traces

A stack trace can contain package/class/method names, source filenames, line numbers, and cause chains. It is very useful to operators when stored in a secure channel, but **must never be sent verbatim to clients lacking diagnostic authorization**.

Avoid returning:

```java
// WRONG at a public API boundary (illustrative code).
return exception.getMessage();
```

or:

```java
// WRONG: printing stack traces directly into the HTTP response body.
exception.printStackTrace(responseWriter);
```

These two snippets illustrate anti-patterns, **not standalone programs**; `responseWriter` represents the response writer. Do not merely hide stack traces in frontend UI: clients can still read raw responses via the browser network tab or by calling the API directly.

### 2.4. Exceptions Across Multiple Channels

Internal details can leak through more places than an HTML page:

| Channel | Exposure Example | Mitigation |
| --- | --- | --- |
| HTTP REST/GraphQL | `message`, `debug`, `stackTrace`, `extensions.exception` | Centralized handler with an allowlist schema and info filtering |
| HTML error page | 500 page showing stack trace and server name | Safe error page; disable public debug details |
| WebSocket/SSE | Error event carrying `cause.toString()` | Approved public error code; do not send stack traces |
| Webhook/queue response | Payload rethrowing cause from service | Separate public payloads from worker diagnostics |
| Mobile apps | SDK receives raw exceptions from backend | Stable error contract; do not forward internal content |
| Automated email/tickets | Raw error/PII inside outbound notifications | Reviewed templates and access controls |
| Logs/telemetry/analytics | `Authorization` headers, cookies, stacks, PII | Data minimization, access control, masking, retention |
| Proxy/API gateway | Raw upstream body forwarded directly | Configure edge tier and test real error paths |

The security boundary is **every place information crosses from a higher-trust zone to a lower-trust zone**. Never assume that because an internal service is trusted, forwarding full causes to another service or third party is also safe.

## 3. Why Does Java 14+ Require Special Attention to Helpful NPEs?

JEP 358 improves diagnostics for VM-generated NPEs by analyzing bytecode at the failure site, yet **does not alter security principles**: exceptions are internal diagnostic data, not public JSON.

### 3.1. JVM Flag Controlling VM-Generated Details

HotSpot JVM options:

```bash
# Enable VM-generated NPE descriptions:
java -XX:+ShowCodeDetailsInExceptionMessages -cp out HelpfulNpeDemo

# Disable VM-generated NPE descriptions:
java -XX:-ShowCodeDetailsInExceptionMessages -cp out HelpfulNpeDemo
```

Per Oracle JDK 15 release notes, `ShowCodeDetailsInExceptionMessages` has been enabled by default since JDK 15. On modern JDKs, **do not assume `getMessage()` of a VM-thrown NPE is null**.

**Protective limits of this flag:**

- It controls **VM-generated Helpful NPE messages**, not HTTP authorization.
- It does not strip stack traces, class names, or source lines from exception output methods.
- It **does not remove** messages constructed explicitly via `new NullPointerException("...")` or messages from other exceptions.
- Runtimes may differ in implementation, message generation timing, and debug metadata levels; test on your actual JDK.
- Even with the flag off, the application **must still never** return raw exceptions or stack traces externally.

Proper usage: treat disabling JVM details (if operational policy requires it) as **defense in depth**, not a substitute for **error-boundary** controls.

### 3.2. Do Not Base Logic on Exact Helpful NPE Text

Messages are JVM/bytecode-dependent diagnostic details. Avoid code like:

```java
// WRONG: classifying errors by parsing internal error text.
if (ex.getMessage().contains("order.customer")) {
    return "INVALID_CUSTOMER";
}
```

Not only is there a risk of `getMessage() == null`, but code also couples to field names and VM-generated phrasing that can change during refactoring. Classify errors using **explicitly designed exception types or domain error codes**. An unexpected NPE in backend code should normally be recorded as a **server error**, not automatically turned into a client input error.

### 3.3. NPEs May Stem from Code Bugs or Data, Yet Always Need a Boundary

If `customer` is null because of a mapper/service bug, returning the name `customer` externally does not help the client fix their input. If the client genuinely omitted a required field, **validate at entry** and return an actionable public message, such as `"Field 'email' is required."` (naming only fields **that belong to the public contract**).

Never let an NPE accidentally dictate HTTP status codes or response bodies. Intentional validation errors differ from unexpected programming errors.

## 4. Cleanly Separating Three Layers of Information

A resilient error-response design separates:

1. **Public error contract:** HTTP status, `code`, approved message, reference ID. Contents never depend on `Throwable.getMessage()` or stack traces.
2. **Internal diagnostic event:** server-generated/verified request/correlation ID, incident category code, component/service, timestamp, severity, minimized diagnostic info. If stack traces are kept, store them in an **access-restricted** system per policy.
3. **Private operational context:** request metadata, relevant records, traces, logs—only data necessary for investigation and permitted to collect. Never automatically write bodies, tokens, or credentials into every exception log.

A typical flow:

```text
HTTP request / user action
        |
        v
Parse & validate public contract
        |
        v
Business/service operations
        |
        +-- expected domain error ------> sanitized 4xx response
        |
        +-- unexpected NPE / failure ---> secure internal event
                                           |
                                           v
                                  sanitized 5xx response
                                           |
                                           v
                             public code + safe reference
```

**Key characteristic:** *translating exceptions into public responses* happens right at the boundary. Never embed `Throwable` objects inside public payloads, and never concatenate `message` with `ex.toString()` hoping the frontend will hide it.

## 5. Classifying Errors and Choosing Exact HTTP Status Codes

| Scenario | Usually Appropriate Status | Public Info Safe to Return | Avoid |
| --- | ---: | --- | --- |
| Malformed input or missing public field | 400 Bad Request (sometimes 422 per contract) | `INVALID_INPUT` + valid field name | Raw parser exceptions containing sensitive input |
| Unauthenticated | 401 Unauthorized | `AUTHENTICATION_REQUIRED` | Revealing whether a username exists |
| Authenticated but unauthorized | 403 Forbidden | `FORBIDDEN` | Exposing internal policy/role structures |
| Resource not found | 404 Not Found | `NOT_FOUND` | Confirming restricted resource existence (consider 404 instead of 403 when appropriate) |
| State/version conflict | 409 Conflict | `CONFLICT` + safe remediation hint | Internal SQL rows or version internals |
| Rate limited | 429 Too Many Requests | `RATE_LIMITED`, `Retry-After` when appropriate | Internal anti-abuse strategy details |
| Unexpected NPE inside server | **500 Internal Server Error** | `INTERNAL_ERROR`, generic message, reference ID | `getMessage()`, stack, field/class names |
| External dependency unavailable | 502/503/504 depending on gateway and error nature | `SERVICE_UNAVAILABLE`, reasonable retry guidance | Host addresses, credentials, or internal responses |

The final status must follow **HTTP semantics and the API contract**. Do not arbitrarily map every `IllegalArgumentException` to 400: internal libraries can throw it due to bugs as well. In the Java example below, the code returns 400 only for **`InvalidRequestException` explicitly thrown by the validation layer**.

**Security reminder:** 4xx responses may carry more detail than 5xx **only within the approved public contract**. Never use 403, 404, or login error details to enable enumeration of accounts/resources or authorization rules.

## 6. Public Response Pattern: RFC 9457 Problem Details

**RFC 9457** is the current standard for *Problem Details for HTTP APIs* (obsoleting RFC 7807). It defines the `application/problem+json` media type and standard members like `type`, `title`, `status`, `detail`, and `instance`. Extension fields may be added when needed.

**Illustrative** HTTP response for an internal NPE:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unexpected server error.",
  "requestId": "req-001"
}
```

In this example:

- `status=500` and the actual HTTP status code must be consistent.
- `detail` is strictly an approved message; **never** taken from `exception.getMessage()`.
- `requestId` is an API-defined extension field pointing to a **server-generated/controlled** trace identifier.
- `type="about:blank"` is a generic problem type; for custom problem types, use designed, public, security-reviewed URIs.
- `requestId` in this article is a fixed string for reproducible example output; production systems should generate sufficiently unique IDs with bounded length/format and no secrets.
- `Cache-Control: no-store` is a useful policy consideration when responses involve sensitive contexts or product requirements; not every RFC 9457 problem response includes this header by default.

**Do not** put `stackTrace`, `exceptionClass`, `sql`, `filePath`, `cause`, or full request bodies in extension fields. RFC 9457 **is not a debugging tool**. Proper standard usage clarifies API errors for clients without exposing implementation internals.

Example **never to return**:

```json
{
  "status": 500,
  "error": "NullPointerException",
  "detail": "Cannot read field \"email\" because \"order.customer\" is null",
  "stackTrace": "com.example.internal.OrderService.load(OrderService.java:84)",
  "requestBody": {"password": "***"}
}
```

Even though password is masked with `***` in the example, allowing the entire `requestBody` out is still unsound: other fields can contain private data. Prefer an **allowlist schema** containing only approved public fields.

## 7. Complete Java 17+: Handling NPEs at the Application Boundary

The example below **uses no frameworks outside the JDK**. It simulates an API boundary: `Runnable` represents a service operation, `ApiResult` represents the data an HTTP handler returns, and `InternalEvent` represents **internal** diagnostic metadata. This is **not a real HTTP server**; its purpose is proving how information is separated before a serializer/controller receives the result.

**File `SafeErrorBoundaryDemo.java`:**

```java
import java.util.ArrayList;
import java.util.List;

public class SafeErrorBoundaryDemo {
    record ApiResult(int status, String code, String message, String reference) {}
    record InternalEvent(String reference, String category) {}

    static final class InvalidRequestException extends RuntimeException {}

    record Customer(String email) {}
    record Order(Customer customer) {}

    static void unstableService() {
        Order order = new Order(null);
        // This NPE is JVM-generated. Detailed messages may contain
        // accessor names customer() or email() depending on bytecode/JDK.
        System.out.println(order.customer().email());
    }

    static ApiResult atBoundary(String reference, Runnable action,
                                List<InternalEvent> internalEvents) {
        try {
            action.run();
            return new ApiResult(200, "OK", "Completed.", reference);
        } catch (InvalidRequestException ex) {
            return new ApiResult(400, "INVALID_INPUT",
                    "Input is invalid.", reference);
        } catch (Exception ex) {
            // Store minimal metadata in this example.
            // Never use ex.getMessage() as the response.
            internalEvents.add(new InternalEvent(
                    reference, ex.getClass().getSimpleName()));
            return new ApiResult(500, "INTERNAL_ERROR",
                    "Unexpected server error.", reference);
        }
    }

    public static void main(String[] args) {
        List<InternalEvent> internalEvents = new ArrayList<>();
        ApiResult result = atBoundary(
                "req-001",
                SafeErrorBoundaryDemo::unstableService,
                internalEvents);

        System.out.println("status=" + result.status());
        System.out.println("code=" + result.code());
        System.out.println("message=" + result.message());
        System.out.println("reference=" + result.reference());
        System.out.println("messageHasInternalFields=" +
                (result.message().contains("customer")
                || result.message().contains("email")));
        System.out.println("internalEvent=" +
                internalEvents.get(0).category());

        ApiResult validation = atBoundary(
                "req-002",
                () -> { throw new InvalidRequestException(); },
                internalEvents);
        System.out.println("validationStatus=" + validation.status());
        System.out.println("validationCode=" + validation.code());
    }
}
```

Compile/run on Java 17+:

```bash
javac --release 17 -encoding UTF-8 SafeErrorBoundaryDemo.java
java SafeErrorBoundaryDemo
```

**Verified exact stdout:**

```text
status=500
code=INTERNAL_ERROR
message=Unexpected server error.
reference=req-001
messageHasInternalFields=false
internalEvent=NullPointerException
validationStatus=400
validationCode=INVALID_INPUT
```

### 7.1. Analyzing the Protection Mechanism

1. `unstableService()` creates an `Order` with `customer == null`, so calling `order.customer().email()` throws an NPE. The JVM may attach a **Helpful NPE message** containing the access path.
2. `atBoundary(...)` catches only the designed validation error type (`InvalidRequestException`) to return 400. Unexpected NPEs enter `catch (Exception ex)` and map to **500**.
3. The public `ApiResult` containing `status`, `code`, `message`, and `reference` is **controlled** data. No code reads `ex.getMessage()` or `ex.getStackTrace()` into the response.
4. `InternalEvent` holds minimal metadata `reference` and `category`. Printing `internalEvent` in the demo is only for learner verification; in real systems, such metadata should go to a **controlled internal observability channel**, never a public response.
5. `req-001` is statically supplied in the demo for reproducible stdout. Production systems must generate IDs **server-side** or use controlled system IDs, never trusting arbitrary client-supplied strings.
6. In real applications, the HTTP framework/controller/exception handler **serializes** `ApiResult` to JSON per a safe schema and sets the HTTP status. This demo has no HTTP server and does not emit actual HTTP responses.
7. `catch (Exception)` makes sense at a **request boundary** to map unexpected failures; do not catch `Throwable` or swallow errors inside every method. Process-level issues like `Error` require separate policies.

**Intentional limitation of the demo:** `List<InternalEvent>` only serves as in-memory test storage, **not a production logging system**. For deep failure investigation, an authorized telemetry channel can retain minimized/reviewed stack traces per policy. Never put full traces into `ApiResult`.

### 7.2. Generating Real Reference IDs

Use IDs independent of sensitive data, such as:

```java
String reference = "req-" + java.util.UUID.randomUUID();
```

This is a **snippet placed inside a request handler**, with no fixed stdout due to random UUIDs. Generate IDs on the server, keep them concise, and enforce length, charset, rate, and retention rules.

**Never** use passwords, emails, tokens, account numbers, or full URLs with query strings as reference IDs. Do not accept a client's `X-Request-ID` header blindly assuming it contains no dangerous characters: enforce trust, length, and format rules, especially before writing to logs or responses.

## 8. Testing the Helpful NPE Flag Directly on Modern JDKs

**File `HelpfulNpeDemo.java` — Java 17+:**

```java
public class HelpfulNpeDemo {
    static class Profile {
        String email;
    }

    static class Request {
        Profile profile;
    }

    static void brokenPath() {
        Request request = new Request();
        System.out.println(request.profile.email.length());
    }

    public static void main(String[] args) {
        try {
            brokenPath();
        } catch (NullPointerException ex) {
            String message = ex.getMessage();
            System.out.println("exceptionType=" +
                    ex.getClass().getSimpleName());
            System.out.println("hasMessage=" + (message != null));
            System.out.println("mentionsProfile=" +
                    (message != null && message.contains("profile")));
        }
    }
}
```

Compile with local debug info and run:

```bash
javac --release 17 -g -encoding UTF-8 HelpfulNpeDemo.java
java HelpfulNpeDemo
java -XX:-ShowCodeDetailsInExceptionMessages HelpfulNpeDemo
java -XX:+ShowCodeDetailsInExceptionMessages HelpfulNpeDemo
```

**Observed output on HotSpot JDK 24:**

```text
# JDK 24 default:
exceptionType=NullPointerException
hasMessage=true
mentionsProfile=true

# With Helpful NPE disabled:
exceptionType=NullPointerException
hasMessage=false
mentionsProfile=false

# With Helpful NPE enabled:
exceptionType=NullPointerException
hasMessage=true
mentionsProfile=true
```

The three groups above are combined for comparison; each `java` command runs **separately** and prints three lines without printing the `# ...` comment lines. `mentionsProfile` is a content check purely for this demo, **not how applications should classify exceptions**.

**Portability warning:** detailed NPE messages are **not an API contract**. The JVM, launch flags, compiler-generated bytecode, debug variable names, failure paths, and exception serialization can alter `getMessage()`. Do not depend on exact `Cannot... because...` strings or the name `profile` in business unit tests. Security boundary tests should verify that **public responses contain no raw exceptions**, regardless of whether VM messages are present or absent.

### 8.1. Disabling the Flag Does Not Handle Explicit Exception Messages

The snippet below still carries the developer-supplied message even when Helpful NPE is disabled:

```java
throw new NullPointerException("Missing internal setting: payment.secretKey");
```

This example intentionally demonstrates **the risk**; never construct messages containing secret/key names like this on any channel that could become public. Once an application copies it into a response, the JVM flag **does nothing to help**. The real fix is **never serializing uncontrolled exceptions externally**.

## 9. Writing Internal Logs That Are Useful Without Creating New Vulnerabilities

A common misconception: **not returning error details to clients** does not mean **writing everything into logs**. Logs can also flow to third parties, shared observability platforms, support dashboards, or automated ticketing tools. Per the **OWASP Logging Cheat Sheet**, strip/mask/sanitize highly sensitive data and protect collection, storage, access, and retention.

### 9.1. Metadata Worth Considering for Storage

- **Server-generated or policy-verified correlation/request ID**, to find related events.
- Timestamp, service/component, environment, severity, approved error/category code.
- HTTP status, non-sensitive operation name, exception type, general execution path.
- Stack/cause when genuinely needed for diagnosis and stored in a **restricted channel**, with proper retention and access control.
- Actionable signals like deployment version, build revision, or endpoint group, while limiting exposure in public responses.

### 9.2. Data to Omit or Minimize

Normally **do not log directly**:

- Passwords, API keys, access/refresh tokens, cookies, session IDs.
- Authorization headers, private keys, connection strings, and DB passwords.
- Full HTTP bodies, private uploaded images/files, SQL statements containing sensitive literal values.
- PII such as emails, phone numbers, identity/address details, or financial data.
- Customer/account data that log viewers are not authorized to access.
- Unsanitized client-supplied values, especially CR/LF characters that can enable **log injection** or forge log entries.

**Do not rely solely on a "mask password" regex** to make unsafe data safe. It is far better **not to collect unnecessary fields in the first place** and to use a log data allowlist. When traces are needed for investigation, restrict read permissions, encrypt in transit and at rest per environment, audit access, and purge when retention expires.

### 9.3. Structured Logging and Access Controls

With real logging frameworks, prefer **structured fields** (`requestId`, `eventCode`, `severity`) over arbitrary string concatenation from exceptions. Log sinks should enforce length limits, proper encoding, control-character sanitization, strict permissions, and avoid logging entire `request` or `principal` objects.

Do not write `ex.getMessage()`, `ex.toString()`, or full stacks to **arbitrary places** simply because they are called "internal logs." Define data granularity per privilege tier: broad operational logs may retain only metadata, while detailed traces reside in a more restricted store. Public channels must never reach internal stores through an open support endpoint.

### 9.4. A Correlation ID Is Not an Authorization Token

A reference ID lets users give support a string without sending stack-trace screenshots. However, that ID **does not prove identity or permission to view logs**. Internal lookup APIs keyed by reference still require authentication, authorization, and tenant checks; never grant access merely for knowing an ID.

Pay attention to multi-tenancy: a reference ID handed to a user in tenant A must never let them inspect logs or data belonging to tenant B.

## 10. Common Design Mistakes

### Mistake 1 — Returning `ex.getMessage()` in HTTP 500

```java
// Do not use in public APIs:
String publicMessage = ex.getMessage();
```

The message may contain Helpful NPE access chains or sensitive data inserted by other code. **Fix:** return constant/allowlisted messages; store diagnostics in appropriate channels.

### Mistake 2 — Returning `ex.toString()` Thinking It Is "Shorter" Than a Stack Trace

```java
// Not a safe public message:
String publicMessage = ex.toString();
```

`toString()` can still include the exception class and internal message. **Fix:** stable error code `INTERNAL_ERROR` with a reference ID.

### Mistake 3 — Rendering Stack Traces on Error Pages While Hiding Them with CSS

Even if HTML/CSS hides it visually, **the response payload still contains the data**. Any client or proxy inspecting the response can read it. **Fix:** never send that data from the backend.

### Mistake 4 — Believing Disabling `ShowCodeDetailsInExceptionMessages` Alone Is Enough

The flag does not protect stack traces or explicit exception messages. **Fix:** enforce controls at the error boundary; the JVM flag is an optional supplementary defense.

### Mistake 5 — Mapping Every NPE to HTTP 400

An NPE inside a service may be a bug, corrupted internal data, or a mapping error. Do not blame the client when validation did not explicitly identify an input error. **Fix:** use domain-specific validation errors for 4xx; unexpected errors become 5xx.

### Mistake 6 — Returning "Friendly" Messages That Still Embed Internal Structure Names

For instance, `"Your account failed in CustomerRepository.loadV2"` still exposes internal implementation details. Use stable messages free of class/method/host/path names.

### Mistake 7 — Putting the Whole Exception into a JSON Extension

Some serializers/frameworks serialize `stackTrace`, `cause`, and `suppressed` when given a `Throwable` field. **Fix:** DTOs contain only allowlisted public fields; never include `Throwable`-typed properties on response DTOs.

### Mistake 8 — Disabling Stack Traces in the UI While Leaving Debug On in Another Gateway

Any tier (service, gateway, proxy, GraphQL middleware, queue) can accidentally forward raw upstream bodies. **Fix:** test the entire error path end-to-end, not just controller unit tests.

### Mistake 9 — Using `message` to Define a Client Protocol

If clients parse `"Cannot invoke ..."`, a JDK upgrade or refactor can break clients. **Fix:** clients rely on stable `code`/`status` or problem `type`.

### Mistake 10 — Logging Full Requests/Headers to "Debug an NPE"

This can persist `Authorization` headers, cookies, PII, or secret payloads into broad log systems. **Fix:** minimize data at the source, allowlist metadata, and enforce permissions and retention.

### Mistake 11 — Catching `Throwable` and Pretending Everything Recovered

`Throwable` includes `Error`, which covers JVM states unsuitable for turning into 500 and continuing normally. **Fix:** catch exceptions at appropriate boundaries; define separate policies for resource/process errors, interruption, and cases that must propagate.

### Mistake 12 — Returning Arbitrary User-Supplied Reference IDs

User-sent headers can include CR/LF characters, oversized strings, tokens, or log-poisoning strings. **Fix:** generate trusted IDs server-side or strictly validate format, length, and encoding.

### Mistake 13 — Allowing `/errors/{id}` to Return Stack Traces Simply by Knowing the ID

A reference ID is an identifier, **not an access credential**. **Fix:** diagnostic endpoints belong in admin zones with authn/authz, tenant isolation, auditing, and rate limiting—or should not be exposed at all.

### Mistake 14 — Ignoring Valid Validation Errors, Hurting UX

Security does not mean returning `"Internal server error"` for everything. If a client sends an invalid public field and a validator detects it specifically, return a safe 4xx error helping them fix the input. **Fix:** separate defined business validation errors from unexpected implementation errors.

## 11. Testing Strategy Against Information Disclosure

A good test **triggers real errors** and inspects responses across the final boundary:

1. **Intentionally trigger NPEs** in services, mappers, and nested field accesses; verify the API returns an appropriate 5xx status without `customer.profile`, packages, stack traces, filenames, or bytecode explanations.
2. **Verify public payloads against an allowlist**: only `type`/`title`/`status`/`detail`/`requestId` or approved schema fields; no `Throwable`/`stackTrace`/`cause`.
3. **Compare across JVM versions/flags**: toggle `ShowCodeDetailsInExceptionMessages` on and off; the public response must remain identical **in structure and allowed detail**.
4. **Verify valid 400 responses**: missing public fields trigger intentional validation errors with 4xx, not 500; do not reflect sensitive user-supplied values.
5. **Verify 500 responses**: bug/unexpected NPEs are not downgraded to 400 and do not reveal internals.
6. **Test other exceptions**: SQL, I/O, JSON parser, timeout, forbidden, and custom exceptions whose messages contain dummy sensitive strings.
7. **Verify reference IDs**: present and correlatable internally; server-controlled, free of secrets, and do not grant log-reading permission.
8. **Check headers**: no debug/stack headers; accurate `Content-Type` and status; sound caching policy.
9. **Test end-to-end paths**: gateways, reverse proxies, HTML error pages, GraphQL `errors`, WebSockets, and webhooks do not forward raw errors to clients.
10. **Check logs**: events are recorded for investigation without tokens, passwords, cookies, or PII in broad channels; protected against CR/LF log injection.
11. **Check authorization**: support staff cannot query logs/traces of another tenant using only a reference ID.
12. **Verify operational settings**: changing JVM flags, debug configs, release modes, logging levels, and observability SDKs does not break the public/internal boundary.

### 11.1. Minimal In-Code Check

In `SafeErrorBoundaryDemo`, the lines:

```java
boolean leaked = result.message().contains("customer")
        || result.message().contains("email");
```

are an **illustrative check**, insufficient as a substitute for full security testing. It only checks two specific strings. Production tests should verify **the entire response schema and body** against an allowlist, while injecting exceptions carrying sensitive canary markers and asserting those markers **never appear** in any public field.

**Recommendation:** write tests defining what data *is allowed* to appear rather than only searching for a few forbidden keywords; keyword denylists easily miss new leak paths.

## 12. Practice Exercises

1. **Risk identification:** examine `"Cannot read field \"passwordHash\" because \"user.account\" is null"`. Distinguish the **internal field name** that could be exposed from the **password hash value** (which is not shown to appear in that message).
2. **Safe boundary:** refactor a handler returning `ex.toString()` so it returns only `status=500`, `code=INTERNAL_ERROR`, and a constant message.
3. **Distinguishing 400/500:** throw `InvalidRequestException` when a public field is missing, and trigger an unexpected NPE in a service. Verify the respective statuses.
4. **Reference ID:** replace `"req-001"` in the example with a server-generated ID using `UUID.randomUUID()`. Explain why clients should not dictate internal ID values.
5. **RFC 9457:** construct an `application/problem+json` response with `type`, `title`, `status`, `detail`, and extension `requestId`; do not include `stackTrace`.
6. **JVM flag:** run `HelpfulNpeDemo` with `-XX:-ShowCodeDetailsInExceptionMessages` and re-enable it. Why **must** message differences not affect public responses?
7. **Explicit exception:** throw `new NullPointerException("secretName")` while the flag is disabled. Observe `getMessage()` and explain why the flag does not protect this case.
8. **Logs:** define minimal fields `reference`, `eventCode`, `service`, `timestamp`. List tokens/cookies/PII that must be excluded.
9. **Cross-tenant:** should a user holding the `requestId` of an error belonging to another tenant be able to access those logs? Why?
10. **End-to-end:** trigger an error through an API gateway/reverse proxy and inspect the raw HTTP body; why is checking only the web UI insufficient?
11. **Allowlist schema:** write a test ensuring responses contain only approved public fields; trigger a dummy exception with a sensitive field name and verify it does not escape.
12. **Code review:** find calls to `getMessage()`, `printStackTrace()`, and `toString()` on exceptions; classify which are public vs. authorized internal channels and what needs fixing.

**Guided answers:** (1) the message can reveal *names* and access paths, not the hash value itself; (2) never copy raw exceptions externally; (3) domain validation 4xx, unexpected errors 5xx; (4) safe server-controlled IDs without secrets; (5) problem details explain only the API contract; (6–7) the flag affects only VM-generated messages, not all exceptions; (8) minimal metadata sufficient to investigate, minimizing sensitive data per OWASP; (9) a reference ID is not authorization; (10–12) inspect every response and logging channel.

## 13. Pre-Release Deployment Checklist

- [ ] Have a **global error handler** at HTTP/UI/message boundaries.
- [ ] Never return `getMessage()`, `toString()`, stack traces, or `Throwable` directly in public payloads.
- [ ] Provide stable error codes and matching HTTP status codes.
- [ ] Ensure error templates contain no internal packages/classes/fields or secret values.
- [ ] Classify intentional validation errors separately from unexpected NPEs.
- [ ] Include a **server-controlled** reference ID for easy internal correlation.
- [ ] Ensure response bodies and headers conform to the approved public schema/contract.
- [ ] Prevent debug mode, proxies, GraphQL, webhooks, or mobile SDKs from forwarding raw errors.
- [ ] Log using an allowlist; do not collect tokens/cookies/passwords/PII and prevent log injection.
- [ ] Enforce access control, access auditing, retention, and monitoring on logs/traces.
- [ ] Run tests with Helpful NPE both enabled and disabled.
- [ ] Test for information disclosure using an **allowlist**, not just a few keywords.
- [ ] Test multi-tenancy and review support workflows using request IDs.

## 14. Official Sources

- **OpenJDK JEP 358 — Helpful NullPointerExceptions:** detailed message mechanism introduced in Java 14 and JVM flag: https://openjdk.org/jeps/358
- **Oracle JDK 15 Release Notes — Enable ShowCodeDetailsInExceptionMessages by default:** warning about information disclosure through web apps and enabled-by-default behavior since JDK 15: https://www.oracle.com/java/technologies/javase/15-relnote-issues.html
- **Java 17 `NullPointerException` API:** `getMessage()` may return an implementation-dependent description or `null`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NullPointerException.html
- **OWASP Error Handling Cheat Sheet:** centralized error handling, returning generic messages externally, and keeping diagnostic details internal: https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html
- **OWASP Logging Cheat Sheet:** filtering sensitive data, interaction IDs, log injection prevention, access controls, and retention: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **RFC 9457 — Problem Details for HTTP APIs:** current standard, data model and Security Considerations sections: https://www.rfc-editor.org/rfc/rfc9457.html

**Key takeaway:** Helpful NPE is a **valuable debugging tool**, but `NullPointerException.getMessage()` and stack traces **are not public APIs**. Keep detailed errors inside controlled internal diagnostic environments; client responses should contain only permitted info, meaningful error codes, and a safe reference ID. Disabling Helpful NPE details can reduce one leak vector, yet **is no substitute for secure error handling at application boundaries**.