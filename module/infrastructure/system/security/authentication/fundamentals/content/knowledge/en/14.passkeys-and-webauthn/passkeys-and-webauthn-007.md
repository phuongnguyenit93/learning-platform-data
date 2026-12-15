# Resident Keys

In WebAuthn, a **resident key** is the legacy name for a credential type that an authenticator can store and locate by relying party (RP) without the application sending a specific credential ID beforehand. The current term in WebAuthn is **discoverable credential**. This storage mode enables sign-in experiences without typing a username first: the browser asks the authenticator to find credentials matching the website, and the user selects an account or registered method.

Resident keys are an important concept in **Passkeys and WebAuthn**. They explain how passkeys support account-picker logins, username-less flows, and credential suggestion UIs, while also affecting enrollment, authenticator capacity, privacy, passkey syncing, and account recovery.

Key point upfront: **resident key does not mean the private key is stored on the server**. The authenticator or credential manager holds the credential and uses the private key; the relying party stores the credential ID, public key, and account-linking info to verify signatures.

## 1. What Is a Resident Key?

A WebAuthn credential is typically created during registration (*registration/credential creation*). The authenticator generates a key pair for an RP:

- **Private key:** held by the authenticator and used to sign authentication data. In a secure design, the web application never receives the private key.
- **Public key:** received by the RP upon registration and stored to verify signatures during subsequent logins.
- **Credential ID:** credential identifier sent in assertions so the RP can look up the matching public-key record.
- **User handle:** opaque identifier assigned by the RP to an account, used to associate credentials with users in discoverable flows.

Main distinction between the two credential types:

| Credential Type | How the Authenticator Finds the Credential | Typical Login Flow |
| --- | --- | --- |
| **Non-discoverable credential** (formerly often called non-resident) | RP/client supplies a list of permitted credential IDs; authenticator uses that list to find the matching credential. | User enters username first; server looks up user's credential IDs and passes them in `allowCredentials`. |
| **Discoverable credential** (resident key) | Authenticator can locate matching credentials using the RP ID without the RP sending credential IDs upfront. | RP can omit the credential ID list; authenticator/browser displays matching accounts for the user to choose. |

In practice, the term "resident key" still appears in configurations and older documentation. When reading modern WebAuthn, understand `residentKey` as the option requesting the ability to create a **discoverable credential**.

### 1.1. "Resident" Does Not Mean Stored on the Server

When someone registers a passkey for `learn.example.org`, the credential is generated and stored inside the appropriate authenticator or credential manager. The server receives the credential ID and public key for storage:

```text
Authenticator / credential manager
    - Private key (protected and used here)
    - Credential ID and credential metadata
    - Binding of credential to RP ID and user handle

Relying party (server)
    - Credential ID
    - Public key
    - Linked user identity / account
    - User handle and required metadata
    - Status, creation time, and last used time
```

Thus, **resident key refers to storing and discovering credentials at the authenticator**, not a private key sent to the server. The server never needs to store private keys to verify assertions.

### 1.2. Credentials Can Be Device-Bound or Synced

Discoverable credentials can live inside a device-bound authenticator or be synced across devices by a credential manager. These two properties must be separated:

- **Discoverability:** whether the authenticator can find credentials by RP ID without the RP sending credential IDs beforehand.
- **Backup eligibility / syncability:** whether the credential is permitted to be backed up or synced under a supporting ecosystem.
- **Backup state:** status indicating whether the credential has been backed up by the corresponding mechanism.

A discoverable credential is not automatically syncable; a syncable passkey still must be used within the right RP context. Backup flags in WebAuthn authenticator data can supply relevant signals, but the RP must interpret them per the specification and applicable policy. Never assume a "resident key" always resides on a single physical device.

## 2. Why Are Resident Keys Needed?

### 2.1. Supporting Sign-In Without Entering a Username First

With non-discoverable credentials, the server normally needs to know the account first to find credential IDs. The user types a username/email, the server returns permitted credential IDs, and the browser calls the authenticator.

With discoverable credentials, the RP can initiate authentication without knowing the account upfront. The authenticator locates credentials belonging to the RP, and the user picks an account. This is the foundation of **username-less authentication**.

For example, a user visits `learn.example.org`, clicks "Sign in with passkey", and the browser displays passkeys registered for that site. The user selects an account; the authenticator signs the challenge, and the server receives and verifies the assertion.

