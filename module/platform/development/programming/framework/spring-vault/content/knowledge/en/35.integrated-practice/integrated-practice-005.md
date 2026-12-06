# Authenticating Kubernetes Workloads via ServiceAccount

In the **Integrated Practice** chapter of the **SPRING_VAULT** module, we build an authentication flow: **Kubernetes workload → HashiCorp Vault → Spring Vault → KV v2**. The goal is for a Java application to read a secret configuration **without hardcoding a Vault token**, without baking an AppRole SecretID into the image, and without granting the Pod Vault admin privileges.

Kubernetes provides a **ServiceAccount (SA)** to identify a workload. Kubelet can mount a time-bounded **ServiceAccount JSON Web Token (JWT)** with a specific audience into the Pod. Vault's **Kubernetes auth method** receives the JWT and role name, verifies the token through the Kubernetes **TokenReview API**, matches the ServiceAccount name, namespace, and audience, and then issues a **Vault token** carrying the ACL policies bound to that role. Spring Vault uses that Vault token when calling `VaultOperations`/`VaultTemplate` to read KV secrets, invoke Transit encryption, or use PKI according to the granted permissions.

This lab uses:

| Component | Example value | Meaning |
| --- | --- | --- |
| Workload Kubernetes namespace | `orders-lab` | Isolates the test workload |
| Application ServiceAccount | `orders-api` | Kubernetes identity of the Pod |
| Vault Kubernetes auth mount | `kubernetes/` | Login endpoint `auth/kubernetes/login` |
| Vault auth role | `orders-api` | Permits only SA `orders-api` in `orders-lab` |
| JWT audience | `vault` | Token issued specifically to authenticate to Vault |
| Vault ACL policy | `orders-kv-ro` | Read-only access to `secret/data/orders/config` |
| KV secrets engine | `secret/`, KV v2 | Stores application configuration |
| Logical KV path | `orders/config` | Path passed to Spring Vault `opsForKeyValue` |
| JWT file in Pod | `/var/run/secrets/vault/token` | Projected SA token re-read on each login |

The secret value in this article is **dummy data only**: `DEMO_ONLY_NOT_A_REAL_SECRET`. Operators must substitute real hosts, namespaces, ServiceAccounts, and TLS policies for production environments. Never apply administrative commands to a shared cluster without an approved workflow.

## 1. Output Goals and Completion Criteria

Completing the lab means proving **accurate login identity**, **accurate permission scope**, and that **the application truly uses the Vault-issued token**, not merely that the Pod started.

1. Pod `orders-api` is assigned `serviceAccountName: orders-api` in namespace `orders-lab`.
2. Kubelet provides a short-lived JWT with `aud=vault` at the file read by the application; the application never logs the JWT.
3. Vault has the `kubernetes/` auth mount configured and can call Kubernetes TokenReview with an appropriate reviewer identity.
4. Vault role `orders-api` accepts only `orders-lab/orders-api` and `audience=vault`.
5. Spring Vault reads the JWT from the file, sends `POST /v1/auth/kubernetes/login`, receives a Vault token, and uses the `orders-kv-ro` policy to read KV v2.
6. Attempts with a JWT from the wrong ServiceAccount, namespace, or audience are rejected; attempts to read other KV paths are blocked.
7. When kubelet rotates the JWT and the application needs to **re-login**, it reads the fresh token from the file instead of pinning the startup JWT.

The two identities have distinct lifecycles: the **ServiceAccount JWT** is merely identity proof issued by Kubernetes; the **Vault token** is a separate credential issued by Vault after authentication. Never equate the two strings or assume that expiring one immediately revokes the other.

## 2. Trust Flow Between Kubernetes, Vault, and Spring Vault

~~~mermaid
sequenceDiagram
    participant K as Kubernetes kubelet
    participant P as Spring Boot Pod orders-api
    participant V as Vault Kubernetes auth
    participant A as Kubernetes API / TokenReview
    participant KV as Vault KV v2
    K->>P: Mount projected JWT (SA=orders-api, ns=orders-lab, aud=vault)
    P->>P: Read JWT from file
    P->>V: POST /auth/kubernetes/login {role, jwt}
    V->>A: TokenReview with reviewer credential
    A-->>V: authenticated + SA identity / audience
    V->>V: Match role binding + mint Vault token/policies
    V-->>P: Vault token (TTL, policies)
    P->>KV: GET /secret/data/orders/config with Vault token
    KV-->>P: data.data.apiKey
~~~

### Who Authenticates Whom?

