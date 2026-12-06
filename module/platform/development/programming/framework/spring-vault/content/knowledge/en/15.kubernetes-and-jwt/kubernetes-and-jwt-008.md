# Providing a JWT by Value or by Supplier

A Java application can log in to HashiCorp Vault using a **JSON Web Token (JWT)** issued by Kubernetes, a CI system, or a trusted identity provider. When using **Spring Vault**, the key implementation question is: **is this JWT issued once for a short task, or can it change while the application is running?**

`JwtAuthenticationOptions` supports two ways of providing a JWT:

- `jwt(String)` takes a **static value**, reused across subsequent Vault login attempts.
- `jwtSupplier(Supplier<String>)` takes a **credential-supplying function**; each time Spring Vault needs a JWT to log in, it can retrieve the current value from the chosen source.

Both approaches use `JwtAuthentication` to log in to the **Vault JWT auth method**, receive a **Vault token**, and then use `VaultTemplate` to access KV secrets, Transit encryption, or PKI per Vault policy. The source JWT, Vault token, and secret lease still maintain **independent lifecycles**. This lesson belongs to the **Kubernetes and JWT** chapter in the **SPRING_VAULT** module, focusing on choosing the right JWT source for your workload.

After this lesson, you will be able to explain the difference between the two methods, write Java configurations with a static JWT or a supplier, read projected ServiceAccount JWTs as the kubelet rotates them, test credential-change behavior, and diagnose re-login failures without exposing tokens.

## 1. Two Tokens Appear in a Single Vault Login

The JWT is the **input** to a Vault JWT auth login. `JwtAuthentication` sends the role name and JWT to `POST /v1/auth/jwt/login`; Vault checks the signature, issuer, audience, subject, and any other claim constraints according to the auth mount/role configuration, and can then issue a **Vault token**.

```mermaid
sequenceDiagram
    participant I as Kubernetes / JWT issuer
    participant J as JWT value or Supplier
    participant A as Spring Vault JwtAuthentication
    participant V as Vault JWT auth
    participant S as SessionManager
    participant T as VaultTemplate

    I-->>J: JWT is issued
    S->>A: Needs Vault session
    A->>J: Fetch current JWT
    J-->>A: JWT
    A->>V: POST auth/jwt/login (role, jwt)
    V->>V: Verify signature, issuer, aud, sub, exp, role
    V-->>S: Vault token + TTL + policy
    S-->>T: Vault token used for requests
    T->>V: Read KV / call Transit / PKI
```

| Entity | Who issues or manages it? | Function |
| --- | --- | --- |
| **Source JWT** | Kubernetes TokenRequest, CI, OIDC issuer, or another identity system. | Proves identity to **log in** to Vault. |
| **Vault JWT role** | Configured in Vault by an operator. | Defines which claims are accepted and which policies/TTLs are attached to the Vault token. |
| **Vault token** | Issued by Vault after a successful login. | Authenticates `VaultTemplate` requests sent to Vault. |
| **Secret lease** | Secrets engine when issuing a dynamic secret or lease-bearing resource. | Tracks its own TTL and renew/revoke lifecycle; not identical to the JWT or Vault token. |

Do not put the source JWT into the `X-Vault-Token` header of a KV read request: that header takes the **Vault token** issued after login. Holding a valid JWT also does not automatically grant permission to read all secrets; permissions are determined by Vault policies on the corresponding API paths.

> `JwtAuthentication` and `KubernetesAuthentication` are different. The first uses **Vault JWT auth**, where Vault verifies the JWT itself via issuer/JWKS/public keys; the second uses **Vault Kubernetes auth**, where Vault calls Kubernetes `TokenReview`. The same Kubernetes ServiceAccount JWT can serve as input to both, yet server/role configuration differs.

## 2. Comparing `jwt(String)` and `jwtSupplier(Supplier<String>)`

`JwtAuthenticationOptions` is built via a builder and is immutable after `build()`. The two token-provisioning choices determine the *credential source* used on each login.

