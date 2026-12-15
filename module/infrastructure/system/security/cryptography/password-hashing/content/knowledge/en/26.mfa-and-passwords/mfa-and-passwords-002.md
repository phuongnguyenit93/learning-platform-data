# MFA Does Not Replace Secure Hashing: Two Defense Layers for Two Attack Models

**MFA** (*multi-factor authentication*) requires users to prove access using multiple independent **authentication factor categories**, such as a password (something the user knows) and a registered device/security key (something the user has or controls). MFA can significantly reduce the risk of an attacker signing in online merely by knowing a password. However, **MFA does not replace storing passwords with secure password hashing**.

Why? When an adversary obtains a **copy of the database containing password hashes**, they can guess passwords **offline on their own hardware**. Those attempts never go through the application's MFA screen. If the system stores `MD5(password)`, `SHA256(password)`, or a password hash with an excessively low cost, the adversary can test vast numbers of candidate passwords very quickly. MFA may still block them from signing in directly if the second factor is properly enforced, but it **does not make the leaked hashes any harder to crack**.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to understand how to store and verify passwords against offline guessing, distinguish one-way password hashing from general encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2, use salts, tune computational cost, upgrade hashes, and protect sign-in paths. This lesson belongs to the **MFA and passwords** chapter and focuses on the principle: **password KDFs and MFA protect different weaknesses; both must be designed properly if accounts still allow password-based sign-in**.

## 1. Accurately Distinguishing the Two Defense Layers

| Defense Layer | Primary Purpose | Where Does It Operate? | What Does It Not Directly Solve? |
|---|---|---|---|
| **Password KDF with salt and work factor** | Raises the cost of guessing passwords from leaked hashes | During hash **creation/verification** and against offline adversaries | Does not stop someone who knows the right password from logging in online |
| **MFA** | Requires additional evidence before **completing authentication** | Sign-in flows, factor changes, and sensitive actions | Does not change the computational cost of cracking exposed database hashes |
| **Rate limiting and bot controls** | Restricts attempt volume through public endpoints | Online systems | Does not directly limit adversaries testing hashes on private hardware |
| **Session/token management** | Prevents reuse of access privileges post-authentication | Cookies, access tokens, refresh tokens, and APIs | Does not give weak passwords higher entropy |
| **Account recovery protection** | Prevents account takeover via easily spoofed procedures | Password resets, lost MFA, email or device changes | Does not replace KDFs or MFA during normal sign-in |

Each layer has a different **trust boundary**. Missing one layer cannot be cured by increasing the presence of another. For instance, forcing users to enter an OTP on every login does not make `SHA256(password)` an appropriate password hash; conversely, well-configured Argon2id does not protect a user tricked into entering both their password and OTP on a phishing site.

### Three Goals That Must Not Be Conflated

1. **Protecting stored secrets:** if a credential record is copied, an adversary must pay a heavy computational cost per password guess.
2. **Preventing unauthorized logins:** a valid or leaked password alone is insufficient to grant a full-privilege session when MFA is required.
3. **Preserving access across the account lifecycle:** enrollment, password changes/resets, MFA recovery, and session revocation must all uphold the same defense model.

## 2. Online and Offline: Two Distinct Attack Paths

### 2.1. Online Guessing

An adversary sends sign-in requests directly to the application:

~~~text
Attacker -> POST /login(identifier, guessedPassword)
Server   -> looks up credential
Server   -> verifies password via KDF
Server   -> if valid, challenges for MFA per policy
Server   -> grants full session only after MFA completes
~~~

This is where **rate limiting, MFA, anomaly detection, and session management** take direct effect. The adversary must interact with the server and is observed or throttled by online controls.

### 2.2. Offline Cracking

If the credential table is exfiltrated, the adversary can run locally:

~~~text
stolenRecord = {
    algorithm: "pbkdf2-hmac-sha256",
    salt: "...",
    iterations: "...",
    derivedKey: "..."
}

for candidate in attackerPasswordList:
    result = PBKDF2(candidate, stolenRecord.salt, storedIterations)
    if result matches stolenRecord.derivedKey:
        candidate is a likely valid password
~~~

No request hits the application during each guess. Therefore, **no MFA prompt is asked in the loop**, login rate limits do not throttle guess speed, and users may see no failed-password alerts.

Password KDFs are designed so each guess consumes extra CPU and, for memory-hard algorithms, RAM as well. A **unique salt** prevents reusing one precomputed result across all accounts sharing a password, though a public salt **does not stop** testing candidates against that specific salt.

### 2.3. Does Guessing a Password Equal Account Takeover?

**Not necessarily.** If every login and recovery path enforces an independent factor, knowing the password is not enough to enter the account. MFA delivers high value at this step.

However, a known password still creates major risks because:

