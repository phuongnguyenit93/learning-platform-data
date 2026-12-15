# Recovering from lost MFA: regaining access without opening an account takeover path

## 1. Losing MFA is a recovery incident, not a reason to automatically skip authentication

A user still knows their password but loses the phone holding their TOTP app. Another swaps phones, misplaces a FIDO2 security key, loses access to a passkey-registered device, or no longer owns the phone number receiving OTPs. They need their account back; simultaneously, the system must assume **attackers can also claim "I lost MFA"** to try bypassing the second defensive layer.

**MFA** (*multi-factor authentication*) requires evidence from multiple appropriate authentication factors, such as a password plus an additional authenticator. A **lost-MFA recovery** flow must provide a controlled path for legitimate users to re-enroll authentication methods, **never turning a "forgot MFA" button into an off-switch for anyone who knows the password**.

This lesson belongs to the **Account recovery** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The overarching goals of the module are storing and verifying passwords securely against offline guessing, distinguishing password hashing from decryptable encryption, applying Argon2id/bcrypt/scrypt/PBKDF2 with salts and work factors, and protecting the full login lifecycle.

MFA recovery builds directly on those goals: **well-hashed passwords are not enough** if a recovery path lets an attacker enroll a new factor using only a compromised email or an unverified support call.

After this lesson, you will be able to:

1. Classify scenarios involving loss of **one factor**, loss of **all factors**, and suspected **account takeover**.
2. Design the priority order of recovery options: backup devices, another passkey/key, backup codes, and then enhanced verification workflows.
3. Generate, store, and **atomically consume once** high-entropy recovery codes without confusing them with six-digit OTPs.
4. Build the flow **verify recovery right → restricted session → enroll and verify new MFA → complete**, with notifications and session protection.
5. Handle support staff, SSO logins, risk alerts, privacy data, concurrency tests, and suspected fraud cases.

**Core principle:** the recovery path is a **high-risk authentication path**, not a harmless help feature. Its trust level must match the access it can restore.

## 2. "Lost MFA" scenarios are genuinely distinct

| Scenario | What does the user still have? | Typically suitable handling |
| --- | --- | --- |
| TOTP phone broken, registered security key remains | An independent authenticator still works | Authenticate with remaining key; enroll replacement after policy-defined extra checks |
| Lost one passkey, synced passkey/backup key remains | Another valid authentication method exists | Use remaining method and clean up authenticator list |
| Lost OTP app, pre-issued **single-use recovery codes** remain | Backup recovery secret | Combine with required recovery conditions; consume code atomically, then enroll new MFA |
| Lost all authenticators and backup codes | Only password, email, or support info/documents remain | Assurance-matched proof of control/identity workflow, potentially needing manual review and delays |
| Suspected compromise of email/phone/device | Recovery channels may be untrustworthy | Halt automated recovery, escalate to incident response, verify via another trusted channel |
| Enterprise account signing in via IdP/SSO | Authentication factors managed by the organization | Recover at the IdP per org policy; never bypass MFA locally in a relying application |

"Still having the right password" and "still controlling the account" are not synonymous. Passwords can be phished, reused from another breach, or cracked from a leaked password hash database.

### 2.1. Distinguishing forgotten password and lost second factor

**Forgotten password:** the user needs to set a new password through a valid reset workflow. The system cannot decrypt hashes to return old passwords.

**Lost MFA:** the user needs to restore proof of the additional factor or enroll a new authenticator. **Resetting the password must not by default clear registered MFA factors.**

**Lost both password and MFA:** much higher risk; never combine two weak recovery workflows into a "no-evidence-needed" shortcut. A recovery policy must define trusted independent sources and may require manual support or stronger identity workflows.

## 3. Greatest threat: turning recovery into an account takeover bypass

Assume an attacker already knows a user's password yet is blocked by a passkey/TOTP. If the UI offers:

```text
I lost MFA
  -> send 6-digit code to any email the requester enters
  -> verify code
  -> disable MFA
  -> log in right away with the old password
```

then the system has handed the attacker an alternate route around its second layer—especially if the email is also compromised or the delivery address can be arbitrarily changed.

Typical threats:

- **Recovery channel compromise:** email, SIM, or notification device is no longer controlled by the account owner.
- **Social engineering:** caller recites full name, phone number, email, and purchase history while pressuring support to delete MFA.
- **Credential stuffing:** valid password comes from another breach; attacker probes for an MFA reset path.
- **Phishing backup codes:** user enters a recovery code or reset link on a spoofed page.
- **Stale session abuse:** a stolen session requests enrolling a new authenticator without reauthentication.
- **Race/replay:** the same recovery code is submitted concurrently multiple times and accepted more than once.
- **Account enumeration/DoS:** API reveals who has MFA enabled, or bad actors spam recovery requests to lock accounts/flood inboxes.

### Do not confuse trust sources

An email used to **notify about MFA changes** is not necessarily strong enough to act as the **sole factor authorizing MFA changes**. Likewise, SMS can assist some flows yet carries SIM-swap and number-takeover risks. No recovery option is inherently safe merely for using a "second channel"; evaluate **channel independence, verification assurance, and account value**.

## 4. Prepare ahead: recovery must be designed when MFA is enabled

Safe recovery is far easier when planned **before users lose their authenticators**.

### 4.1. Encourage multiple independent authenticators

Where architecture supports it, allow enrolling multiple devices/passkeys or backup security keys—for example, a daily FIDO2 key plus a backup key kept somewhere safe. If one key is lost, the user can still sign in with the other.

However, **independence is not always absolute**: two passkeys synced via the same cloud account may depend on that provider's single recovery mechanism. Explain real recovery dependencies rather than merely counting "registered devices."

### 4.2. Issue recovery codes before incidents happen

Backup recovery codes should be:

- Randomly generated via **CSPRNG**.
- Sufficiently **high-entropy**, never six-digit codes or identifying info.
- Bound to the exact **account and MFA recovery purpose**.
- **Single-use**, invalidated once redeemed, with rotation/revocation controls.
- Displayed **once** for the user to store safely; never included in plaintext inside logs, tickets, or unnecessary emails.
- Rate-limited on attempts, even when codes have high entropy.

Let users see **how many unused codes remain**, generate a new set after sufficient authentication (invalidating the old set), and **provide no feature to re-view previously issued plaintext codes**.

### 4.3. Fallbacks must not accidentally be weaker

| Option | Pros | Limits/risks |
| --- | --- | --- |
| Registered backup authenticator/passkey | Less support reliance; can preserve strong authentication | Requires user preparation; depends on authenticator model |
| Single-use random recovery code | Works when device is lost; straightforward server implementation | Can be leaked/phished; needs secure storage and rate limits |
| Enterprise IdP-managed recovery | Leverages existing HR/admin processes and identity sources | Depends on IdP policy, permissions, and monitoring |
| Manual support verification | Can assist users who lost every method | Vulnerable to social engineering; costly, slow, needs approvals and audits |
| Standalone email or SMS | Familiar to users; viable at certain risk levels | Vulnerable to channel takeover; **not implicitly sufficient** to disable MFA |
| Personal security questions | Easy to put in UI | Answers often guessable/searchable; **should not serve as sole proof** |

## 5. Recovery code entropy and safe storage

A bearer recovery code is a **secret that can be presented to initiate recovery**. For a code chosen uniformly from $2^H$ values, if an attacker tries $q$ distinct candidates against one target code, the probability of guessing correctly is roughly $q / 2^H$ when $q \ll 2^H$.

For example, `secrets.token_urlsafe(16)` uses **16 random bytes**, meaning **128 bits of source entropy** prior to Base64URL encoding. The string exceeds 16 characters, yet **encoding adds no entropy**. This illustrates a sufficiently long recovery code; products may choose 32 bytes (256 bits) if formatting and UX fit.

Unlike human-chosen passwords, a 128–256 bit recovery code properly generated by a CSPRNG is a **high-entropy secret**. You can therefore store a **SHA-256 digest** of the code for lookup/verification rather than running Argon2id on that random code. For short numeric codes or user-invented values, this rationale **no longer holds**.

### 5.1. Python example: generating and storing digests without plaintext codes

