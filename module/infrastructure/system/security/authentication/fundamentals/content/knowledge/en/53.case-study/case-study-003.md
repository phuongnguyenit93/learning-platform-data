# Passkey Login

> **Chapter:** Case study  
> **Module context:** **SECURITY_AUTHENTICATION_FUNDAMENTALS** helps learners understand identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery; as well as modeling trust boundaries, preventing phishing, replay, and login abuse. This case study analyzes a multi-tenant SaaS system migrating its web login flow to passkeys, from WebAuthn ceremony design to assertion verification, session creation, fallbacks, operations, and incident handling.

## 1. Business Context

Northstar Cloud is an enterprise project management SaaS platform. Users access it via browsers, some via mobile apps, while support staff and administrators have privileged functions.

The system currently uses email and password. After a valid password, certain user groups must also enter TOTP. Over the past year, operations recorded:

- Credential stuffing increasing failed logins and password verifier load.
- Users tricked into entering passwords on phishing pages visually resembling the real site.
- Password reuse causing credential leaks at external services to affect Northstar.
- Password resets and MFA support driving up operational costs.
- Users wanting fast logins on devices equipped with biometrics or screen locks.

Leadership decided to add passkeys following the WebAuthn/FIDO2 standard. Initially, passkeys are deployed as the primary login method for enrolled users; passwords and recovery remain available during a controlled transition period.

The goal is to reduce password dependence, resist phishing at the authentication layer, and improve user experience. The project does not assume that merely adding a "Sign in with passkey" button eliminates all identity risks.

## 2. Scope and Success Criteria

Case study scope:

- Web passkey login using discoverable credentials, enabling a usernameless flow.
- Backend assertion verification.
- Binding credentials to the correct account and tenant context.
- Creating a secure session after successful verification.
- Handling cancellation, timeout, missing credentials, and authenticators failing policy.
- Controlled fallback to enrolled methods or recovery flows.
- Monitoring adoption, errors, and abuse signals without logging assertions or secrets.

Success criteria:

1. Assertions are accepted only when challenge, origin, RP ID, signature, and credential state are all valid.
2. Challenges are single-use and bound to the exact authentication transaction.
3. Session IDs are rotated at the boundary from pre-authentication to authenticated.
4. Usernameless login resolves the exact account from the registered credential ID/user handle.
5. Users belonging to a tenant receive only corresponding permissions after authorization.
6. Fallbacks never silently downgrade assurance or create unintended account linking.
7. Failure flows do not disclose account existence or credential data.
8. Metrics/audits are sufficient for operations without containing raw assertions, cookies, or private keys.

## 3. Architecture and Participants

Components:

| Component | Responsibility |
|---|---|
| Browser | Invokes the WebAuthn API and sends assertions to the RP backend |
| Authenticator/platform | Generates proof using a private key protected on the device or credential provider |
| Northstar Web RP | Initiates challenges, verifies assertions, and creates sessions |
| Account service | Manages accounts, user handles, and user status |
| Credential store | Stores credential IDs, public keys, and required metadata |
| Session service | Creates, rotates, validates, and revokes sessions |
| Policy/risk service | Evaluates actions, account state, risk, and step-up requirements |
| Audit/monitoring | Records lifecycle events, outcomes, and data-minimized metrics |

~~~mermaid
flowchart LR
    U["User"] --> B["Browser"]
    B <--> A["Platform authenticator / passkey provider"]
    B --> RP["Northstar Web RP"]
    RP --> CS["Challenge store"]
    RP --> CR["Credential store"]
    RP --> AS["Account service"]
    RP --> POL["Policy / risk"]
    RP --> SS["Session service"]
    RP --> AU["Audit and metrics"]
~~~

Browsers and authenticators are not treated as backend authorities. The browser relays WebAuthn data between the authenticator and the RP; the backend must still verify the entire assertion against the RP configuration and registered credentials.

## 4. Trust Boundaries

The system has the following primary trust boundaries:

