# Health Monitoring of HMAC Authentication Services: Liveness, Readiness, and Security Dependencies

## 1. Why Is Health Monitoring Especially Important for HMAC?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, HTTP requests are authenticated using HMAC with a **shared secret**. Client and server agree on a **canonical request** that may include the method, URI, a chosen header set, or a body hash. The server verifies the signature, checks timestamp and anti-replay nonce, applies key rotation, and passes the authenticated principal to the **authorization** layer.

A service might continue returning `200 OK` from a naive health endpoint while the main API cannot authenticate a single request: the key store is disconnected, the nonce store is down, canonicalization broke after a gateway update, or the active key version was accidentally revoked. Conversely, a service might still be able to authenticate via valid cached keys while an overly strict health probe marks every instance `DOWN`, ejecting the entire fleet from the load balancer.

**Health monitoring** is more than hitting a URL and seeing `UP`. It must answer three distinct questions:

1. **Is the process alive and able to make progress?** That is *liveness*.
2. **Is the instance currently ready to accept HMAC requests under published policy?** That is *readiness*.
3. **Does a real signed request traverse the gateway, HMAC verifier, anti-replay, and authorization properly?** That is an *end-to-end synthetic check*, which cannot be inferred merely from a key store answering `PING`.

This lesson in the **Monitoring** chapter builds a health model for Spring Boot 3 / Spring Security 6 across both Servlet MVC and WebFlux, combining Spring Boot Actuator, Kubernetes probes, metrics, alerts, key rotation, and incident response.

**Security principle:** health can indicate service readiness, yet **never substitutes for HMAC verification**. When dependencies prevent verifying signatures or anti-replay, protected requests must *fail closed*; never skip authentication merely to keep health `UP`.

## 2. Distinguishing Health, Metrics, Tracing, and Audits

Each observability signal answers a different question:

| Signal | Question | Example |
| --- | --- | --- |
| Liveness probe | Does the process need restarting? | `GET /actuator/health/liveness` |
| Readiness probe | Can this instance receive new traffic? | `GET /actuator/health/readiness` |
| Health contributor | Do essential dependencies meet readiness conditions? | `hmacKeyStore`, `hmacNonceStore` |
| Synthetic request | Does the real HMAC signing flow from client to service work? | Sign a canary request and verify response |
| Metric | How many requests are rejected, slow, or hitting outages? | `401`, `403`, `503`, signature mismatches, replays |
| Distributed trace | Which hops and components did a specific request traverse? | Trace ID across gateway and verifier |
| Security audit | Which credential authenticated, and which policy allowed/denied? | `auth_accepted`, `authz_denied` with safe key tag |

A `HealthIndicator` returning `UP` does not prove every canonical path, algorithm, client key version, and nonce check works. Conversely, a request returning `403` may indicate **authentication succeeded while authorization denied**, not that the HMAC verifier's health is broken.

Therefore, never define health as "zero `401`s in 5 minutes." Rejecting bad signatures or replays is **expected security behavior**, not a system outage.

## 3. Liveness, Readiness, Startup, and Health Statuses

### 3.1. Liveness: Process Still Running

Liveness answers: is the instance wedged badly enough that restarting it could restore it? In Spring Boot, `LivenessState` reflects application lifecycle, typically `CORRECT` once started.

**Never place Redis nonce-store or Vault/key-store calls inside liveness.** If Redis drops connectivity for a few seconds and every pod's liveness flips `DOWN`, Kubernetes may continuously restart the application. This neither restores Redis nor helps recovery; it adds load, wipes warm caches, and prolongs the outage.

### 3.2. Readiness: Accept New HMAC Requests?

Readiness answers whether the instance belongs in the load balancer's pool receiving traffic. When the app has not loaded valid signing configs, cannot fetch keys, or cannot guarantee anti-replay, readiness can return `OUT_OF_SERVICE`/`DOWN` per policy.

However, **do not blindly wire every dependency into readiness**. If all pods share one nonce store and the store fails, marking every pod `DOWN` can leave Kubernetes with zero endpoints instead of returning controlled `503`s. Readiness design must account for architecture, caching, blast radius, and failovers.

A sound policy for an HMAC API requiring anti-replay is: if the nonce store continuously fails and no safe alternative exists, protected requests fail closed; readiness may transition to `DOWN` after a defined threshold, or stay `UP` so the API emits explicit `503`s during a shared dependency outage. **The invariant is never skipping nonce checks.**

### 3.3. Startup Probe

When an app needs time to load policies, connect to key stores, or warm caches, a Kubernetes `startupProbe` gives extra startup headroom before regular liveness/readiness checks begin. Startup probes do not prove HMAC correctness and do not replace startup validation.

### 3.4. Health Statuses

| Spring Boot Health Status | Typical Meaning | Default HTTP Often Seen |
| --- | --- | --- |
| `UP` | Operating per contributor/group criteria | `200` |
| `DOWN` | Not operating per health criteria | `503` |
| `OUT_OF_SERVICE` | Temporarily out of service | `503` |
| `UNKNOWN` | Indeterminate | Often `200` unless custom mapping configured |

