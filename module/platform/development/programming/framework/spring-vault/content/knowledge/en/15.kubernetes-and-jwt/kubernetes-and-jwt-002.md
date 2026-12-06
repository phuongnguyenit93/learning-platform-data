# Tokens Mounted into Pods and JWT Sources

In systems running on Kubernetes, a Java application can prove its identity to HashiCorp Vault without copying a static Vault token into source code, images, environment variables, or a Kubernetes Secret. The standard approach is to have the **kubelet** mount a short-lived **ServiceAccount JWT** into the Pod's filesystem; **Spring Vault** reads that file to log in via `KubernetesAuthentication`. Vault verifies the identity, issues a **Vault token** according to a role/policy, and `VaultTemplate` uses the issued token to access KV secrets, Transit, PKI, or other authorized APIs.

This lesson belongs to the **Kubernetes and JWT** chapter of the **SPRING_VAULT** module. Its focus is **where the token provided to the Pod comes from, how it is mounted, when it changes, and how Java should read it**. After this lesson, you will be able to:

- Distinguish between a ServiceAccount JWT, Vault's reviewer token, a Vault client token, and a secret lease.
- Explain why `/var/run/secrets/kubernetes.io/serviceaccount/token` exists, who creates it, and who refreshes it.
- Use a projected ServiceAccount token with a dedicated `audience` for Vault and control `automountServiceAccountToken`.
- Configure Spring Vault/Spring Cloud Vault to read the JWT from the right path and re-read it after rotation.
- Diagnose missing tokens, unreadable files, audience mismatches, expiration, or ServiceAccount mismatches.

## 1. Tracing the Origin: Identity, JWT, and Vault Session

Example: Deployment `billing-api` has a Pod in the `apps` namespace running with `serviceAccountName: billing-api`. Typical flow:

```mermaid
sequenceDiagram
    participant API as Kubernetes API
    participant Kubelet as Kubelet on node
    participant File as Pod projected volume
    participant Java as Java App / Spring Vault
    participant Vault as Vault Kubernetes auth
    participant Review as Kubernetes TokenReview API

    Kubelet->>API: TokenRequest for SA apps/billing-api, aud=vault
    API-->>Kubelet: Pod-bound, time-limited JWT
    Kubelet->>File: Mount JWT into jwt file
    Java->>File: Read JWT when login is needed
    Java->>Vault: POST /v1/auth/kubernetes/login (role, jwt)
    Vault->>Review: TokenReview with valid reviewer identity
    Review-->>Vault: Valid JWT / SA / namespace / audience
    Vault-->>Java: Vault token, policy, TTL
    Java->>Vault: Access KV/Transit/PKI via VaultTemplate
    Note over Kubelet,File: Kubelet updates token file before JWT expires
    Note over Java,Vault: Re-login using current JWT when needed
```

Distinguish the following objects:

| Object | Where it is generated / issued | What is it used for? |
| --- | --- | --- |
| **ServiceAccount** | Kubernetes API, represented by a named object in a namespace | Workload identity; the object itself is not a token. |
| **ServiceAccount JWT** | Kubernetes TokenRequest API; fetched by the kubelet for the Pod | Proof of identity sent to Vault auth; contains `iss`, `sub`, `aud`, `exp`, and Kubernetes-related claims. |
| **Reviewer JWT** | Kubernetes, belonging to the identity Vault uses to call `TokenReview` | Allows Vault to verify the application's JWT against the Kubernetes API. Can be the SA token of the Vault Pod itself, distinct from the app Pod's token. |
| **Vault token** | HashiCorp Vault, after successful authentication | Authenticates `VaultTemplate` requests to Vault; permissions are determined by Vault policy, and TTL is independent of the input JWT. |
| **Secret lease** | Vault secrets engine, if applicable | Manages TTL/renew/revoke of a dynamic secret or certificate; not identical to the Vault token. |

> **Do not equate a Kubernetes Secret with a ServiceAccount JWT**: with modern projected tokens, the kubelet requests a token via the TokenRequest API and mounts it into the Pod without creating a Secret to store the JWT. Also, **do not** use the ServiceAccount JWT as the `X-Vault-Token` value; that header takes the **Vault token** obtained after a successful login.

## 2. TokenRequest API and Claims Inside the JWT

