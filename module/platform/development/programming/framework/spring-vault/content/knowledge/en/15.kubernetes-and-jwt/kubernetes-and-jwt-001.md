# KubernetesAuthentication and the Role of ServiceAccount

When a Java application runs in Kubernetes, copying a static Vault token into environment variables, a Secret, or an image makes credentials hard to rotate and easy to leak. Spring Vault supports **`KubernetesAuthentication`**: the application uses the Pod's **ServiceAccount** identity to log in to HashiCorp Vault, receives a **Vault token** with explicit policies and TTL, and then uses **`VaultTemplate`** to read secrets or call other secrets engines. This is an authentication approach based on *workload identity*: permissions are bound to the workload verified by Kubernetes.

This lesson belongs to the **Kubernetes and JWT** chapter of the **SPRING_VAULT** module. After completing it, you will be able to:

1. Distinguish between ServiceAccount, Kubernetes ServiceAccount JWT, Vault role, Vault policy, and Vault token.
2. Explain the login flow of `KubernetesAuthentication` and the `TokenReview` mechanism.
3. Configure Kubernetes, Vault, and Spring Vault so a Java Pod reads a specific KV v2 secret.
4. Handle token rotation, Vault session expiration, authentication errors, and test permission boundaries.
5. Recognize when to use Vault **JWT auth** instead of **Kubernetes auth**.

## 1. What Identity Does a ServiceAccount Authenticate?

A **ServiceAccount (SA)** is an identity for processes running in Kubernetes; for example, the `orders-api` Pod in the `apps` namespace runs with `serviceAccountName: orders-api`. Kubernetes can issue a **JWT** to the Pod representing that identity. Common important claims include:

| Claim / information | Role |
| --- | --- |
| `sub` | Identity in the form `system:serviceaccount:apps:orders-api`. |
| `iss` | The cluster's token issuer. |
| `aud` | Intended audience; must match the audience accepted by the Vault role. |
| `exp`, `iat` | JWT expiration and issuance timestamps. |
| Kubernetes info about Pod / SA | Used in identity verification and token lifecycle binding depending on token type. |

Kubernetes RBAC determines what an SA can do with the **Kubernetes API**. A **Vault policy**, on the other hand, determines what a token issued by Vault can do with the **Vault API**. These two permission sets are independent: granting permission to read KV in Vault does **not** require the SA to have permission to read Kubernetes Secrets; an SA with `get secrets` in Kubernetes does **not** automatically get to read Vault KV either.

Kubernetes typically mounts a token automatically at `/var/run/secrets/kubernetes.io/serviceaccount/token`. In modern Kubernetes versions, the token for a Pod is usually a *projected, time-bound token*: the kubelet proactively refreshes it, and the token is tied to the Pod/ServiceAccount lifecycle. You can explicitly declare a `serviceAccountToken` projected volume to specify `audience`, `expirationSeconds`, and the path; the application needs to read the **new value from the file** when re-authenticating. Avoid granting permissions to workloads using the namespace's `default` ServiceAccount purely for configuration convenience.

## 2. Flow from Pod to VaultTemplate

`KubernetesAuthentication` is a Spring Vault `ClientAuthentication` implementation. It reads the JWT from a file (or from a `Supplier<String>`), sends `role` and `jwt` to `POST /v1/auth/kubernetes/login`, and receives a Vault token if Vault verifies it successfully.

```mermaid
sequenceDiagram
    participant Pod as Java Pod / ServiceAccount
    participant Spring as Spring Vault
    participant Vault as HashiCorp Vault
    participant API as Kubernetes API
    Pod->>Spring: Mount JWT from projected volume
    Spring->>Vault: POST auth/kubernetes/login (role, jwt)
    Vault->>API: TokenReview verifies JWT
    API-->>Vault: Valid? SA / namespace / audience
    Vault->>Vault: Check role constraints, grant policy
    Vault-->>Spring: Vault token + TTL + policy
    Spring->>Vault: GET kv/data/apps/orders (Vault token)
    Vault-->>Spring: Secret if policy allows
    Spring-->>Pod: Data via VaultTemplate
```

There are **two types of tokens** along the path:

- **Kubernetes SA JWT** is the credential for logging in; it is sent in the `auth/kubernetes/login` payload and is not the token used to read KV, Transit, or PKI.
- **Vault token** is the login result; Spring Vault uses this token in subsequent requests. Its permissions and lifetime are determined by the Vault role, policy, and TTL configuration.

