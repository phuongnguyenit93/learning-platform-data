# Combining Push, Pull, and Wrapped Modes as Needed

## Lesson Objectives

In the **AppRole Authentication** chapter of **SPRING_VAULT**, a Java application needs a RoleID and, under typical AppRole configurations, a SecretID to log in to HashiCorp Vault. Spring Vault provides strategies to obtain **each credential independently** through `AppRoleAuthenticationOptions.RoleId` and `AppRoleAuthenticationOptions.SecretId`. Therefore, operators can **combine multiple strategies** rather than forcing both RoleID and SecretID through the same distribution channel.

This lesson addresses the practical question: **when should you supply credentials directly (provided/push), when should the app fetch them using a bootstrap token (pull), and when should you pass a response-wrapping token to unwrap (wrapped)?** We choose a design based on provisioner trust, workload lifecycle, rotation capability, connectivity constraints, and Vault policies.

After this lesson, you will be able to:

- Distinguish **push/pull in HashiCorp Vault** from **provided/pull/wrapped in Spring Vault**.
- Design combinations of `RoleId.provided/pull/wrapped` and `SecretId.provided/pull/wrapped` tailored to workload requirements.
- Configure `AppRoleAuthenticationOptions` and `AppRoleAuthentication` in Java, integrating `VaultTemplate` to read KV v2.
- Build separated policies for the **provisioner**, **bootstrap token**, and **AppRole client token**.
- Anticipate how TTLs, usage limits, single-use response wrapping, and token renewal affect restarts, autoscaling, and network errors.
- Build an integration test matrix proving login succeeds while out-of-scope requests are still rejected by Vault.

Reference examples use **Spring Vault Core 4.1.x**, Java 17+, and HashiCorp Vault with AppRole/KV v2. HTTP URLs and tokens in the lab sections are for testing only; production requires HTTPS/TLS and secure secret-provisioning channels.

## 1. Two Layers of Terminology: "Push", "Pull", and "Wrapped"

### 1.1. On the HashiCorp Vault Side

In Vault's terminology for **SecretID**:

- **Pull mode:** Vault **generates** a random SecretID via `POST auth/approle/role/<role>/secret-id`. An authorized caller can request response wrapping when issuing the SecretID.
- **Push mode:** an authorized caller **registers a custom SecretID value** via `POST auth/approle/role/<role>/custom-secret-id`. Externally generated values must be sufficiently strong and protected in transit.
- **Response wrapping:** a mechanism that **wraps the response** of a credential-issuing endpoint, not a separate auth method. Wrapping can apply to SecretID generation responses or RoleID read responses.

Vault defines "push" and "pull" by **where the SecretID originates**. Both randomly generated SecretIDs and custom SecretIDs can be passed to a Java application as pre-existing strings.

### 1.2. On the Spring Vault Side

`AppRoleAuthenticationOptions` describes **how the application obtains RoleID/SecretID values**:

| Spring Vault API | Initial Data Received by the App | Vault Call Before AppRole Login |
| --- | --- | --- |
| `RoleId.provided(roleId)` | Actual RoleID string | No call to RoleID read endpoint needed |
| `RoleId.pull(initialToken)` | Bootstrap Vault token | `GET auth/<mount>/role/<role>/role-id` |
| `RoleId.wrapped(wrappingToken)` | Wrapping token for response containing RoleID | `POST sys/wrapping/unwrap` |
| `SecretId.provided(secretId)` | Actual SecretID string | No call to SecretID generation endpoint needed |
| `SecretId.pull(initialToken)` | Bootstrap Vault token | `POST auth/<mount>/role/<role>/secret-id` |
| `SecretId.wrapped(wrappingToken)` | Wrapping token for response containing SecretID | `POST sys/wrapping/unwrap` |
| `SecretId.absent()` | No SecretID | Omits `secret_id`; valid only if the role permits |

**Crucial distinction:** `SecretId.provided(...)` **does not imply** the SecretID was created using Vault push mode. It may be a random SecretID from the pull endpoint that **was pre-delivered to Java by a provisioner**. Do not call `custom-secret-id` just because the project uses `SecretId.provided(...)`.

`RoleId` is mandatory in every AppRole login. `SecretId.absent()` is used only when the role sets `bind_secret_id=false` alongside appropriate compensating constraints; it is not a safe default.

### 1.3. All Strategies Converge on the Same Login Step

