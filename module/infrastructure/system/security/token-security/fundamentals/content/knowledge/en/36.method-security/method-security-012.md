# Auditing decisions at the method boundary in Spring Security

**Chapter:** Method security  
**Topic:** Auditing decisions at the method boundary  
**Scope:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS — trust model and security token lifecycle; JWTs, opaque tokens, access tokens, refresh tokens; authentication, authorization, OAuth 2.0/OIDC; validating claims, scopes, audiences, storage, revocation, and defenses against stolen/replayed tokens.

## 1. Why audit right at the method boundary?

In Spring Security, an HTTP request may traverse multiple layers before reaching business logic: the bearer token authentication filter, endpoint permission checks, controller, service, repository, and database. The **method boundary** is the boundary immediately before or after invoking an application method, where **method security** can decide to allow or deny based on principal, authorities, parameters, and return objects.

For example, a user holds an order-reading scope, yet is only permitted to view orders for tenant A. The API **GET /api/tenants/tenant-b/orders/123** may pass preliminary HTTP checks requiring authentication, then be denied at **OrderService.readOrder(...)** because the tenant does not match.

If the system logs only **HTTP 403**, operators do not know which policy denied the call, which action was requested, or which service made the decision. Conversely, logging every method invocation without recording the permission check outcome fails to produce a meaningful authorization audit trail.

**Auditing decisions at the method boundary** means recording a structured event capturing:

- **Who** is requesting: authenticated subject, client, or service account (from verified data).
- **What** they want to do: business action name and target resource.
- **Where**: tenant, method, or applied policy ID.
- **Authorization check outcome**: **PERMIT** or **DENY**, along with a safe reason code.
- **Under what context**: timestamp, request/trace ID, authentication source, and policy version if applicable.

Auditing supports investigating unauthorized access, verifying least-privilege policies, correlating permission changes across the token lifecycle, and detecting signs of stolen or replayed tokens. However, **auditing does not replace authorization enforcement**: when the decision is DENY, the call must genuinely be blocked.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **authorization decision**, **business execution outcome**, and **HTTP outcome**.
2. Identify where Spring Security executes **@PreAuthorize** and **@PostAuthorize**; pinpoint cases that bypass method interceptors.
3. Design an **authorization decision event** with sufficient context without leaking tokens or unnecessary personal data.
4. Implement recording both **PERMIT** and **DENY** within a method security policy; handle the relationship between tenant claims and authorities properly.
5. Test auditing for invalid tokens, wrong permissions, cross-tenant access, business errors, and permission changes.

## 2. Distinguishing three easily confused outcomes

Suppose **OrderService.readOrder("tenant-a", id)** is permitted by policy. The repository then finds no matching record. This produces:

| Aspect | Outcome | Interpretation |
|---|---|---|
| Authentication | Succeeded | Access token is valid for the API |
| Authorization decision | **PERMIT** | User has read permission in tenant-a |
| Business outcome | **NOT_FOUND** | No order with the requested ID exists in tenant-a |
| HTTP response | 404 | Controller/API response; does not mean access was denied |

Another example: a token carries **tid = tenant-a**, yet the request attempts to access **tenant-b**.

| Aspect | Outcome | Interpretation |
|---|---|---|
| Authentication | Succeeded | Token authenticated |
| Authorization decision | **DENY** | Policy blocked because tenant does not match |
| Business outcome | **NOT_EXECUTED** | Business logic was never invoked |
| HTTP response | Typically 403 | Authenticated but insufficient permissions |

Conversely, if a JWT is expired or has the wrong audience, the Resource Server rejects the token **before invoking the service**. This typically returns **401 Unauthorized** and **no authorization decision exists at the method boundary**. Achieving a complete system-wide audit trail requires combining authentication auditing at filters/resource servers with authorization auditing at methods.

**Important rule:** Never infer **PERMIT** solely because an API returns 200, never infer **DENY** solely because an API returns 403, and never treat a business exception as an authorization check result. Each event source must record strictly what it directly observes.

## 3. Where checks and audits happen in the token security flow

