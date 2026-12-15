# Error Handling Review: Examining Error Handling Design from a Security Perspective

## 1. Error Handling Is Also Part of Security Architecture

A learning platform uses Java/Spring Boot to provide APIs for viewing exam results, managing classes, and exporting reports. Under normal conditions, the API checks the JWT, resolves the tenant, queries the database, and returns valid data. But what happens when something goes wrong?

- A user intentionally sends a `resultId` belonging to another tenant.
- An instructor's token expires mid-report download.
- The database loses connectivity right after the application accepts a write command.
- The authorization service drops offline right when the system needs to verify admin privileges.
- The report export worker retries after a timeout and sends the same data to the user twice.
- The API returns raw SQL errors, server file paths, or stack traces directly to the browser.

Every scenario involves **error handling**, yet none of these errors is merely a user-experience issue. An unsafe error-handling decision can expose data, bypass access controls, persist corrupted state, trigger duplicate actions, cause denial of service, or erase forensic trails.

**Error handling review** examines how an architecture detects, classifies, propagates, handles, logs, and recovers from errors. In **security design review**, the focus is not just "is there a `try/catch` block?", but **whether the system preserves security requirements when abnormal conditions occur**.

Within the **Security design review** chapter of the **SECURITY_SECURITY_ASSURANCE** module, error handling review links design to a continuous security assurance program: from risk identification, requirements, and security controls to test planning, evidence collection, finding evaluation, auditing, and remediation across both development and operations.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why failure paths must be treated as part of security architecture.
2. Recognize error-handling scenarios leading to information disclosure, authorization bypass, enumeration, inconsistency, and denial of service.
3. Evaluate error contracts, exception-handling mechanisms, and fail-safe behaviors at every system layer.
4. Analyze failures across transactions, retries, queues, background jobs, and distributed systems.
5. Propose error-handling, logging, and monitoring designs appropriate for Java/Spring Boot APIs.
6. Construct assurance claims, negative test cases, and evidence to verify the design.

## 2. Security Objectives of Error Handling

Effective error handling balances **giving callers enough information to act**, **avoiding unnecessary disclosure**, **maintaining state correctness**, and **supporting operations/investigations**.

| Objective | Security Review Question | Example |
|---|---|---|
| **Confidentiality** | Do error messages reveal data, schemas, paths, secrets, or resource existence? | Never return stack traces or other tenants' details |
| **Integrity** | Can errors cause partial updates, duplicate writes, or skipped privilege checks? | Failed grade update leaves no corrupted state |
| **Availability** | Can retries or error handling overload the system, exhaust resources, or loop infinitely? | Bounded retries, timeouts, and backoff |
| **Authorization safety** | When permissions cannot be verified, does the system grant access by default? | Deny sensitive exports when policy engine is unavailable |
| **Accountability** | Can failures be traced to request, actor, policy, and component? | Correlation IDs and structured security events |
| **Recoverability** | Do users and systems know which actions completed, need retrying, or need compensation? | Export jobs have clear states and idempotency keys |
| **Privacy** | Do error logs contain tokens, personal data, exam content, or excessive data? | Logs use error codes, minimal resource IDs, redaction |
| **Auditability** | Is there evidence explaining the design, tested behavior, and risk decisions? | ADRs, threat models, failure tests, incident runbooks |

Simply returning a generic `500` error is not automatically safe. If the API returns a generic message yet still writes unauthorized data, leaks information via response timing, or logs full tokens, security objectives remain unmet.

### Three Principles to Remember

1. **Fail safely:** errors must never transition the system into a less secure state than policy allows.
2. **Separate public errors from internal diagnostics:** public details suffice for callers without exposing internals; diagnostic details travel through protected operational channels.
3. **Make failures observable and testable:** failure scenarios must have expected criteria, detection mechanisms, and verification evidence.

## 3. Classifying Errors Before Choosing How to Handle Them

An architectural mistake is routing every exception into one "something went wrong" branch and returning fake success or `500`. Distinguish **root cause, input trustworthiness, state impact, and recoverability**.

| Error Type | Examples | Handling Responsibility & Security Requirement |
|---|---|---|
| **Syntax/validation** | Malformed JSON, missing required fields, out-of-range values | Reject request; return stable error code without echoing sensitive data |
| **Authentication** | Missing token, expired token, invalid signature | Grant no privileges; respond per auth mechanism without leaking internals |
| **Authorization** | Invalid role or tenant scope | Deny before accessing data; keep resource-hiding behavior consistent |
| **Business-rule conflict** | Locked class enrollment, duplicate request | Do not write invalid state; return defined business error |
| **Resource absent** | ID not found within permitted scope | Response must not disclose out-of-scope resources |
| **Rate limit/quota** | Client sends excessive requests | Throttle load; retry hints only when grounded, without revealing security budgets |
| **Dependency unavailable** | Database, IdP, KMS, or downstream service timeout | Timeouts, circuit breakers, fail-mode policy, and clear state |
| **Internal defect** | Null pointer, broken invariant, serialization bug | Return no technical details; log/alert and investigate root cause |
| **Asynchronous/partial failure** | Queue redelivers message, worker crashes after writing file | Idempotency, transaction boundaries, retry/DLQ, and compensation |
| **Security event** | Revoked credential, suspected brute force, policy violation | Deny per policy, audit event, and trigger response if needed |

**An HTTP status code alone cannot describe risk.** Two errors both returning `503` have different consequences: a public statistics service being temporarily unavailable versus an authorization service being unavailable during an administrative transaction are both dependency errors, yet safe-failure behavior must reflect resource sensitivity.

## 4. Threat Model of Error Handling

To review effectively, view errors as an **interaction channel that attackers can deliberately trigger**.

### 4.1. Information Disclosure

Errors can expose:

- Stack traces, Java package names, internal classes, and source structures.
- Table names, columns, SQL statements, connection strings, database names, or filesystem paths.
- Framework/library versions, hostnames, and internal addresses.
- Tokens, API keys, session cookies, credentials, or `Authorization` header contents.
- Personal data, exam contents, emails, and IDs belonging to other users/tenants.
- Detailed security rules enabling attackers to evade detection.

