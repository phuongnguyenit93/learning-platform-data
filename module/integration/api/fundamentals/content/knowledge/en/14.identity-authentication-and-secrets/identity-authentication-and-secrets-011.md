# Provisioning, Storing, Rotating, and Revoking Secrets

## 1. Why is the secret lifecycle part of an API contract?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**: spanning request–response, HTTP, data, and errors through security, reliability, performance, and compatibility. When two services connect, they generally need an **identity** and a way to **prove that identity**. That proof may be an API key, password, OAuth client secret, access token, private key, or short-lived workload credential.

Suppose an order service calls a payment service:

~~~mermaid
flowchart LR
    O["Order Service"] -->|"HTTPS + credential"| P["Payment API"]
    O --> S["Secret Manager"]
    I["Identity / Credential Issuer"] --> S
    I --> P
    P --> A["Authorization + Audit"]
~~~

If a credential leaks, attackers can impersonate Order Service. If a credential expires before replacement, payments can grind to a halt. If a key rotates on one side before the other updates, the system can flood with `401` errors. If an old credential is revoked too early, long-running workers may keep failing with invalidated keys.

Security is therefore more than adding an `Authorization` header. Integration contracts must describe the **entire secret lifecycle**:

~~~text
Provision -> Distribute -> Store/Use -> Monitor
                 |            |
                 v            v
              Rotate  -> Retire old key
                              |
                              v
                        Revoke / destroy
~~~

Every stage requires a clear owner, control conditions, verification steps, and recovery plan. A secret is only secure when **generated properly, delivered to the right place, used within exact bounds, and revocable on demand**.

### Lesson Objectives

After this lesson, learners will be able to:

- Distinguish **identity, credential, secret, token, certificate, and key material**.
- Design **provisioning** workflows scoped by service identity, least privilege, and appropriate lifetimes.
- Choose **storage, retrieval, and distribution** methods that keep secrets out of source code and logs.
- Execute **zero-downtime rotation with overlap windows**.
- Understand **expiration, deactivation, revocation**, and practical limits of token revocation.
- Build **leak-response runbooks**, audits, metrics, and contract test suites.

## 2. Distinguishing identity, secrets, and access permissions

These concepts are related yet not interchangeable.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity / principal** | Entity recognized by the system | Service account `orders-production` |
| **Credential** | Proof or mechanism used to authenticate a principal | API key, client secret, private key, token |
| **Secret** | Information that must stay confidential to prevent misuse | API key value, private key, refresh token |
| **Public identifier** | Identifier used to select an account or key | Client ID, key ID, certificate serial |
| **Authentication** | Verifying who is calling | Validating token, signature, mTLS |
| **Authorization** | Deciding what a principal may do | Scope `payments:create` on tenant A |
| **Credential issuer** | Component generating/issuing/coordinating credentials | Identity Provider, API key service, PKI |
| **Resource server** | API receiving requests and checking permissions | Payment API |

**Client ID is not automatically a secret.** In OAuth, `client_id` typically identifies the app, whereas `client_secret` authenticates a *confidential client*. A public X.509 certificate is not a secret; its matching **private key** is what needs protection.

### 2.1. A secret does not equal permission

A valid API key may grant permission only to **read payment status**, not issue refunds. Successful authentication **never** implies permission to execute every action.

~~~http
GET /v1/payments/PAY-42 HTTP/1.1
Host: payments.example.com
Authorization: Bearer <access-token-redacted>
~~~

If the token only has read scope, calling:

~~~http
POST /v1/refunds HTTP/1.1
Host: payments.example.com
Authorization: Bearer <access-token-redacted>
Content-Type: application/json

{"paymentId":"PAY-42","amountMinor":125000}
~~~

must be rejected when refund permission wasn't granted, even though the token is **completely valid for authentication**.

### 2.2. Each environment must have a separate identity

Never share a single credential across:

- Production and staging.
- Ordering services and reporting services.
- Multiple independent tenants.
- Human administrators and automated apps.

Isolating identities and scopes lets you **revoke one credential without paralyzing the entire system**, while accurately attributing actions in audits.

## 3. Common secret types in API integrations

| Type | Characteristics | Lifecycle notes |
| --- | --- | --- |
| **Static API key** | Random string used directly against an API | Requires ID, scope, expiry, rotation, and revocation |
| **OAuth client secret** | Credential for confidential clients talking to authorization servers | Keep out of public apps; rotate per issuer config |
| **Access token** | Resource access proof, typically short-lived | Validate audience, scope, expiry; may be opaque or JWT |
| **Refresh token** | Used to acquire new access tokens | Highly sensitive; strict storage, rotation/reuse detection if supported |
| **Private key** | Key material for signing or proving possession | Best kept in KMS/HSM or protected stores; needs rotation and key IDs |
| **mTLS client private key** | Proves endpoint identity in mutual TLS | Manage certificate, private key, expiry, trust, and revocation |
| **Database password** | Service credential for accessing datastores | Never hardcode; least-privilege DB rights; safe rotation |
| **Webhook signing secret** | Key for verifying webhook signatures | Requires old/new key overlap and anti-replay |

Not all secret types share one rotation mechanism. For example:

- **API keys** are usually verified by looking up the key record.
- **JWTs** can have signatures verified locally without calling the issuer per request.
- **mTLS** involves certificates, CA chains, trust policies, and private keys.
- **Refresh tokens** rely on issuer-specific rotation and reuse detection.

### 3.1. Prefer short-lived credentials where appropriate

When infrastructure supports it, service-to-service integrations should consider **workload identities** or ephemeral credentials issued per workload identity, rather than long-lived API keys shared across containers.

Benefits:

- Shrinks usable exposure time if a credential is stolen.
- Avoids spreading long-lived static secrets.
- Ties permissions directly to identity and issuer policy.
- Enables automated auditing and rotation.

Even so, short-lived credentials **still require protection**, plus handling for issuer outages, clock drift, caching, refreshes, and resilience. Never treat short lifetimes as an excuse to skip authorization or log redaction.

## 4. Provisioning secrets: right principal, right scope, right lifetime

### 4.1. Provisioning should start with business questions

Before issuing a credential for Order Service to call Payment API:

1. **Who uses it?** `orders-production`, not a generic "admin."
2. **Where is it used?** Production, a specific system, or an explicit tenant.
3. **What is it for?** Creating payment intents and reading payment status—not automatically refunds.
4. **How long should it live?** Choose TTL matching credential type and automation support.
5. **Who approves it?** System owner or authorized automated provisioning policy.
6. **Who can view/rotate/revoke it?** Authorized operations accounts and service accounts.
7. **What is the blast radius if leaked?** Bounded by scope, tenant, and rate limits.
8. **How is it rotated?** Do issuer and consumer support two concurrently valid credentials?

