# Distinguishing the Kubernetes Auth Method from the JWT Auth Method

A Java application in Kubernetes can take the Pod's **ServiceAccount JWT** and log in to HashiCorp Vault via two different auth methods: **Kubernetes auth** or **JWT auth**. The input can be the exact same JWT, yet Vault's verification method, infrastructure dependencies, ability to detect revoked tokens, and role configuration **are not the same**. Therefore, changing `KubernetesAuthentication` to `JwtAuthentication` in Spring Vault is not enough to switch authentication methods.

This lesson belongs to the **Kubernetes and JWT** chapter of the **SPRING_VAULT** module. The overall goal is to use workload identity and authorization policies so Java applications access Vault via `VaultTemplate`—from KV secrets to Transit encryption or PKI—while understanding token and lease lifecycles. Here we focus on **choosing the auth method** and implementing it safely, then verifying with real scenarios.

After this lesson, you will be able to:

1. Distinguish Kubernetes auth's **TokenReview** verification chain from JWT auth's **JWT signature verification via OIDC/JWKS/public keys**.
2. Compare audience, issuer, ServiceAccount/namespace bindings, reviewer requirements, revoked-JWT detection, and network dependencies.
3. Configure the same Java Pod for both Vault role/policy options while activating only **one** auth method at a time.
4. Write Spring Vault configurations using `KubernetesAuthentication` or `JwtAuthentication` while re-reading the projected JWT when the kubelet rotates it.
5. Choose the right approach and diagnose failures at the authentication layer rather than guessing at policy changes.

## 1. Same Input, Different Verifier

Suppose the `orders-api` Pod runs in the `apps` namespace with ServiceAccount `orders-api`. The kubelet issues the Pod a JWT via the Kubernetes TokenRequest API with typical claims:

```json
{
  "iss": "https://issuer.k8s.example.internal",
  "sub": "system:serviceaccount:apps:orders-api",
  "aud": ["vault"],
  "iat": 1764000000,
  "nbf": 1764000000,
  "exp": 1764003600,
  "kubernetes.io": {
    "namespace": "apps",
    "serviceaccount": {"name": "orders-api", "uid": "sa-uid-demo"},
    "pod": {"name": "orders-api-demo", "uid": "pod-uid-demo"}
  }
}
```

This is an **illustrative payload**, not a real token. A JWT is `header.payload.signature`; merely Base64URL-decoding it to inspect the payload does **not** prove signature, issuer, audience, expiration, or valid identity.

| Component | Meaning |
| --- | --- |
| `iss` (*issuer*) | JWT issuer; for modern ServiceAccount tokens, configured by the Kubernetes API server. |
| `sub` (*subject*) | Workload identity, usually `system:serviceaccount:<namespace>:<serviceaccount>`. |
| `aud` (*audience*) | Intended recipient the JWT was issued for, e.g., `vault`. |
| `exp`, `nbf` | Time window during which the JWT is valid. |
| `kubernetes.io` | Metadata about Pod, ServiceAccount, namespace, and UIDs depending on token type/Kubernetes version. |

**Kubernetes auth** asks the **Kubernetes API server** whether the JWT is still accepted, via `TokenReview`. **JWT auth** asks **Vault's internal signature and claim verifier** whether the JWT is valid against the configured trust source/role. Both can issue Vault tokens with identical policies and TTLs, but they verify identity prior to issuing the token in two different ways.

## 2. Two Authentication Flows Side by Side

### Kubernetes Auth: Vault Calls TokenReview

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant App as Spring Vault / Pod
    participant Vault as Vault Kubernetes auth
    participant API as Kubernetes API

    K-->>App: Projected ServiceAccount JWT
    App->>Vault: POST auth/kubernetes/login {role, jwt}
    Vault->>API: TokenReview(JWT, audience) with reviewer credential
    API-->>Vault: Authenticated? SA/namespace/token valid?
    Vault->>Vault: Check Kubernetes role and token policies
    Vault-->>App: Vault token or login error
    App->>Vault: VaultTemplate calls KV / Transit / PKI
