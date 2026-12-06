# Revoking Tokens on Application Shutdown by Token Type and Configuration

## 1. Why must process shutdown still consider the Vault token?

In a system using **Spring Vault**, every request from `VaultTemplate`/`VaultOperations` to HashiCorp Vault typically carries a **Vault client token**. The token identifies the calling workload and carries policies allowing it to read KV secrets, use Transit encryption, issue PKI certificates, or access other secrets engines.

A Java process stopping does not mean Vault immediately knows the token it was using should be invalidated. If the token is a **service token** with remaining TTL, it can continue to be accepted after the process stops unless it is revoked or expires. That is one reason to design **revocation on shutdown** alongside short TTLs, least-privilege token policies, and external revocation capabilities.

However, **not every token is owned by the application to revoke**, and not every token type supports individual revocation. For example:

- A token **created by Spring Vault's own login session** and used solely by that instance is usually appropriate to revoke on controlled application shutdown.
- A token **issued externally and shared**, such as a token managed by Vault Agent or a session-provisioning system, must follow that system's ownership rules. Having the application revoke it on its own can break other workloads.
- **Batch tokens** behave differently from service tokens: they do not support individual token renewal or revocation like service tokens.
- **Dynamic secret leases** for databases/PKI have their own lifecycle; revoking a client token may affect related leases, yet does not replace secret rotation design.

This lesson belongs to the **Sessions and Token Lifecycle** chapter and focuses on deciding **whether to revoke on shutdown, who performs it, via which API, and how to test it**. The principles apply to Java applications using `VaultTemplate`, regardless of whether the workload logs in via Kubernetes auth, AppRole, or cloud auth.

## 2. Distinguishing token type, ownership, and issuer

A token can be classified along multiple independent dimensions. Specifically, **service/batch** describes the token's underlying mechanism, whereas **orphan/child/periodic** describes lineage or lifecycle policies. Do not treat them as mutually exclusive categories.

| Attribute | Operational meaning | Impact on application shutdown |
| --- | --- | --- |
| **Service token** | Stateful token on Vault, typically has an accessor, renewable/revocable when eligible | Can be proactively revoked; first verify the token belongs solely to this instance |
| **Batch token** | Lightweight token without full service-token state; does not support renew or individual revoke | Rely on short TTL and issuer-side controls; never assume `revoke-self` has effect |
| **Periodic service token** | Token with a renewal cycle that can renew per policy; other limits may still apply | Must stop renewal; if exclusively owned, can be revoked on shutdown |
| **Child service token** | Token created beneath a parent token | Revoking the parent can affect child tokens and related leases; never revoke a shared parent |
| **Orphan service token** | Token without a parent relationship that would cascade-revoke with the parent | Must still manage TTL and revoke individually if owned by the application |
| **Limited-use token** | Token with a capped number of uses | Do not waste uses on unnecessary auxiliary calls; underlying token type rules still apply |
| **Root token** | Extremely high privileges for controlled admin/recovery | Never use as a business application token |

**Two separate questions:** `Can the token be revoked?` and `Does the application own the right to revoke this token?`. A service token may be technically revocable yet still should not be revoked by a consumer if it is shared or managed by another system.

### 2.1. Service token

Service tokens generally support lookup via token accessor, renewal if renewable, and active revocation. When Vault revokes a service token, child tokens and associated leases may be affected according to Vault's hierarchy. This helps strip permissions from a stopped workload, yet is dangerous if the token's scope spans more than one instance.

If a replica logs into Vault via Kubernetes auth and receives its **own client token**, revoking that specific replica's token on shutdown is usually appropriate. Never accidentally target an admin/parent token or another replica's token for revocation.

### 2.2. Batch token

Batch tokens are optimized for lightweight issuance and validation. They **have no per-token revocation or renewal mechanism like service tokens**. To limit risk after an application stops, rely primarily on short TTLs, minimal permissions, and issuer governance policies; parent relationships may have effects depending on issuance mode, but do not rely on them as a default per-instance cleanup mechanism.

If an application schedules `auth/token/revoke-self` on a batch token, running that call cannot be treated as proof the batch token was revoked. Choose the strategy based on the **actual token type**.

### 2.3. Periodic and orphan do not replace ownership decisions

A **periodic token** can be renewed repeatedly as long as conditions hold. Therefore, at shutdown you must stop the renewal mechanism, and if it is a service token owned by the application, you can revoke it. Merely stopping renewal means the token stays valid until its current period expires.