**Review requirement:** identify where original exceptions are mapped into public responses, logs, telemetry, and client-facing messages. Inspect not only JSON responses, but also headers, proxies, gateways, HTML error pages, gRPC statuses, error events, and export/batch paths.

### 4.2. User/Resource Enumeration

If an API returns "Email not registered" for nonexistent accounts and "Wrong password" for valid ones, callers can enumerate user lists. Similarly, an exam score API returning `403` for another tenant's result ID and `404` for nonexistent IDs becomes an existence oracle.

Mitigations depending on system context:

- Standardize responses where resource existence must be concealed.
- Omit ownership, role, or tenant details from public errors.
- Control response timings and side behaviors that create stark differences.
- Enforce rate limits and monitor repeated ID probing where appropriate.

**There is no universal "always return 404" rule for all authorization errors.** `403` remains appropriate in many scenarios; where concealing existence is required, a uniform `404` may be chosen per policy. What matters is recording the decision in the API contract and testing actual behavior.

### 4.3. Fail-Open Authorization

Dangerous design example:

```text
try:
    allowed = authorizationService.check(user, action, resource)
catch TimeoutException:
    allowed = true  # dangerous: infrastructure error becomes default permit

if allowed:
    exportSensitiveData()
```

Here, an attacker can attempt to force authorization service timeouts to gain access. For sensitive resources, when mandatory conditions cannot be verified, the system typically needs to **deny or restrict the action per policy** and log the event; any degraded mode must be designed and pre-approved.

### 4.4. Inconsistent State and Duplicate Side Effects

If an API writes a new grade to the database, emits an update event, and then times out, the client may retry the whole request. Missing idempotency or transaction design can cause:

- Unintended duplicate grade updates.
- Duplicate result emails or payments.
- Export files created multiple times with differing ACLs.
- Audit records claiming "failed" while data actually mutated.
- Workers reprocessing stale jobs under revoked privileges.

Reviews must distinguish **the client did not receive a response** from **the operation definitely did not execute**.

### 4.5. Error Amplification and Denial of Service

A minor error can trigger a cascade if systems retry indefinitely, lack timeouts, hold transactions open, or emit excessive logs/alerts. For example, a slow downstream stalls thousands of threads; concurrent retries escalate into a broader outage.

Controls typically include appropriate timeouts, bounded retries, exponential backoff with jitter, circuit breakers, concurrency limits, rate limits, queue backpressure, and resource monitoring.

## 5. Review Points in Architecture and Error Propagation Flows

Reviewers should map an error's path from **origin → translation layer → external response → data state → audit/monitoring → recovery**.

```mermaid
flowchart TD
    U["User / Client"] --> GW["Gateway / Authn PEP"]
    GW --> API["Controller / API contract"]
    API --> SVC["Service / Authorization / Business rules"]
    SVC --> DB[("Database")]
    SVC --> Q["Queue / Worker / External service"]
    DB -. "Failure / timeout" .-> SVC
    Q -. "Partial failure" .-> SVC
    SVC --> MAP["Error mapping / policy"]
    GW -. "Authn error" .-> SEC["Security error handlers"]
    SEC --> RESP["Safe response"]
    MAP --> RESP
    RESP --> U
    SVC --> OBS["Structured logs / audit / alerts"]
    SEC --> OBS
    MAP --> OBS
```

Layer-by-layer review questions:

| Layer | Inspection Questions |
|---|---|
| **Gateway/WAF** | Do proxy-generated errors expose internal info? Are auth errors standardized? Are rate limits keyed on trusted sources? |
| **Identity/security filters** | Who handles `401`/`403`? Are invalid tokens logged raw or bypassed on IdP failure? |
| **Controller/API** | Do validation and error mapping match contract? Are stack traces or echoed inputs returned? |
| **Domain/service** | Do failures preserve invariants and permissions? Which exceptions may cross boundaries? |
| **Persistence** | Do transaction errors roll back? How are non-database side effects coordinated? |
| **Message broker/worker** | How many times do failed messages retry, where do dead letters go, is idempotency present? |
| **External service** | How are timeouts, circuit breakers, sensitive data, and provider errors handled? |
| **Client/UI** | Does it display technical internals or encourage unsafe retries? |
| **Logging/telemetry** | Are there trusted correlation IDs, redaction, and log access controls? Are audit events ever lost? |
| **Operations** | Are runbooks, alerts, owners, and post-failure recovery procedures defined? |

### Trust Boundary Question

Errors originating from external APIs, JSON, HTTP headers, databases, or plugins must never be automatically assumed safe to return to users. For example, `ex.getMessage()` can contain untrusted input strings, SQL queries, personal data, or vendor messages. Designs should **map internal errors into application-controlled error codes** instead of copying raw messages into responses.

## 6. Designing API Error Contracts

An API needs a consistent error contract enabling callers to recognize issue types and take valid actions without exposing internal structures. For HTTP APIs, **Problem Details (RFC 9457)** or a versioned internal schema can be used.

### 6.1. Useful Components

- **HTTP status:** protocol-level error class and semantics.
- **Stable type/code:** error category identifier for client handling and tracking.
- **Safe title/detail:** clear description excluding stack traces or sensitive data.
- **Correlation ID:** links public response to internal logs, generated or reliably verified server-side.
- **Timestamp (if needed):** assists investigation without replacing trace IDs; avoid exposing unneeded structure.
- **Retry guidance:** provided only when the operation and system safely support retries.
- **Documentation link (if any):** public API docs, never internal paths.

Example safe error response for clients:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 30

