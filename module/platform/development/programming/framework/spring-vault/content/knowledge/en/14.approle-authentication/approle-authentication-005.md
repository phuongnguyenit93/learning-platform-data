# Response-Wrapped SecretId and the Unwrap Step

## 1. Objectives and Use Case

In the **AppRole Authentication** chapter of **SPRING_VAULT**, a Java application typically needs two credentials to log in to HashiCorp Vault: `RoleID` and `SecretID`. Passing a raw SecretID through CI/CD, deployment tooling, or a secret broker increases the risk of accidentally exposing the credential in logs, outputs, backups, and intermediate layers. **Response wrapping** is Vault's mechanism allowing a provisioner to pass a short-lived, single-use **wrapping token** instead of transmitting the raw SecretID directly.

This lesson focuses on creating a **response-wrapped SecretID**, inspecting and **unwrapping** it properly, and configuring Spring Vault to unwrap it automatically during authentication:

~~~java
AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.wrapped(VaultToken.of(wrappingToken)))
        .build();
~~~

Learning objectives:

- Distinguish **RoleID**, **SecretID**, **wrapping token**, and **AppRole client token**.
- Explain the sequence: provisioner requests a response-wrapped SecretID → workload receives the wrapping token → verifies provenance → unwraps → AppRole login → uses `VaultTemplate`.
- Know how to generate a wrapping token via the Vault CLI or an HTTP request with the `X-Vault-Wrap-TTL` header.
- Know how to inspect `creation_path`, TTL, and token status before unwrapping via `sys/wrapping/unwrap`.
- Configure `SecretId.wrapped(VaultToken)` properly, distinguishing it from `SecretId.provided(String)` and `SecretId.pull(VaultToken)`.
- Understand why a wrapping token **cannot be reused**, how new tokens are issued for restarts/re-authentication, and how to diagnose errors.
- Practice reading KV v2 through `VaultTemplate` using a token with a minimal policy.

**Scope:** Spring Vault Core version 4.1.x is the reference for Java examples. Vault commands use an isolated **lab** environment. Production requires verified TLS, a protected distribution channel, and a dedicated policy for the provisioner.

## 2. What Problem Does Response Wrapping Solve?

### 2.1. Keeping Raw SecretIDs Out of Intermediate Layers

AppRole normally uses `role_id` and `secret_id` at `POST /v1/auth/approle/login`. RoleID is the role identifier; SecretID is the credential that must be protected. When a provisioner requests a SecretID normally, Vault returns `secret_id` directly in the response. If the provisioner copies that data into CI output, shared environment variables, or build files, an unintended party may see the SecretID.

With response wrapping, the provisioner asks Vault to **wrap the response**. Vault stores the original response in a dedicated area tied to a single-use token and returns only the **wrapping token** plus metadata. The intended recipient calls unwrap to retrieve the actual response. As a result, intermediate layers only carry a short-lived credential, and you can detect if the token was consumed before reaching the recipient.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Provisioner
    participant V as Vault
    participant D as Deployment channel
    participant J as Java Spring Vault
    participant K as KV v2
    P->>V: POST auth/approle/role/billing-worker/secret-id
    Note over P,V: X-Vault-Wrap-TTL: 60s
    V-->>P: wrap_info.token, ttl, creation_path
    P->>D: Pass wrapping token
    D-->>J: Wrapping token + RoleID
    J->>V: POST sys/wrapping/unwrap
    Note over J,V: X-Vault-Token: wrapping token
    V-->>J: data.secret_id (wrapping token is consumed)
    J->>V: POST auth/approle/login (role_id, secret_id)
    V-->>J: AppRole client token + TTL + policies
    J->>K: Read secret using client token
    K-->>J: Data if policy allows
~~~

Spring Vault can perform the unwrap step itself when you configure `SecretId.wrapped(...)`. If your system requires **verifying provenance before unwrapping**, perform the wrapping-token check in a separate bootstrap/provisioning layer, because `SecretId.wrapped(...)` alone does not replace an entire credential-issuance verification workflow.

### 2.2. Four Distinct Pieces of Information

