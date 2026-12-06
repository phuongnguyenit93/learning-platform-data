# Providing ClientAuthentication and Authentication Options

In the **Java Configuration** chapter of **SPRING_VAULT**, `VaultEndpoint` tells the application which HashiCorp Vault instance to connect to, while **`ClientAuthentication` determines how the application obtains or supplies the credentials used to call Vault**. Once authentication succeeds, Vault evaluates that identity's policies before allowing KV secret reads, Transit encryption, or PKI access.

This lesson focuses on providing `ClientAuthentication` in Spring Vault Java configuration, choosing a login method per environment, and understanding the relationship between **authentication, authorization, tokens, sessions, and leases**. The locally runnable example uses `TokenAuthentication`; production approaches such as **AppRole** and **Kubernetes authentication** are analyzed in terms of authentication flow and configuration requirements so demo tokens are not confused with workload authentication.

## 1. The Role of ClientAuthentication in Spring Vault

`ClientAuthentication` is an interface in the `org.springframework.vault.authentication` package. It is the extension point for obtaining a Vault token representing the identity the application will use. Conceptually, an implementation provides a `login()` operation and returns a `VaultToken`; how that token is obtained depends on the authentication method.

It is important to distinguish three layers:

| Layer | Question to answer | Typical component |
| --- | --- | --- |
| Endpoint | Which Vault server do requests go to? | `VaultEndpoint` |
| Authentication | How does the workload prove its identity and obtain a token? | `ClientAuthentication` |
| Authorization | Which APIs/paths is that token allowed to access? | Vault policies attached to the token/role |

Overall flow:

~~~mermaid
sequenceDiagram
    participant App as Spring Application
    participant Auth as ClientAuthentication
    participant Vault as HashiCorp Vault
    participant Ops as VaultTemplate

    App->>Auth: Request credentials
    alt TokenAuthentication
        Auth-->>App: Use already-supplied token
    else Workload login
        Auth->>Vault: Log in with workload identity
        Vault-->>Auth: Return token and TTL/policy info
        Auth-->>App: Supply token
    end
    App->>Ops: Read KV v2 secret
    Ops->>Vault: Request using token
    Vault->>Vault: Evaluate policy
    Vault-->>Ops: Data or 403/404 error
~~~

The diagram expresses logical responsibilities; it does not imply every implementation makes a network login call on every request. Spring Vault can use **session/token management** to reuse or renew tokens depending on configuration and the login method's capabilities.

### A Valid Token Does Not Guarantee Sufficient Permissions

When Vault accepts a token, it also evaluates the policies applied to the target API path. For example, for KV v2 at mount `secret` and secret `orders/api`, the minimal read permission is typically:

~~~hcl
path "secret/data/orders/api" {
  capabilities = ["read"]
}
~~~

A token that can call the health endpoint or read another secret **does not mean** it is allowed to read `secret/data/orders/api`. If a read is denied, inspect both authentication status and policies.

## 2. Commonly Used Authentication Methods

Spring Vault supports multiple authentication strategies, and **there is no single best choice for every workload**. The choice depends on where the application runs and how initial credentials can be delivered securely.

| Method | Initial credential | Suitable use cases | Operational notes |
| --- | --- | --- | --- |
| **Token** | Existing Vault token | Local, experiments, controlled temporary integrations | Does not log in or auto-renew via `TokenAuthentication` alone |
| **AppRole** | RoleID and typically SecretID | Self-managed workloads outside Kubernetes, CI, or servers with a secure SecretID delivery channel | Protect SecretID, consider response wrapping, limit TTL/uses, role, and policies |
| **Kubernetes** | ServiceAccount JWT | Applications running in Kubernetes | Vault role must match ServiceAccount, namespace, and audience when used |
| **AWS IAM/EC2** | AWS identity proof from the runtime environment | Workloads running on AWS | Scope IAM role/principal; ensure proper signing mechanism and Vault endpoint |
| **GCP IAM/GCE** | Google Cloud identity proof | Workloads running on Google Cloud | Bind service account and grant token permissions strictly as needed |
| **TLS certificate auth** | Client certificate and private key | Environments already operating mTLS/PKI for workloads | Requires managing private keys, CAs, and certificate lifecycles |
| **Userpass/LDAP/OIDC** | User credentials or user session | Human users or interactive tools | Generally not the primary choice for long-running services |

