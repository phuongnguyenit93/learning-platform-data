# Authentication Ceremony — WebAuthn Authentication Protocol

The WebAuthn **authentication ceremony** is the sequence of steps in which the browser, relying party (RP), and authenticator cooperate to prove the user controls a credential registered for the website. The server generates a fresh challenge; the browser forwards the request to the authenticator; the authenticator may ask the user to verify locally with a PIN, biometrics, or a suitable gesture; then the authenticator signs the authentication data with its private key. The RP verifies the signature and context before creating a login session.

This ceremony is the foundation of **passkeys** and FIDO2 security keys. A crucial strength is that the signature is bound to the website's **RP ID and origin**, so the credential cannot simply be used on a phishing site at a different domain. However, having a valid assertion does not by itself grant access to every resource: the application must still check the account, session state, assurance policy, and authorization.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the roles of the RP, browser, authenticator, and credential in an authentication ceremony.
2. Distinguish the **registration ceremony** from the **authentication ceremony**, knowing what data is produced in each phase.
3. Explain challenges, client data, authenticator data, RP ID hash, origin, signatures, and UP/UV flags.
4. Trace the WebAuthn assertion flow from server options to server-side signature verification.
5. Design challenges that are time-limited, single-use, and bound to the right account/session/transaction.
6. Distinguish username-first authentication from discoverable credential flows (usernameless/conditional UI).
7. Test cases including replay, wrong origin/RP ID, credential belonging to a different account, UV failing policy, and hijacked sessions.

## 2. Participating Components

| Component | Role in the Ceremony | What to Trust / Verify |
| --- | --- | --- |
| **Relying Party (RP)** | Website/service requesting authentication, typically backend and frontend | RP ID, challenge, policy, credential list, and server-side verification results. |
| **Browser / user agent** | Executes the WebAuthn API, enforces origin, and relays requests to the authenticator | Current origin, secure context, API preconditions, and data returned by the authenticator. |
| **Authenticator** | Holds private keys and generates signatures for credentials | Credential was enrolled, user verified if required by policy, and private key protected. |
| **Credential** | Key pair bound to an RP; server holds public key/credential metadata | Credential ID, public key, user/account mapping, and revocation status. |
| **User** | Initiates the action and may verify locally | Understands which website/action is requesting authentication; never shares PIN/recovery secrets. |

An authenticator can be a **platform authenticator** built into a phone/computer or a **roaming authenticator** like a USB/NFC/BLE security key. Passkeys may sync across devices via a provider ecosystem or remain bound to a specific device. The RP never receives the private key and never directly reads the biometric data used to unlock the authenticator.

### 2.1. Trust Boundaries

~~~mermaid
flowchart LR
    U["User"] --> B["Browser / origin"]
    B -->|"WebAuthn API"| A["Authenticator"]
    A -->|"Signed assertion"| B
    B -->|"Credential response"| RP["RP backend"]
    RP --> DB[("Credential store: public key")]
    RP --> S[("Challenge / session state")]
    RP -->|"Issue only after verification"| APP["Application session"]
~~~

The browser and authenticator help bind requests to the website, yet **the backend remains the authority deciding whether an assertion is valid**. The frontend must never mark login as successful simply because the WebAuthn call returned without error.

## 3. Registration Ceremony vs. Authentication Ceremony

WebAuthn has two primary ceremonies:

| Ceremony | Purpose | Result Stored at RP |
| --- | --- | --- |
| **Registration / create** (`navigator.credentials.create`) | Create a new credential for the RP and bind it to an account after verifying enrollment | Credential ID, public key, user handle, algorithm details, and necessary metadata. |
| **Authentication / get** (`navigator.credentials.get`) | Prove control over the private key of an already-registered credential | Assertion verified; RP updates sign-in state and issues a session per policy. |

Registration is not ordinary sign-in. During enrollment, the RP must authenticate the user via an existing session or sufficiently trusted enrollment workflow; if an attacker can add their own passkey to a victim's account, every subsequent authentication will be cryptographically valid yet belong to the wrong subject.

The authentication ceremony **does not create a new credential**. It uses an existing registered credential to sign a fresh challenge. Attestation (when used) mainly belongs to registration and authenticator trust policy; it is not something the server requests on every authentication.

## 4. Before the Ceremony: Server Creates Request Options

When a user selects "Sign in with passkey", the frontend calls the backend to start a transaction. The backend generates a fresh challenge using a cryptographic random number generator (CSPRNG) with sufficient entropy, binds the challenge to the transaction, and sets a short expiration.

