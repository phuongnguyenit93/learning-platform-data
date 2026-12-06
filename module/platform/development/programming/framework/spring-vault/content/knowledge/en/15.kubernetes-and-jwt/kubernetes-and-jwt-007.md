# JwtAuthentication and JwtAuthenticationOptions

When a Java application needs to log in to HashiCorp Vault using a **JSON Web Token (JWT)**, Spring Vault provides `JwtAuthentication` to execute the login request and `JwtAuthenticationOptions` to configure the **auth mount**, **role**, and **JWT provider**. These two classes handle the client communication with the **Vault JWT auth method**; verifying the signature, issuer, audience, and access rights remains Vault's responsibility.

In the **SPRING_VAULT** module, JWT authentication is an option for *workload identity* authentication. An application can obtain a short-lived JWT from a Kubernetes ServiceAccount, a CI system, or a trusted identity provider, receive a **Vault token**, and then use `VaultTemplate` to access KV secrets, Transit encryption, PKI, or other engines per **Vault policy**. This lesson belongs to the **Kubernetes and JWT** chapter and focuses on using these two Java APIs properly, especially when the Pod's JWT is rotated by the kubelet.

**After this lesson, you will be able to:**

1. Distinguish `JwtAuthentication`, `JwtAuthenticationOptions`, `ClientAuthentication`, `Vault token`, and `JWT`.
2. Configure `path(...)`, `role(...)`, `jwt(...)`, and `jwtSupplier(...)` for their proper purposes.
3. Log in to Vault using a ServiceAccount JWT mounted in Kubernetes without holding an expired token in memory.
4. Align Spring Vault configuration with the auth mount, JWT role, issuer, audience, and policy in Vault.
5. Use `VaultOperations`/`VaultTemplate` after login, understanding session manager and lease manager boundaries.
6. Test dynamic JWT sources, handle 400/403 errors, verification key issues, and deploy safely.

## 1. Where Does JwtAuthentication Fit in Spring Vault Architecture?

Spring Vault defines the `ClientAuthentication` interface for mechanisms that obtain a Vault login token. `JwtAuthentication` implements this interface and uses an existing JWT to send a request to the **JWT auth method**, defaulting to `POST /v1/auth/jwt/login`.

```mermaid
sequenceDiagram
    participant K as Kubernetes / trusted JWT source
    participant J as JWT Supplier in app
    participant S as Spring Vault JwtAuthentication
    participant V as Vault JWT auth
    participant ID as Issuer / OIDC Discovery / JWKS
    participant T as VaultTemplate

    K-->>J: JWT with signature, aud, iss, sub, exp
    S->>J: Supplier.get() when login is needed
    J-->>S: Current JWT
    S->>V: POST /auth/jwt/login (role, jwt)
    opt Vault needs to load or refresh keys
        V->>ID: Fetch OIDC metadata / JWKS
        ID-->>V: Public signing keys
    end
    V->>V: Verify signature, issuer, audience, claims, and role
    V-->>S: Vault token or login error
    S-->>T: SessionManager uses Vault token
    T->>V: Read KV / call Transit / PKI per policy
```

Classes and objects that must not be conflated:

| Component | Function | Not |
| --- | --- | --- |
| `JwtAuthenticationOptions` | Configuration values: auth mount name, role name, `Supplier<String>` providing the JWT. | Where signing keys or policies are configured on Vault. |
| `JwtAuthentication` | Calls login with `role` and `jwt`, receives `VaultToken` / `LoginToken` from Vault. | A client-side JWT signature verifier. |
| `ClientAuthentication` | Login contract for Spring Vault. | A session token or secrets engine. |
| Input JWT | Credential signed by a trusted issuer, used to **request Vault login**. | The Vault token used for subsequent API requests. |
| Vault JWT role | Checks `aud`, `sub`, other claims, and determines the Vault token's policies/TTL. | A Kubernetes ServiceAccount or a role inside a Spring Bean. |
| `SessionManager` | Reuses, renews, or re-logs in to supply a valid Vault token. | A refresher for Kubernetes JWTs or secret leases. |
| `VaultTemplate` / `VaultOperations` | Performs authenticated Vault operations. | Where a caller decides its own role/policy. |

