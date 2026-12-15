# Independence Between Authentication Factors

## Learning Objectives

**Multi-factor authentication (MFA)** only provides meaningful protection when an attacker cannot easily defeat all factors using **the same leaked secret, the same hijacked control, or the same attack path**. Two verification screens do not necessarily equal two independent factors.

In the **Authentication factor** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson examines how passwords, OTP apps, SMS, passkeys, security keys, biometrics, and certificates combine. The goal is to understand **factor independence** when designing login flows, sessions, tokens, identity federation, and account recovery in order to curb phishing, replay, and authentication abuse.

After this lesson, you can:

1. Distinguish **authentication factor category**, **authenticator**, **authentication evidence**, and **independence against a threat**.
2. Explain why two passwords, a password plus a security question, or two OTPs do not automatically form two factor categories.
3. Evaluate dependencies between factors when they share a device, an email account, or a recovery flow.
4. Analyze the independence of password + TOTP, password + SMS, user-verified passkeys, and PIN-protected security keys.
5. Design server-side checks that accept only verified evidence bound to the right session and meeting operation assurance requirements.
6. Identify weaknesses in factor enrollment/replacement, fallbacks, and recovery that neutralize strong MFA.

## 1. What Do "Factor" and "Independence" Mean?

An **authentication factor** is a category of evidence proving a subject controls a secret, a possession, or an inherent trait under a defined mechanism.

| Factor category | English term | Examples | Notes |
| --- | --- | --- | --- |
| **Something you know** | Knowledge | Password, PIN, passphrase | Two distinct secrets can still belong to **one factor category** |
| **Something you have** | Possession | FIDO security key, TOTP authenticator holding a secret key, card/certificate holding a private key | Verifier must confirm authenticator control; phone numbers or devices are not always well protected |
| **Something you are** | Inherence | Fingerprint, face verified by a suitable authenticator | Biometrics usually **activate an authenticator**; raw face photos or biometric payloads from clients are not automatically trustworthy evidence |

An **authenticator** is the device/software/component holding a secret or key and producing an **authenticator output** (such as an OTP or signature). The **verifier** validates that evidence. The verifier must know who checked the evidence and which account, session, and request it is bound to.

Separate two distinct questions:

- **Category independence:** do two mechanisms belong to different categories, such as a password (knowledge) and an OTP generator device (possession)?
- **Attack independence:** can a single compromise simultaneously hand an attacker control over both mechanisms—for instance, phone malware reading both saved passwords and TOTP codes?

MFA requires combining factor categories or using a properly verified multi-factor authenticator. **Attack independence** is the deeper design requirement: a single threat should not have a cheap, trivial path through all factors.

Two **physical devices** are not always mandatory. A cryptographic authenticator with a protected private key requiring local user verification (PIN or biometric) can deliver multi-factor proof within **one device**, provided protocol and implementation satisfy requirements. Conversely, two apps on two separate screens do not guarantee independence.

## 2. Why Two Steps Do Not Automatically Create Two Factors

Examine the following combinations:

| Two required steps | Analysis | Conclusion |
| --- | --- | --- |
| Login password + "first pet's name?" | Both are **knowledge**; answers can be looked up or guessed | Not MFA merely due to having two input boxes |
| Password + server-checked account PIN | Two secrets in the knowledge category | Not two factor categories |
| Two different passwords | Two knowledge secrets; also prone to shared leaks/reuse | Not automatically MFA |
| Password + TOTP code from registered authenticator | Knowledge + possession if verified properly and authenticator is well managed | Usually MFA, but check shared-device compromise and phishing |
| Password + SMS OTP | Password + ability to receive codes on a phone number | Can be two-step, yet SMS carries SIM swap, forwarding, and phishing risks; does not satisfy all assurance levels |
| Password + code sent to the same email used for password resets | The same mailbox can receive codes and reset passwords; email may be open in a hijacked session | Cannot infer two independent factors solely from email delivery |
| Two OTP codes from the same app/authenticator | Two uses of the same secret or same possession group | Two codes do not create two factor categories |
| WebAuthn key with user verification (local PIN/biometric) | Signature proves key control; required user verification is reflected in the verified assertion | Can be a **cryptographic multi-factor** authenticator, depending on properties and protocol verification |
| WebAuthn key checking user presence only | Signature and presence gesture exist, yet user presence differs from user verification | Never treat bare user presence as an extra knowledge/inherence factor |

