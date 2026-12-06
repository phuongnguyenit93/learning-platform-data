# Reusing Clients and Reducing Unnecessary Logins

> **Spring Vault — Observability and Performance.** When a Java application uses `VaultTemplate` to read KV secrets, call Transit encryption, request PKI certificates, or manage tokens/leases, creating a new client and logging in to Vault on every request increases latency, creates excessive tokens, and can cause load spikes on the auth backend. The right design is **controlled reuse of Vault client objects and HTTP transports**, letting `SessionManager` manage the token lifecycle, and then measuring login counts, renewals, re-authentications, and actual requests to Vault. This is distinct from caching secret values: reusing tokens does not reduce the number of KV reads.

## 1. Goals and Real-World Scenario

Suppose an `orders-api` service runs on Kubernetes, with each Pod receiving 20 payment requests/second. Before calling the payment gateway, the application needs an API key stored in KV v2. An engineer writes code creating a new `VaultTemplate`/auth setup inside every handler method:

```java
// ANTI-PATTERN - pseudocode illustrating the issue, not production config.
public void handleOrder(Order order) {
    ClientAuthentication authentication = newWorkloadAuthentication();
    VaultOperations perRequestVault = createNewVaultTemplate(
            authentication, newHttpClientForEachRequest());

    String gatewayKey = readGatewayKey(perRequestVault);
    callPaymentGateway(order, gatewayKey);
}
```

This snippet can trigger **extra logins, extra HTTP connections, and extra schedulers/token lifecycles**, driving up costs under high traffic. Even if the auth engine processes requests quickly, when many Pods start simultaneously, login requests can spike abruptly.

Learning objectives:

1. Understand four distinct lifecycles: **Java Vault client, HTTP connection, Vault session token, and secret data**.
2. Configure `VaultOperations`/`VaultTemplate` as a shared bean in the Spring `ApplicationContext` and inject it via constructors.
3. Choose between `SimpleSessionManager` and `LifecycleAwareSessionManager` based on token TTL/renewal/re-login needs.
4. Distinguish **token renewal** from **re-login**, and from **dynamic secret lease renewal**.
5. Design HTTP connection pooling, timeouts, TLS, and cleanup appropriate for your Spring Vault/Spring Framework version.
6. Monitor login/read ratios, auth errors, token TTLs, p95/p99 latency, connection pools, and Vault-side load.
7. Write unit/integration and load tests proving **login counts stay low** while the application still behaves properly after token TTL expiry or revocation.

**Scope:** applies to the `SPRING_VAULT` module using Vault via workload identity and least-privilege policies, KV/Transit/PKI secrets engines, and token/lease lifecycles. This lesson does not provision workload auth itself or override your operations team's authorization policies.

## 2. Distinguishing Four Things to Reuse

| Component | Managed By | Should It Be Shared? | When Must It Be Replaced/Refreshed? |
|---|---|---|---|
| **`VaultTemplate` / `VaultOperations`** | Spring `ApplicationContext` or client configuration | Yes, within the scope of one Vault config/namespace/workload | When endpoint config, trust/auth scope changes, or context closes |
| **HTTP client / connection pool** | HTTP transport underneath Spring Vault | Yes, via a shared request factory/client | On idle timeout, max age, TLS/network failure, pool lifecycle |
| **Vault session token** | `SessionManager` and Vault auth backend | Yes, within the application session matching that identity | Renew when allowed; re-login on TTL expiry/non-renewable/revoked |
| **Secret value** (API key, password, PEM) | Secret owner and application business cache | Only when cache contract and permissions allow | On rotation, lease TTL, invalidation, revocation policy, and freshness |

From the table above, three optimizations are **not equivalent**:

- **Client reuse:** avoids recreating configs/HTTP transports and closes resources properly with lifecycle.
- **Token reuse:** avoids calling auth endpoints on every request, reducing token churn and auth processing cost.
- **Secret caching:** reduces KV/Transit/PKI calls when business logic allows, in exchange for staleness risks and in-memory security requirements.

```mermaid
flowchart TB
    A["HTTP requests to orders-api"] --> B["PaymentService singleton"]
    B --> C["PaymentSecretProvider singleton"]
    C --> D["VaultOperations singleton"]
    D --> E["SessionManager singleton / workload identity"]
    D --> F["HTTP client and connection pool"]
    E -->|"login/renew when needed"| G["Vault auth backend"]
    F -->|"read KV / Transit / PKI"| H["Vault API"]
    G --> I["Vault token with TTL/policy"]
    I --> F
```

Within each process/Pod, a session can manage one Vault client token for that workload. **Do not share tokens across machines via static state or an external cache** just to cut total logins; a token represents a specific identity and scope.

## 3. Anti-Pattern: Creating a Vault Client and Logging In Per Request

This undesirable pattern commonly shows up in four variants:

1. A controller or service calls `new VaultTemplate(...)` inside `handleRequest()` with a fresh auth instance.
2. Code calls `ClientAuthentication.login()` directly before every `kv.get()`.
3. Every secret read creates a new `RestTemplate` or Apache HTTP client and fails to close connections after returning.
4. An HTTP request forwards a user token and the application reuses it as a shared workload token, breaking identity boundaries.

### 3.1. The Cost Is More Than HTTP Latency

Suppose 40 Pods each receive 20 business requests/second and each request needs one KV read:

```text
Business traffic ≈ 40 × 20 = 800 requests/second.

If logging in before every business request:
  auth login rate can approach 800 logins/second.

If each Pod uses one valid session token:
  no per-request login is needed;
  auth traffic occurs mainly at startup or when re-authentication is required.

Even with token reuse:
  if KV is still read on every request, Vault can still receive ≈ 800 KV reads/second.
```

This calculation is **illustrative and implementation-dependent**, not a benchmark result. Token reuse reduces login rate; reducing KV read rate requires appropriate reading/caching patterns or reading only when truly necessary. Never conclude "99% fewer logins means 99% less Vault traffic."

### 3.2. Why Multiple Independent SessionManagers Also Cause Trouble

If three adapters—`KvSecretProvider`, `TransitCryptoProvider`, and `PkiCertificateProvider`—each create their own `ClientAuthentication` + `LifecycleAwareSessionManager` for the **same workload**, each adapter will run its own token/login/renewal session and scheduler. When they require the same identity/policy, share **the same Spring-managed `VaultOperations` and `SessionManager`**.

When **separate identities/policies** are genuinely required (for instance, certificate signing needs a different PKI policy from KV reading), define explicitly named configurations/beans so each identity has its own lifecycle. Never merge distinct business privileges into one token solely to save logins.

## 4. Using a Single `VaultOperations` Bean and Constructor Injection

In Spring, the primary integration point is `VaultOperations` (typically implemented by `VaultTemplate`). Create and manage the bean in configuration and inject the same instance into adapters.

Suppose the application already has a `VaultOperations` bean configured by Spring Vault / Spring Cloud Vault / `AbstractVaultConfiguration`. The adapter simply uses the existing bean:

```java
package example.vault;

import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Component
public final class PaymentSecretProvider {

    private static final String KEY =
            "apps/orders-api/payment-gateway";

    private final VaultKeyValueOperations kv;

    public PaymentSecretProvider(VaultOperations vaultOperations) {
        // Create a local API adapter on the shared VaultOperations.
        // Do not perform login or HTTP calls in this constructor.
        this.kv = vaultOperations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public String readApiKey() {
        VaultResponse response = kv.get(KEY);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required payment secret missing");
        }

        Map<String, Object> data = response.getData();
        Object raw = data.get("api-key");

        if (!(raw instanceof String value) || value.isBlank()) {
            throw new IllegalStateException("Payment secret schema invalid");
        }
        return value;
    }
}
```

The code uses Java 17+ for `instanceof` pattern matching. `PaymentSecretProvider` is a Spring singleton by default and receives the shared `VaultOperations` bean, so it never creates a separate session per read.

A **production-complete implementation** also needs Vault error classification, fail-closed behavior on missing credentials, 403 policy handling, timeouts, and contract-driven caching. The snippet above prioritizes demonstrating **client lifecycle**.

Service layer:

```java
package example.vault;

import org.springframework.stereotype.Service;

@Service
public final class PaymentApplicationService {

    private final PaymentSecretProvider provider;

    public PaymentApplicationService(PaymentSecretProvider provider) {
        this.provider = provider;
    }

    public void pay(PaymentOrder order) {
        String apiKey = provider.readApiKey();
        // Pass apiKey to the internal payment SDK; never log or return it via API.
        // PaymentOrder is an application-defined domain type.
    }
}
```

This example uses a hypothetical domain type `PaymentOrder`; it is not a Spring Vault class. Business code knows nothing about `secret/data/`, Vault tokens, or mount versions.

### 4.1. When Manual Spring Vault Configuration Is Needed

`AbstractVaultConfiguration` is one way to wire Spring Vault beans, providing `VaultEndpoint` and `ClientAuthentication` per environment while managing `VaultTemplate`/`SessionManager`. In most Spring Boot applications that already have Vault auto-configuration, **avoid registering duplicate beans**.

Skeleton example:

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
class WorkloadVaultConfiguration extends AbstractVaultConfiguration {

    private final ClientAuthentication workloadAuthentication;

