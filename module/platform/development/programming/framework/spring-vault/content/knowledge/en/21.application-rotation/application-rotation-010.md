# Handling Failures When Receiving New Secrets

In Java applications using Spring Vault, **secret rotation** is more than re-reading a value from HashiCorp Vault. The application must also validate the new secret, install it into the HTTP client, connection pool, or corresponding consumer, and stop using the old secret at the right time. Sometimes Vault cannot issue a new secret; other times Vault returns a new credential yet the application fails to connect with it. Without a designed failure-handling path, the system may keep using expired credentials, lose all connectivity, or leak secrets into logs.

This lesson belongs to the **Application Rotation** chapter of the `SPRING_VAULT` module. The primary example is dynamic database credentials issued by Vault and tracked via `SecretLeaseContainer`/`VaultTemplate`. These principles of error control, policies, TTLs, and testing also apply to KV secrets, Transit encryption, PKI, and workload login mechanisms, though **each resource type has a different lifecycle**.

## 1. Distinguishing Three Failure Types During Rotation

Consider an `orders-api` service using database account A issued by Vault's database secrets engine. Approaching lease expiration, the application needs to switch to account B. There are at least three independent failure points:

| Failure Point | Examples | What Does the App Know? | What Must Be Avoided |
| --- | --- | --- | --- |
| **Cannot fetch new secret** | Vault timeout, HTTP `503`, `403`, no secret at path | No trustworthy credential B exists yet | Clearing A immediately or treating B as an empty string |
| **Fetched but unacceptable** | Missing `username`/`password`, wrong type, missing certificate chain, violates app rules | B exists but failed validation | Writing B into runtime configuration before validating |
| **Validly received but apply failed** | DB rejects B, pool init fails, client fails TLS reload, probe connection fails | Vault issued B, yet the dependent component is not ready | Reporting "rotation succeeded" solely because Vault returned HTTP `200` |

In addition, **lease renewal failure** differs from **new secret fetch failure**. Renewal attempts to extend the existing lease; rotation requests a different secret. With dynamic credentials, renewal continues using the same username/password, whereas rotation typically yields new credentials. Seeing `renewable=true` alone does not guarantee the lease can be extended indefinitely.

A safe rotation workflow includes:

```mermaid
flowchart TD
    A["Using credential A"] --> B["Vault renews lease or fetches B"]
    B --> C{"Obtained B?"}
    C -- "No" --> D["Classify error, alert, and bound retries"]
    D --> E{"Is A still valid and permitted?"}
    E -- "Yes" --> F["Temporarily keep A, DEGRADED state"]
    E -- "No / uncertain" --> G["Stop operations needing credential, report NOT_READY"]
    C -- "Yes" --> H["Validate schema, TTL, and probe connection with B"]
    H --> I{"Is B usable?"}
    I -- "No" --> J["Do not publish B; investigate, alert"]
    J --> E
    I -- "Yes" --> K["Shift traffic to B at a single cutover point"]
    K --> L["Drain old connections, update metrics; monitor B"]
```

**The condition for keeping A** is not "A is still in memory." It must actually remain valid, unrevoked, and compliant with security policy. Once lease A has expired or been revoked, the application must never treat `LeaseStrategy.retainOnIoError()` as permission to keep using A.

## 2. Understanding Vault-Issued Data and Real Lifetimes

Example Vault database secrets engine at mount `database`, role `orders-readonly`:

```http
GET /v1/database/creds/orders-readonly HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: <VAULT_LOGIN_TOKEN>
```

```json
{
  "lease_id": "database/creds/orders-readonly/demo-lease-A",
  "lease_duration": 300,
  "renewable": true,
  "data": {
    "username": "v_orders_A",
    "password": "fake-password-A"
  }
}
```

In the response, `lease_duration` is in **seconds**; `lease_id` identifies the lease; `data` holds the issued credentials. This is a **dynamic secret**, distinct from KV v2's `data.data` and version metadata structure. TTL may be capped by the parent auth token, secrets engine, role, and Vault policies.

For instance, at `10:00:00` A is received with a 300-second TTL. At `10:04:00` Vault hits a network failure, one minute before the expected expiration at `10:05:00`. Keeping A usable can only be a **temporary measure within the remaining valid window**. If validity cannot be re-confirmed, at the deadline you must block operations requiring the credential, letting orchestration shed traffic or switch to a designed fallback mechanism.

