# Audience, Issuer, and Verification Conditions by Vault Configuration

A Kubernetes ServiceAccount JWT can have a **valid signature and not be expired**, yet HashiCorp Vault must still reject the login if the token was issued for a different recipient (audience mismatch), comes from an untrusted issuer (invalid issuer for the active auth method), or belongs to a ServiceAccount identity outside the role's permitted scope. For Java applications using **Spring Vault**, accurately distinguishing these conditions avoids two opposite failures: legitimate workloads being rejected after a Kubernetes upgrade, and unintended workloads receiving overly broad Vault tokens.

This lesson belongs to the **Kubernetes and JWT** chapter in the **SPRING_VAULT** module. We move from the `aud` and `iss` claims in the JWT to configuring **Vault Kubernetes auth** and **Vault JWT/OIDC auth**, then using `KubernetesAuthentication` or `JwtAuthentication` to obtain a Vault token for `VaultTemplate`. Reading KV secrets, calling Transit encryption, PKI, and token/lease lifecycles sit at subsequent layers, but depend first on proper identity verification.

**Expected outcomes:** after this lesson, you can explain and test the meaning of `aud`, `iss`, `sub`, and `exp`; configure a Pod's projected JWT to match a Vault role; know when `disable_iss_validation=true` is the recommended choice; identify the mandatory differences when switching from Kubernetes auth to JWT auth; and diagnose failures without exposing JWTs.

## 1. Audience and Issuer Are Two Different Questions

Kubernetes issues a JWT for a Pod's ServiceAccount. The JWT typically contains the following claims (dummy example; timestamps have no deployment significance):

```json
{
  "iss": "https://kubernetes.example.internal",
  "sub": "system:serviceaccount:apps:payments-api",
  "aud": ["vault"],
  "iat": 1764000000,
  "nbf": 1764000000,
  "exp": 1764003600,
  "kubernetes.io": {
    "namespace": "apps",
    "serviceaccount": {
      "name": "payments-api",
      "uid": "demo-serviceaccount-uid"
    },
    "pod": {
      "name": "payments-api-demo",
      "uid": "demo-pod-uid"
    }
  }
}
```

| Claim | Question the claim answers | Points to note |
| --- | --- | --- |
| `iss` (*issuer*) | **Who issued the JWT?** | For modern ServiceAccount tokens, typically the URL configured on kube-apiserver via `--service-account-issuer`; do not use the Vault role name as the issuer. |
| `aud` (*audience*) | **Which receiving service is the JWT intended for?** | A set of recipient identifier strings, e.g., `["vault"]`. The recipient must verify that the audience belongs to its accepted set. |
| `sub` (*subject*) | **Which identity does the JWT represent?** | Typically in the form `system:serviceaccount:<namespace>:<name>`. |
| `exp`, `nbf`, `iat` | **When is the JWT valid?** | An expired JWT or one not yet valid can be rejected even if audience/issuer match. |
| `kubernetes.io` | Which Pod, namespace, and ServiceAccount is the JWT associated with? | Metadata/UID depends on token type and Kubernetes version; do not assume every token shares the exact same structure. |

**Issuer is not audience.** For instance, `iss=https://kubernetes.example.internal` and `aud=["vault"]` is a normal combination: Kubernetes issues the token, Vault is the recipient. These two strings do not need to match. Setting `audience: vault` in a projected volume does not change `iss` at all; `iss` is set by the control plane.

A JWT is only a signed string. Decoding `header.payload.signature` via Base64URL **does not verify signature or validity**. Inspect claims only for comparison in a controlled environment; never send real JWTs to token-decoding websites, write them to logs, or commit them.

## 2. Which Checks Does a JWT Pass Through on Its Way to Vault?

```mermaid
flowchart TD
    P["Pod: apps/payments-api"] --> J["JWT from projected ServiceAccount token"]
    J --> S["Spring Vault sends role + jwt"]
    S --> M{"Auth mount in Vault?"}
    M -->|kubernetes| K["Vault Kubernetes auth"]
    M -->|jwt| W["Vault JWT/OIDC auth"]
    K --> T["Kubernetes TokenReview API"]
    T --> B{"Valid JWT, SA/namespace and audience match role?"}
    W --> V["Verify signature via OIDC/JWKS/public keys"]
    V --> C{"Issuer, audience, subject and bound claims match?"}
    B -->|No| X["Reject login"]
    C -->|No| X
    B -->|Yes| Z["Vault token carrying policy"]
    C -->|Yes| Z
    Z --> Q["VaultTemplate accesses KV / Transit / PKI"]
    Q --> H{"Vault policy allows API path?"}
    H -->|No| Y["403 at Vault API"]
    H -->|Yes| O["Operation executed"]
```