An **orphan token** does not die merely because a previous parent token was revoked. If issued specifically to a workload, it needs clear TTL, revocation planning, and administrative ownership. Do not configure orphan tokens to solve shutdown issues unless parent independence is genuinely required.

## 3. Who owns the token? Decision matrix

Do not infer token ownership merely from the `VaultToken` class name, the `VAULT_TOKEN` environment variable, or the fact that the token is wired into `VaultTemplate`. You must know **who issued it, who uses it, who would be affected by revoking it, and who is responsible for managing it**.

| Token source / scenario | Typical ownership model | On application shutdown |
| --- | --- | --- |
| `ClientAuthentication` logs in itself, receiving an instance-dedicated service token | Application's session; session manager may govern it | Stop work and use the session manager's shutdown mechanism to revoke if supported and appropriate |
| Dedicated token issued by an issuer solely for this instance, with contract letting app revoke | Shared agreement between app and issuer | May revoke its dedicated token, never touching issuer or parent tokens |
| `TokenAuthentication` using operator-supplied `VAULT_TOKEN` | Unclear; token may be shared | Default to **do not self-revoke**; require explicit ownership agreement |
| Token issued by Vault Agent/sidecar sink where the agent owns lifecycle | Agent/sidecar or token issuer | Coordinate with the agent's cleanup mechanism; avoid blind dual revocation |
| Token shared across multiple replicas | Shared ownership with multiple consumers | One shutting-down replica must never revoke the shared token |
| Workload batch token | Issuer-governed; token is not individually revocable | Enforce minimal TTL and permissions; never force `revoke-self` |
| Parent/admin token used to mint child tokens | Admin/issuer system | Consumers must never revoke the parent to clean up child sessions |

In production, explicitly document an operational mode or contract such as `OWNED_DEDICATED_SERVICE_TOKEN`, `EXTERNALLY_MANAGED_TOKEN`, `SHARED_TOKEN`, or `BATCH_TOKEN`. These are **application-chosen conceptual names**, not standard Spring Vault properties. Enable manual cleanup procedures only after ownership is verified.

### Decision workflow

```mermaid
flowchart TD
    A[Application preparing to shut down] --> B{Does token belong solely to this instance?}
    B -->|No or unsure| C[Stop requests; let token owner handle it]
    B -->|Yes| D{What token type?}
    D -->|Batch| E[Stop using; rely on TTL and issuance policy]
    D -->|Service| F{Does session manager already manage revocation?}
    F -->|Yes| G[Let lifecycle manager clean up once]
    F -->|No| H{Clear revocation permission and mechanism?}
    H -->|Yes| I[Revoke dedicated token with timeout]
    H -->|No| J[Stop using; alert and use issuer-side cleanup]
    G --> K[Close Vault client and application context]
    I --> K
    C --> K
    E --> K
    J --> K
```

Error-prevention rule: **never invoke revocation via both automatic and manual paths on the same token** unless ordering and idempotency are controlled. A successful revocation invalidates the token; a second revocation can fail or trigger unwanted authentication attempts during shutdown.

## 4. How does Spring Vault manage sessions?

`VaultSessionManager` supplies tokens to `VaultTemplate`. `ClientAuthentication` handles login when needed. Implementations and lifecycle configurations differ in capability:

| Component | Role | Shutdown relation |
| --- | --- | --- |
| `ClientAuthentication` | Exchanges workload evidence for a Vault token | Should not be called again merely for shutdown |
| `SimpleSessionManager` | Provides tokens with simple lifecycle management | Do not assume it auto-revokes or auto-renews tokens |
| `LifecycleAwareSessionManager` | Supports token lifecycle tracking, renewal, and cleanup per implementation/config | Typically the natural place to manage revocation of session-owned tokens |
| `VaultTemplate` / `VaultOperations` | Calls KV/Transit/PKI using tokens from session manager | Should not create or revoke tokens inside business services |
| `TokenAuthentication` | Supplies a pre-existing token | **Does not establish app ownership**; especially avoid revoking shared tokens |

For applications using **Spring Cloud Vault**, inspect the lifecycle/session configuration the framework actually builds. For plain **Spring Vault**, inspect the session manager registered via `AbstractVaultConfiguration` or custom beans. APIs, defaults, shutdown hooks, and `revokeOnShutdown` options can differ across **specific versions**; never claim a token is revoked solely from a class name.