Commonly used class names in Spring Vault include `TokenAuthentication`, `AppRoleAuthentication`, and `KubernetesAuthentication`; specific providers, constructor signatures, and options may vary across Spring Vault versions. For cloud or TLS authentication, verify supported modules and APIs in the **actual library version** before integrating.

**Selection principle:** prefer the identity that the runtime environment can prove natively. Workloads in Kubernetes should generally use Kubernetes auth; processes running in AWS/GCP can use their respective cloud identities. Static tokens are a convenient learning tool but should not become the default for production services.

## 3. Minimal Java Configuration with TokenAuthentication

To clearly observe the role of the `ClientAuthentication` interface, start with a Vault dev server and a pre-created token.

### 3.1. Adding the Dependency

In a Spring Boot project, add the core Spring Vault library:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This example assumes the project has dependency management or a BOM managing a Spring Vault version compatible with Spring Framework. If not, declare a specific compatible version. The code uses Java 17 or later.

### 3.2. Preparing Local Vault and a Test Secret

Start the dev server in a dedicated terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

In another terminal on Bash:

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token

vault kv put secret/orders/api apiKey=demo-only-key
vault kv get secret/orders/api
~~~

For PowerShell, set environment variables as follows:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
~~~

The example assumes the dev server has KV v2 at mount `secret`. You can confirm with `vault secrets list -detailed`. The `kv put` command must run in an environment where `VAULT_ADDR` and `VAULT_TOKEN` are set.

**The dev server's root token is strictly for lab use.** Production applications must never use root tokens, sample tokens, or plaintext HTTP connections.

### 3.3. Providing ClientAuthentication via AbstractVaultConfiguration

Create `AppVaultConfiguration.java` in a package scanned by Spring Boot:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Locale;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class AppVaultConfiguration extends AbstractVaultConfiguration {

    private final Environment environment;

    public AppVaultConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        URI uri = URI.create(
                environment.getRequiredProperty("VAULT_ADDR"));

        String scheme = uri.getScheme();
        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException(
                    "VAULT_ADDR must be an http(s)://host[:port] URL");
        }

        int port = uri.getPort() >= 0
                ? uri.getPort()
                : ("https".equalsIgnoreCase(scheme) ? 443 : 80);

        VaultEndpoint endpoint = VaultEndpoint.create(uri.getHost(), port);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));
        return endpoint;
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = environment.getRequiredProperty("VAULT_TOKEN");
        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "VAULT_TOKEN must not be blank");
        }
        return new TokenAuthentication(token);
    }
}
~~~

In a subclass of `AbstractVaultConfiguration`, the two methods to provide are:

- `vaultEndpoint()`: specifies the Vault server address.
- `clientAuthentication()`: returns the authentication mechanism used by the Spring Vault infrastructure.

`AbstractVaultConfiguration` provides the infrastructure beans, including `VaultTemplate`, so there is no need to define an extra `@Bean VaultTemplate` for this example.

**Why read the token from the environment?** `Environment.getRequiredProperty("VAULT_TOKEN")` requires a token value at runtime and avoids committing tokens to source code. However, environment variables are still a credential delivery channel whose access, logs, and diagnostic tools must be controlled. When moving to production, replace `TokenAuthentication` with workload-based auth.

**Why not set a default token?** If a token is forgotten, the application should fail early instead of silently falling back to a demo root token. In practice, successfully creating the `TokenAuthentication` bean only proves a token string exists, **not that Vault accepts the token**; you must make a real request to verify it.

## 4. Reading KV v2 via VaultTemplate After Authentication