| Criterion | `jwt(String)` — static value | `jwtSupplier(Supplier<String>)` — dynamic source |
| --- | --- | --- |
| Java input | A JWT string. | An object implementing `Supplier<String>`. |
| On each Vault login | Reuses the **initial string**. | Calls `Supplier.get()` to obtain a JWT. |
| JWT changes while app runs | Does **not** update inside options. | Can update if the supplier genuinely reads the new source. |
| Best suited for | Short-lived jobs whose token is guaranteed to outlive all needed logins. | Pods, long-running services, OIDC clients, or systems with token rotation. |
| Complexity | Low; must manage TTL to avoid mid-task expiration. | Must design the JWT source, I/O/network error handling, and issuer refresh behavior. |
| Primary risk | Re-login uses an expired or revoked token. | Supplier returns a stale cached token, returns empty, throws an error, or fetches a token mismatched with the role. |
| Impact on `SessionManager` | Session manager still manages the **Vault token**, without changing the static JWT. | Session manager still manages the Vault token; a fresh JWT is fetched only **when login is needed**. |

### Related Builder APIs

```java
import org.springframework.vault.authentication.JwtAuthenticationOptions;

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("inventory-read")
    .jwt("illustrative-jwt-only")
    .build();
```

The snippet above only illustrates syntax; the string `illustrative-jwt-only` is **not a valid JWT**. Never commit real JWTs directly into source code, documentation, test fixtures, or repositories.

Builder methods:

| API | Meaning |
| --- | --- |
| `path("jwt")` | Name of the **Vault JWT auth mount**, corresponding to login at `/v1/auth/jwt/login`. Not a JWT file path. |
| `role("inventory-read")` | Name of an existing JWT role in Vault, where audience, subject/claims, and policies are bound. |
| `jwt(String)` | Defines a JWT reused as a singleton value. |
| `jwtSupplier(Supplier<String>)` | Defines how to fetch the JWT at the moment credentials are needed. |
| `build()` | Creates a `JwtAuthenticationOptions` with `getPath()`, `getRole()`, and `getJwtSupplier()`. |

In Spring Vault, `JwtAuthenticationOptions` has been available since **3.1**; `JwtAuthentication` implements `ClientAuthentication`. Integration examples with `VaultClient` later in this lesson target **Spring Vault 4.1.x**. Projects on 3.x/4.0 must check the constructor overloads matching their version.

## 3. When to Choose `jwt(String)`

This method is useful when a **short-lived** task receives a JWT over a secure channel, has a bounded runtime, and is expected to finish before the JWT expires.

Example of an on-demand batch job:

```java
import java.util.Objects;
import org.springframework.vault.authentication.JwtAuthenticationOptions;

// Value provided securely by the runtime environment, not stored in source code.
String jwtForThisJob = Objects.requireNonNull(
    System.getenv("WORKLOAD_JWT"),
    "Missing WORKLOAD_JWT"
);

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("inventory-batch")
    .jwt(jwtForThisJob)
    .build();
```

Conditions for this approach to work properly:

1. The JWT must be issued by an issuer trusted by Vault; `iss`, `aud`, `sub`, and lifetime must match the JWT role.
2. The environment variable is only an **input source** when building options. Changing the credential in a Secret or upstream system **does not automatically alter** the string already held in memory.
3. If the Vault token after the initial login requires a re-login once the old JWT has expired, that login **still uses the old JWT** and can fail.
4. The task must handle JWT expiration or unexpectedly long job runs: fail explicitly, obtain a new JWT through a trusted workflow, and construct a **new session configuration** appropriately; never attempt to extend lifetime by altering the `exp` claim.

**Avoid using** `jwt(String)` for multi-day Pod services with a one-hour projected ServiceAccount JWT TTL. Holding a string captured at startup has no connection to the kubelet later replacing the token file contents.

### The Mistake of "Wrapping a Supplier Around a Static String"

```java
String jwtAtStartup = loadJwtOnce();

// Even though jwtSupplier(...) is used, the value remains static!
JwtAuthenticationOptions looksDynamic = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("inventory-read")
    .jwtSupplier(() -> jwtAtStartup)
    .build();
```

`loadJwtOnce()` is a hypothetical function. The lambda above always returns the **exact same string**, behaving identically to `jwt(jwtAtStartup)`. Choosing the `jwtSupplier(...)` API is **not enough**; you must ensure the logic inside the supplier actually sees the updated credential.