Vault uses the Kubernetes **`TokenReview` API** to verify that the token is accepted and still valid, then matches the role against the SA name, namespace, and audience. Kubernetes auth requires Vault to be able to reach the Kubernetes API, verify TLS, and have a **reviewer** identity with permission to call `TokenReview`. The reviewer is typically the ServiceAccount of the Pod running Vault itself, separate from the application's `orders-api` ServiceAccount.

> **Important boundary:** The `role=orders-read` sent by the client is only a *request to log in to a configured role*. The client cannot arbitrarily choose any policy. Vault only issues a token if the JWT satisfies the role constraints; policies reside on the Vault side.

## 3. Setting Up an Authorized KV v2 Example

**Scenario:** the `orders-api` application in the `apps` namespace needs to read configuration from `kv/apps/orders` (KV v2). Only the `apps/orders-api` SA is allowed to log in to the `orders-read` role, and the returned token only has `read` permission on `kv/data/apps/orders`. Assume Vault is already running over HTTPS, reachable from the `apps` namespace, and you have administrative permissions to configure auth methods, secrets engines, and policies. The `vault` commands below run in an authenticated Vault administrative environment; the `kv` and `kubernetes` mount paths are examples only.

### 3.1. Enable the Auth Method and Prepare TokenReview

```bash
vault auth enable -path=kubernetes kubernetes
```

If Vault runs **inside Kubernetes**, a practical configuration is to have the Vault Pod use its local ServiceAccount token to call `TokenReview`. For example, if Vault runs with the `vault-auth` SA in the `vault` namespace:

```bash
kubectl create clusterrolebinding vault-token-review \
  --clusterrole=system:auth-delegator \
  --serviceaccount=vault:vault-auth

vault write auth/kubernetes/config \
  kubernetes_host="https://kubernetes.default.svc:443"
```

In this configuration, Vault must actually run with the `vault/vault-auth` SA and be able to read the default token and CA inside the Pod. When `token_reviewer_jwt` is not specified, Vault running inside a Pod can use the local token and re-read it after the kubelet rotates it (on supported Vault versions). If Vault resides **outside the cluster**, you must configure `kubernetes_host`, `kubernetes_ca_cert`, and an appropriate way to provide the reviewer JWT; do not copy a short-lived JWT and expect it to work forever. Do not grant `system:auth-delegator` to every application ServiceAccount. Configuring the reviewer belongs to the Vault authentication component.

To avoid duplicate configurations or failed commands when re-running, you can inspect `vault auth list`, `vault secrets list`, and `kubectl get clusterrolebinding vault-token-review` before practicing. In an environment where mounts or bindings already exist, use the existing configuration after verifying the paths and permissions.

### 3.2. Create a Secret and a Read-Only Policy

```bash
vault secrets enable -path=kv kv-v2
vault kv put -mount=kv apps/orders \
  username="orders-demo" password="sample-only-change-me"
```

Save the file `orders-read.hcl`:

```hcl
path "kv/data/apps/orders" {
  capabilities = ["read"]
}
```

Load the policy and create the Vault role:

```bash
vault policy write orders-read orders-read.hcl

vault write auth/kubernetes/role/orders-read \
  bound_service_account_names="orders-api" \
  bound_service_account_namespaces="apps" \
  audience="vault" \
  token_policies="orders-read" \
  token_ttl="15m" \
  token_max_ttl="1h"
```

Parameter explanation:

| Component | Meaning |
| --- | --- |
| `bound_service_account_names` | Only allows the ServiceAccount named `orders-api`. |
| `bound_service_account_namespaces` | Only allows the `apps` namespace; an SA with the same name in another namespace is rejected. |
| `audience=vault` | Requires the JWT to have an audience matching the role. |
| `token_policies=orders-read` | Policy attached to the Vault token issued after login. |
| `token_ttl`, `token_max_ttl` | Initial TTL and maximum TTL of the Vault token, also subject to mount/system settings. |

With **KV v2**, the API path for reading data is `kv/data/apps/orders`, which differs from `kv/apps/orders` shown by the `vault kv get` CLI. Therefore, the policy requires `kv/data/...`. If you need to list keys or manipulate metadata, you must grant separate permissions for `kv/metadata/...`; this read-only example does not need them. In real environments, do not put real passwords in commands that may be saved in shell history; use your organization's secure secret ingestion process.

