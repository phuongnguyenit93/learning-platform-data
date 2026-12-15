# Replay, Session Theft, and MFA Bypass Paths

## 1. The Problem: Having MFA Does Not Mean Every Entry Path to an Account Is Safe

Multi-Factor Authentication (MFA) adds proof from at least two distinct factor categories—such as a **password (knowledge)** and an **enrolled security key (possession)**. MFA reduces the risk of an exposed password leading directly to account takeover, yet it is not a blanket shield covering every phase of account usage.

Consider three incidents:

1. A user enters a one-time code. The system accidentally **accepts the already-used code again**: this is **proof replay**.
2. A user signs in legitimately with MFA, but someone else captures the **session cookie or token** and uses that session: this is **session theft/hijacking**. That actor does not necessarily have to pass MFA again.
3. Normal login requires MFA, yet the account-recovery page or a legacy login protocol allows entry with only a password: this is an **MFA bypass path**.

All three risks can coexist while having **different control points**: freshness and single-use of proof; session lifecycle management; and policy consistency across every entry point to the account.

This lesson sits in the **Threat Modeling** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aiming to **understand the nature of multi-factor authentication and related factors**. Its scope is **general authentication security** across accounts, devices, services, identity systems, and operational workflows, independent of programming language or framework.

After this lesson, you will be able to:

- Distinguish **replay**, **real-time relay**, **phishing**, **session hijacking**, **session fixation**, and MFA policy bypasses.
- Map assets, data flows, and trust boundaries across a workflow from login to account recovery.
- Explain why expiring OTPs, single-use codes, WebAuthn/FIDO, and session management address **different risk layers**.
- Spot weaknesses in factor enrollment/replacement, recovery, "remember this device," Single Sign-On (SSO), APIs, and legacy flows.
- Choose defenses per risk while accounting for usability and assurance requirements.
- Build a testing matrix **in an authorized environment**, observe outcomes, and propose incident responses.

> **Core principle:** MFA protects the **authentication decision**, whereas sessions and workflows that **re-issue or replace access** require dedicated controls. Never claim "MFA is enabled" if another path grants equal access under weaker protection.

## 2. Four Objects to Distinguish Before Threat Modeling

| Object | Role | Examples | Characteristic Threats |
| --- | --- | --- | --- |
| **Authentication factor** | Category of evidence provided by the user | Knowledge, possession, biometric | Lost, stolen, misused |
| **Authenticator** | Mechanism generating authentication proof | TOTP app, FIDO2 key, smart card | Seed/key copied, device lost or replaced |
| **Authentication proof** | Value/assertion checked by a verifier at a point in time | OTP, challenge signature, assertion | Replayed, relayed to another session |
| **Access session** | Access right following authentication | Session cookie, bearer access token, refresh token | Stolen, unrevocable, reused after compromise |

The **Verifier** checks the proof, while the **Relying Party (RP)** is the service relying on authentication outcomes to grant access. In federated identity systems, an **Identity Provider (IdP)** authenticates the user and issues identity assertions to RP applications; both an **IdP session** and **RP-specific sessions** then exist.

Not every secret used in authentication is an **independent factor**: a password plus a server-verified static PIN still belong to knowledge. Likewise, a **session cookie** does not become a new possession factor simply by being stored on the user's device.

## 3. Trust Map: From Login to Sessions and Recovery

```mermaid
flowchart LR
    U["User and authenticator"] -->|Password / OTP / cryptographic auth| V["Verifier / IdP"]
    V -->|Authentication result| S["Issue session / token"]
    S -->|Cookie / token| B["Browser or client"]
    B -->|Authenticated requests| A["Application / API"]
    A -->|Authorization check| D["Protected resources"]
    R["Recovery / help desk / factor edits"] -->|Enroll or replace auth method| V
    L["Legacy login / secondary flow / SSO"] -->|Alternate auth path| V
    T["Attacker"] -. "Targets proof" .-> V
    T -. "Targets cookie/token" .-> B
    T -. "Abuses bypass path" .-> R
    T -. "Seeks weaker flow" .-> L
```

This is a **logical diagram**, not a description of a specific product. An account can be well defended at the `Verifier` node yet remain vulnerable at `Issue session` or `Recovery`.

### 3.1. Assets to Protect

- **Credentials:** passwords, OTP seeds, private keys, activation PINs, recovery codes.
- **Authentication capability:** authority to use bound authenticators, devices holding keys.
- **Sessions:** session IDs/cookies, access tokens, refresh tokens, SSO-derived access rights.
- **Account security state:** enrolled factor list, MFA status, recovery channels, trusted devices, latest auth assurance.
- **Post-login resources:** personal data, admin privileges, transactions, security settings.
- **Audit evidence:** timestamps, authentication methods, factor edits, session revocations, and admin logs.

### 3.2. Threat Actors and Assumptions

| Actor / Capability | What Can Happen | What Not to Assume |
| --- | --- | --- |
| Holder of leaked password | Attempts login and seeks ways past MFA | Does not necessarily hold user's device/biometrics |
| Real-time phisher | Tricks user into giving OTP or approving auth for another flow | Cannot by default bypass WebAuthn with proper RP/origin checks |
| Endpoint malware | Can observe UI, steal sessions/tokens, manipulate requests | Not every hardware key has an extractable private key |
| Hijacker of recovery channel | Can replace factors, reset account, or enroll new devices | Does not necessarily know the primary password |
| Over-privileged insider | Can abuse support tools, privileged sessions, MFA-change actions | Not every employee holds these rights |
| Unwitting user | May mis-approve push prompts, store recovery codes insecurely | Do not treat users as the sole source of failure |

