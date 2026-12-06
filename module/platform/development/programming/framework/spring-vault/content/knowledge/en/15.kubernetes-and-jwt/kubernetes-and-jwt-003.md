# Re-reading the Token When Projected Token Rotation Occurs

In Kubernetes, a ServiceAccount JWT mounted into a Pod via a **projected volume** is typically a **short-lived** credential. The kubelet can replace the JWT while the Java container is still running. If the application reads the JWT only once at startup and keeps that string in memory, the first Vault login may succeed, while a re-login hours later can be rejected because that JWT has expired.

For **SPRING_VAULT**, this is the intersection of workload identity, token lifecycle, and continuous application availability. Spring Vault uses `KubernetesAuthentication` to obtain a **Vault token** from the ServiceAccount JWT; `VaultTemplate` uses the Vault token for policy-permitted operations such as reading KV secrets, calling Transit encryption, or PKI. This lesson focuses on **when and how to re-read the JWT when the kubelet rotates the projected file**, while distinguishing that from Vault token renewal/re-login and secret lease management.

After completing this lesson, you will be able to:

1. Describe the flow from the TokenRequest API and kubelet to the Pod's JWT file and how the file changes.
2. Explain why reopening the file **on every login** is more reliable than caching the string or holding onto an old file descriptor.
3. Configure `KubernetesAuthenticationOptions.jwtSupplier(...)` pointing to the projected token and supporting rotated JWTs.
4. Distinguish between the **Kubernetes JWT**, **Vault token**, and **secret lease** when handling expiration.
5. Test token re-reading behavior, observe rotation without leaking credentials, and diagnose re-login failures.

## 1. Context: The Token Is Replaced While the Pod Keeps Running

Suppose `orders-api` runs with ServiceAccount `apps/orders-api`. The Pod requests a JWT with audience `vault`, placed at `/var/run/secrets/vault/token` with a requested duration of 3,600 seconds. The kubelet sends a **TokenRequest** to the Kubernetes API server, receives the JWT issued for the ServiceAccount, and mounts it into a projected volume for the container to read.

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant API as Kubernetes API / TokenRequest
    participant F as File /var/run/secrets/vault/token
    participant S as Spring Vault JWT Supplier
    participant V as Vault auth/kubernetes/login

    K->>API: Request JWT A (SA, Pod, aud=vault)
    API-->>K: JWT A with TTL
    K->>F: Project JWT A into volume
    S->>F: Open file and read JWT A
    S->>V: Login with JWT A and role
    V-->>S: Vault token V1
    Note over K,API: JWT A approaches TTL
    K->>API: New TokenRequest
    API-->>K: JWT B
    K->>F: Update projected volume to JWT B
    Note over S,V: When Vault session needs new login
    S->>F: Reopen file and read JWT B
    S->>V: Login with JWT B and role
    V-->>S: Vault token V2 if authentication succeeds
```

Kubernetes specifies that the kubelet **proactively begins attempting to rotate a token when it has passed 80% of its TTL or is older than 24 hours**. This is a threshold to start acting, not a down-to-the-second schedule or a guarantee that a new token can always be issued immediately: network conditions, API server health, clock skew, and cluster policies can all affect it. `expirationSeconds` is the **requested TTL**, while the actual lifetime is decided by the API server.

**Illustrative timeline** (assuming the actual TTL is exactly 3,600 seconds and the kubelet and API server are always available):

| Relative time | Kubernetes JWT | Spring Vault |
| --- | --- | --- |
| Minute 0 | Kubelet mounts JWT A. | Supplier reads JWT A for the initial login; Vault returns V1. |
| Around minute 48 onward | Kubelet may request JWT B and update the file. | A Vault login does not necessarily occur the moment the file changes. |
| Minute 50 | File contains JWT B, while old JWT A may not have expired yet. | Requests using Vault token V1 continue normally while V1 is valid. |
| Minute 70 | JWT A has expired; the current file still holds a valid new token (B or a subsequent one). | When a new login is needed, the supplier **reads the current file**; caching JWT A would cause login to fail. |

This is only a conditional example, because the **Vault token** TTL is independent. Token V1 may be renewed without logging in again; or the session may need to re-login either before or after JWT A expires.

## 2. How Does Kubernetes Update a Projected Volume?

Instead of letting the application write to the token file, the kubelet manages a set of files *projected* into the volume. Kubernetes' volume implementation uses an **atomic writer** mechanism: actual data lives in an internal timestamped directory; the file visible to the container is usually a symlink through `..data`.

Illustration of the structure observable inside the container:

```text
/var/run/secrets/vault/
├── token -> ..data/token
├── ..data -> ..2026_11_25_08_00_00.000000000/
└── ..2026_11_25_08_00_00.000000000/
    └── token       # contents of JWT A
