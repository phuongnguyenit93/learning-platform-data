# Interaction Between Re-Authentication and Secret Registration in Spring Vault

## 1. The Problem: New Token, Yet Is the Old Secret Still Usable?

A Java application using **Spring Vault** typically runs two activities in parallel: logging into **HashiCorp Vault** to obtain a token, and registering secrets to manage throughout the application's lifecycle. For example, an Orders service uses `VaultTemplate` with **AppRole/Kubernetes auth**, while fetching dynamic database account credentials from `database/creds/orders-readonly`. Both the Vault token and the database credential have lifetimes, yet they are **not the same object**.

Suppose login produces token `T1` with a 15-minute TTL; at minute 1, the application uses `T1` to request database credential `C1` with a 30-minute lease TTL. When `T1` approaches expiration, `LifecycleAwareSessionManager` may renew it or re-authenticate to obtain `T2`. The question to answer is: **does re-authenticating make Spring Vault re-register secrets, automatically generate a new credential, or keep `C1` valid forever?**

There is no simple leap like that. Distinguish:

- **Secret registration:** asking Spring Vault to manage a path and a `RENEW` or `ROTATE` mode. Registration is state inside the application.
- **Re-authentication (re-login):** using an auth method to obtain a **new Vault token**, replacing the token attached to subsequent requests.
- **Secret issuance, renewal, and revocation:** operations of the Vault secrets engine and separate leases; governed by TTLs, permissions, and token-to-lease relationships.
- **Credential consumption:** database connections, connection pools, or business objects must use a still-valid credential set. Updating a value in Vault does not automatically replace credentials already held inside a connection pool.

In the **Lease Lifecycle** chapter, this lesson focuses on **dynamic secrets**, workload authentication, `RequestedSecret`, and integration testing. KV v2, Transit, and PKI have their own distinct lifecycle characteristics.

## 2. Three Lifecycles to Keep Separate

| Object | Managed By? | Key Details | What Does Expiry/Renewal Mean? |
| --- | --- | --- | --- |
| **Login token** | Vault auth method and `LifecycleAwareSessionManager` | Token TTL, max TTL, renewable, policies, parent/orphan relationship | Renew the current token or re-login to receive a different token. |
| **Secret lease** | Vault secrets engine and `SecretLeaseContainer` | `lease_id`, `lease_duration`, `renewable`, backend limits | Extendable within limits, or becomes invalid and requires re-issuance if mode permits. |
| **RequestedSecret registration** | `SecretLeaseContainer` / `SecretsRegistry` inside the Java process | Secret path and `RENEW`/`ROTATE` mode | Holds intent to manage the secret; registration is not a token and does not expire with token TTL. |

Commonly confused concepts:

**`VaultToken` differs from `LoginToken`.** `LoginToken` carries details for renewal and expiry; tokens returned by login methods usually have a lifecycle to manage. For static tokens supplied via `TokenAuthentication`, self-lookup may be required to learn TTL/renewability. Rules for revoking tokens on shutdown also depend on token type and how the session manager is configured.

**A lease is not the "registered secret."** `RequestedSecret.rotating("database/creds/orders-readonly")` only expresses intent to manage the endpoint. A GET to that endpoint can generate a new username/password along with a `lease_id`. One `RequestedSecret` can bind sequentially to many leases across rotations.

**Static secrets differ from dynamic secrets.** Reading KV v2 at `secret/data/orders/config` usually does not issue a lease-revocable credential like dynamic database credentials. Do not expect `SecretLeaseContainer` to automatically push new KV v2 values into every bean, pool, or process. KV v2's `delete_version_after` is likewise not a login token TTL.

## 3. End-to-End Flow from Login to Registration and Rotation

~~~mermaid
sequenceDiagram
    participant App as Application
    participant SM as LifecycleAwareSessionManager
    participant LC as SecretLeaseContainer
    participant V as Vault
    participant DB as Database / Consumer
    App->>LC: register ROTATE(database/creds/orders-readonly)
    App->>LC: start (typically via Spring lifecycle)
    LC->>SM: acquire token for request
    SM->>V: login using workload identity
    V-->>SM: T1 + TTL + policies
    SM-->>LC: T1
    LC->>V: read database/creds/orders-readonly
    V-->>LC: C1 + lease L1
    LC-->>DB: SecretLeaseCreatedEvent(C1)
    SM->>V: renew T1 or re-login
    V-->>SM: valid token / T2
    Note over LC,SM: Token replacement does not immediately issue C2
    LC->>V: renew L1 (if still valid)
    V-->>LC: extend L1 or error/expiry
    LC->>V: request again when mode is ROTATE and rotation needed
    V-->>LC: C2 + lease L2
    LC-->>DB: SecretLeaseRotatedEvent(C2)
