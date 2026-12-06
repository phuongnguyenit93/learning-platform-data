# LifecycleAwareSessionManager and Background Renewal Scheduling

In **SPRING_VAULT**, Java applications access HashiCorp Vault via `VaultTemplate`/`VaultOperations` to read KV secrets, encrypt or decrypt using Transit, and use PKI. Every request needs a valid Vault token with sufficient policies. However, tokens do not last forever: they have a TTL, can be renewed, revoked, or reissued through workload authentication. The fact that an application is still running and the `VaultTemplate` bean still exists does not mean the token is still usable.

This lesson belongs to the **Sessions and Token Lifecycle** chapter and focuses on Spring Vault's **`LifecycleAwareSessionManager`** and how it coordinates with **`TaskScheduler`** to schedule background token handling. After this lesson, you will be able to explain the lifecycle of a Vault session, distinguish renewal from re-login, evaluate TTL constraints, configure scheduler ownership, handle errors, and design integration tests.

> Specific classes, renewal capabilities, and callback timing can vary across Spring Vault versions. Examples describe practical responsibilities and organization; when writing production configuration, verify the constructors and auto-configuration of your exact dependency version.

## 1. Components and responsibilities

| Component | Responsibility | What you should **not** assume |
| --- | --- | --- |
| `ClientAuthentication` | Obtains a token from Vault via the chosen auth method, such as Kubernetes, AppRole, cloud IAM, or a pre-issued token | Not every method automatically refreshes initial credentials on expiration |
| `SessionManager` | Supplies `VaultToken` for Vault requests; typical interface method is `getSessionToken()` | Not every implementation renews tokens |
| `LifecycleAwareSessionManager` | Manages a lifecycle-aware session, coordinating login, token renewal, or handling expired sessions when conditions allow | Does not guarantee every token is renewable by Vault or that every error self-recovers |
| `TaskScheduler` | Executes scheduled tasks; used by the session manager to handle token timing milestones | A live scheduler does not prove renewal tasks succeeded |
| `VaultTemplate` / `VaultOperations` | Calls Vault APIs for KV/Transit/PKI using the token supplied by the session manager | Not the sole authority deciding TTL, policies, or secret rotation |
| **Vault auth backend + token store** | Issues tokens, determines `renewable`, TTL, max TTL, and policies; can reject renewals/revocations | Spring cannot force Vault to renew an ineligible token |
| `SecretLeaseContainer` (when configured) | Tracks and manages leases of dynamic secrets separately | Does not replace the session manager for managing the Vault token |

Overall flow:

```mermaid
flowchart TD
    A[Java Service] -->|KV / Transit / PKI| B[VaultTemplate]
    B -->|getSessionToken| C[LifecycleAwareSessionManager]
    C -->|Login when needed| D[ClientAuthentication]
    D --> E[Vault auth endpoint]
    E -->|Vault token + TTL| C
    C -->|Schedules| F[TaskScheduler]
    F -->|When due| C
    C -->|Renew token if allowed| G[Vault token endpoint]
    C -->|Valid token| B
    B --> H[Vault secret engine]
```

**Key distinction:** the token is the authentication result and carries Vault access permissions; dynamic secrets such as database credentials or PKI certificates have **their own leases or lifetimes**. Renewing a token does not mean renewing every secret. A valid token can still be denied reading KV if its policy lacks `read`.

## 2. How a token is issued, used, and terminated

A Vault login response may contain information like:

```json
{
  "auth": {
    "client_token": "<redacted>",
    "accessor": "<redacted>",
    "policies": ["orders-read"],
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service"
  }
}
```

This example is **illustrative data**, not a complete response guaranteed for every auth method. `lease_duration: 1800` typically represents a lifetime of **1,800 seconds at the moment the token is issued**; the actual remaining lifetime decreases over time. A token may also have other limits such as maximum TTL, explicit maximum TTL, period, use count, or constraints from the auth mount/role.

Meaningful states for design:

```mermaid
stateDiagram-v2
    [*] --> NO_TOKEN
    NO_TOKEN --> LOGIN: Application needs a session
    LOGIN --> VALID: Vault issues token
    LOGIN --> LOGIN_ERROR: Login fails
    VALID --> AWAITING_RENEWAL: Background mechanism tracks TTL
    AWAITING_RENEWAL --> RENEWING: Scheduled time reached and token allows renew
    RENEWING --> AWAITING_RENEWAL: Renew succeeds, TTL updated
    RENEWING --> NEEDS_RELOGIN: Token cannot renew / renew failed
    AWAITING_RENEWAL --> NEEDS_RELOGIN: Expired or non-renewable
    NEEDS_RELOGIN --> LOGIN: ClientAuthentication still usable
    NEEDS_RELOGIN --> NOT_READY: Cannot re-authenticate
    LOGIN_ERROR --> NOT_READY
    AWAITING_RENEWAL --> STOPPED: ApplicationContext shutdown
    NOT_READY --> LOGIN: Recovery signal / bounded retry
    STOPPED --> [*]
```

