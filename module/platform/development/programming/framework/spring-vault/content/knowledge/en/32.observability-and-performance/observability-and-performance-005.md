# Limiting Information Exposed Through Management Endpoints of a Spring Vault Application

## 1. Context: Observability Can Also Become a Secret Leak Path

A Java application using **SPRING_VAULT** accesses HashiCorp Vault via `VaultTemplate`, authenticating by workload identity and policies to fetch KV secrets, manage tokens/leases, perform Transit encryption, and issue PKI certificates. In deployment, operations teams often need endpoints to observe application status: health checks, Vault failure counts, Vault call latency, deployment versions, or when a dependency is degraded.

These endpoints may be built with **Spring Boot Actuator** (such as `/actuator/health`, `/actuator/prometheus`) or custom management APIs like `/internal/ops/vault`. If they return raw data to make debugging "easy", they can accidentally expose Vault tokens, secret paths, usernames/passwords, private keys, or internal infrastructure layout.

**Dangerous** example:

```java
// DO NOT use this pattern: returns the full response containing secrets!
@GetMapping("/admin/debug/vault-secret")
public VaultResponse debug() {
    return vaultTemplate.read("kv/data/orders/database");
}
```

A KV v2 response may contain a password under `data.data`. If an unauthorized party can call this endpoint, Vault's ACL protecting the secret **is no longer enough**: the authorized application read the secret and then broadcasted it over HTTP.

**Core principle:** management endpoints should only expose **signals sufficient for operations**, never credentials, secrets, or internal Vault objects themselves. Protection consists of three simultaneous layers: **minimizing response data, controlling caller access, and restricting network scope**.

After this lesson, you will know how to classify data, choose Actuator endpoints, configure protection with Spring Security, build a management API returning only allowed data, constrain metrics/logs, and test against leaks in a Spring Vault system.

## 2. Distinguishing Application Management Endpoints from the Vault System API

Two groups of APIs are easily confused:

| Group | Examples | Who Operates It? | Data/Impact |
| --- | --- | --- | --- |
| **Application management endpoints** | `/actuator/health`, `/actuator/prometheus`, `/internal/ops/vault` | Spring Boot application | Health, metrics, version, dependency status the app chooses to expose |
| **Vault System API** | `/v1/sys/health`, `/v1/sys/mounts`, `/v1/sys/leases/*` | HashiCorp Vault | Vault status, mount config, ACL-governed lease management |
| **Secrets engine operational APIs** | `/v1/kv/data/...`, `/v1/transit/encrypt/...`, `/v1/pki/sign/...` | HashiCorp Vault | Secrets, ciphertext, certificates, or cryptographic operations |

An application having permission to call the Vault System API or read secrets **does not mean** callers of the application's management API are authorized to see raw results. These are two independent authorization systems: **Vault ACLs** protect Vault paths, while **Spring Security/API gateway/network policy** protects the application's HTTP routes.

When checking Vault, an application endpoint should return an aggregated status such as `UP`, `DEGRADED`, or `UNKNOWN` alongside a safe observation timestamp. It should not arbitrarily proxy user requests to `sys/*` or echo `VaultTemplate` responses.

## 3. What Data Can Be Exposed and What Must Stay Private?

Before implementing endpoints, build a data classification table by audience and purpose.

