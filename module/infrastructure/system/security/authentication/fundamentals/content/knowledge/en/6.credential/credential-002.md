# Password Credential

> **Chapter:** Credential  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Passwords as authentication evidence: creation, storage, verification, usage, and revocation; limitations in protecting identities and resources.

## 1. What Is a Password Credential?

A **password credential** is a secret known by a user and used to prove control of an account during login or when performing an action requiring reauthentication. The system typically receives an **account identifier** (such as a username) and a **password**, then checks the user-supplied password against stored verification data.

In the authentication model, distinguish between:

| Concept | Meaning | Example |
|---|---|---|
| **Identifier** | Used to locate an account; does not prove identity on its own | Username, login email |
| **Password** | A secret the user knows and can re-enter | A long passphrase |
| **Password verifier** | Server-side data used to verify a password without storing it in plaintext | Argon2id hash with salt and parameters |
| **Authentication** | The process of evaluating evidence and account state | Verifying the password and then requiring MFA |
| **Session / token** | Mechanism for maintaining the authentication result across subsequent requests | Session cookie or access token |
| **Authorization** | Deciding which actions a subject may perform on which resources | Allowed to read one's own profile |

A password belongs to the **"something you know"** factor category. Proving knowledge of a password **does not conclusively prove** that the person entering it is the account owner: passwords can be stolen, guessed, or shared. Therefore, a system should not treat a single correct password entry as immutable proof for all subsequent actions.

**The goal of this lesson** is to understand how to turn passwords into a controlled authentication mechanism and precisely understand the risks that passwords cannot solve on their own.

## 2. Where Passwords Sit Across Trust Boundaries

A basic login flow has two sides: the **client**, where the user enters the password, and the **authentication service**, which performs trusted verification. The client can be controlled or simulated by someone else; never trust a client-sent "password was correct" indicator.

~~~mermaid
flowchart LR
    U["User"] -->|"Enters password"| C["Client: browser / app"]
    C -->|"HTTPS: identifier + password"| A["Trusted authentication service"]
    A --> V["Look up verifier, check with KDF"]
    V --> Q{"Valid and account permitted?"}
    Q -->|"No"| N["Reject, rate-limit failed attempts"]
    Q -->|"Yes"| M{"MFA / step-up required?"}
    M -->|"Yes"| F["Verify additional factor"]
    M -->|"No"| S["Issue session / token"]
    F -->|"Succeeded"| S
    F -->|"Failed"| N
    S --> R["API further verifies session/token and resource permissions"]
~~~

Key boundaries to keep in mind:

1. **User device → server:** use TLS/HTTPS to protect passwords in transit. TLS does not stop phishing sites or malware on the device from capturing the password.
2. **Application server → data store:** store password verifiers using a proper password-hashing mechanism; do not keep passwords in readable form.
3. **Authentication service → resource service:** pass scoped sessions/tokens and enforce access policies independently of the fact that the password matched.
4. **Login → account recovery:** password reset flows require distinct evidence and conditions; a weak recovery path must never bypass the protection level of login.

### Practical Example

An employee enters the correct password to access an internal portal. After logging in, they try calling an API to retrieve a colleague's salary record by changing the ID in the URL. The API must still verify **permissions for that specific record**; the "password verified" status only helps establish identity and does not grant access to all data.

## 3. Lifecycle of a Password Credential

A password also has its own lifecycle inside the account lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> Unset: Account creation / invitation
    Unset --> Active: Set valid password
    Active --> Active: Verify on login
    Active --> Replaced: Change password
    Replaced --> Active: New verifier takes effect
    Active --> NeedsReset: Forgotten or suspected compromise
    NeedsReset --> Active: Controlled recovery
    Active --> Revoked: Disable account / remove password login
    Revoked --> [*]
~~~

