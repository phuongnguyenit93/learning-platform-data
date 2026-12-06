# Issuing a New SecretId on Application Redeployment

## 1. Objectives and Real-World Deployment Problem

In the **AppRole Authentication** chapter of **SPRING_VAULT**, a Java application can use `AppRoleAuthentication` to log in to HashiCorp Vault with a **RoleID + SecretID**. However, a SecretID issued for a previous launch **cannot automatically be reused** on the next deployment: it may have expired, exhausted its login count, been revoked, or been delivered as a single-use response-wrapping token.

This lesson answers the core question: **how do you issue a fresh SecretID for every deploy/redeploy, rolling update, or autoscaling event without hard-coding credentials, reusing consumed tokens, or interrupting service availability?**

After this lesson, you will be able to:

- Explain the differences among **application version**, **instance**, **AppRole**, **SecretID**, and **client token**.
- Design a deployment flow where a provisioner mints a **new SecretID per new instance**, keeps RoleID stable when appropriate, and delivers credentials over a trusted channel.
- Use `vault write -wrap-ttl=... -f auth/approle/role/<role>/secret-id` to deliver a **short-lived wrapping token**, then configure `SecretId.wrapped(...)` in Spring Vault.
- Choose among `SecretId.provided(...)`, `SecretId.pull(...)`, and `SecretId.wrapped(...)` based on real-world lifecycles.
- Handle rolling deployments, blue-green deployments, rollbacks, pipeline retries, autoscaling, credential expiration, and interrupted unwraps.
- Understand how SecretID TTL/use limits, Vault client tokens, `SessionManager`, and KV v2 policies interact.
- Build an operational checklist and integration tests proving a new app obtains a valid token while unauthorized requests remain blocked.

Examples use **Spring Vault Core 4.1.x**, Java 17+, HashiCorp Vault AppRole, and KV v2. Local HTTP commands are strictly for **lab/test**; production must use verified HTTPS/TLS. Never put real credentials into source code, Docker images, CI output, tickets, or documentation.

## 2. Why Does Redeployment Require Considering a New SecretID?

Suppose `report-worker` has:

- RoleID `R` created by Vault and bound to AppRole `report-worker`.
- SecretID `S1` issued for the `v1` instance.
- Vault client token `T1` received after `v1` logged in successfully.
- A pipeline preparing to launch version `v2` on a new instance.

If `S1` has `secret_id_num_uses=1`, only the very first login with `S1` works. If `S1` has a 10-minute TTL, an instance starting after 10 minutes also cannot use that credential for a new login. If `S1` was delivered as **wrapping token `W1`**, `W1` lost validity the moment instance `v1` unwrapped it once.

For instance `v2` to log in, the provisioner issues **`S2` and, when using wrapping, `W2`**. RoleID can remain unchanged if the role has not changed. Updating the image from `v1` to `v2` **does not** cause Vault to generate a new SecretID automatically.

### 2.1. Distinguishing What Can Be Reused

| Component | Reusable Across Redeploys? | Conditions |
| --- | --- | --- |
| **AppRole name** (`report-worker`) | Yes | Role permissions and settings still fit |
| **RoleID** | Usually yes | RoleID has not been rotated/revoked and is still delivered securely |
| **SecretID** | Should not be by default | Only reusable if TTL/uses/constraints permit; prefer per-instance issuance |
| **Wrapping token** | **No**, once unwrapped | Single-use token; every deploy/instance needs a fresh token |
| **Vault client token** | Never copy across instances | Token carries policies, TTL, session context, and dedicated lifecycle management |
| **Docker image/JAR** | Yes | Credentials must be injected **at runtime**, never baked into the artifact |

**Rule of thumb:** redeploying the exact same image is still **a brand-new bootstrap session**, so issue credentials per **new instance/run**, not per image tag. Rolling back an image does not mean rolling back a SecretID.

### 2.2. Four Independent Lifecycles

~~~mermaid
flowchart LR
    A["Deploy instance v2"] --> B["Provisioner issues SecretID S2"]
    B --> C["Vault response-wraps into W2"]
    C --> D["Runtime receives W2, RoleID"]
    D --> E["Spring Vault unwraps W2 -> S2"]
    E --> F["AppRole login -> client token T2"]
    F --> G["VaultTemplate reads KV v2"]
    G --> H{"Token T2 still valid?"}
    H -- "Yes / renewable" --> G
    H -- "New login needed" --> I["Issue fresh credentials before re-auth"]
    I --> B
~~~

- **SecretID TTL:** measured from when Vault issues the SecretID, not when the pod becomes ready.
- **SecretID use count:** caps how many times the SecretID can log in, not how many KV reads the client token can perform.
- **Wrapping token TTL:** measured from when the response is wrapped; usually shorter than SecretID TTL and unwrapped only once.
- **Client token TTL:** starts after AppRole login; token can be renewed within Vault limits where eligible.

Never assume `LifecycleAwareSessionManager` mints new SecretIDs or wrapping tokens automatically. It manages **client token** renewal; whenever the client token must re-authenticate, the credential acquisition path must still be viable.