This diagram illustrates **the state transitions that must be handled**, not a commitment to internal library states or callback names. There may be a window where a token still works after a failed renewal; conversely, Vault may have already revoked the token and all requests immediately become invalid.

### How do login, renew, and re-login differ?

- **Login**: uses initial evidence (Kubernetes JWT, AppRole secret ID, cloud IAM proof, etc.) at the auth endpoint; Vault issues a **new token**, possibly with new policies, TTL, and metadata.
- **Renew**: asks Vault to extend the lifetime of the **current token**, within the limits and conditions Vault permits; does not change identity/policies and cannot exceed max TTL.
- **Re-login**: performs a fresh login to receive a **different** token when the old token is unusable or no longer eligible for renewal. Success depends on the initial credential source still being valid, correct role binding, and Vault reachability.
- **Revoke/expire**: the token is no longer usable; subsequent requests may receive authentication errors. Revocation can also affect secrets/leases bound to the token according to Vault's token and lease hierarchy.

For example, **batch** tokens do not have the same statefulness or renewal capability as service tokens; you cannot build a system assuming every token can be renewed. Similarly, an externally obtained token used via `TokenAuthentication` has a different ownership model than a token obtained by the application itself via login. Always check the contract of the `ClientAuthentication` in use and the properties of the tokens Vault actually issues.

## 3. What problem does LifecycleAwareSessionManager actually solve?

`LifecycleAwareSessionManager` is a `SessionManager` implementation that is aware of session lifetime. When a client needs a Vault token, it can obtain the token via `ClientAuthentication` and then track that session's lifecycle. When the token is renewable and sufficient lifetime metadata is available, the session manager can organize **scheduled renewal tasks** through `TaskScheduler`; when the old token can no longer be used, session logic must handle the re-authentication state according to what the auth method and configuration support.

Benefits when a single owned session manager is shared across `VaultTemplate`/services:

1. Does not require each service to call `auth/token/renew-self` itself.
2. Does not require logging in again on every request, reducing load on the auth backend.
3. Ties token updates to a dedicated session management mechanism instead of scattered `static` caches.
4. Keeps the renewal schedule off the request path, reducing the risk of hitting TTL expiration right during requests.
5. Provides a central point to handle startup failures, session expiry, shutdown, and monitoring signals.

However, **no background mechanism makes a non-renewable token renewable**, nor does it resolve insufficient policies, a sealed Vault, or an invalidated Kubernetes JWT. Do not interpret the name `LifecycleAware` as a guarantee that the application will self-heal from every kind of failure.

### When is the lifecycle triggered?

A lifecycle-aware session may **acquire a token on demand** when `getSessionToken()` is first called; declaring the bean in the Spring context does not necessarily trigger a login request immediately. Some auto-configurations (especially when Spring Cloud Vault needs to load property sources) may authenticate **during the bootstrap phase**, before business beans are created. Therefore, inspect the actual flow of your dependencies instead of assuming "Spring finishes starting first and only logs in afterward."

`VaultTemplate` uses the session manager whenever it executes an operation requiring a token. If an application has multiple `VaultTemplate` instances using **different** session managers, they may log in and renew independently, making state harder to observe. Design the bean graph with one clear owner per identity/role; only use multiple session managers when workload identities or permission scopes genuinely differ.

## 4. Background renewal schedule: milestones, deadlines, and scheduler

Suppose Vault issues a token with a 30-minute TTL and allows renewal. The application must renew **before** the token expires. To avoid cutting it too close, the scheduler needs a safety margin for HTTP latency, GC pauses, executor congestion, and network jitter.

```mermaid
gantt
    title Illustrative 30-minute TTL example (not Spring Vault's default schedule)
    dateFormat  HH:mm
    axisFormat  %H:%M
    section Token
    Token issued at 10:00 :milestone, t0, 10:00, 0m
    Initial TTL      :active, ttl, 10:00, 30m
    Early renew schedule :milestone, r1, 10:24, 0m
    Old TTL deadline :milestone, exp, 10:30, 0m
```

