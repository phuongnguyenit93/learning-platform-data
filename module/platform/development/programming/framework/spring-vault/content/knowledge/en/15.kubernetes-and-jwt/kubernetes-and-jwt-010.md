# Distinguishing the Input JWT TTL from the Vault Token TTL

## 1. Context and Goals

In a Java application running on Kubernetes, Spring Vault can use a **Kubernetes ServiceAccount JWT** to log in to HashiCorp Vault, and then use the received **Vault token** to call `VaultTemplate` and read KV secrets, access Transit, PKI, or other secrets engines per policy. These two tokens sit in **two different authentication stages** and have **two independent expiration clocks**.

When deploying `SPRING_VAULT`, a common misconception is: "The JWT used to log in to Vault only lives for 15 minutes, so does the Vault token also only live for 15 minutes?" The usual answer is **no**. The input JWT's TTL defines **the window during which the JWT can be used to log in**; the Vault token's TTL defines **how long the Vault-issued login session can be used**. Vault also has mechanisms for renewal, TTL caps, token revocation, and session re-issuance.

This lesson in the **Kubernetes and JWT** chapter helps you:

- Identify the input JWT, the output Vault token, and the lifetime of each.
- Understand why an expired JWT does not automatically cause an already-issued Vault token to expire immediately.
- Distinguish `exp` in the JWT from `auth.lease_duration` and `renewable` in Vault's login response.
- Configure projected ServiceAccount tokens, Vault auth roles, and Spring Vault so the app re-logs in using rotated JWTs.
- Design TTL handling, renewal/re-login, monitoring, and integration tests without logging JWTs or Vault tokens.

> Numbers and role/path names below are **illustrative** only. Actual TTLs depend on the Kubernetes API server, Vault auth role, auth mount, Vault server, and token state at the time of observation.

## 2. Two Tokens, Two Purposes

```mermaid
sequenceDiagram
    participant K as Kubernetes / issuer
    participant A as Java App (Spring Vault)
    participant V as Vault auth method
    participant S as Vault secrets engine

    K->>A: ServiceAccount JWT (with iat, exp, aud)
    A->>V: POST /auth/kubernetes/login {role, jwt}
    V->>K: TokenReview verifies JWT (Kubernetes auth)
    K-->>V: Verification result
    V-->>A: Vault token + lease_duration + renewable
    A->>S: Read secret with X-Vault-Token
    S-->>A: Data per Vault policy
    Note over A,S: Subsequent requests use the Vault token, not the input JWT
```

With the **JWT auth method** (`/auth/jwt/login`), Vault verifies the JWT's signature and claims via configured JWT/OIDC/JWKS mechanisms; this method **does not call Kubernetes TokenReview**. With the **Kubernetes auth method** (`/auth/kubernetes/login`), Vault uses TokenReview to verify the ServiceAccount token. Both login flows can return a Vault token for Spring Vault to use onward.

| Criterion | Input JWT | Output Vault token |
| --- | --- | --- |
| Who issues it? | Kubernetes TokenRequest/issuer or a Vault-trusted identity provider | HashiCorp Vault upon successful authentication |
| Which step uses it? | Sent to the auth method to **log in or re-login** | Attached to post-login Vault requests, typically via `X-Vault-Token` |
| Lifetime info | Usually has an `exp` claim as a Unix epoch timestamp; remaining time depends on current clock | Vault returns `auth.lease_duration` (seconds) at login and exposes `ttl`, `expire_time` on lookup |
| Who sets the lifetime? | Kubernetes API server/issuer and JWT issuance policy | Vault role, auth mount, TTL bounds, token type, renewability |
| How is it renewed/replaced? | Kubernetes kubelet typically **rotates** projected tokens; you do not "renew" the same old JWT string | Vault token can be **renewed** if `renewable=true` and within limits; otherwise, client re-logs in |
| Impact of expiration | Cannot use an expired JWT for a new login; the JWT is not sent on every KV read | Vault requests using an expired token are rejected; dependent leases may be revoked |
| Security nature | Input bearer credential; signature, issuer, audience, expiry, and workload bindings must be checked | Bearer credential accessing Vault per policy; must be protected and revoked when needed |

