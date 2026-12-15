# Risk-Based Policies: Combining Passwords, MFA, and Additional Verification

> **Chapter:** MFA and passwords
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — mastering how to store and verify passwords securely against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, tuning computational costs, upgrading hashes, and protecting sign-in flows.
>
> **Lesson goal:** Design **risk-based authentication / adaptive MFA** policies based on session context, device, attack signals, and action sensitivity; distinguish standard MFA, phishing-resistant MFA, re-authentication, and controlled blocking; and avoid creating vulnerabilities in password change, reset, and account recovery flows.

## 1. Why Should MFA Policy Not Be One Rule for Everything?

A simple rule might say: "Whenever password login succeeds, always prompt for an OTP." It is easy to understand and adds protection, yet it does not cover every scenario cleanly.

For example:

- A user signs in from a familiar device via an enrolled strong authentication method: prompting for an OTP repeatedly too often adds friction without meaningfully raising assurance.
- The same user signs in from an unfamiliar environment in the middle of a credential-stuffing wave: relying on a password alone, even a valid one, may be insufficient.
- An already-logged-in session attempts to **disable MFA**, enroll a new authentication device, change recovery email, or change password: action risk is far higher than viewing a profile page.
- An administrator or organization owner executes a high-impact command: higher assurance is needed than for standard accounts, even from an apparently familiar IP.
- A user loses their phone and asks support to replace MFA: this is a **recovery flow**, not a login missing an OTP where disabling MFA can be granted lightly.

**Risk-based policy** selects **appropriate additional verification measures for each context**. Inputs can include account sensitivity, requested action, current session assurance, and anomaly signals; outputs are **allow, require step-up, hold for further verification, or deny**.

**The goal is not to drop MFA automatically whenever a "risk score is low,"** but to guarantee a **fixed minimum assurance baseline** per account/action class and layer stronger controls when elevated risk is detected. Contractual, regulatory, or enterprise mandatory controls must never be lowered merely because a risk score looks low.

## 2. Distinguishing Password Hashing, MFA, Step-up, and Risk Signals

These components address distinct problems:

| Component | Helps Defend Against | Does Not Solve |
| --- | --- | --- |
| **Password hashing** | Raises **offline** guessing costs when hashes/salts are stolen; verifies passwords without plaintext storage. | Does not block using a leaked valid password via login APIs; does not replace MFA. |
| **Rate limiting** | Reduces **online** brute force / credential stuffing; protects password verifier CPU/RAM. | Does not stop adversaries cracking stolen hashes on private hardware. |
| **MFA** | Demands extra proof beyond knowing a password; reduces takeovers on password leaks. | Not all MFA resists phishing, reverse proxies, or session hijacking. |
| **Risk-based policy** | Evaluates context to demand extra controls or block dangerous actions. | Does not replace strong foundational password hashing or mandatory baselines. |
| **Step-up / re-authentication** | Demands fresh verification at a commensurate level **before a sensitive action**. | Does not replace resource authorization or transactional atomicity. |

**Password storage must remain secure even with MFA present.** For new records, prefer Argon2id where suitable for your deployment environment; bcrypt, scrypt, or PBKDF2 serve specific constraint sets. Every hash creation requires a **unique salt** and tuned cost parameters; the server verifies through the library's **verify** API. MFA is never an excuse to lower Argon2id cost, use `SHA-1/SHA-256(password)`, or neglect password database protection.

Conversely, good Argon2id does not eliminate the need for MFA if an adversary **already knows the real password** via phishing, reuse, or malware. The two mechanisms complement each other under your **threat model**; neither replaces the other.

### Does MFA Always Require a Password?

No. A **passkey/WebAuthn** credential with appropriate properties can support passwordless authentication depending on user verification, organizational policy, and target assurance. Do not mechanically force users to type a password solely because a mechanism is termed "MFA."

In this lesson, "primary authentication" means the user completed the **primary sign-in method accepted by the system** (a password or an eligible passwordless method); **step-up** requires higher assurance prior to risky operations.

## 3. Which Data Sources Determine Risk?

A risk score is meaningful only when each signal has a clear **trust source, applicability scope, validity window, and reliability**.

