# RoleID, SecretID, and Role Constraint Configuration

## Objectives and Context

In the **AppRole Authentication** chapter of **SPRING_VAULT**, we explore how a Java application authenticates with HashiCorp Vault to use `VaultTemplate` and secret management APIs. This lesson focuses on the three components that determine the security of AppRole: **RoleID**, **SecretID**, and **role-level configuration constraints**.

After completing this lesson, you will be able to:

- Explain the roles of RoleID, SecretID, and the Vault token; distinguish credentials used for **logging in** from permissions used by the token **after logging in**.
- Configure usage count limits, TTLs, IP ranges, and policies for an AppRole.
- Issue and distribute SecretIDs securely; understand when to use response wrapping.
- Connect Java/Spring Vault using AppRole and read KV v2 secrets with least privilege.
- Diagnose login failures, expired tokens, and errors caused by mismatched constraints.

**Assumptions:** Vault is initialized, and the administrator has a token with sufficient privileges to configure the auth method, policies, and KV secrets engine. The CLI examples use Bash in a lab environment; IP addresses, TTL values, and policies must be adjusted for your actual infrastructure. In production, use HTTPS and never provide an operator/root token to the application.

## 1. How Does AppRole Authenticate Workloads?

AppRole is an authentication method designed for **machines or applications**. A named AppRole, such as `order-service`, holds authentication configuration and token issuance conditions. The application sends credentials to the `auth/approle/login` endpoint; if valid, Vault returns a **client token**. Subsequent KV reads, Transit operations, or PKI calls use this token. AppRole itself does not grant permission to read every secret.

~~~mermaid
sequenceDiagram
    autonumber
    participant Broker as Provisioner / Secret broker
    participant App as Java service
    participant Vault as Vault AppRole
    participant KV as KV v2
    Broker->>Vault: Read RoleID, create SecretID
    Vault-->>Broker: RoleID, SecretID, or wrapping token
    Broker-->>App: Distribute credentials over a secure channel
    App->>Vault: POST auth/approle/login (role_id, secret_id)
    Vault->>Vault: Validate role, SecretID, TTL, num_uses, CIDR
    Vault-->>App: client_token and token TTL
    App->>KV: Read secret using client_token
    KV-->>App: Data or 403 per token policy
~~~

| Component | Purpose | Security Characteristics | When Used |
| --- | --- | --- | --- |
| **RoleID** | Identifies the AppRole to verify | Usually stable per role; always required at login; not a secret-access token | When calling `auth/approle/login` |
| **SecretID** | Proves the application is authorized to use the role | Must be kept secret; required by default; has TTL, num_uses, and CIDR | At login, if `bind_secret_id=true` |
| **Vault client token** | Carries the list of policies and constraints of the authenticated session | Has a TTL, optional usage/IP limits, and renewability depending on type | On each request to a secrets engine |
| **Policy** | Describes allowed actions on paths | For example, `read`-only on a KV v2 path | When Vault checks the token's permissions |

Keep in mind three distinct checks: **are the credentials valid → is the login coming from a valid source → does the issued token have permission on the endpoint being called**. A successful login does not mean every secret read or write operation is permitted.

## 2. RoleID: Role Identifier, Not an Access Permit

### 2.1. How Is RoleID Used?

Vault typically generates a RoleID as a hard-to-guess UUID. It selects the corresponding AppRole at login time; the role name (`order-service`) is primarily for administration and issuing SecretIDs, whereas the application uses the `role_id` value. Vault allows setting a custom RoleID in specialized cases, though the auto-generated default is usually easier to manage and reduces collision risk.

Although you can think of RoleID as a **username** and SecretID as a **password**, you should not treat RoleID as public data that needs no protection. Do not put RoleID in public URLs, logs, or uncontrolled telemetry systems; at the same time, **do not rely solely on the secrecy of RoleID** to protect your application.

Administrators can view a role's RoleID:

~~~bash
vault read auth/approle/role/order-service/role-id
# Or retrieve only the required field (do not print the output to logs):
vault read -field=role_id auth/approle/role/order-service/role-id
~~~

The token used to read this endpoint must have an appropriate ACL. The application's token should only be granted permission to read the application's secrets; normally, it **does not need permission to read RoleID or create SecretIDs**.

### 2.2. What Happens If RoleID Is Exposed?