### 2.2. Reducing Reliance on Usernames and Passwords

When using discoverable passkeys, users do not have to remember usernames or type passwords to start signing in. This experience can reduce:

- Password phishing and password reuse.
- Username typos or picking the wrong account.
- The need to store password verifiers and handle password resets in passkey-only flows.
- OTP-relaying risks present in some traditional sign-in flows.

Resident keys do not eliminate all risks by themselves. Users can still be deceived via recovery flows, device compromise, unauthorized credential enrollment, or stolen sessions. The server must still verify origin, RP ID, challenge, signature, account status, and access permissions.

### 2.3. Enabling an Account Picker Experience

The authenticator can present a list of credentials matching the RP for the user to choose from. Display names and account names help users recognize credentials, yet these are **UI metadata**, not authentication proof.

The server must rely on the registered credential ID, user handle, and public key. Never grant privileges simply because the user selected an entry showing `displayName=Administrator` or a trustworthy-looking email.

## 3. Registering a Discoverable Credential

In WebAuthn, the RP sends `PublicKeyCredentialCreationOptions` to the browser. The `authenticatorSelection.residentKey` property governs the discoverability requirement.

Common values:

| Value | Meaning |
| --- | --- |
| `required` | RP requires the authenticator to create a discoverable credential. If it cannot satisfy this, credential creation must fail. |
| `preferred` | RP prefers a discoverable credential; the authenticator may create another credential type if unsupported. |
| `discouraged` | RP does not require a discoverable credential; useful to avoid consuming credential storage slots on authenticators. |

The legacy `requireResidentKey` field may still appear in code for compatibility; when using modern `residentKey`, follow your WebAuthn library and spec version. Never configure conflicting values for the two fields.

### 3.1. Registration Options Example

Abbreviated JSON illustrating intent, not full production options:

```json
{
  "challenge": "random-server-challenge",
  "rp": {
    "id": "learn.example.org",
    "name": "Learning Platform"
  },
  "user": {
    "id": "opaque-user-handle",
    "name": "mai@example.org",
    "displayName": "Mai Nguyen"
  },
  "pubKeyCredParams": [
    { "type": "public-key", "alg": -7 },
    { "type": "public-key", "alg": -257 }
  ],
  "authenticatorSelection": {
    "residentKey": "required",
    "userVerification": "preferred"
  },
  "timeout": 60000,
  "attestation": "none"
}
```

Meaning of relevant fields:

- `rp.id`: RP ID to which the credential is bound. This value must match the domain and relying party configuration.
- `user.id`: opaque user handle issued by the server. This is a stable value for linking credentials, not a mutable email or personal data.
- `user.name` and `displayName`: display hints helping users identify credentials on the authenticator. Never use them as authorization keys.
- `residentKey: required`: requires the credential to be discoverable.
- `userVerification`: policy requiring the authenticator to verify the user, such as via device PIN or biometrics. This is independent from resident key settings.
- `challenge`: random server-generated value, time-limited and consumed once.

WebAuthn specifies the user handle as an opaque identifier up to 64 bytes. The RP should generate random/meaningless values, keep stable links to accounts, and avoid using email addresses or usernames directly.

### 3.2. Registration Flow

```mermaid
sequenceDiagram
    participant U as User
    participant R as Relying Party
    participant B as Browser
    participant A as Authenticator
    U->>R: Sign in to account and request to add passkey
    R->>R: Resolve user handle, generate challenge
    R-->>B: Creation options, residentKey=required
    B->>A: Request credential creation for RP ID
    A->>A: Create keys and store discoverable credential
    A-->>B: Attestation/credential response
    B->>R: Submit registration response
    R->>R: Verify challenge, origin, RP ID, data, and user
    R->>R: Store credential ID + public key + user handle
    R-->>U: Confirm passkey registered
```

The server must validate the response per WebAuthn and bind it to the initial registration session. At minimum, verify an unused challenge, valid origin, RP ID hash, authenticator data, valid algorithm/credential, and user verification/attestation policies if required. Activate the credential only after verification succeeds.

### 3.3. Enrollment Must Be Protected

Adding a new passkey can grant someone login access to an account. Therefore:

- Determine the account from an authenticated session and verify account status.
- For sensitive accounts, require re-authentication or step-up with an existing method before adding credentials.
- Never accept a client-declared `user.id`, tenant, or target account without verification.
- Clearly display newly added devices/methods, send notifications, and write audit logs.
- Allow revoking new credentials if the user reports they did not perform the action.
- When registration fails to meet `residentKey=required`, never silently save a non-discoverable credential as if the requirement was satisfied.

## 4. Signing In with a Discoverable Credential

### 4.1. No Need to Send Credential IDs Upfront

For a username-less flow, the RP generates a fresh challenge and sends `PublicKeyCredentialRequestOptions`. To let the authenticator discover credentials on its own, `allowCredentials` is typically omitted or an empty array. If the RP sends specific credential IDs, it restricts permitted credentials instead of letting the authenticator discover all matching ones.

Example:

```json
{
  "challenge": "fresh-random-challenge",
  "rpId": "learn.example.org",
  "allowCredentials": [],
  "userVerification": "required",
  "timeout": 60000
}
```

The authenticator finds credentials matching the RP ID and can display an account list. Once the user picks one, it signs the authentication data with the matching private key. The response carries the credential ID and potentially a user handle; the RP uses the credential ID to look up the stored public key.

### 4.2. Usernameless Authentication Flow

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant R as Relying Party
    U->>R: Choose sign in with passkey
    R->>R: Generate fresh challenge, no user pre-selected
    R-->>B: Request options with empty allowCredentials
    B->>A: Find credentials for RP ID
    A-->>B: Account picker / matching credentials
    U->>A: Select passkey and verify locally if needed
    A-->>B: Assertion with credential ID, signature, userHandle if any
    B->>R: Submit assertion
    R->>R: Look up credential ID, verify signature and context
    R->>R: Identify user, check status and permissions
    R-->>U: Create session or reject
```

### 4.3. How Does the Server Identify the User?

In a discoverable flow, the server may not know the account before receiving the assertion. Typical sequence:

1. Look up the registered credential by the received `credentialId`.
2. Retrieve the stored public key, RP/account mapping, and user handle.
3. Verify challenge, origin, RP ID hash, signature, expiration, and user verification flags per policy.
4. If the response includes `userHandle`, verify it matches the user handle bound to that credential; prevent mixing user A's credential with user B's handle.
5. Load the user identity/account from the internal mapping; verify tenant, active status, lock policies, and login conditions.
6. Only after every check passes, create the session/principal.

`userHandle` may be null in some non-discoverable responses or other flows; for discoverable credentials, the RP should handle it per WebAuthn and its own registration data. **The credential ID and stored public key are the primary verification basis**, while the user handle assists account linkage in discoverable flows.

### 4.4. Server-Side Pseudocode

```text
beginPasswordlessLogin():
    challenge = secureRandomChallenge()
    storePendingChallenge(challenge, shortExpiry, singleUse)
    return {
        challenge,
        rpId: configuredRpId,
        allowCredentials: [],
        userVerification: "required"
    }

finishPasswordlessLogin(assertion):
    pending = consumePendingChallenge(assertion.challengeContext)
    require pending exists and is not expired

    credential = findCredentialById(assertion.credentialId)
    require credential exists and credential.status == "active"

    verifyWebAuthnAssertion(
        assertion,
        publicKey = credential.publicKey,
        expectedChallenge = pending.challenge,
        expectedOrigin = configuredOrigins,
        expectedRpId = configuredRpId,
        requireUserVerification = true
    )

    if assertion.userHandle is present:
        require constantTimeEqual(assertion.userHandle, credential.userHandle)

    user = loadUserIdentity(credential.userIdentityId)
    require user.status == "active"
    require tenantAndAccountPolicyAllows(user, credential)

    return createScopedSession(user)
```

This is pseudocode illustrating the flow, not a substitute for a vetted WebAuthn library. Challenges must be tied to login transactions and consumed once; never just compare a client-supplied challenge string without server state.

## 5. Conditional UI and Passkey Autofill Suggestions

A common experience is visiting a sign-in page, focusing the username input, and seeing passkeys suggested directly in the autofill UI. Browsers can execute **conditional mediation**: a WebAuthn request starts conditionally and surfaces credentials only when the user interacts with the relevant field.

This smooths out the login flow:

1. The page renders a username/email input and a sign-in button.
2. The browser starts a conditional WebAuthn request if the environment supports it.
3. Passkeys matching the RP appear as suggestions in the UI.
4. The user picks a credential; the browser/authenticator runs the ceremony.
5. The server verifies the assertion and creates a session.

Conditional UI is a **presentation and initiation pattern**, not a distinct credential type. It still relies on discoverable credentials so the browser can suggest passkeys without the RP knowing credential IDs in advance.

Conceptual JavaScript example (error handling and browser feature detection must be added in real apps):

```javascript
const options = await fetch("/webauthn/authentication-options")
  .then(response => response.json());

