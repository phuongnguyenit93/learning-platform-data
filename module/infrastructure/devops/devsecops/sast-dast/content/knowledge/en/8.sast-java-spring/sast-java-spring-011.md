# Detecting Information Leakage via Logs, Error Messages, and API Responses

## 1. How a Spring Application Can Leak Data Without Being Directly Attacked

Suppose a Java/Spring API authenticates users. When login fails, the application logs the entire request object to aid debugging. A database-layer exception is returned verbatim to the client. On another endpoint, a controller returns an entity containing both `passwordHash` and `resetToken`. All three scenarios expose sensitive information even though none involves SQL injection or XSS.

Three common leakage channels are:

1. **Logs and telemetry:** data entering log files, stdout, log aggregators, APM platforms, or monitoring tools.
2. **Error messages:** exception messages, stack traces, class names, SQL statements, internal paths, or auth details returned to clients.
3. **API responses:** JSON serializers returning more fields than the caller is authorized to see, including internal entity or DTO properties.

This lesson belongs to the **SAST Java and Spring** chapter of the `DEVSECOPS_SAST_DAST` module. The module's overarching goal is distinguishing static **SAST** analysis from dynamic **DAST** testing, selecting appropriate techniques, verifying alerts, handling false positives, and integrating tools like **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Here, SAST pinpoints risky leakage flows in Java code, while DAST and API tests verify actual deployed behavior.

### After This Lesson, You Will Be Able To

- Enumerate data requiring protection and common leakage **sinks** across SLF4J/Logback, Spring MVC error handling, and Jackson serialization.
- Spot flaws in `log.info(...)`, `exception.getMessage()`, `ResponseEntity`, `@RestControllerAdvice`, entities, and DTOs.
- Trace **sensitive data sources → variables/functions → logs, errors, or responses**, including data not arriving directly over HTTP.
- Implement fixes at the right layers: minimal logging, redaction, centralized exception handling, and **allowlisted response DTOs**.
- Explain limitations of Semgrep/CodeQL, verify false positives/false negatives, and add tests using MockMvc/ZAP.
- Integrate information-leakage policies into pull requests and CI/CD without turning testing itself into a new leak source.

## 2. Threat Model: What Counts as "Sensitive Information"?

Secrets are not limited to plaintext passwords. In Java/Spring, classify at least these groups:

| Category | Examples | Impact If Exposed |
|---|---|---|
| **Authentication credentials** | Passwords, access/refresh tokens, API keys, session cookies, OTPs, reset tokens | Session hijacking, unauthorized access, credential reuse across systems |
| **System secrets** | JWT signing keys, database credentials, client secrets, private keys | Broad service and infrastructure compromise |
| **Personal data (PII)** | Emails, phone numbers, addresses, customer identifiers, health records | Privacy violations, identity or personal-detail exposure |
| **Internal system details** | Hostnames, private URLs, DB schemas, file paths, stack traces, configs | Aids mapping internal architecture or staging subsequent attacks |
| **Access-restricted business data** | Balances, payment orders, internal discounts, approval states, other tenants' records | Out-of-scope data access, fraud, or loss of confidentiality |
| **Sensitive derived values** | Password hashes, persisted tokens, temporary decrypted payloads | Can still be attacked or reveal private meaning; not automatically safe because transformed |

**Sensitivity depends on context.** A public order code may need no hiding, whereas an order code tied to customer identity in broadly shared logs may require control. Even hashed, encrypted, or partially masked values require assessing re-identification risk and retention policies.

### 2.1. Sensitive Data Sources Differ from "Untrusted Input" Taint Sources

An SQL injection rule typically treats user-submitted input as the **source**. An **information leakage** rule must also treat highly sensitive internal data as sources, such as:

- `LoginRequest.password()`, `Authorization` headers, or session cookies.
- `UserEntity.getPasswordHash()`, `getResetToken()` read from the database.
- Values loaded from a secret manager or environment variables.
- Exception messages containing connection strings or SQL statements with real data.
- Responses from internal services holding user records or auth details.

You cannot detect every leak solely with "user input reaches a dangerous sink." Much protected data **is generated server-side** or fetched from databases and authentication systems.

### 2.2. Three Data Exit Points to Track

```mermaid
flowchart LR
    A["Sensitive source: request, DB, secret, exception"] --> B["Java/Spring data processing"]
    B --> L["SLF4J / stdout / APM / logs"]
    B --> E["Exception handler / error JSON"]
    B --> R["Controller return / Jackson JSON"]
    L --> LS["Log storage and authorized readers"]
    E --> C["HTTP client"]
    R --> C
```

A single variable can reach **multiple sinks**. For example, a controller may both log the login object and return tokens inside an improper response; fixing logging alone does not resolve response exposure.

## 3. Leakage via Logs in Spring Boot

Spring applications commonly use **SLF4J** as a logging facade, backed by Logback or another logging backend. Log lines can flow to container stdout, centralized log stores, APMs, or third-party monitoring platforms—all having **access rights and retention separate from the application database**.

### 3.1. Common Mistake: Logging Whole Objects Containing Secrets

**Intentionally unsafe** example illustrating a controller snippet only:

```java
// Spring MVC/Java example: do not copy this logging pattern into real apps.
record LoginRequest(String username, String password) {}

@PostMapping("/api/login")
public ResponseEntity<?> login(@RequestBody LoginRequest body) {
    log.info("Login attempt: {}", body);
    return ResponseEntity.ok(authService.authenticate(body));
}
```

A Java `record` generates `toString()` from all record components, including `password` unless overridden/protected. Thus `log.info("... {}", body)` can record the password. For DTOs using Lombok `@Data`/`@ToString` or custom `toString()`, inspect the **actual object string representation** rather than guessing from class names.

Safer approach:

```java
@PostMapping("/api/login")
public ResponseEntity<?> login(@RequestBody LoginRequest body) {
    AuthenticationResult result = authService.authenticate(body);

    // Log minimal event metadata, never request DTOs or tokens.
    log.info("login outcome=success");
    return ResponseEntity.ok(result.toPublicResponse());
}
```

This example uses hypothetical types/services and is **not a complete standalone controller**. Real apps must define `AuthenticationResult`, public responses, token policies, and login failure handling. When account correlation is needed for troubleshooting, log an approved internal identifier or policy-compliant protected value rather than freely logging usernames/emails.

### 3.2. Common Mistake: Logging HTTP Headers and Bodies

```java
String authorization = request.getHeader("Authorization");
log.debug("Authorization header: {}", authorization); // Unsafe.

log.info("Request cookies: {}", Arrays.toString(request.getCookies()));
// Risks exposing session cookies.
```

Middleware components such as filters, interceptors, HTTP client loggers, request/response logging middleware, and APM auto-instrumentation can also capture:

- `Authorization`, `Cookie`, `Set-Cookie`, and custom API key headers.
- Login, password-change, payment, and personal profile request bodies.
- Query strings carrying tokens or user details.
- Response bodies of endpoints returning sensitive data.
- Internal URLs, database details, verbose errors, or third-party exchanges.

**Lowering log level from DEBUG to INFO is not a reliable data protection control.** Log levels change during incident debugging, configs vary across environments, and APMs may capture traffic outside SLF4J.

### 3.3. Common Mistake: Logging Unfiltered Exceptions

```java
try {
    paymentService.process(requestData);
} catch (RuntimeException ex) {
    log.error("Payment failed: {}", ex.getMessage(), ex);
    throw ex;
}
```

This can record both **exception messages and stack traces**, where messages sometimes embed SQL statements, input values, connection details, or downstream payloads. Never assume every exception contains strictly benign text.

A more cautious strategy:

```java
try {
    paymentService.process(requestData);
} catch (RuntimeException ex) {
    String errorId = UUID.randomUUID().toString();
    log.error("payment_failed errorId={} type={}",
              errorId, ex.getClass().getSimpleName());
    throw new PaymentOperationException(errorId, ex);
}
```

This example demonstrates **allowlisted log fields**; `PaymentOperationException` is a hypothetical class. When stack traces are needed for diagnostics, enforce restricted log access, verified redaction, and authorized viewers. Wrapping an exception does not automatically strip sensitive data from everywhere that exception might later be logged.

### 3.4. Avoid Confusing Structured Logging with Safe Logging

Structured logging makes logs queryable yet can still leak secrets:

```json
{
  "event": "login_attempt",
  "outcome": "failure",
  "authorization": "Bearer <sensitive-value>",
  "password": "<sensitive-value>"
}
```

The snippet above **intentionally illustrates an insecure structure**, not a model to copy. Use an **allowlist** structure instead:

```json
{
  "event": "login_attempt",
  "outcome": "failure",
  "service": "identity-api",
  "requestId": "req-1042"
}
```

Request IDs should be generated/normalized by a trusted layer and never act as substitute secrets; they only correlate events. `MDC`, tracing baggage, and context fields can carry request values—control which fields enter, who can read them, and how long they persist.

## 4. Information Leakage via Error Messages and Stack Traces

Internal technical errors should rarely be echoed verbatim externally. Details like SQL table names, Java classes, file paths, or internal hostnames assist developers yet should not be exposed to API callers.

### 4.1. Unsafe Responses Built from Exceptions

```java
@GetMapping("/api/orders/{id}")
public ResponseEntity<?> getOrder(@PathVariable long id) {
    try {
        return ResponseEntity.ok(orderService.findOrder(id));
    } catch (Exception ex) {
        return ResponseEntity.status(500)
            .body(Map.of("error", ex.getMessage()));
    }
}
```

If `ex.getMessage()` contains database names, queries with real data, truncated stack traces, or system details, clients receive internal information. Returning **500** does not make the body safe.

Other patterns needing review:

| Code / Config Pattern | Potential Issue |
|---|---|
| `ResponseEntity.status(...).body(ex.toString())` | Exposes exception class and message to the client |
| `Map.of("exception", ex.getClass().getName())` | Discloses internal class/package names |
| `ex.printStackTrace(...)` to response stream | Writes raw stack trace to the client |
| `ProblemDetail.setDetail(ex.getMessage())` | Still leaks exception message despite standard error format |
| Controller returns raw library error object | May carry stacks, queries, paths, and upstream payloads |
| Error handler returns raw validation errors | Can expose input values, model structure, or internal field names |

### 4.2. Controlled Use of `@RestControllerAdvice` and `ProblemDetail`