```

1. The Pod supplies the JWT mounted onto the filesystem by the kubelet to `KubernetesAuthentication`.
2. Vault calls `TokenReview` on the Kubernetes API, requiring network reachability, TLS verification, and a credential permitted to `create tokenreviews.authentication.k8s.io`.
3. Vault checks the ServiceAccount name, namespace, audience, and role constraints at `auth/kubernetes/role/...`.
4. If valid, Vault issues a **Vault token** with the role's policies and TTL. `VaultTemplate` requests use that Vault token.

The strength is that **Kubernetes confirms the current state of the token/identity**. With a projected JWT bound to a Pod or ServiceAccount, a token can be rejected on a new login once the object is deleted, even before `exp`. Detection depends on Kubernetes TokenReview rules and timing; it does **not** automatically revoke an already-issued Vault token.

### JWT Auth: Vault Verifies Signature and Claims Itself

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant App as Spring Vault / Pod
    participant Vault as Vault JWT auth
    participant Keys as OIDC discovery / JWKS

    K-->>App: Projected ServiceAccount JWT
    App->>Vault: POST auth/jwt/login {role, jwt}
    opt When loading or refreshing trusted keys
        Vault->>Keys: Fetch issuer metadata / signing keys
        Keys-->>Vault: JWKS / public keys / issuer metadata
    end
    Vault->>Vault: Verify signature, issuer, audience, subject, exp
    Vault->>Vault: Check JWT role and token policies
    Vault-->>App: Vault token or login error
    App->>Vault: VaultTemplate calls KV / Transit / PKI
```

1. The Pod still sends the JWT and role name, but to `auth/jwt/login` via `JwtAuthentication`.
2. Vault verifies using **OIDC discovery**, a **JWKS URL**, or **public keys** configured on the JWT auth mount (key source options depend on Vault version).
3. Vault checks claims against the role, typically `bound_audiences`, `bound_subject`, and `bound_claims` as needed.
4. If valid, Vault issues a Vault token. **There is no TokenReview at login time**, so deleting the Pod or revoking the JWT in Kubernetes **does not automatically invalidate the JWT before `exp` from JWT auth's perspective**, absent other supplemental controls.

JWT auth is not "browser OIDC login" in this example. Vault supports both **`jwt`-type roles** (client sends the JWT directly) and **`oidc`-type roles** (typically browser/redirect flows) in the same auth plugin. For a Java workload holding a ServiceAccount JWT, we use **`role_type=jwt`**.

## 3. Comparison Table for Decision-Making

| Criterion | Vault Kubernetes auth | Vault JWT auth using ServiceAccount JWT |
| --- | --- | --- |
| Sample auth mount | `auth/kubernetes` | `auth/jwt` |
| Spring Vault client | `KubernetesAuthentication` | `JwtAuthentication` |
| Login API | `POST /v1/auth/kubernetes/login` | `POST /v1/auth/jwt/login` |
| How token is verified | Kubernetes `TokenReview`, plus Vault role constraints | Signature via trusted key + Vault claims/role |
| Outbound connectivity from Vault | Must reach Kubernetes API **at login**, valid TLS and reviewer | Does not call TokenReview; may need connectivity to issuer/JWKS to fetch/refresh keys |
| Reviewer JWT / Kubernetes RBAC | Typically needs a reviewer ServiceAccount with `system:auth-delegator` | Does not use a reviewer for TokenReview |
| SA/namespace restriction | `bound_service_account_names`, `bound_service_account_namespaces` | `bound_subject` or corresponding `bound_claims`, depending on token |
| Audience | `audience` in Kubernetes auth role | `bound_audiences` in JWT role |
| Issuer | Verified by TokenReview; plugin's extra issuer config deprecated since Vault 1.9 | Vault verifies via OIDC discovery and/or issuer bindings matching key source |
| Revocation of Pod-bound token before `exp` | TokenReview can reject new logins | JWT may be accepted until `exp` if signature and claims remain valid |
| Signing key rotation | Kubernetes API handles verification per cluster configuration | Depends on JWKS/OIDC updates or managed public key rotation |
| Multiple Kubernetes clusters | Typically separate mounts/clusters and TokenReviews | Multiple key sources may be configured depending on plugin support, but trust domains/issuers/claims must be strictly separated |
| After login | Vault token carries its own policy and TTL | **Same**: Vault token carries its own policy and TTL |

