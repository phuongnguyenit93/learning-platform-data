# Secret Management

In a system using **opaque access tokens**, the Resource Server (RS) does not read claims directly from the token as it does with JWTs. The RS typically calls the Authorization Server's (AS) **token introspection endpoint** per RFC 7662, using a mechanism that **authenticates the RS itself** such as a client secret, mTLS, or a stronger mechanism supported by the AS. At the same time, the AS stores access token, refresh token, and grant state and may use **cryptographic keys, key-value store credentials, service secrets, and data management keys**. Leaking any credential in this chain can have different consequences: impersonating the RS, issuing unauthorized tokens, reading token state, hijacking sessions, or disrupting authentication.

The lesson **“Secret Management”** belongs to the **“Operations”** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The module examines opaque access token mechanisms in OAuth 2.0, distinguishes them from JWTs, covers verification via introspection, and addresses operating scopes, audiences, lifetimes, revocation, caching, and resilience. This lesson focuses on the **operational lifecycle of secrets**: classification, storage, provisioning, access control, distribution, rotation, revocation, monitoring, testing, and incident response across the AS, RS, gateways, workloads, CI/CD, and multi-tenant environments.

> **Core invariant:** There is no “single shared secret” for the entire system. **Every secret must have its own owner, usage scope, storage location, read permissions, expiration/rotation schedule, revocation procedure, and audit trail**. Do not send bearer tokens, client secrets, refresh tokens, key material, or introspection request bodies into logs/metrics/tracing. When a secret is leaked, rotation and revocation must be evaluated by the exact **credential type**; changing the AS introspection client secret does not equate to revoking stolen access tokens.

**Example scope:** Java 17, Spring Boot 3.x, Spring Security 6.5+, Kubernetes, secret manager/KMS, and OAuth 2.0. Domain names `example.test`, credential placeholders, paths, and limits are **illustrative**, not guaranteed out-of-the-box configurations. Depending on the Spring Security version, configuration APIs and secret-refresh support may differ; verify the BOM/provider before deploying. This lesson does not use real secrets.

## 1. What is a “Secret” and how does it relate to opaque tokens?

A **secret** is information that a holder can use to prove identity, sign/authenticate data, decrypt, access a system, or perform an authorized action. Not all secrets have the same properties.

| Category | Example | Who uses it | Risk when leaked |
|---|---|---|---|
| **Bearer credential** | Opaque access token (AT) | OAuth client → RS | Anyone holding the token can call APIs within its validity scope |
| **Refresh credential** | Refresh token (RT) | OAuth client → AS token endpoint | Can request new ATs, severity depends on RT rotation/binding/policy |
| **Client authentication secret** | `client_secret` | Confidential client → token endpoint or RS → introspection endpoint | Impersonates the client within allowed grants/endpoints |
| **Asymmetric private key** | `private_key_jwt` signing assertion, mTLS client key | Client/RS workload | Impersonates workload if private key and related conditions are leaked |
| **Sender-constrained key** | DPoP private key | OAuth client | Holder of token + key can forge proofs; key alone is not an AT |
| **Token-store protection key** | HMAC lookup/pepper, encryption key | AS token service | Lookup/correlation or reading data depending on design |
| **Data-plane secret** | Database/Redis password | AS/RS infrastructure | Read/modify tokens/grants/caches and metadata |
| **Operations secret** | Secret manager bootstrap token, CI deploy credential | Platform team/workload | Gain power to issue new secrets, deploy, or break isolation |
| **Certificate/private key** | TLS server key, signing key if system also has JWTs | Edge/AS/workload | Impersonate endpoints, sign forged tokens in applicable profiles |

**An opaque access token itself is a bearer secret** even though its string contains no readable claims. “Opaque” does not mean insensitive, non-replayable, or self-protecting against leaks. If an attacker holds a still-valid AT, simply knowing how to present it (and sender proof if applicable) suffices to access APIs with the AT's permissions.

### 1.1. Distinguish a token from secrets that create/use tokens

- **AT** is a credential issued by the AS, usually with a short lifetime and audience/scope. Revoke ATs/grants per AS policy.
- **RT** is a credential to request new ATs; requires separate storage/rotation/reuse-detection.
- **RS introspection client secret** is used by the RS to authenticate when querying the AS, **not** the user's AT.
- **AS signing/JWE key** does not automatically exist in every opaque-token deployment. If the AS also issues JWTs, that is a **separate** key management domain.
- **HMAC key for token lookup in store** protects index/lookup; rotating it is not the same as changing an OAuth client secret.

An incident may require revoking **multiple credential types**, but this must be based on actual impact rather than assuming “changing one secret fixes everything”.

## 2. Secrets differ from configuration, identifiers, and public certificates

| Component | Secret? | How to handle |
|---|---|---|
| OAuth `client_id` | Usually **no** | Identifier; do not use in place of authentication |
| OAuth `client_secret` | **Yes** | Secret store, rotation, restricted permissions |
| RS `introspection-uri` | Usually configuration | Allowlist and TLS verification; do not accept endpoint from untrusted headers |
| `audience` / `scope` strings | Usually no | Validation policy, not a credential |
| Public certificate / JWK public key | Not in the private-key sense | Publish/rotate per trust policy, still authenticate source |
| mTLS private key | **Yes** | Non-exportable key if possible, cert lifecycle |
| Kubernetes Secret object | **Contains secrets** | Base64 is not encryption |
| Token fingerprint/HMAC digest | Sensitive by design | Restrict storage/reading/correlation, do not turn into metric labels |
| `sub` / `tenant_id` | Identifying info that may be sensitive | Data minimization/authorization; do not casually call a secret |

**Security is not only about hiding values.** Even if `client_id` is not secret, an attacker can still exploit it to select the wrong client context, cause enumeration, or confuse routing if the API trusts untrusted identifiers without authenticating the caller.

## 3. Trust boundaries: where do secrets travel?

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer AT| G[API Gateway]
    G -->|Forward Bearer AT| R[Resource Server]
    R -->|AS caller credential + token| A[Authorization Server / Introspection]
    A --> S[(Token / Grant Store)]
    M[Secret Manager / KMS] -->|Scoped secret delivery| R
    M -->|Scoped key access| A
    P[Platform Workload Identity] -->|Authenticate workload| M
    O[Operations / CI-CD] -->|Controlled deploy or rotation| M
```

Each arrow is a **trust boundary**:

1. Client → gateway/RS: bearer AT can be read in reverse-proxy/APM logs if not redacted.
2. Gateway → RS: requires internal TLS or mTLS per threat model; do not trust arbitrary client headers.
3. RS → AS: contains both **the AT being introspected** in the body and **the RS's credential** in client auth.
4. AS → token store: DB/Redis access requires least-privilege read/write and backup encryption.
5. Secret manager → workload: requires workload identity and authorization bound to service/account/environment.
6. Operator/CI → secret manager: requires separation of creator/approver/reader and audited break-glass.

> **Operational lesson:** An `Authorization: Bearer` leak in gateway logs and a `client_secret` leak in the RS environment have **different sources, impact levels, and remediation actions**. Only an inventory/trust-boundary map accurately pinpoints what needs rotation or revocation.

## 4. Secret lifecycle diagram

```mermaid
flowchart TD
    A[Define purpose, owner and policy] --> B[Generate with strong randomness or KMS]
    B --> C[Store in approved secret manager]
    C --> D[Grant least-privilege workload access]
    D --> E[Distribute via trusted channel]
    E --> F[Use in memory, never telemetry]
    F --> G[Monitor age, access and misuse]
    G --> H{Rotation / compromise?}
    H -->|Scheduled| I[Staged rotation and validation]
    H -->|Leak detected| J[Incident response and rapid revocation]
    I --> K[Retire old version after safe cutover]
    J --> K
    K --> L[Revoke access, audit and securely expire copies]
```

Secrets must be managed from **generation** until they are **no longer usable**, not merely placed into Vault/Kubernetes Secrets. A secret marked “deleted” in the secret manager that still works on the AS/token endpoint until revoked at the target system is **not actually revoked**.

### 4.1. Mandatory inventory attributes

| Attribute | Example | Reason |
|---|---|---|
| `secret_id` / alias | `orders-rs-introspection` | Identifier without containing raw value |
| Owner | Platform Identity Team | Clear accountability |
| Consumer | `orders-api` workloads | Know who to coordinate with during rotation |
| Producer / verifier | AS introspection endpoint | Know where to revoke |
| Environment | Separate prod / staging | No cross-env reuse |
| Scope / privilege | Introspect tokens for Orders audience | Limit blast radius |
| Authentication method | client_secret_basic / mTLS / private_key_jwt | Prepare the right rotation flow |
| Storage location | Secret manager path alias | Trace read permissions |
| Delivery method | CSI volume / env injection / dynamic SDK | How runtime refresh works |
| Current version | `v42` | Verify rollout |
| Created / last rotated | Time metadata | Track age |
| Expiry / rotation policy | Provider-managed schedule | Never use secrets indefinitely |
| Revocation dependency | AS credential registry | Know when old version stops working |
| Rollback constraints | Whether dual-active is supported | Avoid illusory rollback plans |
| Incident playbook | Runbook reference | Response when leaked |

Do not put **secret values**, key material, AT/RT, or unredacted secret paths containing customer data into public inventories/dashboards.

## 5. Classification by impact (blast radius)

Two 256-bit secrets can carry different risks due to different **privileges**:

| Risk tier | Example | Key controls |
|---|---|---|
| **Local to one client** | Confidential client secret with only one grant | Bound audiences/grants, rotate independently |
| **Local to one RS** | RS introspection caller credential | Caller allowlist, least privilege, per-RS secret |
| **For one tenant** | Tenant-specific connector secret | Tenant isolation, per-tenant RBAC, separate key |
| **Multiple RS/tenants** | Shared all-RS introspection credential | Separate identities and scopes, reduce scope |
| **System-wide auth infrastructure** | AS admin credential, token-store DB superuser, master KMS key | Separation of duties, dual control, HSM/KMS, strict auditing |

**Do not share one `client_secret` across all RS instances** just for configuration simplicity. When Orders is compromised, Payments/Inventory permissions should not automatically be lost as well.

### 5.1. A “strong” secret with broad permissions is still dangerous

An unpredictable random secret does not stop an attacker from using it once read. You simultaneously need:

- Appropriate strength/entropy (AS/provider generated if available).
- Binding to identity, endpoint, audience, grant, and policy.
- Restricting secret read access to only the workloads that need it.
- TLS to prevent eavesdropping in transit.
- Executable and verifiable rotation/revocation.
- Access/misuse auditing for early detection.

## 6. OAuth client authentication at token endpoint and introspection

In OAuth 2.0, **client authentication** and **bearer token presentation** are two separate layers:

```text
OAuth Client:
   POST /token
   client authenticates (if confidential and configured)
   grant/RT/other credentials according to flow
   => receives AT

Resource Server:
   POST /introspect
   RS authenticates to AS as authorized caller
   submits AT to be checked
   => receives active true/false metadata
```

A confidential client may use `client_secret_basic` at the token endpoint, while the RS uses a **separate client** with introspect permission at the AS. **Do not share the storefront's token-endpoint client secret as the Orders RS secret** without an explicit delegation/least-privilege design.

### 6.1. Common authentication methods

| Method | Credentials to manage | Rotation notes |
|---|---|---|
| `client_secret_basic` | Client ID + client secret | Rotate secret on AS and RS; Basic auth must go over TLS |
| `client_secret_post` | Client secret in form body | Easily leaks into body logs; use only if profile permits and reviewed |
| `private_key_jwt` | Client private signing key + registered public key | Rotate key/JWK mapping, assertion `aud`/`exp`/`jti` |
| mTLS client auth | Client cert + private key | Rotate cert/key and AS trust/identity binding |
| Workload federation (if supported by AS) | Short-lived identity assertion | Reduces static shared secrets, still manage trust config |

**Do not assume every Authorization Server supports all methods.** The AS must have corresponding client registration, token endpoint/introspection policy, and transport support. Migrating from client secret to private key/mTLS is **changing the authentication model**, not merely swapping an environment variable.

### 6.2. Public clients and confidential clients

SPAs/mobile apps distributed to end users generally **cannot keep a client secret confidential long-term** in the bundle/app. Never embed an RS introspection secret in a mobile app, browser JavaScript, or client-side network requests. The introspection endpoint must be called from a **trusted server workload** with appropriate authorization; clients can use OAuth2 public client flows with PKCE per policy, but **PKCE does not turn client-side code into a safe place to store secrets**.

## 7. Introspection results and how to diagnose credential errors

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_OF_RS_ID_AND_SECRET_REDACTED>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_AT_REDACTED>&token_type_hint=access_token
```

This is an **illustrative RFC 7662 example**. `token_type_hint` is only a lookup hint, not a way to bypass token type controls.

| AS response | Operational meaning | Action |
|---|---|---|
| HTTP 200, `{"active":true,...}` | Caller processed, AT active per AS/caller policy | RS checks aud/scope/tenant/expiry |
| HTTP 200, `{"active":false}` | Token inactive/not visible to caller | RS rejects AT; **exact reason not yet known** |
| **HTTP 401** from AS | RS caller authentication has an issue | Check secret rotation, client_id, AS registry |
| HTTP 403 from AS | RS caller lacks sufficient permissions | Check entitlement/caller policy |
| HTTP 429 | AS/caller is rate-limited | Bounded retry/throttle, do not infer token is invalid |
| HTTP 5xx/timeout | AS/transport unavailable | Fail closed, protect capacity, and investigate dependency |
| TLS handshake/hostname error | Trust channel/cert configuration is wrong | Never disable TLS verification to “fix” it |

