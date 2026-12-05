# Credential Rotation

In OAuth 2.0, many applications and services must **authenticate themselves with the Authorization Server (AS)** before being issued access tokens or permitted to call sensitive endpoints. The credential used for authentication may be a **client secret**, a **private key for signing JWT assertions**, or **mTLS certificates and keys**. Periodically replacing these credentials, as well as replacing them immediately upon suspected exposure, is called **credential rotation**.

Credential rotation is not merely “create a new secret and delete the old secret”. A system serving thousands of requests must address **overlap between old/new credentials, skewed deployment versions across instances, public key caches, persistent TLS connections, token lifetimes, and revocation plans**. Done wrong, applications may stop obtaining new tokens; worse, an exposed old secret may still be accepted for too long.

This lesson belongs to the **Client authentication** chapter of the **opaque access token** module. The focus is designing a **safe, verifiable, and low-disruption** rotation process for clients calling the token endpoint or Resource Servers/gateways calling the **introspection endpoint** (RFC 7662), while distinguishing credential rotation from **revoking opaque access tokens**, **refresh tokens**, caching, and scope/audience authorization mechanisms.

## 1. Which credentials need rotation?

A **client** in OAuth is an application identified by the AS via `client_id`. Depending on client type and authentication method, it may use different credentials.

| Credential/method | Example usage | Parties needing coordination during rotation |
| --- | --- | --- |
| **Client secret** | `client_secret_basic` or `client_secret_post` at token endpoint | Client, AS, secret manager |
| **Private key signing client assertion** | JWT client authentication, often called `private_key_jwt` in some profiles | Client signing assertions, AS verifying public key/JWKS |
| **mTLS certificate and key** | Client authentication via mutual TLS at token/introspection endpoints | Client, AS, PKI/CA, TLS gateway |
| **Resource Server credentials for introspection** | RS/gateway authenticates to AS to inspect opaque tokens | RS, AS; may be secret, JWT, or mTLS |
| **Token management service credentials** | Management tools authorized to revoke/modify clients | Operations team and AS |

**Not every OAuth client has a client secret**. Public clients like SPAs or mobile apps cannot reliably keep long-lived secrets; placing a static “secret” inside public app source code does not make it a confidential client. With the authorization code flow, **PKCE** protects the code exchange but does not turn a public client into a secret-holding client. For public clients, rotate **sessions/tokens, device-bound keys, or other credentials if present**, rather than trying to apply server-style client secret rotation plans.

### 1.1. Credential rotation is not access-token rotation

There are three distinct lifecycles:

1. **Client credential**: used to prove the application/service calling the AS is the registered client.
2. **Access token**: issued by the AS for the client to call a Resource Server with specific **scope**, **audience**, lifetime, and constraints.
3. **Refresh token**: if issued, used to request new access tokens within grant/policy limits; refresh-token rotation is a separate mechanism.

Changing a client secret **does not automatically** invalidate all issued access tokens or refresh tokens. Their validity is governed by **token state, grant, and AS policy**. Conversely, revoking an access token **does not automatically invalidate the client secret** used to request new tokens.

This is especially important with opaque tokens: Resource Servers look up status via introspection; if the AS still reports `active: true` for an issued token, the fact that the client credential was changed **is not a reason for the RS to treat the token as inactive by default**.

## 2. Why must credentials be rotated?

Main goals:

- **Limit the window during which an exposed secret remains valuable**: old secrets do not live forever.
- **Reduce impact from leakage incidents**: logs, environment variables, backups, CI/CD, personal machines, or operator accounts can expose credentials.
- **Enforce organizational/PKI policies**: certificate lifetimes, new key requirements, algorithm standards, and audit controls.
- **Change trust environments**: service ownership transfers, changing secret stores, rotating trusted keys or CAs.
- **Maintain operational continuity**: having a procedure before a credential expires unexpectedly.

Rotation also introduces risks:

- Old applications using invalidated credentials will **fail to obtain new tokens**.
- AS updated while client instances are not yet updated will produce `invalid_client` errors.
- New signing keys missing from JWKS/AS caches cause assertions to be rejected.
- New mTLS certs mismatched with trust or binding configs cause authentication connections to fail.
- Prolonged windows accepting both old and new credentials widen the abuse surface.

Therefore, you must design **a phased, measured process with clear termination conditions**.

## 3. Authentication boundaries: client, Resource Server, and Authorization Server

A simple diagram with opaque access tokens:

