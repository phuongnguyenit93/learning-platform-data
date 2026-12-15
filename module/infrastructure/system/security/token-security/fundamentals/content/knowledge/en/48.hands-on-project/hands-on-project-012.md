# Add Secure Metrics and Auditing

## 1. Project Objectives

In this project, you will add **metrics and security auditing** to an OAuth 2.0 Resource Server managing orders. The API verifies access tokens, checks scopes and tenants, and then allows or denies operations. We need visibility into these decisions for operations and incident investigation.

Outcomes to complete:

- Count authentication failures grouped by cause category.
- Count authorization allow/deny decisions by service, route, scope class, and reason code.
- Measure introspection latency if the API uses opaque tokens.
- Emit structured audit events for security events that must be retained.
- Never log raw JWTs, opaque tokens, refresh tokens, Authorization headers, client secrets, or sensitive claims.
- Keep metric labels low-cardinality with a controlled value set.
- Test metrics, audit events, redaction, and behavior when the telemetry backend fails.
- Build dashboards and alerts to detect abnormal changes.

This project belongs to the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: you will connect token issuance and validation with scopes, audiences, tenants, revocation, and API access control.

**Distinguish from the start:** metrics reveal aggregate trends; auditing preserves security-significant events for investigation and accountability. A system with good metrics does not automatically have complete auditing, and ordinary logs are not necessarily trustworthy audit logs.

## 2. Context and Architecture

Assume the system has:

- An Authorization Server issuing JWT access tokens or opaque access tokens.
- A Gateway forwarding requests to `orders-api`.
- `orders-api` validating tokens and checking `orders:read` or `orders:write`.
- Policies checking tenant and order-level permissions.
- Prometheus scraping metrics; a centralized log/SIEM system receiving security audit events.

Processing flow:

```mermaid
flowchart LR
    C["API client"] --> G["Gateway"]
    G --> R["Orders Resource Server"]
    R --> V["Token validation"]
    V --> P["Authorization policy"]
    P --> D["Allow / Deny"]
    D --> M["Micrometer metrics"]
    D --> A["Structured security audit"]
    M --> PR["Prometheus"]
    A --> SIEM["Central audit / SIEM"]
    PR --> DB["Dashboard and alerts"]
```

Metrics and audits are emitted at the point where the system has already reached an authentication or authorization decision. Never decode a token in a logging filter to dump all claims and infer decisions afterward.

### 2.1. Distinguishing Outcome Classes

| Event | Category | Example Reason Code |
|---|---|---|
| No Bearer token | Authentication failure | `missing_credential` |
| Invalid JWT signature | Authentication failure | `invalid_signature` |
| Issuer/audience mismatch | Authentication failure | `issuer_mismatch` / `audience_mismatch` |
| Expired token or inactive opaque token | Authentication failure | `expired_token` / `inactive_token` |
| Introspection/JWKS dependency timeout | Dependency failure | `introspection_timeout` / `jwks_unavailable` |
| Valid token missing scope | Authorization denial | `missing_scope` |
| Tenant mismatch | Authorization denial | `tenant_mismatch` |
| No permission on specific order | Authorization denial | `resource_denied` |
| Permitted request | Authorization allow | `allowed` |

Do not collapse everything into a single `token_invalid_total` metric. An inactive token is an authentication outcome; an introspection timeout is a dependency error; a missing scope is an authorization decision. These three scenarios require different dashboards and responses.

## 3. Project Setup

Examples use Java 17+, Spring Boot 3.x, Spring Security 6.x, Micrometer, and Prometheus. Adjust versions to match your active project.

Typical Maven dependencies required:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If the project already includes actuator, resource server, or test dependencies, do not duplicate them. Never put secrets or signing keys into committed configuration files.

Configuration to expose the Prometheus endpoint in a local environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Expose metrics endpoints only over a management network or behind appropriate authentication. Never expose all Actuator endpoints to the public Internet; in particular, never expose `env`, `configprops`, or unnecessary internal details.

## 4. Design Metrics Before Writing Code

