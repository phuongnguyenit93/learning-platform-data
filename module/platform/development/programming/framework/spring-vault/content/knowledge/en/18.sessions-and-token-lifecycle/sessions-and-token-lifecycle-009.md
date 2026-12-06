# Synchronizing Multiple Requests That Need a New Token in Spring Vault

## 1. The problem when many requests arrive simultaneously

A Java application using **Spring Vault** typically processes multiple HTTP requests on different threads. Each request may call `VaultTemplate` to read KV secrets, perform Transit encryption, or request PKI certificates. All of these operations need a valid **Vault token** so Vault can evaluate ACL policies.

What happens right after startup when the application has no Vault token yet, yet **20 concurrent requests** all need to read a secret? Or when a token has expired and the next 20 requests simultaneously discover they need a new token?

If each request calls the auth endpoint on its own, the application can trigger 20 simultaneous AppRole, Kubernetes, or cloud auth logins. Consequences include higher latency, auth backend overload, spawning excessive tokens/leases, and creating a **login storm**. Multiple threads waiting on shared state can also trigger hard-to-reproduce bugs if token caching code is not thread-safe.

In the **Sessions and Token Lifecycle** chapter of the **SPRING_VAULT** module, the core mechanism addressing this is **`SessionManager`**. This lesson helps you:

1. Understand how threads sharing one `SessionManager` obtain and reuse tokens.
2. Distinguish synchronizing **login** from executing independent **Vault requests**.
3. Understand the roles of `SimpleSessionManager` and `LifecycleAwareSessionManager` when a token is absent, renewing, expired, or revoked.
4. Understand the guarantee boundary: **one session manager within one JVM**, not automatically spanning multiple beans, pods, or processes.
5. Write concurrency tests and monitor login/renewal with observable signals without leaking credentials.

**Running scenario:** `orders-service` is a Java workload with `read` permission on `secret/data/orders`, `update` permission on `transit/encrypt/orders`, and permission to request certificates from an authorized PKI role. Business requests vary, yet they share **the workload's identity and Vault token** when configured with a shared session manager.

## 2. Distinguishing components and operation types

| Component | Responsibility | Should it be created per HTTP request? |
| --- | --- | --- |
| `ClientAuthentication` | Obtains a Vault token via AppRole/Kubernetes/AWS/Azure/certificate auth, or returns a static token | No; usually configured per workload |
| `SessionManager` | Supplies tokens to Vault calls, reuses and coordinates token acquisition; manages renewal depending on implementation | **No**; shared per identity scope |
| `VaultTemplate` / `VaultOperations` | Uses the supplied token to call KV/Transit/PKI; Vault checks ACLs on every call | No; typically an application-scoped bean |
| Vault auth method | Authenticates credentials and issues a new Vault token | Called only when login is needed, not on every secret read |
| Vault KV / Transit / PKI API | Executes business operations under the current Vault token | Each business request may execute its own call |

The following three operations are fundamentally different:

- **Login:** submits initial credentials to `auth/<method>/login` and receives a **new Vault token** with TTL, policies, and renewability per auth method/role. For example, `POST /v1/auth/approle/login`.
- **Renew:** sends a request such as `auth/token/renew-self` to **extend the current token** if Vault permits. Successful renewal does not imply the token ID changes.
- **Business request:** sends the Vault token in `X-Vault-Token` to read `secret/data/orders` or call Transit/PKI. This is not a login operation.

Calling `getSessionToken()` does not necessarily trigger an HTTP login: if the session already holds a valid token, the session manager can return the current token. In particular, `TokenAuthentication` simply provides a **pre-created token**; even if Java invokes its `login()` method, it does not mint a new token via an AppRole/Kubernetes endpoint.

## 3. The "thundering herd" problem when the session has no token yet

Suppose 4 threads inside the same process hit business code almost simultaneously:

```text
t = 00 ms   Thread A → VaultTemplate.read(...)
t = 01 ms   Thread B → VaultTemplate.read(...)
t = 02 ms   Thread C → VaultTemplate.read(...)
t = 03 ms   Thread D → VaultTemplate.read(...)
             All four need a Vault token
```

**Buggy implementation:** each request checks `cachedToken == null`, and all of them send login calls because no thread has stored a token yet. With 20 requests, 20 new tokens might be minted. If the code uses an unsynchronized mutable field without proper visibility, threads may even observe stale or partially initialized state.