```mermaid
flowchart LR
    C["Confidential Client"] -->|"Client authentication + token request"| AS["Authorization Server"]
    AS -->|"Opaque access token"| C
    C -->|"Bearer token"| RS["Resource Server"]
    RS -->|"RS authentication + introspection"| AS
    AS -->|"active, aud, scope, exp..."| RS
```

There are **two distinct authentication relationships**:

1. **Client → AS token endpoint**: AS authenticates the client using its registered method before issuing tokens if the grant/client requires authentication.
2. **RS/gateway → AS introspection endpoint**: AS authenticates and authorizes the caller per policy before disclosing token status/metadata.

If both use client secrets, they **are not necessarily the same secret or the same `client_id`**. Register and issue separately scoped credentials per service/permission group, avoiding a shared secret across all Resource Servers.

### 3.1. Mistake: an exposed RS credential could read every token's status

The introspection endpoint can expose `sub`, `client_id`, `scope`, `aud`, and expiration timestamps, so the credential used to call it is also sensitive. The AS needs to:

- Authenticate the caller.
- Allow introspecting tokens and receiving metadata **only within the caller's authorized scope**.
- Rate-limit, monitor abuse, and avoid exposing details of inactive tokens.
- Support RS credential rotation without causing the API system to **fail open**.

Credential rotation is thus directly tied to **fault tolerance of token validation**.

## 4. Rotation strategies

### 4.1. Rotation with overlap (grace period)

A common strategy to minimize disruption:

```text
Trước rotation:
    Credential A = ACTIVE

Trong giai đoạn chuyển đổi:
    Credential A = ACTIVE (legacy)
    Credential B = ACTIVE (new)
    Tất cả instance client dần chuyển sang B

Sau khi xác minh hoàn tất:
    Credential A = REVOKED
    Credential B = ACTIVE
```

**Warning:** keeping two client secrets or multiple authentication keys active simultaneously for the same client **is a capability provided by the AS implementation/policy**; not every AS supports it. If the AS accepts only one credential at a time, another deployment strategy is needed (such as an authentication broker, registering a new client and shifting traffic by design) or accepting a controlled switchover window.

### 4.2. Rotation without overlap

```text
Credential A = ACTIVE
    |
    | Thay thế tức thời
    v
Credential A = REVOKED
Credential B = ACTIVE
```

Appropriate when the risk of continuing to use credential A **outweighs** the risk of disruption, e.g., the secret has confirmed exposure. It may cause old instances to stop obtaining tokens. You need a **plan to restore service using the new credential**, never re-enabling a compromised secret just to reduce errors.

### 4.3. Scheduled rotation vs. emergency rotation

| Criterion | Scheduled rotation | Incident rotation |
| --- | --- | --- |
| Timing | By lifecycle or before expiration | Immediately upon indication/confirmation of credential exposure |
| Overlap | Can use a short monitored window | Restricted or no overlap, depending on risk severity |
| Primary goal | Safely swap keys without disruption | Block whoever holds the old credential |
| Handling issued tokens | Per normal policy | Consider revoking related tokens/grants |
| Rollback | Can revert to prepared version if **credential was not exposed** | Never re-enable a compromised credential |
| Audit | Log lifecycle history and approvals | Log incident ID, invalidation timestamp, and blast radius |

## 5. Credential state machine

The following state model can be used for orchestration:

```mermaid
stateDiagram-v2
    [*] --> Prepared: Tạo credential mới
    Prepared --> Published: Đăng ký với AS / JWKS / trust
    Published --> Active: Client bắt đầu sử dụng
    Active --> Retiring: Giảm dần sử dụng credential cũ
    Retiring --> Revoked: Hết cửa sổ overlap
    Revoked --> [*]
    Prepared --> Revoked: Hủy khóa chưa đưa vào dùng
    note right of Published: Chờ AS/clients nhìn thấy cấu hình mới
    note right of Retiring: Theo dõi lỗi và lưu lượng còn dùng khóa cũ
```

This is an **operational model**, not a mandatory OAuth state machine. During transition, old and new credentials can coexist in different states. Most importantly, define **when transitioning from Retiring to Revoked is permitted**:

- All required replicas have loaded the new credential.
- The AS accepts the new credential at the right endpoint/environment.
- Requests still using the old credential have dropped to 0 or below an acceptable threshold over an observation window.
- No scheduled jobs, infrequently run workers, automation, disaster-recovery instances, or standby regions still rely on A.
- Rollback conditions and the revocation deadline for A are defined.

**Do not let the overlap phase become indefinite.** If dependencies on A persist until expiration, resolve those dependencies or explicitly decide the acceptable disruption level.

## 6. Rotation runbook for client secrets