Metrics must answer concrete operational questions. Start with a small set:

| Logical Metric | Type | Purpose |
|---|---|---|
| `security.authentication.failures` | Counter | Count authentication failures by reason and token format |
| `security.authorization.decisions` | Counter | Count allow/deny by route, scope class, and reason |
| `security.authorization.duration` | Timer | Measure policy evaluation duration |
| `security.token.introspection.duration` | Timer | Measure opaque token introspection latency |
| `security.jwks.refresh` | Counter | Count JWKS refresh successes/failures if the service manages its own resolver |
| `security.audit.publish.failures` | Counter | Count failures publishing audit events to the sink |

Metric names are transformed by the Micrometer registry according to naming conventions. With Prometheus, exported names are normally normalized to snake_case and Counters receive a `_total` suffix; check actual names at `/actuator/prometheus`.

### 4.1. Choosing Low-Cardinality Labels

Labels that are usually safe when sourced from enums or configuration registries:

- `service`: fixed service name.
- `route`: normalized route ID, e.g., `orders-read`.
- `outcome`: `allow` or `deny`.
- `reason`: bounded set of reason codes.
- `scope_class`: registered scope group, e.g., `orders-read`.
- `client_type`: `web-app`, `workload`, or `partner-app`.
- `token_format`: `jwt`, `opaque`, or `unknown`.
- `region`: configured deployment region.

Never use the following values as metric labels:

- Raw JWTs, opaque tokens, refresh tokens, `jti`, or session IDs.
- User IDs, emails, subjects, or individual client IDs.
- Request IDs, trace IDs, or correlation IDs.
- Tenant IDs if tenant counts are large or continuously changing.
- Full URLs containing path parameters or query strings.
- Exception messages or arbitrary caller-supplied scope strings.

High cardinality inflates time-series counts, RAM, indexes, storage cost, and query latency. Such identifiers can also expose user behavior or identity. When investigating a specific request or tenant, use access-controlled audit events or traces rather than turning them into metric labels.

### 4.2. Metrics Are Not Audits

Counters can reset on process restarts, scrapes can miss samples, and aggregation loses individual event detail. Therefore:

- Use metrics to observe trends, rates, latencies, and alerts.
- Use audit events to retain traceable records per policy.
- Never use Prometheus as an audit store.
- Never treat a counter incrementing by one as sufficient proof of a specific action.

## 5. Build a Taxonomy Using Enums

Avoid passing free-form strings from requests into metrics. Create enums or registries to keep value sets bounded.

Example:

```java
public enum AuthOutcome {
    ALLOW("allow"),
    DENY("deny");

    private final String tag;

    AuthOutcome(String tag) {
        this.tag = tag;
    }

    public String tag() {
        return tag;
    }
}

public enum AuthzReason {
    NONE("none"),
    MISSING_SCOPE("missing_scope"),
    TENANT_MISMATCH("tenant_mismatch"),
    RESOURCE_DENIED("resource_denied"),
    POLICY_ERROR("policy_error");

    private final String code;

    AuthzReason(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}

public enum TokenFormat {
    JWT("jwt"),
    OPAQUE("opaque"),
    UNKNOWN("unknown");

    private final String tag;

    TokenFormat(String tag) {
        this.tag = tag;
    }

    public String tag() {
        return tag;
    }
}
```

Create similar enums for `AuthnFailureReason`, `RouteId`, `ScopeClass`, and `ClientType`. For example, `RouteId.ORDERS_READ` maps fixedly to `orders-read`; never take raw URIs like `/orders/12345` as route labels.

A good taxonomy needs:

- Short, stable, documented names.
- Separation between authentication, authorization, and dependency failures.
- No exception messages stuffed into reason codes.
- `none` or a fixed value for inapplicable dimensions.
- Review whenever adding new routes, scope classes, or token types.

## 6. Implement SecurityMetrics with Micrometer

Create a component dedicated solely to recording metrics:

```java
@Component
public final class SecurityMetrics {

    private static final String SERVICE = "orders-api";

    private final MeterRegistry registry;

    public SecurityMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordAuthorization(
            RouteId route,
            ScopeClass scopeClass,
            ClientType clientType,
            AuthOutcome outcome,
            AuthzReason reason) {

        Counter.builder("security.authorization.decisions")
                .description("Authorization decisions by route and outcome")
                .tag("service", SERVICE)
                .tag("route", route.tag())
                .tag("scope_class", scopeClass.tag())
                .tag("client_type", clientType.tag())
                .tag("outcome", outcome.tag())
                .tag("reason", reason.code())
                .register(registry)
                .increment();
    }

    public void recordAuthenticationFailure(
            AuthnFailureReason reason,
            TokenFormat format) {

        Counter.builder("security.authentication.failures")
                .description("Rejected authentication attempts")
                .tag("service", SERVICE)
                .tag("reason", reason.code())
                .tag("token_format", format.tag())
                .register(registry)
                .increment();
    }

    public Timer.Sample startAuthorizationTimer() {
        return Timer.start(registry);
    }

    public void stopAuthorizationTimer(
            Timer.Sample sample,
            RouteId route,
            AuthOutcome outcome) {

        sample.stop(Timer.builder("security.authorization.duration")
                .tag("service", SERVICE)
                .tag("route", route.tag())
                .tag("outcome", outcome.tag())
                .register(registry));
    }
}
```

This is a skeleton ready for Spring Boot/Micrometer integration. The enums defined earlier must be completed with the remaining enums. When a metric has many tag combinations, time-series counts grow as the Cartesian product of their values; keep routes, scope classes, and client types tightly controlled.

Never pass `principal.getName()`, `tenantId`, raw `scope`, or exception messages into `tag()`. Never catch metric errors and allow a request against policy. If the metrics registry temporarily fails, authorization decisions must still follow policy; telemetry must never become a permission-granting mechanism.

## 7. Place Instrumentation at the Authorization Decision Point

Measure where policy actually decides allow/deny. Example of a service checking scope and tenant:

```java
public AuthorizationDecision checkOrderRead(
        VerifiedPrincipal principal,
        Order order) {

    boolean hasScope = principal.hasScope("orders:read");
    boolean sameTenant =
            principal.tenantId().equals(order.tenantId());

    if (!hasScope) {
        recorder.recordDenied(
                RouteId.ORDERS_READ,
                ScopeClass.ORDERS_READ,
                principal.clientType(),
                AuthzReason.MISSING_SCOPE);
        return AuthorizationDecision.deny();
    }

    if (!sameTenant) {
        recorder.recordDenied(
                RouteId.ORDERS_READ,
                ScopeClass.ORDERS_READ,
                principal.clientType(),
                AuthzReason.TENANT_MISMATCH);
        return AuthorizationDecision.deny();
    }

    recorder.recordAllowed(
            RouteId.ORDERS_READ,
            ScopeClass.ORDERS_READ,
            principal.clientType());

    return AuthorizationDecision.allow();
}
```

`VerifiedPrincipal` must be constructed only after the token has been verified by the Resource Server. Never build a principal by decoding the payload in a controller.

Ordering matters:

1. Authentication filter verifies the token.
2. Resource Server constructs the verified principal.
3. Authorization policy checks scope, tenant, and resource.
4. Recorder records the decision made by the policy.
5. If denied, halt the request; if allowed, proceed with business logic.

Never record `allow` before checking object ownership or tenant. If a request passes through multiple policies, explicitly define which metric measures individual policy checks and which measures the final decision to avoid double counting.

## 8. Safely Recording Authentication Failures

Authentication failures typically occur before controllers. Recorders can be integrated at the `AuthenticationEntryPoint`, `AuthenticationFailureHandler`, filter, or corresponding Resource Server adapter.

Conceptual example:

```java
@Component
public class ApiAuthenticationEntryPoint
        implements AuthenticationEntryPoint {

    private final SecurityMetrics metrics;

    public ApiAuthenticationEntryPoint(SecurityMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception) throws IOException {

        AuthnFailureReason reason =
                FailureReasonMapper.from(exception);

        metrics.recordAuthenticationFailure(
                reason,
                TokenFormat.UNKNOWN);

        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(
                HttpHeaders.WWW_AUTHENTICATE,
                "Bearer error=\"invalid_token\"");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.getWriter().write(
                "{\"error\":\"unauthorized\"}");
    }
}
```