| Boundary | Proof / permission | What is verified? |
| --- | --- | --- |
| Pod → Kubernetes | ServiceAccount attached to Pod | Kubernetes issues token for the right ServiceAccount |
| Pod → Vault | Pod JWT + Vault role name | Auth method calls TokenReview; role validates SA name/namespace/audience |
| Vault → Kubernetes API | Reviewer JWT with TokenReview permission | Kubernetes confirms the workload JWT is still valid |
| Vault → Pod | Vault token carrying policies/TTL | Pod uses this token for Vault APIs, never substituting the SA JWT |
| Pod → KV | ACL policy on Vault token | `read` strictly on `secret/data/orders/config` |

**Kubernetes RBAC does not grant permission to read Vault secrets.** Kubernetes RBAC governs who can act on the Kubernetes API. Vault ACLs decide whether a token can read KV, call Transit, or use PKI. A ServiceAccount allowed to create Deployments in Kubernetes does **not automatically** hold any rights in Vault.

Conversely, TokenReview permissions **must never** be granted to SA `orders-api` just so the app can log in. That privilege belongs to Vault or a dedicated reviewer identity.

## 3. Environment Prerequisites and Lab Boundaries

The lab assumes:

- A Kubernetes cluster supporting projected ServiceAccount tokens; namespace `vault` runs a Vault server **inside the same cluster**. For the default reviewer setup, examples assume Vault **1.9.3 or newer** so Vault re-reads the local reviewer JWT on rotation.
- Vault is initialized and unsealed, accessible over HTTPS, with a valid operator token to enable auth, configure roles/policies, and write KV. Never put the operator token inside the application Pod.
- The Vault server uses a ServiceAccount named `vault` in namespace `vault`, with **default token/CA mount** and connectivity to the Kubernetes API. This name is illustrative: verify the actual ServiceAccount used by your Vault Deployment/StatefulSet.
- `vault.vault.svc` is the example DNS name for the Vault Service; Vault's TLS certificate must be valid for the hostname the app connects to. Other environments require matching hosts and CA trust.
- You have `kubectl` access to the cluster and the Vault CLI configured with the right `VAULT_ADDR`, namespace, and operator credentials.

Do not re-enable the auth method if `kubernetes/` is already configured in a shared environment. **Run administrative steps in an isolated lab environment** or apply them via reviewed IaC.

### Two Deployment Models to Distinguish

1. **Vault server running inside Kubernetes:** can use the *local reviewer ServiceAccount JWT* and CA certificate from Vault's Pod. This is the model demonstrated in this lab.
2. **Vault server running outside Kubernetes:** has no local Vault Pod token/CA. Operators must configure `kubernetes_host`, `kubernetes_ca_cert`, and a managed/rotated `token_reviewer_jwt` (or a client-JWT reviewer model with different RBAC). Never copy a "`kubernetes_host`-only" snippet and expect TokenReview to work from an external Vault server.

Vault **Kubernetes auth** relies on TokenReview. If you switch to Vault **JWT auth** verifying signatures via OIDC/JWKS, the endpoints, roles, and token revocation model differ; that is a separate architecture, not merely renaming the mount.

## 4. Creating the Workload Namespace and ServiceAccount

Prepare a namespace and SA isolated from the default account:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-lab
automountServiceAccountToken: false
~~~

Explanation: `automountServiceAccountToken: false` here prevents **automatically mounting the default JWT**. In the Deployment step we provide a **dedicated projected token with audience `vault`**. If you choose to use the default token instead of a custom projection, enable automount and set the Vault role `audience` to **match the actual `aud` of that token**; never assume the default audience is always `vault`.

Apply the manifest in the lab:

~~~bash
kubectl apply -f orders-serviceaccount.yaml
kubectl get serviceaccount orders-api -n orders-lab
~~~

This filename is **illustrative** for a manifest saved with your operational tools, not a file automatically created by the lesson. Never run `kubectl get secret` and print a ServiceAccount token to the terminal just to verify the SA exists.

### Projected ServiceAccount Tokens and Lifecycle

Modern Kubernetes supports TokenRequest and projected ServiceAccount tokens. The token is bound to the Pod and ServiceAccount, has `aud` and `exp`, and kubelet rotates the file contents before expiration. When the Pod or ServiceAccount is deleted or the JWT expires, the token can no longer be used for new logins as before.

- **JWT audience** states which service the token was issued for. In this lab, `aud=vault`; do not reuse this token to call the Kubernetes API server.
- **JWT expiration** governs the Kubernetes identity lifetime, not the post-login Vault token TTL.
- **Projected volumes** are not legacy long-lived Kubernetes Secret tokens; avoid creating long-lived static tokens just to simplify the lab.
- If you disable automount and forget to configure the projected volume, Spring Vault will fail trying to read the JWT file.
- Even after a JWT is revoked, an **already issued Vault token** can survive until Vault's TTL or revocation cleans it up; design TTLs and cleanup independently.

