# Context Binding: Binding Authentication Context to Requests

> **Chapter:** Authentication context  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson explains how to bind authentication evidence to the exact principal, session, client, resource, and action to prevent replay, response mix-up, token theft, and reusing a single step-up for a different transaction.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain authentication context and context binding; distinguish cryptographic binding from ordinary risk signals.
2. Identify the dimensions requiring binding: issuer/subject, client, session, request, resource, action, channel, and transaction.
3. Describe the roles of `state`, `nonce`, PKCE, WebAuthn challenges, SAML `InResponseTo`, and assertion replay caches.
4. Understand sender-constrained tokens via DPoP or mutual TLS and the limitations of each mechanism.
5. Design step-up challenges usable only for the exact requested account, session, and action.
6. Bind transaction confirmations to meaningful data, versions, and explicit expirations.
7. Identify mix-up, confused deputy, replay, race condition, and session fixation flaws.
8. Implement context binding patterns in Java/Spring and build a testing matrix.

## 2. What Is Authentication Context?

**Authentication context** is the set of information describing an authentication event and session state that a system uses to make decisions. It may include:

- **Principal:** verified identity, typically determined by issuer and subject.
- **Authentication event:** timestamp, method, and authentication outcome.
- **Assurance:** assurance level or authentication context per the agreed profile.
- **Session:** active session, creation time, most recent authentication time, and revocation status.
- **Client:** application or workload requesting access.
- **Resource/audience:** API or resource for which the credential was issued.
- **Action:** operation the user or service intends to perform.
- **Device/channel:** device, authenticator, or token-protection mechanism when backed by trustworthy evidence.
- **Risk context:** signals such as IP, estimated location, behavior, and anomalous history.

Authentication context helps the system answer: who authenticated, by which method, when, in which session, and whether that event qualifies for the current action.

## 3. What Is Context Binding?

**Context binding** links an authentication proof, challenge, token, or decision to the exact context for which it was created. A proof is valid only while those bound attributes still match.

For example, An just re-authenticated with a passkey to change her recovery email. That proof must be tied to:

- An's account.
- An's current session.
- The client and application requesting the operation.
- The `CHANGE_RECOVERY` action.
- The specific resource/account setting.
- A single-use challenge with a short expiration.

If an attacker captures An's response and submits it to another account, another session, or uses it to approve a wire transfer, the server must reject it.

Binding reduces the risk of valid evidence being misused in the wrong place, at the wrong time, or for the wrong purpose. It does not grant permissions on its own: once binding is verified, the system must still check authorization.

## 4. Context Dimensions Requiring Binding

| Dimension | Example | Objective |
|---|---|---|
| **Identity binding** | `issuer + subject` | Proof belongs to the exact identity |
| **Client binding** | `client_id`, `azp`, or workload identity | Proof/token belongs to the exact application |
| **Session binding** | session ID/version, authentication event | Prevent using proofs from another session |
| **Request binding** | `state`, `nonce`, PKCE verifier | Response belongs to the initiating request |
| **Resource binding** | `audience`, resource indicator, tenant | Token/proof usable only at the intended API/resource |
| **Action binding** | change email, add authenticator, approve | Step-up applies only to the intended action type |
| **Transaction binding** | amount, currency, beneficiary, object version | Confirmation binds to exact transaction details |
| **Channel/sender binding** | DPoP key, client certificate | Reduce ability for another party to reuse the token |
| **Authenticator binding** | WebAuthn credential/public key | Proof originates from a linked authenticator |
| **Time binding** | challenge expiry, `auth_time`, token `exp` | Proof is valid only within the permitted time window |

Not every protocol provides all dimensions. Applications must identify which attributes are cryptographically protected by the protocol, which are stored and verified server-side, and which are merely auxiliary signals.

## 5. How Does Binding Differ from Risk Signals?

This distinction is critical:

- **Cryptographic/protocol binding:** challenge, nonce, signature, audience, session reference, or public-key proof verified per protocol.
- **Server-side binding:** the server stores the relationship among challenge, principal, session, action, and transaction and re-verifies it upon completion.
- **Risk signal:** IP, ASN, User-Agent, estimated location, fingerprint, or behavior helps detect anomalies yet does not prove identity control.