| Issued Item | Who Receives It? | What Is It Used For? | Expiration / Invalidation Conditions |
| --- | --- | --- | --- |
| **RoleID** | Workload | Selects the AppRole at login | When role/RoleID is changed or deleted |
| **SecretID** | Workload after unwrap | Logs in to AppRole together with RoleID | SecretID TTL, num_uses, revocation, CIDR |
| **Wrapping token** | Workload before unwrap | Reads **one response** wrapped by Vault | Wrapping token TTL, single unwrap, revocation |
| **AppRole client token** | Workload after login succeeds | Reads KV or performs Transit/PKI operations per policy | Token TTL, renewal limit, revocation, ACL/CIDR |

**A wrapping token is not a SecretID.** Passing a wrapping token into `SecretId.provided(...)` causes Vault to treat it as an invalid SecretID at login. Conversely, `SecretId.wrapped(...)` expects a **wrapping token**, not a raw SecretID string.

**A wrapping token is also not the workload's client token.** After unwrapping, Spring Vault must still call AppRole login to obtain a dedicated token for `VaultTemplate`.

### 2.3. What Does Response Wrapping Not Replace?

Response wrapping **does not** replace:

- TLS between client and Vault; if a connection is redirected to a rogue Vault, token checks can also be fooled.
- Policy for creating SecretIDs: the provisioner still needs `update` permission on the target AppRole endpoint.
- Policy for the post-login token: reading KV v2 requires an ACL on the data path.
- TTL, use limits, and rotation of the SecretID itself: the wrapping token's lifetime is completely independent.
- End-to-end control over **who receives the wrapping token**: anyone who intercepts a valid token can try to unwrap it before the intended recipient.

Wrapping limits the exposure window and scope of credentials and helps **detect signs of premature token consumption**, though an unwrap failure does not by itself prove an attack; it can also be caused by TTL expiration, network errors, or slow startup.

## 3. Inside a Wrapping Token: TTL, Cubbyhole, and `creation_path`

When a request includes the `X-Vault-Wrap-TTL` header, Vault logically performs the following:

1. Generates the original response (here containing `secret_id`).
2. Stores the original response in the Cubbyhole of a newly minted single-use wrapping token.
3. Returns `wrap_info` metadata containing the wrapping token, TTL, creation timestamp, and `creation_path`.
4. When the recipient unwraps, Vault reads the wrapped response, returns the original payload, and renders the wrapping token unusable again.

Illustrative metadata example (not real credentials):

~~~json
{
  "wrap_info": {
    "token": "<WRAPPING_TOKEN>",
    "ttl": 60,
    "creation_time": "2026-11-25T08:00:00Z",
    "creation_path": "auth/approle/role/billing-worker/secret-id"
  }
}
~~~

Explanation:

| Field | Practical Meaning |
| --- | --- |
| `wrap_info.token` | Token that must be delivered to **the sole intended recipient**; protect it like a short-lived credential |
| `wrap_info.ttl` | Number of seconds the wrapping token stays valid from creation |
| `wrap_info.creation_time` | Timestamp when the wrapping token was issued |
| `wrap_info.creation_path` | Original endpoint that produced the **wrapped response**, usable for provenance verification |
| `wrapping_accessor` (CLI, if present) | Accessor of the wrapping token, **not** the SecretID accessor |
| `data.secret_id_accessor` (after unwrap) | Accessor of the actual SecretID, used for authorized administrative/revocation actions |

**Key security point:** verify that `creation_path` **matches `auth/approle/role/billing-worker/secret-id` exactly**. If you receive a wrapping token containing data from `sys/wrapping/wrap` or a different role, do not accept it as a valid SecretID merely because the token is still active.

Vault does not attach an independent signature to a wrapping token for offline verification. Metadata authenticity comes from communicating with the **legitimate Vault server over trusted TLS**.

## 4. Three TTLs Not to Confuse

Suppose an AppRole is configured with:

~~~text
wrap-ttl                = 60s    # per-request setting on SecretID issuance
secret_id_ttl           = 10m    # AppRole-level limit
secret_id_num_uses      = 1      # each SecretID allows only one login
token_ttl               = 30m    # initial client token TTL
token_max_ttl           = 2h     # renewal cap per Vault configuration
~~~

| Lifetime | Starts When? | What Fails on Expiration? |
| --- | --- | --- |
| **Wrapping TTL (60 seconds)** | When the response is wrapped | Cannot unwrap the response once expired or already used |
| **SecretID TTL (10 minutes)** | When Vault **creates the SecretID**, not waiting for unwrap | Even after a successful unwrap, an expired SecretID cannot log in |
| **Client token TTL (30 minutes)** | When AppRole login succeeds | KV read requests fail if the token expires without renewal or a new session |