```text
10:00               10:04                10:05
 |--------------------|--------------------|
 Receive A            Fetch B fails        A hits expected TTL
                      May be DEGRADED      Stop assuming A is valid
```

Expected deadlines must derive from the latest TTL returned by Vault upon issuance/renewal, observation timestamp, and latency; local clocks and `TaskScheduler` timing can drift. **A lease revoked early by Vault** loses validity even if time tracked inside the application has not elapsed.

## 3. Where Does Spring Vault Report Success or Failure?

`SecretLeaseContainer` tracks `RequestedSecret` registrations, proactively renews eligible leases, and fetches new secrets when using **rotating mode**. The container is scheduled via `TaskScheduler`; Vault does not proactively push "secret just expired" events to the application. Depending on version and operating conditions, expiration events may arrive **after** actual expiration.

| Event / Callback | Meaning | Appropriate Reaction |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Received secret and lease info | Proceed to validation then apply; do not treat as already done |
| `SecretLeaseRotatedEvent` | Fetched a new secret in the rotation flow | Validate B, build new client/pool, update state |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | Update TTL checkpoint; usually no credential change needed |
| `SecretLeaseExpiredEvent` | Container observed the lease expired | Stop using the associated credential when no longer valid |
| `SecretNotFoundEvent` | Secret not found at registered path | Check mount/path/role and resource availability |
| `LeaseErrorListener.onLeaseError(...)` | Error fetching, renewing, revoking, or rotating | Classify error, emit alerts, and coordinate recovery |

**Important boundary:** the events above describe the container interacting with Vault. They **cannot automatically know** whether HikariCP, an HTTP client, a certificate loader, or target connections succeeded with the new secret. Therefore, the application must also track **verified and applied** state.

Example registering event and error callbacks using Spring Vault Core 3.2+/4.x:

```java
import java.util.Map;
import java.util.function.Consumer;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

class RotationRegistration {
    static SecretLeaseContainer create(
            VaultOperations vault,
            TaskScheduler scheduler,
            Consumer<Map<String, Object>> submitCandidate,
            Runnable markExpired,
            Consumer<Exception> reportFailure) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, scheduler);
        RequestedSecret requested = container
                .requestRotatingSecret("database/creds/orders-readonly");

        container.addLeaseListener(event -> {
            if (!requested.equals(event.getSource())) {
                return;
            }
            // SecretLeaseRotatedEvent extends SecretLeaseCreatedEvent.
            if (event instanceof SecretLeaseCreatedEvent created) {
                submitCandidate.accept(created.getSecrets());
            } else if (event instanceof SecretLeaseExpiredEvent) {
                markExpired.run();
            }
        });

        container.addErrorListener((event, exception) -> {
            if (requested.equals(event.getSource())) {
                reportFailure.accept(exception);
            }
        });

        return container;
    }
}
```

`submitCandidate`, `markExpired`, and `reportFailure` are **application-implemented callback ports**. The callback receiving the secret map should only push onto a bounded queue for validation/application; never run slow database connections on the renewal thread. When managed as a Spring bean, let the container's `SmartLifecycle` run initialize/start/stop; register listeners before the container starts. If Spring Cloud Vault already auto-configures a container, wire into the existing container managing the secret rather than creating a second competing container for the same path.

`LeaseErrorListener` receives both the event and the `Exception`. Never log the raw `event`, secret object, or full exception chains if they risk containing internal paths, tokens, or raw requests. Classify error codes and emit metrics via sanitized observability pipelines.

## 4. Keeping the Old Version, While Knowing When You Must Stop

Application state can be modeled independently of scheduler state:

| State | Condition | Behavior |
| --- | --- | --- |
| `STARTING` | No verified credential yet | Do not open readiness for secret-requiring operations |
| `READY` | Current secret validated, usable, unexpired | Serve traffic normally |
| `DEGRADED` | Failed to fetch/apply B, while A remains under controlled validity | Serve with limits, alert, and attempt recovery |
| `BLOCKED` | A expired/revoked or no usable secret exists | Reject secret-dependent operations; fail readiness for core capabilities |
| `RECOVERING` | Probing connections with B and swapping resources | Do not report success until B is actually applied |