`FailureReasonMapper` must map exceptions to a bounded enum. Never put `exception.getMessage()` into metrics, responses, or audits because messages can contain URLs, key IDs, claims, or sensitive data. This example illustrates an entry point; real configurations must preserve proper 401/403 semantics and distinguish dependency errors like JWKS/introspection timeouts if the API must return 503.

If token format cannot be determined safely before verification, use `unknown`. Do not parse a token solely to attach a `jwt`/`opaque` label if doing so widens the attack surface or produces unnecessary logs.

## 9. Designing Security Audit Events

Audit events need a structured schema and an allowlist of fields. Example:

```json
{
  "eventType": "authorization_decision",
  "occurredAt": "2026-11-23T10:15:30Z",
  "service": "orders-api",
  "route": "orders-read",
  "outcome": "deny",
  "reasonCode": "tenant_mismatch",
  "issuerId": "corporate-auth",
  "audienceClass": "orders-api",
  "scopeClass": "orders-read",
  "clientType": "workload",
  "traceId": "7f2a...e91c"
}
```

Events contain no tokens, refresh tokens, Authorization headers, secrets, full JWT claims, emails, or raw subjects. `traceId` can help correlate with protected traces; never place it into metric labels. If trace context originates from the client, accept only valid formats and enforce policies to prevent clients from injecting arbitrary data into audits.

Suggested fields:

| Field | Rule |
|---|---|
| `eventType` | Enum: authentication failure, authorization decision, token lifecycle event |
| `occurredAt` | UTC timestamp from a synchronized clock |
| `service` | Fixed configured service name |
| `route` | Normalized Route ID |
| `outcome` | Bounded value set |
| `reasonCode` | Enum; never use exception messages |
| `issuerId` | Configured issuer alias, not necessarily an arbitrary URL |
| `audienceClass` | Normalized resource class |
| `scopeClass` | Registered scope group |
| `clientType` | Client category, not client secret or username |
| `traceId` | Validated/normalized correlation identifier if needed |

### 9.1. Should Subject or Tenant ID Be Stored?

By default, do not write raw subjects, emails, or tenant IDs to general dashboards or logs. If investigation or compliance genuinely requires linking actors, define purpose, access controls, and retention first.

Controlled options:

- Store audit records in a dedicated system with strict ACLs, encryption, and access auditing.
- Use internal actor IDs only inside access-controlled audit stores.
- Use pseudonymous references generated via HMAC with a server-side secret when event correlation is required without exposing direct identifiers.
- Isolate the mapping from pseudonymous references to real identities in a separate system with dedicated privileges.

Unkeyed hashes of emails or user IDs do not guarantee anonymity. When using HMAC fingerprints, manage keys, domain separation, rotation, and cross-linking risks. Never add pseudonymous IDs to Prometheus labels.

## 10. Implement the Audit Publisher

Define an interface to decouple business logic from the storage destination:

```java
public interface SecurityAuditSink {
    void publish(SecurityAuditEvent event);
}
```

DTO containing allowlisted fields only:

```java
public record SecurityAuditEvent(
        Instant occurredAt,
        String eventType,
        String service,
        String route,
        String outcome,
        String reasonCode,
        String issuerId,
        String audienceClass,
        String scopeClass,
        String clientType,
        String traceId) {
}
```

A local sink can write JSON lines through a logger:

```java
@Component
public final class JsonLineSecurityAuditSink
        implements SecurityAuditSink {

    private static final Logger log =
            LoggerFactory.getLogger(JsonLineSecurityAuditSink.class);

    private final ObjectMapper objectMapper;

    public JsonLineSecurityAuditSink(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void publish(SecurityAuditEvent event) {
        try {
            log.info("security_audit {}",
                    objectMapper.writeValueAsString(event));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                    "Cannot serialize security audit event", ex);
        }
    }
}
```