Two important scenarios to remember:

- The wrapping token can expire **before** the application receives it. The SecretID inside Vault may still exist, yet the recipient has lost access to open the wrapped response. Always **issue a new SecretID and wrap a fresh response**, rather than trying to extend or reuse an expired wrapping token.
- The wrapping token can unwrap successfully, yet the SecretID may already be revoked or past its TTL. Unwrapping only proves you retrieved the wrapped response; **it does not guarantee AppRole login will succeed**.

A wrapping token can also still have remaining TTL yet fail because it was already unwrapped once; it becomes invalid immediately upon consumption. Do not increase `wrap-ttl` to work around `secret_id_num_uses` errors: those are two separate limits.

## 5. Vault Practice: Issuing a Response-Wrapped SecretID

### 5.1. Prepare Vault and KV v2 in the Lab Environment

Assume you have an admin token with sufficient privileges to configure Vault, an authenticated CLI, and a local Vault instance.

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"

# Run only if the auth method is not yet mounted at auth/approle.
vault auth enable approle

# Run only if the secret/ mount does not exist yet.
vault secrets enable -path=secret -version=2 kv

# Dummy data for the exercise.
vault kv put secret/apps/billing-worker feature="ready"
~~~

If a mount already exists, skip the corresponding enable command; do not create duplicate mounts or overwrite active configurations. HTTP is strictly for a local lab; production uses HTTPS/TLS with a trusted CA.

### 5.2. Business Policy and AppRole

Create `billing-worker-read.hcl` on the admin machine:

~~~hcl
path "secret/data/apps/billing-worker" {
  capabilities = ["read"]
}
~~~

Configure it:

~~~bash
vault policy write billing-worker-read billing-worker-read.hcl

vault write auth/approle/role/billing-worker \
    bind_secret_id=true \
    secret_id_ttl=10m \
    secret_id_num_uses=1 \
    token_policies="billing-worker-read" \
    token_ttl=30m \
    token_max_ttl=2h \
    token_type=service \
    token_num_uses=0

vault read auth/approle/role/billing-worker
~~~

`secret_id_num_uses=1` is well suited for demonstrating one credential per login. For a service that must re-authenticate on its own, the deployment system must issue a **new SecretID and new wrapping token**, since the old SecretID has no login uses remaining.

`token_num_uses=0` applies to the **client token** issued after login; it does not mean the SecretID has unlimited uses.

### 5.3. Dedicated Policy for the Provisioner

A credential-issuing component only needs permission to create SecretIDs on the target AppRole; if it must also forward the RoleID, add permission to read RoleID:

~~~hcl
# billing-worker-provisioner.hcl
path "auth/approle/role/billing-worker/secret-id" {
  capabilities = ["update"]
}

path "auth/approle/role/billing-worker/role-id" {
  capabilities = ["read"]
}
~~~

Load the policy:

~~~bash
vault policy write billing-worker-provisioner \
    billing-worker-provisioner.hcl
~~~

**The Java workload does not need these permissions.** It receives the RoleID and wrapping token, then unwraps and logs in. The provisioner should hold a token carrying only this policy and should not read business KV data.

In environments requiring strict wrapping controls, administrators can use Vault policy constraints `min_wrapping_ttl`/`max_wrapping_ttl` to enforce or cap wrapping TTLs on the SecretID issuance endpoint. Enforcement depends on organizational policy; avoid setting bounds incompatible with deployment timing.

### 5.4. Generate a SecretID and Request a Wrapped Response

In the provisioner session:

~~~bash
# Vault returns a wrapping token rather than printing the SecretID directly.
vault write -wrap-ttl=60s -f \
    auth/approle/role/billing-worker/secret-id
~~~

The CLI displays fields similar to:

~~~text
wrapping_token:               <WRAPPING_TOKEN>
wrapping_accessor:            <WRAPPING_ACCESSOR>
wrapping_token_ttl:           1m
wrapping_token_creation_path: auth/approle/role/billing-worker/secret-id
~~~

