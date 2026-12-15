# Step-up Authentication: Raising Assurance Levels for Risky Operations

## 1. Context: Being Logged In Does Not Mean Every Action Is Immediately Permitted

A learner logs into a learning platform using a password in the morning. In the afternoon, they want to view a lesson; that may be a low-risk action. However, if the same session requests to **change the recovery email, disable MFA, change the password, or export sensitive data**, checking only the session cookie may not be enough.

Another example: a user completed MFA at sign-in, yet 12 hours later the session is still valid. If an attacker steals the cookie, they could exploit that long-lived session to perform privileged changes. **Step-up authentication** requires re-authenticating **with higher freshness or stronger assurance** at the time a sensitive action is performed.

Step-up authentication (*context-aware elevated authentication*) means requiring **additional or fresher authentication evidence** when risk, operation type, or policy demands greater trust than the session's current state provides. It does not mean "prompt for an OTP on every button click," nor is it synonymous with rerunning password hashing.

The lesson **"Step-up authentication"** belongs to the **MFA and passwords** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. Throughout this module, passwords must be stored and verified using Argon2id, scrypt, bcrypt, or PBKDF2 with proper salts and work factors to resist offline guessing. Step-up adds a layer of protection across **login flows, sessions, and sensitive operations** when a valid password or session alone is not certain enough.

After this lesson, learners should be able to:

1. Distinguish **initial login, MFA, reauthentication, and step-up**.
2. Determine when to raise authentication requirements based on **action, freshness, risk, and policy**.
3. Prefer **phishing-resistant** methods like WebAuthn/passkeys when appropriate, without equating all OTPs to the same assurance level.
4. Design **step-up challenges** and **scoped/time-bound action grants**, preventing reuse, parameter tampering, or cross-account misuse.
5. Integrate rate limiting, session protection, account recovery, and testing without introducing MFA-bypass paths.

**Key message:** authorizing a sensitive operation must depend on **the right subject, right permissions, appropriate authentication evidence, sufficient freshness, and the exact action** — not merely a `logged_in = true` flag.

## 2. Differences Between Password Verification, MFA, Reauthentication, and Step-up

| Concept | What Question Does It Answer? | Example |
| --- | --- | --- |
| **Password verification** | Does the candidate password match the stored hash? | Argon2id library `verify(stored_hash, candidate)` |
| **MFA** | Is there sufficient evidence from distinct factors per policy? | Password + authenticator OTP or security key |
| **Reauthentication** | Can the session's subject authenticate again right now? | Requiring passkey use again when changing password |
| **Step-up authentication** | Are the current authentication level and freshness sufficient for this action/risk; if not, what more is needed? | An account browsing normal content must complete elevated auth before disabling MFA |
| **Authorization** | Does this account have permission to perform the action on that resource? | User A cannot export User B's data even right after User A steps up |

Step-up typically **includes a reauthentication or MFA challenge**, though policy may mandate a phishing-resistant factor, an independent authenticator, or a combination suited to the account type. One cannot declare "step-up complete" simply because the backend called the hash comparison function again.

### Example Separating Three Decisions

```text
1. Authentication:
   Is User A logged in with a still-valid session?

2. Authorization:
   Does User A have permission to change Account A's recovery email?

3. Step-up policy:
   Is the most recent sufficiently strong authentication still fresh?
   Does the factor used satisfy this action's policy?
   If not: issue a challenge and re-verify before committing.
```

Never use step-up to patch authorization flaws. A session that just authenticated via passkey **still has no authority** to edit another account, escalate admin roles, or bypass approval rules.

## 3. When Should Step-up Be Required?

The decision does not have to rest on a single risk score. Some actions are **inherently** sensitive; others only require step-up when context shifts significantly.

| Action / Context | Risk | Policy to Consider |
| --- | --- | --- |
| Viewing standard learning content | Low | Valid session and corresponding authorization |
| Viewing sensitive personal data or exporting data | Medium–high | Sufficiently fresh MFA/reauthentication depending on data |
| Changing password | High | Sufficiently strong reauthentication, session handling, and alerts |
| Adding/removing an MFA authenticator or passkey | High | Strong step-up; do not let the newly added method self-authorize the initial action |
| Disabling MFA or rotating recovery codes | Very high | Strong, fresh method; possibly additional checks and cooldown |
| Changing recovery email/phone number | High | Step-up and alert via old trusted channel when appropriate |
| Adding an administrator or granting broad roles | High | Step-up + separate authorization/approval, audit logged |
| Sign-in from new device, session-theft signals | Signal-dependent | Step-up may fit; very high-risk cases should deny/investigate |
| Session active for many hours | Freshness decays | Re-challenge with appropriate authenticator before sensitive actions |