With the *bound ServiceAccount token* mechanism, the kubelet requests the Kubernetes API to issue a JWT for the Pod's ServiceAccount via **TokenRequest**. The JWT is typically bound to a specific Pod, has an expiration time, and carries a designated audience. When the Pod or ServiceAccount is deleted, TokenReview can reject that token even if `exp` has not been reached yet.

A **trimmed payload using dummy data** looks like this:

```json
{
  "iss": "https://kubernetes.example.internal",
  "sub": "system:serviceaccount:apps:billing-api",
  "aud": ["vault"],
  "iat": 1764000000,
  "nbf": 1764000000,
  "exp": 1764003600,
  "kubernetes.io": {
    "namespace": "apps",
    "pod": {
      "name": "billing-api-7d6f7c9d8b-abcde",
      "uid": "pod-uid-demo"
    },
    "serviceaccount": {
      "name": "billing-api",
      "uid": "service-account-uid-demo"
    }
  }
}
```

The timestamps are **illustrative values**, not a usable token. Actual claims vary by Kubernetes version and token type. How to read key claims:

| Claim | Interpretation | Why does it matter for Vault? |
| --- | --- | --- |
| `iss` (issuer) | JWT issuer configured by the cluster. | Must match the trusted issuer when using Vault JWT/OIDC auth; Kubernetes auth relies on `TokenReview`. |
| `sub` (subject) | Usually `system:serviceaccount:<namespace>:<name>`. | Helps identify the workload; the Vault Kubernetes role also directly binds SA/namespace. |
| `aud` (audience) | Intended recipient, e.g., `vault`. | A JWT issued for the Kubernetes API does not automatically match a Vault role requiring `audience=vault`. |
| `iat`, `nbf`, `exp` | Issued at, not before, and expiration timestamps. | The JWT is invalid before `nbf` or after `exp`; clock skew can cause failures. |
| `kubernetes.io` | Metadata about namespace, Pod, ServiceAccount, and UID depending on token type. | Kubernetes `TokenReview` uses identity context and Pod/SA bindings during verification. |

A JWT has a three-part structure `header.payload.signature`, but **Base64URL decoding does not mean signature verification**. Do not write code that merely decodes claims and treats the JWT as trusted; the Vault side must verify validity according to the configured auth method. The JWT itself is a sensitive credential because anyone holding it can attempt to log in to a matching role while it remains valid.

## 3. When Is the Default Token File Mounted?

Modern Kubernetes typically adds a **projected volume** automatically to a Pod with a ServiceAccount and mounts it into containers at:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
├── token        # ServiceAccount JWT
├── ca.crt       # CA for trusting the Kubernetes API
└── namespace    # Pod namespace name
```

This directory can be populated from multiple sources within the same projected volume: `serviceAccountToken`, a `configMap` containing the CA, and `downwardAPI` for the namespace. The default token usually targets the **Kubernetes API server**; its actual `aud` and lifetime depend on cluster configuration. It is **not** a Vault credential/access token.

Token mounting is controlled by `automountServiceAccountToken`:

- If unspecified, the admission controller typically auto-mounts a token into the Pod by default.
- You can set `automountServiceAccountToken: false` on the **ServiceAccount** to disable it for Pods using that SA; a Pod can override this via the same property in the Pod's `spec`.
- Setting `automountServiceAccountToken: false` on the **Pod** prevents any token from being auto-mounted at the default path. Thus Spring Vault code using the default path will fail unless another token source is provided.
- When explicitly declaring a **projected serviceAccountToken volume** for Vault, you can keep `automountServiceAccountToken: false` and mount a single token with a dedicated audience. Disabling auto-mount **does not forbid** explicitly specified projections.

Example of declaring a ServiceAccount that does not auto-mount a token unless the Pod requests one:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: billing-api
  namespace: apps
automountServiceAccountToken: false
```

After creating the workload, you can inspect the actual YAML to see which volumes the admission controller added:

```bash
kubectl -n apps get pod <pod-name> -o yaml
kubectl -n apps describe pod <pod-name>
```

These commands should only be used to inspect **metadata**; there is no need to print the JWT to verify mounting.

## 4. Declaring a JWT Source with a Dedicated Audience for Vault

Suppose the application only needs a JWT to log in to Vault Kubernetes auth under the `billing-read` role; it does not need a token for the Kubernetes API. We use a projected token with `audience: vault` located at `/var/run/secrets/vault/jwt`.

