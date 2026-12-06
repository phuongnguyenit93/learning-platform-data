# Impact of Token Revocation on Created Leases

## 1. The problem: the secret still has TTL, yet the token that created it was revoked

In the **Sessions and Token Lifecycle** chapter, this lesson explains the relationship between a **Vault token**, a **dynamic secret lease**, and the cascading effect when a token is *revoked* or expires. This is core knowledge when Java applications use **Spring Vault** and `VaultTemplate` / `VaultOperations` to access **HashiCorp Vault** via Kubernetes, cloud IAM, AppRole, or other workload authentication methods.

Consider this scenario: `reporting-api` receives a Vault token with a 20-minute TTL, then reads a dynamic PostgreSQL account with a 60-minute lease TTL from the Vault Database secrets engine. Five minutes later, the ops team revokes the Vault token due to suspected leakage.

**What happens to the newly issued PostgreSQL account?** For a **regular service token**, Vault binds dynamic secret leases to the token that created them. When the token is revoked, Vault also revokes the associated leases, **even when the lease's visible TTL still has time left**. The secret is not "guaranteed to live a full 60 minutes" regardless of token state. That is precisely the security benefit of the token–lease ownership relationship.

This lesson helps you:

1. Correctly interpret relationships among tokens, child tokens, lease IDs, TTLs, and cascade revocation.
2. Distinguish consequences for **dynamic database/AWS credentials**, KV v2, Transit, and PKI certificates.
3. Understand why **re-logging into Spring Vault only obtains a new token**; a revoked credential does not come back to life.
4. Design session renewal, lease management, connection pool rotation, monitoring, and integration tests.
5. Recognize important exceptions for **orphan tokens**, **batch tokens**, and failed revocations on target systems.

## 2. Three distinct lifecycles: token, lease, and external resource

### 2.1. Vault token

A Vault token is the credential authorizing a client to send requests to Vault according to **policies**, with TTL, lifetime limits, and renewal capability depending on token type/role. Spring Vault obtains tokens through `ClientAuthentication` and uses them inside `SessionManager` to call APIs.

A token can lose validity when:

- Its TTL ends or it reaches its maximum lifetime (*max TTL*) and can no longer renew.
- An operator or client calls a token revocation endpoint/CLI.
- A parent token is revoked, taking normal child tokens down with it.
- The token is revoked during incident response or when terminating a session/workload.

### 2.2. Dynamic secret lease

When a client uses a token to read a **dynamic secret** (such as `database/creds/reporting-readonly`), Vault issues credentials along with a **lease ID** carrying a TTL, a `renewable` flag, and a link to the requesting token. The lease determines when Vault can renew or revoke that credential; lease management runs through `sys/leases` and corresponding endpoints/CLI commands.

Example response shape (all values are dummy):

```json
{
  "lease_id": "database/creds/reporting-readonly/example-lease-id",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-reporting-example",
    "password": "<REDACTED>"
  }
}
```

`lease_id` is an identifier for managing the lease, **not a Vault token**; `lease_duration` is in seconds, and `renewable=true` only indicates eligibility to request renewal under backend policy. A TTL value is never a guarantee that the credential stays alive even if the token is revoked.

### 2.3. Resource on the target system

Vault's Database secrets engine may create a user in PostgreSQL; the AWS secrets engine may create an access key in AWS. Those resources live **outside Vault**. When Vault revokes a lease, the backend/plugin attempts to delete or disable the corresponding credential on the target system.

Therefore distinguish:

| Entity | Where managed | What happens when revoked? |
|---|---|---|
| Vault token | Vault token store / expiration manager | Token can no longer call Vault; typically returns invalid token or `permission denied` |
| Dynamic-secret lease | Vault expiration/lease manager | Cannot renew further; Vault runs the secrets engine's revocation workflow |
| Actual credential in PostgreSQL/AWS/... | Target system, bridged by Vault backend/plugin | May be dropped/disabled/revoked; speed and success depend on backend and target system |
| Copy of credential in Java memory | JVM/application | **Does not vanish on its own**: must clear caches/configs, block new connections, and handle open sessions |