Exposing RoleID **is not enough** to log in when `bind_secret_id=true` and the SecretID remains protected. However, combining an exposed RoleID with a leaked SecretID, or configuring the role without requiring a SecretID, can lead to unauthorized token issuance.

If RoleID exposure is suspected: inspect SecretIDs, source IPs, and the audit trail; revoke affected SecretIDs as needed; consider rotating the RoleID and coordinating updates for workloads. Changing the RoleID can cause **new login attempts** using the old value to fail; already-issued tokens must be evaluated and revoked separately during incident response.

## 3. SecretID: A Credential with Its Own Lifecycle

### 3.1. Generating, Distributing, and Managing SecretIDs

Each SecretID belongs to **one AppRole** and can be constrained by time, number of uses, and IP range. There are two models:

- **Pull:** an authorized component (provisioner/CI/broker) asks Vault to generate a random SecretID via `auth/approle/role/<role>/secret-id`. This is the common approach.
- **Push:** an authorized component registers a chosen SecretID value via `auth/approle/role/<role>/custom-secret-id`. Use this only when specifically required and with a sufficiently strong generator; avoid predictable SecretIDs.

For example, a provisioner can generate a SecretID as follows (this command prints the value to the terminal, so use only in a controlled lab):

~~~bash
vault write -f auth/approle/role/order-service/secret-id
~~~

The output may include `secret_id`, `secret_id_accessor`, `secret_id_ttl`, and `secret_id_num_uses`. **A SecretID accessor is not the SecretID**: it allows looking up metadata or destroying the SecretID via the corresponding administrative endpoint without exposing the raw SecretID. The accessor is still administrative data that requires proper access control.

In production, generate SecretIDs **per instance/job** and distribute them over a trusted channel. Never commit them to Git, bake them into a JAR/Docker image, put them in a public `application.yml` file, or store them in logs/traces. Injecting from a secret manager, permission-protected files, or a provisioning broker is much safer than hard-coding.

### 3.2. Distinguishing TTL and Number of Uses

Suppose an AppRole is configured with:

~~~text
secret_id_ttl      = 15m
secret_id_num_uses = 2
token_ttl          = 30m
token_max_ttl      = 2h
~~~

What this means:

1. **The SecretID** remains valid for at most 15 minutes from issuance; after this window, it cannot be used to create a new login session.
2. That SecretID can be used to log in at most 2 times. Each successful login consumes one use; the third attempt fails even if 15 minutes have not elapsed.
3. A **successfully issued token** has an independent lifetime: an initial TTL of 30 minutes (also subject to mount and system limits), and if the token is renewable, renewals are governed by the corresponding maximum TTL.
4. An expired or exhausted SecretID **does not mean** already-issued tokens are immediately invalidated. Conversely, an expired token cannot refresh a SecretID on its own. These are two separate lifecycles.

A value of `0` for `secret_id_ttl` or `secret_id_num_uses` means **unlimited in that dimension**. This is not a safe default for typical workloads. The shorter the lifetime and use count, the more important it is to have a reliable mechanism to issue fresh SecretIDs when applications restart and re-authenticate.

### 3.3. Response Wrapping When Delivering SecretIDs

Instead of placing a raw SecretID into CI output or the runtime environment, the provisioner can ask Vault to **response-wrap** the result. Vault returns a **short-lived, single-use wrapping token**; the receiving component uses it to unwrap and retrieve the SecretID.

~~~bash
# The provisioner asks Vault to wrap the response in a 60-second wrapping token.
vault write -wrap-ttl=60s -f auth/approle/role/order-service/secret-id

# Only the intended recipient unwraps it within the allowed TTL:
vault unwrap <WRAPPING_TOKEN>
~~~

A wrapping token **is neither** a SecretID **nor** an application client token. One valid unwrap consumes the wrapping token; an unwrap failure because the token was already used may indicate a distribution bug or interception risk. Minimize token exposure via command-line arguments, environment variables, CI logs, and process inspection; the example above only illustrates the mechanism.

**When using Spring Vault:** `SecretId.provided(...)` accepts an already-issued SecretID; `SecretId.wrapped(VaultToken.of(...))` accepts a wrapping token for Spring Vault to unwrap. Once the wrapped credential has been consumed, subsequent re-authentication cannot simply reuse the old wrapping token; a mechanism to re-issue/rotate the credential before the active token expires is required.