Complete manifest for a test environment:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: billing-api
  namespace: apps
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: apps
spec:
  replicas: 1
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      serviceAccountName: billing-api
      automountServiceAccountToken: false
      containers:
        - name: billing-api
          image: registry.example.com/billing-api:1.0.0
          env:
            - name: APP_VAULT_URI
              value: "https://vault.vault.svc:8200"
            - name: APP_VAULT_ROLE
              value: "billing-read"
            - name: APP_VAULT_JWT_FILE
              value: "/var/run/secrets/vault/jwt"
          volumeMounts:
            - name: vault-identity
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: vault-identity
          projected:
            sources:
              - serviceAccountToken:
                  path: jwt
                  audience: vault
                  expirationSeconds: 3600
```

**Prerequisites for the example:** the `apps` namespace already exists; the Vault URL is reachable and its TLS certificate is trusted by the Java application; the image name is a **placeholder** to be replaced with a real image. The Pod uses SA `apps/billing-api`. The `jwt` file has audience `vault`, and the **requested** duration is 3,600 seconds; the API server may adjust the actual lifetime according to cluster configuration.

| Field | Meaning | Common mistake |
| --- | --- | --- |
| `serviceAccountName` | Name of the Pod's SA in the same namespace. | Omitted or misspelled, causing the Pod to use the `default` SA or fail to start. |
| `projected.sources.serviceAccountToken` | Instructs the kubelet to fetch a JWT from the TokenRequest API and place it in the volume. | Confusing it with `secret: secretName` and using a static token. |
| `path: jwt` | **Relative** filename inside the mount. | Configuring Java to look for `/token` while the volume names it `/jwt`. |
| `audience: vault` | Intended JWT recipient. | Vault role requires a different audience and rejects the login. |
| `expirationSeconds: 3600` | Desired lifetime in seconds. | Assuming the token will stay fixed for 1 hour or is issued only once. |
| `volumeMounts.mountPath` | Directory path visible to the container. | Declaring `volumes` but forgetting to mount it into the Java container. |
| `readOnly: true` | Prevents the application from overwriting the mounted file. | Accidentally allowing the application to modify the credential contents. |

In the manifest, the full path = `mountPath` + `path` = `/var/run/secrets/vault/jwt`. If you move `mountPath`, **you must update Spring Vault's JWT source configuration**; the Vault role does not change based on file path.

### Do Not Mount Projected Tokens Using subPath

The kubelet rotates projected tokens by updating the volume data. A container accessing **a file path inside the mounted directory** will see the new version upon re-reading. If you use `subPath` to mount only a single token file into the container, Kubernetes does not automatically propagate projected volume updates to `subPath` mounts. This can cause the application to log in fine initially and fail once the old JWT expires. Mount the **entire directory** as shown in the manifest above.

### Scope of Who Can Read the Token

A projected volume lives inside the Pod and is accessible only to containers that mount that volume. Still, any process with appropriate filesystem permissions inside a mounting container can read the credential; a compromised application can leak the JWT. Limit which containers mount it, run workloads with least OS privileges, and configure file permissions/`fsGroup` to match your actual `securityContext`. Avoid setting overly restrictive modes that prevent the Java process from reading the file when running as non-root.

## 5. Different JWT Sources and How to Choose

| Token source | How it is provided to the app | Rotation / suitability |
| --- | --- | --- |
| **Auto-mounted SA token** | Mounted by Kubernetes at `/var/run/secrets/kubernetes.io/serviceaccount/token`. | Managed by kubelet; convenient when the default audience matches the Vault role. |
| **Explicit projected token** | Declared via `serviceAccountToken` in the Pod with `audience`, `expirationSeconds`, `path`. | Managed by kubelet; usually best when dedicating a specific audience to Vault. |
| **Operator/user-invoked TokenRequest** | `serviceaccounts/token` API; `kubectl create token` is one client. | Short-lived token; suitable for temporary/out-of-Pod testing, requires secure issuance and delivery; no kubelet outside a Pod to auto-rotate it. |
| **Legacy ServiceAccount token Secret** | Long-lived JWT created in a Secret and mounted into the Pod. | Risky because the token is static and does not auto-rotate; avoid for new designs. |
| **Token issued by another identity system** | Workload receives a JWT from OIDC/CI/another workload platform. | Requires verifying issuer, signature, and claims; usually belongs to Vault **JWT/OIDC auth**, not automatically compatible with Vault **Kubernetes auth**. |
| **Vault Agent / injector** | Sidecar or agent can use the Pod's JWT to authenticate and provide secrets/tokens via its own mechanism. | App may not call `KubernetesAuthentication` directly; must understand who manages the JWT/Vault token and which files are shared. |

In Kubernetes 1.24 and later, the system no longer automatically creates a Secret containing a long-lived token for every ServiceAccount as in the legacy mechanism. Manually creating a `kubernetes.io/service-account-token` Secret is still possible, but it goes against the goal of short-lived tokens and exposure minimization. If you need to test TokenRequest in a sandbox:

```bash
kubectl -n apps create token billing-api \
  --audience=vault \
  --duration=10m
