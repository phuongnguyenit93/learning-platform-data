# AppRoleAuthentication and AppRoleAuthenticationOptions

## Lesson Objectives

In the **AppRole Authentication** chapter of **SPRING_VAULT**, the two most important APIs for a Java application to log in to HashiCorp Vault via AppRole are:

- `AppRoleAuthenticationOptions`: describes **how RoleID and SecretID are obtained**, which auth mount to use, and which AppRole name to target when retrieving credentials from Vault.
- `AppRoleAuthentication`: executes the authentication flow based on that configuration and returns a **Vault token** so components like `VaultTemplate` can send requests to read KV secrets, call Transit, PKI, and other APIs according to policy.

The practical goal is to configure AppRole in Spring Vault yourself, read a KV v2 secret using the received token, recognize authentication errors, and choose the right credential delivery method for your workload. This lesson uses Spring Vault **4.1.x** as the reference version for Java examples; separate compatibility notes apply for 3.x/4.0.

After completing this lesson, you will be able to explain the login flow; use `provided`, `wrapped`, `pull`, and `absent` under the right conditions; customize the mount path; distinguish AppRole credentials from token sessions; and design safe testing and monitoring scenarios.

## 1. Where the Two APIs Fit in Spring Vault

AppRole is an authentication mechanism for **workloads** (Java services, CI jobs, or workers) provided by Vault. Typically, the application sends `role_id` and `secret_id` to `POST /v1/auth/approle/login`. Vault evaluates the constraints attached to the role and returns a token. That token carries its own policies and TTL; it is what the application uses for subsequent secret calls.

~~~mermaid
sequenceDiagram
    autonumber
    participant Init as Application Config
    participant Auth as AppRoleAuthentication
    participant Vault as Vault /auth/approle
    participant Session as SessionManager
    participant Template as VaultTemplate
    participant KV as KV v2
    Init->>Auth: AppRoleAuthenticationOptions
    Session->>Auth: Request VaultToken when session is needed
    Auth->>Vault: Retrieve RoleID/SecretID if using pull or wrapped
    Vault-->>Auth: Credentials required for login
    Auth->>Vault: POST /v1/auth/approle/login
    Vault-->>Auth: Vault token (TTL, policies)
    Auth-->>Session: VaultToken
    Template->>Session: Get token for request
    Session-->>Template: Valid token
    Template->>KV: GET /v1/secret/data/apps/order-api
    KV-->>Template: Secret or authorization error
~~~

Note: constructing `AppRoleAuthentication` **does not necessarily send a login request immediately**. A session may be created when `SessionManager` first needs a token. `ClientAuthentication.login()` is the action that requests a token; normal applications use `VaultTemplate` together with a session manager rather than calling `login()` manually before every read.

| API | Role | Inputs | Outputs / Related Objects |
| --- | --- | --- | --- |
| `ClientAuthentication` | Abstraction for the authentication operation | Corresponding authentication configuration | `VaultToken` when calling `login()` |
| `AppRoleAuthenticationOptions` | Describes how to obtain AppRole credentials and the auth mount path | RoleID, SecretID, mount path, role name, unwrap options | Immutable configuration object |
| `AppRoleAuthentication` | `ClientAuthentication` implementation for AppRole | `AppRoleAuthenticationOptions`, `VaultClient` | Token from Vault AppRole login |
| `SessionManager` | Supplies tokens for Vault requests; manages token lifecycle depending on implementation | `ClientAuthentication`, scheduler/renewal support | Active token in the session |
| `VaultTemplate` | Interacts with Vault APIs, such as KV v2 | `VaultClient` and `SessionManager` | Read/write results according to policy |

**Boundary of responsibility:** `AppRoleAuthentication` does not decide which policies are attached to a role, does not generate SecretIDs unless configured in pull mode with a suitable bootstrap token, does not grant KV permissions on its own, and does not replace `SessionManager` token session management.