- Users may **reuse** it on other services without MFA.
- Certain **legacy, API, recovery, or trusted-device paths** may not enforce full MFA.
- Adversaries can trick users into approving an MFA prompt or steal a post-login session.
- Leaked hashes can expose duplicate patterns or reveal passwords before systems upgrade.
- Accounts can be taken over by **changing email, disabling MFA, or resetting passwords** if recovery workflows are weak.

Key point: **MFA reduces the exploitability of a guessed password for sign-in**, rather than making cracking exposed hashes more expensive.

## 3. Threat Model: Scenarios MFA Cannot Fix

| Scenario | How Does MFA Help? | What Does Password Hashing Still Need? |
|---|---|---|
| Database of hashes and salts is stolen | Can block online logins with guessed passwords if MFA is strictly enforced | Unique CSPRNG salt, appropriately tuned password KDF, DB/backup controls |
| System stores `SHA256(password)` directly | May block some takeover attempts after passwords are cracked | **Must redesign hashing**; MFA does not slow down SHA-256 |
| Users reuse passwords on other services | Reduces risk of login to the current service | Breached-password checks, unique password support, and proper KDF |
| Adversary has password and phishes OTP | OTP-based MFA can be phished in real time | KDF must remain strong; prefer phishing-resistant factors when feasible |
| Adversary steals refresh token/session cookie | Second factor may already have been satisfied earlier | Session management, token revocation, and step-up auth; KDF cannot replace these |
| Support disables MFA when caller gives personal info | MFA is bypassed via the recovery path | Strong recovery design, no exposure of password hashes or arbitrary overrides |
| Bot registrations overload KDF | Login MFA does not stop bots registering before accounts exist | Concurrent KDF limits, rate limits, never auto-lower work factors |
| Attack exposes plaintext on app server during login | MFA may curb some logins but does not hide plaintext in memory/logs | Input secret controls, endpoint and infrastructure hardening |

No single algorithm or authentication factor solves every row in the table. Architecture requires **defense in depth**, not a choice between "enable MFA" and "store passwords properly".

## 4. Secure Password Hashing Is an Independent Requirement for Password-Enabled Systems

A system using passwords must still store password hashes via a properly chosen and configured **password-based key derivation function (password KDF)**.

### Fundamental Requirements

- **Never store plaintext passwords** or decryptable password ciphertexts for normal verification.
- **Never use raw** MD5, SHA-1, or SHA-256 for human passwords, even when every account has MFA enabled.
- Generate a **fresh random salt via CSPRNG for every hash**. Salts do not need to be secret and are typically embedded in the hash string.
- Choose a **work factor** expensive enough relative to operational budgets and offline guessing risks; benchmark on target hardware and review over time.
- Store **algorithm, version, parameters, salt, and digest** in a self-describing format or versioned schema.
- Use a dedicated `verify` API to check passwords against the **stored salt and cost**; do not hash with a new salt at login time.
- After successful verification, if an old hash fails current policy, **rehash with a fresh salt** and conditionally update the credential.
- If using a **pepper** as a server-side secret, manage it separately from the database with rotation/recovery policies; pepper replaces neither salt nor MFA.

### Comparing Common KDFs

| Algorithm | Relevant Configuration | Characteristics | Operational Notes |
|---|---|---|---|
| **Argon2id** | Salt, memory cost `m`, time cost `t`, parallelism `p` | Memory-hard, typically preferred for new systems when feasible | Bound peak RAM and concurrent operations |
| **bcrypt** | Built-in 128-bit salt, cost | Tunable computational cost password hash | Many implementations process only the **first 72 bytes**; enforce byte/Unicode policies |
| **scrypt** | Salt, `N`, `r`, `p`, output length | Memory-hard with CPU/RAM parameters | Monitor memory usage, cap cost read from stored records |
| **PBKDF2-HMAC** | Salt, PRF, iterations, `dkLen` | Suits specific platform/compliance requirements | Primarily CPU-bound; lacks memory hardness like Argon2id/scrypt |
| **Raw SHA-256** | No dedicated work factor | Very fast hash | **Unsuitable for password storage**, even with MFA |

There is no simple conversion formula equating `bcrypt cost=12` to an Argon2id or PBKDF2 configuration across all hardware. Selected values must follow applicable policy, library behavior, hardware, and real benchmarks.

### Salt, Work Factor, and MFA Do Three Different Jobs

Suppose two accounts share the same password `P` with different salts:

~~~text
hash_A = Argon2id(P, salt_A, m, t, p)
hash_B = Argon2id(P, salt_B, m, t, p)
~~~

Normally `hash_A` and `hash_B` will differ. Salts prevent direct comparison and result reuse across records; **m/t/p** raise the cost of computing a single guess; **MFA** adds an online requirement for using the account. None of these layers increase the intrinsic entropy of a weak password like `123456`.

## 5. Password Hashes Are Not Decryptable Encryption