```

When JWT B arrives, the kubelet creates a new data directory and then switches the `..data` symlink to the new directory via an atomic replacement operation. The `token` file keeps the **same visible path**, so if the application **opens the file by that path after the update**, it reads the new data.

```mermaid
flowchart TD
    P["Stable path: /vault/token"] --> D["Symlink: token → ..data/token"]
    D --> A["..data → version A directory"]
    A --> F1["JWT A"]
    K["Kubelet gets JWT B"] --> N["Write version B directory"]
    N --> S["Atomic switch ..data → version B"]
    S --> R["Next file open reads JWT B"]
```

Four important rules follow from this mechanism:

1. **Keep the logical path** `/var/run/secrets/vault/token` in application configuration. Do not point directly at internal `..2026_...` directories that may be deleted after rotation.
2. **Read via a fresh file open** every time a JWT is needed for login. Do not keep an `InputStream` or file descriptor pointing to the old inode forever.
3. **Do not use `subPath`** to mount a single token file on its own. A container using a projected volume via `subPath` will **not receive updates** from the volume source.
4. When multiple files in the same projected volume can change, do not assume two separate reads belong to the same version. For a single JWT, one complete read of the file suffices; for multiple synchronized files, a consistent reading mechanism per application design is required.

**Common misconception:** changing the file on the filesystem **does not trigger an automatic callback** in `KubernetesAuthentication`. The kubelet manages rotation; Spring Vault only needs a source that reads the current JWT at the moment a Vault login occurs.

## 3. Pod Manifest Creating a Token with a Dedicated Audience for Vault

The following example uses an explicitly declared projected volume. The `apps` namespace must already exist. The registry, image, and Vault URL are illustrative values to replace with your real environment.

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
            - name: VAULT_K8S_ROLE
              value: "orders-read"
            - name: VAULT_K8S_JWT_FILE
              value: "/var/run/secrets/vault/token"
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

From the manifest:

| Field | Effect |
| --- | --- |
| `serviceAccountName: orders-api` | The Pod has identity `system:serviceaccount:apps:orders-api`. |
| `automountServiceAccountToken: false` | Disables the default token volume, giving explicit control over the token used for Vault. Explicitly declared projected volumes still work. |
| `serviceAccountToken.audience: vault` | Requests a JWT intended for the recipient named `vault`; must be compatible with the Vault role's `audience`. |
| `expirationSeconds: 3600` | Requested TTL of 1 hour, not an instruction for Java to refresh every hour on the dot. |
| `serviceAccountToken.path: token` | Relative filename within the volume. |
| `volumeMounts.mountPath` | File read by Java is `/var/run/secrets/vault/token`. |

If you use the token auto-mounted by the admission controller at `/var/run/secrets/kubernetes.io/serviceaccount/token`, you can use Spring Vault's default path. However, the default token has an audience aimed at the Kubernetes API and may **not match** a Vault role set with `audience=vault`. Using a dedicated projected volume usually makes intent clearer.

Do not mount the JWT as a static `Secret` or copy it into an environment variable. An already-created environment variable does not update automatically when the kubelet replaces the projected file. Avoid `subPath` because it breaks the assumption that the token can rotate underneath the same path.

## 4. When Should Spring Vault Fetch the JWT Again?

A Kubernetes auth login to Vault looks like this:

```http
POST /v1/auth/kubernetes/login
Content-Type: application/json