Spring Boot allows configuring status aggregation order and HTTP status mappings; never assume every custom status always returns the same HTTP code. Inspect real responses from `/actuator/health/readiness` in the target deployment environment.

```mermaid
flowchart TD
    A["Kubernetes / Load balancer"] --> B["Liveness"]
    A --> C["Readiness"]
    B -->|"Process cannot make progress"| D["Consider restarting pod"]
    B -->|"UP"| E["Keep process running"]
    C -->|"UP"| F["Allow new traffic"]
    C -->|"DOWN / OUT_OF_SERVICE"| G["Stop routing traffic temporarily"]
    F --> H["Real HMAC verification on every request"]
    H --> I{"Signature, key, timestamp,\nnonce valid?"}
    I -->|No| J["401 or 5xx infra error\ndo not call controller"]
    I -->|Yes| K["Authorization"]
    K -->|Missing permission| L["403"]
    K -->|Permitted| M["Business handler"]
```

The diagram shows core behavior; a liveness failure does not guarantee a restart fixes the fault, and readiness endpoints are only one signal used by Kubernetes.

## 4. Health Model for HMAC Dependencies

Selecting contributors must be based on **mandatory service capabilities**, not merely component names.

| Component | Role in HMAC | Safe Health Check | What NOT to Do |
| --- | --- | --- | --- |
| Key store / credential registry | Select secret by key ID and key version | Check lightweight metadata access or a purpose-built op | Dump secrets, test every key, scan client lists |
| Secret manager / KMS | Issue or protect key material | Check reachability when dependency is truly critical | Print fetched secrets or unwrap every key per probe |
| Nonce / replay store | Atomic nonce reservation shared across instances | Cheap connectivity + write capability where appropriate; separate synthetic reserve | Use real client nonces, or `exists` then `set` as an atomic test |
| Clock / time sync | Evaluate timestamps and clock skew | Monitor clocks/offsets via ops infra, bucketed skew stats | Emit warnings for every 1-second skew request |
| Canonicalization policy | Identical signing contract on client/server | Startup validation, version checks, test vectors/synthetics | "Try multiple canonical forms" until a signature matches |
| Key rotation state | Which key versions are active/revoked | Check policy metadata/version | Print old/new secrets or log entire credential registry |
| Gateway / ingress | Preserve URI/headers/body per contract | Synthetics through edge, proxy availability metrics | Trust client-claimed `Forwarded` headers |
| Authorization policy | Decide permissions post-authentication | Rule/policy load status, minimal-scope synthetic client | Equate `403` with signature errors |
| HMAC implementation | Correct algorithm and encoding for hash/MAC | Known-answer tests at startup/CI; controlled canary | Sign with production secrets and log raw signatures/outputs |

### Connectivity Health Is Not Correctness Health

Suppose the key store answers `PING` normally, yet a key version record is misconfigured. Connectivity probes stay `UP`; only requests using that version fail. Conversely, local caches can keep valid keys usable within policy bounds even if the secret manager API is momentarily slow.

Hence, use **two layers**:

- Frequent, cheap, safe probes to assess instance readiness.
- Deeper synthetic/integration checks validating real HMAC flows, key rotation, canonicalization, and anti-replay at lower frequency with timeouts and dedicated test accounts.

## 5. Fail-Closed Policy and Health Must Stay Separate

For protected requests, the verifier typically executes:

1. Verify credential/signature headers match the contract; validate grammar, length bounds, and allowed algorithms.
2. Look up the key by ID/version and check key status from trusted data.
3. Build the canonical request from method, URI, signed headers, and raw body hash per contract.
4. Verify the HMAC signature; never disclose expected signatures or secrets.
5. Check the timestamp against the allowed window and clock-skew policy.
6. Reserve the nonce via an **atomic** operation, preventing two concurrent requests from passing together.
7. Build a trusted principal/authorities; authorization may still deny afterward.

Do not confuse these outcomes:

| Outcome | Typical HTTP | Impact on Health |
| --- | --- | --- |
| Missing or wrong signature | `401 Unauthorized` | Not health `DOWN` |
| Reused nonce, expired timestamp | Usually `401` per contract | Not health `DOWN` if store is healthy |
| Valid HMAC, missing authority | `403 Forbidden` | Not health `DOWN` |
| Key/nonce store timeout, cannot verify | Appropriate `503`/`5xx` | May affect readiness; must fail closed |
| Body too large | `413 Content Too Large` | Input error, not health `DOWN` |
| Malformed JSON after valid HMAC | `400 Bad Request` | Input error, not health `DOWN` |
| Widespread key rotation misconfig | Many `401`s or `5xx`s depending on cause | Cheap health checks may miss it; use metrics/synthetics |

**Never do this:**

```java
// WRONG: skip nonce checks when the anti-replay store disconnects.
if (!nonceStoreAvailable) {
    return authenticatedClient;  // Fail open!
}
```