## 4. When to Choose `jwtSupplier(Supplier<String>)`

Java `Supplier<T>` is a functional interface with a `get()` method. For Spring Vault, `Supplier<String>` provides the **JWT at the moment the authentication mechanism requests it**.

There are three common dynamic source patterns:

| Source | Supplier pattern | Who refreshes the credential? |
| --- | --- | --- |
| Kubernetes token file projected into the Pod by the kubelet | `new KubernetesServiceAccountTokenFile(path)` | **Kubelet**, via TokenRequest API and projected volume. |
| In-memory token updated by a secure process | `currentJwt::get` with `AtomicReference<String>`. | Component receiving tokens from the issuer and updating the reference. |
| OIDC / workload identity client issuing fresh JWTs | `() -> tokenClient.obtainCurrentJwt()`. | Dedicated token-issuing/refreshing client or service; requires rate limits and retries. |

Spring Vault **does not sign new JWTs itself** merely because a `Supplier` is present. Nor does it necessarily call the supplier on every `VaultTemplate` access. Typically the supplier is called **only when logging in to Vault**, while KV/Transit/PKI requests use the **Vault token** via the session manager.

### Supplier Example with `AtomicReference`

The code below shows a fresh JWT source that can be updated in memory by a separate token-receiving component:

```java
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.vault.authentication.JwtAuthenticationOptions;

AtomicReference<String> currentJwt =
    new AtomicReference<>("jwt-version-A");

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("inventory-read")
    .jwtSupplier(currentJwt::get)
    .build();

// In this simulated example, a trusted token-provisioning component received a new JWT.
currentJwt.set("jwt-version-B");
```

`jwt-version-A`/`jwt-version-B` are only **dummy strings for illustration**, unusable for login. `AtomicReference` provides thread-safe reference reads/updates, yet **does not validate tokens, refresh `exp`, or talk to an issuer**. If the updater stops running or stores an expired JWT, the supplier will still return an unusable credential.

In real applications, if a new JWT can only be fetched over HTTP, do not silently call the issuer excessively on every KV read. Keep the refresh lifecycle in a component with timeouts, bounded retries, and token protection; the supplier can then read the latest credential managed by that component.

## 5. Kubernetes Projected JWT: Classic Supplier Example

A Pod running with ServiceAccount `apps/inventory-api` can receive a **projected token** dedicated solely to Vault. The Kubernetes API server issues the JWT and the kubelet refreshes the file when needed. The application only has to **re-read the stable path** at Vault login time.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-api
  namespace: apps
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: apps
spec:
  replicas: 1
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      serviceAccountName: inventory-api
      automountServiceAccountToken: false
      containers:
        - name: inventory-api
          image: registry.example.com/inventory-api:1.0.0
          env:
            - name: VAULT_URI
              value: "https://vault.vault.svc:8200"
            - name: VAULT_JWT_ROLE
              value: "inventory-read"
            - name: VAULT_JWT_FILE
              value: "/var/run/secrets/vault/jwt"
          volumeMounts:
            - name: vault-jwt
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: vault-jwt
          projected:
            sources:
              - serviceAccountToken:
                  path: jwt
                  audience: vault
                  expirationSeconds: 3600
```

This is a sample manifest: the `apps` namespace must exist, the Vault URL must be reachable over HTTPS with a trusted CA, and the image must be replaced with a real build. Key fields:

| Field | Effect |
| --- | --- |
| `serviceAccountName: inventory-api` | Identifies the Pod's Kubernetes identity. The `sub` claim is typically `system:serviceaccount:apps:inventory-api`. |
| `audience: vault` | JWT intended for Vault; must match `bound_audiences` on the Vault JWT role. |
| `expirationSeconds: 3600` | Requests a 1-hour TTL; the API server determines the actual lifetime. |
| `path: jwt` + `mountPath` | Combines into `/var/run/secrets/vault/jwt` inside the container. |
| `automountServiceAccountToken: false` | Omits the default Kubernetes API token; the explicitly declared projected volume still works. |

The kubelet begins **attempting** to rotate a ServiceAccount token once it has passed **80% of its TTL** or is older than **24 hours**, per Kubernetes documentation. Do not assume the file changes at minute 48 sharp; API server availability and actual TTL can influence timing. The kubelet updates the projected volume by swapping data beneath the stable path.

**Two things to avoid:**

1. Do not use `subPath` to mount only the token file: projected volumes mounted via `subPath` do not receive updates automatically; even a supplier reopening the file may still see the old JWT.
2. Do not read the file once at application startup and store the JWT in `@Value`, a static env var, or a `final String`. You need a supplier that reads the current file whenever a new login occurs.

## 6. Spring Vault's Built-in File Supplier

`KubernetesServiceAccountTokenFile` is a Spring Vault `CredentialSupplier` and also a `Supplier<String>`. It reads a ServiceAccount JWT from a file, for example:

```java
import org.springframework.vault.authentication.JwtAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
    .path("jwt")
    .role("inventory-read")
    .jwtSupplier(new KubernetesServiceAccountTokenFile(
        "/var/run/secrets/vault/jwt"))
    .build();