**Do not treat a Vault token as a JWT.** A typical Vault token is a Vault-issued bearer value and does not necessarily have a three-part `header.payload.signature` format. Do not try to decode a Vault token like a JWT to find `exp`.

## 3. `exp` in a JWT Is Not Vault's `lease_duration`

A Kubernetes ServiceAccount JWT can have a payload similar to the following *illustrative* example (signature and secondary Kubernetes claims omitted):

```json
{
  "iss": "https://issuer.example.internal",
  "sub": "system:serviceaccount:apps:orders-api",
  "aud": ["vault"],
  "iat": 1795606800,
  "nbf": 1795606800,
  "exp": 1795607700
}
```

- `iat`: timestamp when the JWT was issued.
- `nbf`: JWT is not valid before this timestamp, if the claim is included.
- `exp`: **absolute expiration timestamp**, expressed in seconds since the Unix epoch.
- `aud`: intended receiving system; must match the audience configured on the Vault side.
- `iss` and `sub`: issuer and identity, which must be verified per the auth method.

In the example `exp - iat = 900` seconds, meaning the JWT has an intended lifetime of 15 minutes from issuance. However, **the remaining time when the app sends a login** is `exp - login_time`, which might be only a few seconds. You cannot infer that a token "has 15 minutes left" merely because the projected volume sets `expirationSeconds: 900`. The YAML value is the *requested* lifetime; the actual JWT depends on the claims and issuer policy.

A trimmed Vault login response:

```json
{
  "auth": {
    "client_token": "<REDACTED>",
    "token_type": "service",
    "policies": ["default", "kv-orders-read"],
    "lease_duration": 1800,
    "renewable": true
  }
}
```

`auth.lease_duration: 1800` is the **30-minute initial TTL** of the newly issued Vault token; it does not mean the input JWT gained 30 extra minutes of life. `renewable: true` indicates the token *may* request renewal; Vault still evaluates lifetime limits, token type, policies, and current state.

To find out how much time a Vault token actually has left, use token lookup on Vault or rely on renewal/session manager metadata—do not re-read `exp` from the old JWT.

### Why Can a Vault Token Outlive a JWT?

Vault verifies the JWT **at login time**. If verification succeeds, Vault issues a token with policies and TTL managed by Vault. Subsequent secret-access requests use the issued Vault token; they do not require resending the original JWT and generally do not re-check that JWT's `exp`.

Consequently:

- An expired JWT **does not automatically revoke** a previously issued Vault token.
- An expired JWT blocks **new logins** using that same old JWT.
- A Vault token can still be revoked early by Vault, hit its TTL, hit its max lifetime, or be invalidated for another reason.
- If you must immediately stop a workload from accessing Vault after a Kubernetes identity incident, you must handle **already-issued Vault tokens**, not just delete the Pod/ServiceAccount or wait for the JWT to expire.

With Kubernetes auth, TokenReview helps detect Kubernetes tokens that are no longer valid at *login time*. With JWT auth, Vault verifies the JWT by signature/claims and typically does not know if a Kubernetes token was revoked before `exp`; hence short-lived JWTs and risk-appropriate Vault token TTL caps are needed.

## 4. A Realistic Timeline

Suppose:

- `09:00`: Kubernetes issues JWT A, `exp=09:15` (15-minute TTL).
- `09:03`: Spring Vault uses JWT A to log in.
- Vault role returns Vault token V1 with an initial TTL of `30 minutes`, `renewable=true`.
- No renewals, revocations, Vault errors, or policy changes occur yet.

| Time | JWT A state | Vault token V1 state | What the application can do |
| --- | --- | --- | --- |
| 09:03 | 12 minutes left | Newly issued, 30 minutes left (expires at 09:33) | Read KV using V1 |
| 09:10 | 5 minutes left | 23 minutes left | Read KV using V1 |
| 09:15 | Expired | 18 minutes left | Can still use V1 if not revoked |
| 09:20 | Expired | 13 minutes left | Read KV using V1; logging in with **old JWT A** fails |
| 09:30 | Expired | 3 minutes left | Need to renew V1 or prepare to re-login |
| 09:33 | Expired | TTL expired if not renewed | V1 cannot be used for new requests |
| 09:40 | Expired | V1 expired | A new login requires obtaining a **valid JWT** (e.g., a JWT rotated by the kubelet) |