**Key technical takeaway:** if verifying live Pod/ServiceAccount state at authentication time is a top priority, Kubernetes auth provides TokenReview. If Vault cannot reach the Kubernetes API but can verify signatures/issuers with trusted keys, JWT auth can work, provided you accept early-revocation trade-offs and keep JWT TTLs short.

## 4. Preparing an Identical JWT Source for Both Options

Separating the **credential source** from the **auth method** makes the examples easy to compare. The following Pod requests a dedicated projected JWT for Vault rather than the default JWT aimed at the Kubernetes API. The `apps` namespace must exist; the image and Vault hostname are placeholders to replace before deployment.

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
            - name: VAULT_AUTH_ROLE
              value: "orders-read"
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

The kubelet requests a JWT for `apps/orders-api` via TokenRequest and mounts it at `/var/run/secrets/vault/jwt`. `audience: vault` appears in the `aud` claim; both roles in the sections below must require the matching value. The kubelet may replace the JWT before expiration. Spring Vault should use a **supplier that re-reads the file at login time**, not cache the JWT at container startup. In particular, do not mount the projected file with `subPath` because such mounts do not receive projected volume token updates.

The difference between the two auth methods **does not lie in the JWT file mounted into the Pod**; it lies in the server configuration and the client authentication class.

## 5. Shared Vault Policy to Illustrate Least Privilege

Both auth methods can be configured to grant the **same policy** to the application. Suppose an operator has a KV v2 mount named `kv` and creates a test secret:

```bash
# Only run enable if the kv mount does not exist yet.
vault secrets enable -path=kv kv-v2

vault kv put -mount=kv apps/orders/config \
  service-mode="sandbox"
```

File `orders-read.hcl`:

```hcl
path "kv/data/apps/orders/config" {
  capabilities = ["read"]
}
```

Load the policy:

```bash
vault policy write orders-read orders-read.hcl
```

`kv/data/apps/orders/config` is the **KV v2** API endpoint. When the application uses `VaultTemplate`, the relative path is `apps/orders/config` on mount `kv`. To use Transit encryption or issue PKI certificates, operators must grant the corresponding capabilities on separate Transit/PKI paths; successful authentication does not grant those permissions automatically.

**Same policy does not mean same identity guarantees.** JWT/SA bindings checked prior to issuing the Vault token still determine who gets to use the `orders-read` policy.

## 6. Option A: Configure Vault Kubernetes Auth

### 6.1. Enable the Mount and Configure TokenReview

In a sandbox without the mount yet:

```bash
vault auth enable -path=kubernetes kubernetes
```

Vault needs access to the Kubernetes API. If Vault runs **in the same Kubernetes cluster** with ServiceAccount `vault-auth` in the `vault` namespace, an operator can grant TokenReview permissions to **Vault's SA**:

```bash
kubectl create clusterrolebinding vault-token-review \
  --clusterrole=system:auth-delegator \
  --serviceaccount=vault:vault-auth
```

This assumes the Vault Pod actually runs with SA `vault/vault-auth` and has local token/CA mounted. Supported Vault versions can use the Pod's reviewer JWT and re-read it after kubelet rotation; local reviewer token re-reading is documented by HashiCorp for **Vault 1.9.3 and later**. Minimal configuration example in this case:

```bash
vault write auth/kubernetes/config \
  kubernetes_host="https://kubernetes.default.svc:443"
```

This is a **sample configuration**, not a command to apply verbatim to production Vault. For Vault outside the cluster, configure `kubernetes_host`, trusted CA, and an appropriate reviewer credential. For Vault inside the cluster without a local SA token, configure according to your setup as well. If no reviewer JWT is supplied and Vault does not use a local token, the plugin may use the **client's JWT** to call TokenReview; then every client may need `system:auth-delegator`, expanding Kubernetes RBAC scope and operational overhead. Usually a dedicated minimal-privilege reviewer identity is preferable.

For new auth mounts from **Vault 1.9** onward, the Kubernetes plugin defaults `disable_iss_validation=true`: because Kubernetes TokenReview already verifies the issuer, the plugin does not need to check the issuer twice. This field along with `issuer` in the plugin are deprecated; older auth mounts may retain prior values. **This does not disable token verification**: TokenReview still checks validity inside Kubernetes.