**Do not confuse HTTP 401 from the AS with HTTP 401 that the RS returns to the API client.** The RS may return 401 `invalid_token` for an inactive token, whereas an AS HTTP 401 usually indicates faulty caller credentials. Do not increment `expired_token_total` when the RS secret is invalid.

### 7.1. Do not use `active:false` to verify a successful secret rotation

To confirm the **new RS credential** works, use controlled test tokens/flows and verify:

- AS caller authentication passes (no HTTP 401/403).
- AS performs introspection per caller policy.
- Active test AT returns valid metadata for the right audience.
- Inactive test AT properly returns `active:false`.
- No raw token/client secret leaks into logs.

The AS may return `active:false` for an unknown token **even when the caller credential is valid**; seeing only HTTP 200 inactive does not prove end-to-end routing/authorization works for all ATs.

## 8. Secret manager is a distribution point, not the whole security solution

A secret manager/KMS helps control **storage, authorization, audit, and versioning**, but leak paths remain:

- A workload with overly broad permissions can read all secrets.
- A CI pipeline may have permission to export secrets to console artifacts.
- Env vars can leak into process dumps/support bundles/monitoring.
- Application debug HTTP wire logs may record Basic headers or form bodies.
- Agent/APM instrumentation may capture entire requests.
- A secret is rotated in the manager, yet the application keeps the old one in memory.
- The AS has not revoked the old credential even though the secret manager marked the version disabled.

**Grant secret access by workload identity and purpose, not by namespace name or a “all prod pods” role.**

### 8.1. Reference architecture

```mermaid
sequenceDiagram
    autonumber
    participant W as Orders RS Workload
    participant I as Platform Workload Identity
    participant M as Secret Manager
    participant A as Authorization Server
    W->>I: Prove workload identity (short lived)
    I-->>W: Scoped identity/assertion
    W->>M: Fetch orders-rs-introspection secret
    M-->>W: Approved secret version through TLS
    W->>A: POST /introspect + scoped RS credential
    A-->>W: active verdict or caller/auth error
    Note over W,M: Rotate by version; verify application actually reloads
```

### 8.2. Separate three types of permissions

1. **Read credential:** Orders RS workload can read the currently active secret version.
2. **Update/rotate credential:** automation/operator has permission to create a new version per change policy.
3. **Revoke credential at AS:** identity team/automation disables the old authentication method.

Do not grant all three permissions to every pod. An attacker compromising an RS should only be able to use the credentials that a legitimate RS needs, **not arbitrarily create privileged secrets or disable AS registrations**.

## 9. Where to store secrets: comparing options

| Storage option | Pros | Risks/limitations | Recommended scope |
|---|---|---|---|
| Dedicated secret manager | Versioning, audit, IAM, rotation workflows, sometimes dynamic credentials | Depends on service/control plane; runtime still needs loading | Production workloads |
| KMS/HSM | Restricted key access, cryptographic operations, can be non-exportable | Does not replace secret manager for all apps/plain credentials | High-impact keys |
| Kubernetes Secret + encryption at rest/RBAC | Pod/volume and API server integration | Base64 is not encryption; RBAC/etcd/backups must be protected | Controlled delivery layer |
| Mounted secret volume from external provider | Updates volume data, limits env exposure | App must reload; CSI sync semantics vary | Container workloads |
| Environment variable from Secret | Simple, convenient for Spring properties | Can leak via process diagnostics; does not auto-update | Risk-reviewed with restart orchestration |
| OS protected file/keystore | Supports filesystem ACLs, certs/private keys, and permissions | File copies/backups and runtime access need control | VM/bare metal/PKI |
| Source code/config repo | Easy to deploy | **Leak risk via Git, build artifacts, code review** | **Never put raw secrets** |
| Mobile/browser client app | Easy to distribute | Recipients can read/reverse engineer | **Never store confidential client secrets** |

**No option is “invulnerable”.** A secret manager reduces risk, but a secret decrypted for use at the RS usually resides in memory, in the TLS client, or in the process context. If a workload is compromised, assume the attacker can use/read any credential the workload is authorized to access.

### 9.1. Prefer “not creating long-lived secrets” when architecture permits

Order of consideration:

1. **Workload identity federation / short-lived identity tokens** where supported by AS/secret manager.
2. **mTLS / private_key_jwt** using non-exportable private keys or protected key stores.
3. **Dynamic short-lived credentials** with policy/rate limits where supported by the provider.
4. **Static client secrets** that are frequently managed/versioned/rotated with minimal scope.

Private-key auth is not universally better in all scenarios; it introduces PKI/JWK/key-rotation complexity. Choose it only when AS/client support, operational capability, and the threat model justify the benefit.

## 10. Using KMS/HSM for the right purpose

### 10.1. KMS differs from a secret manager

**KMS** manages cryptographic keys and operations (encrypt/decrypt/sign/verify depending on provider). **Secret managers** store/version credential values and authorize fetching them. A provider may integrate both, but the interfaces differ:

```text
AS token metadata
  -> envelope encryption using data key
  -> KMS protects wrapping key

RS introspection client secret
  -> Secret manager stores versioned secret
  -> Workload identity grants read
  -> RS uses secret to authenticate AS call
```

For keys whose operations can run inside an HSM/KMS, **there is no need to export the private key** to the application if the provider/protocol supports remote sign/decrypt. With OAuth `client_secret_basic`, the RS must ultimately be able to present the secret to the AS; encrypt-at-rest alone does not solve runtime compromise.

### 10.2. Envelope encryption

A common model:

```mermaid
flowchart LR
    A[Token store sensitive data] --> B[Encrypt using data encryption key]
    B --> C[Ciphertext in datastore]
    D[KMS key] --> E[Wrap/unwrap data key]
    E --> B
    C --> F[AS read]
    F --> G[Authorize decrypt through KMS]
    G --> H[Decrypt only when needed]
```

Additional governance:

- KMS key policy grants permissions only to AS workloads.
- Key usage auditing and rate/concurrency limits.
- Backup/recovery for the key hierarchy, avoiding key loss that renders the token store unreadable.
- Key rotation/rewrap aligned with ciphertext formats and version metadata; do not “delete the old master key immediately” before migrating.
- Never put decrypted values into debug traces or dumps.

### 10.3. HSM does not verify OAuth permissions on its own

An HSM can sign assertions or protect keys, but the **AS must verify `aud`, `iss`, `sub`, expiration, jti/replay, and client registration** per protocol if using `private_key_jwt`. A cryptographically valid assertion does not mean a valid grant/access policy.

## 11. Workload identity: issuing the right secret to each runtime

In Kubernetes/cloud, a workload can authenticate to the secret manager based on **service account identity**, short-lived tokens, and trust configuration, instead of storing a long-lived “bootstrap vault token” inside the Pod.

```text
orders-rs-prod service identity
    can read secret/orders-rs-prod-introspection/current
    cannot read secret/payments-rs-prod-introspection
    cannot list all secrets
    cannot update, rotate, delete or revoke AS client credentials
```

### 11.1. Workload identity must bind multiple context dimensions

- Trusted cluster/project/account.
- Specific namespace and service account (if used by the provider).
- Separate prod and staging environments.
- Identity token audience/issuer matching the secret manager.
- Token lifetime and issuer key rotation.
- Never allow wildcard service accounts just because the namespace is `prod`.

### 11.2. Metadata service / identity token is not a public resource

An SSRF or Pod compromise can exploit workload identity to call the secret manager with the workload's permissions. Therefore **IAM least privilege** and egress controls remain vital, even without static secrets. Do not claim “there are no secrets so credentials cannot be leaked”.

### 11.3. Measure permissions with negative tests

Test the Orders workload:

```text
read orders-rs-introspection current => allowed
read payments-rs-introspection    => denied
read AS root key                  => denied
create/update secrets             => denied
list all tenant secrets           => denied
```

If a new rule lets Orders read Payments' secret, that is **privilege escalation**, not just a minor configuration bug.

## 12. Kubernetes Secret: base64 is not encryption

A Kubernetes Secret object helps inject data into Pods, but its `data` field is usually **base64 encoding**, offering no confidentiality if someone can read the manifest or etcd. You must protect:

- Encryption at rest for Kubernetes Secret storage/etcd per cluster/provider.
- Kubernetes RBAC on `get/list/watch` Secret, with namespace/service account isolation.
- etcd backups/snapshots and administrative access.
- Secret manifests **never commit raw values** to Git.
- Pod security, exec/debug/ephemeral containers, and permissions.
- Audit secret reads, never log API response bodies.
- Rotation/rollout and verifying the application actually uses the new version.

### 12.1. Reference Deployment sample using `secretKeyRef`

The following manifest **only references** a Secret already created by a trusted provisioning system. It contains no raw secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-rs-prod
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:approved-release
          env:
            - name: ORDERS_RS_INTROSPECTION_CLIENT_ID
              value: orders-rs-prod
            - name: ORDERS_RS_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
          ports:
            - containerPort: 8080
```

**Weakness to accept when using env:** When the Secret is updated, **the running container's process environment does not automatically change**. Orchestrated rolling restart/redeployment and verification that the RS actually uses the new credential are required. Never commit files containing actual `client-secret` values to the GitOps repo.

### 12.2. Mounted volumes and CSI

Some external secret providers/CSI drivers can refresh files inside a volume. However:

1. **The provider updating the file** does not mean the Spring Boot bean holding the secret has reloaded.
2. Depending on the provider, volumes may update via symlink/atomic rename; consumers should handle re-reading and permissions properly.
3. `subPath` mounts and certain sync mechanisms have **update limitations**.
4. The app must support atomic hot reload or controlled rollout restarts.
5. If the secret is a private key/cert, client connection pools/TLS contexts may need rebuilding.

**Do not promise “rotating a Kubernetes Secret makes every app immediately use the new credential”.** Test every delivery adapter and runtime.

### 12.3. Avoid shell echoing secrets

Do not run illustrative commands like `kubectl get secret ... -o jsonpath=... | base64 -d` in pipeline logs, as they can leak raw secrets. Verify rotation via **version metadata and AS authentication canaries**, not by printing secrets to the console.

## 13. Spring Boot: configuring RS introspection credentials

In Spring Security Resource Server (Servlet opaque token), the properties are typically:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
```

In the YAML snippet, `ORDERS_RS_INTROSPECTION_CLIENT_SECRET` is a **variable/secret reference name**, not a secret value. Never put literal credentials in `application-prod.yml`, public Helm values, test snapshots, or pull requests.

Example API permissions must be configured separately:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResourceServerSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApiChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resource -> resource
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

This is **a sample route configuration**, not a complete production setup: CSRF/CORS/session behavior, actuator management endpoints, audience/tenant/object checks, HTTP client TLS/timeouts, and secrets runtime refresh must be reviewed separately.

### 13.1. Configuring the “secret + audience” relationship

A secret successfully authenticated at `/introspect` **does not mean every active AT is valid at the Orders API**. The AS may return:

```json
{
  "active": true,
  "aud": "https://api.example.test/payments",
  "scope": "payments:read"
}
```

The RS must have a separate **audience validator/authorization policy** for Orders. Do not use the RS's `client_id` permissions as data-plane access rights. Rotating the introspection secret **must not loosen audience/scope rules**.

### 13.2. When using a custom introspector bean

Some applications declare a custom `OpaqueTokenIntrospector` to check audience/exp/tenant or collect metrics. If replacing the default bean, preserve **trusted delegation** to the AS and the proper RS authentication method. If code constructs a custom principal without actually introspecting the AT, a proper secret manager cannot save the system.

### 13.3. Do not log Spring `Environment`/`@ConfigurationProperties`

Property binding and exception handling can put secrets into:

- Application startup failure messages.
- `/actuator/env`, `/actuator/configprops` if unprotected/unsanitized.
- Diagnostics/support bundles.
- `@ToString` on configuration objects.
- Debug logs during HTTP client auto-configuration.

Ensure management endpoints are protected, sanitization is tested, and never write `log.info("config={}", config)` with a raw client secret.

## 14. Fetching dynamic secrets and safe runtime reload

One approach is for the workload to fetch the **new secret version** from the manager and rebuild the client credential provider. But these issues must be solved:

| Issue | Test needed to prove |
|---|---|
| Loading new value | In-memory credential actually changes, not just manager metadata |
| Atomic replacement | Never send half old value, half new value |
| In-flight calls | An in-flight request uses a consistent credential version |
| Connection pools | HTTP client/TLS context uses new key/cert version when needed |
| Fallback | If new version fails, handle per rollback/overlap policy, never fail-open |
| Observability | Log version alias, never log raw secret |
| Cache | Principal/positive introspection cache does not mask new credential errors |
| Cleanup | Retired secret version is removed from active provider, not kept forever |

**Do not assume `@RefreshScope` or a file mount update makes every HTTP client hot reload.** Many beans/built clients capture the secret once in their constructor. You must test the exact bean and client lifecycle.

### 14.1. Versioned provider model

```text
CredentialProvider:
    version = v42
    credentialReference = secret-manager://orders-rs/current

    snapshotForRequest():
        get immutable (clientId, secretVersionHandle) pair

On rotation:
    load and validate v43 from secret manager
    build new HTTP auth/client state
    atomic swap v42 -> v43
    retire v42 when approved; audit event
```

This is **design pseudocode**, not a default Spring Security API. If an AS only allows **one active client secret** at a time, atomic swap inside one RS **does not solve the rolling deployment window** across multiple pods; AS-side cutover coordination or another non-disruptive design is required.

### 14.2. Restart-based rotation can still be right

With a moderate number of workloads, **rolling restart** and canary are often simpler and easier to audit than custom hot reload. Conditions:

- The AS accepts the appropriate credential version during rollout or has a cutover plan.
- The readiness probe only reports ready when the RS can authenticate with the AS per the designed canary procedure.
- Never log secrets in startup errors.
- There is a practical rollback method supported by the AS.
- All replicas/regions confirm using the new version before revoking the old version.