```mermaid
gantt
    title Two separate lifetimes if the Vault token is not renewed yet
    dateFormat HH:mm
    axisFormat %H:%M
    section JWT A
    JWT A valid                 :a, 09:00, 15m
    section Vault token V1
    V1 valid from login         :b, 09:03, 30m
```

The diagram shows only the timelines of **one specific JWT** and **one specific Vault token**. In practice, the kubelet typically rotates the JWT before expiration, while Spring Vault can renew or re-login to keep the Vault session alive. These two behaviors occur at **two different layers**.

### What If the Vault Token Is Renewed?

Suppose the role sets `token_ttl=30m` and `token_max_ttl=2h` without configuring a periodic token. If Vault accepts a renewal when V1 nears TTL expiration, the remaining `ttl` is extended from the renewal time, bounded by the applicable maximum lifetime. Do not assume each renewal adds 30 minutes indefinitely: for standard tokens, Vault tracks age from issuance and enforces the effective max TTL. Once it reaches the point where it can no longer be renewed, the app must re-login to obtain V2.

**Renewing a Vault token does not need the input JWT**, because renewal operates on the still-valid token V1, provided V1 is renewable and Vault allows it. **Re-logging in** to obtain a new V2 does require an input JWT that is valid at re-login time.

> An exception to understand separately: periodic tokens have different lifetime rules from standard tokens; if `token_explicit_max_ttl` is set, that hard cap still applies. Do not infer a periodic model from a response showing only `renewable=true`.

## 5. Configuring Lifetimes in the Right Place

### 5.1 Kubernetes Governs the ServiceAccount JWT TTL

A projected ServiceAccount token can be declared in a Deployment's Pod template as follows:

```yaml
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
          image: example.invalid/orders-api:demo
          volumeMounts:
            - name: vault-jwt
              mountPath: /var/run/vault-auth
              readOnly: true
      volumes:
        - name: vault-jwt
          projected:
            sources:
              - serviceAccountToken:
                  audience: vault
                  expirationSeconds: 900
                  path: token
```

This is a structural deployment example; `example.invalid` is not a pullable runnable image. ServiceAccount `orders-api` must exist in the `apps` namespace and Vault must be configured to accept audience `vault`.

In this configuration, the kubelet supplies the JWT at `/var/run/vault-auth/token` with a *requested* lifetime of 900 seconds. For projected tokens, Kubernetes proactively **rotates the token file** as it nears expiration; the application must **re-read the file contents when login is needed** instead of capturing the value once at startup. Volume files mounted via `subPath` will not receive projected token updates the way normal directory mounts do.

`expirationSeconds` is bounded and may be adjusted by the API server. This value **does not configure the Vault token TTL**.

### 5.2 Vault Auth Role Governs the Vault Token TTL

Example role configuration for a Kubernetes auth method already enabled with TokenReview configured:

```bash
vault write auth/kubernetes/role/orders-reader \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=apps \
  audience=vault \
  token_policies=kv-orders-read \
  token_type=service \
  token_ttl=30m \
  token_max_ttl=2h
```

This role requires matching ServiceAccount/namespace identity and audience, attaches the `kv-orders-read` policy to the Vault token, and requests a 30-minute initial TTL with a 2-hour max TTL subject to applicable limits. Vault may issue a **shorter** TTL if constrained by auth mount/server settings or other rules.

In older Vault/API versions, sample role docs may use `ttl`/`max_ttl`; modern token parameters generally have the `token_` prefix. Cross-check the exact schema of your running Vault version.

Parameters to keep distinct:

| Configuration | Where it applies | Meaning |
| --- | --- | --- |
| `expirationSeconds` | Projected ServiceAccount JWT in Kubernetes | Requested lifetime of the **input JWT** |
| JWT `exp` | Claim signed by issuer in the actual JWT | Timestamp when the JWT expires, usable to evaluate the login window |
| `token_ttl` | Vault auth role | Desired TTL for the **issued Vault token** |
| `token_max_ttl` | Vault auth role | Lifetime cap when Vault evaluates renewal of a standard token |
| `token_explicit_max_ttl` | Vault auth role | Hard cap attached to the Vault token if configured |
| `token_period` | Vault auth role | Configures a periodic token under separate rules, if used |
| `default_lease_ttl` / `max_lease_ttl` | Vault mount tuning/config and related limits | Affects actual TTL; not a JWT field |

