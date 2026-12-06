# Designing Behavior When Initial Authentication Credentials Are Unavailable

In **SPRING_VAULT**, Java applications commonly use `VaultTemplate` to access HashiCorp Vault, yet the client must first hold an **initial identity** before Vault can issue a token and allow reading KV secrets, calling Transit encryption, or requesting PKI certificates. That identity may be a Kubernetes ServiceAccount JWT, an AppRole `role_id`/`secret_id` pair, cloud IAM identity proof, or a pre-supplied token. An unmounted file, missing environment variable, or rejected identity can cause the system to fail at the very first step.

This **Authentication Foundations** lesson focuses on an operational question: **how must the application behave when it cannot obtain its initial authentication credentials?** The answer must weigh Vault's role in service correctness, separate transient failures from configuration errors, bound wait times, manage readiness state, and keep credential details secure. Token/lease lifecycles, Vault policies, logging, and integration testing all relate to this, yet none replaces an explicit design for what happens when bootstrap authentication fails.

## 1. Pinpointing the Exact Failing Stage

Do not label every Vault access failure as "could not get credentials". There are at least four distinct stages:

```mermaid
flowchart LR
    A[Workload starts] --> B[Acquire initial credential]
    B -->|Present| C[Log in to Vault auth method]
    C -->|Succeeded| D[Receive Vault token and create session]
    D --> E[KV / Transit / PKI per policy]
    B -->|Missing or unreadable| F[Bootstrap credential failure]
    C -->|Auth rejected or Vault error| G[Login failure]
    E -->|403, 404, lease expired...| H[Operation/authorization failure]
```

| Stage | Example | Proper investigation action |
| --- | --- | --- |
| **Acquire initial credential** | Cannot read projected ServiceAccount JWT; missing AppRole `secret_id`; host lacks cloud identity | Inspect identity issuer, mounts, file permissions, workload config, or credential delivery mechanism |
| **Login** | JWT present but wrong audience/role; wrong Vault auth mount; Vault endpoint temporarily unreachable | Check auth method config, `role`, endpoint, TLS, and Vault reachability |
| **Receive/use Vault token** | Token revoked, TTL expired, or unable to renew/re-login | Check `SessionManager`, TTL, token type, and ability to fetch fresh identity |
| **Policy-governed operation** | Login succeeds, yet `403` on reading KV v2 or calling Transit; `404` path | Check capabilities and API path; do not misdiagnose as missing initial credentials |

**Initial credentials are not the Vault token itself.** With Kubernetes/AppRole/IAM, the client uses the initial credential to log in so Vault can issue a token per role and policy. With static token configuration (`TokenAuthentication`), the supplied token itself may be the input credential, with no equivalent login step. `VaultTemplate` is the Vault client, whereas `ClientAuthentication` and `SessionManager` govern how authentication and token usage occur. Successfully instantiating a `VaultTemplate` bean **does not guarantee** that a JWT was read, login succeeded, or secret-reading permissions were granted.

## 2. Initial Credential Sources and Method-Specific Failures

| Method | Information needed at bootstrap | Typical failures | Recommended handling |
| --- | --- | --- | --- |
| **Kubernetes auth** | ServiceAccount JWT from mounted/projected file; matching role and auth mount | File missing, empty, or unreadable; JWT wrong audience or expired | Never log the JWT; check Pod/projection config; bounded retry if mount or API is briefly not ready |
| **AppRole** | `role_id`, `secret_id`, or secret ID delivered via response wrapping | Not provisioned yet, revoked, exhausted uses, or wrapping token expired | Stop if provisioning is broken; request re-issuance via approved channel; never hardcode `secret_id` in source |
| **Cloud IAM auth** | Runtime identity/credentials or signed identity request supplied by cloud SDK | Metadata/identity endpoint transient errors, workload lacks assigned role or signing rights | Retry short-lived infrastructure errors; treat bad role bindings as config fixes |
| **Pre-supplied token** | Vault token securely injected at runtime | Empty env var, unmounted secret file, expired token | Never substitute a dev/root token; requires valid provisioning or rotation |
| **TLS client certificate** (if using cert auth) | Certificate, private key, and trust chain | Missing key/cert file, wrong read permissions, expired cert | Never disable TLS verification; fix provisioning and rotation |