With **Spring Framework 6 / Spring Boot 3**, `ProblemDetail` offers a standard HTTP error representation. The handler below keeps responses concise and omits exception messages:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception ex) {
        String errorId = UUID.randomUUID().toString();

        // Do not write uncontrolled messages/stacks into normal logs.
        log.error("unexpected_error errorId={} exceptionType={}",
                  errorId, ex.getClass().getSimpleName());

        ProblemDetail body =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        body.setTitle("Unable to process request");
        body.setDetail("Please try again or contact support with the error ID.");
        body.setProperty("errorId", errorId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(body);
    }
}
```

This snippet needs matching imports and logging setup and is not a standalone application. It handles **only exceptions passing through this handler**; errors from security filters, containers, gateways, or `/error` may take separate paths and must be checked independently.

Design highlights:

- **Clients receive stable error codes**, status, API-friendly messages, and `errorId` for support correlation.
- **Never return `ex.getMessage()` or stack traces** for unclassified internal errors.
- **Never assume exceptions are secret-free** when logging; store detailed stack traces separately with strict controls if truly needed.
- Expected business errors can return `400`, `404`, `409`, or contract-defined statuses, while still restricting fields and avoiding revealing resources owned by others.

### 4.3. Spring Boot Error Response Configuration

Example configuration using common `server.error` properties in Spring Boot:

```yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
    include-exception: false
```

These properties **reduce details in certain default Spring Boot error responses**. They **do not fix** controllers or `@ExceptionHandler` methods manually returning `ex.getMessage()`, do not mask proxy/WAF or custom filter errors, and do not guarantee log redaction. Verify exact properties and behavior against your Spring Boot version.

Also separate development and production profiles: showing stack traces on local debug pages or dev logs never justifies enabling them in user-accessible environments.

### 4.4. Authentication Errors and Account Enumeration Risk

Distinct messages like "email does not exist" versus "incorrect password" can disclose **account existence**. This is semantic information leakage that SAST rules looking for `getMessage()` will not catch.

Policies may choose generic messages where account enumeration must be prevented. Weigh UX, usability, abuse prevention, rate limiting, and verification workflows; do not collapse every error into one identical message if doing so breaks legitimate API operation.

## 5. Leakage via API Responses and Jackson

In Spring MVC, `@RestController` or `@ResponseBody` methods commonly return objects serialized by message converters such as **Jackson** to JSON. Flaws arise when returning the **wrong object or overly broad fields**.

### 5.1. Returning Internal Models Directly

Hypothetical internal model:

```java
public record AccountInternal(
    long id,
    String displayName,
    String email,
    String passwordHash,
    String resetToken,
    boolean internalRiskFlag
) {}

@GetMapping("/api/accounts/{id}")
public AccountInternal getAccount(@PathVariable long id) {
    return accountService.loadAccount(id);
}
```

With standard Jackson Java record support, record components serialize to JSON. Here the API risks returning `passwordHash`, `resetToken`, email, and an internal risk flag. **Even if the user is authorized to see displayName**, they are not necessarily permitted to see those fields.

Returning raw **JPA entities** with public getters creates the same problem, and entity relationships can pull in linked data or trigger unexpected queries. Never infer JSON output fields solely from a class name `Entity` or `@Entity` annotation: inspect getters, annotations, projections, and active serializer configs.

### 5.2. Using Allowlisted Response DTOs

The preferred approach is defining explicit public contracts:

```java
public record AccountPublicResponse(
    long id,
    String displayName
) {}