~~~mermaid
flowchart TD
    C[Client calls API with access token] --> A[Bearer token authentication]
    A --> B{Authenticate and validate token?}
    B -->|No| U[401 + authentication audit]
    B -->|Yes| H[HTTP authorization]
    H -->|Deny| X[403 + HTTP authorization audit]
    H -->|Allow| M[Controller invokes Spring-managed service proxy]
    M --> P{Method authorization policy}
    P -->|DENY| D[Record decision=DENY]
    D --> F[Block call - typically 403]
    P -->|PERMIT| G[Record decision=PERMIT]
    G --> S[Execute service]
    S --> R[Repository filters by tenant]
    R --> O[Business result / business error]
~~~

The **method boundary** usually sits at the Spring AOP proxy wrapping the protected method, which does not necessarily coincide with the HTTP entry point. A service can also be invoked from a scheduled job, messaging consumer, or another service: if the call goes through the proxy with an appropriate security context, method security rules still apply.

With Spring Security 6, **@EnableMethodSecurity** enables authorization interceptors/managers for the corresponding annotations. Common mechanisms:

| Mechanism | Evaluation timing | Audit considerations |
|---|---|---|
| **@PreAuthorize** | Before method execution | Suitable for blocking read/write operations upfront with permission checks |
| **@PostAuthorize** | After method returns, before returning to caller | Can inspect **returnObject**, though business logic has already run |
| **@PreFilter** | Filters collection arguments before execution | Distinguish element filtering from the decision to permit running the method |
| **@PostFilter** | Filters returned collection | Filtered-out elements must not be interpreted as an HTTP 403 |
| **@Secured**, **JSR-250** | Checks permissions per corresponding annotation | Does not natively carry tenant context or business reason codes |

For actions that **mutate state or cause side effects**, check upfront prior to execution. Placing only **@PostAuthorize** after a money transfer, email dispatch, or database update means a late DENY is not guaranteed to reverse already-occurred effects.

### 3.1. Method security and HTTP security complement each other

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

The example uses Spring Security 6 / Spring Boot 3 and requires imports for **@Configuration**, **@Bean**, **@EnableMethodSecurity**, **HttpSecurity**, **SecurityFilterChain**, and **Customizer** from their corresponding packages. The illustrative config assumes a trusted **JwtDecoder** verifying signature, issuer, validity window, and **audience** for the API. HTTP definitions here only require an authenticated caller; the **service** decides finer-grained permissions.

**@EnableMethodSecurity** does not automatically audit every method in the application. Only methods with matching policies and calls actually routed through Spring proxies or configured interceptors are evaluated at this boundary.

## 4. Designing the authorization decision event schema

Events should have a **stable structure** using codes instead of free-form prose, sufficient for filtering/alerting and trace correlation without reading raw tokens.

Example:

~~~json
{
  "event_type": "METHOD_AUTHORIZATION_DECISION",
  "occurred_at": "2026-11-23T03:25:00Z",
  "correlation_id": "req-7a2c",
  "trace_id": "trace-c91e",
  "service": "orders-api",
  "policy_id": "order.read.v1",
  "method": "OrderService.readOrder",
  "action": "orders.read",
  "subject_id": "user-123",
  "client_id": "portal-web",
  "tenant_id": "tenant-b",
  "resource_type": "order",
  "resource_id": "order-456",
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "token_type": "access_token",
  "issuer_id": "company-idp",
  "audience_check": "PASSED"
}
~~~

This is an **illustrative schema**, not a default Spring Security event format. Additional fields must come from valid sources:

| Field | Meaning | Notes |
|---|---|---|
| **occurred_at** | Timestamp of decision, preferably UTC | Use server timestamp; never take time from the client |
| **service / method / policy_id** | Where the policy was enforced | A stable policy ID is better than relying solely on refactorable method names |
| **subject_id / client_id** | Verified subject and OAuth client | Avoid logging email, name, or phone number unnecessarily |
| **tenant_id** | Requested tenant or schema-verified tenant | Name clearly if storing both **requested_tenant_id** and **token_tenant_id** |
| **resource_type / resource_id** | Resource type and target identifier | May require pseudonymization/hashing if sensitive; avoid dumping full objects |
| **decision** | **PERMIT**, **DENY**, or explicitly defined status | Never conflate with **BUSINESS_FAILED** or system errors |
| **reason_code** | Short code: **MISSING_PERMISSION**, **TENANT_MISMATCH**, **POLICY_DENIED** | Internal codes do not necessarily belong in client responses |
| **correlation_id / trace_id** | Links to request and distributed tracing | Sanitize request ID sources to prevent log injection |
| **issuer_id / audience_check** | Verified token validation metadata | Never infer from an unvalidated JWT |
| **policy_version** | Rule version when policies change | Useful when investigating why access changed over time |