Password hashing uses a one-way derivation function. During verification, the system recomputes or uses a library to match against the stored record:

~~~text
validPassword = passwordHasher.verify(storedEncodedHash, submittedPassword)
~~~

There is no `decrypt(storedHash)` operation to recover the original password. This is completely different from **symmetrically encrypting** a password string and decrypting it to compare against user input. If a shared decryption key is compromised, many users' passwords can be recovered immediately.

MFA cannot fix the flaw of storing **decryptable passwords**. If an attacker obtains plaintext passwords or the decryption key and ciphertexts, they can reuse those passwords elsewhere, exploit non-MFA paths, or trick users into approving the second factor.

**Note:** certain MFA secrets, such as TOTP seeds, must be reusable to verify codes and therefore have different storage needs than password hashes. Do not mechanically apply "hash everything one-way" to TOTP and break verification. TOTP secrets require encryption at rest, strict read permissions, key management, and leak prevention; human passwords still require a one-way password KDF. For **high-entropy random recovery codes**, storing a digest/HMAC for one-time matching can be appropriate.

## 6. What Factors Truly Constitute MFA?

True MFA combines **distinct factor categories**, rather than simply asking for multiple pieces of information from the same category. The three classic categories are:

1. **Something you know:** password, PIN, or secret memorized by the user.
2. **Something you have:** registered device/security key or authenticator.
3. **Something you are:** biometric characteristic used within an appropriate protocol.

Two passwords or a password plus a security question are both **knowledge** factors and do not magically become strong MFA just because two fields are entered.

### Common Methods

| Additional Method | Capabilities and Limitations | Notes Regarding Passwords |
|---|---|---|
| **WebAuthn/FIDO2 security key or passkey** | Can resist phishing via origin/RP binding when implemented properly | Password hashes must still be strong **if password login remains supported** |
| **TOTP from authenticator app** | Time-based rotating codes, independent of SMS | Vulnerable to real-time phishing; enforce attempt limits and anti-replay |
| **Push approval** | Convenient, but vulnerable to approval spamming (*MFA fatigue*) | Bind action/device; require deliberate confirmation, never auto-approve |
| **SMS OTP** | Ubiquitous, easy to roll out broadly | SIM swap/channel hijack and phishing risks; not automatically the strongest factor |
| **Email OTP/link** | Can assist certain flows | Not truly independent if email is compromised or shares the same password |
| **Single-use recovery codes** | Pre-issued backup path when factors are lost | Protect like recovery secrets, rate-limit attempts, and revoke after use |

**Phishing-resistant MFA** is worth prioritizing for sensitive accounts, especially under credential-harvesting threats. However, saying "we enabled passkeys" does not fix a weak password database if the application still keeps password login enabled and verifies old password hashes.

### MFA Does Not Guarantee "Absolute Security"

Adversaries can steal a session cookie, manipulate recovery workflows, trick users into approving push prompts, or compromise an already-logged-in device. Thus, MFA must be paired with session management, login alerts, factor-change protections, and anomaly evaluation.

## 7. Designing the Login Flow: Two Steps, One Authorization Decision

A login flow with password and MFA can be visualized as:

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Auth Service
    participant DB as Credential Store
    participant KDF as Password Verifier
    participant MFA as MFA Verifier
    participant Session as Session Manager

    U->>API: Identifier + password over TLS
    API->>API: Validate input, rate limit, risk signals
    API->>DB: Look up password hash and metadata
    DB-->>API: Stored hash or safe branch when account absent
    API->>KDF: Verify password using stored salt/cost
    KDF-->>API: Password valid/invalid
    alt Invalid password or no account
        API-->>U: Generic login failure
    else Valid password
        API->>Session: Create pre-MFA state with very narrow privileges
        API-->>U: Request additional factor per policy
        U->>API: Submit MFA challenge response
        API->>MFA: Verify challenge bound to account/session
        MFA-->>API: MFA valid/invalid
        alt MFA invalid or expired
            API-->>U: Reject/rate-limit, do not issue full session
        else MFA valid and account eligible
            API->>Session: Complete auth and issue appropriately scoped session
            Session-->>U: Login result
        end
    end
~~~

**Never issue a full-privilege access token right after the password succeeds and mark "MFA pending" on the client.** If that token can call sensitive APIs before the user completes the second factor, MFA is merely a UI screen rather than a security boundary.

A safer model includes:

- **Pre-MFA state** with restricted scope, permitting only completing or aborting authentication.
- **Challenge bound to account, temporary session, and action**, with TTL, attempt cap, and replay protection.
- **Server-side authorization** based on completed authentication state, ignoring client-sent flags like `mfaPassed=true`.
- **Issuing a full-privilege session only** after verifying password, MFA, and account eligibility.
- **Tracking session assurance** during sensitive actions, avoiding stale authentication for email changes, MFA removal, or credential updates.