Although both methods accept a Kubernetes JWT, **the verification paths differ**:

- **Kubernetes auth (`auth/kubernetes`):** Vault calls Kubernetes **`TokenReview`** to verify the token, covering issuer, signature, lifetime, and identity validity according to Kubernetes, while enforcing ServiceAccount/namespace/audience constraints on the Vault role.
- **JWT auth (`auth/jwt`):** Vault verifies the signature and claims itself using configured OIDC discovery, JWKS, or public keys; it **does not call `TokenReview` on login**. Allowed issuer, audience, subject, and optional claims are configured on JWT auth.

This is a key distinction for **early revocation**: a Pod-bound JWT after Pod deletion can be rejected by Kubernetes `TokenReview`, whereas Vault JWT auth verifying only signature/claims may continue accepting the JWT until `exp`. Therefore, using JWT auth generally requires short JWT TTLs and accepting trade-offs around revocation checks.

## 3. How Is Audience Issued in Kubernetes?

Kubernetes can automatically mount a token at `/var/run/secrets/kubernetes.io/serviceaccount/token`. The default audience usually targets the **Kubernetes API server**, depending on the cluster's `--api-audiences` and `--service-account-issuer`. Do not assume the default audience is `vault` or a fixed string across all clusters.

To request a JWT dedicated to Vault, declare a **projected ServiceAccount token** in the Pod:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: apps
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: apps
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      serviceAccountName: payments-api
      automountServiceAccountToken: false
      containers:
        - name: payments-api
          image: registry.example.com/payments-api:1.0.0
          env:
            - name: VAULT_URI
              value: "https://vault.vault.svc:8200"
            - name: VAULT_K8S_ROLE
              value: "payments-read"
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

**Assumptions:** the `apps` namespace exists, the image is illustrative, and Vault serves trusted HTTPS at the declared address. The kubelet requests a JWT for `apps/payments-api` and mounts it at `/var/run/secrets/vault/jwt`. `automountServiceAccountToken: false` disables the automatic token intended for the API server, without preventing the explicitly declared token volume.

| Field | Effect |
| --- | --- |
| `serviceAccountName` | Identifies the Pod's ServiceAccount **identity**. |
| `audience: vault` | Selects the JWT **recipient**, reflected in the `aud` claim. |
| `expirationSeconds: 3600` | **Requested** TTL (1 hour); the API server may adjust the actual value. |
| `path: jwt` | Relative filename inside the volume directory, not a Vault API path. |
| `mountPath` | Directory from which Java reads the JWT; `/var/run/secrets/vault/jwt` in the example. |

The kubelet attempts to rotate the projected token before expiration; the application must **re-read the file whenever a JWT is needed for login**. Avoid caching the JWT from startup and avoid mounting the token file with `subPath`, as projected volume updates may not reach the container through that mount.

### What If a Token Has Multiple Audiences?

The `aud` claim is an audience set; in some situations a JWT may contain multiple entries, such as `["vault","other-relying-party"]`. If a role checks for audience `vault`, the token must contain an entry matching `vault`; additional recipients do not automatically make the role stricter. For workloads requiring isolated access, prefer **a dedicated projected token for Vault** rather than a token accepted by too many relying parties. Case sensitivity, paths, and trailing slashes in URLs all matter in string matching; `vault` is different from `Vault` or `https://vault.example`.

## 4. How Is Issuer Configured in Kubernetes?

For modern ServiceAccount tokens, kube-apiserver signs the JWT and sets `iss` based on `--service-account-issuer`. Older clusters may have used `kubernetes/serviceaccount`; after migrating to token projection in Kubernetes 1.21+, the issuer typically became a cluster-specific URL. This explains why a previously configured Vault auth mount sometimes starts reporting `claim "iss" is invalid` after a Kubernetes upgrade.

With permission to read cluster metadata, operators can inspect the issuer from the OIDC discovery document **without printing a JWT**:

```bash
kubectl get --raw /.well-known/openid-configuration

# If jq is available: print only the issuer URL from the JSON discovery document
kubectl get --raw /.well-known/openid-configuration | jq -r .issuer
```