Vault actively manages secret usage rights and lifecycles; it cannot wipe copies already copied by a client into logs, configs, or memory, nor guarantee external systems finish revocation instantaneously when a backend fails.

## 3. Core rule: revoking a token cascades to related leases

### 3.1. Service tokens and the token tree

For a regular **service token**, dynamic secret leases are tracked alongside the token that created them. Revoking the token triggers revocation of those leases. If the token has normal **child tokens**, revoking the parent token also revokes those child tokens and their leases. This prevents a client from spawning endless child tokens to evade revocation.

```mermaid
flowchart TB
    P["Service token P<br/>parent, about to be revoked"]
    P --> LA["Lease A<br/>database/creds/readonly"]
    P --> LB["Lease B<br/>aws/creds/worker"]
    P --> C["Service token C<br/>child of P"]
    C --> LC["Lease C1<br/>database/creds/batch"]
    O["Orphan token O<br/>no parent=P"]
    O --> LO["Lease O1<br/>owned by O"]

    classDef revoke fill:#ffe5e3,stroke:#a83232,color:#551414
    classDef independent fill:#e4f2ec,stroke:#286447,color:#173d2d
    class P,LA,LB,C,LC revoke
    class O,LO independent
```

When revoking token P in normal mode, **P, A, B, C, and C1** fall within the blast radius. **O/O1 are not affected solely because P is revoked** if O is genuinely an independent orphan token and its lease does not belong to P's tree. Real environments can have additional token/lease relationships; during incident investigation, verify which token created which lease instead of guessing from application names.

Common operations:

| Operation | Typical effect |
|---|---|
| `vault token revoke <token>` | Revokes that token and its tree of normal child tokens; cascades to associated leases |
| `vault token revoke -self` | Revokes the token the current CLI session uses; causes the same cascade |
| `vault token revoke -accessor <accessor>` | Revokes a token by accessor with matching privileges; no need to know the token value |
| `vault token revoke -mode=orphan <token>` | Revokes the target token while converting direct child tokens into orphans so they survive; leases belonging directly to the target token are still revoked |
| `vault lease revoke <lease_id>` | Revokes **the specified lease**, without automatically revoking the owning Vault token |
| `vault lease revoke -prefix database/creds/` | Revokes multiple leases matching a prefix, potentially affecting multiple tokens/workloads; requires exact admin permissions and scope |

**Important note:** `-mode=orphan` is a specialized operational tool, not a default way to keep an app's credentials alive after revoking a compromised token. Orphan tokens have their own trees and lifecycles; organizations must weigh losing parent-child revocation linkage.

### 3.2. Batch tokens must be understood separately

Vault has **service tokens** and **batch tokens**. Batch tokens are lighter and feature-limited: they do not create child tokens, do not renew like service tokens, and have no standard token accessor. Dynamic secret leases created by a batch token are bounded by the **batch token's remaining TTL**; when a batch token is non-orphan, leases are tracked by the **parent**. Therefore:

- Revoking the parent of a non-orphan batch token invalidates the batch token and impacts leases via the parent mechanism.
- Never mechanically write pseudo-code like "revoke batch token by accessor and walk its own leases": batch tokens lack service-token accessor/revocation semantics.
- If using orphan batch tokens, examine their specific TTL and lease-tracking behavior instead of assuming service-token parent/child trees.

In Spring Vault apps managing long-lived sessions and dynamic credentials, identify the **actual token type** issued by the auth role rather than assuming every token is renewable with identical lease semantics.

## 4. Timeline: a lease whose TTL has not expired can still lose its credential

Assuming Vault and backends operate normally:

| Time | Event | State |
|---|---|---|
| 10:00 | `reporting-api` logs in via workload identity, gets token T (20-min TTL) | T valid |
| 10:02 | Uses T to read `database/creds/reporting-readonly`, gets lease L (60-min TTL) | T valid; L valid; PostgreSQL user provisioned |
| 10:05 | Token T is revoked due to an incident | T invalidated; Vault initiates revocation of lease L |
| After 10:05 | Database plugin executes revocation statements | Credential may be disabled **before 11:02**, despite L's 60-min issuance TTL |
| 10:06 | `reporting-api` re-logs in, gets token T2 | T2 allows reading new secrets if policies remain valid; **does not resurrect L** |
| 10:07 | App requests new credential L2 and updates connection pool | Only verified new connections/credentials are used for new requests |