| Information | Where Can It Be Exposed? | Risks and Conditions |
| --- | --- | --- |
| Overall health `UP`/`DOWN` | Internal health probes, sometimes minimal public endpoints | Status only; no stack traces, tokens, or dependency lists |
| Vault call response time, error rate | Authenticated metrics for monitoring systems | Fixed labels; no IDs, secret paths, tokens, or request bodies |
| Vault operation type: `kv_read`, `transit_encrypt`, `pki_sign` | Internal dashboards | Use an allowlisted operation catalog |
| Application name, short release version | Controlled info endpoint | Only fields genuinely useful for ops; consider sensitivity |
| Workload auth status and tokens nearing expiry | Aggregated internal metrics/alerts | Do not expose tokens, accessors, roles, or exact TTLs if operationally sensitive |
| Count of leases nearing expiry | Aggregated internal metrics | Never return `lease_id` or dynamic usernames/passwords |
| KV paths, internal mounts, AppRole/PKI role names | Only operators who need to know, not exposed by default | Can reveal organizational structure and permissions |
| Vault tokens, Kubernetes JWTs, AppRole Secret IDs | **Never expose via management endpoints** | Authentication credentials; token leaks lead to unauthorized access |
| KV secrets, database passwords, Transit plaintext DEKs | **Never expose** | Direct business secrets |
| PKI private keys, keystore passwords | **Never expose** | Key leaks compromise TLS/mTLS identity |
| Stack traces, runtime environment, full bean/configuration properties | Not exposed by default | Can contain internal URLs, headers, credentials, sensitive config |

**Metadata is not automatically safe.** `lease_id`, certificate serials, tenant names, mount paths, and Vault request IDs can help correlate sensitive activity. Expose them only when truly necessary over controlled channels; prefer aggregated counts in metrics.

### 3.1. Safe vs. Unsafe Response Examples

Response **to avoid**:

```json
{
  "vaultToken": "<REAL_TOKEN>",
  "kv": {"db_password": "<SECRET>"},
  "leaseId": "database/creds/orders/<LEASE_ID>",
  "vaultPath": "kv/data/customer-123/payment",
  "errorStackTrace": "<FULL_EXCEPTION>"
}
```

**Minimal** response for authorized operators:

```json
{
  "dependency": "vault",
  "state": "DEGRADED",
  "observedAt": "2026-11-25T09:15:00Z"
}
```

The state in the example only illustrates the format, not a real measurement. Organizational policy may choose to return only `{"status":"DOWN"}` on public health endpoints and keep observation timestamps inside internal dashboards.

## 4. Inventorying the Spring Boot Actuator Management Surface

Spring Boot Actuator provides many operational endpoints. Do not expose all of them simply because the environment is an intranet.

| Common Endpoint | Purpose | Recommended Handling |
| --- | --- | --- |
| `/actuator/health` | Overall status | Allow probes to read, **hide details/components**, never return secrets |
| `/actuator/health/liveness` | Process still alive | Serves liveness; avoid tying directly to Vault availability |
| `/actuator/health/readiness` | App ready to serve requests | Define clear criteria, limit response content |
| `/actuator/prometheus` or `/actuator/metrics` | Operational metrics | Monitoring network and authorized identity only; control labels |
| `/actuator/info` | Version/description info | Allowlisted fields only, do not export full sensitive env/build metadata |
| `/actuator/env`, `/actuator/configprops` | Configuration/environment properties | **Do not expose** in permanent configuration |
| `/actuator/beans`, `/actuator/mappings`, `/actuator/conditions` | Application wiring/structure | Do not expose without an approved debugging need |
| `/actuator/heapdump`, `/actuator/threaddump` | Memory/thread diagnostics | Especially sensitive; may contain secrets in memory |
| `/actuator/logfile`, `/actuator/httpexchanges` | Logs or HTTP trace info | May contain sensitive headers/paths/requests; do not enable by default |
| `/actuator/loggers` | View/change log levels | Protect strictly; raising log levels can expose data |
| `/actuator/shutdown` | Shut down the application | Do not expose normally |

Endpoints exist only when the corresponding dependencies and configuration are present; not every application has `prometheus` or `httpexchanges`. In Spring Boot, **endpoints enabled in the application** and **endpoints exposed over HTTP** are two distinct concepts. This lesson focuses on restricting what is exposed over HTTP and controlling access permissions.

Defaults and properties can vary across Spring Boot versions; what matters is **testing actual routes and reachability** after every configuration change.

## 5. Configuring Actuator to Expose Only Necessary Endpoints

Example `application.yml` following common Spring Boot Actuator practice:

```yaml
management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
```