**Never log** access tokens, refresh tokens, authorization codes, session cookies, API keys, JWT signatures, full JWT payloads, secrets, or unrelated business data. Claims such as **jti**, **sub**, and **sid** can be identifying; log them only if genuinely required for investigation, under proper access/retention controls, and consider hashing or truncating.

Denial reasons should come from a finite code set. For example, **TENANT_MISMATCH** helps security teams spot cross-tenant probes while the client response can simply be **Access denied** to avoid disclosing excessive detail about policies or memberships.

## 5. Spring Security example: auditing both PERMIT and DENY at a method

Suppose the Authorization Server issues a **JWT access token** for **one active tenant**, with custom claim **tid = tenant-a** and scope **orders.read**. At the Resource Server, the JWT has been validated and the scope mapped to **SCOPE_orders.read**. The order-read rule is:

> Permit only when the principal is authenticated via JWT, the tenant in the path matches the validated tid claim, and the principal holds the SCOPE_orders.read authority.

Because **SCOPE_orders.read** may be a shared API scope, that scope alone must not imply permission across all tenants. If the system uses opaque tokens, extract tenant and authorities from the introspected principal rather than directly using the **JwtAuthenticationToken**-specific code below.

### 5.1. Defining the event and audit sink

~~~java
import java.time.Instant;

public record MethodAuthorizationAuditEvent(
    Instant occurredAt,
    String policyId,
    String action,
    String subjectId,
    String requestedTenantId,
    String resourceId,
    String decision,
    String reasonCode,
    String correlationId
) {}

public interface MethodAuthorizationAuditSink {
    void record(MethodAuthorizationAuditEvent event);
}
~~~

**MethodAuthorizationAuditSink** is an application-owned port. Implementations can emit JSON logs to a centralized collector, message queue, or controlled audit store. Avoid placing external API calls or slow database writes directly inside SpEL; choose an audit write strategy suited to durability, performance, and data protection requirements. The example below invokes **sink.record(...)** to show the exact point where the event originates.

### 5.2. Policy evaluating and recording the decision together

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.slf4j.MDC;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component("orderReadPolicy")
public class OrderReadPolicy {
    private final MethodAuthorizationAuditSink auditSink;

    public OrderReadPolicy(MethodAuthorizationAuditSink auditSink) {
        this.auditSink = auditSink;
    }

    public boolean allow(Authentication authentication,
                         String requestedTenantId, UUID orderId) {
        JwtAuthenticationToken jwt =
            authentication instanceof JwtAuthenticationToken token ? token : null;

        String tokenTenantId =
            jwt == null ? null : jwt.getToken().getClaimAsString("tid");

        boolean tenantMatches = jwt != null
            && tokenTenantId != null
            && !tokenTenantId.isBlank()
            && Objects.equals(tokenTenantId, requestedTenantId);

        boolean hasReadScope = jwt != null
            && jwt.getAuthorities().stream()
                .anyMatch(authority ->
                    "SCOPE_orders.read".equals(authority.getAuthority()));

        boolean permit = tenantMatches && hasReadScope;

        String reason = jwt == null ? "NO_VALID_JWT_CONTEXT"
            : !tenantMatches ? "TENANT_MISMATCH"
            : !hasReadScope ? "MISSING_PERMISSION"
            : "POLICY_PERMITTED";

        String subject = jwt == null ? "unknown" : jwt.getToken().getSubject();

        auditSink.record(new MethodAuthorizationAuditEvent(
            Instant.now(),
            "order.read.v1",
            "orders.read",
            subject,
            requestedTenantId,
            orderId == null ? null : orderId.toString(),
            permit ? "PERMIT" : "DENY",
            reason,
            MDC.get("correlationId")
        ));

        return permit;
    }
}
~~~