## 8. Pseudocode: Password KDF and MFA Must Be Independent Yet Coordinated

The following example is **technology-agnostic pseudocode** highlighting protective steps. It is not production code to copy verbatim.

~~~text
function beginPasswordLogin(identifier, password, request):
    enforceTLSAndRequestSizeLimits(request)
    enforceLoginRateLimit(identifier, request.riskSignals)
    account = findAccountByNormalizedIdentifier(identifier)
    credential = account ? account.passwordCredential : approvedDummyCredential
    validateStoredHashFormatAlgorithmAndCost(credential)

    withBoundedKdfPermit():
        passwordValid = passwordHasher.verify(
            credential.encodedHash,
            encodeByCredentialPolicy(password, credential.encodingVersion)
        )

    if not account or not passwordValid or not account.isAllowedToSignIn():
        auditFailureWithoutPasswordOrMfaSecret()
        return genericLoginFailure()

    # Authentication incomplete: only permitted to proceed with MFA challenge.
    if account.requiresMfa():
        partial = issueShortLivedRestrictedAuthenticationState(
            accountId = account.id,
            factorCompleted = "password",
            allowedAction = "complete-mfa"
        )
        return requestMfaChallenge(partial)

    return finishAuthenticationUnderApprovedPolicy(account, request)

function completeMfa(partialAuth, submittedFactor, request):
    enforceMfaRateLimitAndChallengeTtl(partialAuth, request)
    requireValidRestrictedAuthenticationState(partialAuth)
    account = loadAccountWithSecurityVersion(partialAuth.accountId)
    requireCorrectChallengeBindingAndCurrentAccountPolicy(account, partialAuth)

    verified = approvedMfaVerifier.verifyAndConsume(
        account,
        partialAuth.challenge,
        submittedFactor
    )
    if not verified:
        return genericAuthenticationFailure()

    invalidatePartialAuthState(partialAuth)
    return issueFullSessionAfterAllChecks(account, request)
~~~

**Key points:**

- When verifying a password, use the **stored salt/cost**, never generate a new salt.
- When an account does not exist, response and timing must be evaluated to mitigate account enumeration; a dummy credential can help, though CPU/RAM usage must still be bounded.
- `MFA.verifyAndConsume` must handle **one-time challenges/codes/recovery codes** appropriately for the method. Never accept a reused OTP when the protocol demands replay resistance.
- A partial session must not be permitted to **change passwords, disable MFA, add emails, access data, or call business APIs**.
- After both factors succeed, still verify account disabled/locked status, risk state, force-reset flags, and session issuance policies.
- Backend errors (database/KMS/MFA provider) must **fail closed**; never skip the second factor simply because an OTP service fails to respond.

## 9. Node.js Example: Hashing and Verifying Passwords Independently of MFA

This example uses the high-level `argon2` package in Node.js to illustrate that **passwords are hashed separately**, while MFA is orchestrated at another authentication layer. Install the proper library and configure parameters from benchmarked policies before production use.

~~~javascript
import argon2 from "argon2";

// Illustrative parameters; not a default guaranteed for every environment/standard.
const passwordHashPolicy = {
  type: argon2.argon2id,
  memoryCost: 65_536,     // KiB
  timeCost: 3,
  parallelism: 1
};

export async function createPasswordHash(newPassword) {
  // argon2.hash generates a new random salt via the library.
  // Calling code must enforce input size/encoding limits and concurrency bounds.
  return argon2.hash(newPassword, passwordHashPolicy);
}

export async function verifyPassword(storedEncodedHash, suppliedPassword) {
  // Verifies using salt/m/t/p stored inside encodedHash.
  // The record must have its algorithm/version/cost validated before running the KDF.
  try {
    return await argon2.verify(storedEncodedHash, suppliedPassword);
  } catch (error) {
    // Classify internal errors in a real system; do not expose details to the client.
    return false;
  }
}

export function needsPasswordRehash(storedEncodedHash) {
  return argon2.needsRehash(storedEncodedHash, passwordHashPolicy);
}
~~~

This snippet only covers the password KDF layer. **Do not** hand-roll TOTP/WebAuthn verification with string comparisons here; use vetted MFA libraries enforcing challenge, expiry, origin/device binding, and protocol anti-replay checks.

A real API should separate responsibilities:

~~~text
PasswordCredentialService:
  hash(newPassword) -> encodedPasswordHash
  verify(storedHash, candidate) -> boolean
  needsRehash(storedHash) -> boolean

MfaChallengeService:
  issueChallenge(account, partialSession) -> challenge
  verifyAndConsume(challenge, factorResponse) -> result

AuthenticationOrchestrator:
  completeAllRequiredFactors()
  checkAccountSecurityPolicy()
  issueSessionOnlyAfterCompletion()
~~~