| Stage | What the System Must Protect | Common Mistakes |
|---|---|---|
| **Creation** | Accept sufficiently strong passwords not in breached lists | Enforcing predictable patterns or overly short max lengths |
| **Verifier storage** | Hash with a dedicated algorithm, unique salt, appropriate parameters | Storing plaintext, reversible encryption, or raw SHA-256 |
| **Login** | Verify password, account state, and attempt limits | Allowing unlimited guessing, leaking account existence |
| **Password change** | Prove account control and intent to change | Relying solely on a stolen session |
| **Reset** | Recovery token that is time-limited, purpose-bound, single-use | Weak or reusable tokens |
| **Revocation** | Invalidate old verifier, review active sessions and tokens | Password changed while attacker's sessions remain valid |

Never use the same password or verifier across multiple accounts provisioned by a service. Each account must have an independent salt; the same password chosen by two people must still produce two different verifier records.

## 4. Password Creation Policy: Prioritize Length and Unbreached Passwords

Users often encounter rules like "must include one uppercase letter, one number, and one special character." Overly rigid composition rules lead to predictable patterns such as appending `1!` to the end of a familiar word. A sound policy evaluates **length**, **guessability**, and **known breached passwords**, alongside user experience.

### Design Principles

- **Prioritize long passwords or passphrases:** support sufficiently long passwords, including spaces, and document any technical limits openly. Choose minimum thresholds suited to applicable standards and whether MFA is present.
- **Block breached or commonly used passwords:** check against breached password lists, overly common variants, and contextually guessable values; design lookup mechanisms so passwords are not leaked to external services.
- **Allow password managers:** support pasting, autofill, and randomly generated passwords. Blocking paste pushes users toward simpler, weaker passwords.
- **Avoid arbitrary periodic forced rotation:** require changes when there are signs of exposure, specific risks, or applicable regulations; frequent rotation without cause encourages predictable incremental variations.
- **Do not keep "secret" rules client-side only:** UI validation may guide the user immediately, but the server must re-validate the policy.
- **Handle Unicode consistently:** the same character string must be encoded/normalized under a clear policy at both creation and verification; avoid silently truncating or altering passwords in ways that confuse users.

For example, the phrase `Con meo ngu tren ghe xanh` is longer than a short password with special characters, yet is **not automatically strong** if it is a common sentence an attacker could guess. A password manager generating independent strings per service is typically a strong option; passphrases should consist of sufficiently randomly chosen words.

### What Not to Do

| Practice | Why It Is Problematic | Alternative |
|---|---|---|
| Accepting only 8 characters or truncating longer passwords | Shrinks the search space and can cause unintended collisions | Support long inputs and handle KDF limits safely |
| Banning spaces or "unusual" characters without reason | Blocks passphrases and many languages | Publish only genuinely necessary character/technical limits |
| Suggesting "CompanyName@2026" for every employee | Creates a shared predictable pattern | Use unique, random passwords or passphrases |
| Emailing back the old password | Requires the system to recover plaintext passwords | Provide a secure password reset flow |
| Forcing monthly password changes regardless of risk | Users resort to incrementing trailing digits | Change upon suspected breach, use monitoring and MFA |
| Using password hints containing part of the secret | Leaks clues to attackers | Use password managers and controlled recovery |

## 5. Never Store Passwords in Plaintext

The server **does not need to recover the original password** to check whether the user entered it correctly. The system should generate a **password verifier** using a dedicated key derivation / password-hashing function (password hashing/KDF) with a **unique random salt** per password.

### Why Raw SHA-256 Is Not Enough

General-purpose hash functions like SHA-256 are designed to run fast. If a database leaks, an attacker can test vast numbers of candidate passwords offline and rapidly match them against stolen hashes. Human passwords generally have much lower entropy than random keys, making guessing speed a critical issue.

Password-hashing functions such as **Argon2id**, **scrypt**, or **bcrypt** are designed to make each guess consume more resources. **Argon2id** allows configuring memory and time costs; specific parameters must be tuned to server capacity, login load, and desired security level. When using bcrypt, mind its **byte**-level input length limit to avoid silent password truncation.

### How Do Salt, Hash, and Pepper Differ?