| Signal | Example Usage | Limitations / Error Modes |
| --- | --- | --- |
| **Account tier** | Administrator, billing account, tenant owner. | Role defines a **minimum** control floor; never lower it for familiar IPs. |
| **Requested action** | Read content, change password, disable MFA, add authenticator, change recovery channel. | Risk varies **within the exact same session**. |
| **Authentication freshness** | How long since the most recent user verification / MFA? | An active session does not imply recent step-up. |
| **Recognized device or key** | Previously used device, enrolled passkey. | Cookies/device IDs can be copied; fingerprinting is brittle and carries privacy risks. |
| **IP/ASN and network behavior** | Anonymous proxies, high-velocity subnets, new IP. | NAT/CGNAT/VPNs put many users behind shared IPs; IPs never prove identity. |
| **Relative location / travel speed** | Two sessions exhibiting impossible travel patterns. | IP geolocation is noisy; "impossible travel" triggers false positives with VPNs/mobile networks. |
| **Velocity** | Many accounts probed from one source; one account probed from many sources. | Affected by corporate egress gateways and distributed botnets. |
| **Credential compromise signals** | Confirmed leaked password/hash, stolen session signals. | Distinguish confirmed vs. suspected signals; severe indicators may mandate blocking. |
| **Recent factor changes** | Newly changed phone, added passkey, changed email or reset method. | Legitimate changes happen too; require extra verification rather than assuming fraud blindly. |
| **Authentication failure history** | Consecutive bad OTPs, abnormal push MFA, repeated resets. | Adversaries may deliberately induce errors to lock out victims. |

**Never skip a mandatory factor based on an "apparently safe" IP.** Extract client IPs strictly from a properly configured **trusted proxy** chain, never trusting raw client-supplied `X-Forwarded-For` headers. A "remembered device" is not strong independent proof on par with cryptographically verified WebAuthn.

Browser-originated signals can be tampered with. Favor server-side telemetry such as failure counts, issued sessions, enrolled authenticator IDs, credential mutations, and audited events; verify trustworthiness and staleness bounds for any external feeds.

### Risk and Privacy

IP addresses, device details, locations, and behavioral traces can constitute personal data. Policies should limit **collection purpose, retention period, read access, and decision explainability**. Never turn a risk engine into continuous surveillance beyond login protection needs. In particular, never use nationality/location or demographic attributes as sole absolute decision rules without clear security justification.

## 4. Designing Risk Tiers and Policy Outputs

A system can begin with four clear tiers rather than an opaque black-box score:

| Tier | Illustrative Context | Potentially Suitable Response |
| --- | --- | --- |
| **Low** | Appropriately authenticated session, no attack signals, routine read operation. | Allow per granted permissions and baseline authentication. |
| **Medium** | New device/network, single anomaly signal without confirmed compromise. | Require suitable step-up MFA, monitor, and rate-limit. |
| **High** | Sensitive action (disabling MFA/changing recovery), privileged account, multiple simultaneous anomalies. | Mandate recent re-auth and **phishing-resistant** method where policy requires; optionally hold for independent verification. |
| **Critical** | Confirmed session theft, clear automation abuse, or credential tampering. | Block dangerous action, revoke sessions, alert, and open controlled recovery. |

This is a **design framework**, not universal mandatory thresholds. Organizations must define "high," "critical," and confirmation evidence per system and real risk appetite.

**Separate contextual risk from per-action minimums:**

- **Viewing a profile** may need only a properly authorized session without fresh step-up on every read.
- **Changing a password** requires policy-mandated re-authentication, typically proving the current password or an approved strong method; never rely on a stale session alone.
- **Disabling MFA, changing recovery channels, adding new authenticators** carry a high baseline floor because adversaries use them to lock in persistence.
- **Changing admin roles, financial settings, or exporting sensitive data** may demand phishing-resistant verification even from a familiar login environment.
- When the risk engine **lacks data or errors out**, never default to low risk to skip step-up. Enforce fail-safe defaults by action class and recoverability.

### Separating "Risk Assessment" from "Policy Decision"

A risk score might be 0–100, yet the final policy output should be **explicit and auditable**:

~~~text
evaluate(context) -> {
    risk_tier,
    action_sensitivity,
    required_assurance,
    decision,          # allow | step_up | hold | deny
    reason_codes,
    policy_version
}
~~~

