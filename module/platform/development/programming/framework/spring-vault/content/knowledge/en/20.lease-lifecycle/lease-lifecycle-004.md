# Max TTL Limits and When to Issue a New Secret

## 1. Why Can't Lease Renewal Replace Issuing a New Secret?

When a Java application uses **Spring Vault** to fetch dynamic secrets from HashiCorp Vault, such as temporary database accounts, Vault typically returns a **lease**. The lease defines how long Vault manages access for the issued secret. The application can renew the lease if the backend allows it, but renewals do not necessarily extend it forever: **max TTL (maximum time to live)** or token/engine constraints can place a ceiling on the actual lifetime.

For example, the `payments-api` service receives PostgreSQL login credentials at 10:00 with an initial 20-minute lease and a maximum limit of 60 minutes from issuance. Renewing at 10:15 can keep the account usable, but you must not assume the old account can be extended indefinitely past 11:00. The service needs to **issue a fresh set of credentials, switch connections to the new set, and release old resources** before the current lease expires.

After this lesson, you will be able to:

- Distinguish `lease_duration`, remaining TTL, `renewable`, `default_ttl`, and **effective max TTL**.
- Read lease metadata, renew/revoke via HTTP API, and explain why `increment` is only a request.
- Decide when to **renew** and when to **issue new secrets** for database credentials.
- Use Spring Vault's `SecretLeaseContainer` and understand the difference between `RENEW` and `ROTATE`.
- Design connection pool cutover, monitoring, error handling, and integration tests when a lease reaches its TTL ceiling.

> **Scope:** The focus is on leased dynamic secrets such as database credentials. Static KV v2 secrets, Vault client tokens, PKI certificates, and Transit encryption have their own lifecycles; do not apply a single lease renewal schedule to all of them.

## 2. Lifecycle of a Dynamic Secret

Suppose Vault has the database secrets engine mounted at `database/`, with a role `payments-readonly`. The application calls:

```http
GET /v1/database/creds/payments-readonly HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: <workload-token>
```

Illustrative response (values redacted/replaced):

```json
{
  "lease_id": "database/creds/payments-readonly/example-lease-id",
  "lease_duration": 1200,
  "renewable": true,
  "data": {
    "username": "v-payments-example",
    "password": "<new-database-password>"
  }
}
```

`lease_duration: 1200` indicates an initial lease duration of **1,200 seconds = 20 minutes** at issuance time. `renewable: true` means the backend permits renewal requests under certain conditions. It does **not** confirm what the maximum limit is, nor does it guarantee every renewal will succeed.

```mermaid
sequenceDiagram
    participant App as Java / Spring Vault
    participant Vault as Vault database engine
    participant DB as PostgreSQL

    App->>Vault: GET /v1/database/creds/payments-readonly
    Vault->>DB: Create temporary user per role
    Vault-->>App: username, password, lease_id, lease_duration
    App->>DB: Connect using new credentials
    App->>Vault: POST /v1/sys/leases/renew
    Vault-->>App: Actual TTL after renewal
    Note over App,Vault: When approaching max TTL or unable to renew
    App->>Vault: GET /v1/database/creds/payments-readonly again
    Vault->>DB: Create new user with new lease
    Vault-->>App: New credentials + lease_id
    App->>DB: Open new pool, verify connectivity
    App->>App: Route traffic to new pool
    App->>Vault: Revoke old lease when safe
    Vault->>DB: Revoke old user per plugin/policy
```

For database plugins, the exact effect when a lease expires or is revoked depends on the DBMS, revocation statements, and existing connection sessions. **Do not assume** every open SQL session is terminated immediately or is guaranteed to keep working. The application must manage pools, timeouts, and in-flight operations according to the database's actual behavior.

### Four Distinct Timestamps