~~~mermaid
flowchart LR
    R1["Directly provided RoleID"] --> R["RoleID"]
    R2["Pull RoleID with bootstrap token"] --> R
    R3["Unwrap response containing RoleID"] --> R
    S1["Directly provided SecretID"] --> S["SecretID"]
    S2["Pull SecretID with bootstrap token"] --> S
    S3["Unwrap response containing SecretID"] --> S
    R --> L["POST auth/approle/login"]
    S --> L
    L --> T["AppRole client token"]
    T --> KV["VaultTemplate: KV, Transit, PKI per policy"]
~~~

The difference lies in **how credentials are prepared before login**. Vault still checks RoleID, SecretID (if `bind_secret_id=true`), use limits, TTLs, CIDRs, and role constraints. After login succeeds, `VaultTemplate` uses the issued **client token**, not RoleID/SecretID, on each request.

## 2. Choosing a Combination Based on Deployment Model

A combination may compile in Java yet still mismatch the application's lifecycle. The table below lists the most practical combinations:

| RoleID | SecretID | What the App Needs at Startup | Suitable When | What Must Be Managed |
| --- | --- | --- | --- | --- |
| `provided` | `provided` | Raw RoleID + SecretID | Labs, environments with trusted secret injection | Protecting SecretID, rotation, TTL/use limits on restart |
| `provided` | `wrapped` | RoleID + SecretID wrapping token | CI/CD, short jobs, containers given credentials at startup | Single-use wrapping token, short TTL, re-issuance per instance |
| `provided` | `pull` | RoleID + bootstrap token | Stable RoleID, Java is permitted to request new SecretIDs | Bootstrap token must have SecretID creation permission; protect that token |
| `pull` | `pull` | Bootstrap token + role name | Runtime needs to fetch both credentials itself | At least two pull requests; bootstrap token has both ACLs and enough TTL/uses |
| `wrapped` | `provided` | RoleID wrapping token + SecretID | RoleID delivery requires wrapping, SecretID supplied separately | Distinct roles of both credentials and mismatched TTLs |
| `wrapped` | `wrapped` | **Two distinct wrapping tokens** | Provisioner wants both values wrapped separately | Two independent unwraps; verify exact `creation_path` of each token |
| `pull` | `provided` | Bootstrap token + SecretID | Only RoleID may be read from Vault at runtime | Bootstrap has RoleID read permission; SecretID still needs secure delivery |

The `provided/absent` combination is for AppRoles that intentionally disable SecretID requirements; never pick it just to avoid managing credentials. Less common combinations must be tested with the **exact Spring Vault version and session initialization mechanism** in use.

**Initial recommendation:** for workloads with a trusted provisioner, `RoleId.provided(...)` + `SecretId.wrapped(...)` is a common practical pattern: RoleID can be distributed ahead of time, while SecretID is issued just-in-time and opened only by the recipient. For services that must fetch fresh SecretIDs multiple times over their lifetime, consider `provided + pull` or a more suitable workload authentication method.

### 2.1. Decision Questions Before Choosing

1. Who is allowed to issue SecretIDs? Can the provisioner be separated from the JVM?
2. Should the runtime be permitted to hold a **bootstrap Vault token authorized to generate SecretIDs**?
3. How long does an instance take to start? Will the wrapping TTL survive CI queues, scheduling, and network delays?
4. Does the service need to re-login after token expiration, restarts, or autoscaling?
5. Is there a way to supply **fresh credentials** after a single-use unwrap or SecretID?
6. Which egress IP does Vault observe; how should `secret_id_bound_cidrs` or `token_bound_cidrs` be constrained?
7. Can the application use Kubernetes Auth, AWS/GCP/Azure Auth, or a platform-native identity directly instead of a complex bootstrapping chain?

Do not optimize purely for "fewer secrets in environment variables." Pull avoids passing a raw SecretID at startup, yet **a bootstrap token authorized to create SecretIDs is also a sensitive credential**. Wrapped mitigates transit risks, yet requires solving re-login flows.

## 3. Preparing a Least-Privilege Lab Vault Environment

The example uses AppRole `order-sync` to read only `secret/data/apps/order-sync` (KV v2). Assume the administrator has permission to create mounts, policies, and roles. Never use production data or tokens.

### 3.1. Enable Auth and KV v2

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"

# Skip if auth/approle is already enabled:
vault auth enable approle