In this design, **a single policy function** evaluates all conditions and emits **one PERMIT or DENY event** per invocation. Because the policy receives an `Authentication` built by the Resource Server, the **tid** claim is trusted only after the JWT has passed authentication and validation in the prior layer. The name **order.read.v1** is an application-chosen policy governance ID.

**Note on audit scope:** A PERMIT event is recorded **when the permission check allows execution to proceed**, before the repository is called. It does not assert that the order was found or the request succeeded. If the policy is bypassed (missing interceptor, direct non-proxied call), no audit event is emitted. If the token is blocked at an upstream filter before the service, this policy function is also not called.

**Note on reasons:** In the example, a token missing tid receives **TENANT_MISMATCH**; in production you may split out **TENANT_CONTEXT_MISSING** for sharper monitoring. Do not rely on **authentication.getName()** if it has not been normalized to an appropriate subject identifier.

### 5.3. Wiring the policy to the service and constraining data queries

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderService {
    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @PreAuthorize(
        "@orderReadPolicy.allow(authentication, #tenantId, #orderId)"
    )
    public Order readOrder(@P("tenantId") String tenantId,
                           @P("orderId") UUID orderId) {
        return orderRepository.findByTenantIdAndId(tenantId, orderId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));
    }
}
~~~

**Order** and **OrderRepository** are illustrative business types; the repository must provide a method filtering by **tenantId** and **orderId**. The **@P** annotation lets Spring Security resolve **#tenantId** and **#orderId** reliably when compilation does not preserve parameter names.

When another method requires write permission, build a matching policy for **orders.write** that also checks the tenant. Do not simply copy the read policy and change the log name while forgetting to update the permission check. If the request carries **tenantId** from the URL, that value is the **requested** tenant; comparing it against the verified **tid** remains mandatory.

| Case | Token tenant | Request tenant | Authority | Audit | Method outcome |
|---|---|---|---|---|---|
| Valid read | tenant-a | tenant-a | SCOPE_orders.read | PERMIT, POLICY_PERMITTED | Executes repository |
| Wrong tenant | tenant-a | tenant-b | SCOPE_orders.read | DENY, TENANT_MISMATCH | Blocked by @PreAuthorize |
| Missing scope | tenant-a | tenant-a | Lacks read scope | DENY, MISSING_PERMISSION | Blocked by @PreAuthorize |
| Invalid token | No valid JWT Authentication | tenant-a | N/A | No method event if blocked at filter | 401 from auth layer |

### 5.4. Atomicity and availability of the audit sink

If **auditSink.record(...)** throws an exception, the policy call may abort before returning PERMIT/DENY. The application must **choose and document** behavior when the audit channel fails:

- For particularly sensitive actions, you may require recording the event before allowing execution to continue; if recording fails, deny/abort the operation per system security policy.
- For high-availability APIs, push events into a durable buffer or outbox and ship asynchronously; monitor event delay/loss, retries, duplicates, and backlog limits.
- If sharing a transaction with business logic, understand that **a business rollback can erase the audit record**. Denial audits before calling the repository generally should not depend on a business transaction that will roll back.
- When handling retries/at-least-once delivery, include an **event_id** or idempotency key to support deduplication rather than counting every retry as an independent decision.

Do not arbitrarily catch and ignore all audit-write errors. The **fail-open/fail-closed** stance of the audit pipeline must be approved per system requirements, never hidden inside a `catch (Exception ignored)` block.

## 6. Auditing with framework events vs. application events

Spring Security provides abstractions such as **AuthorizationEventPublisher** and decision-related events such as **AuthorizationDeniedEvent**. These can collect deny events from configured integration points. Check how your Spring Security version connects event publishers to **method security interceptors**; do not assume every PERMIT, DENY, **@PreFilter**, or **@PostAuthorize** is already published out of the box.

Two common approaches:

| Approach | Strengths | Limitations |
|---|---|---|
| **Framework authorization events** | Collected centrally from authorization infrastructure; useful for catching diverse DENYs | Events do not necessarily carry business tenant/action/reason context; publishing grants may require custom config |
| **Application records inside policy** | Carries exact action, tenant, resource, and reason codes understood directly by the policy | Must ensure all critical policies route through a common point; does not see requests blocked earlier |