```mermaid
sequenceDiagram
    participant App as Java application
    participant Vault as HashiCorp Vault
    participant DB as PostgreSQL
    participant Ops as Operator

    App->>Vault: Login → token T
    App->>Vault: Read database/creds/reporting-readonly (T)
    Vault->>DB: Create dynamic user
    DB-->>Vault: User/password
    Vault-->>App: Credential + lease L (TTL 60m)
    Note over App: Pool holds old credential
    Ops->>Vault: Revoke token T after 3 minutes
    Vault->>Vault: T invalidated; L queued for revocation
    Vault->>DB: Revoke/delete user via plugin
    Note over DB: May take time / encounter error
    App->>Vault: Use old T → invalid token / 403
    App->>Vault: Re-login via workload identity → T2
    App->>Vault: Request new dynamic secret → L2
    App->>DB: Switch pool to new credential
```

There is no guarantee that Vault's revocation event and termination of all existing database connections happen **synchronously within the same millisecond**. Plugins execute statements determined by the backend and configuration; some databases let open sessions keep running, or a revocation attempt may fail due to connectivity loss. When building incident procedures, directly inspect actual account, connection, and lease states.

## 5. Which leases and secrets are affected?

Not everything Vault returns is a secret with a **dynamic lease** in the same sense.

| Data type / Vault engine | Dynamic lease bound to issuing token? | When the calling token is revoked |
|---|---|---|
| **Database dynamic credentials** (`database/creds/...`) | **Yes**: dynamically created credential with lease ID and TTL | Lease is revoked; Vault attempts to drop/disable the DB user/password; connection pool must swap |
| **AWS dynamic access keys** (`aws/creds/...`) | **Yes**, depending on secrets engine and credential type | Vault asks AWS to revoke/delete the credential; app must rotate keys and account for propagation delay and API errors |
| **KV v1/KV v2** (static stored data, versioned KV) | **No** dynamic lease to revoke stored data | Token loses permission to call Vault; KV value remains stored, and already-read copies stay in client until replaced/deleted |
| **Transit encrypt/decrypt/sign** | Cryptographic operation, **no** dynamic-secret lease for ciphertext | Old token can no longer call Transit; existing ciphertext is not deleted or reversed; Transit key is not destroyed |
| **PKI certificate issuance** | PKI certificates **usually do not attach a lease this way**; separate cert/TTL lifecycle | Revoking the token **does not automatically** revoke issued certificates; check serial, CRL/OCSP, or `pki/revoke` per design |
| **Static database credentials** via static role | Distinct from a per-request dynamic DB user with a lease | Credential replacement follows static role and rotation schedule; do not apply dynamic-lease rules |

With **KV**, some responses or APIs may show a field resembling `lease_duration`, yet the Vault KV backend **does not issue dynamic leases** for `vault lease revoke` to delete a secret version. Never conflate `KV version`, `delete/destroy`, and `lease revocation`.

With **PKI**, distinguish certificate issuance, X.509 `notAfter` expiration, and CRL/OCSP revocation state. Revoking a Vault token stops that token from requesting new certificates, whereas a certificate already delivered to another workload continues to be trusted until it expires or is revoked per PKI policy. That is why Spring Vault documentation uses `CertificateContainer` for certificate re-issuance/rotation rather than treating certificates like database leases.

**Design conclusion:** never build a generic `invalidateAllSecretsWhenTokenRevoked()` across all engines. Know the resource type and the real revocation mechanics of each engine.

## 6. Renewing a token is not renewing a secret lease

A Vault token and a dynamic-secret lease have **two separate TTLs, two renewabilities, and two max limits**. An active token is not enough to prove the lease is still alive; conversely, a freshly renewed lease cannot "rescue" a revoked parent token.

