# AuthenticationListener and AuthenticationErrorListener in Spring Vault

## 1. Purpose and context

In the **Sessions and Token Lifecycle** chapter of the **SPRING_VAULT** module, Java applications use `VaultTemplate` to read KV secrets, call Transit encryption, PKI, or other HashiCorp Vault secrets engines. To execute requests, the application needs a valid **Vault client token**. With workload authentication methods such as Kubernetes, AppRole, or AWS, a token is issued after `ClientAuthentication` logs in and is then supplied to `VaultTemplate` by `SessionManager`.

Tokens can expire, be renewed, be revoked, or require re-issuance. When multiple Pods are running, you must distinguish a normal renewal from a login outage affecting multiple replicas. Spring Vault provides two interfaces to listen to the **authentication lifecycle**:

- `AuthenticationListener`: receives normal events related to login and tokens, such as a successful login, upcoming/completed renewal, upcoming/completed revocation, or removal of an expired session token.
- `AuthenticationErrorListener`: receives error events occurring during token login, renewal, or revocation.

These two listeners help **observe and coordinate lifecycle-management components**; they are not a mechanism to automatically fix access permissions or replace `LifecycleAwareSessionManager`.

After this lesson, you will be able to distinguish the two callbacks, register listeners in the right place, understand the event types, record metrics without leaking tokens, handle error scenarios, and build integration tests.

## 2. Where do they sit in Spring Vault's architecture?

Typical synchronous authentication flow:

1. `VaultTemplate` prepares to call KV/Transit/PKI and requests `SessionManager.getSessionToken()`.
2. If no valid session exists yet, `LifecycleAwareSessionManager` uses `ClientAuthentication` to log into Vault.
3. After a successful login, the manager publishes an `AfterLoginEvent`.
4. When the token has a TTL and is eligible for renewal, the manager schedules renewal; the renewal lifecycle emits corresponding events.
5. If login, renewal, or revocation encounters an error, the manager may publish a specific `AuthenticationErrorEvent`; session management logic decides whether to keep, discard, or reissue the token.
6. Listeners are invoked to record the event, increment metrics, or trigger controlled coordination with secret lease management components.

~~~mermaid
flowchart TD
    A[VaultTemplate needs Vault token] --> B[SessionManager]
    B --> C{Token usable?}
    C -- Yes --> D[Request to KV / Transit / PKI]
    C -- No --> E[ClientAuthentication logs into Vault]
    E --> F{Login succeeded?}
    F -- Yes --> G[AfterLoginEvent]
    F -- No --> H[LoginFailedEvent]
    G --> I[AuthenticationListener]
    H --> J[AuthenticationErrorListener]
    G --> D
    B --> K[Renewal schedule / shutdown reached]
    K --> L{Renew or revoke succeeded?}
    L -- Yes --> M[Before/After ... Event]
    L -- No --> N[Renewal/RevocationFailedEvent]
    M --> I
    N --> J
~~~

**Important:** `LifecycleAwareSessionManager` is the standard event source; `SimpleSessionManager` or a custom `SessionManager` does not necessarily publish these events. If an application uses an externally managed token and does not log in or renew through the observed manager, you may not see the expected events.

## 3. API and callback signatures

These APIs belong to package `org.springframework.vault.authentication.event`:

~~~java
import org.springframework.vault.authentication.event.AuthenticationEvent;
import org.springframework.vault.authentication.event.AuthenticationErrorEvent;
import org.springframework.vault.authentication.event.AuthenticationListener;
import org.springframework.vault.authentication.event.AuthenticationErrorListener;

AuthenticationListener normalListener =
        (AuthenticationEvent event) -> {
            // Non-error lifecycle event.
        };

AuthenticationErrorListener errorListener =
        (AuthenticationErrorEvent event) -> {
            // Login, renewal, or token revocation error event.
        };
~~~