## 4. Configuration Constraints on an AppRole

An AppRole does more than store credentials. It defines **when Vault allows login** and **the scope within which the issued token operates**.

### 4.1. Login-Phase Constraints

| Field | Common Default | Effect | Notes |
| --- | --- | --- | --- |
| `bind_secret_id` | `true` | Requires sending a SecretID at login | Should remain `true`. If disabled, evaluate other constraints carefully; RoleID is required in all cases. |
| `secret_id_bound_cidrs` | empty list | Only allows login with a SecretID from the specified CIDRs | Evaluated against the **IP observed by Vault**; watch out for NAT, proxies, and egress gateways. |
| `secret_id_ttl` | `0` | Limits SecretID lifetime | Limits reuse of old credentials. |
| `secret_id_num_uses` | `0` | Limits how many times a SecretID can mint tokens | Not the number of requests the token can make to Vault. |
| `local_secret_ids` | `false` | If enabled, the role's SecretIDs are local to the cluster | Tied to the replication model; can only be set at role creation and cannot be changed later. |

Vault requires a role to have **at least one constraint** when created or updated. The default `bind_secret_id=true` satisfies this requirement; do not casually disable it and treat RoleID as a standalone password.

When **generating an individual SecretID**, the provisioner can pass `cidr_list`, `ttl`, `num_uses`, and `token_bound_cidrs` to narrow the scope for **that specific credential**. Role-level restrictions still apply; per-SecretID values cannot exceed the role's scope or limits.

### 4.2. Issued Token Constraints

| Field | Effect | Example Choice |
| --- | --- | --- |
| `token_policies` | Policies attached to new tokens | `order-service-read` with read access to the exact KV path |
| `token_bound_cidrs` | Restricts IPs that can use the token; also affects login accordingly | Stable egress CIDR of the workload |
| `token_ttl` | Initial TTL / renewal increment subject to Vault limits | `30m` |
| `token_max_ttl` | Standard maximum TTL ceiling | `2h` |
| `token_explicit_max_ttl` | Hard cap applied even with renewal | Set only when specifically required |
| `token_period` | Issues a periodic token that must be renewed periodically to stay valid | Suitable for long-running services with a renewal mechanism |
| `token_num_uses` | Number of requests the token is allowed to make; `0` means unlimited | Usually `0` if the service calls Vault continuously |
| `token_type` | Token type, such as `service`, `batch`, or `default` | `service` if renewal is needed; `batch` is non-renewable |
| `token_no_default_policy` | Whether to automatically attach the `default` policy | Consider based on token lookup/renewal needs and internal policies |

Role configuration **does not replace Vault policies**. If `token_policies` only attaches a policy with `read` on `secret/data/apps/order-service`, the token cannot `update` that path even after logging in with a valid RoleID/SecretID.

Two CIDR fields are easily confused:

- `secret_id_bound_cidrs`: restricts **the source IP that can use the SecretID to log in**.
- `token_bound_cidrs`: restricts **the source IP of requests using the token after login**; in AppRole, it is also checked during login.

For example, suppose a service logs in from host A (within the allowed CIDR) and then calls KV from host B (outside `token_bound_cidrs`). The login may succeed, yet the KV request from host B is still rejected by Vault. Be especially careful in environments with multiple egress IPs or changing network routes.

### 4.3. Guidelines for Choosing Limits

The values below are **illustrative considerations**, not universal defaults:

| Workload Type | SecretID | Token | What to Prepare |
| --- | --- | --- | --- |
| Short-lived CI job (a few minutes) | Very short TTL, usually single-use; prefer response wrapping | TTL sufficient for the job, narrow policy | Broker issues a new SecretID per job |
| Service that may restart/autoscale | Per-instance SecretID with TTL/num_uses accounting for retries and restarts | Service token with renewal or a re-login workflow | Channel to issue new credentials on instance startup |
| Large-scale, short-lived batch job | SecretID issued just-in-time at execution | Consider batch tokens if renewal is not needed | Token expires at a fixed time with no renewal mechanism |
| Continuous multi-day service | Separate provisioning and rotation; avoid static immutable SecretIDs | Service token or periodic token with monitored renewal | Renewal must occur before TTL expires; handle connectivity loss |