A network error on secret `GET` is not necessarily a reason to stop the application **immediately** if A still authenticates cleanly and has remaining TTL. However, if the database already rejects A or Vault reports A revoked, continuing to use A only multiplies errors and may breach security policy. Fail-open vs. fail-closed choices must be written into each feature's contract: for example, serving public static data might not depend on DB credentials, whereas a DB-backed API must never return fake success.

Separate **readiness** and **liveness**. Prolonged mandatory secret failures can fail readiness so the load balancer stops sending requests; liveness should fail only if the process cannot self-recover. Repeatedly restarting Pods during a Vault outage can cause login storms or discard still-valid A credentials.

## 5. Two-Phase Secret Application: Validate First, Switch Second

For database credential B, follow these steps:

1. **Receive candidate** from Vault in isolated memory; verify schema, required fields, TTL metadata, and expected secrets engine.
2. **Probe using B** with a short-timeout, least-privilege test connection. If it fails, do not publish B as the active credential.
3. **Prepare new resources**: build a pool or client with B, warm up a few connections, and verify a simple operation.
4. **Cut over at one explicit point**: use an atomic reference or versioned router so new requests go through pool B.
5. **Retire old resources cleanly**: stop routing new requests to pool A, wait for in-flight requests to complete within bounds, and close pool A.
6. **Confirm recovery**: metrics, readiness, health checks, and sanitized status logs—never printing B.

Cutover sequence diagram:

```mermaid
sequenceDiagram
    participant Vault as Vault
    participant Rotate as Rotation listener
    participant Probe as Candidate verifier
    participant Pool as Pool router
    Vault-->>Rotate: Secret B and lease B
    Rotate->>Probe: Validate B and probe connection
    alt B is invalid
        Probe-->>Rotate: REJECTED
        Rotate->>Pool: Keep A if lease A is genuinely still valid
    else B is usable
        Probe-->>Rotate: VERIFIED
        Rotate->>Pool: Route new requests to pool B
        Pool-->>Rotate: COMMITTED
        Rotate->>Pool: Drain/close A per policy
    end
```

Pure Java structure illustrating **validate-then-publish** of an application snapshot; the real connection probe class is implemented by the project:

```java
import java.util.concurrent.atomic.AtomicReference;

record DbCredentials(String username, String password) {}

@FunctionalInterface
interface CandidateVerifier {
    void verify(DbCredentials credentials) throws Exception;
}

final class CredentialGate {
    private final AtomicReference<DbCredentials> active =
            new AtomicReference<>();
    private final CandidateVerifier verifier;

    CredentialGate(CandidateVerifier verifier) {
        this.verifier = verifier;
    }

    // Invoked on an ordered, bounded rotation queue.
    void applyCandidate(DbCredentials candidate) throws Exception {
        if (candidate == null
                || candidate.username() == null
                || candidate.username().isBlank()
                || candidate.password() == null
                || candidate.password().isBlank()) {
            throw new IllegalArgumentException("Invalid Vault credentials");
        }
        verifier.verify(candidate); // Probe downstream before publishing.
        active.set(candidate);
    }

    DbCredentials current() {
        return active.get();
    }
}
```

This code **does not itself rotate HikariCP/connection pools**: `AtomicReference` only swaps the credential holder object, not already-created database connections. In production, the publication point is typically the **new pool/router** after probing B, with draining for A and dedicated TTL tracking. Furthermore, prevent stale events or late retries from overwriting newer credentials: use a sequential queue, generations, or lifecycle fencing. Never treat `lease_id` lexicographic ordering as a reliable timestamp.

**If B is issued after lease A already expired:** never roll back to A just because B fails to connect. Instead, block credential-requiring operations, fix B, or request a new secret per procedure; never reuse revoked credential A.

## 6. Designing Retries by Root Cause

| Error Type | Should You Retry Immediately? | Appropriate Handling |
| --- | --- | --- |
| Timeout, connection error, `502/503` | Retryable with bounds | Exponential backoff + jitter, finite timeout; monitor Vault readiness |
| `429` / rate limit | Wait per server hint when available | Reduce concurrency, honor retry hints, apply backoff |
| `403 permission denied` on secrets path | Do not loop endlessly | Inspect Vault token, policy, mount path, and capabilities |
| `403` due to invalid token | Requires session check | Let `SessionManager`/auth client recover; bound business retries |
| `404` secret or role | Usually routing/config error | Verify mount/path, permissions, and existence; retry only if provisioning lag is known |
| `400` bad request | Do not retry same request | Fix payload, role, or API path |
| HTTP `200` with missing/bad schema | Do not publish candidate | Report data-contract error, investigate issuer |
| B fails DB connection | Retry only if error is confirmed transient | Time-bounded probes; avoid spawning hundreds of broken pools |
| Lease A already revoked | Never continue A | Transition to `BLOCKED`, recover with permitted credentials |