| Interface | Method | Parameter | Purpose |
|---|---|---|---|
| `AuthenticationListener` | `void onAuthenticationEvent(AuthenticationEvent event)` | An `AuthenticationEvent`, e.g., `AfterLoginEvent` | Tracks normal token/session progression. |
| `AuthenticationErrorListener` | `void onAuthenticationError(AuthenticationErrorEvent event)` | An `AuthenticationErrorEvent`, e.g., `LoginFailedEvent` | Tracks errors arising during auth token lifecycle. |

Each interface is a **functional interface**, so you can register a lambda, method reference, or full implementation class. Neither callback **returns a new token or decides whether to retry**. They simply receive events published by the session manager.

### What do the event objects contain?

`AuthenticationEvent` extends `ApplicationEvent`; its `getSource()` method returns a `VaultToken`. That is a **sensitive credential**. **Never log `event.getSource()`, `getToken()`, `toString()`, or serialize the event** into HTTP responses, logs, or metrics.

`AuthenticationErrorEvent` is also an `ApplicationEvent` and exposes `getException()` to retrieve the error cause. Its `getSource()` returns `Object` and **can also contain a token**. HTTP error messages may include sensitive operational data; classify exceptions using sanitized types/statuses rather than emitting raw objects or stack traces to broadly accessible systems.

Note: although these events extend `ApplicationEvent`, Spring Vault uses its **own** multicaster mechanism. The reliable way to register is calling `addAuthenticationListener(...)` and `addErrorListener(...)` on the target session manager. Merely annotating a method with `@EventListener` or declaring a listener class as `@Component` does not guarantee receiving these internal events.

## 4. Events received by AuthenticationListener

The following class names belong to `org.springframework.vault.authentication.event`:

| Event | When published | Correct interpretation |
|---|---|---|
| `AfterLoginEvent` | After logging into Vault succeeds and a token is received. | Authentication succeeded; suitable to increment `login_success`. Does not mean all KV/Transit paths will be permitted. |
| `BeforeLoginTokenRenewedEvent` | Before executing renewal of the login token. | **Renewal attempt starting**, does not prove renewal succeeded yet. |
| `AfterLoginTokenRenewedEvent` | After login token renewal succeeds. | Token was extended; suitable to increment `renew_success`. |
| `BeforeLoginTokenRevocationEvent` | Before attempting to revoke the login token. | Revocation attempt starting, does not mean the token is already revoked. |
| `AfterLoginTokenRevocationEvent` | After revoking the login token succeeds. | Records successful revocation, typically during shutdown or lifecycle cleanup. |
| `LoginTokenExpiredEvent` | When the manager discards a login token considered expired. | Old session is no longer retained for use; a new login may be needed. Not a counter for every HTTP `401`. |

Thus, a typical cycle might show:

~~~text
AfterLoginEvent                 : Initial login succeeded
BeforeLoginTokenRenewedEvent    : Starting renewal of active token
AfterLoginTokenRenewedEvent     : Renewal succeeded
... (may renew multiple more times)
LoginTokenExpiredEvent          : Discarded expired session token
AfterLoginEvent                 : Re-login succeeded
BeforeLoginTokenRevocationEvent : Starting revocation on shutdown
AfterLoginTokenRevocationEvent  : Revocation succeeded
~~~

This is only **an illustrative scenario**, not a sequence guaranteed to occur in exact order in every application: non-renewable tokens may skip renewal; abrupt shutdown does not guarantee revocation; failed renewals can produce error events instead.

## 5. Events received by AuthenticationErrorListener

| Error event | Typical scenario | Handling / investigation direction |
|---|---|---|
| `LoginFailedEvent` | Vault login failed due to invalid/expired credentials, invalid auth role/policy, or broken connection to Vault. | Check auth method, workload credentials, TLS/network, role, and Vault audit logs. Never log login credentials. |
| `LoginTokenRenewalFailedEvent` | Renewal failed when token was revoked, reached max TTL, is non-renewable, or Vault is temporarily unavailable. | Distinguish token errors from network errors; observe whether session manager re-logs in with current credentials. |
| `LoginTokenRevocationFailedEvent` | Revoking the token failed while stopping the session or during lifecycle cleanup. | Record the incident to verify revocation; do not assume the token is already invalid. |