| Component | Secret? | Purpose |
|---|---|---|
| **Password** | Yes | Evidence known by the user |
| **Salt** | No | Unique random value per verifier, ensuring identical passwords do not necessarily yield identical hashes |
| **Password hash/KDF output** | Needs protection | Data enabling the server to verify a password; if exposed, still subject to offline guessing attacks |
| **Work factor / KDF parameters** | No | Specifies the computational cost of each hash and verification |
| **Pepper (optional)** | Yes | Additional secret stored separately from the verifier store, raising the barrier if only the DB is compromised |

Illustrative record format:

~~~text
account_id: 824
password_verifier: <algorithm-and-parameters>$<salt>$<derived-hash>
password_updated_at: 2026-11-22T05:00:00Z
~~~

This value is a **conceptual representation**, not a mandatory storage format; many libraries encode the algorithm, salt, and parameters inside their own standard formatted string. **Never add a `password_plaintext` column** for checking, re-sending, or customer support.

### Verifier Creation Flow

~~~text
User sets password
    |
    v
Server checks policy and risky password list
    |
    v
Generate unique random salt for this password
    |
    v
verifier = PasswordKDF(password, salt, params)
    |
    v
Store {algorithm, params, salt, verifier} under access control
    |
    v
Clear plaintext references early when possible; never log password
~~~

Some systems use a **pepper** placed in an HSM/KMS or secret service separate from the database. A pepper must be managed as a real secret, with a rotation and incident recovery plan. A pepper is an additional layer and **does not replace** unique salts and a dedicated KDF.

### Tuning Parameters and Upgrading Algorithms

Too low a KDF cost lets attackers test passwords faster if verifiers leak; too high a cost can create bottlenecks or be abused to exhaust server resources. Measure actual load, limit concurrent verifications, and account for system capacity. You can store the algorithm/parameter version in the record to **upgrade the verifier upon a successful login**, while the current password is briefly available during processing.

Do not invent a custom "password hash" by chaining multiple rounds of SHA-256, MD5, or ad-hoc encryption. Use a well-maintained cryptographic library with reviewed configuration and input handling.

## 6. Verifying Passwords at Login

During a login request, the server must:

1. Receive the identifier and password over HTTPS; never place passwords in URLs, query strings, or logs.
2. Apply rate limiting and attempt controls appropriate to the context.
3. Look up the account and corresponding verifier, while avoiding revealing account existence solely via distinguishable error messages or response times.
4. Compute/verify the KDF via a dedicated library that mitigates leaks from unsafe comparisons.
5. Evaluate account status: active, not disabled or suspended; check any device or access constraints.
6. Require an additional factor if MFA policy or a sensitive operation demands it.
7. Only after all conditions are met, issue or elevate the trust level of the session/token.
8. Log the event as needed without recording the password or verifier value.

### Pseudocode Describing Backend Responsibilities

~~~typescript
// Pseudocode: the security helpers here are trusted components;
// use vetted libraries and policies in a real implementation.
async function login(identifier, password, requestContext) {
  await enforceLoginRateLimits(identifier, requestContext);

  const account = await findAccountForLogin(identifier);
  const verifier = account?.passwordVerifier ?? DUMMY_VERIFIER;
  const matched = await passwordHasher.verify(password, verifier);

  // DUMMY_VERIFIER helps reduce existence/non-existence branch differences;
  // it does not guarantee eliminating all side channels and KDF cost must be considered.
  if (!account || !matched || account.status !== "ACTIVE") {
    await recordLoginFailureSafely(identifier, requestContext);
    return genericAuthenticationFailure();
  }

  if (await needsMfa(account, requestContext)) {
    return createShortLivedMfaChallenge(account.id, requestContext);
  }

  const session = await issueNewSession(account.id, requestContext);
  return session;
}
~~~

**Never issue a full session before passing required MFA steps.** If a temporary session is used to complete an MFA challenge, that session must only be allowed to call endpoints needed for the challenge, with a short timeout and replay protection.

Verifier comparison should be provided by the chosen library; custom implementations easily suffer from timing side channels, encoding bugs, or unsafe parameter selection. A UI must also never be allowed to send a `passwordValid=true` flag for the backend to trust.

## 7. Three Attack Categories Against Passwords