```

This is the **preferred** way for Pods using projected tokens. The class reads the file by path at `get()` time, so subsequent reads pick up content updated by the kubelet. The constructor requires the file to exist at initialization time; if the Pod has not mounted the volume, configuration can fail immediately at startup. Ensure the Java process has filesystem permissions to read the token file.

The `CredentialSupplier` interface also offers `cached()`:

```java
import org.springframework.vault.authentication.CredentialSupplier;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

CredentialSupplier fileSupplier =
    new KubernetesServiceAccountTokenFile("/var/run/secrets/vault/jwt");

// Illustrating an anti-pattern only: cached() retains the initial credential.
CredentialSupplier staleSupplier = fileSupplier.cached();
```

Per the Spring Vault API, `cached()` retrieves the credential eagerly and **reuses** it on subsequent `get()` calls. With a kubelet-rotated projected JWT, this can cause later logins to send an expired JWT. Never call `cached()` on short-lived token sources unless you deliberately manage replacing the entire supplier/session through another mechanism.

### Do You Need to Write a Custom File Supplier?

Usually no. If a project needs size limits, custom exception handling, or specialized file-read metrics, you can implement `Supplier<String>` so that **each get reopens the file**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

public final class ReloadingJwtFileSupplier implements Supplier<String> {
    private final Path tokenPath;

    public ReloadingJwtFileSupplier(String file) {
        tokenPath = Path.of(file);
    }

    @Override
    public String get() {
        try {
            String jwt = Files.readString(tokenPath, StandardCharsets.UTF_8).trim();
            if (jwt.isEmpty()) {
                throw new IllegalStateException("JWT source file is empty");
            }
            return jwt;
        } catch (IOException ex) {
            // Do not log the path along with file contents; do not log the JWT.
            throw new UncheckedIOException("Cannot read JWT source file", ex);
        }
    }
}
```

This code only **reads the credential**; it does not issue new JWTs. `Files.readString` opens the file by path on each `get()` call, avoiding retaining the token in memory longer than needed. For projected volumes, mount the **entire directory** so the logical path resolves to the new data replaced by the kubelet. In restricted environments, file permission or filesystem errors are surfaced explicitly rather than silently falling back to a privileged token.

Never include raw tokens in exception messages, logs, metric labels, or online debugging tools. A supplier may throw when the file is missing, unreadable, empty, or when an external identity system is down; the application must handle errors at the login/session layer with proper timeouts and retries, avoiding a tight loop.

## 7. Wiring the Supplier with `JwtAuthentication` and `VaultTemplate`

Spring Vault **4.1.x** example using `spring-vault-core` and `AbstractVaultConfiguration`. The app runs inside the Pod from section 5:

```xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
```

Dependency versions should be managed by a BOM or dependency management configuration compatible with your project's Spring Framework/Boot version.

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
public class VaultJwtConfiguration extends AbstractVaultConfiguration {

    @Value("${VAULT_URI}")
    private URI vaultUri;