The provisioner **passes `wrapping_token`**, not `wrapping_accessor`, to a single application instance. The accessor exists for administrative wrapper management, not for unwrapping.

To understand the HTTP mechanism, the conceptual equivalent request is:

~~~http
POST /v1/auth/approle/role/billing-worker/secret-id HTTP/1.1
X-Vault-Token: <PROVISIONER_TOKEN>
X-Vault-Wrap-TTL: 60s
Content-Type: application/json

{}
~~~

The provisioner must target the right auth mount and role; the wrapping token begins counting down from **when Vault processes the request**, not when the CI job starts deploying the application.

**Never log real wrapping tokens into CI consoles, artifacts, tickets, or command lines**. The terminal example here is solely for observing the flow in a controlled lab; in production, deployment tooling should pass credentials through secret injection or another protected channel.

### 5.5. RoleID Is Retrieved and Distributed Separately

The RoleID can be read by the provisioner from:

~~~bash
vault read -field=role_id \
    auth/approle/role/billing-worker/role-id
~~~

The application needs the **RoleID** and the **wrapping token for the SecretID**. RoleID is typically stable for the role, yet still requires access control. Do not confuse the RoleID, the role name `billing-worker`, and the wrapping token. In this configuration, Java does not need `appRole("billing-worker")` solely to log in because RoleID is already provided and SecretID is unwrapped directly from the wrapping token.

## 6. Inspecting the Token Before Unwrapping

HashiCorp recommends that recipients verify the provenance of a wrapped response, especially in flows involving multiple intermediaries.

### 6.1. Looking Up Metadata Without Consuming the Unwrap

Vault provides `POST /v1/sys/wrapping/lookup`. Logical example request:

~~~http
POST /v1/sys/wrapping/lookup HTTP/1.1
Content-Type: application/json

{
  "token": "<WRAPPING_TOKEN>"
}
~~~

Per the HTTP API specification, the `token` field in the request body identifies the wrapping token to inspect; the endpoint returns token metadata without returning the SecretID. This is an illustrative request; never place real tokens in documentation or logs. When verifying, check that:

1. Lookup metadata is **valid**; not reported missing, TTL-expired, or already consumed.
2. `creation_path` equals `auth/approle/role/billing-worker/secret-id` exactly.
3. Remaining TTL is sufficient for the immediate unwrap operation.
4. The Vault server and TLS certificate match the endpoint trusted by the workload.

`lookup` itself **does not consume** the wrapping token. It is the right step for checking the path and age of the token before handing unwrapping off to Spring Vault.

Where possible, the provisioner/application should also confirm that **the token was issued as expected at the expected time**. A valid token alone does not prove it came from the legitimate deployer: checking `creation_path` and delivery channel security remains essential.

### 6.2. When Lookup Fails Validation

A missing token may be caused by TTL expiration, revocation, prior unwrapping by another process, or targeting the wrong Vault namespace/server. Do not bypass validation and attempt to log in using the wrapping token string as a SecretID. Instead, **halt bootstrapping, alert, and inspect audit logs**. The issuer can revoke related credentials if compromise is suspected and issue fresh credentials for a subsequent deployment.

A lookup failure **alone is not enough** to conclude an attacker was involved; also review pipeline latency, token creation timestamps, networking, Vault namespaces, and audit events.

## 7. Unwrap: Retrieving the Original Response Exactly Once

### 7.1. The `sys/wrapping/unwrap` Endpoint

After validating metadata, the recipient calls:

~~~http
POST /v1/sys/wrapping/unwrap HTTP/1.1
X-Vault-Token: <WRAPPING_TOKEN>
Content-Type: application/json

{}
~~~

This uses the **wrapping token as the request's authentication token**. Vault also supports a client using another token with unwrap permission and passing the wrapping token in the request body. **Never put the same wrapping token in both the header and the body**: doing so can cause the token to be counted twice and fail to return the response.

A successful response contains the SecretID structure, for example:

~~~json
{
  "data": {
    "secret_id": "<ACTUAL_SECRET_ID>",
    "secret_id_accessor": "<SECRET_ID_ACCESSOR>",
    "secret_id_ttl": 600,
    "secret_id_num_uses": 1
  }
}
~~~

The raw SecretID appears only at the **recipient** after unwrapping. Never log real responses. Note that `secret_id_accessor` is completely different from `wrapping_accessor`.