A JWT can include `iss` (issuer), `aud` (audience), `sub` (subject), `nbf`, `iat`, and `exp`. Spring Vault **forwards the JWT to Vault**; Vault JWT auth verifies the signature using public keys, JWKS, or OIDC discovery and enforces bound constraints. Decoding the JWT payload in Java is not equivalent to verifying its signature.

> **Important boundary:** `JwtAuthentication` logs in to the **Vault JWT auth method**, typically mounted at `auth/jwt`. It **differs** from `KubernetesAuthentication`, which logs in via `auth/kubernetes` and has Vault call Kubernetes `TokenReview`. Both can consume a Kubernetes ServiceAccount JWT, yet they require different server configurations.

## 2. Key APIs of JwtAuthenticationOptions

`JwtAuthenticationOptions` is a configuration object that is **immutable once built**, available since **Spring Vault 3.1**. Create it with its builder:

```java
JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("orders-jwt-read")
    .jwtSupplier(jwtSupplier)
    .build();
```

Methods to know:

| Method | Configures | Notes |
| --- | --- | --- |
| `path(String)` | Name of the **Vault auth mount** hosting the JWT backend, e.g., `jwt` or `jwt-prod`. | Not a JWT file, Kubernetes namespace, or an endpoint prefixed with `/v1/auth/`. Defaults to `jwt`. |
| `role(String)` | Role name at `auth/<mount>/role/<role>`. | The client only **requests** the role; Vault checks claims and decides whether to issue a token. |
| `jwt(String)` | A **static JWT**. | Javadoc notes the JWT is used as a singleton; unsuitable for rotating tokens. |
| `jwtSupplier(Supplier<String>)` | A dynamic source able to return the current JWT when login is needed. | Fits projected ServiceAccount tokens or externally refreshed credentials. |
| `build()` | Creates the `JwtAuthenticationOptions` instance. | Options do not log in by themselves; `JwtAuthentication` uses the options when needed. |

The accessors `getPath()`, `getRole()`, and `getJwtSupplier()` let you inspect **configuration** in tests. `getRole()` may return `null` when unconfigured, used in scenarios where Vault has an appropriate `default_role`; in production apps, declare the role explicitly to avoid unintended server-side default changes.

### Approach 1: Static JWT for a Short-Lived Flow

```java
String externallyIssuedJwt = obtainJwtFromSecureCaller();

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("short-lived-job")
    .jwt(externallyIssuedJwt)
    .build();
```

`obtainJwtFromSecureCaller()` is a **hypothetical function** representing a credential provided in memory by the runtime environment; never put real JWTs in source code. `jwt(String)` fits when a token is issued specifically for a short job with no expectation of re-login after expiration. For long-running services, `jwt(String)` is a static source: the session manager cannot turn that string into a new JWT on its own.

### Approach 2: Dynamic JWT for Long-Running Workloads

```java
import java.util.function.Supplier;
import org.springframework.vault.authentication.JwtAuthenticationOptions;

Supplier<String> jwtSupplier = () -> readCurrentJwtFromSecureSource();

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("orders-jwt-read")
    .jwtSupplier(jwtSupplier)
    .build();
```

`readCurrentJwtFromSecureSource()` is likewise an **illustrative function**: a real system must supply a `Supplier<String>` that reads a trusted credential and handles errors. Using `jwtSupplier(...)` does not mean Spring Vault will issue or rotate the JWT itself. The supplier only **reads the credential when invoked**, while the issuer/kubelet is responsible for issuing new tokens.

Do not set both `jwt(...)` and `jwtSupplier(...)` on the same builder expecting a fallback mechanism. Choose **one explicit JWT source**.