# Skip if secret/ already exists as KV v2:
vault secrets enable -path=secret -version=2 kv

# Dummy data:
vault kv put secret/apps/order-sync enabled="true"
~~~

Enable mounts only if they do not already exist. Local examples use HTTP for the lab; real environments require HTTPS and CA/TLS verification.

### 3.2. Business Policy for the Client Token

Create `order-sync-read.hcl`:

~~~hcl
path "secret/data/apps/order-sync" {
  capabilities = ["read"]
}
~~~

Apply the policy and role:

~~~bash
vault policy write order-sync-read order-sync-read.hcl

vault write auth/approle/role/order-sync \
    bind_secret_id=true \
    token_policies="order-sync-read" \
    secret_id_ttl=15m \
    secret_id_num_uses=1 \
    token_ttl=30m \
    token_max_ttl=2h \
    token_type=service \
    token_num_uses=0

vault read auth/approle/role/order-sync
~~~

`secret_id_num_uses=1` demonstrates one SecretID per login; in `provided` mode, reusing that SecretID on restart will fail unless re-issued. In `pull`, a subsequent login can request a new SecretID **only if the bootstrap token is still valid and authorized**. In `wrapped`, re-login requires a fresh wrapping token supplied by the provisioner. These TTLs are lab values; evaluate them alongside Vault's auth mount and global token TTL policies.

### 3.3. Separating Provisioner and Bootstrap Permissions

Policy `order-sync-provisioner.hcl` for the component that **issues credentials and hands them off to the workload**:

~~~hcl
path "auth/approle/role/order-sync/role-id" {
  capabilities = ["read"]
}

path "auth/approle/role/order-sync/secret-id" {
  capabilities = ["update"]
}
~~~

A policy for the **bootstrap token** when Java pulls both RoleID and SecretID can use these exact two permissions; with `provided RoleID + pull SecretID`, only `update` on the second path is required. Maintain **separate identities** and appropriate token TTLs for each case; never drop the provisioner's token into Java by default.

~~~bash
vault policy write order-sync-provisioner order-sync-provisioner.hcl

# Lab only: create a narrow-policy bootstrap token.
vault token create \
    -policy="order-sync-provisioner" \
    -no-default-policy \
    -ttl=30m \
    -explicit-max-ttl=30m \
    -renewable=false
~~~

The final command runs only in an admin environment; the issued token must be delivered over a protected channel. In production, never display real tokens in CI logs and never use a root/operator token as `initialToken`.

**Important boundary:** a bootstrap token **can create SecretIDs for the role**, which in turn can mint AppRole tokens authorized to read data. Even though the bootstrap token has no direct KV read ACL, it is still powerful enough to abuse. Enforce short TTLs, network boundaries, auditing, and role-level scoping.

## 4. Delivering RoleID/SecretID for Each Combination

### 4.1. Provisioner Supplies Both Values Directly

The commands below create credentials in the lab:

~~~bash
vault read -field=role_id auth/approle/role/order-sync/role-id
vault write -f -field=secret_id auth/approle/role/order-sync/secret-id
~~~

The provisioner passes the actual RoleID and SecretID via secret injection or a dedicated channel. Java consumes them with `RoleId.provided(...)` and `SecretId.provided(...)`. That is **directly provided from Spring Vault's perspective**, even though Vault **randomly generated the SecretID via pull mode**.

If a business requirement calls for an externally generated SecretID, Vault offers `auth/approle/role/order-sync/custom-secret-id`. The value must have high entropy and strict lifecycle management; this option **is unnecessary** for normal use cases. Do not confuse the custom SecretID creation endpoint with the `SecretId.provided` factory.

### 4.2. Provisioner Supplies RoleID Directly, SecretID Is Response-Wrapped

~~~bash
# RoleID can be distributed ahead of time over a separate channel.
vault read -field=role_id auth/approle/role/order-sync/role-id

# Vault generates SecretID and returns only a wrapping token with a 90s TTL.
vault write -wrap-ttl=90s -f \
    auth/approle/role/order-sync/secret-id
~~~

The provisioner passes the **actual RoleID** and the **unwrapped wrapping token** to a single instance. Spring Vault configures `RoleId.provided(...)` + `SecretId.wrapped(...)` to unwrap automatically before AppRole login.

If an operator already ran `vault unwrap` manually, that wrapping token can no longer be used in Java. When preparing a new instance or a new login, issue a **new SecretID + new wrapping token**. Never share one wrapping token across two replicas.

