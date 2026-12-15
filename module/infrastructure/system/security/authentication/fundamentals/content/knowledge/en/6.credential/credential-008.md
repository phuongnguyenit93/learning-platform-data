# Credential Lifecycle

A credential is not secure merely because it was created with a strong algorithm. Secrets can be issued to the wrong subject, exposed during deployment, remain valid after a user loses a device, or continue being accepted for too long after revocation. The **credential lifecycle** spans the entire path of **enrollment/issuance → activation → usage → maintenance, renewal, or rotation → suspension/revocation → expiration and destruction**; every stage must protect identity and access rights.

For example, a service uses an API key to call a payment gateway. The key is cryptographically sound, yet leaks into CI logs, and is then "rotated" merely by adding a new key without revoking the old one. Attackers can still use the exposed key. Likewise, if a user removes a passkey in the UI while the server retains that credential registration, the old device can continue authenticating if other checks allow it.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` foundation, understanding the credential lifecycle enables designing authentication for passwords, MFA, passkeys, certificates, tokens, and sessions; securing identity linking and account recovery flows; and modeling trust boundaries against phishing, replay, and login abuse.

## 1. Distinguishing Credential, Authenticator, Identity, and Session

| Component | Role | Example | Relationship to Lifecycle |
| --- | --- | --- | --- |
| **Subject/identity** | Entity recognized within a trust scope | `user_42`, service account `checkout` | Can persist after replacing every credential |
| **Credential** | Cryptographic material or secret bound to a subject for authentication | Password verifier, registered passkey public key, API key, certificate | Has its own state, validity, and revocation mechanism |
| **Authenticator** | Component/device generating authentication evidence | Security key, TOTP app, hardware holding private key | Can be lost, replaced, or compromised |
| **Authentication event** | Outcome of verifying evidence at a point in time | Successful passkey verification at login | Has a timestamp and assurance level; does not remain valid forever |
| **Session/token** | Means of carrying an auth result or granted authority across subsequent requests | Session cookie, access token, refresh token | Has a separate lifecycle; must be handled when a credential is revoked |

**Never equate a credential with an account.** A single account may simultaneously hold a password, two passkeys, TOTP, and recovery codes. Revoking one passkey does not necessarily close the account, though it must block further use of that passkey. Conversely, when disabling an account, all remaining authentication paths must also be blocked per policy.

For passwords, systems typically **do not store the original password**; instead, they store a verifier produced by a suitable password-hashing function. For passkeys/WebAuthn, the server stores the **public key and credential metadata** while the private key stays in the authenticator. For client certificates, the server checks the certificate chain and proof of private key possession. For bearer tokens, **anyone holding a valid token can use it within its validity scope**, making token protection and revocation just as critical as issuance.

## 2. Lifecycle State Model

The states below form a conceptual model; not every system needs these exact names or every state. They clarify **when a credential remains accepted**.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create / start enrollment
    PENDING --> ACTIVE: Verify + activate
    PENDING --> ABANDONED: Expired / canceled enrollment
    ACTIVE --> ROTATING: Issue replacement credential
    ROTATING --> ACTIVE: Cutover completed
    ACTIVE --> SUSPENDED: Temporarily locked due to risk
    SUSPENDED --> ACTIVE: Controlled restoration
    ACTIVE --> EXPIRED: Validity period ended
    ROTATING --> REVOKED: Old credential revoked
    ACTIVE --> REVOKED: Compromised / user removed / account closed
    SUSPENDED --> REVOKED: Decision to revoke
    EXPIRED --> DESTROYED: Clean up data and keys
    REVOKED --> DESTROYED: Clean up data and keys
    ABANDONED --> DESTROYED: Clean up incomplete enrollment records
```

This model illustrates **replacing an active credential with another**; in practice, rotation creates a new credential record with its own ID and transitions the old record's state. Never move a `REVOKED` credential back to `ACTIVE`. When reissuance is needed, create a new credential to preserve a clean audit history.