Risk scores **must never come from the client request body**. Assurance requirements and action mappings live server-side under version and change control; policy updates must be tested before release.

## 5. Choosing Which MFA Matches the Required Protection Level

Not all two-factor options deliver equal attack resistance.

| Method | Strengths | Limitations and Risks |
| --- | --- | --- |
| **Passkey/FIDO2/WebAuthn** | Bound to origin/RP ID via public-key cryptography; **phishing-resistant** when implemented/verified properly. | Requires checking user presence/user verification, device lifecycle, and recovery; never assume all setups share one assurance level. |
| **Physical WebAuthn security key** | Strong hardware isolation and origin-bound phishing resistance. | Requires backup/lost-key planning, secure enrollment, and UX accommodations. |
| **Authenticator app TOTP** | Independent of SMS; widely supported. | **Not phishing-resistant**: users can be tricked into typing codes on fake/proxy sites; needs anti-replay and drift handling. |
| **Push MFA** | Smooth UX via bound app. | **MFA fatigue / push bombing** risk; enforce number matching, request context, and send limits. Not phishing-resistant by default. |
| **SMS/voice OTP** | Broad user reach. | SIM swap, number porting, interception, phishing risks; **PSTN-based out-of-band** is restricted in certain assurance profiles. Never auto-fallback for high-risk actions demanding stronger factors. |
| **Recovery codes** | Mitigates lockout when primary factors are lost. | Must be high-entropy random, securely issued/stored, single-use; never treat recovery codes like full-privilege sessions. |

**Phishing resistance** is not synonymous with "having two steps." TOTP codes can still be relayed to the genuine site in real time by an adversary-in-the-middle. For WebAuthn, verifiers must actually **check challenge, origin, RP ID, signature, and verification flags** as required; rendering a "Passkey" UI button creates zero cryptographic guarantee on its own.

For high-risk operations, prioritize **phishing-resistant** methods, especially for privileged accounts. If a user lacks an enrolled strong factor, never silently **downgrade to SMS** purely for convenience; route to enrollment/recovery with commensurate assurance or apply a hold/review per policy.

### Changing or Replacing Authentication Factors Is Sensitive

An account protected by password and WebAuthn that lets someone **delete the passkey using only an OTP emailed to a compromised inbox** suffers effective security downgrade. **Adding, replacing, deleting, or resetting MFA** must carry dedicated risk-based policies and protections at least commensurate with the authority granted by that operation.

## 6. Risk-Based Decision Flow in Authentication

The flowchart below illustrates coordinating MFA with password verification without letting clients choose policy:

~~~mermaid
flowchart TD
    A["Login or sensitive operation request"] --> B["Check HTTPS, session, permissions, rate limit"]
    B --> C["Primary auth via password verify or passkey"]
    C --> D{"Primary valid?"}
    D -- "No" --> E["Generic error, no privileges; record failure signal"]
    D -- "Yes" --> F["Load role, action, server signals, and policy version"]
    F --> G["Risk engine + assurance floor"]
    G --> H{"Decision"}
    H -- "Critical" --> I["Block, alert, and controlled recovery"]
    H -- "Needs re-auth" --> J["Require fresh re-verification"]
    H -- "Needs MFA" --> K["Step-up via permitted factor"]
    H -- "Sufficient assurance" --> L["Final authorization check and allow"]
    J --> M{"Step-up satisfies requirements?"}
    K --> M
    M -- "No" --> N["Deny/hold; no downgrade"]
    M -- "Yes" --> O["Bind assurance to session and action/TTL"]
    O --> L
~~~

**Key design points:**

1. Risk context is computed from **server-side state**. Clients never declare a "trusted device" with a self-submitted boolean.
2. Primary verification must run properly; for passwords, invoke Argon2id/bcrypt/scrypt/PBKDF2 matching **stored hash, salt, and cost**. Never skip this step because a risk score is low.
3. Apply the account/action **assurance floor** before considering contextual friction reductions.
4. Record **MFA verified / recent step-up** only after validating the exact factor proof, preventing replay, and binding to the right user/session/challenge.
5. After step-up, still **enforce authorization** for the target action. Passing strong authentication never authorizes editing arbitrary accounts or resources.
6. For sensitive actions, bind step-up results to the **action, target account, nonce, or transaction ID** instead of setting an indefinite global flag.