Methods differ in how credentials are obtained and how long they last. With projected ServiceAccount JWTs, the runtime may overwrite the file when rotating the token; JWT reading/caching must fit your Spring Vault version and supplier configuration. Never copy the JWT once and assume it works forever. With AppRole, never let an application lacking credentials automatically mint its own `secret_id` using administrative privileges—that creates a circular dependency and grants unnecessary privileges.

## 3. Define Policy Before Writing Retry Logic

The first critical decision is: **which tasks can the service still perform correctly and safely when Vault authentication has not succeeded?**

| Dependency class | Example | Suitable policy |
| --- | --- | --- |
| **Mandatory to start** | Spring Cloud Vault needs config/secrets before creating database beans; service lacks required keys or credentials | **Fail fast**: report the reason clearly and fail startup; let deployment fix config or restart under controlled policy |
| **Mandatory to serve requests** | API only works when it can read secrets, encrypt with Transit, or call PKI | Process may start, yet **readiness must be NOT_READY** until auth and required dependencies succeed; dependent requests must fail cleanly |
| **Mandatory for one feature only** | Auxiliary certificate-issuing task while public endpoints need no Vault access | Allow **bounded degraded mode**: disable only the Vault-dependent feature, surface status, and recover once auth succeeds |
| **Deferrable background work** | Batch data processing needing Transit before its execution window closes | Defer work, preserve queue/offset safely, and retry with limits; never acknowledge completion without executing |

**Fail closed** is the security baseline: never skip authorization checks, use plaintext instead of Transit, generate ad-hoc encryption keys, fall back to an untrusted secret, or switch to a root token just because Vault is unavailable. Degraded mode is valid only when remaining features work **without** Vault under a pre-approved independent design. Cached-secret fallback may be considered only with an explicit policy covering origin, encryption at rest, time limits, rotation, access control, and expiration consequences; caching cannot salvage a revoked token or "extend" a lease by clinging to stale values.

In many applications, credential failures caused by **static misconfiguration** (wrong variable name, wrong path, missing ServiceAccount, unassigned role) will never self-heal through retries. By contrast, a slow volume mount, network timeout, or transient Vault outage can recover. No single retry policy fits every error.

## 4. State Design: Never Report READY Too Early

Recommended internal states, mappable to health and readiness probes:

```mermaid
stateDiagram-v2
    [*] --> CHECKING: Start
    CHECKING --> READY: Credential present and auth valid
    CHECKING --> WAITING: Error classified as transient
    CHECKING --> FATAL: Missing config or unrecoverable error
    WAITING --> CHECKING: Retry scheduled within deadline
    WAITING --> NOT_READY: Retry budget exhausted, waiting for recovery
    WAITING --> FATAL: Retry budget exhausted, fail-fast policy
    READY --> NOT_READY: Required auth or renewal capability lost
    NOT_READY --> CHECKING: Re-check on schedule or event
    FATAL --> [*]: Startup fails or operator intervention required
```

- `CHECKING`: verifies identity readiness and the minimal login/operation needed.
- `WAITING`: recoverable error; retries within configured time and attempt budgets without accepting Vault-dependent traffic.
- `READY`: **only** after conditions genuinely needed to serve requests are confirmed; merely seeing a credential file on disk does not prove login or policies work.
- `NOT_READY`: process may stay alive to recover, yet accepts no Vault-requiring traffic; may still run independent features if designed to do so.
- `FATAL`: missing config, permanent permission error, or exhausted startup budget under fail-fast policy; reports a clear startup failure to the platform.

### Startup, Readiness, and Liveness