### 6.2. Kubernetes Role Binding SA Name, Namespace, and Audience

```bash
vault write auth/kubernetes/role/orders-read \
  bound_service_account_names="orders-api" \
  bound_service_account_namespaces="apps" \
  audience="vault" \
  token_policies="orders-read" \
  token_ttl="15m" \
  token_max_ttl="1h"

vault read auth/kubernetes/role/orders-read
```

Vault receives the JWT via `POST auth/kubernetes/login` and checks:

- TokenReview confirms the JWT is genuine, still valid in the cluster, and matches the audience in the review context.
- ServiceAccount name must be `orders-api`.
- Namespace must be `apps`; an SA named `orders-api` in `staging` **cannot** use this role.
- Role requires audience `vault` matching the JWT.
- After login, the Vault token carries only `orders-read` plus any default/identity policies attached by Vault configuration; policy assignment must be controlled server-side.

Do not grant Kubernetes `get secrets` permissions to a Pod merely to log in to Vault. Reading secrets in Vault is governed by Vault policies, **unrelated to Kubernetes RBAC for reading Kubernetes Secrets**.

## 7. Option B: Configure Vault JWT Auth with Kubernetes as OIDC Issuer

### 7.1. Choose a Trust Source for Signature Verification

When using JWT auth, Vault needs public keys and trusted metadata. Common options:

| Verification source | Suitable when | Operational responsibility |
| --- | --- | --- |
| `oidc_discovery_url` | Kubernetes issuer serves OIDC discovery/JWKS and Vault can reach it. | Trust TLS CA, issuer metadata, and fetching/refreshing signing keys. |
| `jwks_url` | A trusted JWKS endpoint exists without full OIDC discovery. | Configure appropriate issuer/claim constraints and monitor key rotation. |
| `jwt_validation_pubkeys` | Vault cannot reach discovery/JWKS at runtime, but operators have valid public keys. | Update keys when Kubernetes rotates signing keys so they do not expire. |

A JWT auth mount must have an appropriate verification source configured. Some newer Vault versions support multiple JWKS pairs, yet you still must not skip isolating issuers/trust domains across clusters.

Inspect the cluster's issuer via the discovery API (returns only public metadata, does not read any Pod JWT):

```bash
kubectl get --raw /.well-known/openid-configuration
```

Example public metadata may contain:

```json
{
  "issuer": "https://issuer.k8s.example.internal",
  "jwks_uri": "https://issuer.k8s.example.internal/openid/v1/jwks"
}
```

The URL above is only an **example** and must be replaced with the real URL reachable and TLS-verified from where Vault runs. Configure a separate JWT mount:

```bash
vault auth enable -path=jwt jwt

vault write auth/jwt/config \
  oidc_discovery_url="https://issuer.k8s.example.internal"
```

In real environments, Vault may need `oidc_discovery_ca_pem` and network configuration to reach OIDC discovery/JWKS endpoints from inside or outside the cluster. Do not expose the Kubernetes API publicly just to deploy JWT auth; evaluate publishing discovery endpoints under your organization's security model. Nor should you reuse another cluster's URL simply because ServiceAccounts share the same name.

**Reviewer difference:** `auth/jwt/config` does not need `token_reviewer_jwt` or `system:auth-delegator`, because Vault does not send the JWT to TokenReview during login. However, if Vault must fetch/update JWKS over the network, connectivity errors to the key endpoint can still disrupt JWT authentication.

### 7.2. JWT Role Binding Subject and Audience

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

Compared with the Kubernetes role:

| Kubernetes auth field | JWT auth field / equivalent expression |
| --- | --- |
| `bound_service_account_names="orders-api"` | `bound_subject="system:serviceaccount:apps:orders-api"` (or strict `bound_claims`). |
| `bound_service_account_namespaces="apps"` | Namespace is encoded in the subject in this example; must be explicitly bound when designing the JWT role. |
| `audience="vault"` | `bound_audiences="vault"`. |
| `token_policies="orders-read"` | `token_policies="orders-read"`. |
| TokenReview and reviewer | Verifies signature/issuer/claims via OIDC/JWKS/public keys. |