| Milestone | Meaning | Operational Consequence |
| --- | --- | --- |
| **Issue time** | When Vault issues the lease/credentials. | Starting point for measuring lease age; store metadata securely for planning. |
| **Current expiration** | When the current lease becomes invalid if not renewed. | Renew before this point or fetch a new secret in time. |
| **Effective max lifetime** | Maximum age limit enforced by the backend and configuration. | Renewals may be shortened or rejected when near the ceiling. |
| **Rotation/cutover time** | When the app fetches new credentials and switches dependent components. | Must allow sufficient time to test connections and complete cutover. |

Common point of confusion: **renewing a lease does not create a new username/password**. `renew` generally extends usage of the **existing secret**, whereas reading `database/creds/payments-readonly` again issues a **different secret and lease**.

## 3. How Are `default_ttl` and `max_ttl` Applied?

Vault has multiple TTL configuration levels. Effective values depend on the secrets engine type, Vault version, role, and mount; you cannot infer **max TTL** solely from the `lease_duration` field of a single secret issuance.

| Configuration Level | Role | Example |
| --- | --- | --- |
| **System default/max TTL** | Default values or system-wide Vault caps when more specific configuration does not override them. | System-wide policy capping token/lease age. |
| **Mount tuning** | `default_lease_ttl`, `max_lease_ttl` on the secrets engine mount. | Mount `database/` has a max TTL of `1h`. |
| **Role/secret-specific settings** | Initial TTL and specific limits of the role or backend if supported. | `database/roles/payments-readonly` sets `default_ttl=20m`, `max_ttl=1h`. |
| **Token limits and revocation ties** | A lease may be revoked when its associated Vault token expires or is revoked. | Session token is revoked before the lease hits max TTL. |

Vault evaluates the relevant limits to determine the effective TTL. Typically, a lower ceiling overrides a longer requested TTL; mount and backend settings can govern how the **effective max TTL** is calculated. Thus, if a role specifies `max_ttl=4h` while the mount allows at most `1h`, do not assume the lease will live for four full hours.

Operators with appropriate permissions can inspect the configuration (illustrative commands; do not use production tokens in exercises):

```bash
# Default and ceiling TTL settings of the database mount.
vault read sys/mounts/database/tune

# Specific configuration of the database role.
vault read database/roles/payments-readonly
```

Depending on the backend, fields may include `default_ttl`, `max_ttl`, `default_lease_ttl`, and `max_lease_ttl`. Do not edit mount/role TTLs to "rescue" a soon-to-expire lease without checking the impact on already issued leases and operational policies. **Changing configuration history does not automatically recalculate every existing lease the same way**; behavior must be verified against the actual secrets engine and Vault version.

### Why Does `renewable=true` Still Hit a Ceiling?

A lease may be marked renewable because the backend supports renewal, but renewal eligibility also requires:

1. The lease still exists and has not been revoked.
2. The requesting token is still valid and authorized to call the appropriate renew endpoint.
3. The backend supports renewal for that secret type and the secret's current state.
4. The lease has not reached its effective maximum limit or equivalent constraints.
5. Vault/the backend remains available and does not reject due to resource or infrastructure errors.

Therefore, **`renewable=true` signals that renewal can be attempted, not a guarantee that the current secret can be kept forever**. As a lease nears max TTL, Vault may return a shorter TTL than requested or fail to renew, depending on the engine and state.

## 4. Inspecting, Renewing, and Revoking Leases via the Vault HTTP API

### 4.1. Looking Up an Existing Lease

The lease management endpoint accepts `lease_id` in JSON:

```http
POST /v1/sys/leases/lookup HTTP/1.1
X-Vault-Token: <authorized-token>
Content-Type: application/json

{"lease_id":"database/creds/payments-readonly/example-lease-id"}
```

Metadata fields commonly include `id`, `issue_time`, `expire_time`, `last_renewal_time`, `renewable`, and `ttl`. **`ttl` is the remaining seconds at lookup time**; `expire_time` reflects the current expiration timestamp. They do not necessarily reveal the exact max TTL timestamp without backend/mount/role context.