**There is no universal formula** `Vault token TTL = min(JWT TTL, token_ttl)`. Typically Vault uses the JWT to authenticate at a point in time, then computes the Vault token's TTL from Vault configuration; it does not take the min with the JWT's remaining seconds.

### 5.3 Policy Controls Access, Not TTL

Example policy for a workload reading only one KV v2 secret:

```hcl
path "kv/data/apps/orders" {
  capabilities = ["read"]
}
```

A JWT with `aud=vault` that authenticates successfully **does not automatically** grant access to read every secret. Read permissions depend on the Vault policy attached to the Vault token. Conversely, once the Vault token expires, an existing policy cannot keep that token working. Check **authentication, TTL, and authorization** when investigating failures.

## 6. Integrating with Spring Vault and `VaultTemplate`

Spring Vault splits this into two stages:

1. `ClientAuthentication` uses the JWT/role to **log in** and receive a Vault token.
2. `SessionManager` maintains the token so `VaultTemplate` can call APIs. `LifecycleAwareSessionManager` can renew the token and re-login when needed, depending on token state, auth method, and configuration.

A Java configuration based on `AbstractVaultConfiguration`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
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
            Path.of("/var/run/vault-auth/token");

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Requires configuring VAULT_ADDR to a trusted Vault with proper TLS.
        return VaultEndpoint.from(URI.create(
                System.getenv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        KubernetesAuthenticationOptions options =
                KubernetesAuthenticationOptions.builder()
                        .path("kubernetes")
                        .role("orders-reader")
                        // Re-read the JWT from the projected volume on every login.
                        .jwtSupplier(VaultKubernetesConfig::readCurrentJwt)
                        .build();

        return new KubernetesAuthentication(options, vaultClient());
    }

    private static String readCurrentJwt() {
        try {
            return Files.readString(JWT_FILE, StandardCharsets.UTF_8).trim();
        } catch (IOException e) {
            // Do not include JWT contents in the error message.
            throw new UncheckedIOException("Cannot read current Kubernetes JWT", e);
        }
    }
}
```

The example uses the `KubernetesAuthentication(options, vaultClient())` overload per modern Spring Vault APIs; in older Spring Vault versions, the constructor took `RestOperations` instead of `VaultClient`. When deploying, use the API and dependencies matching your project version. Configure TLS/CA and environment variables appropriately before running for real.

The `jwtSupplier(...)` mechanism is especially important for short-lived JWTs: each time Spring Vault performs a **new login**, the supplier reads the current file rotated by the kubelet. If replaced with `jwt("<a static string>")` or a single read in the constructor, the initial login may succeed while **re-login after the old JWT expires** will fail.

In an `AbstractVaultConfiguration` setup, `VaultTemplate` and the session manager are created by Spring Vault infrastructure. Using `LifecycleAwareSessionManager` properly keeps the Vault token maintained over the service's lifetime, yet does not excuse ignoring TTL tuning or login/renewal error handling.

A service reading KV v2 (illustrating API usage backed by the Vault token behind `VaultTemplate`):

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.support.VaultResponseSupport;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

@Service
public class OrdersSecretReader {

    private final VaultKeyValueOperations kv;

    public OrdersSecretReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public VaultResponseSupport<?> readOrdersSecret() {
        return kv.get("apps/orders");
    }
}
```

The secret-reading code does not pass JWTs or Vault tokens manually: Spring Vault performs authentication and session management as configured. In real apps, map secret data into appropriate DTOs, handle null/errors, and avoid returning secret contents in APIs or logs.

### If Using JWT Auth Instead of Kubernetes Auth

When using `auth/jwt/login`, Spring Vault offers `JwtAuthentication`/`JwtAuthenticationOptions`. The main difference is **how Vault verifies the input JWT**; the TTL separation remains identical:

```java
JwtAuthenticationOptions options = JwtAuthenticationOptions.builder()
        .path("jwt")
        .role("orders-reader")
        .jwtSupplier(VaultKubernetesConfig::readCurrentJwt)
        .build();

return new JwtAuthentication(options, vaultClient());
```

This JWT auth snippet replaces the `clientAuthentication()` method above; import the corresponding classes and configure the JWT/OIDC issuer, JWKS/public keys, and `role_type=jwt` role in Vault. When JWTs come from Kubernetes, weigh a critical difference: JWT auth **does not use TokenReview**, so detecting a ServiceAccount revoked before `exp` behaves differently from Kubernetes auth.

## 7. Distinguishing Renewal, Re-Login, and Secret Leases

Three easily confused lifecycles:

| Mechanism | Action | Needs new JWT? | What is renewed/replaced? |
| --- | --- | --- | --- |
| Kubernetes projected JWT rotation | Kubelet replaces JWT on the volume | Kubelet fetches a new JWT from Kubernetes; app only reads the file | **Input JWT** |
| Vault token renewal | Existing token calls renewal if allowed | **No**, in a normal renewal | **Remaining lifetime of existing Vault token** |
| Vault re-login | Spring Vault calls the auth method again | **Yes**; for Kubernetes/JWT auth, a valid JWT is required | **Issues a new Vault token** |

Additionally, some Vault secrets engines create **dynamic secrets** with their own `lease_id` and `lease_duration`, such as database credentials or PKI certificates. That is a **secret/lease TTL**, not the JWT TTL or Vault token TTL. Expiration/revocation of a Vault token can affect leases owned by that token; renewing a secret lease does not replace renewing the Vault token. With static KV v2, standard KV reads do not generate a dynamic secret lease the way database credentials do.

### Practical Limits of Renewal

- A `renewable=true` response permits **attempting renewal**, not renewing forever.
- For non-periodic service tokens, max TTL is governed by role/mount/system limits and token age since creation.
- Non-renewable tokens, revoked tokens, or tokens reaching their lifetime limit require a **new login** if the workload is still authorized.
- If the JWT on disk has expired, is rejected by `aud`, or the ServiceAccount is no longer valid, the new login will fail even though the Vault token previously worked fine.
- The app must monitor renewal/re-login results; never rely on an assumption that "a Vault token always lives as long as the JWT."

## 8. Observing TTL Without Leaking Credentials

### 8.1 Inspecting the Input JWT

An application may read the `exp` claim to forecast expiration, yet **decoding a JWT payload is not signature verification**. Trust decisions belong to the Vault auth method, Kubernetes TokenReview, or the officially configured signature verifier. Never write code that accepts a JWT merely because `exp` is in the future.

Operational checks should observe **aggregate metrics** such as "seconds remaining on JWT", "last file rotation timestamp", and "login failures due to expired token"; never log raw JWT strings or put JWTs into URLs, traces, or dashboards.

### 8.2 Inspecting the Issued Vault Token

With a test token permitted to look up itself in a lab environment:

```bash
# VAULT_TOKEN holds the test token; filter output to keep only required fields.
vault token lookup -format=json |
  jq '.data | {
    ttl,
    renewable,
    creation_time,
    expire_time,
    explicit_max_ttl,
    path,
    policies
  }'
```

The `ttl` value from lookup is **remaining time at the moment of lookup**, counting down over time. It does not need to—and usually will not—equal `exp - now` of the input JWT. `expire_time` can shift after renewal. If renewal fails or the auth response is not renewable, inspect the Vault token type, lifetime caps, auth role/mount, and session state.

From HTTP login responses, log only permitted non-sensitive fields like `auth.lease_duration` and `auth.renewable`. Never write `auth.client_token`, token accessors (unless justified by audit policy), or full auth responses to application logs.

### 8.3 Metrics to Monitor

- **Login** counts and outcomes by auth method (`kubernetes`/`jwt`), error categories `expired`, `audience`, `TokenReview`.
- Remaining Vault token lifetime, **renewal** successes/failures, and **re-login** counts.
- Projected JWT file health: exists, readable, and updated when the kubelet rotates it.
- Post-login `permission denied` errors: usually **policy** rather than expiration.
- Errors when Vault/Kubernetes API is unavailable and how long the app continues running on its currently valid Vault token.