These three checks serve distinct purposes:

1. **Startup gate** decides whether the application is allowed to complete initialization. In Spring Boot, an `ApplicationRunner` can verify authentication before Boot signals readiness; note that this runs **after** context construction.
2. **Readiness** tells the load balancer/orchestrator whether the instance can serve traffic. A dedicated health indicator for Vault dependencies can join Spring Boot Actuator's readiness group; it should read cached/coordinated state rather than triggering a fresh login on every probe.
3. **Liveness** answers whether the process is internally alive. Never tie liveness directly to a live Vault call; a brief Vault network blip could trap every Pod in a crash-restart loop.

Example scenario: a Pod starts and the JWT mounts after a couple of seconds. If policy permits waiting, the process transitions `CHECKING -> WAITING -> READY` after login succeeds. If the file never appears due to a broken manifest, detect and report the cause clearly instead of looping retries forever while claiming ready.

When Spring Cloud Vault loads **property sources/config imports**, credentials may need to be ready **before** the `ApplicationContext` builds business beans. Bootstrap failures must then be handled in Spring Cloud Vault's configuration layer and deployment setup; an `ApplicationRunner` cannot "rescue" a failed context initialization. Depending on your version and import style, inspect supported options such as `spring.cloud.vault.fail-fast` and supported retry settings instead of assuming a runner executes before Vault config loading.

## 5. Classify Errors Before Deciding to Retry

| Symptom | Initial assessment | Recommended policy |
| --- | --- | --- |
| Required env var empty or credential file path unconfigured | Misconfiguration | **Fatal**; print missing config key name, never credential contents |
| Credential path configured correctly, yet file hasn't appeared at Pod start | Possibly transient race; possibly broken manifest | Brief wait with deadline; on timeout transition to NOT_READY or fatal per policy |
| `AccessDeniedException` opening private key/JWT file | Wrong file/mount permissions | Typically fatal; do not hammer retries until permissions are fixed |
| JWT/AppRole rejected by Vault (`400`/`403` on auth endpoint, depending on method) | Wrong role, audience, TTL, mount, or bindings | Never switch auth methods or escalate rights; retry only when identity/rotation supplies new proof |
| DNS, connection refused, timeout, `429`, Vault `5xx`, or standby leader election | Recoverable transient system error | Backoff + jitter, deadline, and metrics; retry only appropriate operations |
| Invalid TLS trust chain or hostname verification failure | Wrong CA, hostname, or certificate | Fatal until fixed; never disable TLS verification |
| Login succeeds, yet business API gets `403` | Missing Vault policy for capability/path | Authorization error; fix policy/role, do not treat as missing initial credential |
| Token hits TTL while application is running | Session lifecycle failure or lost re-login capability | Use `SessionManager` properly to re-login/renew; on failure transition to unavailable per dependency level |

HTTP status codes are only one signal; inspect the endpoint (`auth` vs. `secrets engine`), auth method, and actual exception type. Never automatically retry every `403`: if a policy is permanently missing, retries add load and hide configuration bugs. Conversely, if a JWT was just rotated or permissions were just updated, a **new** login may succeed; base retry decisions on evidence that identity or configuration can change.

### Retry Budgets and Timeouts

Define concretely: `connectTimeout`, `readTimeout`, maximum attempts, overall deadline, backoff schedule, and what happens when the budget runs out. A standard strategy for transient errors is **exponential backoff with jitter**: `delay = min(maxDelay, baseDelay * 2^attempt)` plus bounded random jitter so many Pods do not stampede Vault together. For instance, base 250 ms, cap 5 s, total startup budget 20 s—these are illustrative values to tune to your infrastructure and SLAs.

Never block request threads or bean constructors indefinitely waiting for credentials. For background retries, use a Spring-managed scheduler and stop it when the context closes. If `SessionManager`/Spring Cloud Vault already manages retries or token lifecycles, keep **one owner** for login/refresh; two independent schedulers can cause duplicate logins, rotation races, and unpredictable state.