1. **Browser ↔ RP backend:** requests from the browser can be tampered with; never trust client-asserted account/tenant fields.
2. **Browser ↔ authenticator:** the browser orchestrates the ceremony; the authenticator holds the private key and enforces user presence/verification per capability.
3. **RP ↔ credential store:** public keys and credential metadata must have integrity protection; only credentials bound to the right account are verified.
4. **RP ↔ account/policy service:** account state and authorization context must originate from authoritative server-side sources.
5. **RP ↔ session store:** session state, expiry, and revocation must remain consistent per policy.
6. **RP ↔ observability:** logs/traces receive only allowlisted and redacted data.

Passkey private keys are never sent to the server during the authentication ceremony. The server retains the public key and uses it to verify signatures. Nevertheless, public key records, credential IDs, user handles, and device metadata still require access control and privacy protection.

## 5. Passkeys and WebAuthn in This Problem

A passkey is a credential based on a public/private key pair, often synced securely across devices or bound to an authenticator. WebAuthn defines the API and protocol between the relying party (RP), browser/client, and authenticator.

In the login flow:

- The RP generates a random, single-use challenge.
- The browser invokes the WebAuthn API to obtain a credential assertion.
- The authenticator requires user presence and may require user verification such as biometric, PIN, or screen lock.
- The authenticator signs challenge-related data using the private key.
- The browser sends the assertion back to the RP.
- The RP verifies challenge, origin, RP ID hash, flags, and signature using the stored public key.

Passkeys provide phishing resistance because proofs are bound to the RP ID/origin. A phishing site on a different domain cannot generate a valid assertion for the real RP merely by harvesting passwords or OTPs.

Passkeys must not be misinterpreted as "sending biometrics to the server." Biometrics are typically processed locally by the platform/authenticator; the server receives the assertion and metadata needed for verification.

## 6. Credential Registration Preceding Login

The case study focuses on login, but the backend can only verify a passkey if the user has enrolled a credential.

During the registration ceremony, the RP:

1. Verified the user via a current method or an enrollment workflow with sufficient assurance.
2. Generated a random, transaction-bound registration challenge.
3. Supplied the RP ID, user ID/opaque user handle, and appropriate user name/display name.
4. Received the attestation/credential response from the browser.
5. Verified type, challenge, origin, RP ID hash, and relevant policies.
6. Stored the credential ID, public key, algorithm, user handle mapping, and permitted metadata.
7. Logged an audit event for the credential added to the account.

Attestation can help the RP assess authenticator provenance under some policies, though not every passkey deployment needs or should require attestation. Attestation policy must be determined by risk, privacy, and ecosystem compatibility.

Credential public keys must be linked to the account only after verifying ownership. Never allow the client to supply an arbitrary `userId` to attach a credential to another account.

## 7. Why Choose Usernameless Login?

Northstar wants users to click "Sign in with passkey" and pick a passkey from the browser/authenticator rather than always typing an email first.

This is a discoverable credential flow:

- The RP can omit `allowCredentials` or leave the specific credential list empty per the API contract.
- The authenticator/browser locates credentials matching the RP ID.
- The assertion may contain `userHandle` for the RP to identify the user account.
- The backend looks up the stored credential ID and/or user handle mapping to identify the principal.

Usernameless does not mean the server trusts a username sent by the browser. The credential ID and user handle must be looked up in an authoritative credential registry; the account must still be active.

If a username-first flow is used, the backend can look up the account first and return the matching `allowCredentials`. Both flows still require complete assertion verification.

## 8. Preparing the Login Challenge

When a user chooses passkey, the browser sends a start-authentication request to the RP. The server creates a transaction:

~~~text
transaction_id = opaque random reference
challenge = 32 bytes from a CSPRNG
rp_id = login.northstar.example
created_at = server time
expires_at = created_at + short challenge lifetime
status = PENDING
purpose = WEBAUTHN_GET
pre_auth_session = bound server-side reference
~~~

The challenge must:

- Have sufficient entropy from a cryptographically secure random generator.
- Be bound to purpose, RP ID, transaction, and pre-auth session.
- Have a short expiry per policy.
- Be consumed only once.
- Be immutable by client requests.
- Be stored server-side or protected by an equivalent transaction integrity mechanism.