Example:

```text
Token T       : ttl=20m, renewable=true, max_ttl=2h
Secret lease L: ttl=30m, renewable=true, max_ttl=1h

10:00  token T logs in
10:02  lease L created
10:15  renew token T   -> only extends T if permitted by Vault
10:20  renew lease L   -> only extends L if permitted by backend
10:25  revoke token T  -> Vault initiates revocation of L despite 10:20 renewal
```

When calling the lease renew API with `increment`, the requested number is the **desired remaining duration from now**, and Vault/backend may enforce a shorter cap; always read the actual TTL after renewal. Token renewal follows similar rules around policy, token type, and max TTL, yet is a separate operation.

Common flawed assumptions:

- "**Lease TTL is 60 minutes, so it definitely lasts 60 minutes**": false if the token is revoked early or the backend revokes under another policy.
- "**The token renewed, so the lease renewed automatically too**": false; dedicated lease management policy and mechanics are required.
- "**The app re-logged in, so the old DB user works again**": false; fresh dynamic credentials must be requested.
- "**Got HTTP 200 from Vault on revoke, so all DB sessions are definitely killed immediately**": not always true; inspect revocation state on the target system.
- "**Restarting the service automatically heals the connection pool**": true only if initialization, credential refresh, and pool replacement are properly implemented.

## 7. Spring Vault: session management and secret lease management coordinate together

### 7.1. Session/token lifecycle

In Spring Vault, `ClientAuthentication` logs in to obtain a Vault token. `LifecycleAwareSessionManager` can **renew tokens** automatically and, when renewal hits a terminal TTL, perform a **fresh login** via supported flows. It uses the active token whenever `VaultTemplate` / `VaultOperations` calls Vault, avoiding per-request logins.

However, **receiving token T2 does not revive lease L issued under token T**. If a service previously cached a dynamic DB username/password, the application must coordinate swapping credentials across active resources (datasource/pool, HTTP client, AWS client, etc.).

In addition, with `LifecycleAwareSessionManager`, **token revocation on shutdown** depends on token type and how authentication supplied the token: login-based service `LoginToken`s can be revoked, whereas a static token injected via `TokenAuthentication` does not carry the same auto-revoke semantics. Never claim every Spring Vault token is revoked on shutdown.

### 7.2. `SecretLeaseContainer` and `SessionLeaseContainer`

Spring Vault provides `SecretLeaseContainer` to request secrets, track leases, and schedule **renew/rotate**; `RequestedSecret` has two main modes:

| Mode | Expected behavior | Use case |
|---|---|---|
| `RequestedSecret.renewable(path)` or `requestRenewableSecret(path)` | Renews a valid lease until it can no longer be extended | Secret can keep one credential for a needed span |
| `RequestedSecret.rotating(path)` or `requestRotatingSecret(path)` | Renews while possible, and fetches a new credential/lease after an appropriate expiry cycle | Dynamic DB credentials needing periodic rotation |

Useful events include `SecretLeaseCreatedEvent`, `AfterSecretLeaseRenewedEvent`, `SecretLeaseRotatedEvent`, `SecretLeaseExpiredEvent`, `AfterSecretLeaseRevocationEvent`, and `SecretLeaseErrorEvent`. Register listeners **before starting the container**, or you can miss the initial secret issuance event.

In Spring Vault versions featuring `SessionLeaseContainer`, that mechanism provides `AuthenticationListener` and `AuthenticationErrorListener` to link session transitions with the secret lifecycle. After a successful re-login, it can restart fetching dynamic secrets for the **new session**. Verify how listeners attach to `SessionManager` in your version; wiring listeners does not replace updating pools/consumers in application code.

```mermaid
flowchart LR
    C["ClientAuthentication"] --> S["LifecycleAwareSessionManager<br/>token T → T2"]
    S --> V["VaultOperations"]
    V --> L["SecretLeaseContainer<br/>request/renew/rotate"]
    S -. "auth events" .-> SL["SessionLeaseContainer"]
    SL -. "reinitialize leases" .-> L
    L --> E["Lease events"]
    E --> A["Credential manager<br/>swap pool, block old credential"]
    A --> DB["Datasource / External API client"]
```

