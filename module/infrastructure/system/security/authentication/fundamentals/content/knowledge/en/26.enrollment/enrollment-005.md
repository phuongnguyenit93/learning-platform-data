# Passkey enrollment — Registering a passkey

## 1. What is passkey enrollment?

**Passkey enrollment** is the process of registering a credential based on a public/private key pair to a user's account, typically via WebAuthn. The authenticator creates a key pair for the specific relying party (RP); the private key stays in the authenticator or passkey syncing environment, while the public key and credential ID are sent to the server for storage. During subsequent logins, the authenticator signs a fresh challenge with the private key, and the server verifies it using the registered public key.

For example: Linh has signed into a banking app using a password and MFA. Linh chooses "Add passkey on this phone". The server generates a random challenge and WebAuthn options, binding the transaction to the current account and session. The browser instructs the phone to create a credential; Linh confirms using biometrics or a device PIN. The server validates the registration result and stores the public key and credential ID. Next time, Linh can sign in with the passkey without typing a password.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, enrollment is the moment a new credential is bound to an identity/account. This is a sensitive operation: if an attacker hijacks a session or tricks a user into adding the attacker's passkey, they can maintain access even after the password is changed. Therefore, passkey registration requires appropriate re-authentication, single-use challenges, origin/RP ID verification, secure credential storage, notifications, and a revocation process.

### Learning objectives

After this lesson, learners can:

- Explain the WebAuthn registration ceremony and the roles of RP, browser, and authenticator.
- Distinguish credential ID, public key, private key, user handle, and attestation.
- Design challenges/options for the credential creation step.
- Verify `clientDataJSON`, `authenticatorData`, origin, RP ID hash, and user verification.
- Choose resident/discoverable credentials, platform/cross-platform authenticators, and attestation according to requirements.
- Store credentials, manage multiple passkeys, sync, and revoke properly.
- Defend against unauthorized registration, replay, CSRF, XSS, and account takeover.

## 2. Passkeys, WebAuthn, and credentials

A passkey is how users leverage public-key cryptographic credentials to sign in. WebAuthn is the standard web API for browsers and authenticators to execute credential creation and authentication ceremonies. CTAP is the communication protocol between a client platform and an external authenticator where applicable.

During registration:

- **Relying Party (RP):** the application/service wishing to enroll a passkey for an account.
- **User:** the account owner confirming the operation.
- **User Agent:** the browser or platform executing WebAuthn.
- **Authenticator:** the component generating and holding the private key, such as a built-in phone/laptop authenticator, security key, or synced passkey platform.
- **RP server:** generates challenges, sends options, verifies results, and stores public keys.

A new credential typically has:

| Component | Meaning |
|---|---|
| Credential ID | Credential identifier used by the RP to look up the corresponding public key; not a private key |
| Public key | Public key stored by the RP to verify assertions on future logins |
| Private key | Secret key held by the authenticator; never sent to the RP |
| User handle | Opaque identifier of the account at the RP, used in WebAuthn |
| RP ID | Scope of the relying party to which the credential is bound |
| Attestation | Optional evidence regarding authenticator origin/properties per policy |
| Sign counter | Signature counter if supported by the authenticator; only a risk-detection signal |

**Each credential is bound to an RP ID.** A phishing site on a different domain cannot ask an authenticator to produce a valid assertion for the real RP merely by copying the UI. This is one reason passkeys resist phishing better than passwords/OTPs.

### Synced passkeys and device-bound passkeys

- **Synced passkey:** a credential that can be securely synchronized across a user's devices via a platform provider's ecosystem. Portability is more convenient, but the trust model also includes the sync account, device protection, and the provider's recovery mechanisms.
- **Device-bound passkey:** a credential bound to a single authenticator/device whose private key is not synchronized under that model. Device management and backups become more critical.

An RP should not infer a credential is "more secure" solely from a `platform` or `cross-platform` label. Evaluate policy, key protection capabilities, user verification, backup signals, and the actual threat model.

## 3. How does the registration ceremony work?