An illustrative set of request options:

~~~json
{
  "challenge": "<base64url-random-challenge>",
  "rpId": "login.studyhub.example",
  "timeout": 60000,
  "userVerification": "required",
  "allowCredentials": [
    {
      "type": "public-key",
      "id": "<base64url-credential-id>"
    }
  ]
}
~~~

This is conceptual JSON; the server must serialize the challenge properly as base64url, and the frontend must decode it into an `ArrayBuffer` before calling the WebAuthn API. The `timeout` value is merely a hint to the user agent, not a replacement for server-side transaction expiration.

Key options:

- **challenge**: must be fresh, unpredictable, and tied to one request; the server keeps the original to compare upon receiving the response.
- **rpId**: configured RP ID for the website, typically the current domain or an eligible parent domain per WebAuthn rules. Never derive it arbitrarily from user input.
- **allowCredentials**: list of permitted credential IDs for a known account. May be omitted or empty in discoverable credential flows.
- **userVerification**: `required`, `preferred`, or `discouraged`. Policy may mandate UV; avoid `discouraged` for operations requiring user verification.
- **timeout**: UI wait duration; backend must still expire the transaction itself.
- **extensions**: enable only when the RP understands their semantics, returned data, and privacy/security implications.

Pending transactions should be stored server-side: transaction ID, challenge, RP ID, account/subject if known, initiating session, purpose, expiration, unconsumed status, and UV policy. Never trust a client-generated challenge or a value resent by the client unattached to a server transaction.

## 5. Frontend Calls the WebAuthn API

The browser receives request options from the backend, converts `challenge` and credential IDs from base64url to binary, and invokes:

~~~javascript
const assertion = await navigator.credentials.get({
  publicKey: publicKeyRequestOptions
});
~~~

This snippet illustrates only the API call; production applications must convert binary fields strictly per spec and handle nulls, cancellations, timeouts, and device errors. For discoverable credential flows, applications can use conditional mediation so the browser suggests passkeys inside the username field:

~~~javascript
const assertion = await navigator.credentials.get({
  publicKey: publicKeyRequestOptions,
  mediation: "conditional"
});
~~~

Conditional UI is a credential selection experience; it does not alter the mandatory cryptographic checks on the server. The browser can display matching passkeys, the user selects a credential, and the authenticator processes the request.

### 5.1. What Does the Authenticator Do?

1. Receives the request from the browser and identifies credentials matching the RP ID.
2. May request user presence (e.g., tapping a security key) and/or user verification (PIN, biometrics, or local mechanism).
3. Constructs `authenticatorData` containing the RP ID hash and relevant flags.
4. Browser constructs `clientDataJSON`, containing operation type, challenge, and origin.
5. Signs the authentication data using the credential's private key.
6. Returns the assertion to the browser so the frontend forwards it to the RP backend.

The authenticator never sends the private key to the browser or server. PINs/biometrics are used locally to unlock the credential or verify the user per authenticator capabilities; the RP receives only result flags and the signature, never biometric templates.

## 6. What Is Inside an Assertion Response?

A WebAuthn authentication response typically contains these fields:

| Field | Meaning |
| --- | --- |
| `id` / `rawId` | Selected credential ID. |
| `type` | Credential type, typically `public-key`. |
| `response.clientDataJSON` | Browser-generated client data; contains `type`, `challenge`, `origin`, and spec-defined fields. |
| `response.authenticatorData` | Authenticator-generated data, including RP ID hash, flags, and sign counter; plus extension data if used. |
| `response.signature` | Signature over `authenticatorData` concatenated with the hash of `clientDataJSON` per WebAuthn. |
| `response.userHandle` | User handle if present; often critical for discoverable credentials. Can be null in some flows. |

Data model:

~~~text
Authentication response
  credentialId
  clientDataJSON
    type = "webauthn.get"
    challenge
    origin
  authenticatorData
    rpIdHash
    flags: UP, UV, BE, BS, ...
    signCount
  signature
  userHandle (optional)
~~~

Never authenticate using only `id`, `userHandle`, or a frontend-sent flag. The backend must verify the **entire assertion per WebAuthn** using a maintained server-side library.

## 7. Server Verifies the Assertion in Order

The server must establish that the response belongs to the right transaction, right RP/origin, was signed by a registered credential, and satisfies policy. The steps below describe the general logic; exact order and rules must follow the WebAuthn spec version and verification library.

### 7.1. Verify Transaction and Client Data