Never emit raw JWTs/Vault tokens, secret responses, or full auth headers to telemetry.

## 9. Common Failure Scenarios

| Symptom | Primary possibility | Check and resolution |
| --- | --- | --- |
| First login rejected with JWT expired | Input JWT past `exp` or clock skew | Check issued/expiration claims and clock sync; obtain a fresh token |
| First login fails audience/issuer | `aud`/`iss` mismatches Vault role or auth config | Compare projected `audience`, auth role, and issuer/JWKS config |
| App runs 1–2 hours, then re-login fails | Client retained startup JWT string; file on disk already rotated | Use `jwtSupplier` reading from file **on every login**; do not cache JWT long-term |
| Vault token renewal fails near max TTL | Token non-renewable, max TTL/explicit max reached, or token revoked | Check `renewable`, role/mount, lookup, then perform a fresh login if authorized |
| Vault token still has TTL, yet KV returns 403 | Policy lacks permission on KV path, or token was revoked | Inspect ACLs and token status; distinguish 403 policy errors from auth failures |
| Pod deleted, yet an old Vault token still works | Issued Vault token is not automatically canceled when Kubernetes JWT becomes invalid | Revoke corresponding Vault tokens per procedure and use suitably short TTLs |
| JWT auth still accepts a token revoked by Kubernetes before `exp` | JWT auth checks signature/claims, not TokenReview | Prefer short JWT TTLs, or Kubernetes auth if revocation checks via TokenReview are needed |
| New Kubernetes auth logins fail despite valid client JWT | Token reviewer JWT expired, missing TokenReview permissions, or Kubernetes API unreachable | Inspect Kubernetes auth config and reviewer JWT provisioning |
| JWT never updates inside container | Projected volume mounted via `subPath`, or workload copied JWT elsewhere | Mount projected volume directory directly and re-read the actual path |

"JWT expired" and "Vault token expired" incidents can surface at **two different times**: a new login fails at the auth method vs. a secret-read request is denied after the Vault token's TTL expires. Observe both the exact endpoint and failure timestamp.

## 10. TTL Design and Safe Operations

A starting configuration for discussion (must be tailored to organizational requirements):

- Projected JWT `expirationSeconds=900` (15 minutes) to shrink the JWT exposure window; ensure kubelet rotation and a reloading supplier in the app.
- Vault auth role `token_ttl=30m` and `token_max_ttl=2h` for a bounded working window that allows policy-governed renewal.
- Least-privilege Vault policy, restricted ServiceAccount and namespace, explicit audience.
- Spring Vault session manager handles renewal/re-login; monitor failures and test token expiration paths.
- Procedure to revoke Vault tokens when a workload or identity is compromised, alongside revoking the Kubernetes ServiceAccount/Pod if needed.

These numbers are **example choices**, not a universal TTL recommendation for every environment. Appropriate values depend on rotation frequency, RTO during Vault outages, restart times, TokenReview latency, secret sensitivity, and organizational token-revocation capabilities.

### Rules When a Token Is Exposed

If an input JWT is exposed, an attacker may abuse it **to log in to Vault while it remains valid**, subject to audience/role/bindings and verification checks. If an output Vault token is exposed, an attacker can use the **Vault token directly** against policy-permitted APIs until it expires or is revoked. Therefore, contain and revoke each token type in its respective system while investigating accessed secrets/leases.

## 11. Integration Testing

To verify both TTLs properly, prepare a test environment with Kubernetes, Vault with Kubernetes auth (or JWT auth) enabled, dedicated test roles/policies, and a test Spring Vault app. TTL tests may have to wait on real wall-clock time; in CI, shorten lifetimes via lab configuration rather than altering system clocks on production hosts.