This is a sink for lab/local use. Writing JSON to stdout **does not by itself turn logs into durable audit storage**. In production, you need collectors forwarding events to an audit store/SIEM with authentication, encryption in transit and at rest, access controls, retention, backups, alerts on dropped events, and tamper-detection mechanisms. Never log exception messages containing raw input data.

### 10.1. Distinguish Metrics, Operational Logs, and Audits

| Type | Data | Used For |
|---|---|---|
| Metrics | Counters, timers, bounded labels | Dashboards, SLOs, alerts |
| Operational logs | Redacted technical errors, request/trace context | Operational debugging |
| Security audit | Schema-bound security events, policy-governed actor/resource context | Investigation, compliance, accountability |

The same retention and access policies should not be applied across all three. Audits often require longer retention yet narrower read access than operational logs.

## 11. Combine Metrics and Audits in One Recorder

Create a coordinator class. It receives the already-decided policy outcome, updates metrics, and creates audit events according to policy.

```java
@Component
public final class AuthorizationObservationRecorder {

    private final SecurityMetrics metrics;
    private final SecurityAuditSink auditSink;
    private final AuditPolicy auditPolicy;
    private final Clock clock;

    public AuthorizationObservationRecorder(
            SecurityMetrics metrics,
            SecurityAuditSink auditSink,
            AuditPolicy auditPolicy,
            Clock clock) {
        this.metrics = metrics;
        this.auditSink = auditSink;
        this.auditPolicy = auditPolicy;
        this.clock = clock;
    }

    public void record(AuthorizationObservation observation) {
        metrics.recordAuthorization(
                observation.route(),
                observation.scopeClass(),
                observation.clientType(),
                observation.outcome(),
                observation.reason());

        if (auditPolicy.mustAudit(observation)) {
            SecurityAuditEvent event = new SecurityAuditEvent(
                    clock.instant(),
                    "authorization_decision",
                    "orders-api",
                    observation.route().tag(),
                    observation.outcome().tag(),
                    observation.reason().code(),
                    observation.issuerId().tag(),
                    observation.audienceClass().tag(),
                    observation.scopeClass().tag(),
                    observation.clientType().tag(),
                    observation.traceId());
            auditSink.publish(event);
        }
    }
}
```

`AuthorizationObservation`, `AuditPolicy`, `IssuerId`, and `AudienceClass` are domain types that must be defined. They should use enums or allowlist registries; never let callers pass arbitrary strings from HTTP requests.

Do not emit audit events unconditionally for every single request if traffic is very high and policy does not require it. A common policy is to audit all denials, permission/key/client changes, admin operations, and sensitive allow events, while normal allow events may record metrics only. If compliance requires auditing every access, size capacity, durability, and retention accordingly.

## 12. Audit Durability and Sink Failure Handling

Metrics can usually be best-effort. Auditing for sensitive actions may need to be durable before the action executes.

Decide per action category:

| Action | Suggested Policy When Audit Sink Fails |
|---|---|
| Normal read request | Per approved policy; may enqueue to a bounded durable queue and alert |
| Reading highly sensitive data | May require durable audit before returning data |
| Changing permissions, client registrations, or signing keys | Require durable audit before committing changes |
| Denial due to missing scope | Still deny the request; log audit failure and alert if sink rejects |
| Security incident/key compromise | Use priority incident/audit channel; never silently drop |

If using an asynchronous queue:

- The queue must have bounded capacity.
- Define clear backpressure and overflow policies.
- Track metrics for queue depth, publish latency, and dropped/failed events.
- Never silently drop audit events.
- Have bounded retries and dead-letter/replay procedures.
- Attach event IDs to detect duplicates on retry.
- If atomicity with data mutations is required, consider a transactional outbox or equivalent mechanism.

Never assume an async logger guarantees durability. You must know where the log shipper buffers, how many events are lost on a process crash, and how to detect gaps.

## 13. Prometheus Dashboards and PromQL