### 3.3. Attach the Vault ServiceAccount JWT to the Pod

First create the `apps` namespace if it does not exist, then apply the example manifest:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: apps
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: apps
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: orders-api
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: VAULT_URI
              value: https://vault.vault.svc:8200
            - name: VAULT_ROLE
              value: orders-read
          volumeMounts:
            - name: vault-identity
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: vault-identity
          projected:
            sources:
              - serviceAccountToken:
                  path: token
                  audience: vault
                  expirationSeconds: 3600
```

`registry.example.com/orders-api:1.0.0` is an **illustrative** image name and should be replaced with your real application image; the `apps` namespace and Vault HTTPS address must also exist in your cluster. `automountServiceAccountToken: false` disables automatic mounting of the token meant for the Kubernetes API, while the explicitly declared projected volume still provides the JWT at `/var/run/secrets/vault/token`. The token here has `aud=vault`, matching the created role. The kubelet refreshes the file contents; the application should not log the token, copy it to another file, or read it once and cache it permanently.

Note: a projected volume should be mounted as the entire directory; mounting the token using `subPath` may prevent receiving updates when the kubelet rotates it. In addition, the container user must have permission to read the token file under the Pod's security policy.

## 4. Connecting from Java with KubernetesAuthentication

The following example uses **Spring Vault 4.1.x**, showing the relationship between `KubernetesAuthenticationOptions`, `KubernetesAuthentication`, `AbstractVaultConfiguration`, and `VaultTemplate`. Spring Vault provides `VaultTemplate` along with `LifecycleAwareSessionManager` out of the box when extending `AbstractVaultConfiguration`.

Minimal Maven dependency (version is managed by the project's BOM/dependency management; if not using a BOM, declare the appropriate Spring Vault version):

```xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
```

```java
import java.net.URI;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.KubernetesAuthentication;
import org.springframework.vault.authentication.KubernetesAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultKubernetesConfig extends AbstractVaultConfiguration {

    @Value("${VAULT_URI}")
    private URI vaultUri;

    @Value("${VAULT_ROLE:orders-read}")
    private String vaultRole;

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
            KubernetesAuthenticationOptions.builder()
                .role(vaultRole)
                .path("kubernetes")
                .jwtSupplier(new KubernetesServiceAccountTokenFile(
                    "/var/run/secrets/vault/token"))
                .build();

        return new KubernetesAuthentication(options, vaultClient());
    }
}
```

In **Spring Vault 3.x**, the common constructor was `new KubernetesAuthentication(options, restOperations())`; starting from 4.1, the overload taking `VaultClient` as shown in the example is preferred, and the `RestOperations` constructor has been marked deprecated. `path("kubernetes")` specifies the **auth mount** name, not a filesystem path; if Vault mounts it at `auth/k8s-prod`, use `path("k8s-prod")`. If you use Kubernetes' default JWT path, you can omit `jwtSupplier(...)`: by default, the builder reads the token from `/var/run/secrets/kubernetes.io/serviceaccount/token` **on every login**. The example above specifies a custom supplier because the projected volume is at a different location.

Reading a KV v2 value using `VaultOperations` (the interface implemented by `VaultTemplate`):

```java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
public class OrderCredentials {
    private final VaultOperations vault;

    public OrderCredentials(VaultOperations vault) {
        this.vault = vault;
    }

    public String username() {
        Versioned<Map<String, Object>> secret = vault
            .opsForVersionedKeyValue("kv")
            .get("apps/orders");

        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Missing Vault secret: apps/orders");
        }

        Object value = secret.getData().get("username");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Missing username in Vault secret");
        }
        return (String) value;
    }
}
```

`opsForVersionedKeyValue("kv")` understands the KV v2 format and constructs the corresponding endpoint automatically; `get("apps/orders")` uses a **path relative to the mount**. Do not hard-code `/v1/kv/data` into the `get` argument. When calling `username()`, Spring Vault obtains the Vault token through the session manager and sends the authenticated request; business code does not need to manually add the `X-Vault-Token` header.

With **Spring Cloud Vault** (an additional configuration library outside Spring Vault core), you can choose declarative configuration instead of writing `AbstractVaultConfiguration` yourself:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.vault.svc:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-read
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/vault/token
```