~~~

The diagram depicts **possible paths**, not a guarantee every event happens on a fixed schedule. If `T1` expires and is revoked along with its dependent leases, `L1` may cease to be valid. If the token is only **renewed**, the token identity stays unchanged. If the token is replaced with `T2`, subsequent `VaultOperations` requests using the session manager pick up the current token, while whether the old lease can still be renewed must be verified against permissions and actual lease relationships.

At every stage, correlate **auth events, lease events, and consumer status**. The token lifecycle and secret lease lifecycle run on separate schedulers/rules; "re-login succeeded" does not prove the database credential rotated.

## 4. Registering Secrets with `SecretLeaseContainer`

Spring Vault provides `SecretLeaseContainer` in `org.springframework.vault.core.lease`. The container registers `RequestedSecret` entries, fetches secrets via `VaultOperations`, runs renewal/rotation tasks on a background scheduler, and dispatches events to listeners.

Two important modes:

| Mode | Declaration | While Lease Is Renewable | When Lease Expires |
| --- | --- | --- | --- |
| `RENEW` | `RequestedSecret.renewable(path)` or `requestRenewableSecret(path)` | Attempts to renew valid lease | Does not automatically fetch a new credential as rotate mode does. |
| `ROTATE` | `RequestedSecret.rotating(path)` or `requestRotatingSecret(path)` | Attempts to renew when possible | Requests a new secret at the same path, creating a new lease if the backend permits. |

`ROTATE` does not mean issuing a new credential every time the session manager re-logs in; it means the container **keeps managing re-issuance** when a lease requires rotation. For credentials with usage caps or TTLs from a database backend, applications usually choose `ROTATE` because they need to continue running after the old lease expires.

### Java Code Registering a Secret and Listening to Events

The example below assumes `VaultOperations` is configured with a workload-identity `SessionManager` and the application provides a `CredentialSink` bean responsible for safely updating the connection pool:

~~~java
import java.time.Duration;
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

@Configuration
public class OrdersLeaseConfiguration {

    @Bean
    ThreadPoolTaskScheduler leaseTaskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lease-");
        return scheduler; // Spring manages initialize/shutdown.
    }

    @Bean
    SecretLeaseContainer ordersLeaseContainer(
            VaultOperations vault,
            ThreadPoolTaskScheduler leaseTaskScheduler,
            CredentialSink sink) {

        SecretLeaseContainer container =
            new SecretLeaseContainer(vault, leaseTaskScheduler);

        container.setMinRenewal(Duration.ofSeconds(10));
        container.setExpiryThreshold(Duration.ofSeconds(30));

        RequestedSecret secret = container.requestRotatingSecret(
            "database/creds/orders-readonly");

        // Listeners attached before Spring starts the container.
        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!secret.equals(event.getSource())) {
                    return;
                }
                if (event instanceof SecretLeaseRotatedEvent) {
                    sink.replace(((SecretLeaseRotatedEvent) event)
                        .getSecrets());
                } else if (event instanceof SecretLeaseCreatedEvent) {
                    sink.replace(((SecretLeaseCreatedEvent) event)
                        .getSecrets());
                } else if (event instanceof SecretLeaseExpiredEvent) {
                    sink.markUnavailable();
                }
            }
        });

        container.addErrorListener((event, error) ->
            sink.recordError(error.getClass().getSimpleName()));
        return container;
    }

    public interface CredentialSink {
        void replace(Map<String, Object> credentialValues);
        void markUnavailable();
        void recordError(String errorType);
    }
}
~~~

**Limitation of the example:** `CredentialSink` is a business contract the application must implement as a bean. `replace` must validate `username`/`password`, swap credentials in the pool without disruption, and avoid retaining plaintext longer than necessary. Never log the `credentialValues` map. Listeners can run on the startup thread or a background thread: never run long blocking work directly inside the callback; offload pool replacement to a controlled coordinator.