## 3. Choosing a SecretID Re-Issuance Model Before Writing the Pipeline

| Spring Vault Strategy | Component Issuing SecretID | Injected Credentials | When Instance Needs a New Login |
| --- | --- | --- | --- |
| `RoleId.provided + SecretId.provided` | Provisioner outside Java | RoleID + actual SecretID | Old credential may be TTL/use exhausted; must supply new SecretID if invalid |
| `RoleId.provided + SecretId.wrapped` | Provisioner outside Java | RoleID + SecretID wrapping token | Old wrapping token already unwrapped; must receive a fresh wrapper |
| `RoleId.provided + SecretId.pull` | Application itself with bootstrap Vault token | RoleID + bootstrap token | Can request a new SecretID if bootstrap token remains valid and authorized |
| `RoleId.pull + SecretId.pull` | Application itself with bootstrap Vault token | Bootstrap token + AppRole name | Can fetch both if bootstrap token has both ACLs and TTL/uses left |
| Other workload auth (Kubernetes/IAM/OIDC) | Platform-native Vault auth method | Workload identity | Can eliminate pipeline SecretID distribution altogether |

**Lesson focus:** `provided RoleID + wrapped SecretID`. This design separates **SecretID issuance** from the Java workload: the provisioner holds the ACL to create credentials; runtime receives only RoleID and a short-lived wrapping token.

Do not mechanically call `SecretId.provided(...)` "Vault push mode." In Vault terminology, **pull mode** refers to Vault generating a SecretID via the `secret-id` endpoint; **push mode** is an external caller registering a custom SecretID via `custom-secret-id`. In Spring Vault, `provided` simply means credentials are already supplied when configuring the client.

**Model selection criteria:** how long the application runs, whether it can re-authenticate without restarting, whether a broker can supply fresh credentials at runtime, whether a bootstrap token may live in the JVM, and whether the platform offers native workload identity.

## 4. Setting Up Vault: Role, Policy, and Provisioner Permissions

The hands-on steps create an AppRole named `report-worker` authorized to read only one dummy secret in KV v2.

### 4.1. Prepare the Lab Environment

Assume Vault is initialized/unsealed and the admin shell has a privileged token:

~~~bash
# Use HTTP only for local/dev.
export VAULT_ADDR="http://127.0.0.1:8200"

# Run only if auth/approle does not exist yet:
vault auth enable approle

# Run only if secret/ is not yet a KV v2 mount:
vault secrets enable -path=secret -version=2 kv

# Dummy data for testing:
vault kv put secret/apps/report-worker status="ready"
~~~

If a mount already exists, check existing mounts and skip the duplicate enable command. Never run commands that alter roles or policies on a production Vault during lab exercises.

### 4.2. Business Policy for the AppRole Token

Create `report-worker-read.hcl`:

~~~hcl
path "secret/data/apps/report-worker" {
  capabilities = ["read"]
}
~~~

Register it:

~~~bash
vault policy write report-worker-read report-worker-read.hcl
~~~

For KV v2, the API URL for reading data is `secret/data/apps/report-worker`, even though the CLI uses `vault kv get secret/apps/report-worker` and Spring Vault passes the logical path `apps/report-worker` under mount `secret`.

Never casually grant `create`, `update`, `delete`, or `list` to a workload that only needs to read one secret.

### 4.3. AppRole with Single-Use SecretIDs

~~~bash
vault write auth/approle/role/report-worker \
    bind_secret_id=true \
    token_policies="report-worker-read" \
    secret_id_ttl=10m \
    secret_id_num_uses=1 \
    token_ttl=30m \
    token_max_ttl=2h \
    token_type=service \
    token_num_uses=0

vault read auth/approle/role/report-worker
~~~

Meaning of these limits:

- `bind_secret_id=true`: every login requires both RoleID and SecretID.
- `secret_id_ttl=10m`: new SecretIDs have a finite lifetime; in long deployment queues they could expire before the pod starts.
- `secret_id_num_uses=1`: each new SecretID allows only one login. Unsuitable for sharing across replicas.
- `token_ttl=30m` / `token_max_ttl=2h`: separate client token lifecycle, still bounded by Vault settings.
- `token_num_uses=0`: no cap on the number of requests using the client token under this parameter.
- `token_policies`: workload token can only read KV per `report-worker-read`.

This configuration is **illustrative**. A long-running service must design renewal/re-authentication before enforcing single-use SecretIDs. If Vault caps client tokens at a 2-hour max TTL, an instance running for many hours may need to re-login; the startup wrapper **cannot be unwrapped again**.

### 4.4. Minimal Policy for the Provisioner

Create `report-worker-provisioner.hcl` on the admin machine:

~~~hcl
# Read RoleID when needed to inject into an instance.
path "auth/approle/role/report-worker/role-id" {
  capabilities = ["read"]
}

# Issue a new SecretID for an instance.
path "auth/approle/role/report-worker/secret-id" {
  capabilities = ["update"]
}
~~~

Load the policy:

~~~bash
vault policy write report-worker-provisioner \
    report-worker-provisioner.hcl
~~~