These answers should become **credential metadata**, not scattered manual notes.

### 4.2. Metadata to store

~~~json
{
  "credentialId": "cred-orders-prod-02",
  "ownerService": "orders-production",
  "environment": "production",
  "tenantId": "TENANT-81",
  "allowedScopes": [
    "payments:create",
    "payments:read"
  ],
  "issuedAt": "2026-11-27T08:00:00Z",
  "expiresAt": "2027-02-27T08:00:00Z",
  "status": "active"
}
~~~

This is **illustrative metadata** retrievable by authorized admins, **containing zero secret values**. If a credential management system lets operators view secrets again anytime, risk of exposure via UI, logs, or operator accounts increases. For static API keys, normally **display the full value only once at creation**, never retrievable afterward.

### 4.3. Generate values using cryptographic randomness

Server-issued API keys must have **high entropy** generated via a **cryptographically secure random number generator (CSPRNG)**. Never use:

- Timestamps plus incrementing counters.
- Custom UUIDs backed by insecure randomness.
- Username + creation date + constant string.
- Values from non-cryptographic simulation/test PRNGs.
- Short strings vulnerable to brute force.

Conceptual structure example:

~~~text
API key (conceptual model):
  prefix:    identifies key type, not a secret
  keyId:     identifies key record, not a secret
  secret:    long random portion, displayed once only

Only the high-entropy random secret serves as proof of possession.
~~~

Displayed character length does not equal entropy: Base64 or hex encoding only **formats** random bytes without making a weak generator stronger.

### 4.4. Enforce least privilege from the start

Never issue a `*:*` key for a service that only creates orders. Least privilege includes:

- **Action scopes**: `payments:create` distinct from `refunds:create`.
- **Resource/tenant bounds**: restricted strictly to granted data scopes.
- **Environment isolation**: staging keys rejected in production.
- **Expiration**: never infinite unless genuinely unavoidable.
- **Extra conditions** where warranted: mTLS binding, trusted origin, rate limits, or device policies.

IP restrictions can serve as a **defense-in-depth layer**, yet never replace authentication and can break behind NAT, proxies, or workload IP shifts.

### 4.5. Never issue "one key for the whole company"

A shared credential causes:

- Inability to pinpoint which service caused errors or shows signs of compromise.
- Inability to revoke a single consumer independently.
- Rotation requiring synchronized updates across every service.
- Scope creep to satisfy the broadest consumer, inflating blast radius.

Prefer a **dedicated identity per workload/integration** backed by an inventory tracking owner and purpose.

## 5. Distributing secrets: how do credentials reach the right workload?

Provisioning does not end once the issuer creates a key. Credentials must reach consumers over **authenticated, encrypted channels** without landing in unintended stores.

~~~mermaid
sequenceDiagram
    participant I as Identity / Issuer
    participant M as Secret Manager
    participant W as Order Workload
    participant A as Payment API
    I->>I: Generate credential + scope + expiry
    I->>M: Store versioned secret securely
    W->>M: Authenticate workload identity
    M-->>W: Return secret per access policy
    W->>A: HTTPS + credential
    A->>A: Verify credential and authorization
    A-->>W: Response per contract
~~~

### 5.1. Channels to avoid

- Sending secrets via email, chat, or tickets without dedicated protection.
- Pasting secrets into pull requests or code-review comments.
- Passing secrets in query strings like `?api_key=...`, which leak into logs, history, analytics, and referrers.
- Embedding secrets in URL paths, filenames, image names, or public metadata.
- Printing CI secrets into build logs.

### 5.2. Preferred channels

- Secret managers using **workload identity authentication** and granular access policies.
- Ephemeral credentials issued directly by an identity provider to authenticated workloads.
- Managed certificate/private-key distribution systems with safe refresh.
- Runtime secret injection mechanisms **keeping secrets out of container images and source control**.

Even with a secret manager, **the final delivery into the process** needs controls: environment variables, mounted files, process arguments, and heap memory each carry distinct risks.

## 6. Storing secrets: never hardcode and do not treat encryption alone as enough

### 6.1. Secret managers and KMS solve different problems

| Component | Primary role |
| --- | --- |
| **Secret manager** | Stores secret versions, enforces access control, auditing, provisioning, and rotation workflows |
| **KMS** | Manages encryption/decryption or signing keys and enforces key-usage policies |
| **HSM** | Protects key material and executes cryptographic operations in dedicated hardware |
| **Workload identity provider** | Issues identities or short-lived tokens to verified workloads |
| **Certificate authority / PKI** | Issues and manages certificates, trust chains, and optionally revocation |

A secret manager may use KMS to encrypt stored secrets, yet **encryption at rest does not replace authorization, auditing, isolation, or rotation**.

### 6.2. Never embed secrets in source code or images

Wrong:

~~~text
config:
  payment_api_key: "REAL_SECRET_VALUE_HERE"
~~~

This is an **illustrative placeholder showing a design flaw**, not a real credential.

A better approach keeps only **logical references** in application config:

~~~yaml
paymentApi:
  endpoint: "https://payments.example.com"
  credentialRef: "secret://production/orders/payment-api"
~~~

`secret://...` is an **illustrative convention for this lesson**, not a standard URI scheme. The runtime authenticates to the secret manager using its own identity; config files contain zero secrets.

### 6.3. Environment variables are not automatically "secure"

Passing secrets via environment variables improves on hardcoding in Git in many scenarios, yet **is not ideal secret storage in every environment**:

- Secrets can leak in debug dumps, process inspection tools, deployment manifests, or env-printing logs.
- Variables propagate to child processes.
- Many runtimes read env vars only at startup, forcing restarts on rotation.
- Exposing deployment configs or CI systems still exposes the secrets.

If environment variables are required, restrict read permissions, never dump `env`, never pass secrets via command-line flags, and maintain controlled rollout/restart workflows. Where supported, prefer **tightly permissioned file mounts** or identity-authenticated secret SDKs with safe refresh.

### 6.4. Process memory and logs

Eventually, secrets must enter memory to sign or send requests unless operations execute inside KMS/HSM. Therefore:

- Never log request headers containing credentials.
- Never log full configuration objects or exceptions carrying tokens.
- Mask secrets in tracing, APM, debug tools, and customer support tooling.
- Restrict memory dump access and log retention periods.
- Minimize how long secrets stay in memory where architecture permits.
- Never assume **clearing a variable in code** erases all bytes from runtime memory, garbage collectors, or crash dumps.

**Redaction is required across every layer**, including gateways, reverse proxies, services, monitoring, and support tools.

## 7. Do not store raw API keys if the server only needs to verify validity

For high-entropy, server-generated static API keys, resource servers can **store one-way derived verifiers** for lookup/comparison rather than plaintext keys.