Do not treat “Secret object updated” as complete; **consider it done only when the AS accepts the new version and the old version is disabled as planned**.

## 15. Generating client secrets: entropy, length, and serialization

If the AS/provider allows self-generating client secrets, use a **CSPRNG**/provider-approved generator; never use current time, predictable UUIDs, manual passwords, or hardcoded strings in code.

### 15.1. Java 17: CSPRNG example for controlled testing/provisioning only

```java
package com.example.security.provisioning;

import java.security.SecureRandom;
import java.util.Base64;

public final class SecretGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    private SecretGenerator() {}

    // Demo only: do not print production secrets in CI logs.
    public static String generateOpaqueClientSecret() {
        byte[] value = new byte[32]; // 256 random bits before Base64url encoding
        RNG.nextBytes(value);
        try {
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(value);
        } finally {
            java.util.Arrays.fill(value, (byte) 0);
        }
    }
}
```

Note: Zeroing `byte[]` limits **one copy**, but the resulting immutable `String` can remain in JVM memory until GC. With Java/Spring, do not claim you can **absolutely zeroize** all secret memory. Having the secret manager/AS generate secrets according to standards can be safer than each workload generating values.

### 15.2. Ensure secret matches method/provider

Not every AS accepts arbitrary base64url secrets or the same lengths. Check:

- Which types/lengths/formats the credential registration endpoint supports.
- Whether the AS hashes/encodes secrets server-side per policy.
- Whether the client using Basic auth encodes `client_id`/`client_secret` per OAuth standards (do not manually concatenate Basic strings arbitrarily).
- Secrets are transmitted over TLS and redacted.
- Non-ASCII/encoding/URL escaping is tested if permitted by the provider.

**Base64 encoding does not add entropy**; strength comes from the random source and number of random bytes.

## 16. Access control (least privilege) for reading/writing/revoking secrets

Design authorization by **subject, action, resource, environment**:

```text
Subject: workload/production/orders-rs
Actions: read
Resource: secret/production/orders-rs-introspection/current
Conditions: trusted cluster + approved workload identity

Denied:
  write, delete, list-all, read/payments-rs, read/as-root-key
```

For operators:

- Creating/rotating secrets may require approval from another owner.
- Those allowed to view audits should not by default be allowed to read secret values.
- Incident responders can disable credentials at the AS via an audited break-glass workflow.
- Cloud/K8s cluster administration carries broader risk than the application; requires MFA, time-bound privilege, and auditing.
- Never share credentials directly via chat, tickets, or email for “support convenience”.

### 16.1. Periodically verify access policy

Tests should not only ask “can the Orders workload read its secret” but also ask:

1. Payments workload **cannot** read Orders' secret.
2. Staging identity **cannot** read prod secrets.
3. Old/deleted service accounts **cannot** read after offboarding.
4. CI build jobs **do not** have production secret read access if only compiling/testing.
5. Secrets backup operators cannot arbitrarily use AS client credentials.
6. Admin access has traces and approvals per policy.

### 16.2. Secret path does not equal permission

If an IAM policy has `secret/prod/*`, naming something `orders-rs-only` does not restrict access by itself. Secret manager path is a **locator**, while actual permissions reside in provider authn/authz and the AS verifying endpoint.

## 17. Rotation principles: must be changeable without downgrading security

**Rotation** replaces one credential with a new credential, confirms all consumers have switched, and disables the old credential. Rotation is incomplete when you only:

- Create a new secret manager version.
- Update a Kubernetes Secret object.
- Restart one pod.
- See one HTTP 200 from the AS.
- Change a string in `application.yml`.

It succeeds when **the producer/verifier accepts the new credential**, **all intended consumers actually use it**, **the old credential is no longer usable**, and **no request is accepted via a fail-open path**.

### 17.1. Why does “zero downtime” need prerequisites?

A cluster has 10 RS pods; when replacing a secret:

```text
T0: AS accepts v42, all 10 RS pods use v42
T1: secret manager publishes v43
T2: 3 pods use v43, 7 pods still use v42
T3: AS disables v42
T4: 7 old pods receive AS HTTP 401
```

If the AS does not allow `v42` and `v43` to be active simultaneously, **you cannot assume zero-downtime rolling rotation using one `client_id` and one secret slot**. Options must be **verified for actual support**:

1. The AS supports **two active credentials** during an overlap window.
2. Temporarily use **two RS caller identities/client registrations** with equivalent permissions and rotate consumers between them.
3. The AS supports mTLS/key sets with multiple public keys or `private_key_jwt` with overlapping JWKs.
4. Coordinate an atomic cutover/maintenance window with bounded impact if the infrastructure **only supports one credential**.

Do not claim “dual-secret rotation” is an RFC 7662 standard. **RFC 7662 does not require the AS to support multiple client secrets for one client.** This is an AS/provider/registration capability.

### 17.2. Priority principles during rotation

- **No fail-open:** AS 401/503/timeout must never create a fake OAuth principal.
- **Do not resurrect revoked AT/RTs:** rotating RS credentials does not extend tokens.
- **Do not copy overly broad permissions:** new caller identity must keep equivalent or narrower scope/audience.
- **Do not log secrets to compare:** use version aliases + AS canaries.
- **Do not extend overlap indefinitely:** the longer v42 is kept, the larger the blast radius if v42 leaks.
- **Do not automatically roll back to v42 if v42 was compromised:** different from planned rotation.

## 18. Runbook for rotating RS introspection client secret — with overlap

Example: Orders RS currently uses credential `orders-rs-client:v42`, needing to switch to `v43`. **Assume the AS supports two active secret versions or two concurrent client identities**, and the new introspection permissions have been verified.

### 18.1. Step 0 — Preparation and impact assessment

1. Identify **AS endpoint, caller registration, AS provider capability**.
2. List **all consumers**: Orders prod pods/regions, batch jobs, failover/DR test instances.
3. Check for services that may be sharing secret v42 against design.
4. Define rollback plan, overlap duration, change freeze, and revoke permissions.
5. Ensure AS/RS metrics distinguish `active:false` from **AS HTTP 401**.
6. Prepare a synthetic test AT with right audience/scope to verify authn + policy.
7. Confirm secret delivery method and actual restart/hot-reload behavior.

### 18.2. Step 1 — Create new credential without breaking the old one

- Create `v43` in the AS/secret manager via approved automation.
- Keep `v42` active **only if overlap is supported by the AS**.
- Attach version alias/createdAt/owner; never print secrets to logs.
- Verify caller v43 has permission to introspect **the exact set of resources**.
- From a separate test environment, verify v43 can call introspection per policy.

Never create v43 with `introspect:any` permission just to avoid 403; that is privilege escalation.

### 18.3. Step 2 — Deploy canary

Switch one canary Orders RS pod/instance to v43:

```mermaid
sequenceDiagram
    autonumber
    participant O as Rotation Operator
    participant M as Secret Manager
    participant C as Orders RS Canary
    participant A as AS
    O->>M: Publish approved secret version v43
    O->>C: Deploy/reload v43 into canary
    C->>A: Introspect test AT using v43
    A-->>C: 200 active=true (known test AT)
    C->>A: Introspect inactive test AT
    A-->>C: 200 active=false
    C-->>O: Canary auth/metrics passed
```

**With HTTP 200 active:false**, the caller may be authenticated, but permission scope is not guaranteed; you must also use a **known active test AT** belonging to the right caller-audience context. Verify local audience/scope enforcement and no credential leakage.

### 18.4. Step 3 — Rolling deploy across the entire cluster

1. Switch one availability zone/replica set at a time, keeping min-ready pods per SLO.
2. Check AS caller 401/403/429/5xx and introspection latency by region.
3. Monitor the rate of fresh AS verdicts, cache hit/miss, and authorized API requests.
4. Each replica reports a **nonsecret version alias** in deployment metadata/internal health status.
5. Verify no remaining processes, jobs, or DR instances still depend on v42.
6. Run positive/negative AT tests in each region before proceeding.

**Do not rely solely on load balancer readiness** if the health check is just `/health` and does not verify AS caller auth. Use a canary with bounded permissions/traffic and avoid sending real ATs in synthetic probes.

### 18.5. Step 4 — Verified revocation of v42

After all consumers use v43:

- Disable/revoke v42 in the **AS credential registry**.
- Block reading/distributing v42 in the secret manager per retention/audit policy.
- Verify v42 is rejected by the AS (in a test/protected verification workflow) while v43 continues to work.
- Check logs/audits to ensure no AS calls still use v42; never record secrets to identify calls.
- Close the overlap window and record change/audit metadata.

If the AS allows multiple secrets but **does not distinguish versions in access logs**, add caller identity versioning or inventory/provisioning records to verify. Do not conclude “v42 retired” merely because no errors are seen.

### 18.6. Step 5 — Post-rotation

Measure:

```text
AS caller authentication error rate
Introspection valid response rate
RS authentication dependency failure rate
Protected API latency p95/p99
RS replicas with approved credential version
Old credential acceptance: expected = denied after retirement
```

Record the actual revoke timestamp at the AS, not only the secret manager version change timestamp. Review any related user-facing 401/503 spikes; do not infer that client ATs expired if AS caller auth failed.

## 19. Runbook if the AS does **not** support dual-active secrets

You must verify this capability from the AS admin/client-registration interface. You cannot implement dual-secret rotation by assumption.

### 19.1. Option A — Two client registrations

```text
orders-rs-old-client  -> introspection allowed for Orders
orders-rs-new-client  -> introspection allowed for Orders
```

This overlaps by **identity** rather than by secret on a single client, if the AS permits **multiple authorized introspection callers** with equivalent permissions. Once cutover finishes, disable the old client registration. Audit that the AS did not grant extra scopes/grants beyond intent.

### 19.2. Option B — Maintenance/cutover with bounded disruption

If the AS allows only one caller registration/secret and does not support multiple identities, you may have to:

1. Announce and schedule a change window.
2. Ensure full AS/RS monitoring and adequate capacity.
3. Prepare the new secret at the target system and consumer deployment.
4. Execute a coordinated cutover on the AS and RS as atomically as possible.
5. Restore traffic **only after canary auth passes**, never fail-open.
6. On failure, use a recovery procedure supported by the AS; do not assume the old secret is still valid.

**Accepting bounded downtime is more secure** than silently accepting ATs when AS caller authentication fails.

### 19.3. Option C — Switch authentication mechanism

If frequent zero-downtime rotations are required while the AS does not allow secret overlap, consider a more suitable client authentication method such as `private_key_jwt` with multiple registered public keys or mTLS cert rotation per provider. That is a **migration project with dedicated tests**, not just a config toggle.

## 20. Distinguish planned rotation from emergency rotation

| Aspect | Planned rotation | Suspected compromise |
|---|---|---|
| Schedule | Planned change window | Driven by incident severity, prioritizing containment |
| Overlap | Permitted if risk is acceptable and AS supports it | **Minimize as much as possible**, do not retain leaked version for convenience |
| Old privileges | Retire after cutover | Revoke early per incident containment |
| Rollback | Possible if old version is uncompromised and policy permits | Never revert to a suspected leaked version |
| Communication | Ops/Identity/clients | Security incident commander, legal/compliance if needed |
| Evidence | Change logs/deploy audit | Forensic evidence, access logs/credential-use history |
| Scope | Primarily the target credential | Investigate related AT/RT/DB/keys/workloads |

### 20.1. A leaked secret may have been copied many times

Deleting a file from a repository or secret manager **does not make prior copies disappear**. You must revoke at the AS/target verifier and assess all consuming systems. Rewriting Git history can reduce new exposure but does not guarantee removal from forks/caches/CI logs.

### 20.2. Prioritize containment when a secret is actively exploited

Do not wait for a rolling deploy to finish if the old credential is being abused and risk is high. Incident response may accept controlled disruption to revoke immediately; every step must still record who executed it and verify the AS rejects the leaked credential.

## 21. Rollback and avoiding fake “two-phase rotation”

A valid rollback plan must answer:

- Does the AS **still accept** the old credential?
- Was the old credential **compromised**?
- Must **application code / secret references / AS registration** all be rolled back?
- Can the old version be re-enabled while still meeting security policy?
- Who is authorized to approve rollback?
- Which canary proves recovery without expanding permissions?

### 21.1. Suggested rotation state machine

```mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> PREPARED: approved new credential
    PREPARED --> CANARY: deploy/test new
    CANARY --> ROLLOUT: positive + negative tests pass
    ROLLOUT --> VALIDATE: all consumers migrated
    VALIDATE --> RETIRE_OLD: old credential revoked at verifier
    RETIRE_OLD --> COMPLETED: audit + post-check
    CANARY --> RECOVER: failure (planned and old safe)
    ROLLOUT --> RECOVER: failure (planned and old safe)
    RECOVER --> PREPARED: safe retry
    PREPARED --> EMERGENCY_REVOKE: compromise suspected
    CANARY --> EMERGENCY_REVOKE: compromise suspected
    ROLLOUT --> EMERGENCY_REVOKE: compromise suspected
    EMERGENCY_REVOKE --> INCIDENT_REVIEW
```

In the **emergency path**, never force a return to `RECOVER` with a leaked credential. Perform containment and recovery using a **new uncompromised credential**.

### 21.2. Idempotency and concurrency in automation

Rotation automation may be retried if a CI job times out. You need:

1. A **rotation operation ID** without secrets, used to deduplicate.
2. Version transitions recorded atomically in the manager/AS when feasible.
3. Never create 10 secrets because a pipeline retried the same job.
4. Never retire the old credential before consumer readiness is achieved, except in emergencies.
5. When two operators rotate concurrently, locks/approval policies prevent races.
6. Audit logs record **actor, action, approved version alias**, never raw values.