## 2. Understanding `AppRoleAuthenticationOptions`

### 2.1. Configuration Properties

`AppRoleAuthenticationOptions` uses a builder pattern:

~~~java
AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
        .path("approle")
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.provided(secretId))
        .build();
~~~

The following table explains its components:

| Builder Method | Meaning | When Needed |
| --- | --- | --- |
| `path(String)` | **Mount path** of the AppRole auth method; defaults to `approle` | Change when Vault mounts it at another path, e.g., `team-approle` |
| `roleId(RoleId)` | RoleID source or how to obtain RoleID | Every AppRole authentication mode ultimately needs a RoleID |
| `secretId(SecretId)` | SecretID source or marker to omit SecretID | Required to provide a SecretID when the role has `bind_secret_id=true` |
| `appRole(String)` | **Role name** in Vault, such as `order-api` | Needed when `RoleId.pull` or `SecretId.pull` must call endpoints by role name |
| `unwrappingEndpoints(UnwrappingEndpoints)` | Customizes unwrap mechanism/endpoints | Only when using response wrapping with special compatibility requirements |
| `build()` | Builds the options object after validating configuration | After setting all required fields |

The options object is **immutable** after `build()`. To change the credential source or mount path, create a new configuration; `build()` neither issues tokens nor sends login requests.

### 2.2. How Does `path` Differ from `appRole`?

Suppose an administrator ran:

~~~bash
vault auth enable -path=team-approle approle
vault write auth/team-approle/role/order-api \
    bind_secret_id=true \
    token_policies="order-api-read"
~~~

Then:

- `path("team-approle")` specifies where the auth method is mounted. The login endpoint will be `/v1/auth/team-approle/login`.
- `appRole("order-api")` is the **role name** used to retrieve RoleID or SecretID in pull mode, e.g., `/v1/auth/team-approle/role/order-api/secret-id`.
- `RoleId.provided(roleId)` is the issued RoleID **value**; it does not necessarily match the role name.
- Do not include `auth/` in `path()`: in this example use `team-approle`, not `auth/team-approle` or a full URL.

If the application is already given RoleID and SecretID (provided mode), `appRole()` is not strictly required just to log in. If you use pull mode, the role name is required so Spring Vault can construct the credential issuance endpoints.

## 3. Options for Obtaining RoleID and SecretID

Spring Vault models **how credentials are acquired** using two nested types in `AppRoleAuthenticationOptions`: `RoleId` and `SecretId`. They are not the `VaultToken` issued after login.

### 3.1. Ways to Obtain RoleID

| Factory Method | What Will Spring Vault Do? | Prerequisites |
| --- | --- | --- |
| `RoleId.provided(String)` | Uses an existing RoleID | Application receives the value from deployment environment/broker |
| `RoleId.pull(VaultToken)` | Calls the role-id endpoint to read RoleID | `appRole` is set and **bootstrap token** has permission to read the endpoint |
| `RoleId.wrapped(VaultToken)` | Unwraps a response containing RoleID | Valid, unused wrapping token with remaining TTL |

### 3.2. Ways to Obtain SecretID

| Factory Method | What Will Spring Vault Do? | Prerequisites |
| --- | --- | --- |
| `SecretId.provided(String)` | Uses a pre-issued SecretID | SecretID still has TTL/uses left and matches the role |
| `SecretId.pull(VaultToken)` | Calls the endpoint that generates a SecretID for the role | `appRole` is set and bootstrap token has permission to **create SecretIDs** |
| `SecretId.wrapped(VaultToken)` | Unwraps a response containing SecretID | Wrapping token is still valid and not yet unwrapped |
| `SecretId.absent()` | Omits the `secret_id` field during login | Valid only when the Vault AppRole **does not** require a SecretID |

`RoleId` has no `absent()`: AppRole always needs `role_id` so Vault can identify the role. `SecretId.absent()` explicitly represents a configuration without a SecretID, not a way to bypass `bind_secret_id=true`.