Conceptual model:

~~~text
When issuing key:
  fullKey = prefix + keyId + highEntropySecret
  record = {
      keyId,
      secretVerifier = HMAC(serverLookupKey, highEntropySecret),
      scopes,
      owner,
      expiresAt,
      status
  }
  return fullKey exactly once to the authorized caller

When authenticating:
  look up record by keyId
  check status / expiry / scope
  compute verifier from presented secret
  constant-time compare against stored verifier
~~~

This is **architectural pseudocode**; generating and protecting HMAC keys, key formatting, and constant-time comparison must follow concrete security implementation standards.

Distinguish:

- **High-entropy random API keys:** can store digests/HMAC verifiers without keeping raw keys.
- **User-chosen passwords:** have lower entropy and guessability; require **salted, cost-tuned password hashing** such as Argon2id per policy—never plain unsalted SHA-256.
- **Private keys** for signing/decryption: systems must **use the key material or invoke KMS/HSM**, so they cannot be replaced with one-way hashes.

Never apply one storage model uniformly across all secret types.

## 8. Using secrets in HTTP requests without side-channel leaks

### 8.1. Bearer access tokens

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Authorization: Bearer <access-token-redacted>
Content-Type: application/json
Idempotency-Key: payment-ORD-81-01

{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}
~~~

`<access-token-redacted>` is a **placeholder**, not a usable token. With bearer tokens, **anyone obtaining a valid token can try using it** within its granted scope and lifetime unless additional sender/channel binding applies.

Therefore:

- Transmit only over **verified HTTPS/TLS**.
- Keep tokens out of query strings, logs, and error messages.
- Verify `audience`, issuer, scope, expiry, and resource permissions.
- Never resend bearer tokens to a different origin on redirect without explicit trust policies.

### 8.2. API keys in custom headers

An API may publish:

~~~http
GET /v1/inventory/BOOK-42 HTTP/1.1
Host: inventory.example.com
X-API-Key: <api-key-redacted>
~~~

`X-API-Key` is merely an example of an **API-defined custom header**, not a mandatory universal standard. Gateways and applications must align on header parsing, log redaction, permission scopes, and auth error behavior.

### 8.3. mTLS

With mutual TLS, clients prove identity via certificates/private keys during the TLS handshake. Servers must check **trust chains and authorized identities**, not merely "any certificate is present":

~~~text
Client workload
   |
   | TLS handshake + client certificate
   v
API ingress
   |
   +-- verify CA/trust policy
   +-- verify certificate validity and identity
   +-- map identity to authorized scopes/resources
   v
Resource API
~~~

If TLS terminates at the gateway, the backend path requires secure **trust boundaries and identity propagation**. Never trust a client-supplied identity header originating from external callers.

## 9. Setting lifetimes and refresh: credentials must not live forever

A lifecycle may have milestones:

~~~text
issuedAt ---- active ---- rotateBy ---- expiresAt
                  |
                  +---- revokedAt (may occur before expiry)
~~~

### 9.1. Expiration differs from rotation

- **Expiration:** credential is rejected once past its published validity timestamp.
- **Rotation:** replacing an active credential with a new one, usually via a coordinated transition.
- **Revocation:** actively invalidating a credential early or when access is no longer permitted.

A credential can be **unexpired yet revoked**. A credential can also be rotated while **still temporarily valid during an overlap window**.

### 9.2. TTL is a risk and operability decision

Short TTLs:

- Shrink how long a leaked credential stays usable.
- Increase refresh frequency and dependency on issuers/secret services.
- Can cause outages if clients fail to retrieve fresh credentials reliably.

Long TTLs:

- Easier to operate in manual setups.
- Widen the abuse window on leaks.
- Demand stricter rotation, inventory, and revocation tracking.

**No single TTL fits every secret.** Classify by automation capability, privilege sensitivity, leak exposure, and connection characteristics.

### 9.3. Time checks and clock skew

Tokens with time claims like `exp` and `nbf` are sensitive to clock drift. Resource servers must sync clocks and configure small leeway if allowed by policy—never widening leeway so far that expiry loses meaning.

Clients should refresh proactively **before expiration**, add jitter so thousands of workloads do not stampede the issuer simultaneously, and cap retries when the issuer is overloaded.

## 10. Secret rotation: coordinated change across issuer and consumer

**Rotation** replaces one credential with another so secrets do not persist indefinitely.

Suppose Order Service uses API key `K-old` to call Payment API and must switch to `K-new`.

### 10.1. Safe rotation with an overlap window

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant M as Secret Manager
    participant P as Payment API
    P->>P: Issue K-new while K-old stays valid
    P->>M: Publish new secret version
    M-->>O: Workload fetches K-new
    O->>P: Requests using K-new
    P-->>O: 2xx and audit new keyId
    Note over O,P: Verify all replicas/workers migrated
    P->>P: Deactivate K-old
    O->>P: Uses K-new exclusively
~~~

Steps:

1. **Prepare:** confirm owner, consumers, environment, scopes, TTL, and rollback policy.
2. **Issue new key:** generate `K-new` with equivalent or intentionally narrowed scopes.
3. **Overlap:** temporarily accept both `K-old` and `K-new` if the credential model permits.
4. **Distribute:** update secret manager or workload identity mechanism.
5. **Roll out consumers:** controlled rolling restart/reload/refresh; avoid risky all-at-once flips.
6. **Verify:** monitor traffic using the new `keyId` across all instances, jobs, workers, and infrequent paths.
7. **Revoke old key:** once safety checks pass or the security deadline arrives.
8. **Reconcile:** inspect `401`/`403` rates, downstream errors, audits, and client health.

**Mandatory rule:** Overlap windows **must not stretch indefinitely**, as doing so increases active credentials. Enforce explicit schedules and cutoffs.

### 10.2. What if the provider allows only one active secret at a time?

Some legacy systems do not support two concurrent keys. In those cases, **zero-downtime rotation cannot be guaranteed** merely by updating configuration.

Consider:

- Provisioning a parallel identity/service account and shifting traffic across.
- Using a protected intermediary proxy.
- Scheduling an announced maintenance window when overlap is genuinely impossible.
- Upgrading the provider or migrating authentication mechanisms long term.

If a zero-downtime swap is impossible, **explicitly document expected downtime and recovery steps** rather than claiming every rotation is seamless.

### 10.3. What does "migration complete" actually mean?

Do not check only whether the latest deployment succeeded. Also check:

- Long-running workers that haven't restarted.
- Queued tasks holding old credentials in config snapshots.
- Cron jobs running only once a week.
- Clients in secondary regions or disaster recovery sites.
- Batch retries replaying stale configurations.
- Persistent connections holding older tokens or certificates.
- Backup/restore workflows that might resurrect old credentials.