Implementing `SmartLifecycle`, a Spring-managed `SecretLeaseContainer` starts automatically when the context is ready and stops along the lifecycle. If instantiating a container manually outside Spring, call `afterPropertiesSet()`, `start()`, and manage `stop()/destroy()` appropriately. Never call `start()` repeatedly per business request.

### Duplicate Registrations and Late Listeners

`SecretLeaseContainer` treats equal `RequestedSecret` registrations as **one registration**. Repeatedly calling `addRequestedSecret` must not be used as a "refresh after re-login" strategy. When attaching a listener for an already active secret, the new listener **is not guaranteed to replay a previously emitted `SecretLeaseCreatedEvent`** containing prior values; it may only see subsequent renew/rotate events.

Therefore, attach listeners and register paths **before the container starts fetching**. If the application adds dynamic secrets post-startup, build a state synchronization flow and order event handling carefully. `unregister` removes a registration and stops renewals/rotations and associated listeners; never assume `unregister` automatically deleted database accounts or revoked every lease.

## 5. Where Does Re-Authentication Happen?

In the synchronous Spring Vault flow, `ClientAuthentication` (such as Kubernetes auth or appropriate JWT/AppRole) produces a Vault token. `LifecycleAwareSessionManager` supplies the token to `VaultTemplate`, maintains it per TTL, attempts renewal, and when necessary can **re-authenticate** to get the next token.

~~~text
ClientAuthentication ──login──> LoginToken T1
         |                         |
         |                LifecycleAwareSessionManager
         |                     renew T1
         +──────re-login──────> LoginToken T2
                                  |
                          VaultTemplate request
                                  |
                         SecretLeaseContainer
                                  |
                         renew / rotate L1
~~~

Note the dependency chain: the secret container **calls `VaultOperations`**, and `VaultOperations` uses the session manager. Thus, the new token applies to subsequent HTTP requests if both share the **managed session manager**. If you construct a `VaultTemplate` with a static token string or a separate `SimpleSessionManager`, re-logging in on the other manager does not automatically update this template's token.

### Token Renewal Differs from Re-Login

- **Renew:** Vault extends an existing token within allowed bounds. The token identity remains T1; managed leases are not automatically re-issued simply because token TTL grew.
- **Re-login:** the Vault auth method issues a brand-new token T2 when the old token expires or can no longer be used. T2 must have the right ACLs to read/renew/revoke the secrets the app needs. T2 does not automatically turn lease L1 into a different lease.
- **Re-login failure:** if an AppRole SecretID expired, the workload JWT wasn't rotated, the auth API is unavailable, or role policies changed, the manager cannot obtain a new token. Fetches/renewals requiring login will fail even though the container registration still exists.

For `AppRole`, `role_id` and `secret_id` have separate lifecycles. If configured with `secret_id_num_uses=1` yet the workload needs re-login, the second login will be rejected by Vault. With Kubernetes auth, the projected ServiceAccount JWT can also expire and must be re-read from the kubelet-rotated file. Never cache expired JWTs indefinitely inside `ClientAuthentication`.

**Do not equate token TTL with secret TTL:** live token T2 does not prove database credential C1 remains valid; unexpired lease L1 also does not guarantee T2 can renew that lease if permissions or ties to the token that issued L1 are missing.

## 6. Parent Token and Lease Relationships During Re-Login

Vault can link dynamic secret leases to the token that created them. **Revoking or expiring a parent token can cascade revocation to dependent leases/credentials.** The exact impact depends on token type, token hierarchy (orphan or not), secrets engine type, and Vault configuration.

For instance, T1 has a 15-minute TTL while C1/L1 was issued with a 30-minute TTL: at minute 15, T1 may re-login into T2, while L1 looks unexpired on paper yet may actually be revoked by token hierarchy. The container must verify actual lease validity and permissions before continuing; `ROTATE` mode is expected to issue C2 when needed. Vault does not push expiry events to the Java process, so `SecretLeaseExpiredEvent` may arrive after the true TTL deadline.

If a worker only uses a **static KV v2 secret**, re-reading with a valid T2 still returns the latest version; no dynamic `lease_id` exists to renew. When using **Transit encryption**, token T2 needs capabilities on the corresponding `transit/encrypt/.../decrypt/...` endpoints, with no "credential rotation lease" from Transit calls. When using **PKI**, issued certificate validity obeys PKI policy and users must swap certificates in TLS clients/servers; re-login does not auto-rotate old certificates.