## 5. Granting TokenReview Permissions to Vault's Identity

Kubernetes auth must call the `TokenReview API` to validate workload JWTs. If Vault runs in namespace `vault` under ServiceAccount `vault`, bind `system:auth-delegator` to **that identity**, not to `orders-api`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: vault-server-tokenreview-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: system:auth-delegator
subjects:
  - kind: ServiceAccount
    name: vault
    namespace: vault
~~~

If Vault uses a different reviewer ServiceAccount, adjust `subjects` to match the account Vault actually runs under. `ClusterRoleBinding` is cluster-scoped and requires Kubernetes admin privileges to create. Never grant `system:auth-delegator` to every workload or the default ServiceAccount.

~~~bash
kubectl apply -f vault-reviewer-binding.yaml

# Check reviewer permissions only; never print tokens.
kubectl auth can-i create tokenreviews.authentication.k8s.io \
  --as=system:serviceaccount:vault:vault
~~~

`kubectl auth can-i --as` may require operator impersonation permissions; if unavailable, use the RBAC verification method approved by your cluster administrator. A `yes` result verifies RBAC only—**it does not prove** network connectivity, CA trust, or that TokenReview requests actually succeed.

**Important prerequisite:** the Vault server must have a local ServiceAccount token mounted and readable by the Kubernetes auth method. When Vault 1.9.3+ runs inside a Pod in a supported configuration, leaving `token_reviewer_jwt` and `kubernetes_ca_cert` unset lets the auth method use the local token and local CA. If Vault's Pod disables automount or lacks that mount, explicitly configure another reviewer/CA source.

## 6. Enabling and Configuring Vault Kubernetes Auth

This is an **operator** task, not Spring Boot application code. Example commands run in a lab with an authenticated Vault CLI:

~~~bash
# Enable the auth method only if this mount does not already exist.
vault auth enable -path=kubernetes kubernetes

# Vault server runs inside the same cluster with local SA token/CA.
# The Kubernetes API Service address here is a standard example.
vault write auth/kubernetes/config \
  kubernetes_host="https://kubernetes.default.svc:443" \
  disable_iss_validation=true

vault read auth/kubernetes/config
~~~

In modern Vault Kubernetes auth, `disable_iss_validation=true` is typically the new default and recommended: Kubernetes TokenReview itself validates the issuer. Mounts created on older Vault versions may retain legacy defaults, so inspect the settings when upgrading to Kubernetes 1.21+.

`token_reviewer_jwt` and `kubernetes_ca_cert` **are omitted from the command above** because the lab assumes the Vault server already receives its reviewer token and CA via a local Pod volume. If Vault runs outside the cluster or uses an externally managed reviewer, supply the CA and reviewer JWT per official documentation. Avoid embedding a short-lived reviewer token as a static value and forgetting to rotate it.

### Kubernetes Auth Endpoint Contract

| Purpose | HTTP method | Vault API path | Actor |
| --- | --- | --- | --- |
| Enable auth method | `POST` | `/v1/sys/auth/kubernetes` | Vault operator |
| Configure TokenReview | `POST` | `/v1/auth/kubernetes/config` | Vault operator |
| Configure role | `POST` | `/v1/auth/kubernetes/role/orders-api` | Vault operator |
| Application login | `POST` | `/v1/auth/kubernetes/login` | Spring Vault workload |
| Read KV v2 | `GET` | `/v1/secret/data/orders/config` | Vault token with `read` policy |

The login request carries only `role` and `jwt`. **No Vault token is required prior to login**; if you need a Vault token just to call login, your bootstrap model is misdesigned. After login, Vault returns `auth.client_token`, `auth.lease_duration`, `auth.renewable`, and related metadata. Never log raw login responses because they contain credentials.

~~~json
{
  "role": "orders-api",
  "jwt": "<PROJECTED_SERVICE_ACCOUNT_JWT>"
}
~~~

The body above illustrates the contract only. The bracketed value is a placeholder, **not a usable JWT**; Spring Vault reads the token from a file rather than embedding any string in source code.

## 7. Creating a Read-Only KV v2 Policy

Write a dummy entry to verify permissions:

~~~bash
# Create a new KV mount only in the lab; never overwrite an existing engine.
vault secrets enable -path=secret -version=2 kv

vault kv put -mount=secret orders/config \
  apiKey="DEMO_ONLY_NOT_A_REAL_SECRET"
~~~

KV v2 uses HTTP path `secret/data/orders/config` even though the logical path in Vault CLI and high-level Spring Vault APIs is `orders/config`. Vault ACLs must target the **HTTP path**, not just `secret/orders/config`:

~~~hcl
# Policy orders-kv-ro: read-only access to a single KV v2 document.
path "secret/data/orders/config" {
  capabilities = ["read"]
}
~~~