{
  "type": "https://api.example.org/problems/service-temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Unable to complete the request at this time.",
  "code": "DEPENDENCY_UNAVAILABLE",
  "correlationId": "req-demo-8f3c"
}
```

The domain, correlation ID, Retry-After value, and text above are **illustrative examples**. Never emit `Retry-After` automatically unless an appropriate retry window is established. If the server does not know the previous operation's state, clients must never assume retrying a write request is safe.

### 6.2. HTTP Status Codes and Security Implications

| HTTP Status | Common Situation | Review Point |
|---|---|---|
| `400 Bad Request` | Malformed JSON, invalid data | Do not expose parser internals; safe validation |
| `401 Unauthorized` | Missing or invalid authentication credentials | Handle `WWW-Authenticate` where applicable; leak no credential info |
| `403 Forbidden` | Valid identity but insufficient permissions | Proceed no further toward operation or data |
| `404 Not Found` | Resource absent in visible scope or hidden per policy | Keep consistent; avoid resource enumeration |
| `409 Conflict` | Version or state-rule conflict | Avoid partial writes; conditional retry guidance |
| `413 Content Too Large` | Payload exceeds limit | Enforce at gateway and server; avoid resource exhaustion |
| `415 Unsupported Media Type` | Unsupported content type | Do not parse disallowed content types |
| `429 Too Many Requests` | Rate limit | Effective throttling; avoid leaking unneeded defense configs |
| `500 Internal Server Error` | Unexpected error | Generic response; protected internal logs/alerts |
| `502 Bad Gateway` | Gateway received invalid upstream response | Do not copy raw internal errors |
| `503 Service Unavailable` | Temporarily unresponsive | Designed fail-mode; never emit fake success |
| `504 Gateway Timeout` | Upstream gateway timeout | Never assert operation did not run without verification |

HTTP statuses cannot replace business error codes. Multiple validation failures may share `400` while clients need to know which field to correct; that feedback must still respect data limits and resource concealment.

### 6.3. Avoid Fake Successes

Returning `200 OK` with body `{"success": false}` for every error causes clients, proxies, monitoring, and retry logic to misinterpret state. Conversely, returning `500` for client input errors triggers bad retries and false alarms.

Designs should preserve protocol semantics, distinguish controlled business errors from infrastructure failures, and state clearly when an operation succeeded, failed, or remains indeterminate.

## 7. Reviewing Authentication and Authorization Errors

Identity and privilege errors sit at the heart of security design review because flawed decisions can cause **security bypasses**.

### 7.1. Authentication Failures

Reviewers must verify:

1. Are requests missing tokens or carrying invalid tokens rejected before touching resources?
2. Are issuer, audience, signature, expiry, and mandatory token claims validated?
3. Are revoked tokens, locked accounts, or expired sessions enforced per policy?
4. When the identity provider is unavailable, are checks skipped or client-sent data trusted?
5. Do public responses leak account existence, granular token rejection reasons, or internal info?
6. Are filter-chain errors handled independently from controller exceptions?

### 7.2. Authorization Failures

- Check permissions against **action, object, tenant, and context**, not broad roles alone.
- Denial must happen **before side effects**.
- Denied requests must never place unauthorized data into responses, caches, or unprotected logs.
- Batch/export/download flows must enforce equivalent permission rules as creation APIs.
- Where resource existence must be concealed, establish consistent `403`/`404` decisions and test them.
- When policy engines or authority sources fail, never default to permitting.

### 7.3. Preventing Disclosure via Login Errors

In systems facing account enumeration risks, external messages can standardize on "Invalid credentials" instead of distinguishing "Account not found" from "Incorrect password." Internally, log appropriate reason codes for operations. Also review response timing differences, login attempt limits, recovery flows, and side effects (sending email/SMS) that could reveal account status.

Never weaponize error hiding to degrade legitimate user support unnecessarily; base exact policies on threat models, UX needs, and real risks.

## 8. Reviewing Validation, Parsing, and Business Errors

Errors triggered by untrusted inputs must be handled differently from system errors:

| Scenario | Required Behavior | Risk If Misdesigned |
|---|---|---|
| Invalid JSON or oversized input | Reject early; bound size and processing time | Parser abuse, resource exhaustion |
| Malformed ID | Return safe contract error; do not query unauthorized data | Enumeration or malicious input in logs |
| ID owned by another tenant | Return no data or unauthorized existence info | Broken object-level authorization |
| Multi-field validation | Expose only permitted fields and errors | Echoing PII/secrets or system details |
| Update race condition | Handle optimistic locks/transactions properly | Lost updates or corrupted business state |
| Duplicate critical command | Idempotency or deduplication mechanisms | Double transactions, duplicate exports, double edits |
| Deleted/missing resource | Consistent response per policy | Accessing revoked data or information leakage |

### Error Messages Must Not Become XSS or Injection Channels

If an API echoes an input field into an error message, UIs may render unsafe content. Clients must render text safely (e.g., plain text, not arbitrary HTML), and servers must restrict reflected fields. Errors can also contain newlines or payloads causing log forging (*log injection*); structured logging and escaping mitigate this risk.

**Untrusted messages** can traverse multiple systems—handle them safely not only in browser responses, but also when sent to email, logging pipelines, webhooks, or operational dashboards.

## 9. Reviewing Exception Handling in Java/Spring Boot

Spring Boot typically produces errors across multiple layers:

- **Servlet filters and Spring Security filter chain** handle authentication/authorization at the HTTP boundary.
- **Spring MVC/controllers** handle request mapping, validation, and handler errors.
- **Service/domain** enforces business rules, object authorization, and transactions.
- **Repository/transaction layer** handles database exceptions and data state.
- **Async workers, schedulers, message listeners** typically bypass HTTP error mechanisms.

Each layer must define **which errors convert into external responses, which events require auditing, and who handles rollbacks/retries**.

### 9.1. Global Exception Handlers Are One Control, Not the Whole Solution

Illustrative example for Spring Boot 3 / Spring Framework 6 using `ProblemDetail` to return controlled messages. Related imports and configurations are omitted to highlight the core idea:

```java
@RestControllerAdvice
public class SafeApiErrorHandler {