A simplified example of discovery metadata:

```json
{
  "issuer": "https://kubernetes.example.internal",
  "jwks_uri": "https://kubernetes.example.internal/openid/v1/jwks"
}
```

These are **dummy URLs**. Having a discovery endpoint does not guarantee that Vault outside the cluster can reach that URL or trust its TLS certificate. When using JWT/OIDC auth, check network reachability from Vault and key verification via JWKS; never copy one cluster's issuer to another just because ServiceAccounts share the same name.

## 5. Kubernetes Auth: Who Checks Issuer and Audience?

In **Vault Kubernetes auth**, configuration lives at two levels:

| Configuration location | Notable fields | Meaning |
| --- | --- | --- |
| `auth/kubernetes/config` | `kubernetes_host`, `kubernetes_ca_cert`, `token_reviewer_jwt` or local reviewer token | Allows Vault to trust TLS and call the **Kubernetes TokenReview API**. |
| `auth/kubernetes/config` (legacy compatibility) | `disable_iss_validation`, `issuer` | How Vault performed an **extra** `iss` check before/outside TokenReview, now **deprecated**. |
| `auth/kubernetes/role/<name>` | `audience` | Audience required by the role on the login JWT. |
| `auth/kubernetes/role/<name>` | `bound_service_account_names`, `bound_service_account_namespaces` | Which Kubernetes identities are authorized to use the role. |
| `auth/kubernetes/role/<name>` | `token_policies`, `token_ttl`, `token_max_ttl` | Permissions and lifecycle of the **post-login Vault token**; does not determine the JWT's issuer. |

### 5.1. Why Does Vault Documentation Recommend `disable_iss_validation=true`?

Starting with **Vault 1.9.0**, **new** Kubernetes auth mounts default to `disable_iss_validation=true`, and both `disable_iss_validation` and `issuer` have been marked **deprecated**. That is because **Kubernetes TokenReview already checks the issuer** when verifying a ServiceAccount token: Vault does not need to perform duplicate checks against a static issuer configuration. However, **auth mounts created before Vault 1.9 may retain the old default**, even after a Vault upgrade.

Read the existing configuration:

```bash
vault auth list
vault read auth/kubernetes/config

# On Vault versions that still support this field:
vault read -field=disable_iss_validation auth/kubernetes/config
```

If an older auth mount still checks the issuer inside Vault and errors out when JWTs switch to a new issuer, an operator can **explicitly** move to HashiCorp's recommended behavior after verifying the active version and configuration:

```bash
# Run by an operator after verifying the auth mount and the impact of the change.
vault write auth/kubernetes/config \
  kubernetes_host="https://kubernetes.default.svc:443" \
  disable_iss_validation=true
```

The command above is an **example for Vault inside Kubernetes**; connection settings, CA, and reviewer JWT/behavior in `auth/kubernetes/config` must be preserved according to your existing infrastructure. Do not copy-paste this command blindly onto a live Vault instance: the config may hold other connection/reviewer fields, and depending on version, an update may affect unspecified fields. Check state before and after making changes.

**`disable_iss_validation=true` does NOT mean Vault skips all JWT checks.** Vault Kubernetes auth still uses `TokenReview` to verify signature, issuer, expiration, token status, and ServiceAccount via Kubernetes; the Vault role still verifies audience, SA name, and namespace. Do not use this parameter to "fix" a JWT with the wrong audience or one issued by an untrusted cluster.

If an organization keeps `disable_iss_validation=false` due to special requirements, it must set `issuer` to match the cluster's `iss` and plan for issuer changes during upgrades. Because these fields are deprecated, prefer consulting the documentation for your **specific Vault version** before keeping the legacy behavior.

### 5.2. TokenReview Also Requires a Reviewer Identity

Vault uses the Kubernetes API to call `TokenReview`. If Vault runs inside Kubernetes, the token of the **Vault Pod's ServiceAccount** can serve as the reviewer; the reviewer identity needs `create` permission on `tokenreviews.authentication.k8s.io` (commonly via ClusterRole `system:auth-delegator`).

For example, only when the Vault Pod actually runs with ServiceAccount `vault/vault-auth`:

```bash
kubectl create clusterrolebinding vault-token-reviewer \
  --clusterrole=system:auth-delegator \
  --serviceaccount=vault:vault-auth
```

