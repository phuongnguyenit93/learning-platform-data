# Passwordless Transition: Migrating Safely from Passwords and MFA to Passkeys

## 1. What Problem Does Passwordless Transition Solve?

Within the **MFA and passwords** chapter, the topic **"Passwordless transition"** describes how a system currently using usernames, passwords, and potentially MFA gradually transitions toward **authentication without entering a password**, typically via **passkeys based on WebAuthn/FIDO2**.

"Transition" here is not merely adding a "Sign in with passkey" button. The system must redesign **how authentication methods are enrolled, how account ownership is proven, how devices are managed, how lost devices are handled, how sessions are revoked, how downgrades to weaker paths are blocked, and how password verifiers are eventually retired** without locking out legitimate users.

The goal of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module is to store and verify passwords securely against offline guessing; distinguish password hashing from general-purpose encryption; compare **Argon2id, bcrypt, scrypt, and PBKDF2**; apply salts and appropriate work factors; upgrade hashes; and protect sign-in flows. Passkeys reduce dependence on passwords, yet **throughout the transition, every remaining active password path must still be protected by those exact principles**.

**After this lesson, you will be able to:**

1. Distinguish passwordless, password + MFA, passkeys, and logins relying solely on magic links/OTPs.
2. Explain **public-key challenge–response** and WebAuthn's website-binding mechanism.
3. Understand the difference between **synced** passkeys and **device-bound** credentials, as well as limits of "unhackable" claims.
4. Design the **passkey enrollment** flow for both existing and new users.
5. Maintain both password and passkey flows during a transition phase without introducing **downgrade** paths.
6. Ensure sensitive actions such as adding passkeys, deleting passkeys, and changing recovery methods require additional verification.
7. Plan account recovery when a device, passkey, or synced-account access is lost.
8. Establish session policies, privilege revocation, canary rollouts, and phased metrics.

## 2. Definitions: Not Typing a Password Does Not Guarantee Strong Security

Several login patterns may be called "passwordless" in product terminology, yet carry very different security properties.

| Model | What Does the User Do? | System-Side Secrets/Evidence | What to Watch Out For |
|---|---|---|---|
| **Password only** | Enters password | Server holds password hash + salt/cost | Phishing, credential stuffing, offline guessing on DB leak |
| **Password + OTP/TOTP/SMS MFA** | Password then additional code | Password hash and MFA secret/flow | OTPs can be phished or hijacked via SIM swap |
| **Push MFA** | Approves prompt on device | Password/identity state and MFA device binding | MFA fatigue, accidental approvals, or weak support flows |
| **Passkey / WebAuthn** | Selects account/device and confirms via PIN, biometrics, or suitable gesture | Server holds **public key + credential metadata**, never the private key | Recovery, account sync, device compromise, flawed enrollment, and weak fallbacks |
| **Email magic link** | Clicks link in mailbox | Random one-time bearer token, TTL, and state | If email is compromised, the login path is compromised |
| **SMS/email OTP as primary login** | Enters received code | Temporary token/code | Channel dependency, phishing, SIM swap, code guessing, and rate limiting |
| **SSO/federated login** | Redirects to IdP to sign in | App trusts IdP assertion/token per protocol | Assurance is governed by the IdP and the IdP's recovery paths |

**Important:** not every method that removes a password field is automatically **phishing-resistant**. A user can read an OTP and enter it into a fake website. With WebAuthn, credentials bind to the **RP ID/origin** and sign challenges for the genuine relying party, substantially reducing credential use on spoofed domains when implemented and verified properly.

### 2.1. How Passwordless Differs from MFA

- **Passwordless** describes the experience: the user does not need to enter a password during authentication.
- **MFA** describes the verification property based on multiple independent factors per policy (e.g., device/key plus local user verification).
- **Phishing-resistant authentication** describes resilience against users being tricked into supplying authentication proof reusable at an attacker's origin.

A passkey used with **user verification (UV)** such as a local PIN or biometrics can satisfy MFA requirements under certain policies; do not assert that **every WebAuthn assertion is automatically equivalent to MFA**. Examine the UV flag, authenticator class, assurance policy, and recovery paths.

### 2.2. A Passkey Is Not a Password Hashed on a Phone

Passkeys rely on an asymmetric cryptographic key pair:

- **Private key:** managed by the authenticator/device or passkey-sync ecosystem; never transmitted to the application backend.
- **Public key:** registered with the service to verify signatures.
- **Credential ID:** identifier enabling the server to locate the matching public key.
- **Relying Party (RP):** the website/service owning the valid WebAuthn identifier.

Never compute `SHA256(password)` on the client and call it a passkey. A hash reusable like a login token still carries "password-equivalent" risks.

## 3. How Does WebAuthn Authentication Work?

Once a user has registered a passkey, a typical authentication proceeds as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser/OS
    participant A as Authenticator/passkey
    participant S as Relying Party server
    U->>B: Choose sign in with passkey
    B->>S: Request authentication options
    S->>S: Generate random, short-lived challenge
    S-->>B: Challenge + RP ID + UV policy
    B->>A: navigator.credentials.get(options)
    A->>U: Local verification when required
    U-->>A: Confirm via PIN/biometrics/appropriate gesture
    A-->>B: Credential ID + signed assertion
    B->>S: Submit WebAuthn authentication response
    S->>S: Verify challenge, origin, RP ID, signature, UP/UV, status
    S-->>B: New session only when all checks pass