## 3. Kubernetes Case: Reading a Projected ServiceAccount JWT

The `orders-api` application running in the `apps` namespace can use a **projected ServiceAccount token** with audience `vault`. The following manifest is an example adaptable for a sandbox; the `apps` namespace must exist, and image/Vault URL are placeholders:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: apps
automountServiceAccountToken: false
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
        - name: app
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: VAULT_URI
              value: "https://vault.vault.svc:8200"
            - name: VAULT_JWT_ROLE
              value: "orders-jwt-read"
            - name: VAULT_JWT_FILE
              value: "/var/run/secrets/vault/jwt"
          volumeMounts:
            - name: workload-jwt
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: workload-jwt
          projected:
            sources:
              - serviceAccountToken:
                  path: jwt
                  audience: vault
                  expirationSeconds: 3600
```

Explanation of fields relevant to `JwtAuthenticationOptions`:

- `serviceAccountName: orders-api` and namespace `apps` determine `sub`, typically `system:serviceaccount:apps:orders-api`.
- `audience: vault` requests a JWT whose `aud` contains `vault`, matching `bound_audiences` in the Vault JWT role.
- `expirationSeconds: 3600` requests a JWT TTL of about 1 hour; the actual lifetime is decided by the Kubernetes API server.
- `mountPath` combined with `path: jwt` produces `/var/run/secrets/vault/jwt` — this is the **input for the Java supplier**, not the value of `JwtAuthenticationOptions.path(...)`.
- `automountServiceAccountToken: false` disables auto-mounting the token meant for the Kubernetes API; the explicitly declared projected token is still mounted.

**The kubelet refreshes** the token from the TokenRequest API before it expires and updates the projected volume contents. Do not cache the JWT string at startup, do not mount the token file individually with `subPath`, and do not copy the file into an image or static env var. Normally, Spring Vault only needs to **re-read the file on the next Vault login**, rather than listening to every file change event.

### Using Spring Vault's Built-in Supplier

Spring Vault provides `KubernetesServiceAccountTokenFile`, which implements `Supplier<String>` and reads a ServiceAccount JWT from a file:

```java
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;
import org.springframework.vault.authentication.JwtAuthenticationOptions;

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .role("orders-jwt-read")
    .path("jwt")
    .jwtSupplier(new KubernetesServiceAccountTokenFile(
        "/var/run/secrets/vault/jwt"))
    .build();
```

The class name starts with **Kubernetes** because it reads a ServiceAccount token file, yet the supplier can still be used with **Vault JWT auth** via `JwtAuthentication`. Its constructor verifies that the file exists and can throw `IllegalArgumentException` if mounted incorrectly; each `get()` call reads the credential from the file source, fitting tokens replaced underneath the same path.

Do not call `cached()` on the credential source if the JWT is rotated by the kubelet: caching can cause re-login attempts to use an old, expired JWT. For tokens from non-Kubernetes sources, use a matching `Supplier<String>`; avoid spinning up a thread to continuously poll the file just because you use `JwtAuthentication`.

## 4. Configuring Vault JWT Auth Compatible with the Pod

**Spring Vault does not automatically create the JWT auth mount, trust source, role, or policy.** These objects must be configured in Vault by an operator. Example model:

```text
Kubernetes ServiceAccount JWT
   iss=https://issuer.k8s.example.internal
   sub=system:serviceaccount:apps:orders-api
   aud=["vault"]
          |
          v
Vault auth/jwt/config
   oidc_discovery_url=https://issuer.k8s.example.internal
          |
          v
Vault auth/jwt/role/orders-jwt-read
   role_type=jwt
   user_claim=sub
   bound_subject=system:serviceaccount:apps:orders-api
   bound_audiences=vault
   token_policies=orders-read
          |
          v
Vault token -> policy orders-read -> KV v2
```

### 4.1. Prepare the Signature and Issuer Verification Source

In a sandbox without the auth mount yet:

```bash
vault auth enable -path=jwt jwt