This does **not** mean `apps/payments-api` needs permission to call TokenReview. Granting `system:auth-delegator` broadly to application Pods unnecessarily expands Kubernetes privileges. Vault can use the client's own JWT as reviewer in another configuration style, but then every client needs TokenReview permissions and operational risk/cost must be evaluated.

If a static reviewer JWT expires, logins can fail even when Pod JWTs have completely valid `iss` and `aud`. Vault running inside the cluster on supported versions can use and re-read a local reviewer token compatible with projected token lifecycles; Vault running outside the cluster requires an appropriate reviewer credential solution.

## 6. Example Configuring a Vault Kubernetes Role Matching Audience

Suppose an operator has enabled the `kubernetes` auth mount and configured TokenReview properly. The `apps/payments-api` application only needs to read a KV v2 entry from `kv/apps/payments/config`.

Create **test data** and a least-privilege policy:

```bash
# Only use if the kv mount does not exist yet:
vault secrets enable -path=kv kv-v2

vault kv put -mount=kv apps/payments/config \
  endpoint="https://payment-sandbox.example.internal" \
  mode="readonly"
```

Contents of `payments-read.hcl`:

```hcl
path "kv/data/apps/payments/config" {
  capabilities = ["read"]
}
```

Load the policy and create the role:

```bash
vault policy write payments-read payments-read.hcl

vault write auth/kubernetes/role/payments-read \
  bound_service_account_names="payments-api" \
  bound_service_account_namespaces="apps" \
  audience="vault" \
  token_policies="payments-read" \
  token_ttl="15m" \
  token_max_ttl="1h"

vault read auth/kubernetes/role/payments-read
```

| Constraint | Example value | If mismatched |
| --- | --- | --- |
| SA name in JWT/TokenReview | `payments-api` | Login to the role is denied. |
| Kubernetes namespace | `apps` | Denied even if another namespace has an SA with the same name. |
| `aud` claim | Contains `vault` | Denied if it only has audience `other-service`. |
| `iss` | Cluster Kubernetes issuer verified by TokenReview | JWTs from an issuer not accepted by the cluster are denied; `disable_iss_validation` only controls the **extra** check in the plugin. |
| Unexpired JWT, valid Pod/SA | Yes | Invalidated tokens are denied on new logins. |
| Vault policy | `payments-read` | Login may succeed, but KV requests outside `kv/data/apps/payments/config` are denied. |

In **KV v2**, the CLI uses `kv get -mount=kv apps/payments/config` while the policy uses the API path `kv/data/apps/payments/config`. Do not mistakenly use `kv/apps/payments/config` in a data policy just because the CLI displays that path.

One point to remember: the client **sends the role name**, while Vault **decides whether that identity may log in**. Never trust the `role=payments-read` parameter as proof that an application belongs to an authorized group.

## 7. How Does Spring Vault Send the JWT?

With **Spring Vault 4.1.x**, `KubernetesAuthenticationOptions` accepts the role, auth path, and a JWT source read from a file. Example application using `spring-vault-core` and `AbstractVaultConfiguration`:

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
    private URI uri;

    @Value("${VAULT_K8S_ROLE:payments-read}")
    private String role;

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(uri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
            KubernetesAuthenticationOptions.builder()
                .path("kubernetes")
                .role(role)
                .jwtSupplier(new KubernetesServiceAccountTokenFile(
                    "/var/run/secrets/vault/jwt"))
                .build();

        return new KubernetesAuthentication(options, vaultClient());
    }
}
```

The library sends `role` and `jwt` to `POST /v1/auth/kubernetes/login`. **Issuer and audience are not parameters attached separately by Spring Vault to the login request**: they are already embedded inside the Kubernetes-issued JWT and verified by Vault/Kubernetes. To change the audience, update both the **projected ServiceAccount token** declaration and the **Vault role** accordingly; changing `role` alone in Java does not change `aud`.

`KubernetesServiceAccountTokenFile` reads the JWT from the file when login is needed, fitting kubelet rotation of projected tokens. Avoid replacing it with a supplier returning a single JWT string read once at startup. `VaultEndpoint` must use TLS-verified HTTPS; never disable certificate verification to resolve an issuer error (a JWT's issuer is a separate concept from a TLS certificate's issuer/CA).

The application uses `VaultOperations` / `VaultTemplate` to read KV v2 after authentication:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
public class PaymentSettings {
    private final VaultOperations vault;

    public PaymentSettings(VaultOperations vault) {
        this.vault = vault;
    }

    public String mode() {
        Versioned<Map<String, Object>> version =
            vault.opsForVersionedKeyValue("kv").get("apps/payments/config");

        if (version == null || version.getData() == null) {
            throw new IllegalStateException("Missing Vault KV configuration");
        }
        Object value = version.getData().get("mode");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Invalid Vault KV configuration");
        }
        return (String) value;
    }
}
```