Write the policy from a reviewed HCL file:

~~~bash
vault policy write orders-kv-ro orders-kv-ro.hcl
vault policy read orders-kv-ro
~~~

This policy grants no `list` on `secret/metadata/*`, no write/delete permissions on KV, no Transit key creation, and no PKI administration. If the lab expands to Transit encryption or PKI, create separate policies scoped by endpoint and business need rather than granting broad wildcards over `secret/*` or `auth/*`.

## 8. Binding the ServiceAccount to a Vault Role

The role enforces JWT identity constraints and determines the policies and TTL of the issued **Vault token**:

~~~bash
vault write auth/kubernetes/role/orders-api \
  bound_service_account_names="orders-api" \
  bound_service_account_namespaces="orders-lab" \
  audience="vault" \
  token_policies="orders-kv-ro" \
  token_ttl="30m" \
  token_max_ttl="2h" \
  token_type="service"

vault read auth/kubernetes/role/orders-api
~~~

| Field | Lab value | Meaning |
| --- | --- | --- |
| `bound_service_account_names` | `orders-api` | Strictly the named ServiceAccount |
| `bound_service_account_namespaces` | `orders-lab` | Strictly the named namespace |
| `audience` | `vault` | JWT must carry a matching audience |
| `token_policies` | `orders-kv-ro` | Vault token receives only the allowed policy, plus any applicable default policies |
| `token_ttl` | `30m` | Initial issued TTL, bounded by mount/global limits |
| `token_max_ttl` | `2h` | Role-level TTL ceiling; design renewal/re-login accordingly |
| `token_type` | `service` | Suitable for session managers that renew/revoke tokens |

**Never use** `bound_service_account_names="*"` or `bound_service_account_namespaces="*"` just to "make login work quickly" in production. A wildcard role lets unrelated Pods request tokens carrying another team's policies. Use dedicated namespaces, ServiceAccounts, and roles per trust boundary.

`token_type=batch` may suit certain short-lived workloads, but has different renewal and revocation semantics than service tokens. Do not switch token types in this lab if you intend to test Spring Vault session renewal.

### Role Name Is Not Pod Name

`role=orders-api` is the Vault auth role name. `ServiceAccount=orders-api` is the Kubernetes identity granted a token. They **can share the same name as shown here**, though it is not required; Vault checks `bound_service_account_names` and `bound_service_account_namespaces`. A Pod named `orders-api-6bc...` does not need to match the role or ServiceAccount name.

### Using Namespace Selectors?

Vault offers `bound_service_account_namespace_selector` matching Kubernetes namespace labels. This is a specialized option that can combine via logical **OR** with the explicit namespace list. When learning or starting out, bind explicit namespace names as shown above to prevent unintended access expansion.

## 9. Deploying the Pod with a Dedicated Projected JWT Audience

The minimal Deployment below runs the packaged Java demo application image. **The image address is a placeholder**; replace it with your built application image. The manifest illustrates identity and volume setup only, omitting Service, resources, probes, NetworkPolicy, JVM truststore, and production hardening.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-lab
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
          image: registry.example.invalid/orders-api-lab:1.0
          env:
            - name: VAULT_ADDR
              value: "https://vault.vault.svc:8200"
          volumeMounts:
            - name: vault-jwt
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: vault-jwt
          projected:
            sources:
              - serviceAccountToken:
                  path: token
                  audience: vault
                  expirationSeconds: 3600
~~~

Verification points:

1. `serviceAccountName` determines the **identity**, not the Pod labels.
2. `automountServiceAccountToken: false` disables the default JWT mount; the `projected` volume supplies the dedicated token.
3. `audience: vault` must match `audience="vault"` in the Vault role.
4. `expirationSeconds: 3600` is the requested lifetime of the **ServiceAccount JWT**, not the `30m` Vault token TTL. Kubernetes may adjust the actual granted duration.
5. `/var/run/secrets/vault/token` is the path **inside the container**. It must match what Spring Vault's JWT supplier reads.
6. The app container must have read access to the token file. For Pods running with restricted UID/GID, configure permissions/`securityContext`/projected volume properly and verify at runtime; never make permissions world-writable.
7. The app needs HTTPS network access to Vault; **Vault needs HTTPS network access to the Kubernetes API**. These are two distinct network paths.

Never inject the JWT via an environment variable or Kubernetes ConfigMap/Secret to pin its value: projected files let kubelet rotate tokens automatically. Never log the token or run `kubectl exec ... cat /var/run/secrets/vault/token` in shared documentation.

## 10. Configuring Spring Vault for ServiceAccount Auth