### 3.3. Trust Boundaries to Mark

1. **User device ↔ verifier:** where proof is generated, transmitted, and verified.
2. **Verifier ↔ RP service:** where "authenticated" claims turn into sessions and permissions.
3. **Browser/app ↔ API:** where cookies/tokens are reused after initial authentication.
4. **Help desk/recovery ↔ MFA state:** where a secondary path can alter authentication factors.
5. **IdP ↔ SSO applications:** where authentication assurance must be propagated and enforced accurately.
6. **Modern apps ↔ legacy protocols:** where MFA requirements may not be applied uniformly.

## 4. Replay: Reusing Already-Accepted Proof

**Replay** occurs when a previously used authentication value or message is accepted again **in an unauthorized context**. The issue is not only code expiration; the verifier must also bind proof to the **exact request, account, session, and usage conditions**.

For instance, a TOTP code stays valid across a brief time window. If the verifier accepts **the same code for the same authenticator multiple times within that window**, it creates a replay window. Anti-replay design must ensure a code is accepted **only once per relevant validity period**, paired with retry limits and concurrency controls.

### 4.1. Replay Differs from Guessing

| Attack | What the Attacker Has | Defense Point |
| --- | --- | --- |
| **Guessing** | Does not yet know valid code/secret | Retry limits, behavior monitoring, controlled lockout/throttling |
| **Replay** | Has a previously valid code/message | Single-use, freshness, challenge/nonce, state binding |
| **Real-time relay** | Forwards code/proof as the user generates it | Service/context-bound auth; phishing resistance, transaction confirmation |
| **Session theft** | Has a cookie/token issued after auth | Session/token protection and governance, scoped rights, revocation |

A **short-lived** code shrinks the abuse window but does not eliminate replay if the verifier lets it be reused. Conversely, a **single-use** code can still be **relayed on its very first use** into an attacker-controlled flow.

### 4.2. TOTP, HOTP, and Recovery Codes

| Method | Generation Basis | Required Anti-Replay Rule | What to Test |
| --- | --- | --- | --- |
| **TOTP** | Seed + time | Reject reuse of an already-used code within the valid window; bound clock skew handling | Second use of code, adjacent time steps, concurrent requests |
| **HOTP** | Seed + counter | Persist counter state; never revert to accept already-used counters | Counter sync and look-ahead window limits |
| **SMS/voice OTP** | Code sent to registered channel | Time-limited, single-use, bound to exact request/account | Reuse, number changes, SIM swaps, recovery |
| **Email verification code** | Code sent via email | Time-limited, single-use, bound to specific request | Is email truly independent, is mailbox compromised? |
| **Recovery code** | Pre-issued backup code | Each code single-use only, invalidated immediately upon consumption | Still-valid codes, storage, reissuance, notifications |

**A code labeled "OTP" does not automatically enforce single-use.** Test whether the verifier records consumption **atomically**. Two nearly simultaneous requests must never both succeed on the same code simply by checking "unused" before updating state.

### 4.3. Proving Freshness with Cryptographic Challenges

In public-key protocols like WebAuthn/FIDO2, the verifier generates a **fresh challenge** and validates proof signed for that challenge. When verified properly, an old assertion is invalid for a new request.

```mermaid
sequenceDiagram
    participant U as User / Authenticator
    participant V as Verifier
    V->>U: Fresh challenge bound to auth attempt
    U->>U: Verify factor per policy, create assertion
    U-->>V: Cryptographic assertion for current challenge
    V->>V: Verify signature, challenge, RP ID/origin, UP/UV
    V->>V: Mark request consumed
    V-->>U: Accept, create session if satisfied
    Note over V: Old assertion is rejected for any other request
```

Replay resistance comes from **challenge freshness and binding, signature verification, and state checks**, not from showing a "Touch your key" dialog.

### 4.4. Desired Verifier Behavior

A defensive design must clearly specify:

- **Freshness:** code/challenge is unexpired and belongs to the exact request.
- **Binding:** proof is validated against the matching account, action, or session.
- **Single use:** code/challenge cannot succeed twice within forbidden scope.
- **Atomicity:** concurrent requests cannot race past the "unused" check.
- **Retry limits:** prohibit unlimited guessing rates or attempt counts.
- **Safe logging:** record error types and necessary context without logging plaintext OTPs, private keys, or recovery codes.

## 5. Real-Time Relay Differs from Later Replay

A major risk for OTP-based MFA is **attacker-in-the-middle / adversary-in-the-middle (AiTM)**. Conceptually, the user believes they are signing into the real service through a spoofed page or untrusted intermediary; newly generated codes can be forwarded **immediately while still valid**. The verifier sees a valid first-time code and cannot easily spot the difference from the OTP value alone.

```text
User                         Spoofed channel                 Real service
  |                                |                              |
  |-- Password / fresh OTP ------->|-- Real-time relay ---------->|
  |                                |                              |
  |                                |<-- Login result / session ---|
  |                                |                              |
  |<-- Plausible interface --------|                              |
```