For example, a lifetime of a few minutes may suit UX, though the exact value must reflect the threat model and browser behavior. Never use a fixed or purely timestamp-based challenge.

### PublicKeyCredentialRequestOptions

The server returns options equivalent to:

~~~json
{
  "challenge": "<base64url-encoded-random-challenge>",
  "rpId": "login.northstar.example",
  "timeout": 180000,
  "userVerification": "required"
}
~~~

In a usernameless flow, `allowCredentials` may be omitted or an empty list depending on the API/implementation. If policy needs to restrict credentials, the RP may provide a list of credential IDs looked up for the account.

`userVerification=required` instructs the authenticator to perform user verification per its capability. The RP must still verify the UV flag in authenticator data; never infer successful UV solely because the browser returned a response.

## 9. Browser Invoking the WebAuthn API

The browser receives request options and calls:

~~~javascript
const publicKey = decodeRequestOptions(serverOptions);

const assertion = await navigator.credentials.get({
  publicKey
});

if (assertion) {
  await sendAssertionToServer(encodeAssertion(assertion));
}
~~~

This is pseudocode. Encode/decode functions must properly convert base64url to `ArrayBuffer` and back; never send arbitrary JavaScript objects expecting the server to parse binary fields automatically.

The browser may yield various outcomes:

- User selects a passkey and verifies successfully.
- User cancels the dialog.
- No matching credential exists.
- Authenticator does not support required user verification.
- Request times out.
- Browser/platform encounters a transient error.

Cancellation or timeout does not equate to a wrong password or non-existent account. The backend should distinguish client cancellations from assertion validation failures in internal telemetry, while public responses must still avoid account enumeration.

## 10. What Does the Assertion Sent to the Server Contain?

A `PublicKeyCredential` authentication response typically contains:

- `id`/`rawId`: credential identifier.
- `type`: must be `public-key`.
- `response.clientDataJSON`.
- `response.authenticatorData`.
- `response.signature`.
- `response.userHandle` if present.
- `clientExtensionResults`.

These fields are untrusted input until verified by the backend. Never use `id`, `userHandle`, `origin`, or `flags` sent by the client as already-authenticated facts.

Never log raw assertions. Payloads may contain challenges, credential identifiers, authenticator metadata, and device/user-related data.

## 11. Backend Identification of Credential and Account

In a usernameless flow, the backend needs to look up the credential record:

~~~text
credential_id -> credential record
credential record:
  account_id
  opaque_user_handle
  public_key
  algorithm
  status
  rp_id
  created_at
  last_used_at
  sign_count (if meaningful)
  backup_eligibility/state (if supported)
~~~

Checks:

- Credential ID exists and belongs to a valid RP/tenant context.
- Credential is active, not revoked or removed.
- Account is active and not disabled.
- `userHandle`, if present, matches the registered mapping.
- Public key and algorithm belong to a supported profile.
- Do not allow one credential ID to be linked to multiple accounts contrary to policy.

The opaque user handle should be stable per account, not a predictable database primary key or PII. Avoid using email as a user handle without clear justification.

If a credential is not found, return a generic login failure. Never disclose that a specific credential ID exists in the system.

## 12. Verifying clientDataJSON

The server parses `clientDataJSON` and checks:

1. `type` is strictly `webauthn.get`.
2. `challenge` matches the pending transaction's challenge exactly.
3. `origin` matches the configured origin allowlist for the RP.
4. Cross-origin/top-origin context conforms to deployment policy if used.
5. JSON and encoding are valid with no anomalous structural data.

Never match origin by substring. For example, `https://northstar.example.attacker.test` must not be treated as `https://northstar.example`.

Origin must be normalized and matched according to WebAuthn semantics, scheme/host/port, and deployment configuration. Never derive the expected origin from an untrusted `Host` header or query parameter.

## 13. Verifying authenticatorData and RP ID Hash

The server checks:

- `rpIdHash` equals the SHA-256 of the configured RP ID.
- User Presence (UP) flag as required.
- User Verification (UV) flag if required by policy.
- Reserved/extension flags per the supported parser and WebAuthn version.
- Authenticator data has valid structure and length.