The two sources can complement each other. When aggregating into a SIEM, normalize **event_type**, **policy_id**, timestamps, and source tags; avoid double-counting a single denial emitted by both framework and application policy. If 100% grant/deny audit coverage is required, design a single emission point or shared adapter across active authorization managers, and test it on your exact library version.

**Do not catch AccessDeniedException alone to infer all decisions.** An exception shows a call was denied somewhere, but does not inherently carry method/tenant context, and calls denied at the HTTP layer never reach methods. Likewise, an AOP aspect logging every method run cannot confirm authorization results if it does not observe the check itself.

## 7. Token claims and trustworthiness of audit data

In OAuth 2.0/OIDC, method authorization decisions typically consume data from a verified **access token**:

| Data | Usage during authorization | How to audit |
|---|---|---|
| **sub** | Identify subject | Record minimal identifier needed |
| **iss** | Select/trust valid issuer | May log normalized issuer code |
| **aud** | Confirm token targets current Resource Server/API | Record check status or relevant audience identifier |
| **exp, nbf, iat** | Validate token lifetime and timing | Usually unnecessary to repeat all timestamps in every method event |
| **scope / scp** | Map granted permissions | Record checked action and missing-scope reason; avoid dumping all scopes |
| **tid / custom tenant** | Constrain permissions by tenant | Trust only after token validation and contract-compliant mapping |
| **jti** if present | Aids replay/revocation investigation per system | Protect as a sensitive identifier; never use as sole replay detector |

**JWT access tokens** are verified via trusted keys/signatures and validators; **opaque access tokens** are typically checked via introspection (or equivalent trusted mechanism). Regardless of token type, method policies should read only **verified principal/authorities**. Never **Base64-decode** an unverified JWT to populate subject or tenant audit fields.

**An access token is not an ID token.** OIDC ID tokens are designed to give clients information about the user's authentication session, not authorization proof for arbitrary APIs. **Refresh tokens** exist to obtain new access tokens at the Authorization Server and must never be forwarded to business methods as permission evidence.

### 7.1. Permissions changing while an access token remains valid

For example, a user's **orders.read** permission is removed from tenant-a at 10:05, while a JWT issued at 10:00 has **exp = 10:15**. If the API checks the JWT purely offline without consulting current permissions, a 10:07 call may still be allowed by policy.

Method auditing may record **PERMIT** at 10:07. That may be accurate **with respect to the entitlement embedded in the token**, yet stale relative to the latest database authorization state. Investigations must correlate token issuance time, membership change time, and revocation policy.

Strategies to shrink revocation lag include short-lived access tokens, dynamic membership/permission checks for sensitive actions, token versioning or denylists, and opaque tokens with status-checking introspection. When using **refresh token rotation**, reuse detection, and session-level token revocation, correlate Authorization Server events with method audits using protected identifiers and appropriate retention policies.

### 7.2. Detecting stolen or replayed tokens

Method auditing can help spot patterns such as repeated tenant-mismatch DENYs, anomalous action sequences for a subject, or the same token issuance session appearing from risky contexts. However:

- A single **DENY** event does not prove an attack; it could be a UI bug, a recent permission change, or an invalid request.
- Multiple PERMITs from one bearer token **do not by themselves prove** replay: a valid token is normally used across multiple requests.
- **jti** is merely a token identifier when present and properly issued; jti alone does not make an access token single-use.
- Sender-constrained tokens such as DPoP or mTLS can reduce stolen-token usability in architectures that support them.

Never send raw tokens into a SIEM for convenience. When correlation is required, use controlled keys or fingerprints suited to your threat model and data protection requirements.

## 8. Limitations that commonly cause missing or wrong audits

### 8.1. Self-invocation and Spring AOP proxies

