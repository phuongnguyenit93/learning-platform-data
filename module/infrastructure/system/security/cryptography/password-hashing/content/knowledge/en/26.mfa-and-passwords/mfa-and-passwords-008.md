# Assessing Assurance

**Assurance** in authentication is the degree of confidence a system can place in the conclusion that **"the requester has proven control over the required authentication factors."** It is neither a boolean `mfa_enabled=true` flag nor simply the number of screens a user passed through. Assurance depends on **the type of evidence**, the independence and attack resistance of factors, how they are bound to a specific account/session/request, recency of verification, risk context, and even **recovery or fallback paths**.

This lesson belongs to the **MFA and passwords** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Within the module's scope, password hashing with **Argon2id, bcrypt, scrypt, or PBKDF2**, unique salts, and appropriate computational costs reduces the effectiveness of **offline password guessing when a database leaks**. Yet even when password hashes are stored properly, passwords can still be phished, reused, or stolen from endpoints. **MFA, passkeys, and assurance policies** add protection for **online** authentication and sensitive operations. Password hashing is a one-way derivation/verification mechanism, not encryption meant for later decryption.

> **Core question:** at the moment an operation runs, **what authentication evidence has the server verified, which threats does it withstand, is it still fresh enough, and is there a weaker path granting the same privileges?** That is how assurance assessment guides system design.

## 1. How Does Assurance Differ from "Correct Password"?

Consider three scenarios:

1. **A:** The user enters the right password. The server verifies an Argon2id hash and grants access.
2. **B:** The user enters the right password, then enters a TOTP code from a separate authenticator app.
3. **C:** The user signs in with a WebAuthn passkey, properly verifying challenge, origin, RP ID, signature, and local *user verification*.

These three scenarios produce different evidence. A proves the sender **knows or obtained the password**; B can additionally prove control of a separate authenticator; C can provide cryptographic proof bound to the service domain and device/authenticator. However, evaluating C still depends on **how the passkey is generated, stored, and synced** as well as recovery policies; you cannot infer the highest assurance level solely from the label "passkey."

| Property | Verification Question | Why Does It Matter? |
| --- | --- | --- |
| **Number and type of factors** | How many genuinely independent categories of evidence were verified? | Two prompts delivered over the same compromised channel may not yield strong MFA |
| **Phishing resistance** | Is the evidence cryptographically bound to the domain/RP and auth session? | Passwords/TOTPs can be relayed through fake sites |
| **Replay resistance** | Can a previously used proof be replayed? | OTPs, assertions, or tokens might be captured mid-flow |
| **Guessing resistance** | Are attempt limits, lock controls, KDFs, and abuse detection enforced? | Stops online guessing and protects stored passwords |
| **Authenticator strength** | How are keys protected, and is user verification required? | A compromised device or cloud sync account weakens evidence |
| **Freshness** | When was the most recent authentication/step-up? | A stale session may be insufficient for sensitive transactions |
| **Recovery and fallback** | If the primary factor is lost, does an easily abused alternate path exist? | The weakest link can allow full account takeover |
| **Post-auth privileges** | Does the evidence suffice for viewing a profile, or for modifying MFA? | Assurance must match the action's impact |

**Assurance is an evaluation of the whole process**, not a single property of a hash, MFA app, or login screen.

## 2. Distinguishing Authentication Assurance from Identity Proofing and Federation

Three concepts are frequently conflated:

| Concept | What Is Assessed | Example |
| --- | --- | --- |
| **Identity proofing assurance** | Confidence that a real-world identity was verified and bound to the account | Document verification or trusted source checks at account creation |
| **Authentication assurance** | Confidence that the session holder proved control of an enrolled authenticator | Passwords, OTPs, WebAuthn/passkeys, MFA, and reauthentication |
| **Federation assurance** | Assurance when authentication evidence is conveyed from an identity provider to a relying party | SAML/OIDC, assertion signatures, audience, issuer, lifetime, policy |

In NIST SP 800-63, these areas are discussed via **IAL (Identity Assurance Level)**, **AAL (Authenticator Assurance Level)**, and **FAL (Federation Assurance Level)**. Signing in with two strong factors **does not automatically prove** a user's legal name and government ID were verified. Conversely, strict identity proofing at signup **does not raise the assurance** of an active session authenticated with a leaked password.

**Standards note:** AAL level names and principles form a useful reference framework; whenever claiming formal standards compliance, verify against the **exact applicable NIST SP 800-63 edition, specific requirements, deployment scope, and audit evidence**. Never treat illustrative tables in this lesson as formal AAL certification for a product.

### Three Conceptual AAL Levels

- **AAL1:** provides basic authentication assurance; may rely on a single factor under the rules for this level.
- **AAL2:** requires higher assurance via appropriate multi-factor authentication and protocol/session controls per the applicable standard.
- **AAL3:** imposes stricter requirements centered on cryptographic authenticators, key protection, and corresponding attack resistance; **never inferred merely from "MFA enabled."**