This diagram illustrates a **threat model**, not attack instructions. Note that this is not **replaying a consumed OTP**: the OTP can be consumed **exactly once**, yet at an **attacker-controlled destination and context**.

### 5.1. Why Can "Single-Use" TOTP Still Be Phished?

Because a TOTP code is a readable value that can be typed elsewhere; it is not cryptographically tied to a **domain or requesting party**. Systems must additionally protect request origin, phishing signals, and post-auth sessions. Never conflate **replay resistance** with **phishing resistance**.

### 5.2. How Does WebAuthn/FIDO Reduce Relay Risk?

When implemented and verified properly, WebAuthn/FIDO binds assertions to **Relying Party ID (RP ID)**, **origin**, and **challenge**. A page at a different origin cannot take a valid assertion created for itself and submit it as proof to the genuine service.

The verifier must validate **signature**, **challenge**, **credential binding**, **origin**, **RP ID hash**, and conditions like **User Presence (UP)** and **User Verification (UV)** when policy requires them. Simply enabling a "Passkey" UI without performing these checks offers no such guarantee.

**Limitation:** phishing-resistant authentication does not make devices or issued sessions invulnerable; endpoint malware, recovery social engineering, and session token theft remain distinct threats.

## 6. Session Theft: Bypassing MFA After the User Authenticates

Once a user passes MFA, websites or apps typically create a **session** so the user need not re-enter factors on every page load. Sessions are represented by session cookies or tokens. These represent **proof of an already-authorized session**, distinct from the OTP or assertion used at login.

If an unauthorized party acquires a valid session token, they can attempt to send requests as the session owner. A system checking only "valid cookie" without extra controls will not re-prompt MFA on each request.

```mermaid
flowchart TD
    A["Legitimate user signs in"] --> B["Password + MFA succeed"]
    B --> C["Verifier issues session/token"]
    C --> D["Browser holds and sends cookie/token"]
    E["Device compromise / token leak / unsafe storage"] -. "Token falls into wrong hands" .-> F["Attacker uses still-valid token"]
    D --> G["API validates session"]
    F --> G
    G --> H{"Session valid and authorized?"}
    H -->|Yes| I["Access resources"]
    H -->|No| J["Deny / require reauthentication"]
```

### 6.1. Distinguishing Types of Session Artifacts

| Artifact | Role | Defensive Notes |
| --- | --- | --- |
| **Session ID / session cookie** | Reference or representation of a web login session | Protect in browser, set cookie flags, rotate, and revoke |
| **Access token** | Grants API calls within issued *scope/audience* and lifetime | Validate issuer, audience, expiry, scope, and auth conditions |
| **Refresh token** | Obtains new access tokens, usually longer-lived | Store securely, apply rotation/reuse detection where fit, revoke |
| **IdP session** | Logged-in state at the identity provider | Affects SSO / silent re-login behavior |
| **RP / application session** | Local session of an application relying on the IdP | Can outlive IdP logout without synchronized revocation |

A valid token can legitimately be used repeatedly **by session design**. Thus, not every reuse of a cookie is a replay bug. The issue is **unauthorized token possession**, or sessions remaining accepted after they should have expired or been revoked.

### 6.2. Common Sources of Session Leakage