    private static final Logger log =
        LoggerFactory.getLogger(SafeApiErrorHandler.class);

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException ex,
            HttpServletRequest request) {
        return problem(HttpStatus.BAD_REQUEST,
            "INVALID_REQUEST",
            "Request data is invalid.",
            request);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(
            Exception ex,
            HttpServletRequest request) {
        String correlationId = serverCorrelationId(request);
        // Never include ex.getMessage() or sensitive info in public responses.
        log.error("api_unhandled_error correlationId={} exceptionType={}",
            correlationId, ex.getClass().getSimpleName());
        return problem(HttpStatus.INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "Unable to process the request.",
            request);
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String detail,
            HttpServletRequest request) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(status.getReasonPhrase());
        body.setProperty("code", code);

        String correlationId = serverCorrelationId(request);
        if (correlationId != null) {
            body.setProperty("correlationId", correlationId);
        }
        return ResponseEntity.status(status)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    private String serverCorrelationId(HttpServletRequest request) {
        // Generated/verified earlier by a server-managed filter.
        return (String) request.getAttribute("serverCorrelationId");
    }
}
```

**Important limitations of this example:**

- This is abbreviated code, not a production-ready error-handling library to copy directly.
- Exceptions from the **Spring Security filter chain** are normally handled by `AuthenticationEntryPoint` or `AccessDeniedHandler`, not automatically routed through `@RestControllerAdvice`.
- Meaningful domain errors (e.g., state conflicts) need dedicated mappings instead of turning every business error into `500`.
- Logging in this example records only exception class and correlation ID to minimize disclosure risk. If stack traces are required for investigation, route them to protected logging channels with sensitive-data filtering.
- Correlation IDs must be created or verified by a trusted component; never blindly trust arbitrary client header values.
- Errors preceded by side effects must be handled at transaction/domain boundaries; handlers only format responses and cannot undo already-committed bad state.

### 9.2. Distinguishing Filter Errors from Controller Errors

A design should include a responsibility map:

```text
HTTP request
  -> Security filter chain
      -> No/invalid credential: AuthenticationEntryPoint
      -> Insufficient authority: AccessDeniedHandler
  -> Controller / service
      -> Validation/domain error: typed exception mapping
      -> Unexpected error: generic public response
  -> Background worker
      -> Retry / DLQ / alert / state transition
```

Implementing only `@ExceptionHandler(Exception.class)` still leaves different error pages coming from gateways, containers, security filters, or workers. Reviews must check **every boundary capable of emitting errors externally**.

### 9.3. Avoid Catch-and-Swallow

Dangerous pattern:

```java
try {
    auditService.recordGradeChange(actor, resultId);
    gradeRepository.updateGrade(resultId, newGrade);
} catch (Exception ignored) {
    return "OK"; // error swallowed; client assumes update succeeded
}
```

Never swallow errors just to keep pipelines or UX "green." Determine actual state, roll back or compensate properly, log findings on divergence, and respond accurately to callers. For critical audit events, design write order, mandatoriness, transaction boundaries, or outbox patterns so logging failures never leave ambiguous behavior or lost traceability.

## 10. Transactions, Partial Failures, and Consistency

When handling sensitive data, error handling must uphold **business invariants**—properties that must remain true even when a step fails.

Example invariants:

- Grade updates execute only by authorized subjects.
- No results are exported to another tenant.
- Each export request has a clear status and never grants out-of-bounds download privileges.
- Any successful grade change leaves an audit trail per policy.

### 10.1. Local Transactions

Database transactions group operations within one database engine to commit or roll back atomically. Yet **database transactions do not automatically cover emails, object storage, HTTP calls, or queues**.

Example:

```text
1. Save exam result to database.
2. Send "ResultPublished" event to message broker.
3. Return 200 OK.
```

If step 1 commits while step 2 fails, data is published without downstream receiving the event. Returning an error may prompt client retries that repeat business actions. Reviews must define transaction boundaries and side-effect synchronization.

A common approach is the **transactional outbox**: persist business mutations and outbox events inside the same database transaction, then let a publisher dispatch events from the outbox. Consumers still require controlled duplicate handling. This pattern does not yield end-to-end "exactly once" automatically; verify broker, producer, and consumer semantics.

### 10.2. Idempotency and Retries

**Idempotency** means executing the same operation one or more times yields business effects consistent with defined semantics. For resource creation or data exports, idempotency keys can be used:

- Bound to the exact subject/tenant, action type, and request fingerprint.
- Verified to ensure the key stays within the same privilege scope.
- Storing outcomes or processing statuses for an appropriate duration.
- Preventing clients from reusing keys to alter payloads undetected.
- Protecting the idempotency store against race conditions and cross-tenant access.

For example, a client resends an export request after a timeout. If the worker accepted the first attempt, the second should return the existing job's status (where policy allows) rather than spawning an uncontrolled duplicate export.

**Never blindly retry a write operation merely because the client saw `504`.** Timeouts indicate the response did not arrive on time; the server or downstream may still have executed the action.

### 10.3. Bounded Retries

| Factor | Review Question |
|---|---|
| Timeout | Are there per-hop timeouts and an overall deadline, or can requests hang indefinitely? |
| Retry budget | Are retry counts and total durations bounded? |
| Backoff/jitter | Do retries avoid synchronized thundering herds? |
| Idempotency | Is the action safe to re-run? |
| Circuit breaker | During sustained dependency failures, does traffic shed to failing sources? |
| State visibility | Do clients/workers know if a request is pending, completed, failed, or unknown? |
| Alerting | Are sustained failures detected, assigned owners, and acted upon? |

Retries are only one recovery tool. For authentication/authorization failures, bad inputs, or violated invariants, auto-retries rarely solve root causes and can create noise or hazardous behavior.

## 11. Workers, Message Queues, and Asynchronous Failures

Distributed architectures must never assume messages execute once. Workers may receive redelivered messages after timeouts, crash after creating files, or encounter permission changes while jobs sit queued.

### Job Lifecycles Must Be Explicitly Designed

```mermaid
flowchart TD
    A["API creates export request"] --> B{"Authorization valid?"}
    B -->|No| DENY["Deny, audit; create no job"]
    B -->|Yes| C["Create job with owner, tenant, status PENDING"]
    C --> D["Worker picks up job"]
    D --> E{"Still eligible to process?"}
    E -->|No| F["CANCELLED / REJECTED + audit"]
    E -->|Yes| G["RUNNING, read data within tenant scope"]
    G --> H{"Succeeded?"}
    H -->|Yes| I["COMPLETED, file/ACL/TTL verified"]
    H -->|Transient error| J["FAILED_RETRYABLE / bounded retry"]
    H -->|Permanent error| K["FAILED_FINAL / alert or DLQ"]
    J --> D
    I --> L["Download must check permissions per policy"]