```json
{
  "id": "database/creds/payments-readonly/example-lease-id",
  "issue_time": "2026-11-25T10:00:00Z",
  "expire_time": "2026-11-25T10:35:00Z",
  "last_renewal_time": "2026-11-25T10:15:00Z",
  "renewable": true,
  "ttl": 600
}
```

This illustrates key fields per the Lease API documentation; actual responses and JSON envelopes may vary by endpoint, Vault version, and client. Do not log `lease_id` or sensitive identity metadata uncontrollably into metrics/logs.

### 4.2. Renewing a Lease

```http
POST /v1/sys/leases/renew HTTP/1.1
X-Vault-Token: <authorized-token>
Content-Type: application/json

{
  "lease_id": "database/creds/payments-readonly/example-lease-id",
  "increment": 1200
}
```

At this endpoint, `increment` is the **desired number of seconds measured from the time of renewal**, not seconds added on top of the current expiration. For example, renewing at 10:15 with `increment=1200` requests a TTL of roughly 20 minutes from 10:15 (targeting 10:35), rather than adding 20 minutes to the old 10:20 deadline to reach 10:40.

Vault may grant a shorter duration or ignore the requested increment. After a successful renewal, use the **`lease_duration` and `renewable` actually returned by Vault** to update schedules; do not treat `increment` as a guaranteed TTL.

### 4.3. Revoking When No Longer Used

```http
POST /v1/sys/leases/revoke HTTP/1.1
X-Vault-Token: <authorized-token>
Content-Type: application/json

{"lease_id":"database/creds/payments-readonly/example-lease-id"}
```

Revocation instructs Vault/the engine to revoke the associated resource. Only proactively revoke an old lease **after** dependent components have switched to the new secret or stopped using it; if emergency revocation is needed due to credential exposure, prioritize security and accept service impact. Lookup, renew, and revoke permissions depend on Vault ACLs and environment policies; do not grant full `sys/leases/*` permissions to every service just to consume dynamic secrets.

**Token distinction:** `POST /v1/auth/token/renew-self` renews a **Vault client token**; `POST /v1/sys/leases/renew` renews a **secret lease**. Do not use `lease_id` as a token, and do not expect token renewal to automatically extend database credentials.

## 5. How to Determine When to Issue a New Secret

An application must track both the **current expiration** and the **maximum limit**. When it lacks permissions to inspect the exact max TTL, design around received TTLs and a conservative rotation policy; do not treat calculations based on a default value as a guarantee from Vault.

Let:

- `t_issue`: timestamp when the lease was first issued.
- `t_expire`: current expiration timestamp returned by Vault (or derived from TTL immediately after response).
- `t_max`: **verified** maximum limit timestamp from role/mount/backend; if unknown, do not treat it as a hard fact.
- `T_cutover`: maximum time required to fetch the new secret, create the pool, health check, shift traffic, and handle retries.
- `T_buffer`: safety margin for network latency, Vault, database, clock skew, and jitter.

A time to **start preparing a new secret** can be chosen as:

```text
T_prepare <= min(t_expire, t_max if known) - T_cutover - T_buffer
```

If a system sets `T_cutover = 3 minutes` and `T_buffer = 5 minutes`, it must begin preparing **at least 8 minutes before the earliest trusted deadline**. In practice, prefer a larger margin if the pool has many connections, the database is slow to provision users, or many instances must roll over.

### Timeline Example: 20 Minutes Initial, 60 Minutes Max TTL

Suppose a database role has a 20-minute default TTL and an effective max TTL of 60 minutes starting at 10:00. The milestones in the table are illustrative and depend on Vault/backend and actual renewal responses:

| Timestamp | Action | Possible Lease Expiration | Remarks |
| --- | --- | --- | --- |
| 10:00 | Read `database/creds/payments-readonly` | 10:20 | Receive credentials A, `lease_id=A`. |
| 10:15 | Renew A, request 20 minutes | 10:35 | Renewal extends **from renewal time**. |
| 10:30 | Renew A, request 20 minutes | 10:50 | A still has the same username/password. |
| 10:40 | Begin issuing credentials B | Per B's own lease | Validate B and prepare new pool before A's ceiling. |
| 10:45 | Shift traffic to B | B operates on its own TTL | Stop creating connections with A, drain old pool gradually. |
| Before 11:00 | Close remaining connections/revoke A when safe | A no longer needed | Avoid relying on a final renewal right against the ceiling. |

If you wait until 10:55 and try to renew for another 20 minutes, Vault may truncate the TTL to the 11:00 ceiling or reject it. The application would then have too little time to fetch new credentials, build a pool, and verify readiness. **Max TTL is the deadline to plan rotation around, not a sensible moment to start rotating.**

When scheduling, record response receipt time using a monotonic clock for local countdowns where appropriate, while referencing `expire_time` from Vault to detect drift. Avoid calculating TTLs across unsynchronized node clocks or stale lookup snapshots.

```mermaid
flowchart TD
    A[Receive dynamic secret and lease metadata] --> B{Has lease_id and TTL > 0?}
    B -- No --> C[Classify as static secret or response error]
    B -- Yes --> D[Track TTL, effective max TTL if known]
    D --> E{Reached rotation preparation window?}
    E -- Yes --> F[Issue new secret, build new pool, health check]
    F --> G{New set ready?}
    G -- Yes --> H[Shift traffic, drain old pool]
    H --> I[Revoke old lease when safe]
    G -- No --> J[Keep old pool while valid, alert early]
    E -- No --> K{Lease renewable and renewal needed?}
    K -- Yes --> L[Controlled renewal]
    L --> M[Read actual granted TTL]
    M --> D
    K -- No --> D
    J --> F
```

The flowchart does not mean rotation errors should be retried endlessly. Use backoff and clear deadlines. If new credentials cannot be issued before A expires, the application must report degraded/unavailable according to its design rather than keeping on sending connections with credentials known to be invalid.

## 6. Spring Vault: `SecretLeaseContainer` Renew and Rotate

In Spring Vault, `SecretLeaseContainer` manages secrets registered by path, initially requests secrets, schedules renewals for valid leases, and publishes lifecycle events. This component is useful when an application needs long-lived access to database credentials.

Two important registration modes in the `RequestedSecret` API:

| Mode | Call | Basic Behavior |
| --- | --- | --- |
| **RENEW** | `RequestedSecret.renewable(path)` or `requestRenewableSecret(path)` | Attempts to renew the lease when possible; the secret becomes unusable once the lease expires. |
| **ROTATE** | `RequestedSecret.rotating(path)` or `requestRotatingSecret(path)` | Renews the lease while permitted; once the lease expires or is detected as expired, requests a new secret from the same path. |

Java configuration example with Spring Vault 4.x using a properly supplied `VaultOperations` and `TaskScheduler`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

@Configuration
class DatabaseLeaseConfiguration {