@GetMapping("/api/accounts/{id}")
public AccountPublicResponse getAccount(@PathVariable long id) {
    // findAuthorizedAccount must enforce resource-level authorization.
    AccountInternal account = accountService.findAuthorizedAccount(id);
    return new AccountPublicResponse(
        account.id(),
        account.displayName()
    );
}
```

The controller returns **strictly two intentionally chosen fields**. If the internal entity later gains a secret field, the public DTO will not automatically expose it, provided no blanket property-copying mapper runs.

`@JsonIgnore` can serve as an **extra defense layer** on specific fields, yet should not be the sole defense when returning internal entities: annotations can be edited, behave differently across serializers/views, and leave data exposed on other endpoints or logs. Explicit allowlist DTOs plus response contract tests build stronger boundaries.

### 5.3. Returning the "Right Object" Is Not Enough: Check Authorization Too

Suppose `AccountPublicResponse` contains only `id` and `displayName`. If account A can call `GET /api/accounts/{id}` and read B's details against policy, that remains **Broken Object Level Authorization (BOLA/IDOR)**.

Two independent questions:

1. **Field-level exposure:** does the returned object include fields beyond permission?
2. **Object-level authorization:** is the caller permitted to access the requested resource?

SAST can find patterns returning sensitive entities/fields; multi-account API testing must confirm ownership boundaries at runtime. **Fixing serialization does not replace authorization checks.**

### 5.4. Areas in Spring Warranting Extra Review

| Area | Risk | Control Suggestion |
|---|---|---|
| `@RestController` returning entities | New getters silently appear in JSON | Explicit response DTOs/projections and API contract tests |
| Jackson `@JsonProperty`, `@JsonView`, mixins | Configs produce varying field sets per endpoint | Audit per view and actual serializer |
| `BeanUtils.copyProperties` or auto-mappers | Copies unintended fields, especially with shared mappings | Allowlist mappings and test public fields |
| CSV/PDF/file export endpoints | Sensitive data outside JSON | Select fields explicitly, check permissions, control downloads |
| GraphQL field resolvers | Clients may query fields meant to be internal | Restrict schema fields and enforce resolver authorization |
| Error/validation responses | Echo input values, invalid objects, or service internals | Ensure error contracts hide sensitive values |
| Debug endpoints / Actuator | May expose overly detailed config or health data | Restrict exposure, enforce auth/authz, and apply network policy |

Never assume every pattern above automatically leaks data. They are **review checkpoints requiring context and actual data inspection**.

## 6. Why Can SAST Detect or Miss These Issues?

**Data-flow/taint analysis** tracks how data moves from sources through variables, functions, and objects to sinks. Detecting information leakage in Spring involves at least **two analysis styles**:

1. **Taint/source–sink:** e.g., `request.getHeader("Authorization")` passing through a helper into `log.info`, or `ex.getMessage()` flowing into `ResponseEntity.body`.
2. **Structural and type semantics:** a controller returning a class containing `passwordHash`, Jackson serializing an entity, or endpoints leaking internal fields even when sourced from the DB. Many cases require inspecting **field names, annotations, serializers, return types, and API contracts**, not just request inputs.

### 6.1. Source and Sink Map

| Source | Intermediate Steps | Sinks to Watch | Outcome to Verify |
|---|---|---|---|
| `Authorization` header | Helper extracting token, variable passing | `log.debug`, `log.info`, MDC/tracing | Is the token or part of it logged, and who can read it? |
| `LoginRequest.password` | DTO `toString()` / record `toString()` | Logging placeholders `{}` | Does the password appear in actual logs? |
| `Exception.getMessage()` | `Map`, `ProblemDetail.setDetail` | `ResponseEntity.body` | Can clients view technical details or secrets? |
| `UserEntity.passwordHash` | Getters, mappers, Jackson serialization | JSON API responses | Is the field in responses and is the caller authorized? |
| Secrets from config/secret manager | String concatenation, debug fields | Console, APM, or error responses | Does the secret leak through observability channels? |
| SQL queries / bind values | ORM logging or datasource proxies | Centralized logging | Are bind values containing PII/secrets logged? |

### 6.2. Notable Limitations

- Data can pass **across functions/files** or framework callbacks; not all rules track interprocedurally.
- `toString()` generated by Java records/Lombok, Jackson getters, reflection, or auto-serialization may not be explicit in scanned code.
- Exception messages originate inside external libraries; "message containing secret" sources are not always modeled.
- APMs, HTTP logging middleware, reverse proxies, WAFs, or gateways can leak data **outside scanned Java code**.
- Overly broad rules alert on every logger call without checking sensitivity, causing false positives.
- Overly narrow rules match only `log.info`, missing `log.debug`, `auditLogger.write` wrappers, metric labels, or client logs.

A SAST scan with zero findings **applies strictly to the scanned code, models, languages, and configuration**; it never proves the entire system leaks nothing.

## 7. Reading Findings Along the Leakage Path

When reviewing alerts from Semgrep/CodeQL, verify sequentially:

1. **Data type:** is the value genuinely a secret, PII, or internal detail, or an unrelated benign value with a similar name?
2. **Origin and control:** does data come from HTTP, DB, a secret manager, an exception, or a server-generated object?
3. **Propagation:** do assignments, helpers, logging wrappers, `toString()`, and serializers preserve the sensitive value?
4. **Sink:** logs, APM, HTTP body, error handler, or another route? Is the path reachable?
5. **Protections:** do field allowlists, redaction, authorization checks, serialization configs, or fixed error messages actually work?
6. **Deployment context:** log levels, profiles, filters, endpoints, log-store access permissions, environment, and retention.
7. **Evidence:** can it be safely reproduced with synthetic data and verified in redacted outputs/logs?

```mermaid
flowchart TD
    A["SAST Finding"] --> B["Identify sensitive data and source"]
    B --> C["Trace path / serializer / handler"]
    C --> D{"Does sink emit data outside intended boundary?"}
    D -- "Yes" --> E["Verify permissions, redaction, runtime config"]
    D -- "No / unclear" --> F["Cross-check tests and rule model"]
    E --> G{"Violates security policy?"}
    G -- "Yes" --> H["Fix at source + regression test"]
    G -- "Insufficient evidence" --> F
    F --> I["Conclude FP / coverage gap / needs review"]
```

### 7.1. Distinguishing False Positives, Misses, and Missing Evidence

| Case | Appropriate Assessment |
|---|---|
| Rule flags `log.info("requestId={}", id)`, where `id` is a benign correlation ID per policy | **Possible FP** if rule labels variable names too broadly |
| Rule flags `log.info("{}", loginRequest)` where record holds `password` | **Finding requiring verification:** does `toString()` emit password and does the log execute? |
| Zero findings, yet a filter logs full HTTP request bodies | **Possible FN or out of rule scope;** inspect runtime/middleware |
| Code puts `@JsonIgnore` on `passwordHash` yet still returns `resetToken` | Cannot close an overall "data exposure" finding just because one field was hidden |
| Logs still record tokens, though readable only by ops | **Still a data risk;** access control lowers impact yet does not eliminate secret logging |
| Cannot reproduce because endpoint needs another role | **Insufficient data / coverage gap;** do not mark as FP |

**Never turn "did not observe leaked data" into "no flaw exists"** if tests never reached the endpoint, never triggered error branches, or lacked access to inspect the right log store.

## 8. Illustrative Semgrep Rules for Java/Spring

Semgrep matches AST patterns and, with appropriate rules, tracks data flows. Start with a **narrow syntactic rule** catching `Authorization` headers passed straight into logger calls.

Instructional rule example:

```yaml
rules:
  - id: demo.java-log-authorization-header-direct
    languages: [java]
    severity: WARNING
    message: "Do not log the Authorization header directly."
    pattern-either:
      - pattern: $LOG.info(..., $REQUEST.getHeader("Authorization"), ...)
      - pattern: $LOG.debug(..., $REQUEST.getHeader("Authorization"), ...)
      - pattern: $LOG.warn(..., $REQUEST.getHeader("Authorization"), ...)
      - pattern: $LOG.error(..., $REQUEST.getHeader("Authorization"), ...)