**Important note on detection latency:** Vault **does not push a revocation event** directly to every JVM holding a lease. `SecretLeaseContainer` detects changes via TTL schedules, renewals, rotations, and Vault responses; `SecretLeaseExpiredEvent` may fire after the underlying credential already stopped working. When fast response to forced revocation is required, the application must handle database/API errors, block stale credentials, and trigger proactive refresh.

### 7.3. Java example managing leases in an application

The snippet below illustrates registering a dynamic secret and receiving events in **Spring Vault**. It is not a complete connection-pool rotation implementation; that part belongs to the application.

```java
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

public final class DatabaseLeaseCoordinator {

    public static SecretLeaseContainer create(
            VaultOperations vaultOperations, TaskScheduler scheduler) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vaultOperations, scheduler);

        RequestedSecret requested = container.requestRotatingSecret(
                "database/creds/reporting-readonly");

        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }
                if (event instanceof SecretLeaseExpiredEvent) {
                    // Block handing out new connections with the old credential,
                    // report unhealthy if no replacement credential is ready.
                } else if (event instanceof SecretLeaseCreatedEvent) {
                    // Extract credential from event per your library version API;
                    // verify schema and rotate the pool.
                }
            }
        });

        // In a real Spring container, usually let the framework
        // manage initialization/start/destroy and listener ordering.
        return container;
    }
}
```

If `SecretLeaseContainer` is declared as a Spring-managed bean, verify its actual lifecycle (`initialize`/`start`/`destroy`) and avoid spawning a parallel container when auto-configuration already provides one. `AbstractVaultConfiguration` or **Spring Cloud Vault** may integrate much of this management depending on version and configuration.

When code receives a new credential, calling `dataSource.setUsername(...)` alone does not necessarily replace credentials used by **already active connections**. A controlled pool creation/rotation workflow is required: stop checking out old credentials, apply new configuration, open new connections, shift traffic, and close/drain the old pool according to DB driver characteristics. Account for open transactions and timeout/retry policies.

## 8. Disconnected state: Vault revoked, yet the JVM does not know yet

Suppose Vault token T is revoked by an operator on the Vault side while `orders-api` still holds dynamic DB credentials in RAM.

1. **Token T is no longer accepted by Vault.** New Vault requests using T may return `403` with `invalid token` or `permission denied`. If `SessionManager` supports re-login, the app can obtain T2.
2. **DB user lease L owned by T is revoked.** Vault begins running the Database secrets engine's revocation logic without waiting for the prior TTL.
3. **The JVM does not wipe the old password automatically.** Internal caches and connection pools may keep using the invalidated credential.
4. **New DB connections may fail.** Once the database user is dropped/disabled, opening fresh connections fails authentication; some open connections may persist depending on the database and revocation statements.
5. **Coordinated recovery is required.** The app must recognize credential/lease errors, fetch new credentials with token T2, update the pool, and verify traffic recovers.

Vault login failures and PostgreSQL login failures are **two distinct signals**. Never just retry the Vault token and declare victory while the app still holds a revoked DB user. Conversely, do not automatically treat every PostgreSQL error as a revoked token since DB outages, network issues, and schema errors produce similar symptoms.

When a business request is mid-flight, enforce dedicated retry policies to avoid **duplicate transactions** or breaking idempotency. Retry only safely repeatable operations or ones guarded by proper idempotency keys/transaction boundaries.

## 9. Safe hands-on practice in a test environment

The lab goal is observing **token revoked → lease invalidated** without touching production credentials. Assume an operator has prepared a test Vault, a Database secrets engine at mount `database`, role `reporting-readonly`, and policy `demo-db-read` allowing reads solely on `database/creds/reporting-readonly`.

**Step 1 — create a temporary service token for the lab.** In a shell with Vault CLI logged in using a test admin token:

```bash
# Use a safe test shell/session without shell tracing (set -x).
APP_TOKEN="$(vault token create \
  -policy=demo-db-read -ttl=10m -field=token)"
```

**Step 2 — acquire a lease using the test token.** Example requires `jq`; print only the lease ID and avoid printing username/password:

```bash
LEASE_ID="$(VAULT_TOKEN="$APP_TOKEN" \
  vault read -format=json database/creds/reporting-readonly \
  | jq -r '.lease_id')"
```

This is the `lease_id` of a **dynamic secret**, not a token ID. Execute only in a policy-authorized sandbox. If the backend or role is not prepared, never enable the Database secrets engine in a real environment just to run an example.

**Step 3 — revoke token T.**

```bash
VAULT_TOKEN="$APP_TOKEN" vault token revoke -self
unset APP_TOKEN
```

**Step 4 — verify using lab operator permissions.**

```bash
# Use a test operator token permitted to look up leases.
vault lease lookup "$LEASE_ID"
```

If the lease was deleted successfully, lookup reports lease not found / cannot look up; if it shows a failure state, inspect Vault expiration/revocation diagnostics and the database. Never assume a single outcome solely from `Success! Revoked token`. Cross-check actual user status in the database with a test admin account without printing plaintext credentials.

**Step 5 — compare with revoking only the lease:** Create lease L2 with a new token and run `vault lease revoke "$LEASE_ID_2"` with operator privileges. Verify that the token that created L2 can still call policy-allowed endpoints; only the targeted lease was revoked. Clean up test tokens/leases once finished.

### Expected observations

| Case | Expected observation |
|---|---|
| Revoke service token owning a lease | Token is rejected; associated dynamic lease is processed for revocation by Vault |
| Revoke lease alone | Credential is processed for revocation; owning token is not automatically revoked |
| Re-login after old token revocation | App gets a new Vault token, yet the old lease/DB user does not recover automatically |
| Read KV v2 then revoke token | KV remains in Vault; app only loses future read access with the old token |
| Issue PKI certificate then revoke token | Issued certificate must follow PKI certificate lifecycle; do not assume it was revoked |

## 10. Designing applications resilient to cascade revocation

A system using dynamic credentials must plan from **fresh credential issuance** through **owning-session revocation**, not just handle `403` from Vault.

### 10.1. Separating responsibilities

```mermaid
flowchart TD
    W["Workload identity<br/>Kubernetes/Cloud/AppRole"] --> SM["Spring Vault SessionManager<br/>login / renew Vault token"]
    SM --> LC["SecretLeaseContainer<br/>track lease / rotate"]
    LC --> CM["Credential coordinator<br/>validate data and version"]
    CM --> POOL["Connection pool / SDK client<br/>swap credentials safely"]
    POOL --> USE["Business logic"]
    OBS["Metrics / logs / alerts<br/>no secrets"] -.-> SM
    OBS -.-> LC
    OBS -.-> CM
```

| Component | Responsibility | Should not take on |
|---|---|---|
| `ClientAuthentication` | Proves workload identity, acquires Vault token | Supplying database usernames/passwords for every use case |
| `SessionManager` | Tracks and supplies a valid Vault token, renews/re-logs in | Swapping every connection holding stale DB credentials itself |
| `SecretLeaseContainer` / lease coordinator | Tracks leases and renew/expire/rotate signals | Guaranteeing 100% of external DB connections were severed |
| Credential/pool manager | Feeds new credentials to consumers, retires old ones, checks readiness | Logging plaintext or expanding Vault permissions |
| Vault policies and backend | Restricts permissions, creates/revokes dynamic credentials | Directly controlling JVM local caches automatically |

### 10.2. Event-handling policies