| Data | Can Serve as Strong Binding? | Notes |
|---|---|---|
| WebAuthn challenge signed in authenticator assertion | Yes, per WebAuthn ceremony | Must verify challenge, origin, RP ID, and credential |
| OAuth `state` stored and matched to browser session | Yes, for request correlation/CSRF defense | `state` alone does not prove user identity |
| OIDC `nonce` matched in ID token | Yes, binds token to authentication request | Still must verify signature, issuer, audience, and expiry |
| DPoP proof with client key | Yes, sender-constrains access token per profile | Does not automatically bind request body contents |
| IP address | No | Can change, be shared, or traverse proxies/VPNs |
| User-Agent | No | Easily forged and not a secret |
| Device fingerprint | Should not be treated as cryptographic binding | Can change, collide, or be spoofed |
| Geolocation | No | Only an estimate/risk context |

Do not turn a convenient signal into authentication proof. IP or device context can raise or lower risk, but never replace challenge signatures or token validation.

## 6. Binding in OAuth and OpenID Connect

OAuth/OIDC parameters serve distinct roles:

- **`state`:** binds the authorization response to the client-initiated request; the RP must store and match a random value against the browser transaction/session.
- **`nonce`:** binds the ID token to the OIDC authentication request; the RP matches the sent `nonce` against the claim in the ID token.
- **PKCE:** binds the authorization code to the client instance holding `code_verifier`; the authorization server verifies `code_challenge` during code exchange.
- **`redirect_uri`:** restricts where authorization responses are delivered; must match the registered redirect URI exactly.
- **`iss`, `aud`, `azp`:** bind tokens to the issuer and receiving client.
- **`resource`/`audience`:** restrict access tokens to intended resource servers.

These mechanisms complement one another. `state` does not replace PKCE; PKCE does not replace issuer/audience validation; `nonce` does not replace ID token signature verification.

~~~mermaid
sequenceDiagram
    autonumber
    actor User
    participant Browser
    participant RP as OIDC client
    participant IdP as Authorization server

    RP->>RP: Generate state, nonce and PKCE verifier
    RP->>RP: Store transaction bound to browser session
    RP-->>Browser: Redirect with state, nonce and code_challenge
    Browser->>IdP: Authorization request
    IdP-->>Browser: Redirect with authorization code and state
    Browser->>RP: Callback
    RP->>RP: Verify state against pending browser transaction
    RP->>IdP: Exchange code with code_verifier
    IdP-->>RP: ID token
    RP->>RP: Verify signature, iss, aud, exp and nonce
    RP-->>User: Create authenticated RP session
~~~

An RP should never store `state` solely in a JavaScript variable or trust callback-provided `state` without a server-side reference value. `state` must bind to the exact browser transaction and be consumed once.

## 7. Binding in SAML

In SAML Web Browser SSO, the SP must correlate the response with the `AuthnRequest` and the correct endpoint:

- **`InResponseTo`:** response/assertion must correspond to a pending request in an SP-initiated flow.
- **`Issuer`:** must match the configured IdP.
- **`AudienceRestriction`:** must contain the SP's entity ID.
- **`Recipient`/`Destination`:** must match the expected ACS URL.
- **`Conditions`:** `NotBefore`/`NotOnOrAfter` must still be valid.
- **`SubjectConfirmationData`:** must satisfy recipient, timestamps, and `InResponseTo` per profile.
- **Assertion ID/Response ID:** requires a replay cache so the same response/assertion is never accepted twice.

A valid signature is insufficient if the assertion was issued for another SP or the response has already been used. The SP must validate structure, signatures, and transaction bindings together.

## 8. Binding in WebAuthn/Passkeys

WebAuthn uses an RP-generated challenge signed by the authenticator inside the assertion. The challenge binds the proof to a specific request.

When verifying an assertion, the server checks:

1. Challenge matches the pending value for the exact account/session.
2. Challenge is neither expired nor already consumed.
3. Client data type is `webauthn.get`.
4. Origin matches an RP-permitted origin.
5. RP ID hash matches the RP ID.
6. Credential ID belongs to the account and is active.
7. Signature validates against the stored public key.
8. User presence/user verification flags satisfy policy.
9. Sign counter or backup state is handled per authenticator characteristics and policy rather than enforcing one rigid rule across all synced passkeys.

A fresh challenge must be generated for every ceremony. Never reuse a static challenge across multiple authentications and never accept responses from another account/session.

## 9. Session Binding and Authentication Events

An authentication proof may be valid yet no longer fit the current session. For instance, a user stepped up in one tab, then logged out, switched accounts, or moved to another session.

The server can store authentication context inside the session:

- Principal key: `issuer + subject` or mapped account ID.
- Session ID or session version.
- Authentication event ID.
- `authenticated_at`/`auth_time`.
- Verified methods and assurance.
- Client/application and audience.
- Step-up purpose/action.
- Validity window of the step-up grant.

Rotate the session ID and invalidate the old ID on login or privilege changes. On logout or suspected compromise, revoke the session server-side rather than relying solely on cookie presence in the browser.

### Do Not Use Raw Session IDs as Audit Data

If correlation is needed, use an internal identifier or controlled hash; never log cookies or session secrets. Session IDs are bearer credentials, and logs typically have broader access scopes than session stores.

## 10. Step-Up Binding: Re-Authenticating for the Exact Action

A step-up grant must not be a bare `mfa=true` boolean. It must state explicitly:

- Who completed the step-up?
- In which session?
- Using which method/assurance?
- Completed at what timestamp?
- For which action/resource?
- Is it bound to a specific transaction?
- What is its expiration and consumed status?

For example, An re-authenticates to add a passkey. That step-up grant must not be usable to change an email address, add a bank account, or approve a transaction.

~~~text
Step-up grant:
  principal = issuer + subject
  session = current server session
  action = AUTHENTICATOR_ENROLL
  resource = account security settings
  assurance = phishing-resistant
  authenticated_at = recent timestamp
  expires_at = short deadline
  consumed = false
~~~

The server must verify the grant at the target endpoint and consume it atomically upon completion. If requests retry, apply intentional idempotency; never allow one grant to complete multiple distinct operations.

## 11. Transaction Binding

For actions with major financial or data impact, binding user and session may be insufficient. Bind the challenge to the transaction contents.

Wire transfer example:

~~~text
transaction_context:
  account_id = A-104
  action = TRANSFER
  amount = 25000000
  currency = VND
  beneficiary_id = B-205
  transaction_version = 7
  nonce = random-one-time-value
  expires_at = short-deadline
~~~

The server computes a digest from a canonical representation of critical fields. When the user confirms, the server:

1. Reads the transaction from authoritative server-side storage.
2. Recomputes the canonical representation and digest.
3. Compares the digest against the challenged context.
4. Verifies the proof and principal/session binding.
5. Confirms the transaction has not changed, expired, or completed.
6. Atomically consumes the challenge/grant and executes the transaction.

If amount, beneficiary, currency, or transaction version changes, the old challenge must become invalid and require fresh confirmation.

### Challenge Binding Does Not Guarantee Trusted Display

A WebAuthn challenge can bind a signature to a server-generated digest, yet typical authenticators do not display transaction details on a trusted screen. If the browser suffers XSS, displayed content could be altered even while the challenge gets signed.

Therefore, distinguish:

- **Server-side transaction binding:** proof is valid only for a specific transaction digest.
- **User intent/trusted confirmation:** the user genuinely sees and confirms the exact beneficiary/amount on a trusted interface.
- **Transaction signing:** specialized mechanisms signing transaction contents when higher assurance is required.

Never claim WebAuthn automatically signs or displays all transaction details merely because the challenge contains a transaction hash.

## 12. Sender-Constrained Tokens: DPoP

Bearer access tokens can be used by anyone who acquires the token. **DPoP (Demonstrating Proof of Possession)** adds proof-of-possession to bind token usage to a client's public/private key pair.