**Do not treat minute counts in examples as mandatory standards.** Freshness windows can differ between viewing a profile, changing a password, and admin actions. Define them per threat model, business needs, assurance level, and applicable standards/recommendations.

### 3.1. Typically Useful Risk Signals

- New device, session lacking trusted history, or immediately preceding anomalous events.
- Unexplained IP/ASN/geographic shifts relative to normal context.
- Credential stuffing indicators, repeated password or MFA failures, suspected cookie/session theft.
- User requesting recovery-factor changes immediately after logging in from an unfamiliar device.
- Sensitivity of the target resource, account role, and action privilege.
- Age of the strongest authentication event, not merely cookie creation time.

IP and GeoIP **do not prove identity**: VPNs, NATs, corporate networks, and mobile carriers can cause legitimate context changes. Triggering step-up on a single weak signal can generate false positives; for severe incidents, step-up alone may also be **insufficient**.

## 4. Choosing Step-up Methods Matching the Target Assurance Level

MFA is not a uniform security label. A challenge may be phished, relayed, or channel-hijacked; stronger methods bind authentication to the service's domain and challenge.

| Method | Advantages | Considerations for Step-up |
| --- | --- | --- |
| **WebAuthn/FIDO2/passkey** | Public-key cryptography bound to RP/origin; supports phishing resistance | Library must verify challenge, origin, RP ID, and user presence/verification; assurance also depends on authenticator traits and policy |
| **Hardware security key** | Can raise assurance and reduce password reliance | Requires prior enrollment and backup plans; not automatically equivalent to every AAL |
| **Authenticator app TOTP** | Widely adopted, avoids SMS | Codes can be phished/relayed in real time; enforce attempt limits, replay checks, and secret protection |
| **Push notification** | Convenient with number/transaction verification | *MFA fatigue* and accidental approval risks; avoid ambiguous "Approve" pushes |
| **SMS/voice OTP** | Easy to deploy across some products | Phone number/network dependencies and SIM swap risks; not a strong phishing-resistant choice |
| **Re-entering password** | Can refresh the "knowledge" factor | Does not create an independent factor, especially if the password is compromised |
| **Backup recovery codes** | Helps when an authenticator is lost | Intended for **recovery**, not routine default step-up |

### 4.1. Phishing-Resistant Does Not Equal "Uses OTP"

With TOTP, a user can be tricked into typing the code on a fake site, and the attacker immediately relays it to the real site. With WebAuthn, the authentication message binds to the relying party and browser challenge, mitigating a major class of common phishing attacks.

However, **not every "passkey" automatically meets every MFA/AAL requirement**. You must check whether user verification is required/actually satisfied, the authenticator type, organizational policy, sync behavior, and hardware requirements. When referencing NIST **AAL** levels, verify against the exact applicable standard version rather than labeling AAL2/AAL3 based solely on a library name.

### 4.2. Avoid Turning Challenges into Theater

Never treat the following as valid step-up evidence:

```text
client sends {"mfa_completed": true}
client sends {"auth_time": "2026-11-29T10:00:00Z"}
client sends {"risk": "low"}
client sends a properly formatted OTP that has not been verified by the server
server observes the user clicked "Confirm"
```

Only the trusted backend/IdP, after **cryptographic and policy verification**, may update authentication state. Authentication timestamps and methods must come from an authoritative source, never client-asserted JSON.

## 5. Authentication Freshness and Session State

A session may remain valid hours after a user passed MFA. Therefore, separate:

1. **Session lifetime:** until when does the cookie/token stay active?
2. **Authentication time:** when did the most recent authentication occur?
3. **Authentication methods:** were password, TOTP, passkey, or other factors used?
4. **Achieved assurance:** does it satisfy the policy for this specific action?
5. **Step-up grant:** which exact operation was authorized, and for how long?