Starting in **Vault 1.17**, `jwt`-type roles must declare `bound_audiences` matching **at least one value** in the `aud` claim if the JWT carries that claim; with projected ServiceAccount JWTs, this is normally the case. Do not change `audience` to `bound_audiences` in the **Pod**: the Pod still declares `serviceAccountToken.audience`; only Vault's role syntax differs.

`user_claim="sub"` determines the JWT auth identity alias. `bound_subject` restricts which subject may use the role. Identical SA names and namespaces can appear across **multiple clusters**; therefore you must control issuers, signing keys, and separate auth mounts/trust domains to avoid cross-cluster identity confusion.

Do not copy `bound_service_account_names` or `bound_service_account_namespaces` from a Kubernetes role into a JWT role: JWT auth does not interpret them as equivalent fields. Conversely, `bound_claims` in JWT auth does not automatically act as a Kubernetes auth namespace selector either.

## 8. Spring Vault: Two Mutually Exclusive Java Configurations

For Spring Vault core, both approaches require `ClientAuthentication` and `VaultClient`. With **Spring Vault 4.1.x**, constructors taking `VaultClient` are supported for both `KubernetesAuthentication` and `JwtAuthentication`. Spring Vault 3.x may use different overloads per that version's API.

### 8.1. When Choosing Kubernetes Auth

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

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
            KubernetesAuthenticationOptions.builder()
                .path("kubernetes")
                .role("orders-read")
                .jwtSupplier(new KubernetesServiceAccountTokenFile(
                    "/var/run/secrets/vault/jwt"))
                .build();

        return new KubernetesAuthentication(options, vaultClient());
    }
}
```

The login endpoint is `auth/kubernetes/login`. `path("kubernetes")` is Vault's **auth mount name**, not a Kubernetes namespace. Spring Vault sends only the role and JWT; Vault/Kubernetes enforce constraints server-side.

### 8.2. When Choosing JWT Auth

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

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
            .path("jwt")
            .role("orders-jwt-read")
            .jwtSupplier(new KubernetesServiceAccountTokenFile(
                "/var/run/secrets/vault/jwt"))
            .build();

        return new JwtAuthentication(options, vaultClient());
    }
}
```

The login endpoint is `auth/jwt/login`. `VaultKubernetesConfig` and `VaultJwtConfig` are **two alternatives**; do not activate both simultaneously in the same application by keeping both `@Configuration` classes. Pick one matching the deployed server role; having multiple configurations define `VaultTemplate`, `SessionManager`, or `ClientAuthentication` can cause bean ambiguity.

**Common best practice to keep:** `KubernetesServiceAccountTokenFile` reads the projected token from the filesystem **when credentials are needed**, allowing re-logins to use the new JWT after kubelet rotation. Do not use `JwtAuthenticationOptions.jwt(jwtAtStartup)` or `jwtSupplier(() -> jwtAtStartup)` if the JWT is read only once: re-login after JWT expiration will fail. Also never put JWTs in logs, static environment variables, or resources packaged into the JAR.

### 8.3. VaultTemplate Code Does Not Change When Switching Auth Methods

After authentication, both supply a Vault token to the session manager. Business code using `VaultOperations` can stay unchanged:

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

    public String serviceMode() {
        Versioned<Map<String, Object>> version =
            vault.opsForVersionedKeyValue("kv").get("apps/orders/config");

        if (version == null || version.getData() == null) {
            throw new IllegalStateException("Missing Vault configuration");
        }
        Object mode = version.getData().get("service-mode");
        if (!(mode instanceof String)) {
            throw new IllegalStateException("Missing service-mode");
        }
        return (String) mode;
    }
}
```

The application reads KV v2 via the `kv` mount; Vault policy governs access to `kv/data/apps/orders/config`. Similarly, using Transit or PKI requires separate endpoint policies. **Never** send the ServiceAccount JWT in the `X-Vault-Token` header: that header takes the **Vault token** issued from login.

## 9. Trust Boundaries and Token Lifecycle

### Two Token Types Have Two Lifetimes

| Subject | Issuer | Who refreshes / manages? | Impact upon expiration |
| --- | --- | --- | --- |
| **Kubernetes ServiceAccount JWT** | Kubernetes TokenRequest API | Kubelet updates the projected file; Spring Vault re-reads when login is needed | A new Vault login cannot use an expired JWT. |
| **Vault client token** | Vault, after login | Spring Vault session manager can renew/re-login depending on token renewability | `VaultTemplate` cannot call APIs if the Vault session expires and has not re-authenticated. |
| **Secret lease** | Vault secrets engine, if operation creates a lease | Lease manager/application and Vault engine | Dynamic credentials/certificates can expire or be revoked independently. |

Kubelet JWT rotation **does not automatically trigger a new Vault login**, and deleting a Pod **does not automatically revoke already-issued Vault tokens**. To limit credential-exposure blast radius, both auth methods require least-privilege policies, reasonable Vault token TTLs, and revocation procedures during incident response.

### Deleting a Pod Before the JWT Expires

```text
Time T0: Kubernetes issues a JWT for Pod A, exp=T0+1 hour.
Time T1: Pod A is deleted before exp.
Time T2: Someone attempts to reuse JWT A to log in to Vault.