The provisioner token should be issued via an **authenticated pipeline/broker identity** and carry only required permissions. Never use a root token in routine jobs, and never attach this policy to Java's AppRole client token.

If the provisioner must look up or destroy SecretIDs via accessor, grant the corresponding permissions explicitly:

~~~hcl
path "auth/approle/role/report-worker/secret-id-accessor/lookup" {
  capabilities = ["update"]
}

path "auth/approle/role/report-worker/secret-id-accessor/destroy" {
  capabilities = ["update"]
}
~~~

Do not add accessor management permissions if the credential issuer has no revocation role. Every privilege expansion must correspond to an actual operational workflow.

## 5. Issuing a New SecretID per Deployment

### 5.1. Issuing a Standard SecretID

Vault endpoint to create a new SecretID:

~~~http
POST /v1/auth/approle/role/report-worker/secret-id
X-Vault-Token: <PROVISIONER_TOKEN>
Content-Type: application/json

{
  "ttl": "5m",
  "num_uses": 1
}
~~~

A normal response contains `secret_id` and `secret_id_accessor`. They are **different**:

- `secret_id` is the credential used for `auth/approle/login` together with RoleID.
- `secret_id_accessor` is a management handle for looking up or destroying the credential under appropriate ACLs; **it cannot replace SecretID at login**.

If supplying raw SecretIDs through a trusted injection channel, the app uses `SecretId.provided(secretId)`. In multi-stage pipelines, consider **response wrapping** so intermediaries never hold raw SecretIDs.

### 5.2. Issuing a Response-Wrapped SecretID

In a lab session using the provisioner token:

~~~bash
# Each run creates a NEW SecretID and a NEW response-wrapping token.
vault write -wrap-ttl=90s -f \
    auth/approle/role/report-worker/secret-id
~~~

The Vault CLI prints the wrapping token, TTL, and creation path instead of printing the SecretID. Illustrative output:

~~~text
wrapping_token:               <WRAPPING_TOKEN_W2>
wrapping_token_ttl:           1m30s
wrapping_token_creation_path: auth/approle/role/report-worker/secret-id
~~~

**Production:** keep wrapping tokens out of CI logs. The provisioner should call Vault over TLS API, hold the wrapping token in a secret broker or orchestrator injection channel, and deliver it to **exactly one instance**.

HTTP equivalent:

~~~http
POST /v1/auth/approle/role/report-worker/secret-id
X-Vault-Token: <PROVISIONER_TOKEN>
X-Vault-Wrap-TTL: 90s
Content-Type: application/json

{}
~~~

The `X-Vault-Wrap-TTL` header instructs Vault to wrap the **SecretID issuance response**. What returns to the provisioner contains `wrap_info.token`, `wrap_info.ttl`, and `wrap_info.creation_path`, without exposing the raw SecretID in the outer response.

### 5.3. Avoiding Accessor Confusion with Response Wrapping

When a response is wrapped, `secret_id_accessor` sits inside the **inner response**, returned only after unwrapping. The provisioner **does not automatically know the accessor from `wrap_info` alone**. Therefore:

- Do not assume the provisioner can always record `secret_id_accessor` immediately when minting the wrapper.
- If workflows require revoking a specific deployment's credential, build an authorized tracking design: either the recipient reports the accessor over a secure control channel, or the provisioner tracks inventory/accessors per Vault privileges alongside non-sensitive metadata.
- Never unwrap the token inside the provisioner just to read the accessor and then forward the **same wrapping token** to the app; that token will already be consumed.
- With `num_uses=1` SecretIDs, once login succeeds the credential has zero uses left, so tracking/destroying the SecretID may no longer be an effective revocation control; issued client tokens must be handled **separately**.

Using metadata such as `deployment_id` or `instance_id` aids traceability, but **never put sensitive data** in metadata because SecretID metadata can appear in audit logs in plaintext.

## 6. Safe Per-Instance Deployment Workflow

Suppose a team deploys `report-worker:v2` to Kubernetes or another container platform. Administrative steps stay in the **control plane**, while the Java application only logs in and executes business calls.

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as Pipeline / Deployment Controller
    participant P as Secret Provisioner
    participant Vault as HashiCorp Vault
    participant App as Java instance v2
    participant KV as KV v2
    CI->>P: Prepare instance v2 with deployment_id
    P->>Vault: Read RoleID via provisioner permissions if needed
    P->>Vault: POST secret-id + X-Vault-Wrap-TTL
    Vault-->>P: wrap_info.token = W2
    P-->>CI: Transfer W2 over secret channel
    CI-->>App: Inject RoleID + W2 at startup
    App->>Vault: sys/wrapping/unwrap (W2)
    Vault-->>App: SecretID S2; W2 is no longer reusable
    App->>Vault: auth/approle/login (RoleID, S2)
    Vault-->>App: client token T2 + policy + TTL
    App->>KV: GET data using T2
    KV-->>App: Result if authorized
    App-->>CI: Readiness PASS
    CI->>CI: Shift traffic to v2
    CI->>CI: Drain/shutdown instance v1
~~~

**Recommended operational sequence:**