UP proves the authenticator executed the ceremony with user presence per protocol. UV indicates user verification was performed by the authenticator's mechanism. If policy sets `userVerification=required`, an assertion missing UV must be rejected.

Do not conflate UP with UV. User presence does not necessarily prove biometric/PIN verification.

## 14. Signature Verification

The WebAuthn assertion signature is verified using the public key stored during registration. Conceptually, the signed data is:

\[
\text{authenticatorData} \; || \; SHA256(\text{clientDataJSON})
\]

Backend steps:

1. Retrieve the public key from the identified credential record.
2. Determine the algorithm from the registration/accepted profile.
3. Construct the signed bytes per WebAuthn encoding.
4. Verify the signature using a vetted WebAuthn/crypto library.
5. Reject if the signature is invalid, the key mismatches, or the payload is malformed.

Do not roll your own minimal parser/cryptographic verifier for production. Use a maintained WebAuthn library, configure RP ID/origin explicitly, and validate against test vectors.

Do not accept a client-asserted algorithm if it is not permitted by registration policy.

## 15. One-Time Challenge and Replay Protection

After the assertion is verified, the challenge must be atomically consumed:

- Transaction must still be `PENDING`.
- Not expired.
- Purpose must be `WEBAUTHN_GET`.
- Challenge must match.
- Only one request may transition the transaction to `CONSUMED`.

If two concurrent requests submit the same assertion, only one may complete the transaction. The second request must be rejected.

Do not simply delete the challenge after creating a session without atomicity; two parallel requests could both read pending state and both succeed. Use compare-and-set, transactions, or atomic consume at the store.

Challenge reuse, transaction ID reuse, and assertion replay must be tested. Session creation also requires idempotency/transaction semantics so post-commit timeouts do not unintentionally create two sessions.

## 16. Signature Counter and Synced Passkeys

WebAuthn authenticator data may include a signature counter. Some traditional authenticators increment the counter on each signature; an anomalous counter can signal cloning or credential sharing.

However, passkeys may be synced across devices or platform-managed. Some credentials always report a counter of 0 or do not guarantee monotonicity as an RP might expect.

Therefore:

- Store the counter if provided by the profile/library and needed by policy.
- Compare according to known authenticator semantics.
- Treat a non-incrementing counter as a risk signal, not automatic proof of credential cloning.
- Do not reject all passkeys solely because the counter is 0.
- Combine with risk signals, authenticator policy, and account behavior.

Do not rely on the counter as the sole replay protection. One-time challenges and signature verification are the core ceremony controls.

## 17. Verifying Account, Tenant, and Policy

After a cryptographically valid assertion, the RP must still verify:

- Is the account active?
- Does the credential belong to the right account?
- Is the user authorized for the selected tenant/workspace?
- Is there an incident lock or risk restriction?
- Is step-up required for the next route/action?
- Did the account just change recovery methods or revoke all sessions?

Do not treat a successful passkey login as permission to access every tenant. If a user belongs to multiple organizations, membership and roles must be verified separately.

If a tenant is selected after login, store the tenant context only after server-side membership verification. Never trust a `tenantId` sent by the browser.

## 18. Creating an Authenticated Session

Only after all passkey checks and account policies succeed does the RP create an authenticated session.

Steps:

1. Consume the challenge transaction.
2. Establish the principal and authentication context.
3. Rotate or generate a new session ID from the pre-auth state.
4. Record `auth_time`, authentication method, and assurance per internal semantics.
5. Apply idle and absolute timeouts.
6. Persist session state securely.
7. Issue the cookie with `Secure`, `HttpOnly`, `SameSite`, and appropriate scope.
8. Log a success audit event with metadata—never cookies/assertions.
9. Redirect to an allowlist-validated page.

A successful passkey assertion does not automatically mean every action is stepped up. Policy may require separate re-authentication or approval for changing email, adding authenticators, or transferring funds.

### Session Cookie

Illustrative example:

~~~http
Set-Cookie: __Host-NS_SESSION=opaque-reference; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If using the `__Host-` prefix, the cookie must have `Secure`, `Path=/`, and no `Domain`. The cookie value is an opaque bearer reference; never put it in logs, URLs, or analytics.

## 19. End-to-End Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Northstar RP
    participant C as Challenge Store
    participant K as Credential Store
    participant S as Session Service
    U->>B: Select Sign in with passkey
    B->>R: POST /passkey/authentication/options
    R->>C: Create transaction + random challenge
    R-->>B: PublicKeyCredentialRequestOptions
    B->>U: Request authenticator verification
    U->>B: Approve with device verification
    B->>B: navigator.credentials.get()
    B->>R: POST assertion
    R->>C: Load pending transaction
    R->>K: Load credential public key/account mapping
    R->>R: Verify type, challenge, origin, RP ID, flags, signature
    R->>C: Atomically consume challenge
    R->>S: Create rotated authenticated session
    S-->>R: Session reference
    R-->>B: Set-Cookie + redirect
~~~

If any verification step fails, the RP does not create an authenticated session. Internal reason codes and request references may be logged for investigation.

## 20. Fallback and Recovery

Northstar still needs fallback methods for cases where:

- A user loses their device or access to their passkey provider.
- A platform does not support WebAuthn.
- The browser has no matching credential.
- A passkey is accidentally removed or revoked.
- A user needs to switch devices.

Fallback policy:

- Prefer another enrolled passkey.
- Enrolled TOTP authenticators may be used if allowed by risk/assurance policy.
- Recovery codes are single-use and limited.
- Support-assisted account recovery requires identity proofing, approval, and auditing.
- Do not automatically downgrade to password-only for MFA-mandatory or privileged accounts.
- Notify users when credentials are added/removed or recovery methods change.

Never link accounts simply because an email in a new IdP matches an email in Northstar. Account linking requires proving control over both identities and recording an audit trail.

Recovery is another authentication path with its own assurance. If recovery is weaker than passkeys, attackers can bypass passkeys by attacking recovery; therefore, recovery must be threat-modeled with equal rigor as login.

## 21. Threat Scenarios and Mitigations

| Scenario | Risk | Control |
|---|---|---|
| Phishing on a spoofed domain | Attacker seeks login proof | Origin/RP ID binding, passkey ceremony on legitimate domain |
| Challenge replay | Reusing an old assertion | Random challenge, expiry, and atomic one-time consume |
| Origin mismatch | Assertion from outside allowlist origin | Exact origin validation |
| RP ID hash mismatch | Credential does not belong to expected RP | Verify `rpIdHash` |
| Invalid signature | Forged assertion or tampered payload | Verify with stored public key |
| Revoked credential | Old credential keeps logging in | Server-side status check |
| Tampered user handle | Binding to wrong account | Verify credential mapping and `userHandle` |
| Tampered tenant ID | Cross-tenant access | Server-side membership/authorization |
| Session fixation | Attacker knows pre-login session | Rotate session ID after authentication |
| Concurrent duplicate assertion submission | Two sessions created from one challenge | Atomic consume and idempotency |
| Non-incrementing counter | Potential clone or synced passkey behavior | Risk signal interpreted per authenticator semantics |
| Recovery abuse | Bypassing passkeys via weak recovery | Strong proofing, one-time grant, approval, and notification |

## 22. Common Implementation Mistakes

1. Verifying only the signature while ignoring challenge, origin, or RP ID hash.
2. Comparing origin by substring or taking expected origin from an untrusted request header.
3. Trusting a browser-supplied username/user ID in a usernameless flow.
4. Accepting a `userHandle` that does not match the credential mapping.
5. Failing to check UV even when required by policy.
6. Using the signature counter as the sole replay defense.
7. Failing to consume challenges atomically.
8. Creating a session before account status and credential status are verified.
9. Failing to rotate the session ID after login.
10. Treating passkey authentication as authorization across all tenants/resources.
11. Logging raw assertions, cookies, or WebAuthn payloads.
12. Automatically falling back to weaker passwords on authenticator timeout.
13. Allowing arbitrary redirect URLs after login.
14. Linking accounts based on matching email without verifying ownership.