Spring Vault provides `KubernetesAuthentication` and `KubernetesAuthenticationOptions`. By default, options read the JWT from `/var/run/secrets/kubernetes.io/serviceaccount/token` **on each login**. Because this lab uses a custom projected path, we supply a `jwtSupplier` to **re-read the file whenever login is needed**, rather than caching the JWT in a static field at startup.

The Java snippet below illustrates **Spring Vault 4.1+**, where `KubernetesAuthentication` takes a `VaultClient`. In older Spring Vault versions, the constructor may accept `RestOperations` or `RestClient`; check the Javadoc for your exact dependency version before copying:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.KubernetesAuthentication;
import org.springframework.vault.authentication.KubernetesAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultKubernetesConfig extends AbstractVaultConfiguration {

    private static final Path JWT_FILE =
            Path.of("/var/run/secrets/vault/token");

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Use only an operator-configured/controlled URL.
        return VaultEndpoint.from("https://vault.vault.svc:8200");
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
                KubernetesAuthenticationOptions.builder()
                        .role("orders-api")
                        .path("kubernetes")
                        .jwtSupplier(() -> {
                            try {
                                // Read a FRESH token on re-login; do not cache
                                // the raw JWT from initial startup.
                                String jwt = Files.readString(
                                        JWT_FILE, StandardCharsets.UTF_8);
                                if (jwt.isBlank()) {
                                    throw new IllegalStateException(
                                            "ServiceAccount JWT file is empty");
                                }
                                return jwt.strip();
                            } catch (IOException e) {
                                throw new UncheckedIOException(
                                        "Unable to read ServiceAccount JWT", e);
                            }
                        })
                        .build();

        // VaultClient constructor introduced in Spring Vault 4.1.
        return new KubernetesAuthentication(options, vaultClient());
    }
}
~~~

**Deployment notes:** the code uses `VaultEndpoint.from(...)` to show a fixed endpoint in the lab. In production, read the endpoint from controlled configuration rather than hardcoding environments, and ensure full CA trust and hostname verification. For internal CAs, configure a JVM truststore or HTTP client SSL trust appropriately—**never disable TLS verification**.

In Spring Boot apps using Spring Cloud Vault, you can use Kubernetes auth auto-configuration via properties instead of defining `AbstractVaultConfiguration` manually. **Do not enable both configuration styles and create two independent session managers simultaneously** unless intentional; inspect your project's dependencies and auto-configuration.

### Why Does `jwtSupplier` Matter?

Kubelet rotates the projected token file before the JWT expires. If at startup you called `Files.readString(...)` once and saved it in a permanent `String`, when the Vault session later needs to **re-login** using that old JWT, Vault/Kubernetes would reject it because `exp` has passed. The supplier above reads the file on each login, picking up whichever fresh token kubelet has rotated in.

However, the supplier itself **does not force the Vault token to re-login**: that belongs to session lifecycle management. Configuring `LifecycleAwareSessionManager` (when used) handles **Vault token** lifetime, renewal, and re-login per Spring Vault rules and returned token type; network, role, and JWT errors still require monitoring.

### Reading KV v2 with VaultOperations

Once the `VaultOperations` bean is configured with `ClientAuthentication` and a session, business services read the logical path:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersConfigurationReader {

    private final VaultKeyValueOperations kv;

    public OrdersConfigurationReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String requiredApiKey() {
        VaultResponse response = kv.get("orders/config");
        if (response == null) {
            throw new IllegalStateException("Required KV configuration missing");
        }

        Map<String, Object> values = response.getRequiredData();
        Object raw = values.get("apiKey");
        if (!(raw instanceof String key) || key.isBlank()) {
            throw new IllegalStateException("Missing apiKey field");
        }
        return key; // Never write key to logs, metrics, or HTTP responses.
    }
}
~~~

`opsForKeyValue("secret", KV_2).get("orders/config")` handles the KV v2 envelope automatically; do not pass `secret/data/orders/config` verbatim into `get(...)` of this API. Meanwhile, the Vault ACL uses `secret/data/orders/config` because policies apply to the **HTTP API path**.

The application may call `requiredApiKey()` at startup to **fail fast** if Vault auth or the secret is unavailable, or use a controlled refresh policy. Never log secrets, Vault tokens, JWTs, login HTTP bodies, or full KV responses on error.

## 11. End-to-End Testing: Allow Valid Identity, Deny Wrong Identity

### Pre-Run Configuration Verification

~~~bash
# Do not print sensitive values; verify lab metadata only.
kubectl get sa orders-api -n orders-lab
kubectl get clusterrolebinding vault-server-tokenreview-lab

vault auth list
vault read auth/kubernetes/config
vault read auth/kubernetes/role/orders-api
vault policy read orders-kv-ro
vault kv get -mount=secret orders/config
~~~