Suppose `reporting-service` is a confidential client using `client_secret_basic`. Currently the AS registers:

```text
client_id   = reporting-service
credential  = secret-A
token_url   = https://auth.example/oauth2/token
```

### Step 1 — Inventory

Identify:

- All workloads using `reporting-service`: API servers, cron jobs, queue workers, batch imports, standby replicas.
- **Development, staging, production** environments and corresponding client registrations.
- Secret storage locations: secret managers, deployment configs, workload identities, CI runners.
- Active auth method: `client_secret_basic` or another method.
- Endpoints requiring authentication: token, introspection, or dedicated admin endpoints.
- Whether the credential relates to token refresh, service delegation, and any AS policies.

Do not read secrets from logs, copy them into tickets, or turn secrets into public metadata for “inventory”.

### Step 2 — Generate secret B securely

Generate with a **CSPRNG** at policy-compliant randomness, via the AS or a trusted secret management system. Never construct from timestamps, application names, guessable passwords, or static strings.

Store `secret-B` in a **secrets manager** with narrow ACLs, access auditing, encryption, and workload provisioning config. Restrict the number of humans/processes allowed to read raw values.

Example secret identifier (not a real secret):

```text
secret reference:
  prod/oauth/reporting-service/client-secret
versions:
  v17 = A (legacy)
  v18 = B (new)
```

Do not store secrets in Git, Docker images, public config variables, screenshots, or build descriptions. Kubernetes Secrets holding base64 values **do not automatically mean secure encryption or proper authorization**; you must protect the control plane, etcd/at-rest encryption, and access permissions.

### Step 3 — Register the new credential at the AS

If the AS supports **multiple simultaneous client secrets** for one client registration, add B in an accepted state and retain A during the approved overlap.

If the AS supports only **single-secret replacement**:

- Determine whether replacement **invalidates A immediately**.
- Create a blue/green plan or separate registration if the product supports it without breaking grants/client identity.
- Do not assume a new `client_id` will automatically inherit refresh tokens, grants, or consent from the old `client_id`.
- Prepare an approved switchover window if zero-downtime replacement is not possible.

### Step 4 — Smoke test credential B

Test B against the AS **before shifting all traffic**. In a test environment or approved canary path, call the token endpoint with the right grant/scope/audience.

Wire-format example (placeholders, containing no real secrets):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Authorization: Basic <base64(client_id:secret-B)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

Note for `client_secret_basic` per RFC 6749: before creating the Basic value, `client_id` and `client_secret` must be encoded using RFC 6749 `application/x-www-form-urlencoded` rules, then joined as `encoded_client_id:encoded_secret` and Base64-encoded. Use a **standard OAuth library** instead of manually assembling headers, especially if values contain special characters. Use **TLS**, and never log Authorization headers.

Verify:

- The token endpoint authenticates successfully with B.
- Granted scope and audience remain within desired bounds.
- The token is opaque per contract, introspected by the RS, and accepted at the right API.
- AS audit records the right client ID without logging raw secrets.

### Step 5 — Shift workloads to B

Update the **secret reference/version** in workload configuration or the secret injector, never writing B into source code. Roll out per replica cluster/region:

```mermaid
sequenceDiagram
    autonumber
    participant OP as Operator / Secret Manager
    participant AS as Authorization Server
    participant C1 as Client Replica A
    participant C2 as Client Replica B
    OP->>AS: Đăng ký secret B; A vẫn active nếu hỗ trợ
    OP->>C2: Cập nhật secret reference đến B
    C2->>AS: Token request với B
    AS-->>C2: Token hoặc lỗi cần xử lý
    OP->>OP: Quan sát lỗi, rollout và phiên bản secret
    OP->>C1: Cập nhật/restart tới B
    C1->>AS: Token request với B
    AS-->>C1: Token mới
    OP->>AS: Thu hồi A sau khi đủ điều kiện
```

Some SDKs cache credentials in memory and **do not automatically reload** when the secret manager updates a value. Implement proper hot reload, client recreation, or controlled restarts. Confirm that **infrequently run workers** and scheduled jobs will not use A when triggered.

### Step 6 — Revoke A and verify

After a bounded overlap and thorough observation:

1. Disable A at the AS.
2. Verify test requests using A **are rejected**, while B is accepted.
3. Verify the token endpoint, applicable refresh flows, introspection callers, and related jobs continue working.
4. Revoke read permissions for A in the secrets manager and clean up old references per retention/audit policy.
5. Record rotation outcomes, timestamps, owners, and anomalies; **never record the secret**.

Do not “delete the audit trail” just because a secret expired; retain safe operational metadata for traceability.

