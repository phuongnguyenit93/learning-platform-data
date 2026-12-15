# Ensuring the Right Subject

A system can verify a correct password, receive a valid OTP code, or successfully validate a digital signature, yet still log into the **wrong account** if the mapping from evidence to identity is flawed. The core goal of authentication is: **only recognize a request as belonging to a specific subject when there is sufficiently trustworthy, context-appropriate, and currently valid evidence tying that request to that subject**.

Within the scope of security and identity authentication fundamentals, “the right subject” is not just the credential check at login. Correctness must be preserved from the moment the user claims an identity, proves control of authentication factors, and the system creates a session/token, all the way through to when downstream services consume that identity. Adding MFA factors, using passkeys, linking identity providers, or recovering accounts must all uphold this same principle.

## 1. How Far Does “Subject” and “Right” Go?

A **subject/principal** is the entity to which the system assigns an identity and permission to perform actions: a user, service account, workload, or device. For a user-facing application, the system typically authenticates an **account** and its corresponding internal subject. It does not automatically prove that the person in front of the screen is a specific real-world individual.

| Concept | Role | Example |
| --- | --- | --- |
| Claimed identity | The subject the requester asks to be recognized as | “I am logging into An's account” |
| Stable identifier (subject ID) | Key distinguishing an account within a defined scope | `user_42` in tenant `org_a` |
| Credential | Information/key used as the basis for authentication | Password, passkey private key, client certificate |
| Authenticator | Mechanism or device helping prove control of a credential | Passkey manager, security key, OTP app |
| Verifier | Component that validates evidence | Authentication server or identity service |
| Session/token | Mechanism carrying the authentication result to subsequent requests | Session cookie, access token |

A successful authentication must accurately answer four questions:

1. **Who is asking to be recognized?** The system determines which account, which organization/tenant, and which identity provider.
2. **Who does the evidence belong to?** Whether the credential is validly registered or linked to that exact subject.
3. **Does the evidence apply to this authentication attempt?** Whether it is unexpired, unused, and generated for the right server, application, and login context.
4. **Is the result preserved intact?** Whether the session, token, and downstream services are handling the exact same verified subject.

Example: two organizations both have accounts with email `an@example.com`. That email is a display or contact attribute, **not sufficient** to select a unique subject system-wide. The `(tenant_id, user_id)` pair is the internal identifier if the application scopes IDs per tenant. With federated login via OpenID Connect (OIDC), the identity provider's `(iss, sub)` pair is the basis for mapping to an internal account; never automatically merge two accounts solely because their `email` fields match.

### Distinguishing Three Commonly Confused Activities

- **Identity proofing — verifying real-world identity:** checking information, documents, or workflows to tie an account to a real individual/organization. The depth of proofing depends on business requirements.
- **Authentication:** verifying whether the current request carries evidence showing the requester controls an authenticator/credential bound to a subject.
- **Authorization:** after knowing who the subject is, determining whether that subject is allowed to view a record, approve a payment, or call a specific API.

A successful login does not mean the user has all permissions, and possessing a credential does not necessarily prove legal identity. If a credential is stolen, a device is compromised, or an account is shared, the system may receive technically valid evidence while the actual operator is not the intended account owner. Authentication must therefore be combined with credential-compromise defenses, anomaly detection, and account lifecycle management.

## 2. Security Invariants to Maintain

An authentication design aimed at “the right subject” should maintain the following invariants:

| Invariant | Practical meaning | What happens if it breaks? |
| --- | --- | --- |
| **Accurate identity mapping** | Credentials and IdP results point exclusively to the right subject in the right tenant | Logging into the wrong account, cross-organization data mixing |
| **Verified evidence** | The verifier validates passwords/signatures/certificates/MFA per policy, never trusting client-asserted data | Attackers self-assign `userId` or forge MFA-completed state |
| **Freshness and context binding** | Challenges, signatures, assertions, or tokens are only valid at the right time, target, and flow | Replay, phishing, misusing tokens meant for another app |
| **Continuity from authentication to session** | Sessions/tokens are issued to the actually authenticated subject; subsequent requests take the subject from this trusted result | Session fixation, account swapping, or privilege escalation via user parameters |
| **Secure credential change management** | MFA enrollment, IdP linking, passkey updates, and recovery protect the same subject | Attackers take over accounts through weak recovery flows |

Invariants are **end-to-end** properties. A correct password check cannot compensate for the server subsequently binding the session to a different account.

## 3. Trust Boundaries in a Login Flow

Consider an application with passkeys. The browser and client-sent parameters are **untrusted** inputs; the credential store, verifier, and session store are server-side components responsible for making decisions.