The login result is a **Vault token** carrying Vault-assigned policies and TTL. Spring Vault's session manager handles reuse and renewal/re-login when needed; Kubernetes JWT, Vault token, and secret lease TTLs do not synchronize automatically. When a JWT expires or its audience mismatches, **new** logins fail; this does not necessarily revoke a previously issued Vault token immediately.

If the project uses **Spring Cloud Vault** instead of configuring `AbstractVaultConfiguration`, the equivalent configuration is:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.vault.svc:8200
      authentication: KUBERNETES
      kubernetes:
        role: payments-read
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/vault/jwt
```

This is an alternative configuration style. Do not create duplicate auth/session beans across manual configuration and Spring Cloud Vault if the framework already provides them.

## 8. JWT/OIDC Auth: Issuer and Audience Are Verified Directly

**JWT auth in Vault is a different auth method** from Kubernetes auth, even when using the same ServiceAccount JWT:

| Topic | Vault Kubernetes auth | Vault JWT/OIDC auth with ServiceAccount JWT |
| --- | --- | --- |
| Default auth mount | `auth/kubernetes` | `auth/jwt` |
| Java client | `KubernetesAuthentication` | `JwtAuthentication` |
| Verification method | Kubernetes `TokenReview` and Vault role. | Vault verifies signature via OIDC discovery/JWKS/public keys and enforces claim constraints. |
| Issuer | Recommended to rely on TokenReview; plugin `issuer` / `disable_iss_validation` are deprecated. | Checks issuer against trusted source and JWT auth config (OIDC discovery or `bound_issuer` where appropriate). |
| Audience | `audience` in the **Kubernetes role**. | `bound_audiences` in the **JWT role**. |
| Identity / claims | `bound_service_account_names`, `bound_service_account_namespaces`. | `bound_subject`, `bound_claims`, or other corresponding claim bindings. |
| Pod/SA revocation before JWT expires | TokenReview can reject new logins. | JWT may still be accepted until `exp` if signature/claims remain valid. |
| Login-time connectivity | Vault must reach Kubernetes API/TokenReview. | Vault must have trusted keys; with OIDC/JWKS it fetches/updates keys from the configured endpoint, without calling TokenReview on each login. |

### 8.1. Example Vault JWT Auth with Kubernetes OIDC Discovery

Suppose the cluster's actual issuer discovery URL is `https://kubernetes.example.internal`, reachable by Vault over HTTPS with a trusted certificate and serving valid OIDC discovery/JWKS. An operator enables and configures a **separate JWT auth mount**:

```bash
vault auth enable -path=jwt jwt

vault write auth/jwt/config \
  oidc_discovery_url="https://kubernetes.example.internal"
```

This is a **dummy URL for illustration** and must be replaced with the real cluster's issuer discovery URL; depending on the environment, `oidc_discovery_ca_pem` may be required. Do not use arbitrary public Internet URLs as an issuer. JWT auth allows configuring only **one** primary key source among `oidc_discovery_url`, `jwks_url`, or `jwt_validation_pubkeys` on a single auth mount; pick the option matching your cluster's connectivity and key management.

Create a JWT role binding the SA **subject** and Pod audience from section 3:

```bash
vault write auth/jwt/role/payments-jwt-read \
  role_type="jwt" \
  user_claim="sub" \
  bound_subject="system:serviceaccount:apps:payments-api" \
  bound_audiences="vault" \
  token_policies="payments-read" \
  token_ttl="15m"
```

Starting in **Vault 1.17**, if a JWT contains `aud` (the normal case for ServiceAccount tokens), a `jwt`-type role **must define** `bound_audiences` matching **at least one** audience in the `aud` claim exactly. Omitting `bound_audiences` or entering `https://vault.example` when the JWT only contains `vault` can cause logins to be rejected. `bound_subject` performs only an exact `sub` string match; for a role shared across multiple workloads, design strict bound claims instead of removing identity constraints.