    WorkloadVaultConfiguration(ClientAuthentication workloadAuthentication) {
        this.workloadAuthentication = workloadAuthentication;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        // Workload auth bean is supplied by an independent configuration.
        // Do not hardcode a static root token here.
        return workloadAuthentication;
    }
}
```

This is a **skeleton** illustrating how to configure a shared client/session; the application must supply real workload authentication (Kubernetes/JWT/AppRole/Cloud IAM, etc.), namespace, TLS, timeouts, and environment routing. Auth setup varies by version and platform. If the auth bean has a circular dependency back to `AbstractVaultConfiguration`, extract an appropriate factory/bootstrap rather than creating a bean cycle.

**Version note:** Spring Vault 3.x commonly uses `RestTemplate` underneath along with its HTTP builders. Spring Vault **4.1** introduces `VaultClient` built on `RestClient` and marks several `RestTemplate`-style builder APIs as deprecated. Service contracts built on `VaultOperations` remain stable; when configuring advanced transport options, always check the Javadoc for your exact version.

## 5. SessionManager: Where Login, Renewal, and Re-Login Are Decided

Spring Vault defines the `SessionManager` interface. Its job is to **obtain a token** so Vault requests use an authenticated session rather than logging in before every request.

Two key implementations:

| Implementation | Primary Behavior | When to Use |
|---|---|---|
| `SimpleSessionManager` | Logs in once in a synchronized manner, reuses `VaultToken`; **no automatic renewal/revocation** | Externally managed static tokens or lab setups with special lifecycles |
| `LifecycleAwareSessionManager` | Reuses tokens, tracks TTL, schedules renewal if renewable, can re-login when needed, manages lifecycle/shutdown | Workload auth with TTL/renewal: AppRole, Kubernetes/JWT/IAM, etc. as supported |
| Custom `SessionManager` | Custom caching/TTL/retry/auth decisions | Only when explicitly required and thoroughly tested for lifecycle/concurrency |

Per Spring Vault documentation, `AbstractVaultConfiguration` sets up `LifecycleAwareSessionManager` by default. It is **thread-safe** and synchronizes concurrent threads requesting a token when the session needs to log in. This is why a single shared `SessionManager` is far more efficient than multiple instances logging in independently.

### 5.1. Token Lifecycle Flow

```mermaid
sequenceDiagram
    participant R as Request thread
    participant V as VaultOperations
    participant S as SessionManager
    participant A as Vault auth backend
    participant K as Vault KV/Transit/PKI

    R->>V: kv.get(path)
    V->>S: getSessionToken()
    alt No valid session yet
        S->>A: Workload login
        A-->>S: LoginToken + TTL/policies
    else Session still alive
        S-->>V: Current token
    end
    S-->>V: Session token
    V->>K: Read/encode/issue with token
    K-->>V: Vault response
    V-->>R: Result
    opt Token renewable, nearing TTL
        S->>A: token renew-self
        A-->>S: New TTL
    end
    opt Terminal TTL/revoked/unrenewable
        S->>A: Re-authenticate when possible
        A-->>S: New LoginToken
    end