Threat modeling must distinguish between **online guessing**, **offline cracking**, and **direct theft**.

| Attack Category | How It Works | Primary Risk Mitigations |
|---|---|---|
| **Online guessing / brute force** | Sending many candidate passwords to the login endpoint | Rate limiting, bot protection, monitoring, MFA, risk signals |
| **Password spraying** | Trying a few common passwords across many accounts | Cross-account/IP pattern monitoring, breached-password checks, strong auth |
| **Credential stuffing** | Using username/password pairs leaked from other services | Block breached passwords, MFA/passkeys, anomaly monitoring |
| **Offline cracking** | Stealing password verifiers and testing passwords on the attacker's machine | Unique salt, properly tuned KDF, DB and extra secret protection |
| **Phishing** | Faking a login page so users enter their password | Phishing-resistant passkeys/WebAuthn, domain awareness, suitable MFA |
| **Malware / keylogger** | Capturing the password during entry or extracting it from the device | Device protection, session management, reducing password reliance |
| **Replay** | Reusing a captured secret to log in | No password sharing, MFA, risk controls, recovery/revocation |
| **Account enumeration** | Probing account existence via responses or processing times | Consistent error messages, throttling, minimizing flow discrepancies |

### What to Understand About Phishing and Replay

A password is a **reusable secret**. If an attacker learns the password, they can submit it repeatedly until it is changed or other protections intervene. HTTPS only prevents eavesdropping in transit; it does not stop a user from typing their password into a spoofed site.

SMS or TOTP app OTPs raise the bar compared to passwords alone, yet remain vulnerable to real-time phishing where an attacker relays the code as soon as the user enters it. **Passkeys/WebAuthn** use cryptographic proof bound to the service origin, providing stronger resistance against this class of phishing. For high-risk resources, evaluate phishing-resistant methods and step-up authentication rather than relying solely on passwords.

### Preventing Abuse Without Creating Self-Inflicted Denial of Service

Rate limiting by a single IP alone is insufficient because bots can distribute requests. Likewise, permanently locking an account after a few failed attempts lets an attacker lock out legitimate users. A balanced design typically combines:

- Tracking by account, access source, and behavioral patterns.
- Adaptive rate limiting and sensible backoff/cooldown periods.
- MFA or additional challenges for risky attempts.
- Alerts for suspicious activity via a secure channel.
- Managing KDF load so the login endpoint does not become a CPU/memory exhaustion vector.

When logging, keep investigative data strictly to what is necessary, avoiding storing passwords, OTP codes, tokens, or excessive identifying data.

## 8. How Do Password Change and Password Reset Differ?

A **password change** typically originates from a user who currently controls the account. A **password reset** occurs when the user cannot supply the current password or must recover from a suspected compromise. The two flows have different authentication requirements.

### Changing Password While Logged In

Reference steps:

1. Verify the current session and policy allowing the user to change credentials.
2. Require reauthentication with the current password or an appropriately strong method, especially for older sessions or risky signals.
3. Check the new password against current policy; reject breached or non-compliant passwords.
4. Generate a new verifier with a fresh salt, store it in a controlled transaction, and invalidate the old verifier.
5. Consider revoking existing sessions/refresh tokens, especially when changing due to suspected compromise.
6. Send a change notification through an appropriate channel without including the new password.

### Resetting a Forgotten Password

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant A as Authentication service
    participant M as Recovery channel
    U->>A: Request reset (identifier)
    A-->>U: Neutral response, do not disclose account
    A->>M: Send short-lived code/link if eligible
    M-->>U: Receive code via recovery channel
    U->>A: Submit code and new password over HTTPS
    A->>A: Check purpose, expiry, status, reuse prevention
    A->>A: Write new verifier and consume code atomically
    A-->>U: Confirm and require re-login per policy
~~~

**Recovery tokens** must be sufficiently random, short-lived, bound to the exact account and purpose, and unusable after consumption. Hashing the stored token can limit exposure. Every token usage must be verified server-side; avoid embedding secrets into third-party URLs or exposing tokens in logs, referrers, and analytics systems.