    @Value("${VAULT_JWT_ROLE:inventory-read}")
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

Here there are **two paths** to distinguish:

```text
JwtAuthenticationOptions.path("jwt")
    -> auth mount name in Vault, endpoint POST /v1/auth/jwt/login

KubernetesServiceAccountTokenFile("/var/run/secrets/vault/jwt")
    -> file path on the filesystem inside the Pod, read for the JWT at login
```

If an operator mounts the auth backend at `auth/workload-jwt`, change `path("workload-jwt")` and the corresponding role in Vault; **there is no need** to change the Kubernetes file path. Conversely, if the JWT is mounted to a different file inside the Pod, update `jwtFile`; the role name in Vault does not change automatically.

`JwtAuthentication` has existed since Spring Vault 3.1. The constructor taking `VaultClient` is an API of **Spring Vault 4.1+**; older versions use overloads taking `RestClient` or `RestOperations` per that version. Do not paste this verbatim on 3.x assuming `vaultClient()` exists.

### Business Code with VaultTemplate

`VaultTemplate` implements `VaultOperations`. Once JWT auth succeeds, code reading KV v2 secrets does not need to interact with the JWT itself:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
public class InventorySettings {
    private final VaultOperations vault;

    public InventorySettings(VaultOperations vault) {
        this.vault = vault;
    }

    public String region() {
        Versioned<Map<String, Object>> secret =
            vault.opsForVersionedKeyValue("kv").get("apps/inventory/config");

        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Vault KV config missing");
        }
        Object region = secret.getData().get("region");
        if (!(region instanceof String)) {
            throw new IllegalStateException("Vault KV region is missing");
        }
        return (String) region;
    }
}
```

`AbstractVaultConfiguration`'s session manager supplies the Vault token for `VaultTemplate` requests. Each call to `get("apps/inventory/config")` **does not re-login automatically**; the active token can be reused or renewed. `jwtSupplier.get()` only needs to supply a JWT when the Vault login mechanism is triggered.

## 8. Configuring Vault JWT Auth so the Java Example Works

`jwt(...)` or `jwtSupplier(...)` only chooses **how the client supplies the JWT**. Vault still needs a JWT auth mount, signature verification source, role, and policy. This example targets a **sandbox** that already has Vault and a Kubernetes issuer serving OIDC discovery/JWKS over trusted HTTPS.

### 8.1. Verify the JWT Source and Create the Auth Mount

```bash
# Check existing mounts before enabling a new one.
vault auth list

# Only run this command if the jwt/ mount does not exist yet.
vault auth enable -path=jwt jwt

# The issuer URL below is a placeholder; replace with the real issuer.
vault write auth/jwt/config \
  oidc_discovery_url="https://issuer.k8s.example.internal"
```

Kubernetes lets you inspect issuer discovery info (public metadata) via:

```bash
kubectl get --raw /.well-known/openid-configuration
```

Vault JWT auth can configure signature verification using **OIDC discovery**, a **JWKS URL**, or trusted **public keys**, depending on version. If the issuer/JWKS is unreachable from Vault or the CA is untrusted, login fails even when Java supplies a valid JWT. JWT auth **does not** call Kubernetes `TokenReview` on every login, so it cannot automatically detect that a Pod was deleted before `exp` when relying solely on signature/claim verification. If TokenReview behavior is required, choose Vault Kubernetes auth and `KubernetesAuthentication`.

### 8.2. KV v2 Policy and JWT Role

Assume the `kv` mount is KV v2. Use **dummy** data for practice:

```bash
# Only enable KV v2 when the mount does not exist yet.
vault secrets enable -path=kv kv-v2

vault kv put -mount=kv apps/inventory/config region="demo-region"
```

Save `inventory-read.hcl`:

```hcl
path "kv/data/apps/inventory/config" {
  capabilities = ["read"]
}
```

Load the policy and role:

```bash
vault policy write inventory-read inventory-read.hcl

vault write auth/jwt/role/inventory-read \
  role_type="jwt" \
  user_claim="sub" \
  bound_subject="system:serviceaccount:apps:inventory-api" \
  bound_audiences="vault" \
  token_policies="inventory-read" \
  token_ttl="15m" \
  token_max_ttl="1h"