1. **Create deployment identity:** the system assigns a non-secret `deployment_id`/`instance_id`. Each new replica gets its own bootstrap cycle.
2. **Prepare roles and policies** with IaC ahead of rollout; never let an app pipeline arbitrarily grant broad policies.
3. **Just-in-time provisioning:** issue the wrapper only when the instance is about to start so TTL does not burn away in long queues.
4. **Deliver to one recipient:** RoleID and wrapping token travel via a secret broker or access-restricted runtime injection; never use public ConfigMaps, build args, or logs.
5. **Check provenance (if required by design):** verify the wrapping token's `creation_path` matches the SecretID endpoint before unwrapping.
6. **Start Java:** Spring Vault unwraps and logs in. Mark the instance ready only after verifying Vault access and essential dependencies.
7. **Shift traffic:** during rolling updates or blue-green cutovers, keep old instances alive until the new instance passes readiness.
8. **Cleanup and revocation:** after draining old sessions, handle client tokens/secrets per lifecycle rules and remove the old instance's access to secret injection.

Never attach a wrapper to **a shared Deployment object** if multiple replicas will read and unwrap the same value. A response-wrapping token **can only be used once**, so every replica must receive its own wrapping token.

### 6.1. Why Issue Right Before Instance Startup?

Consider:

~~~text
10:00:00   Pipeline issues SecretID S2 and wrapper W2 (wrapper TTL = 90 seconds)
10:00:15   Image pull begins
10:01:40   Scheduler assigns a new node
10:01:50   Java attempts to unwrap W2
~~~

In this timeline, `W2` passed its 90-second window before Java could unwrap it. SecretID `S2` may still have 10 minutes of TTL left, yet the application **cannot retrieve the wrapped response** using expired `W2`.

The fix is not setting `secret_id_num_uses=0`, since that governs **login count** rather than extending wrapper TTL. Proper solutions include minting wrappers closer to container startup, reducing queue latency with warm capacity, or tuning wrapping TTLs based on measured latency and security policy.

### 6.2. Checking `creation_path` Before Unwrapping

A valid wrapping token does not automatically prove it holds a SecretID for the intended role. Metadata can be inspected via:

~~~http
POST /v1/sys/wrapping/lookup
Content-Type: application/json

{
  "token": "<WRAPPING_TOKEN_W2>"
}
~~~

The result must show `creation_path` equal to:

~~~text
auth/approle/role/report-worker/secret-id
~~~

`lookup` does not consume the wrapper; `unwrap` consumes the single-use token. Perform lookup against a trusted Vault server over TLS with appropriate policy; never log real tokens.

In the direct Spring Vault setup, `SecretId.wrapped(...)` unwraps automatically and **does not enforce every provisioning provenance rule by itself**. If pre-unwrap verification is mandatory, place a controlled bootstrap layer in runtime/provisioner to inspect metadata before handing the untouched wrapper to Spring Vault.

## 7. Spring Vault Java: Receiving a Fresh Wrapped SecretID per Deploy

### 7.1. Configuring `ClientAuthentication`

A Spring Vault Core application can receive RoleID and a **fresh wrapping token** via environment variables or a secret file mount scoped to **that specific instance**:

~~~java
package example.vault;

import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class ReportWorkerVaultConfiguration
        extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Production must use HTTPS with proper CA/truststore.
        return VaultEndpoint.from(URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String roleId = requiredEnv("VAULT_ROLE_ID");
        String wrappingToken =
                requiredEnv("VAULT_SECRET_ID_WRAPPING_TOKEN");

        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .path("approle")
                        .roleId(RoleId.provided(roleId))
                        .secretId(SecretId.wrapped(
                                VaultToken.of(wrappingToken)))
                        .build();

        return new AppRoleAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required runtime configuration: " + name);
        }
        return value;
    }
}
~~~

Explanation:

- `.path("approle")` is the auth method mount; if Vault mounts it at `auth/team-approle`, use `.path("team-approle")`.
- `RoleId.provided(...)` accepts the already-provisioned RoleID; it does not call the `role-id` endpoint.
- `SecretId.wrapped(VaultToken.of(wrappingToken))` takes an unused wrapping token. Spring Vault unwraps it to obtain the SecretID before logging in.
- `AppRoleAuthentication` implements `ClientAuthentication`. After login, `SessionManager` holds/renews the client token according to token capabilities and Spring Vault configuration.
- `new AppRoleAuthentication(options, vaultClient())` matches Spring Vault 4.1.x. Older versions may use `RestOperations` or `RestClient`; verify your dependency version.

**Security:** never log RoleID, wrapping tokens, unwrapped SecretIDs, or client tokens. `requiredEnv` intentionally prints only the **missing setting name**, never its value. While environment variables are convenient for demos, permission-restricted secret file mounts or a broker aligned with platform policy may be safer in production.

### 7.2. Reading KV v2 via `VaultTemplate`