    @Bean
    SecretLeaseContainer databaseLeaseContainer(
            VaultOperations vault, TaskScheduler scheduler) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, scheduler);

        RequestedSecret secret = RequestedSecret.rotating(
                "database/creds/payments-readonly");

        container.addRequestedSecret(secret);
        container.addLeaseListener(event -> {
            if (!secret.equals(event.getSource())) {
                return;
            }
            if (event instanceof SecretLeaseRotatedEvent) {
                // Received new secret set: update consumer
                // via the application's connection pool manager service.
            } else if (event instanceof SecretLeaseCreatedEvent) {
                // Received secret for the first time: initialize pool appropriately.
            } else if (event instanceof SecretLeaseExpiredEvent) {
                // Mark old credential set as no longer usable.
            }
        });
        return container; // SmartLifecycle: Spring manages start/stop.
    }
}
```

The snippet above illustrates **event registration and classification**; it does not implement reading credentials from events, updating the connection pool, or zero-downtime handling. When implementing, process the secret payload in a dedicated service that can test connections and swap pools safely. If the project already uses a Spring Cloud Vault property source or an auto-configured `SecretLeaseContainer`, integrate with the existing container rather than creating two components managing the same lease.

Other useful events include `AfterSecretLeaseRenewedEvent` (renewal succeeded) and `SecretLeaseErrorEvent` (error acquiring/renewing/revoking). Register listeners **before the container starts** to avoid missing secrets issued during initialization. Never log `data.username`, `data.password`, full `lease_id`, or Vault tokens inside listeners.

### Limitations of Default ROTATE Mode

Per Spring Vault documentation, `SecretLeaseContainer` renews until the lease expires and only then fetches a new secret in **ROTATE** mode. Vault **does not push events** to Spring; the container detects expiration via scheduling and local observation, so events may arrive **later than the actual `expire_time`**. Internal thresholds (such as expiry threshold and minimum renewal) help control the renewal schedule but do not guarantee pre-TTL-ceiling pool cutover.

For *zero-downtime rotation* requirements, consider **prefetching** an independent secret set while the old lease still has safe remaining time, validating new connections, and shifting traffic before revoking/expiring the old lease. You can build custom orchestration or use a secret management abstraction suited to your version; do not assume `RequestedSecret.rotating(...)` performs an early dual-pool cutover strategy.

## 7. Switching to New Database Credentials Without Excessive Disruption

When a dynamic credential is a database account used by HikariCP or an equivalent pool, mutating `username/password` fields on a running object may not suffice. **Already established connections** usually retain the credentials used when they were opened; new connections use the pool configuration depending on the library and update mechanism. For a controlled rollout, a reliable strategy is:

1. **Read metadata for lease A** (TTL, renewable, issue time) when creating pool A and record state without passwords.
2. **Start fetching secret B before A's safe deadline**, creating a new HikariDataSource/pool B with credential B; bound pool B's size so it does not exhaust the database connection limit.
3. **Health-check B** with a real connection and a lightweight least-privilege query; if B is not ready, keep A while still valid and trigger an alert.
4. **Switch the connection provider** to pool B in a controlled manner, ensuring new requests/transactions acquire connections from B while in-flight transactions on A have a bounded drain window to finish.
5. **Close pool A** and revoke lease A once no requests depend on it, or follow emergency policy if A is compromised; verify revoking A does not disrupt B.
6. **Track lease B** from its issuance time, since B has its own TTL and max TTL. Repeat the process for the next rotation.

The timeline in the earlier example assumed 10:40 was early enough to fetch B. The real window must be based on Vault/database credential issuance latency, new pool startup time, concurrent requests, and historical system latency. With multiple replicas, add jitter and quotas so all instances do not request credentials or build new pools simultaneously.

**Do not turn errors into fallback defaults:** when issuing B fails, `VaultTemplate` may throw HTTP/ACL/timeout exceptions. Do not fall back to a hardcoded shared account and do not keep A past expiration just because earlier requests succeeded. Define a strict service limit for A and fail-closed/fail-degraded behavior appropriate for the business.

## 8. Relationships Between Leases and Tokens, PKI, KV, and Transit

| Information Type | Has a lease to track like database credentials? | Proper Refresh Strategy |
| --- | --- | --- |
| **Database dynamic credentials** | Usually has `lease_id`, `lease_duration`, `renewable`; revocable at backend. | Renew while eligible; issue **new credentials** before max TTL/expiry. |
| **Vault client token** | Has TTL and renewability, but is an **auth/session lifecycle**, not a database lease. | `auth/token/renew-self` or re-login via workload identity. |
| **Static KV v2 secret** | Typically has no dynamic lease like databases; has versions/metadata. | Update version and re-read/refresh cache when the app needs it. |
| **Transit encryption key** | Key is managed by Vault; clients do not receive raw keys in standard flow; no DB lease per encrypt call. | Rotate keys via Transit API per policy; manage ciphertext/key versions separately. |
| **PKI certificate** | Has `notAfter` validity; often **has no lease** managed like database credentials. | Issue a new certificate/sign a new CSR and swap before expiry; do not assume lease renewal extends an X.509 certificate. |

A particularly important link: **an expired or revoked Vault token can cause leases tied to that session to be revoked**, even if the secret's `lease_duration` still has time left. In Spring Vault, `LifecycleAwareSessionManager` manages the token and `SecretLeaseContainer` manages leased secrets; upon session re-login, you may need to coordinate re-initializing secrets via session/lease listeners to avoid continuing to use credentials tied to the old token. For batch tokens, lease attachment behaves differently; consult Vault documentation for the specific token type.

## 9. Common Errors and How to Respond

| Symptom | Possible Cause | Designed Response |
| --- | --- | --- |
| Renew succeeds but new TTL is shorter than `increment` | Near max TTL, backend truncated TTL, or policy cap. | Trust the actual returned TTL; trigger rotation early. |
| `renewable=true` but renew returns error | Lease revoked/expired, max TTL reached, token expired, missing permission, or backend failure. | Classify error, issue new secret if authorized; no infinite retries. |
| Fetching secret B returns `403` | Invalid token or policy missing `read` on `database/creds/<role>`. | Check auth/session and ACLs; do not expose tokens/passwords. |
| Lease A has remaining TTL but database rejects connections | Credential revoked outside Vault, plugin error, DB password/role changed, or parent token revoked. | Test real connection, check DB/Vault audit logs, and re-issue when appropriate. |
| Many instances expire at the same time | Issued at the same time or fixed rotation schedule. | Add jitter at issuance/renewal, stagger schedules, and limit concurrency. |
| Pool updated password but requests still fail | Old connections remain open or datasource did not recreate connections. | Swap pools/reinitialize connections per library design; drain old transactions. |
| `SecretLeaseRotatedEvent` arrives late | Container detected expiry after the actual moment; Vault does not push events. | Design custom prefetching if SLA needs zero-downtime; measure tail latency. |
| New secret issued but app crashes before cutover | Active lease B remains unused and pool A is unreleased. | Implement bounded cleanup/rollback; revoke unused secrets when safe. |

Monitor by **workload, auth method, secrets engine, role, and error type**, never putting credential values into metric labels. Useful signals: remaining TTL, time until rotation window, count of truncated renewals, count of failed renewals, credential issuance latency, pool B health-check latency, remaining connections in pool A, cutover duration, and failed lease revocations. Log Vault's `request_id` and timestamps, while protecting lease identifiers as sensitive metadata rather than exposing them in full.

## 10. Minimum Integration Test Suite

A hands-on exercise should use an isolated test/dev Vault and test database, a secrets engine role with a short TTL, and a least-privilege token and policy. Never use production data, real credentials, or revoke leases serving live traffic.

| Scenario | Test Setup / Action | Expected Outcome |
| --- | --- | --- |
| Acquire dynamic secret | Role returns 2-minute TTL and renewable lease. | Has `lease_id`, `lease_duration`, `renewable`, usable username/password. |
| Renew before expiry | Renew lease while valid, using an `increment` different from current TTL. | Response contains granted TTL; new schedule computed from renewal time. |
| Max TTL ceiling | Configure short role/mount max TTL and renew repeatedly. | TTL gets capped or renewal stops working; app transitions to issuing B. |
| Issue new secret | Call `database/creds/<role>` twice. | A and B have distinct leases; pool B connects before A expires. |
| Issuing B fails | Temporarily make Vault unavailable or remove ACL in test env. | Clear alert, bounded backoff; do not keep using A past expiry. |
| Revoke A after cutover | Close pool A then revoke lease A. | Pool B keeps serving; no connections depend on A. |
| Token expires mid-flight | Session token has shorter TTL than lease A, forcing re-login. | Session recovers/re-issues secrets per config; verify lease revocation impact. |
| `RENEW` vs `ROTATE` | Register both modes in separate tests. | `RENEW` does not automatically issue a new secret after expiry; `ROTATE` does after lease is detected expired. |
| Non-blocking in WebFlux | Use reactive API or offload blocking outside event-loop. | No abnormal latency spikes during refresh/rotate and no blocking `VaultTemplate` calls on event-loop. |

Spring event tests should verify `SecretLeaseCreatedEvent`, `AfterSecretLeaseRenewedEvent`, `SecretLeaseRotatedEvent`, and `SecretLeaseErrorEvent` where applicable, though the presence of an event **does not replace** verifying that the database actually accepts the new credentials. For timers, avoid millisecond-exact TTL assertions; allow reasonable slack for scheduling and Vault execution time.

## 11. Timeline Analysis Exercise

A Java service using Spring Vault has database pool A issued at **09:00**, `lease_duration=900` seconds (15 minutes), `renewable=true`, and an effective max TTL of **45 minutes** from issuance. It takes at most 4 minutes to spin up a new pool, plus 3 minutes of buffer. The application only renews A every 10 minutes and wants to avoid downtime.

**Question 1:** If a renewal with `increment=900` is sent at 09:10, what is the new expiration time? **Likely around 09:25**, because 900 seconds is measured from renewal time, though you must always read the actual TTL returned by Vault.

**Question 2:** If A's effective max TTL is 45 minutes, what is the absolute cutoff under this assumption? **09:45.** This limit cannot be extended by repeatedly renewing A.

**Question 3:** If cutover needs 4 minutes plus 3 minutes buffer, when is the latest time to start issuing B under these assumptions? **09:38**, using `09:45 − 4 minutes − 3 minutes`. In production, add extra margin based on observed latency metrics.

**Question 4:** If `SecretLeaseExpiredEvent` arrives right at 09:45, is fetching B then enough to guarantee zero downtime? **No.** The event can arrive late, and fetching B plus building the pool takes time. For continuous-availability SLAs, prepare B beforehand and health-check it independently.

**Question 5:** If the service's token is revoked at 09:25, can you trust A to remain alive until 09:45? **No.** Leases tied to a token may be revoked when the token is revoked; track both token lifecycle and re-authentication capability.

## 12. Key Takeaways and References

- **Current TTL differs from max TTL:** `lease_duration` and `ttl` tell you the immediate horizon; the lifetime ceiling depends on system/mount/role/backend settings and related state.
- **Renewal does not create a new secret:** `increment` is a requested TTL from renewal time; Vault decides the actual TTL based on limits.
- **Fetch a new secret before the deadline:** issue B, health-check it, switch pools, drain A, and only then revoke A when safe.
- **`SecretLeaseContainer` assists lease management:** `RENEW` and `ROTATE` behave differently; default `ROTATE` mode does not guarantee early zero-downtime cutover.
- **Tokens and leases are coupled yet distinct:** revoking a token can revoke associated leases before their individual expiration times.
- **Observe both Vault and secret consumers:** HTTP 200 when issuing B is not enough if the database or connection pool still fails.

Official documentation to cross-check against your deployment version:

- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease).
- [HashiCorp Vault — Lease HTTP API](https://developer.hashicorp.com/vault/api-docs/system/leases).
- [HashiCorp Vault — Tune lease TTL](https://developer.hashicorp.com/vault/docs/troubleshoot/tune-lease-ttl).
- [HashiCorp Vault — Tokens and token lease relationships](https://developer.hashicorp.com/vault/docs/concepts/tokens).
- [Spring Vault — Credentials Rotation, SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html).

In **SPRING_VAULT**, the right strategy for dynamic secrets is to **renew to make full use of a still-valid lease, while preparing a fresh secret before the lease hits its ceiling or loses renewability**. By combining an understanding of max TTL with `VaultTemplate`, `SecretLeaseContainer`, workload authentication, token lifecycle, and controlled connection pool cutover, Java applications can operate KV, Transit, PKI, and dynamic secrets safely without relying on false assumptions about credential lifetimes.