## 7. Rotating keys used to sign client assertions

A confidential client can authenticate with a **JWT client assertion** per RFC 7523; in some profiles this mechanism is named `private_key_jwt`.

Instead of sending a shared secret, the client signs a JWT with its **private key**; the AS uses the **trusted public key** to verify.

### 7.1. How do client assertions work?

Typical assertion fields may look like:

```json
{
  "iss": "reporting-service",
  "sub": "reporting-service",
  "aud": "https://auth.example/oauth2/token",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "random-unique-id-123"
}
```

Example JWT header:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "reporting-service-key-v2"
}
```

This is illustrative data; exact algorithms, exact `aud`, TTL, `jti`, replay prevention, and required claims must follow the **AS and authentication profile**. `kid` is a **key identifier hint** to select the right key, **not standalone proof of trust**. The AS must not arbitrarily load keys from a URI requested by an unfamiliar assertion.

### 7.2. Key pair rotation procedure

1. **Generate new key pair B** with trusted cryptographic tooling, keeping the private key in KMS/HSM or a keystore with proper ACLs.
2. **Register public key B** with the AS or add it to the JWKS trusted by the AS; **never** put the private key into JWKS.
3. **Wait for the AS to observe key B** through cache/JWKS refresh and verify the AS accepts assertions signed by B.
4. **Switch the client to start signing with B** and set the corresponding `kid`, while keeping public key A during the required overlap window.
5. **Observe replicas**: are any instances still signing with A, are there any signature validation errors or `unknown kid` failures?
6. **Remove A from the trust set** once all old assertions have expired and the approved grace period ends; revoke usage permissions on private key A.
7. **Test that A is rejected and B is accepted**; check AS/JWKS caches across all regions.

**Order matters:** publish/register **public key B first** before the client starts signing with B. If the client sends an assertion with `kid=B` while the AS still holds a JWKS cache containing only A, the token endpoint will reject it, causing disruption.

### 7.3. Common mistakes

- **Private key B written into public JWKS** — strictly forbidden.
- Reusing a `kid` for a different key and relying on stale caches — increases risk of selecting the wrong key.
- Allowing `alg=none` or trusting assertion-proposed algorithms outside the allowlist — risks breaking authentication boundaries.
- Trusting a public key pointed to by a client-supplied unregistered URL — key substitution/SSRF risk.
- Removing public key A before live assertions signed with A expire or all client replicas switch — authentication disruption.
- Allowing overly long-lived assertions, uncontrolled `jti` reuse, or accepting wrong-audience assertions — increases replay risk.

Unlike swapping a shared secret, rotation with JWT client authentication must handle **private key lifecycle**, **public key distribution**, **JWKS cache**, and **JWT assertion validation** simultaneously.

## 8. Rotating mTLS certificates

**Mutual TLS (mTLS)** allows the AS to authenticate the client based on a certificate presented during the TLS handshake, per mechanisms supported by the AS. OAuth 2.0 mTLS client authentication is described in **RFC 8705**.

Credentials may include:

- **Private key** for the client-side certificate.
- **X.509 certificate** and chain.
- **Trust policy** at the AS: CA, subject DN, or SAN per authentication mode/config.
- Binding information linking client identity to the registered certificate.

### 8.1. Certificate rotation procedure

1. Issue **new private key and certificate B** per PKI policy.
2. Verify B has EKU, validity period, chain, key usage, and subject/SAN matching the mechanism used by the AS.
3. **Update trust or registration** so the AS can accept B. For some SAN/DN-based configurations, swapping certs while preserving identifiers is supported; with leaf-cert/thumbprint pinning, explicit registration of B is required.
4. Run a test mTLS connection to the right endpoint and confirm client identity maps properly.
5. Switch client/gateway to B; verify connection pools and new TLS connections actually use B.
6. Wait the approved transition window, then untrust A and invalidate key/cert A as appropriate.
7. Verify A is no longer accepted and B continues working; monitor TLS handshake failures.

**There is no universal guarantee** that both old and new certificates are simultaneously accepted: this depends on the AS, trust store, and mTLS client authentication method.

### 8.2. Special case: mTLS-bound access tokens

RFC 8705 also describes **certificate-bound access tokens**. When a token is bound to certificate A, the Resource Server may require seeing exact certificate A (or corresponding proof) to accept the token.

If the client switches to certificate B, **an already-issued access token bound to A may not work with B**, even if the AS still returns `active: true`.

Therefore, an mTLS rotation plan needs to separate two questions:

- **Does the AS accept B to authenticate the client and issue new tokens?**
- **Will the RS accept old tokens bound to A when requests present certificate B?** Typically **no**, unless another binding/mechanism is explicitly defined.

A safe strategy is to **issue new tokens bound to B**, shift traffic to B, keep a bounded compatibility path for old tokens if policy allows, and then revoke A. Never accidentally turn sender-constrained tokens into unconstrained Bearer tokens just to “make rotation work”.

### 8.3. Factors differing from client secrets

- Long-lived TLS connections can hold old session/connection state; ensure **connection pools are recreated** when switching to B.
- The AS may check certs at a proxy layer; proxy and application must agree on **verified identity**, avoiding trusting client-spoofed certificate headers.
- Certificates and keys are two separate artifacts; rotation may require **re-keying** rather than merely renewing with the same private key.
- Extending certificate expiration does not automatically update tokens already bound to the old certificate's thumbprint.

## 9. Credential rotation at the introspection endpoint

In opaque token systems, the Resource Server or gateway typically must **authenticate with the AS whenever calling introspection** unless using an unexpired cache.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <introspection-caller-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_example_access_token&token_type_hint=access_token
```