- **Authentication failed:** Distinguish lost workload identity permissions, revoked token, network error, or policy failure; bounded retry with backoff/jitter. Never fall back to a root token or hardcoded credentials.
- **Token re-logged in:** Mark credentials tied to the prior session as **requiring verification/re-acquisition**; never serve cached old dynamic secrets when validity is uncertain.
- **Lease renew failed / expired:** Block handing out old credentials for new connections, trigger controlled refresh/rotation, and update component readiness.
- **New credential issued:** Validate schema, initialize new pool/client, verify connectivity before shifting traffic where architecture allows.
- **Backend revocation failed:** Alert operations separately, monitor irrevocable leases and target-system state; never report "credential successfully disabled" solely because the token was revoked.
- **Application shutdown:** Clarify who owns the token and leases so multiple instances do not revoke shared credentials; for per-instance dynamic credentials, shutdown can trigger token/lease revocation by design.

Never `catch (Exception)` everything and endlessly request fresh secrets. An unbounded re-login/recreate-credential loop during a Vault incident overloads Vault and can spawn huge numbers of DB users.

### 10.3. Short tokens and long leases: trade-offs to design

Do not pick a 5-minute token TTL simply because "shorter is better" when the app relies on long-lived dynamic DB leases. An overly short token that repeatedly hits terminal TTL and forces re-login can cause credential churn, frequent pool rebuilds, and higher disruption risk.

That **does not mean** issuing infinitely lived tokens. Instead:

1. Use workload authentication and Vault roles that can renew per security policy.
2. Choose token period/TTL/max TTL according to risk model and system limits; recognize renewability does not eliminate max caps.
3. Align secret lease TTL with credential transition time and refresh schedules; distinguish max lease TTL from token max TTL.
4. Test **mid-cycle token revocation**, even when plenty of TTL remains.
5. Ensure re-login and secret rotation do not leave overly long gaps for live requests.

## 11. Observability and troubleshooting

### Signals to monitor

| Signal | Operational question |
|---|---|
| Vault login success/fail, renew/re-login counts | Was the token revoked, expired, or unable to renew? |
| `invalid token` / `permission denied` by use case | Authentication failure or policy denial? |
| Lease created/renewed/expired/revoked/rotated | Were fresh credentials issued? Was the renewal cycle interrupted? |
| Lease errors / irrevocable leases | Did Vault actually succeed in revoking the secret on the backend? |
| DB authentication failures / connection pool rebuilds | Is the JVM still trying to use a revoked credential? |
| Credential age, last successful refresh, pool generation | Has the application fully transitioned to the new credential? |
| Readiness and recovery time after revocation | Did revocation cause prolonged service downtime? |

Never write **token values**, `SecretID`, passwords, signed JWTs, private keys, or full Vault responses into logs and traces. Lease IDs, token accessors, and engine paths can also reveal internal details; restrict access and consider purposeful masking/hashing in telemetry. Use only bounded metric labels like `service=reporting-api`, `engine=database`, and `result=revoked`; avoid high-cardinality identifiers in labels.

When Vault returns **403**, read the message and sanitized context: `invalid token` may reflect an invalidated token; `permission denied` can just be insufficient policy rights. Do not treat every 403 as a revoked token and loop re-logins forever. Cross-check token lookup (via granted permissions), audit events, active session, and effective policies.

During backend revocation failures, HashiCorp Vault tracks **irrevocable leases** when revocation cannot complete; inspect logs/metrics/CLI and remediate on the target system per authorized runbooks. Never run `-force` or broad bulk revocations recklessly just to silence alerts, as that hides live credentials remaining on target systems.

## 12. Scenario-based integration testing

Unit tests of a Java adapter with a mocked `VaultOperations` only verify data handling. To prove **token revocation affects leases**, test against Vault and a dynamic-credential backend in an isolated environment, such as a test Vault + test PostgreSQL.

### Scenario suite