## 23. Java/Spring: Transaction and Credential Models

Minimal domain model example:

~~~java
enum WebAuthnTransactionStatus {
    PENDING, CONSUMED, EXPIRED, CANCELLED
}

record WebAuthnLoginTransaction(
    UUID id,
    byte[] challenge,
    String rpId,
    String preAuthSessionRef,
    Instant expiresAt,
    WebAuthnTransactionStatus status
) {}

record PasskeyCredential(
    String credentialId,
    UUID accountId,
    byte[] publicKey,
    String algorithm,
    String rpId,
    String opaqueUserHandle,
    boolean active,
    long signatureCounter
) {}
~~~

This is a structural example. Production requires protecting serialization, limiting input sizes, using appropriate byte/encoding types, avoiding arbitrary logging of challenge/public key blobs, and managing schemas/versions across library upgrades.

## 24. Java/Spring: Service Orchestration

Backend pseudocode:

~~~java
@Service
class PasskeyLoginService {
    private final ChallengeRepository challenges;
    private final PasskeyCredentialRepository credentials;
    private final WebAuthnVerifier verifier;
    private final AccountPolicy accountPolicy;
    private final SessionIssuer sessions;
    private final SecurityAudit audit;

    LoginResult finish(
            String transactionId,
            WebAuthnAssertion assertion,
            RequestOrigin requestOrigin) {

        WebAuthnLoginTransaction tx =
            challenges.requirePending(transactionId);

        PasskeyCredential credential =
            credentials.requireActive(assertion.credentialId());

        VerificationResult result = verifier.verify(
            assertion,
            tx.challenge(),
            tx.rpId(),
            requestOrigin,
            credential.publicKey()
        );

        if (!result.valid()) {
            audit.passkeyLoginDenied(
                credential.credentialId(),
                result.reasonCode()
            );
            throw new AuthenticationException();
        }

        accountPolicy.requireLoginAllowed(credential.accountId());
        challenges.consumeAtomically(tx.id());

        SessionReference session = sessions.createRotated(
            credential.accountId(),
            result.authenticationContext()
        );

        audit.passkeyLoginSucceeded(
            credential.credentialId(),
            session.reference()
        );
        return LoginResult.authenticated(session);
    }
}
~~~

This is illustrative pseudocode, not a complete WebAuthn verifier. Actual ordering must ensure challenge consumption, account status checks, session creation, and auditing have clear transaction/idempotency semantics. Consuming the challenge prior to session issuance once the signature is valid may be needed to prevent replay; if session creation fails after consumption, the client must initiate a new transaction rather than replaying the old assertion.

`RequestOrigin` must come from a normalized context with proper trusted proxy configuration. Never let the client send an arbitrary value to determine the expected origin.

## 25. Java/Spring: Options and Finish Endpoints

An API contract may split into two endpoints:

~~~http
POST /api/auth/passkey/options
Content-Type: application/json

{}
~~~

~~~http
POST /api/auth/passkey/finish
Content-Type: application/json

{
  "transactionId": "opaque-transaction-reference",
  "credential": {
    "id": "base64url-credential-id",
    "type": "public-key",
    "response": {
      "clientDataJSON": "base64url-data",
      "authenticatorData": "base64url-data",
      "signature": "base64url-signature",
      "userHandle": "base64url-user-handle"
    }
  }
}
~~~

The API contract must:

- Limit body size and field lengths.
- Parse base64url strictly.
- Defend against transaction ID guessing/rate abuse.
- Not disclose account existence.
- Not log raw request bodies.
- Verify CSRF if the endpoint relies on a pre-auth session cookie.
- Issue the authenticated cookie only after the assertion is valid.

## 26. Observability and Auditing

Northstar tracks:

### Metrics

- Passkey options requested.
- Assertion validation success/denied/error.
- Challenge expired/replay detected.
- WebAuthn verification latency.
- Aggregated user cancellations and timeouts.
- Aggregated credentials not found.
- Session creation results.
- Fallback method usage.

### Audit Events