| Scenario | Test step | Expected outcome |
| --- | --- | --- |
| 15-min JWT, 30-min Vault token | Log in while JWT is valid; let JWT A expire; read KV with V1 before V1 expires | **V1 still reads KV** if not revoked and policy is unchanged |
| Re-login with old JWT A | After `exp`, deliberately invoke login with the same JWT A | **Fails** because the JWT is no longer valid |
| Re-login with new projected JWT | Wait for kubelet to update file; supplier re-reads file and logs in | **Succeeds** if role/binding, audience, and reviewer are valid |
| Vault token hits TTL without renewal | Wait for V1 TTL to expire, try reading KV with V1 | Request with V1 is rejected; new login must use a valid JWT |
| Renew token before TTL expires | Use a renewable token, request renewal and lookup | Vault adjusts `ttl` within limits; JWT A is not needed in the renewal request |
| Role caps max TTL | Repeatedly renew a standard token near max lifetime | Cannot extend forever; once non-renewable, must perform a new login |
| Wrong `aud` | Use a JWT with a different audience from Vault role | Login is rejected |
| Wrong ServiceAccount/namespace | Log in with a token of an unbound workload | Kubernetes auth refuses to issue a Vault token |
| JWT auth vs. Kubernetes auth when ServiceAccount is deleted | Compare login with an unexpired JWT in an isolated environment | Behavior differs because JWT auth skips TokenReview; verify exact version/config |
| App caches startup JWT | Capture JWT A once and let kubelet rotate | Re-login with JWT A fails; switching to file-reading `jwtSupplier` avoids the stale JWT error |

Do not verify security by printing JWTs/Vault tokens into test logs. Use dummy tokens in unit tests, isolated namespaces, and test Vault policies; compare only login status, lookup TTLs, and read behavior on a test secret. Tests for "JWT expired while Vault token still works" should pin a single V1 and **disable/control automatic re-login** in that lifecycle test so the session manager does not silently fetch a new token and skew results.

### Self-Assessment Questions

1. JWT A has 2 minutes left and the Vault role has `token_ttl=30m`. If login succeeds now, does the Vault token's initial TTL depend on the JWT's 2 minutes or on Vault configuration?
2. JWT A has expired, while V1 still has `ttl=10m`. Must accessing KV with V1 necessarily fail? Why or why not?
3. Why is a file-reloading `jwtSupplier` better than configuring a fixed JWT string inside a Pod?
4. Does `renewable=true` mean "renew indefinitely"? What determines when a re-login is required?
5. Why does deleting a ServiceAccount not guarantee all previously issued Vault tokens are immediately revoked?
6. Is the TTL of credentials from the database secrets engine the same as the login Vault token's TTL?

**Answer hints:** (1) Vault determines the issued TTL within role/mount/server bounds; (2) no, already-issued V1 has its own TTL; (3) the kubelet can rotate the JWT; (4) no, max/explicit lifetimes and renewal conditions still apply; (5) Vault tokens have their own lifecycle; (6) no, that is a separate secret lease TTL.

## 12. Key Takeaways

- JWT `exp` defines **when the input JWT stops being valid for authentication**, not directly when an already-issued Vault token must expire.
- Vault `auth.lease_duration`/`ttl` defines **remaining lifetime of the Vault token**; computed by Vault from the auth role and limits.
- **Vault token renewal** and **Vault re-login** differ: renewal normally needs no JWT, while re-login requires a currently valid input JWT.
- Kubernetes projected ServiceAccount tokens rotate; in Spring Vault, use `jwtSupplier` to read the current JWT on **every login**.
- Kubernetes auth uses TokenReview; JWT auth verifies signature/claims without calling Kubernetes TokenReview. This difference affects detecting pre-expiration JWT revocation.
- Beyond TTLs, enforce Vault policies, revocation, auditing, connection error handling, and dynamic secret lease TTLs. `VaultTemplate` relies on the session manager to use Vault tokens aligned with the application lifecycle.

## References

- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes)
- [HashiCorp Vault — Kubernetes auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes)
- [HashiCorp Vault — JWT/OIDC auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/jwt)
- [HashiCorp Vault — Kubernetes as OIDC provider for JWT auth](https://developer.hashicorp.com/vault/docs/auth/jwt/oidc-providers/kubernetes)
- [HashiCorp Vault — Tokens, TTL, and renewal](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [Kubernetes — Projected volumes and serviceAccountToken](https://kubernetes.io/docs/concepts/storage/projected-volumes/)
- [Spring Vault — Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — KubernetesAuthenticationOptions API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/authentication/KubernetesAuthenticationOptions.KubernetesAuthenticationOptionsBuilder.html)