~~~java
package example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class ReportWorkerSecrets {

    private final VaultTemplate vaultTemplate;

    public ReportWorkerSecrets(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String deploymentStatus() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("apps/report-worker");

        if (response == null) {
            throw new IllegalStateException("Vault secret not found");
        }
        Map<String, Object> data = response.getRequiredData();
        Object status = data.get("status");

        if (!(status instanceof String value)) {
            throw new IllegalStateException(
                    "Vault field 'status' missing or invalid");
        }
        return value;
    }
}
~~~

With the lab entry `status="ready"`, this returns `ready` if login and policy match. Java's logical path is `apps/report-worker` under mount `secret`; the KV v2 read ACL is `secret/data/apps/report-worker`.

Do not equate **Spring Context startup completing** with **AppRole authentication succeeding**. Depending on beans and when `VaultTemplate` is invoked, login may occur on the first request needing a token. If readiness depends on Vault, add an explicit, timeout-bounded check that never exposes business secrets.

### 7.3. If the Platform Supplies SecretID Directly

In an environment where a secret broker reliably injects raw SecretIDs at runtime, simply swap the options block:

~~~java
AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.provided(requiredEnv("VAULT_SECRET_ID")))
                .build();
~~~

**Do not misunderstand:** a directly provided SecretID must still be a **fresh/valid credential** for that deployment. `SecretId.provided(...)` neither requests new SecretIDs nor refreshes the string already loaded into the bean.

### 7.4. If Java Is Permitted to Pull Fresh SecretIDs Itself

Another option is supplying a narrowly scoped bootstrap Vault token to Java:

~~~java
VaultToken bootstrapToken = VaultToken.of(
        requiredEnv("VAULT_APPROLE_BOOTSTRAP_TOKEN"));

AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .appRole("report-worker")
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.pull(bootstrapToken))
                .build();
~~~

Here, the bootstrap token must have `update` on `auth/approle/role/report-worker/secret-id`. The app can request a fresh SecretID at login **while the bootstrap token retains TTL, permissions, and uses**. In return, a bootstrap token able to mint credentials is a **high-value secret** that must be protected rather than eliminating credential risk.

For workloads that already have trusted Kubernetes or Cloud IAM identities, consider using the native auth method directly instead of issuing a long-lived bootstrap token just to mint AppRole SecretIDs.

## 8. Rolling Updates, Blue-Green, and Rollbacks

### 8.1. Rolling Deployment Without Cutting Off Old Sessions Early

A zero-downtime rollout strategy should operate like this:

~~~text
Initial state:
    v1: pod A (T1), pod B (T2) serving traffic

Rollout:
    1. Controller creates pod C (v2)
    2. Provisioner issues SecretID S3 and wrapper W3 for C
    3. Pod C unwraps W3 and completes AppRole login -> T3
    4. C's readiness confirms Vault API and critical dependencies
    5. Shift partial traffic to C
    6. Drain pod A; then create pod D with its own S4/W4
    7. Drain pod B once D is ready

Do not do:
    Share W3 across pods C and D
    Terminate A and B before C authenticates successfully
~~~

Each instance has **its own SecretID**. RoleID can stay identical because all instances belong to the same AppRole, while Vault issues a distinct client token per instance.

If your current setup cannot inject per-pod secrets, never put a single-use wrapping token into a shared Deployment spec read by all replicas. Refactor the broker/sidecar/controller architecture before scaling out.

### 8.2. Blue-Green: Two Coexisting Environments

With `blue` serving live traffic and `green` preparing to take over:

- `blue` retains its issued tokens according to its own lifecycle.
- Every `green` instance receives a fresh SecretID; verify readiness from the actual egress network.
- Switch traffic only after `green` is healthy and stable.
- If `green` fails, rolling traffic back to `blue` **does not reuse** `green`'s wrappers.
- When retiring `blue`, clean up remaining tokens and secret injections per security procedures.

Keeping old sessions alive during the overlap window increases active client token count, which is a normal part of controlled rollouts. Monitor tokens/leases and size resources accordingly.

### 8.3. Image Rollbacks Must Receive Fresh Credentials

Suppose `v2` has a bug and the pipeline re-launches image `v1` as **new instance E**. Even though the code reverts to an earlier version:

~~~text
Incorrect:
    rollback v2 -> v1
    reuse W1 from the previous v1 deployment

Correct:
    rollback v2 -> v1
    provisioner issues new S5 and W5 for instance E
    E unwraps W5, runs AppRole login, and passes readiness
~~~

Wrapping token `W1` was already consumed or passed its TTL; SecretID `S1` may be out of uses or expired. **Credentials are tied to instance lifecycles, never to container image tags.**

### 8.4. Pipeline Retries: Avoiding False Assumptions

A deploy job can retry due to scheduling, network, or health check failures. Never assume "same `deployment_id`" implies "same wrapping token is still usable."

On retry:

1. Determine whether the previous instance ran and whether the token may already have been unwrapped.
2. Unless you are certain the token is untouched, **do not infinitely retry unwrapping**.
3. For a new bootstrap instance, have the provisioner issue a **new SecretID + new wrapping token**; avoid accidentally revoking tokens still serving live traffic.
4. Track non-sensitive control records such as `deployment_id`, `instance_id`, `issue_time`, and delivery state for correlation; keep credentials in a dedicated secret store.
5. Enforce quotas and monitor issuance counts so a looping failed pipeline cannot mint unbounded credentials.