Assuming renewal succeeds at 10:24, Vault returns a new TTL according to the token and role rules. The scheduler must use the **new** lifecycle metadata to schedule the next renewal. The 10:24 timestamp in the diagram only illustrates leaving a safety margin; it is **not the default internal formula** of `LifecycleAwareSessionManager`.

Schedule design rules:

- **Schedule from actual TTL**: a 10-minute token and a 24-hour token cannot use a fixed 30-minute interval.
- **Renew before the deadline**: leave a safety margin large enough relative to request duration, scheduler latency, and infrastructure jitter.
- **Do not exceed max TTL**: Vault decides how much further a token can be renewed; a token hitting the limit must have a valid re-login plan.
- **Bounded retries**: on network timeouts or transient Vault errors, retry with backoff/jitter while the token is still valid; avoid creating a renewal storm when many Pods start together.
- **Classify errors**: wrong role, expired JWT, revoked token, and network outage require different handling. A `403` from a secret engine may be a missing ACL, not a renewal failure.
- **Do not hold locks/block request threads for long**: slow or stuck renewal tasks need timeouts so a shared scheduler is not starved of threads.
- **Close the scheduler under the right owner**: the `ApplicationContext` managing the executor shuts it down on shutdown; do not let background tasks keep using a destroyed client.

**A scheduler is only a timing executor**; it does not decide token policies. Renewal is still a call to Vault and can be rejected. Seeing a thread named `vault-renew-...` does not prove the token was just renewed; verify results through observability and tests.

## 5. Organizing Spring beans: one owner for session and schedule

Configuration typically follows one of two paths:

- **Spring Vault core**: construct authentication and client components via `AbstractVaultConfiguration` or beans matching the Spring Vault version in use; if you need a custom `LifecycleAwareSessionManager`, supply the exact `ClientAuthentication`, `TaskScheduler`, and REST operations the manager uses.
- **Spring Cloud Vault**: let auto-configuration create `SessionManager` and `VaultTemplate` based on the authentication method, then inspect the resulting beans and token lifecycle behavior. Registering an extra `SessionManager` bean without checking auto-configuration can create duplicate sessions.

Example creating a **dedicated scheduler** for token lifecycle:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
class VaultTaskSchedulerConfiguration {

    @Bean(name = "vaultSessionTaskScheduler")
    ThreadPoolTaskScheduler vaultSessionTaskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-session-");
        scheduler.setWaitForTasksToCompleteOnShutdown(false);
        return scheduler;
    }
}
```

The `ThreadPoolTaskScheduler` bean has its lifecycle managed by Spring. **Creating this bean does not automatically make the session manager use it**: in Spring Vault core configuration, you must pass that scheduler explicitly when constructing `LifecycleAwareSessionManager` according to your library version's API; in auto-configuration, verify the scheduler selection mechanism provided by the framework. If Spring Cloud Vault already owns the session manager and scheduler, do not add competing configuration just to rename a thread prefix.

Intentional wiring diagram:

```text
ClientAuthentication ─┐
                       ├──> LifecycleAwareSessionManager ───> VaultTemplate
TaskScheduler ─────────┤                 │                         │
RestOperations ────────┘                 └─ scheduled renewals       └─ business services
```

In the diagram, `RestOperations` is also an HTTP dependency for required session operations. Endpoint, TLS, and timeout settings must be consistent between the authentication client and the Vault operations client. If components point to different Vault namespaces or endpoints, renewals and operations can fail mysteriously.

### Minimal startup gate when the application strictly requires Vault

To proactively verify that the configured session manager can supply a token before Spring Boot reports ready (in standard Boot startup order), you can use an `ApplicationRunner`:

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;
import org.springframework.vault.authentication.SessionManager;

@Component
class VaultSessionStartupCheck implements ApplicationRunner {
    private final SessionManager sessions;

    VaultSessionStartupCheck(SessionManager sessions) {
        this.sessions = sessions;
    }

    @Override
    public void run(ApplicationArguments args) {
        // May trigger login if no session exists yet.
        // Do not log the token or return it in an HTTP response.
        sessions.getSessionToken();
    }
}
```

This is a **simple fail-fast check**, not custom renewal logic. It proves the session manager can return a token at runtime; with `TokenAuthentication` holding a static token, returning a token **does not necessarily** verify that the token is still valid or has capabilities on KV/Transit/PKI. To evaluate business readiness, perform a safe minimal operation such as reading a required KV path and handling `403`/`404` distinctly.