Health must never directly disable authentication or authorization. If an instance cannot safely verify HMAC, reject requests; readiness and traffic routing follow separate availability policies.

## 6. Spring Boot Actuator: Controlled Exposure of Health Endpoints

Spring Boot Actuator exposes `/actuator/health`; when probes are enabled, `/actuator/health/liveness` and `/actuator/health/readiness` health groups are available.

Reference Spring Boot 3 configuration:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
      show-components: never
      group:
        readiness:
          include: readinessState,hmacKeyStore,hmacNonceStore
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Explanation:

- `probes.enabled: true` activates probe health groups even outside auto-detected Kubernetes environments.
- `show-details: never` and `show-components: never` reduce the public information footprint of health endpoints. This does not replace network access restrictions.
- `readinessState` is Spring Boot's built-in contributor for application readiness state.
- `hmacKeyStore` and `hmacNonceStore` are **sample contributor names** the application must provide; without matching beans, group configuration can fail startup due to missing members.
- `prometheus` requires the registry/exporter dependency and proper endpoint protection; if Prometheus is unused, expose only `health`. Never expose all Actuator endpoints publicly.
- Overall `/actuator/health` may contain more contributors than readiness. What matters is the **endpoint Kubernetes actually calls** and that health group's membership.

With shared dependencies, evaluate carefully before adding `hmacKeyStore`/`hmacNonceStore` to readiness. This example illustrates a **strict readiness** policy: both must pass to accept traffic. If operations permit safely using cached keys while the key store is disconnected, the contributor must reflect *remaining valid verification capability* rather than just remote store pings.

### 6.1. Using a Separate Management Port

`management.server.port` separates Actuator from the main application port. That isolates access control, yet health on a separate port can stay `UP` while the main application port fails to receive requests. Add main-port path checks or configure probes on the traffic-serving port depending on architecture.

An Actuator endpoint reachable on a management port **does not** mean the public edge can reach it. Verify network policies, load balancer targets, and container ports before configuring Kubernetes probes.

### 6.2. Never Expose `show-details: always` Publicly

Details about Vault, Redis, hostnames, cluster IDs, or exception causes inside health responses help attackers map the system. Public health usually only needs a summary status; put deep details into access-controlled logs, metrics, and audits.

## 7. Building `HealthIndicator` for Spring MVC / Servlet

For blocking stacks, Spring Boot Actuator supports `HealthIndicator`. A contributor can verify a dependency's **ability to perform the required operation**, provided it stays cheap and bounded by a timeout.

Example probe interfaces decoupling infrastructure calls from Actuator:

```java
public interface KeyMetadataProbe {
    // true if capable of looking up metadata/keys per policy.
    // Implementation enforces timeout and never returns secrets.
    boolean availableWithin(Duration timeout);
}

public interface NonceStoreProbe {
    // Checks state required for safe nonce reservation.
    // Implementation must enforce timeout; never touch real request nonces.
    boolean availableWithin(Duration timeout);
}
```

Health contributor beans:

```java
@Configuration
public class HmacHealthConfiguration {

    private static final Duration CHECK_TIMEOUT =
            Duration.ofMillis(300);

    @Bean("hmacKeyStoreHealthIndicator")
    HealthIndicator keyStoreHealth(KeyMetadataProbe probe) {
        return () -> {
            try {
                return probe.availableWithin(CHECK_TIMEOUT)
                        ? Health.up().build()
                        : Health.down().build();
            } catch (RuntimeException ex) {
                // Do not add ex.getMessage(), URIs, or secrets to details.
                return Health.down().build();
            }
        };
    }

    @Bean("hmacNonceStoreHealthIndicator")
    HealthIndicator nonceStoreHealth(NonceStoreProbe probe) {
        return () -> {
            try {
                return probe.availableWithin(CHECK_TIMEOUT)
                        ? Health.up().build()
                        : Health.down().build();
            } catch (RuntimeException ex) {
                return Health.down().build();
            }
        };
    }
}
```

This uses `org.springframework.boot.actuate.health.Health`, `HealthIndicator`, `org.springframework.context.annotation.Bean`/`Configuration`, and `java.time.Duration`. `KeyMetadataProbe` and `NonceStoreProbe` implementations are application-supplied.

In Spring Boot, a bean named `hmacKeyStoreHealthIndicator` is typically registered under contributor ID `hmacKeyStore`, and similarly `hmacNonceStore`; verify the actual exposed names with an integration test when configuring groups. Do not confuse bean names with metric names.

**Implementation requirements:**

- Connect/read lightweight metadata with explicit timeouts; never scan the key store or fetch all secrets.
- Never include exception causes or sensitive connection details in health responses.
- Prevent probes from consuming excessive CPU, threads, or firing unbounded calls when overloaded.
- If testing nonce writes, use a dedicated canary key with short TTL, a probe-specific namespace, and rate limits—never modifying real user nonces.
- Probes should check the capability required to verify, not merely "socket open."