Vault does not make its SecretID issuance API idempotent on a client-supplied `deployment_id`. Every call to `secret-id` can create a brand-new credential; **pipeline idempotency is the control plane's responsibility**.

## 9. Revocation, Accessors, and Differences from Client Tokens

### 9.1. Should You Destroy the Old SecretID Immediately When v2 Is Ready?

There is no single answer for every architecture:

- With `secret_id_num_uses=1`, the SecretID is already exhausted right after login; destroying the SecretID does not manage issued client tokens.
- With `secret_id_num_uses>1`, an unrevoked old SecretID with remaining uses could still allow new logins. Once the old instance definitely needs no re-auth, clean up/revoke per rotation policy.
- During a rolling update, **do not accidentally revoke the token currently used by the old instance** before draining completes.
- In a SecretID leak incident, evaluate issued AppRole client tokens; **destroying a SecretID does not automatically revoke those tokens**.

A workflow may keep a bounded overlap window to prevent downtime before revoking old credentials. Overlap duration should balance availability needs against security risk.

### 9.2. Destroying a SecretID via Accessor

If an authorized provisioner or inventory system holds the `secret_id_accessor` of the credential to revoke:

~~~bash
vault write auth/approle/role/report-worker/secret-id-accessor/destroy \
    secret_id_accessor="<ACCESSOR_LAB>"
~~~

This endpoint blocks **new** AppRole logins using that SecretID. An accessor is not a SecretID and cannot substitute for a SecretID at login. If the provisioner only received a wrapped response, remember the accessor may reside inside the wrapped payload; tracking accessors requires an authorized management flow—**never blindly wipe other credentials on the same role**.

### 9.3. Regarding Already-Issued Client Tokens

After the app logs in, Vault returns a **client token** with its own TTL and policies. That token can keep working after the SecretID expires or runs out of uses. When you need to immediately stop a compromised instance, evaluate **token revocation** based on instance token tracking, session managers, audits, and token hierarchies.

Revoking all tokens for an entire AppRole just because one deployment instance failed is discouraged unless responding to a major incident where the blast radius is acceptable. Overly broad revocation disrupts healthy replicas.

## 10. Long-Term Lifecycle and Limits of `SecretId.wrapped(...)`

### 10.1. Successful Startup Does Not Guarantee Multi-Day Continuity

With the illustrative role:

~~~text
SecretID S2:     ttl=10m, num_uses=1
Wrapping W2:     ttl=90s, single unwrap
Client token T2: initial ttl 30m, renewal ceiling governed by role/Vault
~~~

If Java logs in successfully at 10:00, wrapping token `W2` is unusable afterward, and SecretID `S2` is out of uses. `T2` can stay valid and be renewed while Vault allows. Once `T2` must be replaced after hitting renewal limits or revocation, the app **cannot re-unwrap `W2`**.

Hence, `SecretId.wrapped(VaultToken.of(...))` with static environment variables only solves **initial bootstrapping**. It is not a continuous SecretID replenishment mechanism for a long-running JVM.

### 10.2. Three Design Approaches for Long-Running Services

| Approach | Benefit | Conditions |
| --- | --- | --- |
| **Coordinated restarts with fresh wrappers** | Simple; every instance goes through a clean bootstrap | Controller must supply fresh per-instance credentials before tokens force re-login |
| **Secret broker with rotation/refresh API** | Fetches fresh credentials while JVM keeps running | Requires recreating `ClientAuthentication`/session or a compatible provider; test races/failures |
| **Pull / workload identity** | Acquires new credentials/tokens without stale wrappers | Bootstrap identity/token must be managed and refreshable with least-privilege ACLs |

Do not simply update an environment variable or secret mount and expect an already-constructed `AppRoleAuthenticationOptions` to pick up new values automatically. Depending on architecture, re-initialize beans/clients/sessions or adopt an auth mechanism built for continuous rotation.

### 10.3. When to Avoid CI-Driven AppRole Wrapping

If a service spawns hundreds of replicas continuously, faces long startup queues, restarts frequently, or already runs on Kubernetes/cloud workload identity, having CI mint per-replica wrappers can be fragile to operate. Consider evaluating:

- Direct Kubernetes Auth, IAM/OIDC/cloud auth with Vault.
- Vault Agent or a broker handling auth and workload token delivery.
- Policy-driven KV, Transit, and PKI access without manual SecretID distribution.

The goal is not using AppRole at any cost, but **ensuring workload identities receive least-privilege access and can recover cleanly when credentials or tokens expire**.

## 11. Common Errors During Redeployment