```

### Mandatory Review Questions

1. What information does the job take from the client? Which fields must be re-verified from server sources?
2. How does the worker authenticate message origin and processing authority?
3. If user roles change or accounts lock after job creation, what is the handling policy?
4. When the worker writes the file successfully yet fails updating the database, how does cleanup and reconciliation work?
5. How many times are failed messages retried; when routed to a **dead-letter queue (DLQ)**, who handles them?
6. Does the DLQ contain sensitive data, tokens, or payloads needing encryption/access limits?
7. Are duplicate processing, concurrent job limits, and retry-storm prevention in place?
8. Do API statuses accurately reflect running, failed, or unknown job states?

Never display "export failed" to users while an accessible file remains sitting in object storage with a valid URL. Error handling must cover **state cleanup, privilege revocation, and side-effect reconciliation**.

## 12. Fail-Safe, Fail-Closed, Fail-Open, and Degraded Modes

These terms are often tossed around as slogans, yet designs must specify **conditions, boundaries, and consequences**.

- **Fail-safe / fail securely:** when errors occur, the system does not violate defined security and safety objectives. Exact behavior depends on the domain.
- **Fail-closed:** disallows executing an action when mandatory conditions cannot be verified.
- **Fail-open:** continues permitting actions despite an unavailable control; can increase availability at the cost of higher risk.
- **Degraded mode:** provides only a limited subset of functions, relying on still-valid evidence or requiring extra verification.

| Situation | Typical Design Consideration |
|---|---|
| Policy engine unavailable during personal data export | Deny or defer; never grant default access |
| Public catalog service cannot reach cache | May serve cached data within freshness bounds if privacy unaffected |
| KMS unavailable when decrypting secrets | Never skip encryption or use hardcoded secrets; fail per policy |
| Audit sink briefly unreachable during admin privilege change | Determine if synchronous audit is mandatory; consider durable queuing or deny if un-auditable |
| Quota/rate-limit service fails | Per-API-tier policies; avoid skipping protections on sensitive endpoints |
| Database read replica lags on permission updates | Bound lag windows, cache invalidation, and authoritative permission checks |

Designs must explain **why** choices match risk appetite and service obligations. Not every resource demands identical fail-closed behavior; halting a high-availability critical system entirely can also cause severe harm.

## 13. Logging, Auditing, and Correlation IDs

Safe error handling requires enough forensic data, yet **logs must not dump everything**.

### 13.1. Distinguishing Public Responses from Internal Events

| Audience | What to Provide | What Not to Provide |
|---|---|---|
| User / API client | Stable error code, safe message, correlation ID, retry guidance if safe | Stack traces, SQL, tokens, internal topology, other tenants' data |
| Application log | Error code, event type, request/trace ID, component, timestamp, status, minimal scope | Secrets, session cookies, passwords, raw sensitive payloads |
| Security audit event | Actor, action, minimal resource reference, decision, policy, outcome, correlation | Unnecessary exam content, unrelated PII |
| Alert / incident record | Severity, scope, impact, owner, evidence source, and remediation steps | Uncontrolled extracts of secrets or sensitive data |

### 13.2. Correlation IDs Are Not Authentication Proof

Correlation IDs stitch together records of one request across gateways, services, and workers. Best practices:

- Generate or strictly validate IDs at trust boundaries.
- Normalize format and length to prevent log injection or oversized IDs.
- Propagate through internal trace contexts per policy.
- Never allow client-chosen IDs to identify subjects or grant permissions.
- Maintain log access controls, retention, and clock synchronization.

A correlation ID in a response is useful only if corresponding records can be queried and accurately link to the real event.

### 13.3. Which Errors Must Be Logged?

- Security-relevant authorization denials or policy violations.
- Rejected credentials with appropriate granularity and minimization.
- Failed, rolled-back, retried, or compensated sensitive operations.
- Critical dependency outages, expired caches, or impaired revocation paths.
- Repeated anomalies such as enumeration, brute force, retry storms, or malicious uploads.
- Configuration changes to error mappings, fail-modes, policies, or disabled logging.

Avoid treating every `404` as a security incident or logging full requests exhaustively in ways that waste storage and leak data. Apply classification, aggregation, and sampling aligned with audit requirements while preserving critical events.

## 14. End-to-End Example: Multi-Tenant Report Export API and Worker

### 14.1. Design Context

A Java/Spring Boot system serves multiple schools. Instructors have permissions to export results for assigned classes. Flow:

1. User sends request via API gateway.
2. Spring Security authenticates identity.
3. `report-service` verifies export permissions for `classId`.
4. Job is enqueued.
5. Worker reads data and creates file in object storage.
6. User downloads file via authorized endpoint/download link.

Objective: **no one can export or download unauthorized data, and errors never leave behind policy-violating files, jobs, or records**.

### 14.2. Error Scenarios to Review

| ID | Error Scenario | Risk | Expected Behavior |
|---|---|---|---|
| ERR-01 | Instructor token expires before job creation | Authentication bypass | Reject before job creation; no token in logs |
| ERR-02 | `classId` belongs to Tenant B while user is in Tenant A | BOLA/IDOR and enumeration | Deny or return not found per policy; conceal Class B |
| ERR-03 | Policy engine times out during export check | Fail-open, data disclosure | Create no job until verified, or follow approved degraded policy |
| ERR-04 | DB commits job creation yet response times out | Duplicate job on client retry | Idempotency, return consistent job status |
| ERR-05 | Worker creates file yet crashes before marking COMPLETED | Orphaned file or leaked link | Reconciliation/cleanup, tight ACLs/TTL, safe retries |
| ERR-06 | Instructor permission revoked while job queued | Stale privilege used after revocation | Recheck per policy, cancel or restrict job |
| ERR-07 | Object storage returns error containing internal bucket path | Information disclosure | Map internal error to safe message |
| ERR-08 | Client accesses expired download link | Reveals resource state or reopens access | Consistent denial, audit proportional to risk |
| ERR-09 | Same message delivered to worker twice | Duplicate side effects | Idempotent processing, no invalid file creation |
| ERR-10 | DLQ fills or monitoring disconnects | Blindness, lingering stalled errors | Backpressure, alerting, runbook, and handling mechanism |

### 14.3. Unsafe Design That Must Be Caught

```text
POST /api/export
  if authService.check(actor, classId) throws Timeout:
      continue  // error turns into authorization permit

  queue.publish({ tenantId: request.tenantId, classId: request.classId })
  return { status: "success" }