In real environments, `vault kv get` outputs secrets that may end up in terminal logs. Use only dummy values in the lab; for real secrets, avoid printing values and use safe metadata or controlled read checks.

Deploy the lab application:

~~~bash
kubectl apply -f orders-deployment.yaml
kubectl rollout status deploy/orders-api -n orders-lab
kubectl get pods -n orders-lab -l app=orders-api
~~~

In the demo app, you can use an `ApplicationRunner` calling `requiredApiKey()` on startup and logging only a secret-free marker on success:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class VaultLabStartupCheck {

    private static final Logger log =
            LoggerFactory.getLogger(VaultLabStartupCheck.class);

    @Bean
    ApplicationRunner vaultSecretReady(OrdersConfigurationReader reader) {
        return args -> {
            reader.requiredApiKey();
            log.info("VAULT_CONFIG_READY"); // Never log apiKey or JWT.
        };
    }
}
~~~

With this snippet, the Pod will fail to start if auth, network, TLS, or the secret is invalid. This is **intentional fail-fast behavior for the lab**; in production, design readiness, bounded retries with deadlines, and startup policies for resilience.

### Mandatory Tests

| Case | Lab variation | Expected outcome |
| --- | --- | --- |
| **Positive path** | SA `orders-api`, ns `orders-lab`, aud `vault`, exact policy | Login succeeds; business code reads dummy `apiKey` |
| Wrong SA name | Pod uses SA `orders-other` with role `orders-api` | TokenReview may validate the JWT, but Vault role **rejects login** |
| Wrong namespace | Same SA name `orders-api` in another namespace | Vault role rejects login |
| Wrong audience | JWT `aud` differs from `vault` in Vault role | Vault role/TokenReview rejects JWT |
| Expired token | Use expired test JWT instead of fresh projected token | New login rejected |
| Reviewer lacks RBAC | Revoke binding **on isolated lab cluster** | Vault cannot call TokenReview; login fails |
| Pod missing JWT file | Disable projection and automount | JWT supplier fails reading file, cannot log in |
| Policy lacks `read` | Role assigns policy without `secret/data/orders/config` | **Login may succeed** but KV GET returns `403` |
| Read wrong KV path | Request out-of-scope `orders/private` | Denied by ACL or 404 depending on state/path |
| Token rotation | Kubelet rotates JWT and Spring Vault needs re-login | Supplier reads current JWT content, not stale startup token |
| Vault unavailable | Simulate network timeout/503 | App classifies error, retries boundedly; leaks no token |

When running negative tests, never modify or delete Vault reviewer bindings or roles on a production cluster. Use isolated namespaces, mounts, and test instances; restore approved configuration afterward.

### Distinguishing TokenReview Errors from ACL Errors

If a Pod gets `403 permission denied` reading `secret/data/orders/config`, **do not immediately conclude JWT login failed**. There are two separate steps:

1. **Login:** `POST /auth/kubernetes/login` validates the SA JWT and role; Vault returns a Vault token.
2. **Authorization:** `GET /secret/data/orders/config` evaluates the **Vault token's** ACL; this can return 403 even after a successful login.

Similarly, if Vault cannot reach the Kubernetes API/TokenReview due to missing RBAC or CA trust, login fails **before** the app receives any token to read KV. Tag logs/error codes by operation (`K8S_VAULT_LOGIN` vs `KV_ORDERS_CONFIG_READ`) to pinpoint the failing layer.

## 12. Troubleshooting by Symptom

| Symptom | Common cause | Safe check |
| --- | --- | --- |
| `NoSuchFileException` reading JWT | Wrong path, missing projected volume, mount not ready | Inspect manifest and file existence/permissions; **never print JWT contents** |
| `403` at `auth/kubernetes/login` | SA name/ns/audience mismatch, expired JWT | Inspect role and Pod spec, check redacted audit metadata |
| TokenReview `forbidden` on Vault side | Reviewer lacks `create tokenreviews` | Inspect reviewer SA and ClusterRoleBinding |
| Vault cannot reach Kubernetes API | Wrong `kubernetes_host`, DNS/NetworkPolicy, TLS CA mismatch | Check Vault → API server connectivity and CA trust |
| Vault auth mount `404` | App targets wrong mount, e.g. `auth/k8s/login` vs `auth/kubernetes/login` | Compare `vault auth list` with `KubernetesAuthenticationOptions.path` |
| Login succeeds but KV returns `403` | Wrong `token_policies` or KV v2 ACL | Check `secret/data/orders/config`, policy, and Vault namespace |
| KV returns `404` | KV v2 not created, wrong mount or logical path | Verify KV engine version and lab record |
| Re-login fails hours later | Supplier cached old JWT, token file not rotated, reviewer JWT expired | Verify JWT re-read logic and TokenReview reviewer lifecycle |
| Token/Vault leases grow with Pod count | Multiple replicas create separate sessions, or App + Agent both log in | Monitor Pod count, auth logins, Vault token/lease metrics |
| `SSLHandshakeException` | App doesn't trust Vault CA/hostname, or Vault doesn't trust Kubernetes CA | Identify **which connection direction** failed before modifying truststores |