vault write auth/jwt/config \
  oidc_discovery_url="https://issuer.k8s.example.internal"
```

`https://issuer.k8s.example.internal` is a **dummy URL** and must be replaced with the real cluster's issuer discovery URL. You can inspect public metadata in Kubernetes:

```bash
kubectl get --raw /.well-known/openid-configuration
```

Vault must be able to reach the issuer/JWKS endpoint over trusted TLS to retrieve verification keys. In environments requiring an internal CA, configure `oidc_discovery_ca_pem` accordingly. Besides `oidc_discovery_url`, JWT auth offers verification via `jwks_url`/`jwks_pairs` or `jwt_validation_pubkeys` depending on Vault version. Those options have different key/issuer management workflows; do not configure multiple incompatible mechanisms simultaneously on the same mount.

JWT auth **does not call Kubernetes `TokenReview` at login**. This reduces direct dependency on the Kubernetes API but carries a consequence: a Pod-bound JWT can continue to be accepted after Pod deletion **until `exp`**, provided signature and claims remain valid. If checking revocation status via TokenReview is required, use Vault **Kubernetes auth** instead of JWT auth.

### 4.2. Write the Vault Policy for KV v2

Assume Vault already has a KV v2 mount named `kv`. In a sandbox without the mount yet and needing test data:

```bash
# Only run enable if vault secrets list does not already have a kv/ mount.
vault secrets enable -path=kv kv-v2

vault kv put -mount=kv apps/orders/config \
  mode="sandbox" \
  region="ap-southeast-1"
```

Create `orders-read.hcl`:

```hcl
path "kv/data/apps/orders/config" {
  capabilities = ["read"]
}
```

Load the policy:

```bash
vault policy write orders-read orders-read.hcl
```

`kv/data/apps/orders/config` is the **KV v2** endpoint in Vault policies. The Java API `opsForVersionedKeyValue("kv").get("apps/orders/config")` uses a path relative to the mount; do not put `kv/data/` in the `get(...)` argument.

### 4.3. Create the JWT Role with Matching Audience and Subject

```bash
vault write auth/jwt/role/orders-jwt-read \
  role_type="jwt" \
  user_claim="sub" \
  bound_subject="system:serviceaccount:apps:orders-api" \
  bound_audiences="vault" \
  token_policies="orders-read" \
  token_ttl="15m" \
  token_max_ttl="1h"

vault read auth/jwt/role/orders-jwt-read
```

| Vault JWT role field | Effect |
| --- | --- |
| `role_type="jwt"` | Selects login via a client-submitted JWT directly; not an OIDC authorization-code redirect. |
| `user_claim="sub"` | Selects the identifying claim for the Vault Identity alias. |
| `bound_subject` | Restricts the subject to the exact ServiceAccount in the `apps` namespace. |
| `bound_audiences="vault"` | Accepts only JWTs whose `aud` matches `vault`. |
| `token_policies="orders-read"` | Attaches the policy to the **post-login Vault token**. |
| `token_ttl`, `token_max_ttl` | Vault token TTLs; independent of the Kubernetes JWT lifetime. |

Starting in **Vault 1.17**, `jwt`-type roles need `bound_audiences` matching **at least one** entry in the `aud` claim if the JWT carries `aud`. For example, a JWT with `aud=["vault"]` will not match `bound_audiences="kubernetes"`. Audience matching is exact string comparison; `vault` differs from `Vault` or `https://vault.example`.

Across multiple clusters with identically named ServiceAccounts and namespaces, the `sub` claim can be **identical**. Thus beyond `bound_subject`, you must control the **issuer, signing keys, and trust domain** of the auth mount. Never rely solely on ServiceAccount name to let different clusters share a policy.

**Note:** if Vault does not yet have the `jwt` mount or `orders-jwt-read` role, calling `JwtAuthentication` from the app will fail. The role name in Java **does not create a role on the server**.