1. **Happy path:** Log in with workload identity, acquire lease L, verify DB access with the credential, then renew per policy if supported.
2. **Revoke token before lease TTL:** Create L with a long remaining TTL, revoke token T, confirm Vault calls using T are rejected; wait/inspect handling of L and the database user. Do not merely assert HTTP revoke success.
3. **Re-login:** Log in as T2; verify T2 does not resurrect old L; obtain a new lease L2 and swap the connection pool cleanly.
4. **Revoke lease alone:** Revoke L2, verify token T2 stays valid absent other factors; L2's credential stops working on the backend.
5. **Parent/child tokens:** Create a child token holding its own lease, revoke parent; confirm child/lease are impacted. For the orphan scenario, confirm the token tree was genuinely detached before asserting results.
6. **Lease revocation failure:** Isolate DB/network per test design; observe Vault errors/irrevocable leases, readiness, and manual cleanup procedure—never run on production.
7. **KV and PKI exceptions:** Read a KV value or issue a test certificate, then revoke the token; verify the KV value persists and the certificate follows PKI lifecycle management.
8. **Multiple replicas:** Revoke one instance's token; confirm that instance swaps credentials cleanly while independent instances do not accidentally share tokens/leases or sit under the same token tree.

With Spring Vault, verify lifecycle listeners execute in order and receive token changes/re-login and credential rotation events. Use short TTLs in tests for speed, while still explicitly simulating **active revocation prior to TTL expiry**, since that is the core point of this lesson.

### Clear PASS criteria

- Old token is rejected by Vault after revocation.
- Corresponding lease L is processed for revocation; if it fails, clear operational signals fire.
- Revoked credentials are never used for **new connections**; the pool rotates or the use case enters a safe error state.
- New token/session acquires a new secret without reusing the old lease.
- Zero plaintext secrets, Vault tokens, or credentials appear in unit/integration test output.

## 13. Practice exercises

**Scenario A — Token expires mid-session.** `invoice-service` creates a PostgreSQL dynamic credential L with a 45-minute TTL using Vault token T, which has 7 minutes of terminal TTL left. The app only renews lease L and does not handle re-login. Draw a timeline and explain:

1. What happens when T hits its terminal TTL?
2. Why did renewing lease L earlier not guarantee L survives another 45 minutes?
3. How must `SessionManager` and `SecretLeaseContainer` coordinate to safely obtain new credentials?

**Scenario B — Token revoked due to leak.** The security team revokes `payment-api`'s token. The app had fetched a dynamic AWS access key and a KV v2 configuration key. Identify which resource Vault can revoke via lease, which remains stored, which credential the client must replace, and why clearing the Java cache alone does not disable the AWS key.

**Scenario C — Parent token and orphan.** A coordinator service issues child service tokens to three Jobs; each Job creates a DB lease. Compare the outcome of revoking the parent in default mode vs. `-mode=orphan`. Analyze the benefits and risks of letting child tokens keep running.

**Scenario D — PKI certificate.** A client obtains an X.509 certificate from Vault PKI and then has its Vault login token revoked. Explain why token revocation cannot be used to conclude peers reject the certificate; describe how to verify serial/revocation status in PKI.

A complete answer must cleanly separate **ability to call Vault with a token**, **dynamic-credential leases**, **credential state on the target system**, and **copies already cached in the application**.

## 14. Official references

- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): token hierarchy, orphan, service/batch tokens, TTL, and lease revocation on token expiration.
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease ID, lifetime, renew, revoke, and KV not issuing dynamic leases.
- [HashiCorp Vault — token revoke CLI](https://developer.hashicorp.com/vault/docs/commands/token/revoke): revoking tokens, accessors, and `-mode=orphan`.
- [HashiCorp Vault — lease CLI](https://developer.hashicorp.com/vault/docs/commands/lease): lookup/renew/revoke leases.
- [HashiCorp Vault — Database dynamic credential leases tutorial](https://developer.hashicorp.com/vault/tutorials/db-credentials/manage-dynamic-leases): impact of revocation on database users.
- [HashiCorp Vault — Troubleshoot irrevocable leases](https://developer.hashicorp.com/vault/tutorials/monitoring/troubleshoot-irrevocable-leases): cases where backend revocation fails.
- [Spring Vault — Authentication Methods, Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `LifecycleAwareSessionManager`, session renewal/re-login.
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, `SessionLeaseContainer`, listener events, PKI certificate lifecycle.
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): managing renewable/rotating leases and lifecycles.
- [HashiCorp Vault — PKI considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations): certificates and revocation behavior differing from standard leases.