The `sys/wrapping/unwrap` endpoint is Vault's modern recommended approach; reading `cubbyhole/response` directly is legacy and lacks the same checks and auditing as the newer unwrap endpoint.

### 7.2. Testing Unwrap with the Vault CLI in the Lab

Use only test tokens in a private shell session:

~~~bash
# Use the wrapping token issued by the provisioner in the lab.
# Set VAULT_TOKEN in a protected session before running.
vault unwrap
~~~

When the CLI uses the wrapping token as `VAULT_TOKEN`, `vault unwrap` retrieves the payload and consumes that token. A second `vault unwrap` with the same token **must fail**; to test again, you must **generate a new SecretID with a new wrapping token**.

> **Important:** this lesson has two mutually exclusive ways to test a single wrapping token:
>
> - **Manual CLI test:** you unwrap and inspect the response in the lab. That token **must not be passed to Spring Vault**.
> - **Automated Java test:** you pass an untouched wrapping token into `SecretId.wrapped(...)` so **Spring Vault performs the first unwrap**. Do not run CLI unwrap before Java starts.

Reusing one wrapping token across both the CLI test and Java will cause one side to fail because the token has already been consumed.

### 7.3. Unwrap vs. AppRole Login

After unwrapping, Spring Vault must send:

~~~http
POST /v1/auth/approle/login HTTP/1.1
Content-Type: application/json

{
  "role_id": "<ROLE_ID>",
  "secret_id": "<ACTUAL_SECRET_ID>"
}
~~~

Vault verifies that the SecretID still has TTL and uses remaining, belongs to the right RoleID/role, and satisfies role constraints (such as CIDRs). Only after login succeeds does Vault return `auth.client_token`. That token carries the policies and TTL used for KV reads or Transit/PKI calls.

Therefore, **unwrap succeeded ≠ AppRole login succeeded ≠ KV read permitted**. These are three separate checks.

## 8. Spring Vault: Automatic Unwrapping with `SecretId.wrapped`

### 8.1. Configuring `ClientAuthentication`

Example for **Spring Vault 4.1.x** using `AbstractVaultConfiguration`. Runtime must provide `VAULT_ADDR`, `VAULT_ROLE_ID`, and `VAULT_SECRET_ID_WRAPPING_TOKEN` before Spring creates beans.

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
public class WrappedSecretIdVaultConfiguration
        extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String roleId = requiredEnv("VAULT_ROLE_ID");
        String wrappingToken = requiredEnv("VAULT_SECRET_ID_WRAPPING_TOKEN");

        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .path("approle")
                        .roleId(RoleId.provided(roleId))
                        .secretId(SecretId.wrapped(
                                VaultToken.of(wrappingToken)))
                        .unwrappingEndpoints(UnwrappingEndpoints.SysWrapping)
                        .build();

        return new AppRoleAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required configuration: " + name);
        }
        return value;
    }
}
~~~

Key points to understand:

- `RoleId.provided(roleId)` uses the RoleID supplied by the provisioner without issuing a RoleID pull request.
- `SecretId.wrapped(VaultToken.of(wrappingToken))` specifies that **the SecretID source is a wrapped response**. Spring Vault uses the wrapping token to call the unwrap endpoint, extracts `data.secret_id`, and then logs in via AppRole.
- `UnwrappingEndpoints.SysWrapping` uses Vault's modern `sys/wrapping/unwrap`. You do not need to customize it when your Spring Vault version already defaults appropriately, though setting it explicitly illustrates the mechanism. `UnwrappingEndpoints.Cubbyhole` is only for legacy compatibility.
- `path("approle")` is the auth **mount path** for AppRole login, not the unwrap endpoint path. If your auth mount differs, change the mount path; the unwrap endpoint remains `sys/wrapping/unwrap`.
- `AppRoleAuthentication` implements `ClientAuthentication`. Spring Vault's `SessionManager` manages the token for `VaultTemplate` calls.
- In the 4.1.x reference version, the constructor takes `vaultClient()`. In some older versions, `AppRoleAuthentication` takes `RestOperations`; check your project's API.

**Never pass a raw SecretID into `VaultToken.of(...)` in this configuration.** It must be the wrapping token Vault issued for the SecretID response. If you unwrapped manually beforehand, switch to `SecretId.provided(secretId)` and take responsibility for protecting the raw SecretID string.