### 3.3. How Do Push, Pull, and Wrapped Differ?

**Provided (push credentials):** the provisioner generates and distributes RoleID/SecretID beforehand; Java receives the strings and logs in. The application does not need a token with AppRole management permissions. Simple to understand and deploy, but credentials must be protected on the distribution channel, in runtime memory, and across restarts.

**Pull:** Java is given an **initial/bootstrapping Vault token** and uses it to read the RoleID and/or request a SecretID. This automates credential retrieval, but shifts the responsibility of protecting a token authorized on credential-issuing endpoints onto the workload. Never use an admin token or root token as a bootstrap token.

**Wrapped:** the provisioner calls Vault with `-wrap-ttl` to receive a single-use wrapping token; Java unwraps it and uses the inner credential to log in. This reduces raw SecretID exposure during transit, but requires careful handling of the wrapping token's short lifetime and **single-use** nature.

In all cases, **AppRole login** still sends JSON containing `role_id` and (when needed) `secret_id`; `AppRoleAuthenticationOptions` changes **how those two values are prepared** before login.

## 4. Working Example: Spring Vault with Provided RoleID and SecretID

### 4.1. Prepare the Policy and AppRole on a Lab Vault

This example runs against an initialized dev/lab Vault with an admin token authorized to configure auth and policies. Adjust addresses and mounts for your environment. Never run with real credentials or place a root token inside an application.

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"

# If the AppRole auth mount does not exist yet:
vault auth enable approle

# If the KV v2 mount named "secret" does not exist yet:
vault secrets enable -path=secret -version=2 kv

# Sample data; do not use real passwords in the terminal.
vault kv put secret/apps/order-api greeting="hello-from-vault"
~~~

Create `order-api-read.hcl`:

~~~hcl
path "secret/data/apps/order-api" {
  capabilities = ["read"]
}
~~~

Write the policy and create the role:

~~~bash
vault policy write order-api-read order-api-read.hcl

vault write auth/approle/role/order-api \
    bind_secret_id=true \
    secret_id_ttl=30m \
    secret_id_num_uses=5 \
    token_policies="order-api-read" \
    token_ttl=20m \
    token_max_ttl=2h \
    token_type=service

vault read auth/approle/role/order-api
~~~

If the mount already exists, skip the corresponding `auth enable`/`secrets enable` command. When choosing TTL, use count, policies, and network settings for production, align them with your provisioning and workload restart flow. Allowing 5 SecretID uses in this example is for convenient practice; real environments often issue per-instance SecretIDs with tighter limits.

The provisioner (not the production JVM) retrieves the values:

~~~bash
vault read -field=role_id auth/approle/role/order-api/role-id
vault write -f -field=secret_id auth/approle/role/order-api/secret-id
~~~

Deliver these two values to runtime via a trusted secret injection mechanism. Avoid storing them in Git, public config files, CI logs, or Docker images.

### 4.2. Java Configuration Using `AbstractVaultConfiguration`

For Spring Vault 4.1.x, the snippet below is a minimal configuration. Deployment must provide `VAULT_ADDR`, `VAULT_ROLE_ID`, and `VAULT_SECRET_ID`. You can replace the environment variable helper with an appropriate credential provider.

~~~java
package example.vault;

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
public class OrderVaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .path("approle")
                        .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                        .secretId(SecretId.provided(requiredEnv("VAULT_SECRET_ID")))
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

**Key points:**