| Symptom | Failure Point | Possible Cause | Resolution |
| --- | --- | --- | --- |
| Pod v2 starts and reports unwrap error | `sys/wrapping/unwrap` | Wrapper already used, TTL expired, or delivered to wrong instance | Issue fresh SecretID and wrapper; check pipeline timing |
| First pod works, subsequent pods fail | Distribution | Multiple replicas received the same wrapping token | Issue a distinct wrapping token per instance |
| Unwrap succeeds, but login returns 403 | `auth/approle/login` | SecretID belongs to wrong role, TTL/uses exhausted, or CIDR mismatch | Inspect role, egress IP, issuance time, and quota |
| v1 worked, rollback back to v1 fails | Bootstrap | Reused wrapper/SecretID from the earlier v1 deploy | Treat rollback as a fresh deployment for credentials |
| CI retries repeatedly mint many SecretIDs | Provisioner | No retry/quota/idempotency guard in control plane | Track issue events and cap issuance per instance |
| Pipeline logs contain wrapping token | CI/secret injection | Unmasked command output or debug/tracing logs | Disable secret logging and rotate exposed credentials |
| Java works initially, fails reading KV hours later | Token lifecycle | Client token hit TTL/renewal cap; old wrapper unusable | Add refresh/redeploy workflow or appropriate auth strategy |
| Login succeeds, but KV returns 403 | Authorization | `token_policies` lacks `read` or wrong KV v2 API path | Verify `secret/data/apps/report-worker` policy |
| Wrong wrapper creation path | Provenance | Issuer hit wrong role/endpoint or unexpected wrapped token | Reject wrapper before unwrapping; inspect broker |
| Connection lost after sending unwrap | Network/race | Vault may have consumed wrapper while Java missed the response | Do not blindly retry; check audit/lookup and issue a fresh wrapper |
| Wrapper TTL expires waiting for a node | Scheduling | Issued too early or TTL too short | Defer issuance closer to startup; measure latency and tune TTL |
| Revoked SecretID yet client token keeps working | Token lifecycle | SecretID and client token have independent lifecycles | Revoke related tokens separately when needed; avoid overly broad revocations |
| Green deployment ready yet data fails | Readiness/test | Only checked process up, not Vault permissions or secret path | Add scoped business Vault readiness check |

### 11.1. Diagnosis by Endpoint

~~~text
POST auth/approle/role/report-worker/secret-id
    -> provisioner, ACL, role, or Vault API error

POST sys/wrapping/lookup or POST sys/wrapping/unwrap
    -> wrapper, TTL, provenance, single-use, or network error

POST auth/approle/login
    -> RoleID/SecretID, TTL/uses, CIDR, or auth mount error

GET secret/data/apps/report-worker
    -> client token, token-bound CIDR, policy, or KV v2 path error
~~~

Each request stage requires distinct telemetry. Never log SecretIDs, wrapping tokens, bootstrap tokens, RoleIDs, or client tokens in logs, tracing spans, or metric labels. Rely on non-sensitive correlation IDs and access-restricted Vault audit logs.

### 11.2. Retries Must Distinguish Pre- and Post-Unwrap State

- **Unwrap not yet sent:** if the wrapper still has TTL and reached the right recipient, it can be used once as intended.
- **Unwrap already succeeded:** the wrapper cannot be reused. If login fails, fresh credentials must be issued for the next login attempt.
- **Timeout with unknown unwrap outcome:** never assume the wrapper is intact. Inspect audit/lookup per procedure and issue fresh credentials for a fresh instance bootstrap if needed.
- **AppRole login succeeded, but readiness fails on KV policy:** fix the policy/path/secret; there is no need to re-issue a wrapper for an ACL error if the active client token session is still valid.

## 12. Pipeline Security and Component Responsibilities

### 12.1. Separation of Duties

| Component | What Privileges Should It Have? | What Should It Not Have? |
| --- | --- | --- |
| **Vault admin/IaC** | Create policies, mounts, roles; tune TTLs/CIDRs | Running directly inside the workload JVM |
| **Provisioner** | Create SecretIDs for target role, read RoleID if needed | Reading all business KV data or managing every role |
| **Deployment controller** | Deliver wrapping token to the exact target instance | Printing credentials in logs or baking them into images |
| **Java workload** | Unwrap and log in with RoleID/SecretID; read KV with client token | Creating SecretIDs or modifying roles when using wrapped mode |
| **Security/audit** | Inspect metadata, audit logs, and revoke within authorized scope | Unnecessary access to raw SecretIDs |

### 12.2. Factors That Must Be Evaluated

- **Transport channel:** HTTPS/TLS between components; trusted Vault listeners and CAs.
- **Storage:** secret injection or broker; never image layers, Git, chat, public dashboards, or pipeline artifacts.
- **Lifetimes:** wrapping TTL long enough for startup latency yet short enough for risk; SecretID TTL/uses aligned with actual logins.
- **Recipient identity:** one wrapper per instance; never reuse across autoscaling replicas.
- **Network:** if role/SecretID/token defines bound CIDRs, match the egress addresses Vault **actually observes**.
- **Audit:** record issuance/unwrap/login/revocation counts tagged by non-sensitive environment/deployment IDs; monitor anomalies.
- **Revocation:** who is authorized to revoke tokens/credentials if an instance is compromised? Is there a reliable inventory?
- **Version changes:** image rollbacks also require fresh credentials; never reuse wrapping tokens from pipeline history.

## 13. Integration Testing and Acceptance Checklist