### 8.2. What Happens at Login Time?

Conceptually, Spring Vault handles it as follows:

~~~mermaid
flowchart TD
    A["VaultTemplate needs a token"] --> B["SessionManager invokes ClientAuthentication"]
    B --> C["Spring Vault POST sys/wrapping/unwrap"]
    C --> D{"Wrapping token valid?"}
    D -- "No" --> E["VaultLoginException / unwrap error"]
    D -- "Yes" --> F["Extract SecretID from response"]
    F --> G["POST auth/approle/login"]
    G --> H{"RoleID + SecretID valid?"}
    H -- "No" --> I["AppRole login error"]
    H -- "Yes" --> J["Receive client token and policies"]
    J --> K["VaultTemplate uses token to read KV"]
~~~

The unwrap step is an actual call to Vault; it **does not happen when `.build()` constructs options**. Depending on version and session manager initialization, it may happen when acquiring a token for the first time. If the network disconnects at any stage, determine whether Vault already consumed the wrapping token **before retrying**.

### 8.3. Accessing KV v2 with `VaultTemplate`

~~~java
package example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class BillingWorkerSecrets {

    private final VaultTemplate vaultTemplate;

    public BillingWorkerSecrets(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String feature() {
        VaultResponse result = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("apps/billing-worker");

        if (result == null) {
            throw new IllegalStateException("Vault secret not found");
        }

        Map<String, Object> data = result.getRequiredData();
        Object value = data.get("feature");

        if (!(value instanceof String)) {
            throw new IllegalStateException("Invalid feature field");
        }

        return (String) value;
    }
}
~~~

With the lab entry `feature="ready"`, this returns `ready` if the new token has read permission on `secret/data/apps/billing-worker`. Never put real secrets into logs or HTTP responses in production services.

**KV v2 note:** `VaultTemplate`'s logical path is `apps/billing-worker` under mount `secret`; the actual ACL must grant `read` on `secret/data/apps/billing-worker`.

## 9. Token Lifecycle and Restart / Re-Authentication Issues

### 9.1. An Unwrapped Wrapping Token Cannot Be Reused

Suppose wrapping token `W1` has a 60-second TTL and wraps SecretID `S1` with a 10-minute TTL and 1 use. A valid sequence is:

1. Provisioner creates `S1` and receives wrapping token `W1`.
2. Workload receives `W1` before it expires.
3. Spring Vault unwraps `W1` and receives `S1`; immediately `W1` **is no longer valid**.
4. Spring Vault logs in with `S1`, and Vault issues client token `T1`. `S1` also runs out of login uses if `secret_id_num_uses=1`.
5. `T1` can keep reading KV while valid and authorized; `W1`/`S1` having no remaining uses **does not immediately expire `T1`**.
6. Once `T1` can no longer be renewed and a fresh login is needed, Spring Vault cannot unwrap `W1` again. The instance needs **fresh bootstrap credentials**, typically a new `S2` response-wrapped into `W2`.

Therefore, a static configuration like `SecretId.wrapped(VaultToken.of(requiredEnv(...)))` works well for **initial bootstrapping**, but **does not by itself solve long-term re-authentication**.

### 9.2. What Does `SessionManager` Renew?

Spring Vault's `LifecycleAwareSessionManager` can manage **client token** renewal if Vault issues a renewable token within limits. It does not renew wrapping tokens and does not generate new SecretIDs. Non-renewable tokens or tokens hitting their max TTL require a fresh authentication session.

Changing an external environment variable after Spring creates `AppRoleAuthenticationOptions` also **does not automatically replace** the wrapping token stored in the object. To deliver a new wrapping token at runtime, you must design an appropriate workflow: re-initialize the client/session with new credentials, use a refreshable provider, or perform coordinated instance restarts. Never force `login()` on every request because that consumes the wrapping token on the first call and fails immediately thereafter.

### 9.3. Rotation Workflow Suitable for Autoscaling

For CI jobs or short-lived container instances:

- The provisioner issues **one fresh SecretID** per instance/job.
- Each SecretID is wrapped into **one fresh wrapping token** with a TTL covering controlled startup latency.
- Inject RoleID and the wrapping token into that specific instance; never share a wrapping token across replicas.
- The workload verifies token provenance before unwrapping, then logs in and performs its work.
- When an instance is replaced or needs re-login, the provisioner issues a fresh credential pair; old tokens are revoked or evaluated under incident policies.

For long-running services, design client token lifecycles and credential replenishment **before** choosing overly short TTLs. If your platform offers reliable Kubernetes Auth or cloud IAM Auth, consider using platform workload identity directly instead of building a wrapping-token distribution loop for AppRole.

## 10. Common Errors Table

| Symptom | Layer Where It Occurs | Likely Cause | Resolution |
| --- | --- | --- | --- |
| Provisioner fails to obtain wrapping token | SecretID issuance | Wrong auth mount, missing `update` ACL, incompatible wrapping TTL policy | Verify target role/path and provisioner permissions |
| Wrapping token fails to reach instance before TTL | Distribution | Long CI queue, orchestration delay, network failure | Reduce latency or issue fresh token just-in-time at deploy |
| `sys/wrapping/lookup` reports invalid | Pre-unwrap check | TTL expired, already unwrapped, revoked, wrong Vault namespace | Halt bootstrap, inspect audit logs, issue fresh credentials as needed |
| `creation_path` does not match expected SecretID endpoint | Provenance check | Wrong role or response swapped with wrapped data from another path | Reject token and report provisioning anomaly |
| `sys/wrapping/unwrap` fails on second call | Unwrap | Wrapping token is single-use | Issue a new SecretID + wrapping token; never retry the same token |
| Spring Vault reports missing `secret_id` in data | Unwrap response | Wrong payload wrapped, wrong endpoint, or wrong data format | Ensure the **SecretID issuance endpoint's response** is wrapped |
| Unwrap succeeds, but login returns 400/403 | AppRole login | SecretID belongs to wrong role, TTL/uses exhausted, or CIDR mismatch | Check role constraints and SecretID lifecycle |
| Login succeeds, but KV returns 403 | Authorization | Client token lacks policy/path, expired, or bound CIDR mismatch | Check `token_policies` and KV v2 ACL paths |
| Application restarts and cannot log in | Re-authentication | JVM receives the old already-used wrapping token | Each restart needs a fresh wrapping token or matching provisioning flow |
| Multiple replicas: one succeeds and others fail | Distribution | Replicas share a single wrapping token | Issue a dedicated wrapping token per replica |
| Unwrap returns an error and token consumption is uncertain | Network/timeout | Vault may have processed the request before the client timed out | Check lookup/audit logs; do not blindly unwrap again with the same token |

Do not confuse a `VaultLoginException` during unwrapping with an authorization failure when `VaultTemplate` accesses KV. Status `403` can occur at both layers; inspect which request was denied.

## 11. Monitoring and Responding to Suspected Token Theft

### 11.1. Log Operational Metadata Only

A production system can monitor:

- Count of wrapping tokens issued, successful/failed unwraps, and issue-to-unwrap latency.
- Rate of tokens expiring before reaching the application; alert if thresholds are exceeded.
- Unexpected `creation_path` values or invalid tokens upon delivery to an instance.
- Failed AppRole logins by role/environment, client token renewal failures, and KV ACL errors.
- Vault audit events for `secret-id`, `sys/wrapping/lookup`, `sys/wrapping/unwrap`, and `auth/approle/login`.

Never put `wrapping_token`, `secret_id`, `role_id`, or `client_token` into metric labels, exceptions, log payloads, or trace attributes. Use non-sensitive request IDs or correlation IDs to link events. Audit logs also require strict access control and retention policies.

### 11.2. If Premature Unwrapping Is Suspected

An appropriate response procedure:

1. **Stop** the instance holding the suspected token; do not retry with the same token.
2. Inspect Vault audit logs, wrapping token creation time, `creation_path`, and actual unwrap events.
3. Revoke the corresponding SecretID via its accessor if tracked/collected on the provisioning channel, or follow role revocation/rotation procedures as needed.
4. Review **issued AppRole client tokens**, because revoking a SecretID **does not automatically revoke tokens** already minted. If a logged-in token may have been exposed, revoke affected sessions per incident procedures.
5. Issue a **new SecretID and new wrapping token**, verify the distribution channel, and only then redeploy.

A prematurely consumed wrapping token is a signal worth investigating, not by itself proof that business data was accessed. Distinguish an unwrapped response from the AppRole login step and the permissions the post-login token actually holds.

## 12. Integration Testing

Practice on an isolated dev/test Vault with dummy data. You can use Testcontainers Vault or a dedicated test Vault instance to initialize the auth mount, policies, and AppRole before each test group.

| Scenario | Setup | Verification Expectation |
| --- | --- | --- |
| **Happy path** | Provisioner creates SecretID with `-wrap-ttl=60s`; Java receives RoleID + wrapping token | Spring Vault unwraps, logs in, and reads KV value `ready` |
| **Valid lookup** | Look up an unused wrapping token | `creation_path` matches, token has TTL left; lookup does not consume a use |
| **Wrong creation path** | Wrap a response from a different endpoint | Provenance check rejects it before unwrapping |
| **Expired token** | Set a short TTL and wait past expiration in an isolated test | Unwrap is rejected; new token must be issued |
| **Already-unwrapped token** | Unwrap manually before Java uses it | `SecretId.wrapped` cannot unwrap it again |
| **Invalid/exhausted SecretID** | Issue a SecretID that gets destroyed or runs out of uses | Response unwrap succeeds if intact, but login fails |
| **KV read missing ACL** | Remove `read` on `secret/data/apps/billing-worker` | Login succeeds; KV returns `403` |
| **Replicas sharing a wrapper** | Two instances receive the same wrapping token | Only one instance can unwrap successfully |
| **Re-authentication** | Log in once, then force a new login using options holding the old wrapping token | Subsequent login fails; issue a new wrapping token to recover |
| **Lost unwrap response** | Simulate timeout after Vault may have processed unwrap | Do not retry unconditionally; check audit and re-issue if needed |

You can use the `BillingWorkerSecrets` service class to verify KV v2 read results. The focus of testing **is not** asserting that `AppRoleAuthenticationOptions.builder().build()` returns a non-null object, but **real integration with Vault** and properly classifying errors at each stage.

In the lab, **never reuse one test's wrapping token in another test**. Each case must receive a fresh token from the provisioner so results do not depend on test execution order.

## 13. Review Questions and Practice Tasks

**Question 1.** The provisioner issues a 60-second wrapping token containing a SecretID with a 10-minute TTL. After 70 seconds, the application has not unwrapped it yet. Can it log in using the SecretID inside? Why or why not?

**Question 2.** You ran `vault unwrap` to verify the token, then ran Java with `SecretId.wrapped(VaultToken.of(sameToken))`. Why does Java fail?

**Question 3.** `sys/wrapping/lookup` reports the token is valid, but `creation_path=sys/wrapping/wrap`. Why should the application reject the token if it expects a SecretID issued from `auth/approle/role/billing-worker/secret-id`?

**Question 4.** Spring Vault unwraps the SecretID and logs in successfully. Why might a KV read request still receive `403`?

**Question 5.** A service has a renewable client token that stays alive longer than the wrapping token's TTL. Does this force the service to unwrap repeatedly? What happens when a new AppRole login is eventually required?

**Final exercise:** create the `billing-worker` AppRole, a policy allowing reads on only one KV v2 secret, issue a response-wrapped SecretID, and inject **a fresh wrapping token** into one Spring Vault instance. Perform a lookup to verify `creation_path`, let Spring Vault unwrap and log in automatically, and call `VaultTemplate` to read the data. Prove that the old wrapping token cannot be reused and that the policy blocks write operations.

**Completion criteria:** the learner clearly distinguishes all four credential/token types; understands each TTL; verifies response provenance via metadata; configures `SecretId.wrapped` correctly; identifies unwrap, login, or authorization errors; and describes how credentials are re-issued on restart.

## References

- [Spring Vault — Authentication Methods, AppRole section](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — AppRoleAuthenticationOptions.SecretId](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.SecretId.html)
- [Spring Vault — AppRoleAuthenticationOptions.Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.AppRoleAuthenticationOptionsBuilder.html)
- [Spring Vault — UnwrappingEndpoints](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/UnwrappingEndpoints.html)
- [Spring Vault — AppRoleAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault — AppRole best practices](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern)
- [HashiCorp Vault — Wrapping lookup API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup)
- [HashiCorp Vault — Wrapping unwrap API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap)
- [HashiCorp Vault — AppRole HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/approle)