### Three Network Paths to Verify Separately

1. **Kubelet/Kubernetes → Pod:** delivers the projected ServiceAccount token.
2. **App Pod → Vault HTTPS:** handles login and KV reads; requires DNS, NetworkPolicy, Vault TLS CA, and endpoint.
3. **Vault → Kubernetes API HTTPS:** handles TokenReview; requires reviewer token, RBAC, CA, and network route.

Path (2) working does not prove path (3) works. A NetworkPolicy allowing the app Pod to reach Vault while blocking Vault from reaching the Kubernetes API will break login even though Vault responds over HTTP.

## 13. Tokens and Leases Across Pod Restarts, Rollouts, and Deletions

Do not confuse their lifecycles:

| Resource | Who issues/manages it? | Expires based on |
| --- | --- | --- |
| ServiceAccount JWT | Kubernetes API/kubelet | `exp`, audience, Pod/SA binding, token rotation |
| Post-login Vault token | Vault auth/token subsystem, Spring Vault session manager | Vault TTL/max TTL, renewal, revocation, re-login |
| Dynamic DB credential lease | Vault database engine and expiration manager | Lease TTL/renew/revoke; may depend on parent Vault token |
| KV v2 secret | Vault KV engine | Version/write/delete, independent of SA JWT TTL |
| PKI certificate | Vault PKI CA | X.509 `NotAfter`, separate revocation/rotation |

When a Pod is deleted, its projected JWT stops being valid proof for new logins; however, **Vault tokens already issued are not necessarily revoked instantaneously** just because the Pod vanished. Hence, set reasonable `token_ttl`/`token_max_ttl`, rely on Spring Vault/Agent lifecycle cleanup, and monitor active tokens/leases.

During rolling updates:

- Each new JVM/Pod performs its own login; Vault token counts may spike temporarily during overlap.
- Reusing a single `LifecycleAwareSessionManager` per process avoids logging in per request; never recreate `VaultTemplate`/session managers per HTTP call.
- A Vault Agent sidecar using auto-auth may mint **another token** alongside Spring Vault. Decide whether the app calls Vault directly or only consumes Agent-rendered files to avoid duplicate credential mechanisms.
- Dynamic database or PKI secrets have independent lease/certificate lifetimes; a successful login does not guarantee those credentials automatically renew or hot-reload.

When testing, observe token renewal and **re-login** separately. Re-reading the fresh JWT from the file on re-login is critical when projected ServiceAccount tokens are time-bounded.

## 14. Security and Observability

**Least-privilege principles in the lab:**

- Kubernetes ServiceAccount `orders-api` serves solely as workload identity; never grant it `system:auth-delegator` or namespace-wide Kubernetes Secrets read access unless required.
- Vault Kubernetes role binds only `orders-lab/orders-api`, exact audience `vault`, finite TTLs, and policy `orders-kv-ro`.
- Vault operator and reviewer ServiceAccounts are **separate identities from the application**. Never place operator Vault tokens or reviewer JWTs inside the orders Pod.
- Vault policy permits reading only `secret/data/orders/config`; expand to Transit/PKI using dedicated per-endpoint policies—never grant `sudo` or `sys/auth/*` to business apps.
- Use HTTPS with CA and hostname verification on both App → Vault and Vault → Kubernetes API links.
- Never log JWTs, `auth.client_token`, token accessors, secret responses, raw `X-Vault-Token` headers, SecretIDs, or private keys.

Signals worth monitoring:

| Signal | Where recorded | Helps detect |
| --- | --- | --- |
| Login success/failure by mount/role | Vault audit/metrics (redacted) | Role/audience/RBAC or TokenReview misconfigurations |
| `403` on KV endpoints | Spring Vault client/metrics | Missing ACL permissions, wrong path/namespace |
| Token renew/re-login events | Spring Vault session manager/instrumentation | Stale JWTs or abnormal token lifecycle behavior |
| Pod restarts/readiness | Kubernetes | App failing to log in or read required secrets |
| Vault HTTP latency/5xx/429 | Vault and application | Bottlenecks, quotas, or connectivity faults |
| Vault token/lease counts | Vault telemetry | Replica scaling, lingering tokens/leases after rollouts |

Never attach tokens, JWTs, secret values, or high-cardinality Pod UIDs to Prometheus labels. Fixed operation IDs like `K8S_VAULT_LOGIN` and `ORDERS_CONFIG_READ` work well; always audit exception messages and tracing attributes for redaction.