```

`renew-self` is **not** `auth/<method>/login`. Renewal extends the token session within Vault limits; re-login creates a new authentication session. Login methods can issue non-renewable tokens, periodic tokens, or tokens with an explicit max TTL, so inspect real TTL/renewability metadata.

### 5.2. `VaultToken` vs. `LoginToken`

Spring Vault distinguishes:

- `VaultToken`: represents a token, e.g., from `TokenAuthentication`; by itself it may carry no TTL/renewability metadata.
- `LoginToken`: a token received from a login method, carrying session metadata required for lifecycle/renewal.
- `LifecycleAwareSessionManager` can use token self-lookup to discover TTL/renewability of a `VaultToken` if configured and permitted; behavior depends on version and permissions.
- On shutdown, the manager only revokes tokens allowed by the lifecycle contract, rather than revoking externally supplied static tokens by default.

**Never write tokens to metrics/logs.** Observe only login/renewal counts, failure states, and remaining time if measured safely.

### 5.3. Why Frequent Logins Can Still Happen Even With SessionManager

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Logs in every few seconds | Token TTL is too short or non-renewable | Vault auth role/token policies/max TTL |
| Logs in on every read | Creating multiple `SessionManager`/`VaultTemplate` instances, or auth continuously failing | Bean scope, session lifecycle, exceptions |
| Login burst when deploying 100 Pods | Every Pod initializes its session at the same moment | Rollout concurrency, readiness, and jitter |
| Re-login fails after TTL | AppRole SecretID exhausted `num_uses`, JWT expired, projected token not refreshed | Mechanism for re-issuing bootstrap credentials/workload identity |
| Renewal fails with 403 | Token revoked, missing token self-renew capability, non-renewable token type | Audit events and Vault auth configuration |
| No login observed yet requests return 403 | Old session token revoked or policy changed | Token lifecycle and re-auth handling |
| One Pod uses multiple distinct tokens | Multiple independent Vault client/auth beans | Dependency graph and container lifecycle |

Never extend TTLs indefinitely as an "optimization" instead of managing logins. TTL configuration is a security decision to coordinate with operations. Kubernetes/JWT auth also has its own rotation/expiry mechanics; platform-issued service account tokens must also be re-read on re-login when required.

## 6. Separating Token, Lease, and Secret Cache Lifecycles

In Spring Vault, there are at least **three distinct clocks**:

| Clock | Subject | Operation That Changes It | What It Does Not Do Automatically |
|---|---|---|---|
| Token TTL | Workload's Vault client token | `renew-self` or re-login | Does not replace cached KV API keys |
| Dynamic secret lease TTL | Engine-issued dynamic password/credential | Lease renew/revoke or new issuance | Does not automatically swap connections in an app pool using the old password |
| Static KV secret version | API key/credential stored in KV v2 | Operator writes new version, rotation | Does not automatically update values held in beans/caches |

If the application uses `SecretLeaseContainer` to manage dynamic credentials, the container can renew or request new secrets according to lifecycle. **Credential consumers** (`DataSource`, HTTP clients, SDKs) still must receive and apply updates in time.

With KV v2, `get(path)` on the current path reads versions per engine semantics. If an adapter has a 10-minute cache TTL, rotating a value in Vault **does not** automatically invalidate the cache unless the application implements invalidation.

**Optimization order:** first eliminate logins caused by improper client creation, then measure read traffic; implement secret caching only when business and security contracts accept a staleness window.

## 7. HTTP Connection Pooling and Timeouts

A token may be reused efficiently, yet every request still pays TCP/TLS handshake costs if the HTTP transport opens a fresh connection or lacks keep-alive/pooling. Examine each layer:

- **Spring Vault HTTP client:** typically backed by a configured request factory/connector, depending on Spring Vault 3.x/4.x and Spring Framework/HTTP libraries.
- **Connection pool:** retains idle connections for reuse, caps total connections, and caps connections per host/route.
- **TLS:** validates hostname and CA chain for the Vault server; connection reuse is never a reason to disable TLS verification.
- **Timeouts:** connect timeout, response/read timeout, pool acquisition wait time, and business deadline.
- **Resource cleanup:** pools/clients are Spring-lifecycle-managed and closed on application shutdown.

### 7.1. Transport Pattern with Spring Framework 6 + Apache HttpClient 5

The snippet below illustrates **creating a connection pool**, which must be wired into Spring Vault's transport configuration for your exact version. It does **not attach automatically** to `VaultTemplate` just because an Apache client bean exists; wire the `ClientHttpRequestFactory` into your Vault client setup.

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;

public final class VaultHttpTransportExample {

    public static HttpComponentsClientHttpRequestFactory factory() {
        var connectionManager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(64)
                        .setMaxConnPerRoute(32)
                        .build();

        CloseableHttpClient httpClient = HttpClients.custom()
                .setConnectionManager(connectionManager)
                .build();

        HttpComponentsClientHttpRequestFactory requestFactory =
                new HttpComponentsClientHttpRequestFactory(httpClient);

        requestFactory.setConnectTimeout(2_000);
        // Read/response timeout and pool acquisition timeout
        // must be configured per your Spring/HttpClient version.

        return requestFactory;
    }
}
```

This is only a **factory** example. In production Spring Boot, register HTTP clients/request factories **as managed beans with dispose/close** tied to the application; a `CloseableHttpClient` bean must be closed properly on shutdown, never recreated per request. Connection eviction/TTL, TLS hostname verification, pool wait timeouts, and saturation metrics must match your actual dependency versions. Older Spring Framework apps using Apache HttpClient 4 have different imports and methods—do not copy this verbatim.

**Starting in Spring Vault 4.1**, client builder APIs shift toward `VaultClient`/`RestClient`; avoid building new code on deprecated `RestTemplateBuilder` methods. Whether on 3.x or 4.x, the goal is **a managed, bounded, and properly closed transport**.

### 7.2. Sizing the Pool with Evidence

Do not set pool size equal to requests per second. A rough estimate of concurrent in-flight requests using Little's Law:

```text
Vault operations: 200 requests/second per Pod
Average latency: 40 ms = 0.04 seconds

In-flight concurrency ≈ 200 × 0.04 = 8

You can test a per-host pool of 16–32 connections,
then measure p95/p99, pool wait time, and CPU.
```

This is an illustrative capacity calculation, **not a fixed recommendation**. If Vault p99 rises or Transit requests carry large payloads, required connection counts will differ. Oversized pools increase open connections/FDs/resource usage on Vault and proxies; undersized pools cause queuing and timeouts. Tune based on measured load.

## 8. Read Secret Per Request or Cache?

Reducing logins does not automatically reduce KV calls. Once `SessionManager` is properly configured, decide **when secrets actually need to be fetched**.