```

This command **prints the JWT to the terminal**, so run it only in a controlled environment for testing, and never paste the output into logs, issues, chats, CI output, or commits. A token created with this command carries the requested audience and TTL, but does not automatically become a Pod-bound token like one created by the kubelet for a Pod; binding to an object requires specifying the appropriate TokenRequest options.

## 6. From JWT File to Spring Vault

**`KubernetesAuthentication`** in Spring Vault sends the `role` and JWT content to `auth/kubernetes/login`. It requires a **`Supplier<String>`** to obtain the JWT. By default, `KubernetesAuthenticationOptions` uses the auto-mounted token file at `/var/run/secrets/kubernetes.io/serviceaccount/token` and reads it at login time. If you mounted a custom file as in section 4, specify a new supplier.

Example with **Spring Vault 4.1.x** and `AbstractVaultConfiguration` (using `spring-vault-core`; `APP_VAULT_*` environment variables are declared in the Deployment):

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
public class VaultIdentityConfiguration extends AbstractVaultConfiguration {

    @Value("${APP_VAULT_URI}")
    private URI vaultUri;

    @Value("${APP_VAULT_ROLE}")
    private String role;

    @Value("${APP_VAULT_JWT_FILE}")
    private String jwtFile;

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
            KubernetesAuthenticationOptions.builder()
                .role(role)
                .path("kubernetes")
                .jwtSupplier(new KubernetesServiceAccountTokenFile(jwtFile))
                .build();

        return new KubernetesAuthentication(options, vaultClient());
    }
}
```

`KubernetesServiceAccountTokenFile` is a dedicated supplier provided by Spring Vault. It requires the file to exist at initialization and reads the credential when invoked; do not use `cached()` or cache the JWT once at application startup. `vaultClient()` is the API used for Spring Vault 4.1.x; in older Spring Vault versions, the `KubernetesAuthentication` constructor may accept `RestOperations` per that version's documentation.

Spring Vault receives a **Vault token** from the login call, and `SessionManager` manages session usage for `VaultTemplate`/`VaultOperations`. When the Vault token needs renewal or re-login, the supplier must provide the current JWT. The two tokens do not share a TTL or rotation schedule; kubelet refreshing the JWT **does not automatically revoke an already-issued Vault token**.

### When Using Spring Cloud Vault

If the project uses **Spring Cloud Vault** to auto-configure the client, you can declare the following instead of the Java configuration above:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.vault.svc:8200
      authentication: KUBERNETES
      kubernetes:
        role: billing-read
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/vault/jwt
```

Spring Cloud Vault supports `service-account-token-file` to specify the JWT source, `role` to choose the Vault role, and `kubernetes-path` to select the auth mount. Do not confuse `service-account-token-file` with a path for storing the **Vault token**, and do not register custom auth/config beans simultaneously if auto-configuration already meets your needs. Configure Vault's TLS trust chain in the JVM/client according to your environment; do not disable certificate verification.

### Re-read the File, Do Not Keep a Stale JWT in Memory

A common mistake:

```java
// Avoid: the token is read only once at startup.
String jwtAtStartup = java.nio.file.Files.readString(
    java.nio.file.Path.of("/var/run/secrets/vault/jwt"));