| Stage | Primary Actions | Conditions to Guarantee |
| --- | --- | --- |
| **Enrollment / issuance** | Create or bind credential to subject | Exact subject, exact tenant, trusted issuance source, valid enrollment authority |
| **Activation** | Confirm proof of possession or complete verification step | Credential untampered; transaction/challenge unexpired and single-use |
| **Usage** | Verifier checks evidence on each request | Valid issuer, subject, audience/origin, time, and policy |
| **Renewal / rotation** | Replace key, secret, or extend validity | New credential valid; old credential path cut off on schedule |
| **Suspension** | Block usage while unresolved risk exists | Enforced consistently across all relevant verifiers |
| **Revocation** | Declare credential no longer accepted | No continued acceptance due to stale caches or overlooked sessions |
| **Expiration** | Automatically lose validity over time | Enforce time checks at verification; never "extend" by skipping checks |
| **Destruction** | Purge unnecessary secrets, keys, and records | Leave no usable copies behind; retain minimal audit metadata per policy |

### Invariants Across Every State

1. **Right subject:** a `credential_id` belongs only to one valid subject within a defined identity scope; never auto-link via email or client-declared fields.
2. **Right transaction:** challenges, codes, or confirmation tokens must be bound to the exact action, target, context, and lifetime; one-time tokens must be consumed atomically.
3. **Only permitted credentials pass authentication:** check not only signatures/hashes, but also state, expiration, and intended purpose.
4. **No privilege escalation:** credentials prove the subject; API permissions and data access must still be decided by policy.
5. **Measurable revocation effectiveness:** know how long it takes from marking `REVOKED` until services actually reject the credential.
6. **Never reuse destroyed credential IDs:** new credentials need fresh IDs/versions so old tokens or links cannot accidentally regain recognition.

## 3. Provisioning and Enrollment: The First Segment of the Trust Boundary

When issuing a credential, the system must answer: **Who requested it? Whom will the credential belong to? Who has authority to issue? What evidence shows the credential reached the right destination?** This is a common attack target, as attackers seek to enroll their own authentication factor into a victim's account.

### 3.1. For Human Users

Example: a user with a password wants to add a passkey:

1. The server validates the active session and requires **reauthentication (step-up)** if the action is high-risk or the session is stale.
2. The server generates a random challenge bound to the account, tenant, session, `REGISTER_PASSKEY` action type, and expiry.
3. The authenticator creates a key pair and returns the WebAuthn registration result. The server uses a trusted verification library to check challenge, origin, RP ID, authenticator details per policy, and credential ID uniqueness.
4. The server stores the public key / credential ID under the **subject ID obtained from the verified session**, never from a client-sent `userId` field.
5. Record an audit event and notify the account owner of the added authentication method; consider notifying via an already-trusted channel to detect takeovers.

Never auto-bind a passkey to an account simply because a device reports an email. For federated login, use verified IdP identifiers (such as `(iss, sub)` in OIDC) and a proper account-linking flow; email is a contact attribute that can change or overlap.

**TOTP/MFA enrollment** adds a step proving the authenticator received the secret: after displaying the secret over a protected channel, require the user to enter a valid code before marking MFA `ACTIVE`. TOTP secrets must be encrypted at rest because the verifier must compute matching codes; never log plaintext seeds. **Recovery codes** should be randomly generated, shown to the user once, and stored as appropriately protected verifiers; each code must be single-use.

### 3.2. For Workloads and Services

API keys or certificates issued to services must bind to **service identity**, environment, tenant/project, and permission scope. Issuers must rely on trustworthy platform deployment metadata or authorized requests rather than self-declared `serviceName` strings. In automated systems, prefer short-lived credentials obtained via workload identity, mTLS, or federation over long-lived shared secrets.

For example, production `checkout` must never be allowed to obtain a certificate representing `billing` merely by passing `subject=billing`. Issuance policy must verify that the running workload is authorized for that subject.

### 3.3. Delivering Credentials to Their Destination

Credentials must be delivered over protected channels, minimizing exposure in **URLs, shell history, committed config files, logs, CI artifacts, or error messages**. Static API keys should normally display the full secret **once** at creation; the server can store a one-way verifier plus a prefix/ID for lookup. Private keys for mTLS should be generated/stored in a key vault or suitable protective store; with passkeys, private keys normally never leave the authenticator.

## 4. Using Credentials: Authentication Is More Than Matching Secrets

On every use, the verifier must check not just cryptographic evidence, but also **context bindings** and current status.