Create `OrdersSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretReader {

    private final VaultTemplate vaultTemplate;

    public OrdersSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String readApiKey() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/api");

        Map<String, Object> data =
                response == null ? null : response.getData();

        Object value = data == null ? null : data.get("apiKey");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException(
                    "Secret is missing the apiKey field at secret/orders/api");
        }
        return key;
    }
}
~~~

In the `@SpringBootApplication` class, you can add a bean to verify at startup:

~~~java
@Bean
CommandLineRunner verifyVault(OrdersSecretReader reader) {
    return args -> {
        reader.readApiKey();
        System.out.println("Authenticated and read KV v2 secret successfully");
    };
}
~~~

This snippet requires importing `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`; it is a method placed inside a Spring configuration class, not a standalone Java file. Print only the status—**never print the token or apiKey**.

The read request corresponds to the HTTP path:

~~~text
GET /v1/secret/data/orders/api
~~~

In `opsForKeyValue("secret", KV_2)`, `secret` is the **mount**; in `get("orders/api")`, `orders/api` is the **relative secret path**. Spring Vault handles the KV v2 `data` segment. If the token lacks `read` permission on `secret/data/orders/api`, Vault may reject the request even if the endpoint connects fine.

## 5. From Static Tokens to AppRole

**AppRole** is a Vault auth method commonly used for self-managed workloads or automated systems that can receive credentials over a secure provisioning channel. It does not require interactive human login every time the application starts.

### 5.1. How RoleID, SecretID, and Tokens Differ

| Component | Role | How to handle |
| --- | --- | --- |
| RoleID | Identifier of the AppRole to log in as | Do not treat as sufficient credential alone when SecretID is enabled |
| SecretID | Additional proof for login | Protect like a secret; deliver securely, restrict TTL/uses where appropriate |
| Vault token | Returned by Vault after a valid AppRole login | Has policies, TTL, and renew/revoke behavior depending on configuration |
| Vault role/policy | Constrains permissions and token lifecycle | Configured on the Vault side; not generated by the Java client |

Typical flow:

~~~mermaid
sequenceDiagram
    participant Deploy as Deployment System
    participant Java as Java Application
    participant Vault as Vault AppRole
    Deploy-->>Java: Securely supply RoleID and SecretID
    Java->>Vault: POST auth/approle/login
    Note right of Java: role_id + secret_id
    Vault-->>Java: Client token and TTL
    Java->>Vault: Call KV API with client token
    Vault-->>Java: Result per policy
~~~

To picture the Vault-side configuration, suppose an administrator created an `orders-read` policy with KV v2 read permission. A lab example creating the role:

~~~bash
vault auth enable approle
vault write auth/approle/role/orders-reader \
  token_policies="orders-read" \
  token_ttl="30m" \
  token_max_ttl="1h"

vault read auth/approle/role/orders-reader/role-id
vault write -f auth/approle/role/orders-reader/secret-id
~~~

**Never write SecretID into logs or shared documents.** You can use response wrapping, limit SecretID TTL/uses, and leverage your platform's credential delivery channel to reduce exposure risk. In production, operations must design how RoleID/SecretID are provisioned, revoked, and rotated.

### 5.2. Providing AppRoleAuthentication in Java

At the Java layer, `clientAuthentication()` must still **return a `ClientAuthentication`**. Unlike `TokenAuthentication`, an AppRole setup needs options (RoleID, SecretID, and auth mount path if non-default) **plus an HTTP client/`RestOperations` for login**. Conceptual structure:

~~~text
RoleID + SecretID (received securely by the workload)
    |
    v
AppRoleAuthenticationOptions
    |
    v
AppRoleAuthentication(options, loginRestOperations)
    |
    v
ClientAuthentication -> Vault token -> VaultTemplate
~~~

Commonly used classes are `AppRoleAuthentication` and `AppRoleAuthenticationOptions`. When coding against a specific Spring Vault version, use that version's builder and constructor APIs; ensure `loginRestOperations` points to the right Vault endpoint and **does not circularly depend on an already-authenticated `VaultTemplate` that requires a token to initialize**.

Do not create a `VaultTemplate` just for login and then reuse that same instance to build authentication, as that can create a circular dependency or cause login requests to demand a token that does not exist yet. The responsibilities of the login client and the authenticated API client should be cleanly separated in configuration.

**Switching to AppRole does not bypass policies.** Vault itself determines the policies of the token issued for the role.

## 6. Kubernetes Authentication Based on Workload Identity

On Kubernetes, a service running in a Pod typically has a ServiceAccount. Once Vault Kubernetes auth is configured, the application can prove its identity using a Kubernetes-issued **ServiceAccount JWT** and receive a Vault token for the corresponding role.

### 6.1. Involved Components

| Component | Where configured | Meaning |
| --- | --- | --- |
| Kubernetes ServiceAccount | Kubernetes | Identity of the Pod/workload |
| Projected ServiceAccount JWT | Pod filesystem or configured token mechanism | Proof sent when logging into Vault |
| Vault Kubernetes auth mount | Vault | `auth/kubernetes/login` endpoint (or custom mount) |
| Vault Kubernetes role | Vault | Binds ServiceAccount, namespace, audience, and policies |
| `KubernetesAuthentication` | Spring Vault application | Provider performing login to obtain a token |

Example Vault-side role setup, assuming Kubernetes auth is enabled and configured to verify JWTs:

~~~bash
vault write auth/kubernetes/role/orders-reader \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  policies=orders-read \
  ttl=1h
~~~

In real deployments, the role may need audience and additional constraints matching the issuer, Kubernetes version, how the ServiceAccount token is mounted, and cluster policies. Never assume every Pod automatically mounts a JWT or that a JWT is accepted for every audience.

Logical flow:

~~~mermaid
sequenceDiagram
    participant Pod as Orders Pod
    participant K8s as Kubernetes
    participant Vault as Vault Kubernetes Auth
    K8s-->>Pod: ServiceAccount JWT
    Pod->>Vault: auth/kubernetes/login (role, jwt)
    Vault->>Vault: Verify ServiceAccount/namespace/audience
    Vault-->>Pod: Vault token with attached policy
    Pod->>Vault: Read secret with Vault token
~~~

### 6.2. What Changes in Java Code?

`vaultEndpoint()` can remain unchanged since the Vault address is independent of how you log in. `clientAuthentication()` will instantiate `KubernetesAuthentication` with corresponding options such as **role name**, token file path or JWT supplier, auth mount path, and login HTTP client.

The critical point is not hardcoding a JWT into source code, but ensuring the provider reads the **current Pod's JWT**, handles the token file location properly, and manages the token lifecycle after Vault issues it. Constructor/builder APIs of `KubernetesAuthentication` vary across Spring Vault generations; refer to the documentation of the exact version in use when implementing details.

Common errors in Kubernetes auth include:
- Pod running under a ServiceAccount different from the one bound in the Vault role.
- Pod's namespace outside the role's allowed list.
- JWT expired, not mounted, or having the wrong audience/issuer.
- Vault's Kubernetes auth not properly configured for the cluster.
- Login succeeds, but the Vault token's policy lacks permission to read the secret.

For these errors, changing `VAULT_ADDR` or retrying KV requests will not resolve a mismatched role, audience, or policy.

## 7. Cloud Authentication, TLS Certificates, and Other Cases

If the application does not run on Kubernetes, choose an authentication method suited to the platform environment:

- **AWS IAM/EC2 authentication:** Vault verifies AWS identity proof, suitable for AWS workloads with an appropriate IAM role. Avoid issuing and storing a long-lived Vault token when the environment already has a verifiable identity.
- **GCP IAM/GCE authentication:** Workloads use Google Cloud identity matching a Vault auth role bound to a service account.
- **TLS certificate authentication:** The client holds a securely issued certificate and private key, and Vault binds certificate attributes to roles/policies. Beyond server TLS verification, you must manage client certificate lifecycles and revocation.
- **Userpass, LDAP, or OIDC:** Better suited for interactive user scenarios or specialized requirements; avoid making personal passwords the credentials of continuously running services.

In all cases, `ClientAuthentication` only addresses **how to authenticate**. Vault auth mounts, role bindings, and token policies must be configured on the Vault side. Never send a credential from cloud A to cloud B's auth backend or assume roles with the same name in two environments are equivalent.

## 8. SessionManager, Token Lifecycle, and Leases

Distinguishing four concepts is mandatory when designing long-running applications:

| Concept | Purpose | Example |
| --- | --- | --- |
| `ClientAuthentication` | Obtain a Vault token from initial credentials | Token, AppRole, Kubernetes |
| Vault token | Credential for calling Vault APIs; carries policies and TTL | Token returned after login |
| Session/token management | Reuse, validate, or renew tokens where supported | `SessionManager` and Spring Vault lifecycle mechanisms |
| Dynamic secret lease | Access lifecycle of a secret issued by an engine | Dynamic database credentials, certain certificate types |

Spring Vault provides abstractions such as `SessionManager` and token lifecycle implementations. However, **`ClientAuthentication` and the session manager are not the same object**, and using `AbstractVaultConfiguration` does not mean every token is automatically renewed regardless of token type.

Specifically:

1. `TokenAuthentication` takes an **already-issued token**; by itself it cannot log in again to mint a new token if the old one is revoked.
2. For auth methods that mint new tokens, re-login or renewal capability depends on token type, renewability, TTL, the session manager, library version, and configuration.
3. A revoked token stops working; do not retry indefinitely with the same failing credential.
4. Reading **static KV secrets** normally does not create a new lease per read, yet the **token calling Vault still has a TTL** and can be revoked.
5. Transit encryption and PKI have their own APIs and permissions; credentials for those APIs are still governed at the token/authentication layer.

Therefore, never conclude "the service worked at startup" means it will still read secrets hours later. Test what happens when a token reaches TTL, renewal fails, initial credentials change, and Vault is temporarily unavailable.

### Choosing a Token Acquisition Model at Deployment

| Scenario | Approach |
| --- | --- |
| Quick few-minute lab | Demo token read from environment variable |
| Kubernetes service running for days | Kubernetes auth, proper session management, least-privilege role/policy |
| Batch job outside Kubernetes | AppRole or platform identity, TTL scoped to the job |
| AWS/GCP service | Prefer auth bound to existing cloud identity when feasible |
| Dynamic credentials with leases | Also manage secret renew/revoke according to the secrets engine |

Do not print tokens or sensitive metadata to stdout when checking lifetimes; use metrics, error codes, and controlled status information.

## 9. Designing Configuration Across Multiple Environments

There are two common patterns for applying authentication choices without scattering login logic across every service:

**Approach 1: Each environment has an explicitly selected configuration class.** For example, the `local` profile configures `TokenAuthentication`, while `prod-k8s` configures `KubernetesAuthentication`. This keeps each login path's dependencies clear, though you must avoid activating two `AbstractVaultConfiguration` classes simultaneously.

**Approach 2: A single configuration class branching on a property like `app.vault.auth-method`.** The property selects `token`, `approle`, or `kubernetes`, and each branch builds the respective provider. This works well when the set of options is small and the code cleanly handles options, sessions, and login HTTP dependencies.

Whichever pattern you choose, separate configuration cleanly:

~~~yaml
# Example application property convention, not a standard Spring Vault auto-config
app:
  vault:
    auth-method: kubernetes
    auth-role: orders-reader
    auth-mount: kubernetes
~~~

**Never add `role_id`, `secret_id`, JWTs, or real tokens directly into YAML files committed to Git.** These are secrets or environment-dependent identity values that must be supplied through appropriate runtime channels.

In particular, avoid two pitfalls:
- Extending `AbstractVaultConfiguration` to register `VaultTemplate` while simultaneously enabling another configuration that creates the same infrastructure without controlling bean names/qualifiers.
- Building a login provider that depends on an authenticated `VaultTemplate` bean while that `VaultTemplate` itself depends on the login provider.

If you are already using **Spring Cloud Vault Config**, check its auto-configuration and authentication management capabilities before manually adding another `AbstractVaultConfiguration`.

## 10. Troubleshooting: Authentication or Authorization?

The symptoms below can produce the same end result—"secret read failed"—but require different fixes.

| Symptom | Hypothesis to check | Resolution |
| --- | --- | --- |
| Missing `VAULT_TOKEN` when creating local bean | Runtime credential not supplied | Supply the environment variable to the Java process; do not hardcode a default |
| Connection refused, timeout, DNS failure | `VaultEndpoint` or network | Check URL, port, DNS, firewall, and Vault status |
| TLS handshake error | CA/trust store, certificate, hostname | Fix trust/TLS; never disable certificate verification |
| AppRole login fails | Wrong RoleID/SecretID, expired TTL/uses, wrong auth mount | Verify role, SecretID delivery channel, and auth mount config |
| Kubernetes login fails | ServiceAccount/namespace/audience mismatch | Verify JWT, role bindings, and Kubernetes auth config |
| Permission denied / 403 error | Invalid token **or** policy lacks permission | Verify actual identity, token state, policies, and API path |
| KV secret missing / null / 404 | Wrong mount, secret path, or KV version | Verify `secret`, `orders/api`, and `KV_2` |
| Works initially, then denied later | Token TTL expired, revoked, or session refresh failed | Inspect token/session strategy and credential lifecycle |
| App has multiple `VaultTemplate` beans | Overlapping infrastructure configuration | Check Spring Vault/Cloud Vault configurations and injected beans |

A single HTTP status code does not uniquely pinpoint the cause: depending on the endpoint/auth method, token errors and permission errors can surface differently. Combine evidence from policies, auth roles, token state, and Vault audit logs while **never logging credentials or secret contents**.

### Illustrative Scenario

A Kubernetes application logs in successfully and obtains a token, yet `vaultTemplate.opsForKeyValue("secret", KV_2).get("orders/api")` gets a 403.

How to analyze:
1. Confirm the request uses the intended Pod/role identity, not an operator's token.
2. Confirm the policy attached to the Vault token grants `read` on `secret/data/orders/api`.
3. Confirm the mount is actually KV v2 at `secret`; KV v1 uses a different path.
4. After fixing the policy/role, verify the newly issued token receives the expected policy and re-run a controlled read.

Retrying requests repeatedly or changing the application's password will not resolve a missing `read` capability.

## 11. Integration Testing and Observability

A unit test mocking `ClientAuthentication` only checks how the service uses the abstraction. To prove the login mechanism actually works, you need a Vault test instance or integration environment with properly configured auth backends and roles.

| Scenario | What to verify |
| --- | --- |
| Valid demo token + KV v2 `read` policy | `VaultTemplate` reads `apiKey` |
| Invalid or revoked token | Operation is rejected; does not return a fake default secret |
| Valid token, policy lacks `read` | Permission error is recognized, not misclassified as "secret does not exist" |
| Wrong KV v1/KV v2 mount | Does not confuse API paths or response wrapper structure |
| Wrong/expired AppRole SecretID | Login fails cleanly; does not silently fall back to a root token |
| Kubernetes role not bound to ServiceAccount/namespace | Login is safely rejected |
| Token reaches TTL or Vault temporarily unavailable | Renew/re-login/retry behavior matches the designed strategy |
| Switching auth source per environment | Only the expected provider is created and services use the right `VaultTemplate` |

You can use a Vault dev server or Testcontainers to run integration tests for Token/AppRole in an isolated environment; Kubernetes auth requires test infrastructure that simulates or runs a cluster matching JWT verification. Never infer Kubernetes auth works just because a mock provider returns an arbitrary token.

Useful observability signals include login success/failure rates, token refresh or renewal failures, Vault read latency, HTTP status groups, and connectivity health. Avoid putting tokens, SecretIDs, JWTs, Transit keys, PKI private keys, or KV values in logs, spans, or metric labels. Vault audit logs can help investigate identities and policies when operated with proper access controls.

## 12. Practice Questions

1. How does `ClientAuthentication` differ from `VaultEndpoint` and Vault policies?
2. Why does `new TokenAuthentication(token)` not mean the token will automatically log in again upon expiration?
3. In AppRole, how do RoleID and SecretID differ in role? Why should SecretID not be stored in a repository?
4. Can a Pod using a different ServiceAccount from the Vault role binding obtain a token?
5. For a KV v2 secret at `secret/orders/api`, on which path must the `read` policy be granted?
6. Why might a service read a KV secret successfully right after deployment yet fail with an authentication error hours later?
7. When an application reports 403, how should you inspect tokens and policies before suspecting DNS or TLS?

**Expected outcome:** you can provide a valid `ClientAuthentication` via Java configuration, run the `TokenAuthentication` example to read KV v2, explain when to move to AppRole or Kubernetes auth, and clearly distinguish token/session lifecycles from dynamic secret leases. From here, your Java application has the foundation to integrate `VaultTemplate` with least-privilege policies, Transit encryption, PKI, error handling, and integration testing in SPRING_VAULT.