Once the application runs, open the protected metrics endpoint in your local environment and locate the instrumented metrics. Exported names depend on naming conventions and registry; below are illustrative PromQL queries for normalized Prometheus names.

**Authorization decision rate by outcome:**

```promql
sum by (service, route, outcome) (
  rate(security_authorization_decisions_total[5m])
)
```

**Denial ratio by service:**

```promql
sum by (service) (
  rate(security_authorization_decisions_total{outcome="deny"}[5m])
)
/
clamp_min(
  sum by (service) (
    rate(security_authorization_decisions_total[5m])
  ),
  1
)
```

**Top reason codes causing denials:**

```promql
topk(10,
  sum by (service, route, reason) (
    rate(security_authorization_decisions_total{outcome="deny"}[15m])
  )
)
```

**Authentication failures by cause:**

```promql
sum by (service, reason, token_format) (
  rate(security_authentication_failures_total[5m])
)
```

**p95 authorization duration** (when Timer is exported as a histogram):

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(security_authorization_duration_seconds_bucket[5m])
  )
)
```

Queries must be adjusted to match actual metrics. If histogram percentiles are not enabled, configure appropriate distribution statistics. When traffic is zero, queries must avoid division by zero and dashboards should display "no data" rather than concluding a zero rate.

### 13.1. Suggested Panels

| Panel | Visualization | Question |
|---|---|---|
| Request auth decisions | Allow/deny time series | Are denials spiking abnormally? |
| Denial reasons | Stacked bar/table | Which reason causes the most 403s? |
| Authentication failures | Time series by reason | Are signature, issuer, or expiry errors rising? |
| Authorization latency | p50/p95/p99 | Are policies slowing down the API? |
| Introspection latency | p95 and error rate | Is the Authorization Server meeting SLOs? |
| Sensitive scope usage | Table by scope class | Which sensitive scopes are being used? |
| Audit pipeline health | Queue depth/publish errors | Is there a risk of losing audit events? |

Never display tokens, raw subjects, or unbounded tenant IDs on shared dashboards.

## 14. Alerting and Response

Alerts must be tied to baselines, sustained durations, and owners. Examples:

| Alert | Suggested Condition | Action |
|---|---|---|
| Authorization denial spike | Denial rate exceeds baseline over multiple windows | Check releases, scope policies, and client configurations |
| Invalid signature spike | Sudden jump in signature failures | Check issuer/key rotation and signs of token forgery |
| Wrong audience spike | Audience mismatches increase | Check client routing/audience mapping |
| Tenant mismatch spike | Tenant mismatches rise per route/region | Check tenant resolution and cross-tenant probing |
| Introspection dependency error | Timeouts/5xx exceed SLO | Check Authorization Server, network, and token store |
| Audit publish failure | Sink errors or queue near capacity | Check log pipeline and durability |
| Sensitive permission activity | Unusual usage of sensitive scope classes | Check client, actor, and approval trail |
| Metric cardinality growth | Abnormal increase in time series count | Check for dynamic labels introduced into metrics |

A single denial can be normal behavior. Alerts should rely on counts, ratios, baselines, sensitive routes, and combined signals. Never send raw tokens or PII in alert notifications.

## 15. Testing with SimpleMeterRegistry and a Fake Audit Sink

Create a test double for the audit sink:

```java
final class InMemorySecurityAuditSink implements SecurityAuditSink {

    private final List<SecurityAuditEvent> events =
            new CopyOnWriteArrayList<>();

    @Override
    public void publish(SecurityAuditEvent event) {
        events.add(event);
    }

