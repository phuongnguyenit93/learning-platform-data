# Testing Token, Lease, and Shutdown Lifecycles After Upgrades

**Chapter:** Upgrade and Compatibility  
**Module:** SPRING_VAULT

## 1. Why a Successful Upgrade Means More Than Starting Up

Java applications integrating **HashiCorp Vault** via `VaultTemplate` / `VaultOperations` need more than a successful API call at startup. They must maintain workload authentication sessions, refresh **Vault client tokens**, renew or rotate **dynamic secrets**, handle token/lease expiration, and **clean up resources properly on shutdown**. After upgrading Spring Vault, Spring Cloud Vault, Spring Boot, the JDK, or the Vault server, an app may build and boot normally while silently losing critical behaviors:

- Tokens obtained at login **never renew**; `403 permission denied` appears only hours later.
- Tokens hit max TTL and **never re-login**, halting all KV/Transit/PKI operations.
- `SecretLeaseContainer` fails to start, registers listeners too late, or misses credential events.
- Leases renew, yet the application **never applies new credentials** after rotation.
- Shutdown calls `stop()` instead of `destroy()`, leaving leases active until expiry.
- The token is revoked before leases are cleaned up, causing lease revocations to fail during context close.
- Graceful shutdown lacks time to drain HTTP/DB connections or hits `SIGKILL` before cleanup runs.
- An old Pod during a rolling upgrade revokes credentials **shared with a new Pod**, breaking traffic mid-rollout.

This lesson focuses on **“Testing Token, Lease, and Shutdown Lifecycles After Upgrades”** in SPRING_VAULT, tying together workload authentication and ACLs, KV, tokens/leases, Transit, PKI, error handling, monitoring, and integration testing.

**Post-upgrade definition of done:** the candidate release must uphold authentication, renew/re-login, secret issuance/rotation, authorization, and cleanup contracts; the system must meet operational requirements during rollouts and **never leak or prematurely revoke resources**.

### Learning Objectives

1. Build a compatibility matrix and “golden contract” for tokens, leases, and shutdown before and after upgrades.
2. Distinguish responsibilities across `LifecycleAwareSessionManager`, `SecretLeaseContainer`, `ClientAuthentication`, and application code.
3. Verify token renewal, re-login, and shutdown revocation—including token types that must not auto-revoke.
4. Test lease renewal/rotation/revocation and detect when consumers keep using stale credentials.
5. Verify shutdown ordering in Spring Boot/Kubernetes, behavior under network drops, and `SIGKILL`.
6. Design canary rollouts, rollbacks, fault injection, and secret-safe acceptance evidence.

## 2. Scoping Changes Before Upgrading

Never upgrade a single version in isolation and assume everything stays compatible. The real dependency path spans:

```mermaid
flowchart LR
    J["JDK / Spring Framework"] --> S["Spring Vault core"]
    B["Spring Boot"] --> C["Spring Cloud Vault"]
    C --> S
    V["Vault server and engine plugins"] --> H["HTTP API / tokens / leases"]
    S --> H
    K["Kubernetes / Agent / Proxy"] --> A["Workload auth + shutdown"]
    A --> H
    H --> D["Application<br/>KV / DB / Transit / PKI"]
```

### 2.1. Recording the Actual Version Matrix

| Component | Baseline Details | Target Details | Likely Impact |
| --- | --- | --- | --- |
| JDK | Runtime and bytecode target | Target runtime and compile target | TLS providers, truststores, scheduling, runtime compatibility |
| Spring Boot | Version, Actuator, graceful shutdown | Selected version | Bean lifecycle, readiness, context close timeouts |
| Spring Cloud release train | Actual BOM | BOM compatible with new Spring Boot | Vault auto-config, property sources, lease lifecycle |
| Spring Vault | Actual `spring-vault-core` | Version via BOM/dependency tree | `SessionManager`, listeners, APIs, HTTP serialization |
| Jackson/HTTP stack | Jackson 2/3, RestTemplate/RestClient, HTTP client | Resolved dependencies | Request/response mapping, HTTP errors, nullability behavior |
| Vault server | Version and HA topology | Post-upgrade version and topology | Token/lease endpoints, PKI issuers, KV/Transit, standby routing |
| Vault auth | AppRole/Kubernetes/IAM, token policies | Matching roles, bindings, policies | Service/batch tokens, TTL, re-login, renewability |
| Secrets engines | Mount, version, role, TTL | New mount/plugin/config | KV v2 routes, DB leases, PKI/Transit formats |
| Runtime | Kubernetes termination grace, probes, Agent/Proxy | New rollout parameters | Instance shutdown and revocation timing |

**Principle:** if the project uses Spring Cloud Vault, prefer the **Spring Cloud BOM compatible** with Spring Boot and let it manage Spring Vault; avoid forcing `spring-vault-core` off the release train without compelling justification and full testing.

For example, at the time of writing (November 2026), Spring Cloud **2026.0.0** shipped with Spring Cloud Vault **5.1.0**, integrating Spring Vault **4.1.0**; Spring Vault 4.x targets Spring Framework **7** and introduces JSON/HTTP stack changes compared to 3.x. These are **reference milestones**, not a mandate that every project jump straight to those exact versions. Always check the compatibility matrix and resolved dependencies for **your selected release** before testing.

### 2.2. Specific Changes to Cover in Regression Tests

- `SessionManager` and `ClientAuthentication` interfaces/constructors, configs, and authentication events.
- Token types: `VaultToken`, `LoginToken`, service tokens vs. batch tokens; `lookup-self`/`renew-self` permissions.
- Lease events: `SecretLeaseCreatedEvent`, `AfterSecretLeaseRenewedEvent`, `SecretLeaseRotatedEvent`, `SecretLeaseErrorEvent`, `BeforeSecretLeaseRevocationEvent`, and `AfterSecretLeaseRevocationEvent`.
- Renew/expiry thresholds and schedulers. Legacy thresholds can cause short-TTL test leases to “rotate immediately” after version bumps.
- Spring Cloud Vault properties: `spring.config.import`, fail-fast, auth method, lease lifecycle, and `VaultHealthIndicator`.
- Spring Boot graceful shutdown, `SmartLifecycle` phases, and Kubernetes `terminationGracePeriodSeconds`.
- KV v2, Transit, PKI/issuer, and lease endpoints whose response shapes or HTTP statuses shifted across Vault server versions.

Instead of reading API docs alone, maintain a **test suite runnable against both baseline and candidate**, using stable fixtures to compare behavior directly.

## 3. Three Independent Lifecycles with Cascading Effects

