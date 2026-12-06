# JWKS, Public Keys, and Identity Verification Sources on the Vault Side

A JWT can claim that it belongs to ServiceAccount `apps/orders-api`, carries audience `vault`, and is not expired. Yet **who proves the JWT contents were genuinely issued by Kubernetes and have not been tampered with?** With the **Vault JWT/OIDC auth method**, the answer lies in the **digital signature**, **public keys fetched from a trusted source**, the **issuer**, and **role claim constraints**. Vault cannot simply decode a JWT and trust the `sub` field.

In the **Kubernetes and JWT** chapter of the **SPRING_VAULT** module, this lesson dives into **JWKS (JSON Web Key Set)**, how Vault locates public keys to verify JWTs, and how to select a trust source. After authentication, Spring Vault receives a **Vault token** so `VaultTemplate` can access KV secrets, Transit encryption, and PKI according to policy. The lifecycles of the input JWT, Vault token, and secret lease remain three separate mechanisms.

After this lesson, you will be able to:

1. Explain the roles of the JWT signature, `kid`, `alg`, JWK, and JWKS; distinguish public keys from private signing keys.
2. Trace the path from the Kubernetes **ServiceAccount issuer** to OIDC discovery, `jwks_uri`, and Vault's signature verifier.
3. Distinguish four verification configuration options in Vault JWT auth: **OIDC discovery**, **JWKS URL**, **static public keys**, and **JWKS pairs**.
4. Configure `bound_issuer`, `bound_audiences`, `bound_subject`, and `jwt_supported_algs`, and understand multi-cluster trust boundaries.
5. Connect Spring Vault `JwtAuthentication` using a supplier that reads fresh JWTs, then use `VaultTemplate` with a least-privilege policy.
6. Plan signing key rotation, diagnose key/issuer/audience failures, and design integration tests.

## 1. How Is a JWT Signed and Verified?

A JWS-formatted **JSON Web Token** usually has three dot-separated parts:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

The header specifies the signing algorithm and may contain `kid` (key ID). The payload holds claims such as `iss`, `sub`, `aud`, `iat`, `nbf`, and `exp`. With asymmetric algorithms, the signature is created using the **issuer's private key**; Vault uses a **trusted public key** to verify the signature over the first two parts.

Illustrative example (not a real JWT; timestamps are sample data only):

```json
{
  "header": {
    "typ": "JWT",
    "alg": "RS256",
    "kid": "k8s-signing-key-2026-11"
  },
  "payload": {
    "iss": "https://issuer.k8s.example.internal",
    "sub": "system:serviceaccount:apps:orders-api",
    "aud": ["vault"],
    "iat": 1764000000,
    "nbf": 1764000000,
    "exp": 1764003600
  }
}
```

| Field | What is it for? | What must not be inferred |
| --- | --- | --- |
| `alg` | Describes the signature algorithm, e.g., `RS256` or `ES256`. | Never accept arbitrary algorithms just because the JWT declares them. |
| `kid` | Hint for selecting a public key in a JWKS. | Does not prove identity, is not a secret, and does not prove the signature on its own. |
| `iss` | Issuer claiming to have issued the token. | A matching-looking `iss` string is insufficient if signature and key source have not been verified. |
| `sub` | Token subject, e.g., a ServiceAccount. | Does not automatically grant Vault KV or PKI permissions. |
| `aud` | Intended recipient, e.g., `vault`. | A valid signature does not mean the JWT was issued for use at Vault. |
| `exp`, `nbf` | Time window during which the token is valid. | An unexpired token can still be rejected due to issuer, audience, or role. |

With RSA/ECDSA, the issuer **keeps the private key secret** and can publish the **public key** without exposing JWT signing authority. Vault must fetch public keys from a source **configured by an operator** and verify the connection to that source with proper TLS/CA; never use arbitrary URLs specified inside a sender's JWT.

```mermaid
flowchart LR
    A["Kubernetes holds private signing key"] --> B["Signs ServiceAccount JWT"]
    A --> C["Publishes public key via JWKS"]
    B --> D["JWT has kid/alg header and claims"]
    D --> E["Spring Vault sends JWT to auth/jwt/login"]
    C --> F["Vault fetches JWKS from trusted source"]
    E --> G["Vault verifies signature"]
    F --> G
    G --> H{"Issuer, audience, subject, TTL, role match?"}
    H -->|Yes| I["Issue Vault token with policy"]
    H -->|No| J["Reject login"]
```