An internal state model:

```text
session_id            = random, secret, server-managed
subject_id            = verified account
tenant_id             = organization/access scope
auth_time             = backend verification timestamp
method_evidence       = which authenticator types were verified
strong_auth_time      = time when sufficiently strong level was last reached
session_version       = version used for revocation
risk_state            = suspected signals/session state
```

**Do not use `last_seen_at` alone** as authentication age: routine requests update activity time and keep the session artificially "fresh" forever without reauthentication.

### 5.1. Fresh Authentication Is Not a Fresh Session Cookie

Issuing a new cookie on every request or via a refresh token **does not prove** the user re-entered a password or used a new authenticator. Timestamps must derive from a **verified authentication event**, not session renewal.

Upon completing step-up, you can rotate the session identifier or issue a separate elevation grant. Either way, prevent session fixation, bind the grant to the current session and account, enforce a short TTL, and avoid indefinite privilege elevation.

## 6. Architecture: Identify the Action, Then Step-up Before Commit

A common bug: the frontend prompts for MFA, then the backend stores a generic `mfa_ok = true` flag valid for 30 minutes across all actions. If an attacker alters a request from "view data" to "delete MFA," that generic flag grants excessive privilege.

A tighter design binds elevation to:

- **Subject:** `subject_id`, tenant, and active session under inspection.
- **Action:** e.g., `change_recovery_email` or `disable_mfa`.
- **Resource:** target account/document/permission ID.
- **Target payload:** e.g., the new email address or MFA configuration to change.
- **Freshness and method:** which authentication was verified and whether it is still within window.
- **Usage count:** single-use or strictly policy-bounded privilege.

### 6.1. Flow Diagram

```mermaid
flowchart TD
    A["Client requests sensitive action"] --> B["Backend checks session + authorization"]
    B --> C["Evaluate risk, action type, freshness, and method"]
    C --> D{"Evidence strong and fresh enough?"}
    D -->|No| E["Create step-up challenge scoped to action/payload"]
    E --> F["User completes WebAuthn/MFA appropriately"]
    F --> G["Backend verifies challenge, origin, proof, anti-replay"]
    G --> H{"Verification meets policy?"}
    H -->|No| I["Reject/rate-limit, do not grant privilege"]
    H -->|Yes| J["Issue narrow-scope, short-TTL grant"]
    D -->|Yes| K["Proceed to execution authorization check"]
    J --> K
    K --> L["Re-verify session, permissions, target data, state"]
    L --> M["Commit action + atomically consume grant"]
    M --> N["Audit, notify, revoke sessions when needed"]
```

The diagram separates the **challenge** from **action execution**. Passing the challenge updates only **authentication state**; it never automatically bypasses authorization, input validation, or transaction confirmation.

### 6.2. Defending Against TOCTOU and Parameter Tampering

*Time-of-check to time-of-use* (**TOCTOU**) occurs when data checked initially differs from data used at commit time. For example:

```text
Step-up for changing email to: hocvien@example.org
Attacker modifies final POST to: attacker@example.org
```

If the grant binds only `action="change_email"`, the backend might accept target data the user never approved. For sensitive actions, bind the grant to **canonicalized critical parameters**, record version, and target object. Before committing, re-verify the identical data and current permissions.

For financial transactions or workflows requiring explicit content approval, **transaction authorization** may require displaying and confirming transaction details directly, rather than equating it with "MFA just completed."

## 7. Python Example: Deciding Whether Step-up Is Needed

This snippet illustrates a **server-side policy engine**, not a full authentication library. MFA and WebAuthn timestamps must be recorded by the backend **after genuine verification**, never read from client requests.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum


class Decision(str, Enum):
    ALLOW_TO_AUTHORIZATION_CHECK = "allow_to_authorization_check"
    REQUIRE_MFA = "require_mfa"
    REQUIRE_PHISHING_RESISTANT = "require_phishing_resistant"
    DENY_AND_REVIEW = "deny_and_review"


@dataclass(frozen=True)
class TrustedSessionEvidence:
    account_id: str
    session_active: bool
    mfa_verified_at: datetime | None
    phishing_resistant_verified_at: datetime | None
    risk_compromised: bool


SENSITIVE_ACTIONS = frozenset({
    "change_password",
    "change_recovery_email",
    "disable_mfa",
    "enroll_new_authenticator",
    "grant_admin_role",
})