WebAuthn registration typically uses `navigator.credentials.create()` on the client side. The server must initiate a transaction first, then verify the attestation response before saving the credential.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as RP server
    participant A as Authenticator
    U->>B: Select Add passkey
    B->>R: POST /passkeys/registration/options
    R->>R: Verify session, re-authentication, CSRF
    R->>R: Create challenge and expiring transaction
    R-->>B: PublicKeyCredentialCreationOptions
    B->>A: navigator.credentials.create()
    A->>U: Request confirmation / user verification
    U->>A: Confirm via PIN or biometrics
    A-->>B: Credential ID, public key, attestation
    B->>R: POST /passkeys/registration/complete
    R->>R: Verify challenge, origin, RP ID, and attestation
    R->>R: Store public key and credential metadata
    R-->>B: Registration succeeded
    R-->>U: Notify about new passkey
```

### Step 1 — Identify the account and registration intent

The user must generally be signed into the account before adding a passkey. For adding credentials, especially on sensitive accounts, require recent re-authentication or step-up with an already-trusted factor.

The server must derive the account ID from the verified session, never taking an arbitrary account ID from the request body. You may ask the user to confirm a device name or passkey label for easy recognition in the credential management page.

### Step 2 — Create the challenge and registration transaction

The RP server generates a random challenge using a CSPRNG, typically at least 16 bytes of entropy per WebAuthn requirements; practical implementations commonly use 32 bytes. The server stores the challenge along with:

- The account/user handle being registered.
- The session or authentication transaction that initiated the request.
- Permitted RP ID and origin.
- User verification and attestation policies.
- Creation timestamp, expiration timestamp, and used/unused status.
- List of existing credentials to include in `excludeCredentials` when appropriate.

The challenge must be short-lived, bound to the exact account and transaction, and consumed only once. Never accept client-generated challenges or challenges resubmitted by the client that the server did not issue.

### Step 3 — Build PublicKeyCredentialCreationOptions

The server sends options to the browser. Common fields include:

| Field | Meaning |
|---|---|
| `challenge` | Server-generated random challenge |
| `rp.id`, `rp.name` | RP ID and display name |
| `user.id` | Opaque, stable user handle, up to 64 bytes |
| `user.name`, `user.displayName` | Display labels, not secrets |
| `pubKeyCredParams` | List of public key algorithms accepted by the RP |
| `timeout` | Suggested timeout for the client |
| `authenticatorSelection` | Authenticator, resident key, and user verification policy |
| `attestation` | Level of attestation requested by the RP |
| `excludeCredentials` | Existing credential IDs to avoid duplicate registration when supported by the authenticator |
| `extensions` | Optional extensions supported by the RP |

`user.id` should not be an email, phone number, or mutable username. Use an opaque identifier generated and stably managed on the server. The user handle is not a secret credential.

### Step 4 — Browser invokes the authenticator

The browser converts options into WebAuthn-compatible data and calls:

```javascript
const credential = await navigator.credentials.create({
  publicKey: creationOptions
});
```

The authenticator may require user presence (UP) and user verification (UV), such as touching a security key, entering a PIN, or confirming via biometrics. The authenticator creates a key pair for the RP, retains the private key, and returns the credential ID, public key, and attestation object in WebAuthn format.

The private key is **never sent to the RP server**. The browser does not receive the private key for JavaScript application code to store or export.

### Step 5 — Send registration response to the server

The client sends fields from `PublicKeyCredential` such as:

- `id` and `rawId`.
- `type` must be `public-key`.
- `response.clientDataJSON`.
- `response.attestationObject`.
- `response.getTransports()` if supported by the client.
- `clientExtensionResults` if extensions are used.

Binary fields must be properly Base64URL-serialized. The server must not trust client-sent JSON merely because it has the right shape; it must decode and verify using an appropriate server-side WebAuthn library.

### Step 6 — Server verifies and stores the credential

The server verifies the challenge, origin, RP ID hash, flags, public key, algorithm, attestation per policy, and credential ID uniqueness. Only when all required checks pass does the server bind the credential to the account and mark the transaction consumed.

## 4. Fields to choose when creating a credential

### 4.1. RP ID

The RP ID is usually the current domain or an allowed parent domain per WebAuthn rules. The credential is bound to this RP ID. Upon verification, the server checks that `rpIdHash` in authenticator data matches the SHA-256 of the expected RP ID.

Never set RP ID to an uncontrolled domain or a broader domain than necessary. Choosing an overly broad RP ID can expose credential scope across subdomains; choosing too narrow can prevent passkeys from working across hosts of the same application. This decision must be designed before deployment.

### 4.2. User handle

`user.id` is a byte sequence identifying the account within the RP, at most 64 bytes long. Use an opaque, stable value containing no PII. When verifying the response, the user handle must bind to the registering account; never let the client swap account IDs mid-transaction.

### 4.3. Public key credential parameters

`pubKeyCredParams` lists credential types and public key algorithms accepted by the RP. Enable only algorithms supported by your verification library and infrastructure, aligned with cryptographic policy. Do not accept all algorithms merely to maximize compatibility.

### 4.4. User presence and user verification

- **User Presence (UP):** a signal that the user is present/interacting, e.g., touching a security key.
- **User Verification (UV):** the authenticator verifies the user locally, e.g., PIN or biometrics.

UP does not mean UV. If policy requires local user authentication, set `userVerification: "required"` and the server must check the UV flag in authenticator data. Never trust a client claim that the user verified.

### 4.5. Resident/discoverable credentials

A credential can be created in discoverable mode (formerly commonly called resident credential). When enabled, the authenticator can locate the credential by RP ID without the RP sending a list of credential IDs beforehand. This supports username-less flows: the user picks a passkey first and the RP receives the user handle/credential to identify the account.

The `residentKey` option can be `required`, `preferred`, or `discouraged` depending on goals and authenticator capabilities. For login experiences without entering a username, discoverable credentials are usually required. `requireResidentKey` is a legacy compatibility property; new implementations should use `residentKey`.

### 4.6. Authenticator attachment

`authenticatorAttachment` can suggest `platform` or `cross-platform`:

- Platform: built-in authenticator on the device, typically using platform biometrics/PIN.
- Cross-platform: external authenticator such as a security key.

This is an experience filter; attachment should not be treated as sufficient proof that a device meets a specific assurance level. Absent a strict requirement, letting the browser/authenticator choose helps users use synced passkeys or backup devices.

## 5. What is attestation and when is it needed?

Attestation is data sent by the authenticator in the registration response allowing the RP to verify certain information about the authenticator's origin or characteristics, depending on format and policy. It does not prove the user's real-world identity and does not replace checking user presence/verification.

### Common options

| Attestation conveyance | General meaning | When to consider |
|---|---|---|
| `none` | Do not request attestation proof identifying the authenticator; reduces device info collection | Suited for many consumer services and apps not needing model control |
| `indirect` | Client may transform/anonymize attestation depending on capability and policy | Use only when needed and privacy impact is understood |
| `direct` | RP requests direct attestation in a supported format | Environments requiring control over authenticator types |
| `enterprise` | Enterprise attestation per policy and platform support | Enterprise deployments with device management and compliance needs |

Attestation can reveal model, manufacturer, or device identifiers. Request only the necessary attestation level; weigh privacy and compatibility.

If policy requires attestation verification, the server must validate the attestation statement, signature, certificate/chain, and trust metadata per format. Trusted FIDO metadata sources can be used to evaluate authenticators. Never trust a certificate simply because it appears inside `attestationObject`.

For many applications, `attestation: "none"` is a reasonable choice. The RP still fully verifies challenge, origin, RP ID, flags, and public key. Attestation is not a prerequisite for passkey phishing resistance.

## 6. Verifying the registration response on the server

This step decides whether a passkey is allowed to bind to an account. Use a maintained server-side WebAuthn library rather than writing your own CBOR decoder, authenticator data parser, or signature verification logic.

### 6.1. clientDataJSON

After decoding `clientDataJSON`, the server checks:

- `type` is strictly `webauthn.create`.
- `challenge` matches the exact challenge issued by the server for this transaction.
- `origin` exactly matches an allowed origin, including scheme, host, and port per policy.
- `crossOrigin` and `topOrigin`, if present, conform to embedding/cross-origin policy.
- The transaction binds to the right browser session, account, and RP.

Never accept an origin merely because it shares a string suffix with the real domain. Match origins using a standard parser, not loose string checks like `endsWith("example.com")`.

### 6.2. authenticatorData

Authenticator data contains structured binary fields. During registration, key components include:

- `rpIdHash`: SHA-256 of the RP ID.
- Flags: UP, UV, and other flag states.
- `signCount`: counter if provided by the authenticator.
- Attested credential data when the AT flag is set: AAGUID, credential ID, and credential public key.
- Extension data if the ED flag is set.

The server verifies `rpIdHash`, checks UP and UV per policy, the presence of attested credential data, and the public key algorithm. Credential ID and public key must be parsed properly according to the WebAuthn structure.

### 6.3. Attestation object

`attestationObject` is a CBOR structure containing format (`fmt`), authenticator data (`authData`), and attestation statement (`attStmt`). Attestation verification depends on format and RP policy. If `none` is chosen, there is no authenticator identity attestation evidence requiring verification like direct attestation.

### Minimum verification table

| Check | Acceptance condition |
|---|---|
| Transaction | Exists, unexpired, unused, and bound to right session/account |
| Challenge | Exact match to server-stored challenge |
| Type | `webauthn.create` |
| Origin | Within exact allowlist |
| RP ID hash | Matches expected RP ID |
| UP | Present if policy requires user presence |
| UV | Present if policy requires user verification |
| Credential ID | Not duplicated among stored credentials within required scope |
| Public key | Parsed successfully and algorithm permitted |
| Attestation | Verified per conveyance/policy; never trust arbitrary certificates |
| User binding | Bound to authenticated user handle/account, never taking account from client |
| Replay | Transaction/challenge consumed atomically |

The user handle is not returned by the authenticator as a separate field in the registration response. The RP already knows the user handle from the server-generated options; therefore, store it in the registration transaction and bind the new credential to the corresponding account server-side.

### Challenges must be single-use

Do not check the challenge and update its state in two separate operations. Two concurrent requests could both pass the check. Use a database transaction or compare-and-set so only one request consumes the challenge successfully. When saving the credential, consuming the challenge and creating the credential must be consistent; if a partial write fails, never leave an ambiguous registration state.

## 7. Storing the credential after registration

After the verifier confirms a valid response, the RP stores the credential record. Typical data needed:

| Stored field | Purpose |
|---|---|
| Internal account/user ID | Credential owner |
| User handle | Links WebAuthn to the user at the RP |
| Credential ID | Looks up the credential during authentication |
| Credential public key | Verifies future assertions |
| Signature counter | Clone/risk detection signal if supported by authenticator |
| Transports | Communication hint to improve UX |
| AAGUID/attestation metadata | Stored only when needed for policy, support, or audit |
| Backup eligibility/state | Backup/sync capability signals per WebAuthn |
| Created at / last used at | Lifecycle management and user display |
| User-visible label | User-assigned label such as "Personal Phone" |
| Status | Active, revoked, or corresponding administrative state |

The public key need not be kept secret, but its integrity must be protected. Credential ID is not a password; never use it instead of proof-of-possession. Private keys must never be stored at the RP.

### Signature counters and synced passkeys

Some authenticators maintain an incrementing sign counter, helping detect cloned credentials if the counter regresses or behaves unexpectedly. However, many synced passkeys may use a counter of 0 or not guarantee a globally monotonically increasing counter. Therefore:

- Do not reject assertions by default solely because the counter is 0.
- Treat the counter as a risk signal, not absolute proof.
- Combine with backup state, device, session, IP/risk, and behavior.
- Apply different policies by authenticator type and architecture.

### Backup eligibility and backup state

WebAuthn includes flags indicating whether a credential is backup-eligible and currently backed up per authenticator signals. These flags help the RP understand the credential model, yet do not identify the exact sync provider or platform account security level. Use them as policy-supporting metadata, not a sole device identity.

## 8. Managing multiple passkeys and user experience

Users should be able to enroll more than one passkey to avoid losing access when a device breaks or is lost. You can encourage:

- A passkey on a primary phone.
- A passkey on a personal computer.
- A backup security key for privileged accounts or users who need one.

Do not force all users to own the same device type. Support suitable options, guide naming, and allow checking last-used timestamps.

### Passkey management page

The management page can display:

- User-assigned label.
- Registration date.
- Last used timestamp if available.
- Helpful type info like platform/cross-platform or transports, if accurately displayable.
- Active/revoked status.
- Actions to rename or remove credentials after re-authentication.

Do not display raw credential IDs, attestation certificates, or unnecessary detailed device info. Avoid calling IP or user-agent a verified device name.

### Preventing account lockout when deleting passkeys

If a user has only one passkey left and is using it to sign in, deleting the last credential can lock them out. Require re-authentication via an independent factor or recovery process, and consider requiring enrollment of a replacement method before deleting the final credential.

After adding a passkey, send a notification through a verified contact channel. The notification need not contain credential IDs or secrets; it should state the timestamp, change type, and how to report if the user did not perform it.

## 9. Synced passkeys, device-bound credentials, and policy

An RP may need to support multiple passkey types:

| Criterion | Synced passkey | Device-bound credential |
|---|---|---|
| Multi-device usability | Can sync via platform account | Typically tied to one authenticator/device |
| Recovery when losing one device | Can use another synced copy if platform account remains secure | Requires backup credential or recovery |
| Key management | Depends on platform and backup mechanism | Depends on device/security key |
| Privacy/attestation | May limit identification of specific devices | Some enterprise models may use attestation for control |
| Operations | Convenient for general users | Can suit device or privilege policies |

Do not rely solely on attestation to force every user onto one manufacturer without clear justification. If an organization requires managed devices, combine attestation/metadata with device management, IdP policy, and endpoint controls.

### Enterprise passkey enrollment

For administrative accounts or sensitive data, policy may require:

- Re-authentication with an existing factor before registration.
- Mandatory user verification.
- Passkeys or security keys meeting organizational criteria.
- Attestation/metadata checks if approved devices are required.
- Additional approval for credential changes on privileged accounts.
- Notifications and immutable audits.
- At least one controlled backup method.

## 10. Risks during enrollment

### 10.1. Attacker enrolls their passkey on a victim's account

If an attacker hijacks a session, they can call the registration endpoint and add a public key they control. Afterward, even if the victim changes their password, the attacker retains their own credential.

Controls:

- Require re-authentication/step-up before enrollment.
- Bind the challenge to the verified account and session.
- CSRF protection on options/complete endpoints.
- Immediate notification via an independent channel.
- Credential management page and revocation capability.
- For privileged accounts, require approval or a policy-based delay.

### 10.2. CSRF and session swapping

An attacker may try to make the victim's browser submit a registration request in an unintended session context or bind a response to another account. Protect endpoints with CSRF tokens/appropriate Origin policies, `SameSite` cookies, server-side transactions, and account/session binding.

### 10.3. XSS and malicious scripts

XSS within the RP origin can manipulate the UI and invoke APIs using the user's session. Although JavaScript cannot read the private key, malicious scripts can initiate enrollment and trick the user into confirming. Defend against XSS, protect sessions, require re-authentication, and clearly display credential-addition operations.

### 10.4. Replay or transaction substitution

Replayed, expired, or cross-account challenges can create misbound credentials. Use random challenges, short TTLs, one-time consumption, transaction binding, and account/session verification at both options and complete steps.

### 10.5. Weak origin/RP ID validation

Matching origins via suffix strings or accepting arbitrary wildcards can allow an unauthorized origin to register credentials. Use an exact origin allowlist and a fixed RP ID per server configuration.

### 10.6. Over-trusting attestation

Attestation helps evaluate an authenticator per policy but does not prove the registrant is the account owner. Never skip session authentication or user verification just because an attestation chain is valid.

### 10.7. Excessive credential registration

Attackers or scripts may create numerous passkeys to clutter the management page or expand access surfaces. Rate-limit frequency, cap credential counts per policy, audit, and require step-up for bulk additions/removals.

## 11. Browser JavaScript example for creating a passkey

The following example illustrates how the browser receives options from the server and calls WebAuthn. The server must generate options and verify responses as described above; never trust options or responses merely because the browser sent them.

```javascript
function base64urlToBuffer(value) {
  const padded = value.replace(/-/g, "+").replace(/_/g, "/")
    .padEnd(Math.ceil(value.length / 4) * 4, "=");
  const binary = atob(padded);
  return Uint8Array.from(binary, ch => ch.charCodeAt(0)).buffer;
}