In Spring Vault 4.1.x, the application **switches to `JwtAuthentication`** if the server is configured for JWT auth:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.JwtAuthentication;
import org.springframework.vault.authentication.JwtAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

// Inside the AbstractVaultConfiguration class for the JWT auth approach:
@Override
public ClientAuthentication clientAuthentication() {
    JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
        .path("jwt")
        .role("payments-jwt-read")
        .jwtSupplier(new KubernetesServiceAccountTokenFile(
            "/var/run/secrets/vault/jwt"))
        .build();

    return new JwtAuthentication(options, vaultClient());
}
```

The block above is an **alternative method** inside the existing `AbstractVaultConfiguration` class; do not place it alongside section 7's `clientAuthentication()` method in the same class. `JwtAuthenticationOptions.jwtSupplier(...)` enables reading a fresh JWT when the projected token changes; do not use `jwt(String)` with a startup JWT snapshot for long-running workloads.

Another option is verifying via `jwks_url` or `jwt_validation_pubkeys` if the OIDC discovery endpoint is unreachable; in that case ensure correct issuer/bound claims and establish a signing key rotation process. Choosing a key/signature source must be based on cluster conditions, not an assumption that skipping TokenReview is automatically safer.

### 8.2. Pitfalls When Porting Config Between the Two Auth Methods

In Kubernetes auth:

```bash
vault write auth/kubernetes/role/payments-read \
  bound_service_account_names="payments-api" \
  bound_service_account_namespaces="apps" \
  audience="vault" \
  token_policies="payments-read"
```

In JWT auth, the fields **do not share the same names**:

```bash
vault write auth/jwt/role/payments-jwt-read \
  role_type="jwt" \
  bound_subject="system:serviceaccount:apps:payments-api" \
  bound_audiences="vault" \
  user_claim="sub" \
  token_policies="payments-read"