**Example:** An app prompts for an "account password" and then a "transaction password." Although shown at different times, an attacker can steal both via one phishing page or a compromised password manager. This adds a business check, not multi-factor authentication.

An element like a **PIN** can play different roles: a server-checked account PIN is a knowledge factor; a PIN unlocking a FIDO authenticator is **local user verification**; a phone lockscreen PIN is not automatically verifiable proof received by a remote app. Look at **who verifies what**, not merely the label "PIN."

## 3. Independence Must Be Evaluated Against a Threat Model

No MFA method is "absolutely independent" against every adversary. Specify attacker capabilities:

- Knowing a password from breaches or cross-site reuse.
- Operating a phishing site or real-time reverse-proxy login relay.
- Compromising the user's device; reading clipboards, notifications, or app memory.
- Swapping SIMs, social-engineering carriers, or forwarding SMS.
- Compromising an email inbox able to reset passwords or receive factor-enrollment links.
- Stealing session cookies, refresh tokens, or browser tokens.
- Flooding push prompts to trigger accidental approval (MFA fatigue).
- Exploiting support desks to reset all factors using weak verification.

### 3.1. Finding Common-Mode Failures

Suppose a user stores both passwords and a TOTP generator on the same phone. By **factor category**, password + TOTP represents knowledge + possession. Yet if an attacker unlocks the phone and accesses both the password vault and the TOTP secret/codes, one device compromise defeats both. Evaluate device, keystore, and app isolation layers; never dismiss "same device" as making MFA worthless, nor assume the two factors have completely decoupled risk.

Another example: an account uses password + SMS OTP, yet phone number changes are approved solely via a link sent to email—and that email opens with the very same leaked password. **The administrative or recovery path** creates a common-mode failure bypassing primary login MFA.

### 3.2. Do Not Multiply Probabilities Mechanically

If two compromise events were truly independent, one could approximate:

```text
P(defeating both A and B) = P(defeating A) × P(defeating B | defeated A)

Only when independent:
P(defeating B | defeated A) = P(defeating B)

Only then can we approximate:
P(defeating both A and B) ≈ P(defeating A) × P(defeating B)
```

Suppose in an **illustrative model** an attack has a 10% chance of capturing a password and a 10% chance of capturing an OTP. If independent, defeating both might be estimated at 1%. However, a reverse-proxy phishing attack makes capturing the OTP **heavily dependent** on having lured the password. Real-world odds can be far higher; never treat a 1% formula as a security guarantee.

Those numbers illustrate the concept only and are **not real-world attack rates**. System evaluation must rely on empirical data and the system's own threat model.

### 3.3. Representing Paths with an Attack Tree

```mermaid
flowchart TD
    A["Goal: perform sensitive action"] --> B{"Which path bypasses auth?"}
    B --> C["Attack MFA flow directly"]
    B --> D["Hijack issued session/token"]
    B --> E["Abuse enrollment/recovery/fallback"]
    C --> F["Capture password + OTP via real-time phishing"]
    C --> G["Compromise device and access both authenticators"]
    D --> H["Use undetected or unrevoked cookie/refresh token"]
    E --> I["Reset factors via weak email/SMS or support"]
    F --> J["Block/mitigate per threat model"]
    G --> J
    H --> J
    I --> J
```

This diagram shows **attackers have multiple paths to their goal**, some without collecting two factors at login at all. Independence assessments must therefore span **issuance, replacement, recovery, and consumption of authentication outcomes**.

## 4. Common Factor Combinations: Benefits and Limits

### 4.1. Password + TOTP

Typical flow:

1. User submits password; server verifies via an appropriate password verification mechanism.
2. Server requests a TOTP code from the account's registered authenticator.
3. Server validates the code against the secret within the allowed time window, enforcing attempt limits and anti-reuse rules.
4. Only when **both proofs belong to the same login flow** are verified does the server record MFA success and issue a session/token per policy.

**Benefits:** a password leak alone is usually insufficient for a new sign-in. **Limits:** users can type both into a fake site for real-time relay; TOTP lacks WebAuthn-style origin binding. If both password and OTP seed are copied from the same device, independence shrinks as well.

Some implementations validate TOTP codes **without attempt limits** or **without blocking reuse within the same validity window**. That introduces brute-force or replay flaws regardless of factor classification.

### 4.2. Password + SMS OTP

This raises the bar over passwords alone in many cases, yet phone numbers are exposed to carrier issues, SIM swapping, device swaps, message forwarding, and user behavior. When using SMS, assess risk by audience, action sensitivity, and applicable standards. For high-security operations, prefer cryptographic phishing-resistant mechanisms.

**Avoid confusion:** an SMS code differs from a password in delivery path, yet does not equal **strong proof of secure device possession**. An attacker performing a SIM swap or controlling SMS reception can defeat that layer.

### 4.3. Mobile Push MFA

Push MFA is simpler than typing codes, yet bare "Approve/Deny" prompts invite **MFA fatigue**: an attacker holding the password floods requests until the user accidentally approves.

Mechanisms like number matching, device/location context, and push throttling reduce risk. Still, unless the push response is cryptographically bound to the legitimate verifier or session/transaction, do not assume it is **phishing-resistant**.

### 4.4. Passkey/WebAuthn with User Verification

Properly implemented WebAuthn uses an asymmetric key pair. The authenticator keeps the private key; the server stores the registered public key for the account. At sign-in, the authenticator signs a challenge with relying-party context.

The server must verify protocol attributes, at minimum signature, challenge, origin, RP ID, and required flags. **User presence (UP)** proves a presence gesture occurred; **user verification (UV)** indicates the authenticator verified the user locally via an appropriate mechanism such as PIN or biometric. Never conflate these two flags.

When a protected cryptographic authenticator provides **properly verified UV**, it can represent multiple factors in **one authenticator gesture**: proving private key control and local knowledge/inherence verification. Exact assurance depends on authenticator type, key protection, UV configuration, key syncing, and applicable standards. **Never claim the highest AAL solely because the word "passkey" appears.**

Because WebAuthn credentials are bound to RP/origin, fake-site phishing typically cannot capture a valid signature usable on the target site the way password + OTP relays work. Nevertheless, session security, enrollment, endpoints, and recovery paths still require dedicated defense.

### 4.5. Hardware Security Keys, Certificates, and Machine-to-Machine Auth

Security keys with PIN/biometric UV behave differently from OTP apps storing seeds on general-purpose devices. Still, **hardware form factor alone** does not prove two independent factors; examine locking mechanisms, private-key protection, and server UV validation.

Client certificates or mTLS prove an endpoint controls a private key. One certificate plus another certificate both rely on key possession, not automatically two factor categories. For non-human devices/services, address **entity authentication, keys, trust boundaries, and key management** rather than forcing "human biometrics" onto machine-to-machine auth.

## 5. Two Factors on the Same Device: Evaluating Fairly

A single phone might hold a password manager, a TOTP app, and a passkey. The right question is not simply "same device or different devices?" but rather:

- Are secrets and keys isolated by secure enclaves, OS sandboxing, or suitable hardware?
- Does each authenticator require its own gesture or user verification?
- Can a malicious app easily read/copy the TOTP seed or intercept active codes?
- Once the screen is unlocked, do mechanisms auto-approve without re-verification?
- If the device is lost, can the user revoke credentials and sessions from an independent channel?
- Do seeds, keys, and the password manager sync/recover via the very same cloud account?
- Which properties does the remote app learn **via verified proof**, and which are merely guesses?

### Three Scenarios to Distinguish