These two approaches are configuration options depending on the project stack. Do not register multiple conflicting `VaultTemplate`/`SessionManager` beans if Spring Cloud Vault already auto-configures them. In production deployments, use a trusted TLS CA to verify Vault's certificate; do not disable certificate verification just to make a sample run.

## 5. Short-Lived Tokens and Session Lifecycle

Three separate clocks must be distinguished:

| Subject | Who issues / refreshes it? | What happens upon expiration |
| --- | --- | --- |
| **Kubernetes SA JWT** | Kubernetes TokenRequest/kubelet; kubelet refreshes the projected file. | The old JWT can no longer be used for a **new login** once expired or revoked. |
| **Vault token** | Issued by Vault after `auth/kubernetes/login`; managed by `SessionManager`. | Spring Vault can renew the token if permitted or re-login using a valid JWT. |
| **Secret lease** (if using dynamic secrets/PKI) | Secrets engine and a separate lease manager. | The secret has its own TTL and renew/revoke capability; not identical to the Vault token's TTL. |

The default `LifecycleAwareSessionManager` in `AbstractVaultConfiguration` reuses tokens across requests, schedules renewal for eligible tokens, and supports re-login when needed. Therefore, do not call `clientAuthentication().login()` directly for **every** secret read, do not cache the Vault token outside the session manager, and do not assume that rotating the SA JWT immediately revokes an active Vault token. JWT revocation affects the next Kubernetes login; an already-issued Vault token has its own lifecycle.

When a new SA token appears in the file after kubelet rotation, `KubernetesServiceAccountTokenFile` can supply the updated content for the next login. Avoid using `jwtSupplier(() -> tokenDaDocLucKhoiDong)` because such a supplier always returns the stale token. If the application loses connectivity to Vault, the retry mechanism should use **exponential backoff and jitter** with bounded attempts, avoiding a login request storm when Vault or the Kubernetes API is failing; do not log JWTs or Vault tokens in exceptions.

## 6. Distinguishing Kubernetes Auth and JWT Auth in Vault

Both approaches can use a Kubernetes ServiceAccount JWT, but their verification mechanisms differ:

| Criterion | Vault Kubernetes auth | Vault JWT auth |
| --- | --- | --- |
| Spring Vault client | `KubernetesAuthentication` | `JwtAuthentication` |
| Default login endpoint | `auth/kubernetes/login` | `auth/jwt/login` |
| Token verification | Vault calls Kubernetes `TokenReview` and checks the role. | Vault verifies the JWT signature/claims using public keys, JWKS, or OIDC discovery. |
| Login-time dependency | Requires network connectivity, TLS, and reviewer permissions to the Kubernetes API. | Requires a configured trusted key source; does not call `TokenReview` at login time. |
| SA token revocation before `exp` | `TokenReview` can reject a revoked token. | A previously valid JWT may continue to be accepted until it expires according to its claim. |
| Identity bindings | Vault role binds SA name, namespace, audience. | Vault JWT role binds issuer, audience, claims, and corresponding policies. |

Do not confuse `KubernetesAuthentication` (which uses a JWT as proof) with `JwtAuthentication` (which uses a different **JWT auth method** in Vault). If infrastructure constraints prevent Vault from accessing the Kubernetes API, JWT auth is an option to consider; in return, you must configure JWKS/OIDC, `bound_audiences`, and strict claims, and accept the early-revocation limitations of JWTs. Do not switch auth methods simply by changing the Java class name while ignoring server configuration.

## 7. Diagnosing Failures Along Each Link