- Passkey login success/denied.
- Credential status changed.
- Credential added/removed.
- Account recovery started/completed.
- Step-up requested/completed.
- Session created/revoked.
- Policy or RP configuration changed.

### Privacy

- Never log raw assertions, challenges, signatures, cookies, or session IDs.
- Use opaque account/credential references in audits.
- Never put credential IDs or user IDs into high-cardinality metric labels.
- Restrict read access to device metadata.
- Maintain separate retention for security audits and diagnostic events.

Metrics help identify trends; access-controlled audit events support investigations. Never use a metrics system to store individual authentication transactions.

## 27. Phased Rollout

Northstar deploys in phases:

### Phase 1: Compatibility

- Verify browser/platform support.
- Select a stable RP ID and origins.
- Test passkey registration/login across target platforms.
- Establish credential store and backup/restore policies.

### Phase 2: Pilot

- Invite a group of staff and customers to test.
- Monitor success/cancel/error rates.
- Validate recovery and support workflows.
- Collect feedback without collecting raw credential data.

### Phase 3: Optional Enrollment

- Allow users to enroll passkeys after re-authentication.
- Send notifications when new credentials are added.
- Display passkey metadata lists for user management.
- Allow revoking lost credentials.

### Phase 4: Preferred Sign-In

- Make passkeys the preferred option.
- Retain risk-assessed fallbacks.
- Require step-up for sensitive actions.
- Track users without passkeys to avoid unintended lockouts.

### Phase 5: Policy Tightening

- Reduce password reliance by cohort.
- Require passkeys for high-risk/privileged groups once recovery is sufficiently strong.
- Evaluate disabling passwords only when migration, support, and recovery are ready.

Never force all users to migrate before validating accessibility, device compatibility, account recovery, and support capacity.

## 28. Test Matrix

| Test | Expected Result |
|---|---|
| Valid assertion, active credential | Login succeeds and creates a new session |
| Wrong challenge | Rejected |
| Expired challenge | Rejected |
| Already-consumed challenge | Replay rejected |
| Two concurrent requests consuming challenge | Only one request succeeds |
| `clientDataJSON.type` not `webauthn.get` | Rejected |
| Origin not in allowlist | Rejected |
| Origin merely similar to real domain | Rejected |
| Wrong RP ID hash | Rejected |
| Invalid signature | Rejected |
| Non-existent credential ID | Generic login failure |
| Revoked credential | Rejected |
| Disabled account | Rejected |
| `userHandle` does not match mapping | Rejected |
| UV missing when required by policy | Rejected |
| UP missing when required by policy | Rejected |
| Unsupported algorithm | Rejected |
| Authenticator counter equals 0 on synced passkey | Handled per policy, not automatically flagged as clone |
| Pre-login session ID reused | Rejected after authentication |
| Session creation fails after challenge consume | Assertion replay disallowed; new transaction required |
| Client-tampered tenant ID | Does not alter tenant authorization |
| Redirect URL outside allowlist | Rejected or defaults to safe route |
| Browser user cancel | No authenticated session created |
| Authenticator timeout | No session created; reasonable retry path provided |
| Already-used recovery code | Reuse rejected |
| Password fallback for passkey/MFA-mandatory account | No out-of-policy downgrade |
| Assertion emitted to logs | Caught by secret/privacy scanner |
| New credential enrolled | Audit and notification generated |
| Credential removed | Credential can no longer log in |
| Multi-tenant user | Access restricted to tenants with membership |
| Concurrent login | Session policy enforced accurately |

## 29. Incident Scenarios and Decisions

### Scenario A: User Switches Devices and Does Not See Passkey

The user selects passkey, but the browser displays no credentials.

**Analysis:** The user may be in a different profile/browser, the passkey provider may not have synced yet, or the credential may be non-discoverable. Guide them to select another enrolled passkey or verified recovery. Never disclose which credentials an account has.

### Scenario B: Origin Mismatch After Domain Change

The web team changed the login domain from `login.northstar.example` to `auth.northstar.example`, but the RP configuration was not updated.