**What Spring Vault provides:** requests share **the same `SessionManager`**. When no token has been acquired yet, the session manager synchronizes session acquisition so competing threads do not each initialize separate sessions independently. Once one acquisition succeeds, waiting threads receive the token from the newly established session state and proceed with their **own independent KV/Transit/PKI requests**.

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant SM as Shared SessionManager
    participant Auth as Vault auth backend
    participant API as Vault KV/Transit/PKI

    par Nearly simultaneous calls
        A->>SM: getSessionToken()
    and
        B->>SM: getSessionToken()
    and
        C->>SM: getSessionToken()
    end
    Note over SM: No token yet; coordinates concurrent access
    SM->>Auth: One successful login
    Auth-->>SM: Vault token T1 + TTL + policies
    SM-->>A: T1
    SM-->>B: T1
    SM-->>C: T1
    par Independent business requests
        A->>API: KV read, token T1
    and
        B->>API: Transit encrypt, token T1
    and
        C->>API: PKI issue, token T1
    end
    API-->>A: Result per ACL
    API-->>B: Result per ACL
    API-->>C: Result per ACL
```

The diagram illustrates **one successful login within a single session manager** when three threads race for the initial session. It does not promise every scenario makes strictly one HTTP call: an auth method might need extra preparation, token validation, or lookup requests; if login fails, subsequent attempts can retry and trigger additional logins.

**Important:** the session manager synchronizes **acquiring/establishing the token**, not serializing all KV, Transit, and PKI operations. Vault data requests run concurrently after receiving the token; therefore, sharing a single Vault token does not make the application single-threaded.

## 4. `SimpleSessionManager`: synchronizing initial token acquisition

`SimpleSessionManager` is the basic `SessionManager` implementation. Per Spring Vault's Javadoc, it uses **synchronized login** to obtain a Vault token and reuses that token for the lifetime of the session manager.

### 4.1. Typical behavior

| State | `SimpleSessionManager.getSessionToken()` |
| --- | --- |
| No token yet | Calls `ClientAuthentication.login()` and caches the token |
| Many threads need a token initially | Synchronizes the login call; once successful, reuses the cached token |
| Token already cached | Returns the cached token without logging in again each time |
| Token nearing TTL expiry | **Does not proactively renew** |
| Token expired / revoked externally | **No lifecycle refresh or re-login mechanism**; may keep returning the old token |
| Shutdown | No renew/revoke lifecycle like `LifecycleAwareSessionManager` |

Synchronization is helpful yet **insufficient** for a long-running workload with short-lived tokens. If the token has been revoked, sharing that same token across threads simply causes many requests to be rejected by Vault together. Good synchronization cannot rescue an invalidated token.

### 4.2. Java example: one login batch when 24 threads start together

The JUnit 5 test below **needs no real Vault**. It creates a fake `ClientAuthentication` with a counter; the short sleep inside fake login simply widens the window for thread contention. This tests concurrency behavior, not production authentication.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.support.VaultToken;

class SessionManagerConcurrencyTest {

    @Test
    void oneLoginIsSharedByConcurrentRequests() throws Exception {
        AtomicInteger loginCalls = new AtomicInteger();

        ClientAuthentication authentication = () -> {
            loginCalls.incrementAndGet();
            try {
                Thread.sleep(80); // only slows down fake auth in test
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            return VaultToken.of("synthetic-token-for-test-only");
        };

        SimpleSessionManager sessionManager =
                new SimpleSessionManager(authentication);

        int requests = 24;
        ExecutorService executor = Executors.newFixedThreadPool(requests);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<VaultToken>> results = new ArrayList<>();

        try {
            for (int i = 0; i < requests; i++) {
                results.add(executor.submit(() -> {
                    start.await();
                    return sessionManager.getSessionToken();
                }));
            }

            start.countDown();

            for (Future<VaultToken> result : results) {
                assertNotNull(result.get(5, TimeUnit.SECONDS));
            }
            assertEquals(1, loginCalls.get());
        } finally {
            executor.shutdownNow();
        }
    }
}
```

**What this test proves:** with a shared `SimpleSessionManager` and a `ClientAuthentication` that succeeds, 24 concurrent `getSessionToken()` calls invoke fake `login()` only once.

**What this test does not prove:** that a real Vault token has proper policies, renewal capability, 403 handling, behavior across 24 pods, or impact of network errors. This test verifies synchronization **within a single session manager instance**.