const assertion = await navigator.credentials.get({
  publicKey: options,
  mediation: "conditional"
});

if (assertion) {
  await fetch("/webauthn/authentication-result", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: serializeAssertion(assertion)
  });
}
```

The page can annotate the username input with `autocomplete="username webauthn"` per browser guidance. The application must handle cases where the user ignores suggestions, the browser lacks conditional mediation support, no credential exists, or the user cancels. Always maintain policy-compliant alternative login paths; never silently downgrade assurance without notice.

## 6. Capacity and Lifecycle of Resident Credentials

Discoverable credentials must be stored by the authenticator/credential manager to be discoverable. Some hardware authenticators have a **limit on discoverable credentials** or resource constraints; synced credential managers manage capacity differently.

### 6.1. Capacity and Enrollment Errors

When storage is full or an authenticator does not support resident credentials, `residentKey=required` can fail. The application should:

- Display a clear error and suggest trying another authenticator if policy allows.
- Never treat creating a non-discoverable credential as success when the RP strictly required a discoverable one.
- Never silently downgrade from `required` to `preferred` without an explicit UX and assurance decision.
- Allow managing registered passkeys at the account level while guiding users on managing credentials inside their authenticator ecosystem.
- Check sync/backup capabilities per policy; never assume infinite storage on every authenticator.

### 6.2. Where Should Credentials Be Deleted?

There are two management sides:

- **RP/server:** can disable or remove the credential ID/public key record from the account. Subsequent assertions will no longer be accepted by the server.
- **Authenticator/credential manager:** may require deleting the passkey from the device or sync ecosystem. Deleting the server record does not automatically remove credential copies on all devices.

Deleting a credential only on a device without disabling it on the server leaves synced or backed-up copies usable. Deleting only on the server leaves the credential inside the authenticator, though it will fail to log into the RP since the server no longer accepts its public key/mapping.

Revocation flows should clearly indicate which credential was revoked, review sessions spawned from that credential, and guide users on removing the passkey from their authenticator/credential manager if needed.

### 6.3. Replacing Devices or Losing Passkeys

- If the passkey is syncable, the user may recover it through the sync ecosystem; reliability also depends on sync account protection and provider recovery.
- If the passkey is device-bound, losing the device may require a backup passkey or a proofed recovery workflow.
- Support multiple valid passkeys per policy to lower single-point-of-failure lockout risk.
- Adding a new passkey must require re-authentication or a commensurate recovery process, notifications, and auditing.
- When device compromise is suspected, revoke affected credentials and sessions per policy.

**Recovery must never become a weaker bypass than passkey login.** If accessing an easily compromised email account is enough to add a new passkey, an attacker can negate all phishing-resistance benefits of WebAuthn.

## 7. Privacy and Trust Boundaries

Discoverable credentials make account selection convenient, yet require careful consideration of data and access:

### 7.1. User Handle Data

`user.id` in WebAuthn registration is the user handle stored by the authenticator alongside the credential. Use an opaque identifier containing no email, phone number, real name, or employee ID. The user handle is stable within the RP scope and should not be arbitrarily shared across services.

The `name` and `displayName` fields can appear in account pickers. They are not secrets and may be saved on authenticators; supply only minimal necessary values, update them when appropriate, and keep sensitive data out of them.

### 7.2. Authenticator, Browser, RP, and Sync Provider Boundaries

```mermaid
flowchart LR
    U["User / device lock"] --> A["Authenticator or credential manager"]
    A <-->|"Credential and signing ops"| B["Browser / client"]
    B <-->|"Challenge and assertion"| R["Relying Party"]
    A <-->|"Backup / sync if supported"| S["Sync provider"]
    R --> D[("Credential ID + public key + user mapping")]