Worker:
  file = exportAllRows(job.tenantId, job.classId)
  if storageUploadFails:
      log.warn("upload failed: " + exception.message)
  markCompleted(job.id)
```

Issues:

- Authorization timeout turns into allow.
- Worker trusts client-asserted `tenantId`.
- API returns success without establishing job status.
- Worker marks completed despite upload failure.
- Logs may capture sensitive vendor exception messages.
- No idempotency, retry policy, cleanup, or download authorization.

### 14.4. Improved Design

1. **Validate request:** check format and bounds; derive identity from security context, never trust client-asserted roles/tenants.
2. **Authorize before side effects:** verify permissions for the server-resolved class and tenant.
3. **Handle auth dependency failure:** if unable to verify permissions, do not create sensitive exports; log event and return safe error.
4. **Persist job transactionally:** create job in `PENDING` state with bound owner, tenant, policy context, and idempotency key.
5. **Publish reliably:** use an outbox or equivalent pattern to avoid losing messages between commit and publish.
6. **Verify in worker:** check message origin, job state, and policy conditions at execution time.
7. **Process idempotently:** prevent duplicate execution; upload via temp path with ACLs, TTL, and cleanup.
8. **Finalize atomically where possible:** move job to `COMPLETED` only when all conditions succeed; reconcile side effects spanning non-transactional stores.
9. **Secure download:** enforce authorization or time-bounded access mechanisms per design before serving files.
10. **Observe and recover:** record state transitions, correlation IDs, error codes, retry counts, alerts, and DLQ routing criteria.

This design is an architectural recommendation requiring tailoring to technology, threat models, and service needs. **Security cannot be concluded from diagrams alone**; verify implementation and actual deployment.

### 14.5. Illustrative Error Contract

| Case | Job Creation HTTP API | Job State | Audit / Monitoring Conditions |
|---|---|---|---|
| Unauthenticated | `401` | Not created | Log auth failure per policy |
| No export permission | `403` or `404` per policy | Not created | Log denial; leak no class/tenant |
| Invalid payload | `400` | Not created | Log bounded validation error |
| Job created successfully | `202 Accepted` | `PENDING` | Log owner, ID, and correlation |
| Valid matching idempotency key | Return current job status per contract | No duplicate created | Deduplication trace present |
| Transient dependency down pre-creation | `503` or appropriate code | Not created if uncommitted; if ambiguous, provide status lookup | Alert and traceability |
| Worker fails after accepting job | Status query API per contract | `FAILED_RETRYABLE` / `FAILED_FINAL` | Retry count, DLQ, owner |
| Download permission revoked | `403` or `404` per policy | May become `CANCELLED` / `EXPIRED` | Log denial and cleanup |

`202` only means the request was **accepted for processing**, not that the job finished. Designs must provide trustworthy status lookups and block callers from inspecting other tenants' jobs.

## 15. Verification Plan and Assurance Evidence

Error handling review is complete only when you know **how each control will be proven**.

### 15.1. Claim → Criteria → Evidence Matrix

| Assurance Claim | Criteria to Prove | Evidence to Collect |
|---|---|---|
| **CLM-ERR-01: Public errors disclose no secrets** | Responses omit stack traces, SQL, secrets, cross-tenant data | Contract review, negative API tests, response samples |
| **CLM-ERR-02: Auth failures create no side effects** | Bad/expired tokens or denials create no jobs/files/DB writes | Security filter tests, DB/job assertions, audit events |
| **CLM-ERR-03: Policy timeouts never open access** | When auth source fails, sensitive exports do not run outside policy | Failure injection tests, policy traces, service logs |
| **CLM-ERR-04: Retries never duplicate effects** | Identical valid requests behave per idempotency contract | Concurrency/integration tests, DB state, worker logs |
| **CLM-ERR-05: Partial failures preserve safe state** | Failed uploads, worker crashes, retries never leak files or falsely mark completed | Chaos/failure tests, storage ACL review, reconciliation logs |
| **CLM-ERR-06: Errors trace cleanly** | Correlation IDs link responses, gateway, service, worker, and audits | Log sampling, distributed traces, event schemas |
| **CLM-ERR-07: Error contract is consistent** | All layers emit status/code/message per specification | API contract tests across gateway/MVC/security |
| **CLM-ERR-08: Log channels never leak sensitive data** | Logs, alerts, and error telemetry filtered, access-controlled, retained properly | Log reviews, redaction tests, access audits |
| **CLM-ERR-09: System recovers within bounds** | Timeouts, backoff, DLQ, circuit breakers prevent retry storms | Load/fault-injection tests, metrics, and runbooks |

### 15.2. Representative Test Cases

| Test | Operation | Expected Result |
|---|---|---|
| Invalid JWT | Send JWT with bad signature or audience | Rejected; business logic untouched; response omits token |
| Cross-tenant request | Tenant A user requests Tenant B data | Denied; no side effects; existence hidden per policy |
| Policy service timeout | Simulate timeout during permission check | Fail-mode matches policy; no unauthorized export |
| Malformed JSON | Send oversized, malformed, control-char payloads | Proper status; dangerous/sensitive data not echoed |
| Unhandled exception | Trigger exception in test environment | Generic error, correlation ID; protected logs |
| Duplicate request | Send identical command concurrently or retry after timeout | Single business effect per idempotency contract |
| Database transaction failure | Inject failure between two update steps | Rollback or defined state; no broken invariants |
| Queue redelivery | Redeliver identical message | No duplicate files/records/access |
| Worker crash after upload | Crash after creating file yet before updating job | Cleanup/reconciliation; file inaccessible unlawfully |
| Credential/role revocation | Revoke permissions while job is processing | Revocation policy applied, job/file bounded in time |
| Downstream returns sensitive error | Simulate error with fake hostname/SQL/token | Public error omits sensitive strings |
| Retry storm | Keep downstream failing under rising load | Bounded retries, backpressure, metrics, resource limits preserved |

**Inspect both responses and system state.** A `403` test checking only HTTP status while ignoring databases, queues, files, or audits can miss unauthorized side effects committed before the error returned.

### 15.3. Negative Test Example in Spring Boot

Pseudo-integration test using `MockMvc`; assumes prebuilt test fixtures and a `404` policy to conceal cross-tenant resource existence:

```java
@Test
void crossTenantExportMustNotCreateJob() throws Exception {
    String tokenA = tokens.forTeacher("tenant-A", "teacher-A");
    UUID classInTenantB = fixtures.classIdOf("tenant-B");

    mockMvc.perform(post("/api/reports/export")
            .header("Authorization", "Bearer " + tokenA)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"classId\":\"" + classInTenantB + "\"}"))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"));

    assertThat(jobRepository.countForClass(classInTenantB)).isZero();
    assertThat(storageProbe.containsExportFor(classInTenantB)).isFalse();
}
```

This illustrates verification intent, not runnable standalone code: `tokens`, `fixtures`, `jobRepository`, and `storageProbe` are hypothetical test helpers. In practice, check all side-effect-capable layers, reset state between tests, and verify no alternate path bypasses the policy.

### 15.4. Tie Evidence to Real Versions

A pass result is valid only when specifying:

- Risk ID, requirement, control, claim, and acceptance criteria.
- Design, ADR, API error contract version, and policy.
- Commit, build ID, artifact digest, environment, and test configuration.
- Tools, versions, simulated data, fault injections, and timestamps.
- Expected/actual outcomes, sanitized logs/traces, DB/job/storage assertions.
- Coverage level, untested cases, assumptions, and limitations.
- Reviewer, finding status, remediation commit, and retest result if applicable.

Only when evidence matches the relevant build and environment should claims pass within scope. Code review or dashboard screenshots never replace negative tests on error-handling paths.

## 16. Finding Records and Design Review Decisions

When unsafe error-handling architecture is discovered, write findings specific enough for engineering fixes and reviewer verification:

```yaml
review_id: "SDR-ERROR-DEMO-01"
scope: "Export report API, worker, and object storage"
design_version: "proposal-v3"
finding:
  id: "F-ERR-01"
  title: "Policy service timeout leads to permitting export"
  risk_scenario: "User exploits timeout to bypass permission checks"
  affected_asset: "Multi-tenant academic results and data"
  severity: "HIGH (illustrative, must be assessed per organizational criteria)"
  current_status: "OPEN"
  owner: "report-service engineering lead"
  recommended_action:
    - "Never treat timeout as allow"
    - "Design fail-mode for sensitive data exports"
    - "Log with correlation ID without exposing data"
  verification_criteria:
    - "Fault-injection test: policy timeout creates no job"
    - "Negative test: no unauthorized file or database record created"
    - "Review error response and audit event"
  residual_risk: "Inconclusive until remediation is verified"
  approval: "Required from authorized risk owner if exception requested"