- Malware or overly broad browser extensions on the device.
- Sessions/tokens recorded in logs, URLs, crash reports, or unprotected monitoring tools.
- Misconfigured cookie attributes exposing values across unwanted channels or origins.
- App vulnerabilities like XSS enabling session abuse (even with `HttpOnly` cookies, XSS can trigger actions on the user's behalf within the same origin).
- Shared computers, unclosed sessions, or insecure browser profile backups/sync.
- Unprotected transport, proxies, or intermediaries able to read sensitive payloads.

**Crucial point:** A stolen session **does not prove MFA was cracked or bypassed at login**. The attacker may be exploiting **post-authentication** access.

### 6.3. Session Fixation vs. Session Theft

- **Session theft/hijacking:** stealing or unauthorized use of an already-issued session.
- **Session fixation:** causing a victim to use a session identifier already known or controlled by the attacker; if the identifier is not rotated upon authentication, the attacker can exploit the newly elevated state.

The key defense is **regenerating session identifiers upon login and authentication/privilege elevation**, while invalidating or isolating old identifiers per design. Setting cookie expiration alone does not solve session fixation.

## 7. Protecting the Post-MFA Session Lifecycle

Controls must be layered **together**, as no single cookie flag stops every kind of session takeover.

### 7.1. Cookie and Transport Protection Layer

| Control | Purpose | Limitation |
| --- | --- | --- |
| **HTTPS/TLS** | Reduces token exposure in transit | Does not stop malware on an unlocked device |
| `Secure` cookie | Sent only over secure connections per browser semantics | Does not replace proper TLS and HSTS |
| `HttpOnly` cookie | Prevents page JavaScript from directly reading cookie values | Does not stop XSS from making same-origin authenticated requests |
| Appropriate `SameSite` cookie | Reduces certain cross-site cookie transmissions | Does not replace CSRF defenses and origin validation |
| Restrict `Domain`/`Path` | Narrows cookie submission scope | Does not stop reuse once a token leaks |
| HSTS and sound TLS config | Reduces downgrade and wrong-channel access | Requires proper setup and compatibility checks |

Never place session IDs, access tokens, or refresh tokens in URLs when safer options exist: URLs leak into history, logs, analytics, referrers, and observability tools.

### 7.2. Lifecycle and Scope Controls

- **Idle timeout:** expire after inactivity intervals matched to risk.
- **Absolute lifetime:** sessions never live forever even if kept active.
- **Reauthentication/step-up:** require recent, sufficiently strong authentication before sensitive actions like changing MFA factors, withdrawing funds, editing recovery details, or granting admin roles.
- **Session rotation:** regenerate IDs at auth/privilege boundaries to prevent session fixation.
- **Revocation:** let users and admins revoke suspected compromised sessions/devices.
- **Refresh token controls:** rotation, reuse detection, and token-family revocation where applicable.
- **Per-request authorization:** never skip resource permission checks because a user "passed MFA."

**Step-up is not merely popping up a password prompt:** it must require proof matching the needed assurance, bind reauthentication to the **exact user, session, and action**, and safely update assurance state.

### 7.3. Binding Tokens to the Sender

Most session cookies and many OAuth access tokens are **bearer credentials**: whoever holds the token can try using it. Some architectures implement **sender-constrained tokens**, such as mTLS or Demonstration of Proof-of-Possession (DPoP), to curb token use outside the corresponding key holder.

These are **architecture- and protocol-specific solutions**, not a generic switch for all browser cookies. DPoP also does not stop direct endpoint control, where attackers abuse privileges already present on the device. They do not replace session governance, monitoring, or endpoint security.

### 7.4. Avoid Rigidly Pinning Sessions to IP or User-Agent

IP addresses, cellular networks, VPNs, and User-Agent strings can change legitimately. Using them as **anomaly signals** helps, yet strictly locking sessions to IP logs users out constantly while attackers nearby or spoofing browser headers may still match. Policies must balance risk, privacy, and usability.

## 8. MFA Bypass Paths: Issues Outside the Main Login Page

A system may enforce MFA on its primary UI yet grant equal privileges through a **secondary path with lower assurance**. When modeling threats, ask: *Aside from the Sign In button, what else creates sessions, edits authenticators, issues tokens, or elevates privileges?*

### 8.1. Account Recovery and Password Resets

If someone controlling a recovery email or phone number can **reset the password and disable MFA**, they never need to defeat the active MFA factor. This is a **recovery-path bypass**, not OTP replay.

Controls:

1. Require risk-appropriate evidence when **replacing or removing** factors.
2. Avoid relying solely on one channel that may already be compromised.
3. Send independent alerts upon request and completion of changes.
4. Apply waiting periods or additional checks for sensitive actions where fitting.
5. Let account owners report suspicious events and revert changes/sessions via vetted workflows.

**Recovery should not be so painful that users disable MFA**, nor so weak that recovery becomes "one-step password login" under another name.

### 8.2. Recovery Codes and Backup Devices

Recovery codes are a necessary fallback for many systems, yet must be protected as high-value credentials:

- Generated with strong randomness; each code **single-use only**.
- Stored appropriately so server-side staff cannot trivially read them; access-restricted.
- Rate-limited against guessing and logged upon use.
- Notify after use; support generating a fresh batch while invalidating old codes.
- Advise users to store them **separately** from passwords and primary devices.

A static recovery code bypasses normal MFA, so treat it as an **alternate high-risk workflow** rather than calling it a "possession factor" just because it was printed on paper.

### 8.3. Enrolling, Replacing, and Removing Authenticators

A common bypass is **enrolling a new authenticator** using only a password or aged session. Once added, the attacker may no longer need the previous MFA device.

Define who can:

- Enroll the first factor and what initial assurance is required.
- Add new security keys, OTP apps, or phone numbers.
- Reset device PINs/biometrics through support flows.
- Remove old factors or turn off MFA.
- Export or sync secrets/keys if the technology permits.
- View and manage active sessions and logged-in devices.

These workflows require **reauthentication/step-up** and risk controls per policy, not merely checking for "a valid cookie."

### 8.4. "Remember This Device" and MFA Exceptions

"Remember this device" features typically use a cookie or device state to **reduce MFA prompt frequency**. While helpful for usability, verify:

- How the device or session is bound; can the cookie simply be copied to another machine?
- Lifetime, revocation capability, and caps on trusted devices.
- Does it re-prompt MFA on password changes, factor edits, privilege escalation, or new risk?
- Do sensitive actions skip step-up just because a device is marked trusted?
- Is the trust cookie issued only **after** genuine, policy-compliant MFA?

**A "remember device" cookie is not a compliant possession factor.** If it lets users sign in indefinitely without a second factor, re-evaluate session policies and actual assurance levels.

### 8.5. Help Desk, Administrators, and Emergency Exceptions

Support staff may hold factor-reset privileges, making them a prime target for **social engineering**. Separate duties, verify requesters via approved procedures, log edits, and require additional approval for sensitive accounts.

Emergency (*break-glass*) accounts may be necessary to keep operations running during IdP outages, but must be tightly restricted, protected, monitored, tested, and reviewed after every use. **Never use emergency exceptions for routine daily logins.**

## 9. SSO, APIs, and Legacy Flows: Policy Must Follow Users and Privileges

### 9.1. Single Sign-On (SSO)

Under SSO, users pass MFA at the IdP and enter multiple RP apps without seeing another prompt. This is **not an MFA bypass** provided RPs receive and enforce accurate assertions of method, assurance level, and authentication time.

Risks arise when:

- An RP checks only "IdP logged in" without checking **actual authentication assurance**.
- An app performs privileged actions while accepting hours-old authentication.
- The RP's local login path stays active with a weaker policy than SSO.
- The IdP session is revoked while RP sessions live far too long.
- SSO issues tokens with overly broad audience/scope or weak token validation.

In OpenID Connect (OIDC), claims such as `auth_time`, `amr`, and `acr` can convey authentication time, method, or assurance context; **exact values and meanings must be agreed between IdP and RP**. Never assume any random `amr` string implies AAL2.

### 9.2. APIs, CLIs, Mobile Apps, and Legacy Protocols

An organization may harden its main web portal while leaving:

- APIs issuing access tokens from passwords alone.
- Older mobile app flows omitting matching policies.
- Legacy protocols unable to carry MFA or pass auth context properly.
- API keys/service accounts holding user-admin rights without matching lifecycle governance.
- A "quick login" endpoint or partner flow exempted from MFA without risk review.

**Do not mechanically force human MFA onto machine-to-machine accounts.** Service accounts need workload identities, protected keys/tokens, and scoped privileges; the key requirement is that **no path grants human-equivalent access under weaker controls**.

### 9.3. Never Rely Solely on UI Checks

Hiding a "Continue" button until MFA finishes is a UI control, **not proof that the backend denies access when MFA is incomplete**. APIs, sessions, tokens, and state-changing operations must enforce policy **on the trusted server side**.

A service should explicitly track:

```text
At what level was the user/account authenticated?
    |
    +--> Which method was verified?
    +--> Timestamp of most recent verification?
    +--> Which session/token is in use?
    +--> Current operation's privileges?
    +--> Does this action require step-up?
    +--> Have exceptions/recovery altered assurance?
```

Never store a single Boolean flag like "`mfa_enabled = true`" and treat it as proof that **MFA actually completed for the current session**.

## 10. Conceptual Attack Tree

A threat model can start from **the attacker's goal: gaining unauthorized access to an MFA-protected account**.

```mermaid
flowchart TD
    A["Goal: unauthorized use of MFA-protected account"] --> B["Abuse authentication proof"]
    A --> C["Abuse issued session"]
    A --> D["Find alternate access-granting path"]
    B --> B1["Replay OTP/challenge if verifier lacks protection"]
    B --> B2["Real-time relay or push fatigue"]
    C --> C1["Steal session cookie or token"]
    C --> C2["Session fixation / excessive lifetime"]
    D --> D1["Recovery / reset / factor change"]
    D --> D2["Remembered device / exceptions"]
    D --> D3["SSO, APIs, legacy login, help desk"]
    B1 --> E["Impact: unauthorized access and edits"]
    B2 --> E
    C1 --> E
    C2 --> E
    D1 --> E
    D2 --> E
    D3 --> E
```

This tree guides **defense and testing**, not exploitation checklists. It counters narrow bias like asking only "Is the OTP long enough?" when sessions and recovery present major risks.

### 10.1. Attack – Control Matrix

| Scenario | Asset / Boundary | Primary Controls | Evidence Needed |
| --- | --- | --- | --- |
| TOTP code accepted twice | OTP verifier | Single-use, atomic state update, TTL, retry limits | Test results on consumed codes and concurrent requests |
| OTP relayed in real time | User ↔ verifier | Phishing-resistant authenticator; context alerts; anti-phishing | Protocol binding to RP/origin/challenge |
| Push approved by mistake | Device ↔ IdP | Number matching, context, rate limits, reduce fatigue | Prompt/approval logs and user feedback |
| Session cookie exposed | Browser ↔ RP | Cookie protection, session rotation/expiry/revocation | Cookie attributes, logout handling |
| Refresh token copied | Client ↔ token endpoint | Rotation/reuse detection, scope, sender constraint if fit | Behavior when rotated old token is reused |
| Session fixation | Pre- ↔ post-auth | Regenerate session ID at auth/elevation | Old session does not inherit new privileges |
| Factor reset via email alone | Recovery ↔ enrollment | Commensurate recovery assurance, alerts, approvals | Recovery diagram and authorization tests |
| Unbounded "remember device" | Trust cookie ↔ login | TTL, revocation, step-up, binding | Policy and behavior when conditions change |
| Legacy/API skips MFA | Secondary flow ↔ verifier/RP | Enforce policy by privilege, disable weak paths | Endpoint/flow inventory and test coverage |
| SSO omits assurance level | IdP ↔ RP | Validate claims, consistent `auth_time`/`acr`/`amr` | Token validation, RP step-up policy |

## 11. Three End-to-End Scenarios: Finding Where Systems Actually Fail

### Scenario A — Single-Use OTP Yet Session Still Hijacked

An employee visits a fake login page and enters their password plus fresh TOTP code. The genuine system validates the code once; yet an untrusted intermediary controls the login flow and captures **session access** issued afterward.

**Wrong conclusion:** "OTP is single-use, so account takeover is impossible."

**Accurate analysis:** single-use stops **stale replay** but not **real-time relay** and **session theft**. Add phishing-resistant MFA, session protections, and anomalous-access detection.

### Scenario B — Strong Security Key, Weak Recovery

An admin account authenticates with a cryptographic key requiring a local PIN. However, support workflows let callers remove the key using easily found personal info and control of a recovery email.

**Wrong conclusion:** "Because we use security keys, account takeover cannot happen."

**Accurate analysis:** the **factor-replacement path** has weaker protection than primary login. Enforce help-desk verification, identity/privilege controls, auditing, and alerts—don't just upgrade authenticators.

### Scenario C — SSO Has MFA, App Still Grants Access via Old Session

A user passes MFA at the IdP; an app creates its own session. After an admin revokes the IdP session due to a lost-device report, the app session stays valid and performs sensitive actions.

**Wrong conclusion:** "Logging out of the IdP immediately logs out every app."

**Accurate analysis:** **IdP sessions** and **RP sessions** have separate lifecycles. Implement logout/revocation mechanisms, appropriate RP lifetimes, and step-up. Revoking in one place does not guarantee every linked session or token dies.

## 12. Defense in Depth Aligned to Risk Points

### Layer 1 — Authenticators and Proof

Prefer **phishing-resistant** authenticators where suitable, especially for sensitive accounts; require independent factors; guard seeds/private keys; issue fresh challenges/nonces and validate full context. For OTPs, enforce retry limits, expiration, and **single-use acceptance**.

### Layer 2 — Verifier and Session-Issuance Decisions

Bind requests to account/session/challenge, confirm factors genuinely completed, and never trust client-asserted flags. Regenerate session identifiers after login/elevation. Never issue high-privilege sessions merely because "MFA is enrolled."

### Layer 3 — Sessions, Tokens, and APIs

Protect cookies/TLS; enforce lifetimes, scoping, revocation, and step-up; evaluate sender-constrained tokens where appropriate. Keep **authorization** on every request and omit tokens from logs/URLs.

### Layer 4 — Recovery and Lifecycle Governance

Protect enrollment, factor replacement/removal, recovery codes, trusted-device exceptions, and support procedures. Send alerts for sensitive events and enable rapid reporting/revocation.

### Layer 5 — Monitoring and Response

Watch for OTP replay attempts, unfamiliar logins, new factor enrollments, device switches, push floods, sessions from anomalous environments, and emergency-account usage. Maintain response playbooks to **revoke sessions/tokens, disable suspect factors, force reauthentication, and investigate**.

| Control | OTP Replay | Relay / Phishing | Stolen Session | Recovery Bypass |
| --- | --- | --- | --- | --- |
| Single-use OTP + TTL | **Primary** | Limits somewhat, insufficient | Not directly | No |
| Phishing-resistant WebAuthn/FIDO | Enhances anti-replay | **Primary** when implemented properly | Does not protect issued sessions alone | Does not protect recovery alone |
| Session rotation / revocation | Not directly | Limits damage in some cases | **Primary** | Helpful post-incident |
| Protected recovery / enrollment | Not directly | Closes alternate paths | Limits damage if synced | **Primary** |
| Step-up before sensitive actions | Does not replace single-use OTP | Reduces blast radius | **Limits impact** if enforced properly | Helpful during factor changes |
| Audit, detection, response | Detection | Detection | Detection and response | Detection and response |

**No single "strong MFA solution" replaces all columns.** Select controls according to risk model and target assurance level.

## 13. Risk Assessment and Remediation Priority

Not every weakness carries equal impact. Use a qualitative matrix before prioritizing work:

| Level | Likelihood | Impact | Example |
| --- | --- | --- | --- |
| **High** | Accessible path lacking essential verification/protection | Privileged account takeover or sensitive data loss | Admin-session API skips MFA policy; recovery disables MFA via email alone |
| **Medium** | Requires extra conditions or uncommon flaws | Limited access or disruption | Overly long "remember device" cookie granting standard access only |
| **Lower** | Hard to exploit in current architecture with limited impact | Minor effect, compensating controls exist | Unclear UI while verifier still enforces policy properly |

This is a **starting example**, not an official scoring scale. Each organization must evaluate its own assets, user classes, privileges, networks, attack channels, frequency, and detection capability.

### Commonly Sensible Priority Order

1. **Close policy-bypass paths** granting equal privileges using weaker factors.
2. **Fix verifier replay acceptance** or skipped challenge/MFA-state checks.
3. **Protect and revoke sessions/tokens** that are long-lived or broadly privileged.
4. **Add phishing resistance** where relay/AiTM threats are significant.
5. **Harden enrollment/recovery**, logging, investigation, and user experience.

If a bypass path issues immediate admin privileges, lengthening the primary flow's OTP digits does not address the real risk driver.

## 14. Safe Testing Matrix in Authorized Environments

These cases **validate defensive controls**, not exploit production systems. Run only on authorized test accounts/staging tenants with synthetic data and cleanup plans for test sessions/devices.

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| **R1** | Resubmit an already-accepted OTP for the **same** authenticator | **Rejected** via single-use enforcement |
| **R2** | Two nearly simultaneous requests try consuming the same code in lab | Both cannot succeed; consumption state controlled atomically |
| **R3** | Expired OTP or outside accepted clock skew | Rejected without leaking hints aiding guessing |
| **R4** | Resubmit a WebAuthn assertion for an expired challenge | Rejected; no new session issued |
| **R5** | Assertion with wrong RP ID/origin or signature | Rejected regardless of UI showing "key tapped" |
| **R6** | Authenticator missing UV when service requires UV | Rejected before issuing session |
| **S1** | Successful MFA login following an unauthenticated session | Session identifier rotated/protected against fixation |
| **S2** | Log out or revoke test session | Session cookie/token rejected post-revocation per design |
| **S3** | Change password/MFA factor in test environment | Related session revocation/reauthentication policy enforced |
| **S4** | Idle-expired or absolute-expired session | Cannot continue without reauthentication where required |
| **S5** | Privileged action when prior auth is too old | Requires appropriate step-up; not relying solely on unexpired cookie |
| **B1** | Reuse consumed test recovery code | Old code rejected; usage logged |
| **B2** | Add/remove authenticator from low-assurance session | Denied or requires appropriate reauthentication/approval |
| **B3** | Use "remember device" after factor edit or trust revocation | Old trust does not keep bypassing MFA outside policy |
| **B4** | Log in via API/secondary app or legacy protocol | Does not grant equal privileges under weaker policy |
| **B5** | RP receives SSO session lacking required assurance | Demands step-up or denies sensitive access |
| **B6** | Help desk and recovery test workflows | Enforces RBAC, verification, audit, and proper alerts |

**Do not mark R1 PASS merely because OTPs "change over time"**; verify verifier state after a code is consumed. Similarly, S2 must test **server-side validity**, not only that the browser deleted a cookie.

### 14.1. Test Evidence to Record

- Authenticator method type, verifier state, and version/policy.
- Test case ID, PASS/FAIL result, and timestamp.
- Scoped test account identifier avoiding real-user PII.
- Challenge/OTP state ("used," "expired," or "rejected") recorded safely.
- Verification results for revoked sessions/tokens and step-up prompts.
- Logs of authenticator add/remove, recovery, and exception events.

**Never** include live OTPs, recovery codes, session cookies, refresh tokens, private keys, or TOTP seeds in plaintext inside reports.

## 15. Detection Signals and Response Procedures

### 15.1. Signals to Observe

| Signal | What It May Suggest | Investigation Action |
| --- | --- | --- |
| Already-used OTPs tried again | Replay or abnormal retries | Correlate account, timing, attempt count, and rejections |
| Burst of push prompts in short window | MFA fatigue or client bug | Notify user, rate-limit requests, verify source |
| Successful login followed by session from vastly different context | Session theft or legitimate device/network change | Evaluate risk signals, privileges, and actual activity |
| New authenticator added right after password reset | Possible recovery abuse | Verify owner via trusted channel, audit |
| Consecutive recovery email/phone change and MFA disable | Account takeover risk | Review recovery flow, restrict privileges, revoke |
| Repeated refresh-token reuse events | Token copied or client malfunction | Inspect token family, revoke per policy |
| Privileged accounts using legacy flows | Policy bypass or missing config | Audit protection policies, disable/restrict weak flows |

A single signal **cannot prove an attack**. Cellular IP shifts, new devices, or client bugs can look similar. Balance detection against false alerts and privacy.

### 15.2. When Session Hijacking or MFA Bypass Is Suspected

1. **Confirm and scope:** account, device, timestamps, session/token types, and risky actions.
2. **Halt further access:** revoke related sessions/refresh tokens; disable suspect authenticators or require re-enrollment as needed.
3. **Lock down recovery channels:** block self-service factor additions or email/phone edits during investigation.
4. **Restore owner control:** verify account owner via trusted channel/method, rotate related secrets, and reissue authenticators.
5. **Investigate impact:** check accessed resources, transactions, and used permissions; MFA does not undo edits already made.
6. **Fix root cause:** remediate verifier replay, session lifecycle, SSO policies, legacy flows, or weak recovery.
7. **Document and monitor:** outcomes, impact scope, recovery steps, recurrence detection, and required notifications per policy.

Never assume a password change is enough: **still-valid sessions** or **usable refresh tokens** can continue granting access if not properly revoked.

## 16. Case Exercises

### Exercise 1 — Identifying Replay vs. Relay

A TOTP system rejects an old code on its second submission, yet users can still be tricked into entering fresh codes on a fake page and losing their session. Distinguish the protected property from the remaining threat; propose an authenticator type that reduces real-time relay risk.

### Exercise 2 — Two Requests Using the Same Code

A verifier lets two nearly simultaneous requests succeed with the same test recovery code. Identify the **atomic consumption state** bug and the expected result of test R2/B1.

### Exercise 3 — Post-MFA Session Exposure

A user signs in with a security key and PIN, then loses their session cookie in an endpoint incident. Explain why an attacker may not need to defeat FIDO to gain access; propose session controls and response actions.

### Exercise 4 — Session Fixation

An application fails to rotate the session identifier after the user passes MFA. Why is this risky? When should the identifier change and how should the old session be handled?

### Exercise 5 — Recovery as a Bypass

The main portal requires WebAuthn with UV, yet the help desk can disable factors using easily searchable details. Sketch the bypassed trust boundary and list at least four risk-mitigating controls.

### Exercise 6 — Remembered Device

A "trusted" cookie never expires and survives password changes, authenticator removal, and lost-device reports. Assess the risk and propose lifetime, revocation, step-up, and monitoring rules.

### Exercise 7 — SSO and Assurance Levels

A sensitive app accepts SSO logins from an IdP without checking authentication time or MFA method. Describe when step-up must trigger and why seeing "SSO success" alone is insufficient.

### Exercise 8 — Finding Policy Bypass Paths

An organization operates a website, mobile app, admin API, help desk, service accounts, and emergency accounts. Build a checklist covering **every path capable of granting user access**, noting which need MFA, which need workload identities, and what test evidence to retain.

### Exercise 9 — Prioritizing Fixes

You have three findings: (A) main portal uses non-phishing-resistant TOTP; (B) admin API mints sessions with password alone; (C) session cookie has a slightly long lifetime yet supports revocation. Explain remediation priority for a sensitive-data admin app and which assumptions to verify before deciding.

### Self-Assessment Questions

1. How does replay differ from real-time relay?
2. Why can a short-lived TOTP code still be replayed if the verifier fails to track consumption state?
3. Which risks do WebAuthn signatures bound to challenge and RP ID defend against?
4. Why does single-use OTP not protect session cookies post-login?
5. How does session fixation differ from stealing an already-issued cookie?
6. How do `Secure`, `HttpOnly`, and `SameSite` protect cookies differently?
7. Why does `mfa_enabled=true` fail to prove the current session passed MFA?
8. If an IdP revoked a session, why might an RP application still hold an active session?
9. Why must recovery codes be single-use and monitored?
10. Through which paths can a system using phishing-resistant login keys still be compromised?
11. When is step-up required, and why not rely solely on session expiry?
12. Why are backend and secondary-flow tests more decisive than inspecting only the MFA UI?

## 17. Suggested Answers and Self-Check Criteria

**Exercise 1:** Single-use TOTP prevents **replaying a previously used code**; it does not prevent **relaying a fresh code while still valid**. Cryptographic authentication bound to RP/origin/challenge like properly verified WebAuthn/FIDO reduces AiTM phishing risk.

**Exercise 2:** Allowing two requests to accept one recovery code means the "unused" check and "used" update are not atomic. Correct behavior is at most **one successful consumption**, with subsequent tries denied.

**Exercise 3:** Post-MFA, a session token can become a bearer credential; using a valid token is a separate phase. Protect endpoints/cookies, limit lifetimes, revoke tokens, consider step-up, and investigate account activity.

**Exercise 4:** Unauthenticated and authenticated sessions must not share an identifier that could be fixed beforehand. Regenerate the session identifier after login and privilege elevation; old IDs must not inherit new privileges.

**Exercise 5:** The help-desk path can replace authenticators without matching assurance. Enforce request verification, RBAC, approvals, alerts, auditing, and exception limits.

**Exercise 7:** The RP must know whether prior authentication was strong enough and recent enough for sensitive operations. A successful SSO response does not guarantee suitable MFA; validate tokens/claims and trigger step-up as needed.

**Exercise 9:** An API path **granting admin access while bypassing MFA** usually takes top priority if reachable and high-impact. The remaining two findings are weighed by phishing risk, session abuse exposure, revocation capability, and affected users; avoid rigid ranking before confirming system context.

Acceptable answers clearly distinguish **the attacked proof layer**, **the crossed trust boundary**, **conditions for authentication or authorization acceptance**, **appropriate defenses**, and **how to verify within authorized scope**.

## 18. Summary

MFA is an essential safeguard yet does not eliminate every account-takeover route. **Replay** abuses previously used proof; **real-time relay** forwards fresh proof; **session hijacking** exploits post-authentication access; and **MFA bypass** takes alternate flows with weaker policies or assurance, such as recovery, factor edits, remembered devices, SSO, or legacy APIs.

When threat modeling, walk the **entire lifecycle**: *factor enrollment → authentication → session issuance and maintenance → privilege use → factor change/revocation → account recovery*. At each boundary, ask: **what proof is trusted, is it fresh and context-bound, who can use it, and what other paths grant equal access without it?**

A trustworthy architecture combines **independent and phishing-resistant MFA where fitting**, **anti-replay protection**, **session/token governance**, **backend policy enforcement**, **secure recovery**, and **monitoring/response**. The aim is not adding login prompts, but ensuring critical access can never be granted or sustained via a weaker path than policy promises.

### Official References and Practical Guides

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication requirements, replay resistance, phishing resistance, and authenticator lifecycle.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTPs, cryptographic authenticators, activation factors, and usage limits.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): assurance levels, reauthentication, and AAL conditions.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA bypass, recovery, prompt fatigue, and factor governance.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, brute-force controls, and sensitive flows.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookies, session fixation, session lifecycle, and revocation.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): secure resets and recovery.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): confirming sensitive actions and preventing authorization confusion.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): challenge, origin, RP ID, signatures, UP, and UV.
- [IETF RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based one-time passwords, verification windows, and anti-reuse requirements.
- [IETF RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based one-time passwords and state synchronization.
- [IETF RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to proof of key possession in OAuth.