```

Do not copy `audience=...` into JWT auth expecting it to act like `bound_audiences=...`. Do not carry `disable_iss_validation=true` from Kubernetes auth to JWT auth; JWT auth has its own issuer verification mechanisms. Changing the auth method on the server means changing both the **`path` and client class** in Spring Vault.

## 9. Allow / Deny Matrix

Assume both auth mounts are configured as in the examples, and every JWT below is a **genuinely cluster-signed** token, unexpired, with no deleted Pod/SA, except where noted. Role `payments-read` allows only `apps/payments-api` and audience `vault`; the JWT role requires `sub=system:serviceaccount:apps:payments-api` and `bound_audiences=vault`.

| Case | Kubernetes auth `payments-read` | JWT auth `payments-jwt-read` | Explanation |
| --- | --- | --- | --- |
| Valid `iss`, `aud=["vault"]`, valid `sub` | Allowed | Allowed | Satisfies role constraints when other system conditions hold. |
| Valid `iss`, `aud=["other-service"]` | Denied | Denied | Audience mismatch. |
| Valid `iss`, `aud=["vault","other"]` | May be allowed | May be allowed | `vault` is still present in the audience set. |
| SA `apps/other-api`, `aud=["vault"]` | Denied | Denied | Wrong SA name / `bound_subject`. |
| SA `staging/payments-api`, `aud=["vault"]` | Denied | Denied | Wrong namespace / `bound_subject`. |
| Expired JWT | Denied | Denied | Invalid `exp`. |
| JWT from another cluster matching only `aud`/`sub` | Denied if current cluster's TokenReview rejects it | Denied if issuer/trusted keys do not match | Audience does not replace issuer and signature verification. |
| Pod deleted before `exp` | TokenReview may deny | May still be accepted until `exp` | Difference in early revocation. |
| Login succeeds, but policy lacks `read` on KV | 403 at KV | 403 at KV | Vault authorization error, not a JWT error. |

In multi-cluster environments, do not conflate matching `sub` values: `system:serviceaccount:apps:payments-api` can exist in **multiple clusters**. When designing JWT auth, bind the issuer, key source, and policy to the exact trust domain; never rely on `sub` alone.

## 10. Issuer Rotation, Multiple Clusters, and Upgrade Scenarios

When changing the Kubernetes control plane or rotating signing keys:

1. **Kubernetes auth:** verify `kubernetes_host` and TLS CA match the cluster; confirm the reviewer has `TokenReview` permission; check whether an older mount still validates `iss` inside Vault. With the modern `disable_iss_validation=true` setup, the Kubernetes API serves as the issuer verifier.
2. **JWT auth using OIDC discovery:** confirm `iss` in the JWT matches discovery metadata, Vault can reach issuer/JWKS and trusts the CA, and monitor signing key rotation.
3. **JWT auth using static public keys:** update trusted keys on schedule before the cluster stops signing with the old key; there is no automatic TokenReview fallback for stale keys.
4. **Multiple clusters sharing Vault:** clearly separate auth mounts/roles/trust domains, avoiding a single role allowing identically named `sub` values across different clusters; test each source when changing issuers.
5. **Changing audience:** update both the Pod projection and the Vault role together; roll out new Pods so JWTs are issued with the new audience. Updating only the Vault role does not change `aud` in already-issued JWTs.
6. **Reducing permissions:** tightening a role affects new logins, while already-issued Vault tokens retain their own TTL/renew/revoke state. Assess live tokens if the change is urgent.

Never treat a matching decoded `iss` in a JWT as proof of authentication: a conclusion is valid only after a trusted party verifies the signature and remaining constraints. Nor should `disable_iss_validation` be treated as disabling TLS verification or skipping CA checks; the two mechanisms are unrelated.

## 11. Troubleshooting in Verification Order

| Symptom | Likely root cause | How to verify without leaking secrets |
| --- | --- | --- |
| `claim "iss" is invalid` on legacy Kubernetes auth after cluster upgrade | Plugin still checks legacy issuer; projected token's `iss` changed. | Inspect `vault read auth/kubernetes/config`, `disable_iss_validation` state, and cluster OIDC issuer, cross-checking Vault version. |
| `invalid issuer` in JWT/OIDC auth | `oidc_discovery_url` or `bound_issuer` (when used) mismatches issuer; wrong issuer URL/CA. | Read discovery metadata and `auth/jwt/config`; test connectivity Vault → issuer. |
| Login rejected even though JWT is not expired | `aud` mismatches `audience` or `bound_audiences`; wrong SA/namespace/sub. | Check projected volume, role, and Pod identity; compare configured audience. |
| JWT auth starts failing after Vault 1.17 upgrade | `jwt` role receives tokens with `aud` but lacks `bound_audiences`. | Read `auth/jwt/role/<name>` and check expected audience. |
| Logins fail across all Pods while issuer/audience did not change | Reviewer JWT expired, Vault lost `TokenReview` permission, or CA/API server unreachable. | Check Vault health/network, reviewer RBAC, and TokenReview errors. |
| Only new Pods fail after rollout | `serviceAccountName` or projected `audience` changed; stale Java token file path. | Inspect running Pod spec, role, and verify file exists/is readable. |
| `x509: certificate signed by unknown authority` when Vault calls Kubernetes | Wrong TLS trust CA for the Kubernetes API. | Check `kubernetes_ca_cert` / trust store; **do not** alter JWT issuer to fix x509. |
| Login succeeds, `VaultTemplate` gets 403 reading `kv` | Vault token lacks policy/path or policy was modified. | Check policy on `kv/data/...`; separate login vs. KV endpoint logs. |
| Re-login fails after one hour | Java cached an expired JWT, kubelet rotation is not re-read, or static reviewer token expired. | Check supplier, projected mount without `subPath`, and reviewer configuration. |

Safe diagnostic commands:

```bash
# Identify the Pod's ServiceAccount without printing the JWT
kubectl -n apps get pod -l app=payments-api \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName

# Inspect role and auth method configuration (requires Vault read permissions)
vault read auth/kubernetes/role/payments-read
vault read auth/kubernetes/config
vault read auth/jwt/role/payments-jwt-read
vault read auth/jwt/config