The strictness of limits must match **recoverability**. A single-use SecretID is great for a one-off job, but a service that must re-login on restart will be locked out unless it receives a new SecretID. Similarly, `token_num_uses=1` is rarely suitable for an application that reads multiple secrets or performs renewals.

## 5. Hands-On: Create an AppRole That Can Only Read One KV Secret

The examples use Vault at `http://127.0.0.1:8200` for a **local lab environment**. You need administrative privileges to enable the auth method, mount KV, and create policies and roles. Ensure the Vault CLI is logged in with an admin token in the configuration terminal. Never use this token in the application's JVM.

### Step 1. Enable AppRole and Create a KV v2 Path

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"

# Run once if the auth method is not yet enabled at this mount:
vault auth enable approle

# Run once if the "secret/" mount does not exist yet:
vault secrets enable -path=secret -version=2 kv

# Dummy data for the lab only; avoid entering real secrets into shell history.
vault kv put secret/apps/order-service db_password="lab-demo-only"
~~~

If Vault already has the `approle/` or `secret/` mount, enabling it again will report a duplicate mount error: check existing mounts and **skip the repeated enable step**. For KV v2, the CLI `vault kv put secret/apps/order-service` maps to the HTTP path `secret/data/apps/order-service`.

### Step 2. Write a Minimal Policy

Create `order-service-read.hcl` on your lab machine with the following content:

~~~hcl
path "secret/data/apps/order-service" {
  capabilities = ["read"]
}
~~~

Register the policy:

~~~bash
vault policy write order-service-read order-service-read.hcl
~~~

The policy only grants **read** access to this exact secret. Do not grant `list` or `update` if the application does not need them. Permission to configure roles and issue SecretIDs should belong to a separate **provisioner**, not to the `order-service-read` policy.

### Step 3. Create the AppRole with Verifiable Constraints

~~~bash
vault write auth/approle/role/order-service \
  bind_secret_id=true \
  secret_id_ttl=15m \
  secret_id_num_uses=2 \
  secret_id_bound_cidrs="127.0.0.1/32" \
  token_bound_cidrs="127.0.0.1/32" \
  token_policies="order-service-read" \
  token_ttl=30m \
  token_max_ttl=2h \
  token_num_uses=0 \
  token_type=service

vault read auth/approle/role/order-service
~~~

The `127.0.0.1/32` IP values apply only when **Vault sees the request source as loopback**. If running Vault in a container/VM, or if the application connects through NAT, account for the actual application CIDR and egress path; do not lazily change it to `0.0.0.0/0` just to pass checks. TTL limits also depend on the Vault server and auth mount configuration.

Points to observe:

- `bind_secret_id=true` requires both RoleID and SecretID.
- The SecretID lives for at most 15 minutes and allows at most 2 logins.
- The token carries the `order-service-read` policy and is allowed from the specified IP source.
- `token_num_uses=0` prevents running out of uses when Java reads multiple times or renews the token.

### Step 4. Retrieve Credentials and Test Login

Perform this only in a secure lab shell session. Do not put the following variables into CI logs, screenshots, or monitoring output. Example using `jq` to extract the token from the login response:

~~~bash
ROLE_ID="$(vault read -field=role_id auth/approle/role/order-service/role-id)"
SECRET_ID="$(vault write -f -field=secret_id auth/approle/role/order-service/secret-id)"

# One successful login consumes one SecretID use.
APP_TOKEN="$(vault write -format=json auth/approle/login \
  role_id="$ROLE_ID" \
  secret_id="$SECRET_ID" | jq -r '.auth.client_token')"

# Use the application token only for read requests:
VAULT_TOKEN="$APP_TOKEN" vault kv get secret/apps/order-service

# Expected 403: the application token's policy has no write permission.
VAULT_TOKEN="$APP_TOKEN" vault kv put secret/apps/order-service db_password="blocked"
~~~

In real environments, avoid keeping both the SecretID and token in shell variables longer than necessary; clear test sessions/credentials after the lab. If you want to test the `secret_id_num_uses=2` limit independently, reuse that same SecretID: the third login attempt will be rejected. When a SecretID is exhausted or expired, **generate a new SecretID using the provisioner identity**, never grant SecretID creation permissions to the application just to work around the error.

### Step 5. JSON API for Understanding the Request

Spring Vault performs the conceptual equivalent of the following HTTP request:

~~~http
POST /v1/auth/approle/login HTTP/1.1
Content-Type: application/json