### 7.1. Why `PING` Is Not Enough for Nonce Checks

`PING` proves basic connectivity to Redis, not that `SET key value NX EX ttl` for reserving nonces works properly, data is shared across instances, or TTL/eviction policies are right.

Combine:

- Cheap readiness probes: connectivity + lightweight, controlled operations.
- Metrics on real `reserveOnce` errors, latency, timeouts, and conflicts.
- Periodic synthetic/integration checks proving atomic reservation and replay detection, without running on every health request.

Enforce timeouts in the driver/repository; passing a `Duration` parameter into an interface **does not automatically make blocking calls time out** if the implementation ignores it.

## 8. `ReactiveHealthIndicator` for Spring WebFlux

In WebFlux, a probe invoking blocking drivers on the event loop can stall live requests. When reactive APIs exist, use `ReactiveHealthIndicator`.

Illustrative example for a reactive nonce store:

```java
public interface ReactiveNonceProbe {
    // Returns true when the safe check operation succeeds.
    Mono<Boolean> available();
}

@Configuration
class ReactiveHmacHealthConfiguration {

    @Bean("hmacNonceStoreHealthIndicator")
    ReactiveHealthIndicator nonceStoreHealth(
            ReactiveNonceProbe probe) {

        return () -> probe.available()
                .timeout(Duration.ofMillis(300))
                .map(ok -> Boolean.TRUE.equals(ok)
                        ? Health.up().build()
                        : Health.down().build())
                .defaultIfEmpty(Health.down().build())
                .onErrorReturn(Health.down().build());
    }
}
```

Import Reactor `Mono`, `Duration`, and Actuator health types. This example implements **the nonce store only**; if the readiness group also lists `hmacKeyStore`, provide a corresponding key-store contributor as well. Never register both blocking and reactive examples under the same bean name in one application.

Key characteristics:

- `timeout` bounds how long the publisher waits; real drivers must support proper cancellation/timeouts.
- `onErrorReturn(DOWN)` applies strictly to the **health probe**; never copy it into the verifier to turn nonce errors into valid HMACs.
- If the repository uses a blocking API, prefer replacing it with a reactive client. Otherwise, isolate blocking calls onto a bounded scheduler with concurrency limits; never call `block()` inside health endpoints.
- Never call `subscribe()` manually; Actuator subscribes to the contributor's publisher.
- Raw `DataBuffer`s, HTTP bodies, and shared secrets are irrelevant to nonce store health and must never appear in checks.

## 9. Protecting Health Endpoints in Spring Security

Two opposite risks exist:

1. All health endpoints get blocked with `401` by the custom HMAC filter because probes carry no signatures.
2. A developer "fixes" it by setting `/actuator/**` to `permitAll`, accidentally exposing management endpoints.

The fix is separating health probe scopes **precisely** from HMAC-protected business APIs.

### 9.1. `SecurityFilterChain` for Servlet / MVC

Example when Actuator runs on the same port and default base path:

```java
@Bean
@Order(1)
SecurityFilterChain healthProbeSecurity(HttpSecurity http) throws Exception {
    return http
            .securityMatcher(
                    "/actuator/health/liveness",
                    "/actuator/health/readiness")
            .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .build();
}

@Bean
@Order(2)
SecurityFilterChain hmacApiSecurity(
        HttpSecurity http,
        HmacRequestVerifier verifier) throws Exception {

    return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated())
            // Add the HMAC filter at the right order inside this chain.
            .addFilterBefore(
                    new HmacAuthenticationFilter(verifier),
                    UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

This wiring is illustrative: `HmacRequestVerifier` and `HmacAuthenticationFilter` are application-defined with matching constructors/signatures. It also omits API-specific CSRF/session/entry-point settings; production apps must configure those completely per scheme and route.

**Important detail:** `permitAll` on the health chain does not protect endpoints from a `Filter` registered **globally** in the Servlet container. If the HMAC filter is registered outside Spring Security's chain, it can still run ahead of health endpoints. Avoid duplicate filter registration and verify via tests.

Another `SecurityFilterChain` or network controls should protect all Actuator endpoints outside those two probe routes. Never leave unmatched routes open by default if system policy requires authentication.

### 9.2. `SecurityWebFilterChain` for WebFlux

Example isolating probe routes with `SecurityWebFilterChain`:

```java
@Bean
@Order(1)
SecurityWebFilterChain healthProbeSecurity(ServerHttpSecurity http) {
    return http
            .securityMatcher(ServerWebExchangeMatchers.pathMatchers(
                    "/actuator/health/liveness",
                    "/actuator/health/readiness"))
            .authorizeExchange(auth -> auth.anyExchange().permitAll())
            .build();
}
```

The business API chain attaches `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and `AuthorizationWebFilter` per the HMAC contract. If any custom `WebFilter` is registered globally, verify it does not apply HMAC to probes through an overly broad matcher.