```python
import hashlib
import secrets

CODE_COUNT = 8           # Illustrative value, not a mandatory standard.
CODE_RANDOM_BYTES = 16   # 128 bits of source entropy per code.


def recovery_code_digest(code: str) -> str:
    """Domain separation for MFA recovery code verifiers."""
    data = b"mfa-recovery-code:v1\x00" + code.encode("ascii")
    return hashlib.sha256(data).hexdigest()


def issue_recovery_codes() -> tuple[list[str], list[str]]:
    """Return plaintext codes for one-time display and digests for the database."""
    plaintext_codes = [
        secrets.token_urlsafe(CODE_RANDOM_BYTES)
        for _ in range(CODE_COUNT)
    ]
    stored_digests = [
        recovery_code_digest(code) for code in plaintext_codes
    ]
    return plaintext_codes, stored_digests


codes_to_display_once, digests_to_store = issue_recovery_codes()
assert len(codes_to_display_once) == CODE_COUNT
assert len(set(digests_to_store)) == CODE_COUNT

# Production: send codes_to_display_once via a secure UI to the person
# setting up MFA; never write to logs and never persist plaintext codes.
# Store only digests alongside account_id, purpose, state, and metadata.
```

**Note on `\x00` in the example:** it is a domain-separation byte in the SHA-256 input, **not part of what the user types**. A production design must specify exact code formatting/versioning and apply identical encoding rules at both issuance and verification.

Always use a trusted CSPRNG. Never call `random.randint()`, and never construct codes from timestamps, time-based UUIDs, or email hashes and claim sufficient entropy.

### 5.2. Metadata and validation bounds

| Attribute | Purpose |
| --- | --- |
| `account_id` | Binds the code to the exact account |
| `purpose = mfa_recovery` | Blocks using the code as a password reset or email verification token |
| `code_digest` | Looks up codes without storing plaintext |
| `issued_at`, `generation_id` | Tracks code batch generation to support rotation |
| `used_at` | Ensures each code can only be used once |
| `revoked_at` | Invalidates codes/batches upon suspected exposure or replacement |
| `expires_at` (if policy requires) | Optional expiration per policy; never conflate long-lived backup codes with short-lived grants |

**Backup recovery codes do not necessarily expire after 15 minutes.** Pre-issued codes can remain valid until used, revoked, or rotated. Conversely, a **recovery grant**/link issued after a review step should normally have a short lifetime. The two secret types have distinct lifecycles and should not share one TTL policy without reason.

### 5.3. Single-use must be enforced atomically

Do not do this:

```text
SELECT code WHERE used_at IS NULL
if found:
    UPDATE used_at = now
    allow_recovery()
```

Two parallel requests can both read `used_at IS NULL` before either updates. Use a **conditional update or transaction** ensuring at most one successful redemption.

Illustrative SQL example (syntax varies by DB):

```sql
BEGIN;

UPDATE mfa_recovery_codes
SET used_at = :now
WHERE account_id = :account_id
  AND purpose = 'mfa_recovery'
  AND code_digest = :candidate_digest
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING code_id;

-- ONLY when UPDATE returns exactly one row and independent verification
-- conditions are met, issue a RESTRICTED recovery grant.
-- Never issue a full application session immediately from a single code.

COMMIT;
```

For DBs without `RETURNING`, use an equivalent atomic pattern. The code record is only **one piece of evidence**; the backend must also validate account context, other authentication conditions, and attempt limits. Never take an arbitrary `account_id` from the caller and skip server-side data bindings.

## 6. Recommended recovery flow: verify, restrict permissions, then bind new MFA

A secure architecture separates **authority to request recovery** from **authority to use the full account**.

```mermaid
flowchart TD
    A["User selects MFA recovery"] --> B["Generic response, throttle requests"]
    B --> C["Select registered / permitted option"]
    C --> D{"Another authenticator available?"}
    D -->|Yes| E["Verify using active method"]
    D -->|No| F{"Valid recovery code available?"}
    F -->|Yes| G["Check required conditions + single-use consume"]
    F -->|No| H["Elevated recovery verification workflow"]
    E --> I["Assess risk and recovery authority"]
    G --> I
    H --> I
    I --> J{"Eligible under policy?"}
    J -->|No| K["Reject/investigate; assist via trusted channel"]
    J -->|Yes| L["Issue short-lived grant: bind new MFA only"]
    L --> M["Enroll new authenticator"]
    M --> N["Verify control of new authenticator"]
    N --> O["Commit change, revoke old evidence as needed"]
    O --> P["Notify, manage sessions, and monitor"]
```

### 6.1. Do not equate "eligible for recovery" with "logged in"