| Object | Typical Owner | Impact on Expiry / Close |
| --- | --- | --- |
| **Login/client token** | `LifecycleAwareSessionManager`, Agent Auto-Auth, or Proxy | New Vault requests fail; revoking a token can cascade-revoke child tokens/leases |
| **Dynamic secret lease** | `SecretLeaseContainer` / engine + consumer | DB credentials revoked/expired; pool must rotate and swap connections |
| **App and consumers** | Spring Boot, HTTP server, `DataSource`, TLS listener | Close HTTP/DB connections, stop accepting traffic, clean up tokens/leases |
| **PKI certificate validity** | Certificate lifecycle / app TLS reload | Certificates expire independently of whether the login token is still valid |
| **KV static secrets** | KV version/freshness + app | No dynamic lease to renew automatically; needs separate refresh/reload |
| **Transit keys** | Vault Transit engine | Internal key rotation; app uses APIs rather than holding Transit private keys |

```mermaid
sequenceDiagram
    participant J as Java workload
    participant S as SessionManager
    participant V as Vault
    participant L as SecretLeaseContainer
    participant D as DB consumer

    J->>S: Request session token
    S->>V: Login (AppRole/Kubernetes)
    V-->>S: LoginToken + TTL + policies
    J->>L: Request dynamic secret
    L->>V: GET database/creds/orders-test
    V-->>L: Credential A + lease A
    L-->>D: Created event / credential A
    D->>D: Apply A, create pool/connections
    S->>V: Renew token or re-login
    L->>V: Renew lease / issue B per policy
    V-->>L: New TTL or credential B
    L-->>D: Renew event or rotated event
    D->>D: If B, verify then swap consumer
```

**Do not conflate:**

- **Token renewal** extends the session token's lifetime without necessarily changing its token value.
- **Token re-login** acquires a new login token when the old one can no longer renew. Leases tied to the old session may be revoked when that old session expires or is revoked.
- **Lease renewal** extends the lease itself, typically **without** changing username/password.
- **Secret rotation** issues fresh secret material, usually with a new lease; the app benefits only once the consumer applies it.
- **Shutdown** can request token and lease revocation where permitted, yet **cannot guarantee cleanup if the process is killed abruptly**.

## 4. Token Lifecycle in Spring Vault: What to Verify

`LifecycleAwareSessionManager` manages Vault tokens for lifecycle-aware sessions. It looks up token metadata, schedules renewals, re-authenticates when needed, emits authentication events, and participates in Spring context shutdown.

### 4.1. `VaultToken` Differs from `LoginToken`

| Token Source | Common Pattern | Behavior Tests Must Verify |
| --- | --- | --- |
| `TokenAuthentication` with externally supplied token | Returns `VaultToken`; not owned by the app by default | May self-lookup/renew per config; **must not auto-revoke** external tokens on close |
| AppRole/Kubernetes/IAM login creating lifecycle tokens | Returns `LoginToken` | Renews/re-logins; session manager **revokes owned login tokens** of supported types on shutdown |
| Batch tokens | Renewal/revocation limits differ from service tokens | Never assert “every token can be revoked”; inspect actual token type and TTL |
| Tokens managed by Vault Agent/Proxy | Agent/Proxy owns authentication and tokens | Test shutdown on the **Agent/Proxy**, not by blaming Spring `authentication=NONE` |

Per the Spring Vault Javadoc, `LifecycleAwareSessionManager` implements `destroy()` and revokes **service-type `LoginToken`s** issued by supported login methods. A `VaultToken` from `TokenAuthentication` can be looked up/renewed, yet is not automatically revoked on shutdown like an owned `LoginToken`. Therefore, **never use a static token** to “prove shutdown revokes tokens”, and never revoke production tokens by closing test contexts.

### 4.2. Mandatory Token Scenarios After Upgrading

1. **Login:** use a dedicated workload identity and confirm authorized KV/Transit/PKI calls succeed post-login; HTTP 200 on `/sys/health` is insufficient.
2. **Renew:** with a renewable service token, verify renewal calls occur, post-renew TTL grows reasonably, and business calls keep working. Do not require the token value itself to change on every renewal.
3. **Terminal TTL / re-login:** once a token exhausts policy renew limits, verify a new login token is obtained and the client stays functional—do not check scheduler ticks alone.
4. **Network loss during renewal:** inject timeouts/503s and confirm error events, bounded backoff, and recovery without minting token storms.
5. **403 from policy vs. revoked token:** separate authorization errors from network timeouts without infinite retries or root-token fallbacks.
6. **Graceful context close:** login tokens **owned by the session manager** are revoked when token type permits; externally provided static tokens are not revoked.
7. **`SIGKILL`/crash:** `destroy()` is not guaranteed to run; Vault token/lease TTLs and server cleanup remain the safety net.

Some versions expose `renewToken()` and `revoke()` on `LifecycleAwareSessionManager`, yet **never call `revoke()` inside business requests** just to force a re-login. Doing so can invalidate associated leases and disrupt connection pools. Verify exact version behavior in tests rather than acting on shared tokens.

## 5. Token–Lease Relationship: Tests Must Cover Both

Vault links leases to the tokens that created them. When a **token is revoked or expires**, its child leases can be revoked by Vault. In parent–child token trees, revoking a parent token cascades to child tokens and their leases by default, unless special orphan/batch configs apply.

**Shutdown consequence:** if the Java session revokes the login token **before** `SecretLeaseContainer` finishes cleanup, individual lease-revocation calls may see `403` or find the lease already gone. That does not necessarily indicate a lease leak, yet tests must distinguish **cascade-revoked leases** from **failed cleanup**.

**Rolling-deploy consequence:** never share a parent token and let an old Pod revoke it on shutdown if new Pods or other workloads depend on that token tree or its leases. Give each Pod independent identities/sessions or isolated credential issuance, and test actual dependencies.

### 5.1. Choosing Test Evidence Instead of Logging Tokens

- **Inspecting tokens:** use a test operator identity authorized to look up the **test token accessor** or an allowlisted test endpoint; never print raw tokens.
- **Inspecting leases:** use lease IDs created strictly inside the test with a test operator holding `sys/leases/lookup`; never run prefix revocations on shared environments.
- **Audits:** correlate safe operation names, timestamps, and request correlation IDs without dumping `VaultResponse` secret fields.
- **Consumers:** after revoking the test lease, attempt a **new DB connection** with the old credentials per plugin contract; already-open connections may not close instantaneously.
- **Ambiguous outcomes:** network failures during revocation leave state uncertain; re-check Vault directly rather than assuming “revoked”.

Checking `token TTL = 0` in app logs is never enough: the client might cache an old copy, the token/lease might have been invalidated early, or lookup APIs might need different rights.

## 6. `SecretLeaseContainer`: `stop()` Differs from `destroy()`

This is one of the most important contracts in upgrade testing.