## 5. `LifecycleAwareSessionManager`: synchronizing login and managing lifecycle

`LifecycleAwareSessionManager` also synchronizes concurrent threads requesting a session while adding **token lifetime tracking, asynchronous renewal, and acquiring a new token when needed**. It is used by default when configuring Spring Vault via `AbstractVaultConfiguration`.

Per Spring Vault's Javadoc, this implementation:

- Synchronizes threads when acquiring a token from `ClientAuthentication`.
- Schedules **asynchronous renewal** for tokens carrying lease duration/renewability metadata. Current Javadoc describes a default refresh lead time of roughly **5 seconds before expiration**; this is a version-specific implementation detail, not an SLA guaranteeing every token always renews on time.
- If renewal hits a client-side error indicating the token is no longer valid/renewable, it can **discard the old token state** so the next token lookup triggers a fresh login.
- Publishes authentication events via `AuthenticationListener` and `AuthenticationErrorListener`, making logins, renewals, and session-level errors observable.
- At lifecycle shutdown, it can revoke a **service `LoginToken`** issued by login-based authentication, depending on token type and implementation contract.

### 5.1. Behavior near expiration

Suppose Vault issues token `T1` at 10:00 with a 30-minute TTL. At 10:29:55, the session manager attempts renewal before the token expires.

**Case A — Renewal succeeds:** Vault returns a new TTL; token `T1` stays in use. Concurrent requests keep obtaining the managed token without re-logging in.

**Case B — Renewal disallowed or fails:** the session manager can clear `T1`'s state. When a request needs a fresh session, it logs in to acquire `T2`, and remaining requests sharing the manager use `T2` once login succeeds.

**Case C — Token revoked abruptly:** Vault can reject a request already holding `T1` even though Java considered the token usable moments earlier. No cache guarantees a token cannot be revoked **after** being returned. Diagnose auth/token errors and apply controlled retries.

```mermaid
stateDiagram-v2
    [*] --> NoToken: Initialize session manager
    NoToken --> LoggingIn: Request needs session
    LoggingIn --> UsableToken: Login succeeds
    LoggingIn --> NoToken: Login fails
    UsableToken --> UsableToken: Multiple requests reuse token
    UsableToken --> Renewing: Renewal schedule reached
    Renewing --> UsableToken: Renew succeeds
    Renewing --> NoToken: Token no longer usable
    NoToken --> LoggingIn: Next request
    UsableToken --> Shutdown: Workload stops
    Shutdown --> [*]
```

This diagram is a **conceptual model**, not a description of bytecode or the complete internal Spring Vault state machine. Verify exact renewal schedules, events, and states against your library version.

### 5.2. Distinguishing `VaultToken` from `LoginToken`

- `LoginToken` carries TTL/renewability metadata from a **login-based** method such as AppRole/Kubernetes. It enables the session manager to schedule renewal and can be revoked when the bean is disposed if it is an eligible token type.
- A plain `VaultToken`, such as from `TokenAuthentication`, does not carry lease metadata on its own. `LifecycleAwareSessionManager` can call `auth/token/lookup-self` to inspect TTL and renewability and renew if appropriate. Static `VaultToken` instances **are not automatically revoked by the session manager on shutdown**.
- Never assume `TokenAuthentication.login()` generates a new token value: it returns the token value you configured. If that token is revoked and the configuration source is unchanged, calling `login()` again still returns **the same old token**.

### 5.3. Limits of synchronization guarantees

| Scenario | What you can expect | What you should not expect |
| --- | --- | --- |
| 30 threads share a manager, first login succeeds | Login is coordinated within that single instance | All 30 KV requests forced to run sequentially |
| 30 threads share a manager, login fails | Error is returned/reported; subsequent calls may retry | Strictly one single HTTP login **across every failure scenario** |
| Token renewal succeeds | Retains the active token with a new TTL | Always receiving a new token ID |
| Token revoked between checks | Next check can detect it and arrange re-login | Zero `403` errors or stale-token requests ever occurring |
| 10 session managers in one JVM | Each manager maintains its own state | Automatically merging 10 managers into one session |
| 10 Kubernetes pods | Each process manages its own token | One Java lock coordinating all 10 pods |

Synchronization solves **contention at the token provider**. You still need reasonable TTLs, protection of initial credentials, request limits, monitoring, and accurate policies.