Conceptually:

1. The client generates a key pair and retains the private key.
2. The client attaches a DPoP proof JWT to token requests or resource requests.
3. The proof contains fields such as HTTP method (`htm`), target URI (`htu`), issuance time (`iat`), unique identifier (`jti`), access token hash (`ath`) when calling resource servers, and optionally a server nonce.
4. The resource server verifies the proof and ensures the public key thumbprint matches the confirmation claim (`cnf`/`jkt`) in the access token.
5. The server prevents proof replay via `jti`/nonce and a time window.

DPoP makes a copied token harder to use from another client lacking the private key. However, if the endpoint itself is compromised and an attacker can invoke the signing key, DPoP does not protect against that compromised endpoint.

DPoP proofs bind HTTP method and URI per profile; **they do not sign the request body by default**. Protecting transaction payloads requires separate transaction binding.

## 13. Sender-Constrained Tokens: Mutual TLS

OAuth mutual TLS can bind access tokens to a client certificate. Tokens can carry a confirmation claim with the certificate thumbprint, such as `cnf.x5t#S256` per profile.

The resource server verifies:

- The TLS client certificate is verified against the trust store/policy.
- The certificate thumbprint in the token matches the current connection's certificate.
- Token issuer, audience, expiration, and scope remain valid.
- The certificate has not been revoked or expired under PKI policy.

mTLS works well for workload/service-to-service communication or managed device environments. It can be complex in browsers/mobile apps and behind reverse proxies; clearly specify which proxy terminates and verifies the certificate and how verified metadata reaches the backend without allowing clients to spoof headers.

DPoP and mTLS reduce bearer-token replay risks from parties lacking the private key/certificate. They do not replace authorization, token lifetimes, revocation, or endpoint security.

## 14. Channel Binding and the Limits of TLS

TLS protects confidentiality and integrity in transit between TLS termination points. However, TLS does not inherently bind an access token to a browser session or business transaction.

Distinguish:

- **Transport protection:** HTTPS protects requests/responses over the connection.
- **Channel binding:** links cryptographic proof to a specific channel via a defined mechanism/protocol.
- **Sender-constrained token:** token is usable only when the client proves possession of the corresponding key/certificate.
- **Application context binding:** the server ties proofs to account/session/action/resource/transaction.

If TLS terminates at a load balancer, the backend must never trust client-certificate headers sent directly by Internet clients. Trust only metadata verified by a trusted proxy, strip external spoofed headers, and protect the proxy-to-backend channel.

Never invent a custom scheme based on TLS session IDs or IPs and call it channel binding. Use standard mechanisms and maintained libraries.

## 15. Replay, Mix-Up, and Confused Deputy

### Replay

An attacker captures a valid response/challenge/proof and resends it.

Controls:

- Random, short-lived, single-use challenges/nonces.
- Server-side tracking of consumed state.
- Checking DPoP `jti`/nonce and replay caches.
- Using assertion ID/response ID caches in SAML.
- Short token lifetimes and sender-constraining where appropriate.

### Mix-Up

A response from one issuer/client/request is routed into another flow. For example, an RP supports multiple IdPs without binding the issuer and transaction state.

Controls:

- Store the expected issuer/authorization server in the transaction.
- Verify `iss`, `aud`, `azp`, and redirect URI.
- Bind `state`/`nonce` to the browser session and client.
- Never select an IdP based on unverified claims inside the response.

### Confused Deputy

A broadly privileged service is tricked by a client into acting on its behalf in another resource or tenant.

Controls:

- Explicit subject and actor binding.
- Audience/resource and scope checks.
- Never use broad service credentials to bypass user authorization.
- Audit both the acting service and the represented subject.
- Bind transactions/actions to authorized requests.

## 16. Race Conditions and Atomic Consumption

A challenge can be submitted simultaneously by two concurrent requests. If the system reads status first and updates later, both requests might observe `pending` and both succeed.

Design requirements:

- Give challenges explicit states: `pending`, `consumed`, `expired`, or `revoked`.
- Transition `pending` -> `consumed` via an atomic/conditional update.
- Use DB transactions or compare-and-set/row locks to prevent two consumers.
- Enforce unique constraints on appropriate transaction/action idempotency keys.
- Verify session and account state inside the same consistent transaction boundary.
- Never revert a consumed challenge back to pending on ambiguous retries or timeouts.

A single valid proof should produce at most one accepted outcome for its exact intended purpose.

## 17. Java: Context-Bound Challenge Pattern

The example below illustrates storing a hashed challenge bound to account, session, action, resource, and transaction digest. Actual WebAuthn signature verification must be performed by a standard library.

~~~java
record BoundContext(
    UUID accountId,
    String issuer,
    String subject,
    String sessionId,
    String clientId,
    String audience,
    String action,
    String resourceId,
    String transactionDigest
) {}

record PendingChallenge(
    UUID id,
    byte[] challenge,
    byte[] contextHash,
    Instant expiresAt,
    String status
) {}

record StepUpGrant(
    UUID id,
    byte[] contextHash,
    Instant expiresAt,
    boolean consumed
) {}
~~~

The server constructs the context from verified principal/session data and backend-read transaction records. Never pull `accountId`, `subject`, `amount`, or `beneficiary` solely from the request body and treat them as authoritative.

### Creating a Challenge

~~~java
@Service
class BoundChallengeService {
    private final SecureRandom random = new SecureRandom();
    private final ChallengeRepository challenges;
    private final ContextHasher contextHasher;

    BoundChallengeService(
            ChallengeRepository challenges,
            ContextHasher contextHasher) {
        this.challenges = challenges;
        this.contextHasher = contextHasher;
    }

    byte[] begin(BoundContext context) {
        byte[] challenge = new byte[32];
        random.nextBytes(challenge);

        byte[] contextHash = contextHasher.hashCanonical(context);

        challenges.savePending(
            challenge,
            contextHash,
            Instant.now().plusSeconds(180)
        );
        return challenge;
    }

}
~~~

Raw challenges are returned to the browser solely for WebAuthn options; the server may store the challenge in a TTL-bounded pending record for verifier comparison. Challenges are single-use nonces rather than login credentials, yet still should not be logged or reused. Never log session secrets or tokens. `ContextHasher` must canonicalize fields in deterministic order and encoding, avoiding arbitrary JSON serialization with unstable field ordering or formatting.

### Completing a Challenge

~~~java
@Transactional
StepUpGrant complete(
        UUID challengeId,
        BoundContext currentContext,
        WebAuthnAssertion assertion) {

    PendingChallenge pending = challenges.lockPending(challengeId)
        .orElseThrow(InvalidChallengeException::new);

    if (!"PENDING".equals(pending.status())
            || pending.expiresAt().isBefore(Instant.now())) {
        throw new InvalidChallengeException();
    }

    byte[] currentContextHash =
        contextHasher.hashCanonical(currentContext);

    if (!MessageDigest.isEqual(
            pending.contextHash(), currentContextHash)) {
        throw new InvalidChallengeException();
    }

    webAuthnVerifier.verify(
        assertion,
        currentContext.accountId(),
        pending.challenge()
    );

    challenges.consumeAtomically(challengeId);
    return grants.create(
        currentContextHash,
        Instant.now().plusSeconds(120)
    );
}
~~~

This is architectural pseudocode: the verifier must accept and validate the challenge strictly per the WebAuthn protocol, including origin, RP ID, credential, signature, and flags. Production code must validate the exact challenge bytes sent, ensure `consumeAtomically` executes a conditional update succeeding at most once, and define clear rollback/transaction semantics.

### Using a Step-Up Grant

The action endpoint must reconstruct the context from server-side state, match the context hash, check expiry, and consume the grant once. If the transaction changes after step-up, the new hash mismatches and a fresh challenge must be required.

## 18. Java/Spring: Checking Authentication Context

In Spring applications, verified principals should come from `SecurityContext`, and session context from the server/session repository. Never construct authentication context by trusting request body fields.