A lifecycle manager can handle renew/re-auth near TTL expiry and cleanup when the Spring context stops. However, **automatic revocation** is only reliable when:

1. The token is genuinely owned by that component and revocable.
2. The token type fits and auth/policies permit the operation.
3. The Spring context stops cleanly so lifecycle callbacks execute.
4. Network connectivity to Vault remains up during cleanup.
5. No other component keeps using the token after revocation.

If any condition is missing, your safety plan must still rely on TTLs, policies, and operational revocation mechanisms.

### 4.1. Spring Cloud Vault example: managing workload tokens

An application running in Kubernetes obtains a service account identity from the Pod and logs into Vault:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: KUBERNETES
      kubernetes:
        role: order-service
        kubernetes-path: kubernetes

app:
  vault:
    kv-mount: kv
    secret-path: apps/order-service
```

This illustrates **auth method** configuration, not revocation enable/disable settings. Lifecycle property names and behavior must be checked against **the exact Spring Cloud Vault version in use**. With certain Spring Config Data configurations, the project also needs a compatible `spring.config.import` declaration.

On the Vault side, the role can issue a **dedicated service token**, least-privilege policies, and suitable TTL and renewability. One instance reuses `VaultOperations` across requests; shutdown can rely on the lifecycle manager to clean up the token created for that instance.

When deploying **multiple replicas** under the same role, each replica typically logs in to receive its own token. Revoking a stopping replica's dedicated token must remain isolated from revoking the entire role, parent token, or policies of running replicas.

### 4.2. Static tokens require different handling

Minimal example with plain Spring Vault:

```java
import java.net.URI;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultClientConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create(System.getenv("VAULT_URI")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        return new TokenAuthentication(System.getenv("VAULT_TOKEN"));
    }
}
```

This snippet only illustrates supplying a token via the environment; production requires config validation, TLS/trust, and secret protection. `TokenAuthentication` can be used with either a dedicated token or an externally issued token. **You cannot deduce from Java code alone whether to revoke on shutdown.** If multiple processes share the token, self-revoking when one process stops is wrong.

In particular, when `VAULT_TOKEN` is rotated by Vault Agent or another issuer, the application should not claim ownership of that token. Lifecycle management belongs to the component that actually issues and replaces the token.

## 5. Safe shutdown sequence

The goal of a controlled shutdown sequence is ensuring no request keeps trying to use a token after it has been revoked. Sensible ordering:

1. **Stop accepting new work:** mark readiness down for new requests, stop schedulers/job consumers, and drain from load balancers.
2. **Finish or cancel in-flight work:** wait up to a bounded deadline for in-flight requests to complete, or cancel cleanly per business contract. PKI certificate issuance, Transit batch encryption, and DB transactions need proper error handling.
3. **Clean up separate leases/credentials:** close connections using dynamic credentials and run lease-manager cleanup if that component owns leases. Never assume token revocation replaces closing resources.
4. **Close the Vault session:** stop scheduled renewal/re-auth; if the token is an app-owned dedicated service token, revoke it exactly once via the lifecycle manager or cleanup component.
5. **Close transport and Spring context:** terminate HTTP clients/resources after token-dependent work finishes; log safe shutdown status without printing tokens.

```mermaid
sequenceDiagram
    participant O as Orchestrator / SIGTERM
    participant A as Spring application
    participant W as Business workers
    participant SM as Vault SessionManager
    participant V as Vault

    O->>A: Stop signal
    A->>A: Stop accepting new requests/jobs
    A->>W: Drain/cancel in-flight within deadline
    W-->>A: Remaining work finished
    A->>SM: Close session lifecycle
    opt Dedicated service token with revoke permission
        SM->>V: Revoke this instance's token
        V-->>SM: Ack or error
    end
    A->>A: Close client/context
    A-->>O: Process exit