A password reset **does not automatically reinstate** an account suspended for an incident or disabled via HR offboarding. Before accepting a reset, check account status and required assurance level. For critical accounts, merely possessing an email inbox may not be sufficient to permit changing the password or disabling MFA.

### The Session Problem After a Change or Reset

The new password replaces the old verifier, yet **does not automatically invalidate** all previously issued sessions or tokens. Those are access artifacts distinct from the password credential. The system needs an explicit strategy for server-side sessions, refresh tokens, unexpired access tokens, SSO sessions, and remembered devices.

When compromise is suspected, forcing a password change alone is not enough if an attacker has added a passkey, changed the recovery email, or retained an active session. Review credentials, identity links, and recently modified permissions.

## 9. Passwords in a System with MFA, Passkeys, and SSO

Password credentials rarely stand alone in modern platforms. Selection must be based on resource protection level and risk.

| Context | Role of Password | Design Considerations |
|---|---|---|
| Standard application | Primary login factor | Strong KDF, guessing resistance, session protection |
| Password + TOTP | One of two factors | Do not issue full session before MFA; mitigate real-time phishing |
| Password + passkey | Can be an auxiliary method or fallback path | Do not let a weak password path undermine passkey protection |
| IdP/SSO login | Managed by the identity provider | App verifies federated tokens/sessions; does not collect IdP passwords itself |
| Administrative accounts | May be restricted or require strong step-up | Prioritize phishing-resistant auth and controls on sensitive operations |
| Service accounts | Generally should not use interactive human passwords | Use workload identities, short-lived keys, or suitable certificates |

Never treat an OpenID Connect **ID token** as a password or an arbitrary access token. Different tokens serve different purposes; resource services must still verify validity and access rights. When using SSO, applications should not ask users to re-enter their IdP password into a separate form for "extra verification," as that creates an unnecessary secret-harvesting point.

Protecting actions like changing a payout account or granting admin privileges often requires **step-up authentication** and verifying action intent close to execution time. A valid password entered hours earlier does not necessarily provide sufficient assurance for a very high-risk request.

## 10. Storage and Verification Design: End-to-End Example

Suppose a learning platform has student, instructor, and administrator accounts. Students set a password at registration; instructors and administrators also require MFA. The backend is the sole authority permitted to verify credentials and issue sessions.

### Registration Flow

~~~text
POST /signup
  username, password

Backend:
  1. Check account creation permissions and prevent bulk signups.
  2. Validate username and password policy.
  3. Generate password verifier using PasswordKDF with a unique salt.
  4. Store account in pending-activation state if needed.
  5. Send invitation or verify contact channel with a one-time token.
  6. Never return password, salt, or verifier in the response.
~~~

### Login Flow

~~~text
POST /login
  identifier, password

Backend:
  1. Apply attempt controls.
  2. Look up account, verify password using KDF library.
  3. Check account status.
  4. Enforce MFA if role or risk requires it.
  5. Issue new session with bounded lifetime and assurance level.
  6. APIs verify both session/token and per-resource access permissions.
~~~

### Password Change Flow

~~~text
POST /me/change-password
  currentPassword, newPassword

Backend:
  1. Verify session, change policy, and reauthentication level.
  2. Verify currentPassword or permitted alternative evidence.
  3. Validate newPassword and generate new verifier.
  4. Write verifier, credential version, and audit event.
  5. Revoke or review existing sessions/tokens per policy.
  6. Notify of change; do not write password data to logs.
~~~

**Takeaway from the example:** the same credential is used across multiple flows, yet the **decision conditions** differ. Password reset must not reuse the password change endpoint while bypassing evidence checks. Furthermore, every resource API must enforce policies server-side; password verification is one authentication step, not the entirety of access control.

## 11. Failure Scenarios to Test