# View the cluster's public issuer without reading any JWT value
kubectl get --raw /.well-known/openid-configuration | jq -r .issuer
```

Commands reading `auth/jwt/...` apply only if the JWT auth mount actually exists. To prove the token is mounted, check the file via `test -r /var/run/secrets/vault/jwt` inside the Pod without `cat`-ing the JWT to terminals or log systems. If decoding JWT claims in a sandbox, do so strictly locally, output only required fields, and remember **decoding is not verification**.

## 12. Integration Testing for Audience and Issuer

For real testing, you need a Kubernetes sandbox, Vault with required network connectivity, sample roles/policies, and appropriate operator permissions. You cannot validate TokenReview using fake JWTs with hand-crafted JSON payloads, because an invalid signature rejects the token before audience/role checks run.

**Group A — Testing Kubernetes auth (`KubernetesAuthentication`):**

1. **Happy path:** run Pod `apps/payments-api` with projected `audience=vault`; Vault role matches name/namespace/audience, login succeeds, and KV v2 reads work.
2. **Wrong audience:** create a test Pod with projected `audience=other-service` while the Vault role still requires `audience=vault`; confirm failure at `auth/kubernetes/login`.
3. **Wrong ServiceAccount:** Pod `apps/report-api` with JWT `aud=vault`; confirm it cannot obtain a token from a role bound only to `payments-api`.
4. **Wrong namespace:** Pod `staging/payments-api` with the right audience; rejected due to namespace.
5. **Expired token / deleted Pod:** in the sandbox, verify new logins using an invalidated token are rejected by TokenReview; never write the token into test logs.
6. **Legacy auth mount checking issuer:** only in an isolated environment, test a static `disable_iss_validation=false`/`issuer` config against a token from a newer cluster and verify the issuer error; then apply the Vault-documented configuration for normal logins.

**Group B — Testing JWT auth (`JwtAuthentication`):**

1. Verify `oidc_discovery_url` points to the right issuer and JWKS is reachable over TLS; role requires `bound_subject` and `bound_audiences=vault`.
2. Log in successfully with a valid JWT; then change `bound_audiences` to a string absent from the `aud` claim and confirm failure.
3. Test a token with the same audience but a different subject/namespace, confirming `bound_subject` blocks it.
4. Test a token from another trust domain/cluster outside the configured issuer/keys, confirming signature or issuer rejection.
5. Evaluate the case of a JWT belonging to a deleted Pod whose `exp` has not passed when using JWT auth; do not rely on JWT auth for guaranteed early revocation.

**Acceptance criteria:** failures are classified cleanly into issuer, audience, identity, and policy errors; no secrets/JWTs/Vault tokens appear in logs; projected tokens are re-read after rotation; modifying role config is not assumed to revoke old Vault tokens automatically.

## 13. Self-Check Questions

1. If `iss=https://cluster.example` and `aud=["vault"]`, is anything wrong with them being two different strings?
2. Why can a JWT issued by Kubernetes with the API server's default audience be rejected by a Vault role with `audience=vault`?
3. Why does HashiCorp recommend `disable_iss_validation=true` for Kubernetes auth starting in Vault 1.9, yet that does not make Vault skip TokenReview?
4. Why can the same JWT have different acceptance status under Kubernetes auth vs. JWT auth after its Pod is deleted?
5. With JWT auth on Vault 1.17+, what happens if a JWT contains `aud=["vault"]` while the role omits `bound_audiences`?
6. Why is binding only `bound_subject=system:serviceaccount:apps:payments-api` insufficient if Vault JWT auth trusts multiple Kubernetes clusters with identically named ServiceAccounts?
7. When `VaultTemplate` receives 403 reading KV after a successful login, should you edit `issuer`/`audience`? Which layer should you check first?

## 14. Official Documentation

- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): projected ServiceAccount tokens, `audience`, `--service-account-issuer`, lifetime/rotation, and issuer discovery.
- [Kubernetes — ServiceAccountTokenProjection API](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/): semantics of `audience`, `expirationSeconds`, and `path`.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): TokenReview, issuer changes since Kubernetes 1.21, why `disable_iss_validation` is deprecated, and reviewer token lifecycle.
- [HashiCorp Vault — Kubernetes auth API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes): `auth/kubernetes/config`, `issuer`, `audience`, and role constraints.
- [HashiCorp Vault — JWT/OIDC auth method](https://developer.hashicorp.com/vault/docs/auth/jwt) and [JWT auth API](https://developer.hashicorp.com/vault/api-docs/auth/jwt): `bound_audiences`, key/issuer sources, and claim bindings.
- [HashiCorp Vault — Kubernetes as OIDC provider](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes): issuer discovery setup, JWT auth with ServiceAccounts, and early-revocation limitations.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html), [KubernetesAuthenticationOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthenticationOptions.html), and [JwtAuthenticationOptions builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.JwtAuthenticationOptionsBuilder.html): client APIs using JWT suppliers.