| Approach | Vault Read Rate | Data Freshness | Risks / Operations |
|---|---|---|---|
| Read per request | Can match business request rate | Usually reads latest version on call | High latency/Vault load; direct network dependency |
| Read once at startup | Very low during normal operation | May remain stale for Pod's lifetime | Rotation requires restart and rollout verification |
| Short-TTL cache | Bounded roughly by expiry and concurrency | Stale within TTL window | Needs cache/key limits, redaction, stampede protection |
| Refresh on rotation signal | Usually low | Depends on signal reliability | Needs authenticated event/trigger and rollback path |

With a 1-hour token TTL and a 10-minute secret cache, the token may renew multiple times while the cache holds the old API key. Conversely, refreshing a secret does not force a new login as long as the session token remains valid.

### 8.1. Preventing Cache Stampedes

When thousands of requests see a TTL expire at once, if every thread calls Vault to refresh, traffic spikes. Use in-process **single-flight**: only one thread fetches the new version per key while other threads wait or continue using the old value **only when policy permits**.

Cache constraints:
- Cache keys must be **fixed logical secret IDs**, never raw paths from HTTP input.
- Never cache plaintext indefinitely or store it in Redis/logs just to cut read rates.
- Never default to stale values after `403`, revocation, soft-delete, or security incidents.
- Track refresh/expiry timestamps and KV version if needed for auditing, without logging values.
- Decouple auth token renewal from secret refresh schedulers to avoid circular dependencies.

Apply caching only when business rules allow it and rotation has been tested. Transit encrypt/decrypt cannot simply be replaced by response caching due to input/context variance and cryptographic requirements; PKI APIs have certificate-issuance and lease semantics distinct from reading a static KV value.

## 9. Properly Measuring Login Traffic and Vault Performance

A dashboard needs at least **two metric families**: business operations to Vault and auth/session activity.

| Group | Suggested Metrics | What They Help Conclude |
|---|---|---|
| Business Vault operations | rate, error rate, p50/p95/p99 latency by engine/operation | How much load KV/Transit/PKI generates |
| Authentication | login attempts/successes/failures, duration, auth method | Whether unnecessary logins or auth failures occur |
| Token lifecycle | renewal attempts/failures, re-auth events, bucketed remaining token TTL | Whether tokens renew properly |
| HTTP transport | active/idle/pending connections, pool acquire time, timeouts | Whether the bottleneck is the pool or TLS/connect |
| Vault server | request rate, auth backend latency, storage latency, 429/5xx, saturation | Impact on the Vault cluster |
| App cache | hits/misses, stale discards, refresh duration, version-change events | Whether reads drop while preserving freshness |
| Startup | time from Pod start to Vault-ready, logins during rollout | Bursts during autoscaling/deployments |

**Important:** metric names here are **suggested application metrics**, not a claim that Spring Vault exports all of them by default. Depending on version, numbers come from custom Micrometer instrumentation, HTTP client pools, Vault telemetry/audit (appropriately authorized), or tracing. Verify each metric's source before building dashboards.

### 9.1. Measuring the Login-to-Secret-Read Ratio

Investigation formula:

```text
R_login = successful auth logins / interval
R_renew = successful token renewals / interval
R_read  = KV reads / interval

Logins per KV read = R_login / max(R_read, 1)
```

This is a **signal**, not a KPI that must always equal 0. Under low traffic, autoscaling, and short token max TTLs, a high login/read ratio can be completely normal. Interpret it alongside **active Pod count, auth method, TTL, and business request volume**.

Never use **token strings** or **user-ID-bearing secret paths** as metric labels, as they cause high cardinality and leak sensitive data.

### 9.2. Instrumenting an Adapter with Micrometer