A practical check is: **zero valid requests observed using the old key over an interval exceeding the longest known call cadence**, backed by a verified consumer inventory. Rare jobs and offline systems still require explicit verification.

## 11. Secret manager rotation and application caching

Saving a new secret version **does not automatically update every running process**. At runtime:

~~~text
Secret Manager:
  version 12 = K-old
  version 13 = K-new
  current -> version 13

Order Service instance A:
  cache -> K-new

Order Service instance B:
  cache -> K-old
~~~

Instance B keeps using the old key until it reloads, its cache TTL expires, or it restarts.

### 11.1. Refresh strategies

| Approach | Pros | Risks / conditions |
| --- | --- | --- |
| Fetch secret on every request | Minimal stale caching | Adds latency and secret-manager dependency |
| Short-TTL cache | Cuts calls with automatic updates | Needs tuned TTL and refresh-error handling |
| Watch / push updates | Near real-time rotation | Must handle dropped events, reconnects, and races |
| Rolling restart | Simple for startup-loaded apps | Needs spare capacity and rollout ordering |
| Short-lived workload tokens | Frequent, automated rotation | Depends on issuer, refresh logic, and clocks |

Do not blindly pick "fetch on every request": a brief secret-manager hiccup can take down the API. Safe caching with bounded TTLs and graceful recovery helps, yet **never try to keep using revoked credentials** just to stay online.

### 11.2. Separate secret-read permissions from secret-management permissions

A workload only needs to **read its specific secret**. It generally **must not hold create/delete/policy-edit permissions** across secrets. Rotation pipelines require separate, audited, tightly controlled permissions.

If every process can mutate secrets, one application bug can wipe out credentials across multiple services.

## 12. Rotating JWT signing key pairs and JWKS

When an issuer signs JWTs with a private key, resource servers typically verify using public keys published via **JWKS** or an equivalent key-distribution mechanism.

### 12.1. Two keys with distinct roles

- **Private signing key:** secret used solely by the issuer to sign; protect with KMS/HSM where warranted.
- **Public verification key:** published with source authenticity; used by resource servers to verify signatures.
- **`kid` (key ID):** helps select the matching verification key; **not a secret** and does not prove token validity by itself.

Illustrative JWT header:

~~~json
{
  "alg":"RS256",
  "typ":"JWT",
  "kid":"signing-2026-b"
}
~~~

Clients and validators must never trust arbitrary algorithms or key-fetch URLs from token headers. Validators require **fixed algorithm allowlists and trusted issuer/key sources** to prevent algorithm-confusion and key-substitution flaws.

### 12.2. Rotation sequence avoiding verification outages

1. Generate new key pair `B` and protect its private key.
2. **Publish public key B** in JWKS/trust store while retaining public key A.
3. Wait for validators to pick up key B, accounting for cache TTLs and propagation.
4. Switch the issuer to **sign new tokens with private key B**.
5. Keep publishing public key A long enough for **valid tokens signed by A** to verify until expiry.
6. Once A-signed tokens expire and caches clear per policy, remove A.
7. Retire/destroy private key A per retention and incident policies.

~~~text
Phase 1:  Issuer signs A     JWKS publishes [A]
Phase 2:  Issuer signs A     JWKS publishes [A, B]
Phase 3:  Issuer signs B     JWKS publishes [A, B]
Phase 4:  Issuer signs B     JWKS publishes [B]
~~~

**Never remove public key A the moment the issuer switches to signing with B** while valid unexpired tokens signed by A remain in flight.

### 12.3. Key rotation differs from revoking individual JWTs

JWTs verified **offline** by resource servers continue to validate until `exp` as long as:

- Signatures verify under a still-trusted public key.
- Resource servers do not check revocation state.
- No overriding policy rejects the token.

Revoking **a refresh token** or client secret does not automatically invalidate already-issued access tokens at resource servers. Near-instant revocation requires extra design, such as:

- Very short-lived access tokens with refresh blocked post-revocation.
- Introspection / reference tokens checking live state.
- Denylists by token ID or TTL-bounded session/credential version checks.
- Broad key revocation, accepting disruption to all tokens signed by that key.

Each option trades latency, cost, and blast radius differently.

## 13. Refresh token rotation and reuse detection

In OAuth, refresh tokens typically mint new access tokens, making them sensitive and often longer-lived than access tokens.

A typical **refresh token rotation** flow:

~~~text
Client holds RT-1
  -> sends RT-1 to authorization server
  <- receives new access token + RT-2

RT-1 becomes invalid per rotation rules.

If RT-1 is presented again:
  -> authorization server can detect replay
  -> triggers policy denying/revoking token family/session
~~~

Key considerations:

- **Reuse detection** and token-family handling are **issuer behaviors**, not identical everywhere.
- Clients must **durably save RT-2** before discarding RT-1, with safe update boundaries.
- Two concurrent refresh calls can race and trigger false reuse alarms; coordinate refreshes per session.
- A dropped network response after the issuer already rotated can leave the client stuck with stale RT-1; support clean **re-authentication** or provider recovery flows.
- Never log refresh tokens or send them to resource APIs; they belong strictly to the authorization server.

With **OAuth client credentials** for machine-to-machine flows, access tokens are obtained directly via client authentication; this flow **normally does not issue refresh tokens**. Never invent custom refresh tokens when the protocol/issuer omits them.

## 14. Revoking secrets: invalidation is not deleting a record

**Revocation** actively terminates acceptance of a credential per policy, potentially before `expiresAt`.

Example:

~~~http
POST /v1/credentials/cred-orders-prod-02/revocations HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/json

{
  "reason":"suspected_compromise",
  "incidentId":"INC-81"
}
~~~

This URI and schema are **an illustrative management operation**, not a standard OAuth or HTTP endpoint. Organizations may use admin UIs, custom revocation APIs, or issuer-native mechanisms.

### 14.1. Revocation impacts vary by layer

| Action | Immediate consequence | What may not happen automatically |
| --- | --- | --- |
| Disable API key in key-lookup store | New requests using that key fail once revocation propagates to verifiers | Access tokens already derived from it may stay valid |
| Revoke OAuth client secret | Client cannot authenticate for future token grants | Existing JWT access tokens may remain valid |
| Revoke refresh token | Cannot mint new access tokens with that refresh token once active | Current access token may keep working |
| Disable user/service account | Blocks new authentication/token issuance depending on setup | Offline-cached self-contained tokens may not fail immediately |
| Remove JWT signing key from trust source | Tokens signed by that key fail verification once caches refresh | May disrupt many legitimate clients/tokens |
| Revoke client certificate | Blocks mTLS auth if verifiers enforce revocation/trust checks properly | Existing connections or caches may lag |

**Revoking never means erasing all records.** Metadata, audit trails, key IDs, and forensic logs are preserved per policy. Secret material itself should be protected and purged on schedule.