If Spring Cloud Vault already needs secrets as configuration properties during the `Environment` bootstrap phase, authentication failures can occur **before** `ApplicationRunner`. In that case, rely on the fail-fast/retry strategy of config import and deployment, rather than expecting the runner to intervene in a context that already failed to initialize.

## 6. Sample lifecycle with TTL, renew, and re-login

Suppose `orders-api` runs in Kubernetes:

- The Pod's ServiceAccount JWT is used to log in with the Vault Kubernetes auth role `orders-api`.
- Vault issues an initial service token with a 20-minute TTL, `renewable=true`, and a policy allowing only reading `secret/data/orders/config` and calling `transit/encrypt/orders`.
- `VaultTemplate` shares a `LifecycleAwareSessionManager`.
- The system requires not serving Vault-dependent requests when the token is unusable.

### Illustrative timeline

| Time | Event | What the session manager / application must handle |
| --- | --- | --- |
| 09:00 | First request or startup gate requires a token | `ClientAuthentication` logs in, receives token and TTL |
| 09:01 | Service reads KV v2 | `VaultTemplate` obtains session token; Vault checks `read` policy |
| 09:15 | Illustrative renewal schedule reached | Scheduler triggers renewal; Vault grants new TTL if allowed |
| 09:35 | Token reaches max TTL and can no longer renew | Must re-login per auth method capability; cannot increase max TTL on its own |
| 09:36 | Workload JWT has been rotated | Authentication mechanism must use current credential; if it holds an expired JWT, re-login fails |
| 09:37 | Re-login succeeds or fails | New token is used if auth succeeds; otherwise transition to `NOT_READY`/fail-fast policy |
| 10:00 | Deployment graceful shutdown | Stop accepting new requests, stop context-owned scheduler tasks, close resources |

The 09:15 and 09:35 timestamps are **hypothetical examples**, not a specific scheduling algorithm. Actual renewal TTL depends on token type, auth role, and server configuration.

### What happens if the initial JWT expires?

The Vault token may remain valid while the JWT originally used to log in has already expired; thus ongoing requests can continue running until the Vault token is revoked/expires or policies change. When a fresh login is required, the authentication component must have a way to read a **currently valid** JWT. With Kubernetes projected ServiceAccount tokens, the runtime can replace the token file via rotation. The application must be configured to read the credential from the right source, rather than capturing a JWT into an immutable string at startup and reusing it forever.

Do not automatically infer from "`LifecycleAwareSessionManager` is running" that Spring will fix any source credential issues. The session manager manages the Vault session; the **workload evidence source** is the separate responsibility of the authentication implementation and the platform.

## 7. When renewal fails: classification and decisions

| Symptom | Likely cause | Desired behavior |
| --- | --- | --- |
| `renewable=false` or batch token | Token does not support renewal as configured | Use token lifetime to plan re-login; do not retry renew indefinitely |
| Renewal rejected at max TTL | Token has reached Vault's configured limit | Prepare a new login session if source credentials remain valid |
| `401`/`403` when calling token renew endpoint | Token lost validity, policy/token restriction, or auth path issue | Distinguish from `403` on KV/Transit; re-verify session/re-login via standard mechanism |
| Timeout, DNS, Vault `5xx`, or `429` | Possibly transient infrastructure/load disruption | Bounded retry with backoff/jitter within TTL margin; alert if prolonged |
| Kubernetes re-login fails | Wrong ServiceAccount JWT audience, stale token read, mismatched Vault role | Check identity source, audience, role, and auth mount |
| AppRole re-login fails | `secret_id` revoked, expired TTL, or exhausted use count | Fix provisioning; never self-issue secret IDs using admin privileges |
| Token still valid but KV read gets `403` | Vault ACL lacks `read` on the required API path | Fix Vault policy/role; renewing the token is not the solution |
| Token still valid, database credential expired | Independent secret lease hit TTL | Track/rotate credentials and update the connection pool; do not just renew the token |

For errors in **background tasks**, never swallow exceptions and stay `READY` forever. Define a clear policy: if the session has not been verified within an appropriate threshold, readiness for Vault-dependent endpoints transitions to `DOWN` or returns controlled errors, while recording metrics/alerts. Classifying a network error as transient does not mean continuing to serve requests with an expired token.

### Bounded and safe retries

Example strategy for an **application-owned coordinator**: delays of 250 ms, 500 ms, 1 s, 2 s... with jitter and a 5 s cap; total recovery deadline 20 s. This is only a coordination example when no built-in library mechanism covers it, **not the default parameters** of `LifecycleAwareSessionManager`.