### Distinguishing "Keeping Registration" from "Keeping Usage Rights"

When the session manager re-logs in, `SecretLeaseContainer` may **keep the `RequestedSecret`**. Yet keeping a registration only means "keep tracking the path." The application still needs:

1. Requests/renewals accepted by Vault.
2. Existing or new leases remaining valid and compliant with policy.
3. Credential data applied to consumers (especially database pools).
4. Early credential revocations handled via error detection, recovery, and bounded retries.

These conditions must be verified in a real Vault integration environment.

## 7. Capturing Token and Secret Events to Synchronize State

Spring Vault emits multiple event types separating **authentication** from **secret management**:

| Group | Event / Hook | Appropriate Action |
| --- | --- | --- |
| Login token | `AuthenticationListener` / `AuthenticationErrorListener` on lifecycle session manager | Observe login, renew, revoke, auth errors; update token health state. |
| Initial secret creation | `SecretLeaseCreatedEvent` | Validate payload, install credential into consumer. |
| Secret rotation | `SecretLeaseRotatedEvent` | Swap credential/pool, drain old connections per policy. |
| Lease renewal succeeded | `AfterSecretLeaseRenewedEvent` | Update lifetime tracking; avoid reloading credential if unchanged. |
| Lease expired | `SecretLeaseExpiredEvent` | Mark credential potentially invalid, trigger fallback plan. |
| Secret not found | `SecretNotFoundEvent` | Report missing secret or wrong path/permissions. |
| Vault/renewal error | `SecretLeaseErrorEvent`, `LeaseErrorListener` | Classify 403, 404, timeout; alert and apply backoff. |

In supported Spring Vault versions, `SecretLeaseContainer.getAuthenticationListener()` and `getAuthenticationErrorListener()` can be wired into `LifecycleAwareSessionManager`'s authentication event publisher. This integration lets the container **learn about auth changes/failures**, rather than forcing every re-login to issue a new secret. When using Spring Cloud Vault auto-configuration, inspect the wiring already registered by the framework to avoid installing duplicate listeners.

In particular, `SecretLeaseRotatedEvent` is a subtype of `SecretLeaseCreatedEvent`; in multi-branch callbacks, check **rotated before created** to avoid running pool replacement logic twice. `SecretLeaseCreatedEvent.getSecrets()` can hold real usernames/passwords; never log raw events, secret JSON, or stack traces containing sensitive request bodies.

### Reaction at the Connection Pool

When database credentials change from C1 to C2, update the datasource/pool through a consistent process:

~~~text
Receive valid credential C2
       |
       v
Create / refresh pool with C2
       |
       v
Verify connection and test SELECT permission
       |
       +--- FAIL ---> Keep error state, bounded retry
       |
       v
Route new requests to pool C2
       |
       v
Drain/close pool C1 within safe deadline
~~~

Never "swap a password variable" and assume all open TCP connections switch identities. Pool libraries recreate connections differently. Listeners signal **new credential delivery**, while ensuring the DB drops connections under revoked users requires coordination across the app, pool, and database backend.

## 8. Configuration Flow and Lab Operations

Assume a test Vault environment with the **database secrets engine** configured against a test database and role `orders-readonly`. Commands below do not create a real database; connection setup, SQL roles, and revocation permissions belong to lab administrator setup.

Create a least-privilege Vault policy:

~~~hcl
# orders-secrets-read.hcl
path "database/creds/orders-readonly" {
  capabilities = ["read"]
}
~~~

For lease renewal/revocation, check corresponding permissions on `sys/leases/...` APIs, lease ownership, and active policies. Never grant `sys/*` wildcards or `sudo` merely because an app needs to read credentials. Cross-check actual capabilities in the integration environment.

Safe observation commands in the Vault CLI:

~~~bash
# Run with an authorized lab identity; never log password fields.
vault token lookup

vault read -format=json database/creds/orders-readonly \
  | jq '{lease_id, lease_duration, renewable}'

# Inspect configured Vault role/AppRole or auth backend separately;
# never share role secrets/JWTs in test artifacts.
~~~

**Warning on credential creation cost:** every `vault read database/creds/orders-readonly` typically creates **a new database user** and new lease. Never run that command as a "harmless check" in a tight loop; it can exhaust database user limits or create revocation load. Test deliberately in an isolated lab.

Recommended configuration order in an application:

1. Configure Vault workload authentication, session manager, and shared `VaultOperations`.
2. Initialize credential replacement sink, scheduler, and `SecretLeaseContainer`.
3. Register `RequestedSecret` with the right path/mode; attach listeners before the first fetch.
4. Let Spring manage `start/stop/destroy`, accepting traffic only once minimum secrets are ready.
5. Monitor both login token and lease events. Upon re-login, verify lease/consumer state rather than calling `register` repeatedly as a refresh hack.
6. When secrets rotate, swap pools with connection verification; if login/renew/rotate fails, transition to degraded state with appropriate retry/backoff.

### When Is Re-Registration Needed?

Re-registration is for **changing the set of managed secrets**, such as enabling another backend or changing a `database/creds/...` path. Re-login of the same workload does not alter paths/modes, so calling `unregister` then `register` on every login causes undesirable effects: duplicate events, unnecessary new credentials, and races with listeners/pools.

If the application **restarts the entire process**, the new `SecretLeaseContainer` lacks the previous process's in-memory state and must re-register paths at startup. That is completely different from re-login within a running process.

## 9. Test Matrix for Interaction Between Re-Login and Secrets

Integration tests require a real Vault in a lab environment, a database backend able to create/revoke credentials, and appropriate observability. Mocking `VaultTemplate` can verify `register` calls, yet cannot prove relationships between Vault tokens and leases.

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| AUTH-01 | Valid T1, initial `ROTATE` registration | Requests secret, emits `SecretLeaseCreatedEvent`, consumer uses C1. |
| AUTH-02 | T1 **renewed** successfully | No duplicate registration; lease L1 does not automatically turn into L2. |
| AUTH-03 | T1 hits max TTL, can re-login as T2 | Subsequent requests use T2; check L1 status and renewability per backend. |
| AUTH-04 | Re-login fails due to expired source credential | Authentication error emitted; no fake token; fetch/renew failures observed. |
| LEASE-01 | L1 remains renewable | Container renews L1 before expiry; `AfterSecretLeaseRenewedEvent` matches. |
| LEASE-02 | L1 cannot renew, `ROTATE` mode, backend permits | On detecting expiry, container requests C2/L2; sink swaps pool after connection check. |
| LEASE-03 | L1 expires, `RENEW` mode | Does not automatically fetch C2; app reports secret unusable. |
| LEASE-04 | Lease revoked early because parent token revoked | Consumer stops treating C1 as valid; error and recovery handled. |
| ACL-01 | T2 lacks permission on `database/creds/orders-readonly` | Re-login may PASS while secret fetch fails with `403`. |
| REG-01 | Re-register identical `RequestedSecret` | Does not create two independent registrations; late listener does not replay initial event. |
| REG-02 | Process restarts, same workload config | New container registers path and fetches credential/lease; startup readiness verified. |
| OPS-01 | Vault times out during token or lease renewal | Emits distinct error signals and metrics; no infinite retry or secret logging. |

When **forcing re-login**, use lab tokens and databases with short TTLs or revoke test tokens with admin rights. Observe T1 → T2, L1 state, C2/L2 events, and pool swapping in order, then verify cleanup on shutdown. Revoking tokens in production can immediately break live traffic credentials.

Verify behavior rather than merely counting events: a `SecretLeaseRotatedEvent` does not guarantee all requests moved to the new pool; run a real database query on a fresh connection. When investigating `403`, distinguish permission errors from DNS/timeouts, sealed Vault, or missing secret paths.

## 10. Common Mistakes When Combining Both Lifecycles

| Symptom | Likely Explanation | Resolution |
| --- | --- | --- |
| Re-login succeeds yet DB still returns auth errors | Pool still uses revoked C1, or sink hasn't applied C2. | Read lease events, swap pool/connections, verify C2 before switching. |
| Secret registration persists yet `renew` returns `403` | T2 lacks permissions/lease ownership or L1 already invalidated. | Compare token policies, L1 state, and auth events. |
| Registering same path multiple times emits no new created event | Registry deduplicates equal `RequestedSecret`; listeners don't replay initial data. | Attach listeners before start; never re-register to refresh. |
| Every re-login spawns a new DB user | App manually re-requests secret on auth events instead of waiting for lease rotation. | Separate token lifecycle from lease lifecycle. |
| App breaks after running a long time | Source login credential (JWT, SecretID) expired; token hit max TTL. | Refresh source credentials; monitor re-login and TTLs. |
| `SecretLeaseExpiredEvent` missing at exact deadline | Vault does not push events; scheduler/connection can lag. | Use TTL margins and readiness/error handling, not absolute event clocks. |
| Credentials still work after `stop()` | `stop()` only halts tracking; differs from `destroy()` and lease revocation. | Manage shutdown via container lifecycle and proper revoke permissions. |
| Re-login works yet Transit/PKI calls fail | Token T2 has different ACLs from T1 or wrong policy path. | Inspect `token_policies` on auth role and endpoint capabilities. |