**Scenario A — Password and TOTP on the same phone.** May satisfy two factor categories at login, yet device malware or unauthorized unlock can defeat independence. Mitigate with device security, app/vault locks, separate recovery paths, risk detection, and phishing-resistant methods for sensitive actions.

**Scenario B — Passkey with UV on a phone.** One authenticator performs local user verification and signs the challenge. If the server verifies UV and the signature properly, the design can yield multi-factor evidence **without requiring users to carry two devices**. Do not assume all implementations offer identical hardware key protection.

**Scenario C — Password + "I confirm" button on a website.** Clicking a button proves no additional control over a secret, device, or biometric checked by a trusted verifier. It is a UI confirmation, **not a new authentication factor**.

In short, **factor classification**, **secret isolation**, and **practical attack resistance** must be evaluated together rather than relying on a single physical rule of thumb.

## 6. Binding Evidence to the Right Flow, Subject, and Time

Two separate proofs fail if an attacker can stitch them together from different contexts.

For instance, an attacker holds account A's password and a valid OTP for account B. If the server saves `passwordVerified=true` and `otpVerified=true` in a temporary session without **binding both to the same account ID, challenge, and login flow**, they could be mismatched to authenticate A.

A trustworthy design should:

1. Create a server-managed **transaction/flow ID** for each login or step-up attempt.
2. Bind every verified authenticator proof to the exact **account ID**, flow, purpose, and expiration.
3. Verify every proof with a **trusted verifier**. Never take verification outcomes from browser JSON/headers.
4. Enforce attempt limits, single-use codes, or fresh nonces/challenges per mechanism; prevent replay and injection of stale proofs.
5. Elevate authentication state only after **all policy conditions** are met.
6. Attach authentication level, methods, and timestamp to a **server-controlled session**; rotate session IDs and revoke when needed.
7. For sensitive operations, require **fresh re-authentication near the action** and optionally bind transaction details.

Overview diagram:

```mermaid
sequenceDiagram
    participant U as User / Authenticator
    participant C as Browser
    participant V as Authentication Server
    participant S as Session Service
    U->>C: Initiate sign-in
    C->>V: Request auth flow creation
    V-->>C: Flow ID and required challenge
    U->>C: Provide factor 1
    C->>V: Submit proof for flow
    V->>V: Verify, bind account ID and timestamp
    U->>C: Provide factor 2 / WebAuthn UV
    C->>V: Submit proof for same flow
    V->>V: Verify independently, anti-replay, check policy
    alt Policy satisfied
        V->>S: Create session with verified auth context
        S-->>C: Appropriate session cookie/token
    else Not satisfied
        V-->>C: Reject or prompt for another verification step
    end
```

### 6.1. Java Example: Evaluating Server-Verified Proofs

The code below **does not verify passwords, TOTP, or WebAuthn itself**. It consumes outputs from properly implemented verifiers. This is the **post-verification policy check**, ensuring "2FA" is not granted for two steps in the same category or proofs from separate flows.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;

enum VerifiedMechanism {
    PASSWORD,             // Server-side password verification
    TOTP,                 // OTP, account, anti-replay, and rate-limit verified
    WEBAUTHN_UP,          // Valid signature + user presence
    WEBAUTHN_UV           // Valid signature + user verification
}

record VerifiedProof(
        String accountId,
        String flowId,
        VerifiedMechanism mechanism,
        Instant verifiedAt) {}

class FactorPolicy {
    // Max age is an illustrative application policy only.
    private static final Duration MAX_AGE = Duration.ofMinutes(5);