**Decoding is not verification.** Anyone can craft a JWT-shaped payload containing `sub=system:serviceaccount:apps:orders-api`. Only when the signature is checked with a trusted key and claims satisfy role constraints does Vault have grounds to issue a Vault token.

## 2. JWK, JWKS, and the Meaning of `kid`

A **JWK (JSON Web Key)** is a JSON representation of a key. A **JWKS (JSON Web Key Set)** is a JSON object with a `keys` array containing one or more JWKs. An RSA public JWK typically has this structure:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "k8s-signing-key-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "DEMO_BASE64URL_MODULUS_NOT_A_REAL_KEY",
      "e": "AQAB"
    }
  ]
}
```

This is an **illustrative schema**: the `n` field is not a valid modulus for signature verification.

| JWK Field | Interpretation |
| --- | --- |
| `kty` | Key type, e.g., `RSA` or `EC`. |
| `kid` | Key identifier within the key set; the JWT header may carry the same `kid`. |
| `use` | Intended usage, e.g., `sig` for signature verification. |
| `alg` | Associated algorithm if advertised. |
| `n`, `e` | RSA public modulus and exponent encoded as Base64URL. |
| `crv`, `x`, `y` | EC public key parameters, depending on the algorithm. |

**`kid` only helps locate candidate keys.** Even if `kid` matches, Vault still must perform real cryptographic signature verification. Key selection when a set has multiple keys, lacks `kid`, or has duplicate IDs depends on the verification library; never base a security rule solely on `kid`.

A JWKS can be public because it holds **public keys**, yet **the integrity of the JWKS source** is a security boundary. If an attacker controls the JWKS endpoint Vault trusts, they can swap in their own key and sign forged JWTs with their private key. Protecting TLS, DNS, CA, and issuer admin privileges is just as critical as checking `sub`/`aud`.

Never use `jku`, `x5u`, or an arbitrary URL inside a JWT header as a dynamic JWKS URL. Vault must verify using **operator-configured endpoints or public keys**, isolated from data controlled by the JWT sender.

## 3. Where Does Kubernetes Publish Issuer and JWKS?

The Kubernetes API server issues ServiceAccount JWTs based on `--service-account-issuer` and the cluster's signing key. When the issuer supports OIDC discovery, Kubernetes publishes metadata and public keys at common endpoints:

```text
GET /.well-known/openid-configuration
GET /openid/v1/jwks
```

In a cluster where you have permission to access the discovery API, you can inspect **public metadata** without reading any Pod JWT:

```bash
kubectl get --raw /.well-known/openid-configuration
kubectl get --raw /openid/v1/jwks
```

Example trimmed discovery document:

```json
{
  "issuer": "https://issuer.k8s.example.internal",
  "jwks_uri": "https://issuer.k8s.example.internal/openid/v1/jwks"
}
```

The URLs above are **examples only**; issuer, JWKS path, algorithms, and reachability vary by cluster configuration. Kubernetes describes these endpoints as **OIDC compatible**, without guaranteeing every feature of a general-purpose OIDC provider.

Terms to distinguish:

- **`iss` claim** in the JWT: issuer identifier asserted by Kubernetes.
- **`issuer` field** in discovery metadata: issuer identifier checked by the OIDC mechanism.
- **`jwks_uri`**: address serving the issuer's public keys.
- **`--service-account-jwks-uri`**: Kubernetes flag that can override the JWKS URI advertised in discovery.
- **Kubernetes API host**: may differ from the issuer/JWKS hostname accessed by Vault.

`https://kubernetes.default.svc` may be reachable from **inside** the cluster, while the issuer/JWKS URL may only be served **outside** the cluster or vice versa. That `kubectl get --raw` works on an admin laptop does not prove Vault can reach that URL too; check networking **from where Vault runs**.

## 4. Four Signature Verification Sources in Vault JWT Auth

Vault has a **JWT/OIDC auth method** accepting client-supplied JWTs. Operators choose the key/metadata source in **`auth/jwt/config`**; the Spring Vault application does not pick public keys itself or alter server configuration.