~~~java
record AuthenticationContext(
    String issuer,
    String subject,
    String sessionId,
    Instant authenticatedAt,
    Set<String> methods,
    String assurance
) {}

void requireFreshStepUp(
        AuthenticationContext context,
        Duration maximumAge) {

    Instant cutoff = Instant.now().minus(maximumAge);
    if (context.authenticatedAt() == null
            || context.authenticatedAt().isBefore(cutoff)) {
        throw new InsufficientAuthenticationException(
            "Recent authentication is required"
        );
    }
}
~~~

This is a skeletal example. Assurance/methods must be populated only after verifying tokens/assertions and issuer semantics. Never treat arbitrary `acr`/`amr` claims as a standard level without an explicit contract. When using OIDC, distinguish `auth_time` from `iat`; when recent authentication is required, pass `max_age` and validate `auth_time` per policy.

## 19. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Using one `mfa=true` boolean for all actions | Step-up can be misused for unintended actions | Bind grants to principal/session/action/resource and expiry |
| Failing to bind challenge to session | Proof can be transferred to another session | Store server-side session reference/version |
| Reusing static challenges | Easy replay attacks | Random, single-use, short-lived nonces |
| Checking `state` without storing reference | Response injection/mix-up | Server-side `state` bound to browser transaction |
| Treating PKCE as a substitute for `nonce`/`state` | Missing other OIDC bindings | Use each parameter in its intended role |
| Checking only token signature | Token could belong to another client/resource | Check issuer, audience, client, and profile |
| Using IP as device binding | Legitimate users locked out; attackers use proxies | Treat IP solely as a risk signal |
| Assuming DPoP signs the entire request body | Misunderstood proof scope | Add dedicated transaction binding when protecting payloads |
| Treating TLS as session binding | Copied tokens still work over other connections | Use sender-constrained tokens or server-side binding |
| Transaction challenge omits version/digest | Transaction can mutate after confirmation | Bind canonical digest and transaction version |
| Non-atomic challenge consumption | Two concurrent requests both succeed | Locks/conditional updates/unique constraints |
| Skipping authorization after binding | Valid proof turns into overly broad permissions | Enforce authorization per principal/resource/action |
| Treating User-Agent/fingerprint as identity | Easily forged and causes false positives | Use cryptographic proof and server-side policy |

## 20. Context Binding Test Matrix

| Test | Expected Result |
|---|---|
| Proof for account A sent to account B | Rejected |
| Proof from old session sent in new session | Rejected |
| Step-up grant for `ADD_AUTHENTICATOR` used for `TRANSFER` | Rejected |
| Expired challenge | Rejected |
| Already consumed challenge resubmitted | Rejected |
| Two concurrent requests consume the same challenge | Only one request succeeds |
| OIDC `state` mismatches browser transaction | RP rejects |
| OIDC `nonce` mismatches ID token | RP rejects |
| Wrong PKCE verifier | Authorization server rejects code exchange |
| ID token has wrong issuer/audience | RP rejects |
| SAML `InResponseTo` mismatches | SP rejects |
| SAML assertion ID already in replay cache | SP rejects |
| Wrong WebAuthn origin or RP ID | RP rejects |
| DPoP proof has wrong method or URI | Resource server rejects |
| DPoP `jti` replayed or wrong nonce | Resource server rejects per policy |
| Access token `cnf` mismatches DPoP key | Resource server rejects |
| mTLS certificate thumbprint mismatches token | Resource server rejects |
| IP changes while cryptographic proof and policy remain valid | Do not auto-invalidate proof solely on IP change |
| Transaction amount/beneficiary changes post-challenge | Old challenge is no longer valid |
| Transaction version changes between step-up and commit | Rejected or requires fresh confirmation |
| Context hash computed from client-declared data | Test must prove server uses authoritative data |
| Valid challenge response yet user lacks resource permission | Authorization still denies |
| Session revoked after challenge creation | Challenge cannot be completed |
| Stolen token without sender key | Sender-constrained validation rejects |

Test happy paths, replays, retries, timeouts, race conditions, account switching, and transaction mutations. Use synthetic keys, tokens, sessions, and transaction fixtures in test environments.