### 14.2. Revocation latency targets

A security contract should specify:

- When the credential is marked revoked at the issuer.
- Maximum lag before **all verifiers in scope** reject it.
- How key/token/introspection caches refresh or invalidate.
- How APIs behave if revocation sources become unreachable.
- How long-lived connections or active sessions are handled.

If denylists only sync every 10 minutes, do not claim instant revocation. Numbers must reflect **architecture and testing**, not the speed of a single database flag update.

### 14.3. When to revoke immediately vs. rotate with overlap?

| Context | Priority |
| --- | --- |
| Routine rotation, **no signs of leak** | Create new, migrate gradually, verify, then revoke old key |
| Secret suspected or confirmed leaked | Consider **immediate revocation/restriction** to cut damage, accepting potential disruption |
| Credential issued with overly broad permissions | Narrow permissions or replace with properly scoped credential; handle old one per risk |
| Service decommissioned | Revoke credential, clean up permissions, retain audits per policy |
| Owner leaves project | Reassign owner, audit service account, rotate/revoke relevant credentials |

**Never stretch overlap just to preserve uptime during confirmed severe compromise.** Balancing security and availability requires explicit escalation based on incident severity.

## 15. Handling HTTP 401, 403, and errors during credential changes

Consumers may encounter:

| Status | Common meaning | Handling |
| --- | --- | --- |
| **401 Unauthorized** | Missing, invalid, or unauthenticated credential | Identify expired/revoked token; refresh via valid flow if supported |
| **403 Forbidden** | Caller recognized, yet lacks permission for action | Check scope/role/resource/tenant; never escalate to higher-privilege keys |
| **400/422** | Malformed issue/rotate/revoke request or constraint violation | Fix request; do not retry blindly |
| **409 Conflict** | Operation incompatible with current state, e.g., rotation already running | Read credential/operation status |
| **429 Too Many Requests** | Rate limit exceeded | Backoff, honor `Retry-After`, prevent refresh storms |
| **500/503/504** | Issuer/secret service/gateway failure | Bounded retries; avoid issuing unintended duplicate credentials |

### 15.1. Example expired bearer token response

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments", error="invalid_token"
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-credential",
  "title":"Authentication failed",
  "status":401
}
~~~

This is an **example**; body `type`/`title` are API-defined. Never return the submitted token, correct secret, private key, or internal admin logic in error bodies.

For OAuth bearer usage, `WWW-Authenticate` syntax and error codes like `invalid_token`/`insufficient_scope` must follow the active protocol. **401 alone does not prove expiration**: the token could be missing, wrong audience, wrong issuer, bad signature, or revoked.

### 15.2. Refreshing a token is not the right reaction to every 401

A client can try **fetching a new access token** after a 401 caused by expiration when allowed by flow. However:

- Never retry endlessly if the fresh token is also rejected.
- Never refresh using a revoked credential.
- Never "upgrade" scopes or swap in admin credentials to bypass 403s.
- Distinguish resource **authorization** errors from **authentication** errors.
- For side-effecting writes, enforce idempotency/state checks because responses can be lost alongside refreshes.

## 16. Credential inventory and ownership

You cannot safely rotate or revoke a credential if you do not know **who is using it**.

A credential inventory should record non-sensitive metadata:

| Field | Purpose |
| --- | --- |
| `credentialId` / `keyId` | Identifier for auditing and revocation |
| `ownerTeam`, `ownerService` | Identifies accountable owners |
| `environment`, `tenantScope` | Limits blast radius |
| `issuer`, `authenticationMethod` | Identifies where to rotate |
| `scopes` / `resourceConstraints` | Reviews least privilege |
| `issuedAt`, `expiresAt` | Forecasts rotations |
| `lastUsedAt` and observation source | Spots idle or abandoned keys |
| `consumerDeployments` | Pinpoints instances/jobs needing updates |
| `rotationPolicy` | Cadence, approver, revocation rules |
| `incidentContact` | Enables rapid leak response |

`lastUsedAt` may lag if verifiers emit logs asynchronously or only partial paths are observed. Never revoke a key solely because of "30 days with no logs" if a quarterly cron job depends on it.

### 16.1. Isolate environments to contain incident scope

If a production credential appears in staging logs, **environment isolation has failed**. Configure systems so:

- Staging cannot read production secrets.
- Issuers enforce matching environments and audiences.
- Gateways block staging tokens from accessing production.
- CI/CD service accounts hold permissions scoped strictly per pipeline.

A shared secret manager can still be safe if namespaces, identities, and policies strictly partition access.

## 17. Runbook for zero-downtime routine rotation

### 17.1. Preconditions

- Confirmed owner and consumer list.
- Provider supports at least two concurrent credentials or a viable migration plan.
- New credential permissions verified.
- Alerts active for `401`/`403`, business job errors, and active key IDs.
- Rollback plan compliant with security policies.

### 17.2. Operational phases

| Phase | Action | Gate to proceed |
| --- | --- | --- |
| **Prepare** | Check usage and expiry; identify consumers | Trustworthy inventory |
| **Issue** | Mint `K-new` | Stored safely, right policy, zero plaintext logging |
| **Stage** | Distribute `K-new` while still accepting `K-old` | Environments resolve expected secret version |
| **Canary** | Switch a subset of instances | Requests succeed, right permissions, no error spike |
| **Rollout** | Switch all remaining instances/jobs | No forgotten consumer groups |
| **Observe** | Monitor `K-old` traffic, health & security | Defined verification window met |
| **Revoke** | Disable `K-old` | Zero valid consumers remaining, or security deadline hit |
| **Verify** | Confirm `K-old` rejected, `K-new` works | Normal audits and alerts |

### 17.3. Rollback does not always mean re-enabling the old key

If `K-old` was **not compromised**, systems can temporarily fall back to the old key during the overlap window if `K-new` rollout breaks, then fix the root cause.

If `K-old` **was leaked**, re-enabling it to restore service is dangerous. Recovery must prioritize **issuing clean new credentials**, updating consumer configs, isolating compromised assets, and verifying permissions.

### 17.4. Overlap windows and schedules

Suppose:

~~~text
Day 1: create K-new, services accept both keys
Day 2: canary + roll out primary replicas
Day 3: switch workers, crons, disaster-recovery region
Day 4: audit usage, exercise rare execution paths
Day 5: revoke K-old and verify rejection
~~~

This is an **illustrative schedule**, not a universal recommendation. Systems vary in TTLs, cron cadences, leak risks, and SLAs; choose overlap windows from real telemetry.

## 18. Incident response runbook for suspected secret leaks

Leaks can occur in repositories, build logs, monitoring, crash dumps, support tickets, images, backups, or employee laptops.