| Action | Spring Vault Contract | What to Test |
| --- | --- | --- |
| `start()` | Starts fetching secrets/leases, scheduling renewals/rotations, and emitting events | Register listeners before startup so initial events are never missed |
| `stop()` | **Stops renewals/rotations and event emission**; **does not expire or revoke active leases** | After `stop()`, scheduler jobs stop while leases still exist in Vault |
| `destroy()` | Shuts down container, halts renewals, and **revokes container-managed leases** | Vault shows leases revoked/gone when endpoint and ACLs are reachable |
| `requestRenewableSecret(path)` | Registers a renewable secret | Maintains valid lease without needlessly issuing new secrets instead of renewing |
| `requestRotatingSecret(path)` | Registers a rotating secret | When B is needed, rotation event fires and **consumer applies B** |

**Never treat `stop()` as a synonym for cleanup.** `stop()` pauses lifecycle work without revoking leases. `destroy()` is designed to revoke leases, yet **cannot guarantee server delivery** if the network/Vault fails or the process receives `SIGKILL`. After upgrading, verify this contract on the exact target library version.

### 6.1. Renew/Expiry Thresholds

`SecretLeaseContainer` uses an expiry threshold and minimum renewal period. Current docs describe typical defaults around **1 minute before expiry** and **10 seconds minimum renewal**, though settings vary by version and configuration. For test leases with 10–15s TTLs, renewals may trigger early or treat the lease as immediately near expiry.

When upgrading, compare:

- Actual duration returned by Vault, not just requested TTL.
- Actual renew/rotate timestamps from `TaskScheduler` and configured thresholds.
- Whether **thundering herds** occur when multiple Pods refresh secrets concurrently.
- Out-of-order or duplicate events caused by two containers registering the same path.
- Behavior across auth token re-login: does `SecretLeaseContainer` keep operating cleanly on the new session?

Never write integration tests that “sleep 60 seconds and assert” with unfixed clocks/TTLs. Use deadline-bounded polling and thresholds aligned with your test fixtures.

## 7. Lease Events: Verify Both Signals and Final State

Common events:

| Event | Meaning | Additional Assertion Needed |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret issued | Consumer validated and applied initial credentials |
| `AfterSecretLeaseRenewedEvent` | Lease renewed | New TTL valid, consumer stays healthy, not misread as a new password |
| `SecretLeaseRotatedEvent` | New secret issued on rotation | Candidate opens a new DB connection; active consumer swapped |
| `SecretLeaseErrorEvent` | Vault/I/O error during lease handling | Does not report false success; readiness/fallback follows policy |
| `BeforeSecretLeaseRevocationEvent` | Before revocation | Consumer stages drain/resource close cleanly |
| `AfterSecretLeaseRevocationEvent` | Lifecycle revocation executed | Verify revocation on Vault backend; do not trust the event alone |

`SecretLeaseRotatedEvent` subclasses `SecretLeaseCreatedEvent`; listeners should check `Rotated` before `Created`. A single “rotated” log line does not prove HikariCP or an HTTP client actually uses the new secret.

**Acceptance sequence example:**

```mermaid
sequenceDiagram
    participant V as Vault
    participant L as LeaseContainer
    participant C as Consumer
    participant D as PostgreSQL

    V-->>L: Credential B + lease B
    L-->>C: SecretLeaseRotatedEvent(B)
    C->>D: Open new connection with B
    D-->>C: SELECT current_user = B
    C->>C: Atomic swap active pool A -> B
    C-->>L: APPLIED(B)
    Note over C,D: Drain old connections within deadline
    L->>V: Clean up lease A per lifecycle
```

At `T_applied`, tests must run a query **through the active serving pool/consumer**, not just via standalone `DriverManager` (which only proves B is valid, not that the pool reloaded).

## 8. Preparing an Upgrade Test Environment

Use a **dedicated dev/test Vault**; never test token/lease revocation against production or a Vault shared across teams. Minimum setup:

```text
JUnit/Testcontainers or isolated test environment
├─ Vault (baseline or target version)
│  ├─ auth/approle or auth/kubernetes (test workload)
│  ├─ database/creds/orders-test (dynamic lease)
│  ├─ secret/data/apps/orders (KV v2)
│  └─ transit/encrypt/payments-test (optional)
├─ Dedicated test PostgreSQL (Vault creates DB users)
├─ Baseline Java app and candidate Java app
└─ Test operator identity: lookup/revoke test tokens and leases only
```

**Separate at least two identities:**

1. **Operator/fixture identity**: enables engines, creates roles, tunes TTLs, inspects accessors, and revokes **test resources only**.
2. **Workload identity**: holds only the permissions granted to the real app—no unnecessary `root`/`sudo`.

Illustrative policy:

```hcl
path "database/creds/orders-test" {
  capabilities = ["read"]
}

path "secret/data/apps/orders" {
  capabilities = ["read"]
}

path "transit/encrypt/payments-test" {
  capabilities = ["update"]
}

# Self-renewal rights depend on the auth method,
# lease endpoints, and exact Vault policies under test.
# Never grant wildcard sys/leases/* or auth/token/* to workloads.
```

To test shutdown **revoking a login token**, use an auth method that **issues an owned service `LoginToken`** verifiable by the test operator. When passing a static token via `TokenAuthentication`, verify Spring Vault **does not revoke that static token**.

### 8.1. State to Capture Before Closing the Context

Tests need safe correlation data without logging secrets:

- App build/version, Spring Vault version, and Vault server version.
- Vault-issued `token accessor` or safe test identifier stored only in protected fixture memory; **never** publish raw tokens.
- Test credential `lease_id`, actual TTL, `renewable` flag, and issue/renew/rotate timestamps.
- **Application-defined** generation ID containing no credentials.
- Consumer state: whether new connections open, actual DB principal, and certificate served by the TLS listener.
- Request/event timestamps, error categories, and shutdown ordering.
- Fixed resource/role names and paths; avoid dynamic paths, usernames/passwords, or secrets in metric labels.

When verifying via Vault CLI, run **only as the test operator** on test resources:

```bash
# ACCESSOR and LEASE_ID are test-fixture placeholders.
vault token lookup -accessor "<ACCESSOR>"
vault lease lookup "<LEASE_ID>"

# After test workload shutdown: lookup should show
# the token/lease is revoked or no longer exists per API/version.
```

Never print/push `vault token lookup -format=json` into public logs without redacting sensitive fields. Never run `vault token revoke -self` with the test operator token, and **never** run `vault lease revoke -prefix database/`.

## 9. Pre- and Post-Upgrade Regression Test Matrix