| Option | Configuration fields | Strengths | Responsibilities / limits |
| --- | --- | --- | --- |
| **OIDC discovery** | `oidc_discovery_url`, optional `oidc_discovery_ca_pem` | Vault discovers issuer metadata and JWKS automatically and enforces related OIDC checks. | Discovery URL/TLS must be accurate and reachable. |
| **JWKS URL** | `jwks_url`, optional `jwks_ca_pem` | Points directly to the public key source. | Must bind issuer/claims explicitly and monitor fetches/rotation. |
| **Static public keys** | `jwt_validation_pubkeys` | No need to fetch JWKS during authentication. | Operators must update keys whenever signing keys rotate. |
| **JWKS pairs** | `jwks_pairs` where supported | Can try multiple configured JWKS/CA sources. | Expands trust domain; cannot be combined with `bound_issuer`. |

**Do not mix options arbitrarily.** Vault documentation requires one consistent verification method per auth mount: `oidc_discovery_url`, `jwks_url`, and `jwt_validation_pubkeys` are mutually exclusive. `jwks_pairs` is a separate option with API compatibility constraints. If two issuers need different policies, separating auth mounts is usually easier to control.

### Option A — OIDC Discovery

Suppose the cluster has issuer `https://issuer.k8s.example.internal` and Vault can reach discovery/JWKS over valid TLS. In a sandbox where JWT auth is not yet enabled:

```bash
vault auth enable -path=jwt jwt

vault write auth/jwt/config \
  oidc_discovery_url="https://issuer.k8s.example.internal" \
  jwt_supported_algs="RS256"
```

`oidc_discovery_url` is the **base URL**; do not manually append `/.well-known/openid-configuration` to the value. Vault retrieves metadata including the issuer and `jwks_uri`. `RS256` is only an example if the real issuer uses that algorithm; check your cluster's signing algorithm before setting an allowlist. With an internal CA, configure `oidc_discovery_ca_pem` appropriately instead of disabling TLS verification.

### Option B — Direct JWKS URL

If you know the trusted public keys endpoint and want to use it directly:

```bash
# ALTERNATIVE option for the same auth mount.
# Do not run alongside the discovery configuration above without deliberately switching sources.
vault write auth/jwt/config \
  jwks_url="https://issuer.k8s.example.internal/openid/v1/jwks" \
  bound_issuer="https://issuer.k8s.example.internal" \
  jwt_supported_algs="RS256"
```

Vault verifies signatures using keys downloaded from this URL. `bound_issuer` constrains the `iss` claim when OIDC discovery is not providing issuer context automatically; it restricts acceptance to JWTs from the expected issuer. It must match the `iss` value **exactly**, including scheme, hostname, and URL trailing characters. If JWKS uses an internal CA, operators configure `jwks_ca_pem`.

The trusted CA for the **Spring → Vault** connection and the CA for **Vault → JWKS** are two separate configurations. Do not alter Vault's HTTPS CA to fix a server-side JWKS TLS error.

### Option C — Static Public Keys

If Vault cannot fetch JWKS at runtime, operators can supply valid public keys in PEM format. **Illustrative** example:

```bash
# Hypothetical PEM file produced by key governance and verified
# from a trusted JWKS/issuer before use.
vault write auth/jwt/config \
  jwt_validation_pubkeys=@issuer-public-keys.pem \
  bound_issuer="https://issuer.k8s.example.internal" \
  jwt_supported_algs="RS256"
```

`issuer-public-keys.pem` is a **placeholder for a real public key PEM**, not a file created in this lesson. For multiple keys, configure a list in `jwt_validation_pubkeys` per the Vault API. Never put Kubernetes' **private signing key** into Vault or the application JAR; Vault only needs the public key.

Static public keys must be updated **before** the issuer starts signing with a new key. If you remove the old key too early, older unexpired JWTs can be rejected. JWKS/OIDC reduces manual key updates, yet still requires monitoring caching and connectivity.

### Option D — JWKS Pairs and Multiple Clusters

`jwks_pairs` accepts a list of JWKS URLs with optional CAs (on supported versions/plugins). Vault API documentation specifies that **`bound_issuer` cannot be used together with `jwks_pairs`**; `jwks_pairs` also cannot be combined with `jwks_url`/`jwks_ca_pem`. When trusting multiple issuers, if two clusters share the same subject, a shared config can easily expand the trust scope unexpectedly.