Kubernetes auth:
  Vault calls TokenReview. Kubernetes can reject the Pod-bound JWT
  because Pod A is no longer valid.

JWT auth:
  Vault does not call TokenReview. If signature/issuer/aud/sub/exp still match,
  JWT A may continue to be accepted until exp.

In both cases:
  The Vault token issued at T0 has its own TTL/revocation; it must be handled independently.
```

This is a major reason to use **short-lived JWTs** if choosing JWT auth. Do not rely on deleting a ServiceAccount or Pod as an instant revocation mechanism for tokens already issued via JWT auth.

### In Multi-Cluster Environments

With Kubernetes auth, verification goes through a specific cluster's TokenReview; therefore each auth mount should be bound to the intended Kubernetes API/trust domain. With JWT auth, a role using `sub=system:serviceaccount:apps:orders-api` can encounter the exact same subject string across multiple clusters. If a key source or auth mount is shared, enforce strict issuer and bound claims or separate mounts. Avoid binding only `sub` and assuming it is globally unique.

## 10. Choosing an Auth Method by Real-World Scenario

| Scenario | Consider choosing | Rationale and conditions |
| --- | --- | --- |
| Vault has stable network connectivity to Kubernetes API and wants live SA/Pod status checks on every login | **Kubernetes auth** | TokenReview checks the JWT against live Kubernetes state; requires reviewer RBAC, TLS, and reviewer credential operations. |
| Vault is outside the cluster, cannot call Kubernetes TokenReview, but can reach issuer/JWKS | **JWT auth** | No TokenReview needed; requires strict issuer, signature keys, bound claims, and short JWT TTLs. |
| Network to Kubernetes API drops briefly while Vault already caches valid signing keys | **JWT auth can reduce login-time dependency** | Not completely offline; discovery/JWKS refreshes and key rotation remain operational dependencies. |
| Need to reduce risk of Pod-bound JWT reuse after Pod deletion | **Kubernetes auth** | TokenReview can detect tokens invalidated before `exp`; already-issued Vault tokens still need TTL limits/revocation. |
| Multiple Kubernetes clusters share identical SA names | **Design trust domains before choosing** | JWT auth must isolate issuers/keys/claims; Kubernetes auth binds respective cluster APIs and roles. |
| Java app already uses `VaultTemplate` to read KV | **Either** | Business code stays unchanged; auth config/mount/role must be switched together. |

There is no single right choice for every system. **The decisive difference is who verifies the JWT and handles revocation state**; only after that come network, RBAC, issuer/JWKS, and signing key operations.

## 11. Common Mistakes When Switching from Kubernetes Auth to JWT Auth

1. **Changing only the Java class while keeping the old auth mount:** `JwtAuthentication` sends to `auth/jwt/login`, which fails if Vault only has `auth/kubernetes` enabled.
2. **Changing only the role name without creating a JWT role:** JWT roles use `bound_audiences`, `user_claim`, and `bound_subject`, unlike Kubernetes roles with `audience` and `bound_service_account_*`.
3. **Confusing `jwt` role type with `oidc` role type:** when Java sends an SA JWT directly, you need `role_type=jwt`, not a browser redirect for OIDC login.
4. **Failing to configure a trusted signing key source:** JWT auth requires verifying signatures via issuer/JWKS/public keys; there is no TokenReview fallback.
5. **Checking only subject while ignoring issuer:** multiple clusters can share the same subject; signing/trust sources and issuers must be constrained accordingly.
6. **Omitting `bound_audiences`:** Vault 1.17+ requires JWT roles to declare matching audiences whenever the JWT contains an `aud` claim.
7. **Assuming Pod deletion revokes the JWT in JWT auth:** valid signatures and `exp` may allow the JWT to keep logging in until expiration.
8. **Caching the JWT at startup:** projected tokens are rotated by the kubelet; subsequent logins must re-read the file.
9. **Conflating TTLs:** ServiceAccount JWT, Vault token, and secret lease TTLs are independent.
10. **Editing Vault policy when login fails:** errors at `auth/.../login` require checking the auth method and role/credentials first; KV policy is evaluated only after a Vault token is issued.

## 12. Test Matrix for Both Auth Methods

For a fair test, use the same Pod with a genuine Kubernetes JWT and audience `vault`, and the same `orders-read` policy, against both configured auth mounts/roles. Run in a **sandbox**; do not use fake-payload JWTs to infer logic, as fake tokens fail signature verification immediately.

| Test case | Kubernetes auth | JWT auth |
| --- | --- | --- |
| SA `apps/orders-api`, audience `vault`, unexpired token | Login succeeds if TokenReview and role are valid | Login succeeds if issuer/keys and role are valid |
| SA `staging/orders-api` | Rejected due to bound namespace | Rejected due to different `bound_subject` |
| SA `apps/other-api` | Rejected due to bound SA name | Rejected due to different `bound_subject` |
| JWT with audience `other-service` | Rejected due to `audience` mismatch | Rejected due to `bound_audiences` mismatch |
| JWT past `exp` | Rejected | Rejected |
| JWT of deleted Pod before `exp` | TokenReview may reject | May be accepted until `exp` |
| Vault loses TokenReview permission | New logins fail | Not directly affected by TokenReview RBAC |
| JWKS signing key rotates before Vault updates key source | Kubernetes API follows cluster key config | JWT login may fail due to untrusted key |
| Login succeeds, KV path outside policy | 403 at Vault KV | 403 at Vault KV |

### Controlled Lab Procedure

1. **Setup:** prepare the `orders-read` policy, role `orders-read` at `auth/kubernetes`, role `orders-jwt-read` at `auth/jwt`, a reviewer for Kubernetes auth, and issuer/JWKS for JWT auth.
2. **Positive test:** run `apps/orders-api` with JWT `aud=vault`. Select one Java configuration; confirm login succeeds and `kv/apps/orders/config` is readable.
3. **Negative test namespace/name:** change the test Pod's SA or namespace while keeping the audience. Both options must reject login per role constraints.
4. **Negative test audience:** change the projected token's `audience` to `other-service` and roll out a new Pod; confirm both reject.
5. **Revocation behavior:** in the sandbox only, delete the Pod that produced the JWT before `exp`; attempt a re-login under your environment's safety rules to observe the difference between TokenReview and signature verification. Never output JWTs to logs or tickets.
6. **Network fault:** simulate Vault being unable to reach the Kubernetes API to observe Kubernetes auth; separately for JWT auth, test a controlled JWKS/issuer outage or signing key rotation.
7. **Policy check:** with a valid login, attempt to write to a path granted only `read`; both must receive `permission denied` from the Vault API.
8. **Rotation check:** let the kubelet replace the projected JWT; when Spring Vault needs to re-login, the supplier reads the updated file rather than holding onto the startup JWT.

When evaluating results, record the **failing endpoint**: `auth/kubernetes/login`, `auth/jwt/login`, or `kv/data/...`. Do not treat a generic 403 as sufficient evidence of a wrong Vault policy.

## 13. Troubleshooting and Operational Observability

| Symptom | Layer to inspect |
| --- | --- |
| `auth/kubernetes/login` returns 403 | Reviewer/TokenReview, bound namespace/name, audience, expired JWT, CA or network to Kubernetes API. |
| `auth/jwt/login` reports signature error / unknown key | Misconfigured OIDC/JWKS/public keys, or Kubernetes rotated its signing key. |
| `auth/jwt/login` reports issuer error | Discovery issuer URL or issuer/claim binding mismatch; distinguish JWT issuer from TLS CA. |
| `auth/jwt/login` reports audience mismatch | `bound_audiences` does not match `aud`; remember Vault 1.17+ requirements. |
| Login fails after one hour of uptime | JWT cached at startup, projected volume mounted via `subPath`, static reviewer JWT expired, or session re-login failed to read new token. |
| Both methods log in fine, `VaultTemplate` gets 403 reading KV | Policy lacks `read` on `kv/data/apps/orders/config`; the auth method already succeeded. |
| One cluster logs in, another does not | Issuer/keys/trust domain, per-cluster TokenReview endpoint, subject/role, audience. |

Safe inspection commands:

```bash
# Check the running Pod's SA identity (without reading the JWT).
kubectl -n apps get pod -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName

# View only Pod mounts and events, without printing token contents.
kubectl -n apps describe pod <pod-name>

# Inspect Vault configuration with appropriate admin/read permissions.
vault auth list
vault read auth/kubernetes/role/orders-read
vault read auth/jwt/role/orders-jwt-read
vault read auth/kubernetes/config
vault read auth/jwt/config

# View the public issuer published by the cluster.
kubectl get --raw /.well-known/openid-configuration
```

Commands reading `auth/jwt/...` apply only when the JWT auth mount exists. Inside the Pod, check whether the JWT file **exists/is readable** via `test -r /var/run/secrets/vault/jwt`; do not print the JWT value. Metrics should focus on login successes/failures per mount, failure causes, latencies, retries, Vault token TTL/renewals, and TokenReview or JWKS connectivity status; never store JWTs, Vault tokens, or KV values in logs.

## 14. Self-Assessment Questions

1. If Vault JWT auth already verified the JWT's signature and `exp`, why can a deleted Pod still log in?
2. Why does Kubernetes auth need a reviewer token and `TokenReview`, whereas JWT auth does not?
3. Given the same JWT with `aud=["vault"]`, what is the difference between `audience="vault"` on a Kubernetes role and `bound_audiences="vault"` on a JWT role?
4. If Vault outside the cluster cannot call the Kubernetes API, under what conditions should JWT auth be considered? How must signing keys be kept up to date?
5. Why must `user_claim="sub"` and `bound_subject` be paired with an issuer/key trust domain when multiple clusters have identically named ServiceAccounts?
6. If `VaultTemplate` still reads KV after the kubelet replaces the JWT without a new login occurring, is that necessarily a bug?
7. Why can switching from `KubernetesAuthentication` to `JwtAuthentication` not be done by changing a single line of Java?
8. Why can `bound_audiences` be mandatory when using Vault 1.17+?

## 15. Official Documentation

- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): TokenReview, reviewer tokens, issuer validation, short-lived ServiceAccount JWTs, and local reviewer re-reading behavior.
- [HashiCorp Vault — Kubernetes auth API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes): `auth/kubernetes/config`, role constraints, and `audience`.
- [HashiCorp Vault — JWT/OIDC auth](https://developer.hashicorp.com/vault/docs/auth/jwt): signature verification sources, `role_type=jwt`, `bound_audiences`, and claim bindings.
- [HashiCorp Vault — JWT auth API](https://developer.hashicorp.com/vault/api-docs/auth/jwt): `bound_subject`, `bound_claims`, `user_claim`, `bound_audiences`.
- [HashiCorp Vault — Use Kubernetes for OIDC authentication](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes): setting up Kubernetes as issuer, discovery/public keys, and pre-`exp` revocation limits.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `KubernetesAuthentication` and `JwtAuthentication` implementing `ClientAuthentication`.
- [Spring Vault — JwtAuthenticationOptions builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.JwtAuthenticationOptionsBuilder.html): `path`, `role`, and `jwtSupplier`.
- [Spring Vault — KubernetesAuthentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthentication.html) and [JwtAuthentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthentication.html): client constructors as of Spring Vault 4.1.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): TokenRequest, projected ServiceAccount JWTs, audience, and rotation.