In systems targeting specific AAL tiers, the distinction between **synced passkeys** and **strictly controlled hardware keys disallowing private-key export** can be decisive. WebAuthn's phishing resistance does not mean every key-storage model satisfies identical key-management and device-assurance rules.

## 3. Evaluating Independence of Authentication Factors

Factors are commonly grouped as:

1. **Something you know:** a secret memorized by the user, like a password or PIN where appropriate to the model.
2. **Something you have:** control over an authenticator, such as a FIDO2 security key or device holding TOTP keys.
3. **Something you are:** a biometric trait, typically used to unlock an authenticator locally; biometric templates should never be treated like replaceable passwords.

Two authentication steps **do not necessarily equal** two factors. Entering a password twice, answering a security question based on discoverable info, or receiving a code in the **same compromised email inbox** may fail to provide real independence.

### Factor-Independence Assessment Examples

| Option | Factors / Evidence | Limitations to Inspect |
| --- | --- | --- |
| Password + re-enter password | Repeated single knowledge factor | Not MFA |
| Password + "Elementary school name?" | Two knowledge items, often easily researched | Not assumed to be a safe independent factor |
| Password + TOTP on separate authenticator | Usually knowledge + authenticator control | Vulnerable to real-time phishing and code relay |
| Password + SMS code | May add phone-number/channel control, yet relies on telecom | SIM swap, porting, interception, malware; not a strong default choice |
| Password + "Approve" push | Can add an authenticator if designed properly | Push fatigue, misclicks, weakly bound challenges |
| Password + WebAuthn security key | Password + cryptographic proof of authenticator possession | Must verify challenge, origin, RP ID, and required flags |
| Passkey with local user verification | Cryptographic proof plus local user verification | Assurance still depends on key/device, sync, and recovery |

**Practical independence** matters more than step count: if an attacker compromising the **same device, browser, email, or sync account** controls every step, effective security may fall below design expectations.

## 4. Phishing Resistance as a Key Assurance Property

A fake site can capture a password and TOTP and **relay them in real time** to the real service. Thus, password + TOTP may qualify as MFA, yet **is not inherently phishing-resistant**.

By contrast, WebAuthn/FIDO2 creates assertions **cryptographically bound to the relying party (RP)**, the session *challenge*, and origin metadata. A spoofed domain cannot simply use the authenticator to produce a valid assertion for the genuine domain's RP ID when the verifier checks the protocol properly.

```text
Password + TOTP via fake site:
  User --> fake site --> password + OTP --> real service
                        (can be relayed)

WebAuthn / passkey:
  Authenticator signs over challenge + RP
  Service accepts assertion only for allowed RP ID/origin
  => Resists relay/phishing attempting to swap target domain
```

### What a WebAuthn Server Must Verify

- **Challenge** generated server-side via CSPRNG, bound to transaction/session, bounded by expiry, and accepted per single-use rules.
- **Origin** and **RP ID hash** matching an explicit server allowlist, never trusting arbitrary client-supplied origins.
- **Signature** verified against the registered public key for a credential ID allowed on that account.
- **User presence** and **user verification** matching action policy; never assume UV is enforced or satisfied unless explicitly checked.
- **Credential state:** account status, lock/revocation status, authenticator characteristics, and clone signals where applicable. Signature counters may stay constant or unhelpful on many authenticators; never treat counters as sole evidence.
- **Challenge and result** bound to the exact login/step-up flow so assertions cannot satisfy another transaction.

**Phishing resistance does not stop every form of account takeover.** If endpoints are malware-infected, sessions are stolen, passkey sync accounts are hijacked, or recovery flows are weak, attackers take another route. **Authenticator** phishing resistance is only one part of **service** assurance.

## 5. Evaluating Common MFA Methods in Practice

| Method | Phishing Resistance | Risks and Assumptions to Evaluate | Operational Notes |
| --- | --- | --- | --- |
| **Password only** | None | Guessing, phishing, reuse, keyloggers | Good KDF + salt protects only stored hashes |
| **Password + TOTP** | Lacks WebAuthn-style origin binding | Code relay; single device holding both password and TOTP | Limit attempts; prevent reuse within window where appropriate |
| **Password + SMS OTP** | None | SIM swap, lost number, SMS interception, telecom dependencies | Avoid for high-risk actions when stronger options exist |
| **Password + push** | Protocol-dependent; typical pushes lack phishing resistance | Push fatigue / approval bombing, accidental taps | Number matching / transaction binding reduces some risks without equaling WebAuthn |
| **Passkey/WebAuthn with UV** | Typically phishing-resistant via RP ID/origin | Key sync, sync-account protection, fallback/recovery | Enforce UV policy, credential lifecycle, enrollment/revocation |
| **Hardware security key/WebAuthn** | Protocol-level phishing resistance | Physical theft, backup keys, attestation/policy management | Supports high assurance when key protection and related controls hold |
| **Recovery codes** | Not phishing-resistant by default | If leaked, bypasses lost factors | Single-use, properly hashed storage, offline safekeeping |