Example measuring KV read latency with fixed-set tags:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class MeteredPaymentSecretProvider {

    private final PaymentSecretProvider delegate;
    private final MeterRegistry metrics;

    public MeteredPaymentSecretProvider(
            PaymentSecretProvider delegate, MeterRegistry metrics) {
        this.delegate = delegate;
        this.metrics = metrics;
    }

    public String readApiKey() {
        long startNanos = System.nanoTime();
        String result = "success";

        try {
            return delegate.readApiKey();
        } catch (RuntimeException ex) {
            result = "error";
            throw ex;
        } finally {
            Timer.builder("vault.secret.read.duration")
                    .tag("engine", "kv")
                    .tag("operation", "read")
                    .tag("result", result)
                    .register(metrics)
                    .record(
                        System.nanoTime() - startNanos,
                        TimeUnit.NANOSECONDS);
        }
    }
}
```

This snippet emits only a histogram/timer per registry settings, never exposing API keys or tokens. To classify errors by status code, use a **fixed set of error categories** defined in the adapter rather than putting `ex.getMessage()` in a tag. Ensure instrumentation is not double-counted when combining an HTTP interceptor with a service wrapper.

### 9.3. Observing Token Lifecycle Without Miscounting

Do not call `auth/token/lookup-self` before **every request** solely to measure TTL: the instrumentation itself multiplies Vault calls and skews numbers. Use events/metrics provided by your session manager or auth client version, and cross-check **Vault audit logs** when investigating login/renewal behavior.

Spring Vault `LifecycleAwareSessionManager` supports publishing authentication events. Attach listeners compatible with your version's API to count login/renewal errors and raise alerts; keep listeners fast, never log tokens, and never run blocking work on renewal threads.

## 10. Risks of Recklessly Reducing Logins

| Tempting Shortcut | Problem | Safe Design |
|---|---|---|
| One static Vault token for the whole cluster | Loses isolation, overly broad revocation/permission blast radius | Per-instance/service workload identity with TTL |
| Unlimited token TTL to skip logins | Hard to revoke, extends exposure window if stolen | Reasonable TTL, auto renew/re-auth |
| Caching secrets with no refresh | Rotations never take effect | Tested TTL/invalidation |
| Every adapter has its own `VaultTemplate` | Multiple sessions/logins and pools | Shared bean per identity scope |
| Catching `403` and re-logging in a loop | Wrong token/policy isn't fixed, causes auth storm | Classify 403/401, inspect audit/policy |
| Disabling TLS certificate verification | Exposes tokens/secrets to MITM | Proper truststore/hostname verification |
| Only tuning pool size without measuring requests | Cuts handshakes but not Vault operations | Measure login rate, read rate, and p95 |
| Sharing tokens between workloads with different policies | Violates least privilege | Intentionally separate sessions/identities |
| Never closing schedulers/HTTP clients | Thread/connection leaks and broken shutdowns | Spring-managed lifecycle |
| Logging `VaultResponse`/tokens for debugging | Exposes credentials | Redaction and safe correlation IDs |

With single-use or limited-use AppRole SecretIDs, do not expect unlimited re-logins after a token hits max TTL unless a mechanism issues fresh SecretIDs. With Kubernetes auth, watch projected service account token rotation and audience/bound service account settings. Before optimizing login rates, confirm **re-authentication still works under realistic conditions**.

## 11. Error Handling and Load Control When Vault Is Slow

Even a shared `SessionManager` still faces network timeouts, revoked tokens, permission denied, or Vault unavailability. An appropriate resilience plan:

- **401/403:** verify credential source, policy, auth method, and token session. Never loop logins indefinitely; distinguish read-policy 403s from auth/renew 403s.
- **429/503/timeouts:** bounded retries with backoff/jitter; combine with circuit breakers or concurrency limits to avoid piling on load.
- **Missing secret/invalid schema:** fail closed and trigger operational alerts; token reuse does not fix missing data.
- **Token near expiry:** rely on session manager renewal/re-login; do not force every request to invoke renew directly.
- **Exhausted connection pool:** bound concurrency, set pool acquisition timeouts, measure pending/active; never grow pools unboundedly.
- **Vault HA failover:** use operator-approved endpoint/routing config, retry safe reads, and handle write side effects carefully.

Never retry operations with side effects—such as minting tokens, issuing PKI certificates, or rotating secrets—**unconditionally** after a timeout, since the server may have processed the request even though the client missed the response. For KV reads, retries are generally safer, provided overall deadlines and error classification remain bounded.

### 11.1. Readiness Must Not Cause an Auth Storm

If a Pod checks health by calling Vault every 1 second and the health check creates a new client/login each time, 100 Pods will generate auth traffic just to "check health". Instead:

1. Initialize the client/session during application startup.
2. Verify Vault auth and **required** secrets in readiness flows on a rate-limited cadence.
3. Cache the **check outcome**, never exposing credentials on health endpoints.
4. Distinguish `STARTING`, `READY`, `DEGRADED`, and `NOT_READY` per policy.
5. Never grant root privileges to health checks just to avoid 403s.

## 12. Evidence-Based Testing: Client Reuse, Renewal, and Load

Evaluating optimization requires checking **both actual auth call counts and behavior after tokens change**. Mocks only show how services invoke objects; to measure real Vault logins/renewals, use a test Vault instance with controlled auth methods and policies.

### 12.1. Testing Spring Bean Reuse with a Test

A simple test can verify two services share the same `VaultOperations` bean:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;

@SpringBootTest
class SharedVaultOperationsIT {

    @Autowired VaultOperations vaultFromContext;
    @Autowired PaymentSecretProvider paymentProvider;

    @Test
    void sharesOneConfiguredVaultBean() {
        assertNotNull(vaultFromContext);
        assertNotNull(paymentProvider);
        // You can inspect bean scope/identity in bean wiring tests.
        // This test does NOT yet prove server login happened only once.
    }
}
```