| ID | Scenario | Evidence Required in Both Old and New Builds | Priority |
| --- | --- | --- | --- |
| **T01** | Initial AppRole/Kubernetes login | Workload gets valid token and calls authorized APIs | P0 |
| **T02** | Service token renewal | Post-renew TTL valid with zero request disruption | P0 |
| **T03** | Token hits terminal TTL | Re-login succeeds; consumer keeps receiving valid secrets | P0 |
| **T04** | Token revoked at runtime | Session detects auth failure, re-logins per method, no infinite retries | P0 |
| **T05** | External static token | Not auto-revoked by `LifecycleAwareSessionManager` on context close | P0 |
| **T06** | App-owned service `LoginToken` | Revoked on graceful shutdown when auth method/type supports it | P0 |
| **T07** | Initial dynamic secret issue | Real lease ID/TTL returned; consumer opens DB connection | P0 |
| **T08** | Lease renewal | Updated TTL verified; not misclassified as rotation | P0 |
| **T09** | Lease rotation | New credential B applied by consumer; new DB queries succeed | P0 |
| **T10** | `SecretLeaseContainer.stop()` | Renew/rotation stops while **lease remains active** | P0 |
| **T11** | `SecretLeaseContainer.destroy()` | Attempts revocation of container-managed leases; confirmed on server/backend | P0 |
| **T12** | App context close | Consumer drain, lease cleanup, and session cleanup observed in order | P0 |
| **T13** | Network timeout during revoke/close | Uncertain cleanup flagged explicitly; never reports false success | P0 |
| **T14** | `SIGKILL` or grace-period expiry | Does not rely on `@PreDestroy`; risk bounded by TTL and ops | P0 |
| **T15** | Rolling upgrade across 2 instances | Shutting down old Pod does not invalidate new Pod's token/lease | P0 |
| **T16** | Spring Cloud Vault property source | Config/KV v2 retains exact data/versions post-boot | P1 |
| **T17** | Transit/PKI API smoke test | Operations match ACLs/formats; cert chains/ciphertexts obey contract | P1 |
| **T18** | Re-login during Vault HA failover | No login/lease storm; recovers within SLO | P1 |
| **T19** | Shutdown with in-flight DB pool work | In-flight requests finish or time out within deadline; no new work on revoked creds | P0 |
| **T20** | Rollback candidate to baseline | Never reuses revoked tokens/leases; rollback causes no error storm | P0 |

Not every test belongs in the unit suite. Split into **unit contracts**, **Vault/DB integration**, **rolling-deployment tests**, and **chaos/fault injection**. Many shutdown bugs appear only when a Spring context closes or a Pod receives a real `SIGTERM`; mocks alone miss them.

## 10. Testing Token Lifecycle: Observe Behavior, Not Just `getSessionToken()`

### 10.1. Testing Renew and Re-Login

Using a test auth role with a short TTL sufficient for scheduler execution:

1. Boot the app with a real configured `LifecycleAwareSessionManager` and `ClientAuthentication`.
2. Perform initial login, recording the **token accessor** and Vault-returned TTL in the test operator—never log the token value.
3. Read a test KV entry via `VaultOperations` with a least-privilege policy.
4. Wait through the renewal threshold and inspect **Vault audit/lookup TTL**, not just a simulated Java clock.
5. Exceed max renewal / max TTL in a fitting scenario and observe re-login plus continued KV reads.
6. Briefly drop Vault connectivity during renewal; verify error events and that login/retry counts stay bounded.
7. On shutdown, **verify whether the owned token** stays valid or revokes per token type without ever revoking the operator token.

Do not assert that “every renewal must issue a new token string”. A renewable token can keep the same accessor/value while extending its TTL; **re-login** is what yields a new token. Renewal and periodic limits are governed by the Vault auth role.

### 10.2. Static and Batch Tokens: Negative Cases

Write a test using `TokenAuthentication` with a **static test token** supplied by the fixture/operator. After closing the context, verify the token remains valid **until TTL expires or the operator revokes it**. That is the intended contract—not a leak—because the session manager does not own that token.

For batch tokens, test the exact renew/revoke/TTL behaviors supported by your Vault version and policy, and **never write tests** assuming batch tokens behave like service tokens. To verify shutdown revocation, use an owned service `LoginToken` from an auth method documented to issue owned tokens.

### 10.3. Losing Authentication Listeners After Upgrading

`SecretLeaseContainer` exposes `getAuthenticationListener()` and `getAuthenticationErrorListener()` to bridge session events into the lease lifecycle in supported versions. If your project wires `SessionManager`/`SecretLeaseContainer` manually, verify that wiring still holds after upgrading—especially during re-login. With Spring Cloud Vault auto-configuration, avoid creating a parallel manually managed container for the same path that renews/rotates twice.

**Always register listeners before the container starts**; initial events can fire early once beans initialize under `AbstractVaultConfiguration` or Spring Cloud Vault auto-config.

## 11. Testing Lease Lifecycle: Renew, Rotation, Revocation, and Source of Truth

### 11.1. Reading Dynamic Credentials and Metadata Accurately

~~~java
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class TestCredentialReader {

    private final VaultOperations vault;

    public TestCredentialReader(VaultOperations vault) {
        this.vault = vault;
    }

    public LeaseRecord obtain() {
        VaultResponse response =
            vault.read("database/creds/orders-test");

        if (response == null) {
            throw new IllegalStateException(
                "No test credential returned by Vault");
        }

        Map<String, Object> body = response.getRequiredData();
        Object username = body.get("username");
        Object password = body.get("password");

        if (!(username instanceof String u) || u.isBlank()
                || !(password instanceof String p) || p.isBlank()
                || response.getLeaseId() == null
                || response.getLeaseDuration() <= 0) {
            throw new IllegalStateException(
                "Unexpected dynamic secret response");
        }

        // Never log the record or embed the password in assertion messages.
        return new LeaseRecord(
            u, p,
            response.getLeaseId(),
            response.getLeaseDuration(),
            response.isRenewable());
    }

    public record LeaseRecord(
        String username,
        String password,
        String leaseId,
        long ttlSeconds,
        boolean renewable) {}
}
~~~

Java 17+ is required for `record` and pattern-matching `instanceof`. A `record`'s default `toString()` includes `password`—**never print the record**. Each `GET database/creds/orders-test` call can mint **a new account and lease**, so never poll this endpoint as a liveness check.

### 11.2. Renewal Is Not Rotation

When `renewable == true`, trigger renewal via the **app's lease manager** or the test operator with the exact lease ID. Verify TTL via `vault lease lookup`; never assert “renew 60s gives exact TTL 60” due to max TTL caps, clock skew, and network latency.

After successful renewal:

- Username/password **do not change** merely because the lease extended.
- The active DB pool can still open new connections within the lease lifetime.
- `AfterSecretLeaseRenewedEvent` is never handled as `SecretLeaseRotatedEvent`.
- Do not expect a Spring event if an **external operator** renewed the lease via CLI; Spring events reflect container-driven actions.

### 11.3. Rotation Must Reach the Consumer End-to-End

With a test role configured so TTL/max TTL triggers rotation within your test deadline:

1. Acquire credential A and open DB connections through the consumer.
2. Observe the rotation event to B; **do not stop at asserting the event**.
3. Build candidate connection pool / DB client B, open a fresh physical connection, and verify `SELECT current_user`.
4. Atomically swap the active consumer once B passes, then call a business endpoint and confirm it uses the swapped consumer.
5. Drain pool A within a deadline; avoid closing mid-transaction when policy allows draining.
6. Revoke lease A (if permitted by policy) and verify new DB logins using A are rejected once the backend enforces revocation.
7. Confirm B keeps serving without minting a third lease from uncontrolled retries.

**Prove L1 → L2 → L3:** Vault issues lease B → Spring receives/publishes B → application consumer actively uses B. Run this test on **both pre- and post-upgrade builds**, comparing latency and rotation counts.

## 12. Testing Shutdown: Stop Traffic Before Revoking Credentials

### 12.1. Sound Operational Ordering

```mermaid
flowchart TD
    A["Receive SIGTERM / close context"] --> B["Readiness REFUSING_TRAFFIC<br/>stop accepting new requests"]
    B --> C["Drain in-flight requests<br/>and DB/Transit work"]
    C --> D["Close consumers / connection pools<br/>no new sessions opened"]
    D --> E["SecretLeaseContainer.destroy()<br/>stop renewals + revoke leases"]
    E --> F["LifecycleAwareSessionManager.destroy()<br/>revoke owned service LoginToken"]
    F --> G["Close HTTP clients / schedulers<br/>and exit process"]
```

This is the **target application sequence**, not a promise Spring always invokes every callback in that exact order by default. The framework relies on `SmartLifecycle` phases, `DisposableBean`, and context close; actual ordering depends on bean wiring, dependencies, web servers, schedulers, HTTP clients, and processing time. Tests must **capture shutdown traces** and verify critical resources stay available until their cleanup step runs.

**Why leases before tokens?** Revoking the login token first can cause Vault to revoke child leases while also causing explicit lease-cleanup calls using that token to fail for lack of permissions. If explicit lease revocation is required, keep the session valid until lease cleanup finishes. Stay accurate in analysis: if token revocation cascade-revoked the lease first, there may be no leak, yet the audit/observability timeline will differ.

**Why consumers before leases?** Revoking DB credentials while pools still open new connections breaks in-flight requests. Stop incoming traffic and drain first, then revoke credentials. However, tight shutdown deadlines may force prioritizing security over continuity; define and test that policy explicitly.

### 12.2. `stop()` vs. `destroy()` in Test Teardown

For a **container created manually by an integration test**:

```java
import org.springframework.vault.core.lease.SecretLeaseContainer;

// Snippet illustrates lifecycle only and requires test Vault permissions.
void releaseManuallyOwnedContainer(
        SecretLeaseContainer container) throws Exception {

    // stop(): stops renewal/rotation schedules; DOES NOT revoke active leases.
    container.stop();

    // destroy(): shuts down completely and attempts to revoke managed leases.
    container.destroy();
}
```

**Never call `destroy()` manually on a bean managed by the Spring Context** just because it appears in the Javadoc; doing so causes double cleanup or alters callback ordering. For Spring-managed beans, test **`context.close()`** and confirm Spring invokes cleanup cleanly. When the test owns the container directly, call `destroy()` in `finally` to clean up test resources.

Split into two tests:
- `stopContract`: call `stop()`, then check via test operator that the lease remains active (until TTL expires); never equate “not running” with “lease revoked”.
- `destroyContract`: call `destroy()` with Vault reachable and proper permissions, wait for Vault to show the lease revoked, and confirm the database rejects **new connections** with credential A per backend contract.

### 12.3. `LifecycleAwareSessionManager` Shutdown

`LifecycleAwareSessionManager` implements `DisposableBean` and exposes `destroy()`. When Spring-managed, closing the context triggers its destroy callback. For an **app-owned service `LoginToken`**, the session manager revokes the token on shutdown. For a **static `VaultToken` from `TokenAuthentication`**, Spring Vault does not revoke it automatically.

Never use `token.getToken()` or log raw tokens to verify shutdown. Use the **accessor** in a dedicated operator fixture or a test endpoint authorized to inspect token/lease status.

A shutdown test passes only when all four hold:
1. **Consumers** open no new requests/connections after draining.
2. **Leases** are revoked when the container owns cleanup and Vault is reachable, or flagged uncertain if connectivity fails.
3. **Owned service tokens** are revoked when the session manager closes; static tokens are left untouched.
4. **No** renew/re-login/rotation tasks keep running after context close.

## 13. Spring Boot Graceful Shutdown and Kubernetes Termination

With Spring Boot graceful shutdown enabled, the server stops accepting new requests and allows in-flight requests to finish within a **grace period**. Modern Spring Boot uses `spring.lifecycle.timeout-per-shutdown-phase` to bound each `SmartLifecycle` phase; graceful shutdown defaults vary by generation/version, so configure and test them explicitly during upgrades:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  endpoint:
    health:
      probes:
        enabled: true
```

**Liveness** must not flip DOWN solely because Vault experiences a brief blip. **Readiness** must stop accepting traffic when the Pod is shutting down or when the workload cannot perform essential functions. Spring Boot availability/readiness transitions to `REFUSING_TRAFFIC` when graceful shutdown begins; HTTP probe responses can be affected once the web server stops accepting new connections.

Kubernetes example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels: { app: orders-api }
  template:
    metadata:
      labels: { app: orders-api }
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api:candidate
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
```

**`terminationGracePeriodSeconds` must cover `preStop` + graceful drain + cleanup + safety margin.** Kubernetes sends `SIGTERM` at container shutdown and `SIGKILL` once the grace period expires; `SIGKILL` skips all Java shutdown hooks. With Service/LB routing, propagation delays occur before the Pod leaves endpoint slices. Use `preStop` deliberately if needed, rather than adding arbitrary sleeps without measuring actual propagation.

If graceful draining eats the entire grace period and leaves **zero time** for lease/token revocation, upgrade tests must catch and tune those timeouts; never treat “HTTP 200 prior to shutdown” as sufficient.

### A Measurable Timeline

```text
T0  : SIGTERM / rolling shutdown starts
T1  : readiness REFUSING_TRAFFIC, stops accepting new requests
T2  : last in-flight request completes or hits bounded timeout
T3  : DataSource/consumers stop opening new connections
T4  : lease container destroy + revocation succeeds
T5  : session manager destroy + token revocation succeeds
T6  : process exits 0 (before grace period expires)
```

**Evidence:** timeline records **non-sensitive** timestamps and correlation IDs; test operator verifies token/lease lookup; test DB rejects old credentials for new connections; no background threads keep fetching secrets after T6.

## 14. Unit Testing Cleanup Order: Easy to Write, Not a Substitute for Integration Tests

Introduce a small orchestration layer to test that **consumers drain before credentials revoke**, decoupled from concrete Spring Vault implementations. This tests application-level ordering; it does not prove Vault executed real revocations.