- Locate the pending transaction via server-side session/transaction ID.
- Confirm the transaction is unexpired, unconsumed, and matches the intended purpose.
- Parse `clientDataJSON` per standard format.
- Verify `type` is `webauthn.get`.
- Compare the challenge in client data against the server-generated challenge using an appropriate safe comparison.
- Verify `origin` matches the RP's allowed origin list exactly.
- Check `crossOrigin`/`topOrigin` constraints if the architecture permits iframes or cross-origin flows; do not broaden origins arbitrarily by default.

### 7.2. Verify Authenticator Data

- Compute the hash of the configured RP ID and compare it against `rpIdHash` in `authenticatorData`.
- Check the **UP (User Present)** flag if policy requires user interaction.
- Check the **UV (User Verified)** flag if policy requires user verification via PIN/biometrics/authenticator mechanism.
- Parse the sign counter and backup flags per specification.
- Accept extensions only if requested/supported and verified for proper semantics.

### 7.3. Verify Credential and Signature

- Look up the credential by registered credential ID; retrieve the public key and account mapping from a trusted database.
- Verify the credential is active, unrevoked, and belongs to the expected RP/account per policy.
- Verify the signature over the exact WebAuthn data—`authenticatorData` concatenated with the SHA-256 hash of `clientDataJSON`—using the public key and algorithm tied to the credential.
- If the response includes `userHandle`, compare it against the stored user handle; never use it to pick a different account if the credential ID maps to someone else.
- Handle the sign counter according to authenticator characteristics; never reject all synced passkeys solely because the counter is 0 or fails to increment as expected.

### 7.4. Check Policy Before Issuing a Session

- Resolve the account from the verified credential mapping.
- Check that the account is active, not locked or revoked.
- Confirm UV/UP and assurance level satisfy the action's policy.
- Consume the transaction/challenge once to defeat replay and race conditions.
- Rotate the session ID, create a fresh server-side session, and set hardened cookies.
- Log necessary events without logging raw assertions, tokens, or unnecessary sensitive data.

~~~mermaid
flowchart TD
    A["Receive assertion"] --> B["Load server-side transaction"]
    B --> C{"Unexpired and unused?"}
    C -->|No| X["Reject"]
    C -->|Yes| D["Verify clientDataJSON: type, challenge, origin"]
    D --> E{"Valid request/origin?"}
    E -->|No| X
    E -->|Yes| F["Verify rpIdHash and UP/UV flags"]
    F --> G{"Policy satisfied?"}
    G -->|No| X
    G -->|Yes| H["Look up credential and public key"]
    H --> I["Verify signature"]
    I --> J{"Signature valid and credential active?"}
    J -->|No| X
    J -->|Yes| K["Consume challenge, rotate session ID"]
    K --> L["Issue application session per policy"]
~~~

If any mandatory check fails, the RP must not create an authenticated session. User-facing messages should be helpful without leaking information that enables credential or account enumeration.

## 8. UP, UV, and Assurance Levels

Two commonly referenced flags:

- **UP — User Present:** authenticator reports user interaction/presence per its mechanism, such as tapping a security key.
- **UV — User Verified:** authenticator reports the user was verified via its local method, such as a PIN or biometrics.

UP and UV are not synonymous. A key tap satisfies UP without necessarily satisfying UV. If policy requires user verification, the RP must request `userVerification` as `required` and verify the UV flag inside the verified assertion. Never infer UV merely from whether the UI showed a PIN prompt.

| `userVerification` | Request Meaning | When to Use |
| --- | --- | --- |
| `required` | Require the authenticator to perform user verification | Accounts/actions needing high assurance or policy-mandated UV. |
| `preferred` | Prefer UV if supported by the authenticator | Flexible UX; RP must still define policy when UV does not occur. |
| `discouraged` | Do not require UV | Only when the assurance model permits; never default for sensitive actions. |

A passkey with UV can deliver multiple forms of proof in a single gesture. However, final assurance still depends on enrollment, authenticator protection, backup/sync, recovery, platform accounts, and RP policy. **A valid assertion does not by itself prove identity proofing met a specific level.**

## 9. Discoverable Credentials and Usernameless Authentication

In traditional flows, users enter a username first; the server looks up matching credentials and sends `allowCredentials` listing allowed credential IDs. With **discoverable credentials** (formerly often called resident credentials), the authenticator can locate credentials matching the RP without the server sending a credential ID list upfront.

### 9.1. Discoverable Flow