Example application-level retry policy: max 3 attempts, `500ms` base delay, exponential doubling with jitter, total duration within the operation's time budget. **This is a design example**, not a Spring Vault default; adjust to match SLAs and remaining lease time. Retry only transient errors so a single user request never triggers an extended login/secret-issuance cascade.

With `SecretLeaseContainer`, `LeaseStrategy` determines whether **lease state** is retained or dropped after a renewal error:

```java
// Choose one strategy per operational requirement:
container.setLeaseStrategy(LeaseStrategy.dropOnError());
// Or: LeaseStrategy.retainOnError()
// Or: LeaseStrategy.retainOnIoError()
```

`LeaseStrategy.retainOnIoError()` can make sense for transient network errors, but it **does not extend the TTL on Vault**. Keeping lease state inside the container is completely different from the application deciding credential A is still usable. Never build a manual retry loop competing with the scheduler/lease manager without bounding timing, attempts, and concurrency.

## 7. When Failure Ties to the Login Token Rather Than the Secret

`SessionManager` manages the **Vault client token**, while `SecretLeaseContainer` manages **secret leases**. When the root auth token expires or is revoked, leases tied to that token can be revoked by Vault. Using `LifecycleAwareSessionManager` handles renewing or re-logging in with workload identity when appropriate, yet **a new token does not resurrect old leases**.

Example recovery flow:

```text
Kubernetes ServiceAccount JWT
    -> POST /v1/auth/kubernetes/login
    -> Vault token T2
    -> SecretLeaseContainer re-fetches database/creds/orders-readonly
    -> Lease B, credential B
    -> Validate and switch downstream to B
```

Implementers must link the session lifecycle to the secret lifecycle using mechanisms supported by their Spring Vault/Spring Cloud Vault version. `SecretLeaseContainer` exposes `getAuthenticationListener()` and `getAuthenticationErrorListener()` in relevant versions to handle session-change events. When Spring Cloud Vault manages beans automatically, prefer supported configuration over attaching ad-hoc extra listeners.

With an **AppRole Secret ID** that has a TTL or use-count limit, re-login can fail even when Vault is healthy; you must have a mechanism to deliver a new Secret ID. With **AWS IAM/Kubernetes/TLS certs**, verify metadata/JWT/certificate validity and proper role/policy bindings. Never hardcode a static Vault token into an HTTP client to "fix" rotation failures.

## 8. Distinguishing KV v2, Database Credentials, Transit, and PKI

Not every secret type produces leases the same way:

| Service | What Does "New Secret" Mean? | Detection and Failure Recovery |
| --- | --- | --- |
| **Database dynamic credentials** | Vault issues new username/password and new lease | `SecretLeaseContainer` rotating; validate B, refresh connection pool, handle A TTL expiry |
| **KV v2 static secret** | New key/value version written to KV | Re-read exact version/path, check schema/version, atomic apply; KV v2 has no inherent renewable lease |
| **Transit encryption** | Key version in Vault changes when Transit key rotates | App sends data to Transit and handles versioned ciphertexts; never download Transit private keys to swap |
| **PKI certificate** | New certificate issued with X.509 expiry and corresponding private key | Re-issue/swap certificate chain, reload SSLContext/client, verify handshake; `CertificateContainer` in supporting Spring Vault versions |
| **Vault auth credential** | New JWT, Secret ID, IAM credential, or cert for login | Ensure auth client uses fresh credential source; Vault login token has its own lifecycle |

For KV v2, the data read path is `/v1/<mount>/data/<key>`; `data.metadata.version` is the **secret version**, not a database lease TTL. During failure recovery, do not read from the wrong mount or drop the `data.data` wrapper. When applications update KV v2 keys, use CAS where appropriate to avoid overwriting another party's changes.