### 9.3. Public Probe Does Not Mean Public Internet

`permitAll` in a chain only governs HTTP authorization inside the application. Probe endpoints should still be restricted via network policies, firewalls, service meshes, or management interfaces. Liveness/readiness are meant for kubelets or internal load balancers, not the public Internet.

Never put a shared secret or real client `Authorization` into readiness probes. Probes are not authentication flows and must not consume business nonces.

## 10. Kubernetes Probes and Rollout Behavior

Example Kubernetes deployment using application port `8080` for Actuator health:

```yaml
containers:
  - name: hmac-api
    image: example/hmac-api:1.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 1
```

Numbers are **examples**, not universal settings for every workload. Tune to warm-up times, CPU, latency budgets, dependency recovery speed, and rollout policies.

If Actuator uses a separate management port, update `port` and remember a separate port may not reflect the main HTTP path. Avoid readiness probes executing dozens of expensive infrastructure checks every 5 seconds per pod.

### 10.1. Avoiding Cascading Outages

If a shared nonce store fails, multiple replicas may return `DOWN` readiness together. Once all pods leave endpoints, callers see connection/gateway errors instead of HTTP `503`s from the app, complicating debugging.

Choose a deliberate strategy:

- **Strict readiness:** report `DOWN` when HMAC cannot be guaranteed; works well when routing has healthy alternative backends.
- **Traffic-retaining readiness:** stay `UP` during transient shared-dependency faults while protected requests return `503`/fail closed; operational metrics and alerts must report accurately.
- **Graceful degradation:** permitted only when a **predefined safe verification fallback** exists—such as valid cached keys paired with an atomic nonce store; never disable anti-replay.

Base this decision on architecture and availability objectives, never merely to keep every probe green.

### 10.2. Readiness During Shutdown

During rolling updates, apps can flip readiness to unready before closing listeners so load balancers stop sending new requests. That does not guarantee all in-flight requests have finished; combine with graceful shutdown, timeouts, and idempotency.

For in-flight HMAC requests, never skip nonce reservation or signature verification because an instance is shutting down.

## 11. Synthetic HMAC Health Checks: Testing the Real Path Without Side Effects

Connectivity readiness only checks infrastructure capability. A purpose-built synthetic check answers: "Do client signing, gateway traversal, HMAC verification, anti-replay, principal binding, and authorization all work end to end?"

Example flow:

```mermaid
sequenceDiagram
    participant S as Synthetic runner
    participant G as API gateway
    participant H as HMAC service
    participant K as Key/nonce stores
    S->>S: Generate fresh timestamp and nonce
    S->>S: Canonical request + HMAC (canary secret)
    S->>G: GET /internal/signed-canary + signature
    G->>H: Forward request per gateway contract
    H->>K: Lookup key, verify HMAC, reserve nonce
    K-->>H: Success
    H-->>G: 204 No Content (canary scope)
    G-->>S: 204 No Content
```

### 11.1. Designing a Safe Canary

- Use a **dedicated credential** with minimal authority—never a production client's shared secret.
- The canary endpoint should be a controlled read-only/no-op operation that never creates orders, transfers funds, or mutates customer data.
- Generate a fresh timestamp and nonce **on every check**; reusing a nonce rightly triggers replay rejection rather than proving the API broke.
- Route the canary through the exact gateway/route/HMAC verifier under test; bypassing security reduces it to a plain HTTP health check.
- Protect the canary endpoint with authentication and network policies; never make it a special `permitAll` exception.
- Never put credentials in query strings and never log signatures/shared secrets.
- Bound frequency, timeouts, retries, and caller origins. Use request IDs to correlate results with authorized traces.
- Separate canary traffic in aggregate metrics via a fixed route enum, never using tags containing secrets or raw key IDs.

### 11.2. Testing Negative Paths

A synthetic expecting only `204` does not prove the server blocks replays or rejects bad signatures. Periodically run controlled checks in permitted environments:

1. Send a validly signed request with a fresh nonce → canary succeeds.
2. Resend the exact same request and old nonce → must be rejected as replay.
3. Alter one byte in canonical path/body/header while keeping the old signature → must be rejected by HMAC.
4. Use a valid credential lacking the canary resource's authority → `403`, not `401`.
5. Traverse a gateway applying rewrites/forwarded metadata → canonical request still verifies per contract.

Do not run high-frequency negative probes that add load, pollute nonce stores, or trigger false alarms. Every check needs expected outcomes, rate limits, and clear ownership.

### 11.3. Synthetics Must Not Drive Kubernetes Liveness Directly

If an HMAC check through the gateway fails because of the gateway or key store, restarting every service pod will not heal the system. Use synthetics for **alerting, SLOs, and root-cause analysis**, never wired blindly into liveness.

## 12. Monitoring Key Rotation and Verification Capability

Key rotation makes health easy to misinterpret. Possible states include:

| Scenario | Connectivity Health | Real Authentication | How to Monitor |
| --- | --- | --- | --- |
| Key store `UP`, key v2 active | `UP` | Succeeds if signature valid | Canary v2 + accepted metric |
| Key store `UP`, client still uses v1 in overlap | `UP` | Allowed if policy accepts v1 | Track `previous_allowed` key class share |
| Key store `UP`, v1 revoked | `UP` | v1 requests must return `401` | Track rejected metric; never arbitrarily re-enable v1 |
| Key registry missing v2 record | `PING` probe may be `UP` | v2 clients fail | Config validation and new-version canary |
| Secret manager slow, cached keys still valid | Connectivity probe may be `DOWN` | Can safely authenticate within TTL if policy allows | Readiness based on real capability, not remote `PING` alone |
| Key material or policy leaked/wrong | Connectivity probe may be `UP` | Security risk | Audit, rotate/revoke; do not rely on HTTP health |

Never print secrets or expected HMACs to explain why key rotation raised `401`s. Metrics should use a trusted enum `current`, `previous_allowed`, `revoked_rejected`; when tracing a specific credential, log a verified key tag in protected audits—**never put raw key IDs in metric labels**.

A startup test can run HMAC-SHA256 known-answer tests using **public/non-sensitive test vectors** to catch misconfigured algorithms, encodings, or canonicalizers. This does not replace verification against the live key store.

## 13. Combining Health with Metrics, Alerts, and Dashboards

Watching only current `UP`/`DOWN` status misses brief outages and hides root causes. Combine:

| Metric Group | Example | Signal to Watch |
| --- | --- | --- |
| Readiness | Probe success/failure or health group status | Which instances are out of rotation? |
| Authentication outcomes | `hmac_authentication_outcomes_total` (app-defined meter) | How are accepted/rejected/unavailable trending? |
| Rejections | `hmac_requests_rejected_total` (app-defined meter) | `401` from bad signatures/replays vs. `403` from permissions |
| Dependency failures | `hmac_dependency_failures_total` | Key store, nonce store timeouts or outages |
| Dependency latency | Timer/histogram with finite name and tags | Key lookup / nonce reserve unusually slow? |
| HTTP | `http.server.requests` from Micrometer | `401`, `403`, `503`, p95/p99 latency |
| Synthetic | `hmac_canary_success` / duration | Did end-to-end break after deploy? |
| Gateway | Gateway 4xx/5xx, route errors | Errors occurring before requests reach the service? |
| Clock skew | Histogram buckets | Many clients sending out-of-window timestamps? |
| Key rotation | Accepted by bounded version class | How much traffic still uses valid old keys? |

Meter names other than standard framework metrics are **application-defined suggestions**, not built into Spring Boot by default.

### 13.1. PromQL Examples

Assuming the application actually exports `hmac_dependency_failures_total` with a finite `dependency` tag:

```promql
sum by (dependency) (
  rate(hmac_dependency_failures_total[5m])
)
```

To track rejected auth traffic:

```promql
sum by (stage, reason) (
  rate(hmac_requests_rejected_total[5m])
)
```

To monitor a synthetic canary (if the runner exports Gauge `hmac_canary_success` as 0/1):

```promql
min_over_time(hmac_canary_success[5m]) == 0
```

Interpretation depends on how the runner exports metrics and its run cadence. If the canary emits no samples for 5 minutes, the expression above does not automatically report "missing data"; maintain a separate alert for absent/missing samples. Likewise, Prometheus `up` only confirms scrape success, not HMAC endpoint readiness.

### 13.2. Alerts Must Separate Security Incidents from System Outages

- Rising `invalid_signature` can mean gateway canonicalization changed, a client signer bug, or an attack.
- Rising `replay_detected` can mean retries reusing old nonces or real replay activity.
- Rising `403`s usually relate to permissions/tenants and must not be lumped into "HMAC verification down."
- Rising `503`s alongside `nonce_store_unavailable` point to anti-replay store availability, **not bad client signatures**.
- Mass readiness `DOWN`s happening together point to a shared dependency outage or overly strict readiness policy.

Tune thresholds to real traffic, per-route baselines, error budgets, and impact. Never configure "any `401` is critical" on a public Internet-facing endpoint.

### 13.3. Observe Without Leaking Secrets

Never put `keyId`, raw `Authorization`, signatures, nonces, raw URIs/queries, untrusted client IPs, or bodies into metric labels. Never log shared secrets, expected HMACs, intact canonical requests, or key material.

Use trusted request IDs/trace IDs, route templates, and allowlisted reason codes inside protected logs/traces; keep metrics strictly to low-cardinality labels like `stage`, `dependency`, `route_class`, and `reason_group`.

## 14. Gateways, Proxies, and Health Endpoints

Gateway placement directly impacts health interpretation:

- Direct pod probes report `UP`, while clients cannot reach the public hostname due to gateway routing bugs.
- Proxy rewrites `/v1/orders` to `/internal/orders` causing HMAC mismatches, while unsigned health stays `UP`.
- Spoofed or overwritten `Forwarded`/`X-Forwarded-*` headers break canonical host/scheme.
- Gateway strips `Authorization` or mutates bodies/`Content-Encoding` so the verifier no longer sees what was signed.
- Actuator gets caught by an overly broad HMAC security matcher, returning `401` to kubelet and marking healthy API pods unready.

To separate issues, test at **two points**:

1. **Instance-local health** for pod liveness/readiness and critical dependencies.
2. **End-to-end signed synthetic** traversing the public/trusted gateway to a real HMAC-verified endpoint.

Maintain an explicit canonical URI contract: whether clients sign the public path or upstream path; where paths, queries, signed headers, and bodies may transform; and where servers obtain trusted metadata. Never rely on client-sent `X-Original-URI` just to "make the canary green."

## 15. Runbook When Health Turns Red

When kubelet, gateways, or synthetics alert, isolate the failure type **before** touching security policy.

### 15.1. Readiness DOWN, Liveness UP

1. Check which contributors belong to the readiness health group: `readinessState`, key store, nonce store?
2. Check whether multiple pods failed simultaneously; simultaneous fleet failures point to a shared dependency.
3. Check key-lookup and nonce-reserve timeout/latency metrics, key cache/secret manager status, and network health.
4. Confirm protected requests fail closed with appropriate `5xx`s when verification is impossible; **never disable anti-replay**.
5. Assess whether ejecting pods from the load balancer leaves zero healthy endpoints. Change readiness policies only through approved procedures.

### 15.2. Liveness DOWN

Inspect process health, deadlocks, OOMs, event-loop blocking, thread starvation, and startup changes. Do not blame a key-store outage for restarting pods unless that dependency was wrongly wired into liveness.

### 15.3. Health UP Yet 401s Climb

1. Break down `missing_credential`, `invalid_signature`, `timestamp_out_of_window`, and `replay_detected`.
2. Compare gateway deploys, canonicalization versions, signed header sets, and path/query rewrites.
3. Inspect clock sync/skew, key rotation overlaps, client signers, and nonce retries.
4. Test with vectors/canaries using dummy data; never dump secrets or expected signatures to logs.
5. Verify controllers never run on rejected requests.

### 15.4. Health UP Yet 403s Climb

HMAC authentication likely succeeded. Inspect authority mappings, principals, tenant/resource ownership, policy updates, and route matchers. Never "fix" `403`s by bypassing signature checks or granting broad permissions outside process.

### 15.5. Synthetic Red, Local Readiness Green

Inspect gateway, TLS, DNS, routes, `Forwarded` headers, and the full signing contract. Synthetics should report request ID, route, error category, and timestamp without disclosing credentials.

## 16. Testing Health: Do Not Assert Only `UP`

Unit and integration tests must verify both **healthy behavior** and **dependency-failure behavior**.

### 16.1. Contributor Unit Test

With a fake `KeyMetadataProbe`:

```java
KeyMetadataProbe healthy = timeout -> true;
KeyMetadataProbe unavailable = timeout -> false;

// Build HealthIndicator instances from factory/config fixture.
assertEquals(Status.UP, healthyIndicator.health().getStatus());
assertEquals(Status.DOWN, unavailableIndicator.health().getStatus());
```

`healthyIndicator` and `unavailableIndicator` are test fixtures created from the earlier config. Add tests for thrown exceptions, timeouts, and slow responses; contributors must never return details containing credentials.

### 16.2. MVC Integration Testing with `MockMvc`

Assuming Actuator, registered health contributors, and matching security chains:

```java
mockMvc.perform(get("/actuator/health/liveness"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("UP"));

// When key/nonce readiness contributors are DOWN:
mockMvc.perform(get("/actuator/health/readiness"))
        .andExpect(status().isServiceUnavailable())
        .andExpect(jsonPath("$.status").value("DOWN"));
```

These assertions are **conditional** on fixtures: making readiness `DOWN` requires putting the fake dependency into an error state and ensuring group membership, status aggregation, and HTTP mapping match in the test environment. Never expect `DOWN` under healthy default tests.

Also verify probes require no HMAC headers while `POST /api/orders` without credentials still returns `401`. Avoid `@AutoConfigureMockMvc(addFilters = false)`, which hides security filters blocking probes.

### 16.3. WebFlux Integration Testing with `WebTestClient`

```java
webTestClient.get()
        .uri("/actuator/health/readiness")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.status").isEqualTo("UP");
```

Tests confirm `ReactiveHealthIndicator` works, times out properly when the nonce store hangs, and never blocks the event loop. Adjust URIs when using separate ports or custom base paths.

### 16.4. End-to-End Test Matrix