**Just because hashing code uses Argon2id does not mean the login flow is secure.** You must verify enforcement of cost bounds on legacy records, byte/Unicode handling, KDF resources, rate limiting, pre-MFA authorization, anti-enumeration, and bypass paths.

## 10. Securing MFA Data Differs from Securing Password Hashes

MFA methods have different secret types and storage contracts. Do not take "passwords must only be hashed" and assume all MFA artifacts should be stored identically.

| Data | Protection Recommendation | Why |
|---|---|---|
| User password | One-way password KDF, unique CSPRNG salt, work factor | Passwords are guessable; offline testing cost must be raised |
| TOTP shared secret | Protected by strictly managed encryption keys or suitable secrets vault | The verifier generally needs the secret to compute expected OTPs |
| WebAuthn public key / credential metadata | Store public key and protocol configuration metadata | Server verifies signatures; never stores authenticator private keys |
| High-entropy random recovery codes | Store appropriate digest/HMAC, single-use | Avoid raw recovery code storage and prevent replay |
| SMS/email OTP | Challenges with TTL and attempt limits; protect channel contents | Short codes can be guessed online without rate limits |
| Session cookie / refresh token | Access secrets requiring secure storage, transit, and policy rotation/revocation | An adversary with a token may not need password or MFA again |

For TOTP, using a shared secret **does not turn it into a user password**. They are two different secret classes with distinct verification models, requiring separate management and protection from exposure via logs, QR provisioning, backups, or support tickets.

## 11. MFA Can Be Disabled via Account Recovery

A common flaw is securing the login flow well while leaving recovery as a backdoor:

~~~text
Normal login:
  Password KDF verify -> MFA check -> full session

Weak recovery:
  "I lost my phone" + knowing email/date of birth
      -> support disables MFA
      -> sends reset link to new email
      -> adversary takes over account
~~~

To prevent this:

- **Separate password reset authority from MFA removal/re-enrollment authority.** A reset token must not automatically carry permission to alter every factor.
- Prioritize **pre-issued recovery codes**, backup MFA methods, or previously registered passkeys/devices.
- Never treat names, dates of birth, caller ID, or newly asserted email/phone numbers as sufficient proof to remove MFA.
- For high-privilege accounts, require **independent approval** or enhanced proofing per policy.
- Recovery challenges must have **narrow scope, TTL, one-time use**, and re-verification at commit time.
- Email/MFA changes may require alerts to **previously registered channels**, session controls, and cooldowns based on risk.
- Support actions must pass through least-privilege systems with auditing; never provide an unchecked "bypass MFA" button.

**Strong MFA with weak recovery is still a weak authentication system.** Similarly, strong password hashing cannot compensate for a reset flow using predictable tokens or easily social-engineered customer support.

## 12. Password Change, Reset, and Upgrade Flows on MFA-Enabled Accounts

### Changing Password Within an Authenticated Session

A password-change flow must check **permission for sensitive actions**, such as recent reauthentication, current password, and/or phishing-resistant factors depending on risk. Then:

1. Verify the old password using the **stored hash's salt/cost/algorithm**.
2. Validate the new password against policy, including breached or overly common passwords.
3. Hash the new password with a **fresh salt** and current KDF policy.
4. Commit the new record with `credential_version` and conditional updates to avoid races.
5. Revoke/adjust sessions and send security notifications per policy.

Having MFA enabled **is not a reason to keep weak legacy hashes or skip generating a fresh salt**.

### Resetting a Forgotten Password

Resets require dedicated authorization, typically via a high-entropy CSPRNG token with TTL, single-use enforcement, and a verified recovery channel. If separate MFA is required for recovery, enforce that policy. Never email plaintext passwords and never let resets automatically strip MFA.

Once the token is verified and the user sets a new password, generate a fresh KDF hash with a new salt. **Password reset authority does not equate to full data access** or permission to disable the second factor.

### Upgrading Hashes on Valid Login

If an account still holds low-cost bcrypt or legacy PBKDF2 iterations, continue to **verify against the old parameters**. After valid verification and completing required policy steps, generate a new hash with Argon2id or the target KDF using a fresh salt, then update via **CAS**:

~~~text
old = readCredential(accountId)
passwordMatched = oldKdf.verify(old.hash, submittedPassword)
if passwordMatched and requiredMfaCompleted:
    replacement = currentKdf.hash(submittedPassword) # Fresh salt
    updateOnlyIfCredentialVersionMatches(old.version, replacement)
~~~

Never run Argon2id over a bcrypt digest and pretend it is a proper hash of the raw password. Proper rehashing requires the **verified plaintext password just entered**; if no password is available, use the reset flow.

## 13. Login Sessions: Completing MFA Does Not Protect a Stolen Token

If an adversary steals a session cookie or refresh token **after** the user passes MFA, they can exercise login privileges without having to crack the password hash or pass the second factor themselves.

The system must:

- Use HTTPS and properly protected cookies/session tokens (e.g., `Secure`, `HttpOnly`, `SameSite` where appropriate).
- Bound session and refresh token lifetimes, implementing rotation/revocation per architecture.
- Distinguish **MFA completed**, **recent MFA**, and **reauthenticated for sensitive actions**; never assume a multi-day session has authority to disable MFA.
- Enforce **step-up authentication** for email changes, password changes, data exports, or high-risk actions.
- Provide alerting and revocation of other sessions upon suspected compromise or password reset.
- Never let a client set `mfa=true` and have the server accept it unverified.
- Manage tokens in downstream APIs: incrementing `credential_version` **does not automatically invalidate access tokens** unless consumers check epoch/revocation state.

This is why a product with Argon2id + MFA still requires serious session management. Those two mechanisms alone do not protect access tokens existing after successful authentication.

## 14. MFA Fatigue, Phishing, and "Trusted Devices"

### MFA Fatigue

If MFA push prompts can be triggered repeatedly once an adversary knows the password, users may grow exhausted and tap approve. Systems can limit challenge frequency, show meaningful login context, use transaction-bound confirmations where appropriate, and prefer phishing-resistant methods for high-assurance accounts.

**Do not spam push notifications** when users reject them: failed attempts must hit rate limits, raise risk alerts, and temporarily block abusive flows.

### Real-Time Phishing

TOTP or SMS OTPs can be phished on a fake site and relayed to the real site while still valid. Therefore, never equate "uses OTP" with "unphishable". WebAuthn/FIDO2 with proper origin/RP ID verification typically establishes much stronger binding to the genuine website.

### Trusted Device / Remember This Device

A "don't ask for MFA next time on this device" feature is **a policy exemption allowing a challenge to be skipped** under specific conditions, not a guarantee that weak passwords become safe. Device-trust data must be signed or appropriately bound/protected, TTL-limited, revocable, and never extended permanently across all devices or all actions.

**Note on legacy paths:** if a legacy login endpoint, old mobile app, API token, or support channel allows bypassing MFA entirely, evaluate it as a genuine account entry path. Overall security depends on **every path accepting passwords**, not only the primary web UI.

## 15. Compute Capacity: KDFs Are Expensive, MFA Does Not Replace DoS Defenses

Password KDFs must be costly enough to deter offline cracking, yet the server executes them on every online password check, including invalid bot requests.

Suppose an **illustrative** configuration:

~~~text
Argon2id:
  memoryCost = 65536 KiB  ~ 64 MiB per operation
  timeCost   = 3
  parallelism = 1

Max concurrent KDF per instance = 8
Configured KDF working memory  ~= 8 * 64 MiB = 512 MiB
~~~

512 MiB is only the **approximate configured working memory**, not total process RSS: there is overhead, heap, workers, stacks, OS memory, and CPU/memory-bandwidth contention. The limit of 8 operations is also illustrative, not a universal recommendation.

If bots send thousands of wrong-password requests, many requests **never reach MFA** yet still consume KDF capacity. Therefore you need:

- Rate limiting before the KDF by source, account, and risk signals, plus global quotas.
- Concurrency caps on running KDFs and bounded queues; avoid unbounded allocation under unauthenticated traffic bursts.
- Input size, encoding, and hash-format validation prior to expensive computation.
- Protection on registration, password-change, and reset flows that also compute KDF hashes.
- Never **silently lower work factors under high CPU**; adversaries could induce load to force weak hashes.
- Monitor p50/p95/p99 latency, CPU/RAM, queue wait times, rejection rates, and impact on legitimate users.

**MFA does not shield the server from password KDF costs if the password is checked before MFA.** Plan capacity across the entire login path.

## 16. Common Design Flaws

| False Claim or Flawed Implementation | Why Is It Wrong? | Remediation |
|---|---|---|
| "MFA is enabled so raw SHA-256 is secure enough" | Database hashes can still be cracked offline rapidly | Dedicated KDF with salts and benchmarked cost |
| "MFA makes it impossible for attackers to learn passwords from hashes" | Offline guessing loops never call the application/MFA | Separate offline cracking from online login |
| "Salts aren't needed because we have OTP" | Duplicate hashes across accounts allow reusing precomputation | Unique CSPRNG salt per hash |
| "Strong password KDF means we can skip MFA" | Passwords can still be phished, reused, or leaked | Policy-based MFA, favoring phishing-resistant where suitable |
| "Issue a full JWT on password match and wait for OTP" | JWT already carries access before MFA | Narrow-scope partial-auth; full session only after all factors |
| "Trust client saying MFA passed" | Clients can forge requests | Server verifies MFA challenges and outcomes |
| "Bypass MFA temporarily when provider errors" | Turns an availability outage into a security bypass | Fail closed; recover via protected policy paths |
| "SMS to a new caller-provided number suffices to reset MFA" | Only proves control of the new channel | Pre-registered proof and vetted recovery |
| "Password reset token suffices to strip all MFA" | Conflates authority over two sensitive actions | Separate scopes, step-up, or dedicated MFA recovery |
| "Crank up m/t/p regardless of infrastructure capacity" | Can cause DoS or outages | Benchmark, limit concurrency, and bound queues |
| "Re-hash password with new salt before verifying" | Output hash differs even when password is right | Verify using stored hash/salt/cost |
| "Store TOTP secret like a one-way digest alongside password hash" | TOTP verifiers need the secret or suitable verification scheme | Protect MFA secrets per protocol and key management |
| "User changing password invalidates all access tokens automatically" | Self-contained tokens may still be accepted | Enforce real session revocation/credential epochs |
| "Recovery codes are reusable until expiry" | Replay can re-compromise accounts | Single-use, atomic consumption, audit |
| "Passkey login means keeping a weak password fallback for convenience" | Weak fallback becomes the bypass path | If password fallback exists, enforce strong KDF and recovery policies |