### 4.3. Java Pulls SecretID with a Bootstrap Token

Runtime receives RoleID and a bootstrap token with `update` on `auth/approle/role/order-sync/secret-id`. At login, `SecretId.pull(initialToken)` asks Vault for a fresh SecretID. Java does not need to receive a raw SecretID or wrapping token from deployment tooling.

In return, runtime **must protect the token authorized to issue SecretIDs** and manage that token's TTL and usage count. Pulling does not make a bootstrap token live forever or renew itself.

### 4.4. Java Pulls Both RoleID and SecretID

Full pull takes `appRole("order-sync")` and a bootstrap token holding both ACLs: `read` role-id and `update` secret-id. Spring Vault performs two requests prior to login. That is why you should not set `token_num_uses=1` on a bootstrap token that must execute **two** pull API requests.

### 4.5. Wrapped RoleID with Wrapped SecretID

To wrap both values, the provisioner issues **two independent wrapping tokens**:

~~~bash
# W_ROLE: wrapped response containing the role_id field.
vault read -wrap-ttl=90s \
    auth/approle/role/order-sync/role-id

# W_SECRET: wrapped response containing a new secret_id field.
vault write -wrap-ttl=90s -f \
    auth/approle/role/order-sync/secret-id
~~~

In Java:

~~~java
AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .roleId(RoleId.wrapped(
                        VaultToken.of(requiredEnv("VAULT_WRAPPED_ROLE_ID"))))
                .secretId(SecretId.wrapped(
                        VaultToken.of(requiredEnv("VAULT_WRAPPED_SECRET_ID"))))
                .build();
~~~

**Never pass the same wrapping token to both factory methods.** Each token unwraps only once and must contain the **exact response** expected by that method (`role_id` or `secret_id`). In environments requiring provenance validation before unwrapping, verify each token's `creation_path` metadata via `sys/wrapping/lookup`:

- RoleID wrapper: `auth/approle/role/order-sync/role-id`.
- SecretID wrapper: `auth/approle/role/order-sync/secret-id`.

Verify against a trusted Vault over TLS. If `creation_path` mismatches, reject the token instead of blindly accepting payload fields as credentials.

## 5. Java/Spring Vault: From Strategy Choice to `VaultTemplate`

### 5.1. Default Configuration: Provided RoleID + Wrapped SecretID

This is the primary pattern demonstrated in this lesson because it cleanly separates a stable RoleID from a short-lived SecretID. The example uses **Spring Vault Core** and does not require Spring Cloud Vault auto-configuration.

~~~java
package example.vault;

import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.UnwrappingEndpoints;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class OrderSyncVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .path("approle")
                        .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                        .secretId(SecretId.wrapped(
                                VaultToken.of(requiredEnv("VAULT_WRAPPED_SECRET_ID"))))
                        .unwrappingEndpoints(UnwrappingEndpoints.SysWrapping)
                        .build();

        return new AppRoleAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing required env: " + key);
        }
        return value;
    }
}
~~~

`UnwrappingEndpoints.SysWrapping` uses the modern `sys/wrapping/unwrap` API; you can omit it when your Spring Vault version already defaults appropriately. `path("approle")` is the AppRole mount for login, not the unwrap endpoint. If Vault mounts AppRole at `auth/team-approle`, use `path("team-approle")` and update the provisioner/bootstrap ACL paths accordingly.

In Java, `VAULT_ADDR`, `VAULT_ROLE_ID`, and `VAULT_WRAPPED_SECRET_ID` must be injected via a protected mechanism. Never hard-code them as literals in source code or committed config files. Only pass a wrapping token that has **never been unwrapped**.

### 5.2. Swapping Options for Provided + Provided

When the provisioner already supplied both RoleID and SecretID, use:

~~~java
AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.provided(requiredEnv("VAULT_SECRET_ID")))
                .build();
~~~

In this mode, `appRole("order-sync")` is not needed for login because RoleID is already provided. `AppRoleAuthentication` does not call RoleID read or SecretID generation endpoints. However, a fresh SecretID must be issued if TTL or use limits expire.

### 5.3. Swapping Options for Provided + Pull

~~~java
VaultToken bootstrapToken = VaultToken.of(
        requiredEnv("VAULT_APPROLE_BOOTSTRAP_TOKEN"));

AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .appRole("order-sync")
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.pull(bootstrapToken))
                .build();
~~~

Here, `appRole("order-sync")` is needed so Spring Vault can construct `auth/approle/role/order-sync/secret-id`. The bootstrap token must have `update` on that endpoint. Do not grant KV read permissions to the bootstrap token. Because RoleID is already provided, the bootstrap token does not need `read` on `role-id`.

### 5.4. Swapping Options for Full Pull

~~~java
VaultToken bootstrapToken = VaultToken.of(
        requiredEnv("VAULT_APPROLE_BOOTSTRAP_TOKEN"));

AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .appRole("order-sync")
                .roleId(RoleId.pull(bootstrapToken))
                .secretId(SecretId.pull(bootstrapToken))
                .build();
~~~

The bootstrap token needs `read` on role-id and `update` on secret-id. Spring Vault uses the token to fetch each credential and then performs AppRole login. Even though neither RoleID nor SecretID is present at startup, the application must still protect the initial token and have a mechanism to replace it when it expires.

### 5.5. Reading Secrets with `VaultTemplate`

The options snippets above are **mutually exclusive alternatives** for one `ClientAuthentication`, not multiple concurrent beans. Regardless of which option you pick, once AppRole login succeeds, a Spring service uses `VaultTemplate` normally:

~~~java
package example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderSyncSecrets {

    private final VaultTemplate vaultTemplate;

    public OrderSyncSecrets(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public boolean isEnabled() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("apps/order-sync");

        if (response == null) {
            throw new IllegalStateException("Vault secret not found");
        }
        Map<String, Object> data = response.getRequiredData();
        Object raw = data.get("enabled");
        if (!(raw instanceof String)) {
            throw new IllegalStateException("Invalid enabled field");
        }
        return Boolean.parseBoolean((String) raw);
    }
}
~~~

If the lab Vault holds `enabled="true"` and the role carries `order-sync-read`, `isEnabled()` returns `true`. The AppRole token's `read` permission is checked on `secret/data/apps/order-sync` (the KV v2 API path); Java's logical path is `apps/order-sync`. A successful login does not grant `update` or `delete` on that secret.

### 5.6. Notes When Using Spring Cloud Vault

Spring Cloud Vault offers `spring.cloud.vault.authentication=APPROLE` and `spring.cloud.vault.app-role.*` properties to auto-configure many AppRole setups. However, **not every combination can be expressed through YAML properties**; some combinations require providing a configured `AppRoleAuthentication` bean. In particular, reactive integrations have distinct limitations around full pull.

If your application uses `AbstractVaultConfiguration` as shown here, that is **Spring Vault Core** configuration. Avoid combining manual bean declarations with another auto-configuration that might accidentally create multiple clients/sessions with differing credentials. Check your Spring Cloud Vault version and supported mode matrix before converting builder code into YAML.

## 6. Lifecycle and Recoverability Drive the Choice

### 6.1. Four Independent Lifecycles

| Credential / Token | Invalidation Conditions | Impact on Application |
| --- | --- | --- |
| **Wrapping token** | Short TTL, already unwrapped, revoked | Cannot retrieve wrapped response again; needs a new wrapping token |
| **SecretID** | `secret_id_ttl`, `secret_id_num_uses`, CIDR, revoked | Cannot use that SecretID for a new login |
| **Bootstrap token** | TTL, token use limit, revoked, ACL/CIDR | Cannot pull new credentials once invalid |
| **AppRole client token** | TTL, renewal limit, revoked, bound CIDR, policy | `VaultTemplate` loses API access without a valid token |

`LifecycleAwareSessionManager` can renew the client token when Vault permits; it **does not automatically rotate bootstrap tokens or wrapping tokens**. A SecretID unwrapped once may still have remaining TTL yet have no login uses left. When the AppRole token must be re-created, `ClientAuthentication` must have an active way to acquire valid credentials.

### 6.2. Long-Running Service and Autoscaling Illustration

Suppose the role sets `secret_id_num_uses=1` and the AppRole token has `token_ttl=30m`. A running instance has logged in and holds a valid client token:

- **provided + provided:** re-logging in with the same SecretID after the first login fails; a new SecretID must be issued and configuration reloaded.
- **provided + wrapped:** the wrapping token has already been unwrapped; reusing it fails; a new SecretID with a new wrapping token must be issued.
- **provided + pull:** can request a new SecretID if the bootstrap token is still valid, authorized, and within quota.
- **pull + pull:** can fetch both values if the bootstrap token is still valid; requires at least two bootstrap requests per full pull cycle.