Error events carry a `Throwable` in `getException()`. For monitoring, prefer a fixed label set such as `login_failed`, `renew_failed`, and `revoke_failed`. You can correlate HTTP status, Vault request ID, or restricted security logs, but avoid putting raw tokens, raw exception messages, or paths containing secrets into metric labels.

**Bounded observation scope:** if `VaultTemplate` sends a KV request and receives `403 permission denied` because the Vault policy lacks permission, that error **does not inherently generate a `LoginFailedEvent`**. The token may have logged in successfully and remain valid; the fault lies in **authorization on the secret endpoint**. Likewise, a `404` because a secret path does not exist is a data/path issue, not a `SessionManager` failure event.

## 6. How to register the two listeners

`LifecycleAwareSessionManager` implements `AuthenticationEventMulticaster` and provides:

~~~java
// manager is the configured LifecycleAwareSessionManager
// and is also the exact manager VaultTemplate uses.
manager.addAuthenticationListener(event -> {
    // Observe normal event without touching the token value.
});

manager.addErrorListener(event -> {
    // Record error by type without printing raw Throwable/source.
});
~~~

The corresponding methods `removeAuthenticationListener(...)` and `removeErrorListener(...)` allow detaching listeners when needed. If managing listeners dynamically, **keep a reference to the exact registered listener**, because creating a new lambda when calling `remove...` will not match the same instance.

### Practical example: Spring Boot configuration with Micrometer

The snippet below illustrates **registering directly on `SessionManager`** and feeding events into Micrometer using fixed labels. It assumes the application uses Spring Boot, has a `MeterRegistry` (for example via Actuator/Micrometer), has an observable `SessionManager` bean, and `VaultTemplate` actually uses that exact bean.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.event.*;

@Configuration(proxyBeanMethods = false)
public class VaultAuthTelemetryConfiguration {

    @Bean
    SmartInitializingSingleton registerVaultAuthenticationListeners(
            SessionManager sessionManager, MeterRegistry meterRegistry) {

        return () -> {
            if (!(sessionManager instanceof
                    AuthenticationEventMulticaster multicaster)) {
                throw new IllegalStateException(
                        "Vault SessionManager does not publish auth events");
            }

            AuthenticationListener normal = event ->
                    meterRegistry.counter(
                            "vault.auth.lifecycle.events",
                            "kind", normalKind(event))
                    .increment();

            AuthenticationErrorListener errors = event ->
                    meterRegistry.counter(
                            "vault.auth.lifecycle.errors",
                            "kind", errorKind(event))
                    .increment();

            multicaster.addAuthenticationListener(normal);
            multicaster.addErrorListener(errors);
        };
    }

    private static String normalKind(AuthenticationEvent event) {
        if (event instanceof AfterLoginEvent) {
            return "login_success";
        }
        if (event instanceof BeforeLoginTokenRenewedEvent) {
            return "renew_started";
        }
        if (event instanceof AfterLoginTokenRenewedEvent) {
            return "renew_success";
        }
        if (event instanceof BeforeLoginTokenRevocationEvent) {
            return "revoke_started";
        }
        if (event instanceof AfterLoginTokenRevocationEvent) {
            return "revoke_success";
        }
        if (event instanceof LoginTokenExpiredEvent) {
            return "token_expired";
        }
        return "other";
    }

    private static String errorKind(AuthenticationErrorEvent event) {
        if (event instanceof LoginFailedEvent) {
            return "login_failed";
        }
        if (event instanceof LoginTokenRenewalFailedEvent) {
            return "renew_failed";
        }
        if (event instanceof LoginTokenRevocationFailedEvent) {
            return "revoke_failed";
        }
        return "other";
    }
}
~~~