| Symptom | Common cause | How to verify / resolve |
| --- | --- | --- |
| `IllegalArgumentException` when creating the supplier or token file does not exist | Wrong path, missing projected volume, automount disabled without manual mount. | Inspect `volumeMounts`, `volumes`, `serviceAccountName`, and check that the **file exists and is readable** inside the Pod; do not print token contents. |
| Vault returns `403 permission denied` at `auth/kubernetes/login` | Wrong Vault role, SA/namespace/audience mismatch; expired JWT or reviewer lacks TokenReview permissions. | Compare with `vault read auth/kubernetes/role/orders-read`; inspect sanitized Vault audit logs; check reviewer RBAC and TokenReview. |
| Vault reports an error calling Kubernetes API, TLS/x509, or `TokenReview` | Wrong `kubernetes_host`, untrusted CA, NetworkPolicy blocking traffic, or expired reviewer JWT. | Check network path from **Vault** to the Kubernetes API and `auth/kubernetes/config`; refresh the reviewer properly. |
| Login succeeds but reading `kv` returns 403 | Vault token lacks the `read` capability on the exact API path. | Check the `kv/data/apps/orders` policy, actual token capabilities, and KV v1/v2 mount. |
| Login works sometimes, then fails after a while | Supplier caches an old JWT or a static reviewer JWT expired. | Use a supplier that reads the file at login time, check projected token rotation, and review reviewer configuration. |
| Login succeeds but secret returns `null` | Wrong path or mount; secret has no available version yet. | Compare `vault kv get -mount=kv apps/orders` and `get("apps/orders")`. |

One notable case: a wrong **audience** is often mistaken for a wrong Vault policy. KV policies are only evaluated *after login succeeds*; if login itself fails, check the JWT, `role`, and `TokenReview` first.

For production, monitor login successes/failures, session renewal frequency, Vault latency and error codes, Kubernetes API reachability, and `permission denied` events. Log role names, mounts, error types, and correlation IDs where appropriate; do not log SA JWTs, `X-Vault-Token`, secret values, or sensitive payload fields. Use Vault audit devices with appropriate protection mechanisms.

## 8. Integration Testing and Hands-On Lab

For testing, there is no need to hard-code an admin token in Java tests. Spin up a test Vault/Kubernetes environment or use a sandbox cluster with restricted permissions; verification steps should be executed in order:

1. **Happy path:** Pod `apps/orders-api` has a projected JWT with `aud=vault`; the app logs in to `orders-read` and reads `username` at `kv/apps/orders` via `VaultTemplate`.
2. **Wrong ServiceAccount:** create a test Pod with a different SA requesting the `orders-read` role; login must be denied.
3. **Wrong namespace:** an SA with the same name `orders-api` in another namespace must not be able to log in to a role bound only to `apps`.
4. **Wrong audience:** use a JWT whose `aud` is not `vault`; no token may be issued from the `orders-read` role.
5. **Least privilege:** after login, try reading another secret or writing to `kv/apps/orders`; must receive `permission denied`.
6. **Rotation and expiry:** run the Pod through at least one JWT rotation and let the Vault token reach the point of renewal/re-login; secret reads must continue to succeed under normal operation.
7. **Dependency failure:** temporarily block the Vault → Kubernetes API connection in the sandbox; observe new login failures, bounded retries, and recovery once connectivity is restored.

Do not run `kubectl create token` and paste the result into issues, log analysis tools, or assignment submissions. If you need to simulate a manual login, use a short-lived JWT in a sandbox environment, keep it private within the shell session, and clear temporary variables immediately after use. When asserting a 403 error, check **which exact endpoint** failed to determine whether it is an auth error or a policy error.

### Self-Check Questions

- Why does granting Kubernetes RBAC `get secrets` to a ServiceAccount not automatically grant Vault KV permissions?
- Why can a JWT that is still valid according to `exp` still fail in `TokenReview` after its Pod is deleted?
- Why is a KV v2 policy written as `kv/data/apps/orders` while Java code calls `get("apps/orders")`?
- Why does a Pod's JWT change after one hour without an already-issued Vault token necessarily being revoked at that exact moment?
- What changes if you use `JwtAuthentication` and Vault JWT auth instead of `KubernetesAuthentication`?

## 9. Official Reference Documentation

- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): Kubernetes and JWT authentication sections.
- [Spring Vault — KubernetesAuthenticationOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthenticationOptions.html) and [KubernetesServiceAccountTokenFile](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesServiceAccountTokenFile.html): builder, supplier, and token path.
- [Spring Vault — VaultTemplate and session management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `VaultTemplate`, `SessionManager`, token renewal.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes) and [role configuration API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes): `TokenReview`, reviewer JWT, audience, bound ServiceAccount.
- [HashiCorp Vault — Kubernetes OIDC/JWT auth](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes): token revocation limitations when verifying JWTs solely by signature.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) and [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): projected token, audience, TTL, rotation, and mount.