// jwtSupplier(() -> jwtAtStartup) causes subsequent re-logins to use the stale JWT.
```

If you need a custom supplier, design each `get()` call to re-read the file and handle I/O errors; normally `KubernetesServiceAccountTokenFile` is sufficient. Avoid keeping an old file descriptor open continuously if the volume updates by swapping symlinks/internal paths. The supplier reads the file only when Vault needs a login; it is **not** a thread continuously polling the JWT and is not responsible for refreshing the token on behalf of the kubelet.

## 7. Matching Audience/ServiceAccount with Vault Configuration

Once Vault has Kubernetes auth enabled at the `kubernetes` mount, an operator can declare the role matching the designed Pod:

```bash
vault write auth/kubernetes/role/billing-read \
  bound_service_account_names="billing-api" \
  bound_service_account_namespaces="apps" \
  audience="vault" \
  token_policies="billing-read" \
  token_ttl="15m"
```

The command assumes a Vault admin has already created the `billing-read` policy and configured `auth/kubernetes/config` (Kubernetes API URL, CA, and an appropriate reviewer JWT). The `role` sent from the Pod must match `billing-read`; `aud=vault` from the projected JWT must match the role's audience; SA/namespace must also match. The `billing-read` policy might allow reading only a specific KV v2 path, for example:

```hcl
path "kv/data/billing/config" {
  capabilities = ["read"]
}
```

If this policy is loaded into Vault, Java can read KV v2 via `VaultTemplate.opsForVersionedKeyValue("kv").get("billing/config")`. Capabilities such as KV writes, Transit encrypt/decrypt, or issuing PKI certificates require **separate Vault policies** on the corresponding API paths; they are not governed by Kubernetes RBAC.

Vault verifies the JWT using Kubernetes `TokenReview`. The reviewer JWT can come from the token of the **Vault Pod itself** or another credential provider configuration. A normal `billing-api` Pod **does not need** Kubernetes RBAC `system:auth-delegator` permission; that permission is for the reviewer identity calling `TokenReview`. If Vault runs outside the cluster, operators must provide Kubernetes API access, TLS, and a reviewer token suitable for short-lived lifecycles; if Vault runs inside the cluster, using the local ServiceAccount token can support automatic re-reading of the reviewer token on compatible Vault versions.

> **Audience must be designed on both ends**: `audience: vault` in the Pod identifies the intended JWT recipient, while `audience="vault"` in the Vault role restricts which tokens are accepted. The fact that a JWT can be read from a file does not prove that Vault will accept it.

## 8. Token Lifecycle and the "Works Initially, Fails After an Hour" Syndrome

When `expirationSeconds: 3600` is requested, the **kubelet** periodically requests a new token as the old one approaches expiration. According to Kubernetes documentation, the kubelet begins trying to rotate a token once it has been used for over **80% of its TTL** or is older than **24 hours**. This is proactive behavior, not a guarantee that the token will change at minute 48 sharp; control plane connectivity, actual TTL length, and cluster policies can affect it.

```mermaid
flowchart LR
    A["Kubelet TokenRequest: JWT A"] --> B["Mount file /vault/jwt = A"]
    B --> C["Spring Vault logs in with JWT A"]
    C --> D["Vault token V1 used for API"]
    D --> E["Kubelet updates file to JWT B"]
    E --> F["Vault token V1 needs renew or re-login"]
    F --> G["Supplier reads current file: JWT B"]
    G --> H["Vault returns new token V2 if permitted"]