{
  "role_id": "<ISSUED_ROLE_ID>",
  "secret_id": "<ISSUED_SECRET_ID>"
}
~~~

A successful response typically contains `auth.client_token`, `auth.lease_duration`, `auth.renewable`, and `auth.token_policies`. Do not log the full response because it contains the client token; log only non-sensitive operational metadata as needed.

## 6. Using AppRole in Spring Vault and VaultTemplate

### 6.1. Configuring `ClientAuthentication`

This example uses **plain Spring Vault** with `AbstractVaultConfiguration`. Credentials come from the environment provisioned by the deployment system rather than hard-coded strings in source code.

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultAppRoleConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.provided(requiredEnv("VAULT_SECRET_ID")))
                .build();

        return new AppRoleAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }
}
~~~

When the application starts, the runtime needs `VAULT_ADDR`, `VAULT_ROLE_ID`, and `VAULT_SECRET_ID`. For example, `VAULT_ADDR=https://vault.example.internal:8200` in production; CA/TLS trust and network configuration must match the environment. Never pass the operator token used to set up the role as the JVM's `VAULT_TOKEN`.

Spring Vault uses `ClientAuthentication` to obtain a token and `SessionManager` to reuse that token for subsequent calls. `LifecycleAwareSessionManager` can schedule token renewal **if the token supports renewal**; this does not renew the SecretID. If the token expires and re-login is needed, the AppRole credentials must still be valid or a mechanism to supply fresh credentials must be in place.

> Compatibility note: the example uses the `vaultClient()` API from current Spring Vault documentation. In some older Spring Vault versions, the `AppRoleAuthentication` constructor takes `RestOperations` from `restOperations()`. Check your library version before copying the code.

### 6.2. Reading KV v2 with `VaultTemplate`

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderServiceSecrets {

    private final VaultTemplate vaultTemplate;

    public OrderServiceSecrets(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String databasePassword() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("apps/order-service");

        if (response == null) {
            throw new IllegalStateException("Vault secret is missing");
        }
        Object password = response.getRequiredData().get("db_password");
        if (!(password instanceof String)) {
            throw new IllegalStateException("Vault secret has invalid db_password");
        }
        return (String) password;
    }
}
~~~

`opsForKeyValue("secret", KV_2)` handles the KV v2 path difference for Java. At the ACL layer, read permission must still be granted on **`secret/data/apps/order-service`**. The example returns the password to the caller for illustration; real applications should avoid writing passwords into logs, HTTP responses, or exceptions.

If your system uses **Spring Cloud Vault**, it provides `spring.cloud.vault.authentication=APPROLE` and dedicated `spring.cloud.vault.app-role.*` properties. Those belong to Spring Cloud Vault integration and do not appear automatically with plain Spring Vault dependencies alone.

### 6.3. Using a Response-Wrapped SecretID

For safer provisioning, replace the SecretID line with:

~~~java
.secretId(SecretId.wrapped(
        org.springframework.vault.authentication.VaultToken.of(
                requiredEnv("VAULT_WRAPPED_SECRET_ID_TOKEN"))))
~~~

In this setup, the application receives a **wrapping token** supplied by the broker instead of a raw SecretID. Because the wrapping token expires quickly and can only be unwrapped once, retry/restart flows must issue a fresh wrapping token when needed. This is the **credential bootstrapping** step; the token for reading KV is still managed by Spring Vault after login succeeds.

## 7. Common Pitfalls and Diagnosis

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Login returns `400`/`403` reporting invalid credentials | Wrong `role_id`, wrong SecretID, SecretID expired/exhausted, `bind_secret_id` requires SecretID | Verify the target role; inspect accessor with provisioner permissions; issue a new SecretID if needed |
| Login is rejected in only one environment | `secret_id_bound_cidrs` or `token_bound_cidrs` does not match the IP Vault sees | Check egress IP and NAT/proxy; update to the workload's actual CIDR |
| Login succeeds but KV read returns `403 permission denied` | Policy not attached to token, wrong KV v2 ACL path, invalid token, or token-using IP is blocked | Inspect the token's policies and actual mount/path; distinguish authentication errors from authorization errors |
| KV read returns empty/`404` | Key does not exist, mistakenly using `secret/data/...` with `opsForKeyValue`, or wrong KV version | Verify the KV mount and logical path `apps/order-service` |
| Service runs initially, then fails to log in after restart | Single-use SecretID, short TTL, wrapping token already unwrapped | Issue new credentials per instance; inspect deploy/retry flow |
| Service fails after running for a while | Token TTL expired, token uses exhausted, non-renewable `batch` token, renewal failure | Inspect `auth.renewable`, token lifecycle, `token_*` limits, and re-login mechanism |