```

A successful **sign-in** requires the server to use the **stored public key** to verify the signature over the appropriate WebAuthn payload, including the challenge and binding fields — not merely checking that the browser returned a valid-looking `credentialId`.

### 3.1. Role of the Challenge

The server generates a challenge using a cryptographic random number generator (CSPRNG), binds it to a specific ceremony, and keeps state to verify the response. The challenge must:

1. Have strong entropy and be **unpredictable**.
2. Be scoped strictly to **registration** or **authentication**.
3. Have a finite TTL and appropriate **single-use** policy.
4. Match the challenge in the verified `clientDataJSON`.
5. Never be reused to complete another ceremony or authenticate another account.

Checking only the signature while **skipping current challenge verification** allows old assertions to be replayed under certain conditions — a critical vulnerability.

### 3.2. Relying Party ID and Origin

WebAuthn binds credentials to an **RP ID** (typically the service domain or valid parent domain) and checks the browser context's origin. The server must verify:

- `clientDataJSON.type` matches the expected operation type.
- `challenge` matches the issued challenge and has not been used.
- `origin` is in the exact allowlist of permitted origins.
- `rpIdHash` in authenticator data matches the hash of the expected RP ID.
- **User presence (UP)** and **user verification (UV)** when policy requires.
- The assertion signature validates against the public key of the **exact credential**.

Never take `rpId` or `origin` from user input and trust it blindly. Expected values must come from **server configuration** and verified tenant/RP context. When multiple domains/tenants are supported, maintain explicit allowlists and clear account bindings.

### 3.3. User Presence Is Not User Verification

- **UP:** proof the authenticator recorded a user-present interaction, such as touching/interacting with the device.
- **UV:** the authenticator performed local user verification through an appropriate mechanism, such as PIN or biometrics.

Systems requiring passkeys with strong verification must configure and **verify the UV flag in the response**, rather than setting a JavaScript option and assuming the client honored it.

The server **never receives fingerprint or facial images** during standard WebAuthn ceremonies. Biometrics unlock/authorize the operation locally on the authenticator. Still, devices, PINs, and sync ecosystems must be protected since they govern access to the credential.

## 4. Synced Passkeys vs. Device-Bound Passkeys

Not all passkeys handle private-key storage or post-loss recovery identically.

| Property | Device-Bound Credential | Synced Passkey |
|---|---|---|
| Private key lifecycle | Generally non-exportable from that authenticator/device | Can be synchronized via the provider's protection mechanism |
| Sign-in on a new device | Requires registering a new credential or using another supported method | Can use synced/restored passkeys |
| Risk upon device loss | Requires backup key/passkey or recovery workflow | Depends on recovery and security of the sync account |
| Enterprise governance | Can suit certain hardware-bound policies | Must evaluate device management, provider, and assurance policies |
| Phishing resistance | Based on RP/origin binding during WebAuthn execution | Also based on RP/origin binding during WebAuthn execution |

**Both can use WebAuthn**, yet their assurance requirements around key management and replacement devices differ. Never assume all passkeys are non-exportable hardware keys, nor assume synced passkeys are "passwords stored in the cloud."

Some authenticators report **backup eligibility (BE)** and **backup state (BS)** in authentication data. These signals can assist policy enforcement, provided their interpretation follows WebAuthn library semantics, compatibility, and your threat model; do not treat a flag as absolute proof of device provenance.

### 4.1. Cross-Device Authentication

Users can authenticate on a desktop using a passkey stored on another device via platform-supported cross-device flows. This remains a full WebAuthn ceremony with challenge and RP binding; it does **not** simply send the private key from the phone to the website.

When designing UX, test older and newer devices, multiple OSes and browsers, authenticators with/without discoverable credential support, and scenarios where users do not have a smartphone.

### 4.2. Device Compromise Remains a Risk

Phishing resistance **does not stop every takeover vector**. Device malware, stolen active sessions, attackers controlling the OS/credential provider, or recovery abuse remain dangerous. Passkeys sharply cut the risk of **tricking users into typing shared secrets**, yet session and endpoint security remain mandatory.

## 5. What Data Must Be Stored During WebAuthn Registration?

A password credential is usually stored as a password hash plus salt/cost. A WebAuthn credential is stored differently:

```text
webauthn_credentials (
    credential_id,        # bytes/encoded, unique
    user_id,              # internal account ID
    public_key,           # COSE public key or library-supported format
    sign_count,           # counter state if used
    created_at,
    last_used_at,
    revoked_at,
    transports,           # optional/metadata
    backup_eligibility,   # if present and handled properly
    backup_state,         # if present and handled properly
    device_label          # application-managed UX label
)
```

**Never store the user's private key.** Public keys and credential IDs are not secrets like passwords or bearer tokens, yet they can still act as identifiers linked to an individual; enforce access controls, data hygiene, and avoid over-exposing them.

Some systems add a `webauthn_user_id` (opaque user handle) separate from username/email. The user handle should remain stable by design without containing email/PII, enabling **discoverable credentials** and username-less authentication.

### 5.1. Registration Options vs. Authentication Options

| Step | Server Provides | Server Must Verify in Response |
|---|---|---|
| **Registration / create** | Fresh challenge, RP info, user handle, supported algorithms, UV/resident-key policy | Challenge, type, origin/RP ID, attestation/authenticator data, UP/UV, public key, credential ID, account binding |
| **Authentication / get** | Fresh challenge, RP ID, user verification policy, allowed credential list if applicable | Challenge, type, origin/RP ID, signature, credential ID, UP/UV, credential status, counter policy |
| **Recovery / re-enrollment** | Authorized recovery procedure prior to permitting create | Recovery proof, step-up, session scope, audit, and no policy bypass |

You can **omit `allowCredentials` or configure discoverable credentials** to offer an account-picker experience without typing a username, depending on library/browser support and policy. The server then resolves the account strictly via the verified credential ID/user handle, never trusting an arbitrary client-supplied `userId`.

### 5.2. Attestation: Not Every System Needs It

Attestation can provide authenticator provenance information in environments requiring trusted hardware allowlists. However, collecting/enforcing attestation carries compatibility, privacy, and operational trade-offs.

For many general applications, strict attestation is unnecessary to let users create passkeys. For privileged admin systems or specific compliance regimes, device-type/key-source policies and verified validation may be required.

**Do not confuse attestation with the authentication assertion signature on each login.** Assertion signatures must always be verified in every authentication ceremony, regardless of whether attestation was checked at registration.

## 6. Migration Roadmap from an Existing Password + MFA System

A migration plan should be structured into controlled states, rather than flipping `passwordless=true` and dropping the password hash table immediately.

```mermaid
flowchart TD
    A["Current state: password and MFA active"]
    B["Evaluate threat model, WebAuthn library, and recovery"]
    C["Opt-in passkey pilot for a small cohort"]
    D["Dual-stack: password+MFA and passkeys"]
    E["Passkey-first: encourage passkey sign-in"]
    F{"Account eligible to drop password?"}
    G["Keep bounded password + MFA"]
    H["Disable password login per policy and verify recovery"]
    I["Monitor, handle incidents, expand rollout"]
    A --> B --> C --> D --> E --> F
    F -- "Not yet" --> G --> I
    F -- "Eligible" --> H --> I