If the introspection credential is rotated incorrectly:

- The AS may return HTTP `401`/`403` to the **introspection caller**.
- The RS **receives no reliable `active` verdict**.
- New API requests cannot verify opaque tokens without a valid cache.
- A flawed implementation might **allow requests through when introspection errors**: a severe security bug.

### 9.1. Caller authentication errors are not inactive tokens

Distinguish:

| Result from AS introspection | Meaning |
| --- | --- |
| HTTP 200, `{"active": true, ...}` | AS confirms token is active; proceed to check scope/audience/permissions |
| HTTP 200, `{"active": false}` | Token is inactive; RS rejects |
| HTTP 401/403 from AS when calling introspection | **RS/caller's** credentials or permissions have an issue; do not conclude token is inactive |
| HTTP 5xx, TLS error, timeout | No fresh verdict from AS |
| HTTP 200 missing `active` or wrong type for `active` | Contract-violating response; deny access |

**Fail-closed principle:** when AS/introspection yields no valid proof and the RS has no policy-compliant unexpired cache, **deny access**. Return `503 Service Unavailable` for the dependency failure instead of misclassifying the token as `invalid_token`.

### 9.2. Designing low-disruption RS credential rotation

1. Prepare a new credential for **each introspection caller** and register it with the AS.
2. Smoke test introspection with B in staging and production canary using a valid **test token** per policy.
3. Shift each RS/gateway replica to B.
4. Monitor caller auth error rates and cache hit/miss counts.
5. Only when all instances use B, revoke A; if overlap is unsupported, plan an alternative replacement approach.
6. After revocation, verify introspection requests with A are no longer accepted.
7. Test when AS fails: APIs must never fail open or use expired caches.

For introspection, **an active token cache window can mask rotation errors**. An RS continuing to serve requests from cache has not necessarily proven it can authenticate to the AS using the new credential. Smoke tests must **force a fresh introspection call** within test scope to verify B works.

## 10. Rotation and the opaque access token lifecycle

Here is a table distinguishing events and impacts **that must not be confused**:

| Event | Can the client still obtain new tokens? | Do issued tokens automatically become invalid? |
| --- | --- | --- |
| Replace secret A with B, same client ID, AS accepts B | Yes, if request/grant is valid | **Not necessarily**; AS governs token/grant state |
| Revoke client secret A | Client using A cannot obtain new tokens | Issued tokens **may** remain active |
| Revoke access token at AS | Client may still hold valid credential B | Revoked token must be rejected by RS once new state propagates |
| Revoke refresh token/grant | Per policy, new flows may require re-authorization | Issued access tokens may be affected depending on AS policy |
| Rotate private key JWT client assertion | Client uses key B to sign new assertions | Existing access tokens do not auto-change audience/scope |
| Rotate mTLS cert for certificate-bound tokens | New tokens can bind to B | Old tokens bound to A **may not work with B** |
| AS disables entire client registration | Client can no longer authenticate | Impact on issued tokens depends on AS and revocation policy |

**Security scenario requiring separate evaluation:** client secret A leaked and an attacker may have already requested valid access tokens. Disabling A **only blocks using A to obtain new tokens**; access tokens the attacker already acquired **may still work**. In a real incident, the AS must consider **revoking related tokens/grants/client sessions** and measure revocation lag at Resource Servers.

### 10.1. Introspection caching and rotation

An RS may cache responses:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Positive cache TTL must be finite and, if `exp` is present, must not exceed the token's remaining lifetime:

```text
remaining = max(0, exp - now - clockSkewMargin)
cacheTtl  = min(configuredMaxPositiveTtl, remaining)
```

When the AS revokes tokens due to credential exposure, an `active: true` cache can cause the RS to **keep accepting the token for the TTL window** unless invalidated. Therefore, incident response needs to measure **revoke → RS deny** latency, rather than merely reporting “AS finished revoking”.

If AS/introspection times out during credential rotation, the RS must **not** extend expired caches or let tokens pass automatically.

## 11. Secrets manager design and credential distribution

A secure system distinguishes **where secrets are stored**, **where credentials are registered with the AS**, and **where clients load credentials at runtime**.

```mermaid
flowchart TD
    OPS["Operator / Rotation Controller"] --> SM["Secrets Manager / KMS"]
    OPS --> AS["Authorization Server Registration"]
    SM --> W1["Client Replica 1"]
    SM --> W2["Client Replica 2"]
    SM --> W3["Scheduled Worker"]
    W1 -->|"Client auth"| AS
    W2 -->|"Client auth"| AS
    W3 -->|"Client auth"| AS
    AS --> OBS["Audit / Metrics"]
```

### 11.1. Operational requirements

- **Least privilege**: each workload reads only its own credentials, not all client secrets.
- **Versioning**: ability to identify whether an instance uses version A or B **without logging secret values**.
- **Atomic updates**: avoid reading half of a new cert and half of an old key when updating files/configs.
- **Hot reload or rolling restart**: clearly define which libraries read secrets per request and which cache them in memory.
- **Audit**: who created/registered/revoked credentials, when, and for which client.
- **Disaster recovery**: standby or batch workers must also pull new credentials; do not rely on old secret copies inside images.
- **Limit exposure**: do not print `Authorization` headers in tracing, HTTP debugging, or error reports.
- **Environment isolation**: never use the same secret in production and staging.
- **Monitoring**: notify before expiration and if an old secret continues being used past the grace period.

### 11.2. Secret-free configuration example

```yaml
oauth:
  client_id: reporting-service
  token_endpoint: https://auth.example/oauth2/token
  client_auth_method: client_secret_basic
  secret_reference: prod/oauth/reporting-service/client-secret
  expected_resource: https://api.orders.example
  required_scope: orders.read

rotation:
  overlap_policy: limited-and-audited
  reload_strategy: rolling-restart
  old_version_disable_after_verified_cutover: true
```

This is an **example configuration**, not an OAuth standard or product-specific schema. `secret_reference` points to a secret manager; **never store real client secrets in YAML**.

## 12. Rotation orchestration pseudocode

Below is a safe operational model for an **AS supporting two simultaneous client credentials**. Do not apply mechanically to an AS allowing only a single credential.

```text
function rotateClientCredential(clientId):
    assert authorizedOperatorAndChangeWindow()
    oldVersion = registry.currentCredentialVersion(clientId)
    newCredential = secureGenerator.createNewCredential()
    secretStore.writeRestrictedNewVersion(clientId, newCredential)

    asRegistry.enableAdditionalCredential(clientId, newCredential)
    assert canAuthenticateAndObtainExpectedToken(clientId, newCredential)

    rollout.replaceCredentialReferenceGradually(clientId, newCredential.version)

    metrics = observeAuthenticationByVersionAndErrorRate(clientId)
    if rolloutFailed(metrics):
        stopFurtherRollout()
        investigateWithoutLoggingSecrets()
        if oldVersion is NOT compromised:
            revertWorkloadsToOldVersionWithinApprovedOverlap()
        else:
            keepOldCredentialDisabledOrLimitExposure()
            activateIncidentRecoveryPlan()
        return FAILED

    assert allExpectedWorkloadsUse(newCredential.version)
    assert oldCredentialUseIsZeroForAgreedObservationWindow()
    assert newCredentialWorksForTokenAndIntrospectionPathsAsNeeded()

    asRegistry.revokeCredential(clientId, oldVersion)
    assert oldVersionRejectedByAS(clientId)
    assert newCredentialStillAcceptedByAS(clientId)

    secretStore.restrictOrRetireOldVersion(clientId, oldVersion)
    audit.recordRotationMetadataOnly(clientId, oldVersion, newCredential.version)
    return COMPLETED
```

In practice, these steps require **timeouts, idempotency, bounded retries, distributed state checks, and proper change approvals**. If a client secret leaked, run **incident response** and never re-open A just because rollout hit errors.

### 12.1. Idempotency and mid-flight failures

An automation system can crash after adding B but before updating workloads. If the next run does not recognize B already exists, it might generate many extra credentials, prolonging overlap and complicating audits.