| Test Scenario | Expected Behavior |
|---|---|
| Repeated wrong passwords | Abuse controls engaged; unlimited attempts blocked |
| Non-existent identifier | Account existence not leaked via error text or glaring response differences |
| Correct password on a suspended account | No full session issued |
| MFA-required account with only password entered | Access to protected APIs denied |
| Long password with spaces / valid Unicode characters | Not silently truncated; handled consistently |
| Password on a breached password list | Rejected per policy at creation/change |
| Two accounts choose the same password | Separate salts/verifiers stored; no identical outputs from salt reuse |
| Already-used reset token re-submitted | Rejected; password not changed a second time |
| Expired reset token or wrong account | Rejected |
| Password reset for a disabled account | Status constraints respected; account not automatically reactivated |
| Password change while a session is suspected compromised | Reauthentication enforced and sessions/tokens handled per risk policy |
| Verifier database leak | No plaintext passwords; KDF/salt hinders offline guessing |
| Client sends `passwordVerified=true` | Server ignores client-asserted value and verifies itself |
| Valid JWT without object permission | API denies access per authorization |

## 12. Case Analysis Exercise

**Context:** An application allows registration with email and password. The system stores `SHA256(password)` in the database with no rate limiting; after five wrong logins, the account is permanently locked. Users can click "Forgot password," receive a link valid for three days and reusable multiple times. Upon reset, all old sessions remain usable. Administrators are required to enter an SMS OTP.

**Task:** Identify the weaknesses and propose changes across each boundary.

Analysis hints:

1. **Verifier store:** Raw SHA-256 is far too fast for human passwords. Use a dedicated KDF with unique salts and appropriate parameters; plan migration/upgrade for legacy verifiers.
2. **Login:** Apply throttling, distributed-attack monitoring, and MFA where needed. Permanent lockout after a few errors can be abused to cause denial of service.
3. **Recovery:** Tokens must be random, purpose-bound, short-lived, and single-use; protect the delivery channel and rate-limit requests.
4. **Post-reset sessions:** Have a strategy to revoke and review sessions, tokens, devices, and newly added authentication methods.
5. **Administrators:** SMS OTP improves on password-only, but remains vulnerable to phishing, SIM swapping, or message interception; consider passkeys/WebAuthn with an equivalently assured recovery process.
6. **Resources:** Even with secure login, APIs must still check permissions at the resource and action level.

**Reflection question:** If all accounts migrate to passkeys while still allowing email-based reset without additional safeguards, what risks remain? Describe an account takeover scenario via the recovery path and propose how to harden that path.

## 13. Checklist for Password Credentials

- [ ] Distinguish identifier, password, verifier, session/token, and access permissions.
- [ ] Passwords are received only over protected channels; never placed in URLs, logs, or analytics tools.
- [ ] Server verifies passwords via a dedicated library, never trusting client-reported results.
- [ ] Enforce appropriate length policies, block breached passwords, and support password managers and passphrases.
- [ ] Data store keeps no plaintext; uses a dedicated KDF, unique salts, and periodically reviewed parameters.
- [ ] Manage pepper outside the verifier store if deployed, with a rotation plan.
- [ ] Login includes attempt limits, credential stuffing / password spraying monitoring, and account enumeration mitigation.
- [ ] Never issue a full session before MFA or mandatory authentication conditions succeed.
- [ ] Password change and password reset enforce distinct permissions, evidence, and status checks.
- [ ] Recovery tokens are single-use, short-lived, and bound to the exact purpose/account.
- [ ] After a change due to suspected compromise, handle existing sessions, tokens, and other authentication methods.
- [ ] Disabled accounts cannot be reactivated outside an authorized process.
- [ ] APIs continue checking per-resource permissions rather than inferring access solely from a correct password.
- [ ] Tests cover long passwords, Unicode, non-existent accounts, distributed brute force, and replay scenarios.

## Remember

A password credential is a **shared secret evidence that can become known and reused**. Using it safely requires three layers throughout its lifecycle: **hard-to-guess, unbreached passwords**, **verifiers protected by a dedicated KDF with unique salts**, and **abuse-resistant verification, change, and recovery workflows**.

Passwords do not on their own solve phishing, session theft, or access control. Secure authentication design must combine MFA or passkeys where appropriate, protect sessions/tokens, manage account status, and enforce authorization at the resource service.