```

### Phase 0 — Inventory and Design

Before writing code, establish:

- Are hashes currently stored with Argon2id, bcrypt, scrypt, or PBKDF2? Are legacy credentials present?
- Which MFA methods do users rely on? Which are phishable? Are backup passkeys/hardware keys available?
- Are there SSO flows, mobile apps, API clients, service accounts, legacy browsers, or shared devices?
- What is the recovery assurance model for lost phones, lost emails, changed phone numbers, and privileged accounts?
- If passwords are disabled, do users have at least one valid backup method?
- Which IdP/RP ID and domain own the WebAuthn ceremonies?
- Do all resource servers enforce session revocation and account status?

**Select technology only after mapping risk surfaces and user capabilities.**

### Phase 1 — Enable Passkey Enrollment for Authenticated Users

Keep password/MFA operational while rolling out passkey enrollment in account security settings. Require **recent reauthentication or step-up** per policy before permitting a new credential to be added.

Pilot users can create passkeys while keeping existing methods. Verify that the backend validates registration responses with an audited library and **binds credentials to the right account**.

### Phase 2 — Dual-Stack

Support:

- Signing in with passkeys.
- Signing in with approved password + MFA.
- Logins for accounts holding **multiple passkeys** across devices.
- Revoking passkeys by credential ID.
- Recovering when a passkey becomes unavailable.

This is a sensitive stage: **attackers will pick the weakest remaining permitted path**. If password fallback requires only a password plus weak SMS while passkey login is strong, overall account risk may still be dictated by that fallback.

### Phase 3 — Passkey-First

The UI prioritizes passkeys and minimizes manual method selection. Conditional mediation/autofill can be supported where compatible, alongside protected alternatives so users never get stranded.

**Do not sacrifice accessibility:** not everyone owns a personal device or platform supporting synced passkeys. Maintain policies for shared devices, managed devices, and users who lose device access.

### Phase 4 — Conditional Passwordless

When policy and telemetry justify it, **disable password-based login** for eligible accounts — for example, once an active passkey and assurance-compliant recovery exist.

This shift must alter **server authentication permissions**, not merely hide the password form in the UI. Password login APIs, legacy verifiers, and recovery flows must no longer open entry into password-disabled accounts.

### Phase 5 — Reducing/Removing Legacy Credentials

Delete password hashes only after confirming:

- No legitimate flow still requires password verification for that account.
- Recovery, re-enrollment, mobile/desktop clients, and IdP integrations are all accounted for.
- A rollback plan exists **that does not revive stale passwords** or downgrade security.
- Existing tokens/sessions are governed by policy.

Do not purge password hashes across all accounts simultaneously if cohorts still lack safe recovery.

## 7. Secure Enrollment: Never Let an Attacker Add a Passkey

A newly bound passkey grants **long-term access**. If a hijacked session can register a passkey without verification, the attacker retains access even after the victim changes their password.

```mermaid
sequenceDiagram
    participant U as Logged-in user
    participant A as Auth server
    participant B as Browser
    participant P as Authenticator
    participant DB as Credential store
    U->>A: Request to add passkey
    A->>A: Check session, CSRF, recent step-up/risk
    A->>A: Create registration challenge, bind user/session/purpose
    A-->>B: PublicKeyCredentialCreationOptions
    B->>P: navigator.credentials.create
    P-->>B: Registration response + public key
    B->>A: Submit registration response
    A->>A: Verify challenge, type, origin, RP, UP/UV, policy
    A->>DB: Store unique credential ID + public key for exact user
    DB-->>A: Commit succeeded
    A-->>U: Display new device and send security alert