### Suggested Investigation Workflow

1. Check the **request path**: correct Vault URL, `approle/` auth mount, TLS, and workload egress IP.
2. Inspect the **AppRole from an admin machine** with `vault read auth/approle/role/order-service`; confirm `bind_secret_id`, CIDRs, TTL, use counts, and policies.
3. Inspect the **SecretID** via its accessor if available; never print raw SecretIDs or tokens into tickets/logs for debugging.
4. If login succeeds, examine the **token** in use: remaining TTL, renewability, CIDRs, and policy list.
5. Check **KV v2 paths and policies**: `vault kv get secret/apps/order-service` is the logical path in the CLI, whereas the policy requires `secret/data/apps/order-service`.
6. Correlate Vault audit logs and application metrics to determine whether the failure happened **at login**, **during renewal**, or **when calling a secrets engine**. Set up alerts for unusual login failure counts, token renewal failures, and wrapping tokens consumed before the intended recipient unwraps them.

Note: `permission denied` can appear at multiple layers; do not assume RoleID/SecretID are wrong just because a KV read request receives `403`.

## 8. Secure Operational Patterns for Workloads

### Separating Deployment Identity from Application Identity

- **Vault administrator/IaC**: creates policies, configures roles, and sets constraints.
- **Provisioner or broker**: permitted to read RoleIDs / create SecretIDs for the target role, but not implicitly permitted to read the application's business secrets.
- **Java workload**: receives only what is needed to log in and an issued token with a policy limited to the required secrets.

When CI/CD or Kubernetes deploys multiple replicas, ideally each replica receives its own credentials; destroying one SecretID will not disrupt every replica. CIDR restrictions should reflect the egress IPs Vault actually sees. If your environment offers stronger platform-native identity methods (such as Kubernetes Auth or cloud IAM Auth), evaluate those before choosing AppRole with custom SecretID distribution.

### Rotation and Revocation Workflow

1. Issue a **new SecretID** for the new replica/job over a trusted channel (optionally response-wrapped).
2. Let the workload log in, read secrets, and pass health checks with the new token.
3. Stop distributing the old SecretID; use its **accessor** to destroy the SecretID if you need to block further logins.
4. Evaluate **already-issued tokens**: destroying a SecretID does not automatically revoke existing tokens. Revoke tokens/token accessors or update policies per your incident response procedure if exposure occurred.
5. Monitor expiration, renewal results, authorization errors, and audit events without logging sensitive payloads.

Keep SecretID `metadata` limited to non-sensitive information such as environment code or deployment ID: Vault may write metadata into audit logs **in plaintext**.

## 9. Verification Exercises

Practice in a lab environment without real credentials:

1. Create an AppRole with `secret_id_ttl=5m`, `secret_id_num_uses=1`, and a policy allowing only `read` on one KV v2 path. Log in once, then try a second login with the same SecretID. Explain why the first token can continue to work.
2. Try using the issued token to **write** to the read-only KV path. Distinguish this response from a login error caused by an invalid SecretID.
3. Add `token_bound_cidrs` and test from another source IP if your lab infrastructure permits. Observe why login or token-authenticated requests can be rejected.
4. Switch to issuing SecretIDs with response wrapping and verify that a second unwrap attempt fails. Design how fresh credentials are issued when the application restarts.

**Completion criteria:** the Java application can log in via AppRole and read exactly one secret with `VaultTemplate`; it cannot write that secret; SecretID and token limit checks behave as expected; no RoleID, SecretID, or client token is hard-coded or written to logs.

## References

- [HashiCorp Vault — AppRole auth method](https://developer.hashicorp.com/vault/docs/auth/approle)
- [HashiCorp Vault — AppRole HTTP API and configuration fields](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — Best practices for AppRole authentication](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern)
- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault — Token TTL, periodic tokens, and token types](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [Spring Vault — Authentication methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Session management and VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — KV secrets engine](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