The rotation controller should persist **operation ID**, **version**, **per-step status**, and the ability to resume from actual state in the AS and secret store. Each run must know:

- Has B already been created?
- Does the AS already accept B?
- How many workloads have switched?
- Is A still active?
- When is the revocation deadline for A?

Do not treat rollback as an unconditional “reverse run”. For a **compromised** credential A, rolling back by re-enabling A is a security failure.

## 13. When rotation causes errors: symptom-based diagnosis

| Symptom | Likely cause | Safe check |
| --- | --- | --- |
| Token endpoint returns widespread `invalid_client` | Client uses revoked A; wrong ID/secret config; AS has not received B | Check credential version and AS auth logs (without logging secrets) |
| Only a few replicas fail | Incomplete rolling update; process did not reload secret | Check safe version fingerprint/per-replica deployment |
| Overnight batch jobs fail | Batch workers still use A | Inventory all workloads and schedules |
| JWT assertion fails with `unknown kid` | AS/JWKS cache has not seen public key B | Check JWKS publication, cache TTL, and key registration |
| JWT assertion reports invalid signature | Private key mismatches public key, algorithm mismatch | Check trust registration and test signing without leaking keys |
| TLS handshake fails after cert rotation | Wrong chain, SAN/DN, CA trust, EKU, or stale connection pool | Check mTLS config and safe logs |
| New token obtained successfully yet API returns 401 | Wrong audience/scope, differing mTLS token binding, inactive token | Run introspection/validation test per exact route |
| RS introspection returns 401 from AS | RS's introspection credential rotated incorrectly | Smoke test caller auth with B |
| API suddenly returns 503 when cache expires | Introspection caller credential broken and cache previously masked it | Force cache miss in tests, measure AS errors |
| Old client still gets tokens with A after cutoff | AS did not truly revoke A or replica config skewed | Run negative auth test with A across all AS entry points |
| Cannot revoke old secret due to needing rollback | Incomplete migration process | Halt rollout, fix workloads on A; never extend indefinitely |
| Credential exposed yet AS only swapped secret | Tokens already grabbed by attacker may remain active | Investigate grants/tokens and revocation/invalidation plan |

### 13.1. Fail-closed boundary

If a client cannot authenticate with the AS, it **must not fabricate opaque tokens** or use a revoked secret to “retry indefinitely”.

If an RS cannot introspect due to RS credential rotation, it **must not skip token checks** or trust `active: true` from untrusted data. It may use unexpired cache per policy, or return a dependency error; **never grant access when proof is missing**.

## 14. Rotation during a credential exposure incident

When signs indicate a credential was exposed, the workflow differs from scheduled rotation. A reference sequence:

1. **Contain and preserve evidence**: identify client ID, environment, suspected timestamp, and credential permissions.
2. **Limit new exploitation**: disable A early based on risk level, accepting potential disruption.
3. **Provision B via an independent trusted channel**: avoid creating B on a host or pipeline suspected compromised.
4. **Rotate credentials on all related workloads**, including batch, standby, and introspection callers if within the same risk scope.
5. **Audit access/refresh tokens or grants potentially created with A**: if at risk, revoke/narrow per AS policy; consider requiring re-authorization.
6. **Accelerate RS visibility of revocation state**: shorten cache TTLs, trigger invalidation, or force re-checks if design allows; verify directly at APIs.
7. **Locate and eliminate the leak source**: logs, secrets printed in CI, backups, repos, monitoring; review access rights and retention periods.
8. **Verify A no longer works**, B works, and no instance uses A; write post-incident review.
9. **Never roll back to A** once compromised even if errors occur. Use B or create C via recovery procedures.

Avoid equating “changed the secret” with “blocked all access from the exposed credential”. With opaque tokens, an attacker may already possess **access tokens issued before A was revoked**; the status of the tokens themselves must be reviewed.

## 15. End-to-end test matrix