Never claim "SMS OTP is useless" or "TOTP is completely insecure." Both can **meaningfully raise security over password-only** in many settings. Compared to properly deployed WebAuthn/passkeys, however, they carry very different **phishing resistance and channel dependencies**. Assurance must be evaluated against your **threat model**, not an "MFA enabled" marketing label.

### Push Fatigue Can Defeat Two-Step Auth

Once an attacker knows a victim's password, they can flood the victim's device with push prompts until the victim grows annoyed, confused, or taps "Approve" to stop the noise. Mitigations include:

- Capping active challenges, canceling stale challenges, rate-limiting, and detecting abuse.
- Showing clear context, number matching, or transaction binding where appropriate.
- Offering a "I did not request this login" button and locking suspicious challenges.
- Preferring phishing-resistant authenticators for high-risk accounts/actions.

**Do not** assume number matching eliminates every relay threat: victims can still be tricked into reading/sending numbers or approving misunderstood prompts.

## 6. Where Password Hashing Protects Assurance — and Where It Does Not

For password-based accounts, servers **must never store plaintext or decryptable ciphertexts** solely for matching. Store password hashes generated via a dedicated algorithm, unique CSPRNG salts, and tuned cost parameters.

| KDF | Primary Cost Dimensions | Contribution to Password Security | Does Not Solve |
| --- | --- | --- | --- |
| **Argon2id** | Memory, passes, parallelism | Makes offline hash cracking expensive across diverse hardware | Phishing, session theft, recovery email takeover |
| **scrypt** | RAM/compute via `N, r, p` | Memory-hard cost against offline guessing | Relayed OTPs, MFA fatigue |
| **bcrypt** | CPU cost, salt | Raises offline guessing cost | Phishing; also watch 72-byte input truncation |
| **PBKDF2-HMAC** | PRF/HMAC iterations | Increases per-candidate work when properly salted/costed | Not memory-hard like Argon2id; does not stop credential stuffing |

A password hash **is not a second authenticator**: even if the DB uses high-cost Argon2id, signing in with a password alone remains **single-factor**. Do not "award assurance points" as if raising `memory_cost` turns a password into MFA.

Yet **weak KDFs remain a problem** in holistic assessments. If the DB leaks and passwords are weak, attackers recover passwords faster for credential stuffing or attacking recovery flows. Therefore combine **strong KDFs + unique salts + hard-to-guess unique passwords + MFA/passkeys + rate limiting**.

### Why Are Salts Not an MFA Factor?

A salt is a **public parameter** stored alongside the password hash so identical passwords normally produce distinct hashes. It is not a user-held secret, proves no device possession, and adds no second authentication step. **Peppers**, if used, are server-side secrets enhancing hash protection; peppers never become a user MFA factor.

## 7. What Is "Session Assurance"?

Someone might sign in at 08:00 using password + TOTP and stay logged in until 17:00. Late in the day, the system decides whether to let them **change recovery email** or **delete a security key**. The question is not merely "is the session unexpired?" but:

- Which evidence did initial authentication include, and how did the **server** verify it?
- Is it still within the **freshness window** allowed by policy for this action?
- Does the session show new risk signals such as unusual device/location, token duplication, or authenticator changes?
- Did events occur in the meantime — **password reset, lost MFA, recovery email change** — requiring assurance downgrade or reauthentication?

Logical session context representation:

```json
{
  "session_ref": "internal-session-ref",
  "subject_ref": "internal-account-ref",
  "auth_time": "2026-11-29T08:00:00Z",
  "methods_verified": ["password", "webauthn_uv"],
  "phishing_resistant_proof": true,
  "policy_version": "auth-policy-v4",
  "assurance_profile": "mfa_phishing_resistant",
  "session_state": "active"
}
```

This is an **illustrative data model**, not a mandatory JSON schema or an actual auth token. Fields like `methods_verified`, `auth_time`, `phishing_resistant_proof`, and `assurance_profile` must be **created strictly by the server from verified auth events**, never accepted from client requests.

**Session assurance can change over time.** Apply reauthentication/step-up, expiry, token rotation/revocation, and controls for trust-invalidating events. Never assume an unexpired cookie always suffices for high-risk actions.

## 8. Step-up Authentication: Assurance Commensurate with the Action

**Step-up** requires users to supply stronger or fresher evidence **when performing sensitive actions**, instead of forcing maximum friction on every trivial action.