A valid recovery code proves the user holds a backup secret; it **does not necessarily replace all factors** under the service's policy. For example, a password + TOTP account may require a valid password **and** a recovery code to open the new-TOTP enrollment flow.

For accounts using passkeys as primary authentication, a standalone recovery code should not implicitly permit creating a password and taking over the entire account. **Policy must specify account types, sufficient evidence, and the exact privileges a recovery grant conveys.**

### 6.2. Narrowly scoped recovery grants

After verifying recovery eligibility, mint a **purpose-specific grant**. A grant is not a full login session:

```text
purpose     = bind_replacement_mfa
account_id  = server-resolved account
expires_at  = short lifetime, governed by policy
used_at     = unused
scope       = enroll/verify new authenticator
issued_from = approved recovery method and event
```

Grants must have high random entropy or secure cryptographic signing/authentication, single-use enforcement where appropriate, and transaction/CSRF protection if cookie-backed. Never let a grant change email, transfer funds, export data, disable all security policies, or mint full application access tokens before authentication requirements are satisfied.

### 6.3. Verify the new authenticator before completion

For TOTP, display the new secret over a secure channel and require the user to enter **a current code** proving their authenticator app ingested the secret. Never write TOTP seeds in plaintext to logs; protect stored seeds with proper key management.

For WebAuthn/passkey/FIDO2, complete the **registration ceremony and verify attestation/challenge/policy** via a proper library, binding the exact account and origin (`origin`/`rpId`). Never assume a client submitting a public key or device name proves possession of the authenticator.

Only after verifying the new authenticator and meeting policy safeguards should you update the MFA list, revoke the grant, and log an audit event. When takeover is suspected, consider keeping old authenticators temporarily, awaiting review, or notifying a trusted channel **before** invalidation; this choice depends on your threat model.

## 7. Recovering while still holding a valid login session

An existing session can let a user open the "Account security" page, yet **having an active session does not prove the operator is the rightful owner**. Sessions can be stolen, cookies leaked, or logged-in devices left in someone else's hands.

Removing/replacing MFA methods is a **sensitive action**. Consider:

- Requiring **reauthentication or step-up** with a still-usable authenticator before removing an old factor.
- Evaluating **authentication freshness** and device/risk context rather than relying solely on `session_id` presence.
- If no authenticators remain, routing into a **controlled recovery flow** rather than turning an old session into unconditional authority to strip MFA.
- Sending change notifications via verified channels and letting users report suspicious activity.
- Revoking/restricting risky sessions, rotating session tokens, and preventing session fixation on privilege elevation.

**Never** treat a verified password-change request as automatic proof permitting MFA removal. Passwords and MFA are distinct protective layers.

## 8. Manual recovery when all backup options are lost

This typically carries the **highest takeover risk**. No single security question or email-verification loop works safely across every assurance level.

### 8.1. Design risk-tiered recovery policies

| Account type | What to consider | What NOT to do |
| --- | --- | --- |
| Low-risk personal account | Registered recovery channel, extra checks, limits, and notifications | Rely on easily discovered public info like birth date |
| Educational account with personal data | Policy-based independent evidence, waiting periods, or verification support when needed | Grant full rights just for knowing email + password |
| Administrative account | Multiple approvers, internal/IdP identity, high-assurance verification steps | Let one support agent turn off MFA without audits |
| Enterprise/SSO account | Recover at authorized identity provider per org process | Relying app generating local "backup passwords" bypassing the IdP |
| Account showing signs of takeover | Preserve evidence, isolate risky recovery paths, verify via independent channel | Send grants to the very email/phone suspected of compromise |

Account assurance requirements may tie into specific regulations or internal rules. Check applicable policies and authentication standards; never assert that a set of documents or a video call **automatically** satisfies every assurance level.

### 8.2. Defending against social engineering in support

Support agents are routinely urged: "It's urgent, delete MFA for me." Facts such as full name, email, class name, order IDs, login history, or addresses may **already be leaked** or easily collected. They can assist investigation yet should never serve as sole proof to change MFA.

Manual workflows should include:

1. **Explicit role separation:** tier-1 agents cannot unilaterally remove MFA/enroll new authenticators for privileged accounts.
2. Independent proof commensurate with assurance level; verify via **previously registered channels**, never an unconfirmed new address provided by the caller.
3. **Dual control/four-eyes** or senior approval for sensitive accounts; log approver, rationale, and ticket reference.
4. **Restricted, time-bound** grants instead of disabling MFA indefinitely and telling the user to "turn it back on yourself."
5. Notifications on trusted channels, fraud-flagging capabilities, and halting recovery when contradictions emerge.
6. Regular audits and reviews of support actions; avoid retaining ID document copies beyond necessary purpose/retention limits.

**Never rely solely on email or SMS that may itself be compromised** when signs indicate that very channel is breached. If sufficient verification is impossible, a safe outcome may be **denying immediate recovery** and offering a supervised resolution workflow.

### 8.3. Waiting periods do not replace verification

Some systems apply a **delay/cooling-off period** before altering authentication factors. It creates an opportunity to send alerts and intervene, yet it cannot make an unverified request valid. Waiting periods help only when combined with trusted notification channels, emergency contest/lock mechanisms, and commensurate risk evaluation.

## 9. Distinguishing reset tokens, recovery codes, and TOTP

| Secret/mechanism | Origin or lifecycle | Purpose | Protection and storage |
| --- | --- | --- | --- |
| **Password** | User-chosen; potentially long-lived | "Something you know" factor | Salted/work-factored password hashing: Argon2id, scrypt, bcrypt, PBKDF2 |
| **TOTP seed** | Shared secret at enrollment; generates time-based codes | OTP authenticator | Must protect secret at rest; cannot verify TOTP from a one-way hash of the seed alone |
| **6-digit TOTP code** | Short value changing periodically | Proves seed possession briefly | Attempt limits, time windows, replay controls; never treat as high-entropy recovery code |
| **CSPRNG recovery code** | Batch issued at enrollment; typically persists until used/revoked | Backup method for recovery step | Digest/HMAC of code, bound to account, single-use, rate-limited, never re-displayed |
| **Password-reset token** | Random secret issued on reset request | Setting a new password | Digest, short lifetime, single-use, exact account/purpose |
| **Recovery grant** | Issued after passing recovery criteria | Permits binding new MFA only | Narrow scope, short TTL, usage and state checks |
| **Session token** | Issued after full authentication | Accessing service per granted rights | Cookie protection, expiry/rotation/revocation; not default recovery proof |

### Why not use SHA-256 for every secret?

High-entropy CSPRNG recovery codes can be stored as SHA-256 digests because directly guessing a 128–256 bit value is practically infeasible under standard brute-force models.

Human-chosen **passwords** rarely possess comparable entropy; storing `SHA256(password)` lets attackers with a database copy test common passwords at massive speed. Password hashing requires a work factor (and ideally memory hardness) plus unique salts.

**TOTP seeds** must be retrieved to compute/verify TOTP codes; they generally require key-managed encryption and strict access control rather than an unrecoverable one-way hash.

These secrets have distinct lifecycles and threat models; never pick an algorithm just because everything gets casually called a "token."

## 10. Application flow: controlling replay, privilege escalation, and concurrent changes

Across multiple instances, reason carefully about **atomic operations**, **transaction state**, and **least privilege**.

### 10.1. Illustrative state machine

```text
NORMAL_MFA_ENABLED
   |
   | recovery requested, rate-limited, and evidence verified
   v
RECOVERY_PENDING
   |
   | approved per policy, restricted grant created
   v
RECOVERY_AUTHORIZED
   |
   | enroll + verify new authenticator
   v
NEW_FACTOR_VERIFIED
   |
   | transaction: bind new, handle old factor, revoke grant
   v
RECOVERED_MFA_ENABLED

Rejection/expiration/cancellation branch: REJECTED_OR_EXPIRED
   -> Must NOT grant full application privileges.
```

Never allow a second request to jump directly from `RECOVERY_PENDING` to `RECOVERED_MFA_ENABLED` merely because `account_id` matches. Each transition must validate authority and **current server-side state version**.

### 10.2. Consuming grants and committing authenticators

- Use **optimistic locking/transactions** on the security record version so two concurrent enrollments cannot overwrite or reactivate a revoked authenticator.
- Ensure recovery grants apply **strictly to the issued purpose and account**. Never trust `account_id`/`purpose`/`scope` just because the client supplies them in JSON.
- Revoke grants immediately upon completion, expiration, or risk-triggered account lock; never leave grants alive indefinitely in browser tabs.
- Creating a new authenticator must require **proof of authenticator control**; never blindly save an arbitrary seed/public key.
- Never open a full session before MFA and risk evaluations finish per policy.