~~~java
@Service
public class ReportService {
    public void runBatch() {
        // Calling this.exportSecret() on the same object can bypass the proxy.
        this.exportSecret();
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.export')")
    public void exportSecret() {
        // Sensitive operation
    }
}
~~~

Under standard Spring proxy mechanics, **this.exportSecret()** bypasses the proxy, so security annotations and audits attached to the interceptor may not run. Fix this by moving the sensitive method to a separate Spring bean and calling it through an injected bean, or enforcing directly at an appropriate policy/service boundary. Watch out for non-Spring-managed methods/objects, non-proxyable methods, proxy configuration, and constructor calls.

### 8.2. Async and reactive contexts

Servlet **SecurityContext** is normally bound to the current thread; when switching to executors, scheduled tasks, or message consumers, authentication context may not follow automatically or may be lost if propagated improperly. Never default a background job to the last HTTP request's actor.

In reactive applications, Spring Security propagates context via **Reactor Context**; do not rely on ordinary **ThreadLocal/MDC** to keep actor or trace IDs accurate across operators. Use reactive method security and matching context propagation. For system jobs, explicitly record **actor_type = SYSTEM** and verified workload identity, and define separate policies.

### 8.3. Object permissions and @PostAuthorize effects

A PERMIT decision at method entry may check only the request's scope/tenant; it does not replace filtering **tenant_id** in the repository. Querying solely by **orderId** can return another tenant's data even though policy permitted a tenant-a request.

**@PostAuthorize** can decide based on **returnObject** after method execution, yet requires caution because business logic, I/O, or side effects may already have occurred. For write commands, checking upfront and filtering by tenant at data retrieval is easier to control.

### 8.4. Compound policies, evaluation errors, and duplicate events

Consider:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.read') " +
              "and @tenantGuard.check(authentication, #tenantId)")
~~~

Because of **short-circuiting**, if the scope is missing, **tenantGuard.check(...)** will not run. If auditing lives only inside **tenantGuard**, DENY decisions caused by missing scope are lost. Section 5's example uses **a single policy function** to evaluate all conditions and emit the event. For complex rule sets, funnel decisions through a single policy evaluator or appropriate publisher.

If a call crosses multiple boundaries, one request may legitimately emit multiple PERMIT/DENY events. Include **decision_id**, **policy_id**, parent span, or method invocation ID to distinguish multiple real decisions from retry duplicates.

## 9. Securing the audit pipeline and operability

Because audit logs contain access-control metadata, the audit pipeline itself is an attack surface to protect:

| Control | How to apply |
|---|---|
| **Data protection** | Collect only fields serving clear goals; masking/pseudonymization; encryption in transit and at rest |
| **Audit access** | Separate read/query permissions from business operators; monitor exports/deletions |
| **Integrity** | Restrict edits/deletions; set retention, immutable append, or tamper-evidence per requirements |
| **Availability** | Buffer/outbox, retries, backpressure, and alerts when collectors or queues fail |
| **Performance** | Never log entire requests/responses; bound metric label cardinality; avoid unsuitable sampling when full audit is required |
| **Input safety** | Structured logging; never concatenate raw inputs with newlines/control characters into log strings |
| **Correlation** | Consistent trace/correlation IDs across authentication, method decisions, and business outcomes |
| **Retention and deletion** | Set retention periods per security, legal, and internal requirements; never retain indefinitely by default |

Metrics such as **DENY** rates by service, policy ID, and reason category are helpful; avoid putting **subject_id/resource_id/token_id** in high-cardinality metric labels. Investigate suspicious access alerts alongside authentication context, token issuance sessions, role changes, and business outcomes.

## 10. Test scenarios to verify

Assume an endpoint calls **OrderService.readOrder(tenantId, orderId)** via a Spring-managed bean; tokens have scope **orders.read** and claim **tid**.

| Case | Authentication / request | Expected audit | Expected enforcement |
|---|---|---|---|
| Right tenant, sufficient scope | Valid JWT; tid=tenant-a; URL tenant-a | 1 PERMIT, POLICY_PERMITTED | Method executes |
| Wrong tenant | Valid JWT; tid=tenant-a; URL tenant-b | 1 DENY, TENANT_MISMATCH | Service blocked, typically 403 |
| Missing scope | Valid JWT; tid=tenant-a; lacks orders.read | 1 DENY, MISSING_PERMISSION | Service blocked, typically 403 |
| No token | Request to auth-required endpoint | No method event if filter blocks | 401 and auth-layer audit |
| JWT bad signature/expired | Rejected by Resource Server | No method event | 401 |
| JWT wrong aud/iss | Rejected by validator | No method event | 401 |
| Sufficient scope, non-existent order | Valid JWT, right tenant | 1 PERMIT | Repository returns empty, API typically 404 |
| Resource ID belongs to another tenant | Valid tenant-a JWT; tenant-b ID | 1 PERMIT on tenant-a read policy | Tenant-a + ID query returns no tenant-b record |
| Audit sink failure | Collector or sink down | Error metric/alert per design | Behavior matches specified fail-open/fail-closed policy |
| Self-invocation | this.methodB() in same bean | Test must detect interceptor did not run | Refactor call via proxy / policy boundary |
| Permission revoked while JWT valid | User membership removed | PERMIT or DENY per real token/revocation policy | Verify committed revocation latency |
| Event retry | Queue redelivers same event | Event carries ID to spot duplicates | Do not double-count real decisions |
| Async job | No HTTP caller | Records proper SYSTEM/workload actor | Dedicated policy; never misuse SecurityContext |