```

### 7.1. Mandatory Checks

1. The account registering a passkey has already been **verified through a sufficiently trusted method**.
2. The session is valid, unrevoked, and passes step-up as a sensitive action.
3. Server challenges are **unique per ceremony** and bound to the right account, session, purpose, and TTL.
4. The server checks **origin/RP ID/type**, UP/UV, and supported public-key algorithms.
5. Credential IDs must be checked for uniqueness/binding. **Never allow the same credential ID to be silently attached to multiple accounts.**
6. Persist the public key/metadata **only after** the verifier library returns success, using an appropriate transaction.
7. Notify a trusted security channel about enrollment without exposing secrets.
8. Maintain audit logs and a passkey list so users can inspect or delete lost credentials.

### 7.2. `excludeCredentials` Does Not Replace Server Checks

Registration options can include `excludeCredentials` so the browser avoids creating duplicates of already-registered credentials. However, a client-side hint does not replace server-side duplicate/account-binding checks.

With synced passkeys, multiple devices can access **the exact same credential**. Systems should not assume "one credential ID = one physical device."

### 7.3. Never Derive Private Keys from Passwords via Custom Schemes

Never take `SHA256(password)`, use it as a private-key seed, and claim users have passkeys. Genuine passwordless requires credentials generated and managed per protocol and appropriate authenticators, not improvised crypto.

## 8. Secure Authentication: Verify More Than Just a Signature

In a passkey login flow, the server receives an assertion containing a credential ID and signed payloads. The verifier must evaluate the **matching credential's public key**, challenge state, and RP policy.

### 8.1. Fields That Must Be Verified

| Data | What Must Be Verified? |
|---|---|
| `credentialId` | Registered, unrevoked, belongs to the right account |
| `challenge` | Matches freshly issued challenge, unexpired, unused, right purpose |
| `clientDataJSON.type` | Correct authentication ceremony type |
| `origin` | Exact permitted origin |
| `rpIdHash` | Matches server-expected RP ID |
| `authenticatorData` | Valid structure, UP flag, and UV flag when policy requires |
| `signature` | Valid under stored public key and WebAuthn signed payload |
| `userHandle` | If present, consistent with stored account/credential |
| `signCount` | Handled per policy/authenticator behavior; never sole evidence |
| `account/session policy` | Account active; MFA/step-up and risk checks satisfied |

**Never roll custom signature verification by concatenating JSON fragments.** WebAuthn specifies strict formats for signed data, COSE keys, client data, and authenticator data. Use a maintained server-side WebAuthn library kept current with security patches.

### 8.2. Signature Counters Have Limitations

Some authenticators provide a **sign counter** to help flag anomalies or cloned credentials. However:

- Some authenticators always report a counter of 0.
- Synced passkeys may produce non-monotonic counter behavior compared to single-hardware tokens.
- An anomalous counter is a **risk signal**, not definitive proof of cloning or non-cloning.

Policies must match credential types, record metadata, and monitor appropriately — avoiding locking out synced-passkey accounts due to flawed counter assumptions.

### 8.3. Username-less Flows and Account Mapping

In discoverable credential flows, the client supplies a credential without pre-entering an identifier. The server looks up the account via the **registered credential ID**, verifies the signature/challenge, and only then issues a session for that account.

Never let the client pass an arbitrary `userId` and select someone else's public key based on it. `userHandle` must be validated consistently against stored account bindings, rather than trusting client inputs over the server credential store.

## 9. Pseudocode: Server Uses a WebAuthn Library, Never Custom Crypto

The example below is **TypeScript-like pseudocode**, intentionally avoiding assuming one specific library's exact API signature. `webauthnLibrary` represents a vetted server library. Do not copy this pattern verbatim as a production endpoint.

```typescript
type Ceremony = {
  challenge: string;
  purpose: "registration" | "authentication";
  userId?: string;
  sessionId?: string;
  expiresAt: number;
  used: boolean;
};

const RP_ID = "login.example.org";
const EXPECTED_ORIGINS = ["https://login.example.org"];

async function beginRegistration(session: Session) {
  requireAuthenticatedSession(session);
  requireRecentStepUp(session);
  requireCsrfProtection(session);
  rateLimitSensitiveAction(session.userId);

  const challenge = generateCsprngChallenge();
  await ceremonyStore.create({
    challenge,
    purpose: "registration",
    userId: session.userId,
    sessionId: session.id,
    expiresAt: now() + REGISTRATION_TTL,
    used: false,
  });

  return webauthnLibrary.buildRegistrationOptions({
    rpID: RP_ID,
    userId: stableOpaqueUserHandle(session.userId),
    challenge,
    userVerification: "required",
    residentKey: "preferred",
    excludeCredentials:
      await credentialStore.idsForAccount(session.userId),
  });
}

async function finishRegistration(
  session: Session,
  response: unknown,
  ceremonyId: string
) {
  requireAuthenticatedSession(session);
  requireRecentStepUp(session);
  requireCsrfProtection(session);

  const ceremony =
    await ceremonyStore.lockAndRead(ceremonyId);
  assertCeremonyBoundTo(
    ceremony, "registration", session.userId, session.id
  );
  assertNotExpiredOrUsed(ceremony);

  const result = await webauthnLibrary.verifyRegistrationResponse({
    response,
    expectedChallenge: ceremony.challenge,
    expectedOrigin: EXPECTED_ORIGINS,
    expectedRPID: RP_ID,
    requireUserVerification: true,
  });
  if (!result.verified) throw new Error("Verification failed");

  await transaction(async (tx) => {
    await tx.credentialStore.insertUnique({
      accountId: session.userId,
      credentialId: result.credential.id,
      publicKey: result.credential.publicKey,
      signCount: result.credential.counter,
      // Other vetted metadata from the library.
    });
    await tx.ceremonyStore.consume(ceremonyId);
    await tx.audit("passkey_added", session.userId);
  });
}