## 6. Configuring Spring Vault so requests truly share a session

### 6.1. Shared managed `VaultTemplate` bean

With Spring Vault core, extending `AbstractVaultConfiguration` creates Spring-managed Vault components with a lifecycle-aware session manager by default.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.example.internal:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing VAULT_TOKEN");
        }
        return new TokenAuthentication(token);
    }
}
```

**Example limitation:** `TokenAuthentication` only reads a static token to illustrate configuration scope. It does not send AppRole/Kubernetes HTTP logins. In production, long-running workloads should consider identity-based auth (Kubernetes/AppRole/cloud auth fitting the platform) with proper token lifecycles. If using a static token, enforce rotation and revocation policies at the source alongside safe session updates.

When configuring login-based auth, the session manager's role stays the same: acquire a token from `ClientAuthentication` once when a session is needed, share it, and manage renewal/re-login based on lifetime.

### 6.2. Multiple services calling the same `VaultOperations`

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretService {

    private final VaultOperations vault;

    public OrdersSecretService(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse readOrders() {
        // KV v2: mount = "secret", logical key = "orders".
        VaultResponse response = vault.read("secret/data/orders");
        if (response == null) {
            throw new IllegalStateException("Orders secret not found");
        }
        return response;
    }
}
```

Controller A, background job B, and event consumer C can all inject `OrdersSecretService` or a shared `VaultOperations` bean. Spring Vault supplies the token from the client's associated session manager. They never need to call `ClientAuthentication.login()` manually before each operation.

**Never** call `new SimpleSessionManager(...)` inside every `readOrders()` invocation, create a new `VaultTemplate` per request in a filter/interceptor, or store tokens in static variables yourself. Those patterns break sharing, duplicate logins, and complicate lifecycle management.

### 6.3. Scope must align with identity

A single shared session manager makes sense when a workload's requests **share the same identity, Vault namespace, and policy scope**.

If an application has end users/tenants with genuinely distinct identities or Vault policies, sharing one broad-privileged token recklessly can cause privilege escalation. Instead, design independent sessions per principal/tenant with separate revocation capability. **The right number of session managers depends on your identity model**, not merely the number of endpoints.

## 7. Illustrative timeline: 100 requests and one token acquisition

Imagine `orders-service` has a 100-thread pool, and all threads start reading KV right after deployment:

| Illustrative time | Event | Outcome with a single `SessionManager` |
| --- | --- | --- |
| 09:00:00.000 | Worker A enters `getSessionToken()`; no token yet | Begins session acquisition/login |
| 09:00:00.002 | B–Z also enter `getSessionToken()` | Wait/coordinate on session state |
| 09:00:00.080 | Login succeeds, receives token `T1` | Stores token for the session |
| 09:00:00.081 | Remaining threads obtain session token | Use token `T1` |
| 09:00:00.082+ | Dozens of KV/Transit/PKI requests execute | Vault executes and enforces policy per request |
| 09:25 | Token still valid, hits hypothetical renewal schedule | Renews `T1` if renewable and allowed by Vault |
| 09:31 | Subsequent requests arrive | Use the current managed token |

Timestamps are **hypothetical for explanation only**; Spring Vault does not promise 80 ms logins, does not guarantee 100% of requests use `T1` across rotations/revocations, and Vault may rate-limit requests independently of sessions.

From a performance standpoint, login synchronization makes **the first request on a cold session pay the login cost**, while subsequent requests in that session avoid repeated logins. If the auth backend is slow, threads waiting on the initial token can pile up; still configure timeouts, capacity bounds, and clear error reporting. Never grow thread pools unboundedly to "solve" login latency.

## 8. Why single-process synchronization is not enough for an entire cluster

An application might run 8 pods after a Kubernetes rolling deployment. Each pod is a separate Java process with its own `SessionManager`, memory, and locks. When 8 pods start simultaneously:

```mermaid
flowchart LR
    A[Pod A: SessionManager A] --> VA[Vault auth method]
    B[Pod B: SessionManager B] --> VA
    C[Pod C: SessionManager C] --> VA
    D[Pod D: SessionManager D] --> VA
    VA --> V[Vault tokens per workload instance]
```

Seeing **8 logins** cluster-wide is normal, even though dozens of threads inside each pod synchronize down to one session acquisition. No JVM lock automatically coordinates across all processes.

Ways to reduce auth backend load at large scale:

- Stagger pod startup using rollout strategies, startup probes, readiness gates, and concurrency limits; avoid launching thousands of new processes simultaneously.
- Configure appropriate Vault auth roles/policies and TTLs. Tune renewal to minimize re-logins while respecting max TTL and identity characteristics.
- Use jittered backoff for network errors, overload, or transient unavailability. Avoid infinite retries, especially on `400`/`403` config/permission errors.
- Analyze auth request rates per **pod** and per **Vault auth mount**, not just total `VaultTemplate.read(...)` throughput.
- When HA is needed, monitor the Vault backend, storage, quotas, and auth provider dependencies (Kubernetes TokenReview / cloud identity endpoints).

**Do not solve this by distributing one shared raw Vault token across all pods via a shared file, log, or distributed cache.** That destroys identity isolation, audit traceability, and per-workload revocation. If an architecture intentionally requires a shared token, evaluate trust boundaries, lifecycles, and access control explicitly rather than making it the default.

## 9. What happens when login fails?

### 9.1. Multiple threads observe the same failure

Suppose the first AppRole login returns `403` due to an invalid `role_id` or `secret_id`. Threads waiting on the session manager may all observe the failure or trigger subsequent attempts depending on timing and state; **there is no global guarantee of only one HTTP login attempt across failure scenarios**.

Never wrap every HTTP request in an infinite retry loop:

```text
N requests arrive → no token
      ↓
Auth 403 / Vault unavailable
      ↓
N requests immediately self-retry × K times
      ↓
Amplifies load, hides root cause, and prolongs outage
```

The right approach is classifying errors by type, bounding retries, and failing fast on configuration errors. A request needing a new token does not mean the auth provider can always issue one.

### 9.2. Classifying errors for appropriate action

| Symptom | Analyze first | Action |
| --- | --- | --- |
| Login HTTP 400 | Bad payload, role, mount, or credential format | Fix configuration/role; never retry blindly |
| Login HTTP 403 | Credential/identity rejected or wrong auth role policy | Check auth mount, policies, identity, audit logs |
| Login 429 / backend throttling | Rate limits or insufficient capacity | Backoff + jitter + concurrency cap; review capacity |
| Vault 5xx, TCP timeout, DNS/TLS error | Vault/network/provider unavailable | Bounded retry if appropriate; measure timeouts separately |
| Login succeeds, KV returns 403 | Token may be valid, yet ACL lacks `read` or wrong mount/path | Check Vault policy; re-logging in with the same role adds no permissions |
| Token revoked right after handed to thread | Race between issuance and API request | Accept errors can happen; observe and handle with controlled retry if safe |
| Repeated renewal failures | TTL/max TTL, renewable, provider, policy, network | Measure renew/re-login attempts; verify whether initial credentials remain valid |
| Errors only under multithreading | Manager/HTTP client created per request or custom token cache | Check bean scope, session manager identity, and run concurrency tests |

Be cautious when retrying **Transit encrypt** or **PKI issuance**: retries can generate new ciphertexts or mint extra certificates; never auto-repeat side-effecting operations without an idempotency contract and impact controls.

### 9.3. Timeouts and backpressure

A 10-second login stall can pile up many threads waiting for a token, causing HTTP-layer timeouts and rapid queue growth. Therefore:

1. Configure sensible connect/read timeouts on both the Vault client and auth provider calls.
2. Bound concurrent work demanding a token on cold start; favor explicit readiness checks.
3. Use bounded retries with jittered backoff for transient errors.
4. Return appropriate error statuses upstream; never let requests hang indefinitely.
5. Track `getSessionToken()` cold-session latency **separately** from KV/Transit/PKI execution latency.

**Never log credentials:** tokens, role secret IDs, JWTs, private keys, and secret data must never appear in expanded stack traces, header dumps, trace spans, or metric labels.

## 10. Is "manual locking" in the business layer necessary?

A common pattern people reach for is:

```java
synchronized (lock) {
    return vaultOperations.read("secret/data/orders");
}
```

In a workload using a session manager properly, this usually **does not reduce logins** because Spring Vault already coordinates token acquisition. On the contrary, it forces **every KV request** to run sequentially, creating an unnecessary bottleneck. If other logic genuinely requires locking (such as updating shared business state), design locks around **business data** consistency rather than slapping them onto token requests.

A pseudo-code snippet illustrating the **single-flight idea**, not Spring Vault's source code:

```java
// PSEUDO-CODE: DO NOT copy as a production SessionManager.
// Omits TTL, renewal, revocation, error handling, and many concurrency details.
VaultToken obtainToken() {
    VaultToken current = cachedToken;
    if (current != null) {
        return current;
    }

    synchronized (lock) {
        if (cachedToken == null) {
            cachedToken = clientAuthentication.login();
        }
        return cachedToken;
    }
}
```

This sketch only illustrates two principles: **re-checking state after entering the synchronized block** and **sharing the result** across threads. A real session manager must also handle Java memory ordering, safe publication, renewal, TTLs, scheduling, errors, shutdown, and multiple token states. Use Spring Vault's built-in implementations rather than writing a custom cache from pseudo-code.

## 11. Integration testing against a real Vault

Tests that merely count `ClientAuthentication.login()` calls verify in-JVM coordination logic, but do not verify real auth methods or Vault policies. Maintain an integration test suite against a test Vault with a dedicated identity.

### 11.1. Setup

- Isolated test Vault with `AppRole` or Kubernetes auth and a role/policy scoped strictly to test operations.
- KV v2 at mount `secret`, key `orders` populated with dummy data.
- `orders-service` running a clearly scoped `VaultTemplate`/`SessionManager`, optionally with metrics and sanitized Vault audit logs enabled.
- Short token TTL that still gives enough time for the concurrency burst; never use a root token or touch production tokens.

### 11.2. Valuable test cases

| Case | Setup | Expected observation |
| --- | --- | --- |
| Cold start | 30 concurrent threads reading KV via one manager | Auth login is coordinated within the single instance; many KV requests can share the first Vault token |
| Warm session | Repeat 30 requests right after the first wave | No fresh login per request; KV read count increases |
| Two independent managers | Create two separate manager beans with the same test credentials | Each manager holds its own session; manager A's lock does not protect manager B |
| Token near TTL expiry | Use `LifecycleAwareSessionManager` with a renewable test TTL | Observe `renew-self` or re-login per Vault policy |
| Revoked token | Operator revokes **only the test token** | Some requests may fail; session handles lifecycle failure and re-logs in if auth remains valid |
| Auth backend unavailable | Simulate network/HTTP outage in test environment | No infinite retries, bounded timeouts, errors reported clearly |
| Missing ACL permission | Change test policy to deny `read` | Login may succeed while KV returns `403`; permissions are not elevated automatically |
| Multi-instance | Start 3 test JVMs/pods | Up to three independent logins may occur; confirm no expectation of cluster-wide locking |

**How to read audit logs:** distinguish `auth/approle/login`, `auth/token/lookup-self`, and `auth/token/renew-self` from `secret/data/orders`. Never take total Vault request count as total login count; token lookup/renew are separate session-management endpoints.

### 11.3. Measurements to capture

Record total requests, manager count, started/succeeded logins, renewals, `403/429/5xx` counts, and p50/p95/p99 latencies for **initial token acquisition** as well as business APIs. When grouping by token in tests, use only **the token accessor or a security-compliant masked identifier**, never writing raw Vault tokens to logs.

Measure via `AuthenticationListener` / `AuthenticationErrorListener` if supported by your project's Spring Vault version, or use safe HTTP-layer telemetry and Vault audit logs. Events may fire from **request threads** or **background renewal threads**, so listener consumers must be thread-safe and avoid heavy blocking work.

## 12. Special notes for Spring Cloud Vault and reactive clients

If using **Spring Cloud Vault** to load ConfigData, the session token may be acquired during the **configuration bootstrap step** before application endpoints accept traffic. In that case you will not see the first business request trigger login, yet concurrent token coordination still matters inside the session layer. You can rely on Spring Cloud Vault's session lifecycle; verify `spring.cloud.vault.session.lifecycle.enabled` for your project version. Never create independent session managers in every place merely because there are multiple property sources.

If using **reactive APIs**, Spring Vault provides `ReactiveLifecycleAwareSessionManager` to manage reactive sessions. Never copy `synchronized`/`Thread.sleep` onto the Netty event loop or block a `Mono` unnecessarily. Use reactive session manager components designed for concurrency and cancellation; specific guarantees of imperative managers should not be extrapolated directly to custom reactive pipelines. For publishers creating a fresh `ClientAuthentication`/client upon subscription, evaluate scope and result sharing carefully.