```mermaid
sequenceDiagram
    participant C as Client / workload
    participant V as Verifier
    participant R as Credential + status store
    participant P as Policy / account state
    C->>V: Present authentication evidence
    V->>R: Look up credential ID / subject via trusted info
    R-->>V: Verifier key/hash, subject, status, expiry
    V->>V: Verify signature / secret / challenge / audience
    V->>P: Check subject, tenant, policy, account status
    alt Credential ACTIVE, right context, and permitted
        V-->>C: Auth succeeded; may issue suitable session/token
    else Credential revoked, wrong target, or invalid
        V-->>C: Reject; do not create new session
    end
```

| Credential Type | Primary Evidence and Checks | Risks to Watch |
| --- | --- | --- |
| **Password** | Match password verifier with a password KDF; limit guessing | Credential stuffing, phishing, password database leaks |
| **TOTP** | Check code within a tight time window, bound to active auth account/session | Real-time phishing, replay within same time step, brute force |
| **Passkey/WebAuthn** | Verify challenge, signature, registered public key, origin, RP ID, and UP/UV flags per policy | Wrong-account enrollment, stale challenge acceptance, missing RP/origin checks |
| **API key** | Look up by ID/prefix; verify secret via verifier, status, scope, expiry | Log exposure, cross-environment reuse, overly broad privileges |
| **X.509 client certificate** | Verify mTLS, CA chain, validity, key purpose, SAN identity, and trust/revocation policy | Trusting wrong CA, wrong trust domain, stolen private key |
| **Access token/JWT** | Verify signature or introspection, issuer, audience, `exp`/`nbf`, subject, suitable permissions | Validly signed token with wrong audience; bearer token replay |

**Phishing resistance:** users can be tricked into entering passwords and TOTP codes on fake pages. WebAuthn/passkeys bind authentication to RP/origin, offering stronger phishing resistance when implemented properly. **Replay protection:** captured OTPs, bearer tokens, or evidence can be reused within their validity window without extra bindings. Enforce transaction-bound fresh challenges, one-time tokens, short lifetimes, attempt limits, and proof-of-possession/channel bindings where appropriate.

**Separating authentication from authorization:** a valid `checkout` credential does not grant `billing.admin` rights. APIs must check the principal and scope/roles against current policy; never trust client-asserted permissions.

## 5. Lifetime and Rotation Policies by Type

No single expiration window or rotation cadence fits every credential. Decisions depend on threat model, revocation capability, compromise impact, availability, and storage hardware.

| Type | Lifetime and Replacement Management | What Not to Do |
| --- | --- | --- |
| **User password** | Encourage strong/unique passwords and password managers; force change upon leak evidence or valid request; store new hash with modern KDF | Arbitrary periodic forced changes without cause; password reuse or plaintext storage |
| **TOTP and recovery codes** | Rotate secret on lost/compromised device; reissue recovery codes on recovery and invalidate old set | Allowing multi-use recovery codes or keeping excessive old secrets active concurrently |
| **Passkey** | Multiple credentials allowed; add new via verified session; remove lost/untrusted ones | Assuming password change revokes passkeys; leaving accounts without controlled recovery |
| **API key / client secret** | Enforce expiry and scopes; rotate per service with short controlled overlap during rollout | Using a single immortal secret across many systems without tracking usage |
| **Client certificate** | Enforce `notBefore`/`notAfter`; automate renewal and trusted key distribution; consider CRL/OCSP or short-lived certs by architecture | Checking only CA while ignoring expiry and SAN; keeping old private keys forever |
| **Access token** | Relatively short lifetime; verify issuer/audience; design needed revocation checks | Allowing excessively long lifetimes or letting tokens work across all APIs |
| **Refresh token** | Protect as sensitive credential; rotate and detect reuse where appropriate; revoke per account/device/session | Treating it as unprotected client-side storage data |
| **Session cookie/ID** | Unpredictable random generation; rotate on login/privilege elevation; server-side expiry and revocation | Infinite sessions or keeping the same session ID across auth state transitions |

### 5.1. Zero-Downtime Rotation

For continuously running systems, rotating an API key or certificate generally requires a **controlled overlap window**:

1. **Inventory:** know the owning app, environment, owner, scopes, and everywhere the old credential is used.
2. **Issue new credential:** generate a new secret/key with a distinct ID or version and clear expiry; store in the secret manager with restricted read access.
3. **Distribute and verify:** update workloads, verify calls to target systems succeed with the new credential; monitor auth errors and old credential usage metrics.
4. **Revoke old credential:** set a short policy deadline and reject the old key after cutover; never leave both valid indefinitely.
5. **Clean up and record:** purge the old secret where no longer needed, update inventory and audits; account for copies in deployment history, caches, and backups.

**Example:** `reporting` uses API key `K1`; create `K2`, roll out `K2` to all replicas, verify traffic uses `K2`, then revoke `K1`. If `K1` **is confirmed compromised**, do not prioritize convenience via a long overlap: cut or restrict access immediately, handling any controlled disruption per incident response plans.

For **certificates**, distinguish rotating the **certificate** (issuing a new cert, possibly reusing the key if policy permits) from rotating the **private key** (generating a new key pair). When private key exposure is suspected, reissuing a cert for the same key **does not remove the risk**; rotate the key, revoke the old key's trust, and audit everywhere it was trusted.

### 5.2. Do Not Confuse "Refresh" with "Rotation"

Renewing an access token via a refresh token is a **new-token issuance flow**, not necessarily replacing a root credential like a passkey or password. **Refresh token rotation** means each used refresh token is replaced by a new refresh token; if an old token is reused, the system can treat it as theft and revoke the token family per policy. Concurrency across valid refresh requests, dropped connections, and retries must be handled gracefully so legitimate users are not needlessly locked out.

## 6. Revocation and Expiration: When Is It Actually Still Valid?

**Expiration** occurs at a pre-defined timestamp; **revocation** is a decision to invalidate a credential before it expires. Suspension can be reversed per policy, whereas revoked credentials should be replaced with new ones. The system must evaluate both at authentication decision points.

Events commonly triggering revocation or replacement:

- User reports a lost device, leaked password, phishing incident, or unrecognized login.
- Administrator disables an account, revokes privileges, ends tenant membership, or processes employee offboarding.
- Service private key leaks, or an API key appears in a source repository or logs.
- Refresh token reuse detected, signs of session hijacking, or unauthorized MFA/passkey enrollment.
- Identity provider change, account closure, or termination of an integrated service contract.

### 6.1. How Far Must Revocation Propagate?

A revoked credential may have spawned **existing downstream auth artifacts**: user sessions, refresh tokens, access tokens, or service delegation tokens. Clear propagation policies are needed:

| Event | Minimum Items to Review |
| --- | --- |
| Revoking a lost-device passkey | Reject that credential ID; evaluate sessions on that device and risky sessions |
| Password change after suspected takeover | Replace password verifier; consider revoking all sessions/refresh tokens and forcing reauthentication |
| Removing TOTP or replacing recovery codes | Stop accepting old seeds/codes; enforce reauthentication checks in sensitive flows |
| API key exposure | Revoke key, rotate secret, reduce privileges, audit usage logs, assess impact |
| Certificate private key exposure | Rotate key pair, revoke/shorten TTL, update trust stores and related sessions as needed |
| Deleting or locking an account | Reject all remaining credentials; revoke sessions/refresh tokens; block access tokens per access control model |

For already-issued **self-contained JWTs**, changing the source credential's status does not invalidate the token's signature. If APIs check only the signature and `exp`, old tokens remain accepted. Early-revocation options include short-lived tokens paired with account/session status checks, introspection, `jti` denylists, or an `auth_version` checked against a trusted source. Each choice trades off latency, caching, and availability; define the **maximum acceptable revocation lag**.

For X.509 certificates, decide how to use **CRL/OCSP**, short-lived certificates, or an alternative issuance policy suitable for the deployment environment. Some mTLS setups lean heavily on short-lived certificates and trust bundle updates instead of per-connection revocation lookups. Never simply mark a certificate `REVOKED` in an internal database and assume every peer immediately stops trusting it.

### 6.2. Races and Caching at the Revocation Boundary