Example of an organization with two clusters sharing the `apps/orders-api` ServiceAccount name:

```text
auth/jwt-prod/     -> issuer / signing keys of production Kubernetes
auth/jwt-staging/  -> issuer / signing keys of staging Kubernetes
```

Each auth mount has its own roles, policies, and audit logs, and Java sets `JwtAuthenticationOptions.path(...)` to the right mount. If `jwks_pairs` is genuinely used, build additional claim constraints and assess the risk of trusting multiple signing authorities.

## 5. A Valid Public Key Is Not Enough: Vault Must Check Role and Claims

Signature verification proves the JWT was signed by the private key matching the trusted public key set and that header/payload were not altered. It **does not decide on its own** which Vault policies a token may receive.

Suppose Kubernetes issues a JWT:

```text
iss = https://issuer.k8s.example.internal
sub = system:serviceaccount:apps:orders-api
aud = ["vault"]
exp = timestamp in the future
```

An operator creates the role:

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

| Check | Where does it happen? | Consequence |
| --- | --- | --- |
| **Signature** | Vault JWT auth with keys from `auth/jwt/config`. | Forged JWTs or untrusted keys are rejected. |
| **Issuer** | OIDC discovery or `bound_issuer` depending on key source. | Rejects JWTs from out-of-scope issuers. |
| **Algorithm** | JWT `alg` and `jwt_supported_algs`. | Only operator-allowed algorithms are accepted. |
| **Audience** | Role's `bound_audiences`. | JWTs issued for other services cannot log in to Vault. |
| **Subject** | Role's `bound_subject`/`bound_claims`. | Only matching workloads can use the role. |
| **Time window** | JWT `exp` and `nbf`. | Expired or not-yet-valid JWTs are rejected. |
| **Vault policy** | Role's `token_policies`. | Issued tokens carry only Vault-configured permissions. |

Starting in **Vault 1.17**, whenever a JWT carries an `aud` claim, a `jwt`-type role must have `bound_audiences` matching **at least one** `aud` value. This is the normal case for projected ServiceAccount tokens. `aud=["vault"]` does not match `bound_audiences=["kubernetes"]`; matching uses exact string comparison.

`user_claim="sub"` determines the Vault Identity alias. It does not replace `bound_subject` or bound claims for deciding who may log in. If multiple clusters share the same `sub`, ensure issuers, signing keys, and auth mounts map to the proper trust domains.

## 6. Example from Kubernetes Pod to VaultTemplate

### 6.1. Pod with a ServiceAccount JWT Dedicated to Vault

The `apps` namespace must exist, and the application image is a placeholder:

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
        - name: orders-api
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: VAULT_URI
              value: "https://vault.vault.svc:8200"
            - name: VAULT_JWT_ROLE
              value: "orders-jwt-read"
            - name: VAULT_JWT_FILE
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

The kubelet requests a JWT via the TokenRequest API, mounts it at `/var/run/secrets/vault/jwt`, and refreshes it before expiration. `expirationSeconds: 3600` is only the **requested TTL**; actual lifetime depends on the API server. Mount the **entire directory**, avoiding `subPath` because that mount does not receive projected token updates.

The JWT carries the issuer of the **cluster running the Pod**; Vault must trust that key source and issuer. `audience: vault` must match `bound_audiences="vault"`, yet is not enough if signature, issuer, or subject is wrong.

### 6.2. Create a Secret and Least-Privilege Vault Policy

Assume Vault has a KV v2 mount named `kv`:

```bash
# Only run enable when no kv/ mount exists yet in the sandbox.
vault secrets enable -path=kv kv-v2

vault kv put -mount=kv apps/orders/config \
  mode="sandbox"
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

`kv/data/apps/orders/config` is the KV v2 API path. Java code uses the relative path `apps/orders/config` on mount `kv`. If Transit or PKI is needed, operators grant corresponding policies; proper identity authentication does not automatically grant encryption or certificate-issuance permissions.

### 6.3. Connect Spring Vault Using a JWT Supplier

Spring Vault **4.1.x** example with dependency `org.springframework.vault:spring-vault-core` managed by a BOM/dependency management:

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

    @Value("${VAULT_JWT_ROLE:orders-jwt-read}")
    private String vaultRole;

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
            .role(vaultRole)
            .jwtSupplier(new KubernetesServiceAccountTokenFile(jwtFile))
            .build();

        return new JwtAuthentication(options, vaultClient());
    }
}
```