```java
import java.util.Objects;

public final class ShutdownWorkflow {

    private final Runnable refuseNewTraffic;
    private final Runnable drainConsumers;
    private final Runnable revokeLeases;
    private final Runnable releaseOwnedSession;

    public ShutdownWorkflow(
            Runnable refuseNewTraffic,
            Runnable drainConsumers,
            Runnable revokeLeases,
            Runnable releaseOwnedSession) {

        this.refuseNewTraffic =
            Objects.requireNonNull(refuseNewTraffic);
        this.drainConsumers =
            Objects.requireNonNull(drainConsumers);
        this.revokeLeases =
            Objects.requireNonNull(revokeLeases);
        this.releaseOwnedSession =
            Objects.requireNonNull(releaseOwnedSession);
    }

    public void execute() {
        refuseNewTraffic.run();
        drainConsumers.run();
        try {
            revokeLeases.run();
        } finally {
            releaseOwnedSession.run();
        }
    }
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShutdownWorkflowTest {

    @Test
    void cleansLeasesBeforeReleasingSession() {
        List<String> steps = new ArrayList<>();

        ShutdownWorkflow flow = new ShutdownWorkflow(
            () -> steps.add("not-ready"),
            () -> steps.add("drained"),
            () -> steps.add("lease-revoked"),
            () -> steps.add("session-released"));

        flow.execute();

        assertEquals(
            List.of("not-ready", "drained",
                "lease-revoked", "session-released"),
            steps);
    }

    @Test
    void stillReleasesSessionIfLeaseCleanupFails() {
        List<String> steps = new ArrayList<>();

        ShutdownWorkflow flow = new ShutdownWorkflow(
            () -> steps.add("not-ready"),
            () -> steps.add("drained"),
            () -> {
                throw new IllegalStateException("Vault unavailable");
            },
            () -> steps.add("session-released"));

        assertThrows(IllegalStateException.class, flow::execute);
        assertEquals(
            List.of("not-ready", "drained", "session-released"),
            steps);
    }
}
```

**Limitation:** the four `Runnable`s are **illustrative orchestration only**. Spring-managed `SecretLeaseContainer` and `LifecycleAwareSessionManager` already participate in Spring lifecycle; never add beans that invoke `destroy()` twice. To prove real shutdown ordering, test a real context/Pod and trace events/operations; adjust ordering via `SmartLifecycle` phases, dependencies, and resource ownership matching your Spring version.

## 15. Context-Close Integration Tests: Real Vault and Database

An end-to-end test should:

1. Boot a **dedicated test context** with `ClientAuthentication` for the test auth role, `LifecycleAwareSessionManager`, and a context-managed `SecretLeaseContainer`.
2. Obtain DB credential A with a real lease ID; open connections through the app consumer.
3. Have the test operator capture the accessor of the **owned service token** and lease ID A in test memory.
4. Wait for readiness and execute a small DB query confirming A is in use.
5. Call `ConfigurableApplicationContext.close()` or send `SIGTERM` to the test process; **never** invoke both manual `destroy()` and `context.close()`.
6. Poll with a deadline to confirm renewals/rotations stop and both lease and token are revoked per contract when Vault is reachable.
7. Attempt a **new** connection to the test database with credential A to verify backend enforcement within expected latency.
8. Verify unrelated tokens (test operator, Pod B leases, other resources) remain untouched.

### 15.1. JUnit Harness for a Test-Owned Context

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.awaitility.Awaitility;
import org.springframework.context.ConfigurableApplicationContext;

class VaultShutdownIT {

    @Test
    void closeMustCleanupOnlyItsOwnedResources() {
        // Test fixture must start isolated Vault + PostgreSQL and AppContext.
        // The following helpers belong to the project's test harness,
        // not APIs shipped by Spring Vault:
        TestEnvironment env = TestEnvironment.startIsolated();

        try {
            ConfigurableApplicationContext app = env.startWorkload();

            String tokenAccessor = env.ownedTokenAccessor(app);
            String leaseId = env.issuedLeaseId(app);

            env.assertConsumerCanOpenDatabaseConnection(app);

            app.close(); // Spring drives bean lifecycles.

            Awaitility.await().atMost(Duration.ofSeconds(20))
                .untilAsserted(() -> {
                    assertFalse(env.operatorTokenExists(tokenAccessor));
                    assertFalse(env.operatorLeaseExists(leaseId));
                });

            env.assertUnrelatedWorkloadStillWorks();
        } finally {
            env.close(); // Clean up test-fixture resources.
        }
    }

    // TestEnvironment is an abstraction implemented in the test suite.
}
```

**Do not copy this snippet expecting immediate compilation**: `TestEnvironment` is an **illustrative fixture name** requiring your team to wire Vault/DB containers, operator helpers, and bean lookups. It defines **real test criteria**, not a pre-built library. With Spring Cloud Vault auto-config, never spin up a second parallel `SecretLeaseContainer` just to test; inspect the actual bean managing the secret.

If `app.close()` completes without an owned service token, fix the fixture rather than turning the revocation test green with a static or root token. If cleanup times out, record `UNKNOWN_CLEANUP` and reconcile with the operator rather than faking success.

### 15.2. Static-Token Tests Need an Inverse Assertion

A second integration test boots the app with a **test-operator-owned static token** via `TokenAuthentication`. After `app.close()`, the token must remain usable **if its TTL has not expired and no external actor revoked it**. Never lump both token types under “everything gets revoked”.

### 15.3. Separate Test for `stop()` vs. `destroy()`

Create a **test-owned** `SecretLeaseContainer` (not Spring-managed):

- Register `requestRotatingSecret("database/creds/orders-test")`.
- Attach listeners **before** `start()`, capturing the lease ID.
- Call `stop()`; verify renewal/rotation jobs cease while the lease remains active in Vault.
- Call `destroy()` while Vault is reachable; verify the lease disappears from the server and the DB rejects new connections using A per contract.
- Clean up all fixtures in `finally`; never reuse a destroyed container.

Verification must query Vault via the test operator, not merely assert `isRunning() == false`. These tests guard one of the most critical post-upgrade contracts between `stop` and `destroy`.

## 16. Fault Injection: Shutdown When Vault or DB Is Unreachable

| Injected Fault | Evidence to Capture |
| --- | --- |
| Vault 503/sealed during token renewal | Client reports error without unbounded token creation; clear recovery path |
| Network partition during re-login | Do not assume login failed if response was lost; check audits and surplus tokens |
| `403` from policy change | Distinguish auth/ACL from network timeout without blind retries |
| Vault unreachable during `SecretLeaseContainer.destroy()` | Never report false revocation success; TTL/operator cleanup acts as fallback |
| Lease revoke response dropped after Vault processed it | Uncertain state; operator lookup instead of prefix revocation |
| Token revoked before lease cleanup | Observe cascade revocation or 403; never claim lease leak without checking |
| DB mid-transaction when `SIGTERM` arrives | Requests drain within deadline; no new connections opened with revoked credentials |
| `SIGKILL` before destroy callbacks | Do not expect Java cleanup; tokens/leases expire via TTL or external revocation |
| New candidate Pod logs in while old Pod shuts down | New Pod's token/lease is not revoked alongside old Pod's token tree |
| Lease rotates while context is closing | Does not publish a new generation after consumers close or accept post-close events |
| Vault HA failover during rolling deploy | Bounded retries; separate node health from auth; avoid login storms |
| Scheduler task still runs after `context.close()` | Test FAILS if anything calls Vault, rotates, or reopens pools post-shutdown |

**Never run destructive commands or `revoke-prefix` on shared/production Vault** to inject faults. Use test network proxies, isolated dev/test Vault instances, test databases, and fixture-scoped policies.

**Never auto-retry side-effecting endpoints** such as `GET database/creds/:role` (can mint new credentials), `POST pki/issue/:role`, `POST auth/token/create`, or `POST sys/wrapping/unwrap`. A timeout after Vault processed the request leaves the client unsure of the outcome; tests should record `UNKNOWN_RESULT` rather than silently resending.

## 17. Rolling Upgrades and Rollback: Two App Versions Must Stay Independent

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Pod A (old)
    participant B as Pod B (new)
    participant V as Vault
    participant D as Database

    O->>B: Start candidate Pod B
    B->>V: Login identity B
    V-->>B: Token B
    B->>V: Issue credential B
    V-->>B: Lease B
    B->>D: Open connection using B
    D-->>B: OK
    B-->>O: Readiness ACCEPTING_TRAFFIC
    O->>A: Stop routing new requests
    A->>A: Drain in-flight
    A->>V: Revoke lease A
    A->>V: Revoke owned token A
    A-->>O: Exit gracefully
    Note over B,V: Token B and lease B are not revoked alongside A
```