```

Practices to prevent failures:

1. **Do not snapshot credentials into env vars or other files:** a projected token is a kubelet-managed file; copying it at startup turns a rotating credential into a static token.
2. **Do not mount via `subPath`:** the container will not receive updates inside the projected volume.
3. **Do not force TTLs to match:** the TTLs of the SA JWT, Vault token, and secret lease are three distinct configurations and lifecycles.
4. **Do not re-login on every KV read:** Spring Vault has `SessionManager` to reuse a Vault token across multiple requests; re-login only when a new session is needed.
5. **Do not treat rotation as guaranteed Vault token revocation:** TokenReview can reject a revoked JWT during a new login; an already-issued Vault token still follows its own TTL/revocation.
6. **Do not log credentials or expose them in crash dumps:** observe only metadata, connection status, errors, and aggregate TTLs if needed.

If the kubelet cannot refresh in time or the Pod loses connectivity to the Kubernetes API, the JWT may expire; new Vault logins will fail. The application should surface authentication errors clearly and implement bounded retries with backoff and jitter, avoiding an aggressive login loop. For sensitive data, decide explicitly whether the application should refuse to continue serving or use a still-valid cached configuration according to system policy.

## 9. Troubleshooting by JWT Source

| Symptom | Check in order |
| --- | --- |
| `FileNotFoundException`, `IllegalArgumentException` when creating the supplier | Filename, `mountPath`, and `path`; whether Deployment has `volumeMounts` and projected volume; whether the Pod runs with the right SA; whether `automountServiceAccountToken: false` was set without an explicit volume? |
| `AccessDeniedException` or file exists but Java cannot read it | Process UID/GID, projected file mode, `fsGroup`, Pod/container security policy, and actual mount; avoid changing permissions arbitrarily inside the container. |
| JWT is readable but `auth/kubernetes/login` returns 403 | Java `role`, Pod SA/namespace, JWT `aud`, Vault role `audience`, `exp`, Pod status, and TokenReview reviewer. |
| After some time, login starts failing | App caches JWT at startup, volume uses `subPath`, clock skew, kubelet not rotating, or Vault-side reviewer JWT expired. |
| Vault login fails due to TLS/timeout to Kubernetes API | Network path **Vault → Kubernetes API**, CA, and `kubernetes_host` address; not just Java Pod → Vault path. |
| Vault login succeeds but reading `kv` returns 403 | Check **Vault policy** on KV v2 API path `kv/data/...`; Kubernetes SA JWT only governs login capability, not secret permissions. |
| Pod unexpectedly uses `default` SA | Check `spec.serviceAccountName` on the running Pod, Deployment template, and namespace. |

Safe diagnostic actions:

```bash
# View the assigned SA identity without reading the JWT value
kubectl -n apps get pod <pod-name> \
  -o jsonpath='{.spec.serviceAccountName}'

# Inspect Pod volume configuration and events
kubectl -n apps describe pod <pod-name>

# With Vault admin privileges, inspect the role and audience binding
vault read auth/kubernetes/role/billing-read
```

You can verify file **existence** and **read permissions** inside the container without printing its contents, for example with `test -r /var/run/secrets/vault/jwt`. If you need to inspect `iss`, `aud`, or `exp` in a sandbox environment, decode only minimal fields locally, never upload the JWT to web token-inspector tools, and do not assume claims are verified just by decoding them.

## 10. Verification Lab

Prerequisites: a Kubernetes sandbox, Vault `kubernetes` auth method configured by an operator to call `TokenReview`, and an existing `billing-read` policy. Run through these scenarios:

1. **Correct configuration:** apply the manifest from section 4 and configure the Vault role from section 7; verify the Pod has a **readable** token file and Spring Vault logs in successfully.
2. **Wrong audience:** change the projected volume's `audience` to `other-service` while keeping the Vault role's `audience=vault`; wait for the new Pod to run and confirm login is rejected.
3. **Wrong ServiceAccount:** run the test Pod with a different SA; confirm Vault does not issue a token for the `billing-read` role.
4. **Disable token source:** remove the projected volume while keeping `automountServiceAccountToken: false`; confirm the application detects the missing file immediately during auth setup instead of silently falling back to another credential.
5. **Rotation:** let the Pod run across a rotation cycle; confirm the file is re-read when Spring Vault needs a new login without errors caused by a stale cached JWT. You can use sanitized login logs/metrics.
6. **Vault authorization:** with the logged-in Vault token, try a KV path not permitted by the policy; it must be denied even though the SA JWT is valid.

When testing, record **which endpoint fails** to distinguish `auth/kubernetes/login` errors from `kv/data/...` errors. This lab verifies **JWT issuance from Kubernetes**, **JWT consumption in Spring Vault**, and **permission boundaries in Vault**, forming the foundation before moving on to token/lease lifecycles, Transit encryption, PKI, and deeper integration tests.

## 11. Official References

- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): default mount, token projection, audience, lifetime, and kubelet rotation.
- [Kubernetes — Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, bound ServiceAccount tokens, and auto-mount behavior.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): `serviceAccountToken`, `path`, `expirationSeconds`, and `subPath` limitations.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccount token projection and legacy token Secret risks.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html), [`KubernetesAuthenticationOptions`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthenticationOptions.html), and [`KubernetesServiceAccountTokenFile`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesServiceAccountTokenFile.html): configuring the JWT source in Java.
- [Spring Cloud Vault — Authentication Methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): `kubernetes.service-account-token-file` property.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes) and [Kubernetes auth API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes): TokenReview, reviewer credentials, roles, audience, and login.