This code uses `instanceof` pattern matching, suited for Java 17+. For older Java versions, use a traditional cast; for older Spring Vault versions, verify availability of `AuthenticationEventMulticaster` (introduced in the Spring Vault 3.1 branch). Ensure the Micrometer dependency is present to import `MeterRegistry`; metric names are suggested observability names, not built-in automatic Spring Vault metrics.

**Important configuration caveat:** the `SessionManager` bean your code sees must be the exact instance used for the Vault requests you want to observe. In Spring Cloud Vault apps, bootstrap/config import may trigger login very early or use a separate `ApplicationContext`; registering inside `SmartInitializingSingleton` **can miss the very first event**. If you must capture bootstrap logins too, register listeners **when creating the session manager and before the first login call**, inside the exact context managing Vault. Registering in the main context does not guarantee seeing events from a different manager in the bootstrap context.

If constructing `LifecycleAwareSessionManager` yourself in Spring Vault Core, you can register early right when building the bean:

~~~java
// Snippet inside a @Bean method creating LifecycleAwareSessionManager:
LifecycleAwareSessionManager manager = /* configure manager per version */;

manager.addAuthenticationListener(event -> {
    auditCounters.recordNormalEvent(event.getClass());
});
manager.addErrorListener(event -> {
    auditCounters.recordAuthError(event.getClass());
});

return manager;
~~~

This is a **conceptual illustration**: `auditCounters` is an application-defined service, and constructor/session manager APIs may vary across Spring Vault versions. Early registration fits if you need to capture the initial login event reliably. Never create two competing session managers managing the same `VaultTemplate`.

## 7. Which thread do listeners run on?

The `LifecycleAwareSessionManager` documentation states that events may be emitted on the **request-executing thread** or a **worker thread** used for background renewal. Therefore listeners must be:

1. **Non-blocking:** callbacks should increment counters, update lightweight state, or enqueue onto a bounded queue. Never send emails, make network calls, run slow database queries, or sleep inside callbacks.
2. **Thread-safe:** use thread-safe counters, `Atomic*`, or concurrency-safe metrics tools; avoid unsynchronized updates to shared `ArrayList`/`HashMap` instances.
3. **Do not assume global ordering:** events across tokens, retries, or replicas can interleave. Never reconstruct cluster-wide history purely from log ordering on one Pod.
4. **Keep callbacks simple:** errors inside a listener itself can disrupt the event-emitting thread; observation code should avoid throwing unexpected exceptions. If side effects are unavoidable, design clear error boundaries and test them.
5. **Prevent secret leakage:** never emit `event.getSource()`, token accessors, raw exception payloads, login requests, or Vault secret values; log only event type, stage, environment, and sanitized trace IDs when needed.

If deriving service health from events, do not let a single `LoginTokenRenewalFailedEvent` immediately flip all Pods to `NotReady`. The session manager may successfully re-login right afterward. Readiness must reflect **current ability to serve**, via a safe check or properly managed application state with hysteresis to avoid flapping.

## 8. Combining with Spring Cloud Vault and token lifecycle

In a Spring Cloud Vault application, session token management can be enabled with configuration like this (verify property names for your version):

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: payments-read
        service-account-token-file: /var/run/secrets/vault/token
      session:
        lifecycle:
          enabled: true
          refresh-before-expiry: 10s
          expiry-threshold: 20s
~~~

Illustrative scenario: a Pod has a projected ServiceAccount JWT rotated by Kubernetes; the Vault role returns a renewable Vault token with a TTL. `LifecycleAwareSessionManager` periodically renews the Vault token; listeners count `renew_started`, `renew_success`, and `renew_failed`. When re-login is needed, `KubernetesAuthentication` must read the fresh JWT from the Kubernetes-maintained file.