```

This is an **illustrative record**, not a real finding. Issues require **review and retest** before closure; if temporarily accepted, the record must identify the risk owner, authorized approver, compensating controls, expiration, and re-evaluation conditions.

### Appropriate Review Statuses

| Status | When to Use |
|---|---|
| **Accepted within scope** | Design adequately meets criteria and documented assumptions |
| **Accepted with conditions** | Mandatory controllable actions exist; conditions approved |
| **Changes required** | Design carries unacceptable risks or dangerous fail-modes |
| **Insufficient information** | Side effects, transactions, retries, or error permissions are unclear |
| **Escalated** | Issue exceeds review group authority or risk threshold |

**Design approval does not mean deployed software satisfies claims.** Design review outcomes must link to development, CI/CD, and operational verification plans.

## 17. When Must Error Handling Be Re-Reviewed?

Error flows change when:

- Moving from synchronous APIs to queues/workers.
- Adding new services or switching identity, storage, payment, or email providers.
- Changing token, policy, role, tenant, or revocation mechanisms.
- Changing transaction boundaries, cache strategies, or retry/circuit-breaker configs.
- Switching databases, message brokers, clouds, or network gateways.
- Exposing new admin, export, bulk import, or partner APIs.
- An incident leaks data via errors, causes a retry storm, loses audits, or creates duplicate side effects.
- Changing error contracts, client messaging, or logging/observability pipelines.

Re-reviews should focus on the **design delta** and cascading effects across dependent components. Changing how a worker operates means prior controller tests no longer prove invariants hold.

## 18. Metrics and Monitoring Effectiveness

| Metric | Use | Limitations |
|---|---|---|
| **Sensitive error disclosure findings** | Track leaks through APIs/logs | Few findings may reflect lack of testing |
| **Unhandled exception rate** | Detect spikes in unexpected failures | Must separate controlled business errors |
| **Auth deny without side effects** | Share of tests/checks proving denials perform no mutations | Test coverage must span primary paths |
| **Timeout/retry rate** | Track unstable dependencies and retry storms | High retries are not solely downstream faults |
| **Duplicate job prevention** | Duplicate request counts and idempotency efficacy | Inspect actual state, not just request counts |
| **DLQ age/depth** | Spot unrecoverable failures and growing backlogs | Requires owners/retention and safe payload handling |
| **Partial-failure reconciliation latency** | Time resolving files/jobs/records in ambiguous states | Needs defined end states and SLAs |
| **Error contract compliance** | Share of APIs adhering to status/code/schema | Does not prove absence of vulnerabilities |
| **Correlation coverage** | Share of critical errors linked across logs/traces/audits | Does not replace log data protection |
| **Critical failure-mode test coverage** | Share of key failure scenarios with current tests | Must assess test quality, not just test IDs |

**Never optimize error counts by swallowing exceptions or converting errors into `200`.** Metrics must reflect true behavior and detection/remediation capability; fewer reported errors do not equal lower risk.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Improvement |
|---|---|---|
| Returning `ex.getMessage()` or stack traces externally | Exposes schemas, PII, secrets, topology | Controlled error mapping, redaction |
| Turning every error into `500` | Bad client retries, poor classification | Error taxonomy and API contract |
| Turning every error into `200` | Loses protocol semantics and monitoring | Proper statuses, clear job states |
| Authorization timeout becomes allow | Privilege bypass on infra failures | Risk-based fail-mode, verified via fault injection |
| Reviewing only `@RestControllerAdvice` | Misses gateway, security filters, workers | Review all error boundaries |
| Catching exceptions and ignoring them | Corrupted business state, lost trails | Rethrow/map properly, rollback/compensate |
| Unbounded retries | DoS, load amplification, duplicate actions | Timeouts, budgets, backoff, jitter, idempotency |
| Checking HTTP status codes only | Side effects may already have occurred | Assert DB, queue, storage, logs/audits |
| Trusting client headers as correlation IDs | Log injection, trace confusion | Generate/validate at server trust boundary |
| Logging full requests on errors | Data leaks, retention violations | Structured logs, minimization, masking |
| No cleanup design after partial failures | Orphaned files, accessible links | Reconciliation, TTL, strict storage rights |
| Not re-reviewing when going async | Duplicate, revocation, and ordering bugs | Delta design reviews and failure tests |

## 20. Practical Checklist for Error Handling Review Sessions

### Error Contracts and Outbound Information

- [ ] Validation, authentication, authorization, business, dependency, and internal errors classified?
- [ ] HTTP statuses, error codes, and messages follow a consistent API contract?
- [ ] Public responses omit stack traces, SQL, credentials, PII, and other tenants' data?
- [ ] Appropriate anti-resource/user-enumeration policies defined?
- [ ] Clients can distinguish retryable/non-retryable and indeterminate states?

### Protecting Privileges and Consistency

- [ ] Authn/authz errors create no side effects prior to denial?
- [ ] Clear fail-modes defined when IdP, policy engine, or KMS is unavailable?
- [ ] Timeouts or exceptions never default to granting permissions?
- [ ] Transactions, rollbacks, and non-database side effects analyzed?
- [ ] Bounded retries and idempotency enforced on sensitive operations?
- [ ] Queues/workers have DLQs, duplicate prevention, job states, and cleanup?
- [ ] File/report access post-completion still checks permissions?

### Operability and Assurance

- [ ] Logging/auditing has trusted correlation IDs, redaction, retention, and access control?
- [ ] Alerts/runbooks assign owners for unrecoverable failures?
- [ ] Error boundary diagram covers gateway, filters, controllers, services, DB, workers?
- [ ] Each critical failure mode has requirements, claims, and negative tests?
- [ ] Tests verify responses **and** actual side effects?
- [ ] Evidence tied to design version, commit/build, environment, and fault injection?
- [ ] Findings have owners, actions, deadlines, retests, and risk decisions?
- [ ] Re-review triggers defined when architecture changes?

Checklists remind us of scope. A valuable review must prove material risk scenarios **are understood, designed for, and carry verifiable criteria**.

## 21. Scenario Exercise

A Java/Spring Boot service exposes a report-creation endpoint:

1. Gateway validates JWT.
2. Controller accepts `tenantId` passed by the client.
3. Service calls `authorization-service` to check permissions.
4. When the auth service times out, code logs a warning and continues.
5. Service submits a job to a queue.
6. Worker reads the database and uploads a file.
7. If upload fails, the worker logs the exception and marks the job `COMPLETED` to avoid retries.
8. API returns `200 OK` immediately upon receiving the request.

**Tasks:**

1. List at least five security/integrity/availability failure points in the design.
2. Classify errors by category and define an appropriate error contract.
3. Rewrite the flow using fail-safe and least-privilege principles, separating API job acceptance from job completion.
4. Design idempotency and redelivered-message handling.
5. Propose three negative tests for authorization failures and two tests for partial failures.
6. Propose an audit event structure that leaks no sensitive data.
7. Write an assurance claim for "never create a job when permissions cannot be verified," along with evidence and passing criteria.
8. Explain how to log a finding if insufficient information exists regarding how the worker cleans up orphaned files.

**Self-assessment guidance:** Sound answers point out that gateway authentication does not replace object/tenant authorization; timeouts must never default to allow; workers must never trust client-selected tenants; failed uploads cannot be marked completed; clients must not mistake job acceptance for report completion; retries require idempotency, state machines, and side-effect evidence.

## 22. Self-Review Questions

1. Why is error handling part of security architecture rather than merely code-level exception handling?
2. Distinguish public error messages, internal diagnostic logs, and security audit events.
3. How should `401`, `403`, `404`, and `503` be weighed concerning permissions and resource enumeration?
4. Why cannot `@RestControllerAdvice` catch all errors in Spring Security filter chains and background workers?
5. What can happen when a client retries a write request after `504 Gateway Timeout`?
6. What problem does transactional outbox solve, and why do consumers still need idempotency?
7. When should fail-closed or degraded modes be used instead of fail-open?
8. Which states beyond HTTP status must authorization-denial tests inspect?
9. What evidence can prove no export files leaked after a worker crash?
10. Which architectural changes invalidate prior error-handling review conclusions?

## 23. Key Takeaways

- **Error handling review** evaluates how a system preserves security objectives along **failure paths**, not just the happy path.
- Error contracts must be clear without exposing secrets, unauthorized data, or internal details; gateways, security filters, controllers, services, and workers all need examination.
- Authentication and authorization failures must **produce no unauthorized side effects**. When mandatory conditions cannot be verified, apply risk-based designed fail-modes.
- Partial failures, timeouts, and retries in distributed systems require transaction boundaries, idempotency, state machines, cleanup, and recovery mechanisms.
- Logging, correlation, and auditing must enable traceability without becoming information-leakage sources.
- Security assurance links **risk → requirement → design control → claim → negative tests → evidence → finding → decision**.
- A reviewed design does not prove implementation correctness; test and collect evidence against the exact build, configuration, and environment.

### Guiding References

- **OWASP Error Handling Cheat Sheet:** principles for error handling, managing response details, and logging.
- **OWASP Logging Cheat Sheet:** events to log, log structuring, data protection, and log-injection prevention.
- **OWASP REST Security Cheat Sheet:** access control, error codes, and API security.
- **OWASP Application Security Verification Standard (ASVS):** reference for application security requirements and verification criteria.
- **RFC 9457 — Problem Details for HTTP APIs:** standard format for conveying error details in HTTP APIs.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** secure development and verification in the SDLC.
- **NIST SP 800-53 — Security and Privacy Controls:** control references for access control, auditing, resilience, and integrity.

Reference sources provide general principles. When applying them, consult the appropriate document versions, account for business specifics, evaluate contextual risk, and verify failure behaviors on the actual system.