{"role":"orders-read","jwt":"<KUBERNETES_SERVICE_ACCOUNT_JWT>"}
```

The payload above shows structure only; **never write real JWTs into code, test snapshots, or logs**. Vault uses Kubernetes `TokenReview` to verify the JWT and match the ServiceAccount name, namespace, and audience against the role. On success, Vault returns a **Vault token** for Spring Vault to use in subsequent requests.

**`KubernetesAuthenticationOptions.jwtSupplier(...)`** accepts a `Supplier<String>`. Whenever `KubernetesAuthentication` needs to log in, it invokes the JWT supplier to obtain the credential. The right configuration is a supplier that **provides the current contents of the file**, rather than returning a string read once when the container started.

Spring Vault provides `KubernetesServiceAccountTokenFile` (a `CredentialSupplier` dedicated to reading a ServiceAccount token). Using this class is convenient because it works with an existing file path and reads it when credentials are needed. The API also offers `cached()` to intentionally cache credentials, but **do not use `cached()` for a JWT rotated by the kubelet**.

### Java Example Using Spring Vault Core

When the application manages Spring Vault beans directly (for example with Spring Vault **4.1.x**), configure:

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
public class VaultKubernetesConfiguration extends AbstractVaultConfiguration {

    @Value("${VAULT_URI}")
    private URI vaultUri;

    @Value("${VAULT_K8S_ROLE:orders-read}")
    private String vaultRole;

    @Value("${VAULT_K8S_JWT_FILE:/var/run/secrets/vault/token}")
    private String jwtPath;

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
                .jwtSupplier(new KubernetesServiceAccountTokenFile(jwtPath))
                .build();

        return new KubernetesAuthentication(options, vaultClient());
    }
}
```

`spring-vault-core` is the required dependency; if the project uses Spring Boot, align the Spring Vault version with a compatible BOM/dependency management. The constructor taking `VaultClient` in the example belongs to Spring Vault 4.1+; older versions may use overloads taking `RestOperations` or `RestClient`. Check the API for your project's version.

**Two distinct moments:**

- **At configuration initialization:** `new KubernetesServiceAccountTokenFile(jwtPath)` needs the file to exist. If the volume is not mounted or the path is wrong, the constructor can throw `IllegalArgumentException`. This catches missing configuration early.
- **When login occurs:** The supplier fetches the credential from the file. Once the kubelet has changed the symlink target, the next read gets the new value. Do not pre-read `String jwt = Files.readString(...)` into a singleton variable and pass `() -> jwt`.

`KubernetesAuthentication` does not necessarily log in on every `VaultTemplate` call. `AbstractVaultConfiguration` creates a session manager for the Vault token; the application should let the session manager handle reuse, renewal, and re-login when needed, rather than trying to log in actively on every KV read. Authenticating to Vault only needs the **current JWT at login time**; the application does not need to continuously watch and update a JWT variable.

### When Using Spring Cloud Vault

With **Spring Cloud Vault**, you can configure the token source via application YAML instead of the `AbstractVaultConfiguration` bean above:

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

The `service-account-token-file` property specifies **where to get the JWT** for Kubernetes auth login; it does not specify a path to save the Vault token. Do not configure two conflicting sets of `ClientAuthentication` / `VaultTemplate` beans simultaneously if auto-configuration already satisfies your requirements.

## 5. Correct and Incorrect File Reading Patterns

The code below illustrates the essence of how a custom supplier can pick up new data. In standard cases, **prefer the built-in class** `KubernetesServiceAccountTokenFile`.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

public final class ReloadingJwtSupplier implements Supplier<String> {
    private final Path path;

    public ReloadingJwtSupplier(String filePath) {
        this.path = Path.of(filePath);
    }

    @Override
    public String get() {
        try {
            // Each get() call opens the file via the current logical path.
            String jwt = Files.readString(path, StandardCharsets.UTF_8).trim();
            if (jwt.isEmpty()) {
                throw new IllegalStateException("ServiceAccount JWT file is empty");
            }
            return jwt;
        } catch (IOException ex) {
            // Do not include tokens or secret values in errors/logs.
            throw new UncheckedIOException("Cannot read projected JWT file", ex);
        }
    }
}
```

You can swap the supplier in the builder with `new ReloadingJwtSupplier(jwtPath)` if the application truly needs special handling. This is an **illustration of re-reading logic**, not a mandate to rewrite Spring Vault's built-in capability. This code does not refresh the JWT itself; the **kubelet** is responsible for obtaining and replacing the token. `trim()` only strips trailing/leading whitespace from the file; it cannot turn an expired JWT into a valid one.

Anti-pattern:

```java
// WRONG: read at startup; subsequent logins still use the stale JWT.
String jwtAtBoot = Files.readString(Path.of(jwtPath));
KubernetesAuthenticationOptions options =
    KubernetesAuthenticationOptions.builder()
        .role("orders-read")
        .jwtSupplier(() -> jwtAtBoot)
        .build();