**Listeners do not refresh the Kubernetes JWT and do not renew leased secrets.** If a workload uses AppRole, AWS, mTLS certificates, or another auth method, auth token events behave similarly, while the mechanism supplying credentials for **re-login** must be designed separately.

### Vault tokens differ from dynamic secret leases

Suppose an application uses the Vault database secrets engine to generate temporary database accounts. The Vault client token authenticates the request for credentials; the credential has its own **lease TTL**. When the session token expires or is revoked, Vault may revoke leases belonging to that session. `AuthenticationListener` observes the **session token** lifecycle, not every renewal or re-issuance of database credentials.

Spring Vault provides `SecretLeaseContainer` and dedicated lease event mechanisms for secret lifecycles. In addition, `SessionLeaseContainer` offers listeners to help coordinate restarting secret management after re-login. Spring Vault docs describe `getAuthenticationListener()` and `getAuthenticationErrorListener()` for registering onto the right `SessionManager`. Never assume catching `AfterLoginEvent` means all database credentials, PKI certificates, or KV caches have already been refreshed.

## 9. Scenario table: which event, what action?

| Scenario | Observable event | Recommended action |
|---|---|---|
| Pod starts, Vault login succeeds | `AfterLoginEvent` | Increment `login_success`, track login latency separately if needed; never log Vault token. |
| Renewable token, renewal succeeds | `BeforeLoginTokenRenewedEvent` → `AfterLoginTokenRenewedEvent` | Increment `renew_started` and `renew_success`, maintain TTL dashboard. |
| Token hits max TTL or is non-renewable | May expire/be discarded, then `AfterLoginEvent` after re-login | Watch for abnormal spikes in re-logins; check auth role TTL and workload credentials. |
| Stale Kubernetes JWT causes re-login failure | `LoginFailedEvent` | Inspect projected token file, Vault role, TokenReview, and Kubernetes API; avoid stale cached JWT. |
| Vault temporarily unreachable during renewal | `LoginTokenRenewalFailedEvent` | Check network/TLS/DNS/Vault health; verify session re-logins after recovery. |
| AppRole SecretID expired at re-login | `LoginFailedEvent` | Fix provisioning of valid credentials; the listener only detects the failure. |
| Graceful shutdown, token revocation succeeds | `BeforeLoginTokenRevocationEvent` / `AfterLoginTokenRevocationEvent` | Record clean shutdown; do not assume killed Pods always emit this. |
| Shutdown while Vault is unreachable | `LoginTokenRevocationFailedEvent` may appear | Check whether old token survives until TTL and review revocation policy. |
| Login succeeds, yet KV returns `403` | Not necessarily an auth error event | Check Vault ACLs on `data/`, `metadata/`, or Transit paths; this is resource authorization. |
| KV secret `404` | Usually no auth error event | Check mount, key path, and whether the data exists. |

Do not create a rule saying "whenever `LoginTokenRenewalFailedEvent` fires, call login right inside the callback." Acquiring a new token must go through the state machine/session manager to avoid token races between request threads and background renewal.

## 10. Practical metrics and alerts

Metric names in the Java example are custom-defined:

| Metric | Suggested label | Meaning |
|---|---|---|
| `vault.auth.lifecycle.events` | `kind=login_success` | Number of successful logins published by the manager. |
| `vault.auth.lifecycle.events` | `kind=renew_success` | Number of successful token renewals. |
| `vault.auth.lifecycle.events` | `kind=token_expired` | Number of events discarding an expired session token. |
| `vault.auth.lifecycle.errors` | `kind=login_failed` | Number of failed Vault logins. |
| `vault.auth.lifecycle.errors` | `kind=renew_failed` | Number of failed renewals. |
| `vault.auth.lifecycle.errors` | `kind=revoke_failed` | Number of failed token revocations. |