### 10.3. Race conditions in recovery

Suppose an attacker holds a leaked recovery code and sends two requests simultaneously. If the server runs `SELECT code unused` and later runs a separate `UPDATE used_at`, both requests may consider the code valid.

Therefore, **claiming the code** must be atomic; once claimed, the grant binds strictly to one recovery flow and cannot be reused. A consumed code might fail to finish recovery if the user closes the tab; this **security/UX trade-off** should be resolved with another backup code or a valid recovery path—never by "resetting `used_at=NULL`" upon an unverified support plea.

## 11. Notifications, login sessions, and post-recovery safety

MFA recovery does not end at storing a new seed.

### 11.1. Actions to evaluate after binding new MFA

1. **Notify about the MFA change** across verified, still-secure channels, stating the timestamp and how to respond if not performed by the account owner.
2. Review **old authenticators**: revoke lost/suspected compromised factors per policy; avoid mechanically wiping remaining independent safe factors if doing so risks locking out the user.
3. **Revoke the grant** and consumed backup codes; when generating a new recovery code set, invalidate the old set under published rules.
4. Consider **revoking sessions/refresh tokens** or demanding reauthentication on risky sessions, especially when takeover is suspected.
5. Apply **step-up/reauthentication** for sensitive actions immediately after recovery when risk is elevated.
6. Save **audit events** recording timestamp, method type, actor/support action, and outcome without secret codes or tokens.

**If the user lost MFA because a device was stolen**, assess the risk of active sessions remaining on that device. Swapping a TOTP seed without invalidating stolen sessions may fail to stop an attacker from continuing to use an existing session.

### 11.2. Avoiding account enumeration and harassment via recovery requests

Never let `/mfa/recovery/request` respond differently for "this email has MFA enabled" versus "email does not exist" if that status is not meant to be public. Processing times can also leak state if one branch returns immediately while another invokes a KDF or sends mail.

Apply multi-dimensional request limits (normalized account/identifier, IP/source, global) and notification throttling. Never permanently lock MFA merely because a stranger spams recovery requests: that becomes a **denial of service** against the account owner.

### 11.3. Mandatory investigation triggers

If there are repeated MFA-removal requests, phone/email changes, logins from unfamiliar devices/networks, abnormal password failures, or signs of support manipulation, **escalate verification and consider halting automated recovery**. Never treat IP or GeoIP alone as proof of fraud: VPNs, shared networks, and legitimate travel produce false signals.

## 12. Integration with password hashing and safe hash upgrades

MFA recovery is a **process for proving access authority**, whereas password hashing is **how passwords are stored and verified**. Both must work together without replacing each other.

| System component | Role | Must not be confused with |
| --- | --- | --- |
| **Argon2id/scrypt** | Memory-hard password hashing with unique salt and CPU/RAM parameters | MFA backup codes or reset tokens |
| **bcrypt** | Cost-based password hashing with salt embedded in hash string; mind byte limits in many libraries | Reversible encryption capable of decrypting passwords |
| **PBKDF2-HMAC-SHA256** | Password KDF with salt and iteration count for verifying passwords | SHA-256 digest of a high-entropy recovery code |
| **Recovery code** | Randomly generated single-use backup secret | User password or short TOTP code |
| **Risk engine/rate limit** | Caps online guessing and anomalous recovery activity | Protection against offline hash cracking after a DB leak |
| **MFA/step-up** | Additional authentication evidence for login or sensitive actions | A single successful password verification |

### 12.1. Do not automatically reset MFA just because the password changed

When a user legitimately resets their password, compute a **new** password hash with a fresh random salt and current work factor. Yet **never treat a password reset as proof authorizing MFA deletion**. If both password and MFA are lost, route to the recovery branch with its own dedicated policy and assurance checks.

### 12.2. Rehashing legacy passwords when appropriate

If the user still knows their password and verifies successfully against a historical hash, it can be upgraded post-verification:

```mermaid
flowchart TD
    A["Enter password in valid verification step"] --> B["Verify using stored algorithm/salt/cost"]
    B --> C{"Matches?"}
    C -->|No| D["Reject; do not start recovery"]
    C -->|Yes| E{"Hash needs upgrade?"}
    E -->|Yes| F["Rehash verified password with fresh salt/current cost"]
    F --> G["Conditional update avoiding concurrent overwrite"]
    E -->|No| H["Keep current hash"]
    G --> I["Continue independent verification for MFA recovery"]
    H --> I
```