### P0 Rolling-Upgrade Test Conditions

1. Pod B must authenticate with its **own owned identity/session**, never a child token derived from Pod A that could be revoked when Pod A exits.
2. Pod B must acquire DB credential B and **succeed on a fresh connection** before receiving live traffic.
3. Pod A must stop accepting new requests and drain before revoking credentials.
4. After A shuts down, Pod B retains a valid token and lease, and Transit/KV/DB calls keep working.
5. If B is unhealthy, rollback must never depend on reusing Pod A's **already-revoked** token/lease; it must create a fresh session and credentials cleanly.
6. Shared static KV secrets do not involve leases, yet schema/version compatibility must be verified while A and B run side by side.
7. Never equate readiness with Vault `GET /sys/health`: Vault 200 does not prove Pod B holds valid ACLs or credentials.
8. Confirm zero renew/rotate tasks from A remain active after Pod exit.

### When Rollback Does Not Mean “Going Back to the Old World”

Revocation and rotation can be **irreversible**: old DB users/passwords are revoked, old tokens are invalidated, and issued/revoked PKI certs do not revert. Safe rollback procedures must **re-authenticate, obtain fresh credentials under the older version if still compatible, and apply them to consumers**, rather than trying to cache and reuse old tokens.

## 18. Classifying Post-Upgrade Failures

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| App boots fine then hits 403 hours later | Token renewal/re-login broken | `SessionManager`, auth role TTL, token type, `lookup-self`, auth listeners |
| Renewal succeeds yet DB login fails | Secret lease expired or consumer never applied new credentials | Lease TTL, rotation events, active `DataSource`, and DB principal |
| Static token revoked on `context.close()` | Misconfigured ownership or custom revocation code | `TokenAuthentication` vs. owned `LoginToken`, custom shutdown hooks |
| Lease still active after `stop()` | Expected `SecretLeaseContainer.stop()` contract | Only `destroy()`/token revocation/TTL clean up leases |
| 403 on lease revoke during shutdown | Token already revoked first, missing ACL, or cascade revocation | Teardown ordering and operator lookup |
| Graceful shutdown takes too long | Drain/DB pool/renewal callbacks blocking or huge network timeouts | Sanitized JVM thread dumps, deadlines, `terminationGracePeriodSeconds` |
| Pod B breaks after Pod A exits | Shared token/parent-child tree or coupled DB leases | Token trees/accessors, leases, workload identities |
| Abnormal lease growth in tests | Polling `database/creds` or non-idempotent GET retries | Request audits, lease inventory checks, retry policies |
| Listener misses initial secret | Registered after `start()` or shifted bean lifecycle order | Listener ordering and new version auto-config |
| Rotation event fired yet client still uses A | `DataSource`/`SSLContext`/HTTP client never reloaded | Probe live endpoint and check active principal/cert |
| `SIGKILL` skips cleanup | Java hooks never execute | TTLs, operator cleanup; never rely unconditionally on shutdown hooks |
| TLS/KV/Transit smoke fails post-upgrade | HTTP client, Jackson, mount path, or ACL changed | Dependency tree, raw HTTP contract, sanitized logs |

Specifically, a **read timeout during revocation** does not prove the lease was not revoked. Verify state directly in Vault; if uncertain, record `UNKNOWN_CLEANUP` and route to controlled operational reconciliation.

## 19. Observability: Measure Lifecycles Without Logging Secrets

Suggested metrics (not necessarily built-in library metric names):

| Metric / Signal | What It Tracks |
| --- | --- |
| `vault_login_success_total` / `vault_login_failure_total` | Authentication success and re-login error rates |
| `vault_token_renew_success_total` / `failure_total` | Scheduler/session renewals post-upgrade |
| `vault_token_seconds_remaining` | Remaining token TTL; never put token IDs in labels |
| `vault_lease_renew_success_total` | Lease manager renewals |
| `vault_lease_rotation_total` | New secrets issued via rotation |
| `secret_consumer_apply_success_total` | Consumers actually applying new credentials/certs |
| `secret_consumer_apply_latency_seconds` | Lag from Vault issuance to active consumer readiness |
| `vault_shutdown_lease_cleanup_total{outcome}` | Lease revocation success/failure/unknown |
| `vault_shutdown_owned_token_cleanup_total{outcome}` | Owned token revocation on context close |
| `application_shutdown_duration_seconds` | Drain + cleanup duration vs. grace period |
| `vault_unknown_cleanup_pending` | Uncertain resources requiring operator reconciliation |
| `db_new_connection_failure_total` | Active pool failing to open new connections |
| `pki_certificate_served_seconds_until_expiry` | Remaining lifetime on the cert actually served by TLS listeners |

**Never include in logs, metrics, or traces:** raw tokens, AppRole SecretIDs, wrapping tokens, DB passwords, private keys, full `VaultResponse` objects, JSON token responses, or lease IDs/token accessors as high-cardinality labels. When tests need exact lease IDs or accessors for reconciliation, hold them in protected fixture memory for operator lookups and log only safe operation IDs.