An administrator signing in with a passkey meeting strong assurance requirements may **skip re-entering a password** if policy accepts the method used, yet freshness and scope must still be checked. With password + TOTP, having just entered an OTP does not make TOTP phishing-resistant.

## 7. Practical Code: A Simple, Testable Policy Engine

The Python example below **does not perform logins, read IPs, or verify MFA**. It takes **backend-verified inputs** and decides the required action. Risk tiers are illustrative to highlight **assurance floors**, not mandatory organizational scoring formulas.

~~~python
from dataclasses import dataclass
from enum import Enum


class Action(str, Enum):
    VIEW_PROFILE = "view_profile"
    LOGIN_COMPLETE = "login_complete"
    CHANGE_PASSWORD = "change_password"
    ENROLL_AUTHENTICATOR = "enroll_authenticator"
    DISABLE_MFA = "disable_mfa"
    CHANGE_RECOVERY_CHANNEL = "change_recovery_channel"


class RiskTier(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class Context:
    # All values below must be determined by the backend.
    action: Action
    primary_verified: bool
    baseline_mfa_required: bool
    fresh_reauth_verified: bool
    recent_mfa_verified: bool
    recent_phishing_resistant_verified: bool
    privileged_account: bool
    new_unrecognized_device: bool
    unusual_network: bool
    active_attack_detected: bool
    session_confirmed_compromised: bool


@dataclass(frozen=True)
class Decision:
    risk: RiskTier
    outcome: str
    reason: str


SENSITIVE_ACTIONS = {
    Action.CHANGE_PASSWORD,
    Action.ENROLL_AUTHENTICATOR,
    Action.DISABLE_MFA,
    Action.CHANGE_RECOVERY_CHANNEL,
}
HIGH_FLOOR_ACTIONS = {
    Action.DISABLE_MFA,
    Action.CHANGE_RECOVERY_CHANNEL,
}


def assess_risk(ctx: Context) -> RiskTier:
    if ctx.session_confirmed_compromised or ctx.active_attack_detected:
        return RiskTier.CRITICAL
    if ctx.privileged_account or ctx.action in HIGH_FLOOR_ACTIONS:
        return RiskTier.HIGH
    if ctx.new_unrecognized_device and ctx.unusual_network:
        return RiskTier.HIGH
    if ctx.new_unrecognized_device or ctx.unusual_network:
        return RiskTier.MEDIUM
    return RiskTier.LOW


def decide(ctx: Context) -> Decision:
    risk = assess_risk(ctx)

    # Never use a risk score to bypass primary authentication.
    if risk == RiskTier.CRITICAL:
        return Decision(risk, "block_and_review", "confirmed_attack")

    if not ctx.primary_verified:
        return Decision(risk, "require_primary", "primary_missing")

    # Changing password, adding/removing factors, or changing recovery requires
    # recent re-auth even on a familiar IP/device.
    if ctx.action in SENSITIVE_ACTIONS and not ctx.fresh_reauth_verified:
        return Decision(risk, "require_fresh_reauth", "sensitive_action")

    # When policy demands phishing resistance, never fall back to weak OTPs.
    if risk == RiskTier.HIGH:
        if not ctx.recent_phishing_resistant_verified:
            return Decision(
                risk, "require_phishing_resistant", "high_risk_assurance"
            )
        return Decision(risk, "allow", "strong_assurance_met")

    # Mandatory account/contract MFA does not disappear
    # simply because the risk engine scores context as low.
    if ctx.baseline_mfa_required and not (
        ctx.recent_mfa_verified
        or ctx.recent_phishing_resistant_verified
    ):
        return Decision(risk, "require_mfa", "baseline_assurance")

    if risk == RiskTier.MEDIUM and not (
        ctx.recent_mfa_verified
        or ctx.recent_phishing_resistant_verified
    ):
        return Decision(risk, "require_mfa", "medium_risk_assurance")

    return Decision(risk, "allow", "baseline_and_policy_met")
~~~

**Scope explanation:**

- **fresh_reauth_verified** derives from a re-authentication step meeting organizational assurance rules; it is **not simply** "signed in yesterday."
- **baseline_mfa_required** reflects mandatory MFA from trusted policy; even at low contextual risk, missing MFA cannot pass.
- **recent_phishing_resistant_verified** is set only after genuine backend WebAuthn/FIDO2 verification matching policy, never client-reported.
- **recent_mfa_verified** indicates a policy-valid MFA factor/flow; it does not imply phishing resistance.
- **High risk** here mandates phishing resistance; organizations not yet supporting it for all users must route to controlled enrollment/recovery, **never falling back to SMS automatically**.
- **Action.CHANGE_PASSWORD** illustrates only the assurance decision. Execution must still **verify current password when policy requires, validate the new password, hash it with a fresh salt, and update the DB atomically**.
- **Action.DISABLE_MFA** must not run merely because `decide` returned `allow`: permission and business layers must verify the exact user, factor status, and additional constraints.
- If a user **does not yet hold** a phishing-resistant authenticator and risk is very high, demanding a strong method should route to hold/recovery or controlled enrollment per policy, **avoiding an impossible loop demanding a factor the user never had**.

### Testing the Decisions

~~~python
baseline = Context(
    action=Action.LOGIN_COMPLETE,
    primary_verified=True,
    baseline_mfa_required=False,
    fresh_reauth_verified=False,
    recent_mfa_verified=False,
    recent_phishing_resistant_verified=False,
    privileged_account=False,
    new_unrecognized_device=False,
    unusual_network=False,
    active_attack_detected=False,
    session_confirmed_compromised=False,
)

assert decide(baseline).outcome == "allow"

baseline_with_mfa = Context(
    **{
        **vars(baseline),
        "baseline_mfa_required": True,
    }
)
assert decide(baseline_with_mfa).outcome == "require_mfa"

new_network_device = Context(
    **{
        **vars(baseline),
        "new_unrecognized_device": True,
        "unusual_network": True,
    }
)
assert decide(new_network_device).outcome == "require_phishing_resistant"

disable_mfa = Context(
    **{
        **vars(baseline),
        "action": Action.DISABLE_MFA,
    }
)
assert decide(disable_mfa).outcome == "require_fresh_reauth"

attacked = Context(
    **{
        **vars(baseline),
        "session_confirmed_compromised": True,
    }
)
assert decide(attacked).outcome == "block_and_review"

approved_strong_stepup = Context(
    **{
        **vars(disable_mfa),
        "fresh_reauth_verified": True,
        "recent_phishing_resistant_verified": True,
    }
)
assert decide(approved_strong_stepup).outcome == "allow"
~~~

The example uses **dataclasses and Enums** to express policy clearly. This is a **logic exercise**; it does not prove tests were executed while authoring this content. Production systems also require: tamper-proofing against client state manipulation, policy versioning, timeouts, concurrent session handling, key enrollment, auditing, rate limiting, genuine risk signal verification, and full end-to-end auth testing.

### When Should Scoring Models Not Be Trusted?

A scoring model may output `risk=low` simply because telemetry failed to arrive during an outage. Therefore, the engine should track **signal completeness and confidence**; when critical signals are unavailable, enforce strict baselines or require stronger checks on sensitive actions rather than treating **missing data as zero risk**.

## 8. Binding Step-up to Sessions and Protected Operations

After passing MFA, storing a global `mfa=true` flag valid for days creates a shortcut for other sensitive operations. Distinguish **previously verified** from **current assurance valid for this specific action**.

An assurance record can hold:

~~~text
session_id
subject_user_id
authenticator_type
phishing_resistant_verified
authentication_time
step_up_time
assurance_scope         # e.g., change_recovery_channel
bound_action_nonce      # if transaction binding is required
assurance_expires_at
authenticator_id_or_key_reference
policy_version
~~~

**These attributes must be issued and checked server-side**, never read from `localStorage` or client-editable query strings. Never log session tokens or authenticator secrets.

Policy example: a valid WebAuthn step may be accepted for **a specific MFA-disabling action for a few minutes**, without automatically authorizing changing recovery email in another session hours later. Exact timeouts are organizational decisions; no single duration fits all actions.

### Re-Checking Immediately Before Commit

A recovery-channel change may take time to process. Meanwhile, the account could be locked, an authenticator revoked, or another operation might have updated credentials. Execution must **re-verify authorization, credential status, and revision** inside a transaction or conditional update, never relying indefinitely on stale risk decisions.

~~~mermaid
sequenceDiagram
    participant Client
    participant API
    participant Auth as Authenticator
    participant DB as Credential DB

    Client->>API: Request to change recovery channel
    API->>API: Check policy and risk (server-side)
    API-->>Client: Require WebAuthn step-up
    Client->>Auth: Verify user and sign challenge
    Auth-->>API: Assertion for challenge/origin/RP ID
    API->>API: Verify assertion, action binding, and TTL
    API->>DB: BEGIN; check revision/permissions still valid
    DB-->>API: Valid state or conflict
    API->>DB: Conditional UPDATE + audit/outbox; COMMIT
    API-->>Client: Result or re-verification prompt
~~~

This diagram shows only the **orchestration concept**; real WebAuthn must enforce challenge/session binding, RP ID, origin, credential public key, user verification, and all library/protocol security requirements.

## 9. Dedicated Policies for Registration, Password Change, and Reset

A frequent mistake is building risk-based policies only for **POST /login** while leaving credential-mutation flows weak.

| Flow | Critical Risks | Recommended Policy |
| --- | --- | --- |
| **Registration** | Automation, email/OTP abuse, bulk account creation. | Rate limiting, appropriate channel verification, password policy, and secure hashing. |
| **Login** | Unfamiliar IP/device, credential stuffing, session-theft signals. | Proper primary verification; adaptive MFA/step-up layered over baseline. |
| **In-session password change** | Stolen cookie/session, old credentials still valid? | Fresh re-auth, CSRF defense, MFA policy; hash new password with fresh salt, CAS/transaction. |
| **Forgot password / reset token** | Compromised email or SMS, flooding, leaked tokens. | Time-limited single-use CSPRNG tokens, rate limits, revision checks, revoke reset tokens post-use. |
| **Lost-MFA recovery** | Support social engineering, compromised recovery channel. | Reliable identity proofing, risk-based / maker-checker approvals for sensitive accounts. |
| **Add/remove authenticator** | Session hijacker adds rogue MFA or disables victim's MFA. | Recent strong authentication, old-channel notifications, session limits, and audit. |
| **Change recovery email/phone** | Adversary redirects all subsequent reset tokens. | Policy-defined verification on old/new channels, strong step-up, consider hold/cooldown. |
| **Session revocation** | Lost device, compromised account, password change. | Revoke refresh tokens, check session epoch/denylist where needed; self-contained JWTs do not auto-expire. |

### Reducing Friction Never Means Dropping Password Protection

Suppose policy classifies login from a familiar device as **low risk**. The backend must still:

- Read the stored scheme and hash accurately.
- Call the Argon2id/bcrypt/scrypt/PBKDF2 verify library with the matching salt and cost.
- Enforce rate limiting and CPU/RAM budgets.
- Check account status, permissions, and minimum MFA requirements for the account.
- Issue sessions only after all checks succeed.

Never "fast-path login" by checking SHA-256(password), skipping password checks on familiar IPs, or lowering stored hash costs. Risk levels adjust **additional verification requirements**, never weakening mandatory password verification.

## 10. Controls Against MFA Bypass and Downgrade

An attacker never needs to break WebAuthn if a weaker **recovery, fallback, or enrollment** path can replace it.

Check every one of these areas:

1. **Weak fallback:** prompt asks for passkey, yet a "Skip via email/SMS" button grants full access without equivalent recovery checks.
2. **Infinite remember-device:** stolen or non-expiring "trusted device" cookies skip MFA forever.
3. **Under-verified enrollment:** someone holding a stolen session can add their own authenticator and immediately use it as a strong factor.
4. **MFA fatigue:** users bombarded with push prompts tap approve out of exhaustion; enforce number matching, context, and prompt caps.
5. **OTP replay:** accepting the same TOTP code twice within one time-step; track accepted steps per authenticator and policy.
6. **Session swapping:** step-up completed on session A gets misapplied to session B or another action.
7. **Reset tokens used as sessions:** bearer reset tokens granted rights to change emails, disable MFA, or read data instead of only setting passwords.
8. **Client-controlled risk scores:** client sends `trusted=true`, `country=local`, or `MFA-verified=true` to bypass checks.
9. **Policy drift:** two instances run different policy versions, inadvertently exposing a weaker access path.
10. **Fail-open when risk provider breaks:** risk service errors cause APIs to allow sensitive actions without step-up.

**Foundational rule:** every path mutating credential state must uphold a defined **assurance contract**. If a phishing-resistant method is lost, use a vetted recovery flow; never auto-grant equivalent privileges based solely on email receipt.

## 11. Deploying and Operating Risk-Based Policies

A great policy on paper can lock out legitimate users or prove ineffective if rolled out without monitoring. Deploy incrementally:

1. **Inventory:** catalog current login methods, devices, privileged accounts, and sensitive operations; check passkey/WebAuthn support and recovery channels.
2. **Define baselines:** lock in minimums per role/action invariant to risk scores. Ensure current password hashing uses appropriate salts/work factors.
3. **Observe signals:** run risk signals and edge cases in **shadow/monitor** mode before broad automated blocking.
4. **Version policies:** establish ownership, peer review, formal change control, and safe rollback for rule sets.
5. **Roll out scoped step-up:** prioritize high-risk actions and privileged accounts; ensure working recovery for users lacking strong factors.
6. **Control load:** rate-limit by IP/account, cap concurrent KDFs and outgoing challenges/OTPs/pushes; capacity-plan for peak hours.
7. **Track risk and UX:** monitor MFA completion rates, drop-offs, false-positive blocks, legitimate recoveries, and detected takeovers.
8. **Run game days:** test risk provider outages, stolen devices, session compromises, recovery channel changes, webhook/outbox failures, and concurrency spikes.

### Metrics and Auditing

| Category | Suggested Metrics | Purpose |
| --- | --- | --- |
| Risk classification | Risk tier distribution, missing/stale signal counts, policy versions. | Spot cases downgraded due to missing telemetry. |
| MFA friction | Step-up rate, challenge success, abandonment, recovery attempts. | Balance UX with assurance requirements. |
| Attack signals | Failed password attempts, credential stuffing, MFA fatigue, revoked sessions. | Confirm policies actually detect attacks. |
| False positives | Legitimate users held/denied, appeal rates, VPN/NAT impact. | Tune thresholds and reduce unfair friction. |
| Auth resources | Argon2id verify p95/p99, CPU, RAM, KDF queue depth, 429 rate-limit counts. | Keep service resilient under abuse. |
| Credential changes | Added/removed MFA, password/recovery changes, consumed reset tokens, privilege changes. | Spot bypass routes and aid investigations. |

Audit logs should capture **decision, reason code, policy version, access-controlled account/action ID, achieved assurance, timestamp, and event ID**. Never log passwords, peppers, OTPs, raw recovery tokens, WebAuthn private keys, TOTP secrets, or unnecessary raw fingerprints. Logs holding IPs or device details require strict access controls and retention bounds.

**Never optimize for a single metric** like minimizing MFA prompts. Reducing friction by allowing dangerous operations without re-verification is a security flaw, not a UX improvement.

## 12. Policy Test Matrix

| Scenario | Illustrative Level / Condition | Expected Result |
| --- | --- | --- |
| Routine login, valid primary, no anomalies | Low, baseline satisfied. | Proceed per account minimum policy; retain session checks. |
| Same user on a new device | Medium. | May demand MFA; never trust unverified "trusted" cookies. |
| New device and unusual network simultaneously | High. | Strong step-up per policy; never downgrade to SMS when phishing resistance is required. |
| Admin on a familiar device | High floor by role. | Retain mandatory strong MFA even when risk signals are low. |
| Disabling MFA from an old session | High floor + lacking fresh re-auth. | Deny until fresh compliant verification completes. |
| Recent WebAuthn step-up for exact action/session | High assurance, within TTL. | Allow if authorization and user status remain valid. |
| WebAuthn challenge from invalid origin | Fails factor proof. | Reject; never set recent phishing-resistant flag. |
| TOTP replayed within an already-used time step | OTP replay. | Reject per anti-replay rules; do not raise assurance. |
| Unsolicited continuous push flood | MFA fatigue. | Rate-limit, show context, flag anomaly; never auto-approve. |
| Adding MFA using only a stolen session cookie | Sensitive action. | Enforce recent re-auth/step-up; prevent authenticator overwrite. |
| Password reset using consumed/expired token | Lacks reset authority. | Reject; do not commit new hash. |
| User lost passkey and lacks strong factors | Recovery. | Approved recovery workflow; no unconditional weak fallback. |
| Risk service timeout or missing telemetry | Unknown confidence. | Enforce floor; hold/step-up sensitive actions, never fail open blindly. |
| Distributed botnet, low volume per IP | Per-IP limit misses it. | Per-account/global/risk controls stop brute force and KDF overload. |
| Session confirmed compromised | Critical. | Block, revoke / trigger incident response and recovery per policy. |
| Two concurrent recovery-channel changes | State/revision may diverge. | Re-verify via CAS/transaction; never honor stale approvals indefinitely. |
| One instance runs an outdated policy version | Deployment inconsistency. | Detect and safely roll out/roll back; block weak paths. |
| Legacy password account on bcrypt/PBKDF2 | Legacy hash needs valid verification. | Verify with stored salt/cost; upgrade via rehash per policy without dropping MFA. |

### Comprehensive Scenario

An employee normally signs in from an office workstation using password and TOTP. Today, multiple failed login attempts occur across various IPs; shortly afterward, a valid-password login appears from an unrecognized device on an unusual network. That session attempts to **disable MFA** and change the recovery email.

**Sound procedure in principle:**

1. First, the backend verifies the password via the stored password hashing algorithm (Argon2id or eligible legacy verifier), guarded by rate limits and KDF concurrency caps.
2. The risk engine detects **new device + unusual network + prior failed attempts**. Policy elevates the risk tier to high/critical depending on confidence and attack severity.
3. Never authorize disabling MFA or changing recovery channels on a valid password alone. Sensitive actions require recent strong step-up; if session compromise is confirmed, block and initiate incident response.
4. If policy demands **phishing-resistant** auth, TOTP cannot substitute for WebAuthn. If the user lacks an eligible factor, route to controlled enrollment/recovery rather than emailing/SMSing an OTP to disable MFA.
5. After valid verification, the server **re-checks account state/revision/authorization** before committing changes; it writes audits and alerts still-trusted channels.
6. If the user successfully changes or resets their password, create a fresh hash with proper salt/work factor and revoke sessions/reset tokens per policy; never assume changing a password automatically revokes all other tokens without explicit mechanisms.

### End-of-Lesson Checklist

1. Enforce an **assurance floor** per role and action that low risk scores cannot override.
2. Risk signals must have trusted sources, validity windows, missing-data handling, and privacy limits.
3. Distinguish **TOTP, push, and SMS** from **phishing-resistant WebAuthn/FIDO2**; never treat all MFA equally.
4. Primary authentication and password verification **are never skipped** for "trusted devices."
5. Passwords are stored with **Argon2id or a dedicated password hashing algorithm**, unique salts, and benchmarked costs; MFA does not replace hash protection.
6. Login, password change, MFA add/disable, recovery change, resets, and admin actions each enforce sensitivity-matched policies.
7. Step-up binds to user/session/action, has a TTL, and is server-verified with anti-replay/fatigue defenses.
8. Never auto-fallback weakly to bypass strong MFA requirements; recovery requires vetted proof and approvals.
9. Enforce IP/account rate limiting, global KDF concurrency caps, and fail-closed error/timeout handling on sensitive operations.
10. After additional verification, still verify **authorization and latest credential status**, applying atomic updates on security mutations.
11. Policies are versioned/audited, rolled out with false-positive monitoring, and tested for bypasses and recovery.
12. Never log secrets into telemetry; enforce retention and access controls on IP, device, and risk-signal records.

**Remember:** Risk-based MFA policy is **how authentication requirements adapt to context**, never a switch to weaken security when risk scores look low. Maintain **minimum protection floors per role and action**, step up verification on anomaly signals, favor phishing-resistant authentication for sensitive actions, harden fallback and recovery paths, and preserve salted, appropriately costed password hashing against offline guessing.

**References:** [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html), [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/). When implementing, consult your organization's assurance requirements, protocol versions, and operational policies.