### 18.1. Core steps

1. **Confirm and triage:** what type of secret, which service/tenant, what permissions and environment, and when did it appear?
2. **Contain damage:** revoke, disable, narrow scopes, or isolate environments per urgency.
3. **Issue replacements:** use clean distribution channels; never reuse old secret material.
4. **Execute recovery:** update workloads, purge stale configs, handle active connections/sessions/tokens.
5. **Assess minted access tokens:** a leaked client secret may already have minted access tokens; determine revocation scope per architecture.
6. **Investigate:** audit access logs, key usage, source IPs, unusual operations, affected data, and timeline.
7. **Eliminate root cause:** fix pipelines, log redaction, IAM policies, or credential distribution.
8. **Notify/escalate:** follow incident response, security, and contractual/legal obligations.
9. **Post-remediation check:** confirm old secrets fail, new secrets work, and no similar leak path remains.

### 18.2. Deleting a secret from Git HEAD is not enough

A committed secret can persist in **Git history, forks, mirrors, pull requests, CI caches, build artifacts, and developer clones**. Even after removing it from the current branch, treat it as compromised and **rotate/revoke**. Rewriting history reduces discoverability yet **never makes an exposed credential secret again**.

### 18.3. Preserve evidence without spreading secrets

Incident reports should reference **key IDs, usage trails, and safe fingerprints**, never pasting full secrets into email, chat, or tickets. When forensics require retaining sensitive artifacts, use strictly access-controlled, retention-bounded vaults.

### 18.4. Reliability impact of revocation

Early revocation can cause legitimate consumers to hit `401`. Prepare for:

- Controlled rollout of replacement credentials.
- Graceful degradation, temporary queueing, or clear errors if downstream auth fails.
- Alerts on spikes in authentication failures.
- Reconciliation for timed-out or in-flight business requests.

**Security and availability must be coordinated**, yet once a secret shows signs of active abuse, never delay revocation indefinitely just to keep traffic flowing.

## 19. Impact of rotation/revocation on in-flight requests

Suppose Order Service sends a create-payment command right as its access token nears expiration:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant P as Payment API
    participant I as Identity Provider
    O->>P: POST create payment with old token
    P->>P: Authenticates and possibly commits
    P--xO: Response lost
    O->>I: Request fresh token
    I-->>O: New access token
    Note over O: Unsure if prior POST committed
    O->>P: Query payment by request/business ID
    P-->>O: Authoritative status
~~~

The new token restores **authentication for future requests**, yet **does not resolve ambiguity over whether the prior request already committed**.

If the client retries creating the payment with a new token and no idempotency, it risks charging twice. For side-effecting operations:

- Attach a **business request ID** or `Idempotency-Key` if supported by the API.
- Query status when responses drop.
- Enforce bounded retries with backoff/jitter and deadlines.
- Never equate "token expired" with "operation failed."
- Test retry behavior across identity transitions.

### 19.1. Long-lived connections and streams

For WebSockets, gRPC streams, or persistent connections:

- Authentication may occur only at **connection setup** or per message depending on protocol/system.
- Rotating a credential in the secret manager does not automatically close existing connections.
- Revocation may require **disconnect/re-authenticate** mechanisms, session limits, or policy pushes.
- Never claim "revocation instantly blocks all sessions" if servers only validate tokens once at connect time.

## 20. Designing credential management API contracts

Credential management APIs should avoid returning plaintext secrets on routine read requests.

### 20.1. Creating credentials

~~~http
POST /v1/service-credentials HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/json
Idempotency-Key: issue-orders-payments-01

{
  "ownerService":"orders-production",
  "environment":"production",
  "scopes":["payments:create","payments:read"],
  "expiresAt":"2027-02-27T08:00:00Z"
}
~~~

Illustrative response over a secured, access-controlled channel:

~~~http
HTTP/1.1 201 Created
Location: /v1/service-credentials/cred-02
Content-Type: application/json
Cache-Control: no-store

{
  "id":"cred-02",
  "status":"active",
  "secret":"<one-time-secret-redacted>",
  "expiresAt":"2027-02-27T08:00:00Z"
}
~~~

Here, `secret` is a **placeholder**, not a real value. When returning secrets in creation responses, tightly restrict callers, forbid caching and logging, and display only once. Higher-security systems **write secrets directly to a secret vault or return references**, keeping raw secret material out of management API payloads.

### 20.2. Reading metadata

~~~http
GET /v1/service-credentials/cred-02 HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id":"cred-02",
  "ownerService":"orders-production",
  "status":"active",
  "scopes":["payments:create","payments:read"],
  "expiresAt":"2027-02-27T08:00:00Z"
}
~~~

**Never return secrets on GET.** If a secret is lost and unrecoverable, consumers must issue/rotate a new credential via workflow.

### 20.3. Revocation is a high-privilege operation

~~~http
POST /v1/service-credentials/cred-02/revocations HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/json

{"reason":"decommissioned"}

HTTP/1.1 202 Accepted
Location: /v1/credential-operations/OP-91
Content-Type: application/json

{"operationId":"OP-91","state":"running"}
~~~

This example uses **202** because revocation status must propagate across multiple verifiers. If the server completes revocation synchronously within committed bounds, `200`/`204` can fit. **Never return `204` implying "all systems stopped accepting the token" while propagation is still underway.**

For async operations, status endpoints must expose **pending, succeeded, failed**, progress/latency, and worker-failure recovery.

### 20.4. Preventing duplicate issuance and revocation

A dropped network response during credential creation may leave the client unaware that the secret was already created. Retrying with a new idempotency key creates orphaned active credentials nobody tracks.

APIs must address:

- `Idempotency-Key` and safe result replay on identical retries.
- Because secrets display once, **sensitive response replay** must be strictly bounded or return metadata/operations requiring controlled re-issuance.
- Should credentials created but never retrieved auto-expire or auto-revoke?
- Do repeated revoke calls return idempotent state rather than spawning duplicate jobs?
- Who is authorized to view credential metadata and history?

Never let idempotency replay become a loophole **re-exposing secrets** to callers who have since lost permissions.

## 21. OpenAPI and error codes for accurate consumer integration

### 21.1. Defining security schemes

OpenAPI can describe authentication schemes:

~~~yaml
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
    ServiceApiKey:
      type: apiKey
      in: header
      name: X-API-Key
    ClientCredentials:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.com/oauth2/token
          scopes:
            payments:create: Create payments
            payments:read: Read payment status
paths:
  /v1/payments:
    post:
      security:
        - ClientCredentials:
            - payments:create
      responses:
        '201':
          description: Payment created
        '401':
          description: Authentication required or invalid token
        '403':
          description: Insufficient authorization
~~~