MEDIUM_ACTIONS = frozenset({
    "export_personal_data",
    "view_billing_details",
})

ORDINARY_ACTIONS = frozenset({"view_learning_content"})


def recent(timestamp: datetime | None, now: datetime, minutes: int) -> bool:
    if timestamp is None or timestamp.utcoffset() is None:
        return False
    age = now - timestamp
    return timedelta(0) <= age <= timedelta(minutes=minutes)


def step_up_policy(
    action: str,
    evidence: TrustedSessionEvidence,
    now: datetime,
) -> Decision:
    # now comes from the backend clock, never from the request body.
    if not evidence.session_active or evidence.risk_compromised:
        return Decision.DENY_AND_REVIEW

    if action in SENSITIVE_ACTIONS:
        if recent(evidence.phishing_resistant_verified_at, now, 5):
            return Decision.ALLOW_TO_AUTHORIZATION_CHECK
        return Decision.REQUIRE_PHISHING_RESISTANT

    if action in MEDIUM_ACTIONS:
        if recent(evidence.mfa_verified_at, now, 10):
            return Decision.ALLOW_TO_AUTHORIZATION_CHECK
        return Decision.REQUIRE_MFA

    if action in ORDINARY_ACTIONS:
        return Decision.ALLOW_TO_AUTHORIZATION_CHECK

    # Fail closed for actions not yet defined in policy.
    return Decision.DENY_AND_REVIEW
```

Usage example:

```python
now = datetime.now(timezone.utc)

session = TrustedSessionEvidence(
    account_id="account-123",
    session_active=True,
    mfa_verified_at=now - timedelta(minutes=30),
    phishing_resistant_verified_at=None,
    risk_compromised=False,
)

assert step_up_policy(
    "view_learning_content", session, now
) == Decision.ALLOW_TO_AUTHORIZATION_CHECK

assert step_up_policy(
    "change_recovery_email", session, now
) == Decision.REQUIRE_PHISHING_RESISTANT

assert step_up_policy(
    "export_personal_data", session, now
) == Decision.REQUIRE_MFA
```

**Important limitations of this example:**

1. The **5-minute** and **10-minute** thresholds are illustrative only, not universal standards for all products.
2. `ALLOW_TO_AUTHORIZATION_CHECK` does not authorize execution by itself: the backend **must still** check object ownership, role/tenant, session, and target payload at commit time.
3. The code does not verify passwords, TOTP, or WebAuthn; it only trusts **backend-verified evidence** packaged into `TrustedSessionEvidence`.
4. `risk_compromised` represents a trusted evaluated signal; real systems may require multiple risk tiers and responses.
5. Unclassified actions return `DENY_AND_REVIEW` so newly added endpoints cannot accidentally skip policy.
6. Accounts requiring specific assurance levels need extra metadata on **authenticator type, user verification, and policy rules**. A timestamp alone does not prove a method meets a target AAL.

## 8. Enforcing via Short-Lived, Narrow-Scope Step-up Grants

To avoid an infinitely reusable `recent_mfa = true` flag, the backend can issue a **step-up grant** after elevated authentication succeeds.

A server-side grant can store:

| Field | Purpose |
| --- | --- |
| `grant_id` or digest of random token | Reference to elevated privilege; avoid storing raw bearer tokens if unnecessary |
| `subject_id`, `tenant_id`, `session_id` | Binds to the exact user and session |
| `action` | Specifies the exact approved operation |
| `resource_id` | Target object permitted for manipulation |
| `payload_digest` | Digest of canonicalized critical parameters |
| `verified_method`, `verified_at` | Strong authentication proof verified and its freshness |
| `expires_at` | Rapid expiration per policy |
| `used_at`, `revoked_at` | Anti-replay and revocation support |
| `session_version`, `resource_version` | Detects session revocation or data mutations after step-up |

Grants must be generated and managed **on the trusted backend**. If passed as a bearer token, use a strong CSPRNG and protect it like a session credential; storing only a SHA-256/HMAC digest of a high-entropy token may fit the threat model. Never put grants in URL queries where logs or Referer headers might leak them. Never accept client-supplied `scope`, `verified_method`, or `expires_at`.

### 8.1. Single-Use Claim Within a Transaction

```sql
-- Illustrative SQL pseudocode (syntax varies by DB).
BEGIN;