```

**Meaning and limits:**

- Only matches calls where `getHeader("Authorization")` **appears directly inside logger arguments**.
- Misses intermediate variables (`token = request.getHeader(...)`), logger wrappers, other header names, case differences, or automatic interceptors unless patterns/models are expanded.
- May match non-logger methods sharing the same names; review types/context and test rules before gating.
- `severity: WARNING` is the rule's configured level, **not confirmation that real data leaked**.

Assuming your team saves the rule in `rules/java-sensitive-log.yml` inside your **lab** repository, you can run:

```bash
# rules/java-sensitive-log.yml is an illustrative path only.
semgrep scan --config rules/java-sensitive-log.yml src/main/java

semgrep scan --config rules/java-sensitive-log.yml \
  --json --output semgrep-sensitive-log.json src/main/java
```

No `rules/java-sensitive-log.yml` file is created by this lesson. Before deployment, validate/test rules with your pinned Semgrep version against a representative codebase. Never assume a handful of patterns catches every log leakage path.

### 8.1. Which Pattern Categories Should Be Added?

| Category | Examples to Test | Analysis Type |
|---|---|---|
| Logging credentials directly | `log.info("{}", req.password())` | Patterns on getters/fields and sensitive data |
| Logging whole DTO objects | `log.debug("{}", loginRequest)` | Type checking, `toString()`, records/Lombok |
| Logging headers/cookies/bodies | `request.getHeader("Authorization")`, `getCookies()` | Patterns and taint propagation |
| Returning exceptions to clients | `body(ex.getMessage())`, `setDetail(ex.getMessage())` | Patterns and data flow |
| Entities/DTOs leaking fields | Controllers returning types holding `passwordHash` or `resetToken` | Type/serialization analysis, custom review |
| Internal logger wrappers | `auditLog.write(payload)` | Requires additional sink models |

An effective SAST policy usually pairs **multiple specialized rules** rather than one rule flagging all logging. Broader rules raise triage costs; narrower rules increase misses.

### 8.2. Taint Models Do Not Replace Data Classification

To trace `request.getHeader("Authorization")` through helpers into `log.info`, use **Semgrep taint mode** with matching sources/sinks. However, if the leaked item is `UserEntity.passwordHash` from the database, a rule treating only `request.getHeader` as a source will miss it.

A solid taint rule requires **explicit specification of what counts as sensitive**, propagation paths, real sinks, and protective barriers. Calling `mask()` can reduce risk when properly implemented, yet a method name alone does not prove all secret types, lengths, and formats are masked.

## 9. CodeQL: Combining Data Flow with Java Modeling

**CodeQL** extracts source code into a database and runs queries over program structure and data flow. Path-tracking queries help reviewers follow steps from **sensitive sources to sinks**.

In Java/Spring, key capabilities include:

- Tracing request parameters across controllers/services/helpers into loggers or returned objects.
- Identifying exception-handling statements and data flows into HTTP responses.
- Using framework/library models to recognize sensitive APIs.
- Combining queries over types, annotations, and controller signatures, notably when returning objects causes Jackson exposure.

Still, **there is no guarantee a default query pack recognizes every internal secret, DTO, or serialization path**. For custom wrappers, custom serializers, alternate libraries, or generated code, add custom models/queries, manual code review, and dynamic tests.

Example CodeQL CLI workflow for a Java project with a suitable build:

```bash
# Run in a lab project with Maven Wrapper and a ready build environment.
codeql database create codeql-db-java \
  --language=java --source-root=. \
  --command="./mvnw -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

These are **illustrative commands**. For Gradle, monorepos, multi-module builds, Kotlin, or CodeQL versions with different build modes, database creation varies. Inspect extraction logs, confirm which modules built, and verify the query pack covers your targets.

### 9.1. When Reading SARIF/CodeQL Findings

Record:

1. Query ID and exact description of the leakage class detected.
2. Source: is the password/header/token/exception/field genuinely sensitive?
3. Sink: logger, HTTP response, serializer, file, or telemetry.
4. Path: do helpers, mappers, annotations, formatters, or sanitizers intervene?
5. Runtime configuration: logging profile, log levels, handlers/filters, reachability, and output read permissions.
6. Verdict: confirmed flaw, false positive, insufficient data, or analysis gap.

Interpret a finding as proof of a **propagation chain** only when the query actually supplies a path. Syntax/annotation matches can be helpful yet do not prove end-to-end data flow.