async function finishAuthentication(
  response: unknown,
  ceremonyId: string
) {
  const ceremony =
    await ceremonyStore.lockAndRead(ceremonyId);
  assertNotExpiredOrUsed(ceremony);
  assertPurpose(ceremony, "authentication");

  const credential = await credentialStore.findByCredentialId(
    untrustedCredentialId(response)
  );
  assertCredentialActive(credential);

  const result = await webauthnLibrary.verifyAuthenticationResponse({
    response,
    expectedChallenge: ceremony.challenge,
    expectedOrigin: EXPECTED_ORIGINS,
    expectedRPID: RP_ID,
    authenticator: credential,
    requireUserVerification: true,
  });
  if (!result.verified) throw new Error("Verification failed");

  await transaction(async (tx) => {
    await tx.ceremonyStore.consume(ceremonyId);
    await tx.credentialStore.updateCounterAndAudit(
      credential.id, result.newCounter
    );
  });

  requireAccountEligible(credential.accountId);
  requireRiskAndStepUpPolicy(credential.accountId);
  return createRotatedSecureSession(credential.accountId);
}
```

### 9.1. Limitations to Keep Clearly in Mind

- `beginRegistration`, `finishRegistration`, and `finishAuthentication` are **patterns**, not complete endpoints.
- **Server-configured RP ID, origins, supported algorithms, and authenticator policies** are mandatory; never treat user-chosen values as authoritative.
- Real libraries use specific field names (`credentialPublicKey`, `counter`, Base64URL decoding helpers, etc.); follow your chosen library's exact API.
- Authentication ceremonies also need a challenge-initiation endpoint with TTL, binding, and rate limiting; only the finish step is shown above.
- **Single-use challenge** enforcement must hold in distributed environments. If a transaction can fail after verification, define clear semantics for retries and session issuance.
- If `ceremonyStore` and `credentialStore` reside in separate datastores, do not assume the example's `transaction` spans both automatically.
- For registration, enforce key ID uniqueness, ongoing account eligibility, and immutable session context during verification.
- For authentication, never issue a session if the account is locked, the credential is revoked, or the auth epoch changed.
- Avoid logging full `clientDataJSON`, assertions, raw challenges, session cookies, or unnecessary IPs/PII.

**Pseudocode is not audited code.** End-to-end testing with real browsers and the actual server library remains mandatory.

## 10. Maintaining Passwords During Transition Without Lowering Security

During dual-stack operation, many accounts still store `password_hash`. In that phase:

1. **Never convert an old hash into a passkey.** Passkey registration must create a genuine public-key credential.
2. Active password hashes must still be verified using their exact original algorithm/salt/cost.
3. Newly created passwords must still use approved **Argon2id/scrypt/bcrypt/PBKDF2**, random salts, and benchmarked costs.
4. Weak legacy hashes need controlled verify/migration/reset flows rather than unrestricted password fallbacks.
5. Enabling a passkey does not prove prior sessions have been revoked.
6. Once an account sets `password_login_disabled=true`, **every endpoint** must reject password logins for that account, including mobile/legacy APIs.

### 10.1. Choosing When to Retire Password Verifiers

Do not decide based solely on whether an account has at least one credential ID. Check:

- Was the registered passkey verified in a genuine ceremony?
- Does the user have another device or a risk-appropriate recovery method?
- Does the account have special workflow needs, shared devices, or browser compatibility constraints?
- Could the recovery path be social-engineered or compromised via email?
- Do all permitted clients/APIs properly support passkeys?
- Does the account have multiple IdP/API-key entry paths to manage?

Consider adding an explicit **account transition state** instead of inferring from credential counts:

```text
authentication_policy =
    "password_with_mfa"
    | "passkey_or_approved_fallback"
    | "passkey_required"