## 6. A Fail-Fast Implementation with Spring Boot and Spring Vault

When **Spring Vault core** is configured for workload login (such as Kubernetes/AppRole) and startup requires an active session, you can add a gate that acquires a token **through the shared `SessionManager`**. This forces authentication to occur before Boot marks startup complete. Never construct a separate `ClientAuthentication` just for a startup test, as that could mint a token outside the active session's management.

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.SessionManager;

@Configuration
public class VaultBootstrapPolicyConfig {

    @Bean
    @ConditionalOnProperty(
        prefix = "app.vault",
        name = "require-login-at-startup",
        havingValue = "true"
    )
    ApplicationRunner requireVaultSession(SessionManager sessions) {
        return (ApplicationArguments args) -> {
            try {
                // Use the exact session manager configured for VaultTemplate.
                sessions.getSessionToken();
            } catch (RuntimeException exception) {
                throw new IllegalStateException(
                    "VAULT_BOOTSTRAP_AUTH_UNAVAILABLE: failed to acquire Vault session at startup",
                    exception
                );
            }
        };
    }
}
```

Example configuration enabling the gate:

```yaml
app:
  vault:
    require-login-at-startup: true
```

**Limitations of this example:** `getSessionToken()` executes or triggers token acquisition depending on the configured `SessionManager`; with a static token, it may return the supplied token **without yet verifying that the token is still valid or holds required policies**. To verify real readiness to serve traffic, add a **minimal, read-only, explicitly authorized operation** aligned with business needs (such as reading required config from KV v2). Distinguish login errors from path/policy errors on that operation; never use certificate issuance or KV writes as a health check.

The snippet above implements **single-shot fail-fast**, not retries. If policy demands bounded retries, configure them in the supported authentication/client layer or build a dedicated coordinator with a deadline and explicit state rather than sleeping infinitely inside `ApplicationRunner`. When required credentials are already consumed by Spring Cloud Vault during `Environment`/config import, enforce fail-fast/retries at **that stage**; a runner does not replace the bootstrap mechanism.

### Inspecting the Kubernetes Credential Source Before Login

In a Kubernetes auth scenario, you can separately check that the JWT file is mounted properly before asking `SessionManager` to log in. Checking the file aids diagnostics, though it **does not prove the JWT is valid**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ProjectedJwtPreflight {
    private ProjectedJwtPreflight() { }

    public static void verify(Path jwtFile) {
        try {
            if (!Files.isRegularFile(jwtFile)
                    || !Files.isReadable(jwtFile)
                    || Files.size(jwtFile) == 0) {
                throw new IllegalStateException(
                    "Kubernetes ServiceAccount token file is missing, unreadable or empty"
                );
            }
        } catch (IOException exception) {
            throw new IllegalStateException(
                "Unable to inspect Kubernetes ServiceAccount token file",
                exception
            );
        }
    }
}
```

Invoke this preflight only when **Kubernetes auth is actually selected**; AppRole or IAM does not need a JWT file. The path must come from workload configuration rather than assuming every Pod mounts a token. The preflight neither reads nor logs the JWT; actual login is still executed by Spring Vault and validates audience, role, and token validity. Never cache a "file existed" check as a guarantee that the token will remain usable later.

## 7. If Choosing to Wait for Recovery: Readiness and Fail-Safe Runtime

An application can keep its process alive when Vault credentials are not ready yet, provided it tracks explicit state and updates it safely. General flow:

```text
onStartup:
    authState = NOT_READY
    schedule attemptAuth()

attemptAuth:
    if credentialSource is obviously misconfigured:
        report CONFIGURATION_ERROR; apply fatal policy
    else:
        try sessionManager.getSessionToken()
            and optional permitted minimal read
        on success: authState = READY
        on classified transient failure:
            authState = NOT_READY
            schedule next attempt with capped backoff + jitter
        on permanent failure:
            authState = NOT_READY or FATAL according to policy

onVaultDependentOperation:
    if authState != READY: reject/defer with controlled error
    else: call Vault; reclassify unexpected auth failures

onShutdown:
    cancel scheduler, reject new work, close owned resources
```