Meaning:

1. Exposes only `health` and `prometheus` over HTTP. `/actuator/env`, `/actuator/configprops`, and `/actuator/heapdump` are excluded from exposure.
2. `show-details: never` and `show-components: never` prevent the health endpoint from returning per-component metadata, even for callers with high roles.
3. Enables health probes so liveness/readiness groups exist where deployments require probes.
4. The `prometheus` endpoint only works if the Micrometer Prometheus registry/dependency and config are present; **exposing** an endpoint does not automatically secure access to it.

**Limiting exposure is not authentication.** Unauthorized callers can still invoke `health`/`prometheus` if the network and Spring Security allow it. You need explicit access policies.

Configuration to avoid:

```yaml
# Do not use in production:
management:
  endpoints:
    web:
      exposure:
        include: "*"
  endpoint:
    health:
      show-details: always
```

This exposes many sensitive endpoints over HTTP and can reveal internal structure to unauthorized users. Even when Spring Boot provides property masking, **never treat default value masking as your sole defense**.

### 5.1. If You Need the Info Endpoint

Enable `info` only when pre-selected metadata is required, such as service name and application version for operations. Never automatically dump all environment variables, Vault URLs, namespace names, or auth metadata into `info`.

Example of an allowed response:

```json
{
  "app": {
    "name": "orders-service",
    "version": "2.4.0"
  }
}
```

When configuring info contributors, audit the rendered JSON because contributor data varies by application.

## 6. Securing HTTP with Spring Security and Network Boundaries

Suppose a Spring Boot application uses OAuth2 Resource Server with JWT and runs management endpoints on the **same HTTP context/port** as business APIs. An illustrative modern Spring Security configuration:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ManagementSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasAuthority("SCOPE_metrics.read")
                .requestMatchers("/internal/ops/**")
                    .hasAuthority("SCOPE_ops.read")
                .anyRequest().authenticated()
        );

        // This example assumes JWT issuer/JWK and appropriate
        // Spring Security and OAuth2 Resource Server dependencies are configured.
        http.oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

Policy in this example:

- `health` can be called by probes without a JWT; the payload must be minimal status only.
- `prometheus` is restricted to principals with authority `SCOPE_metrics.read`; the metrics scraper needs an authorized identity and network path.
- `/internal/ops/**` requires authority `SCOPE_ops.read`, separated from end-user business API permissions.
- All other requests still require authentication; the application must add specific business authorization rules rather than stopping at `authenticated()`.

**This is an example for same-context JWT configuration**, not a drop-in replacement for existing security configs in every project. When Spring Boot runs the management server on a separate port/context, verify **the filter chain actually applies to the management context**, along with ingress, proxy, and network namespace configuration; never assume the main application chain automatically protects endpoints on a separate port.

For systems not using JWT, choose mTLS or an appropriate monitoring authentication mechanism. What matters is that metrics/ops use dedicated identities and scoped permissions rather than reusing a Vault token as login credentials for management APIs.

### 6.1. Defense in Depth

```mermaid
flowchart LR
    U[Internet User] --> GW[Ingress / API Gateway]
    M[Authorized Monitoring] --> INT[Internal Network / NetworkPolicy]
    O[Authorized Operator] --> INT
    GW --> APP[Business API]
    INT --> SEC[Spring Security: RBAC]
    SEC --> ACT[Actuator and Ops API]
    ACT --> FILTER[Response allowlist / no secrets]
    FILTER --> OUT[Status and aggregated metrics]
    APP --> SV[Spring Vault / VaultTemplate]
    SV --> VAULT[HashiCorp Vault]
```

Place management ports on internal networks, restricted by firewalls, Kubernetes `NetworkPolicy`, private load balancers, or mTLS where appropriate. **Never let `/actuator/prometheus` flow through a public ingress automatically** just because a Kubernetes Service is externally reachable.