```

This is a **conceptual model**; real policies may be richer. Regardless of state representation, permitted login methods must be **server-enforced**, not merely UI toggles.

### 10.2. Upgrading Hashes During Migration

Accounts still on low-cost bcrypt or old PBKDF2 iterations still need a rehash plan upon valid password verification. Rehashing computes a new hash **from the entered password** with a fresh salt and cost, applied via conditional version updates.

However, do not force **every** passkey-signing-in user to re-enter their password merely to upgrade old costs if the product is phasing out password login. Weigh migration effort against the schedule for closing password paths entirely. Once password login is disabled, deleting old hashes must align with data retention and safe rollback policies.

### 10.3. Never Leave Secret Password Reset Paths Open

A classic mistake is hiding the password box and claiming "passkey-only," while leaving email password reset open to set a password and log in unchecked. Adversaries will pivot to the **weak recovery path** and defeat the entire passwordless effort.

Inventory every mechanism capable of restoring access — including legacy APIs, magic links, helpdesk tools, and IdP recovery — and include them in assurance reviews.

## 11. Recovery: The Hardest Part of Passwordless Transition

### 11.1. Losing a Device or Losing Access to Synced Passkeys

A user can:

- Lose the sole phone holding a device-bound passkey.
- Lose access to the cloud account syncing their passkeys.
- Accidentally delete passkeys across all devices.
- Switch phones where the new ecosystem does not sync credentials.
- Lose their old password, recovery codes, and other MFA factors simultaneously.

Never claim "passkeys are unphishable so we don't need recovery." If recovery is weaker than primary login, it becomes the primary target.

### 11.2. Recovery Options to Prepare in Advance

- **A second passkey or hardware security key** on an independent device.
- **Recovery codes** with proper entropy, shown once on creation, stored as secure verifiers, and strictly single-use.
- **Organizational/IdP** recovery workflows with identity proofing and audited approvals.
- **Retaining password + MFA** temporarily for ineligible cohorts instead of forcing passkey-only prematurely.
- **High-assurance helpdesk** procedures for privileged accounts, with multi-party approval, least privilege, and alerts.
- **Cooldown periods and alerts to legacy channels** for sensitive recovery modifications where appropriate.

Email links or SMS OTPs may participate in recovery on certain systems, yet are not equivalent to possessing a UV-capable passkey. Evaluate **email compromise, SIM swap, number reassignment, and cross-channel dependencies**.

### 11.3. Recovery Flows Must Never Silently Bypass Passkey Requirements

If policy mandates passkeys for sensitive actions, a session "verified via email recovery" may only hold **restricted privileges** to re-enroll credentials, rather than immediately accessing all data and transactions.

After successful recovery, consider:

1. Revoking old sessions, refresh grants, and tokens based on risk.
2. Invalidating lost/suspected credentials while avoiding deleting valid ones without cause.
3. Enrolling a new passkey via a full WebAuthn ceremony.
4. Protecting subsequent changes to email, phone numbers, and MFA factors.
5. Logging audits, sending security alerts, and re-evaluating active sessions/tokens.

**Principle:** recovery is a specialized authentication path, never an always-on "skip MFA" button.

## 12. Step-up and Sensitive Operations After Passkey Login

Even when initial login via passkey satisfies policy, certain operations may still require **fresh verification near execution time**:

- Adding or removing passkeys.
- Changing recovery email/phone.
- Disabling MFA or altering login policies.
- Viewing/creating API keys.
- Changing security settings or transferring sensitive data.
- Signing out all devices or revoking critical grants.

### 12.1. Never Treat Cookie Existence as Step-up

A session logged in hours ago may have been stolen. Holding a valid cookie alone is insufficient proof for adding a new authenticator.

Require **fresh reauthentication** via a sufficiently trusted method, bind the challenge to session/account/action, and update timestamps/assurance only upon genuine verification. Never trust client-sent fields like `mfa_passed=true`.

### 12.2. Step-up May Require WebAuthn UV

If the product uses passkeys with `userVerification="required"`, verify the UV flag in the assertion. Issue a fresh challenge for the sensitive operation with an explicit purpose, TTL, and single-use enforcement.

Never treat an assertion from an earlier login as a replayable token authorizing later operations. Challenges must prevent replay and bind step-up outcomes to the exact account, session, and purpose.

### 12.3. Mitigating Session Takeover

Phishing-resistant authentication does not make session cookies unstealable. Continue enforcing:

- HTTPS, `Secure`, `HttpOnly`, appropriate `SameSite` cookies, and CSRF protection.
- Session rotation upon login, post-recovery, or assurance changes per policy.
- Token TTLs and least-privilege scoping.
- Anomaly detection for devices/locations and sensitive behaviors.
- Logout-all, session inventories, and revocation enforced across all APIs.

## 13. Privacy Boundaries, Attestation, and Device Tracking

WebAuthn eliminates shared-secret exchange, yet credential IDs, authenticator metadata, and login logs can still link activity to individuals.

**Collect minimally:**

- Credential ID/public key/counter and metadata strictly needed for operations.
- Registration/usage timestamps and revocation state.
- User-managed device labels for UX.
- Backup flags/transports only if genuinely needed by policy and supported by the library.

**Avoid:**

- Collecting detailed attestation solely to track user devices.
- Sending raw WebAuthn assertions or challenges to unauthorized analytics pipelines.
- Inferring user identity from device fingerprints without security and privacy justification.
- Recording biometrics; WebAuthn never sends photos or fingerprints to the server.
- Using recovery data for advertising or out-of-scope profiling.

With synced passkeys, users must understand a passkey can appear across multiple devices without each device having a distinct credential ID. UX copy for "remove a device" vs. "revoke a passkey" must be accurate so you never promise revocation guarantees you cannot fulfill.

## 14. System Architecture: Passwordless Still Requires Session Management

```mermaid
flowchart TD
    A["Browser/mobile initiates WebAuthn"]
    B["Auth service issues challenge"]
    C["Authenticator creates signed assertion"]
    D["WebAuthn verifier checks cryptography and origin"]
    E["Credential store: public key + status"]
    F["Account policy and risk engine"]
    G["Session/Token issuer"]
    H["Resource servers validate tokens and auth epoch"]
    I["Protected recovery & enrollment"]
    A --> B --> C --> D
    E --> D
    D --> F --> G --> H
    I --> E
    I --> F