UPDATE step_up_grants
SET used_at = :now
WHERE grant_id = :grant_id
  AND subject_id = :subject_id
  AND tenant_id = :tenant_id
  AND session_id = :session_id
  AND action = :expected_action
  AND resource_id = :expected_resource
  AND payload_digest = :expected_payload_digest
  AND expires_at > :now
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING grant_id;

-- If no row returned: ROLLBACK and reject.
-- If returned: re-check current authorization, session_version,
-- resource_version, and all business invariants within the transaction.
-- Then execute the protected operation and COMMIT.

COMMIT;
```

If you only `SELECT grant WHERE used_at IS NULL` and update in a separate step, two parallel requests can consume the same grant. A conditional update or equivalent transactional primitive must ensure **at most one valid execution** for a single-use grant.

Not every action requires a single-use grant. For example, a short support session viewing a group of records may be permitted multiple reads by policy, provided **scope, freshness, target, and permissions** are strictly defined. Upon password/MFA changes or session-theft alerts, invalidate related elevation grants.

### 8.2. Preventing CSRF, XSS, and Session Fixation

Step-up does not replace web security controls:

- If cookies carry sessions/grants, state-changing endpoints require proper **CSRF protection** (`SameSite`, CSRF tokens, and origin checks per design).
- XSS can invoke APIs on the user's behalf and exploit an elevated session. Enforce script controls, XSS defenses, suitable CSP, and avoid leaving grants accessible long-term in JavaScript storage.
- Rotate session IDs or bind elevation grants tightly to prevent **session fixation** and cross-tab/cross-user privilege confusion.
- Never allow a successful step-up on Account A to authorize actions on Account B, even if the browser switches accounts immediately afterward.

## 9. Step-up via IdP/SSO and APIs: Never Trust Unverified Claims

In systems using **OpenID Connect (OIDC)**, applications may rely on an IdP for elevated authentication. Common concepts include:

| Concept | Meaning | Notes |
| --- | --- | --- |
| `auth_time` | Authentication timestamp asserted by the IdP | Differs from token issuance time; verify the token before trusting |
| `acr` | Authentication context class asserted by the IdP | Meaning depends on the policy contract between RP and IdP; do not infer AAL from the string alone |
| `amr` | Authentication methods asserted by the IdP | Insufficient to determine assurance without IdP rules and combination semantics |
| `max_age` | Request parameter bounding authentication age when initiating OIDC | RP must verify the actual outcome (e.g., `auth_time`) against policy |
| `acr_values` | Requested/hinted authentication context | Does not prove the IdP complied; verify guaranteed claims |

Conceptual flow:

```text
Application requests fresh authentication / matching context from IdP.
IdP enforces its authentication policy.
Application receives response and:
  - validates issuer, audience, signature, nonce/state, expiry;
  - checks auth_time/acr/amr against the IdP contract;
  - binds the outcome to the exact session and step-up request;
  - re-verifies authorization before committing the operation.