1. User chooses "Sign in with passkey" without entering a username.
2. Server generates a challenge and options for the RP ID, usually omitting specific credential IDs.
3. Browser/authenticator displays passkeys matching the RP.
4. User selects a passkey and verifies locally if needed.
5. Assertion returns the credential ID and potentially a user handle.
6. Server looks up the account from the registered credential ID, validates the user handle if present, and verifies the assertion.

`userHandle` is an RP-issued user identifier created during credential registration, not an arbitrary username sent by the client. It must map accurately to the stored account. Never substitute a display email for credential mapping.

### 9.2. Conditional UI

Conditional mediation lets the browser suggest passkeys directly inside the username input, creating a natural sign-in experience. It is a presentation/initiation pattern for credential selection, not a relaxation of backend verification requirements. The RP must still verify challenge, origin, RP ID, signature, credential status, and policy.

### 9.3. Enumeration and Privacy Risks

Discoverable flows can help avoid sending an account's credential list before knowing the user. Even so, responses and errors must be handled carefully so they do not reveal whether an account exists. Avoid logging plaintext credential IDs or user handles unnecessarily; minimize exposed account details.

## 10. Sign Counter, Backup Flags, and Synced Passkeys

Authenticator data includes the **signCount** (signature counter) field. On some authenticators, this counter increments on every signature; RPs may use it as a signal for cloned credentials or anomalies. Yet many synced passkeys and modern authenticators always return 0 or do not guarantee sequential increments across devices.

Therefore:

- Do not treat sign counter as the sole proof against cloning.
- If a counter has a non-zero value and fails to increment as expected, log a risk signal and apply appropriate policy instead of blindly locking the account.
- Evaluate based on authenticator type, backup eligibility/state, and sync model.
- Do not confuse BE (backup eligible) with BS (backup state); they describe protocol-level backup attributes of the credential, not independent proof that the platform account is secure.
- Do not assume the RP can delete passkey copies across all synced devices; the RP can revoke the credential server-side to reject future assertions.

Backup flags do not replace signature verification or origin/RP ID binding. They are supplementary metadata helping the RP enforce policy and observability.

## 11. Errors and Attacks in the Authentication Ceremony

| Flaw/Attack | How It Occurs | Defense |
| --- | --- | --- |
| **Replay assertion** | Re-submitting an assertion from a prior login | Fresh challenge, single-use transaction, short TTL, atomic consumption. |
| **Origin mismatch** | Response from a fake site or unlisted origin | Exact origin check inside `clientDataJSON`. |
| **RP ID mismatch** | Assertion bound to a different RP ID | Compare RP ID hash against configured RP ID. |
| **Credential substitution** | Using another account's credential to finish a transaction | Bind transaction to account/credential policy; verify credential mapping and user handle. |
| **Challenge injection** | Client swaps challenge or uses a transaction from another request | Server generates/stores challenge, binds session/action, and validates exact transaction. |
| **Session fixation** | Attacker-known session ID persists after login | Rotate session ID upon authentication and privilege elevation. |
| **CSRF/login CSRF** | Victim forced to complete login into attacker's account | Protect transactions, set appropriate `SameSite` cookies, CSRF/state on related flows. |
| **User verification downgrade** | Policy requires UV, but server checks only signature | Request UV and enforce the UV flag on the server. |
| **Enrollment takeover** | Attacker adds their passkey to victim's account | Strong auth/enrollment before registration, change notifications, and auditing. |
| **XSS** | Script running on legitimate origin acts on user's behalf | CSP, output encoding, XSS defenses, reauth/step-up for sensitive actions; private key stays safe, yet session can be abused. |
| **Overly broad RP ID** | Untrusted subdomains share the RP ID scope | Choose minimal appropriate RP ID; govern subdomains and origins. |
| **Weak recovery** | Email/help desk bypasses passkeys | Commensurate recovery assurance, support controls, notifications, and revocation. |

WebAuthn resists phishing by binding credentials to the RP ID/origin, yet it does not inherently protect against XSS on the legitimate origin, post-login session hijacking, weak enrollment, or abused recovery. The entire credential lifecycle must be secured.

## 12. Error Handling and User Experience

Common WebAuthn errors include user cancellation, no matching credential, authenticator lacking UV support, timeouts, device unavailable, unsupported browsers, or server rejection of the assertion. The interface should:

- Clearly inform users they can try another device/key or a registered backup method.
- Avoid error messages that leak account/credential existence.
- Allow cancelling and retrying with a fresh challenge; never reuse expired/consumed transactions.
- Avoid silently falling back to weak passwords if policy requires passkeys/MFA.
- Support accessibility, multiple devices, and conditional UI where appropriate.
- Guide users through secure recovery if they lose all authenticators.