| Test case | Expected result |
| --- | --- |
| Before rotation, A valid and B unregistered | A accepted by AS; B rejected |
| AS supports overlap, B added properly | Both A and B accepted within controlled window |
| Client rolls out to B | New requests authenticate with B, no secret leaks |
| One replica still uses A | Metrics/audit detect before cutoff |
| After revoking A | A rejected across all AS entry points, B remains accepted |
| AS does not support multiple secrets | Procedure does not assume overlap; clear replacement plan exists |
| Daily batch worker uses A | Detected and updated before revoking A |
| App does not reload secrets in memory | Rolling restart/client recreation verified |
| Client sends Basic auth with secret containing special chars | OAuth library encodes accurately per RFC 6749 |
| Client tries sending both Basic and body secret as two methods | Never use multiple client auth methods simultaneously |
| Private-key JWT, public key B has not reached AS | Do not switch client to sign with B before AS trusts new key |
| Private-key JWT, wrong `kid` | AS rejects assertion |
| Private-key JWT, wrong `aud`, `exp`, or signature | AS rejects assertion |
| Switched to signing with B, key A removed after TTL | B still authenticates, A rejected |
| New mTLS cert wrong chain/SAN | AS rejects, no TLS bypass |
| mTLS cert B accepted | AS authenticates exact client identity |
| Access token bound to cert A presented with B | RS rejects on binding mismatch |
| Opaque token issued before secret rotation still active per AS | RS uses introspection properly; does not infer auto-invalidation |
| Secret A exposed, attacker obtained tokens | Incident procedure evaluates revoking tokens/grants |
| New RS introspection credential B works | RS cache misses still introspect successfully |
| Old RS introspection credential A revoked | AS rejects A; RS does not fail open |
| AS introspection errors and cache expired | RS denies access |
| AS introspection errors yet unexpired cache matches context | Handle only per policy, never exceed TTL/`exp` |
| Token revoked while RS cache is active | Measure and verify revoke → deny lag |
| AS rolling update causes one replica to see B, another not | Test across all endpoints/regions detects config skew |
| Rotation crashes between registering B and rollout | Idempotent retry, does not proliferate credentials |
| Rollback during scheduled rotation, A unexposed | Executed only within policy limits |
| Rollback when A exposed | Never re-enable A |
| Credential appears in logs/CI artifacts | Checks prevent storage and detect leaks |
| Valid active token yet wrong scope/audience | Resource Server still rejects API request |

Besides pass/fail, record **transition duration**, percentage of workloads using B, authentications using A after retirement start, `invalid_client` error codes, JWT `kid` errors, TLS handshake failures, introspection p95/p99, and **token revoke → RS deny** latency. Never put raw credentials into metrics/audits.

## 16. Credential rotation operational checklist

1. **Inventory client type:** public or confidential, what client authentication mechanism actually exists?
2. **Assign ownership:** client ID, environment, team, workload, endpoint, and credential storage location.
3. **Determine AS capabilities:** support for multiple concurrent secrets/keys/certs, JWKS caching, mTLS registration, and revocation limits.
4. **Create credential B securely:** CSPRNG/KMS/HSM/PKI, least privilege, never written to Git/logs.
5. **Register and test B before rollout** if the mechanism permits.
6. **Choose deployment strategy:** canary, rolling update, secret reload/restart, and batch workers.
7. **Verify end-to-end:** AS issues tokens for right client, scope, audience; RS introspects and permits exact resources.
8. **Revoke A on schedule:** never extend overlap indefinitely; verify A is rejected by AS.
9. **Manage issued tokens:** secret rotation differs from token revocation; upon compromise evaluate access/refresh tokens and grants.
10. **Handle mTLS-bound tokens:** a new cert may require a new token bound to cert B.
11. **Protect introspection callers:** failed rotation must never lead to fail open at the Resource Server.
12. **Bound caches:** finite TTL, never exceed `exp`, invalidation for revocation incidents if needed.
13. **Ensure recoverability:** rollback only for unexposed credentials, recovery plan with B/C for incidents.
14. **Audit and monitor:** track non-sensitive versions, authentication errors, retirement time, and replica states.
15. **Test periodically:** rehearse both routine rotation and emergency scenarios when credentials leak.

**Conclusion:** Credential rotation is **the process of replacing authentication proof of an OAuth client/Resource Server toward the Authorization Server**, not merely swapping a secret string. Good rotation requires **inventory, secure distribution, bounded overlap when AS-supported, verification of new keys/certificates, rollout, revocation of old credentials, and measurement**. With opaque access tokens, especially remember: **changing client credentials does not mean revoking issued tokens**, and failures of credentials used for introspection **must never cause Resource Servers to allow unverified tokens**.

### Standards references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client authentication, token endpoint, client secrets, and grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using access tokens at Resource Servers and Bearer errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** caller authentication, verifying `active`, and opaque token metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation and token/grant lifecycles.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** digitally signed client assertions.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol:** client metadata registration and governance mechanisms when supported.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovering metadata about endpoints and authentication methods published by the AS.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS authentication and certificate-bound tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** scoping tokens to target Resource Servers.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding token presenters with keys, potentially relevant to key rotation plans.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security guidelines.