Suppose an API request passes credential verification at time T1, an admin revokes the credential at T2, and business execution runs at T3. For sensitive actions, define the **final permission check point** and handle race conditions per policy. Updating credential status and emitting events should use consistent mechanisms such as transactions/outbox patterns, idempotent consumers, and time-bounded caches. The goal is not promising zero-millisecond cut-off for in-flight requests, but designing a **verifiable access-termination SLA**.

## 7. Storage, Protection, and Destruction of Credentials

Safe processes must account for every location a credential can appear, not just the primary database.

| Data Group | Appropriate Protection | Cleanup Considerations |
| --- | --- | --- |
| Password verifier | Argon2id or properly configured modern password KDF with unique salt; optional separately protected pepper by architecture | Never store plaintext; remove old hashes upon change if no valid need remains |
| TOTP seed | Encrypt at rest, restrict access/decryption; protect enrollment path | Revoke seed and all system copies; keep out of logs |
| Recovery codes | Strong random secrets stored as proper verifiers, consumed once | Reuse or retaining old sets creates side entry paths |
| Random API key | Show secret once; store verification hash/HMAC, ID/prefix for lookup, narrow scopes | Revoke key before purging metadata needed for audit trails |
| Server/workload private key | Key vault, secret manager, HSM, or workload identity; minimize human/process read rights | Rotate/cut access; deleting a file does not wipe backups or snapshots |
| Public keys, certificates | Not secret, yet protect **integrity** and accurate subject mapping | Unregister/untrust by state; keep minimal audit records if needed |
| Session/refresh token | Store safely; server-side tokens use proper verifiers; cookies use `Secure`, `HttpOnly`, `SameSite` per context | Revoke on logout, risk, or account closure; never log full tokens |

**Physical deletion is rarely instantaneous** where backups or immutable logs exist. Limit backup retention, control access, and establish restore procedures so revoked credential states **are never resurrected**. If using cryptographic erasure by destroying encryption keys, verify the scope and all copies of those keys before treating destruction as effective.

**Never log secrets:** audits should record `credential_id`/type, subject, acting actor, source, prior/new status, timestamp, and correlation ID; never log raw passwords, TOTP seeds, recovery codes, private keys, session cookies, bearer tokens, or full API keys.

## 8. Implementation Pattern: Versioned, Stateful API Key Management

API keys illustrate a full lifecycle clearly because they require issuance, secure secret storage, verification, rotation, and revocation. The following is **Java pseudocode** illustrating business responsibilities; request validation, cryptography, transactions, and storage in production must use vetted libraries and platforms.

```java
enum CredentialState { PENDING, ACTIVE, SUSPENDED, REVOKED, EXPIRED }

record ApiCredential(
    String id,
    String subjectId,
    String tenantId,
    byte[] secretVerifier,     // E.g. server-keyed HMAC.
    CredentialState state,
    Instant expiresAt,
    Set<String> scopes,
    long version
) {}

// Issuance: generate high-entropy random secret via CSPRNG,
// bind to subject from authenticated principal; return secret once to caller.
IssuedKey createKey(Principal actor, Subject target, Set<String> scopes) {
    requireCanManageCredential(actor, target, scopes);
    requireRecentStrongAuth(actor, "CREATE_API_KEY");

    byte[] secret = secureRandomBytes(32);
    String id = newRandomCredentialId();
    byte[] verifier = serverKeyedHmac(secret); // HMAC key stored separately.
    repository.insert(id, target.id(), target.tenantId(), verifier,
                      ACTIVE, policy.expiryFor(scopes), scopes);
    audit.recordWithoutSecret("API_KEY_CREATED", actor.id(), target.id(), id);
    return new IssuedKey(id, encodeForOneTimeDisplay(secret));
}

// Every request: extract principal from verified credential,
// never from client-asserted subject headers.
AuthenticatedPrincipal authenticateApiKey(String id, String presentedSecret) {
    ApiCredential credential = repository.findById(id);
    if (credential == null || credential.state() != ACTIVE) return DENY;
    if (!now().isBefore(credential.expiresAt())) return DENY;
    if (!subjectStore.isActive(credential.tenantId(), credential.subjectId())) {
        return DENY;
    }
    byte[] candidate = serverKeyedHmac(decodeSecret(presentedSecret));
    if (!constantTimeEquals(candidate, credential.secretVerifier())) return DENY;
    return new AuthenticatedPrincipal(credential.subjectId(),
                                      credential.tenantId(), credential.scopes());
}

// Revocation: verify actor's management permission, transition state
// via conditional update to prevent concurrent overwrites.
void revokeKey(Principal actor, String credentialId) {
    repository.transaction(() -> {
        ApiCredential current = repository.lockById(credentialId);
        requireCanManageCredential(actor, current);
        if (current.state() == REVOKED) return; // Idempotent.
        repository.updateStateIfVersion(credentialId, current.version(), REVOKED);
        outbox.append("CredentialRevoked", credentialId);
        audit.recordWithoutSecret("API_KEY_REVOKED", actor.id(),
                                  current.subjectId(), credentialId);
    });
}
```