## 15. Extending the Lab to Transit and PKI

After Kubernetes login succeeds, the application can call **Transit** or **PKI** without changing its Kubernetes identity. However, every endpoint requires a **separate Vault policy**:

| Need | Example Vault endpoint | Typical ACL to evaluate |
| --- | --- | --- |
| Read KV v2 | `secret/data/orders/config` | `read` |
| Transit encrypt | `transit/encrypt/orders-key` | `update` |
| Transit decrypt | `transit/decrypt/orders-key` | `update`, grant only when decryption is truly needed |
| PKI issue certificate | `pki/issue/orders-server` | `update`, PKI role constraining DNS/SAN/TTL |

Never attach a wildcard policy across all endpoints just because JWT login succeeded. **Authentication verifies identity; authorization restricts what that identity can do.** When adding Transit or PKI, verify key/certificate lifecycles, error handling, monitoring, and tests confirming plaintext and private keys never leak.

## 16. Acceptance Checklist

- [ ] Namespace `orders-lab` and ServiceAccount `orders-api` exist in the right cluster.
- [ ] Vault's actual reviewer ServiceAccount is bound to TokenReview; the app SA does not hold that binding.
- [ ] Vault auth mount `kubernetes/` has `kubernetes_host`/CA/reviewer configured properly for where Vault runs.
- [ ] Role `orders-api` binds exact SA name, namespace, `audience=vault`, and token TTL/policy.
- [ ] App Pod receives projected JWT `aud=vault` and reads the exact file; JWT is not permanently cached.
- [ ] Spring client's Vault API endpoint/CA trust is correct, with TLS hostname verification enabled.
- [ ] KV v2 `secret/` exists and policy `orders-kv-ro` permits reading only `secret/data/orders/config`.
- [ ] Spring Vault uses `KubernetesAuthentication`, obtains a Vault token, and reads `orders/config`.
- [ ] Tests with wrong ServiceAccount, namespace, audience, expired JWT, and missing reviewer RBAC are all denied.
- [ ] Test with valid login but missing KV policy yields a distinct error, not confused with auth failure.
- [ ] Tested re-login after kubelet JWT rotation, Pod restarts, and scale-up.
- [ ] Logs/traces/metrics contain no JWTs, Vault tokens, secret values, or raw error responses.
- [ ] All lab components are isolated; shared/production auth mounts and roles are untouched.

## 17. Key Takeaways and Self-Check

**The ServiceAccount is the Pod's identity in Kubernetes; the JWT is the identity proof presented for login; Vault Kubernetes auth uses TokenReview and role bindings to mint a Vault token; policies on that Vault token govern permissions on KV, Transit, and PKI.** Each of these four links must be verified independently. JWT audience, mount path, ServiceAccount name/namespace, reviewer RBAC, and KV v2 policies are the most critical contract boundaries.

Test yourself:

1. Why does `serviceAccountName` in the Deployment matter more than Pod name when Vault evaluates `bound_service_account_names`?
2. What is the difference between the JWT issued by Kubernetes and the Vault token returned by `auth/kubernetes/login`?
3. Why is a reviewer with `create tokenreviews` needed, and why should that permission never be given to the application's SA?
4. If the Vault role requires `audience=vault` while the projected token has `aud=kubernetes.default.svc`, what happens?
5. Why must Spring Vault **re-read** the projected JWT whenever re-login is needed instead of caching the startup JWT?
6. Login succeeds, yet reading `secret/data/orders/config` returns 403: which components should you inspect?
7. When `automountServiceAccountToken=false`, how can a Pod still obtain a suitable JWT for Vault?
8. Why does deleting a Pod not guarantee all Vault tokens and database leases are revoked immediately?
9. If the Vault server runs outside the Kubernetes cluster, which reviewer/CA settings can no longer be picked up automatically from the local Pod?
10. What test proves a workload cannot read another application's KV secrets despite sharing the same auth mount?

### References

- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes)
- [HashiCorp Vault — Kubernetes auth HTTP API, config/role/login](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes)
- [HashiCorp Vault — Manage Vault access with Kubernetes ServiceAccounts](https://developer.hashicorp.com/validated-patterns/vault/vault-kubernetes-auth)
- [HashiCorp Vault — Auto-auth with Kubernetes (Vault Agent)](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth/methods/kubernetes)
- [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Configure ServiceAccounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)
- [Spring Vault — Authentication methods: Kubernetes](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — KubernetesAuthentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthentication.html)
- [Spring Vault — KubernetesAuthenticationOptions API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthenticationOptions.html)
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
- [HashiCorp Vault — Token and lease lifecycle](https://developer.hashicorp.com/vault/docs/concepts/tokens)