```

Merely passing `prompt=login` or receiving a new access token **does not guarantee** the user completed stronger MFA. In particular, if the application holds a refresh token, refreshing the token does not prove a fresh user authentication occurred.

For OAuth 2.0, **RFC 9470** defines the step-up authentication challenge protocol so resource servers can signal requirements for elevated authentication. Adoption depends on authorization server/client support and system policy; do not invent custom `acr` strings and treat them as universal standards.

### 9.1. Microservices and Verification at the Point of Execution

The frontend or API gateway may prompt the challenge, but the **service owning the sensitive data** must verify the evidence, grant, and permissions before committing. Do not place checks solely in the UI, and never leave internal endpoints callable directly to bypass step-up. If delegating verification from a gateway to a backend, pass authenticated attributes securely and strictly control trust boundaries.

## 10. How Does Step-up Relate to Password Hashing?

Password hashing and step-up address **different risks**.

| Component | Helps Mitigate | Does Not Mitigate |
| --- | --- | --- |
| **Argon2id/scrypt** | Raises CPU/RAM cost for offline password guessing | Does not stop session cookie theft |
| **bcrypt/PBKDF2** | Password hashing with appropriate cost and salts where required | Does not confirm a new sensitive action was approved by the owner |
| **Unique salts** | Mitigates precomputed rainbow tables and identical-password detection | Does not refresh session age |
| **Step-up** | Demands fresher/stronger proof before risky operations | Cannot replace a KDF when the database leaks |
| **Rate limiting/MFA** | Reduces online guessing and unauthorized logins | Does not fix broken resource authorization |
| **Session management** | Protects cookies, lifecycle, and revocation | Does not replace per-action strong authentication |

### 10.1. When Step-up Requires Re-Entering the Password

The application must take the **candidate password** and call the password-hashing library's `verify()` against the stored hash, never decrypting a hash or computing a single SHA-256 pass to compare. Historical salt/cost parameters live in the stored record or metadata. If the hash is outdated and needs rehashing, generate the new hash with current salt/cost **only after successful verification**, using a conditional update.

Asking the user to re-enter the **same password** increases freshness of the knowledge factor, but **does not create an independent factor** if the password was phished or leaked. For disabling MFA or changing recovery info, policy may require an additional trusted authenticator or controlled recovery flow.

### 10.2. KDF Cost During Step-up

If every sensitive action triggers password verification, bots or attackers holding stolen sessions could trigger Argon2id/scrypt load. Therefore:

- Limit concurrent KDF operations and enforce per-account/session/source quotas.
- Cap password input length and never allow clients to specify cost.
- Monitor CPU/RAM, p95/p99 latency, and repeated verification requests.
- Never silently lower cost under overload; apply throttling and backpressure instead.
- Distinguish wrong passwords, expired challenges, and KMS/IdP failures; never auto-bypass if additional verification services error out.

## 11. Common Step-up Design Flaws

| Flaw | Why Is It Risky? | Prevention |
| --- | --- | --- |
| `if session.logged_in: allow_disable_mfa()` | Ignores session assurance level and freshness | Dedicated step-up policy before sensitive actions |
| Trusting client-supplied `"mfa_ok": true` | Client can trivially spoof it | Use only server/IdP-verified outcomes |
| Authenticating once and setting `is_elevated=true` permanently | Elevated privilege never expires | Short TTL, narrow scope, session binding |
| Challenging for Action A, using grant for Action B | Vulnerable to target swapping / TOCTOU | Bind action/resource/payload; re-verify at commit |
| Using Account A's grant on Account B | Cross-account escalation | Bind subject/tenant/session, verify permissions |
| Reusing an OTP or recovery grant multiple times | Replay and unauthorized escalation | Single-use/anti-replay, atomic updates where needed |
| Uninformative "Approve" push prompt | MFA fatigue, accidental approvals | Number matching, clear context, phishing-resistant methods where needed |
| Frontend-only step-up | Direct API calls bypass it | Mandatory backend enforcement |
| Bypassing MFA when KMS/IdP fails | Creates a bypass during infrastructure outages | Controlled denial/recovery, never auto-downgrade policy |
| Password reset simultaneously deleting MFA | Recovery becomes an MFA bypass | Independent MFA replacement workflow with proper checks |
| Fresh token with stale `auth_time` | Conflates token freshness with authentication freshness | Verify actual authentication time and claims |
| Too many challenges for harmless actions | Friction causes users to seek workarounds | Risk-based policies measuring false positives |

## 12. Recovery When an MFA Factor Is Lost

A user wants to disable TOTP because they lost their phone. They may still know their password, yet lack the additional factor. **Never provide an unconditional "Skip MFA" button merely because step-up cannot be completed.**

A proper workflow requires a **pre-designed recovery path**:

1. Prioritize another registered authenticator or backup passkey/security key.
2. If high-entropy recovery codes exist, verify purpose and account, and consume them **once** per policy.
3. If all proofs are lost, use a recovery procedure with commensurate verification, potentially requiring manual review and an independent trusted channel.
4. Issue a **narrow-scope recovery grant** to enroll a new authenticator — **never a full application session**.
5. Require proof of possession for the new authenticator, write audit logs, send notifications, and review/revoke risky sessions.

A six-digit OTP is not equivalent to a 128–256-bit CSPRNG recovery code. Do not compute `SHA256(six_digit_otp)` and pretend it has 256 bits of entropy. Likewise, **a lost password** and **lost MFA** are two separate problems; resetting a password does not automatically authorize disabling MFA.

## 13. Functional, Security, and UX Testing

A test saying "valid MFA shows success screen" is insufficient. You must test **decision conditions, session boundaries, transactions, race conditions, and recoverability**.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| SU-01 | Valid session views standard content | Passes step-up layer, still undergoes authorization check |
| SU-02 | Password-only session requests disabling MFA | Must complete elevated auth/recovery per policy |
| SU-03 | Session has MFA, but evidence is too stale | Re-challenged before sensitive action |
| SU-04 | Phishing-resistant authenticator just verified validly | Satisfies freshness criteria; still undergoes authorization check |
| SU-05 | Client injects `mfa_completed=true` | Ignored; privilege not elevated |
| SU-06 | Client tampers with `auth_time`/`acr` in request body | No effect; trusts only verified server/IdP evidence |
| SU-07 | Grant issued for changing email A; final POST submits email B | Rejected due to payload mismatch |
| SU-08 | Account A's grant submitted for Account B | Execution prevented |
| SU-09 | Expired or revoked grant | Action denied |
| SU-10 | Two requests race to consume one single-use grant | At most one operation commits successfully |
| SU-11 | Valid password, lacking permission on target resource | Authorization denies after step-up |
| SU-12 | Valid MFA, but session revoked between challenge and commit | Action denied |
| SU-13 | IdP returns new token, but `auth_time` is unchanged | Does not count as fresh auth when policy requires freshness |
| SU-14 | WebAuthn wrong challenge, origin, or RP ID | Backend rejects; privilege not elevated |
| SU-15 | User loses TOTP, still has backup passkey | Recovers per policy without disabling all MFA |
| SU-16 | User loses all authenticators | Dedicated recovery flow; no automatic bypass |
| SU-17 | Stolen cookie used to change password | Fresh step-up limits risk, though XSS/session theft must also be investigated |
| SU-18 | KMS or IdP unavailable | Does not fail open on MFA; safe error handling and monitoring |
| SU-19 | Bot sends repeated bad challenges/OTPs | Rate limits, quotas, and anti-replay take effect |
| SU-20 | Rehash after valid password verification in step-up | Fresh salt/cost, conditional update, does not overwrite concurrent password change |
| SU-21 | Switching tenant or logging into another account mid-flow | Prior grant invalidated for the new context |
| SU-22 | Legitimate users over-prompted for MFA | Metrics reflect user friction; UX tuned without weakening security |

### Tests for the Illustrative Policy Function

```python
def test_step_up_freshness_and_risk():
    now = datetime.now(timezone.utc)
    verified = TrustedSessionEvidence(
        account_id="u1",
        session_active=True,
        mfa_verified_at=now - timedelta(minutes=2),
        phishing_resistant_verified_at=now - timedelta(minutes=2),
        risk_compromised=False,
    )
    assert step_up_policy(
        "disable_mfa", verified, now
    ) == Decision.ALLOW_TO_AUTHORIZATION_CHECK

    compromised = TrustedSessionEvidence(
        account_id="u1",
        session_active=True,
        mfa_verified_at=now,
        phishing_resistant_verified_at=now,
        risk_compromised=True,
    )
    assert step_up_policy(
        "disable_mfa", compromised, now
    ) == Decision.DENY_AND_REVIEW

    assert step_up_policy(
        "unknown_sensitive_action", verified, now
    ) == Decision.DENY_AND_REVIEW