## 17. Practice Scenarios

### Scenario A — Legacy-Cost bcrypt Database Leaked; All Accounts Have MFA

The dev team argues no action is needed because attackers lack the second factor.

**Assessment:** MFA can reduce online login risk on this service if strictly enforced, yet low-cost hashes let attackers crack passwords offline and reuse them on other services or bypass paths. Trigger incident response, evaluate hash/salt strength, mandate fresh passwords per risk, upgrade the KDF, and audit all login/recovery paths.

### Scenario B — MFA Present, Unsalted SHA-256 Password Hashes

Security says the MFA budget takes priority over changing password storage.

**Assessment:** It is not an either/or choice. MFA and KDFs mitigate different risks. Stop issuing SHA-256 hashes immediately, verify legacy hashes under control, generate new KDF hashes from verified passwords or resets with unique salts.

### Scenario C — API Issues Access Token Right After Password Step

After a valid password, the API returns a full-scope JWT and the frontend shows an OTP prompt. A client manipulates requests to skip OTP and call APIs.

**Assessment:** MFA is not enforced on the backend. Switch to a temporary pre-auth state with restricted scope, issuing full tokens only after MFA verification and account checks; every sensitive API must validate actual assurance.

### Scenario D — Support Disables MFA Using Security Questions

A caller provides the owner's date of birth and old address, claims a lost phone, and requests MFA removal.

**Assessment:** Such personal details are easily leaked and are not strong independent evidence. Require pre-registered recovery codes/methods or enhanced proofing; privileged accounts may require independent approval and notifications to legacy channels.

### Scenario E — User Reused a Password Breached on Another System

The app stores passwords with Argon2id and enforces MFA. However, the user reused the same password on a non-MFA service that suffered a breach.

**Assessment:** Application password hashing does not eliminate external exposure risks. Support unique passwords, screen against breached-password lists, and prompt replacement when necessary. MFA reduces takeover risk on the current account, but does not protect other accounts reusing the password.

### Scenario F — Repeated MFA Push Prompts

An adversary knows the password and sends many push requests until the user grows tired and taps approve.

**Assessment:** Rate-limit prompt frequency, detect anomalies, prevent infinite retries, and adopt action-bound confirmations or phishing-resistant methods. KDFs cannot directly stop a user from accidentally approving a push.

### Scenario G — Password Changed While Refresh Tokens Stay Valid

A user changes their password after suspecting compromise; the backend only updates the hash and leaves all refresh tokens on other devices active.

**Assessment:** An attacker holding a valid token can keep using the session without re-entering password/MFA. Implement session/token revocation policies, check epochs downstream, and audit credential changes.

### Scenario H — MFA Replaced Entirely by Passkey Login

A product migrates to passwordless authentication via WebAuthn/passkeys and completely removes password authentication for a cohort of accounts.

**Assessment:** If **no password is ever used by the system to authenticate** those accounts, storing password hashes merely to keep an unnecessary password fallback is not needed. However, if any legacy password/API/recovery path still accepts password login, **every usable password record must still be KDF-protected**, and recovery/passkey enrollment must be secure.

### Scenario I — MFA Service Down, Login Falls Back to Password-Only

An OTP provider outage causes the API to temporarily accept valid passwords alone and issue full sessions to avoid user disruption.

**Assessment:** This is an **operational MFA bypass**. If policy requires MFA, reject logins or rely on approved backup/recovery methods; never silently drop assurance merely because an external dependency fails to respond.

## 18. Acceptance Test Suite