### Recommended test layers

1. **Policy unit tests:** pass controlled mock `Authentication` with authorities and claims; assert the boolean return and **MethodAuthorizationAuditEvent** contents. Verify **no raw tokens** appear in audit data.
2. **Method security integration tests:** enable **@EnableMethodSecurity**, invoke the service **through a Spring bean** with appropriate security context; verify the method never runs on DENY and the audit fires exactly once. Directly testing **new OrderService(...)** does not verify AOP interceptors.
3. **HTTP/resource server tests:** valid, expired, wrong issuer/audience tokens; verify calls blocked at the authentication layer emit no method event.
4. **Persistence isolation tests:** populate data for at least two tenants; verify queries filter by `tenant_id`, even when clients guess a valid resource ID from another tenant.
5. **Resilience tests:** simulate audit sink errors/timeouts, retries, and duplicate events to verify durability and alerting policies.

Tests should evaluate **decision events** and **execution outcomes** independently. A method may receive PERMIT yet fail on a database query; tests must not turn database errors into fake **DENY** records.

## 11. Practice exercise and self-check questions

**Scenario:** A report-export API has **@EnableMethodSecurity** enabled. The controller validates a JWT and calls **ReportService.generate(...)**. Inside the same service, **generate(...)** calls **this.exportSensitiveData(...)**; the second method has **@PreAuthorize** requiring a special scope. The team uses an interceptor to audit all DENYs, yet sees no events when sensitive data is exported.

**Question 1:** Why was no DENY event recorded?  
**Hint:** The internal call **this.exportSensitiveData(...)** can bypass the Spring AOP proxy. Method security may never execute; there is no decision for the interceptor to record. Move the sensitive method into a separate bean and invoke via proxy, and add integration tests proving enforcement is active.

**Question 2:** After refactoring to go through the proxy, if a valid JWT lacks the scope and the request is blocked, what event should be recorded?  
**Hint:** Record **METHOD_AUTHORIZATION_DECISION, DENY, MISSING_PERMISSION** with action, actor, requested resource/tenant, and correlation ID; never log the raw JWT. HTTP typically returns **403** because the caller is authenticated but lacks permission.

**Question 3:** A request is permitted by policy, yet the repository throws a connection error. Should the **PERMIT** audit be changed to **DENY**?  
**Hint:** No. Policy permitted running the method; the repository error is a separate **business/technical outcome**. Log the operational error separately and correlate via trace ID.

**Question 4:** Why might a system collecting only **AuthorizationDeniedEvent** still fall short of audit requirements?  
**Hint:** It does not prove which actions were permitted, may lack business reason codes, and does not capture tokens blocked before the method. Define required coverage and combine appropriate audit sources.

## 12. Key takeaways

**Auditing at the method boundary must accurately reflect the decision actually made by the policy.** A **PERMIT** event does not guarantee business success; a JWT rejected at the authentication layer produces no method decision; and an annotation bypassed via self-invocation means neither enforcement nor auditing occurred as expected.

For audits to hold investigative and compliance value:

- Ensure policies are enforced at the right method boundaries and check action, tenant, and resource.
- Record **PERMIT/DENY** consistently with **policy_id**, **reason_code**, and **correlation_id**.
- Use only validated principal/token data; protect audit logs from leaking access tokens and refresh tokens.
- Distinguish **authorization decision**, **HTTP response**, and **business outcome**.
- Test both **call blocking** and **audit event emission** across critical paths.

That forms the foundation connecting Spring Security authorization with monitoring, unauthorized-access detection, token-abuse investigation, and tracking permission changes across the token lifecycle.