This is a **condensed snippet**. Real specs must clarify which endpoints accept bearer tokens, API keys, or OAuth client credentials. `bearerFormat: JWT` is a **documentation hint** and does not force JWT format if the system issues opaque tokens. Scopes and error codes must match the real resource server.

### 21.2. Never put real secrets in OpenAPI examples

Right direction:

~~~http
Authorization: Bearer <token-redacted>
~~~

Never put production API keys or private keys in `example` fields, Postman collections, test fixtures, or doc generators. Automated test secrets must belong to **test environments**, carry short TTLs, and reside in CI secret vaults.

### 21.3. Stable error codes for credential management

| Illustrative app code | Meaning | Consumer action |
| --- | --- | --- |
| `CREDENTIAL_EXPIRED` | Credential passed expiration | Obtain new credential via flow |
| `CREDENTIAL_REVOKED` | Credential actively invalidated | Stop using; check incident/policy |
| `INSUFFICIENT_SCOPE` | Lacks permission for operation | Do not retry with current credential |
| `ROTATION_IN_PROGRESS` | Rotation operation unfinished | Poll operation status; avoid duplicates |
| `SECRET_VERSION_STALE` | Workload still using retired version | Reload/refresh per policy |
| `ISSUER_TEMPORARILY_UNAVAILABLE` | Unable to fetch new token | Backoff, use permitted bounded cache, never fail open |

These are **illustrative custom application codes**, not standard HTTP/OAuth enums. In particular, external resource APIs should often avoid distinguishing "revoked key" from "invalid key" to unauthenticated callers; retain fine details in internal audits.

## 22. End-to-end testing of the secret lifecycle

Tests verifying only that APIs succeed with a fresh key are inadequate. Verify **rotation, revocation, cache propagation, failures, and recovery**.

| Scenario | Verification target |
| --- | --- |
| Issue credential for right service and scope | Only granted identity receives intended permissions |
| Request issuance exceeding allowed permissions | Rejected per policy |
| API key entropy and storage | Unpredictable CSPRNG keys; no unnecessary plaintext storage |
| GET credential metadata | Returns zero raw secrets |
| Secrets traversing logs/traces/errors | Redacted across access logs and exceptions |
| Staging workload tries production secret | Blocked by identity/policy partitioning |
| `K-new` issued while `K-old` active | Both work when overlap is supported and published |
| Partial rollout across instances | Health, key usage, and auth errors tracked cleanly |
| Revoke `K-old` post-rollout | `K-old` rejected within committed propagation window |
| Workload holds stale cached secret | Refreshes or errors per policy without unsafe fallback |
| JWT signed by key A after issuer moved to B | Token A verifies during published overlap |
| Key A dropped from JWKS prematurely | Tests catch abnormal 401 spike before production rollout |
| Client secret revoked while access tokens remain unexpired | Verify real token revocation behavior without false instant claims |
| Expired or wrong-identity mTLS cert | Handshake/authz rejected |
| Revocation during long-lived gRPC stream | Stream drops or re-auths per contract; measure lag |
| Issuer/secret manager temporarily unavailable | Proper backoff/deadlines; never fails open |
| Two workers refresh token concurrently | Avoids spurious token-family reuse errors |
| Lost response during credential creation | No untracked orphan keys or unauthorized secret replay |
| Secret committed in code/test artifact | Scanner detects leak; triggers rotation/revocation and cleanup |
| Token expires mid-business request | Auth failure never conflated with commit outcome |
| Caller permissions revoked | Cannot abuse key ID or metadata to bypass authz |

### 22.1. Canary rotation testing

A practical exercise:

1. Issue `K-new` in a test environment.
2. Enable overlap so verifiers accept `K-old` and `K-new`.
3. Switch one instance to `K-new`.
4. Confirm both read and write endpoints work within scope.
5. Roll out to remaining instances, scheduled workers, and DR sites.
6. Monitor `K-old` usage ID; run an explicit test call using `K-old`.
7. Revoke `K-old`.
8. Confirm `K-old` fails, `K-new` succeeds, and logs contain zero secrets.
9. Restart workloads from older configs/backups to ensure revoked credentials cannot resurrect.

### 22.2. Incident simulation testing

In a **test environment**, deliberately simulate a hypothetical test credential appearing in logs:

- Detect via secret scanning / redaction checks.
- Record incident ID and credential ID.
- Perform simulated revocation per policy.
- Provision and deploy a replacement credential.
- Measure elapsed time from revocation until requests with the old credential fail across all in-scope verifiers.
- Confirm no API metadata path exposes plaintext credentials.

Never plant **real secrets** in test logs just to exercise scanners.

## 23. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| One shared API key across services and tenants | No isolation, hard revocation, huge blast radius | Issue dedicated identities/credentials |
| Keys built from timestamps or guessable strings | Brute-force exposure | Use CSPRNG with sufficient entropy |
| Hardcoding secrets in repos/images | Leaks via Git, artifacts, forks | Use secret managers and workload identities |
| Passing tokens in URL queries | Leaks via logs, history, referrers | Use contracted headers |
| Letting every workload read every secret | Compromise of one service exposes all | Least privilege + namespaces/policies |
| Storing plaintext API keys just for verification | Amplifies DB leak impact | Store one-way verifiers for random keys |
| Using plain SHA-256 for user passwords | Vulnerable to offline cracking | Use salted, cost-tuned password hashing |
| Assuming env vars are automatically safe | Leaks via logs/debug/deployment configs | Control runtime, logs, ACLs, and refresh |
| Revoking old key immediately after issuing new one | Active workers hit 401 | Bounded overlap, staged rollout, usage audits |
| Overlap windows with no end date | Unnecessary proliferation of live secrets | Enforce deadlines and revocation gates |
| Rolling back to a compromised credential | Extends active abuse | Issue clean replacement credentials; run incident recovery |
| Dropping old public key from JWKS while old tokens live | Valid JWTs rejected | Publish both keys across overlap window |
| Thinking revoking refresh token kills active JWTs immediately | Resource servers still accept unexpired JWTs | Design matching access token TTL/revocation |
| Skipping `aud`/`iss` or trust source checks on JWTs | Accepts wrong-target tokens | Validate full token and scopes |
| Falling back to admin key on 401 | Violates least privilege | Distinguish authn/authz; refresh via right flow |
| Not measuring revocation propagation | False claims of instant revocation | Define and test revocation latency |
| Ignoring cron/DR during rotation | Jobs break days later | Maintain complete consumer inventory |
| Retrying lost key-creation calls blindly | Orphan active keys proliferate | Use operation IDs/idempotency and cleanup |
| Missing authorization on key-management endpoints | Leaks or revokes other tenants' keys | Object-level authorization and audits |

## 24. Case-study exercises

### Exercise 1 — Shared identity