1. `vaultEndpoint()` defines the Vault URL; in production use HTTPS and proper CA/TLS trust configuration.
2. `AppRoleAuthenticationOptions.builder()` defines how to obtain RoleID, SecretID, and the mount path.
3. `new AppRoleAuthentication(options, vaultClient())` instantiates the `ClientAuthentication` implementation. Constructing the object does not immediately mint a token.
4. `AbstractVaultConfiguration` provides foundational beans such as `VaultTemplate` and `SessionManager`, allowing services to inject `VaultTemplate`. In Spring Vault 4.1.x, `vaultClient()` is the current approach; some older versions use a constructor taking `restOperations()`.
5. `VAULT_SECRET_ID` is a bootstrap credential for login, **not** a Vault client token; do not manually send it in the `X-Vault-Token` HTTP header.

Do not mix `spring.cloud.vault.*` properties into this setup if the project only uses **Spring Vault Core**. Those properties belong to **Spring Cloud Vault** and have their own auto-configuration flow.

### 4.3. Reading KV v2 with `VaultTemplate`

~~~java
package example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderConfigService {

    private final VaultTemplate vaultTemplate;

    public OrderConfigService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String loadGreeting() {
        VaultResponse result = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("apps/order-api");

        if (result == null) {
            throw new IllegalStateException("Vault secret does not exist");
        }

        Map<String, Object> data = result.getRequiredData();
        Object greeting = data.get("greeting");
        if (!(greeting instanceof String)) {
            throw new IllegalStateException("Invalid greeting secret");
        }
        return (String) greeting;
    }
}
~~~

In this case:

- `VaultTemplate` obtains a token from the session manager and sends it on requests to Vault.
- `opsForKeyValue("secret", KV_2)` understands KV v2 paths. The logical path in Java is `apps/order-api`, while the policy must grant `read` on `secret/data/apps/order-api`.
- If the application attempts to write `secret/apps/order-api` with a `read`-only policy, Vault returns an authorization error. This is an **authorization** error, not a RoleID/SecretID error.

You can verify that `loadGreeting()` returns `hello-from-vault` from the lab data. However, never expose real secrets in HTTP responses or logs in production applications.

## 5. Example: Wrapped SecretID, Provided RoleID

A common scenario: the provisioner passes a **wrapping token** instead of a raw SecretID. Provisioner CLI:

~~~bash
vault write -wrap-ttl=60s -f \
    auth/approle/role/order-api/secret-id
~~~

The output contains a short-lived `wrapping_token`. The broker delivers this token exclusively to **one instance** over a trusted channel. In Java, replace the options section from the previous example:

~~~java
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.VaultToken;

AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.wrapped(
                        VaultToken.of(requiredEnv("VAULT_WRAPPED_SECRET_ID_TOKEN"))))
                .build();
~~~

**Actual request flow:** Spring Vault uses the wrapping token to call the unwrap API, reads the `secret_id` field from the payload, and then sends the AppRole login request. The wrapping token is not the primary token attached to `VaultTemplate` for reading KV.

Design consequences:

- A wrapping token can only be unwrapped **once** within its TTL. A retry/re-initialization attempting to reuse the already-unwrapped wrapping token will fail; retrying is safe only if a mechanism exists to issue fresh credentials.
- If the SecretID is configured with `secret_id_num_uses=1`, it allows only one login. The active token can continue being used until it expires, but new logins require fresh credentials.
- A rejected unwrap cannot be solved by increasing the Vault client token TTL. Those are two different credentials.
- Do not log the unwrap payload and never pass wrapping tokens as command-line arguments in environments where other users can inspect processes.

`RoleId.wrapped(VaultToken)` is also supported, but if you want to wrap both RoleID and SecretID, you must design distribution and unwrapping appropriately. Never pass **one single-use wrapping token** to two separate unwrap operations expecting both to succeed.

## 6. Example: Full Pull Mode Using a Bootstrap Token

Spring Vault allows using an **initial token** to actively fetch RoleID and generate a SecretID from Vault before calling AppRole login.

~~~java
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.VaultToken;

VaultToken initialToken = VaultToken.of(
        requiredEnv("VAULT_APPROLE_BOOTSTRAP_TOKEN"));

AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .appRole("order-api")
                .roleId(RoleId.pull(initialToken))
                .secretId(SecretId.pull(initialToken))
                .build();
~~~

When `AppRoleAuthentication.login()` runs, the flow includes:

1. `GET /v1/auth/approle/role/order-api/role-id` with the bootstrap token to retrieve `role_id`.
2. `POST /v1/auth/approle/role/order-api/secret-id` with the bootstrap token to request a new SecretID.
3. `POST /v1/auth/approle/login` using the obtained RoleID/SecretID to receive the **workload's token**.
4. The session manager uses the workload token for KV/Transit/PKI according to granted policies.

For ACLs, the bootstrap token needs permissions equivalent to the following (paths depend on the auth mount):

~~~hcl
# Policy for bootstrapping, NOT for reading KV.
path "auth/approle/role/order-api/role-id" {
  capabilities = ["read"]
}

path "auth/approle/role/order-api/secret-id" {
  capabilities = ["update"]
}
~~~

Separate the bootstrap token from the workload token. A token used to fetch RoleID/SecretID **has authority to mint login credentials** and therefore must be tightly controlled: short TTL, scoped to the role, trusted delivery, and full auditing. Many systems prefer pre-issuing SecretIDs via a broker or wrapped mode rather than giving applications permission to create SecretIDs.

Mixed modes are supported, such as `RoleId.provided(...)` with `SecretId.pull(initialToken)`. When pulling either value, `appRole("order-api")` is still required to construct the corresponding endpoint. `AppRoleAuthenticationOptions` is where these combinations are expressed.

## 7. Special Example: Omitting SecretID

`SecretId.absent()` instructs Spring Vault to omit the `secret_id` field from the login JSON:

~~~java
AppRoleAuthenticationOptions options =
        AppRoleAuthenticationOptions.builder()
                .path("approle")
                .roleId(RoleId.provided(requiredEnv("VAULT_ROLE_ID")))
                .secretId(SecretId.absent())
                .build();
~~~

Only configure this when the Vault role sets `bind_secret_id=false` and enforces appropriate compensating constraints (such as CIDRs and network controls). In typical AppRole deployments, **keep `bind_secret_id=true`**. Omitting SecretID removes a layer of protection; RoleID should not be treated as sufficiently secure in every environment.

Do not use `SecretId.absent()` merely to "fix" a `permission denied` error. If Vault requires a SecretID, such a login will fail. Likewise, a provided SecretID whose TTL or use count is exhausted must be re-issued; client options cannot override that state on Vault.

## 8. SessionManager, Token Lifecycle, and Consequences of Single-Use Credentials

### 8.1. Two Separate Lifecycles

Distinguish between:

| Object | When Generated? | Why Does It Expire? | Who Manages It? |
| --- | --- | --- | --- |
| **RoleID** | When Vault creates/updates the role identifier | Role changed/deleted, RoleID rotated | Vault/provisioner |
| **SecretID** | When generated or pushed in Vault | `secret_id_ttl`, `secret_id_num_uses`, destroyed, CIDR mismatch | Vault/provisioner and distribution mechanism |
| **Wrapping token** | When a response is wrapped | Short TTL or unwrapped once | Vault and recipient |
| **Client token** | When AppRole login succeeds | TTL, explicit max TTL, use limit, revocation, or other conditions | Vault and `SessionManager` |

For example, a SecretID may allow **one login** while the workload token has `token_ttl=20m` and `renewable=true`. The application can keep using/renewing that token within the limits allowed by Vault without consuming the SecretID for each KV read. Once the token can no longer be renewed, a new session must be created via login. If the SecretID is already exhausted and no fresh credential is supplied, re-login will fail.

### 8.2. What Does `LifecycleAwareSessionManager` Help With?

Standard `AbstractVaultConfiguration` creates a suitable `SessionManager`, typically `LifecycleAwareSessionManager`. This component can schedule token renewal when Vault permits and manages the session while the application runs.