To verify multiple providers receive the exact same instance, test constructor injection wiring or use a test-layer spy, rather than exposing `VaultTemplate` via a public production getter just for tests.

### 12.2. Unit Test Counting Auth Invocations in SessionManager

Test with `SimpleSessionManager` and a mocked `ClientAuthentication` to prove session reuse **within the manager lifecycle**:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.support.VaultToken;

class SessionReuseTest {

    @Test
    void shouldReuseSameLoginToken() {
        ClientAuthentication auth = mock(ClientAuthentication.class);
        VaultToken token = VaultToken.of("fixture-token");
        when(auth.login()).thenReturn(token);

        SimpleSessionManager session = new SimpleSessionManager(auth);

        assertSame(token, session.getSessionToken());
        assertSame(token, session.getSessionToken());
        assertSame(token, session.getSessionToken());

        verify(auth, times(1)).login();
    }
}
```

This is a simple session API test; it does **not** prove renewal/re-login or real Vault HTTP traffic. For `LifecycleAwareSessionManager`, test against real auth TTLs/renewability and scheduler control rather than assuming "always strictly one login forever".

### 12.3. Integration Test Matrix

| ID | Setup | Trustworthy Assertion |
|---|---|---|
| C01 | 1 Pod/1 `SessionManager`, 100 KV reads | Auth login occurs only when session genuinely needs it; nowhere near 100 logins |
| C02 | 2 providers sharing one `VaultOperations` | Session token count does not multiply per provider |
| C03 | Short-TTL renewable token on test Vault | Renewal happens before expiry; business reads continue |
| C04 | Non-renewable token / terminal TTL | Re-auth succeeds while source credentials remain valid |
| C05 | Exhausted AppRole SecretID `num_uses` | Re-auth fails cleanly; no infinite retry loop |
| C06 | Pod restart / scale 10 → 100 | Login burst measured; rollout does not overwhelm auth backend |
| C07 | Small connection pool under high load | Pending wait/latency rises; zero connection leaks |
| C08 | Transient Vault 503 | Bounded retries with deadline; reads recover once server is healthy |
| C09 | Vault 403 due to policy | No login/renewal retry storm |
| C10 | KV v2 rotated secret with app cache enabled | Cache refreshes per defined TTL/invalidation |
| C11 | Dynamic credential lease renewal | Session token renewal does not automatically fix connection pools holding old credentials |
| C12 | Logs/metrics/traces | Contain no Vault tokens, SecretIDs, API keys, raw payloads, or PII |
| C13 | Multi-tenant/multi-namespace | Clients/sessions scoped to proper identities; no token cross-use |
| C14 | 100 concurrent threads fetching session token | No independent login per thread once a valid session exists |

### 12.4. Observing Real Logins on the Server

In a test Vault, an operator with audit access can inspect request counts by endpoint:

```text
auth/kubernetes/login
auth/approle/login
auth/token/renew-self
auth/token/lookup-self
secret/data/apps/orders-api/payment-gateway
```

These paths are examples; Kubernetes auth mounts can have custom names. **Never assume every `lookup-self` is a login.** Session managers may call `lookup-self` to fetch TTLs, and `renew-self` does not create a new client login. When evaluating "login reduction", classify each HTTP operation accurately instead of lumping renewals into login counts.

## 13. Designing and Running a Reproducible Performance Experiment

A measurement scenario should compare two application configurations against a **dedicated test Vault**, with identical data and policies. Never use a root token or real secrets.

| Parameter | Flawed Baseline | Proposed Design |
|---|---|---|
| `VaultTemplate` | Created per request | Singleton bean per identity |
| `SessionManager` | Recreated per request | Shared lifecycle-aware manager |
| HTTP client | Opens new connections/transports continuously | Bounded connection pool |
| Secret cache | Unchanged | Held constant to isolate client/auth effect |
| Traffic | 10/50/100 concurrent clients | Identical traffic and duration |
| Measurements | p50/p95/p99, auth logins, KV reads, errors | Identical metrics and conditions |

Procedure:

1. Start the test Vault and verify the KV v2 mount, policies, and workload auth. Never use a production backend.
2. Configure a workload identity/role with realistic TTLs; record engine versions and network latency.
3. Warm up the application before recording results; track the startup login burst separately.
4. Send constant load over the same duration across concurrent clients.
5. Measure app p95/p99, CPU, memory, and connection pool wait time; cross-check Vault audit/telemetry for logins and KV reads.
6. Repeat with short token TTLs to confirm renewals/re-auth do not break the app when tokens expire.
7. Test cache rotation separately if caching is enabled; never equate "low login count" with "always fresh secrets".
8. Report 403/429/5xx errors, connection timeouts, retries, and business request success rate.

### 13.1. Illustrative Numbers, Not a Benchmark

```text
Hypothetical scenario: 10 Pods, 20 requests/s per Pod, 60 seconds
Business requests ≈ 10 × 20 × 60 = 12,000.