Three services (`orders`, `reports`, `support`) share one API key with `payments:*` rights. Why is this risky and how should it be replaced?

**Hint:** Cannot distinguish service actions, over-privileged scopes, and impossible per-service revocation. Issue dedicated identities/credentials per environment with least privilege, owners, and audits.

### Exercise 2 — Secret removed from repository

A production API key was once committed to Git and later deleted from the current branch. Can you keep using it because "nobody sees the file anymore"?

**Hint:** No. Keys persist in Git history, forks, and caches. Treat as compromised, rotate/revoke, fix the leak source, and audit usage.

### Exercise 3 — Zero-downtime rotation

A server permits only one active API key; clients run across 20 pods and 5 cron jobs. Can you guarantee zero-downtime rotation merely by updating the secret manager's current version?

**Hint:** No. Pods/jobs cache keys and the provider cannot accept two simultaneously. Use parallel identities, maintenance windows, or migrate authentication schemes.

### Exercise 4 — JWKS and older tokens

The issuer switches from private key A to B for signing new JWTs. What happens if you immediately remove public key A from JWKS?

**Hint:** Unexpired tokens signed with A will fail verification once verifiers refresh JWKS, causing 401s. Retain public key A across an overlap window unless doing an emergency revocation.

### Exercise 5 — Revoking client secret

A confidential client's `client_secret` is revoked. Resource APIs verify self-contained JWTs offline and existing tokens have 10 minutes left. Does revoking the secret block all requests immediately?

**Hint:** No. Previously minted tokens stay accepted until expiry unless resource servers check revocation. Add revocation checks or document the remaining validity window.

### Exercise 6 — Distinguishing 401 and 403

A client holds a valid token with scope `payments:read` yet calls create-refund. Should it keep refreshing the same-scoped token forever or fix permissions?

**Hint:** Never retry endlessly. This is an authorization issue; verify whether `refunds:create` is permitted for the principal under policy. Never swap in an unauthorized higher-privilege credential.

### Exercise 7 — Secret manager temporarily unreachable

An application is running when the secret manager becomes unreachable for a few minutes. Should it temporarily disable token checks to protect uptime?

**Hint:** Never fail open. Rely on policy-bounded valid credential caches, backoff, deadlines, and graceful degradation—never accept arbitrary tokens or revoked keys.

### Exercise 8 — Payment request and expired token

A client sends a payment POST and loses the response. It fetches a fresh token and retries with a new idempotency key. What is the risk?

**Hint:** The first request may have committed; retrying under a new intent/key risks duplicate payment. Query status first or retry under the same idempotency contract.

### Exercise 9 — Concurrent refresh token rotation

Two threads in one client both send `RT-1` to refresh. Thread 1 gets `RT-2`; thread 2 gets a reuse error. Why?

**Hint:** The provider invalidated `RT-1` after thread 1; thread 2 looked like token replay. Coordinate refreshes, persist `RT-2` atomically, and follow issuer recovery rules.

### Exercise 10 — GET endpoint returning secrets

A credential-creation API displays the secret once, yet the GET metadata endpoint returns `secret` to admins. What is wrong?

**Hint:** Expands exposure through UIs, logs, and admin accounts. GET must return metadata only, never raw secrets; if lost, issue/rotate a new credential.

### Exercise 11 — Is mTLS enough for authorization?

A client presents a certificate signed by a trusted CA. May the API allow it to call every endpoint because the TLS handshake passed?

**Hint:** No. Verify certificate identity, trust policy, and authorization per resource, operation, and tenant.

### Exercise 12 — Revoking tokens on long-lived connections

A gRPC stream checks the token once on open. The issuer revokes the token later, yet the stream stays open for two hours. Does this honor a "30-second revocation" promise?

**Hint:** Not if the stream continues executing unauthorized operations. Add re-authentication/disconnect hooks or periodic/per-operation permission checks matching the published SLA.

## 25. Secret lifecycle design checklist

- [ ] Distinguished **identity, credential, secret, authentication, and authorization**; never treat client IDs or public keys as secrets.
- [ ] Every service, tenant, and environment uses **appropriately scoped credentials**, clear owners, and least privilege.
- [ ] Issuers use **CSPRNG / proper cryptographic sources**; never predictable keys.
- [ ] Secrets are provisioned over authenticated, encrypted channels with strict access control and zero source-control exposure.
- [ ] Static API keys/secrets **never appear** in logs, traces, exceptions, URLs, or API docs.
- [ ] Secret manager / KMS / HSM / workload identity chosen to fit needs; encryption not equated with access governance.
- [ ] Random API keys store one-way verifiers where feasible; user passwords use **dedicated password hashing**.
- [ ] Clients enforce HTTPS/TLS and check origin, issuer, audience, scope, and object-level authorization.
- [ ] Maintain a **credential inventory** tracking key ID, owner, consumers, scopes, environment, expiry, and rotation policy.
- [ ] Schedule expirations and **automated refreshes** with retry/backoff/jitter, avoiding refresh storms.
- [ ] Rotations enforce **bounded overlap** or explicit maintenance plans if providers allow only one key.
- [ ] Workload caching, reloads, and rolling restarts verified; crons, batches, DR, and long-running workers not overlooked.
- [ ] For JWT/JWKS, separated **signing key rotation from access token revocation**, maintaining necessary public-key overlap.
- [ ] For refresh tokens, implemented safe storage, atomic replacement, and reuse/concurrency handling per issuer.
- [ ] Revocation defines **measured propagation latency**, cache rules, and long-lived connection handling.
- [ ] Prepared a **compromise runbook**: containment, revocation, re-issuance, forensics, root-cause remediation, and verification.
- [ ] Never roll back using an unsafe compromised credential.
- [ ] Credential management APIs omit secrets on GET metadata; issuance/revocation enforce authorization, audits, and idempotency.
- [ ] Clients separate **401, 403, 429, issuer failures, and business errors** without escalating privileges or looping indefinitely.
- [ ] Business retries after token refresh preserve **idempotency / reconciliation** when prior responses drop.
- [ ] Monitoring tracks key IDs, scopes, operations, and rotation health **without logging raw secrets**.
- [ ] Integration tests cover issue → use → rotate → revoke → reject, alongside expiry, failover, caching, leaks, and permissions.

---

**Key takeaway:** Secrets used for API authentication must be managed end to end across **provision → distribute → store → use → rotate → revoke**. Provisioning binds credentials to a **clear identity, least privilege, and bounded lifetime**; storage relies on protected vaults and controlled access; rotation accounts for **every consumer, cache, and overlap window**; and revocation specifies **exact scope and measured propagation delay**. Crucially, **rotating or revoking a secret does not resolve uncertain outcomes of in-flight business requests**: integration contracts still require idempotency, authorization checks, reconciliation, and observability to remain both secure and reliable.