`path("jwt")` is the **Vault auth mount name**, not the JWT file. `KubernetesServiceAccountTokenFile(jwtFile)` provides the current value when Spring Vault needs a new login. Do not use `jwt(jwtAtBoot)` with a once-read JWT for long-running workloads. `vaultClient()` in this constructor applies to Spring Vault 4.1.x; check the version-specific API if the project uses 3.x or 4.0.

Reading KV v2:

```java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
public class OrderSettings {
    private final VaultOperations vault;

    public OrderSettings(VaultOperations vault) {
        this.vault = vault;
    }

    public String mode() {
        Versioned<Map<String, Object>> result =
            vault.opsForVersionedKeyValue("kv").get("apps/orders/config");
        if (result == null || result.getData() == null) {
            throw new IllegalStateException("Vault KV setting not found");
        }
        Object value = result.getData().get("mode");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Invalid Vault KV setting");
        }
        return (String) value;
    }
}
```

`JwtAuthentication` sends the JWT to Vault and receives a **Vault client token**. The session manager uses this Vault token for `VaultTemplate`; never place the Kubernetes JWT directly in the `X-Vault-Token` header. Regarding tokens and leases: the kubelet replaces Kubernetes' JWT, Spring Vault's session manager manages the Vault token, and the lease manager/engine manages secret leases if dynamic secrets are used.

## 7. Signing Key Rotation: How Can a Running System Fail Login?

When Kubernetes rotates its **signing key**, new JWTs may be signed with private key B instead of A. The JWKS should publish both public keys A and B during the transition window if both old and new JWTs must continue verifying.

```mermaid
sequenceDiagram
    participant Admin as Operator
    participant API as Kubernetes issuer / JWKS
    participant Vault as Vault JWT auth
    participant App as Spring Vault / Pod
    Admin->>API: Publish public key B, keep A
    Vault->>API: Refresh JWKS when needed
    API-->>Vault: JWKS contains public A + B
    Admin->>API: Start signing new JWTs with private B
    API-->>App: New JWT signed with B
    App->>Vault: Login with new JWT
    Vault->>Vault: Verify signature with public B
    Vault-->>App: Vault token
    Note over Admin,Vault: Wait for A-signed JWTs to expire plus buffer
    Admin->>API: Remove public A from trust set
```

Desired operational sequence:

1. Publish public key B **before** using private key B to sign JWTs.
2. Confirm Vault fetches/refreshes the JWKS and picks up B; test a JWT signed with B.
3. Switch signing of new JWTs to B.
4. Keep public key A long enough for existing unexpired JWTs to still verify, unless emergency key-compromise revocation is required.
5. Remove A on schedule and monitor login failures.

With **static public keys**, operators must update keys manually. With **JWKS URL/OIDC discovery**, Vault has a key-fetching mechanism, yet refresh timing depends on caching, networking, and Vault version; never assume all Vault instances see a new key instantaneously.

**Key rotation is not token revocation.** With JWT auth, a JWT signed by a still-trusted key can be accepted until `exp` even if the Pod was deleted: Vault **does not call Kubernetes TokenReview**. If a private key is compromised, incident response may require removing the key from the trust set and revoking associated Vault tokens.

## 8. TLS, JWKS, and Issuer: Three Trust Boundaries

| Connection path | Who calls whom? | Checks |
| --- | --- | --- |
| **Java → Vault HTTPS** | Spring Vault calls Vault API. | Vault TLS certificate/hostname/CA, network policy, auth mount. |
| **Vault → JWKS/OIDC HTTPS** | Vault fetches public keys/metadata. | Trusted endpoint, DNS, TLS/CA, availability, and rotation. |
| **Issuer signs JWT → Vault verifies** | Kubernetes/IdP issues JWT. | Signature, `alg`, `iss`, `aud`, `sub`, `exp`, and role. |

An `x509: certificate signed by unknown authority` error when Vault fetches JWKS is **not** fixed by changing `bound_subject` or disabling issuer verification. Fix the CA/TLS on the **Vault → JWKS** path. Likewise, configuring Java to trust Vault's CA only solves the **Java → Vault** connection, not verification of Kubernetes JWTs.