| Test Case | Expected Result |
|---|---|
| Two users with the same password | New password hashes use unique salts, so outputs normally differ despite identical plaintext |
| Database contains low-cost legacy hash | Verified with old parameters; upon valid auth, rehashed with new salt per policy |
| Wrong password, valid MFA code | Fails password step; grants no access |
| Valid password, wrong MFA | Restricted to partial state or rejected; no full session issued |
| Valid password, valid MFA | Full session issued after verifying account status and risk policy |
| Client forces `mfaPassed=true` | Backend ignores client flag; challenge verified server-side |
| Partial-auth token calls data API | Rejected due to insufficient scope |
| Expired or reused MFA challenge | Rejected with rate limiting and anti-replay |
| MFA provider/KMS unavailable | Never degrades silently to password-only |
| Non-existent account vs. wrong password | Generic response with appropriate timing/anti-enumeration controls |
| KDF cost/memory in hash tampered excessively high | Bounded/validated before executing expensive computation |
| Long UTF-8 password with bcrypt | Clear byte/72-byte rules, no dangerous silent truncation |
| Password change while MFA is pending | Denied if policy requires full auth/step-up |
| Password reset with valid token | Fresh hash with fresh salt; reset does not automatically disable MFA |
| Disabling MFA through support flow | Requires compliant vetting policy; no arbitrary override |
| Two requests submit one single-use recovery code | At most one request succeeds in consuming it |
| Account with passkey and password fallback | Password fallback enforces strong KDF and MFA/recovery rules |
| Stolen session cookie | Revocation/step-up per risk model, not relying solely on initial login MFA |
| Password change races with rehash | CAS prevents overwriting new credentials or restoring old passwords |
| Token/OTP/TOTP secret logging | No secrets or unnecessary MFA data in telemetry |
| Bot flooding login requests | Rate limits and KDF pool/queue protect CPU/RAM without lowering cost |
| Breached password alert | Never claim MFA makes the password safe; guide user to set a unique password |
| TOTP/push phished or rejected by user | Attempt limits, challenge handling, and anomaly detection triggered |
| Authentication via legacy endpoint | No path grants a full session with password alone when policy mandates MFA |
| Session revocation post-incident | All token-accepting services enforce revocation/credential epoch per policy |

Combine unit tests of the password-hashing library with integration tests over login/recovery endpoints and load tests of KDF resources. **Do not test only valid/invalid logins**: prove that a **pre-MFA token** holds no sensitive privileges and that every recovery path preserves the required assurance level.

## 19. Pre-Deployment Checklist for MFA with Password Hashing

- [ ] Never use MFA as an excuse to store passwords with raw MD5/SHA-1/SHA-256 or decryptable encryption.
- [ ] Every active password hash uses proper Argon2id/bcrypt/scrypt/PBKDF2, unique CSPRNG salt, and benchmarked cost.
- [ ] Store algorithm, salt, work factor, and hash version; verify against old parameters before deciding to rehash.
- [ ] Distinguish **offline cracking** risk of the database from **online account takeover** via login endpoints.
- [ ] MFA uses policy-compliant, genuinely independent factors; favor phishing-resistant options when risk demands.
- [ ] Issue full sessions only after password, MFA, and account/risk checks pass; partial states hold minimal permissions.
- [ ] MFA challenges have TTLs, account/session/action binding, rate limiting, and anti-replay.
- [ ] Never trust client-claimed MFA completion; never bypass MFA on provider outage.
- [ ] Manage TOTP secrets, WebAuthn public keys, recovery codes, and session tokens appropriately for each data type.
- [ ] Evaluate email/SMS MFA for independence, SIM swap, phishing, and recovery-channel risks.
- [ ] Lost MFA or recovery-channel changes must not bypass passwords or second factors using only personal details.
- [ ] Sensitive actions enforce recent reauth/step-up, server-side authorization, and audit logs.
- [ ] Support revocation of sessions, refresh tokens, remember-device tokens, and security epoch checks upon credential change or incident.
- [ ] Enforce multi-dimensional rate limiting, KDF concurrency caps, and bounded queues across login, registration, and reset.
- [ ] Never lower work factors under overload; never write plaintext passwords into logs or queues.
- [ ] Plan retirement of legacy hashes, rehashing with fresh salts after verification or safe reset where needed.
- [ ] Test valid password/bad MFA, valid MFA/bad password, replay, bypass, provider outage, recovery, and token scopes.
- [ ] For passwordless accounts, verify whether any password fallback/legacy path remains; if so, enforce secure KDFs.

**Conclusion:** **MFA does not replace secure hashing** because MFA primarily governs **online sign-in or action authorization**, whereas password hashing protects **stored passwords** against guessing from an exposed database copy. Attackers testing hashes offline never call the MFA endpoint; while guessing a password may not suffice to take over an account when MFA is strictly enforced, that password can still be reused elsewhere or exploited via weak paths. A password-enabled system requires **a KDF with unique salts, vetted work factors, and verification against stored parameters**, combined with **genuinely server-enforced MFA, secure recovery, rate limiting, and session management**. These two layers complement each other and must operate together throughout the account lifecycle.