Login-per-request design:
  login attempts can reach ~12,000,
  plus 12,000 KV reads if reading KV once per request.

1 SessionManager per Pod design:
  may require only ~10 initial logins
  plus actual renewals/re-auths during 60 seconds,
  yet KV reads remain ~12,000 without caching.
```

This is a **theoretical model** to illustrate the difference. In reality, restarts, auth errors, renewals, concurrent requests, uninitialized sessions, and HTTP retries all occur, so audit figures must verify rather than blindly match the model.

### 13.2. Technical Acceptance Criteria

- Uses **one `VaultOperations`/`SessionManager` per defined workload scope**, never instantiated on the request path.
- Login count does **not scale linearly** with KV read count while tokens remain valid.
- Across token TTL/renewal boundaries, requests keep succeeding or fail cleanly without infinite auth retries.
- Connection pool does not leak and p99 pool wait stays within the latency budget.
- Zero plaintext tokens/secrets appear in logs, traces, metric tags, or diagnostics.
- If cached, secret changes in Vault propagate to the application within the agreed **freshness SLA**.
- Alerts fire when auth login failures, renewal failures, 429/503s, or pool saturation exceed designed thresholds.

## 14. Practice Exercises

1. A service creates `new VaultTemplate` inside a `@GetMapping`. Refactor it to use a constructor-injected `VaultOperations` bean.
2. Is `SimpleSessionManager` guaranteed to auto-renew and re-login after token TTL expiry? Compare with `LifecycleAwareSessionManager`.
3. 50 Pods × 20 business requests/s, each reading KV once. If you optimize logins down to once per Pod at startup, will Vault still see ~1,000 KV reads/s? Why?
4. After a token renewal, does an API key held by `PaymentGatewayClient` automatically update to a newly written KV v2 version?
5. Why should you never call `auth/token/lookup-self` before **every** request just to measure TTL?
6. Two services need KV read and PKI issue under different policies. Should both share a single Vault token to cut logins?
7. When a workload gets 429s and retries 10 times with no backoff, what happens when 100 Pods retry together?
8. An AppRole SecretID has `num_uses=1` and the token has a max TTL. Why can re-login fail once the token hits terminal TTL?
9. Auth logins per minute drop from 500 to 20, yet KV read p99 spikes. List three things to measure next.
10. When upgrading Spring Vault 3.x to 4.1, why should you inspect HTTP client configuration even though `VaultOperations` domain contracts stay intact?

**Hints:** (1) singleton bean in context; (2) simple reuse does not renew/revoke; lifecycle-aware renews/re-auths under conditions; (3) yes, login and read are separate operations; (4) no; (5) instrumentation itself inflates Vault requests; (6) separate identities per least privilege when policies differ; (7) thundering herd/rate limiting; (8) no valid SecretID remains to re-login; (9) read request rate, Vault storage/latency, pool wait, network timeouts; (10) 4.1 adopts `VaultClient`/`RestClient` and deprecates several `RestTemplate` builders.

## 15. Official References

- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `VaultTemplate` bean management, instance reuse, and `SessionManager`.
- [Spring Vault — Authentication Methods / Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): authentication, `VaultToken`/`LoginToken`, renewal, and re-login.
- [Spring Vault — SimpleSessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SimpleSessionManager.html): synchronized login and token reuse without auto-renew.
- [Spring Vault — LifecycleAwareSessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): thread-safety, token renewal, authentication events, shutdown.
- [Spring Vault — AbstractVaultConfiguration API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html): configuring `VaultTemplate`, `SessionManager`, and HTTP transport.
- [Spring Vault — VaultClient API (4.1)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html): new `RestClient`-based HTTP client layer.
- [Spring blog — Evolving Spring Vault: Introducing VaultClient](https://spring.io/blog/2025/12/26/evolving-spring-vault/): rationale for client architecture changes in Spring Vault 4.1.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): service/batch tokens, TTL, renewal, periodic tokens, and max TTL.
- [HashiCorp Vault — Monitoring and Telemetry](https://developer.hashicorp.com/vault/docs/internals/telemetry): observing requests/auth/storage and using server-side metrics.
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): distinguishing secret leases, token TTLs, and renewal/revocation.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timers for latency and tag cardinality.

> **Remember:** optimizing Spring Vault starts with **reusing `VaultTemplate`/`VaultOperations` and HTTP transport**, using **`SessionManager` to manage tokens** instead of logging in per request, and then measuring **login/renewal, KV read rate, and latency** separately. Caching secret data introduces additional risks around freshness, rotation, and access control—it requires its own security contract and dedicated testing.