These labels have bounded cardinality, making them suitable for Prometheus/Micrometer. You can add `application`, `namespace`, or `cluster` at the registry level if needed, but **never** put raw tokens, accessors, per-request dynamic Pod UIDs, role IDs/secret IDs, usernames, or unbounded secret paths into metric labels.

**Interpretation example:** if `renew_failed` rises across multiple Pods within minutes while `login_failed` also climbs, investigate the Vault auth endpoint, Vault cluster, network, and workload credentials. If only `renew_failed` increases while `login_success` rises immediately afterward and KV requests keep succeeding, that may simply be a valid session transition when a token exhausts renewability. Never diagnose system health from a single isolated counter.

For alerts, use windowed rates, traffic-appropriate thresholds, and combine with HTTP error and Vault health metrics. Rising `login_success` is not automatically good: continuous login loops can indicate overly short TTLs, misconfigured renewal, or session synchronization bugs.

## 11. Testing the two listeners

### Testing individual callbacks

To verify "events are categorized properly and tokens are not logged," create synthetic events, invoke both callbacks directly, and assert counter values. Event classes are public; for instance, `AfterLoginEvent` accepts a `VaultToken`. Use a dummy token confined strictly to the test without connecting to Vault:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.event.AfterLoginEvent;
import org.springframework.vault.authentication.event.AuthenticationListener;
import org.springframework.vault.support.VaultToken;

class AuthenticationListenerUnitTest {

    @Test
    void countsSuccessfulLoginWithoutReadingTokenValue() {
        AtomicInteger successfulLogins = new AtomicInteger();
        AuthenticationListener listener = event -> {
            if (event instanceof AfterLoginEvent) {
                successfulLogins.incrementAndGet();
            }
        };

        listener.onAuthenticationEvent(
                new AfterLoginEvent(VaultToken.of("test-only-fake-token")));

        assertEquals(1, successfulLogins.get());
    }
}
~~~

This test **only verifies callback logic**; it does not prove Spring Vault emits events itself or that Micrometer is wired to the right manager. If using the configuration code from section 6, test at least three things: the listeners are registered on the exact `AuthenticationEventMulticaster`, the `login_success` metric increments when the manager publishes an event, and the dummy token never appears in logs.

### Integration testing against a real Vault

Run against a dev/Testcontainers Vault or test cluster with a dedicated auth method and role; never use production tokens/secrets:

1. **Successful login:** construct a fresh `LifecycleAwareSessionManager`, register listeners **before the first `getSessionToken()`**; use `VaultTemplate` to read a sample KV secret. Verify `AfterLoginEvent` fires, `login_success` increments, and secrets read strictly per test policy.
2. **Invalid credential/role:** configure the auth method with invalid credentials. Call `getSessionToken()` and confirm login fails, and the error listener receives `LoginFailedEvent` if emitted by the manager; never print credentials or tokens.
3. **Successful renewal:** use a Vault role with a short TTL, `renewable=true`, and sufficient cap; observe `BeforeLoginTokenRenewedEvent` and `AfterLoginTokenRenewedEvent`. Verify requests still work past the original TTL.
4. **Failed renewal:** in the test environment, block renewal permission or revoke the token in a controlled way; observe `LoginTokenRenewalFailedEvent` and how the manager drops the session/re-logs in. Network errors may cause events to arrive late or vary in timing.
5. **Shutdown/revoke:** close the session manager cleanly and check for `BeforeLoginTokenRevocationEvent` / `AfterLoginTokenRevocationEvent` when the role issues a revocable **service token**; do not assume a revoke event fires when using an externally managed `VaultToken`.
6. **KV error after valid auth:** let the role log in successfully while its policy lacks read permission on `kv-app/data/...`. Verify `VaultTemplate` receives `403` while the `login_failed` metric is **not falsely incremented** for a resource authorization failure.