| Scenario | Health / Probe | Real HMAC Request |
| --- | --- | --- |
| App started, key/nonce ready | Liveness UP, readiness UP | Valid requests processed |
| Key store disconnected | Liveness stays UP; readiness per policy | Never authenticate blindly; fail closed |
| Nonce store disconnected | Liveness stays UP; readiness per policy | Never skip replay check; return appropriate `5xx` |
| Valid key cache, store briefly down | Readiness reflects safe auth capability | Proceed only if policy genuinely guarantees safety |
| Missing/invalid credential | Probes stay UP | `401`, handler does not run |
| Duplicate nonce | Probes stay UP | Replay rejected |
| Valid HMAC, missing permission | Probes stay UP | `403` |
| Invalid JSON after valid HMAC | Probes stay UP | `400` |
| Key rotation overlap | Probes stable if dependencies healthy | Allowed key versions verify accurately |
| Revoked key | Connectivity probe may stay UP | Requests with revoked key rejected |
| Gateway rewrites path wrong | Local probes UP; signed canary may fail | Signature mismatch before business logic |
| Health endpoint blocked by HMAC filter | Kubelet gets `401` → fails | Fix matcher; never open protected APIs |
| Log/metrics infra failing | Health per mandatory audit policy | Never bypass HMAC/anti-replay |
| Same nonce across two instances | Probes miss race | At most one request passes atomic reserve |
| Slow startup | Startup probe grants warm-up headroom | No business traffic before readiness |

## 17. Common Mistakes

1. **Putting Redis/Vault inside liveness.** Shared dependency loss restarts all pods without fixing the cause.
2. **Assuming health `UP` proves HMAC works.** Healthy sockets do not prove canonicalization, key versions, or replay semantics.
3. **Testing production keys in probes and logging signatures.** Probes become credential consumption/leak vectors.
4. **Using real request nonces as health canaries.** Causes replay false positives and data side effects.
5. **Leaving health check timeouts/load uncapped.** Frequent multi-pod probes overload stores.
6. **Exposing all Actuator endpoints to the Internet.** Exposes topology, configs, and management surfaces.
7. **Applying one HMAC security chain to health.** Kubelet sends unsigned probes and gets `401`s.
8. **Quick-fixing with `permitAll("/actuator/**")`.** Accidentally opens other management endpoints.
9. **Letting requests proceed when the nonce store fails.** Health or availability must never force fail-open behavior.
10. **Treating high `401` counts as health down.** Rejecting invalid signatures or replays is correct security behavior.
11. **Treating `403` as an authentication failure.** Valid principals lacking permissions need separate tracking.
12. **Using raw key IDs/URIs/nonces as metric labels.** Increases cardinality and leak risks.
13. **Not testing probes across real ports/routing.** A separate health port can stay green while public ingress fails.
14. **Adding every dependency to readiness without impact analysis.** One shared outage can drain all endpoints.
15. **Using canaries with business side effects.** Health checks must never create real payments or orders.
16. **Failing to separate store failures from bad signatures.** Produces fake `401`s and hinders outage triage.

## 18. Practice Lab: Building Health and Synthetic Monitoring for an HMAC API

Suppose a system protects two endpoints: `POST /api/orders` requiring `orders:create`, and `GET /api/orders/{id}` requiring `orders:read`. Clients compute HMAC-SHA256 over method, canonical URI/query, headers, and raw-body SHA-256; every request uses a fresh timestamp/nonce. The service sits behind a gateway, fetches key versions from a credential registry, and uses Redis as its nonce store.

Tasks:

1. **Define the health contract:** liveness reflects process progress alone; readiness tracks app state and truly required capabilities. State strict vs. traffic-retaining readiness explicitly.
2. **Configure Actuator:** enable liveness/readiness, restrict `show-details`, expose only needed endpoints, and lock down management access.
3. **Write health contributors:** check key metadata and nonce operations with timeouts without fetching/logging secrets; in WebFlux, implement non-blocking `ReactiveHealthIndicator`.
4. **Separate security chains:** probes have exact matchers; business APIs traverse HMAC authentication, timestamp/nonce checks, and authorization.
5. **Create Kubernetes probes:** startup, liveness, and readiness on the right port/path, tuning timeouts and thresholds to the real environment.
6. **Build a synthetic runner:** dedicated canary key, unique nonces, non-side-effecting endpoint, routed through the real gateway; verify success, replay rejection, and signature tampering at controlled frequency.
7. **Record metrics:** readiness state, dependency errors/latency, HMAC accepted/rejected/unavailable, `401`/`403`/`503`, canary success, and gateway errors.
8. **Write alerts/runbooks:** separate signed canary failures from readiness down, nonce outages, key rotation, or gateway canonical mismatches. Never use disabling signature checks as remediation.
9. **Write tests:** Mockito/unit health tests, `MockMvc` or `WebTestClient` through security chains, end-to-end synthetics, nonce concurrency, key rotation, and dependency failures.

**Completion criteria:** Health probes are protected and accurately reflect readiness; key/nonce store failures never make HMAC fail open; bad signatures, replays, or missing authorities are never misread as process down; synthetic checks prove end-to-end signing/verification across proxies/gateways; and metrics, alerts, and runbooks separate authentication, authorization, dependency, and routing faults without disclosing shared secrets or sensitive data.