## 22. Expiration, overlap duration, and rotation cadence

There is no mandatory OAuth interval like “30 days for every secret”. Frequency depends on credential type, provider support, exposure risk, automation, and recoverability.

| Credential | Approach |
|---|---|
| RS static introspection secret | Automated/periodic rotation by risk and AS support; revocation on compromise |
| Token endpoint client secret | By client owner, grant scope, and deployed consumers |
| User/client RT | Separate rotation/reuse detection and inactivity/absolute lifetime policy |
| mTLS cert/private key | Per certificate validity, PKI controls, and cert/key rollover |
| Private-key JWT signing key | Key set/JWK rotation and assertion lifetime/replay checks |
| HMAC token-store lookup key | Versioned lookup migration, without breaking lookups for live tokens |
| DB password | Provider-supported dual-user/dynamic credential rotation |
| KMS wrapping key | Rewrap/migration and backup recovery dependency |

### 22.1. Overlap window must be a risk decision

```text
overlap_window >= maximum safe rollout time + verification buffer
overlap_window <= security policy exposure budget
```

This is a **planning guideline**, not an RFC formula. If actual rollout takes longer than the exposure budget, you must **redesign the deployment method**; do not simply stretch overlap indefinitely. For a leaked secret, the exposure budget may be nearly 0.

### 22.2. Track “age” with metadata, not by counting dates in passwords

Secret names or password suffixes like `secret_2026_12_05` do not suffice to verify actual rotation; use version metadata + AS verification logs. Do not expose expiry/rotation schedules in public app responses unnecessarily.

## 23. Client secrets on the Authorization Server: do not store plaintext carelessly

If the organization **owns the AS** and must verify `client_secret`:

- Use a security-reviewed framework/AS provider; **never write an ad hoc authentication protocol**.
- Avoid storing raw client secrets/plaintext in the client registration database if avoidable.
- If using a verifier from a high-entropy secret, use an **approved one-way secret hash/verifier** with proper key management/rate limiting; for human passwords, use adaptive password hashing. Exact storage depends on the AS provider, performance, and threat model.
- If the AS must retain plaintext for some protocol, encrypt at rest, minimize access, and document why hashing is impossible.
- Enforce **constant-time comparison at the appropriate verifier layer** to avoid timing leaks, though do not claim constant-time alone cures all side-channels.
- Rate-limit attempts and audit failed caller auth without logging secrets.
- Allow **multiple credential versions** only when genuinely supported by the AS and per policy.
- Never reuse AS admin secrets for RS callers.

### 23.1. Do not hash client secrets with `SHA256(secret)` and assume it covers all cases

Hashing strategy must consider entropy/guesses, breach impact, rate limits, and provider design. A 256-bit CSPRNG client secret differs from an 8-character user password; however, a bare hash can enable correlation/copying and typically lacks key versioning/secret lifecycle. Rely on a hardened, security-reviewed AS provider/credential registry.

### 23.2. Authentication failure must differ from an inactive token verdict

If a client secret is wrong, the AS should respond per API auth semantics (`401` for unauthenticated callers, or per the AS profile). Do not return `active:false` **merely to hide failed RS caller authentication** if the API contract requires caller auth first; if the AS has different deliberate privacy semantics, document and test them. Separate `as_caller_auth_failed` telemetry from `token_inactive`.

## 24. HMAC/pepper protecting the opaque token store

The AS typically receives high-entropy bearer ATs and must look up token/grant state. Storing raw bearer tokens as primary keys in the DB can turn **database read access into permission to replay every token**.

### 24.1. Lookup digest storage concept

```text
On issuance:
  rawToken = CSPRNG(32 bytes or approved format)
  lookupDigest = HMAC_SHA256(lookupKey_v7, rawToken)
  persist lookupDigest, keyVersion=v7, metadata, state, exp
  return rawToken once through trusted token response

On introspection:
  receive raw token over TLS
  compute allowed versioned lookup digests
  constant-time or indexed lookup as designed
  read token status/exp/grant/caller policy
  return active true/false
```

**This is an example architecture**, not an RFC 7662 mandate for HMAC. Some systems use other hashed random tokens + DB indexes. Core requirement: raw AT/RTs must not be something any DB reader can copy and replay. For **high-entropy** bearer tokens, keyed HMAC also limits precomputed correlation/digest disclosure, though `lookupKey` must be protected.

### 24.2. Java: deriving an HMAC lookup digest in the AS

```java
package com.example.authorization.store;

import java.nio.charset.StandardCharsets;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class TokenLookupDigest {
    private TokenLookupDigest() {}

    public static byte[] derive(String rawToken, SecretKey hmacKey) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            return mac.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8));
        } catch (java.security.GeneralSecurityException exception) {
            throw new IllegalStateException(
                "Unable to derive token lookup digest", exception);
        }
    }
}
```

The example receives `SecretKey` from a protected key provider, **never** hardcoding `byte[] key` in code. Never write `rawToken`/`derive(...)` into logs or metrics. The HMAC output is used for the lookup index/record key inside the AS, not as a new access token; **never put the digest into an `Authorization` header**.

### 24.3. Rotating HMAC keys is more complex than changing an RS secret

Suppose tokens store digests using key `K7`, switching to `K8`:

```text
Existing active tokens:
  digest = HMAC(K7, rawToken)

Newly issued tokens:
  digest = HMAC(K8, rawToken)
```

Because the AS **does not store raw tokens**, it cannot one-way rehash `digest(K7)` to `digest(K8)` without the raw token. Options:

1. Keep lookups for both `K7`/`K8` during a window **bounded by surviving token lifetime**.
2. Issue new tokens using `K8`; look up old tokens using `K7` if the AS knows candidate key versions.
3. Retire `K7` after all tokens still using K7 have expired/been revoked and state/backup issues are addressed.
4. If K7 **is compromised**, execute an incident plan that may revoke all affected tokens and require re-authorization; do not retain K7 merely for convenience.

**Do not abruptly delete K7** while valid ATs still need introspection, unless it is an explicit containment decision. Nor should K7 be kept indefinitely for “backward compatibility”.

### 24.4. Lookup digest version is not a token issuer version

`lookup_key_version` is internal AS metadata, not a trusted client claim sent with the AT. Never let an attacker pick HMAC key versions from arbitrary request headers and force the AS to make unbounded KMS calls. Bounded key rings, rate limits, and lookup policies are mandatory.

## 25. mTLS client private key and certificate rotation

In OAuth 2.0, **mTLS** has two distinct uses to differentiate:

1. **Client authentication**: a workload proves possession of the private key matching a certificate registered/trusted by the AS.
2. **Certificate-bound access token**: an AT is bound to a certificate thumbprint; when the RS receives a request, it must check that the sender's certificate matches the binding per RFC 8705 and the profile.

These two may share related configs but **are not identical**. An RS introspection client mTLS key may differ from the certificate an OAuth client uses to call the resource API.

### 25.1. Certificates are not secrets; private keys are secrets