function bufferToBase64url(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-")
    .replace(/\//g, "_").replace(/=+$/g, "");
}

async function enrollPasskey() {
  const optionsResponse = await fetch("/passkeys/registration/options", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": readCsrfToken()
    },
    body: JSON.stringify({})
  });
  if (!optionsResponse.ok) throw new Error("Failed to create registration options");

  const options = await optionsResponse.json();
  options.challenge = base64urlToBuffer(options.challenge);
  options.user.id = base64urlToBuffer(options.user.id);
  options.excludeCredentials = (options.excludeCredentials ?? []).map(item => ({
    ...item,
    id: base64urlToBuffer(item.id)
  }));

  const credential = await navigator.credentials.create({
    publicKey: options
  });
  if (!credential) throw new Error("User cancelled registration");

  const response = {
    id: credential.id,
    rawId: bufferToBase64url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bufferToBase64url(credential.response.clientDataJSON),
      attestationObject: bufferToBase64url(credential.response.attestationObject),
      transports: credential.response.getTransports
        ? credential.response.getTransports()
        : []
    },
    clientExtensionResults: credential.getClientExtensionResults()
  };

  const completeResponse = await fetch("/passkeys/registration/complete", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": readCsrfToken()
    },
    body: JSON.stringify(response)
  });
  if (!completeResponse.ok) throw new Error("Server rejected passkey");
  return completeResponse.json();
}
```

This example assumes the server returns `challenge` and user ID in Base64URL. Handle browser/platform errors, timeouts, user cancellations, unsupported authenticators, and invalid responses. `readCsrfToken()` is an application-provided function supplying the CSRF token; do not omit CSRF protection to simplify examples.

## 12. Java example modeling credential storage

The following example outlines backend records and service boundaries. Actual WebAuthn verification should be delegated to a dedicated, tested library:

```java
import java.time.Instant;