```mermaid
sequenceDiagram
    participant C as Client/browser
    participant S as Authentication server
    participant A as Authenticator (passkey)
    participant D as Credential and subject store
    C->>S: Start login + tenant context
    S-->>C: Random challenge, transaction ID
    C->>A: Request challenge authentication
    A-->>C: Signed assertion
    C->>S: Assertion + transaction ID
    S->>D: Look up credential ID
    D-->>S: Public key, subject ID, tenant ID
    S->>S: Verify challenge, signature, origin, RP ID, policy
    alt Valid evidence and matching subject
        S-->>C: Issue session bound to subject ID + tenant ID
    else Invalid or mismatched
        S-->>C: Reject, do not create authenticated session
    end
```

This flow has key decision points:

1. **Start transaction:** the server generates a challenge using a cryptographic random source, sets an expiration, and maintains transaction state. If an account was pre-selected, store the expected subject in server-side state; if using a discoverable passkey, determine the subject from the registered credential after verification.
2. **Receive evidence:** the client merely relays the assertion. A `userId`, name, or email sent by the client does not create login authority.
3. **Look up credential binding:** the system fetches the public key and owning subject from the managed credential record, checking tenant and credential status (active vs. revoked).
4. **Verify with a trusted library:** validate the signature, transaction-bound challenge, origin, RP ID, and user presence / user verification flags per policy. Expired or already-used transactions must be rejected.
5. **Issue result:** only after all checks pass does the server issue a fresh session bound to the verified subject/tenant, recording authentication time and method. APIs consume the subject from the trusted session/token.

For passwords and OTPs, the evidence differs but the principle is identical: match the credential against the exact account; protect OTPs from guessing, replay, or relaying; prevent account A's MFA result from being applied to account B's session. OTPs can be phished on fake sites; WebAuthn passkeys bind to the RP/origin, providing stronger phishing resistance in properly implemented flows.

### Pseudocode: binding an assertion to the right subject

The snippet below only illustrates check ordering, **not complete WebAuthn code**. Production implementations require a maintained WebAuthn library, replay-resistant transaction management, rate limiting, and safe error handling.

```ts
// Server-side pseudocode; verification operations provided by a reputable library.
function finishPasskeyLogin(transactionId, assertion) {
  const tx = pendingLogins.consumeOnce(transactionId);
  if (!tx || tx.expiresAt <= now()) return deny();

  const credential = credentialStore.find(assertion.credentialId);
  if (!credential || credential.revoked) return deny();
  if (credential.tenantId !== tx.tenantId) return deny();
  if (tx.expectedSubjectId && credential.subjectId !== tx.expectedSubjectId) {
    return deny();
  }

  const result = trustedWebAuthnLibrary.verifyAssertion({
    assertion,
    publicKey: credential.publicKey,
    expectedChallenge: tx.challenge,
    expectedOrigin: tx.origin,
    expectedRpId: tx.rpId,
    requireUserPresence: true,
    requireUserVerification: tx.requireUserVerification,
  });
  if (!result.valid) return deny();

  const session = sessionStore.create({
    subjectId: credential.subjectId,
    tenantId: credential.tenantId,
    authenticatedAt: now(),
    method: "passkey",
  });
  return issueSecureSessionCookie(session);
}
```

**Common pitfall:** replacing `credential.subjectId` with `request.body.userId`, trusting `isAuthenticated: true` from the client, or creating a session before verifying the evidence. A small mapping bug can defeat the goal even when signature verification is completely sound.

## 4. Preserving the Right Subject After Authentication

The login request is only the starting point. Afterward, the subject traverses multiple trust boundaries.

**Server-side sessions.** Session IDs must be unpredictable, freshly issued on login or privilege changes, have an expiration, and support revocation. For web apps, cookies carrying session IDs should use `Secure`, `HttpOnly`, and an appropriate `SameSite` policy; state-changing operations still require CSRF protection tailored to the architecture. Never take `subjectId` from URL/query/body to override the subject bound to the session. Logout, account lock, or credential revocation must have policies for handling active sessions.

**Access tokens.** APIs must verify signatures (or opaque token state), allowed algorithms/keys, `iss`, `aud`, expiration, and appropriate constraints. `sub` is meaningful only within the accepted issuer and token type. Never accept an ID token as an API access token; never accept tokens issued for a different service. After verification, map the subject to an explicit internal principal, including tenant for multi-tenant applications.