If the library already schedules renewals/re-logins, avoid writing a second scheduler controlling the same session token. Two owners calling renew/revoke or overwriting tokens can cause race conditions. Configure timeouts, authentication, and the scheduler in the official supported layer; the application can observe errors and readiness without duplicating session lifecycle management.

## 8. Token TTL, policy, and lease are three separate scopes

The three scenarios below illustrate why renewing a token is not enough to keep business operations working:

**KV v2:** the application reads `secret/data/orders/config` with a token holding the `read` capability. Token renewal succeeds, but an administrator removes `read` from the Vault policy, so the next request may get `403`. KV v2 data does not rotate merely because a token was renewed.

**Transit:** the application calls `POST /v1/transit/encrypt/orders`, which requires the `update` capability on `transit/encrypt/orders`. The session manager supplies a valid token, yet without that capability, encryption is still denied. Never fall back to storing plaintext or an unmanaged local key.

**PKI and dynamic secrets:** a certificate is issued with a TTL, or a database credential has its own `lease_id`/TTL. Renewing the Vault token does not automatically renew the certificate or credential. If using `SecretLeaseContainer`, register and handle leases/rotation via the proper API; connection pools and certificate consumers must update when new material is issued.

| Object | Who decides TTL/permissions? | Primary lifecycle owner in client |
| --- | --- | --- |
| Vault token | Vault auth method, token store, role, policies, and TTL limits | `SessionManager`/`LifecycleAwareSessionManager` when configured appropriately |
| Dynamic secret lease | Vault secret engine, role, and lease settings | `SecretLeaseContainer` or application lease/rotation workflow |
| KV static secret | KV engine, versioning, and updates from secret management | Application data refresh/cache policy |
| Transit operation | Vault token policy + Transit key/engine settings | `VaultTemplate`/Transit operation calls, per specific permissions |
| PKI certificate | PKI role/issuer, certificate TTL, and distribution mechanism | Certificate re-issuance/rotation workflow, TLS consumer, and infrastructure |

## 9. Graceful shutdown and token ownership

When Spring closes the `ApplicationContext`, container-managed scheduler and session manager beans must close according to their lifecycle. Ensure scheduled tasks do not keep calling Vault through an HTTP client or authentication component that has already stopped. For beans with explicit dependency relationships, Spring coordinates stop/destroy order; do not guess the order of independent beans.

**Revoking tokens on shutdown** requires particular caution:

- A token issued **exclusively for a single workload instance** and used only by that instance may have an appropriate revocation policy during normal shutdown, if supported by the session manager/application and ownership is clear.
- A **pre-issued, shared** token may be in use by multiple processes; revoking it when one instance stops can break the remaining instances.
- A process can terminate abruptly (`SIGKILL`, node power loss); `@PreDestroy` or stop callbacks are **not guaranteed to run**. Server-side TTL, max TTL, role limits, and Vault revocation policies must preserve safety even when the JVM disappears outright.
- Never log Vault tokens, source credentials, unnecessary token accessors, or full auth responses inside cleanup exceptions.

Do not equate stopping the scheduler with revoking the token on the server: canceling a scheduled task only stops the client from managing the session further. Actual revocation behavior must be verified against the implementation, token type, and deployment policy.

## 10. Observing background schedules without leaking sensitive data

Operationally valuable signals:

1. **Login**: login success/failure count, latency, auth method (`kubernetes`/`approle`/`aws`...), categorized failure reasons.
2. **Renew**: attempt/success counts, processing time, errors from expiration or connectivity loss, remaining TTL as aggregate metrics.
3. **Re-login**: frequency of new logins, count of cases where the workload identity source failed to refresh credentials.
4. **Session health**: last verified Vault token timestamp, readiness state, count of `401`/`403` responses per endpoint group.
5. **Scheduler**: executor queue depth or schedule lag, missed tasks due to pool saturation, whether shutdown waits for running jobs.
6. **Separate secret leases**: failed lease renewals, credential/certificate expiration time, consumer update latency.

A safe log entry might look like:

```text
component=spring-vault
event=token_renewal_failed
auth_method=kubernetes
reason=network_timeout
attempt=2
readiness=NOT_READY
correlation_id=<request-id>
```

This is an example structure, not Spring Vault's default output. **Never** log `X-Vault-Token`, `client_token`, JWTs, AppRole `secret_id`, private keys, or KV values. Design metric labels to avoid high cardinality: do not put tokens, full secret paths containing customer IDs, private JWT subjects, or raw exception messages into labels.