## 5. Complete Java Configuration with Spring Vault Core

In an application using **Spring Vault 4.1.x**, configure `AbstractVaultConfiguration` so Spring manages `VaultTemplate` and the session manager; use environment variables for address, role, and token path. Maven dependency (version must align with your Spring Framework/BOM):

```xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
```

Configuration example:

```java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.JwtAuthentication;
import org.springframework.vault.authentication.JwtAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultJwtConfig extends AbstractVaultConfiguration {

    @Value("${VAULT_URI}")
    private URI vaultUri;

    @Value("${VAULT_JWT_ROLE:orders-jwt-read}")
    private String role;

    @Value("${VAULT_JWT_FILE:/var/run/secrets/vault/jwt}")
    private String jwtFile;

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
            .path("jwt")
            .role(role)
            .jwtSupplier(new KubernetesServiceAccountTokenFile(jwtFile))
            .build();

        return new JwtAuthentication(options, vaultClient());
    }
}
```

Version notes:

- `JwtAuthentication` and `JwtAuthenticationOptions` were introduced in Spring Vault **3.1**.
- The constructor `new JwtAuthentication(options, vaultClient())` taking `VaultClient` was introduced in **Spring Vault 4.1**.
- Spring Vault 4.0 has a constructor taking `RestClient`; the overload taking `RestOperations` existed in earlier versions and is marked **deprecated as of 4.1**. If your project uses 3.x/4.0, choose the constructor supported in the Javadoc for that version.
- `VaultEndpoint.from(vaultUri)` specifies where requests are sent to Vault, not the issuer URL; configure Vault's TLS trust chain in the client/JVM, and never disable TLS verification to work around an issuer error.

Two easily confused `path` concepts:

```text
JwtAuthenticationOptions.path("jwt")
    -> Vault auth mount: POST /v1/auth/jwt/login

KubernetesServiceAccountTokenFile("/var/run/secrets/vault/jwt")
    -> FILE path inside the container to read the JWT
```

If an admin mounts the auth method at `auth/workload-jwt`, change `path("jwt")` to `path("workload-jwt")` and ensure the role is created at `auth/workload-jwt/role/...`. Do not change the file path just because the auth mount changed.

### Using VaultOperations After Login

`VaultTemplate` implements `VaultOperations`. Code reading KV v2 does not need to know whether JWT auth or Kubernetes auth was used:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
public class OrdersSettings {
    private final VaultOperations vault;

    public OrdersSettings(VaultOperations vault) {
        this.vault = vault;
    }

    public String mode() {
        Versioned<Map<String, Object>> secret =
            vault.opsForVersionedKeyValue("kv").get("apps/orders/config");

        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Missing Vault KV configuration");
        }

        Object value = secret.getData().get("mode");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Invalid Vault KV configuration");
        }
        return (String) value;
    }
}
```

`SessionManager` supplies the **Vault token** to `VaultTemplate`. The source JWT is used only to **log in to Vault**, never put directly in the `X-Vault-Token` header. Vault policies determine which API paths are allowed; Transit/PKI require adding corresponding policies—a valid JWT does not automatically grant encrypt/decrypt or certificate issuance permissions.

## 6. Lifecycle of JWT, Vault Token, and Secret Lease

```mermaid
flowchart LR
    A["Kubelet updates JWT A → JWT B"] --> B["jwtSupplier.get() on new login"]
    B --> C["Vault JWT auth verifies claims"]
    C --> D["Vault token V2"]
    D --> E["SessionManager / VaultTemplate"]
    E --> F["KV, Transit, PKI per policy"]
    F --> G["Separate secret lease if engine creates one"]