With `SecretLeaseContainer`, **`stop()`** halts renewal/rotation and event dispatch without immediately expiring active leases. **`destroy()`** cleans up the container and revokes appropriate leases; actual revocation depends on Vault permissions and state. Never rely on application shutdown as the sole guarantee credentials are destroyed everywhere.

In multi-replica deployments, each instance may receive its own lease/credential. When one instance re-logs in or shuts down, do not assume other instances share the same state. Track by instance, role, auth mount, and secret path; avoid sharing one replica's username/password across the cluster when isolation is required.

## 11. Monitoring, Security, and Summary Questions

### Signals to Collect

- **Auth:** login, renewal, and re-login counts, failure rates, and time from token near-expiry to next authentication.
- **Lease:** active `RequestedSecret` count, renewal successes, rotations, expirations, revocations, and errors by secret path.
- **Consumer:** database pool status, successful credential swaps, recovery duration, and connection failures caused by expired credentials.
- **Operations:** `403` broken down across auth endpoints, `database/creds`, `sys/leases/renew`, and `sys/leases/revoke`; timeouts/TLS tracked separately.

When logging, never write **Vault tokens, JWTs, AppRole SecretIDs, database passwords, `getSecrets()` contents**, or credential-bearing HTTP responses into logs. Log path identifiers, event types, timestamps, instance IDs, and request IDs instead. Enable and protect Vault's audit device; configure retry/backoff policies to prevent login storms or spawning excessive database users during Vault incidents.

### Pre-Production Checklist

- [ ] `VaultOperations` uses the right session manager supporting renew/re-login for the workload's auth type.
- [ ] `SecretLeaseContainer` registers the right paths/modes, and listeners attach before the first fetch.
- [ ] `ROTATE` is chosen whenever fresh credentials are required after old leases become invalid.
- [ ] Source AppRole/JWT/Kubernetes credentials have a rotation/re-issuance strategy prior to re-login.
- [ ] Mechanism exists to update datasources/pools upon `SecretLeaseCreatedEvent` or `SecretLeaseRotatedEvent`.
- [ ] Plan handles parent token revocation, lease renewal failures, and Vault unavailability.
- [ ] Policies grant exact dynamic secret read and required lease API permissions; real `403` cases tested.
- [ ] Shutdown/`stop`/`destroy`, lease revocation, and process restarts tested in a lab environment.
- [ ] No credentials leaked via logs, metrics, exceptions, or test files.

### Self-Assessment Questions

1. What is the difference between `LifecycleAwareSessionManager` and `SecretLeaseContainer`? Why are both needed for dynamic secrets?
2. If token T1 re-logs in as T2, can you conclude lease L1 is still valid or credential C2 was already issued?
3. When should you pick `RequestedSecret.renewable(...)` instead of `RequestedSecret.rotating(...)`?
4. Why does calling `register` multiple times for the same `RequestedSecret` fail as a rotation mechanism?
5. When `SecretLeaseRotatedEvent` arrives, what must happen for a database pool to actually use the new credential?
6. Why should you test the case where token T2 can log in yet receives `403` on `database/creds/orders-readonly`?
7. How do `SecretLeaseContainer.stop()` and `destroy()` differ with respect to leases?
8. If a token renews successfully yet the SecretID for re-login expired, what failure can the app hit at max TTL?

## Official References

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault API — RequestedSecret](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html)
- [Spring Vault API — LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [Spring Cloud Vault — Lease Lifecycle Management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)

Key takeaway: **re-authentication replaces the token identity used for requests, whereas secret registration declares the paths and leases the application wants to manage.** Renewing, rotating, or revoking credentials depends on leases, Vault permissions, and backend state; the application must handle those events to guarantee consumers always use valid credentials.