However, it **does not automatically rotate SecretIDs** and **does not mint new wrapping tokens**. `AppRoleAuthenticationOptions` holds the inputs needed for the next login; if that is an exhausted `SecretId.provided` or an already-unwrapped `SecretId.wrapped`, a new login attempt will fail.

For long-running services, design a credential replacement path before losing the ability to re-authenticate. Never assume token renewal runs forever: TTL, token type, explicit max TTL, policies, and Vault operations can all stop renewal.

### 8.3. Do Not Call `login()` on Every Request

An anti-pattern to avoid:

~~~java
// Anti-pattern: calling login repeatedly when reading each secret.
VaultToken token = clientAuthentication.login();
// Calling login() again on the next request can exhaust SecretID uses.
~~~

Instead of logging in manually every time, use the `VaultTemplate`/`SessionManager` managed by Spring Vault, and observe login/renewal events safely. A SecretID's use count is not the number of KV calls allowed with the issued token.

## 9. Integration with Spring Cloud Vault: Distinguishing APIs Clearly

If your application uses **Spring Cloud Vault**, you can declare AppRole via framework properties, for example:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: APPROLE
      app-role:
        app-role-path: approle
        role-id: ${VAULT_ROLE_ID}
        secret-id: ${VAULT_SECRET_ID}
~~~

In this configuration, values are resolved from environment variables when Spring processes placeholders; the deployment system must supply both variables securely. This is the **Spring Cloud Vault integration path**; those properties do not automatically take effect if the classpath only contains `spring-vault-core`. Depending on the Spring Cloud Vault version and bootstrap mode, configuration loading and login timing also differ.

When choosing **Spring Vault Core with `AbstractVaultConfiguration`**, you explicitly construct `AppRoleAuthenticationOptions` as shown in the Java examples. When choosing **Spring Cloud Vault**, follow the properties and auto-configuration mechanism for your exact version, and avoid accidentally registering two conflicting `ClientAuthentication` beans.

## 10. Common Errors and Pinpointing the Right Layer

| Symptom | Likely Error Layer | What to Check |
| --- | --- | --- |
| Error during `build()` or bean creation | Application config | Missing RoleID, invalid pull/`appRole` combination, blank env var, malformed URL |
| `404` or mount error at login | Vault auth path | Does `path("approle")` match the mount? Did you accidentally include `auth/`? |
| `400`/`403` at login | RoleID, SecretID, or role constraints | `bind_secret_id`, SecretID TTL/num_uses, CIDRs, whether the role exists |
| Failed to fetch RoleID in pull mode | Bootstrap token/role path | Is `appRole` named correctly? Does bootstrap policy allow `read` on role-id? |
| Failed to fetch SecretID in pull mode | Bootstrap token/role path | Does bootstrap policy allow `update` on the role secret-id endpoint? |
| Unwrap fails or payload lacks `secret_id` | Response wrapping | Wrapping token already used or TTL expired? Was the SecretID-generation response wrapped? |
| Login succeeds but KV read returns `403` | **Token** policy/CIDR | `token_policies`, KV2 mount and `secret/data/...` path, token bound CIDR |
| Works initially, fails on restart | Credential lifecycle | SecretID uses exhausted; wrapped token already unwrapped; fresh credential required |
| Secret reads fail mid-run | Token session / connectivity | Token TTL expired/non-renewable, token type, policy changed, TLS or network |

Ordered troubleshooting approach:

1. Safely verify the URL, TLS, auth mount, and endpoint: `/v1/auth/<path>/login`.
2. Determine whether options use `provided`, `pull`, `wrapped`, or `absent`; if pull, inspect `appRole` and the bootstrap token's policy.
3. Determine whether the error occurs **before login (pull/unwrap)** or **at login**.
4. Once login succeeds, inspect the token's TTL/policies/CIDRs and the endpoint `VaultTemplate` is calling. For KV v2, the API URL differs from the logical path.
5. Use Vault audit logs/metrics and sanitized application traces. Log only error codes, operation types, appropriate endpoint levels, and correlation IDs; never log SecretIDs, wrapping tokens, client tokens, or secret payloads.