    List<SecurityAuditEvent> events() {
        return List.copyOf(events);
    }
}
```

Metric test for an authorization denial:

```java
@Test
void recordsMissingScopeDecision() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    SecurityMetrics metrics = new SecurityMetrics(registry);

    metrics.recordAuthorization(
            RouteId.ORDERS_READ,
            ScopeClass.ORDERS_READ,
            ClientType.WEB_APP,
            AuthOutcome.DENY,
            AuthzReason.MISSING_SCOPE);

    double count = registry.get(
            "security.authorization.decisions")
            .tag("service", "orders-api")
            .tag("route", "orders-read")
            .tag("outcome", "deny")
            .tag("reason", "missing_scope")
            .counter()
            .count();

    assertThat(count).isEqualTo(1.0);
}
```

Audit event test:

```java
@Test
void publishesSafeAuditEventForDeniedRequest() {
    InMemorySecurityAuditSink sink =
            new InMemorySecurityAuditSink();

    SecurityAuditEvent event = new SecurityAuditEvent(
            Instant.parse("2026-11-23T10:15:30Z"),
            "authorization_decision",
            "orders-api",
            "orders-read",
            "deny",
            "missing_scope",
            "corporate-auth",
            "orders-api",
            "orders-read",
            "web-app",
            "trace-123");

    sink.publish(event);

    assertThat(sink.events()).hasSize(1);
    assertThat(sink.events().get(0).reasonCode())
            .isEqualTo("missing_scope");
}
```

Examples use AssertJ and JUnit; add imports and test configuration per project. These tests verify schema and event routing, not that a production log collector persists events durably.

## 16. Testing Redaction and Metric Cardinality

Use a dummy canary token in tests to ensure the value never appears in output. Never use production tokens.

Example:

1. Send a request with the canary token to the test Resource Server.
2. Capture log output via a test appender.
3. Verify neither the raw token nor the Authorization header string appears.
4. Verify audit events contain only allowlisted fields.
5. Verify metric tags do not contain `sub`, `jti`, token, email, request ID, or tenant ID.
6. Send multiple requests with different subjects/tenants.
7. Confirm the meter count does not grow per subject/tenant.

A cardinality test can inspect the registry:

```java
@Test
void metricLabelsDoNotIncludeUserIdentity() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    SecurityMetrics metrics = new SecurityMetrics(registry);

    // Call recorder with fixed enums/routes across many different principals.
    metrics.recordAuthorization(
            RouteId.ORDERS_READ,
            ScopeClass.ORDERS_READ,
            ClientType.WEB_APP,
            AuthOutcome.ALLOW,
            AuthzReason.NONE);

    Meter meter = registry.find("security.authorization.decisions")
            .tag("service", "orders-api")
            .meter();

    assertThat(meter).isNotNull();
    assertThat(meter.getId().getTags())
            .extracting(Tag::getKey)
            .doesNotContain("sub", "email", "jti", "token", "tenant_id");
}
```

This checks label structure. Add tests sending a high volume of simulated principals to catch code paths accidentally adding dynamic labels. Do not inspect tag names on only one meter if the system has multiple recorders.

## 17. Integration Tests Through the Security Filter Chain

Unit tests for `SecurityMetrics` and the audit sink do not prove actual HTTP requests are measured. Add integration tests through the filter chain:

- Request without a token → authentication failure metric increments, API returns 401.
- JWT with valid signature and sufficient scope → authorization allow metric increments.
- JWT with valid signature lacking scope → denial metric and `missing_scope` audit event.
- Token with wrong audience or signature → authentication failure, no authorization allow event emitted.
- Tenant mismatch → denial event with the corresponding reason code.
- Introspection returning `active=false` → invalid token; introspection timeout → separate dependency error.
- Rejected requests never invoke business services and create no side effects.

Spring Security Test helpers like `jwt()` create test `Authentication` instances and can bypass the JWT decoder. They are suitable for testing authorization mapping; never use them as proof that signatures, issuers, audiences, or JWKS are verified. To test real authentication, create JWTs signed with a test private key and send them through the filter chain using a real test JWKS/issuer.

## 18. Testing Telemetry Backend Failures

Telemetry must never alter security decisions. Test each failure path separately:

| Failure | Expected Behavior |
|---|---|
| Prometheus scrape error | API continues authenticating/authorizing normally |
| Metric registry/exporter error | Never turns authorization deny into allow |
| Audit sink fails on normal read request | Follows durability policy; records warning/queue failure, never silently drops |
| Audit sink fails before sensitive admin action | Does not commit if policy requires durable audit beforehand |
| Audit queue full | Backpressure or fail per policy; emit metric/alert |
| Log collector disconnected | Buffer/durable queue and alert; document data-loss bounds |
| Trace exporter error | Does not affect security decisions |
| Clock skew | Detected via clock monitoring; audit timestamps follow clear rules |

Never catch all exceptions from metrics/audits and ignore them silently. Best-effort metrics may avoid failing requests, but pipeline errors must still be tracked. Critical audits require durability guarantees, and behavior when writes fail must be decided based on risk.

## 19. Protecting the Audit Pipeline in Production

For audits to hold investigative value:

- Use TLS/mTLS and service identity between applications and collectors.
- Restrict who can write, read, export, and delete audit events.
- Encrypt in transit and at rest as required.
- Use append-only/WORM or tamper-evident storage where compliance mandates it.
- Synchronize clocks across services, collectors, and storage.
- Configure retention per event type and applicable regulations.
- Audit access/exports/deletions on the audit store itself.
- Monitor queue depth, ingestion lag, dropped events, and storage capacity.
- Maintain backup, replay, and incident runbooks.
- Separate application admin privileges from permissions to modify or delete audit archives whenever possible.

A JSON line on stdout is merely an event format. Immutability, durability, and provenance come from the pipeline and storage policies behind it.

## 20. Completing the Dashboard and Verifying Results

After instrumenting:

1. Run the application with the Prometheus registry.
2. Call orders endpoints with a test token carrying sufficient scopes.
3. Call again with a token lacking scopes.
4. Send a token with the wrong audience or expired lifetime.
5. Send a tenant-mismatch request.
6. Inspect `/actuator/prometheus` in a protected local environment.
7. Verify counters increment with the right route/outcome/reason.
8. Verify timers contain samples.
9. Verify audit events in the log sink/test sink.
10. Search log output for the raw canary token and confirm it does not appear.
11. Run PromQL queries and confirm dashboards distinguish authentication failures, authorization denials, and dependency errors.
12. Simulate an audit sink failure and confirm the durability policy is enforced.

The expected outcome is that operators can answer which APIs face the most denials, which reasons are rising, which scope classes are in use, whether introspection is slow, and whether the audit pipeline is receiving complete events—without needing to read tokens or sensitive claims.

## 21. Handover Checklist

- [ ] Metric for authentication failures uses bounded reason codes.
- [ ] Metric for authorization allow/deny uses normalized routes and scope classes.
- [ ] Timers measure authorization/introspection latency where applicable.
- [ ] Metric labels contain no tokens, users, subjects, `jti`, emails, request IDs, or unbounded tenant IDs.
- [ ] Audit events use an allowlist schema and UTC timestamps.
- [ ] Audits contain no raw tokens, refresh tokens, Authorization headers, secrets, or full claims.
- [ ] Audit policy defines which events must be retained and required durability levels.
- [ ] Audit sink failures have explicit queuing/backpressure/alerts or fail policies.
- [ ] Integration tests traverse the Security Filter Chain.
- [ ] Tests distinguish 401, 403, and dependency 503.
- [ ] Redaction tests use a canary token.
- [ ] Cardinality tests cover multiple simulated principals.
- [ ] Dashboards include allow/deny, reasons, authentication failures, and latency.
- [ ] Alerts define thresholds, owners, and runbooks.
- [ ] Management endpoints are protected.
- [ ] Confirmed that telemetry outages do not cause authorization to fail open.

**Core principle:** Metrics reveal system trends; audits reveal which security events occurred under defined schemas and retention policies. Both must be emitted at trusted decision points, contain only necessary data, and never weaken token validation or authorization.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes, and OAuth roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transmission and error semantics.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and lifetimes.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation and preventing token confusion.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection and token active status.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): exposing and observing application metrics.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): recording event counts.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring latency and duration.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric naming, labels, and instrumentation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secure logging, redaction, and log protection.
- [OpenTelemetry — Signals](https://opentelemetry.io/docs/concepts/signals/): metrics, logs, and traces.