```

Equally error-prone variants:

- Reading the JWT into a static/final field and returning that field in `Supplier.get()`.
- Calling `CredentialSupplier.cached()` on a file supplier; that API intentionally caches the credential.
- Caching the read value with `@PostConstruct`, a singleton `@Bean`, or an environment variable `JWT_VALUE`.
- Keeping an `InputStream` open across the process lifetime instead of opening the file by path on each new read.
- Switching the mount to `subPath`: even if the supplier re-reads the file, the content mounted via `subPath` can remain the old version.

**Reading the file properly does not guarantee login will succeed:** the new JWT must still have a matching audience, ServiceAccount, and namespace, and Vault's reviewer must be able to call Kubernetes `TokenReview`.

## 6. TTL Clocks: Why Does VaultTemplate Keep Working When the JWT Changes?

Three lifecycles must be placed side by side:

| Credential / resource | Who rotates or renews it? | Impact on Java requests |
| --- | --- | --- |
| **Kubernetes SA JWT** | Kubelet / TokenRequest API updates the projected file. | A fresh JWT is needed **when Vault requires a login**. An old JWT past `exp` or revoked cannot log in again. |
| **Vault client token** | Issued by Vault after login; session manager can renew or request a new token depending on renewability and configuration. | `VaultTemplate` uses the Vault token for KV, Transit, PKI; it can keep using V1 even after the JWT file switches to B. |
| **Secret lease** | Vault secrets engine, optionally managed by a lease manager if the app uses dynamic secrets. | Leases for database credentials/PKI certificates have their own TTL and revoke/renew capability; not identical to the Pod's token. |

```mermaid
flowchart LR
    K["Kubelet: JWT A → JWT B"] --> J["Supplier reads current file"]
    J --> L["Vault Kubernetes login when needed"]
    L --> V["Vault token V2"]
    V --> T["VaultTemplate: KV / Transit / PKI"]
    T --> E["Secret/lease managed by engine"]
```

For example, Vault token V1 has a 15-minute TTL and allows renewal within certain limits. The session manager can renew it **without** sending a new JWT to `auth/kubernetes/login`. Only if V1 cannot be renewed or a new session is required does Spring Vault invoke the authentication mechanism again; at that point, the file supplier must return the current JWT. Conversely, forcing a login every 30 seconds increases load on Vault and the Kubernetes API without fixing how the kubelet supplies JWTs.

In Vault Kubernetes auth, `auth/kubernetes/login` uses `TokenReview` to verify the ServiceAccount JWT. Thus the reviewer credential and the **Vault → Kubernetes API** connection also affect re-login capability. For instance, Vault running inside Kubernetes can use its local reviewer token and re-read it when the kubelet rotates it on compatible Vault versions (Vault 1.9.3 and later per HashiCorp documentation). If an admin writes a fixed short-lived reviewer JWT into config, reviewer expiration can cause **all Pods** to fail new logins even while application JWTs rotate properly.

Pod JWT rotation **does not mean** a previously issued Vault token is immediately revoked. If a Pod is deleted, Kubernetes may reject the Pod-bound JWT during a new authentication attempt, but Vault token TTL/revocation must be managed as an independent layer.

## 7. Two Approaches: On-Demand Reading vs. Watching File Events

**On-demand reading at login time** usually fits Spring Vault best:

- No background thread polling the filesystem.
- No need to know in advance exactly when the kubelet rotates.
- Every login automatically picks up the current credential; Spring Vault's session manager decides when login is needed.
- Reduces stale-cache risk as long as the app avoids `cached()` or singleton JWTs.

In some systems that require handling **file update events** (for example, an application managing authentication itself outside Spring Vault), you can watch changes to the `..data` symlink inside the **volume directory** using `inotify` / `fanotify`. Watching the inode of the token file itself can miss events because the kubelet switches the symlink target. Even with a watcher, you still need logic to re-read via the stable path and handle missed events.

For `KubernetesAuthentication`, **there is no need to build a watcher**, you should not recreate `VaultTemplate` every time the JWT changes, and you do not have to force-login the moment the kubelet writes a new token. If business requirements demand tighter session control, use the supported session manager mechanisms and test the impact of token revocation before adding custom logic.

## 8. Failure States and How the Application Should React

| Symptom | Possible root cause | Verification steps |
| --- | --- | --- |
| Startup reports token file not found | Wrong mountPath/path; volume not declared; Pod lacks expected SA. | Check `volumeMounts`, `projected.sources`, `serviceAccountName`, and file path from inside the container. |
| Starts fine, then Vault login returns 403 later | Supplier cached JWT A; `subPath` prevents token updates; current JWT expired; SA/namespace/audience mismatch. | Check `jwtSupplier` code, volume type, and role; verify JWT is valid **without logging the token**. |
| New logins fail across many Pods simultaneously | Vault-side reviewer JWT expired, Vault lost path/CA to Kubernetes API, auth mount config changed. | Inspect Vault audit/health and reviewer TokenReview RBAC. |
| JWT file is readable but role is rejected immediately | Projected `audience` differs from Vault role `audience`, or bound SA/namespace mismatch. | Compare `serviceAccountName` / namespace with `vault read auth/kubernetes/role/orders-read`. |
| `VaultTemplate` KV read gets 403 after successful login | Vault token lacks policy for the exact secret path (KV v2 requires `kv/data/...`). | Distinguish `auth/kubernetes/login` and `kv/data/...` endpoints in audit logs. |
| JWT changed on disk but no new login occurred | Vault token is still valid or was renewed; this can be normal behavior. | Observe Vault session state; do not infer a rotation bug solely from absent login logs. |
| Occasional I/O errors reading the file | Volume/unmount/permission change, Pod terminating, container lacks read permissions. | Check POSIX permissions, UID/GID/`securityContext`, and Pod lifecycle; apply bounded retries for transient errors. |

When retrying is needed, apply **bounded backoff with jitter** only for recoverable errors; distinguish 403 due to misconfigured role/audience from transient network failures to avoid a continuous loop. If trusted credentials cannot be obtained, never automatically fall back to a privileged token or a static token baked into the image. Depending on business needs, the application can report unhealthy or return a service error rather than serving sensitive data when authentication is unverified.

### Safe Observation Inside the Pod

The example commands below apply to the `apps` namespace and a running `orders-api` Deployment:

```bash
# View which ServiceAccount the Pod is running with
kubectl -n apps get pod -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName

# View projected volume declaration and mount events
kubectl -n apps describe pod <pod-name>

# Check only whether the file exists/is readable, DO NOT print the JWT
kubectl -n apps exec <pod-name> -c app -- \
  sh -c 'test -r /var/run/secrets/vault/token && echo token-file-readable'

# View only symlinks and filenames, DO NOT inspect contents
kubectl -n apps exec <pod-name> -c app -- \
  ls -l /var/run/secrets/vault/
```

A minimal image may not include `sh` or `ls`; in that case check via pre-built health checks/metrics rather than assuming debug utilities exist in production images. Do not run `cat`/`head`/`base64` to dump the entire JWT into terminals, CI logs, tickets, or observability systems.

Useful metrics include login successes/failures, error codes broken down by **login** vs. **Vault API**, latency to Vault, renewal/re-login schedule, file read error counts, and current session age. Never record JWT values, Vault tokens, KV data, or secret lease payloads.

## 9. Properly Testing Token Re-reading

Distinguish two test categories: verifying whether the supplier re-reads a **new file** and testing the real Pod/Vault across an **actual rotation**. Unit tests only validate the file-reading part; they do not prove the kubelet or Vault role is configured properly.

### 9.1. Unit Test: Replacing Content at the Same Path

JUnit 5 example with `@TempDir`. Creating another file and replacing the old one simulates content changing at the logical path; this is not a full replica of Kubernetes' symlink implementation.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

class ReloadedJwtTest {

    @Test
    void readsNewTokenFromSamePath(@TempDir Path dir) throws Exception {
        Path tokenPath = dir.resolve("token");
        Files.writeString(tokenPath, "jwt-A", StandardCharsets.UTF_8);

        KubernetesServiceAccountTokenFile supplier =
            new KubernetesServiceAccountTokenFile(tokenPath.toString());

        assertEquals("jwt-A", supplier.get());

        Path next = dir.resolve("token-next");
        Files.writeString(next, "jwt-B", StandardCharsets.UTF_8);
        Files.move(next, tokenPath, StandardCopyOption.REPLACE_EXISTING);

        assertEquals("jwt-B", supplier.get());
    }
}
```