```

Explanation:

| Role field | Meaning |
| --- | --- |
| `role_type="jwt"` | Uses a JWT sent directly by the client. Does not require redirect/OIDC browser flow. |
| `user_claim="sub"` | Selects the claim identifying the Vault Identity alias. |
| `bound_subject=...` | Restricts access strictly to `apps/inventory-api`. |
| `bound_audiences="vault"` | Accepts only JWTs with a matching `aud`. With Vault 1.17+ and a JWT carrying `aud`, this binding is required for `jwt`-type roles. |
| `token_policies="inventory-read"` | Policy granted to the Vault token after login. |
| `token_ttl`, `token_max_ttl` | Vault token TTL; does **not** alter the Kubernetes JWT's `expirationSeconds`. |

In KV v2, the **policy API path** `kv/data/apps/inventory/config` differs from the relative path `apps/inventory/config` in `VaultOperations.opsForVersionedKeyValue("kv").get(...)`. When login succeeds yet KV reads return 403, inspect the policy/API path rather than editing the JWT supplier.

A ServiceAccount with the same name/namespace in another cluster can still produce the exact same `sub` claim. The role must sit inside the **trust domain** of the right issuer and public signing keys; if an auth mount trusts multiple clusters, design strict issuer/claim bindings and policies.

## 9. Why Is a Dynamic Supplier Not Necessarily Called Continuously?

Suppose the Pod receives JWT A with a ~1-hour TTL, and Vault issues Vault token V1 with a 15-minute TTL and renewal capability:

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant F as /var/run/secrets/vault/jwt
    participant SM as Spring Vault SessionManager
    participant A as JwtAuthentication
    participant V as Vault
    K->>F: Mount JWT A
    SM->>A: Initial login
    A->>F: Supplier reads JWT A
    A->>V: Login, receive Vault token V1
    V-->>SM: Vault token V1
    SM->>V: Renew V1 if allowed
    K->>F: Rotate to JWT B
    Note over SM,V: V1 may still remain valid
    SM->>A: Only when re-login is truly needed
    A->>F: Supplier reads JWT B
    A->>V: Login with JWT B
    V-->>SM: Vault token V2
```

Key takeaways:

- JWT A is not Vault token V1. `jwtSupplier.get()` returns the JWT for login, and is not called to refresh every individual KV read request.
- JWT B appearing in the file **does not** force Vault token V1 to be revoked. V1 has its own TTL and renewal capability.
- When re-login happens, `jwt(String)` still sends A; a file-reloading supplier sends B.
- A dynamic secret or certificate from a secrets engine also carries its own **secret lease**, which cannot be inferred from the JWT or Vault token TTL.

If an application manually calls `JwtAuthentication.login()` on every secret fetch, it puts unnecessary load on Vault. Usually `SessionManager` and Spring Vault's lifecycle/lease mechanisms should manage tokens/leases. Conversely, do not assume the session manager refreshes the **source JWT**: that responsibility remains with the issuer, kubelet, or a dedicated credential manager.

## 10. Directly Testing the Difference Between Value and Supplier

Unit tests can validate credential-provisioning logic **without calling Vault**. The strings `fake-jwt-A` and `fake-jwt-B` in these tests are dummy data, not valid for real logins.

### 10.1. Testing Static vs. Dynamic with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.JwtAuthenticationOptions;

class JwtSourceOptionsTest {

    @Test
    void fixedJwtDoesNotChangeWhenUpstreamValueChanges() {
        AtomicReference<String> upstream = new AtomicReference<>("fake-jwt-A");

        JwtAuthenticationOptions fixed = JwtAuthenticationOptions.builder()
            .path("jwt")
            .role("inventory-read")
            .jwt(upstream.get())
            .build();

        upstream.set("fake-jwt-B");

        assertEquals("fake-jwt-A", fixed.getJwtSupplier().get());
    }