This is **coordination pseudocode**, not a built-in Spring Vault API. With Spring Boot Actuator, you can add a custom `vaultAuth` health contributor to the readiness group, depending on your project setup:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,vaultAuth
```

This configuration works only when the application **actually registers** a `vaultAuth` health contributor returning `DOWN` while mandatory dependencies are unready and `UP` once verified. Never enable YAML and assume Spring automatically creates the indicator or probes Vault login. The health contributor should read state updated by the coordinator, and retry frequency must stay independent of Kubernetes probe intervals to avoid login storms.

For workloads needing Vault only for certain features, **instance-wide** readiness can stay `UP` if remaining endpoints operate independently. In that case, Vault-dependent controllers or jobs must check the availability flag and return an appropriate error, such as `503 Service Unavailable` for APIs temporarily unable to run. Never turn "waiting for auth" into empty success responses, skipped encryption, or unverified data.

## 8. Runtime and Shutdown Failures

Even after the first login succeeds, the **initial credential** may still be needed again so Spring Vault's `SessionManager` can acquire a new token when the current one expires. Changing JWTs or secret IDs at runtime can break re-login for an old session. Never equate "authenticated successfully once" with permanent READY status.

- **Token TTL:** monitor renewals or re-logins via `SessionManager`; a non-renewable token can expire even while the `VaultTemplate` bean stays alive.
- **Lease TTL:** database credentials, PKI certificates, and leased secrets follow separate lifecycles. Having a valid token does not guarantee old leases remain active; use lease management (`SecretLeaseContainer` where applicable) and update consumers when secrets rotate.
- **KV/Transit/PKI:** operational permissions depend on Vault policies and auth identity; never "fall back" to static secrets or local encryption keys when Vault is unavailable unless covered by an independent security contract.
- **Shutdown:** cancel retry jobs, pending tasks, and app-owned HTTP resources. `@PreDestroy`/`SmartLifecycle` help with graceful shutdown, yet cannot be guaranteed under forced process kills; Vault TTLs and server-side policies must still protect access.

During Kubernetes rollouts, readiness flipping `DOWN` prevents new Pods from taking traffic, yet verify `startupProbe`, `readinessProbe`, `terminationGracePeriodSeconds`, retry durations, and replica strategies so one misconfiguration does not force the whole deployment into needless restart loops.

## 9. Logging, Metrics, and Alerts on Bootstrap Failure

Never log JWTs, Vault tokens, `secret_id`, private keys, KV values, full auth responses, or `X-Vault-Token`. Also inspect exception chains and HTTP client debug modes, since authentication payloads can contain sensitive material. Error messages should report **the error category and component**, for example:

```text
event=VAULT_BOOTSTRAP_AUTH_UNAVAILABLE
auth_method=kubernetes
phase=credential_source
reason=service_account_token_unreadable
retryable=false
readiness=NOT_READY
```

These fields illustrate **structured logging**, not Spring Vault's default output. Never log token values or file contents. Measure time from startup to auth-ready, login failure counts by cause category, retry counts, timeouts, readiness transitions, and renewal/lease errors. Alerts should distinguish **persistent misconfiguration** from **Vault network outages**; avoid high metric cardinality by never using JWTs, Secret IDs, individual secret paths, or verbatim exception messages as metric labels.

External error reporting must also be disciplined: operational alerts need only the error code, phase, auth method, and missing config key name (not its value); API callers receive `503` and a request correlation ID when a required feature is unavailable. Never expose stack traces or internal policy details to clients.

## 10. Mandatory Test Scenarios

| Scenario | How to reproduce in an isolated test environment | What must be verified |
| --- | --- | --- |
| Missing credential | Omit JWT mount or delete test `secret_id` | Startup fails or readiness goes `DOWN` per policy; no fake Vault-dependent API success |
| Unreadable credential | Set file permissions denying read access to the test process | Classified as credential-source error; credential contents are not logged |
| Wrong role/audience/AppRole | Use a syntactically valid test identity not matching the auth role | Login is rejected; does not escalate privileges or switch auth methods |
| Temporary Vault unavailability | Use test Vault/Testcontainers or a test proxy dropping connections briefly | Bounded retry/backoff; accurate readiness; recovers automatically if policy permits |
| Invalid TLS | Attach an untrusted CA or mismatched hostname | Connection fails with clear error; TLS verification is never disabled |
| Vault token expired or revoked | Issue a short-TTL token and revoke via test fixture | Session re-logins/renews per config; requests are cleanly rejected if unrecoverable |
| Login succeeds, missing policy | Grant auth role only; omit read capability on KV/Transit/PKI | Detected as authorization failure; not confused with missing initial credentials |
| Shutdown during retries | Stop Spring context while retry job is waiting | App-owned schedulers and connections stop; no new login requests after shutdown |
| Identity source restored | Mount/re-provision credential per test setup and let scheduler run | Transitions `NOT_READY -> READY` only after **successful login**, not merely when the file appears |

Unit tests should verify the **error category -> retry/fatal/degraded** decision table and state transitions without calling live Vault. Integration tests use an isolated Vault with minimal test policies to verify login and readiness effects on the real client. Never use root tokens or production secrets in tests; if Vault dev mode provides a root token for fixture setup, restrict it to test-environment provisioning and mint narrowly scoped tokens/roles for the application under test.

## 11. Architecture Decisions for Two Example Services

**Example A — Payment service requiring Transit for mandatory data encryption.** The Pod uses a Kubernetes ServiceAccount JWT to log in to Vault. The JWT is not mounted because `serviceAccountName` was misconfigured. The system logs `VAULT_BOOTSTRAP_AUTH_UNAVAILABLE`, applies fail-fast or `DOWN` readiness, and halts payment processing until configuration is fixed. Card data is never stored in plaintext and no local key is generated in place of Transit. Once a valid JWT is mounted, login, Transit policy checks, and readiness can succeed.

**Example B — Reporting service needing Vault only for periodic PKI certificate dispatch.** Public-data reporting operates independently of PKI; the PKI task is decoupled from the request-serving path. When the AppRole `secret_id` has not been provisioned yet, the instance can still serve independent reports, while the certificate task is deferred with an alert and never marked complete. Once provisioning recovers, auth acquires a new Vault token, the task executes under its narrow policy, and accurate status is recorded.

## 12. Design Checklist

Before shipping Spring Vault to production, the delivery team must be able to answer:

1. Where does the workload get its **first credential**, who issues/rotates/revokes it, and when does it become available?
2. If that credential is absent, should the app **fail fast**, go **`NOT_READY` + retry**, or enter **bounded degraded mode**? Which specific features dictate that choice?
3. Which errors are retried, what are the time/attempt budgets, who owns retries, and who updates readiness state?
4. When does the app prove Vault **logged in successfully** and holds policies for mandatory operations, rather than merely seeing a token file exist?
5. When tokens/leases expire, re-login fails, or Vault temporarily disconnects, does the system transition state and halt sensitive operations properly?
6. When startup fails, are logs and metrics sufficient to fix configuration **without exposing credentials**?
7. On normal shutdown or forced kill, are retry tasks and resources cleaned up according to ownership, while safety still rests on Vault-side TTLs and policies?

A sound design never assumes "Vault will always be ready before the app" or "retrying enough will fix anything". **Initial identity sources, per-feature security requirements, recovery budgets, and readiness states** must be turned into explicit decisions. That allows Java applications using Spring Vault to fail clearly on misconfiguration, recover cleanly from brief outages, and enforce authorization policies whenever accessing KV, Transit, or PKI.