```

- **Authenticator/credential manager:** protects private keys, selects credentials, enforces user presence/verification, and may manage backups.
- **Browser/client:** binds operations to origin/RP ID and relays ceremonies; the application must never trust arbitrary client-sent data.
- **Relying party:** creates challenges, verifies responses, stores public keys, and decides account/session state.
- **Sync provider:** may synchronize credentials; introduces an additional trust domain with its own protection and recovery policies.

The RP does not gain private keys simply because a credential is discoverable. However, exposing user handles or excess metadata can impact privacy. Never use a user handle as a global tracking ID across multiple websites.

### 7.3. Account Enumeration

A username-less flow does not mean the server should return detailed messages revealing whether accounts or credentials exist. When a credential is invalid, an account is locked, or the user cancels, messages must balance UX with account enumeration risks. Apply rate limits, proper logging, and responses that do not leak unnecessary sensitive details.

## 8. Relying Party Data Model

A credential table may store the following conceptual fields (abbreviated SQL example):

```sql
CREATE TABLE webauthn_credentials (
    credential_id       BYTEA PRIMARY KEY,
    user_identity_id    UUID NOT NULL,
    user_handle         BYTEA NOT NULL,
    public_key          BYTEA NOT NULL,
    rp_id               TEXT NOT NULL,
    status              TEXT NOT NULL
                        CHECK (status IN ('active', 'revoked')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_used_at        TIMESTAMPTZ
);
```

A production schema may also need tenant, authenticator type, transports, AAGUID if justified, backup eligibility/state, sign counter, metadata, audit columns, and account relationships. Never store private keys.

Considerations:

- `credential_id` must be stored accurately as a byte sequence; never arbitrarily lowercase or normalize it as text.
- `user_handle` links the credential to the account and must remain stable; verify returned values when present.
- `rp_id` and origin are determined by RP configuration, never taken from client requests to establish trust.
- `public_key` verifies assertions; update only via verified credential rotation/registration workflows.
- `status` enables server-side revocation without waiting for the authenticator to delete its copy.
- If an account is suspended, the server must still reject sign-in even if the credential signature is valid.

## 9. Common Design Mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Thinking resident key means private key is stored on the server | Misdesigning key storage, increasing secret exposure risk. | Authenticator holds private key; RP stores public key and credential mapping. |
| Using email as `user.id` | Email changes/reassignments break links and leak PII. | Generate an opaque, stable user handle. |
| Setting `residentKey=preferred` yet assuming every credential is discoverable | Username-less login fails for non-discoverable credentials. | Use `required` when discoverable is mandatory; check capabilities/outcomes. |
| Sending a full `allowCredentials` list while expecting the authenticator to discover accounts | Restricts credentials before authenticator discovery runs. | Pass empty/omitted `allowCredentials` for discoverable username-less flows. |
| Trusting `displayName` or email from account picker to grant privileges | UI metadata treated as identity proof. | Look up credential ID, verify signature and server-side user handle/mapping. |
| Not checking `userHandle` when present in response | Potential misbinding if data is inconsistent. | Check stored credential ↔ user handle mapping. |
| Skipping challenge, origin, or RP ID checks | Assertions can be replayed or misused across sites/contexts. | Verify the full WebAuthn ceremony. |
| Assuming all passkeys are device-bound | Misjudging backup/sync and revocation scope. | Separate discoverability, backup eligibility/state, and sync policy. |
| Deleting passkey only on the device | Synced copies or server mappings remain valid. | Revoke credential at the RP; instruct deletion in authenticator/credential manager. |
| Email-only recovery | Mailbox compromise lets attacker attach new passkey. | Recovery with verification, notifications, audit, and step-up. |
| Failing to check suspended accounts | Valid credentials sign into disabled accounts. | Check account/tenant status after verifying assertion. |

## 10. Practical Scenario: Implementing Usernameless Login for a Learning Platform

**Context:** The platform `learn.example.org` currently uses email + password. The dev team wants to add a "Sign in with passkey" button so users can choose an account without typing their email first.

**Design requirements:**

1. During enrollment, the server identifies the authenticated account, creates an opaque user handle, and generates a fresh challenge.
2. Send creation options with `rp.id=learn.example.org`, `residentKey=required`, and `userVerification` per policy.
3. Verify the registration response and store credential ID, public key, user handle, RP mapping, and status.
4. For username-less login, generate a fresh challenge and request with `allowCredentials=[]`.
5. Authenticator discovers credentials for the RP and the user picks a passkey.
6. Server looks up credential ID, verifies challenge/origin/RP ID/signature/UV, and checks `userHandle` if present.
7. Load account, check tenant and active status, and only then create a session.
8. When a user loses a passkey, use a backup method or verified recovery; revoke the old credential and notify.

**Design questions to answer:**

- If an authenticator does not support discoverable credentials, should passkey registration succeed? If username-less login is a hard requirement, registration must report non-compliance instead of pretending to succeed.
- If a user has three passkeys across three devices, does the server store three separate credentials linked to the same user identity? Typically yes; each credential tracks its own status and usage timestamps.
- If a passkey syncs to a new device, does the server need to register a new credential? Depends on the credential manager's sync mechanism; do not infer from device changes. The server still verifies every assertion.
- If an account is locked after the passkey signs successfully, should a session be created? No. Account status and permission checks remain mandatory after authentication.
- If a user changes their email address, should `userHandle` change? Typically no; email is an attribute, while user handle is a stable binding identifier.

## 11. Resident Key Implementation Checklist

- [ ] Understand resident keys are discoverable credentials; do not confuse with server-side private key storage.
- [ ] Select appropriate `residentKey`: `required` for mandatory username-less, `preferred` with intentional fallback, `discouraged` when discoverability is unneeded.
- [ ] Generate opaque, stable user handles free of emails or personal data, adhering to WebAuthn limits.
- [ ] Bind credentials to the right RP ID and origin; generate random, short-lived, single-use challenges.
- [ ] Verify registration responses completely before saving public keys and activating credentials.
- [ ] Protect enrollment with authenticated sessions/accounts and step-up when needed.
- [ ] Use `allowCredentials=[]` for username-less discovery; understand the effect of passing specific IDs.
- [ ] On assertion receipt, look up credential ID, verify signature, challenge, origin, RP ID, and UV per policy.
- [ ] Check `userHandle` against stored mapping when present in the response.
- [ ] Separate discoverability from backup eligibility/state and device-bound/syncable properties.
- [ ] Handle full authenticators, unsupported capabilities, user cancellation, and unavailable conditional UI.
- [ ] Manage multiple passkeys, server-side revocation, authenticator removal, and secure recovery.
- [ ] Never grant permissions based on `displayName`/email in an account picker.
- [ ] Check identity/account/tenant status and authorization before creating a session.
- [ ] Test replay, wrong origin/RP ID, non-existent credentials, mismatched `userHandle`, and suspended accounts.

## 12. Self-Check Questions

**1. What are resident keys currently called in WebAuthn?**  
Discoverable credentials: authenticators can locate credentials by RP ID without the RP sending specific credential IDs upfront.

**2. Where is a resident credential's private key stored?**  
Inside the authenticator or credential manager being used; the relying party stores the public key, credential ID, and mapping needed for verification.

**3. Why do discoverable credentials support username-less login?**  
Because the authenticator can find credentials for the RP ID, display matching accounts, and return an assertion without the RP knowing the username/credential ID beforehand.

**4. Does `residentKey=preferred` guarantee creating a discoverable credential?**  
No. It expresses preference only; if the flow mandates discoverable credentials, use `required` and handle non-supporting authenticators.

**5. Should the user handle be an email address?**  
No. The user handle should be an opaque, stable identifier free of personal data and linked to the user identity on the server.

**6. If a response includes `userHandle`, can the server trust that value immediately?**  
No. It must verify that it matches the stored user handle for the corresponding credential/account.

**7. Is a discoverable credential necessarily a synced passkey?**  
No. Discoverability is the ability to locate credentials by RP; syncability/backup is a separate property.

**8. Does deleting a passkey on the server erase all copies on devices?**  
No. The server can reject the credential by revoking the mapping; removing copies from authenticators or credential managers is a separate step.

**9. What if a WebAuthn signature is valid, yet the account is suspended?**  
Refuse to create a session. Authentication proves only control of the credential; account status and authorization must still be checked.

**Takeaway:** Resident keys (discoverable credentials) allow authenticators to locate passkeys by RP ID and unlock username-less login. To deploy safely, use opaque user handles, mandate the appropriate discoverability level, fully verify WebAuthn assertions, bind credentials to accounts server-side, and secure the lifecycle of enrollment, syncing, revocation, and recovery.