**Analysis:** Assertions must be rejected due to origin/RP ID mismatch. A domain migration plan, credential compatibility plan, and user communication are required; never relax origin checks to wildcards.

### Scenario C: Challenge Submitted Twice

The browser retries the finish request after a timeout, and two backend nodes receive the assertion simultaneously.

**Analysis:** Atomic challenge consumption guarantees only one request succeeds. If the first request created the session but the response was lost, a transaction/idempotency record allows handling the outcome safely without accepting the assertion as a new login.

### Scenario D: Signature Counter Does Not Increment

A user uses a synced passkey across multiple devices and the server observes a counter of 0.

**Analysis:** Do not treat this as conclusive evidence of credential cloning. Apply authenticator semantics, combined with risk signals and challenge replay controls.

### Scenario E: Passkey Login Succeeds but User Accesses Another Tenant

A user holds membership in tenant A and tenant B. After login, the browser sends tenant B even though the user is currently authorized only in A.

**Analysis:** Authentication verifies the principal; authorization verifies membership and actions per tenant. Never trust a client-supplied tenant ID.

### Scenario F: Support Wants to Bypass Passkey

A user calls support after losing their device. An agent proposes disabling passkeys immediately after verifying email.

**Analysis:** Email alone may not be sufficient proof. Recovery requires assurance, approval, delays/notifications where appropriate, and auditing. Removing old credentials requires verifying account ownership and remaining factors.

## 30. Design and Operations Checklist

Before deploying passkey login to production, determine:

1. What are the RP ID, allowed origins, and domain migration plan?
2. Is a discoverable credential or username-first flow used?
3. Does credential registration verify account ownership and user handles?
4. Do challenges have CSPRNG entropy, expiry, purpose binding, and atomic one-time consumption?
5. Does the backend verify type, challenge, origin, RP ID hash, UP/UV, and signature?
6. Do credential ID/public key/account mappings have clear integrity and lifecycles?
7. Where are account state, tenant membership, and risk policy verified?
8. Are sessions created only after all validations complete and with ID rotation?
9. How are cookies, CSRF, idle/absolute timeouts, and logout configured?
10. Are signature counters interpreted appropriately for synced passkeys?
11. Do fallbacks/recovery have sufficient assurance without creating bypasses?
12. Does account linking require proof of control for both identities?
13. Do metrics/audits avoid raw assertions, challenges, cookies, and credential ID labels?
14. Are tests present for replay, origin mismatch, UV, concurrent consumption, and tenant isolation?
15. Does the rollout include a pilot, compatibility checks, support readiness, and a rollback plan?

## 31. Key Takeaways

- **Passkey login is a WebAuthn authentication ceremony.** The RP generates a challenge, the authenticator signs a proof, and the backend verifies the assertion.
- **Phishing resistance comes from RP ID/origin binding.** Never replace exact origin validation with arbitrary substrings or wildcards.
- **Private keys stay on the authenticator; servers store public keys.** Never transmit or store passkey private keys on the backend.
- **Usernameless does not mean trusting client user IDs.** Identify accounts via the credential registry and verified user handle mappings.
- **Challenges must be random, transaction-bound, expiring, and atomically single-use.**
- **Verify type, challenge, origin, RP ID hash, flags, and signature.** Verifying only the signature is insufficient.
- **UP and UV differ.** If policy requires user verification, the backend must verify the UV flag.
- **Signature counters are not a standalone replay defense.** Synced passkeys may not increment counters traditionally.
- **Authentication does not replace authorization.** Tenant membership, roles, and object permissions must still be checked.
- **Fallback/recovery are part of the threat model.** Weak backup paths can negate phishing-resistance benefits.
- **Sessions are issued only after valid assertions and account policies.** Rotate session IDs and protect cookies.
- **Never log raw assertions or cookies.** Use audit metadata and low-cardinality metrics.

This case study shows that successful passkey deployment requires coordinating browser, authenticator, RP backend, credential store, account policy, and session service. When challenges are properly transaction-bound, assertions are thoroughly verified, accounts/tenants are checked independently, and recovery is commensurately protected, passkeys can substantially reduce phishing risk while maintaining operability and user supportability.