Never use `jwks_url` from a value supplied by a JWT or user input; never download signing keys from an untrusted repository. Restrict `jwt_supported_algs` to the issuer's actual algorithms; the Vault API permits a broader default algorithm set on JWT roles than OIDC roles, so configure an allowlist whenever possible.

**For multiple clusters**, a JWT from cluster A and cluster B can carry the same `sub=system:serviceaccount:apps:orders-api`. `jwks_pairs` accepts multiple key sources but cannot be paired with `bound_issuer`; where trust levels differ, separate auth mounts, roles, and public key sources.

## 9. Distinguishing JWKS/JWT Auth from Kubernetes TokenReview Auth

| Attribute | Vault JWT auth with JWKS/public keys | Vault Kubernetes auth |
| --- | --- | --- |
| Login API | `auth/jwt/login` | `auth/kubernetes/login` |
| Spring Vault client | `JwtAuthentication` | `KubernetesAuthentication` |
| JWT verification | Signature/issuer/claims from keys and role. | Vault calls Kubernetes `TokenReview`. |
| Trust source | OIDC discovery, JWKS, static public keys. | Kubernetes API host, TLS CA, and reviewer credential. |
| Audience | `bound_audiences` on JWT role. | `audience` on Kubernetes role. |
| Identity | `bound_subject`/`bound_claims`. | `bound_service_account_names` and namespace. |
| Pod/SA still exists at login | No TokenReview; JWT may remain valid until `exp`. | TokenReview can reject a revoked Pod-bound token. |
| Network dependency | May need to fetch/refresh JWKS; no TokenReview call. | Must reach Kubernetes API for TokenReview. |

Kubernetes auth can have server-side public key configuration options, yet its core mechanism remains **TokenReview**; do not confuse public key settings in Kubernetes auth with enabling a JWT auth method. If confirming live Pod/SA state on each login is required, signature-verifying JWT auth **cannot replace** TokenReview.

## 10. JWKS and Role Test Matrix

Test in a sandbox with a **real issuer**, JWKS, and proper roles. A JWT with a hand-crafted payload not signed by a trusted private key fails immediately at signature verification; do not use that outcome to conclude that role bound-audience checks work.

| Scenario | Expected result | Layer |
| --- | --- | --- |
| JWT from trusted issuer, key in JWKS, `aud=vault`, right `sub`, unexpired. | Login succeeds, receives Vault token. | Signature, claims, JWT role. |
| JWT has new `kid`, but Vault has not fetched the corresponding key yet. | New logins may fail until JWKS updates/refreshes. | JWKS fetch/cache. |
| JWT payload modified after signing. | Rejected. | Signature. |
| JWT signed by a private key outside the trust set. | Rejected. | Signature/key source. |
| Valid signature, but `iss` differs from bound issuer. | Rejected. | Issuer validation. |
| Valid signature, but `aud=["other-service"]`. | Rejected by role requiring `vault`. | `bound_audiences`. |
| Valid signature, but `sub` belongs to another SA. | Rejected. | `bound_subject`. |
| JWT past `exp` or before `nbf`. | Rejected. | TTL. |
| JWKS endpoint has TLS error or network outage when key fetch is needed. | Login may fail depending on cache state. | Vault → JWKS. |
| Login succeeds, KV path outside policy. | Vault API returns permission denied. | Vault policy. |
| Pod-bound JWT not past `exp`, Pod deleted. | JWT auth may still accept it; no TokenReview. | Revocation boundary. |

### Signing Key Rotation Test Lab

1. Issue a real JWT from issuer A, verify JWKS publishes public A, and confirm login succeeds.
2. Publish public B, then switch JWT signing in the sandbox to private B after Vault has received B.
3. Verify login with a new JWT signed by B.
4. Verify an unexpired JWT signed by A can still log in during the overlap window trusting both A and B.
5. Remove A after the transition window finishes and verify old-token behavior per policy.
6. Simulate a JWKS URL/CA failure and then recover, observing the impact on logins requiring a key fetch.

Never use production private keys or real JWTs as test fixtures. Log only **error type**, request ID, auth mount, key ID (where security-appropriate), and success/failure counters; never log full JWTs, Vault tokens, or KV contents.