If using `management.server.port` and `management.server.address` to split ports, test actual reachability from pods, sidecars, ingress, and network policies. Binding a port to loopback does not automatically allow Prometheus in another pod to scrape it; binding to all interfaces requires explicit network controls.

## 7. Custom Management APIs Must Have a Fixed Response Contract

Sometimes Actuator does not return the exact operational view needed. You can build an internal endpoint that exposes only **pre-computed state**, without calling Vault to fetch secrets and serializing the response.

The Java 17+ example below stores observation results in memory **without authentication material**. Business components calling Vault update the state on success/failure; the endpoint only reads the snapshot:

```java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Component
class VaultObservationState {

    record Snapshot(String dependency, String state, Instant observedAt) {}

    private final AtomicReference<Snapshot> snapshot =
            new AtomicReference<>(
                    new Snapshot("vault", "UNKNOWN", Instant.EPOCH));

    void markSuccessfulCall() {
        snapshot.set(new Snapshot("vault", "OK", Instant.now()));
    }

    void markFailedCall() {
        snapshot.set(new Snapshot("vault", "DEGRADED", Instant.now()));
    }

    Snapshot current() {
        return snapshot.get();
    }
}

@RestController
@RequestMapping("/internal/ops")
class VaultOpsController {

    private final VaultObservationState observations;

    VaultOpsController(VaultObservationState observations) {
        this.observations = observations;
    }

    @GetMapping("/vault")
    VaultObservationState.Snapshot status() {
        return observations.current();
    }
}
```

**Limitations of this example:** the snapshot reflects the *most recent request outcome*, not proof that Vault is still reachable at the exact moment of the GET. If accurate live health is required, design a probe/caching mechanism with an observation TTL and timeout budget, or return `UNKNOWN` when data is stale. Never invoke `transit/encrypt`, `database/creds`, or `pki/issue` on every monitoring scrape.

A prerequisite is that Spring Security rules for `/internal/ops/**` are active in the application. Naming a route `/internal/` **does not automatically make it private**. If the application sits behind a proxy, test from **external entry paths** to verify this route does not leak through public ingress.

Never add fields such as `vaultToken`, `secretValue`, `leaseId`, `mountPath`, or `exception` to the record. Using a fixed DTO reduces the risk of exposing new fields when Vault object structures change.

## 8. Limiting Data Inside Health Indicators

Health checks only need to return meaningful state for **liveness** and **readiness**. A health contributor might put Vault URLs, exception messages, or secret paths into `details`; if details are enabled, they can appear in HTTP responses.

| Probe | Question to Answer | Should It Call Vault Directly on Every Probe? |
| --- | --- | --- |
| Liveness | Can the Java process keep running? | **No**: temporary Vault network loss shouldn't kill/restart every pod |
| Readiness | Is the app fit to handle new requests? | Only if Vault is a strict hard dependency and logic uses proper timeouts/caching |
| Internal ops health | Have there been recent Vault dependency alerts? | Prefer observation snapshots/metrics; classify staleness |

Example of a minimally exposed GET `/actuator/health` response:

```json
{
  "status": "UP"
}
```

Do not emit:

```json
{
  "status": "DOWN",
  "details": {
    "vaultToken": "<TOKEN>",
    "kvPath": "kv/data/payments/tenant-123",
    "exception": "<STACK_TRACE_AND_RESPONSE>"
  }
}
```

Even with `management.endpoint.health.show-details=never` enabled, other custom controllers **are not automatically scrubbed by Actuator**. Apply sanitization/allowlisting on every output path.

### 8.1. Do Not Turn Health Probes into a Vault Overload Source

For example, 100 pods × 2 probe types × 6 checks/minute can generate **1,200 checks per minute** if each probe calls Vault directly. Those checks can also trigger logins/token renewals, raise latency, and worsen a Vault outage.

The calculation above is illustrative; actual traffic depends on probe settings. To observe Vault from the application:

1. Reuse outcomes from real existing operations to update recent state.
2. Or run a lightweight scheduled probe at a bounded rate, short timeout, and jitter.
3. Cache the result for a check TTL; if stale, return `UNKNOWN` instead of faking `UP`.
4. Never fetch sensitive KV secrets or create new dynamic leases solely to perform a health check.
5. Decouple Vault outages from liveness unless the organization explicitly wants processes restarted when Vault connectivity drops.

## 9. Metrics: Avoiding Secret Leaks via Labels and Cardinality

Metrics are often treated as "just numbers" and skipped during data reviews. However, labels can carry highly sensitive info or cause **high cardinality**.

Example of what **not to do**:

```text
vault_call_duration_seconds{token="<TOKEN>",path="kv/data/customer-123/payment",lease_id="<LEASE_ID>"} 0.042
```

Every distinct tenant, path, token, lease, or request ID multiplies time series; they can end up in Prometheus, dashboards, long-term storage, and incident reports.

**Better labels** come from a bounded value set:

```text
vault_client_requests_seconds_count{operation="kv_read",outcome="success",service="orders"} 187
vault_client_requests_seconds_count{operation="transit_encrypt",outcome="failure",service="orders"} 3
```

Metric names and values here illustrate Prometheus formatting, not default metrics automatically produced by Spring Vault.

### 9.1. Micrometer Example with an Operation Allowlist

Measure Vault call duration while keeping labels fixed:

```java
import java.util.Set;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class VaultCallMetrics {

    private static final Set<String> OPERATIONS = Set.of(
            "kv_read", "transit_encrypt", "pki_sign");

    private final MeterRegistry registry;

    public VaultCallMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(String operation, Supplier<T> call) {
        if (!OPERATIONS.contains(operation)) {
            throw new IllegalArgumentException("Unsupported operation");
        }

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return call.get();
        } catch (RuntimeException exception) {
            outcome = "failure";
            throw exception;
        } finally {
            sample.stop(registry.timer(
                    "vault.client.requests",
                    "operation", operation,
                    "outcome", outcome
            ));
        }
    }
}
```

Usage:

```java
VaultResponse secret = vaultCallMetrics.observe(
        "kv_read",
        () -> vaultTemplate.read("kv/data/orders/config"));
```

This code measures only **duration and success/failure**, never serializing `VaultResponse` or exceptions into metrics. Normalize error categories before adding an `error_type` tag; never use `exception.getMessage()` as a label because it can contain internal paths and create unbounded cardinality.

When exporting to Prometheus, periodically audit all metric names/labels after dependency upgrades. Other libraries can emit URIs, client names, or default tags that must be filtered/normalized per data policy.

## 10. Logs, Traces, and Errors Are Also Output Channels

Management endpoints are not just controller JSON. Enabling `loggers`, `logfile`, `httpexchanges`, or a trace viewer lets operators inspect HTTP request/response logs and internal state. Leaving DEBUG/TRACE enabled for the Vault client in production increases the risk of recording headers, URIs, or secret contents.

When observing Spring Vault errors, prefer emitting sanitized events:

```json
{
  "event": "vault_request_failure",
  "operation": "kv_read",
  "status_group": "4xx",
  "failure_class": "authorization",
  "duration_ms": 35,
  "request_trace_id": "<OPAQUE_ID>"
}
```

This is a suggested schema, not automatic library output. `failure_class` must reflect real diagnosis; HTTP 403 can involve a bad token or an ACL denial, so before verification use a neutral group like `access_denied_unconfirmed`.

Never put the following into logs/traces/metrics:

- `X-Vault-Token`, `Authorization`, Kubernetes JWTs, AppRole Secret IDs.
- Plaintext KV secrets, database passwords, Transit data keys, PKI private keys.
- `Cookie` headers, raw request/response bodies, or full `VaultResponse.getData()`.
- Detailed `lease_id`/secret path/tenant ID values, except in dedicated role-gated audit systems.

Exception messages may include paths/URLs/backend details. Return standardized error codes on endpoints and keep sensitive diagnostics in access-controlled internal logs.