**Important notes on this pattern:**

- Secrets must have ample entropy; never derive them from emails, timestamps, or poorly seeded UUIDs. For strong random API keys, a server-keyed one-way HMAC verifier is an option; **user-chosen passwords require a password KDF**, not a fast general HMAC.
- `decodeSecret`, `constantTimeEquals`, scope assignment, quota/rate-limit checks, and error handling must all be fully implemented. Do not leak which key IDs or subjects exist in error responses unnecessarily.
- State/version updates must be genuinely **atomic** and check the conditional update count; if an update fails due to a version change, handle retries/conflicts cleanly.
- If verifiers cache key state, enforce invalidation or TTLs aligned with revocation commitments. Merely emitting a `CredentialRevoked` event without controlling caches does not guarantee prompt revocation.
- For rotation, generate a **new credential ID**, confirm workloads moved to the new key, then revoke the old key on schedule. If exposure is suspected, revoke immediately per incident response.
- Check scopes at each API/operation post-auth; `AuthenticatedPrincipal` does not authorize access to all resources.

## 9. Handling Lost Credentials, Exposure, and Recovery

### 9.1. Exposure Differs from Natural Expiration

If password exposure is suspected, changing the password is only part of the response: review active sessions, refresh tokens, recently altered MFA, and signs of abuse. If a service's private key leaks, generate a **new key pair** and audit everywhere the old certificate was trusted; renewing a certificate with the same exposed key does not fix the root issue.

### 9.2. Recovery Also Creates a New Authentication Path

Users who lose authenticators may need recovery, yet weak recovery becomes a bypass around strong MFA/passkeys. A recovery flow must:

1. Identify the target account without leaking unnecessary sensitive details.
2. Verify recovery evidence proportional to risk; if using confirmation tokens, make them random, short-lived, **single-use**, and bound to the exact subject/action.
3. Rate-limit attempts, monitor anomalies, and apply waiting periods or assisted verification when warranted.
4. Enroll the new credential for the exact subject; **revoke lost credentials** and evaluate active sessions.
5. Notify via previously verified channels whenever possible; provide a clear recourse if the user does not recognize the change.

A recovery email does not automatically prove real-world identity or control over all account credentials; recovery assurance must match the risk model. In particular, requests to change MFA or add a new passkey generally require reauthentication via a remaining trusted factor or a sufficiently strong recovery workflow.

### 9.3. Phishing and Replay During Credential Changes

Attackers may send spoofed "credential expiring soon" pages to harvest passwords/OTPs, or steal password-reset links and replay them. Services need verifiable notices, must never ask for secrets via email/chat, must check WebAuthn origin/RP, and must consume tokens atomically once. Credential-change actions must bind to the **verified account and session/transaction**, not merely a `userId` parameter in a request.

## 10. Operating and Monitoring the Lifecycle

A sound credential management system must know **who owns each credential, where it is used, when it expires, whether usage is anomalous, and who has authority to revoke it**.

A minimal inventory for a credential service can include: `credential_id`, `subject_id`, `tenant`, `issuer`, `type`, `environment`, `created_at`, `activated_at`, `expires_at`, `last_used_at`, `state`, `rotation_due_at`, `owner`, `scopes`, and audit info. Raw secrets are never needed to build an inventory.

Set alerts for approaching expirations, failed rotations, spikes in auth failures, old keys still in use past cutover, token reuse, and unusual MFA/passkey modifications. **`last_used_at`** helps detect idle keys, yet is insufficient on its own to declare a key safe: logs or caches can lag or drop events.