Renewal and revocation events often happen asynchronously. Use `CountDownLatch`/Awaitility with reasonable timeouts rather than unbounded `Thread.sleep`; isolate each scenario so tests do not depend on arbitrary ordering. If you lack permissions to alter Vault roles/TTLs or network conditions in the lab, mark the corresponding integration test as unrun rather than faking a pass.

### Production acceptance criteria

- [ ] Listeners are registered on **`VaultTemplate`'s exact session manager**, prior to the events being observed.
- [ ] Distinguishes successful login/renew/revoke, pre-execution events, and their respective failure events.
- [ ] Callbacks are thread-safe, return quickly, and never trigger re-login requests or infinite retries inside the callback itself.
- [ ] Never logs or serializes `AuthenticationEvent.getSource()`, raw `AuthenticationErrorEvent.getException()`, or credentials.
- [ ] Metrics have bounded label sets; alerts catch concurrent multi-Pod error spikes and repeated re-login loops.
- [ ] `403` failures on KV/Transit/PKI are classified separately from `LoginFailedEvent`.
- [ ] Integration tests cover login, renew, login failure, token expiry, revocation, and shutdown in an isolated environment.
- [ ] If dynamic leases are used, separate lease/credential lifecycle management and an appropriate `SessionLeaseContainer` have been integrated.

## 12. Misconceptions to avoid

**"AuthenticationListener is the mechanism that auto-renews tokens."** Incorrect. `LifecycleAwareSessionManager` manages tokens; listeners only receive events for observation or coordination.

**"Just implement AuthenticationListener and mark it @Component."** Not guaranteed. Register directly on the relevant manager's `AuthenticationEventMulticaster`, checking initialization order and active Spring contexts.

**"A successful login proves every secret can be read."** Incorrect. Vault policies on KV v2 `data/`, `metadata/`, Transit, or PKI enforce authorization separately after login.

**"Every HTTP 401/403 triggers an AuthenticationErrorListener event."** Incorrect. Error listeners track **token authentication lifecycle errors** published by the session manager; business requests can fail independently.

**"Log the entire event and exception for easier debugging."** High risk. Event sources can hold Vault tokens; exceptions/messages can leak URLs and sensitive operational details. Log event types, sanitized statuses, correlation IDs, and restricted audit references.

**"Receiving AfterLoginEvent means secret leases were renewed too."** Incorrect. Session tokens and secret leases have separate lifecycles. Use proper lease management/rotation mechanisms.

## 13. Conclusion

In SPRING_VAULT, `AuthenticationListener` and `AuthenticationErrorListener` are two essential hooks for observing the **authentication session and Vault token lifecycle** managed by `LifecycleAwareSessionManager`. Normal listeners surface login, renewal, expiration, and revocation; error listeners surface failures across login/renew/revoke. Registering them on the right manager, keeping handlers fast, and preventing credential leakage allow Java applications to measure workload authentication health, diagnose layered failures, and wire into observability cleanly.

For reliable operations, combine listeners with valid auth methods, sound TTL/renew/re-login configuration, least-privilege Vault policies, dedicated dynamic lease management, and integration tests against a real Vault. **Listeners report what happened; the session manager and operational policy decide how to recover.**

## References

- Spring Vault Javadoc — [`AuthenticationListener`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/event/AuthenticationListener.html).
- Spring Vault Javadoc — [`AuthenticationErrorListener`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/event/AuthenticationErrorListener.html).
- Spring Vault Javadoc — [`AuthenticationEvent`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/event/AuthenticationEvent.html) and [`AuthenticationErrorEvent`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/event/AuthenticationErrorEvent.html).
- Spring Vault Javadoc — [`AuthenticationEventMulticaster`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/event/AuthenticationEventMulticaster.html).
- Spring Vault Javadoc — [`LifecycleAwareSessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html).
- Spring Vault Reference — [Authentication Methods / Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- Spring Vault Reference — [Credential Rotation / Token Renewal and Session Management](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).