An **already-issued** AppRole token can still be used within its allowed lifetime even if the SecretID just ran out of uses or the wrapping token was consumed. **Revoking a SecretID does not automatically revoke all issued client tokens**; incident response must evaluate tokens/sessions separately.

### 6.3. Single-Use Unwrap and Network Timeouts

If a client times out after sending `sys/wrapping/unwrap`, Vault may have already consumed the token while the client never received the SecretID. Unconditionally retrying with the same wrapping token causes confusing errors. The safe procedure is to inspect audit/lookup records within permitted privileges, verify state, and **issue a fresh wrapped response** if the old payload cannot be confirmed or recovered.

### 6.4. Config Values Read at Bean Creation

The Java snippet `requiredEnv(...)` reads credentials when `AppRoleAuthenticationOptions` is constructed. Modifying environment variables or secret file mounts afterward **does not automatically update** strings already stored inside options. For zero-restart rotation, design a refreshable provider or controlled client/session recreation. Short-lived CI jobs can spawn fresh instances with fresh credentials; long-running services need tested renewal and re-authentication workflows.

## 7. Deployment Patterns by Workload

| Workload | Strategy to Consider | Why | Prerequisites Before Choosing |
| --- | --- | --- | --- |
| **Short CI/CD job** | `provided RoleID + wrapped SecretID` | SecretID appears only after unwrapping on the job runner | Provisioner mints wrapping token just before startup; TTL covers queue time |
| **Service with a deploy-time SecretID broker** | `provided + provided` or `provided + wrapped` | JVM holds no token authorized to issue SecretIDs | Broker supports re-issuance on restart and rotation |
| **Service permitted to mint its own SecretIDs** | `provided RoleID + pull SecretID` | Requests fresh SecretIDs on demand | Narrow bootstrap ACL; managed TTL/renewal and re-issuance |
| **Platform bootstrapping via short-lived Vault token** | `pull + pull` | No pre-injected RoleID/SecretID required | Bootstrap token has both ACLs, sufficient TTL/uses, and re-issuance |
| **Two independent credential channels** | `wrapped + wrapped` | Both credentials can traverse separate channels | Issue two distinct wrapping tokens; verify `creation_path` and TTL |
| **Kubernetes/cloud service with native workload identity** | Consider platform auth method | Eliminates self-managed credential distribution | Platform policy can grant required KV/Transit/PKI access |

These are operational guidelines, not an absolute security ranking. A pattern that works well for a two-minute job can cause outages for a service running continuously for months.

## 8. Troubleshooting Errors by Stage

| Symptom | Likely Error Location | How to Verify |
| --- | --- | --- |
| `RoleId.provided` or `SecretId.provided` missing | Runtime config | Env var / secret file not injected; never print values |
| Pull RoleID returns 403 | `GET role-id` | Bootstrap token lacks `read`, TTL/uses exhausted, or wrong auth mount |
| Pull SecretID returns 403 | `POST secret-id` | Bootstrap token lacks `update`, revoked, wrong role or token quota |
| Unwrap returns 400/403 | `sys/wrapping/unwrap` | Wrapping token expired, already unwrapped, wrong Vault namespace or payload |
| Unwrap succeeds, but login fails | `auth/approle/login` | SecretID TTL/uses exhausted, wrong role, CIDR mismatch, RoleID mismatch |
| Login succeeds, but KV returns 403 | `secret/data/...` | Token lacks policy, wrong KV v2 path, token-bound CIDR, or invalid token |
| New instance fails while old instance keeps running | Bootstrap or provisioning | Shared low-use SecretID/wrapping token, deploy order issue, or too-short TTL |
| Cannot re-login after several hours | Token lifecycle | Client token cannot renew; old bootstrap/wrapper no longer usable |
| Auth mount changed, but pull fails | Mount/ACL | `path("new-mount")` must match bootstrap ACLs at `auth/new-mount/...` |

To pinpoint root causes, identify **which request failed** before editing policies:

1. `GET role-id` or `POST secret-id`: inspect the bootstrap token and role name.
2. `POST sys/wrapping/unwrap`: inspect the wrapping token, TTL, prior consumption, and `creation_path`.
3. `POST auth/approle/login`: inspect RoleID/SecretID and role constraints.
4. `GET secret/data/apps/order-sync`: inspect the **AppRole client token**, KV v2 mount/path, and ACL.