| Action | Acceptable Assurance in an Example Policy | Why? |
| --- | --- | --- |
| Reading public content | No session needed | No protected account info involved |
| Viewing non-sensitive personal profile | Valid session with baseline authentication | Prevents unauthorized private data exposure |
| Viewing financial/medical data or bulk export | Sufficiently fresh session, MFA/step-up per risk | Large impact if session is stolen |
| Changing password in session | Policy-fresh reauthentication | Prevents session hijackers from locking out owners easily |
| Adding/removing MFA/passkey authenticators | Strong, channel-appropriate proof; optionally phishing-resistant | Alters future authentication boundaries |
| Changing recovery email/phone | Step-up and risk checks; notify legacy channel where appropriate | Can open reset-based takeover paths |
| Granting admin roles or changing security config | High-assurance, fresh evidence, audited | Broad blast radius |

**This table is a decision-framing example**, not a legal mandate. Actual policies depend on impact, threat model, supported devices, and organizational requirements.

### Step-up Does Not Mean Asking Only for the Password Again

If the password was phished and the attacker holds a session cookie, re-asking for **the same password** may fail to stop them. A WebAuthn/passkey step verifying user verification and RP/transaction binding provides distinct proof. Conversely, offering "Can't use passkey? Receive SMS code instead" on the same sensitive action without review **lets fallback lower assurance**.

### Authentication Freshness

Systems can set action-specific "fresh" windows. Changing MFA should require a tighter window than viewing a profile page. Windows **must be policy-defined** and measured from server-verified authentication events, never cookie renewals or client-reported timestamps.

## 9. Do Not Confuse High Assurance with "MFA Enabled"

Distinguish these states carefully:

```text
ENROLLED:    Account has at least one MFA authenticator registered.
AVAILABLE:   Authenticator can be used in the current flow and environment.
USED:        A piece of evidence was actually presented in this authentication.
VERIFIED:    Server cryptographically/protocol-verified that evidence.
FRESH:       Verification event lies within the policy-permitted window.
SUFFICIENT:  Evidence + context satisfy the current action's requirements.
```

Having an enrolled security key does not mean **this session used the security key**; the user may have signed in with password + SMS. Assigning `session.assurance="high"` based on `user.has_fido_key` without a genuine WebAuthn assertion is an **authorization bug**.

Likewise, passing MFA in an older session does not carry over automatically to a new session; any "remember this device" cookie needs clear **scope, expiry, risk bounds, and revocation**.

## 10. Assessing Assurance of Recovery and Fallback Flows

**The weakest path can become the attacker's preferred route.** Suppose an account requires passkey login, yet anyone knowing a public date of birth and phone number can call support to "change recovery email" and obtain a reset link. Despite phishing-resistant passkeys, attackers bypass them via a **weak recovery flow**.

| Entry Path | Evidence | Risks to Control |
| --- | --- | --- |
| Primary passkey login | WebAuthn signature bound to RP and challenge; UV per policy | Key/device/sync-account compromise, session theft |
| Fallback to password + SMS | Password and SMS receipt | Phishing, SIM swap, reuse; may provide lower assurance than primary |
| Forgot password via email | High-entropy reset link sent to mailbox | Mailbox compromise, link leakage, reset abuse |
| Lost MFA via helpdesk | Manual identity proofing and approval | Social engineering, insider abuse, easily gathered PII |
| Recovery codes | User-held backup secrets | Code theft/copying; must be single-use and throttled |

### Principles for Recovery Assurance

1. **Assess each mutation authority separately**, never bundling "reset password," "remove MFA," "change recovery email," and "add passkey" into one operation.
2. **Never auto-strip MFA upon password reset.** Genuine MFA loss demands a dedicated recovery workflow with separate evidence/controls.
3. Reset tokens must be **high-entropy CSPRNG bearer credentials**, time-limited, bound to account/purpose, **single-use via atomic transactions**, delivered over trusted channels, and never logged raw.
4. Enforce **rate limiting, anti-enumeration, user alerts, and revocation of related sessions/tokens**.
5. Fallback paths leading to high-risk actions must undergo **assurance evaluation matching required protection**; never let an easily hijacked step replace stronger factors unconditionally.
6. Support operations require **separation of duties, audited approvals, anti-social-engineering scripts**, and independent notification channels where appropriate.

Assurance must be evaluated across the **entire credential lifecycle**, not just a snapshot of the normal-case login page.

## 11. Assurance with Synced Passkeys and Hardware Keys

A passkey may be:

- Held in a tightly managed **hardware authenticator / security key** designed so private keys cannot be exported easily.
- **Synced** across a user's devices through an account ecosystem and provider protections.
- Used on personal devices, shared devices, or environments with differing user-verification policies.

All of these can use WebAuthn and achieve **RP ID/origin phishing resistance**, yet guarantees around **private-key storage/recovery, exportability, sync-account protection, device governance, and ownership continuity** vary.

### Questions to Answer

