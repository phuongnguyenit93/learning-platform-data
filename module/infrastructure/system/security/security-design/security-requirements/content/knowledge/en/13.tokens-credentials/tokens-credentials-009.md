# Token storage

## 1. Storing a token means holding access capability

Tokens are not ordinary configuration data. With bearer tokens, anyone obtaining a valid value can exercise the attached permissions without knowing the user's password. An application with sound authorization logic can still be compromised if tokens appear in overly broad databases, logs, browser storage, or uncontrolled backups.

The objective of token storage is not merely "being encrypted," but rather:

> Only components that genuinely need to use or verify a token may access the data representation required for that task; all copies must be restricted in access permissions, lifetime, and recoverability strictly aligned with the credential lifecycle.

Storage requirements must cover the token value, validity-governing metadata, and data-protection keys. If an attacker cannot alter the token yet can swap `subjectId`, `tenantId`, or revocation status in the store, they can still subvert permission bindings.

In the security requirements module, what must be produced is a verifiable contract: which token types are stored, where, in what form, who may read or use them, when they are purged, and how leaks or data recovery are handled.

## 2. First question: do you need to retrieve the original token?

Two systems both "store tokens" yet may have completely different goals:

1. A server issues its own tokens and only needs to verify values sent back by clients.
2. A client receives a token from another system and later needs to present that exact token to call APIs or refresh.

This distinction determines whether one-way data suffices or decryptable protection is required.

| Role | Practical need | Suitable storage form to evaluate |
|---|---|---|
| Server verifying self-managed opaque session tokens | Compare presented token with session record | One-way verifier and metadata, if fitting the model |
| Authorization server managing its own opaque refresh tokens | Identify, verify, rotate, and revoke tokens | Can store one-way verifiers per protocol design |
| OAuth client holding another provider's refresh tokens | Send original token back to token endpoint | Retrievable store with encryption and access control |
| Resource server validating JWTs | Verify tokens received on requests | Usually no need to persistently store full raw tokens just to check signatures |
| Browser holding session credentials | Send credential when calling app | Client mechanism chosen by script, cookie, and session boundaries |

You cannot send `SHA-256(refreshToken)` in place of the original refresh token to an authorization server expecting the original token. Conversely, a server that only verifies tokens may not need to retain a copy reusable as a bearer credential.

### Hashing, encryption, and encoding are not interchangeable

| Mechanism | Can the original value be recovered by normal design? | Role |
|---|---|---|
| Encoding such as Base64 | Yes, without a secret | Data representation |
| One-way hash | No decryption operation exists | Producing verifiers in suitable models |
| Authenticated encryption | Yes, when authorized to use the key | Confidentiality and integrity of encrypted data |
| Read/use access control | Not a data transformation | Restricting which principals access data or operations |

Base64 is not security encryption. Signed JWTs also do not hide their payloads. Data encryption does not replace defining who is allowed to request decryption.

## 3. Start from the threat model and copy map

No single storage attribute covers every intrusion vector. Specify attacker capabilities and what the system must protect in each case.

| Attacker capability | Typical risk | Controls to consider |
|---|---|---|
| Can only read a database dump | Steal raw bearer tokens or permission data | One-way verifiers where possible; encryption with keys outside dump; limit metadata |
| Can read disks or snapshots | Steal files, caches, swap, backups | Protect storage, keys, snapshot permissions, and dump policies |
| Runs script inside application origin | Read script-accessible data and act under user session | Reduce token exposure to scripts, prevent XSS, protect actions |
| Compromises a process authorized to decrypt | Capture plaintext during use or key-service calls | Least privilege, isolation, blast-radius limits, detection, and revocation |
| Can modify token records | Alter recipient, scope, state, or verifier | Protect write access and integrity; verify permission bindings |
| Has read access to logs or support tools | Harvest accidentally logged tokens | Redaction, stripping credentials before emitting telemetry, narrow read access |