```

This test proves several policy branches behave as designed; it **does not prove WebAuthn/OTP verification itself is correct**. Integration tests with real authenticator/IdP libraries, DBs, concurrency, logout, session revocation, and permission boundaries remain essential.

### Operational Quality Monitoring

- Rate of sensitive actions triggering challenges and succeeding.
- Rejected/timed-out challenges, retry rates, and user drop-off.
- Requests blocked for invalid account/action/expiry/replay on grants.
- Suspected account takeovers or abnormal MFA changes post-step-up.
- Impact on users without backup devices, accessibility methods, and false positives.
- Password verification CPU/RAM load, IdP/WebAuthn latency, and concurrent KDF counts.

Audit logs should record only event IDs, account/action/method/decision, and minimal context; **never log passwords, TOTP seeds, OTP codes, recovery codes, peppers, reset tokens, or cookies**.

## 14. Case Study: Changing Recovery Email After Sign-In

A platform has three states:

**Account A:** signed in via password + TOTP 3 hours ago, session still valid.

**Account B:** signed in recently via passkey, and the backend verified challenge, RP ID, origin, and user verification per policy.

**Account C:** holds a valid session, but cookie-theft signals just appeared.

All three submit a request to change their recovery email.

### Assessment

**A:** an active session does not make a three-hour-old TOTP verification "fresh." Under a policy demanding fresh step-up, an appropriate challenge is required. Simply re-entering the password may still lack an independent factor.

**B:** evidence may satisfy freshness and method criteria if the passkey truly meets service requirements. Nevertheless, the backend must still verify the right account, permissions, new email, and grant binding before commit.

**C:** even if MFA was verified earlier, credible session-theft signals should cause the system to **deny or route to protective/investigative workflows**, rather than always permitting a simple step-up to proceed.

### Discussion Exercises

1. Why is `session_expires_at` insufficient for evaluating authentication age?
2. How does "just completed MFA" differ from "step-up usable for any action"?
3. Which fields should a grant for `change_recovery_email` bind?
4. If two concurrent POST requests to change email share one grant, what must the database guarantee?
5. Why does Account B still need authorization checks despite just using a passkey?
6. When an IdP returns a new ID token after a refresh, why must `auth_time` be checked?
7. If a user loses all MFA factors, why should a password reset not automatically allow deleting MFA?
8. If Argon2id already uses strong salts/work factors, why is step-up still required before changing email?

## 15. Implementation Checklist and Conclusion

- [ ] Classify actions requiring step-up by sensitivity and risk context.
- [ ] Distinguish authentication, authorization, MFA, reauthentication, and step-up in policy.
- [ ] Calculate freshness from **verified authentication events**, not cookie/token refreshes.
- [ ] Ensure step-up methods meet real policy requirements; prefer phishing-resistant where needed, never treating OTP/SMS identically.
- [ ] **Verify and map** IdP `auth_time/acr/amr` claims per policy; never trust client bodies.
- [ ] Enforce step-up and authorization in the backend/data service at the **point of execution**, not only the frontend.
- [ ] Issue narrow-scope, short-TTL grants bound to subject/tenant/session/action/resource/payload with anti-replay.
- [ ] Re-verify permissions and parameters before commit; claim single-use grants atomically/transactionally.
- [ ] Prevent TOCTOU, CSRF, XSS, session fixation, and cross-account/tenant escalation.
- [ ] When password re-entry is required, verify properly with Argon2id/scrypt/bcrypt/PBKDF2 against stored salt/cost; never decrypt hashes.
- [ ] Rehash only after valid verification, using current salt/cost and conditional updates.
- [ ] Enforce rate limits, KDF CPU/RAM bounds, and fail-closed policies when MFA/IdP/KMS are unavailable.
- [ ] Make lost-MFA recovery a separate controlled workflow without auto-skipping missing factors.
- [ ] Emit minimal audit logs, sensitive-action alerts, grant/session revocations, and false-positive telemetry.
- [ ] Test permissions, freshness, replay, race conditions, transaction binding, and IdP integration.

**Key takeaway:** **step-up authentication** demands evidence that is **appropriate, sufficiently fresh, and bound to the exact action** before risky operations. It is neither a blanket MFA flag nor a replacement for authorization; it must be enforced server-side, scoped to session/resource, consumed properly, and backed by protected recovery paths. Step-up complements **secure password hashing with salts and work factors**, strong MFA, rate limiting, and session management across a complete login architecture.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, adaptive/risk-based authentication, and protecting sensitive operations.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, changing authenticators, recovery, and risk controls.
- OWASP, [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — operation binding and preventing post-approval data tampering.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — sessions, cookies, renewal, and escalation defenses.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — reauthentication, assurance levels, and authenticator management.
- IETF, [RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html) — requesting elevated authentication levels in the OAuth 2.0 ecosystem.
- OpenID Foundation, [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — `auth_time`, `acr`, `amr`, `max_age`, and authentication parameters.
- W3C, [Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/) — public-key authentication, challenges, origins, and relying parties.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salts, peppers, and work factors.