## 13. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Creating `VaultTemplate` and `SessionManager` inside every request handler | Every request can spin up its own session/login | Inject shared beans scoped per workload |
| Using `SimpleSessionManager` for short-lived tokens assuming TTL is handled | Stale tokens, requests fail with 403 after expiry | Use an appropriate lifecycle manager; track renew/re-login |
| Assuming successful renewal returns a new token | Miscounts tokens/logins and misunderstands TTL | Distinguish renewing **T1** from logging in for **T2** |
| Sharing one raw Vault token across all pods via cluster-wide cache | Exposure risk, difficult revocation and tracing | Manage identity and tokens per instance |
| Wrapping all `VaultTemplate.read` calls in `synchronized` | Turns Vault I/O into a serial bottleneck | Let session manager coordinate tokens; lock only business data needing locks |
| Retrying 403 infinitely | Triggers login storms; policy errors never heal | Diagnose auth/ACL and retry conditionally |
| Logging tokens to prove reuse | Leaks credentials to anyone reading logs | Count logins/renewals and use safe metadata |
| Writing a custom token cache ignoring revocation/TTL | Race conditions, stale tokens, no renewal lifecycle | Use Spring Vault's built-in session manager implementations |

## 14. Pre-production checklist

- [ ] Each identity/workload scope has a well-scoped `SessionManager` and `VaultTemplate`, never instantiated per HTTP request.
- [ ] Know whether the auth method issues a `LoginToken` or static token, and how a new token is obtained once the old one becomes invalid.
- [ ] Choose a lifecycle manager supporting renew/re-login for long-running workloads, understanding TTL, renewability, and max TTL bounds.
- [ ] Distinguish login, renewal, lookup-self, and KV/Transit/PKI requests in audit logs and metrics.
- [ ] Enforce timeouts, bounded retries, jittered backoff for transient failures, and alerts on sustained login/renew errors.
- [ ] Do not confuse a JVM lock with multi-pod token coordination, and never share raw tokens across trust boundaries.
- [ ] Tested cold-session concurrency, warm reuse, renewal/revocation, and a network/auth failure scenario.
- [ ] Vault policies grant least privilege per mount/path; tested the case where login succeeds yet business calls receive `permission denied`.
- [ ] Never log Vault tokens, JWTs, SecretIDs, or KV secrets; restrict access to audit logs and metrics appropriately.

## 15. Self-check questions

1. Why shouldn't 100 calls to `VaultTemplate.read(...)` trigger 100 HTTP logins?
2. How does the role of `ClientAuthentication` differ from `SessionManager`?
3. What does `SimpleSessionManager` synchronize, and what is missing when a token is revoked?
4. When `LifecycleAwareSessionManager` successfully renews a token, must the token ID change?
5. Why might one pod with 50 threads need only one initial token acquisition, while 5 pods can still produce 5 logins?
6. When the initial login fails, why shouldn't you claim Spring Vault guarantees strictly one system-wide HTTP login?
7. If login succeeds yet all KV reads return `403`, should you inspect the session manager or the Vault ACL policy first?
8. Why shouldn't you put `synchronized` around all Transit/PKI operations just to limit logins?
9. How can you test concurrency without logging raw tokens or using a production Vault?
10. When must retrying business requests be especially cautious about idempotency, particularly with Transit and PKI?

## 16. Takeaways and references

- **`SessionManager` coordinates Vault token acquisition for Spring Vault calls.** A single shared manager lets threads share a session, avoiding multiplying logins solely because requests arrive concurrently.
- **`SimpleSessionManager` synchronizes the initial login but does not manage refreshes.** For long-running workloads, `LifecycleAwareSessionManager` adds renewal and fresh session acquisition when needed.
- Token renewal, re-login, and business requests are distinct actions. There is no guarantee a token stays valid after a thread receives it, since Vault can revoke tokens at any moment.
- Synchronization guarantees are scoped to **a single session manager within one process**. Separate managers, pods, or VMs can still acquire distinct tokens.
- Keep identity configuration, TTLs, Vault policies, timeouts, and telemetry accurate to handle concurrency bursts safely.

Additional version-specific references:

- [Spring Vault — Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — SessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SessionManager.html)
- [Spring Vault API — SimpleSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SimpleSessionManager.html)
- [Spring Vault API — LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [Spring Vault API — ReactiveLifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html)
- [HashiCorp Vault — Tokens and token types](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