```

Once a passkey is verified, the server usually still issues a **session cookie or access token** for API access. Those credentials have lifecycles independent of the passkey.

### 14.1. Stolen Tokens Do Not Auto-Expire Simply Because Passkeys Are Used

If a JWT access token issued after passkey login is stolen, resource servers may keep accepting it until expiry if they only validate signature/`exp`. Define session TTLs, refresh token rotation, auth epochs, denylists/introspection, or state checks as required.

### 14.2. Does Removing a Passkey Require Revoking Sessions?

Deleting a passkey or detecting credential compromise may require:

- Revoking the credential in the store so it cannot be used in future ceremonies.
- Revoking issued sessions/refresh tokens based on risk and policy.
- Incrementing `auth_epoch` when older tokens must be blocked.
- Alerting the user/security channels.

No single policy fits every product, yet **merely deleting a public key row** does not automatically invalidate active sessions previously issued using that credential.

### 14.3. Immediate Revocation in Distributed Systems

If APIs validate pure stateless JWTs, updating account/passkey state in the Auth service will not reject old JWTs automatically. You need state enforcement across **all resource servers**, or an explicitly accepted TTL window.

Overly long auth-epoch caches or asynchronous revocation propagation can allow stale tokens through on some nodes. Test revocation **at the token-consuming endpoints**, not just by checking `revoked_at` in the DB.

## 15. Rollout, Telemetry, and User Experience

A successful transition measures **adoption**, **security**, and **recoverability**, not merely how many users click the passkey button.

### 15.1. Measurement Categories

| Category | Suggested Metrics | What to Watch Out For |
|---|---|---|
| **Adoption** | % of accounts with enrolled passkeys, % of logins using passkeys | Having a passkey does not mean an account is ready to drop passwords |
| **Login success** | Success/failure by browser/OS/device, abandonment rate | Never log assertions or sensitive fields to debug UX |
| **Security** | Phishing-resistant auth share, fallback attempts, ATO and recovery incidents | Do not infer phishing drops solely from rising passkey counts |
| **Fallback** | Password login rate post-enrollment, reasons users fall back | Weak fallbacks can erase overall security gains |
| **Recovery** | Valid recovery rate, lockout counts, recovery duration | Never optimize conversion by lowering proof requirements |
| **Operations** | Challenge verification errors, origin/RP mismatches, DB latency | Never leak account existence via detailed errors |
| **Revocation** | Time until revoked tokens fail across all APIs | Test across regions/instances, not just the token store |
| **Accessibility** | Usability on shared devices / without smartphones | Provide sufficiently secure alternative paths |

### 15.2. Phased Rollout

1. **Internal pilot:** technical users on tested devices/OSes.
2. **Opt-in beta:** voluntary users with clear recovery options.
3. **Passkey-first UI:** streamline discovery and sign-in while keeping safe fallbacks.
4. **Cohort-based passwordless-required:** only after recovery and device support are ready.
5. **Retire password creation/verification in eligible cohorts:** audit legacy endpoints, mobile clients, and IdPs.
6. **Post-rollout monitoring:** track ATOs, recovery tickets, usage rates, and cross-device errors.

Do not inflate "passwordless rate" metrics by forcing users to disable their last recoverable method or marking accounts migrated before they have an active working passkey.

### 15.3. UX to Reduce Confusion

- Explain that passkeys use **devices and local verification gestures**, never sending biometrics to the service.
- Let users inspect enrolled passkeys and add backup devices.
- Distinguish "sign out device," "delete passkey," and "delete account."
- On failure, never say "wrong passkey password"; show generic yet helpful guidance without leaking state.
- Walk users through recovery setup before disabling password login.
- Never mislead users into thinking a passkey works on only one device if credentials can sync.

## 16. Case Study: Passkeys Enabled, Yet Accounts Still Compromised

A hypothetical e-commerce app runs:

- Password hashes in bcrypt, some accounts still at low cost.
- Authenticator-app TOTP for MFA-enabled accounts.
- Newly added passkey/WebAuthn as an option.
- Email password reset enabled for all accounts, including accounts marked passkey-only in the UI.
- Adding a new passkey requires only an active session cookie.
- Long-TTL access JWTs where resource servers ignore passkey/epoch state.

The dev team claims the system is "passwordless" and "completely phishing-proof."

### 16.1. What Went Wrong

1. **Passkey-only UI while backend password reset stayed open:** attackers pivot to weak email recovery.
2. **Passkey enrollment without step-up:** a stolen session suffices to attach a rogue credential.
3. **Old bcrypt cost still active in fallback:** leaked DB hashes are cheaper to crack offline than current policy allows.
4. **TOTP fallback remains phishable** without commensurate controls.
5. **JWTs stay valid after passkey deletion:** old bearer tokens keep working until expiration.
6. **No strong backup recovery method:** users losing devices are forced onto unchecked email resets.
7. **Overbroad "phishing-proof" claim:** passkeys block many credential-phishing vectors, not session theft or recovery flaws.

### 16.2. Remediation Plan

1. Define server-side account states: `password+MFA`, `passkey+approved fallback`, `passkey required`.
2. Require valid session, step-up, CSRF checks, and auditing when adding/removing passkeys.
3. Enforce full WebAuthn verification of challenge, origin/RP ID, signature, and UP/UV per policy during registration and authentication.
4. Keep password fallback only where needed; upgrade legacy hashes or disable password paths for eligible accounts.
5. Design commensurate recovery: backup passkeys, recovery codes, controlled support workflows.
6. Enforce credential/token revocation across **every** resource server.
7. Test account takeover via email reset, lost devices, session theft, and retries/concurrency.
8. State security posture accurately: **reduces password reliance and strengthens phishing resistance**, rather than promising total immunity.

### 16.3. Observable Outcomes of Success

A sound rollout is measured by more than passkey creation counts. It must demonstrate that migrated users **can no longer sign in via disallowed password APIs**, cannot attach passkeys using stolen sessions alone without step-up, have working recovery, and have effective token/credential revocation.

## 17. Common Mistakes

| Mistake | Why Is It Wrong? | Proper Practice |
|---|---|---|
| "Passkey = hashing password in browser" | Static hashes become reusable password-equivalent credentials | Standard WebAuthn public-key challenge–response |
| "Passwordless automatically gives strong MFA" | Depends on UV, policy, and recovery | Enforce UV and assurance matching context |
| "WebAuthn returning a credential ID means logged in" | Credential ID does not prove private-key possession | Verify signature, challenge, origin/RP, UP/UV |
| "Checking origin on the frontend is enough" | Clients are untrusted sources | Server verifies expected origin/RP ID |
| "No need for a fresh challenge every time" | Opens doors to replay | Short-lived, purpose-bound, single-use CSPRNG challenge |
| "Synced passkeys always stay bound to one device" | Can appear across devices via sync | Separate credentials from physical devices in UX/policy |
| "Sign counter always increments and proves cloning reliably" | Counter may be 0 or sync differently | Treat as an authenticator-dependent risk signal |
| "Enabling passkeys means immediately deleting password hashes" | Can lock out mobile/legacy/recovery users | Migrate by cohort with clear eligibility boundaries |
| "Hiding the password button makes an account passwordless" | Legacy password/reset APIs may remain open | Enforce auth policy on the backend |
| "With passkeys, email reset is equally safe" | Email can be a weak recovery channel | Ensure commensurate recovery assurance |
| "A session cookie suffices to add a new passkey" | Session theft leads to persistence | Recent step-up, CSRF, audit, and alerts |
| "Revoking a passkey invalidates old JWTs automatically" | Stateless JWTs remain valid until expiry | State checks/denylist/introspection/TTL policy |
| "No password KDF needed in dual-stack" | Password verifiers remain active and exposed to offline risks | Argon2id/bcrypt/scrypt/PBKDF2 with proper salts/costs |
| "Attestation is always mandatory" | Causes privacy/compatibility issues | Decide based on risk/compliance |
| "Every browser has identical UX" | Cross-device/autofill capabilities vary | Test across browsers/OSes/devices and support alternatives |
| "High enrollment rate guarantees better security" | Fallbacks/recovery may remain weak | Measure enforcement, ATOs, and recovery outcomes |

## 18. Implementation Checklist and Self-Check Questions

### 18.1. Technical and Operational Checklist

- [ ] Distinguished passwordless, MFA, and phishing-resistant authentication.
- [ ] Threat model covers passwords, passkeys, recovery, sessions, and IdPs.
- [ ] WebAuthn RP IDs/origins configured authoritatively server-side.
- [ ] CSPRNG challenges have TTLs, purpose/account/session bindings, and single-use enforcement.
- [ ] Registration protected by trusted sessions, recent step-up, and CSRF defenses where needed.
- [ ] Server-side WebAuthn library validates registration and authentication; no custom crypto.
- [ ] Verified type, challenge, origin, RP ID, UP, UV per policy, and assertion signature.
- [ ] Public keys, credential IDs, account bindings, and revocation status stored consistently.
- [ ] No user private keys or biometrics stored on application backend.
- [ ] Unique credential IDs; accurate account/`userHandle` mapping including username-less flows.
- [ ] Sync/device-bound credentials, sign counters, and backup flags handled accurately per model.
- [ ] Users can manage multiple passkeys, enroll backup passkeys, and remove lost credentials.
- [ ] Phased roadmap across dual-stack, passkey-first, and cohort-based passwordless-required.
- [ ] Active password fallbacks still enforce dedicated KDFs with proper salts/costs.
- [ ] Password/legacy APIs disabled **truly on the server** once accounts switch to passkey-only.
- [ ] Recovery creates no policy bypasses; recovery codes/passkeys/approvals used where needed.
- [ ] Adding/removing passkeys, changing recovery, and sensitive actions require appropriate step-up.
- [ ] Sessions/tokens managed securely; deleting passkeys/ATO triggers explicit revocation policies.
- [ ] All resource servers enforce auth epochs/revocation as committed.
- [ ] Tested across browsers/OSes/mobile/cross-device, lost-device recovery, concurrency, and error states.
- [ ] Audits/metrics omit raw session tokens, private keys, full WebAuthn assertions, or unnecessary PII.
- [ ] Tracking adoption, fallback, ATOs, recovery failures, accessibility, and end-to-end revocation.

### 18.2. Self-Check Questions

1. How does passwordless differ from MFA and phishing-resistant authentication?
2. Why do passkeys/WebAuthn not require the backend to store passwords or private keys?
3. How are challenges used to prevent replay attacks?
4. Why must the server check both `origin` and `rpIdHash`, rather than only the credential ID?
5. What do UP and UV mean? When must the UV flag be required?
6. Does passwordless via email OTP offer the same phishing resistance as WebAuthn passkeys?
7. How do synced passkeys differ from device-bound credentials in recovery and governance?
8. Why does one credential ID not necessarily correspond to a single physical device?
9. Why should a sign counter not be trusted as absolute proof of private-key cloning?
10. Why does adding a new passkey require recent step-up even when the user holds a session cookie?
11. In dual-stack mode, how can attackers exploit password fallbacks?
12. When should password login be disabled and password hashes deleted?
13. Can a passkey-only account be recovered safely via email reset without extra assurance?
14. If a user loses their sole device, what safe recovery options exist?
15. Why can old JWT access tokens remain active after a passkey is revoked?
16. When an account switches to passkey-only, why must mobile/legacy APIs also be checked?
17. If passkey enrollment rises without ATOs dropping, which paths should be audited?
18. Which metrics demonstrate a successful migration without locking out legitimate users?

**Remember:** **Passwordless transition transforms the entire authentication trust path**, not just replacing a password box with a button. Passkeys/WebAuthn use public-key cryptography and relying-party-bound challenges to reduce phishing and shared-secret risks; however, enrollment, recovery, password fallbacks, session revocation, and multi-device operations ultimately determine whether the system is truly safer. Throughout any phase retaining password verifiers, continue enforcing Argon2id, scrypt, bcrypt, or PBKDF2 with proper salts and costs.