`jwt-A` and `jwt-B` are **dummy strings**, not valid JWTs; they only verify that the file is reopened on every `get()`. The test can be extended to create symlinks similar to `token → ..data/token` on a symlink-capable filesystem and switch the `..data` target to mimic the kubelet mechanism more closely. Do not put real JWTs in test fixtures or assertion failure messages.

### 9.2. Integration Testing in a Sandbox

Prepare Vault and a test cluster: enable Kubernetes auth, configure a working TokenReview reviewer, create a Vault role `orders-read` binding **ServiceAccount `orders-api`, namespace `apps`, audience `vault`**, and attach a policy allowing reads on a test KV v2 secret. Then:

1. Apply the Deployment from section 3, verify `/var/run/secrets/vault/token` is **readable**, and confirm Spring Vault logs in successfully.
2. Run the Pod long enough for the kubelet to attempt rotation. Observe via file/symlink timestamps or sanitized metrics; do not log JWT values.
3. Use a lifecycle/session flow appropriate for your Spring Vault version so the next login occurs **after** rotation (in a sandbox you can set controlled short TTLs). Confirm the app continues reading KV via a new Vault token when needed.
4. Intentionally replace the supplier with a cached `jwtAtStartup` version in a **separate test run**. After the old JWT expires and Vault needs a new login, confirm the broken version fails to understand the mechanism.
5. Create a Pod with a JWT audience other than `vault`, or change the SA/namespace; confirm `auth/kubernetes/login` rejects it, proving rotation does not bypass role boundaries.
6. Temporarily disrupt the **Vault → Kubernetes API** network path in the sandbox and then restore it; confirm errors are observed, retries are bounded, and the app recovers once infrastructure returns.
7. Verify that a KV operation outside the policy receives 403 even when the JWT is fresh and login succeeded. This proves Vault policy is independent of JWT validity.

**Acceptance criteria:** the projected file remains readable after rotation; the supplier picks up the updated token on a new login; Vault issues sessions per the valid role; the application never logs credentials; wrong audience, wrong role, or missing policy cases are rejected at the appropriate layer.

## 10. Self-Check Questions and Deployment Checklist

1. Why does a `token` file keep the same apparent name while a subsequent `Files.readString(path)` call can return a new value?
2. If an application keeps an `InputStream` open for the Pod's lifetime, what happens when `..data` switches to a new version?
3. Why is `CredentialSupplier.cached()` unsuitable for an auto-rotating projected JWT?
4. The kubelet rotates the JWT at minute 48, yet Vault sees no new login request until minute 90: is this necessarily a bug?
5. What is the difference between an expired Pod JWT, an expired Vault token, and an expired dynamic secret lease?
6. Why does Spring Vault need to read a fresh JWT to **log in to Vault**, yet does not fetch the JWT directly to call `VaultTemplate.opsForVersionedKeyValue("kv")`?

Before promoting a workload to production, ensure: the projected token has the right `audience`; the ServiceAccount and namespace are bound by the Vault role; the volume is mounted as a **directory**, not via `subPath`; the JWT supplier reads the file at login time and does not cache it; Vault's reviewer can call TokenReview with valid credentials; and session management, error retries, health checks, and metrics have clear operational handling. Ensure the JVM trusts Vault's CA and never disable TLS verification.

## 11. References

- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): TokenRequest, projected tokens, the 80% TTL threshold, and application responsibility to re-read credentials.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): `serviceAccountToken` field, projected volume updates, and `subPath` mount limitations.
- [Kubernetes — Pod API / ServiceAccountTokenProjection](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/): `audience`, `expirationSeconds`, and `path`.
- [Kubernetes — AtomicWriter implementation](https://github.com/kubernetes/kubernetes/blob/master/pkg/volume/util/atomic_writer.go): hidden data directories, `..data` symlink, and atomic replacement mechanism.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): Kubernetes authentication and `KubernetesAuthenticationOptions`.
- [Spring Vault — KubernetesServiceAccountTokenFile API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesServiceAccountTokenFile.html) and [CredentialSupplier API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/CredentialSupplier.html): credential reading source and the effect of `cached()`.
- [Spring Cloud Vault — Authentication Methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): Kubernetes auth configuration and ServiceAccount JWT file.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): `TokenReview`, reviewer JWT, short-lived token lifecycle, and conditions for using a local reviewer.