## 11. Diagnosing Errors by Symptom

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `failed to verify signature`, key not found, or `kid` mismatch (message varies by version) | JWKS lacks the matching key, new key not refreshed yet, wrong URL, or key from another cluster. | Check trusted endpoint, key rotation, and connectivity. |
| TLS/x509 error when Vault fetches JWKS | Wrong `jwks_ca_pem`/`oidc_discovery_ca_pem` or invalid endpoint certificate. | Configure proper CA/TLS for Vault → JWKS. |
| Issuer mismatch | `iss` differs from discovery issuer or `bound_issuer`. | Compare issuer metadata and config. |
| Audience mismatch | Projected audience differs from `bound_audiences`. | Compare Pod JWT projection and role; note Vault 1.17+. |
| Signature valid, yet role cannot be used | Wrong `bound_subject`/`bound_claims` or role lives on another mount. | Check `auth/jwt/role/...` and client `path`. |
| New logins fail after signing key rotation | New key not yet in JWKS or Vault's static keys. | Publish/refresh the key before rotating the signing key. |
| Login works initially, rejected after one hour | Java cached stale JWT, projected volume via `subPath`, token past `exp`. | Use a file-reading supplier and mount the entire directory. |
| Login succeeds, KV read receives 403 | Vault token lacks policy on `kv/data/...`. | Check Vault policy; do not change issuer/JWKS needlessly. |

Inspection commands **that do not print JWTs**:

```bash
# Issuer metadata and public keys published by Kubernetes.
kubectl get --raw /.well-known/openid-configuration
kubectl get --raw /openid/v1/jwks

# Vault configuration; requires corresponding read permissions.
vault auth list
vault read auth/jwt/config
vault read auth/jwt/role/orders-jwt-read
vault policy read orders-read

# Which SA the Pod runs with, without reading credentials.
kubectl -n apps get pod -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName
```

A JWKS contains **public keys** and can be published, yet source integrity must be protected and unnecessary internal metadata minimized. A Pod's JWT is a **sensitive credential**: never paste it into JWT decoder websites, logs, tickets, or CI. To check whether a JWT exists inside a Pod, test file readability without printing its contents.

## 12. Self-Check Questions

1. Why can Vault not trust a JWT simply because `sub` matches the right SA and `exp` is valid?
2. Does a JWKS publishing public keys mean anyone can sign a valid JWT?
3. What role does `kid` play, and why is a matching `kid` still not enough to grant access?
4. What is the difference between `oidc_discovery_url` and `jwks_url`? When is `bound_issuer` needed?
5. Why can `jwks_pairs` widen the trust domain and sometimes require separate mounts?
6. In what order should publishing public B, signing with private B, and removing public A occur?
7. After a successful JWT login, `VaultTemplate` gets 403 reading KV: should you check policy or JWKS first?
8. Why does JWT auth not know a Pod was deleted the way Kubernetes auth does via TokenReview?
9. On Vault 1.17+, what happens if a JWT has `aud=["vault"]` while the role omits `bound_audiences`?
10. Why is `jwtSupplier(...)` better suited than a JWT string read once at startup?

## 13. Official Documentation

- [HashiCorp Vault — JWT/OIDC auth method](https://developer.hashicorp.com/vault/docs/auth/jwt): static keys, JWKS, JWKS pairs, OIDC discovery; issuer/algorithm/audience and operations.
- [HashiCorp Vault — JWT auth API](https://developer.hashicorp.com/vault/api-docs/auth/jwt): `oidc_discovery_url`, `jwks_url`, `jwks_pairs`, `jwt_validation_pubkeys`, `bound_issuer`, `jwt_supported_algs`, roles.
- [HashiCorp Vault — Kubernetes as OIDC provider](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes): Kubernetes discovery/JWKS and verifying ServiceAccount JWTs.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): TokenReview differences and JWT auth revocation limitations.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): issuer discovery, JWKS, TokenRequest, and projected tokens.
- [Kubernetes — Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): `--service-account-issuer`, `--service-account-jwks-uri`, and `--api-audiences` flags.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `JwtAuthentication`, `ClientAuthentication`, and `SessionManager`.
- [Spring Vault — JwtAuthenticationOptions Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthenticationOptions.JwtAuthenticationOptionsBuilder.html): `role`, `path`, `jwtSupplier`.
- [Spring Vault — JwtAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/JwtAuthentication.html): login and version-specific constructors.