    @Test
    void supplierReadsUpdatedValue() {
        AtomicReference<String> upstream = new AtomicReference<>("fake-jwt-A");

        JwtAuthenticationOptions dynamic = JwtAuthenticationOptions.builder()
            .path("jwt")
            .role("inventory-read")
            .jwtSupplier(upstream::get)
            .build();

        assertEquals("fake-jwt-A", dynamic.getJwtSupplier().get());
        upstream.set("fake-jwt-B");
        assertEquals("fake-jwt-B", dynamic.getJwtSupplier().get());
    }
}
```

The results prove the nature of `JwtAuthenticationOptions`: `jwt(String)` is fixed when options are built, while `jwtSupplier(...)` keeps calling the supplier. This test does **not** prove Vault verifies the JWT successfully, because all JWTs are dummy strings and no network requests occur.

### 10.2. Testing a File-Reloading Supplier

For projected files, you can replace content at a logical path inside a temporary directory and verify the supplier picks up the new value:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

class JwtFileSourceTest {

    @Test
    void readsFileAgainAfterReplacement(@TempDir Path directory) throws Exception {
        Path jwtFile = directory.resolve("jwt");
        Files.writeString(jwtFile, "fake-jwt-A", StandardCharsets.UTF_8);

        KubernetesServiceAccountTokenFile supplier =
            new KubernetesServiceAccountTokenFile(jwtFile.toString());
        assertEquals("fake-jwt-A", supplier.get());

        Path nextFile = directory.resolve("jwt-next");
        Files.writeString(nextFile, "fake-jwt-B", StandardCharsets.UTF_8);
        Files.move(nextFile, jwtFile, StandardCopyOption.REPLACE_EXISTING);

        assertEquals("fake-jwt-B", supplier.get());
    }
}
```

This test simulates content changing at the same path and **does not fully reproduce** how Kubernetes' atomic writer swaps the `..data` symlink. In cluster integration tests, confirm the Pod does not use `subPath` and receives updated files through real kubelet rotation.

## 11. Characteristic Errors and How to Handle Them

| Symptom | Possible cause | Check / resolution |
| --- | --- | --- |
| First login succeeds, fails several hours later | Used `jwt(String)` or a supplier returning a startup-read JWT. | Inspect where options are built; switch to a supplier reading the current token on re-login. |
| Already using a supplier, yet still returns old JWT | Lambda closes over a static variable, called `cached()`, or file mounted via `subPath`. | Verify `get()` logic and volume mount; ensure the file is reopened on each read. |
| App fails to start when creating file supplier | File does not exist, wrong `mountPath`/`path`, insufficient read permissions on token. | Check Pod spec, projected volume, and filesystem permissions; do not print the JWT. |
| `Supplier.get()` throws an I/O error | File temporarily unreadable, Pod/volume modified, wrong permissions. | Inspect error type, apply bounded retries if truly transient; never fall back to a privileged token. |
| Supplier returns JWT B, yet login still returns 403 | Audience, issuer, signature, bound subject/claims mismatch, or JWT B expired. | Check Vault JWT role, trust source/JWKS, and workload identity. |
| JWT auth mount does not exist | `path("jwt")` does not match actual mount; Vault has not enabled JWT auth. | `vault auth list` and `auth/<mount>/role/...`. |
| JWKS/issuer network error | Vault cannot reach signing key endpoint or wrong TLS CA. | Check connectivity **from Vault** to issuer/JWKS; never disable TLS verification. |
| Login succeeds, KV read gets 403 | Vault token lacks `read` policy on KV v2 path. | Verify `kv/data/apps/inventory/config`; distinguish login failure from Vault API failure. |
| After Pod rotation, app reads KV fine without a new login | Old Vault token is still valid/renewed; this can be normal. | Observe Vault session lifecycle instead of treating absent login logs as a JWT bug. |

When many login failures happen together, separate **issuer/JWKS infrastructure**, **role/claims**, **JWT supplier mechanism**, and **Vault token session**. Record error type, HTTP code, auth mount, and request ID where appropriate; never log JWTs, Vault tokens, `X-Vault-Token` headers, KV data, or Transit plaintexts.

### Safe Inspection Inside the Cluster

```bash
# Verify which ServiceAccount the Pod is using.
kubectl -n apps get pod -l app=inventory-api \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName

# Inspect projected volume and Pod events, without printing the JWT.
kubectl -n apps describe pod <pod-name>

# Check only that the file exists and is readable.
kubectl -n apps exec <pod-name> -c inventory-api -- \
  sh -c 'test -r /var/run/secrets/vault/jwt && echo readable'

# Inspect JWT auth role configuration with an authorized Vault account.
vault auth list
vault read auth/jwt/role/inventory-read
vault read auth/jwt/config
vault policy read inventory-read
```

If a minimal application image lacks `sh`, do not assume `exec sh` works; instead use built-in health/metrics checks or debug containers in a sandbox. Never use `cat`, `head`, or JWT decoder websites to print or upload real credentials.