Never log RoleIDs, SecretIDs, wrapping tokens, bootstrap tokens, or client tokens in logs, traces, or metrics. Monitor error codes, request types, latency, correlation IDs, and access-controlled Vault audit events.

## 9. Integration Testing: Verifying Each Choice

Use an isolated dev/test Vault or Testcontainers to set up the AppRole, policies, bootstrap token, and dummy secret. Each test must receive fresh credentials; in particular, **never reuse a wrapping token from another test**.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Both provided | Valid RoleID/SecretID, KV read policy | Logs in and reads `enabled=true` |
| Provided + wrapped | SecretID wrapping token with remaining TTL and unused | Spring Vault unwraps, logs in, and reads KV |
| Consumed wrapped token | Unwrap manually before Java runs | Login fails to complete with the stale token |
| Provided + pull | Bootstrap token has only `update secret-id` | Login succeeds; bootstrap token cannot read KV directly |
| Full pull | Bootstrap has `read role-id` and `update secret-id` | Both pull requests succeed, then login succeeds |
| Bootstrap missing `read` | Full pull with policy having only `update secret-id` | Stops at RoleID pull stage |
| Bootstrap missing `update` | Provided + pull with policy lacking SecretID creation | Stops at SecretID pull stage |
| Exhausted SecretID | `secret_id_num_uses=1`, attempt second login with same SecretID | Second login fails; first issued token keeps its own lifecycle |
| KV read policy removed | Login still succeeds | `VaultTemplate` gets `403` when reading secret |
| Wrapped + wrapped | Two independent wrapping tokens with matching creation paths | Both unwrap, then login succeeds |
| Wrong wrapped source | Wrapper from a different response path | Provenance check rejects before login |
| Restart/autoscale | Two replicas share one wrapper | Only one replica unwraps; issue per-replica tokens to fix |

Every test must verify **actual Vault behavior**, not merely assert that the builder returns a non-null object. Testing TTLs/CIDRs requires reproducible clocks and source IPs; do not assume a container's own IP is the IP Vault observes.

### Architecture Selection Exercises

**Scenario A.** Ephemeral CI runners are created every few minutes. The provisioner has permission to mint SecretIDs, while runners must hold no admin tokens. Configure `provided RoleID + wrapped SecretID`; explain why each runner needs its own wrapping token and why `wrap-ttl` must account for scheduling delay.

**Scenario B.** A Java service runs for weeks and receives a bootstrap token from a refresh-capable broker. Choose `provided RoleID + pull SecretID`, write a bootstrap ACL allowing only `update` on the exact SecretID path, and explain how to replace the bootstrap token when its TTL expires.

**Scenario C.** An organization requires both RoleID and SecretID to travel over two separate channels, both wrapped. Issue two wrapping tokens, verify both `creation_path` values, and explain why one token cannot be unwrapped twice.

**Scenario D.** A workload already has a Kubernetes service account and Vault Kubernetes Auth. Evaluate whether adding an AppRole pull layer offers any concrete benefit over using the Kubernetes Auth token directly; document the operational impact of maintaining an extra bootstrap token layer.

**Completion criteria:** the learner accurately distinguishes push/pull in Vault from provided/pull/wrapped in Spring Vault; selects a fitting combination and writes matching Java configuration and policies; verifies KV v2 reads via `VaultTemplate`; explains rotation/restart handling; and diagnoses failures at the right stage.

## References

- [Spring Vault — Authentication Methods, AppRole](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — AppRoleAuthenticationOptions (API)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.html)
- [Spring Vault — AppRoleAuthenticationOptions.Builder (API)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.AppRoleAuthenticationOptionsBuilder.html)
- [Spring Vault — AppRoleAuthenticationOptions.RoleId (API)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.RoleId.html)
- [Spring Vault — AppRoleAuthenticationOptions.SecretId (API)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.SecretId.html)
- [Spring Vault — AppRoleAuthentication (API)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
- [HashiCorp Vault — AppRole auth method](https://developer.hashicorp.com/vault/docs/auth/approle)
- [HashiCorp Vault — AppRole API, SecretID pull/push, and login](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — AppRole best practices / response wrapping](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern)
- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [Spring Cloud Vault — Authentication Methods and AppRole matrix](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