For example, database disk encryption protects against stolen drives yet does not stop an account with `SELECT` privileges from reading plaintext columns via the database service. Application-layer encryption with keys outside the database addresses a different boundary, yet still does not stop a process authorized to decrypt from abusing that privilege.

### The copy map must be complete

```text
Token received or created
    → process memory
    → cookies or client storage areas
    → database / secret store / cache
    → replicas and backups

Leak branches to control:
    request logs, tracing, errors, crash dumps,
    debug tools, queues, exports, and support bundles
```

For each storage point, answer: does the token need to appear here, who can read it, can it be bulk-exported, how long does it persist, and when do copies lose authority to grant access.

## 4. Storing verifiers when the server only needs to verify

Suppose the application issues sufficiently strong random opaque session tokens itself. The server can store a verifier rather than keeping raw bearer tokens in the session store.

An illustrative design splits two parts:

```text
Client holds:
    publicLookupId.secret

Server holds:
    publicLookupId
    digest(secret)
    subjectId, tenantId
    issuedAt, expiresAt, state
    required lifecycle metadata
```

`publicLookupId` helps locate the record, not prove authentication. `secret` is the part that must be unpredictable and protected by the client. Do not count the length of the public lookup ID toward the secret's entropy budget.

OWASP describes storing one-way verifiers to reduce reuse risk if the session store is read, alongside separating lookup IDs from secret verifiers. See [OWASP Session Management — Server-Side Session Token Storage](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#server-side-session-token-storage).

### 4.1. Illustrative issuance and verification flow

```text
Issuance:
    generate publicLookupId per collision-free policy
    generate secret from sufficiently strong cryptographic randomness
    compute verifier from all bytes of secret
    store verifier and metadata via non-overwriting create operation
    return token to client over protected channel

Verification:
    parse token with format and length bounds
    locate record by publicLookupId
    compute verifier from presented secret
    compare verifiers using an appropriate mechanism
    check state, lifetime, subject, and scope
    establish authentication context only after all conditions pass
```

These steps are design pseudocode, not a complete implementation. When comparing secret verifier bytes, use comparison mechanisms designed to limit timing leakage. Also examine whole-endpoint behavior; a single constant-time comparison does not guarantee all processing branches have indistinguishable timing.

### 4.2. Why not mechanically apply password-hashing rules?

Random tokens with large secret spaces differ from user-chosen passwords. For strong random tokens, an appropriate cryptographic hash like SHA-256 can serve as a verifier without needing slow work-factor stretching meant for weak passwords.

The critical condition is that the secret is genuinely unpredictable. Six-digit codes, timestamps, or tokens from predictable generators can still be brute-forced offline if the verifier dump leaks. Never use remarks about strong random tokens to justify fast hashing for every credential.

If the design chooses HMAC with a separate key for extra protection when only the database is read, specify key management, versioning, rotation, and legacy verification. HMAC does not remove the need for strong tokens, and the key must not reside inside the same dump assumed to leak.

### 4.3. Limits of one-way verifiers

Verifiers mitigate read-only data exposure. They do not protect when an attacker can modify records, swap a verifier for their own, change the recipient, or control the verification process.

Never log or store raw secrets in another column or secondary backup and claim the main store "only keeps hashes." The goal holds only if copies within the threat scope also contain no reusable credentials.

When the client loses the original secret, the server cannot recover it from the hash to resend it. Recovery workflows must issue a fresh credential on valid authentication grounds rather than turning the verifier into an accepted substitute credential.

## 5. Storing retrievable tokens with decryptable protection

A backend calling external services often needs to present original access or refresh tokens. Here plaintext retrieval must be restricted; storing only hashes is impossible.

A conceptual model:

```text
Original token
    → authenticated encryption at chosen boundary
    → ciphertext + required metadata in data store

Authorized workload
    → verify permission to fetch token for exact purpose
    → request key usage via KMS or equivalent mechanism
    → decrypt only for the duration needed
    → call exact target service
```

Not every application needs to invent an encryption protocol. Suitable libraries or secrets-management services may be used, yet you must still know which boundaries are protected and which principals may decrypt.

### 5.1. Separate data-read permission from decryption permission

A support engineer may need to inspect issuer, expiration timestamp, and connection status without needing raw refresh tokens. A reporting job may read metadata without being allowed to call KMS to decrypt.

OWASP recommends applying least privilege and granular access control for secrets-management systems. See [OWASP Secrets Management — Access Control](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#23-access-control).

Policy should separately state:

- Who may view metadata?
- Which workloads may read ciphertext?
- Which workloads may use keys or request plaintext?
- Who may alter policies, export, back up, or restore secrets?
- How are emergency privileges time-bounded and audited?

Bulk decryption privileges generally carry much higher impact than handling one token for one account. Never grant broad default access to every component sharing a database.

### 5.2. Protect binding to tenant and purpose

If a ciphertext is moved to another user's record, the application must never use that token under the wrong context. Protect and verify bindings between the token and subject, tenant, issuer, client, and target resource per contract.

When the encryption mechanism supports authenticated associated data, appropriate context fields can be bound to ciphertext to detect unauthorized relocation. However, that context data must be sourced and verified from a trusted source. Successful decryption alone does not prove the caller is authorized to use the secret.

The token store must enforce tenant and authorization checks at APIs fetching or using tokens, not rely solely on client-sent path parameters. Each layer must perform its duty rather than assuming "encryption exists" suffices.

### 5.3. Keys are part of storage design

Requirements must state how keys are generated, stored, used, rotated, disabled, and recovered. Never keep decryption keys alongside ciphertext in the same config file or deployment image accessible to anyone reading data.

Rotating encryption keys does not automatically rotate external tokens, and revoking tokens does not rotate encryption keys. The two lifecycles are related yet distinct. When rotating keys, handle data versioning and reading still-valid records per the chosen workflow.

If the key service is unreachable, the system must fail per defined policy. Never write temporary plaintext to disk or fall back to default keys to keep running without an approved design.

## 6. Tokens in the browser

### 6.1. Distinguish storage areas

| Storage method | Properties to understand | Remaining risk |
|---|---|---|
| JavaScript memory | Typically does not persist after page context closes | Malicious script in the same context can use or exfiltrate data |
| `localStorage` | Persistent and accessible to same-origin scripts | XSS or compromised libraries can read tokens |
| `sessionStorage` | Different tab lifecycle and scope than `localStorage` | Still readable by script in authorized contexts |
| IndexedDB | Stores structured data under origin rules | Not a secret vault immune to same-origin code |
| `HttpOnly` cookie | Prevents script from reading value via standard cookie APIs | Browser still attaches cookie on matching requests |

Renaming a storage key or encrypting a token with a key also kept in readable JavaScript creates no trustworthy secret boundary against XSS. Determine whether an attacker can capture both the data and decryption capability.

An architecture reducing token exposure to browsers keeps access and refresh tokens on a backend while the browser holds only a session credential to talk to that backend. Even then, the system must protect session credentials, verify authorization, and prevent CSRF across the browser–backend boundary. Moving tokens to the backend does not finish all security requirements.

### 6.2. Cookies need complete policies

Example host session cookie:

```http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This is an illustrative session cookie, not a real access token. With the `__Host-` prefix, the cookie must set `Secure`, `Path=/`, and omit `Domain` in supporting user agents. `HttpOnly` prevents scripts from reading the cookie, yet the cookie is still sent on matching requests. See [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Attributes must fit the real flow. `SameSite=Lax` does not block all CSRF; `Secure` does not prevent someone with read access to the client machine from extracting data; cookie paths are not an authorization boundary between parts of an application.

If cross-site cookies are needed, separately evaluate compatibility, cookie policy, and anti-forgery measures. Never widen domains or weaken protections just to make a login flow work without understanding the new scope.

### 6.3. Logout and switching accounts

When ending a session, clear managed cookies and client state properly. Yet deleting tokens from storage does not invalidate copies elsewhere; server-side termination or appropriate token limits are required.

When switching from account A to B, in-memory caches, service workers, or client data layers must never return A's data to B. This is a client data-isolation requirement requiring testing beyond merely verifying cookies changed.

## 7. Tokens on mobile and desktop clients

Native apps must assess both on-device stored data and credential usability if a device is lost or a process is compromised.

On Android, Keystore primarily protects cryptographic keys and restricts key usage; do not phrase it as if every token string is automatically stored safely inside Keystore directly. A design may use a Keystore-protected key to encrypt token data stored in app storage. Hardware-backed protection depends on device and configuration. See [Android Keystore system](https://developer.android.com/privacy-and-security/keystore).

On Apple platforms, Keychain provides storage for small sensitive items. When applied to tokens, choose accessibility and sharing attributes matching app requirements. See [Apple Keychain services](https://developer.apple.com/documentation/security/keychain-services).

A native client specification must answer:

- Which credentials must persist after closing the app, and which remain in memory only?
- While the device is locked, which components may still use tokens?
- Is user authentication required before using keys or secrets?
- Is data backed up, synced, or transferred to new devices?
- Is cross-app sharing genuinely necessary?
- What do logout, lost devices, and account switching erase or revoke?

Never place tokens in preferences, config files, or ordinary databases merely because they sit in the app's private directory. If the threat model includes reading device data, protections matching that capability are required.

OS secure storage does not eliminate runtime risks. Whenever the app is permitted to use tokens, plaintext or credential-use capability can still appear inside the app's execution boundary. Combine with least privilege, lifetimes, and server-side revocation.

## 8. Storage lifecycle: expiration, caches, backups, and recovery

### 8.1. Expiration differs from store deletion

Separate at least three milestones:

- **Invalidation:** credential may no longer authenticate or authorize.
- **Operational purge:** records no longer needed for online processing are removed.
- **Retention end:** backups, exports, and retained records expire per storage policy.

Never wait for periodic cleanup jobs to run before rejecting expired tokens. Conversely, deleting a record on one client does not prove the token was revoked at the issuing system. Specifications must state which component governs validity and which token types fall under it.

For instance, an authorization server revoking a refresh token may stop new access token issuance, yet one must not assume every resource server stopped accepting existing access tokens. Identify the system's checking mechanism and revocation scope. RFC 7009 also notes possible propagation delays for invalidation data across servers. See [RFC 7009, Section 2.1 — Revocation Request](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

### 8.2. Caches and replicas must obey revocation limits

A record revoked in the primary store can still be accepted if processing nodes continue trusting stale caches. Therefore, "revoke immediately" is insufficient for design and testing.

Specify:

- Measurement start point: when revocation command is accepted, transaction commits, or user clicks logout?
- Latency limits per authentication path, including caches, replicas, and regions.
- How caches are invalidated or stale state durations bounded.
- Behavior when sufficiently fresh revocation state cannot be confirmed.
- Checks preventing cold caches or newly booted nodes from loading stale data.

Short TTLs, invalidation events, or state-version checks may be used depending on architecture. Cache TTL is only one parameter; actual limits also depend on replica lag, data load timing, and error behavior. Measure end-to-end along the actual request path the application uses.

### 8.3. Recovery must not resurrect terminated credentials

Consider a scenario constructed from this lesson's threat model:

```text
09:00  backup contains session S in active state
09:10  S is revoked due to suspected compromise
09:20  session store outage occurs
09:30  system restores from the 09:00 backup
```

If trusting only the state field inside the backup, session S can reappear as active. Thus recovery requirements must include correctness of security state alongside data readability.

Depending on architecture, the system can retain revocation records in a sufficiently fresh independent source, reconcile post-backup events, or invalidate entire unverifiable credential groups. If safe state cannot be proven, credential-dependent flows must require re-issuance or re-authentication before serving.

These are design choices for the illustrative scenario, not a claim that every product supports the same mechanism. The chosen workflow needs an accountable owner and a repeatable recovery drill.

Backups holding ciphertext still need protection since they can be decrypted while keys remain available. Deleting live records also does not automatically erase immutable snapshots. Document retention, restore privileges, and deletion assurance limits. OWASP specifically addresses backup encryption, narrowing access, and testing restores in [Secrets Management — Backup and Restore](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#29-downtime-break-glass-backup-and-restore).

### 8.4. Token updates on refresh must be consistent

With refresh token rotation, the client may receive a new value and must replace its stored value. RFC 9700 describes how the authorization server invalidates the previous refresh token, links tokens together, and uses that info to detect reuse. See [RFC 9700, Section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2).

From that behavior, client storage specs must answer: how concurrent refresh requests are coordinated; whether new records can be overwritten by stale results; and what the app does if it receives a new token yet crashes before durably saving it.

A single per-credential refresh coordinator and version-checked record updates may be used. However, a client-side database transaction does not create an atomic transaction with an external authorization server. When refresh results are indeterminate, follow the provider's contract; never assume old tokens are always reusable or retry indefinitely.

## 9. Translating architectural decisions into verifiable requirements

A statement like "tokens are stored securely" specifies no acceptance conditions. A useful template is:

> When **condition** occurs, **responsible component** must execute **specific behavior**, within **defined scope and bounds**, proven by **test evidence**.

### 9.1. Illustrative context and assumptions

Suppose a multi-tenant management portal uses a backend to call partner APIs. Browsers hold opaque session credentials; the backend stores session verifiers. Partner refresh tokens must be retrievable so they are stored encrypted, while access tokens are cached only in memory as needed.

In this example, the project team chooses:

- Sessions have an 8-hour absolute limit and expire after 15 minutes of inactivity.
- Session revocation state takes effect across all processing nodes within at most 30 seconds of revocation transaction commit.
- Secret records no longer needed are purged from the online store within at most 24 hours of disconnection.
- Backups are retained for 7 days; recovery must reconcile revocation state before reopening credential-dependent flows.

**These figures are example assumptions, not defaults mandated by OWASP or RFCs.** Real projects must choose limits based on risk, data sensitivity, business needs, and architectural capability. External access and refresh token lifetimes also depend on providers.

### 9.2. Risk, requirement, and evidence matrix

Risk IDs in this table apply only to the illustrative scenario:

| ID | Risk addressed | Specific requirement | Acceptance evidence |
|---|---|---|---|
| TS-01 | R1: session store dump contains reusable bearer tokens | Session store holds only verifiers and needed metadata; never raw session secrets | Inspect schema and test data dump; sending lookup ID or verifier alone as credential fails |
| TS-02 | R2: database readers obtain partner refresh tokens | Persisted refresh tokens must use authenticated encryption; data read rights do not grant key access | Read-only DB account cannot obtain plaintext; properly authorized workload can use tokens for valid tasks |
| TS-03 | R3: using another tenant's credentials | Token-using APIs must authenticate workloads and verify tenant, subject, connection, and destination purpose | Swapping connection ID to another tenant rejects before partner call; denial audit emitted |
| TS-04 | R4: expired sessions remain valid | All session validation paths enforce 8-hour absolute and 15-minute idle limits server-side | Boundary time tests; continuous activity never extends absolute limit; unpurged records still rejected |
| TS-05 | R5: caches continue accepting revoked sessions | No node accepts a session past 30 seconds from revocation commit; if fresh state cannot be verified past allowance, deny auth | Capture credential copy before logout, replay across nodes, and simulate status-update disconnect |
| TS-06 | R6: tokens leak into telemetry | Never log raw credentials in logs, traces, errors, audit events, or support bundles across specified flows | Use identifiable test tokens; inspect both success and error paths at telemetry sinks |
| TS-07 | R7: backups or old records prolong risk | Purge secrets from online store within 24 hours; backups have 7-day retention and separate restore rights | Observe purge job on test data; verify backup policies and read/restore permissions |
| TS-08 | R8: restore resurrects revoked sessions | Reconcile revocation state before opening credential flows; if unverifiable, invalidate affected group | Drill Section 8.3 scenario; session S remains rejected after restore |
| TS-09 | R9: key-service outage bypasses controls | When valid decryption fails, backend skips partner call and never writes fallback plaintext | Simulate timeouts and lost decrypt rights; zero credential requests or plaintext records emitted |
| TS-10 | R10: script reads partner tokens from browser | Browsers receive no partner tokens in this architecture; session cookies carry specified attributes | Inspect responses, cookies, and browser storage; separate CSRF tests for state-changing actions |

Dump or string-search evidence covers only copies observed during tests. Pair it with config, data-flow, and access-control reviews to avoid over-broad conclusions from a single negative search.

TS-05 applies to portal-controlled sessions. Do not use that result to claim partner access tokens are also revoked within 30 seconds. If business needs that limit at the partner, matching requirements and partner-supported mechanisms are required.

### 9.3. Sample acceptance criteria for session revocation

```gherkin
Given session S is unexpired and loaded into node caches
And a copy of S's credential is held in the test environment
When the S revocation transaction commits at time t0
Then all requests starting at t0 + 30 seconds using credential S are rejected
And nodes disconnected from state updates must not accept stale state past allowance
And logs contain only allowed event codes and reconciliation identifiers
And logs contain no raw credentials
```

This criterion must run across all authentication paths in the architecture, not merely one convenient endpoint. Specify how time is synced or controlled in the test environment and where outcomes are observed. Handling requests already accepted prior to the revocation deadline is a separate requirement if business needs running tasks aborted.

## 10. Logging, operations, and response upon token leaks

### 10.1. Log needed events without creating a second credential store

A token-usage event may log workload, action, timestamp, outcome, correlation ID, and non-authenticating record IDs. Retain only metadata serving audit purposes; subject or tenant metadata still requires appropriate access controls and retention.

Easy-to-miss spots include `Authorization` headers at reverse proxies, token endpoint request bodies, refresh responses under debug flags, automatic traces, and API-client library error messages. Redaction must run prior to shipping data to log systems or external processors.

Never treat a prefix or partial credential as safe by default. When reconciliation traces are needed, prefer internal IDs with zero authentication value. Never create an endpoint accepting that ID as an alternative login method.

### 10.2. Incidents must address both credentials and storage sites

If a token is found in logs, merely deleting the log line does not remediate copies others may already have grabbed. Workflows for this scenario must:

1. Identify token type, subject, permission scope, lifetime, and systems that received the data.
2. Revoke or replace credentials via issuer-supported mechanisms; handle related sessions or grants per specified policy.
3. Stop the token-logging branch from emitting further entries and restrict access to affected data.
4. Check for replay of old copies across revocation scope while monitoring anomalous usage.
5. Handle remaining copies per response and retention procedures; preserve forensic evidence under appropriate access controls.

If only a token leaked while encryption keys stayed safe, rotating encryption keys does not revoke that token. If keys or decryption-capable workloads were compromised, assess all other secrets reachable by those privileges. Response scope must follow incident evidence.

## 11. Spec statements that need clearer phrasing

| Ambiguous phrasing | What to add |
|---|---|
| "Tokens must be encrypted" | Which tokens need retrieval, at which boundary encryption occurs, who may decrypt, and which metadata must bind |
| "Do not store tokens on the client" | Whether architecture still needs session credentials, exact storage locations, lifecycles, and request protections |
| "Delete tokens on logout" | Which copies are deleted, where validity ends, propagation limits, and how stolen copies are tested |
| "Do not log secrets" | Which collection points are in scope, pre-emission stripping, and evidence across error paths |
| "Secure backups" | Backup permissions, restore permissions, key protection, retention, and preventing revoked credential resurrection |
| "Use a secret manager" | Which workloads fetch or use secrets, where tenant checks run, failure behavior, and auditing emergency access |

A complete token storage specification for a chosen scope must link **risk → storage form → authorized user → lifecycle → failure behavior → test evidence**. Only when these links are clear can implementers prove storage decisions satisfy the system's security objectives.