Do not assume a `permission denied` from a KV read means the SecretID is wrong. If you already have a token, you most likely need to check **authorization** or token validity.

## 11. Designing Integration Tests

A minimal verification suite can spin up an isolated dev/test Vault or Testcontainers Vault, creating roles, policies, and dummy secrets before running tests. Verify both happy paths and failure boundaries.

| Scenario | Setup | Expected Outcome |
| --- | --- | --- |
| **Provided succeeds** | Valid RoleID/SecretID, `read` policy on exact KV path | `VaultTemplate` reads `greeting` correctly |
| **Wrong SecretID** | Alter one character in SecretID | No token issued |
| **Wrong mount path** | Non-existent `path("other-approle")` | Login fails on endpoint; cannot read KV |
| **Missing policy** | Token only has a policy that does not permit reading that secret | Login succeeds, but KV returns `403` |
| **Single-use SecretID** | `secret_id_num_uses=1`, call login twice independently | First succeeds, second fails |
| **Already-used wrapping token** | Unwrap before Java uses it, or try unwrapping twice | Subsequent attempt fails to retrieve SecretID |
| **Pull missing ACL** | Bootstrap token lacks `update` on secret-id endpoint | Fails at SecretID generation before login |
| **TTL/restart** | Short-lived credential, restart after SecretID expires | Triggers requirement for fresh credential issuance |

Do not write tests that merely assert the builder is non-null; useful tests verify actual requests or real Vault behavior. When testing CIDRs, use a network setup that reproduces **the source IP observed by Vault**; a shared container network or localhost may not validate production assumptions.

### Safe Operational Observability

Track login success/failure rates, SecretID issuance errors, unwrap errors, token renewal failures, and Vault call latency. Keep metrics and tags free of credentials. Restrict access to audit logs and rotate credentials if exposure is suspected.

For services using Transit encryption or PKI instead of KV, the AppRole client configuration here can still be reused. Only change the **Vault policy and `VaultTemplate` operations** for the corresponding secrets engine; no new authentication method is needed.

## 12. Reinforcement Exercises and Completion Criteria

1. Create an AppRole `order-api` with a policy that only reads `secret/data/apps/order-api`, supply RoleID/SecretID to `OrderVaultConfig`, and verify `loadGreeting()`.
2. Change the auth method mount to `team-approle`, update `path(...)`, and explain why `appRole("order-api")` cannot substitute for `path`.
3. Switch from `SecretId.provided(...)` to `SecretId.wrapped(...)`; rerun with the old wrapping token, observe, and explain the error.
4. Test full pull mode with a minimal bootstrap token policy; remove `update` permission on the secret-id endpoint to confirm why it fails.
5. Set `secret_id_num_uses=1`; explain why the app can continue reading KV multiple times using the session token while a new AppRole login fails.

**Done when:** the learner can distinguish options from authentication, configure provided/wrapped/pull modes, use `VaultTemplate` to read a KV secret with least privilege, separate authentication errors from authorization errors, and explain the independent lifecycles of SecretID and Vault tokens. Never store or log real credentials.

## References

- [Spring Vault 4.1 — Authentication Methods / AppRole](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — AppRoleAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
- [Spring Vault API — AppRoleAuthenticationOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.html)
- [Spring Vault API — AppRoleAuthenticationOptions.Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.AppRoleAuthenticationOptionsBuilder.html)
- [Spring Vault API — AbstractVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [HashiCorp Vault — AppRole authentication](https://developer.hashicorp.com/vault/docs/auth/approle)
- [HashiCorp Vault — AppRole API](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [Spring Cloud Vault — Authentication (distinguishing integration approaches)](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