If the password is **unknown**, there is no way to convert an old verifier into `Argon2id(original_password)` from the digest alone. The password must be reset via a verified workflow; **never decrypt hashes** to send old passwords back.

### 12.3. Verification costs and DoS

Argon2id/scrypt can consume substantial RAM; bcrypt/PBKDF2 consume CPU. Recovery endpoints can be targeted by bots testing passwords or codes. Bound concurrent KDF executions, check input sizes, apply rate limits and memory caps, and never silently degrade cost parameters under attack.

## 13. Logging, privacy, and auditing

Recovery workflows handle highly sensitive data: authentication methods, backup codes, contact info, and support case files. Log only what is necessary.

### 13.1. Events worth tracking

```text
mfa_recovery_requested
mfa_recovery_method_selected
mfa_recovery_code_redeemed        # No plaintext code value
mfa_recovery_evidence_approved
mfa_recovery_rejected
mfa_recovery_grant_issued
mfa_replacement_enrollment_started
mfa_replacement_verified
mfa_recovery_completed
mfa_recovery_grant_revoked
mfa_recovery_suspicious_activity
```

Audit records can include `event_id`, UTC timestamp, internal `account_id`, recovery option type, applied policy, status, minimal risk origin, approver/approval method, and ticket reference.

**Never log** passwords, plaintext recovery codes, TOTP seeds, reset tokens, HMAC keys/peppers, session cookies, OTP codes, or ID document photos in application logs. If identity evidence must be handled, use an isolated access-controlled store with retention limits, purpose bounds, and deletion workflows.

### 13.2. Anomaly monitoring

Track recovery request frequency by account and network source; wrong code counts, expired grants, manual support actions, bulk MFA modifications, false lockouts, and **processing latency**. Distinguish incidents where users lose devices from multi-account credential-testing campaigns so legitimate users behind a shared gateway are not mass-blocked.

## 14. Security testing for MFA recovery

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| M-01 | User retains a valid backup key | Recovers per privileges and policy; does not wipe all MFA automatically |
| M-02 | Valid, unused recovery code | Can **continue restricted recovery flow** when other conditions also pass |
| M-03 | Wrong recovery code or one character altered | Rejected, increments appropriate counters |
| M-04 | Already-used recovery code resubmitted | Never accepted a second time |
| M-05 | Two requests redeem one code simultaneously | At most one claim succeeds |
| M-06 | Account A's code used for account B | No access granted due to account binding |
| M-07 | Password-reset code sent to MFA recovery API | Rejected due to purpose mismatch |
| M-08 | User lacks all authenticators and recovery codes | Does not auto-bypass MFA; routes to elevated verification |
| M-09 | Support agent knows only name/email/order ID | Lacks authority to delete MFA without independent evidence |
| M-10 | Attacker knows password but lacks recovery factor | Cannot enroll a new authenticator |
| M-11 | Expired/used/wrong-account grant | Cannot complete MFA binding |
| M-12 | Grant scoped only to MFA binding tries accessing data APIs | Rejected because no full session exists |
| M-13 | New TOTP seed not yet confirmed with current code | TOTP registration does not complete |
| M-14 | Invalid WebAuthn registration challenge/origin | New authenticator not saved |
| M-15 | Successful recovery | Audited, notified, grant revoked, sessions handled per policy |
| M-16 | Password reset while MFA recovery is open | Does not auto-lower MFA requirements; concurrent state controlled |
| M-17 | SSO/IdP account | Respects IdP boundary; no local bypass issued |
| M-18 | Recovery email/phone suspected compromised | Does not route grants to the suspected channel |
| M-19 | Bot sends burst of recovery requests | Rate limits, KDF concurrency caps, notification quotas hold |
| M-20 | MFA replaced while old session on lost device remains valid | Session handled/revoked per risk; takeover path closed |

### Illustrative unit test for backup codes