enum PasskeyStatus {
    ACTIVE, REVOKED
}

record PasskeyCredential(
    String accountId,
    String credentialId,
    byte[] publicKeyCose,
    byte[] userHandle,
    long signatureCounter,
    String aaguid,
    boolean backupEligible,
    boolean backedUp,
    Instant createdAt,
    Instant lastUsedAt,
    PasskeyStatus status
) {}

interface WebAuthnRegistrationVerifier {
    VerifiedRegistration verify(
        RegistrationTransaction transaction,
        RegistrationResponse response
    );
}

record RegistrationTransaction(
    String transactionId,
    String accountId,
    byte[] userHandle,
    byte[] challenge,
    String expectedOrigin,
    String expectedRpId,
    boolean userVerificationRequired,
    Instant expiresAt
) {}

record RegistrationResponse(
    String credentialId,
    byte[] clientDataJson,
    byte[] attestationObject
) {}

record VerifiedRegistration(
    String credentialId,
    byte[] publicKeyCose,
    long signatureCounter,
    String aaguid,
    boolean backupEligible,
    boolean backedUp
) {}

interface RegistrationStore {
    RegistrationTransaction findPending(String transactionId);
    boolean consumeOnce(String transactionId, Instant now);
    boolean credentialExists(String credentialId);
    void save(PasskeyCredential credential);
}