1. Did the authenticator provide **user verification (UV)** requested and checked by the server?
2. Is the key **device-bound** or syncable/recoverable on other devices? Which assurance policies does that affect?
3. Can the system verify authenticator class/provenance via checked **attestation or metadata**, or is it merely **guessing** from browser headers?
4. Do users have **backup authenticators** to avoid lockouts and overly weak recovery?
5. If a cloud account syncing passkeys is compromised, what monitoring, revocation, and alerts exist?
6. Do critical operations require **specific credential types** or stronger key protection than standard methods?

**Avoid claiming "all passkeys meet AAL3"** or "synced passkeys are insecure." Evaluate against concrete requirements, key properties, and enrollment/revocation/recovery workflows — never product labels.

## 12. Real Verification Happens on the Server, Never Just the Frontend

A UI can render a green "MFA succeeded" checkmark, yet the server must never trust client flags like `mfa_verified=true` or `auth_level=2`. Systems need an explicit server authentication state machine:

```mermaid
flowchart TD
    A["Receive login request"] --> B["Check rate limits and input validity"]
    B --> C["Verify initial factor"]
    C -->|Invalid| D["Generic auth failure, no account disclosure"]
    C -->|Valid| E["Create temporary auth state with restricted privileges"]
    E --> F{"Policy demands extra proof?"}
    F -->|Yes| G["Issue challenge bound to session/RP/purpose"]
    G --> H["Server verifies additional proof"]
    H -->|Invalid/expired| I["No privileges granted, throttle attempts"]
    H -->|Valid| J["Record VERIFIED method/assurance"]
    F -->|No| J
    J --> K{"Sufficient assurance for action?"}
    K -->|No| L["Require step-up or deny"]
    K -->|Yes| M["Issue scoped session/privileges"]
```

Key principles:

- Temporary MFA session tokens **never carry full-session privileges**; enforce narrow scope and short TTL.
- MFA/WebAuthn challenges must bind to the **exact account, session, purpose, and expiry**, preventing cross-session proof reuse.
- Never mark `mfa_verified` before the server verifies the signature/code and safely persists state.
- When the verification service, MFA store, or KMS fails, **fail closed** on unverified assurance requirements; never skip MFA merely to "keep login working."
- Never replay or reuse proofs outside policy; for OTP/recovery codes, enforce attempt limits, time windows, and usage tracking.

**Password KDF success proves only the password factor.** Minting a full session prior to MFA and "waiting for MFA later" creates a severe privilege-bypass path.

## 13. Assessing Assurance by Risk Rather Than Counting Factors

A meaningful assessment combines **asset value**, **adversary capability**, and **evidence reliability**.

### Illustrative Risk Matrix

| Context | Assumed Likelihood/Impact | Assurance Policy to Consider | Limitations |
| --- | --- | --- | --- |
| Reading public pages | Low | No login required | Avoid unnecessary auth |
| User viewing basic profile | Medium | Authenticated session, risk evaluation | Depends on PII sensitivity |
| Login from new device, anomalous source | Above baseline | MFA, favoring phishing-resistant; heightened monitoring | IP/location are never absolute proofs |
| Bulk sensitive data export | High impact | Fresh step-up, clear permissions, audit | MFA does not replace authorization |
| Changing recovery email/phone | High, persistent impact | Strong proof, alerts, consider cooldown | Avoid weak fallbacks |
| Deleting MFA or swapping security key | Very high impact | Strong step-up or policy-governed recovery | Password reset alone is insufficient |
| Accessing admin console | High organizational risk | Phishing-resistant MFA plus strict device/session controls | Must pair with least privilege, review, audit |

This is not a legal AAL-mapping table for endpoints. Organizations must **define assurance requirements** based on financial impact, data sensitivity, admin power, compliance, and operational risk.

### Never Invent Arbitrary Point Sums

A formula like:

```text
password = 1 point
TOTP = 1 point
SMS = 1 point
passkey = 3 points
=> total >= 2 is "high assurance"
```

proves neither factor independence, phishing resistance, nor key protection. An attacker controlling the same mailbox or device defeats two steps, and one weak recovery path invalidates multiple front-door layers. If using a **risk score** for anomaly detection, keep it distinct from **assurance decisions** grounded in evidence and non-bypassable policy requirements.

## 14. Policy Model: From Evidence to Decision

Suppose a system defines three privilege profiles via **internal policy**:

- `basic`: validly authenticated session for routine operations.
- `mfa`: session verified with a policy-compliant independent authenticator, still fresh.
- `phishing_resistant_fresh`: session holding server-verified phishing-resistant proof, fresh enough for sensitive actions.

These are **not** drop-in replacements for NIST AALs; profile names are strictly architectural examples.

### Python Pseudocode: Policy Driven by Verified Evidence

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class VerifiedAuthContext:
    subject_ref: str
    session_ref: str
    methods: frozenset[str]           # Server-verified, never from client JSON.
    phishing_resistant: bool         # Derived from verifier/protocol.
    authenticated_at: datetime       # UTC, server-side.
    credential_version: int