```

**Graceful shutdown is not a distributed transaction protocol.** A process can die from `SIGKILL`, OOM, network loss, power failure, or exceeding its termination grace period before Vault receives the revoke call. That is why **sensible short TTLs** and **independent operator/issuer revocation** remain mandatory controls.

Never let a shutdown callback hang indefinitely just because Vault is unresponsive. Cleanup must enforce HTTP timeouts, retry caps, and deadlines fitting the runtime's termination grace period.

## 6. How to actively revoke a service token

Vault exposes different token APIs; permissions and the target being revoked matter greatly.

| API / CLI | Used for | Notes |
| --- | --- | --- |
| `POST auth/token/revoke-self` / `vault token revoke -self` | Token of the current request itself | Fits dedicated service tokens that a process is allowed to self-revoke |
| `POST auth/token/revoke` | Revoking a specific token using an appropriately privileged token | Never place an admin token inside a service just to clean itself up |
| `POST auth/token/revoke-accessor` | Revoking by token accessor via an authorized identity | Useful for issuers/operators revoking externally; an accessor is not a login token |
| Revoke parent token | Revoking a token within Vault's lineage tree | Can affect child tokens/leases; dangerous if parent is shared |
| TTL / expiry | Token automatically loses validity on expiration per Vault rules | Safety net when shutdown fails to run or for tokens not individually revocable |

### 6.1. CLI practice on a test Vault

Example for **a test service token used solely by the current process**:

```bash
# Run with the workload's dedicated Vault token identity,
# permitted to call auth/token/revoke-self.
vault token lookup

# Once all token-using operations have stopped:
vault token revoke -self
```

`vault token lookup` does not need to print the secret token to screen; nonetheless, token metadata still needs protection. After `revoke-self` succeeds, **requests using that same token must fail**. Never run this step in scripts holding a root/admin token or a token shared across replicas.

If an administrator needs to revoke a token externally and stored its **accessor** in a session management system, the corresponding admin command applies:

```bash
# Execute only with an appropriately privileged admin/issuer identity.
vault token revoke -accessor "$TOKEN_ACCESSOR"
```

An accessor identifies a token for revocation without storing the consumer's secret token value. Although unusable as a client token, an accessor is still operational metadata whose exposure must be limited, and `revoke-accessor` permission must be tightly controlled.

### 6.2. Checking policy for revoke-self

A workload token needs appropriate permissions if the design requires self-revocation. In many Vault setups, the `default` policy allows a token to call certain self-management endpoints. However, if the application uses `token_no_default_policy` or strict custom policies, **never assume `revoke-self` is automatically allowed**.

Example illustrating the capability to verify in Vault policy:

```hcl
path "auth/token/revoke-self" {
  capabilities = ["update"]
}
```

Grant this capability only to dedicated service tokens **permitted to self-revoke**, and test on the actual auth mount and token type. Never grant `update` on `auth/token/revoke` or `auth/token/create` merely to solve shutdown; those carry far broader privilege scopes.

### 6.3. Conditional manual cleanup example in Spring

**Use only when** the application owns a *dedicated service token* and no other lifecycle manager already handles revoking this token. For shared tokens or Vault Agent-managed tokens, keep this option **disabled**.

```java
import java.util.Collections;
import java.util.concurrent.atomic.AtomicBoolean;

import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;

@Component
public final class OwnedVaultTokenCleanup {

    private final VaultOperations vault;
    private final boolean revokeOwnedTokenOnShutdown;
    private final AtomicBoolean attempted = new AtomicBoolean();

    public OwnedVaultTokenCleanup(
            VaultOperations vault,
            @Value("${app.vault.revoke-owned-token-on-shutdown:false}") boolean enabled) {
        this.vault = vault;
        this.revokeOwnedTokenOnShutdown = enabled;
    }

    @PreDestroy
    public void closeOwnedSession() {
        if (!revokeOwnedTokenOnShutdown
                || !attempted.compareAndSet(false, true)) {
            return;
        }

        try {
            // Uses only this instance's own session token.
            // The revoke-self endpoint can invalidate the token immediately.
            vault.write("auth/token/revoke-self", Collections.emptyMap());
        } catch (RuntimeException failure) {
            // Record error metric/log by category; NEVER print token,
            // request headers, or full payload.
            // Issuer/operator-side cleanup is the recovery path.
        }
    }
}
```

Example property:

```yaml
app:
  vault:
    revoke-owned-token-on-shutdown: false