### 10.1. Handling Authorization Errors

A microservice with a valid token lacking `read` ACL typically gets HTTP 403 from Vault. A management API should report this as a **normalized dependency/authorization failure**, without returning the Vault token or raw policy. Never elevate token permissions, expose `sys/capabilities-self` to end-user requests, or publish ACL details on unrestricted dashboards.

## 11. Restricting Access by Identity, Network, and Time

A practical design typically separates three groups:

| Caller | Need | Suggested Permissions |
| --- | --- | --- |
| Kubernetes liveness/readiness probes | Simple status check | Minimal health endpoint over internal network only |
| Prometheus or collector | Read filtered metrics and labels | `metrics.read` identity, over network allowlist/mTLS only |
| Operator/SRE | Read aggregated diagnostics, version, and alerts | `ops.read`, audit, and dedicated individual/service identity |
| Business API users | Call product endpoints | No access to Vault diagnostics |

Also bound **time and volume**:

- Set scrape intervals to match monitoring goals; never turn every scrape into a live Vault request.
- Aggregation APIs should return small payloads and forbid querying arbitrary secret paths, namespaces, or tokens.
- Avoid "export all" endpoints, debug dumps, or arbitrary file readers. Never let clients specify system paths/filenames to read.
- Rate-limit heavy management routes; log enough access events for auditing without logging credentials.
- If temporary elevated debugging access is needed, enable it under strict control, scope permissions, review afterward, and close it.

In multi-tenant environments, **JWT scopes or operator roles do not replace tenant authorization** at the application layer. Any dashboard or endpoint with tenant filters must verify tenant permissions before returning related metrics.

## 12. Incident Example: A Health Endpoint Leaks a KV Secret

A team wrote a custom `HealthIndicator` calling `vaultTemplate.read("kv/data/orders/database")` and returning the entire `response.getData()` map under `details`. While debugging, they enabled `show-details: always`.

The sequence of events can unfold like this:

```mermaid
sequenceDiagram
    autonumber
    participant Probe as Client calling health
    participant App as Spring Boot Actuator
    participant Vault as VaultTemplate / Vault
    Probe->>App: GET /actuator/health
    App->>Vault: Read KV secret to check connectivity
    Vault-->>App: VaultResponse containing secret
    App-->>Probe: Health details contain sensitive data
    Note over Probe,App: Leak occurs despite Vault ACLs protecting the app
```

There are two flaws: the health endpoint **reads a secret unnecessarily**, and configuration exposes **details containing sensitive data**. How to fix:

1. Never read real secrets for health probes. If Vault status must be measured, use aggregated/cached state from a dedicated low-cost check.
2. Health contributors should return status only, never putting `VaultResponse` or exceptions into `details`.
3. Set `show-details: never` and `show-components: never` for health responses exposed over HTTP.
4. Check whether routes are reachable via ingress, service mesh, management ports, or unauthorized users.
5. Check logs/metrics/traces since sensitive data may have reached secondary sinks; rotate credentials if secret exposure is possible.

Do not assume flipping `show-details: never` back on is sufficient if another custom controller still returns raw data.

## 13. Integration Testing and Security Regression Checklist

In a test environment isolated from production data (for example using Testcontainers to run an isolated dev Vault alongside the Spring Boot app), include at least these cases:

1. **Unauthenticated:** a tokenless caller sees only minimal health status; `/actuator/prometheus` and `/internal/ops/vault` are denied by design.
2. **Wrong role:** a valid JWT missing `SCOPE_ops.read` cannot read ops endpoints; missing `SCOPE_metrics.read` cannot scrape metrics.
3. **Authorized role:** an operator/collector with the right scope receives allowlisted data, with zero secrets or stack traces.
4. **Unexposed endpoints:** `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, `/actuator/logfile`, `/actuator/loggers`, and `/actuator/shutdown` are unreachable via web. Distinguish 404/403 by route and security layer.
5. **Response payload inspection:** seed dummy secrets with special markers into test sources; assert markers **never** appear in JSON, metrics, logs, traces, or error responses.
6. **No metadata leakage:** test with simulated paths/lease IDs, JWTs, tenant names, and private keys; confirm none are echoed back.
7. **Expired Vault token:** management endpoints still return clean status; never throw raw Vault exceptions or trigger re-login per scrape.
8. **Vault downtime:** readiness/liveness behave as specified; verify no request floods or continuous pod restarts happen solely due to a Vault outage.
9. **Realistic networking:** test from outside ingress and from unauthorized pods; do not test only on `localhost`.
10. **Cardinality checks:** send requests with varied IDs/paths; metric series count must not grow with IDs/secret paths.

Response expectation matrix (assuming JWT auth and minimal health output):

| Caller | `/actuator/health` | `/actuator/prometheus` | `/internal/ops/vault` |
| --- | --- | --- | --- |
| Probe without JWT | Status only | Denied | Denied |
| Business API user | Status only | Denied | Denied |
| Collector with `metrics.read` | Status only | Filtered metrics | Denied |
| Operator with `ops.read` | Status only | Denied unless `metrics.read` also held | Safe aggregated DTO |

Exact HTTP status codes may be 401, 403, or 404 depending on Spring Security, exposure, and gateway settings; test **actual authorization and response bodies** rather than asserting a single fixed status code across every deployment.

### 13.1. Test Content, Not Just Status Codes

A test asserting only HTTP 200 can still miss secrets inside JSON or metric labels. For every permitted endpoint, verify the exact schema, allowlisted field set, and size bounds, and seed dummy data in test environments to catch reflection/echoing. Avoid tests that compare output against the serializer's own logic and overlook newly added fields.

## 14. Common Design Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Exposing `*` Actuator endpoints in production | Opens configuration, diagnostics, and sensitive controls | Allowlist minimal health/metrics |
| Returning `VaultResponse` directly | May include KV secrets, tokens, lease metadata | Map to a DTO holding only aggregated status |
| Allowing every authenticated user to view ops APIs | Product users have no operational need | Dedicated scopes/roles, route-based authorization |
| Relying only on `/internal/` path naming for protection | URLs are not authorization controls | Spring Security + gateway + network policy |
| Tagging metrics with raw `path` or `lease_id` | Leaks infrastructure details and blows up cardinality | Fixed/allowlisted labels |
| Health probes calling Vault to issue secrets each time | Adds load, creates leases, risks cascading failures | Bounded probes/caching, no real secrets |
| Returning stack traces/exceptions to HTTP callers | Can expose endpoints, tokens, and configuration | Standardized error responses, sanitized internal logs |
| Leaving DEBUG enabled on Vault client long-term | May record sensitive data and raise log costs | Time-bound activation with redaction checks |
| Assuming Actuator sanitizes everything | Custom endpoints, traces, and metrics are not auto-masked | Test every accessible output |

## 15. Takeaways

**Management endpoints are part of the application's security boundary.** With Spring Vault, an application may access many secrets under Vault ACLs, yet should only expose over HTTP the signals required for observation and operations.

- Inventory all Actuator and custom ops endpoints; expose only those with a clear justification.
- Keep `health` minimal and separate liveness/readiness; protect `prometheus` and diagnostics with identity, roles, network controls, and auditing.
- Never return `VaultResponse`, KV secrets, Vault tokens, JWTs, lease IDs, plaintext DEKs, PKI private keys, or stack traces.
- Keep metrics low-cardinality without dynamic sensitive data; apply redaction rules to logs and traces too.
- Never make heavy Vault calls or issue credentials inside health probe paths; use timeouts/caching for dependency observation.
- Test with unauthorized users, authorized roles, dummy secrets, and real ingress paths.

### Reference Documentation

- [Spring Boot Actuator — Production-ready Features](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Spring Boot Actuator — Exposing Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [HashiCorp Vault — Security Model](https://developer.hashicorp.com/vault/docs/internals/security)