Transit key rotation usually happens inside Vault; ciphertexts carry a key-version prefix like `vault:v2:...`. If encryption fails due to token/policy/timeout, handle errors at the **Transit API** and design operation idempotency; never treat it as a reason to refresh database passwords.

A PKI certificate can expire even while the Vault token remains valid. If the TLS client has not reloaded the new certificate, replacing files on a volume is insufficient; refresh the SSLContext or client properly. Falling back to an expired or revoked certificate A is not a safe rollback.

## 9. Rotation Failures and Spring Cloud Vault Configuration

Spring Cloud Vault can auto-initialize secret lifecycles for property sources when using Config Data:

```yaml
spring:
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-service
        kubernetes-path: kubernetes
      config:
        lifecycle:
          enabled: true
          expiry-threshold: 45s
          min-renewal: 10s
      database:
        enabled: true
        backend: database
        role: orders-readonly
```

Here `config.lifecycle.*` controls **secret leases**, distinct from `session.lifecycle.*` which controls the **Vault login token**. Both groups must work together without substituting for one another. Depending on Spring Cloud Vault and Spring Vault versions, lifecycle properties may vary; check resolved dependencies and version-specific docs before using in production.

If an app starts with `spring.config.import: vault://` and Vault is unreachable at startup, property source creation can fail **before the application has credentials**. Configuring fail-fast vs. optional import must reflect secret criticality and security goals; **never mark mandatory secrets optional just to let startup succeed** with blank defaults.

Even when `LeaseAwareVaultPropertySource` receives new values, a bean that read `@Value` at startup or a DataSource lacking runtime reconfiguration will not rebuild automatically. The application must implement refresh/rotation logic for the right components. You can use Spring events or `ManagedSecret` in supporting Spring Vault versions to connect new secrets to consumers; still verify downstream genuinely swapped credentials.

## 10. Monitoring and Incident Response

Recommended metrics:

| Metric | Meaning | Security Rule |
| --- | --- | --- |
| `vault_rotation_fetch_success_total` / `failure_total` | Whether Vault can issue new candidates | Classify by approved engine/role |
| `vault_rotation_apply_success_total` / `failure_total` | Whether consumers actually adopted B | Never record plaintext, passwords, or private keys |
| `vault_rotation_seconds_to_expiry` | Remaining time on active credentials | Never use `lease_id` as a label |
| `vault_rotation_candidate_age_seconds` | How long B waited for validate/apply | Detect congested queues |
| `vault_rotation_state` | READY/DEGRADED/BLOCKED/RECOVERING | Low-cardinality metric, no user info exposed |
| `vault_rotation_retry_total` | Whether retries are spiking abnormally | Classify network/auth/policy/schema |
| `database_auth_failures_total` | New or old credentials rejected by DB | Track by service, omit sensitive usernames |

A safe log entry might look like:

```text
component=credential-rotation
engine=database
role=orders-readonly
stage=downstream.probe
outcome=failed
failure_kind=authentication
rotation_state=DEGRADED
attempt=2
```

Never print `data.password`, Vault tokens, ServiceAccount JWTs, AppRole Secret IDs, private keys, or raw responses/events. Log `lease_id` only if operational policy allows and data is vetted; prefer application-specific correlation IDs. Alert when **no valid credentials remain**, when retries exceed thresholds, or when remaining time before expiry drops below expected recovery time.

Runbook when a rotation fails:

1. Identify whether the failure lies in **Vault fetch/renew**, **validation**, **downstream apply**, or **token session**; record status codes and timestamps.
2. Verify whether lease A is still genuinely valid. If not, transition secret-dependent features to `BLOCKED`.
3. Check Vault health, auth mount, secrets engine mount, policies, and TTL; distinguish ACL `403` from invalid tokens.
4. If B was received, check schema, account B's permissions, probe connection, pool/TLS reload, and event ordering.
5. Recover with bounded retries and backoff; avoid mass restarts that wipe useful state.
6. Declare "rotation complete" only once the consumer works with B; observe post-cutover errors and retire old resources per policy.

## 11. Testing Failure Branches

### Mocking Vault and Consumer Independently

With WireMock or a fake Vault HTTP server, stage responses for two credential-fetch cycles:

```text
GET /v1/database/creds/orders-readonly
  -> 200, lease_id=A, lease_duration=300, data.username=A, data.password=fake-A

GET /v1/database/creds/orders-readonly (rotation attempt)
  -> 503 Service Unavailable

GET /v1/database/creds/orders-readonly (valid recovery attempt)
  -> 200, lease_id=B, lease_duration=300, data.username=B, data.password=fake-B
```

In parallel, mock a **database connector**: first B fails login, then B succeeds. In tests, distinguish:

- Whether HTTP Vault returned B;
- Whether B passed validation;
- Which pool/client B was applied to;
- Whether new requests actually traverse pool B;
- Whether credential A is still valid on fallback or already expired.

Merely mocking `VaultOperations.read()` to return B cannot prove the container rotated on schedule. Write a dedicated test exercising `SecretLeaseContainer`, `TaskScheduler`, event order, and renewal/rotation errors. For concurrency, use controllable clocks/schedulers or bounded timeouts to avoid flaky tests.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Startup missing secret | Initial fetch returns `503` | Does not create client with blank credentials; readiness not READY |
| Transient error while A has TTL | B fetch times out; A confirmed still valid | DEGRADED, retain A within bounds; retry with backoff |
| Error when A TTL expired | No B yet; A expired | BLOCKED; stop using A |
| B payload fails schema | Missing password or wrong type | Do not publish B; emit validation error |
| B valid in Vault but DB rejects | Probe B returns authentication error | Do not switch pool to B; govern A by actual validity |
| B valid and DB accepts | Probe succeeds | Route new traffic to B once, then drain A |
| Out-of-order events | B applied, stale callback arrives late | A does not overwrite B |
| Vault `403` due to policy | Token lacks `database/creds/*` permission | Investigate policy; never retry login endlessly |
| Vault login token revoked | Renewal or fetch fails auth | Re-login per workload; old lease does not revive itself |
| Multiple instances rotate concurrently | Multiple pods with separate leases | No cross-sharing bad credentials, no login/fetch storm |
| Shutdown while applying B | Task interrupted mid-prepare/commit | Consumer returns to deterministic state without pool or secret leaks |

### Integration Testing with a Real Vault

In an isolated test environment, enable a database secrets engine, a reasonably short-TTL role, and a least-privilege policy. Test `SecretLeaseContainer` acquiring credentials, connecting to the database, handling transient network failures, expiring lease A, and cutting over to B. Revoke the test Vault token to observe cascading effects on child leases and re-login flows. Ensure all temporary accounts, tokens, leases, and test resources are cleaned up safely. For PKI/certificate tests, also verify the TLS handshake after reload rather than only reading the new cert file.

## 12. Hands-On Exercise

**Context:** the `orders-api` application uses Spring Vault, with Vault database role `orders-readonly` issuing dynamic credentials with a 5-minute TTL. The app uses HikariCP, `SecretLeaseContainer` in rotating mode, and `LifecycleAwareSessionManager` for the Vault login token.

1. Diagram the `READY`, `DEGRADED`, `RECOVERING`, and `BLOCKED` states; define state transitions when fetching B, validation, and DB probing fail.
2. Configure `expiry-threshold=45s`, `min-renewal=10s` and explain why you cannot keep retrying indefinitely once A's TTL expires.
3. Register `LeaseListener` alongside `LeaseErrorListener`; distinguish `SecretLeaseRotatedEvent` from errors caused by the consumer failing to apply B.
4. Write a `CredentialGate` to validate B before publishing and implement a pool router so new requests switch to pool B only after connection probing succeeds.
5. Simulate `503`, `403`, `404`, malformed schema data, and DB authentication failures; test keeping A vs. blocking requests according to real TTL.
6. Add a late-callback test ensuring old credentials never overwrite new credentials.
7. Revoke the Vault token in the test instance, then verify re-login does not automatically resurrect lease A.
8. Design metrics and alerts separating **fetch failure**, **apply failure**, and **credential expired** without logging secret values.

**Completion criteria:** learners handle both fetch failures and apply failures for new secrets; use old credentials only while still valid; perform verified cutovers with bounded retries; keep lease, Vault token, and consumer lifecycles independent; and test both failure and real recovery.

## References

- [Spring Vault — Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — SecretLeaseContainer JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault — Lease events](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [Spring Vault — LeaseStrategy JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/LeaseStrategy.html)
- [Spring Cloud Vault — Common Application Properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html)
- [HashiCorp Vault — Lease concepts](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