**IdP/OIDC login.** When accepting identities from an external provider, verify the result belongs to the exact login session initiated (e.g., `state`, `nonce`, PKCE as appropriate for the flow), validate issuer and audience, and then map `(iss, sub)` to the internal account. Email, display name, or avatar can change and are not safe linking keys. **Linking an additional** external identity to an existing account must require sufficiently strong authentication of the target account; never auto-link solely on matching email.

**Backend services.** If an API gateway forwards the subject via an internal header, downstream services may trust that header only from an authenticated gateway over a protected channel; clients must be blocked from setting that header directly. Before returning a resource, the authorization layer must still verify that the resource belongs to the requested subject/tenant and check permissions.

## 5. Scenarios That Cause Systems to Recognize the Wrong Subject

| Scenario | Core flaw | Recommended control |
| --- | --- | --- |
| Two accounts sharing an email across two tenants | Mapping subject solely by email | Scope subject key by issuer/tenant; carry tenant throughout the session |
| User enters OTP on a fake site and attacker relays it | Evidence phished and consumed in attacker's session | Prefer phishing-resistant passkeys/WebAuthn, anti-replay, and risk-based login monitoring |
| Attacker replays an old assertion/token | Missing challenge, expiry, audience, or reuse prevention | Expiring random challenges, one-time transactions; validate `exp`, `aud`, `iss`, and related constraints |
| Log in to account A but response assigns B's `userId` | Trusting client-sent subject or mapping bug | Derive subject strictly from verified credential/IdP and server records |
| Attacker fixes session ID before login | Session fixation | Rotate session ID when transitioning from anonymous to authenticated; strict cookie handling |
| Recovering password via weak security questions | Recovery bypasses regular login protections | Multi-step risk-based recovery, channel/device checks, alerts, and session revocation when needed |
| Shared account for an entire team | One credential represents multiple people | Individual accounts, controlled delegation, per-subject action logging |

No mechanism can absolutely guarantee that the “real person” using the device is the registered account owner. For example, an attacker controlling an unlocked device can act within a valid session. The design must define **required assurance levels** by risk: viewing public info, viewing private data, changing MFA methods, or transferring money may require different authentication/step-up requirements.

## 6. Credential Enrollment, Modification, and Recovery Are Also Authentication

If an attacker can add their own authenticator to a victim's account, they will subsequently pass all login checks using a credential that is **valid according to system data**. Therefore, “the right subject” also depends on how `credential → subject` bindings are created and modified.

- When **enrolling a new passkey/MFA**, verify the current session and require re-authentication at an appropriate level; bind the new credential to the subject taken from the session, never from the client.
- When **changing email or linking an IdP**, confirm control and intent of the account owner, preventing takeovers via recovery channel hijacking or automatic merging on matching email.
- When **recovering an account**, verify recovery evidence independent of the lost login path, rate-limit attempts, use short-lived one-time tokens, log and notify on changes; consider revoking sessions and potentially compromised credentials.
- For **service accounts or machine certificates**, validate workload identity, key issuance authority, and certificate rotation/revocation cycles; do not merely check that a certificate was signed by some CA.

Security logs should record *subject ID, tenant, timestamp, method, outcome, source, and authentication-factor change events* at the level of detail needed for anomaly detection and investigation. Never log plaintext passwords, OTPs, private keys, or raw session tokens.

## 7. Self-Evaluating an Authentication Design

Before certifying that a system meets the “right subject” goal, test the following cases:

| Test case | Expected result |
| --- | --- |
| Same email, different tenant or different issuer | Do not automatically become the same subject |
| Valid credential of A requesting a session for B | Reject, no session created for B |
| Reused, expired, or wrong-transaction challenge | Reject assertion |
| Validly signed token whose `aud` is not the called API | API rejects token |
| Client injects `X-User-ID` or alters `userId` in body | Authenticated principal does not change |
| Authenticated session requests adding MFA for another user | Reject mismatched subject binding |
| Account just recovered or sensitive authentication factor changed | Apply re-authentication controls, alerts, and appropriate revocation policies |

### Self-Check Questions

1. Why can “correct password” still lead to “wrong subject”? **Hint:** check credential mapping, tenant, and session issuance timing.
2. Why should email not be used as the sole key to link logins from two IdPs? **Hint:** emails can collide, change, or be verified under different policies; `(iss, sub)` uniquely identifies the subject at the IdP.
3. If an API receives a token with a valid signature but wrong `aud`, should it accept it? **No.** A valid signature does not prove the token was issued for that API.

**Key takeaway:** Assign an identity to a request only after verifying authentication evidence against the right credential, right subject, and right context; then preserve that binding across sessions, tokens, services, and account modification flows. This is the foundation for MFA, passkeys, phishing resistance, replay protection, and authorization to work effectively.