In multi-service systems, clarify **who holds final authority over credential state**. If a gateway verifies tokens while downstream services cache permissions, model revocation propagation and test real-world latency. If one credential is shared across many services, revoking it can cause broad outages; issue separate credentials per service, environment, and permission scope instead.

## 11. Testing the Credential Lifecycle

Testing must cover states and trust boundaries, not just happy-path logins.

| Test Scenario | Expected Behavior |
| --- | --- |
| Client sends `subjectId` different from authenticated account when adding a passkey | Credential is not registered to the other subject |
| Reusing an already-consumed registration challenge or reset token | Rejected; no new credential created |
| Valid TOTP belonging to another account or another MFA session | Does not complete authentication for current account |
| `SUSPENDED` / `REVOKED` / `EXPIRED` credential with valid signature or secret | Not accepted |
| Validly signed JWT with wrong `aud` or `iss` | API rejects |
| Old API key still used after revocation date | Rejected, with appropriate monitoring signal |
| Concurrent revocation and renewal requests | Consistent final state; revoked credential is never resurrected |
| Private key leaked, then new certificate issued keeping the same key | Audit/check flags that rotation plan failed to eliminate risk |
| Account locked while access tokens remain unexpired | APIs enforce account-blocking policy within revocation SLA bounds |
| Database restored from an older backup | Previously revoked credentials are not unintentionally reactivated |
| User loses all MFA/passkeys | Controlled recovery; attacker cannot add new factors via self-asserted info alone |
| Application, gateway, and CI logs | Contain no raw secrets, tokens, or recovery codes |
| Re-registering an account with an old email address | Old subject's credentials are never auto-bound to the new subject |

### Case Study Exercise

An application has two services `order-service` and `invoice-service` sharing a single non-expiring API key `K-legacy`. All replicas read the key from environment variables, and the key has permissions to both read orders and write invoices. After a deployment, a log file leaks the key. Operations creates `K-new`, yet two weeks later requests using `K-legacy` are still succeeding.

**Task:** Identify the credential-lifecycle failures and propose a replacement plan.

**Solution guide:**

1. **Scope exposure:** identify everywhere the key is stored, API call paths, replicas, current permissions, and potential unauthorized usage; treat `K-legacy` as compromised.
2. **Revoke and respond:** prioritize cutting or restricting `K-legacy` immediately per risk severity; monitor traffic and manage controlled service impact. Creating `K-new` alone does not complete rotation.
3. **Separate identities and rights:** issue distinct credentials for `order-service` and `invoice-service` with least-privilege scopes per role, explicit owners, expirations, and separate revocation policies.
4. **Upgrade provisioning:** prefer a secret manager or workload identity/federation for short-lived credentials where infrastructure allows; block printing secrets to logs and CI artifacts.
5. **Verify cutover:** monitor live traffic, reject the old credential at verifiers, test using the old key directly, and inspect caches and audits to prove revocation took effect.

## 12. Self-Check Questions

1. **Why can a credential remain insecure despite strong cryptographic algorithms?** Because it may be issued to the wrong subject, leaked in storage, misused out of context, replayed, or left unrevoked after compromise.
2. **Does changing a password automatically log out every session and revoke passkeys?** No. Password verifiers, passkeys, sessions, and tokens have independent lifecycles; explicit revocation and reauthentication policies are required.
3. **Why must an exposed API key be revoked rather than simply issuing an additional new key?** Because the old key can keep authenticating until explicitly rejected at verification points.
4. **What is the difference between expiration and revocation?** Expiration occurs at a pre-set time limit; revocation is an explicit decision to invalidate a credential earlier.
5. **Why constrain a token's audience, subject, and lifetime?** To prevent tokens issued for one service/account/transaction from working elsewhere and to narrow the replay window.
6. **When is rotation considered complete?** When the new credential works properly, the old credential is no longer accepted per policy, unneeded copies are handled, and audits/monitoring confirm the result.

**Remember:** A credential is trustworthy only when **issued to the right subject, kept secret or key-protected properly, verified in the right context, replaced at the right time, and rejected upon expiration or revocation**. Managing lifecycles across credentials, sessions/tokens, and identity systems is essential for real-world authentication security.