    static boolean meetsMfa(
            Collection<VerifiedProof> proofs,
            String expectedAccountId,
            String expectedFlowId,
            Instant now) {

        boolean password = false;
        boolean possession = false;
        boolean webauthnWithUv = false;

        for (VerifiedProof proof : proofs) {
            if (proof == null
                    || !expectedAccountId.equals(proof.accountId())
                    || !expectedFlowId.equals(proof.flowId())
                    || proof.verifiedAt() == null
                    || proof.verifiedAt().isAfter(now)
                    || Duration.between(proof.verifiedAt(), now)
                               .compareTo(MAX_AGE) > 0) {
                continue;
            }

            switch (proof.mechanism()) {
                case PASSWORD -> password = true;
                case TOTP, WEBAUTHN_UP -> possession = true;
                case WEBAUTHN_UV -> webauthnWithUv = true;
            }
        }

        // WebAuthn UV is multi-factor when properly verified
        // and the authenticator satisfies policy.
        return webauthnWithUv || (password && possession);
    }
}
```

**Conditions for using this pattern safely:**

- `VerifiedProof` must be created exclusively by **server-side authentication components** after full proof validation; never deserialize it from clients.
- `WEBAUTHN_UV` may be recorded only after verifying signature, challenge, origin, RP ID, UV flag, and other protocol rules. `WEBAUTHN_UP` **does not** represent an inherence/knowledge factor.
- `TOTP` may be recorded only when the secret belongs to the right account and the code passed rate limits, time-window checks, and anti-reuse enforcement.
- `password && possession` checks **factor category breadth at a basic level**, without measuring phishing resistance, key protection, or malware isolation. Policies for sensitive operations may demand **phishing-resistant WebAuthn UV** and reject password + TOTP.
- `expectedAccountId` and `expectedFlowId` must come from the **server-side authentication transaction**, never directly from untrusted request parameters.
- After authentication, the system **must still verify** account status, sessions/tokens, resource permissions, current risk, and re-authentication freshness where appropriate.

Two TOTP entries producing two `TOTP` `VerifiedProof` items will never set `password` to true. Any proof belonging to another account or flow is ignored.

### 6.2. Tokens and Sessions Are Not New Factors

A session cookie or access token proves the system issued a prior login outcome; it **does not become an independent possession factor** merely because it sits in a browser. An attacker stealing a cookie bypasses the entire MFA screen.

Servers should govern sessions securely: `Secure`, `HttpOnly`, and `SameSite` cookies per context; bounded lifetimes; re-authentication for sensitive actions; anomaly detection; and revocation upon credential or account compromise. For tokens, verify signature/issuer/audience/expiry, bind to the proper recipient, and enforce revocation strategies. **A valid token signature does not prove the current holder still controls the original authentication factors.**

## 7. When MFA Fails via Enrollment, Fallback, or Recovery

Designs are often strong on the primary login screen yet weak in how factors are **added, replaced, and recovered**.

### 7.1. Enrolling a New Authenticator

Suppose an attacker steals a victim's session cookie from a browser. If the "Add passkey" page checks only for a live session, the attacker attaches their own passkey and gains persistent access despite the victim using MFA.

For credential modifications:

- Check session validity, authentication assurance level, and **freshness** relative to risk.
- Require step-up via an appropriate method; for high risk, prefer phishing-resistant auth.
- Bind the new authenticator to the exact account and server registration challenge.
- Alert existing/trusted contact channels where appropriate to enable incident response.
- Audit enrollment timestamp, credential status, request origin, and change events.
- Never allow an attacker with a single stolen session to unilaterally wipe all protecting factors.

### 7.2. "Lost MFA? Just Use Email" Is a Bypass

If an account requires password + security key, yet support disables the key based solely on an email, anyone able to read that email bypasses MFA. The same hazard arises when an SMS code alone can replace a phishing-resistant passkey.

Recovery needs its **own threat model**: single-use codes, time limits, brute-force/enumeration limits, commensurate proof, alerts, temporary cooling-off limits on high-value actions, or manual review where warranted. After recovery, consider **lowering assurance**, revoking older sessions, and requiring re-enrollment of trusted authenticators.

### 7.3. Weak Fallbacks Lower the Floor for the Whole System

Suppose the normal flow requires a phishing-resistant passkey, yet a "Can't use passkey?" button allows signing in with only password + email code. Attackers simply take the **easiest path**, never forced through the stronger flow.

When designing fallbacks, ask explicitly:

1. When is the fallback allowed and who may trigger it?
2. What does it prove, and is it independent of the lost/compromised factors?
3. Are extra verification, reduced privileges, delays, alerts, and monitoring applied?
4. Does it trigger revocation or require users to re-enroll MFA?
5. Could the fallback mistakenly carry the same assurance label as the primary flow?

Never emit `phishing_resistant=true` for an SMS/email OTP login just because the user **has a passkey enrolled**. Assurance attributes must reflect **the evidence actually used and verified in that specific authentication event**.

## 8. Federation, MFA Claims, and Assurance Levels

In SSO/OIDC systems, applications rely on an Identity Provider (IdP) for authentication. The IdP may provide claims:

- `amr` describing authentication methods used in the event, per agreed conventions.
- `acr` representing the authentication context/assurance class under policy or agreement between IdP and RP.
- `auth_time` recording when the user actually authenticated.

These claims mean something only when the app verifies a **valid token/assertion** and understands IdP semantics. Never infer "full independence" from seeing two strings in `amr`, nor elevate `acr` just because UI says "MFA enabled."

The app must verify issuer, audience, signature, expiration, and nonce/state as applicable, then map IdP assurance against **its own action policies**, checking local permissions and account status.

Under NIST-style assurance dimensions, separate:

| Dimension | Question |
| --- | --- |
| **IAL** — Identity Assurance Level | How thoroughly was the subscriber's real-world identity verified? |
| **AAL** — Authenticator Assurance Level | What assurance level do the authenticators and protocol used meet? |
| **FAL** — Federation Assurance Level | How strongly is the assertion/token protected and bound to the recipient? |

**MFA does not determine IAL or FAL**, and having two steps does not guarantee a specific AAL. Compliance claims require evaluating every requirement of the applicable standard version: mechanisms, phishing resistance, key protection, authenticator lifecycle, re-authentication, and recovery.

## 9. Scenario Analysis and Choosing Solutions

### Scenario 1: Admin Login with Password + TOTP

Risk: an admin password leaks and a real-time phishing site captures TOTP too. Having two factor categories helps against **password-only leaks**, yet does not stop that phishing attack.

Recommended design: consider requiring phishing-resistant passkeys/security keys for privileged login; apply step-up for permission grants, data exports, or factor changes; bound sessions, monitor anomalies, and match recovery strength.

### Scenario 2: TOTP and Password Manager on the Same Phone

Risk: device malware or unintended unlock exposes both. The design may still span two factor categories, yet **shared device failure** must be addressed.

Recommended design: harden keystore and OS protections, manage devices, use authenticators with key isolation/UV, require phishing-resistant methods for high-risk actions, and maintain safe revocation channels on loss.

### Scenario 3: Attacker Holds Session Cookie Without MFA

Risk: the app checks only the session cookie before allowing factor enrollment. The attacker skips both login factors by riding the live session.

Recommended design: require fresh step-up bound to the exact session and account; notify on authenticator changes; revoke suspicious sessions; and harden cookie/token security.

### Scenario 4: Passkey Login with SMS Recovery

Risk: users sign in with a phishing-resistant method, yet recovery relies on a channel exposed to SIM swapping. A weaker proof mints fresh access.

Recommended design: enforce independent recovery rules, restrict post-recovery actions, alert old channels, revoke at-risk credentials/sessions, and demand strong re-authentication before sensitive operations. Never preserve high-assurance labels across weak recovery.

### Scenario 5: App Accepts Two Proofs from Different Flows

Risk: an API records password verification in flow A, then pairs it with an OTP verified in flow B or for another account.

Recommended design: attach account ID, flow ID, timestamp, purpose, and verifier source to every proof. Combine only server-verified evidence belonging to a single valid transaction.

## 10. Independence Testing Matrix

| Test scenario | Expected verdict / behavior |
| --- | --- |
| User enters two valid passwords | Do not recognize as two factor categories |
| Password + security question | Do not recognize as MFA merely for two inputs |
| Valid password, valid TOTP, same account/flow | Can satisfy baseline MFA policy if verifier and anti-reuse checks pass |
| Valid password for A, valid TOTP for B | Never combine as MFA for A |
| Two valid TOTPs from the same secret | Does not become knowledge + possession |
| Valid WebAuthn signature with UP only | Do not treat as UV / multi-factor authenticator |
| Valid WebAuthn signature, challenge, origin, RP ID, UV | Can record cryptographic MFA per authenticator policy |
| OTP reused within single-use verifier scope | Reject replay |
| Password + OTP relayed via real-time phishing | Never label phishing-resistant merely for having OTP |
| Attacker uses valid stolen session cookie | Check session/risk; demand step-up for sensitive credential changes |
| Account phone number just changed via weak flow | Do not retain high assurance; apply restrictions and monitoring |
| Passkey enrolled, current session used password only | Never mark current session as passkey-verified |
| IdP returns ambiguous `amr` claim | Do not infer AAL or phishing resistance |
| Email-only recovery when email can also reset password | Flag bypass and common-mode failure |
| Device holding password manager and TOTP is lost | Revocation, blocking new logins, and commensurate recovery exist |
| `SUSPENDED` account passes MFA | Deny access per account status |

Beyond "allow/deny" outcomes, inspect **evidence audit logs** (verifier source, mechanism, account ID, flow ID, timestamp, auth context) to confirm why a session earned MFA status. Logs must never record passwords, TOTP seeds, usable OTPs, or private keys.

## 11. Design Checklist for Independent MFA

Before declaring a combination "strong MFA," answer:

1. **Classification:** Which factor category does each step belong to? Are there two distinct categories or a verified multi-factor authenticator?
2. **Evidence authority:** Who verifies secrets/signatures/challenges? Can the client self-assert `mfa=true`?
3. **Common-mode failures:** Does compromising one device, mailbox, phone number, or cloud account defeat every step?
4. **Phishing:** Is there cryptographic binding to the right origin/verifier? Can OTPs/pushes be relayed?
5. **Replay:** Does evidence enforce challenges/nonces or single-use limits, expiration, and brute-force protection?
6. **Binding:** Do proofs share the **exact account, flow, purpose, and valid time window**?
7. **Enrollment:** Do adding/removing/replacing authenticators demand strong re-authentication and audit logs?
8. **Fallback/recovery:** Does the easiest path undermine primary policy? How is assurance adjusted post-recovery?
9. **Sessions/tokens:** Post-login, are tokens/sessions protected, revocable, and subject to step-up when appropriate?
10. **Authorization:** After MFA, does the system still verify account status, resource permissions, and action risk?

## 12. Applied Exercise

A platform offers three login options:

- **Option A:** Password + TOTP code from an app on a phone that also saves the password.
- **Option B:** Passkey on a phone, requiring user verification with server-side WebAuthn assertion verification.
- **Option C:** Password + emailed code; the email inbox opens via the same password manager and can also reset the password.

The app lets any active session add a security key simply by re-entering the password. When a phone is lost, users can contact support to disable all factors using an SMS code alone.

**Tasks:**

1. Classify the factors in A, B, and C, distinguishing formal factors from having two UI steps.
2. Identify at least two **common-mode failures** in A or C, and explain how B differs in phishing resistance.
3. Draw an attack tree for the goal "attaching an attacker's security key to the account."
4. Propose fixes for factor enrollment and recovery so assurance is never silently downgraded.
5. Build a test table containing at least one cross-account/flow proof mismatch, one replay case, one stale-token case, and one suspended-account case.

**Self-check hints:** A can span two factor categories yet shares single-device correlation risk; B provides RP/origin-bound cryptographic proof with server-verified UV; C heavily depends on a mailbox tied to the reset path. Allowing "add key with password alone" and "lost factors? use SMS" undermines all primary protections.

---

**Key takeaway:** Factor independence is more than **two steps, two input boxes, or two devices**. Correctly distinguish **factor categories**, check for **shared compromise paths**, bind proofs to the exact **account, flow, and time**, and uphold policy across **enrollment, fallbacks, recovery, sessions, and tokens**. Strong MFA works only when attackers lack an easy bypass through the weakest link of the account lifecycle.