## 21. Analysis Scenarios

### Scenario A: Step-Up Reused for a Different Transaction

An re-authenticates to change her recovery email. Another endpoint only checks a recent MFA flag and permits An to execute a high-value transfer without separate confirmation.

**Analysis:** Step-up is not bound to the action/resource. Issue separate grants per purpose; wire transfers require a challenge bound to beneficiary, amount, currency, and transaction version.

### Scenario B: Misrouted Authorization Response

An RP supports multiple IdPs, yet its callback only checks that `code` exists without binding `state` to the issuer and browser session.

**Analysis:** Vulnerable to mix-up/login CSRF. Store server-side transaction state including expected issuer, `state`, `nonce`, PKCE verifier, and browser session; verify everything before creating a local session.

### Scenario C: Copied Bearer Token

An attacker extracts an access token from logs and uses it from another machine before expiry.

**Analysis:** Bearer tokens do not constrain the sender. Redact logs, revoke the token if possible, shorten lifetimes, and consider DPoP/mTLS for suitable clients.

### Scenario D: Challenge Consumed Twice

Two requests complete the same enrollment challenge nearly simultaneously. Both read `pending` before either updates it.

**Analysis:** Checking and consuming must be atomic. Use locks/conditional updates permitting only one `pending` -> `consumed` transition.

### Scenario E: Beneficiary Changed After Confirmation

A user confirms a transfer to B-205. Before commit, another request changes the beneficiary to B-999 while reusing the old step-up grant.

**Analysis:** Grants must bind transaction digest/version. Prior to commit, the server reloads authoritative data and verifies the digest; on mismatch, require fresh confirmation.

## 22. Design and Operations Workflow

Before deploying authentication context binding, verify:

1. How is the principal identified—via `issuer + subject` or which account mapping?
2. Which client, session, resource, action, and tenant must be in the context?
3. Which `state`, `nonce`, PKCE, challenge, or sender proofs does the protocol provide?
4. Which values are stored server-side and consumed once?
5. What entropy, TTL, replay protection, and concurrency controls govern challenges?
6. Do step-up grants include purpose, assurance, `auth_time`, and expiration?
7. Do transactions have canonical representations, digests, and versions?
8. Are DPoP or mTLS sender-constrained tokens needed for clients/APIs?
9. How are token audience, issuer, scope, token type, and confirmation claims validated?
10. Are IP/device/behavior signals strictly scoped to their role as risk context?
11. How are related challenges/grants handled when a session, account, authenticator, or permission is revoked?
12. Are CSRF, mix-up, confused deputy, replay, and race conditions mitigated?
13. Do audits include correlation IDs and reason codes without logging tokens, cookies, private keys, or challenge secrets?
14. Have account switching, session switching, transaction mutation, and token theft been exercised?

## 23. Key Takeaways

- **Context binding ties proofs to the exact context.** Principal, client, session, resource, action, and timing must be verified per requirements.
- **`state`, `nonce`, and PKCE play distinct roles.** Combine them properly per protocol; never treat one parameter as replacing all other controls.
- **Challenges must be random, short-lived, single-use, and stored server-side.** Bind challenges to account/session/action/resource.
- **Step-up is not a shared boolean.** Grants apply only to a specific purpose and must be consumed under strict control.
- **Transaction binding requires digests/versions from server-side data.** If beneficiary, amount, or contents change, require fresh confirmation.
- **DPoP and mTLS bind tokens to the sender's key/certificate.** They reduce token replay yet do not protect compromised endpoints.
- **IP, User-Agent, and fingerprints are risk signals, not cryptographic evidence.**
- **Binding does not replace authorization.** After a proof validates, still enforce permissions on resources and tenants.
- **Replay and race conditions require atomic handling.** A challenge must never complete twice.

Authentication context has value only when the system knows whom it belongs to, which session created it, which resource and action it is intended for, and how long it remains valid. Proper protocol binding paired with server-side state, sender-constrained tokens where appropriate, and independent authorization significantly reduces replay, mix-up, and misuse of valid authentication evidence.