| Component | Security |
|---|---|
| Public certificate chain | Distributable, but trust/identity/validity must be validated |
| Private key (PKCS#8/PKCS#12/JKS/HSM handle) | Read/sign permissions strictly restricted |
| Truststore | Trust policy: control integrity/configuration |
| Private-key password | Additional secret; does not replace OS/HSM permissions |
| Thumbprint in `cnf` | Token binding metadata; not a secret |

Never place mTLS private keys inside container images; use protected key stores, secret manager/CSI volumes, or HSM/KMS-backed clients if supported by the provider.

### 25.2. Rotation while certificate-bound ATs are still alive

```text
AT1 bound to certificate fingerprint F_old
Client presents certificate F_new after rotation
RS compares F_new != F_old
=> AT1 must be rejected under binding policy
```

**Do not “fix” the RS by temporarily disabling cert binding during overlap.** The OAuth client may need to acquire a new AT bound to `F_new`, while controlling cert/issuer trust overlap per policy. A successful certificate rotation at the TLS layer does not automatically keep existing certificate-bound ATs valid.

### 25.3. Testing mTLS rotation

- New private key matches the certificate, chain, and EKU/profile per AS policy.
- AS authenticates the RS/client with the newly registered certificate.
- Old certificate is revoked/rejected on schedule.
- Old client ATs bound to the old cert are **not** accepted with the new cert.
- Load balancers/proxies do not strip trusted client certificate identity.
- Never trust `X-Client-Cert` from the Internet; if a proxy forwards a header, require a trusted network and strip/overwrite.
- Certificate renewal does not silently change bindings before the client reissues ATs.

## 26. `private_key_jwt`: public key rotation and assertion lifetime

A confidential client can use a JWT assertion signed by a private key instead of a client secret. The AS must register the **public key/JWKS** and bind the assertion to the right client/audience, lifetime, and replay policy.

### 26.1. Do not confuse three kinds of JWT

| JWT | Purpose | Who verifies? |
|---|---|---|
| `private_key_jwt` client assertion | Authenticates client calling the token endpoint or supported AS endpoints | AS |
| JWT access token | Client calling RS in a JWT validation profile | RS |
| DPoP proof JWT | Proves sender key for an HTTP request | RS/AS per endpoint |

An OAuth stack using opaque access tokens **can still** use `private_key_jwt` to authenticate the RS or OAuth client, **without turning the AT into a JWT**.

### 26.2. Key-set rollover with overlap

```text
v1 private signing key -> AS trusts public JWK v1
v2 private signing key -> AS trusts public JWK v2
During approved overlap:
  AS recognizes both v1/v2 (if provider supports)
Client switches to v2
After in-flight assertions and rollout:
  AS removes v1 public key
```

Do not let an attacker-supplied `kid` cause the AS to fetch arbitrary URLs/JWKS. The AS must only use registered trusted key sets and algorithm allowlists, and validate `iss`, `sub`, `aud`, `exp`/`iat`/`jti` per profile. Assertions must be short-lived and protected against replay.

### 26.3. Private-key leak differs from client secret leak

If a private key is leaked, an attacker can mint new assertions until the AS removes the key/registration per policy. Deleting a public JWK does not delete copies of the private key held by the attacker, but **the AS ceasing to trust the key** blocks corresponding assertions. Tokens/grants issued during the compromised window must be reviewed, not just future assertions.

## 27. DPoP private keys and key rotation in opaque token flows

**DPoP** per RFC 9449 is a sender-constraining mechanism. An AT can be opaque to the RS, with the introspection response containing `cnf.jkt` confirming the public key thumbprint bound to the token.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: AT1 + signed DPoP proof with K_old
    R->>A: Introspect AT1
    A-->>R: active=true, cnf.jkt=thumbprint K_old
    R->>R: Verify proof htm/htu/ath/jti/iat and key binding
    R-->>C: Allowed if all checks pass
    Note over C: Client rotates key to K_new
    C->>R: Same AT1 + proof with K_new
    R->>R: K_new thumbprint != AT1 cnf.jkt
    R-->>C: Reject, require newly bound AT
```

Do not treat a DPoP key as a `client_secret`. Key rotation may require **obtaining a new AT bound to the new key**, depending on grant/provider. Never disable `cnf.jkt` or `ath`/`htm`/`htu`/`jti` replay checks just to reduce 401 counts during a rollout.

### 27.1. Client responsibilities

- Protect the DPoP private key in the OS keystore/secure enclave if available.
- Use only in the exact OAuth context; do not copy the key across all user devices.
- Never put private JWKs in logs or frontend debug snapshots.
- Have a process to rotate/reissue ATs per account/session policy.
- Losing the key can make the current AT unusable; the client should handle this with an appropriate OAuth flow.

### 27.2. Losing both AT and sender key

DPoP/mTLS reduces the risk of **AT-only leaks**, but cannot stop an attacker who has **both the AT and the private key or the ability to sign with that key**. Incident response must revoke the AT/grant and rotate/revoke the key according to compromise likelihood.

## 28. JWT/JWE signing keys in a hybrid AS

In a hybrid architecture, the AS may issue:

- Opaque ATs for Orders RS, which the RS introspects.
- JWT ATs for another API, where the RS verifies signatures.
- JWT ID tokens for OIDC.
- JWT client assertions (not ATs).

**Do not mix the rotation schedules** of:

1. AS signing private key/JWKS used for JWT verification.
2. AS HMAC token lookup key used for the opaque token datastore.
3. RS introspection client secret/key.
4. Client DPoP/mTLS sender keys.

### 28.1. When rotating a JWT signing key

The AS can publish overlapping public JWKs with `kid`, start signing with the new key, and keep the old key long enough for previously signed valid tokens, per policy. The RS needs to update its JWKS cache properly with issuer/audience/algorithm allowlists. This **does not directly change** how the RS validates opaque ATs via introspection.

### 28.2. If a signing key is compromised

You may have to remove the key from JWKS/trust and revoke/reissue affected tokens per the incident plan, even if disruptive. For opaque tokens, the scope may differ because they do not rely on JWT signing keys for RS verification. Do not assume rotating a signing key invalidates all opaque tokens.

## 29. Secrets for databases, Redis, and caches

An RS may only need AS introspection; the AS typically needs a DB/token store, Redis, and KMS. These infrastructure credentials can have a **wider** blast radius than RS client secrets.

### 29.1. Database roles

```text
AS token-reader:
  SELECT on token state tables
  no DDL, no superuser

AS token-issuer:
  minimal INSERT/UPDATE on issuance/grant tables

Reporting/analytics:
  aggregate/views only, no raw token credentials

DB administrator:
  break-glass, time-bound access, audit
```

Real systems may need different privilege splits per transaction model, but **never grant `db_owner` or superuser to every microservice**. Even when the DB only stores HMAC digests, token/grant/subject metadata remains sensitive.

### 29.2. Redis AUTH/ACL and token cache

- Redis connections must use TLS and credentials/ACLs scoped to the RS/AS namespace/key patterns.
- Never use raw bearer ATs as Redis keys.
- Consider HMAC token fingerprints/cache keys from a trusted key provider.
- Cap TTL by token `exp` if the introspection response includes `exp`.
- Never let a staging Redis identity access prod.
- Rotate Redis users/passwords per the provider's dual-user/ACL capabilities.
- Never keep stale `active:true` indefinitely just because Redis/AS is unavailable.

### 29.3. DB secret rotation does not mean old connections vanish

Connection pools can hold connections authenticated before rotation. Some databases **do not terminate existing connections** when a password changes; you need a policy to close/migrate sessions, audit, and verify the old credential cannot open new connections. In multi-region setups, check connection pools on every replica.

## 30. CI/CD and Infrastructure-as-Code must not become a secret distributor

**Common leak sources**:

- Accidentally committed `.env` or `application-prod.yml`.
- Helm values containing raw secrets stored in CI job artifacts.
- Terraform state/plans containing sensitive values.
- Shells with `set -x` enabled printing arguments and environment.
- CI debug attachments, test failure screenshots, build output.
- Developers pasting Basic headers/secrets into issue trackers.
- Container image layers containing secrets from Dockerfile `ARG`/`ENV` or `COPY`.
- Build provenance/caches containing secret configs.

### 30.1. Recommended provisioning model

```mermaid
flowchart LR
    A[Reviewed IaC / Git] --> B[Defines secret reference and IAM only]
    B --> C[Deployment]
    D[Approved Identity Automation] --> E[Secret Manager]
    E --> C
    C --> F[Workload with scoped identity]
    F --> G[Authorization Server]
```

GitOps stores **references, policy templates, and non-sensitive IDs**, never raw values. If secrets must be encrypted in Git (sealed/encrypted GitOps workflows), protect encryption keys, RBAC, rotation, and backups, and audit decryption paths; encrypting files does not guarantee private keys are never exposed in pipelines.

### 30.2. CI OIDC federation and permissions

Where supported by the platform, CI can use short-lived OIDC workload identities to obtain deploy permissions instead of long-lived static cloud keys. However:

- Trust policies must bind repository, branch/environment, and workflow identity.
- PRs from forks/untrusted code **must not** receive permission to read prod secrets.
- Build/test jobs typically do not need prod secrets.
- Approval for production rotation is separate from arbitrary builds.
- Secrets must never appear in test artifacts or debug commands.

### 30.3. Secret scanning and false confidence

Pre-commit/server-side CI secret scanning helps detect common credential formats, but opaque tokens can look like random strings. Therefore:

- Scan by context/known prefixes and audited allowlists.
- Use sentinel/fake tokens in test fixtures.
- Review Terraform/Helm/build logs/artifacts and container layers.
- When a scan flags a leak: **treat as exposed until assessed**, do not just delete the commit.
- Never upload a suspected leaked secret to an unauthorized online service to “check if it's real”.

## 31. Logs, tracing, and metrics: redact both requests and exceptions

With introspection, **two sensitive credentials travel on the same outbound call**:

```http
Authorization: Basic <REDACTED_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<REDACTED_BEARER_AT>
```

If you only redact `Authorization`, the `token=...` form body still leaks. If you only redact the request body, the Basic header still leaks. If the RS uses mTLS/private_key_jwt, client assertions/private key material must also be protected.

### 31.1. Allowlist of fields permitted in logs

```json
{
  "event": "oauth_introspection_attempt",
  "request_id": "req-test-019",
  "resource_server": "orders-api",
  "issuer_alias": "primary-as",
  "caller_alias": "orders-rs",
  "credential_version_alias": "v43",
  "http_status_class": "2xx",
  "duration_ms": 35,
  "outcome": "inactive"
}
```

**Only log version aliases from a server-trusted source**; never log actual secrets. `active:false` is the outcome received by the RS, without self-explaining expired/revoked. For HTTP 401/429/5xx, `outcome` must be a **distinct error class**, not inactive.

### 31.2. Check HTTP / APM libraries

- Does an interceptor log full HTTP request/response bodies?
- Does `curl -v`/wire logging in production jobs leak Authorization?
- Does a reverse proxy log query strings/headers/bodies?
- Can exception stacktraces accidentally include a request URL with a `token` parameter?
- Does APM instrumentation capture `Authorization`, `client_assertion`, or request forms?
- Are Actuator `env`/`configprops` sanitized?
- Do structured logs have bounded labels and retention?

**Never use query strings to send bearer ATs or client secrets.** URLs are frequently stored in access logs, browser history, referrers, and proxy caches.

### 31.3. Metric cardinality and privacy

```text
SAFE:
  oauth_introspection_errors_total{
    resource_server="orders-api",
    issuer_alias="primary-as",
    error_class="as_http_401"
  }

UNSAFE:
  oauth_introspection_errors_total{
    client_secret="<actual_value>",
    token="<raw_at>",
    subject="<user_id>"
  }
```

Never use raw tokens, HMAC digests, or arbitrary tenant IDs as Prometheus labels. If forensic correlation is needed, use an event store with ACLs and retention, rather than pushing full credentials onto dashboards.

## 32. Runtime memory, process dumps, and secret exposure

When an app needs to use a credential, it can reside in RAM or an immutable Java `String`. Anyone with permission to read process memory/debug APIs can extract the secret even if it originated from Vault.

### 32.1. Runtime hardening

- Do not allow untrusted users to `exec` into production containers.
- Restrict `ptrace`/debugger/process dump permissions, process namespaces, and host access.
- Control heap dumps, crash dumps, JVM diagnostic endpoints, and support bundles.
- Disable verbose HTTP request body logging.
- Use minimal container privileges, seccomp/AppArmor/SELinux per platform.
- Prevent startup error loggers from dumping environment/config.
- Restrict exception reporting/sentry crash attachments.

### 32.2. GC is not a guaranteed secret-erasure mechanism

In Java, creating a `String` containing a secret and setting the reference to `null` **does not guarantee bytes are cleared from the heap**. Rather than relying on perfect zeroization, prioritize:

1. Fewer secret copies and fewer places it is passed.
2. Short-lived credentials/rotation when possible.
3. Runtime access isolation, log redaction, and dump controls.
4. Non-exportable key operations when supported by the protocol/provider.

### 32.3. Do not print secrets via health checks

Readiness should report **nonsecret status** (config version loaded, canary auth state, dependency health) rather than returning secrets, hashes, or Basic headers. `/health/details` endpoints also need proper authorization, as they can disclose AS endpoint identity and rotation version.

## 33. Backups, disaster recovery, and retained old secrets

A rotation can succeed in the primary region yet fail during failover because the DR environment still holds old v42 or a backed-up AS credential registry.

### 33.1. Components to check for DR

| Component | DR question |
|---|---|
| Secret manager version metadata | Does DR know the latest current and revoked status? |
| AS client registrations | Could a restore roll disabled credentials back to active? |
| AS token store | Could revoked/expired ATs be resurrected by an old backup? |
| HMAC key ring | Which key versions do old tokens still need for lookup? |
| KMS wrapping keys | Can DR decrypt valid data without expanding permissions? |
| TLS/mTLS private keys | Could a compromised certificate/key be accidentally restored? |
| DB/Redis credentials | Do replicas/pools use rotated passwords? |
| Workload IAM | Does the DR deployment have properly scoped secret read permissions? |
| Audit trail | Does restore lose evidence/rotation history? |

### 33.2. Do not “restore” revoked credentials

```text
T0: credential v42 active
T1: v43 issued, v42 revoked at AS
T2: AS database restored from snapshot T0

Danger:
  v42 becomes active again unless revocation state is reconciled
```

**A safe restore must reconcile the credential revocation/rotation ledger**, not merely restore database bytes. If the AS provider supports a tamper-resistant/external revocation store, evaluate that design. Restore tests must prove old caller secrets remain rejected after failover.

### 33.3. KMS key retention vs destruction

Deleting a KMS wrapping key can make data encrypted with that key **unrecoverable**. Conversely, keeping a compromised key indefinitely is also dangerous. You need:

- A ciphertext/key-version map.
- Migration/rewrap with checksums and rollback plans.
- Recovery tests in an isolated environment.
- Crypto-shredding when meeting retention/legal policy, with approvals.
- Never place key recovery material in general-purpose backups with broad read access.

### 33.4. Backup retention must not expand runtime permissions

Backups may contain secret history for recovery. Permissions to decrypt backups must be **separate from the runtime service account**, time-bound, and audited. Never mount the entire secret manager backup into an RS pod “just in case of an outage”.

## 34. Secret manager outage and application strategy

If the secret manager loses connectivity while the RS is running:

- An RS that **already holds** a valid credential in memory can continue using it until AS revocation/expiration per policy.
- A **newly starting** RS may be unable to fetch credentials and should report not-ready/fail closed.
- If a dynamic lease expires, the RS must handle it per provider semantics, never guessing the credential is still allowed by the AS.
- Never automatically fall back to hardcoded/dev fallback secrets.
- Never write secrets to a plaintext “temporary” disk cache without an approved encrypted local cache design.

### 34.1. Distinguish two outages

| What failed? | Consequence | Control |
|---|---|---|
| **Secret manager unavailable** | Cannot fetch/reload new credentials | Bound startup/reload behavior, cached current credential policy |
| **AS introspection unavailable** | RS cannot get new AT verdicts | Fail closed, bounded positive caching, and HA AS |

A healthy secret manager does not guarantee the AS can serve introspection; conversely, a healthy AS does not help an RS caller if the pod lacks credentials. Monitoring must separate the two dependency domains.

### 34.2. Caching secrets differs from caching token introspection

**Credential cache** holds the client secret/key version for the RS to call the AS. **Introspection cache** holds `active`/metadata of ATs after AS verification. The TTL and invalidation of the two are not directly related. Never use the expiry of one as the expiry of the other.

### 34.3. Rotation near an AS outage

Suppose v43 is published but the AS is returning 503:

1. Do not conclude v43 is wrong because the AS is unresponsive.
2. Do not auto-revoke v42 just because rollout time elapsed if the planned rotation is unverified (except emergency compromise).
3. Pause rollout per change policy and monitor dependency health.
4. Once the AS recovers, canary verifies v43 is accepted.
5. Avoid retry storms from many pods reloading/verifying simultaneously.

## 35. Incident response when a secret is leaked

An incident runbook must distinguish **detection**, **containment**, **eradication**, **recovery**, and **post-incident review**. Steps vary by secret type and compromise severity:

### 35.1. Step 1 — Verify without duplicating the secret

- Identify **secret type, alias, provider, version, scope**, and exposure window.
- Never copy the actual secret into issue tickets, group chats, log collectors, or “re-test” in untrusted environments.
- When possible, verify via **version metadata, authorized verification/canary, or provider-supplied internal fingerprint**.
- Collect necessary evidence per incident policy, limiting readers and retention.
- Assess whether ATs/RTs/private keys or data-plane secrets were also leaked.

### 35.2. Step 2 — Containment

| Leaked secret | Containment potentially required |
|---|---|
| **RS introspection client secret** | Revoke/disable AS caller credential, deploy new scoped credential; check for introspection abuse |
| **OAuth client secret at token endpoint** | Revoke client authentication credential, investigate issued grants/tokens |
| **Opaque AT** | Revoke AT/grant per policy; guard caches/deny window; check sender binding |
| **Refresh token** | Revoke RT/token family, session/grant; investigate reuse/rotation |
| **DPoP/mTLS private key** | Remove key trust, reissue bound tokens if needed, revoke old-bound ATs/grants |
| **HMAC lookup key** | Assess token-store digest exposure, version migration, or revoke affected tokens |
| **DB/Redis password** | Rotate DB user/ACL, block network access and active sessions, check for tampering |
| **KMS/HSM privileged credential** | Restrict/disable compromised principal, assess key usage, ciphertext/key custody |
| **CI deploy secret** | Disable credential, review unauthorized builds/deploys and artifacts |

**Changing the RS introspection secret does not revoke stolen ATs.** Conversely, revoking an AT does not address an attacker still holding AS/DB admin credentials.

### 35.3. Step 3 — Verified recovery

1. Provision new secret/key in trusted manager/AS.
2. Deploy clean consumers from verified artifacts/identities.
3. Run canary with valid and inactive test ATs.
4. Verify AS/RS caller errors, HTTP latency, and protected API behavior.
5. Verify the old credential is **genuinely rejected by the AS**.
6. Inspect token/grant issuance, introspection audits, and anomalous data access during the exposure window.
7. Never restore revoked credentials from backups.

### 35.4. Step 4 — Post-incident

- Root cause: hardcoded value, public logs, misconfigured IAM, CI artifact, insider access, image layer?
- Detection latency, containment time, and revoked-credential acceptance time.
- Number of affected consumers and whether user notification/legal review is required.
- Update secret scanning, access controls, rotations, runbooks, and tests.
- Never retain raw secrets in public postmortem documents; use aliases/versions.

## 36. Incident: AS HTTP 401 spike after secret rotation

**Symptoms**:

```text
09:00 version v43 deployed to orders-api canary
09:01 AS /introspect HTTP 401 starts increasing
09:02 Orders 401/503 responses increase
09:03 AS active:false verdict count may decline
```

### 36.1. Hypotheses to check in order

1. Was the new credential version **registered/activated at the AS** before canary?
2. Did the RS actually load v43 or is it still using v42 in memory?
3. Do `client_id` and `client_secret` belong to **the exact same registration**?
4. Did the secret manager payload introduce trailing newlines/whitespace from file formatting?
5. Do client auth methods on AS and RS match (Basic vs mTLS vs private_key_jwt)?
6. Do the AS endpoint/region share the same credential registry or replication state?
7. Did the RS HTTP client drop the Basic header across a redirect/proxy?
8. Was a secret value double-base64-encoded/improperly escaped?
9. Did the AS disable the old credential too early before rolling rollout?
10. Are multiple beans/introspectors using different secrets across security chains?

### 36.2. Actions

- Halt rollout per change policy until resolved.
- Check **version aliases** from secret manager and AS registry without printing raw values.
- If v42 is uncompromised and the AS allows overlap, a controlled rollback may be used.
- If v42 was compromised, **do not re-enable**; execute incident/new credential handling.
- Test `active:true` for a known test AT using caller v43 after fixing, not only `active:false`.
- Never disable introspection/permitAll or map AS HTTP 401 to “user token expired”.

### 36.3. Distinguish AS HTTP 401 from API HTTP 401

The RS might return API 401 from AuthenticationEntryPoint when an AS caller 401 occurs; some systems map it to 503. **You must inspect your own application's filter/exception translation**, not infer from the outward status. When the AS caller fails, logs/metrics need reason `AS_CALLER_AUTH_FAILED`, not `TOKEN_EXPIRED`.

## 37. Incident: secret manager version is right but RS still uses the old version

### 37.1. Symptoms

```text
Secret manager current = v43
Kubernetes Secret object = v43
Some RS pods still send AS caller credential v42
AS v42 revoked => HTTP 401 for only some pods
```

### 37.2. Common causes

- Container uses environment variables read only at startup.
- Spring Boot bean/HTTP client captures the secret once.
- CSI mounted file updated, but the app did not reload.
- `subPath` or provider sync semantics prevent updates.
- One region has not rolled out / a DR Pod still runs the old image.
- Connection pool/auth interceptor holds stale credentials.
- Cache management/status only reports manager `current` rather than **loaded version**.

### 37.3. Safe verification

Attach a **nonsecret credential version alias** in deployment metadata and **internal, authenticated** process health details, without raw secrets. Canary calls the AS with a test AT. Compare the count of pods still on the old alias with AS caller auth failure audits per region.

### 37.4. Fix

Restart/reload clients using a tested method while preserving capacity and readiness. If hot reload is needed, implement an atomic immutable credential snapshot and connection/client state rebuild. Do not fetch a fresh secret on every unbounded request if secret manager QPS/latency cannot sustain it.

## 38. Incident: opaque token leaked in logs, client secret not leaked

```text
RS/gateway log contains:
  Authorization: Bearer AT_COMPROMISED

AS introspection client secret remains protected.
```

**Primary risk:** The AT is a bearer credential; an attacker can replay the AT while it remains active and not sender-bound (or if they also hold the key). They do not need the RS introspection secret to call the API as the client.

### 38.1. Response

1. Stop logs from continuing to capture the Authorization header.
2. Identify affected tokens/grants via authorized audits.
3. Revoke ATs/grants per AS policy, checking RS cache freshness.
4. If needed, rotate RTs/sessions per compromise scope.
5. Check for unauthorized API access during the exposure window.
6. Ensure copies are deleted/masked in the log platform per policy without destroying required evidence.

### 38.2. Why not rotate the RS secret instead of revoking ATs?

The RS secret only authenticates **the RS when querying the AS**. Someone holding the AT can still call the RS; changing the RS secret does not make the AS mark `AT_COMPROMISED` inactive. You must revoke the affected token/grant/credentials directly.

## 39. Incident: attacker has both client secret and token-store DB read

This is a **compound compromise**: the attacker can impersonate an RS caller and inspect token metadata, while DB read access can expose grants/subjects/states. Blast radius depends on:

- Does the DB store raw AT/RTs or digests with a separate key?
- Is the AS caller allowed to introspect all tokens or limited to specific audiences?
- Are rate limits, auditing, and token-existence privacy enforced?
- Does the DB reader have access to the HMAC/pepper key?
- Are secret manager/KMS roles separated from DB roles?

### 39.1. Handling steps

1. Revoke the exposed RS caller credential.
2. Restrict the compromised DB principal/network and preserve logs.
3. Assess whether raw AT/RT/key material was extracted.
4. If token material was leaked, revoke affected tokens/grants per incident plan.
5. If the HMAC/pepper key leaked, assess lookup rotation and token lifetime/migration.
6. Check AS audits for enumeration/introspection abuse.
7. After recovery, strengthen separation between DB/key/RS caller privileges.

Do not assert “the DB only stores digests so surely no tokens were stolen”; examine entropy, key access, related backups, and live process compromise.

## 40. Metrics/SLOs for secret management

Recommended metrics should have **low-cardinality labels** such as `service`, `environment`, `credential_type`, `version_state`, and `error_class`, never raw secrets or token/user/tenant identifiers.

| Recommended metric | Type | Meaning |
|---|---|---|
| `oauth_secret_rotations_total` | Counter | Number of rotation operations completed/failed |
| `oauth_secret_rotation_duration_seconds` | Histogram | Time from preparation → retiring old credential |
| `oauth_secret_age_seconds` | Gauge | Age of current secret version per metadata |
| `oauth_secret_version_replicas` | Gauge | Number of replicas that have loaded the approved version |
| `oauth_as_caller_auth_errors_total` | Counter | AS HTTP 401/403 due to caller auth/policy |
| `oauth_introspection_dependency_errors_total` | Counter | Separate 429/5xx/TLS/timeouts |
| `oauth_introspection_verdicts_total` | Counter | AS HTTP 200 boolean active/inactive |
| `oauth_secret_manager_fetch_errors_total` | Counter | Secret manager IAM/network/decode failures |
| `oauth_credential_retirement_lag_seconds` | Histogram | Time from all-consumers-ready → old credential revoked |
| `oauth_unauthorized_secret_reads_total` | Counter/audit aggregate | Denied attempts if provided by provider, with appropriate permissions |

**These are suggested names**, not built-in framework metrics. In particular, `oauth_as_caller_auth_errors_total` **does not mean inactive token**. Never attach client_secret, raw AT, JWT assertion, key fingerprint, or arbitrary secret paths to Prometheus labels.

### 40.1. Illustrative SLOs/invariants

```text
Rotation:
  All approved RS replicas load v43 before v42 retirement
  Old caller credential rejected after documented cutoff

Availability:
  AS introspection availability follows defined SLO
  No fail-open on AS caller auth failure

Confidentiality:
  Zero raw bearer/client secrets in logs, traces, metrics or build artifacts

Incident response:
  Containment and revocation time tracked per credential risk tier
```

There is no universal SLO like “rotate every secret in 60 seconds”. For planned rotation and emergency revocation, **goals and feasibility differ**. Choose thresholds based on threat model, provider capabilities, AS/RS topology, and orchestration rights.

### 40.2. Reliable alerting signals

- Secret version exceeds policy age with no rotation schedule/owner.
- Number of RS replicas loading v43 fails to rise during rollout.
- AS HTTP 401/403 spike coinciding with rotation timing.
- Old credential still accepted by the AS **after** the retirement deadline.
- Secret manager denied-read spike or unusual access from an unfamiliar identity.
- Valid introspection verdicts drop to zero while AS errors rise.
- CI/observability sentinel exposes a credential string.
- Rotation automation runs concurrently/with anomalous duplicate operation IDs.

**Do not alert on every `active:false` as a “secret leak”**: that is usually an inactive token per policy, not a broken caller secret.

## 41. Testing secret rotation across three layers

Do not rely solely on “secret manager current version=v43”. You must test **provisioning, runtime credentials, and the AS verifying endpoint**:

| Layer | Test | Evidence |
|---|---|---|
| **Secret manager/IAM** | v43 exists, Orders workload can read it, Payments/staging cannot | Proper distribution permissions |
| **RS runtime** | Orders pod actually loads v43, new requests use version v43 | App does not retain secret v42 |
| **AS credential verifier** | v43 auth succeeds, v42 fails after cutoff | Actual revocation at target system |
| **OAuth data plane** | Valid AT introspected, inactive AT rejected; scope/audience preserved | Rotation does not break API security |
| **Telemetry** | AS HTTP 401/errors separated from AT inactive | Accurate incident classification |

### 41.1. Unit test: version state machine

When rotation automation has a state machine, verify:

```text
Given:
  current version v42
  AS supports approved overlap
  desired v43

When:
  new credential v43 provisioned and canary passes

Then:
  state => ROLLOUT
  old v42 remains allowed only until all consumers have migrated

When:
  all consumers report v43 and AS test passes

Then:
  retire v42 at AS
  state => COMPLETED only after old v42 is rejected
```

Failure tests:

```text
v43 creation fails         => no new rollout
AS v43 canary HTTP 401     => pause/recover, no fail-open
Secret manager v43 read fails => pod not ready as designed
1 region still uses v42    => do not claim completed
Old v42 still accepted     => retirement verification fails
AS does not support overlap => use alternative plan, not pretend active v42/v43
Credential compromised     => emergency revoke path, not blind rollback
```

**Assert state and side effects**, not just exception types or log messages. Every transition should carry an operation ID to test retry idempotency.

### 41.2. Concurrent rotation test

Two automation invocations attempt to rotate `orders-rs` at the same time:

```text
rotate request A with operation_id=rot-2030-04
rotate request B with operation_id=rot-2030-04

Expected:
  exactly one generated version and one approved transition
  no double retire / no accidental re-enable old credential
  idempotent replay returns existing operation state
```

If operation IDs differ while the same secret is rotating, lock/compare-and-swap/version preconditions must prevent two conflicting rotations. Without that mechanism, automation can easily disable a credential that new pods are actively using.

## 42. HTTP integration tests for introspection secret rotation

**Principle:** use a test RS and a test AS endpoint/stub with **request authentication behavior** matching the production contract; do not use fake `@WithMockUser` or `MockMvc.with(opaqueToken())` to “test client secrets” because they bypass HTTP introspection.

### 42.1. Standard fixture data

```text
AS endpoint: https://auth.example.test/oauth2/introspect
RS client ID: orders-rs-test
RS credential v42: TEST_ONLY_OLD_SECRET
RS credential v43: TEST_ONLY_NEW_SECRET
Opaque AT: AT_TEST_ONLY_ACTIVE
Expired AT: AT_TEST_ONLY_INACTIVE
```

These are **fixture names**, never used in production and never committing actual AS secrets. In CI, you can use an AS stub or an isolated test AS registering dedicated test credentials.

### 42.2. AS auth matrix

| Credential | AS state | Request | Expectation |
|---|---|---|---|
| v42 | Before rotation | Active test AT | AS caller auth passes, AT active per fixture |
| v43 | Not yet registered | Active test AT | AS caller auth rejects (do not infer AT expired) |
| v43 | During overlap | Active test AT | AS caller auth passes |
| v42 | During overlap | Active test AT | Passes **only if AS supports overlap** |
| v43 | After rollout | Inactive test AT | Caller auth passes, `active:false` |
| v42 | After retirement | Active test AT | Caller auth **rejects** |
| v43 | After retirement | Active test AT | Caller auth passes |
| Wrong ID + v43 | Any time | Active test AT | Caller auth rejects |
| Missing client auth | Any time | Active test AT | AS policy rejects |

### 42.3. HTTP-level test assertions

1. RS uses **HTTPS** (except isolated HTTP localhost test stubs).
2. POSTs to the exact trusted `/introspect`, `Content-Type: application/x-www-form-urlencoded`.
3. RS caller auth method is correct (Basic/mTLS/private_key_jwt per AS registration).
4. Old/new version tests must not print secrets in assertion failures.
5. `active:true` for a valid token does not bypass audience/scope checks at the RS.
6. `active:false` creates no principal even if the new caller secret is valid.
7. AS HTTP 401 from wrong caller **does not increment `token_inactive`**.
8. AS HTTP 429/5xx/timeout **creates no fallback principal**.
9. Confirm the protected controller does not execute if introspection cannot be verified.
10. Verify outbound retries have a budget and do not endlessly resend the same client secret.

### 42.4. Mock AS does not replace proof that the AS provider supports overlap

MockWebServer/WireMock can be configured to return 200 for both v42/v43, but **that is stub behavior**. Only an AS conformance test in the provider/test deployment environment proves actual AS support for dual credentials. Never ship a zero-downtime plan just because a fake stub returned success for both.

## 43. Unit testing HMAC lookup key rotation

For the HMAC digest in section 24:

```java
package com.example.authorization.store;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class TokenLookupDigestTest {

    @Test
    void sameTokenWithDifferentKeysGetsDifferentDigests() {
        // Keys here are public test fixtures, never production key material.
        byte[] k7Bytes = "TEST_ONLY_KEY_V7_32_BYTES_LONG_AAA"
            .getBytes(StandardCharsets.UTF_8);
        byte[] k8Bytes = "TEST_ONLY_KEY_V8_32_BYTES_LONG_BBB"
            .getBytes(StandardCharsets.UTF_8);

        var key7 = new SecretKeySpec(k7Bytes, "HmacSHA256");
        var key8 = new SecretKeySpec(k8Bytes, "HmacSHA256");

        byte[] d7 = TokenLookupDigest.derive(
            "AT_TEST_ONLY_TOKEN", key7);
        byte[] d8 = TokenLookupDigest.derive(
            "AT_TEST_ONLY_TOKEN", key8);

        assertFalse(Arrays.equals(d7, d8));
        assertArrayEquals(d7, TokenLookupDigest.derive(
            "AT_TEST_ONLY_TOKEN", key7));
        assertEquals(32, d7.length);
    }
}
```

This test only proves HMAC is deterministic per key and token; it **does not** prove token store migration/DB indexes work. An integration test is needed:

```text
AS issues AT1 under K7
AS starts issuing new ATs under K8
AS can still introspect AT1 using bounded K7 lookup
AT1 expires/revoked
AS stops requiring K7
K7 retired
AS rejects AT1; newly issued AT2 under K8 remains valid
```

**Security checkpoint:** If K7 is compromised, do not let a “wait for ATs to expire” policy prolong use of a leaked key when the threat model calls for emergency revocation.

### 43.1. Do not expose the HMAC key ring through the AS introspection API

The AS client does not need to know `lookup_key_version`, HMAC key aliases, or lookup internals. The API returns `active` and permitted metadata. Test that HTTP responses do not leak key versions/secret store keys to reduce enumeration/correlation.

## 44. Kubernetes/IAM tests: from permissions to rollout

A staging environment test can verify:

```text
Given workload identity orders-rs-staging:
  read staging/orders-rs-introspection   -> allowed
  read staging/payments-rs-introspection -> denied
  read prod/orders-rs-introspection      -> denied
  list-all-secrets                       -> denied
  write/disable current secret          -> denied
```

Test secret update:

```text
1. Manager current version changes to v43.
2. Kubernetes delivery method reports new data.
3. Orders RS pod is restarted or reloads according to implementation.
4. RS in-memory/current loaded version alias becomes v43.
5. RS canary authenticates AS with v43.
6. Old v42 revoked only when planned cutover requirements met.
7. Recreate pod in a second availability zone: it must load v43.
```

**Never verify the loaded version by printing the secret.** Compare trusted aliases/deployment metadata and AS canaries. With CSI/files, test behavior on the actual driver/provider version, because volume refresh does not equate to bean hot reload.

### 44.1. Backup/failover tests

- Restore the AS credential registry from an old snapshot, then reconcile the retirement ledger; v42 remains rejected.
- Fail over the secret manager region; Orders still reads only its scoped secret.
- Restart all RS pods while the manager is unavailable; never fall back to dev credentials.
- Restore the token store with expired AT records; AS still returns inactive per `exp` and grant policy.
- KMS unavailable; fail closed or degrade strictly per provider policy, never logging raw ciphertext/keys.

## 45. Chaos/fault tests: AS and secret manager failing together

Because opaque token authentication typically depends on the AS, fault tolerance must be tested **without loosening permissions**.

| Fault | Safe expectation |
|---|---|
| Manager disconnects before Pod startup | Without credentials, Pod does not pretend to be ready |
| Manager disconnects while Pod uses valid credential | Cache/reload behaves per policy, no secret leak |
| Manager returns new version not yet active at AS | Canary detects 401, rollout pauses |
| AS HTTP 401 due to old client secret | Fail closed; classify as caller auth error |
| AS HTTP 403 due to wrong caller permissions | Fail closed; never broaden introspection permissions |
| AS HTTP 429 due to rate-limit | Bounded retry/backoff, never “cache active” indefinitely |
| AS HTTP 503/timeout | Never create an unverified principal |
| TLS cert error | Never disable certificate/hostname verification |
| Secret file read halfway | Atomic file/reload protocol; never use partial credentials |
| Rotation automation killed mid-rollout | Recover per state machine, never auto-retire old |
| Secret manager old version disabled early | Report error, recover if safe; never fail-open |
| Two pods load two versions | Allowed only during planned overlap; monitor mismatch |
| Old KMS key version deleted while ciphertext still in use | Recovery failure detected; migration plan in place |
| HMAC K7 revoked while AT1 not yet expired | Controlled token lookup failure/incident policy |
| DPoP key rotates but client keeps using AT bound to old key | Reject, client reissues AT |
| New mTLS cert not yet trusted by AS | Fail closed, retry/rollback per policy |
| Telemetry exporter unreachable | Authentication still decides accurately, metric capture bounded |

### 45.1. Never “chaos test” with real production secrets in untrusted environments

Tests must use an isolated AS, synthetic tokens/certs, and a non-prod secret manager namespace with equivalent policies. In production, if running a game day, require change approval, blast-radius limits, and a rollback plan. Never call API endpoints with bearer tokens copied from real users to verify rotation.

### 45.2. Outward HTTP expectations do not automatically equate to AS errors

The RS API may map AS credential/availability errors to 401/503 depending on SecurityFilterChain/custom error handlers. **You must test the application's actual HTTP behavior**; however, regardless of outward status, **never create an authenticated principal or execute a protected action** without a valid verified status.

## 46. Multi-tenant, multi-RS, and multi-region operations

A system has:

```text
AS: primary-oauth
  orders-rs       -> credential/orders-rs-prod
  payments-rs     -> credential/payments-rs-prod
  inventory-rs    -> credential/inventory-rs-prod

Regions:
  ap-southeast
  eu-west

Tenants:
  tenant-blue, tenant-red, ...
```

Do not use a shared `oauth-super-reader` credential across all RSes and tenants. Caller identities at the AS should bind introspection rights to the needed resources/registrations, along with audience/tenant policies per provider.

### 46.1. Scope rotation accordingly

| Scope | What must be coordinated |
|---|---|
| One RS / one region | Canary region, traffic shift, region's AS endpoint |
| One RS / multiple regions | All replicas and DR failover registrations |
| One client grant / multiple RS | Assess impact on tokens/audiences and caller policies |
| One tenant connector | Tenant authorization, secret isolation, and privacy |
| AS master credential / KMS | Multiple services, encrypted data, dual control, DR recovery |

**Rotation does not mean replacing all tenant keys.** If a secret belongs only to the Orders caller, Payments does not need to reload credentials unless an incident proves sharing or dependency. Limit blast radius to reduce operational errors.

### 46.2. Client-sent Tenant ID is not secret authority

If a request carries `X-Tenant-ID: tenant-blue`, never use that value to automatically select secret manager path `secret/prod/tenant-blue/*` **before authenticating and authorizing**. An attacker could try another tenant to fetch secrets or turn the RS into a confused deputy.

A safe tenant-specific secret lookup requires:

1. Caller identity is verified.
2. Grant/authorization policy for the tenant has been checked.
3. Secret path is chosen from a **trusted server-side mapping**, never from raw headers.
4. IAM/KMS policies enforce tenant/resource isolation.
5. Logs do not print arbitrary tenant-specific secret names/values.

### 46.3. Avoid “region split-brain” during rotation

One AS region already accepts `v43`, while another AS region has not synced the registration:

```text
RS AP -> AS AP -> v43 accepted
RS EU -> AS EU -> v43 HTTP 401
```

Verify:

- AS credential registry replication/update propagation.
- Region-specific IAM/secret manager version distribution.
- AS caller authorization mapping per region.
- RS loaded version and HTTP client restarts.
- Whether fallback/DR routing uses the right trusted issuer endpoint.

**Never forward raw ATs to a foreign AS region just because one endpoint is returning 401**, if client/issuer/audience policy disallows it. Routing must be determined by trusted config and architecture.

## 47. Secret Management test matrix

This matrix specifies **conditions, risks, and expected outcomes**, covering the lifecycle from privilege assignment to leak response.

| Test | Condition | Expectation |
|---|---|---|
| Initial RS caller secret | AS v42 active, RS uses v42 | Introspection works properly |
| Wrong RS `client_id` | Secret right but ID wrong | AS rejects caller |
| Wrong RS `client_secret` | ID right, secret wrong | AS rejects caller |
| Missing AS caller credentials | POST introspection without auth | AS policy rejects |
| Wrong AS endpoint | Host not on allowlist | RS does not send AT/secret |
| Invalid TLS cert | AS cert chain/hostname wrong | RS fails closed |
| AS HTTP 200 active:false | Caller processed, AT inactive | RS rejects AT, does not report caller 401 |
| AS HTTP 401 | Caller secret wrong | Separate dependency/caller error |
| AS HTTP 403 | Caller lacks permission | Do not increment token inactive on auth failure |
| AS HTTP 429 | Rate limit | Bounded retry, no fail-open |
| AS HTTP 503 | Dependency down | Do not create principal |
| AS timeout | No token verdict | Do not create principal |
| AS `active:true` wrong audience | AT used on wrong API | RS rejects audience |
| AS `active:true` missing scope | AT right audience but lacks permission | RS 403 per policy |
| Staging identity reads prod secret | IAM misconfig | Deny |
| Orders workload reads Payments secret | Cross-service privilege | Deny |
| Runtime workload tries to update secret | IAM write privilege | Deny |
| Untrusted CI PR reads prod secrets | Pipeline trust policy | Deny |
| Operator without MFA/approval | Admin secret update | Deny |
| Secret manager current v43 | RS has not reloaded | Test detects v42 still loaded |
| Environment secret update | Pod not restarted | Do not assume auto-reload |
| CSI file updated | Bean/HTTP client not refreshed | Test detects stale client state |
| AS supports dual-active v42/v43 | Planned overlap | Both pass only during approved window |
| AS supports only one secret | Planned rotation | Alternative cutover, no simulated overlap |
| Canary v43 AS caller 401 | Credential mismatch | Pause rollout |
| Canary v43 AS returns active:false for known active AT | Wrong permissions/policy | Do not treat canary as successful |
| v43 all consumers ready | Planned retirement | Revoke v42 at AS |
| Old v42 still accepted after cutoff | Retirement incomplete | Test FAILS, alert |
| New v43 rejected after retirement | Bad rollout | Test FAILS, recovery |
| Compromised v42 | Emergency incident | Never re-enable/roll back v42 |
| Rotation retried same operation ID | Automation retry | Idempotent, no multiple versions created |
| Two competing rotation jobs | Concurrent operations | Lock/compare-and-swap prevents race |
| AS 401 after secret rotation | Caller error | Do not tag user AT expired |
| Wrong secret version + cache positive hit | RS cache | Canary test must force fresh introspection |
| Fresh active AT from AS | New caller secret | Scope/aud/tenant still enforced |
| AT leaked in gateway logs | Bearer stolen | Revoke AT/grant, not just change RS secret |
| RT leaked | Refresh credential stolen | Revoke RT/family/session per policy |
| DPoP private key leaked | Sender key stolen | Rotate key and reissue/revoke bound ATs |
| mTLS cert renewed | Cert fingerprint changed | Old certificate-bound AT not silently accepted |
| private_key_jwt key rotation | AS JWKS contains old/new | Verify trusted keys/algorithm and stop old trust |
| JWT signing key rotation | AS also issues JWT | Does not automatically revoke opaque AT |
| DB token store raw AT present | DB reader compromised | Test flags bearer replay exposure |
| DB token store HMAC digest | DB read only | No raw bearer from index; protect HMAC key |
| HMAC K7 → K8 | Old AT still within lifetime | Versioned lookup works during approved overlap |
| HMAC K7 deleted too early | Old AT lookup broken | Test alerts/unplanned auth failures |
| HMAC K7 compromised | Key security incident | Revoke/migrate per incident plan |
| Redis cache token key | Raw AT as key | Test FAILS |
| Cache positive TTL beyond `exp` | Stale active AT | Reject/fix cache |
| DB password updated | Pool still has old sessions | Reconcile sessions/new connections |
| KMS key old version required | Encrypted records remain | Rewrap before destroy |
| AS registry restored before revocation | DR stale snapshot | Old v42 remains disabled after reconciliation |
| DR pod starts with v42 | Failover | Must load approved v43 or fail closed |
| Secret manager down at startup | No cached current secret | Not ready/fail closed |
| Secret manager down after startup | Existing scoped credential valid | Follow bounded cache/lease policy |
| Secret manager serves partial file | Non-atomic write | Reject partial/inconsistent credential |
| Debug HTTP wire logs enabled | Basic header/body present | Redaction tests FAIL if raw secret logged |
| Actuator env/configprops exposed | Secret config | Access control/sanitization tests |
| Heap dump generated | Credential in RAM | Access/retention/encryption controls |
| CI build artifact contains secret | Pipeline leak | Scan FAILS, incident review |
| Terraform state contains secrets | IaC backend | Encrypted/restricted storage + controls |
| Container image layer includes secret | Build stage leak | Scan FAILS; rebuild/rotate |
| Prometheus labels contain secret | Telemetry leak/cardinality | Test FAILS |
| Traces contain AT or Basic header | Telemetry leak | Test FAILS |
| Fake token sentinel | E2E logging test | Sentinel absent from logs, metrics, traces |
| Same secret used in multiple RS | Blast radius | Inventory flags shared credential |
| Tenant chosen from raw header | Secret manager lookup | Reject unauthorized/confused deputy |
| AS region A trusts v43, B trusts only v42 | Replication lag | Canary catches split-brain |
| Secret stored as base64 in Git | Misunderstanding encryption | Test/security review FAILS |
| Private key in frontend app | Untrusted client storage | Security review FAILS |
| Long-lived secret without owner/rotation | Inventory gap | Policy alert |
| Successful rotation but old value not revoked | False completion | Rotation state not COMPLETED |

### 47.1. Mandatory test groups that should appear in the pipeline

**A — IAM/Storage:** Workload reads only its exact secret, cannot list/update other secrets; prod/staging separated.

**B — Runtime:** New manager version is genuinely loaded into the HTTP client; canary makes an authentic introspection request.

**C — Rotation:** New succeeds, old fails after cutoff; if dual-secret support is absent, pipeline does not assume it.

**D — Security semantics:** AS 401 differs from `active:false`; expired/revoked tokens receive no principal; scope/audience/tenant guards are never bypassed.

**E — Failure/Privacy:** AS/manager/KMS outages fail closed; telemetry, backups, images, and logs never leak raw credentials.

## 48. Common misconceptions about secret operations

**“Opaque tokens do not need protection because nobody can read the claims.”** False. Opaque bearer tokens can still be replayed.

**“`client_id` is a secret.”** Not by default; `client_secret` or a private key is the credential used to authenticate.

**“RS introspection secret and a user's access token are the same thing.”** False. They authenticate different entities/flows.

**“Changing the RS client secret automatically expires leaked ATs.”** False. ATs/grants must be revoked separately.

**“Revoking an AT rotates the OAuth client's client secret.”** False. Different layer and different verifier.

**“Every AS can hold two `client_secret`s at the same time.”** No. Provider capability must be verified.

**“Zero-downtime rotation is always achieved via rolling restart.”** Not if the AS allows only one active credential while pods use two versions.

**“Secret manager current=v43 means the RS pod is using v43.”** No. Env vars/beans/HTTP clients may still hold v42.

**“Updating a Kubernetes Secret automatically updates Pod environment variables.”** No. A running process's env generally does not change.

**“Mounting a secret file via CSI means the app automatically loads the new key.”** No. The app/client must support reload or restart.

**“Kubernetes Secret base64 is encryption.”** No. It is encoding; RBAC/encryption-at-rest and backup protection are required.

**“A long random secret can safely be given superuser permissions.”** No. Entropy does not replace least privilege.

**“All tokens/keys share the same rotation period.”** No. ATs, RTs, client secrets, DPoP keys, mTLS certs, HMAC keys, and KMS keys have different lifecycles.

**“If a DPoP key is lost, you can keep using the AT with another key.”** Not if the AT is bound to the old key; a new token per flow is required.

**“A new mTLS cert can automatically reuse all old cert-bound ATs.”** No, when the thumbprint binding does not match.

**“The AS signs JWTs, so the RS introspection client secret is also the JWT signing key.”** No. Separate key/credential roles.

**“An opaque token requires no keys at all for the AS to manage.”** A signing key is not mandatory, but the AS may still use HMAC/encryption/KMS/DB credentials.

**“An old HMAC digest can be rehashed to a new HMAC key without the raw token.”** Not normally; migration/dual-lookup/expiry design is required.

**“Having HMAC token digests in the DB means a DB compromise is harmless.”** No. Metadata/grants remain sensitive, and an attacker may have keys/other access.

**“Hashing tokens is enough; TTL/revocation status is unnecessary.”** No. Checking `exp`/state/grant and caller policy is required.

**“KMS means the client secret is never in application memory.”** Not if the protocol requires the app to present a shared secret.

**“HSM signing an assertion means client audience and grant were checked.”** No. The AS still validates protocol claims/client policy.

**“Private keys are encrypted at rest so they can be mounted to all Pods.”** No. Runtime access must still be restricted.

**“An `.env` removed from the latest Git commit is safe.”** No. The secret may remain in history, forks, CI caches, and logs.

**“Secret scanning reporting nothing means all secrets are safe.”** No. Random opaque strings/derived secret formats may not match scanners.

**“You can test by echoing secrets to CI output.”** No. Use aliases, canaries, and test credentials.

**“AS HTTP 401 means the user's AT expired.”** Not by default. Usually the RS caller credential is wrong.

**“AS HTTP 200 `active:false` proves the entire secret rotation succeeded.”** No. Known active AT and AS caller permission tests are needed.

**“On AS HTTP 429/503, let requests pass from cache indefinitely to preserve UX.”** No. Fail-open can accept revoked/expired tokens.

**“If the AS disconnects, temporarily use a default test client secret.”** No. Dev/test credentials must never exist in prod fallbacks.

**“Once revoked in the secret manager, the old credential is no longer accepted by the AS.”** Not necessarily. It must be revoked at the verifier.

**“Rollback can always re-enable the old secret.”** Not if the secret was compromised or the AS does not support rollback.

**“After rotation, you only need to check the primary region.”** No. DR, batch jobs, and secondary regions may still hold v42.

**“Restoring a DB backup cannot resurrect a secret.”** It can if old AS registry state is restored without reconciling revocation.

**“Changing a DB password automatically closes all existing connections.”** Not guaranteed; provider/pool behavior varies.

**“Client-side `X-Tenant-ID` is trustworthy for choosing a tenant-specific secret.”** No. A server-side mapping must be authorized.

**“Client-side `X-Issuer` is trustworthy for choosing an AS URL for an opaque AT.”** No. It can cause SSRF/credential exfiltration.

**“With TLS, logging Basic headers is safe.”** No. TLS does not protect data after it has been logged elsewhere.

**“Logging a hash of a token/secret instead of plaintext is always risk-free.”** No. Hashes can allow correlation, increase cardinality, or open brute-force paths if the secret is weak.

**“No `client_secret` means no secrets because mTLS is used.”** No. mTLS private keys/workload credentials remain sensitive.

**“Low inactive metrics mean the secret manager is secure.”** No. Secret manager exposure and AT inactivity are two different issues.

**“Rotating alone is enough; auditing and testing are unnecessary.”** No. Otherwise you do not know whether the old secret truly lost access.

## 49. Production checklist: secret management for an opaque-token platform

### 49.1. Classification and ownership

1. Maintain an inventory distinguishing **ATs, RTs, AS/RS client secrets, private keys, HMAC lookup keys, DB/KMS credentials**.
2. Assign owner, consumers, producer/verifier, environment, scope, retention, and playbook to every secret.
3. Never reuse the same secret across Orders, Payments, and Inventory where separable.
4. Never place confidential client secrets in SPAs/browsers/mobile apps.
5. Clearly know which RS is allowed to introspect tokens for which audience/resource.
6. Every credential has version metadata and can be revoked at the verifier.
7. Maintain a map of trust boundaries and travel paths of raw AT/RT/client credentials.
8. Distinguish active, retired, compromised, and blocked/disabled secrets.

### 49.2. Storage and access permissions

9. Secrets live in an approved secret manager/keystore, never hardcoded.
10. Kubernetes Secrets have appropriate encryption-at-rest/etcd backups/RBAC; **base64 is never treated as encryption**.
11. Workload identity reads only its exact secret path/scope; no list-all/write/delete.
12. Staging/build jobs do not read prod secrets without an approved need.
13. Secret manager write/rotate/revoke actions are audited and approved per risk tier.
14. KMS/HSM policies separate AS signing/lookup, encryption, and RS access.
15. Private key material has restricted permissions and non-exportable paths when supported by the provider.
16. Do not use static privileged bootstrap tokens if workload identity federation is feasible.
17. Secret manager/AS access goes over TLS with endpoint/certificate verification.
18. Introspection AS URLs come from trusted config/allowlists, never from untrusted headers.
19. Tenant-specific secrets come from server-side authorized mappings, never from raw `X-Tenant-ID`.
20. Backups, restore authorization, and encryption keys are managed separately from runtime.

### 49.3. Delivery and application

21. Distinguish env var injection, file volumes, and dynamic API secret retrieval.
22. Verify which version the runtime environment **actually loaded**.
23. Do not expect env vars to change automatically when a Kubernetes Secret updates.
24. If volumes refresh, the application has a tested hot-reload/restart path.
25. Client auth version and HTTP/TLS contexts are swapped atomically.
26. Never keep raw secrets in startup messages, exceptions, or config `toString()`.
27. Actuator `env`/`configprops` and debug endpoints are protected/sanitized.
28. Readiness/health never print secrets, hashes, RTs, or Basic headers.
29. Never use fallback dev secrets/`permitAll` when the secret manager or AS fails.
30. Never let untrusted exec/debug/heap dumps read production secrets.

### 49.4. Rotation and retirement

31. Verified whether the **AS supports dual-active credentials or not**.
32. If not, a practical alternative two-registration/PKI/maintenance plan exists.
33. Planned rotation has a rollout inventory covering all pods/regions/DR/jobs.
34. Version aliases, operation IDs, and an idempotent rotation state machine are in place.
35. New credential v43 is provisioned with equal or narrower introspection rights.
36. Canary with **known active test AT** and inactive test AT.
37. Canary distinguishes AS caller HTTP 401 from `active:false`.
38. Rollout maintains enough healthy replicas and monitors dependency errors.
39. Do not retire old v42 before consumers have migrated, except for incident containment.
40. Old credential is revoked at the **AS verifier**, not merely disabled in the manager.
41. After cutoff, test old rejected and new accepted from all regions.
42. Never roll back to a credential suspected of compromise.
43. Overlap window is risk-approved and ends on schedule.
44. Secret rotations are audited without logging raw values.
45. Periodically check secret age and overdue rotations.

### 49.5. OAuth/certificate/key controls

46. AS credential auth method and client registration are properly tested.
47. AT/RTs do not share storage/lifecycle with RS introspection secrets.
48. RT rotation/reuse detection and AT revocation have separate policies.
49. DPoP key rotation includes a workflow to reissue ATs bound to the new key.
50. mTLS cert rotation accounts for certificate-bound AT thumbprints and client auth.
51. `private_key_jwt` has trusted registered JWKs and issuer/audience/expiry/replay tests.
52. JWT signing key rotation (if AS has JWTs) is separate from HMAC opaque lookup.
53. Token store avoids plaintext raw AT/RTs when architecture allows.
54. HMAC lookup key version migration retains bounded old-key support for live tokens.
55. KMS wrapping key rotation/rewrap and backup recovery are tested.
56. DB/Redis credential rotation handles connection pools/ACLs/TLS and stale sessions.

### 49.6. Resilience and monitoring

57. AS HTTP 401/403/429/5xx/timeouts are classified separately from inactive tokens.
58. Never fail-open when AS caller authentication fails.
59. Positive introspection cache never holds `active:true` past token `exp`.
60. Revocation-to-denial SLO aligns with cache TTL and AS replication/invalidation.
61. Manager outage at startup causes workload to fail closed/not ready when lacking credentials.
62. Manager outage while runtime uses credentials is handled per lease/cache policy.
63. Retries have deadlines/backoff/jitter without multiplying AS calls uncontrollably.
64. Metrics have bounded labels from trusted aliases, never arbitrary secret/user/tenant IDs.
65. AS 401 spikes after rollout alert Identity/Platform rather than forcing users to refresh/login.
66. Synthetic canaries verify loaded credentials/new versions and old retirement.
67. Multi-region split-brain/DR restore tests confirm revoked secrets are not resurrected.

### 49.7. Privacy, auditing, and incident response

68. Logs/traces/APM/HTTP wire logs redact both **Basic headers** and **`token=...` bodies**.
69. CI/CD/Helm/Terraform/image artifacts contain no raw secrets.
70. Secret scanning and code review apply to Git, build artifacts, and deployment manifests.
71. Sentinel tests prove bearer/client secrets never appear in telemetry.
72. Never use raw tokens/digests/`sub` as Prometheus labels.
73. Access/rotation audits include actor, version alias, action, and timestamp.
74. Break-glass has MFA/approval/time limits and post-use review.
75. Incident runbooks identify credential type before revoking/rotating.
76. Leaked AT → handle AT/grant/revocation separately, not just change RS secret.
77. Leaked RS secret → revoke AS caller credential, investigate AS introspection abuse.
78. RT/private key/HMAC/KMS/DB leaks have playbooks aligned with blast radius.
79. Backups/DR reconcile revocation state and never re-enable old credentials.
80. After incidents/rotations, review root causes and update tests/policies based on evidence.

## 50. Conclusion

**Secret management in an OAuth 2.0 opaque-token platform** is the work of **operating a verifiable credential lifecycle**, not merely generating a random string and placing it in Vault. Opaque access tokens and refresh tokens are themselves **bearer credentials**, whereas the RS introspection client secret authenticates a **workload caller** to the AS. mTLS/private_key_jwt/DPoP private keys, HMAC token lookup keys, DB passwords, and KMS keys each have separate lifecycles and compromise consequences. Proper classification determines whether to **revoke tokens, rotate the RS caller, replace keys, or investigate the backend**.

Good operational design starts with **inventory, least-privilege IAM, trusted workload identity, a secret manager/KMS, and closing leak paths across CI/CD/logs/metrics/runtime**. Creating a new credential does not complete rotation: you must verify every RS has loaded the new version, the AS accepts the new caller, token policies remain enforced, and then **revoke the old version at the AS/verifier itself**. There is no guaranteed dual-secret/zero-downtime rotation if the AS does not support it; therefore, overlap or cutover plans must rely on actual capabilities, not assumptions.

When an incident occurs, the security principles remain **no fail-open, no using stale authentication as a workaround, and never reverting to a credential suspected of compromise**. Tests must not look only at status `200`, but must cover caller auth, `active` verdicts, audience/scope/tenant checks, manager reloads, key/cert bindings, DR restores, and revocation freshness. Only then will rotation both **reduce permission-leak risks** and **keep the opaque-token system operating stably and auditably**.

## 51. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): confidential clients, client authentication, `client_secret`, access/refresh token usage, and TLS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS caller authorization, `active`, metadata, caching, and privacy.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer semantics, `Authorization` header, `invalid_token`, and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation endpoint and grant/token revocation.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523.html): JWT assertions, caller identity, and audience/expiry rules.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591.html): client registration metadata and authentication method registration.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html): AS metadata, endpoints, and supported auth methods.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS caller authentication, certificate-bound ATs, and thumbprint matching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP keys/proofs, sender-constrained ATs, and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security recommendations, refresh token and credential risk reduction.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret inventory, least privilege, rotation, storage, logging, and incident response.
- [OWASP — Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): cryptographic key lifetime, generation, storage, rotation, retirement.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data minimization, redaction, and access control for logs.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, volumes/environment variables, update behavior, and security.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): least-privilege RBAC, encryption at rest, namespace/application isolation.
- [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): encryption configuration for Kubernetes API resources.
- [Spring Security 6.5 — Servlet OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): introspection endpoint/client settings and custom introspection.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, environment variables, external secret injection, and configuration lifecycle.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): security exposure and management endpoint configuration.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800-57/pt1/r5/final): cryptographic key lifecycle and security strength considerations.
- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle, credential security, and identity management context.