Never expose sensitive technical details from exceptions or assertions to end users. The backend may log standardized reason codes for operations and investigation.

## 13. Practical Lab: Building an Authentication Ceremony for StudyHub

**Context:** StudyHub operates `login.studyhub.example`. Learners can sign in with username + passkey or usernameless conditional UI. Instructors require UV to modify grades. Users can enroll multiple passkeys and backup security keys. The backend stores credential ID, public key, user handle, status, and sessions.

### 13.1. Design Deliverables

1. **Registration diagram:** verify session/enrollment, generate challenge, call `navigator.credentials.create`, verify attestation/registration response per policy, and store public key.
2. **Authentication diagram:** generate challenge and options, call `navigator.credentials.get`, return assertion, and verify server-side.
3. **Policy table:** define which accounts/actions require UP, UV, discoverable credentials, or step-up.
4. **Credential mapping:** define internal account ID, credential ID, public key, and user handle; rules for adding/removing credentials.
5. **Threat model:** analyze replay, origin/RP ID mismatch, XSS, enrollment takeover, recovery, and session fixation.
6. **Test suite:** write cases for success, cancellation, timeout, wrong challenge, wrong origin, invalid signature, missing UV, revoked credential, and transaction replay.

### 13.2. Acceptance Test Matrix

| Case | Expected Result |
| --- | --- |
| Valid assertion from allowed origin | Server verifies and issues a new session per policy. |
| Expired challenge | Reject; do not issue session. |
| Assertion using challenge from another transaction | Reject. |
| `clientDataJSON.type` is not `webauthn.get` | Reject. |
| Origin not in allowlist | Reject. |
| RP ID hash mismatch | Reject. |
| Invalid signature | Reject; log appropriate security event. |
| Non-existent or revoked credential ID | Reject. |
| Policy requires UV, but assertion lacks UV flag | Reject or require policy-compliant method; do not downgrade. |
| Credential belongs to account A, but request targets account B | Reject. |
| Usernameless response has `userHandle` mismatching mapping | Reject. |
| Assertion replayed after already succeeding | Reject because challenge/transaction was consumed. |
| Pre-login session ID retained | Test fails; system must rotate session ID. |
| Sign counter always 0 on synced passkey | Do not automatically reject solely because counter is 0; apply appropriate policy. |
| User cancels prompt or authenticator times out | Do not issue session; allow retrying with a new transaction. |
| XSS sends sensitive request inside a valid session | XSS/CSRF defenses and step-up limit impact; WebAuthn must not be treated as a substitute. |

### 13.3. Self-Assessment Questions

1. How does the authentication ceremony differ from the registration ceremony in purpose and data?
2. Why must challenges be server-generated and single-use?
3. What information do `clientDataJSON` and `authenticatorData` contain?
4. Which boundaries do `rpIdHash` and `origin` protect?
5. How does UP differ from UV? When must the server require UV?
6. Why is a valid signature alone insufficient to grant access?
7. When should `allowCredentials` be used vs. discoverable credentials?
8. Why might the sign counter fail to increment on synced passkeys?
9. Which phase does attestation belong to? Why is it not mandatory in every authentication?
10. How does WebAuthn resist phishing without automatically protecting sessions/recovery?

**Completion criteria:** Learners can explain what data is signed, accurately diagram the flow from request options to assertion verification, identify whether each check runs in the browser or server, and write tests proving assertions with wrong context, wrong credentials, or replay cannot create a session.

## 14. Further Reading

- **W3C Web Authentication (WebAuthn) Level 2/Level 3**: request/response structures, credentials, flags, discoverable credentials, and verification algorithms.
- **FIDO Alliance — Passkeys**: synced passkeys, device-bound credentials, UX, and interoperability.
- **MDN Web Docs — Web Authentication API**: using `navigator.credentials.create()` and `navigator.credentials.get()` in browsers.
- **OWASP Authentication Cheat Sheet and ASVS**: credential management, sessions, enrollment, recovery, and testing.
- **NIST SP 800-63B**: evaluating authenticators, user verification, and assurance levels; check the current revision.

In production implementations, use a maintained server-side WebAuthn library, check exact spec versions, lock down RP ID/origin configuration, and test against target browsers and authenticators. **The authentication ceremony completes only when the RP fully verifies the assertion and issues a policy-compliant session server-side.**