A "quietly" running session manager might simply lack logging/instrumentation for renewal failures. Check the hooks/events or logging supported by your library version, then intentionally induce failures to confirm that metrics and alerts genuinely reflect the state.

## 11. Token lifecycle integration testing

Unit testing a service with a mocked `VaultOperations` does not prove renewal scheduling works. Evaluating `LifecycleAwareSessionManager` requires an isolated Vault (Vault dev/Testcontainers or a managed integration test environment), appropriate auth roles/TTLs, short test clocks and deadlines, and observable scenarios.

| Scenario | Test environment setup | What to verify |
| --- | --- | --- |
| Initial login | Narrow auth role and policy, no active session | `getSessionToken()` acquires a token; KV read succeeds if capabilities match |
| Renewable token | Issue test service token with short TTL and renewable enabled | Timely renewal attempt occurs; requests still work past initial TTL if Vault actually renews |
| Non-renewable token | Use token with `renewable=false` or non-renewable type | Do not assume renew succeeds; app handles re-login/expiry cleanly |
| Max TTL reached | Configure short max TTL on test role | Does not exceed Vault limit; verify fresh login or clear session failure |
| Vault disruption near deadline | Block test connection for a defined window | Retries do not flood, readiness does not stay READY once token is invalid |
| Workload credential rotated | Replace test JWT/credential with a new valid value | Re-login uses the new source if the authentication implementation supports it |
| Cloud/role binding changed | After login, narrow the Vault test auth role | New login fails at auth layer; permissions are not escalated |
| Missing KV/Transit policy | Login succeeds with policy lacking needed capability | `403` on secret engine is classified as authorization, not renewal |
| Secret lease expired | Issue dynamic credential with short test lease | Separate lease/rotation workflow handles it; token renewal does not make old credential immortal |
| Shutdown with pending task | Close Spring context while scheduler has queued task | No new renewals from closed bean; app-owned resources stop cleanly |

In tests, the Vault dev root token should only be used to **set up fixtures**; workload tests must run with a least-privilege token or auth role. Use dummy data. Avoid long `Thread.sleep` waits "until a token expires naturally" in unit tests; tests can observe events/HTTP calls, use short TTLs and clear deadlines, and time-based integration tests should allow reasonable scheduler jitter.

### Distinguishing three cases with a controlled test

- **Valid token, wrong policy**: Vault login succeeds, `VaultTemplate` calls KV v2 `secret/data/orders/config` and receives `403`. Inspect policies and paths.
- **Expired token, re-login succeeds**: old token expires, workload credential is still valid, session manager acquires a new token; verify business operations recover without restarting.
- **Expired token, re-login fails**: workload credential has expired or Vault is unavailable; readiness or Vault-dependent APIs must report failure rather than assuming the cached token still works.

These three scenarios present similar symptoms to end users, yet must produce distinct diagnostics and operational behaviors.

## 12. Design checklist

Before taking Spring Vault to production, verify these questions:

- Which session manager does Spring actually create: `SimpleSessionManager`, `LifecycleAwareSessionManager`, or another implementation? Does `VaultTemplate` use that exact bean?
- Can the `ClientAuthentication` method **log in again** after the initial JWT/identity/secret ID rotates or expires?
- Is the Vault-issued token `renewable`, what are its TTL/`max_ttl`/period, and does the renewal schedule leave an adequate safety margin?
- Which `TaskScheduler` executes renewals, who owns its lifecycle, does the pool have enough capacity, and where are renewal errors observed?
- When a token cannot be renewed, what is the re-login policy and safe fallback? When re-login fails, how do readiness and API responses change?
- Do Vault policies grant the exact required permissions for KV v2/Transit/PKI? Are `403` ACL errors distinguished from session errors?
- Do dynamic secrets have a dedicated lease owner? How do connection pools or TLS consumers update when credentials/certs rotate?
- Does shutdown stop background tasks and manage revocation according to ownership, while server-side Vault TTLs still protect against abrupt process termination?

**Technical conclusion:** `LifecycleAwareSessionManager` lets Spring Vault coordinate tokens with **background lifecycle scheduling**, yet Vault still controls renewability, TTL, and access rights, and cloud/Kubernetes/AppRole still controls the identity used for login. When responsibilities are cleanly bounded across **session manager, scheduler, authentication source, Vault policies, and lease manager**, a Java application can access KV, Transit, and PKI reliably without assuming a token lives forever.