```python
def test_generated_recovery_codes_are_distinct_and_hashable():
    plain, stored = issue_recovery_codes()
    assert len(plain) == CODE_COUNT
    assert len(stored) == CODE_COUNT
    assert len(set(plain)) == CODE_COUNT
    assert len(set(stored)) == CODE_COUNT
    assert all(
        recovery_code_digest(code) == digest
        for code, digest in zip(plain, stored)
    )
```

This test catches certain fixed-salt/fixed-code bugs yet **does not prove CSPRNG quality**. With 128-bit random values, collision probability is mathematically nonzero though vanishingly small. Critical operational tests must verify single-use transactions, account/purpose bindings, grant scoping, and concurrent request races.

## 15. Practical scenario: lost phone, knows password, yet email is at risk

A student loses the phone carrying their TOTP app. They remember their password, yet report unfamiliar access to their usual email. The system has three choices:

**A.** Enter the right password and click "I lost MFA"; the system disables TOTP right away.

**B.** Send a verification code to the old email and automatically delete MFA if entered correctly.

**C.** Check for a registered backup authenticator or recovery code. If absent, route to a policy-governed recovery-authority workflow without relying on the suspected compromised email. Once eligible, issue a grant solely to enroll new MFA, verify the new authenticator, conditionally update, notify, and handle risky sessions.

**The right path is C.** A turns a leaked password into a shortcut past MFA. B could hand authority to whoever compromised the email. C preserves account protection while still providing a verifiable recovery path.

### Analytical questions

1. Why is "knowing the password" insufficient to prove the requester is the account owner?
2. If a recovery code was phished, what remaining defensive layers can still reduce risk?
3. When should email/SMS serve solely as **notification**, not sole evidence?
4. Why should a recovery grant not be a full application session?
5. Why must control over a new TOTP/passkey be proved before committing the change?
6. Why is replacing MFA while leaving stolen sessions active an incomplete incident response?
7. If both password and MFA are lost, can support "reset both" based solely on birth date?
8. Which fields must audit records include, and which data must they strictly omit?

## 16. Implementation checklist and conclusion

- [ ] Guide users to enroll a backup authenticator or save recovery codes **right when enabling MFA**.
- [ ] Generate CSPRNG recovery codes with high entropy, show once, store digests, and bind to account and purpose.
- [ ] Consume codes **atomically**, blocking replay, cross-account use, and cross-purpose use.
- [ ] Give backup codes, reset tokens, and recovery grants **distinct lifecycles and scopes**.
- [ ] Never automatically unlock lost-MFA recovery solely through password reset or email knowledge.
- [ ] Distinguish appropriate self-recovery paths from all-factors-lost cases requiring elevated checks.
- [ ] Enforce support policies, role separation, approvals, and audits; never treat security questions/easily found PII as sole proof.
- [ ] Keep recovery grants narrowly scoped, TTL-bound, and state-controlled; never auto-grant data access.
- [ ] **Verify** new authenticators before saving and completing recovery.
- [ ] Implement notifications, session handling, grant/secret revocation, and dispute paths for fraudulent changes.
- [ ] Enforce rate limits, CPU/RAM caps, and account enumeration protections on APIs and notification dispatchers.
- [ ] Never log recovery codes, passwords, TOTP seeds, peppers, tokens, or cookies.
- [ ] Use Argon2id or an approved KDF with **new salts and current work factors** for new passwords/rehashes; never decrypt password hashes.
- [ ] Test races, replay, SSO, MFA factor binding, session theft, and false positives.

**Key takeaway:** **Lost-MFA recovery must be protected like a sensitive authentication flow.** Prefer pre-registered backup methods; when using recovery codes, guarantee CSPRNG entropy, digest storage, and single-use; when no method remains, escalate verification and review rather than auto-stripping MFA. Once eligible, issue only a restricted grant, require verifying the new authenticator, handle sessions, and notify. These controls **complement**—never replace—strong password hashing with proper salts and costs.

### References

- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA recovery, backup codes, factor changes, and preventing MFA bypass.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — recovery tokens, anti-enumeration, lifetimes, and single-use.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, login defenses, and anomaly management.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salts, and work factors.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator enrollment/replacement, recovery, and applicable assurance levels (check current edition).
- W3C, [Web Authentication: An API for accessing Public Key Credentials](https://www.w3.org/TR/webauthn-3/) — WebAuthn/passkey registration and verification per relying party.
- Python, [`secrets` module](https://docs.python.org/3/library/secrets.html) — cryptographically strong random codes.