```

| Subject | Issued by | What happens upon expiration? |
| --- | --- | --- |
| **ServiceAccount JWT** | Kubernetes TokenRequest API; kubelet manages the projected file. | The old token cannot be used for a **new login** once `exp` has passed. |
| **Vault client token** | Vault after `auth/jwt/login`; Spring Vault session manager manages the session. | Can be renewed or re-logged in with a fresh JWT, depending on token/session config. |
| **Secret lease** | Matching secrets engine such as dynamic database/PKI; has its own TTL/revoke. | Secrets/certificates can expire or be revoked; separate lease management is required when using dynamic secrets. |

Spring Vault's `LifecycleAwareSessionManager` can reuse or renew the Vault token and re-login after the token reaches its threshold. It **does not re-issue the ServiceAccount JWT**; the kubelet handles that. When the session manager needs to call `JwtAuthentication.login()` again, the dynamic supplier must fetch a currently valid JWT. Nor should you force a Vault login the instant the JWT file changes; the old Vault token may still be valid.

If the application only uses `jwt(jwtAtStartup)`, a re-login hours later will keep sending the old JWT: even though the kubelet updated the file, the string in options never changed. With `jwtSupplier(new KubernetesServiceAccountTokenFile(...))`, the next login reads the updated file. Login can still fail if issuer, signing key, audience, subject, or Vault role no longer match.

Note that **JWT auth does not call Kubernetes TokenReview**. A previously valid Pod-bound projected JWT may continue to be accepted by JWT auth before `exp` even if the Pod has been deleted. Therefore require short JWT TTLs, least-privilege policies, suitable Vault token TTLs, and a token revocation procedure for incident response; if you must check live Pod/SA state on every login, consider **Kubernetes auth**.

## 7. Testing the Dynamic JWT Source with JUnit 5

You can unit test the **file re-reading** part without a real JWT or Vault server. The goal is purely to prove that `JwtAuthenticationOptions` holds a supplier and that the supplier reads the updated value at the same path.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.vault.authentication.JwtAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

class JwtAuthenticationOptionsTest {

    @Test
    void supplierReadsUpdatedJwtFile(@TempDir Path directory) throws Exception {
        Path jwtPath = directory.resolve("jwt");
        Files.writeString(jwtPath, "jwt-A", StandardCharsets.UTF_8);

        JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
            .path("jwt")
            .role("orders-jwt-read")
            .jwtSupplier(new KubernetesServiceAccountTokenFile(
                jwtPath.toString()))
            .build();

        assertEquals("jwt", options.getPath());
        assertEquals("orders-jwt-read", options.getRole());
        assertEquals("jwt-A", options.getJwtSupplier().get());

        Path replacement = directory.resolve("jwt-new");
        Files.writeString(replacement, "jwt-B", StandardCharsets.UTF_8);
        Files.move(replacement, jwtPath, StandardCopyOption.REPLACE_EXISTING);

        assertEquals("jwt-B", options.getJwtSupplier().get());
    }
}
```

`jwt-A` and `jwt-B` are **dummy strings**, not signed JWTs. The test does not prove Vault login succeeds; it validates that the credential source updates. In real Kubernetes, the kubelet replaces projected volume data via symlink/atomic updates; re-reading via the logical path is what matters. Never put real JWTs in unit tests or include them in assertion failure messages/logs.

### An Anti-Pattern to Avoid

```java
// NOT suitable for long-running Pods: reads the JWT only once at startup.
String startupJwt = Files.readString(Path.of(
    "/var/run/secrets/vault/jwt"), StandardCharsets.UTF_8);

JwtAuthenticationOptions badOptions = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("orders-jwt-read")
    .jwt(startupJwt)
    .build();
```

Once the token on disk changes, `badOptions` still holds `startupJwt`. Do not work around this by creating a new `VaultTemplate` every time the file changes; simply use an appropriate JWT source and a properly configured session manager.

## 8. Integration Testing with Vault and Kubernetes

A meaningful integration test requires a **JWT signed by a real issuer**, a Vault auth mount/role/policy, and a running Java app in a sandbox environment. Follow this sequence:

1. **Verify issuer/key trust:** read the cluster's OIDC discovery endpoint (metadata, not a JWT) and confirm Vault can reach issuer/JWKS over TLS.
2. **Verify exact role:** `auth/jwt/role/orders-jwt-read` has `role_type=jwt`, `user_claim=sub`, `bound_subject=system:serviceaccount:apps:orders-api`, and `bound_audiences=vault`.
3. **Happy path:** Pod `apps/orders-api` receives a JWT with `aud=vault`; Spring Vault logs in successfully; `VaultOperations` reads `mode` at `kv/apps/orders/config`.
4. **Wrong audience:** change a test Pod's projected token to `aud=other-service`; login to the role requiring `vault` must be rejected.
5. **Wrong subject:** Pod in the same namespace with a different ServiceAccount, or same SA name in another namespace; must be rejected by `bound_subject`.
6. **Wrong issuer/signing key:** use a token issued by an untrusted issuer in the sandbox; confirm login fails even if audience/subject match.
7. **JWT expiration and rotation:** let the kubelet replace the projected JWT, and confirm subsequent re-login uses the current token without restarting the Pod.
8. **Policy boundary:** after a successful login, attempt to write to a `read`-only path or read another KV path; Vault API must return `permission denied`.
9. **Revocation behavior:** evaluate a token bound to a deleted Pod before `exp` expires, noting that JWT auth does not perform TokenReview. Do not treat Pod deletion as instant revocation of all already-issued Vault tokens.

There is no need to manually call `auth/jwt/login` with a real JWT in the shell if testing via Spring Vault meets your needs; putting a token on the command line can expose it in process lists, shell history, or CI logs. Record only authentication outcomes, error types, roles, request IDs, and safe response codes.

## 9. Diagnosing JwtAuthentication Failures by Layer

| Symptom | Common cause | Verification steps |
| --- | --- | --- |
| Startup fails with `IllegalArgumentException` from `KubernetesServiceAccountTokenFile` | Token file does not exist, wrong mountPath/path, Pod disabled auto-mount without declaring projection. | Check `serviceAccountName`, `volumes`, `volumeMounts`, and file read permissions; do not print the JWT. |
| Vault returns 404 or unsupported path on login | `path("jwt")` does not match the auth mount enabled on Vault. | With proper permissions, inspect `vault auth list` and the mount name. |
| Login reports signature/JWKS error | JWT signed by a key Vault does not trust, broken JWKS URL, or signing key rotated. | Check `auth/jwt/config`, issuer discovery/JWKS, and TLS/network from Vault. |
| Login reports issuer mismatch | `iss` does not match Vault's trusted issuer or `bound_issuer`/OIDC discovery config. | Compare token source issuer metadata with Vault config; do not confuse JWT issuer with TLS CA. |
| Login reports audience mismatch | JWT `aud` does not match `bound_audiences`; Vault 1.17+ requires binding when token has `aud`. | Inspect projected `audience` and JWT role; align both sides. |
| Login reports subject/bound claim mismatch | Different SA/namespace, missing claim, or misconfigured role binding. | Compare actual ServiceAccount against `bound_subject` or `bound_claims`. |
| Login works initially, fails after an hour | Used `jwt(String)`/cached supplier, token file uses `subPath`, or kubelet failed to update credential. | Switch to file-reading supplier; inspect rotation and network/TTL limits. |
| Login succeeds, `VaultTemplate` gets 403 on KV | Vault token lacks `read` policy on `kv/data/apps/orders/config`. | Check policy and API path; this error happens **after** JwtAuthentication has finished its job. |
| Frequent re-logins or elevated Vault load | Manually calling `clientAuthentication.login()` per secret read instead of using SessionManager. | Let `VaultTemplate`/session manager manage sessions and measure login rate. |

For auth errors, the HTTP status code can be **400, 403, or another code** depending on the failure point and Vault version; examine the endpoint, error message, and audit event rather than inferring solely from status code.

A few inspection commands **that do not print credentials**:

```bash
# Pod metadata; does not print the JWT.
kubectl -n apps get pod -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName

# Check volume/token projection and Pod events.
kubectl -n apps describe pod <pod-name>

# Read Vault configuration using an account with appropriate permissions.
vault auth list
vault read auth/jwt/config
vault read auth/jwt/role/orders-jwt-read
vault policy read orders-read

# Public issuer metadata; does not retrieve the Pod token.
kubectl get --raw /.well-known/openid-configuration
```

**Production observability:** monitor login successes/failures, auth endpoint latency, supplier I/O errors, Vault token renewals/re-logins, reachability to issuer/JWKS, and 403s per Vault API path. Never log JWTs, Vault tokens, KV contents, Transit plaintexts, or sensitive PKI data; never enable verbose token logging in production Vault. Bound retries with backoff/jitter and distinguish permanent config errors from transient network faults.

## 10. Design Decisions to Remember

| Decision | Preferred choice | Reason |
| --- | --- | --- |
| Token source for long-running Pods | `jwtSupplier(new KubernetesServiceAccountTokenFile(...))` | Subsequent logins read the current JWT. |
| Vault auth mount name | `path("jwt")` or actual mount | Controls the login endpoint, independent of file path. |
| Role | `role("orders-jwt-read")` with bound claims | Ties workload identity to specific Vault permissions. |
| Trust source | Verified OIDC discovery/JWKS/public keys | JWT auth verifies signatures and claims itself. |
| Audience | Projected `audience=vault` matching JWT role `bound_audiences=vault` | Prevents tokens issued for other services from being used to log in. |
| Subject and multiple clusters | Bind `sub`, issuer, and signing keys per trust domain | Avoids confusing identically named SAs across two clusters. |
| Vault token/secret leases | Use appropriate session/lease management | TTLs of JWT, Vault token, and leases are not identical. |
| Need TokenReview/early revocation | Consider `KubernetesAuthentication` instead of JWT auth | JWT auth does not verify live Pod/SA state on each login. |

**Self-check questions:**

1. When should you use `jwt(String)`, when should you use `jwtSupplier(Supplier<String>)`, and why?
2. Does `path("jwt")` have anything to do with `/var/run/secrets/vault/jwt`?
3. Why can `JwtAuthentication` accept a Kubernetes token yet must not be confused with `KubernetesAuthentication`?
4. Why does a role need `bound_audiences`, `bound_subject`, and a trust source?
5. When `VaultTemplate` reports 403 reading KV while login succeeds, which layer should you inspect?
6. The kubelet rotated the JWT inside the Pod; why can the application keep using the old Vault token?
7. Why does a unit test with strings `jwt-A` and `jwt-B` not prove that integrated JWT auth works?

## 11. Official Documentation for Version-Specific API Reference

- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `ClientAuthentication`, JWT authentication, token/session management.
- [Spring Vault — JwtAuthenticationOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.html) and [JwtAuthenticationOptionsBuilder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.JwtAuthenticationOptionsBuilder.html): `path`, `role`, `jwt`, `jwtSupplier`, immutable options.
- [Spring Vault — JwtAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthentication.html): `ClientAuthentication`, `login()`, and version-specific constructors.
- [Spring Vault — KubernetesServiceAccountTokenFile](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesServiceAccountTokenFile.html): supplier for ServiceAccount token files.
- [HashiCorp Vault — JWT/OIDC auth method](https://developer.hashicorp.com/vault/docs/auth/jwt): verification key sources, bound claims, and audience requirements.
- [HashiCorp Vault — JWT/OIDC auth API](https://developer.hashicorp.com/vault/api-docs/auth/jwt): `auth/jwt/config`, role, `bound_subject`, `bound_audiences`, and login requests.
- [HashiCorp Vault — Kubernetes as OIDC provider](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes): ServiceAccount JWT, OIDC discovery, and limitations of signature verification without TokenReview.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): projected tokens, audience, rotation, and ServiceAccount JWT lifecycle.