Track three distinct milestones: **L1** Vault issued/renewed, **L2** Spring received event, **L3** consumer applied. After an upgrade, L1 and L2 can be green while L3 stalls or never completes.

## 20. Post-Upgrade Go/No-Go Checklist

- [ ] Verified compatible dependency tree/BOM across Spring Boot, Spring Cloud Vault, Spring Vault, Spring Framework, Jackson, and JDK.
- [ ] Verified Vault server/auth/plugin versions, mount paths, KV versions, and namespaces.
- [ ] Workload authentication succeeds with least-privilege policies; no root tokens in apps.
- [ ] **Service `LoginToken`** renews/re-logins and revokes on shutdown in an appropriate fixture.
- [ ] **Static `VaultToken`** is not improperly revoked by the app on close.
- [ ] Token TTL and lease TTL are measured **directly from Vault** rather than assumed identical.
- [ ] Lease renewal extends TTL per contract; rotation obtains new credentials and consumers **actually use them**.
- [ ] `SecretLeaseContainer.stop()` and `destroy()` are tested **separately**.
- [ ] No duplicate container/session lifecycles; listeners register at the right time.
- [ ] Normal shutdown drains cleanly, and lease + owned-token cleanup is proven by Vault evidence.
- [ ] Unreachable-Vault and `SIGKILL` shutdowns are mitigated via TTLs, operator reconciliation, and alerts.
- [ ] Rolling deploy Pod A→B never revokes B's tokens or leases.
- [ ] Rollback re-authenticates and issues fresh credentials if previous tokens/leases are gone.
- [ ] KV/Transit/PKI smoke tests show zero regressions in JSON, ACLs, SSL/TLS, or lease semantics.
- [ ] Zero secret leaks across logs, assertions, metrics, traces, or CI artifacts.
- [ ] Startup, shutdown, renew/rotate, and recovery SLOs compared before and after upgrade.
- [ ] Canary plan, rollout abort thresholds, and recovery runbook exist for `UNKNOWN_CLEANUP` spikes.

**Gate decision:** ramp traffic only when P0 checks pass—especially tests **spanning token TTL and lease TTL boundaries**, not just the first 30 seconds after deploy. Lifecycle regressions surface **over time**, making soak tests with reasonably shortened test TTLs essential.

## 21. Self-Assessment Questions

1. Why does “the app starts cleanly” not guarantee you will not hit 403 hours later?
2. How does a `VaultToken` from `TokenAuthentication` differ from a login-issued `LoginToken` during shutdown?
3. Why must `LifecycleAwareSessionManager` not revoke static operator tokens?
4. Does `SecretLeaseContainer.stop()` revoke active leases? How does `destroy()` differ?
5. Why does renewing a token not renew database credentials?
6. Why does renewing a lease not issue a new username/password?
7. If the response to a revoke request is lost, can you conclude cleanup failed?
8. Why can re-login affect leases created under the previous session?
9. During a rolling upgrade, what happens if Pod B uses a child token issued by Pod A and Pod A revokes its parent token?
10. Why does a rotation event not prove HikariCP uses the new credentials?
11. To verify a TLS certificate rotated, what must you observe on a new connection?
12. Why must `SIGKILL` tests use different pass criteria from `SIGTERM` shutdown tests?
13. When Vault is unreachable during `context.close()`, what serves as the fallback cleanup path?
14. Why measure the exact ordering: drain consumers → lease cleanup → owned-token cleanup?
15. Why must you never blindly retry `GET database/creds/:role` on timeout?
16. If a candidate fails and rolls back, should the old version try reusing revoked tokens or leases?
17. Why separate test-operator permissions from workload test permissions?
18. When upgrading Spring Cloud Vault, why do the BOM and dependency tree matter more than bumping `spring-vault-core` alone?
19. Name the three evidence layers: Vault processed, Spring received event, consumer applied.
20. Design a minimum test matrix covering login, renew, rotate, `stop`, `destroy`, `SIGTERM`, and rolling deploy.

**Hints:** (1) token renew/re-login bugs appear only after TTL; (2) owned service `LoginToken` auto-revokes, static token does not; (3) different ownership; (4) `stop()` does not revoke, `destroy()` cleans up; (5) separate lifecycles; (6) renew only extends lifetime; (7) no—must lookup/reconcile; (8) Vault may cascade-revoke child leases/tokens; (9) Pod B may be revoked with parent; (10) must open a new connection through the active pool; (11) new TLS handshake presents new serial/cert; (12) shutdown hooks do not run; (13) TTL + operator reconciliation; (14) avoids revoking credentials mid-request; (15) GET can mint new credentials/leases; (16) no—must re-login/re-issue; (17) avoids root masking bugs or accidental revocations; (18) compatibility matrix; (19) L1/L2/L3; (20) P0 contracts verified on real Vault/DB fixtures.

## References

- [Spring Vault — Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `ClientAuthentication`, `VaultToken`, `LoginToken`, `LifecycleAwareSessionManager`, and shutdown revocation.
- [Spring Vault — LifecycleAwareSessionManager Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): `destroy()`, `renewToken()`, `revoke()`, session events.
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, token/lease interactions, renewal/rotation, and events.
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): contracts for `stop()` (does not revoke leases) and `destroy()` (revokes leases).
- [Spring Vault — Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html): Spring Framework/Jackson dependencies and SDK compatibility.
- [Spring Cloud — Release Train Compatibility](https://spring.io/projects/spring-cloud/): selecting BOMs aligned with Spring Boot.
- [Spring Cloud 2026.0.0 Release](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/): reference milestone for Spring Cloud Vault and Spring Vault versions in that train.
- [Spring Cloud Vault — Reference Documentation](https://docs.spring.io/spring-cloud-vault/reference/): Property Sources, authentication, and lease lifecycle.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `server.shutdown` and `spring.lifecycle.timeout-per-shutdown-phase`.
- [Spring Boot — Kubernetes Container Lifecycle](https://docs.spring.io/spring-boot/how-to/deployment/cloud.html): `preStop`, `SIGTERM`, termination grace period, and shutdown routing considerations.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): token trees, orphans, batch/service tokens, and cascade revocation.
- [HashiCorp Vault — Lease, Renew, Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): TTLs and dynamic secret lifecycles.
- [HashiCorp Vault — System Leases HTTP API](https://developer.hashicorp.com/vault/api-docs/system/leases): lookup/renew/revoke by lease ID.
- [HashiCorp Vault — Auth Token API](https://developer.hashicorp.com/vault/api-docs/auth/token): lookup by accessor, renew, and revoke tokens.
- [Testcontainers Java](https://java.testcontainers.org/): isolated Vault/database test environments.
- [Awaitility](https://github.com/awaitility/awaitility): deadline-bounded waiting on asynchronous state.