def may_change_recovery_email(
    ctx: VerifiedAuthContext,
    *,
    now: datetime,
    current_credential_version: int,
) -> bool:
    # Illustrative policy: not an AAL calculation or compliance guarantee.
    if ctx.credential_version != current_credential_version:
        return False

    if ctx.authenticated_at.tzinfo is None:
        return False
    age = now - ctx.authenticated_at
    if not (timedelta(0) <= age <= timedelta(minutes=10)):
        return False

    if not ctx.phishing_resistant:
        return False
    if "webauthn_uv" not in ctx.methods:
        return False

    return True


# In a real system, ctx is constructed only from server verification events.
# Never pass client-controlled ctx or methods directly into this function.
```

**What this example intentionally leaves out:**

1. Does not verify WebAuthn — a **dedicated verifier** must check challenge, origin, RP ID, signature, and flags.
2. Does not check session status, account ownership, device state, recovery holds, or risk signals; those belong to business services and the policy engine.
3. Does not assume `authenticated_at` always reflects the latest step-up: **per-method and per-scope timestamps** may be needed.
4. Never sets `phishing_resistant=true` merely because the client claims passkey usage; it must reflect trusted server results.
5. Does not resolve concurrent mutations between auth and subsequent credential updates; execution must check **current credential version and permissions** at commit time.

A real implementation needs **explicit policy versioning, decision audits, fallback testing, and authorization tests**. Never place `methods` or `assurance_level` under client control as self-asserted inputs.

## 15. Federation/SSO: MFA at the IdP Does Not Automatically Inform the Relying Party Correctly

When an app delegates to an identity provider (IdP) via OIDC/SAML, the application usually **cannot directly observe** the password, WebAuthn challenge, or MFA checks run by the IdP. It relies on a **verified** assertion/token and whatever assurance claims the protocol/profile supplies.

Points to evaluate:

- Are token/assertion signatures/keys, issuer, audience, expiry, nonce/state, and required bindings validated properly?
- Does `auth_time` reflect genuine user authentication and remain fresh enough for sensitive actions?
- Do `amr` (*Authentication Methods References*) or `acr` (*Authentication Context Class Reference*) emitted by the IdP carry clear meaning under a **bilateral trust agreement**?
- Does the app **map** IdP policies accurately to internal assurance profiles, rather than blindly granting full access on seeing `"mfa"`?
- Could the IdP have **weak recovery/fallback** paths or policy exemptions unknown to the relying party?
- Is there a mechanism to demand **step-up/reauthentication** from the IdP and verify the returned response truly meets requirements?

**`amr=["mfa"]` does not prove phishing resistance**, and `acr` strings derive semantics from profiles/agreements; never infer assurance solely from claim names. The IdP must provide verifiable evidence and contractual commitments matching app policy.

Never pull `amr` from client-supplied JSON or unverified ID tokens. When assurance claims are missing or insufficient, **treat requirements as unmet** or trigger step-up, never defaulting to highest assurance.

## 16. Assurance, Sessions, and Post-Incident Revocation

Even after strong authentication, events can erode trust in a session:

1. **Password reset or password change:** may increment `credential_version` and revoke old sessions/refresh tokens per policy.
2. **MFA/passkey authenticator removed or replaced:** sessions relying on the replaced method may require re-evaluation.
3. **Recovery channel changed:** long-lasting impact; warrants auditing and alerts over appropriate channels.
4. **Session compromise signals:** stolen tokens, risky context shifts, or untrusted devices may require revocation/reauthentication.
5. **Breached password discovered:** force password change and re-evaluate session/device state.
6. **IdP status changes:** disabled users, revoked assertions, lost MFA, or logout signals may need propagation per federation architecture.

No single "revoke every session on every event" rule fits all products, yet systems must know **when stale verification loses sufficiency** and maintain consistent invalidation/revocation/session-rotation tools.

### Auditing Assurance Decisions

Record events like:

```json
{
  "event_type": "AUTH_ASSURANCE_EVALUATED",
  "subject_ref": "internal-account-ref",
  "action": "change_recovery_email",
  "policy_version": "auth-policy-v4",
  "decision": "step_up_required",
  "verified_method_classes": ["password"],
  "phishing_resistant_proof": false,
  "session_ref": "safe-correlation-ref"
}
```

Never log **passwords, full hashes, TOTPs, raw reset tokens, recovery codes, passkey private keys, cookies, or access tokens**. Audit logs need only conclusions and verified evidence **at metadata level**, guarded by proper access control, retention, and tamper-resistance. Avoid logging excessive IPs, identifiers, or device details without clear purpose and data-protection policies.

## 17. Testing Assurance Against Threat Scenarios

Do not test only `login_succeeds=true`. Test **policy-bypass attacks** within authorized environments:

| Scenario | What the System Must Guarantee |
| --- | --- |
| Valid password, MFA incomplete | Never issues **full session** or sensitive privileges |
| Valid password, bad TOTP | Does not count as MFA; enforces attempt limits and safe errors |
| Account has passkey, session signed in via password | Never sets `phishing_resistant=true` just because a passkey is enrolled |
| Temporary MFA token calls admin API | Rejected due to insufficient scope/assurance |
| Client injects JSON `mfa_verified=true` | Server ignores self-claims; uses verified state |
| WebAuthn assertion with wrong origin/RP ID/challenge | Rejected; never marked verified |
| Replayed OTP/passkey challenge | Rejected per replay/expiry policy |
| Enrolled MFA authenticator revoked | Rejects proofs from revoked credentials |
| 24-hour-old session calls change-recovery-email API | Demands **fresh step-up** if policy requires |
| User lost passkey and requests SMS fallback | Never auto-grants authority stronger than SMS proves |
| Password reset succeeds while MFA remains active | Does not strip MFA; evaluates sessions/tokens |
| Support override removes MFA without approval | Rejected and audited |
| IdP returns missing or untrusted `acr/amr` | Does not elevate assurance; verifies source/claims |
| KDF/Redis/rate limiter/MFA verifier fails | **Fails closed** for assurance-gated privileges; handles availability per policy |
| Two concurrent credential changes | Versioning/transactions prevent lost updates and stale assurance flags |

### Practice Exercise for Designers

Pick an operation like "change recovery email" and build a matrix: **initial auth method × freshness × device source × MFA state × recovery flow**. For each cell, write down the **expected decision**, temp/full session boundary, audit code, and denial behavior. Write conditional authorization code only after that matrix and policy are clear.

If multiple SSO/passkey providers are involved, test **differences across client authenticators** and IdP policies rather than just the happy path in one browser.

## 18. Practice Scenario: Strong Passkey, Weak Fallback

**Context:** an admin application mandates passkeys to log into the dashboard. Passkeys verify via WebAuthn with proper origin/RP ID and user verification. The dev team labels the system "high assurance." However, the "Lost device?" flow allows:

1. Entering a corporate email.
2. Receiving an SMS code on a long-registered phone number never recently re-verified.
3. Using the SMS code to wipe all passkeys, set a new password, and immediately sign in with admin rights.

No alerts go to legacy channels, no cooldown applies, no extra evidence or approval is required, and audits record only `login_success`.

### Assurance Analysis

**Question 1 — Is primary login phishing-resistant?** Properly implemented WebAuthn resists phishing via RP ID/origin binding, which is a **positive** property of the primary flow.

**Question 2 — Is the overall system high assurance?** That cannot be claimed. **SMS fallback** carries SIM-swap/code-interception risks, yet it is allowed to **strip all passkeys and grant admin privileges**. That weak path is enough to negate primary-flow protections against determined adversaries.

**Question 3 — Should all recovery be banned?** Not necessarily. Having zero recovery leaves users permanently locked out or pushes support toward unofficial "backdoors." Design **commensurate recovery assurance**, such as backup security keys, single-use recovery codes, enhanced proofing, and controlled approvals for admin accounts.

**Question 4 — What should be audited?** Recovery requests, evidence types used, policy/approvals, passkey mutations, password changes, credential versions, session revocations, alerts, and admin privilege grants. Never log raw SMS codes, reset tokens, or passwords.

### Improved Design

- **Separate recovery authorities:** password reset permission never automatically includes wiping MFA/passkeys or granting full admin sessions.
- **Provision backup authenticators** at enrollment; guide users on safe storage.
- **Risk-tiered recovery:** for admins, enforce out-of-band checks, independent approval, cooldowns, owner notifications, and policy-appropriate controls.
- **Final-step proof:** post-recovery, withhold full sensitive privileges if policy still demands a phishing-resistant factor; require enrolling a new authenticator in a restricted flow before granting admin access.
- **Session controls:** revoke eligible sessions/refresh tokens, invalidate leftover recovery challenges, enforce credential versions.
- **Comprehensive auditing** with structured events persisted atomically alongside critical credential mutations.

### Lesson from the Scenario

**A strong login path does not make an account strong overall.** Assurance must inspect every route an attacker could take to achieve **the same privileges**, including recovery, fallback, support actions, and existing sessions. One weak authenticator-replacement path can matter far more than tuning password KDF costs higher.

## 19. Common Misconceptions

**"MFA is enabled, so every session is MFA."** False. Evidence must actually be presented and **server-verified** during that authentication or matching step-up.

**"Two input screens equal two factors."** False. Typing a password twice or answering guessable knowledge questions creates no independent factor.

**"Password + TOTP is completely phishing-resistant."** No. TOTP can be relayed in real time; WebAuthn's protocol-level RP binding is a distinct property.

**"SMS OTP is useless."** Not always. It can improve over password-only in many contexts, yet carries telecom and phishing risks; never assume it fits every assurance tier.

**"All passkeys reach the highest AAL."** No. Evaluate key storage, export/sync behavior, user verification, specific standard requirements, and recovery.

**"If a user owns a security key, grant strong access even when signing in via SMS."** False. Assurance reflects the **actual verified evidence of the session**, not the list of enrolled devices.

**"Raising Argon2id memory cost adds an authentication factor."** No. KDFs protect password hashes offline; they never give users a second authenticator.

**"An email reset token can disable MFA because it reached the right mailbox."** Not by default. Mailboxes can be compromised; authority to alter MFA must be evaluated separately by risk.

**"Password reauthentication right before an action is always enough."** Not if the password was compromised. Sensitive tasks may demand stronger or phishing-resistant proof.

**"An IdP assertion saying `mfa` is enough."** No. Verify the token and interpret `amr/acr` per profile, real underlying methods, and IdP policy.

**"Unexpired sessions keep constant assurance."** No. Credential resets, authenticator changes, session risks, and staleness may demand step-up or revocation.

**"A low/high risk score lets us skip WebAuthn checks."** No. Scores inform decisions; they never replace cryptographic proof or mandatory policy rules.

## 20. Assurance Assessment Checklist and Self-Check Questions

### Architecture Checklist

- [ ] Defined **required assurance per action**, rather than one account-wide "MFA enabled" label?
- [ ] Distinguished **IAL / identity proofing**, **AAL / authentication**, and **FAL / federation** when referencing standards or IdPs?
- [ ] Cataloged genuinely independent factors, verification protocols, and authenticator control?
- [ ] Identified which methods are **phishing-resistant** versus relayable OTP/push?
- [ ] For WebAuthn, does the server verify **challenge, origin, RP ID, signature, UP/UV per policy, and credential/account binding**?
- [ ] For synced or hardware passkeys, evaluated key protection, export/recovery behavior, and action assurance requirements?
- [ ] Are session `methods_verified` and assurance granted solely by the **server** from valid proofs, never from client data?
- [ ] Are **`auth_time`**, per-action freshness, step-up, and temporary/full session boundaries enforced?
- [ ] Audited **every fallback, password reset, recovery code, MFA removal, and support override** able to grant equivalent privileges?
- [ ] Do reset tokens have high CSPRNG entropy, TTL, single-use semantics, purpose binding, and zero leakage in logs/third-party URLs?
- [ ] Do password hashes use **Argon2id/scrypt/bcrypt/PBKDF2** with unique salts and benchmarked costs, never storing plaintext/decryptable ciphertext?
- [ ] Do login/MFA/recovery enforce rate limits, anti-enumeration, KDF concurrency bounds, and abuse detection?
- [ ] Are sessions revoked or downgraded in assurance on password reset, authenticator changes, recovery changes, or session-theft signals?
- [ ] If using OIDC/SAML, are tokens/assertions verified and `amr/acr/auth_time` mapped per trust agreements?
- [ ] Are assurance decisions, step-ups, overrides, and credential changes audited **without passwords, tokens, or OTPs**?
- [ ] Modeled and tested error branches, fallbacks, temporary tokens, race conditions, and phishing/email-takeover scenarios?

### Self-Check Questions

1. Why does an Argon2id password hash with a unique salt still not turn single-password login into MFA?
2. Which distinct questions do identity proofing assurance and authentication assurance answer?
3. Do two screens asking for a password and a security question necessarily create two independent factors?
4. Why can password + TOTP qualify as MFA yet lack WebAuthn-like phishing resistance?
5. Which checks in a WebAuthn verifier bind the proof to the relying party and current request?
6. Why can we not automatically claim every synced passkey or every security key achieves identical AAL?
7. An account has an enrolled security key, yet the session logged in via SMS: what determines the session's assurance?
8. Which different risks do `auth_time` and `credential_version` control during step-up?
9. If a user loses their passkey, why can a weak recovery path undermine overall system assurance?
10. Should every password change automatically strip MFA or grant immediate admin sessions?
11. When using an IdP, does `amr=["mfa"]` automatically prove the session is phishing-resistant?
12. Why are rate limits and KDF concurrency caps still needed when MFA is enabled?
13. What must happen when the MFA verifier or KMS is unavailable for an action strictly requiring MFA?
14. Which test cases verify that temporary sessions cannot invoke sensitive APIs?
15. In the scenario with strong passkeys but an SMS fallback capable of wiping passkeys, which attack path dictates real assurance?

**Remember:** **assessing assurance means evaluating genuinely verified authentication evidence and every path leading to access**, not summing points from algorithm names or MFA flags. Salted password KDFs mitigate offline guessing; MFA and passkeys add defense against compromised passwords; **phishing resistance, fresh step-up, session binding, strong recovery, rate limiting, and auditing** sustain trust across the account lifecycle. To claim any specific AAL or compliance level, validate against the standard, profile, and concrete implementation evidence rather than product labels.