```

This is an **application-defined opt-in mechanism**, not a standard Spring Cloud Vault property. Flip it to `true` only after verifying: the token is a dedicated service token, self-revocation is permitted, Spring is not already revoking it, and bean destruction ordering keeps Vault transport/session active through the callback. With Spring Boot 3, `jakarta.annotation.PreDestroy` applies; older Spring generations may use a different annotation namespace.

The example deliberately avoids unbounded retries. If revocation fails over the network, the app must still be able to shut down. In practice, emit a secret-free warning log and metric so operators can act; do not silently swallow errors as in this short illustration. **Prefer** leveraging Spring Vault's built-in lifecycle mechanism if it already manages the right token and supports revocation in your version.

Important: `@PreDestroy` ordering does not replace stopping web traffic and draining in-flight work. If requests keep arriving while the revoke callback runs, some requests will fail unexpectedly.

## 7. Choices by token type and specific configuration

### 7.1. Kubernetes auth: dedicated service token per Pod

Typically each Pod uses a Kubernetes service account JWT to log into Vault and receive a token per Vault role. When each Pod receives its own **dedicated service token**, token lifecycle can be delegated to the session manager. When a Pod receives SIGTERM, marks readiness down, and shuts down gracefully, the session manager can revoke the token if enabled/supported.

However, if a Pod is killed with no time for callbacks, the token can survive until its TTL expires. Configure the Vault role with an appropriate TTL, monitor active token counts, restrict permissions, and verify JWT refresh for re-auth.

Another Pod sharing the same Kubernetes role still has its own token; do not revoke its token or alter the whole role just to clean up the current session.

### 7.2. AppRole: never confuse SecretID with client token

In AppRole, `role_id` and `secret_id` are **login credentials**, distinct from the `client_token` Vault returns. On application shutdown:

- You can revoke the **instance's own client token** if it is an instance-owned service token.
- That does not mean deleting the AppRole role, revoking an issuer token, or invalidating all other SecretIDs in the system.
- If the SecretID is single-use, it was already consumed on login; re-auth requires a mechanism to issue a new SecretID.
- If the SecretID still has remaining uses and TTL, revoking the client token **does not automatically revoke the SecretID**. Only the issuer/admin should decide when to destroy remaining bootstrap credentials.

### 7.3. Cloud auth: AWS IAM, GCP, Azure

With AWS/GCP/Azure auth, IAM/JWT/managed identity evidence obtains a Vault token. Revoking the application session's Vault token **does not revoke the cloud principal itself**. Conversely, disabling a workload IAM role or cloud identity does not always invalidate an already issued Vault token immediately before Vault revocation or TTL expiry.

On shutdown, handle the Vault client token according to ownership, token type, and policy. Modifying cloud IAM permissions, rotating credentials, or deleting workload identities belongs to a separate workflow. Never use cloud admin privileges as a substitute for Vault token cleanup.

### 7.4. Vault Agent or token injector

Vault Agent can handle authentication, renewal, and token delivery to the workload. In that setup the Java app is typically a **consumer**, not the issuer/owner. Inspect the deployment contract: does the agent self-revoke, merely stop renewing and let TTL expire, or share one token across multiple processes?

When unsure, default to having the consumer stop using the token and let the agent/issuer manage revocation. Never enable `@PreDestroy` `revoke-self` just because a token appears in a file sink or environment variable.

### 7.5. Batch tokens

Never configure a `revoke-self` callback pretending a batch token is a service token. Control lifetime at the issuer with short TTLs and least-privilege policies. If a workload requires exact revocation at shutdown time, evaluate whether batch tokens truly fit that security requirement or whether switching to dedicated service tokens is warranted.

## 8. Failure scenarios during shutdown

| Symptom | Common cause | Remediation |
| --- | --- | --- |
| `revoke-self` returns `403` | Token lacks endpoint permission, already expired, or policy mismatch | Check capabilities, token type, and session state; never add broad admin permissions |
| `revoke-self` fails on batch token | Batch tokens do not support individual revocation | Rely on TTL and issuance policy; revisit token type choice |
| One replica shuts down, another loses access | Two replicas shared a token or revoked a parent token | Issue dedicated tokens per replica; fix ownership and policies |
| Token remains valid after app stops | Callback skipped due to kill/OOM; network loss; externally managed token | Rely on TTL, track via audit/accessor, clean up from operator/issuer |
| Shutdown hangs for a long time | HTTP timeout/retry on cleanup too long, Vault unreachable | Set deadlines and timeouts; never block process exit indefinitely |
| `403` errors after stopping new traffic | In-flight work did not finish before revocation | Quiesce/drain requests and background jobs before revoking |
| Both revoke and re-auth/login seen simultaneously | Session manager didn't stop renew/re-auth or duplicate cleanup ran | Enforce clear ownership, shutdown ordering, and a single cleanup path |
| Database leases or certificates affected | Dynamic secrets tied to the revoked token | Plan pool/lease manager shutdown and rotation per backend |
| Revocation "succeeds" yet requests still work | Revoked wrong token, requests use a new token or another proxy/identity | Check accessor and session identity; verify server-side with the known token |

**Never log tokens to debug.** When tracing is needed, use accessors, authorized metadata/audit logs in a secure environment, and restrict viewing permissions. Application logs should only record error codes, sanitized operation names, and cleanup status.

## 9. Integration testing token revocation

A thorough test suite must demonstrate both the **happy path** and the **do-not-revoke path**.

### 9.1. Setup

Use a test Vault (for example via Testcontainers), enable KV v2 at `kv/`, and create a read-only policy for `kv/data/apps/order-service`. Configure an auth method such as AppRole or Kubernetes so Vault issues a **dedicated service token** per instance. Prepare external admin credentials solely for verifying token state; never put a root token into production code.

### 9.2. Test cases to run

1. **Instance-owned token:** start the app, log in once via the chosen auth method, and read secrets via `VaultOperations`. Record the accessor through controlled administrative tooling.
2. **Graceful shutdown:** stop accepting requests, finish jobs, then shut down the context. Confirm the lifecycle path or cleanup sent `revoke-self` if enabled and Vault accepted it.
3. **Verify on Vault:** using an authorized admin tool, inspect the token/accessor after shutdown; requests using the old token must be rejected. Never trust a "cleanup started" log alone.
4. **Shared token:** issue one shared token to two test clients. Configure the consumer in externally-managed mode; stop one client and verify the remaining client can still use the token.
5. **Batch token:** issue a batch token with a short TTL. Stop the app and verify cleanup does not attempt individual revocation; the token expires per policy.
6. **Vault network cut:** stop the app when Vault is unreachable; verify callbacks do not hang past the termination deadline and emit an alert. Afterward, clean up the token via issuer/operator.
7. **Abrupt kill:** simulate an ungraceful kill. Verify safety does not depend on `@PreDestroy` and that TTL/monitoring cover the remaining exposure.
8. **Two replicas with separate tokens:** stop one replica and confirm the other replica's token stays valid and can read KV; if access is lost, inspect token sharing and parent lineage.

### 9.3. Test categories

- **Unit test:** verify the decision policy: only dedicated service tokens enter the revocation path, while shared/batch/external tokens never call `revoke-self`; callbacks execute at most once.
- **Integration test:** a real Vault in a test environment proves the token is revoked server-side and any child tokens/leases behave as expected.
- **Lifecycle test:** start and close a Spring context with real configuration, checking shutdown ordering, timeouts, in-flight traffic, and the actually enabled session manager mechanism.
- **Operational test:** Kubernetes rolling updates / SIGTERM / SIGKILL, network loss, and autoscaling; observe whether tokens remain active after a Pod disappears and verify TTL expiration.

Never use a mocked `VaultTemplate` to claim a Vault token was actually revoked. Mocks only prove Java called an API; verify server responses and token validity in integration tests.

## 10. Pre-production checklist

- Identify **token type** (`service` or `batch`), parent/orphan lineage, and renewable/periodic attributes.
- Document the **token owner**: Spring session manager, application, Vault Agent, issuer, or operations platform.
- For dedicated service tokens, choose **one** tested revocation mechanism: lifecycle manager or manual cleanup; never run both redundantly.
- For shared/external tokens, never let individual replicas revoke the shared token. Separate tokens per replica if independent revocation is required.
- For batch tokens, rely on short TTLs and restrictive policies; never promise individual revocation.
- Ensure requests/jobs have drained before revocation and transport stays alive through cleanup.
- Bound timeouts, retries, and termination grace; treat shutdown revocation as **best effort** since crashes and network outages happen.
- Enforce TLS, least privilege, zero token logging, and store accessors/audit metadata in restricted channels.
- Design dynamic secret lease and credential lifecycles separately; check impact when revoking parent/service tokens.
- Test graceful shutdown, force kill, `403`, token expiration, shared tokens, batch tokens, and multi-replica setups.

**Key takeaway:** Revoking tokens on application shutdown must be guided by **token type, ownership, and session management configuration**. A dedicated service token can be safely revoked after work drains via the proper Spring Vault mechanism. Batch tokens or externally managed tokens require TTLs and issuance/revocation controls in the right place. `VaultSessionManager` centralizes session lifecycle, while TTLs and policies remain the safety net when cleanup cannot run.