final class PasskeyEnrollmentService {
    private final WebAuthnRegistrationVerifier verifier;
    private final RegistrationStore store;

    PasskeyEnrollmentService(WebAuthnRegistrationVerifier verifier,
                             RegistrationStore store) {
        this.verifier = verifier;
        this.store = store;
    }

    boolean complete(String transactionId,
                     RegistrationResponse response,
                     Instant now) {
        RegistrationTransaction tx = store.findPending(transactionId);
        if (tx == null || tx.expiresAt() == null
                || !now.isBefore(tx.expiresAt())) {
            return false;
        }

        // Verifier checks challenge, origin, RP ID, flags,
        // public key, attestation, and user binding per policy.
        VerifiedRegistration verified = verifier.verify(tx, response);
        if (verified == null
                || store.credentialExists(verified.credentialId())) {
            return false;
        }

        // In production: consumeOnce and save must be in the same transaction
        // or equivalent atomic mechanism to prevent replay/race conditions.
        if (!store.consumeOnce(transactionId, now)) return false;

        PasskeyCredential credential = new PasskeyCredential(
            tx.accountId(),
            verified.credentialId(),
            verified.publicKeyCose(),
            tx.userHandle(),
            verified.signatureCounter(),
            verified.aaguid(),
            verified.backupEligible(),
            verified.backedUp(),
            now,
            null,
            PasskeyStatus.ACTIVE
        );
        store.save(credential);
        return true;
    }
}
```

This is an architectural model, not a complete implementation:

- `WebAuthnRegistrationVerifier` must conform strictly to the WebAuthn specification using a trusted library; never write custom CBOR parsing or attestation verification via illustrative code.
- `RegistrationTransaction` must be looked up from the current session/account; never allow the client to pick an account ID.
- The user handle comes from the server-side transaction used to build options; do not assume the registration response includes the user handle.
- `consumeOnce` and `save` belong in one database transaction or idempotent/atomic workflow; the interface separates them here solely to illustrate responsibilities.
- The verifier must cross-check the credential ID inside attested credential data against `rawId`/client-sent credential ID; never trust a single ID field alone.
- Credential ID uniqueness must be checked within RP scope and enforced with a database constraint.
- Protect the integrity of the public key, user handle, and credential status; private keys do not exist in the record.
- Store only minimal necessary metadata; avoid collecting AAGUID/attestation without a clear purpose.

## 13. Recovery and passkey lifecycle

Enrollment is only the first step. Systems must support credential management throughout the lifecycle:

1. Enroll a passkey after sufficiently strong authentication.
2. Display passkeys in the management page.
3. Allow renaming and viewing necessary usage info.
4. Require re-authentication before deleting or modifying credentials.
5. Revoke lost, suspected compromised, or untrusted-device passkeys.
6. Send notifications when credentials are added/removed.
7. Maintain independent recovery methods and guide users to enroll backup passkeys.

If a passkey is lost, users must rely on another passkey, recovery codes, or a designed account recovery workflow. Never automatically disable MFA merely because a user reports a lost device. After recovery, review old sessions/tokens, lost credentials, and contact channels.

### Removing the last credential

Before deleting the final passkey:

- Check that the user recently re-authenticated with sufficiently strong proof.
- Warn if the account will have no remaining passkeys.
- Require enrolling an alternative method or confirming a working recovery path.
- Log an audit event and send a notification.
- Never allow a request without a valid session to delete another account's credentials.

## 14. Testing passkey enrollment

| Test case | Expected result |
|---|---|
| Valid challenge, valid origin, valid RP ID | Registration succeeds |
| Wrong or expired challenge | Rejected |
| Already-used challenge | Rejected |
| Two concurrent requests using the same transaction | Only one succeeds |
| `clientDataJSON.type` is not `webauthn.create` | Rejected |
| Origin outside allowlist | Rejected |
| RP ID hash mismatch | Rejected |
| UV required but UV flag absent | Rejected |
| Credential ID already exists | Rejected or handled as duplicate per policy, never overwritten |
| Disallowed public key algorithm | Rejected |
| Attestation fails mandatory policy | Rejected |
| Response belongs to a different transaction/account | Rejected |
| Invalid CSRF token/Origin | Endpoint rejects |
| User cancels authenticator prompt | No credential created |
| Enrolling new passkey on stale session | Re-authentication required |
| Deleting last passkey with no recovery left | Blocked or requires setting up an alternative method |
| Revoked credential | No longer accepted at login |

### Auditing and monitoring

Log account ID, transaction ID, timestamp, result, operation type, user-assigned label, and necessary metadata. Never log private keys (which are never sent), replayable sensitive challenges/tokens, full attestation objects, or biometric/PIN data.

Monitor enrollment failure rates, new credentials per account, registrations immediately following recovery or anomalous logins, bursts of credentials added quickly, and changes unrecognized by users.

## 15. Implementation checklist

- [ ] Allow enrollment only from an authenticated session/account.
- [ ] Require appropriate re-authentication/step-up before adding credentials.
- [ ] Use CSPRNG challenges that are short-lived, bound to transaction/account/session, and single-use.
- [ ] Source RP ID and origin from server configuration, never from the client.
- [ ] Keep user handles opaque, stable, and free of PII.
- [ ] Allow only supported public key algorithms.
- [ ] Select user verification/resident key/attachment based on UX and policy.
- [ ] Have the server verify type, challenge, origin, RP ID hash, UP/UV, and credential public key.
- [ ] Request attestation only with clear purpose and verify per trust policy.
- [ ] Enforce a uniqueness constraint on credential ID; store public key and minimal metadata.
- [ ] Never store or transmit private keys, PINs, or biometric data to the RP.
- [ ] Enforce CSRF protection, XSS defenses, rate limits, and auditing.
- [ ] Support multiple passkeys, recovery, revocation, and change notifications.
- [ ] Test replay, race conditions, origin mismatch, RP ID mismatch, and unauthorized enrollment.

## 16. Summary

Passkey enrollment is a WebAuthn ceremony that creates a public/private key credential and binds the public key to an account at the RP. The server issues a challenge and options; the browser calls the authenticator; the authenticator creates the credential and returns an attestation response; the server verifies transaction, challenge, origin, RP ID, flags, public key, and attestation per policy before storing the credential.

**The private key stays in the authenticator; the RP stores only the credential ID and public key along with necessary metadata.** Passkey registration is an account security change and therefore requires re-authentication, CSRF/replay protection, binding to the right account/session, notifications, and recovery/revocation workflows. When the full lifecycle is well managed, passkeys deliver phishing-resistant login while keeping credential control with the right subject and relying party.