Test against a dedicated dev/test Vault, such as Testcontainers Vault. Supply **fresh credentials** per test case so results do not depend on execution order or accidentally exhaust `secret_id_num_uses`.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| **Fresh redeploy** | Deploy v1 then v2, issuing separate wrappers | Both instances log in and read KV before v1 drains |
| **No wrapper reuse** | Reuse W1 on a new pod | Unwrap fails; W2 must be issued |
| **No replica sharing** | Two instances try to use the same W | Only one unwraps; design must issue per-instance W |
| **Wrapper TTL too short** | Wait past TTL before startup | No unwrap; pipeline flags issuance timeout without falling back to stale SecretID |
| **SecretID TTL expires before login** | Wrapper still valid while SecretID TTL already elapsed in test setup | Unwrap succeeds without guaranteeing login succeeds |
| **Single-use SecretID** | `num_uses=1` and attempt two logins with same SecretID | Second login rejected even while first token stays active |
| **Provenance** | Wrapper issued from a different endpoint | Bootstrap checker rejects based on `creation_path` |
| **Provisioner missing ACL** | Provisioner token lacks `update` on secret-id | Fails to issue fresh credentials |
| **Valid token, wrong KV policy** | Role token lacks `read` | Login succeeds; `VaultTemplate` gets 403 |
| **Rollback to v1** | Launch new v1 instance after stopping v2 | Instance receives fresh SecretID/wrapper, never reuses W1 |
| **Unwrap timeout / unknown outcome** | Simulate network drop after request | No infinite unwrap retries; control plane issues fresh credentials safely |
| **Client token expiration** | Short TTL cap and long-running instance | Detects re-auth failure if only stale wrapper exists; recovery path works |
| **Proper old instance draining** | Rolling update with mandatory readiness | Terminates v1 only after v2 logs in and reads KV |
| **Secret leakage guard** | Enable controlled CI/test logging | Zero tokens/SecretIDs appear in outputs, artifacts, or metric labels |

### 13.1. Example Spring Integration Test

~~~java
package example.vault;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

// Run only against a test Vault with a FRESH wrapper per execution.
// Vault AppRole, policy, and KV v2 are provisioned before the test.
@SpringBootTest
class ReportWorkerSecretsIT {

    @Autowired
    ReportWorkerSecrets secrets;

    @Test
    void readsKvAfterFreshDeploymentAuthentication() {
        assertEquals("ready", secrets.deploymentStatus());
    }
}
~~~

This is an **illustrative integration test sketch**, not a standalone test class runnable without provisioning Vault, Spring Boot test dependencies, and environment variables. If using plain Spring Framework, replace `@SpringBootTest` with the appropriate Spring Test configuration.

**You cannot verify redeployment correctness merely with `assertNotNull(builder.build())`.** Tests must exercise a real Vault or Vault test container, mint a new wrapper, perform login, and verify KV v2 path permissions.

### 13.2. Hands-On Exercises

**Exercise 1 — Fresh deployment.** Create role `report-worker`, a policy allowing reads on one KV v2 path, and `secret_id_num_uses=1`. Issue wrapper W1 for instance v1, then W2 for v2. Why can RoleID stay the same while the wrapper cannot be reused?

**Exercise 2 — Slow redeploy.** Wrapping TTL is 90 seconds, while orchestrator scheduling queues sometimes reach 3 minutes. Do you reorder credential issuance or raise the TTL? Propose a solution grounded in latency measurement and risk control.

**Exercise 3 — Rollback.** Image v2 has a defect, so you roll back to v1. Outline a readiness-gated rollback sequence and prove old wrapper W1 is never reused.

**Exercise 4 — Scoped revocation.** An old instance is suspected of leaking its SecretID while its client token still has remaining TTL. Why is destroying the SecretID insufficient? Which tokens/sessions must be identified before revocation?

**Exercise 5 — Long-running service.** The client token hits its renewal limit while the SecretID is out of uses and the wrapper was already unwrapped. Propose one of three strategies—coordinated restarts with fresh wrappers, broker refresh, or workload-native auth—and state operational trade-offs.

**Exercise 6 — CI retries.** The pipeline mints wrapper W1 and times out during injection. The job retries with the same `deployment_id`. Why can you not assume W1 is still unconsumed? How should control-plane state and issuance quotas be designed?

### 13.3. Completion Criteria

The learner can explain and implement the end-to-end flow **provisioner mints new SecretID → response wrapping → inject into new instance → unwrap → AppRole login → `VaultTemplate` reads KV**, separate credentials across deployments/replicas, configure least-privilege ACLs, test restarts/rollbacks, and identify the right strategy for long-term re-authentication.

## References

- [Spring Vault Reference — AppRole authentication and token lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — AppRoleAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
- [Spring Vault API — AppRoleAuthenticationOptions.SecretId](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.SecretId.html)
- [Spring Vault Reference — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [HashiCorp Vault — AppRole HTTP API (SecretID and accessor)](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — AppRole best practices](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern)
- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault — Wrapping lookup API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup)
- [HashiCorp Vault — Tokens, TTL, and renewal](https://developer.hashicorp.com/vault/docs/concepts/tokens)