## 10. Runtime Verification with Spring Tests and DAST

SAST highlights risky patterns in code; **runtime testing** determines what actually exits under concrete conditions. In Java/Spring, automate checks for both HTTP responses and logs.

### 10.1. Testing That Responses Exclude Sensitive Fields

Skeleton test using MockMvc/JUnit 5, assuming the endpoint returns `AccountPublicResponse` with auth and test fixtures configured:

```java
@Test
void accountResponseDoesNotExposeInternalFields() throws Exception {
    mockMvc.perform(get("/api/accounts/7")
            .with(user("test-user")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(7))
        .andExpect(jsonPath("$.displayName").exists())
        .andExpect(jsonPath("$.passwordHash").doesNotExist())
        .andExpect(jsonPath("$.resetToken").doesNotExist())
        .andExpect(jsonPath("$.internalRiskFlag").doesNotExist());
}
```

This illustration assumes Spring Security test support, an existing record ID 7, and valid access; **it is not a standalone runnable test**. Set up fixtures and authentication matching your project. Prefer asserting the **exact permitted field set** rather than only listing a few forbidden names, since new sensitive fields may appear later.

### 10.2. Testing When Exceptions Contain Sensitive Details

In tests, mock a service throwing an exception with a **dummy sentinel string**, then verify the HTTP body does not disclose it:

```java
// JUnit/MockMvc pseudocode: mocked service and handler are configured.
when(accountService.findAuthorizedAccount(7L))
    .thenThrow(new IllegalStateException(
        "db_password=LAB_ONLY_SENTINEL"));

MvcResult result = mockMvc.perform(get("/api/accounts/7")
        .with(user("test-user")))
    .andExpect(status().isInternalServerError())
    .andReturn();

String response = result.getResponse().getContentAsString();
assertFalse(response.contains("LAB_ONLY_SENTINEL"));
assertFalse(response.contains("IllegalStateException"));
assertFalse(response.contains("java.lang."));
```

In real suites, also assert the published error schema (`title`, `status`, `detail`, `errorId`) and ensure `LAB_ONLY_SENTINEL` never enters standard logging channels. Never use real secrets as test markers; always use synthetic dummy data.

### 10.3. Verifying Logs with a Test Appender

With Logback, attach a **test appender** or project log-capture helper to assert:

- No passwords, tokens, cookies, or exception sentinels enter log messages/arguments.
- Sensitive DTO `toString()` methods are not accidentally triggered.
- Required operational events (`event`, `outcome`, allowed request IDs) still appear.
- DEBUG/TRACE levels in test environments do not leak bodies or headers via filters/interceptors.

Do not assert only `logger.info` inside one controller: HTTP client/server instrumentation, ORM bind logging, APMs, and gateway logs sit outside that class. Cover those via integration tests and actual configuration checks.

### 10.4. Where Does DAST with OWASP ZAP Help?

ZAP observes requests/responses of the **running application**. It can surface technical disclosures in responses, such as stack traces or config clues, depending on active rules and scan mode. ZAP **does not automatically know which business fields are proprietary secrets in your specific system**.

For JSON endpoints, combine:

- DAST against authorized staging URLs with valid logins and roles.
- API contract/schema tests for permitted fields.
- Multi-account/multi-tenant tests verifying object-level authorization.
- Log/APM audits in test environments using synthetic data rather than inspecting HTTP responses alone.

Example staging baseline scan using Docker (POSIX-compatible shell):

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

`staging.example.test` is an illustrative domain. Baseline relies primarily on spidering and **passive scanning**, and does not replace authenticated tests or workflow-specific checks. Run strictly against authorized environments/URLs; never embed real tokens into commands, logs, or artifacts.

## 11. Classifying Impact and Prioritizing Fixes

Severity depends on data sensitivity, potential viewers, retention time, and real-world impact.

| Finding | Potential Impact | What to Verify |
|---|---|---|
| Access/refresh tokens logged | Session/account takeover if logs are accessed unauthorized | Token type, lifetime, log storage, read permissions |
| Plaintext password in `LoginRequest.toString()` | Account credential disclosure; may replicate to central logs | Log level, executed path, whether real values were logged |
| Stack trace in HTTP 500 | Discloses system, library, path, and query details | Exposure on public endpoints, whether messages hold secrets |
| `passwordHash` in JSON | Discloses internal auth credentials | Controller/serializer, caller permissions, actual response |
| Another tenant's email in API | Authorization and personal-data violation | Ownership relation, roles, valid data scope |
| Allowed error codes and correlation IDs | Usually benign support metadata; not necessarily a flaw | Does the ID encode secrets or allow inference of sensitive state? |
| DB error details in tightly restricted logs | Still carries risk depending on content/retention | Is logging the value necessary; can it be masked and audience-restricted? |

Never assign severity solely because a rule spots a variable named `password`. A sensitively named variable holding dummy values or never exiting externally can be a false positive. Conversely, a field named `data` holding a real token still leaks secrets.

### 11.1. Impact Scope Must Account for Log Infrastructure

Once a secret has been logged:

1. Identify **everywhere** the secret landed: container logs, aggregators, backups, APMs, and CI artifacts.
2. Stop new writes via code or configuration fixes.
3. Restrict access and follow organizational exposure-handling procedures.
4. **Consider revoking/rotating credentials or invalidating tokens** as needed, because deleting logs does not invalidate already-exposed secrets.
5. Manage existing log retention/cleanup under approved procedures without destroying needed forensic trails.
6. Add regressions so the issue cannot recur.

**Fixing one log statement does not erase previously logged data.** Risk assessment must account for stored copies, viewer permissions, and secret lifetimes.

## 12. An Actionable Triage Workflow

Suppose Semgrep alerts on:

```java
log.info("Login attempt: {}", loginRequest);
```

Sample triage record:

| Field | Information to Record |
|---|---|
| Finding ID | `demo.java-sensitive-request-log` (illustrative) |
| Location | Login controller, logging line |
| Source | `LoginRequest` containing `password` |
| Propagation | Logging placeholder triggers object formatting; inspect `toString()` |
| Sink | SLF4J/Logback to stdout or log aggregator |
| Likelihood | Check log level/configuration and endpoint reachability |
| Evidence | Test with dummy password; captured logs do or do not contain sentinel |
| Risk | Auth credentials may enter log stores with separate retention/permissions |
| Fix | Never log DTOs; log safe event/outcome/request ID only |
| Retest | SAST, log-capture test, and one staging login verification |

If the DTO overrides `toString()` to always mask `password`, the finding may be an FP **for password disclosure via this specific call**. Still verify alternate logging paths and completeness of redaction. Never suppress `log.info("{}", $OBJ)` across the whole repo just because one DTO is safe.

## 13. Controlling False Positives and False Negatives for Java/Spring Rules

### 13.1. Minimum Rule Test Suite

| Case | Code or Context | Verification Expectation |
|---|---|---|
| L01 | `log.info("{}", loginRequest)` where `toString()` includes `password` | Caught or flagged for review by rule/type check |
| L02 | `log.debug("{}", request.getHeader("Authorization"))` | Direct-header rule must alert |
| L03 | Authorization passed via helper to `auditLogger.write(value)` | Test coverage across custom sources/sinks |
| L04 | `log.info("outcome={}", "success")` | Must not alert as secret exposure per policy |
| E01 | `ResponseEntity.status(500).body(ex.getMessage())` | Alerts on exception message disclosure |
| E02 | `ProblemDetail.setDetail("Request processing error")` | Must not alert as exception message disclosure |
| R01 | Controller returns record containing `passwordHash` | Detected or caught by response/contract tests |
| R02 | Controller returns allowlisted response DTO lacking internal fields | No field exposure from this DTO |
| R03 | Safe DTO, yet A reads B's data | Needs BOLA tests; field-exposure rules may miss |

Several cases above require **runtime config tests** to verify and cannot be settled purely by syntax patterns. When scanners cannot analyze `toString()` or Jackson, record a **coverage gap** rather than treating silence as a true negative.

### 13.2. Distinguishing Report Statuses

- **Verified leak:** evidenced flow of sensitive data to a sink violating policy.
- **Likely risk / needs review:** suspicious code path lacking runtime/serializer facts.
- **False positive:** review proves data is non-sensitive or controls reliably render this path safe.
- **Not covered:** wrong modules scanned, parser errors, missing queries/models, or untested runtime paths.
- **Risk accepted:** genuine risk/exposure temporarily accepted via formal workflow; **distinct from** false positive.

For recurring false alerts, prefer tuning rules/models or scanner configs over disabling whole leakage categories. Suppressions need owners, evidence, exact paths, and review dates.

## 14. Integrating Information Leakage Checks into CI/CD

Aim to inspect **code pre-deployment** and **real responses/logs post-deployment** using appropriate environments and data.

```mermaid
flowchart TD
    A["Java/Spring pull request"] --> B["Semgrep / CodeQL"]
    B --> C["Review source–sink and DTOs"]
    C --> D["Unit + MockMvc + capture-log tests"]
    D --> E["Build and deploy staging with dummy data"]
    E --> F["ZAP + API schema/authorization tests"]
    F --> G["Inspect redacted logs/APM"]
    G --> H{"Any leak or coverage gap?"}
    H -- "Yes" --> I["Fix code/config/model, add regression"]
    I --> A
    H -- "None in test scope" --> J["Triage and release decision"]
```

### 14.1. Suggested Division of Checks

| Stage | Check | Required Evidence |
|---|---|---|
| IDE/PR | SAST rules for logging, exception responses, risky serialization | New findings include path, rule ID, and assignee |
| Build | CodeQL extraction and Semgrep parsing cover key Java modules | No silent code skipping from scan errors |
| Unit tests | Verify DTO mapping and generic error handlers | No secret fields on response objects |
| Integration tests | MockMvc/HTTP tests with dummy secrets and log capture | Exceptions and sensitive requests never leak sentinels |
| Staging | DAST/ZAP and authenticated API tests | Target endpoints actually called; body/headers/status checked |
| Observability | Audit logs and APM against data policy | No unneeded secret collection; proper access and retention |
| Release | Triage verified findings and coverage gaps | Critical flaws resolved or governed by risk workflow |

### 14.2. Controlling the Risk of Scans Leaking Data Themselves

SAST reports can embed code snippets, internal paths, or secret literals. DAST reports can hold request headers/cookies, response bodies, and personal markers. Therefore:

- Use scoped/short-lived test accounts and tokens; **never embed real secrets in test cases**.
- Mask sensitive data before storing SARIF, JSON, HTML, and CI artifacts.
- Restrict artifact read permissions and apply retention limits.
- Avoid logging all HTTP traffic merely for test debugging, and never upload unredacted reports publicly.
- Run against authorized staging; never fire uncoordinated active scans at production without planning and safeguards.
- When scanners fail to authenticate or get blocked by WAF/rate limits, record a **coverage gap**, never "safe."

### 14.3. Risk-Based Gates Rather Than Alert Counts

A policy can prioritize blocking:

- Newly confirmed auth data or secrets written to logs/responses.
- New controllers directly returning objects containing secret fields.
- HTTP errors returning exception messages/stack traces on public paths.

For indirect detection rules lacking precision, pilot in **non-blocking** mode against a test corpus before enabling merge blocks. Avoid blocking all PRs due to noisy broad field-name rules, and never silence rules simply to clean dashboards.

## 15. Hands-on Exercise: Finding Three Leakage Paths in an API

Read this hypothetical Spring MVC snippet:

```java
record PasswordResetRequest(String email, String oneTimeCode) {}

record CustomerRecord(
    long id,
    String email,
    String passwordHash,
    String passwordResetToken
) {}

@RestController
class ExampleController {
    @PostMapping("/api/password-reset/verify")
    ResponseEntity<?> verify(@RequestBody PasswordResetRequest request) {
        log.info("Verification request: {}", request);
        try {
            return ResponseEntity.ok(resetService.verify(request));
        } catch (RuntimeException ex) {
            return ResponseEntity.status(500)
                .body(Map.of("detail", ex.getMessage()));
        }
    }

    @GetMapping("/api/customers/{id}")
    CustomerRecord readCustomer(@PathVariable long id) {
        return customerService.findById(id);
    }
}
```

**Note:** this snippet is intentionally insecure, omitting dependencies/services and logger declarations; use for study only, never deploy as a real endpoint.

### 15.1. Tasks

1. Point out the **sensitive data source and sink** in each leakage path.
2. Assess the risk of `record.toString()` on `oneTimeCode`.
3. Explain what details `ex.getMessage()` could leak even with status `500`.
4. Propose an allowlisted `CustomerPublicResponse` and how to verify owner access permissions.
5. Sketch Semgrep rules detecting direct OTP logging and `ex.getMessage()` return patterns; state at least two FNs pattern rules could miss.
6. Design MockMvc tests with dummy data ensuring the OTP sentinel and `passwordHash`/`passwordResetToken` never appear in responses.
7. Name additional layers outside the Java controller to audit: HTTP filters, ORM logging, APMs, reverse proxies, and gateways.

### 15.2. Reference Solution

| Path | Source | Sink | Remediation |
|---|---|---|---|
| OTP Logging | `PasswordResetRequest.oneTimeCode` | `log.info(..., request)` → `toString()` | Never log DTOs; log allowed events/outcomes and correlation IDs |
| Internal Error | `RuntimeException.getMessage()` | `ResponseEntity.status(500).body(...)` | Centralized handler returning fixed public message and error ID |
| API Field Exposure | `CustomerRecord.passwordHash/passwordResetToken` | Returned object JSON serializer | Allowlisted DTO, JSON contract tests, and object authorization |

**Extension prompt:** add a new `internalNote` field to the internal model. Verify the public DTO does not expose it automatically; if an API returns raw entities, would your tests catch that contract shift?

## 16. Common Misconceptions

**"Only developers read logs, so logging passwords is fine."** False. Logs are aggregated, backed up, and shared across systems. The rule is **never log secrets at the source**, paired with access control and retention.

**"DEBUG isn't enabled in production, so there's no risk."** Uncertain. Configs change, libraries log at other levels, and test/CI environments also hold data needing protection.

**"Adding `@RestControllerAdvice` hides every error."** False. Handler contents dictate what leaks; filters, proxies, and default error paths may bypass it.

**"Using `ProblemDetail` prevents information leakage."** False. `setDetail(ex.getMessage())` still ships internal messages to clients.

**"Putting `@JsonIgnore` on password is enough."** Insufficient. Tokens, PII, other endpoints, logs, or authorization flaws may remain. Allowlist DTOs and contract tests manage exposure better.

**"SAST found nothing, so the API leaks no data."** False. Jackson mapping, reflection, Lombok, proxies/APMs, and object-level permissions can sit outside rule models.

**"DAST saw 403, so the issue is fixed."** False. A WAF/gateway may have blocked the request; code and serializers still require auditing.

## 17. Summary

Information leakage in Java/Spring is rarely a single bug. Data can escape through **SLF4J/log aggregators**, **exceptions and error handlers**, or **JSON serialization of returned objects**. Effective detection identifies which data is sensitive, where it originates, and which sinks expose it. Preferred defenses are **allowlist logging, never logging secrets, controlled public error responses, and DTOs exposing strictly permitted fields**.

SAST via **Semgrep/CodeQL** catches risky patterns early in code; MockMvc/API tests and DAST via **OWASP ZAP** observe live responses and bridge static model gaps. In CI/CD, measure both findings and coverage, verify false positives, store redacted evidence, and enforce regression tests on key leakage paths. When fixing code, never forget to check **data previously written to logs and the remaining validity of potentially exposed secrets**.