## 12. Integration Testing and Acceptance Criteria

Once the JWT role, issuer/JWKS, and KV policy are in place in a **sandbox**, test:

1. **Static in a short job:** issue a real JWT with a suitable TTL, build options with `jwt(String)`; login succeeds and reads KV properly. Never record the token in fixtures, logs, or shell history.
2. **Supplier from projected file:** run Pod `apps/inventory-api` with JWT `aud=vault`; use `KubernetesServiceAccountTokenFile` to log in to JWT auth and read `apps/inventory/config`.
3. **Token rotation:** let the kubelet replace the JWT inside the Pod; when the Vault token needs a new login, the supplier reads the updated file and login continues to succeed.
4. **Expired static source:** in a separate test, try re-logging in with a snapshot JWT past `exp`; confirm failure specifically at `auth/jwt/login`.
5. **Audience mismatch:** create another Pod with JWT `aud=other-service`; role `bound_audiences=vault` must reject it.
6. **Wrong identity:** use another ServiceAccount or another namespace; `bound_subject` must reject it.
7. **JWKS connectivity loss:** test a controlled outage when Vault needs to fetch signing keys; verify appropriate timeouts/retries/metrics and recovery.
8. **Least-privilege policy:** log in legitimately, then try writing to KV or reading an out-of-policy secret; receive `permission denied` from Vault KV, not a JWT error.
9. **Early-revocation limitation:** understand that JWT auth does not call Kubernetes TokenReview. A token bound to a deleted Pod before `exp` may remain valid to JWT auth, while the Vault token has its own lifecycle.

Acceptance criteria: static source stays unchanged after startup; supplier source receives new credentials; projected file is re-read after rotation; login enforces issuer/audience/subject constraints; Vault requests use a Vault token with minimal policy; logs/metrics contain no credentials.

## 13. Self-Assessment Questions

1. How do `jwt(String)` and `jwtSupplier(Supplier<String>)` differ in when the JWT is retrieved?
2. Why does `jwtSupplier(() -> jwtAtStartup)` fail to solve JWT expiration errors?
3. Why can `KubernetesServiceAccountTokenFile` be used with `JwtAuthentication` even though the class name starts with Kubernetes?
4. Why is `CredentialSupplier.cached()` unsuitable for a rotating projected JWT?
5. What two kinds of paths are `path("jwt")` and `/var/run/secrets/vault/jwt`?
6. When the kubelet replaces the JWT while the current Vault token is still valid, does Spring Vault necessarily log in again right away?
7. The supplier returns a new JWT, yet Vault still rejects login: where are issuer, audience, subject, and policy checked?
8. If a Pod-bound JWT is revoked before `exp`, why can JWT auth and Kubernetes auth behave differently on a new login?
9. What does the `AtomicReference` test prove, and what has it not verified yet?

## 14. Official Documentation

- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `JwtAuthentication`, `JwtAuthenticationOptions`, and configuring tokens/suppliers.
- [Spring Vault — JwtAuthenticationOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.html) and [JwtAuthenticationOptionsBuilder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.JwtAuthenticationOptionsBuilder.html): `jwt(String)` as singleton and `jwtSupplier(Supplier<String>)` for changing credentials.
- [Spring Vault — JwtAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthentication.html): version-specific constructors, `ClientAuthentication` interface, and `login()`.
- [Spring Vault — CredentialSupplier](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/CredentialSupplier.html): `get()` and the warning that `cached()` may reuse expired tokens.
- [Spring Vault — KubernetesServiceAccountTokenFile](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesServiceAccountTokenFile.html): ServiceAccount JWT source from a file.
- [HashiCorp Vault — JWT/OIDC auth method](https://developer.hashicorp.com/vault/docs/auth/jwt) and [JWT auth API](https://developer.hashicorp.com/vault/api-docs/auth/jwt): trust source/JWKS, roles, `bound_audiences`, `bound_subject`, and login.
- [HashiCorp Vault — Kubernetes as OIDC provider](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes): authenticating Kubernetes JWTs with JWT auth, pre-`exp` revocation limitations.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) and [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): token audience, projected files, kubelet rotation, and `subPath` restrictions.
